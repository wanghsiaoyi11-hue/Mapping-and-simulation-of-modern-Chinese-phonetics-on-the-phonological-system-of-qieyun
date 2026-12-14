"""用訓練好的模型做音素級預測與可能性評估。"""
from __future__ import annotations

import itertools
import json
import math
from pathlib import Path
from types import SimpleNamespace

import torch

from ..lexicon import 現代音表
from ..pinyin import 拆解
from .dataset import 樣本
from .model import 重建模型, 槽名, 變體列表, 標準化熵
from .phonemes import 拼回
from .sources import 字的多語源, 讀取_unihan
from .tensordata import 張量化

數據目錄 = Path(__file__).resolve().parent.parent.parent / "data"
默認模型 = Path(__file__).resolve().parent.parent.parent / "models" / "mc_recon.pt"


def 顯示(符號: str) -> str:
    return 符號 if 符號 else "∅"


class 重建器:
    def __init__(self, 模型路徑: str | Path = 默認模型, 上限候選: int = 24):
        包 = torch.load(str(模型路徑), map_location="cpu", weights_only=False)
        self.詞表 = 包["詞表"]
        self.張量 = 張量化(self.詞表)
        self.模型 = 重建模型(len(self.張量.詞), 包["槽表大小"])
        self.模型.load_state_dict(包["state"])
        self.模型.eval()
        self.變體 = set(包.get("變體") or 變體列表)
        self.上限候選 = 上限候選
        self.現代音 = 現代音表.載入(數據目錄 / "pinyin.txt")
        self._unihan = None
        self.校準 = None
        評估檔 = Path(模型路徑).parent / "eval.json"
        if 評估檔.exists():
            try:
                self.校準 = json.loads(評估檔.read_text(encoding="utf-8"))["校準參數"]
            except Exception:
                self.校準 = None

    # ---- 內部 ----
    @property
    def unihan(self):
        if self._unihan is None:
            self._unihan = 讀取_unihan(數據目錄 / "unihan" / "Unihan_Readings.txt")
        return self._unihan

    def _前向(self, 來源: dict, 啟用變體: set[str] | None = None):
        樣 = SimpleNamespace(來源=來源, 目標={k: self.張量.槽表[k][0] for k in 槽名})
        詞id, 變體id, 存在, _ = self.張量.編碼(樣, 啟用變體 if 啟用變體 is not None else self.變體)
        with torch.no_grad():
            分布, 表徵 = self.模型.前向(
                torch.tensor([詞id]), torch.tensor([變體id]),
                torch.ones(1, len(詞id), dtype=torch.bool), torch.tensor([存在]))
        return 分布, 表徵

    def _候選(self, 分布, 表徵, 每槽上限: int = 3) -> list[dict]:
        取 = {}
        for k in 槽名:
            機率 = torch.softmax(分布[k], -1)[0]
            值, 索引 = 機率.topk(min(每槽上限, 機率.numel()))
            取[k] = [(int(i), float(p)) for i, p in zip(索引, 值)]
        組合 = list(itertools.product(*[取[k] for k in 槽名]))
        候選 = []
        for 組 in 組合:
            槽id = {k: torch.tensor([組[j][0]]) for j, k in enumerate(槽名)}
            對數 = sum(math.log(max(組[j][1], 1e-12)) for j in range(len(槽名)))
            with torch.no_grad():
                評分 = float(torch.sigmoid(self.模型.評分(表徵, 槽id))[0])
            符號 = {k: self.張量.槽表[k][組[j][0]] for j, k in enumerate(槽名)}
            候選.append({"符號": 符號, "對數機率": 對數, "判別器": 評分, "綜合": 對數 + 評分,
                         "音素": 拼回({**符號, "擬音": ""})})
        候選.sort(key=lambda c: -c["綜合"])
        return 候選[: self.上限候選]

    def _歸因(self, 來源: dict, 基準: float) -> dict:
        結果 = {}
        for 變 in sorted(self.變體):
            if 變 not in 來源:
                continue
            剩下 = self.變體 - {變}
            分布, 表徵 = self._前向(來源, 剩下)
            候選 = self._候選(分布, 表徵, 每槽上限=1)
            結果[變] = round(基準 - 候選[0]["對數機率"], 4)
        return 結果

    # ---- 對外 ----
    def 預測序列(self, 來源: dict, 標題: str, 規範: str = "") -> dict:
        分布, 表徵 = self._前向(來源)
        候選 = self._候選(分布, 表徵)
        最優 = 候選[0]
        熵 = float(標準化熵(分布)[0])
        槽分布 = {}
        for k in 槽名:
            機率 = torch.softmax(分布[k], -1)[0]
            值, 索引 = 機率.topk(min(3, 機率.numel()))
            槽分布[k] = [{"符號": 顯示(self.張量.槽表[k][int(i)]), "機率": round(float(p), 4)}
                       for i, p in zip(索引, 值)]
        機率 = None
        if self.校準:
            import math as _m

            a, b = self.校準["a"], self.校準["b"]
            機率 = round(1.0 / (1.0 + _m.exp(-(a * (最優["對數機率"] / len(槽名)) + b))), 4)
        return {
            "標題": 標題,
            "規範": 規範,
            "重建機率": 機率,
            "音素": 最優["音素"],
            "槽位": {k: 顯示(最優["符號"][k]) for k in 槽名},
            "槽分布": 槽分布,
            "候選": [
                {"音素": c["音素"], "槽位": {k: 顯示(c["符號"][k]) for k in 槽名},
                 "後驗": round(math.exp(c["對數機率"]), 6), "判別器": round(c["判別器"], 4)}
                for c in 候選[:5]
            ],
            "熵": round(熵, 4),
            "可信度": round(1 - 熵, 4),
            "變體歸因": self._歸因(來源, 最優["對數機率"]),
            "使用變體": sorted(v for v in 變體列表 if v in 來源),
        }

    def 預測字(self, 字: str) -> list[dict]:
        from ..pinyin import 拆解 as _拆
        from .sources import 普通話詞元

        源 = 字的多語源(字, self.現代音, self.unihan)
        其他 = {k: v for k, v in 源.items() if k != "zh"}
        結果 = []
        for 讀 in self.現代音.讀音(字):
            try:
                普通話 = [普通話詞元(讀)]
                規範 = _拆(讀).帶調數字()
            except ValueError:
                continue
            結果.append(self.預測序列({**其他, "zh": 普通話}, f"{字}（{讀}）", 規範))
        return 結果

    def 預測音節(self, 拼音: str) -> dict:
        from ..pinyin import 拆解 as _拆

        from .sources import 普通話詞元

        return self.預測序列({"zh": [普通話詞元(拼音)]}, 拼音, _拆(拼音).帶調數字())


def main(argv: list[str] | None = None) -> int:
    import argparse

    ap = argparse.ArgumentParser(prog="mc.ml.predict", description="音素級中古音重建預測")
    ap.add_argument("輸入")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--模型", default=str(默認模型))
    a = ap.parse_args(argv)
    器 = 重建器(a.模型)
    項 = 器.預測字(a.輸入) if len(a.輸入) == 1 else [器.預測音節(a.輸入)]
    if a.json:
        print(json.dumps(項, ensure_ascii=False, indent=2))
        return 0
    for it in 項:
        機 = f"　重建機率 {it['重建機率']:.3f}" if it.get("重建機率") is not None else ""
        print(f"[{it['標題']}] 音素 {it['音素']}　可信度 {(1 - it['熵']) * 100:.1f}{機}")
        for 槽, 值 in it["槽分布"].items():
            print("  " + 槽 + " " + "｜".join(f"{v['符號']} {v['機率']:.2f}" for v in 值))
        print("  候選 " + "｜".join(f"{c['音素']}({c['後驗']:.3f}/{c['判別器']:.2f})" for c in it["候選"][:4]))
        print("  歸因 " + "｜".join(
            f"{k} {'−' if v >= 0 else '+'}{abs(v):.2f}" for k, v in it["變體歸因"].items()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

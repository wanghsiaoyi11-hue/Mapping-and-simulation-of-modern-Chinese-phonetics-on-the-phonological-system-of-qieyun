"""評估：逐槽準確率、整條重建命中率、音素錯誤率、候選覆蓋、校準、判別器 AUC、變體消融、規則基線。"""
from __future__ import annotations

import argparse
import itertools
import json
import math
from pathlib import Path

import torch
from torch.utils.data import DataLoader

from ..pinyin import 音節, 韻母_結構
from .dataset import _小韻分區 as 小韻分區
from .dataset import 建集
from .model import 重建模型, 槽名, 變體列表
from .phonemes import 切分
from .tensordata import 張量化, 樣本集, 批處理

根 = Path(__file__).resolve().parent.parent.parent
數據目錄 = 根 / "data"


def 測試分區(樣本們) -> list:
    return [s for s in 樣本們 if 小韻分區(s.小韻) == "test"]


def 音素串(槽: dict) -> list[str]:
    return [x for x in (槽["聲母"], 槽["介音"], 槽["韻腹"], 槽["韻尾"]) if x]


def 錯誤率(參考: list[str], 假設: list[str]) -> float:
    """音素級編輯距離 / 參考長度。"""
    n, m = len(參考), len(假設)
    表 = list(range(m + 1))
    for i in range(1, n + 1):
        上 = 表[:]
        表[0] = i
        for j in range(1, m + 1):
            表[j] = min(上[j] + 1, 表[j - 1] + 1, 上[j - 1] + (參考[i - 1] != 假設[j - 1]))
    return 表[m] / max(n, 1)


@torch.no_grad()
def 評估模型(模型, 張量, 樣本們, 啟用變體=None, 每槽上限: int = 3, 頂名次: int = 5,
             批量: int = 64, 快速: bool = False, 校準參數=None) -> dict:
    模型.eval()
    載入 = DataLoader(樣本集(樣本們, 張量, 啟用變體), batch_size=批量, collate_fn=批處理)
    槽對 = {k: 0 for k in 槽名}
    整條對 = 0
    總 = 0
    編輯和 = 0.0
    覆蓋 = 0
    置信: list[float] = []
    命中旗: list[int] = []
    正例分: list[float] = []
    負例分: list[float] = []
    for 詞id, 變體id, 遮罩, 存在, 目標 in 載入:
        分布, 表徵 = 模型.前向(詞id, 變體id, 遮罩, 存在)
        N = len(詞id)
        總 += N
        全對 = torch.ones(N, dtype=torch.bool)
        for k in 槽名:
            中 = 分布[k].argmax(-1) == 目標[k]
            槽對[k] += int(中.sum())
            全對 &= 中
        整條對 += int(全對.sum())

        if 快速:
            參考串 = []
            for 樣 in range(N):
                參考串.append((音素串({k: 張量.槽表[k][int(目標[k][樣])] for k in 槽名}),
                             音素串({"聲母": 張量.槽表["聲母"][int(分布["聲母"][樣].argmax())],
                                     "介音": 張量.槽表["介音"][int(分布["介音"][樣].argmax())],
                                     "韻腹": 張量.槽表["韻腹"][int(分布["韻腹"][樣].argmax())],
                                     "韻尾": 張量.槽表["韻尾"][int(分布["韻尾"][樣].argmax())]})))
            for 參, 假 in 參考串:
                編輯和 += 錯誤率(參, 假)
            continue

        取 = {}
        for k in 槽名:
            p = torch.softmax(分布[k], -1)
            值, 索引 = p.topk(每槽上限, dim=-1)
            logp = torch.log(p.clamp(min=1e-12))
            取[k] = (索引, logp.gather(1, 索引))
        for 樣 in range(N):
            真 = tuple(int(目標[k][樣]) for k in 槽名)
            索引表 = [[int(x) for x in 取[k][0][樣].tolist()] for k in 槽名]
            機率表 = [[float(x) for x in 取[k][1][樣].tolist()] for k in 槽名]
            真對數 = -1e9
            排名 = []
            for 組 in itertools.product(*[range(每槽上限) for _ in 槽名]):
                組合 = tuple(索引表[i][組[i]] for i in range(len(槽名)))
                s = sum(機率表[i][組[i]] for i in range(len(槽名)))
                if 組合 == 真:
                    真對數 = s
                排名.append((s, 組合))
            排名.sort(key=lambda x: -x[0])
            覆蓋 += int(真對數 >= 排名[min(頂名次, len(排名)) - 1][0] - 1e-9)
            參考 = 音素串({k: 張量.槽表[k][int(目標[k][樣])] for k in 槽名})
            假設串 = 音素串({"聲母": 張量.槽表["聲母"][int(分布["聲母"][樣].argmax())],
                          "介音": 張量.槽表["介音"][int(分布["介音"][樣].argmax())],
                          "韻腹": 張量.槽表["韻腹"][int(分布["韻腹"][樣].argmax())],
                          "韻尾": 張量.槽表["韻尾"][int(分布["韻尾"][樣].argmax())]})
            編輯和 += 錯誤率(參考, 假設串)
            置信.append(max(真對數 / len(槽名), -12.0))  # 真值組合的幾何平均對數機率
            命中旗.append(int(全對[樣]))

        # 判別器：真值 vs 單槽擾動
        擾 = {k: 目標[k].clone() for k in 槽名}
        換 = torch.rand(N) < 0.5
        k0 = 槽名[0]
        擾[k0][換] = torch.randint(0, 模型.頭[k0].out_features, (int(換.sum()),))
        正例分.extend(torch.sigmoid(模型.評分(表徵, 目標)).tolist())
        負例分.extend(torch.sigmoid(模型.評分(表徵, 擾)).tolist())

    結果 = {f"{k}準確率": round(槽對[k] / 總, 4) for k in 槽名}
    結果.update({
        "整條命中": round(整條對 / 總, 4),
        "音素錯誤率": round(編輯和 / 總, 4),
        f"前{頂名次}覆蓋": round(覆蓋 / 總, 4),
        "樣本": 總,
    })
    try:
        from sklearn.metrics import roc_auc_score

        結果["判別器AUC"] = round(float(roc_auc_score([1] * len(正例分) + [0] * len(負例分), 正例分 + 負例分)), 4)
    except Exception:
        pass
    結果["校準"] = _校準(置信, 命中旗)
    if 校準參數 is not None:
        結果["校準（Platt）"] = _校準(置信, 命中旗, 校準參數=校準參數)
    結果["_對數機率"] = 置信
    結果["_命中"] = 命中旗
    return 結果


def 擬合校準(對數機率: list[float], 命中: list[int]) -> tuple[float, float]:
    """在驗證集上把「真值組合的平均對數機率」映射成機率（Platt scaling）。"""
    import numpy as np
    from sklearn.linear_model import LogisticRegression

    X = np.array(對數機率, dtype=float).reshape(-1, 1)
    y = np.array(命中, dtype=int)
    if len(set(y.tolist())) < 2:
        return 1.0, 0.0
    模 = LogisticRegression().fit(X, y)
    return float(模.coef_[0][0]), float(模.intercept_[0])


def _校準(置信: list[float], 命中: list[int], 段數: int = 5, 校準參數=None) -> dict:
    """置信以平均對數機率存儲；給定校準參數時先做 Platt 變換再分箱。"""
    if not 置信:
        return {}
    if 校準參數 is not None:
        a, b = 校準參數
        機率 = [1.0 / (1.0 + math.exp(-(a * x + b))) for x in 置信]
    else:
        機率 = [math.exp(x) for x in 置信]
    置信 = 機率
    排序 = sorted(range(len(置信)), key=lambda i: 置信[i])
    每段 = max(1, len(排序) // 段數)
    分箱 = []
    ece = 0.0
    for b in range(段數):
        索引 = 排序[b * 每段: (b + 1) * 每段] if b < 段數 - 1 else 排序[b * 每段:]
        if not 索引:
            continue
        p = sum(置信[i] for i in 索引) / len(索引)
        a = sum(命中[i] for i in 索引) / len(索引)
        分箱.append({"平均置信": round(p, 3), "實際命中": round(a, 3), "樣本": len(索引)})
        ece += abs(p - a) * len(索引) / len(置信)
    return {"分箱": 分箱, "ECE": round(ece, 4)}


def 規則基線(樣本們) -> dict:
    """同一批測試樣本上跑既有反演（只用普通話，且不看字）：只作爲對照基線。"""
    import json as _json

    from ..inverse import 反演索引
    from ..lexicon import 廣韻
    from ..operators import 推導現代音
    from ..position import Position

    廣韻本 = 廣韻.載入(數據目錄 / "guangyun.csv")
    地位 = _json.loads((數據目錄 / "positions.json").read_text(encoding="utf-8"))
    索引 = 反演索引(廣韻本, 地位)
    with open(數據目錄 / "oracle.json", encoding="utf-8") as f:
        oracle = _json.load(f)
    反查 = {v: k for k, v in 韻母_結構.items()}
    槽對 = {k: 0 for k in 槽名}
    整條 = 0
    總 = 0
    編輯和 = 0.0
    for s in 樣本們:
        詞 = s.來源["zh"][0]
        聲母 = "" if 詞[0] == "∅" else 詞[0]
        韻母 = 反查.get((詞[1] if 詞[1] != "∅" else "", 詞[2], 詞[3] if 詞[3] != "∅" else ""))
        if 韻母 is None:
            continue
        音 = 音節(聲母=聲母, 韻母=韻母, 調=int(詞[4][1:]))
        候選 = 索引.查(音).候選
        總 += 1
        if not 候選:
            continue
        地位_ = 候選[0].地位
        真槽 = s.目標
        預槽 = 切分(oracle[地位_.describe()]["wangli"])
        ok = True
        for k in 槽名:
            值 = 預槽[k] if k != "調" else 地位_.聲
            if 值 == 真槽[k]:
                槽對[k] += 1
            else:
                ok = False
        整條 += int(ok)
        編輯和 += 錯誤率(音素串(真槽), 音素串({**預槽, "調": 地位_.聲}))
    return {"樣本": 總, **{f"{k}準確率": round(槽對[k] / max(總, 1), 4) for k in 槽名},
            "整條命中": round(整條 / max(總, 1), 4), "音素錯誤率": round(編輯和 / max(總, 1), 4)}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="mc.ml.evaluate")
    ap.add_argument("--模型", default=str(根 / "models" / "mc_recon.pt"))
    ap.add_argument("--out", default=str(根 / "models" / "eval.json"))
    a = ap.parse_args(argv)
    包 = torch.load(a.模型, map_location="cpu", weights_only=False)
    張量 = 張量化(包["詞表"])
    模型 = 重建模型(len(張量.詞), 包["槽表大小"])
    模型.load_state_dict(包["state"])
    樣本們, _ = 建集(數據目錄)
    測試 = 測試分區(樣本們)

    from .dataset import _小韻分區 as _分區

    驗證 = [s for s in 樣本們 if _分區(s.小韻) == "val"]
    結果 = {"測試樣本": len(測試)}
    初步 = 評估模型(模型, 張量, 測試, 包.get("變體"))
    結果["全部五語源"] = {k: v for k, v in 初步.items() if not k.startswith("_")}
    結果["僅普通話"] = 評估模型(模型, 張量, 測試, {"zh"}, 快速=True)
    結果["規則基線（僅普通話）"] = 規則基線(測試)

    驗證_ = 評估模型(模型, 張量, 驗證, 包.get("變體"))
    參數 = 擬合校準(驗證_["_對數機率"], 驗證_["_命中"])
    結果["校準參數"] = {"a": round(參數[0], 4), "b": round(參數[1], 4)}
    結果["全部五語源"]["校準（Platt）"] = _校準(初步["_對數機率"], 初步["_命中"], 校準參數=參數)
    結果["變體消融（推理時去掉一種，整條命中）"] = {}
    基準 = 結果["全部五語源"]["整條命中"]
    for 變 in 變體列表:
        剩下 = set(變體列表) - {變}
        r = 評估模型(模型, 張量, 測試, 剩下, 快速=True)
        結果["變體消融（推理時去掉一種，整條命中）"][變] = {
            "整條命中": r["整條命中"], "降幅": round(基準 - r["整條命中"], 4)}
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps(結果, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(結果, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

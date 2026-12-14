"""訓練重建模型：python -m mc.ml.train [--變體 zh,yue,...] [--epochs N] [--out 路徑]"""
from __future__ import annotations

import argparse
import json
import random
import time
from pathlib import Path

import torch
from torch.utils.data import DataLoader

from .dataset import _小韻分區 as 小韻分區
from .dataset import 建集, 詞表
from .model import 重建模型, 槽名
from .tensordata import 張量化, 樣本集, 批處理

數據目錄 = Path(__file__).resolve().parent.parent.parent / "data"
模型目錄 = Path(__file__).resolve().parent.parent.parent / "models"


def 準備(變體: set[str] | None = None, 重建: bool = False):
    樣本們, 統計 = 建集(數據目錄)
    分區: dict[str, list] = {"train": [], "val": [], "test": []}
    for s in 樣本們:
        分區[小韻分區(s.小韻)].append(s)
    詞 = 詞表(分區["train"])
    return 分區, 詞, 統計


def 訓練(輪數: int = 12, 批量: int = 128, 學習率: float = 2e-3, 變體: set[str] | None = None,
         評判權重: float = 0.5, 輸出: Path | None = None, 種子: int = 1, 靜默: bool = False,
         丟棄: float = 0.2, 權重衰減: float = 1e-4, 詞丟棄: float = 0.0) -> dict:
    torch.manual_seed(種子)
    random.seed(種子)
    分區, 詞, 統計 = 準備(變體)
    張量 = 張量化(詞)
    槽表大小 = {k: len(張量.槽表[k]) for k in 槽名}
    模型 = 重建模型(len(張量.詞), 槽表大小, 丟棄=丟棄)
    優化 = torch.optim.AdamW(模型.parameters(), lr=學習率, weight_decay=權重衰減)
    未知 = 張量.詞序["<unk>"]
    排程 = torch.optim.lr_scheduler.CosineAnnealingLR(優化, T_max=輪數)

    載入 = {名: DataLoader(樣本集(分區[名], 張量, 變體), batch_size=批量, shuffle=(名 == "train"),
                           collate_fn=批處理) for 名 in ("train", "val")}
    最優 = {"exact": -1.0, "輪": 0, "state": None}
    歷史 = []
    for 輪 in range(1, 輪數 + 1):
        模型.train()
        總損失 = 0.0
        樣本數 = 0
        for 詞id, 變體id, 遮罩, 存在, 目標 in 載入["train"]:
            if 詞丟棄 > 0:  # 詞元丟棄：逼模型靠其餘語源與相鄰詞元恢復
                換 = (torch.rand_like(詞id, dtype=torch.float) < 詞丟棄) & 遮罩
                詞id = torch.where(換, torch.full_like(詞id, 未知), 詞id)
            分布, 表徵 = 模型.前向(詞id, 變體id, 遮罩, 存在)
            損失 = sum(torch.nn.functional.cross_entropy(分布[k], 目標[k]) for k in 槽名)
            # 判別器：真值爲正，擾動後爲負
            擾動 = {k: 目標[k].clone() for k in 槽名}
            for k in 槽名:
                換 = torch.rand(len(擾動[k])) < 0.5
                擾動[k][換] = torch.randint(0, 槽表大小[k], (int(換.sum()),))
            正 = 模型.評分(表徵, 目標)
            負 = 模型.評分(表徵, 擾動)
            損失 = 損失 + 評判權重 * 0.5 * (
                torch.nn.functional.binary_cross_entropy_with_logits(正, torch.ones_like(正)) +
                torch.nn.functional.binary_cross_entropy_with_logits(負, torch.zeros_like(負)))
            優化.zero_grad()
            損失.backward()
            torch.nn.utils.clip_grad_norm_(模型.parameters(), 3.0)
            優化.step()
            總損失 += 損失.detach().item() * len(詞id)
            樣本數 += len(詞id)
        排程.step()
        準確 = 評估(模型, 載入["val"], 槽表大小)
        歷史.append({"輪": 輪, "損失": round(總損失 / 樣本數, 4), **{f"val_{k}": round(v, 4) for k, v in 準確.items()}})
        if not 靜默:
            print(f"輪 {輪:02d} 損失 {總損失 / 樣本數:.4f} " +
                  " ".join(f"{k} {v:.3f}" for k, v in 準確.items()), flush=True)
        if 準確["exact"] > 最優["exact"]:
            最優 = {"exact": 準確["exact"], "輪": 輪, "state": {k: v.clone() for k, v in 模型.state_dict().items()}}

    模型.load_state_dict(最優["state"])
    結果 = {"歷史": 歷史, "最優輪": 最優["輪"], "驗證": 最優["exact"], "統計": 統計,
            "變體": sorted(變體) if 變體 else None,
            "超參": {"批量": 批量, "學習率": 學習率, "輪數": 輪數, "評判權重": 評判權重, "種子": 種子}}
    if 輸出:
        輸出.parent.mkdir(parents=True, exist_ok=True)
        torch.save({"state": 模型.state_dict(), "詞表": 詞, "槽表大小": 槽表大小,
                    "變體": sorted(變體) if 變體 else None, "結果": 結果}, 輸出)
    模型.eval()
    return {"模型": 模型, "張量": 張量, "結果": 結果, "分區": 分區}


@torch.no_grad()
def 評估(模型, 載入, 槽表大小) -> dict:
    模型.eval()
    正 = 總 = 0
    槽正 = {k: 0 for k in 槽名}
    for 詞id, 變體id, 遮罩, 存在, 目標 in 載入:
        分布, _ = 模型.前向(詞id, 變體id, 遮罩, 存在)
        對 = torch.ones(len(詞id), dtype=torch.bool)
        for k in 槽名:
            命中 = 分布[k].argmax(-1) == 目標[k]
            槽正[k] += int(命中.sum())
            對 &= 命中
        正 += int(對.sum())
        總 += len(詞id)
    結果 = {f"{k}": 槽正[k] / 總 for k in 槽名}
    結果["exact"] = 正 / 總
    return 結果


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="mc.ml.train", description="訓練音素級中古音重建模型")
    ap.add_argument("--epochs", type=int, default=12)
    ap.add_argument("--batch", type=int, default=128)
    ap.add_argument("--lr", type=float, default=2e-3)
    ap.add_argument("--變體", default="", help="逗號分隔，如 zh,yue；缺省爲全部五種")
    ap.add_argument("--out", default=str(模型目錄 / "mc_recon.pt"))
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--dropout", type=float, default=0.2)
    ap.add_argument("--wd", type=float, default=1e-4)
    ap.add_argument("--token-dropout", type=float, default=0.0)
    a = ap.parse_args(argv)
    變體 = set(a.變體.split(",")) if a.變體 else None
    開始 = time.time()
    輸出 = 訓練(輪數=a.epochs, 批量=a.batch, 學習率=a.lr, 變體=變體, 輸出=Path(a.out),
                 種子=a.seed, 丟棄=a.dropout, 權重衰減=a.wd, 詞丟棄=a.token_dropout)
    print(f"最優輪 {輸出['結果']['最優輪']}，驗證 exact {輸出['結果']['驗證']:.4f}，"
          f"耗時 {time.time() - 開始:.1f}s，已保存 {a.out}")
    (Path(a.out).parent / "train_history.json").write_text(
        json.dumps(輸出["結果"], ensure_ascii=False, indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

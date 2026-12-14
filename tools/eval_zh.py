import json
from pathlib import Path
import torch

from mc.ml.dataset import _小韻分區 as 分區, 建集
from mc.ml.evaluate import 測試分區, 評估模型
from mc.ml.model import 重建模型
from mc.ml.tensordata import 張量化

根 = Path(".")
包 = torch.load("models/mc_recon_zh.pt", map_location="cpu", weights_only=False)
張量 = 張量化(包["詞表"])
模型 = 重建模型(len(張量.詞), 包["槽表大小"])
模型.load_state_dict(包["state"])
樣本們, _ = 建集("data")
測試 = 測試分區(樣本們)
r = 評估模型(模型, 張量, 測試, {"zh"}, 快速=True)
out = {k: v for k, v in r.items() if not k.startswith("_")}
print(json.dumps(out, ensure_ascii=False, indent=1))
Path("models/eval_zh.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")

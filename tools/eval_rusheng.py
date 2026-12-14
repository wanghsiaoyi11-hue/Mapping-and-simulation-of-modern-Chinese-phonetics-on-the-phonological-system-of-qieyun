import json
from pathlib import Path

import torch
from torch.utils.data import DataLoader

from mc.ml.dataset import 建集
from mc.ml.evaluate import 測試分區, 錯誤率, 規則基線, 音素串
from mc.ml.model import 重建模型, 槽名
from mc.ml.tensordata import 張量化, 批處理 as 批次, 樣本集

包 = torch.load("models/mc_recon.pt", map_location="cpu", weights_only=False)
張量 = 張量化(包["詞表"])
模型 = 重建模型(len(張量.詞), 包["槽表大小"])
模型.load_state_dict(包["state"])
模型.eval()
樣本們, _ = 建集("data")
測試 = [s for s in 測試分區(樣本們) if s.目標["調"] == "入"]

載入 = DataLoader(樣本集(測試, 張量), batch_size=64, collate_fn=批次)
槽正 = {k: 0 for k in 槽名}
整條 = 總 = 0
編輯 = 0.0
with torch.no_grad():
    for 詞id, 變體id, 遮罩, 存在, 目標 in 載入:
        分布, _ = 模型.前向(詞id, 變體id, 遮罩, 存在)
        全 = torch.ones(len(詞id), dtype=torch.bool)
        for k in 槽名:
            中 = 分布[k].argmax(-1) == 目標[k]
            槽正[k] += int(中.sum())
            全 &= 中
        整條 += int(全.sum())
        for i in range(len(詞id)):
            參考 = 音素串({k: 張量.槽表[k][int(目標[k][i])] for k in 槽名})
            假設 = 音素串({k: 張量.槽表[k][int(分布[k][i].argmax())] for k in 槽名})
            編輯 += 錯誤率(參考, 假設)
        總 += len(詞id)

基 = 規則基線(測試)
結果 = {
    "入聲測試樣本": 總,
    "神經模型（五語源）": {**{f"{k}準確率": round(槽正[k] / 總, 4) for k in 槽名},
                   "整條命中": round(整條 / 總, 4), "音素錯誤率": round(編輯 / 總, 4)},
    "規則基線（僅普通話）": 基,
}
print(json.dumps(結果, ensure_ascii=False, indent=1))
Path("models/eval_rusheng.json").write_text(json.dumps(結果, ensure_ascii=False, indent=2), encoding="utf-8")

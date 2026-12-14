"""可信度評估鏈。

把「一個漢字的一個現代音」到「中古音音素張量」的推導拆成五個檢查點，
各自給 0-1 分，加權後換算爲百分制。檢查點只依賴可查證的證據：
  1 拆解覆蓋：現代音節能否在 3801 個音韻地位的正演像中找到原像
  2 反演銳度：候選後驗的首項概率與熵
  3 韻書一致：規則首選是否落在《廣韻》爲該字記載的讀音內
  4 擬音共識：三家擬音在韻尾、清濁、送氣上的共同意見
  5 回測先驗：全量回測得到的先驗準確率（若有）
"""
from __future__ import annotations

import json
import math
from dataclasses import dataclass
from pathlib import Path


@dataclass
class 檢查點:
    名稱: str
    得分: float
    證據: str


@dataclass
class 評估結果:
    總分: float
    等級: str
    檢查點: list[檢查點]


權重 = {"拆解覆蓋": 0.10, "反演銳度": 0.35, "韻書一致": 0.30, "擬音共識": 0.15, "回測先驗": 0.10}

等級門檻 = [(0.85, "高"), (0.70, "較高"), (0.55, "中"), (0.40, "較低"), (0.0, "低")]


def 評估(反演結果, 字條目: list, 共識: dict, 回測先驗: float | None) -> 評估結果:
    檢查: list[檢查點] = []

    候選 = 反演結果.候選
    檢查.append(檢查點("拆解覆蓋", 1.0 if 候選 else 0.0,
                       f"該現代音節有 {len(候選)} 個中古音原像" if 候選 else "該現代音節不在正演像中"))

    首選 = 候選[0].後驗 if 候選 else 0.0
    熵, 最大熵 = 反演結果.熵, 反演結果.最大熵
    銳度 = 0.6 * 首選 + 0.4 * (1 - 熵 / 最大熵) if 最大熵 > 0 else 首選
    檢查.append(檢查點("反演銳度", 銳度,
                       f"首選後驗 {首選:.3f}，熵 {熵:.2f}/{最大熵:.2f} 奈特（候選 {len(候選)} 個）"))

    if 字條目:
        實證 = sorted({r.音韻地位 for r in 字條目})
        命中 = 候選 and 候選[0].音韻地位 in 實證
        檢查.append(檢查點("韻書一致", 1.0 if 命中 else 0.3,
                           f"《廣韻》記載 {'、'.join(實證)}，" + ("與規則首選一致" if 命中 else "與規則首選不合")))
    else:
        檢查.append(檢查點("韻書一致", 0.6, "該字不見於《廣韻》，無實證可校"))

    共識度 = 共識.get("共識度", 0.0) if 共識.get("可比項") else 0.5  # 無可比維度時取中性值
    檢查.append(檢查點("擬音共識", 共識度,
                       f"三家擬音在 {共識.get('可比項', 0)} 個可比維度中一致 {共識.get('一致項', 0)} 項"))

    檢查.append(檢查點("回測先驗", 回測先驗 if 回測先驗 is not None else 0.75,
                       f"同調類正演覆蓋率 {回測先驗:.0%}" if 回測先驗 is not None else "未運行回測，取默認先驗 0.75"))

    總分 = sum(權重[c.名稱] * c.得分 for c in 檢查)
    等級 = next(名 for 門檻, 名 in 等級門檻 if 總分 >= 門檻)
    return 評估結果(總分=總分, 等級=等級, 檢查點=檢查)


def 讀回測(path: str | Path) -> dict | None:
    p = Path(path)
    if not p.exists():
        return None
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def 取先驗(回測: dict | None, 中古調: str) -> float | None:
    """同調類的正演覆蓋率，作爲規則鏈自身可信度的先驗。"""
    if not 回測:
        return None
    return 回測.get("正演覆蓋率", {}).get("按調", {}).get(中古調)

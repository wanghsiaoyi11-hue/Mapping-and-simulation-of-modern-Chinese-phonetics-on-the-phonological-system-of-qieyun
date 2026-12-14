"""全量回測：用《廣韻》與現代音字典檢驗整條推導鏈。

三項指標：
  正演覆蓋率   規則鏈把中古地位推出來的現代音，是否等於該字實際的普通話讀音
  反演命中率   無字證時，以現代音查詢，規則首選是否回到真的音韻地位（含平均候選數）
  按調、按聲母類分項
結果寫 data/backtest.json，可信度評估鏈以「正演覆蓋率」作同調類先驗。
"""
from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path

from .inverse import 反演索引
from .lexicon import 廣韻, 現代音表
from .operators import 推導現代音
from .pinyin import 拆解
from .position import Position


def _率(對錯: list[int]) -> float | None:
    return round(對錯[0] / 對錯[1], 4) if 對錯[1] else None


def 回測(廣韻本: 廣韻, 現代音: 現代音表, 索引: 反演索引) -> dict:
    正演 = defaultdict(lambda: [0, 0])
    反演 = defaultdict(lambda: [0, 0])
    候選總數 = 0

    for 地位, 條目們 in 廣韻本.按地位.items():
        p = Position.parse(地位)
        現代 = 拆解(推導現代音(p).音節)
        候選 = 索引.查(現代).候選
        候選總數 += len(候選)
        中 = bool(候選) and 候選[0].音韻地位 == 地位
        反演[p.聲][0] += 中
        反演[p.聲][1] += 1

        讀音們 = {拆解(x).帶調數字() for x in 現代音.讀音(條目們[0].字頭) if _可解(x)}
        if not 讀音們:  # 該字無現代讀音可校，不計入分母
            continue
        正演[p.聲][0] += 現代.帶調數字() in 讀音們
        正演[p.聲][1] += 1

    合計 = [sum(v[0] for v in 正演.values()), sum(v[1] for v in 正演.values())]
    反演合計 = [sum(v[0] for v in 反演.values()), sum(v[1] for v in 反演.values())]
    return {
        "地位總數": 反演合計[1],
        "正演覆蓋率": {"整體": _率(合計), "按調": {k: _率(v) for k, v in sorted(正演.items())},
                       "樣本": {k: v[1] for k, v in sorted(正演.items())}},
        "反演命中率": {"整體": _率(反演合計), "按調": {k: _率(v) for k, v in sorted(反演.items())},
                       "說明": "無字證、僅憑現代音節與音類先驗的辨識率"},
        "平均候選數": round(候選總數 / max(反演合計[1], 1), 2),
    }


def _可解(讀: str) -> bool:
    try:
        拆解(讀)
        return True
    except ValueError:
        return False


def 主程式(數據目錄: Path) -> dict:
    廣韻本 = 廣韻.載入(數據目錄 / "guangyun.csv")
    現代音 = 現代音表.載入(數據目錄 / "pinyin.txt")
    地位 = json.loads((數據目錄 / "positions.json").read_text(encoding="utf-8"))
    索引 = 反演索引(廣韻本, 地位)
    結果 = 回測(廣韻本, 現代音, 索引)
    (數據目錄 / "backtest.json").write_text(json.dumps(結果, ensure_ascii=False, indent=2), encoding="utf-8")
    return 結果

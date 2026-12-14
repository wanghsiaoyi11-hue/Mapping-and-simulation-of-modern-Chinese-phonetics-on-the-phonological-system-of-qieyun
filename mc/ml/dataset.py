"""音素級重建數據集：多語源現代反映式 → 中古音音素槽位。

標籤（音素槽位）取自王力《漢語史稿》擬音，屬學術重建；
輸入只使用各語源的現代讀音，不含任何反切、音韻地位或擬音信息。
"""
from __future__ import annotations

import hashlib
import io
import json
from dataclasses import dataclass, field
from pathlib import Path

from ..lexicon import 廣韻, 現代音表
from ..operators import 推導現代音
from ..pinyin import 拆解
from .phonemes import 切分
from .sources import 變體, 字的多語源, 讀取_unihan

槽 = ("聲母", "介音", "韻腹", "韻尾", "調")


@dataclass
class 樣本:
    字: str
    音韻地位: str
    小韻: str
    來源: dict[str, list[list[str]]]
    目標: dict[str, str]
    對齊: str = "精確"          # 精確 / 借位


def _小韻分區(小韻號: str) -> str:
    """按小韻號切分，保證同一小韻不會跨訓練／驗證／測試。"""
    h = int(hashlib.md5(小韻號.encode()).hexdigest()[:8], 16) % 100
    return "train" if h < 80 else ("val" if h < 90 else "test")


def 建集(數據目錄: Path, 上限讀音: int = 3) -> tuple[list[樣本], dict]:
    數據目錄 = Path(數據目錄)
    廣韻本 = 廣韻.載入(數據目錄 / "廣韻.csv" if (數據目錄 / "廣韻.csv").exists() else 數據目錄 / "guangyun.csv")
    現代音 = 現代音表.載入(數據目錄 / "pinyin.txt")
    with open(數據目錄 / "oracle.json", encoding="utf-8") as f:
        oracle = json.load(f)
    unihan = 讀取_unihan(數據目錄 / "unihan" / "Unihan_Readings.txt")

    樣本們: list[樣本] = []
    統計 = {"行": 0, "跳過_無擬音": 0, "跳過_無法切分": 0, "精確": 0, "借位": 0, "無普通話": 0}
    for 地位, 條目們 in 廣韻本.按地位.items():
        擬音 = (oracle.get(地位) or {}).get("wangli")
        if not 擬音:
            統計["跳過_無擬音"] += len(條目們)
            continue
        try:
            目標槽 = 切分(擬音)
        except ValueError:
            統計["跳過_無法切分"] += len(條目們)
            continue
        推導音 = 推導現代音(條目們[0].地位).音節
        目標 = {**{k: 目標槽[k] for k in ("聲母", "介音", "韻腹", "韻尾")}, "調": 條目們[0].地位.聲}

        逐字讀音: dict[str, list[str]] = {}
        for 條 in 條目們:
            逐字讀音.setdefault(條.字頭, [])
        已用: dict[str, list[str]] = {字: list(v) for 字, v in ((字, 現代音.讀音(字)) for 字 in 逐字讀音)}
        分組: dict[str, list] = {}
        for 條 in 條目們:
            分組.setdefault(條.字頭, []).append(條)

        for 字, 條們 in 分組.items():
            讀音們 = 已用.get(字, [])
            精確 = [r for r in 讀音們 if _規範(r) == 推導音]
            選擇 = 精確[0] if 精確 else (讀音們[0] if 讀音們 else None)
            對齊 = "精確" if 精確 else "借位"
            if 選擇 is None:
                統計["無普通話"] += 1
            來源 = 字的多語源(字, 現代音, unihan)
            if 選擇 is not None:
                try:
                    來源["zh"] = [__import__("mc.ml.sources", fromlist=["普通話詞元"]).普通話詞元(選擇)]
                except ValueError:
                    來源.pop("zh", None)
            if "zh" not in 來源:
                統計["無普通話"] += 1
                continue
            if 對齊 == "精確":
                統計["精確"] += 1
            else:
                統計["借位"] += 1
            統計["行"] += 1
            樣本們.append(樣本(字=字, 音韻地位=地位, 小韻=條們[0].小韻號, 來源=來源, 目標=目標, 對齊=對齊))
    return 樣本們, 統計


def _規範(拼音: str) -> str:
    try:
        return 拆解(拼音).帶調數字()
    except ValueError:
        return ""


def 詞表(樣本們: list[樣本]) -> dict:
    """各變體與各槽位的詞表（只用訓練集統計，未見詞元映射到 <unk>）。"""
    表: dict[str, list[str]] = {}
    特殊 = ["<pad>", "<unk>", "<空>"]
    for 變 in 變體:
        詞 = set()
        for s in 樣本們:
            for seq in s.來源.get(變, []):
                詞.update(seq)
        表[變] = 特殊 + sorted(詞)
    for k in 槽:
        表[k] = sorted({s.目標[k] for s in 樣本們})
    return 表


def 存(樣本們: list[樣本], 詞: dict, 路徑: Path) -> None:
    路徑 = Path(路徑)
    路徑.parent.mkdir(parents=True, exist_ok=True)
    with io.open(路徑, "w", encoding="utf-8") as f:
        json.dump({"詞表": 詞, "樣本": [s.__dict__ for s in 樣本們]}, f, ensure_ascii=False)

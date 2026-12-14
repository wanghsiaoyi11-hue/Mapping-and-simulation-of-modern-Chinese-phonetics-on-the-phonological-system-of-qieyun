"""《廣韻》實證詞典：字 → 音韻地位／反切／小韻。

資料來源：nk2028/tshet-uinh-data 的 韻書/廣韻.csv（澤存堂本並校勘），
欄位含 小韻號、韻目原貌、音韻地位、反切、字頭、釋義。
本模組只做索引，不做任何音理推斷；它是「韵书层」的证据来源。
"""
from __future__ import annotations

import csv
import io
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

from .position import Position


@dataclass(frozen=True)
class 條目:
    """《廣韻》中的一條字頭記錄。"""

    字頭: str
    音韻地位: str
    反切: str
    小韻號: str
    小韻首字: str
    韻目原貌: str
    釋義: str

    @property
    def 地位(self) -> Position:
        return Position.parse(self.音韻地位)

    def 反切式(self) -> str:
        return f"{self.反切}切" if self.反切 else "（闕）"


class 廣韻:
    """《廣韻》索引：按字、按音韻地位、按現代音皆可查。"""

    def __init__(self, rows: list[條目]):
        self.rows = rows
        self.按字: dict[str, list[條目]] = defaultdict(list)
        self.按地位: dict[str, list[條目]] = defaultdict(list)
        for r in rows:
            self.按字[r.字頭].append(r)
            self.按地位[r.音韻地位].append(r)

    @staticmethod
    def 載入(csv_path: str | Path) -> "廣韻":
        path = Path(csv_path)
        with io.open(path, encoding="utf-8", newline="") as f:
            原始 = [r for r in csv.DictReader(f) if r.get("音韻地位")]
        首字: dict[str, str] = {}
        for r in 原始:  # 檔案按小韻號、小韻字號排序，首次出現者即小韻代表字
            首字.setdefault(r["小韻號"], r["字頭"])
        rows = [
            條目(
                字頭=r["字頭"],
                音韻地位=r["音韻地位"],
                反切=r["反切"],
                小韻號=r["小韻號"],
                小韻首字=首字[r["小韻號"]],
                韻目原貌=r["韻目原貌"],
                釋義=(r.get("釋義") or "")[:60],
            )
            for r in 原始
        ]
        return 廣韻(rows)

    def 查字(self, ch: str) -> list[條目]:
        return self.按字.get(ch, [])

    def 地位的證人(self, 音韻地位: str) -> list[條目]:
        return self.按地位.get(音韻地位, [])

    def 字數(self, 音韻地位: str) -> int:
        return len(self.按地位.get(音韻地位, []))

    def 小韻數(self, 音韻地位: str) -> int:
        return len({r.小韻號 for r in self.按地位.get(音韻地位, [])})


class 現代音表:
    """現代標準音字典：字 → 拼音（可多讀）。

    資料來源：mozillazg/pinyin-data 的 pinyin.txt（以 Unicode 碼位索引）。
    """

    def __init__(self, mapping: dict[str, list[str]]):
        self.mapping = mapping

    @staticmethod
    def 載入(path: str | Path) -> "現代音表":
        mapping: dict[str, list[str]] = {}
        with io.open(path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#") or ":" not in line:
                    continue
                碼位, 其餘 = line.split(":", 1)
                拼音 = 其餘.split("#", 1)[0].strip()
                if not 碼位.startswith("U+") or not 拼音:
                    continue
                try:
                    ch = chr(int(碼位[2:], 16))
                except ValueError:
                    continue
                mapping[ch] = [p.strip() for p in 拼音.split(",") if p.strip()]
        return 現代音表(mapping)

    def 讀音(self, ch: str) -> list[str]:
        return self.mapping.get(ch, [])

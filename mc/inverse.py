"""反演層：現代標準音 → 候選中古音音韻地位。

正演（operators）把 3801 個中古音韻地位映射爲現代音節；本模組預先建立其反射索引，
查詢時把現代音節的**原像**取回，再按《廣韻》字證與音類先驗排序。
反演算子（例如「zh ← 知/莊/章」）不手工書寫，而是由原像統計得出，故與規則鏈同源。
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from .lexicon import 廣韻
from .operators import 推導現代音
from .pinyin import 音節
from .position import Position


@dataclass
class 候選:
    音韻地位: str
    地位: Position
    先驗: float                       # log 先驗（來自《廣韻》分佈）
    得分: float                       # log 後驗（未歸一）
    後驗: float = 0.0                 # 歸一後的後驗
    軌跡: list[str] = field(default_factory=list)

    @property
    def 現代音(self) -> str:
        return 推導現代音(self.地位).音節


@dataclass
class 反演結果:
    音節: 音節
    候選: list[候選]
    原像統計: dict

    @property
    def 最優(self) -> 候選 | None:
        return self.候選[0] if self.候選 else None

    @property
    def 熵(self) -> float:
        return -sum(c.後驗 * math.log(c.後驗) for c in self.候選 if c.後驗 > 0)

    @property
    def 最大熵(self) -> float:
        n = len(self.候選)
        return math.log(n) if n > 1 else 0.0


class 反演索引:
    def __init__(self, 廣韻本: 廣韻, 地位清單: list[str]):
        self.廣韻 = 廣韻本
        self.地位清單 = 地位清單
        self.index: dict[str, list[str]] = {}
        for 地位 in 地位清單:
            key = 推導現代音(Position.parse(地位)).音節
            self.index.setdefault(key, []).append(地位)

    def 查(self, 現代: 音節, 字: str | None = None, 上限: int | None = None) -> 反演結果:
        key = 現代.帶調數字()
        地位們 = self.index.get(key, [])
        條目 = self.廣韻.查字(字) if 字 else []
        該字地位 = {r.音韻地位 for r in 條目}
        候選們: list[候選] = []
        for 地位 in 地位們:
            先驗 = math.log1p(self.廣韻.字數(地位)) + 0.3 * math.log1p(self.廣韻.小韻數(地位))
            得分 = 先驗
            if 字:
                if 地位 in 該字地位:
                    得分 += 6.0        # 該字在《廣韻》確有此讀
                elif 該字地位:
                    得分 -= 1.5        # 該字有記錄但不含此地位
            c = 候選(音韻地位=地位, 地位=Position.parse(地位), 先驗=先驗, 得分=得分)
            c.軌跡 = 推導現代音(c.地位, 記錄軌跡=True).軌跡
            候選們.append(c)
        候選們.sort(key=lambda c: (-c.得分, c.音韻地位))
        if 上限:
            候選們 = 候選們[:上限]
        self._歸一(候選們)
        return 反演結果(音節=現代, 候選=候選們, 原像統計=self._統計(候選們))

    @staticmethod
    def _歸一(候選們: list[候選]) -> None:
        if not 候選們:
            return
        最大 = max(c.得分 for c in 候選們)
        權 = [math.exp(c.得分 - 最大) for c in 候選們]
        總 = sum(權)
        for c, w in zip(候選們, 權):
            c.後驗 = w / 總

    @staticmethod
    def _統計(候選們: list[候選]) -> dict:
        """由原像統計出的反演算子：現代音各要素對應哪些中古音類。"""
        統計 = {"母": {}, "等": {}, "呼": {}, "攝": {}, "聲": {}, "重紐": {}}
        for c in 候選們:
            p = c.地位
            統計["母"][p.母] = 統計["母"].get(p.母, 0) + 1
            統計["等"][p.等] = 統計["等"].get(p.等, 0) + 1
            統計["呼"][p.呼 or "—"] = 統計["呼"].get(p.呼 or "—", 0) + 1
            統計["攝"][p.攝] = 統計["攝"].get(p.攝, 0) + 1
            統計["聲"][p.聲] = 統計["聲"].get(p.聲, 0) + 1
            統計["重紐"][p.類 or "—"] = 統計["重紐"].get(p.類 or "—", 0) + 1
        return 統計

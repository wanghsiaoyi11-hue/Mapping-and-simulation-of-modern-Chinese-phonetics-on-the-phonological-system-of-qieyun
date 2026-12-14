"""哈希表应用基准：为实验报告提供可复现的实测数据。

测量对象（都在本项目里真实使用）：
  1. 反演索引 index[现代音节] -> [音韻地位, ...]（inverse.py）
  2. 《廣韻》双索引 按字 / 按地位（lexicon.py）
  3. 神经模型的词表 词序 / 槽序（ml/tensordata.py）
对比基线：对原始列表做线性扫描；对排序后的键做二分查找。
"""
from __future__ import annotations

import json
import random
import time
from bisect import bisect_left
from pathlib import Path

from mc.inverse import 反演索引
from mc.lexicon import 現代音表, 廣韻
from mc.operators import 推導現代音
from mc.position import Position

根 = Path(__file__).resolve().parent.parent
數據 = 根 / "data"


def 計時(函數, 次: int = 1) -> float:
    開始 = time.perf_counter()
    for _ in range(次):
        函數()
    return (time.perf_counter() - 開始) / 次


def 主():
    廣韻本 = 廣韻.載入(數據 / "guangyun.csv")
    地位們 = json.loads((數據 / "positions.json").read_text(encoding="utf-8"))
    現代音 = 現代音表.載入(數據 / "pinyin.txt")

    # ---- 1. 建索引 ----
    建表耗時 = 計時(lambda: 反演索引(廣韻本, 地位們))
    索引 = 反演索引(廣韻本, 地位們)
    鍵們 = sorted(索引.index)
    鏈長 = [len(v) for v in 索引.index.values()]
    鍵集 = set(鍵們)

    # ---- 2. 線性掃描用的扁平表 ----
    扁平 = [(推導現代音(Position.parse(p)).音節, p) for p in 地位們]
    排序鍵 = sorted({k for k, _ in 扁平})
    分組: dict[str, list[str]] = {}
    for k, p in 扁平:
        分組.setdefault(k, []).append(p)

    # ---- 3. 查詢對比 ----
    random.seed(7)
    查詢 = [random.choice(鍵們) for _ in range(1000)]

    def 哈希查():
        for q in 查詢:
            索引.index.get(q, [])

    def 線性查():
        for q in 查詢:
            [p for k, p in 扁平 if k == q]

    def 二分查():
        for q in 查詢:
            i = bisect_left(排序鍵, q)
            if i < len(排序鍵) and 排序鍵[i] == q:
                分組[q]

    哈希耗時 = 計時(哈希查, 3)
    線性耗時 = 計時(線性查, 1)
    二分耗時 = 計時(二分查, 3)

    # ---- 4. 詞典與詞表 ----
    字們 = random.sample([k for k in 廣韻本.按字], 1000)

    def 詞典查():
        for ch in 字們:
            廣韻本.按字[ch]

    詞典耗時 = 計時(詞典查, 5)

    詞表大小 = 0
    try:
        import torch

        from mc.ml.predict import 重建器

        器 = 重建器()
        詞表大小 = len(器.張量.詞)
        槽位 = {k: len(v) for k, v in 器.張量.槽表.items()}
    except Exception:
        槽位 = {}

    結果 = {
        "反演索引": {
            "值總數": sum(鏈長),
            "鍵數": len(鍵們),
            "平均鏈長": round(sum(鏈長) / len(鏈長), 2),
            "最長鏈": max(鏈長),
            "僅一項的鍵": sum(1 for x in 鏈長 if x == 1),
            "建表耗時_ms": round(建表耗時 * 1000, 1),
        },
        "1000 次查詢耗時_ms": {
            "哈希表 dict.get": round(哈希耗時 * 1000, 1),
            "線性掃描": round(線性耗時 * 1000, 1),
            "排序鍵 + 二分 + 鏈內掃描": round(二分耗時 * 1000, 1),
        },
        "單次查詢_微秒": {
            "哈希表": round(哈希耗時 * 1e6 / 1000, 3),
            "線性掃描": round(線性耗時 * 1e6 / 1000, 3),
            "二分": round(二分耗時 * 1e6 / 1000, 3),
        },
        "加速比_相對線性": round(線性耗時 / 哈希耗時, 1),
        "加速比_相對二分": round(二分耗時 / 哈希耗時, 1),
        "詞典": {"字條目": len(廣韻本.按字), "字頭記錄": len(廣韻本.rows),
                 "1000 次查字_ms": round(詞典耗時 * 1000, 2)},
        "現代音字典": len(現代音.mapping),
        "神經模型詞表": 詞表大小,
        "槽位表大小": 槽位,
        "唯一正演像數": len(鍵集),
    }
    (根 / "models" / "bench_hash.json").write_text(
        json.dumps(結果, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(結果, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    主()

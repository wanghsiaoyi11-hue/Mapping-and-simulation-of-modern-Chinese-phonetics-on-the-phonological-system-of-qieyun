"""多語源讀音：Unihan 的粵／日／韓／越漢字音 + 現代標準音，切成音素式詞元。

各語源的羅馬字轉寫不相同，故每種變體各有一張「最長匹配」單元表；
切分只求一致與可學，不求音位學上的嚴格對應。
"""
from __future__ import annotations

import io
import re
from pathlib import Path

變體 = ("zh", "yue", "ja", "ko", "vi")
變體名 = {"zh": "普通話", "yue": "粵語", "ja": "日語漢音", "ko": "朝鮮漢字音", "vi": "越南漢越音"}

_單元 = {
    "yue": ["gw", "kw", "ng", "aa", "aai", "aau", "aam", "aan", "aang", "aap", "aat", "aak",
            "oe", "eo", "yu", "iu", "ou", "oi", "ui", "eoi", "eon", "eot", "ung", "uk",
            "b", "p", "m", "f", "d", "t", "n", "l", "g", "k", "h", "w", "j", "z", "c", "s",
            "a", "e", "i", "o", "u", "m", "ng", "p", "t", "k"],
    "ja": ["sh", "ch", "ts", "kw", "gw", "ky", "gy", "ny", "hy", "by", "py", "my", "ry", "j",
           "uu", "oo", "ei", "ou", "aa", "ii", "ai", "au",
           "b", "d", "f", "g", "h", "k", "m", "n", "p", "r", "s", "t", "w", "y", "z",
           "a", "i", "u", "e", "o"],
    "ko": ["ss", "tt", "pp", "kk", "cc", "ch", "kh", "th", "ph", "ng", "cw", "sw", "zw",
           "ay", "ey", "wu", "we", "wo", "wi", "oy", "uy",
           "b", "d", "g", "h", "j", "k", "l", "m", "n", "p", "r", "s", "t",
           "a", "e", "i", "o", "u"],
    "vi": ["ngh", "ng", "nh", "ch", "tr", "th", "ph", "kh", "gi", "qu",
           "b", "c", "d", "đ", "g", "h", "k", "l", "m", "n", "p", "r", "s", "t", "v", "x",
           "a", "ă", "â", "e", "ê", "i", "o", "ô", "ơ", "u", "ư", "y"],
}


def 讀取_unihan(path: str | Path) -> dict[str, dict[str, list[str]]]:
    """Unihan_Readings.txt → {字: {變體: [讀音, ...]}}（僅取本專案用到的四種）。"""
    欄位 = {"kCantonese": "yue", "kJapaneseOn": "ja", "kKorean": "ko", "kVietnamese": "vi"}
    結果: dict[str, dict[str, list[str]]] = {}
    with io.open(path, encoding="utf-8") as f:
        for line in f:
            if line.startswith("#") or not line.startswith("U+"):
                continue
            部件 = line.rstrip("\n").split("\t")
            if len(部件) < 3 or 部件[1] not in 欄位:
                continue
            字 = chr(int(部件[0][2:], 16))
            讀音們 = [x for x in 部件[2].split() if x]
            if not 讀音們:
                continue
            結果.setdefault(字, {})[欄位[部件[1]]] = 讀音們
    return 結果


_音標記 = re.compile(r"[\u0300-\u036f]")


def 去符號(s: str) -> str:
    return _音標記.sub("", s).lower()


def 分詞(變體名_: str, 讀音: str) -> list[str]:
    """把一條羅馬字讀音切成音素式詞元（最長匹配，遇未知字符則單獨成詞元）。"""
    s = 去符號(讀音).replace("-", "").replace(" ", "")
    if 變體名_ == "zh":
        return [s]  # 普通話走 pinyin 模組，不經此函數
    表 = sorted(_單元[變體名_], key=len, reverse=True)
    詞元, i = [], 0
    while i < len(s):
        for u in 表:
            if s.startswith(u, i):
                詞元.append(u)
                i += len(u)
                break
        else:
            詞元.append(s[i])
            i += 1
    return 詞元


def 普通話詞元(拼音: str) -> list[str]:
    """普通話：聲母、韻頭、韻腹、韻尾、調，逐項成詞元。"""
    from ..pinyin import 拆解, 韻母_結構

    音 = 拆解(拼音)
    頭, 腹, 尾 = 韻母_結構[音.韻母]
    return [音.聲母 or "∅", 頭 or "∅", 腹, 尾 or "∅", f"T{音.調}"]


def 字的多語源(字: str, 現代音表, unihan: dict) -> dict[str, list[list[str]]]:
    """一個字在各語源下的候選詞元序列（每條讀音一個序列，最多 3 條）。"""
    源: dict[str, list[list[str]]] = {}
    普通話 = []
    for 讀 in 現代音表.讀音(字):
        try:
            普通話.append(普通話詞元(讀))
        except ValueError:
            continue
    if 普通話:
        源["zh"] = 普通話[:3]
    for 變 in ("yue", "ja", "ko", "vi"):
        讀音們 = unihan.get(字, {}).get(變, [])
        if 讀音們:
            源[變] = [分詞(變, r)[:12] for r in 讀音們[:3]]
    return 源

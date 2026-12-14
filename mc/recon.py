"""三家擬音（可能性結果）與跨系統共識評估。

擬音資料由 tools/js/gen.mjs 調用上游推導方案（tshet-uinh-examples）一次性生成，
存於 data/oracle.json：王力（漢語史稿）、白一平（Baxter 2014）、潘悟雲（漢語古音手冊 2023）。
本模組只做比對與特徵抽取，不改寫任何擬音。

共識只比較三家都以同一符號表示的結構性主張：
  韻尾（m n ŋ p t k w j）、聲母清濁、送氣與否。
介音與主元音的差異多爲記音符號不同（ĭ / j / i），故不計入共識。
"""
from __future__ import annotations

import json
import unicodedata
from pathlib import Path

系統 = ("王力", "白一平", "潘悟雲")

_元音 = set("aeiouyɛæɑɔəɨɐɒɪʊʌᴇɤɯøœæ")
_送氣符 = ("ʰ", "ʻ", "h")
_全濁首 = ("b", "d", "g", "ɡ", "v", "z", "ʒ", "ʐ", "ʑ", "ɣ", "ɦ", "ɖ", "ɢ", "ʣ", "d")
_次濁首 = ("m", "n", "ŋ", "ȵ", "ɳ", "ɲ", "l", "j", "r", "ȡ")
_韻尾表 = {"m": "m", "n": "n", "ŋ": "ŋ", "p": "p", "t": "t", "k": "k",
           "i": "j", "u": "w", "j": "j", "w": "w"}


def _切聲母(s: str) -> tuple[str, str]:
    """把擬音切成（聲母, 其餘）。遇 j/w 開頭的三等介音時不誤吞爲聲母。"""
    i = 0
    while i < len(s) and s[i] not in _元音:
        if i > 0 and s[i] in "jw" and s[i - 1] not in "tdkgpbhʈɖtʂ":
            break
        i += 1
    return s[:i], s[i:]


def _聲母特徵(聲母: str) -> dict:
    零 = 聲母 in ("", "'", "ʔ", "ʼ")
    濁 = any(聲母.startswith(x) for x in _全濁首) or "ʰ" in 聲母 and "b" in 聲母
    次濁 = any(聲母.startswith(x) for x in _次濁首)
    送氣 = any(x in 聲母 for x in _送氣符) and not 零
    return {
        "零聲母": 零,
        "濁": bool(濁 and not 次濁),
        "次濁": bool(次濁),
        "送氣": bool(送氣),
    }


def _韻尾(其餘: str) -> str:
    if not 其餘:
        return ""
    if 其餘.endswith("ng"):  # 白一平轉寫用 ng 表示 ŋ
        return "ŋ"
    return _韻尾表.get(其餘[-1], "")


def 抽特徵(擬音: str, 系統名: str = "") -> dict:
    # 白一平轉寫以上標 X/H 標上、去聲，先去掉再抽音段特徵
    聲, 其餘 = _切聲母(擬音.rstrip("XH"))
    f = _聲母特徵(聲)
    if 系統名 == "白一平" and 聲 in ("h", "hw"):
        # 白一平以 h 記匣母（ɦ），屬全濁；其餘系統 h 記曉母（清）
        f["濁"], f["次濁"] = True, False
    f["韻尾"] = _韻尾(其餘)
    return f


class 擬音庫:
    def __init__(self, oracle: dict):
        self.oracle = oracle

    @staticmethod
    def 載入(path: str | Path) -> "擬音庫":
        with open(path, encoding="utf-8") as f:
            return 擬音庫(json.load(f))

    def 擬音(self, 音韻地位: str) -> dict[str, str]:
        rec = self.oracle.get(音韻地位)
        if not rec:
            return {s: "（缺）" for s in 系統}
        return {
            "王力": rec.get("wangli", "（缺）"),
            "白一平": rec.get("baxter", "（缺）"),
            "潘悟雲": rec.get("panwuyun", "（缺）"),
        }

    def 共識(self, 音韻地位: str) -> dict:
        """求出三家在 韻尾 / 清濁 / 送氣 三項上的共識度。"""
        音 = self.擬音(音韻地位)
        特徵 = {s: 抽特徵(音[s], s) for s in 系統 if 音[s] not in ("（缺）", "")}
        if not 特徵:
            return {"一致項": 0, "可比項": 0, "共識度": 0.0, "維度": {}, "擬音": 音}
        維度 = {}
        for 項 in ("韻尾", "濁", "次濁", "送氣"):
            值 = {s: 特徵[s][項] for s in 特徵}
            if len(set(值.values())) == 1 and len(值) == 1:
                continue  # 僅一家有值，無從比較
            if 項 == "送氣" and all(特徵[s]["零聲母"] or 特徵[s]["次濁"] for s in 特徵):
                continue  # 零聲母與次濁聲母無送氣對立，不計
            眾數 = max(set(值.values()), key=list(值.values()).count) if 值 else None
            維度[項] = {"值": 值, "一致": all(v == 眾數 for v in 值.values())}
        可比 = [v for v in 維度.values()]
        一致數 = sum(1 for v in 可比 if v["一致"])
        return {
            "一致項": 一致數,
            "可比項": len(可比),
            "共識度": (一致數 / len(可比)) if 可比 else 0.0,
            "維度": 維度,
            "擬音": 音,
        }

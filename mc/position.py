"""中古音「音韻地位」模型與判定表達式。

音韻地位 = 母 + 呼 + 等 + 類 + 韻 + 聲，描述語法沿用 tshet-uinh，例如：
    「端一東平」   端母、一等、東韻、平聲（無開合對立時省略呼）
    「曉合三C虞平」 曉母、合口、三等、非重紐（C 類）、虞韻、平聲
    「幫三A仙平」   幫母、三等、重紐 A 類、仙韻、平聲

Position.屬於() 支援 tshet-uinh 的表達式子集：空格爲「且」、或 爲「或」、
非 否定緊隨項、括號成組，術語見 _術語() 表。
"""
from __future__ import annotations

import re
from dataclasses import dataclass, replace

母_序 = "幫滂並明端透定泥來知徹澄孃精清從心邪莊初崇生俟章昌常書船日見溪羣疑曉匣影云以"
等_序 = "一二三四"
聲_序 = "平上去入"

# 韻目 → 攝（平上去入共用；入聲在音韻地位中沿用陽聲韻目，如 東入 = 屋）
攝_韻 = {
    "通": "東冬鍾",
    "江": "江",
    "止": "支脂之微",
    "遇": "魚虞模",
    "蟹": "齊佳皆灰咍泰祭廢夬",
    "臻": "真臻文殷魂痕",
    "山": "元寒刪山先仙",
    "效": "蕭宵肴豪",
    "果": "歌",
    "假": "麻",
    "宕": "陽唐",
    "梗": "庚耕清青",
    "曾": "蒸登",
    "流": "尤侯幽",
    "深": "侵",
    "咸": "覃談鹽添咸銜嚴凡",
}
韻_序 = "".join(攝_韻.values())
韻_攝 = {y: s for s, ys in 攝_韻.items() for y in ys}

母組 = {
    "幫組": "幫滂並明",
    "端組": "端透定泥來",
    "知組": "知徹澄孃",
    "精組": "精清從心邪",
    "莊組": "莊初崇生俟",
    "章組": "章昌常書船",
    "見組": "見溪羣疑",
}

全清 = "幫端知精莊章見影心書生曉"
次清 = "滂透徹清初昌溪"
全濁 = "並定澄從崇羣邪俟常船匣"
次濁 = "明泥孃來日疑云以"

牙喉音 = "見溪羣疑曉匣影云以"
脣音 = 母組["幫組"]
舌齒音 = 母組["端組"] + 母組["知組"] + 母組["精組"] + 母組["莊組"] + 母組["章組"]
銳音 = 舌齒音
鈍音 = 牙喉音 + 脣音

_檢查 = set(全清) | set(次清) | set(全濁) | set(次濁)
assert _檢查 == set(母_序), "聲母分類未覆蓋全部母"
assert len(韻_序) == 58 and len(set(韻_序)) == 58, "韻目表應爲 58 個韻"

_描述 = re.compile(r"^(.)(開|合)?([一二三四])([ABC])?(.)([平上去入])$")


@dataclass(frozen=True)
class Position:
    """一個中古音音韻地位。呼/類 可爲 None（無對立）。"""

    母: str
    等: str
    韻: str
    聲: str
    呼: str | None = None
    類: str | None = None

    @staticmethod
    def parse(desc: str) -> "Position":
        m = _描述.match(desc.strip())
        if not m:
            raise ValueError(f"無法解析音韻地位：{desc!r}")
        母, 呼, 等, 類, 韻, 聲 = m.groups()
        if 母 not in 母_序:
            raise ValueError(f"未知聲母：{母!r}")
        if 韻 not in 韻_攝:
            raise ValueError(f"未知韻目：{韻!r}")
        return Position(母=母, 等=等, 韻=韻, 聲=聲, 呼=呼, 類=類)

    def describe(self) -> str:
        return f"{self.母}{self.呼 or ''}{self.等}{self.類 or ''}{self.韻}{self.聲}"

    def __str__(self) -> str:  # pragma: no cover
        return self.describe()

    # ---- 派生屬性 ----
    @property
    def 攝(self) -> str:
        return 韻_攝[self.韻]

    @property
    def 舒促(self) -> str:
        return "入聲" if self.聲 == "入" else "舒聲"

    @property
    def 等呼(self) -> str:
        return f"{self.等}等{self.呼 or ''}"

    # ---- 表達式判定 ----
    def 屬於(self, expr: str) -> bool:
        """判定本地位是否滿足表達式（空格=且、或=或、非=否定、括號分組）。"""
        tokens = _分詞(expr)
        if not tokens:
            return True
        node, idx = _parse_or(tokens, 0)
        if idx != len(tokens):
            raise ValueError(f"表達式無法完全解析：{expr!r}")
        return _求值(node, self)

    def 判斷(self, table):
        """按 [[條件, 結果], ...] 表求值；結果可爲嵌套表；'' 恆真。"""
        for 條件, 結果 in table:
            if self.屬於(條件):
                if isinstance(結果, list):
                    return self.判斷(結果)
                return 結果
        raise ValueError(f"無匹配規則：{self.describe()}")

    def 調整(self, **改變) -> "Position":
        """返回改寫後的地位（對應 tshet-uinh 的 音韻地位.調整）。"""
        return replace(self, **改變)


# ---------------------------------------------------------------- 表達式解析
def _分詞(expr: str) -> list[str]:
    return expr.replace("(", " ( ").replace(")", " ) ").split()


def _parse_or(tokens, i):
    node, i = _parse_and(tokens, i)
    while i < len(tokens) and tokens[i] == "或":
        right, i = _parse_and(tokens, i + 1)
        node = ("or", node, right)
    return node, i


def _parse_and(tokens, i):
    items = []
    while i < len(tokens) and tokens[i] not in (")", "或"):
        item, i = _parse_atom(tokens, i)
        items.append(item)
    if not items:
        raise ValueError("表達式缺少項")
    return ("and", items), i


def _parse_atom(tokens, i):
    if i >= len(tokens):
        raise ValueError("表達式意外結束")
    tok = tokens[i]
    if tok == "非":
        inner, i = _parse_atom(tokens, i + 1)
        return ("not", inner), i
    if tok == "(":
        inner, i = _parse_or(tokens, i + 1)
        if i >= len(tokens) or tokens[i] != ")":
            raise ValueError("括號未閉合")
        return inner, i + 1
    if tok in (")", "或"):
        raise ValueError(f"表達式在此處非法：{tok!r}")
    return ("term", tok), i + 1


def _求值(node, pos: Position) -> bool:
    kind = node[0]
    if kind == "and":
        return all(_求值(x, pos) for x in node[1])
    if kind == "or":
        return _求值(node[1], pos) or _求值(node[2], pos)
    if kind == "not":
        return not _求值(node[1], pos)
    return _術語(node[1], pos)


# ---------------------------------------------------------------- 術語判定
_等式 = re.compile(r"^([一二三四]+)等$")


def _術語(name: str, pos: Position) -> bool:
    if name.endswith("母") and len(name) > 1:
        return pos.母 in name[:-1]
    if name.endswith("組") and name in 母組:
        return pos.母 in 母組[name]
    if name.endswith("攝") and all(c in 攝_韻 for c in name[:-1]):
        return pos.攝 in name[:-1]
    if name in ("陰聲韻", "陽聲韻"):
        if pos.聲 == "入":      # 入聲自成一類，非陰非陽
            return False
        鼻尾 = pos.攝 in ("通", "江", "臻", "山", "宕", "梗", "曾", "深", "咸")
        return (name == "陽聲韻") == 鼻尾
    if name.endswith("韻") and len(name) > 1:
        return pos.韻 in name[:-1]
    if name in ("開口", "合口"):
        return pos.呼 == name[0]
    m = _等式.match(name)
    if m:
        return pos.等 in m.group(1)
    if name in ("平聲", "上聲", "去聲", "入聲"):
        return pos.聲 == name[0]
    if name == "舒聲":
        return pos.聲 != "入"
    if name == "促聲":
        return pos.聲 == "入"
    if name == "平上聲":
        return pos.聲 in "平上"
    if name in ("A類", "B類", "C類"):
        return pos.類 == name[0]
    if name == "全清":
        return pos.母 in 全清
    if name == "次清":
        return pos.母 in 次清
    if name == "全濁":
        return pos.母 in 全濁
    if name == "次濁":
        return pos.母 in 次濁
    if name == "清音":
        return pos.母 in 全清 or pos.母 in 次清
    if name == "濁音":
        return pos.母 in 全濁 or pos.母 in 次濁
    if name == "牙喉音":
        return pos.母 in 牙喉音
    if name in ("脣音", "唇音"):
        return pos.母 in 脣音
    if name == "舌齒音":
        return pos.母 in 舌齒音
    if name == "銳音":
        return pos.母 in 銳音
    if name == "鈍音":
        return pos.母 in 鈍音
    raise ValueError(f"未知術語：{name!r}")

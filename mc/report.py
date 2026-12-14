"""報告渲染：把反演結果、韻書實證、擬音與可信度排成可讀文本。"""
from __future__ import annotations

import unicodedata
from dataclasses import dataclass

from .credibility import 評估結果
from .inverse import 反演結果, 候選
from .lexicon import 條目
from .operators import 推導現代音
from .pinyin import 音節, 調_名, 調_值, 聲母_特徵, 韻母_結構
from .recon import 系統

寬 = 74


def _寬(s: str) -> int:
    return sum(2 if unicodedata.east_asian_width(c) in "WF" else 1 for c in s)


def _墊(s: str, n: int, 左: bool = False) -> str:
    差 = n - _寬(s)
    return s + " " * 差 if 左 else " " * 差 + s


def _線(ch: str = "─") -> str:
    return ch * 寬


def _頭(標題: str) -> str:
    return f"▎{標題}"


def 條目狀態(r: 條目, 現代: 音節, 字讀音: set[str]) -> tuple[str, str]:
    """返回（規則應讀, 狀態）。狀態 ∈ 相符 / 另一讀音 / 例外。"""
    應讀 = 推導現代音(r.地位).音節
    if 應讀 == 現代.帶調數字():
        return 應讀, "相符"
    if 應讀 in 字讀音:
        return 應讀, "另一讀音"
    return 應讀, "例外"


def 判定(反演: 反演結果, 條目們: list[條目]) -> dict:
    實證 = sorted({r.音韻地位 for r in 條目們})
    首選 = 反演.最優.音韻地位 if 反演.最優 else None
    return {
        "有實證": bool(條目們),
        "韻書地位": 實證,
        "首選": 首選,
        "相合": bool(首選 and 首選 in 實證),
    }


def _呼說明(呼: str | None) -> str:
    return f"{呼}口" if 呼 else "—（韻目不別開合）"


def _重紐說明(類: str | None) -> str:
    return {"A": "重紐A", "B": "重紐B", "C": "非重紐"}.get(類 or "", "—")


def 音節行(現代: 音節) -> list[str]:
    部位, 方法, 送氣, 清濁 = 聲母_特徵[現代.聲母]
    頭, 腹, 尾 = 韻母_結構[現代.韻母]
    書寫 = 現代.拼音()
    行 = [
        f"   音節　 {書寫}（{現代.帶調數字()}）＝ 聲母 {現代.聲母 or '∅'} ＋ 韻母 {現代.韻母}"
        f" ＋ 調 {調_名[現代.調]}（{調_值[現代.調]}）",
        f"   聲母　 {現代.聲母 or '∅'}　{部位}·{方法}·{送氣}·{清濁}",
        f"   韻母　 {現代.韻母}　韻頭 {頭 or '∅'}｜韻腹 {腹}｜韻尾 {尾 or '∅'}　{現代.四呼}",
    ]
    return 行


def 候選行(c: 候選, 擬音: dict[str, str], 名次: int) -> list[str]:
    p = c.地位
    彙 = "｜".join(f"{s} {擬音[s]}" for s in 系統)
    return [
        f"   {名次}．{_墊(c.音韻地位, 10, True)} 聲母 {p.母}｜等 {p.等}｜呼 {_呼說明(p.呼)}"
        f"｜韻系 {p.攝}·{p.韻}｜調 {p.聲}｜{_重紐說明(p.類)}　後驗 {c.後驗:.3f}",
        f"      擬音 {彙}",
        f"      算子 {'｜'.join(t.split('：', 1)[-1] for t in c.軌跡)}",
    ]


def 渲染(字: str | None, 現代: 音節, 反演: 反演結果, 條目們: list[條目],
         擬音庫, 評估: 評估結果, 上限: int = 5, 字讀音: set[str] | None = None) -> str:
    擬音 = 擬音庫.擬音(反演.最優.音韻地位) if 反演.最優 else {}
    out: list[str] = []
    out.append(_線("═"))
    主體 = f"字「{字}」" if 字 else "音節"
    標題 = f" 中古音反演　{主體}　現代音 {現代.拼音()}（{現代.帶調數字()}）"
    out.append(標題)
    out.append(_線("═"))
    out.append("")

    out.append(_頭("一　現代標準音拆解"))
    out.extend(音節行(現代))
    out.append("")

    out.append(_頭("二　音變算子鏈（正演：中古 → 現代；反演即求原像）"))
    if 反演.最優:
        out.append(f"   正演軌跡（候選第一）　{'／'.join(反演.最優.軌跡)}")
    統計 = 反演.原像統計
    out.append("   反演原像　" + "｜".join(
        f"{項}{{{' '.join(f'{k}{v}' for k, v in 統計[項].items())}}}"
        for 項 in ("母", "等", "呼", "攝", "聲", "重紐")))
    out.append("   讀法　　　現代音的各要素在算子鏈下各自保留了多少中古對立；數值爲原像中該音類的個數。")
    out.append("")

    out.append(_頭(f"三　候選中古音音素張量（按後驗排序，前 {min(上限, len(反演.候選))}：共 {len(反演.候選)} 個）"))
    if not 反演.候選:
        out.append("   無候選：該現代音節不在 3801 個音韻地位的正演像中。")
    for i, c in enumerate(反演.候選[:上限], 1):
        out.extend(候選行(c, 擬音庫.擬音(c.音韻地位), i))
    out.append("")

    out.append(_頭("四　《廣韻》實證與判定"))
    if not 字:
        out.append("   （輸入爲音節，無字可查；結果以規則原像爲準）")
    elif not 條目們:
        out.append(f"   「{字}」不見於《廣韻》，無實證；下列判定僅爲規則推定。")
    else:
        字讀音 = 字讀音 or set()
        標記 = {"相符": "✓", "另一讀音": "（本字另一讀音的來源）", "例外": "✗ 今讀例外"}
        for r in 條目們:
            應讀, 狀態 = 條目狀態(r, 現代, 字讀音)
            out.append(f"   {r.字頭}　{r.反切式()} → {r.音韻地位}（小韻「{r.小韻首字}」·{r.韻目原貌}）"
                       f"　規則應讀 {應讀} {標記[狀態]}")
        d = 判定(反演, 條目們)
        out.append(f"   判定　以《廣韻》爲準：{'、'.join(d['韻書地位'])}"
                   f"；規則首選 {d['首選']} {'與之相合' if d['相合'] else '與之不合，當從韻書'}")
    out.append("")

    out.append(_頭("五　擬音（可能性結果，非定論）"))
    if 擬音:
        共 = 擬音庫.共識(反演.最優.音韻地位)
        out.append("   " + "｜".join(f"{s} {擬音[s]}" for s in 系統)
                   + f"　共識度 {共['共識度']:.2f}（{共['一致項']}/{共['可比項']} 項可比維度一致）")
        out.append("   說明：三家系統各有音位化傳統，記音符號不同不等於音值相反；共識只統計韻尾、清濁、送氣。")
    else:
        out.append("   （候選爲空）")
    out.append("")

    out.append(_頭("六　可信度評估鏈"))
    for c in 評估.檢查點:
        out.append(f"   {_墊(c.名稱, 5, True)} {c.得分:.2f}　{c.證據}")
    out.append(f"   總分　{評估.總分 * 100:.1f}／100（{評估.等級}）")
    out.append(_線("═"))
    return "\n".join(out)


def 轉字典(字: str | None, 現代: 音節, 反演: 反演結果, 條目們: list[條目],
           擬音庫, 評估: 評估結果, 上限: int = 5, 字讀音: set[str] | None = None) -> dict:
    字讀音 = 字讀音 or set()
    return {
        "字": 字,
        "現代音": {"拼音": 現代.拼音(), "規範": 現代.帶調數字(), "四呼": 現代.四呼,
                 "拆解": 現代.張量()},
        "候選": [
            {
                "音韻地位": c.音韻地位,
                "聲母": c.地位.母, "等": c.地位.等, "呼": c.地位.呼, "韻系": c.地位.攝,
                "韻目": c.地位.韻, "調": c.地位.聲, "重紐": c.地位.類,
                "後驗": round(c.後驗, 4),
                "軌跡": c.軌跡,
                "擬音": 擬音庫.擬音(c.音韻地位),
            }
            for c in 反演.候選[:上限]
        ],
        "原像統計": 反演.原像統計,
        "廣韻": [
            {"字頭": r.字頭, "反切": r.反切式(), "音韻地位": r.音韻地位, "小韻": r.小韻首字,
             "韻目原貌": r.韻目原貌, "規則應讀": 條目狀態(r, 現代, 字讀音)[0],
             "狀態": 條目狀態(r, 現代, 字讀音)[1]}
            for r in 條目們
        ],
        "判定": 判定(反演, 條目們),
        "可信度": {
            "總分": round(評估.總分 * 100, 1),
            "等級": 評估.等級,
            "檢查點": [{"名稱": c.名稱, "得分": round(c.得分, 3), "證據": c.證據} for c in 評估.檢查點],
        },
    }

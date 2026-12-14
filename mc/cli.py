"""命令列入口。

    python -m mc 中            以漢字的標準讀音反演中古音
    python -m mc zhong1        直接以拼音音節反演
    python -m mc 中 --json     輸出機器可讀結果
    python -m mc --backtest    運行全量回測並寫入 data/backtest.json
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import backtest, report
from .credibility import 評估, 取先驗, 讀回測
from .inverse import 反演索引
from .lexicon import 廣韻, 現代音表
from .pinyin import 拆解, 音節
from .recon import 擬音庫

數據目錄 = Path(__file__).resolve().parent.parent / "data"


class 引擎:
    def __init__(self, 目錄: Path = 數據目錄):
        self.目錄 = 目錄
        self.廣韻 = 廣韻.載入(目錄 / "guangyun.csv")
        self.現代音 = 現代音表.載入(目錄 / "pinyin.txt")
        self.擬音庫 = 擬音庫.載入(目錄 / "oracle.json")
        地位 = json.loads((目錄 / "positions.json").read_text(encoding="utf-8"))
        self.索引 = 反演索引(self.廣韻, 地位)
        self.回測 = 讀回測(目錄 / "backtest.json")

    def 讀音們(self, 字: str) -> list[音節]:
        結果 = []
        for 讀 in self.現代音.讀音(字):
            try:
                結果.append(拆解(讀))
            except ValueError:
                continue
        return 結果

    def 分析(self, 字: str | None, 現代: 音節) -> tuple:
        反演 = self.索引.查(現代, 字=字)
        條目們 = self.廣韻.查字(字) if 字 else []
        共識 = self.擬音庫.共識(反演.最優.音韻地位) if 反演.最優 else {}
        先驗 = 取先驗(self.回測, 反演.最優.地位.聲) if 反演.最優 else None
        評估結果 = 評估(反演, 條目們, 共識, 先驗)
        return 反演, 條目們, 評估結果


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="mc", description="現代標準音 → 中古音 反演")
    ap.add_argument("輸入", nargs="?", help="一個漢字，或一個拼音音節（如 zhong1 / zhōng）")
    ap.add_argument("--json", action="store_true", help="輸出 JSON")
    ap.add_argument("-k", "--top", type=int, default=5, help="顯示候選數（默認 5）")
    ap.add_argument("--backtest", action="store_true", help="運行全量回測")
    args = ap.parse_args(argv)

    if args.backtest:
        結果 = backtest.主程式(數據目錄)
        print(json.dumps(結果, ensure_ascii=False, indent=2))
        return 0

    if not args.輸入:
        ap.print_help()
        return 2

    引擎_ = 引擎()
    輸入 = args.輸入
    字 = 輸入 if len(輸入) == 1 and "\u4e00" <= 輸入 <= "\u9fff" else None

    if 字:
        音節們 = 引擎_.讀音們(字)
        if not 音節們:
            print(f"「{字}」在現代標準音字典中無讀音記錄。", file=sys.stderr)
            return 1
    else:
        try:
            音節們 = [拆解(輸入)]
        except ValueError as e:
            print(f"無法解析拼音音節：{輸入}（{e}）", file=sys.stderr)
            return 1

    輸出 = []
    for 現代 in 音節們:
        反演, 條目們, 評估結果 = 引擎_.分析(字, 現代)
        讀音集 = {x.帶調數字() for x in 音節們} if 字 else set()
        if args.json:
            輸出.append(report.轉字典(字, 現代, 反演, 條目們, 引擎_.擬音庫, 評估結果, args.top, 讀音集))
        else:
            print(report.渲染(字, 現代, 反演, 條目們, 引擎_.擬音庫, 評估結果, args.top, 讀音集))
            print()
    if args.json:
        print(json.dumps(輸出, ensure_ascii=False, indent=2))  # 恆爲列表，一個讀音一項
    return 0

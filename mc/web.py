"""本地網頁界面：python -m mc.web

只依賴標準庫：http.server 起一個綁在 127.0.0.1 的服務，靜態頁在 mc/web_static/，
/api 走既有引擎（cli.引擎），因此界面與命令列共用同一套推導、排序與可信度。
"""
from __future__ import annotations

import argparse
import json
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from . import report
from .cli import 引擎
from .pinyin import 拆解

靜態目錄 = Path(__file__).resolve().parent / "web_static"
默認端口 = 8765
條目上限 = 24

類型 = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "application/javascript; charset=utf-8",
    ".svg": "image/svg+xml",
}


_重建器緩存 = None


def _重建():
    """延遲加載神經重建模型；未訓練或缺依賴時返回 None，界面自動隱藏該面板。"""
    global _重建器緩存
    if _重建器緩存 is None:
        try:
            from .ml.predict import 重建器

            _重建器緩存 = 重建器()
        except Exception as e:  # 無 torch、無權重、權重損壞
            print(f"[ml] 神經推演不可用：{e}", flush=True)
            _重建器緩存 = False
    return _重建器緩存 or None


def 推演(字們: list[str]) -> dict:
    """按（字, 規範音節）給出模型預測，供 /api 掛到每個讀音項上。"""
    器 = _重建()
    if not 器:
        return {}
    結果 = {}
    for 字 in 字們:
        try:
            for it in 器.預測字(字):
                結果[(字, it["規範"])] = it
        except Exception as e:
            print(f"[ml] 預測失敗 {字}: {e}", flush=True)
    return 結果


def 是漢字(ch: str) -> bool:
    cp = ord(ch)
    return 0x3400 <= cp <= 0x4DBF or 0x4E00 <= cp <= 0x9FFF or 0xF900 <= cp <= 0xFAFF or 0x20000 <= cp <= 0x2FA1F


def 查詢(引擎_: 引擎, 問題: str, 上限: int) -> dict:
    問題 = (問題 or "").strip()
    if not 問題:
        return {"ok": False, "error": "請輸入一個漢字（可多字），或一個拼音音節，例如 zhong1 / zhōng"}

    if all(是漢字(c) for c in 問題):
        字們 = list(問題)
    else:
        字們 = None
        try:
            音節們 = [拆解(問題)]
        except ValueError as e:
            return {"ok": False, "error": f"無法解析「{問題}」：{e}"}

    項目: list[dict] = []
    if 字們:
        for 字 in 字們:
            音節們 = 引擎_.讀音們(字)
            if not 音節們:
                項目.append({"字": 字, "錯誤": "《現代標準音字典》無此字的讀音"})
                continue
            讀音集 = {x.帶調數字() for x in 音節們}
            for 現代 in 音節們:
                if len(項目) >= 條目上限:
                    break
                反演, 條目們, 評估結果 = 引擎_.分析(字, 現代)
                項目.append(report.轉字典(字, 現代, 反演, 條目們, 引擎_.擬音庫, 評估結果, 上限, 讀音集))
        if not 項目:
            return {"ok": False, "error": f"「{問題}」沒有可用的讀音記錄"}
    else:
        字 = None
        for 現代 in 音節們:
            反演, 條目們, 評估結果 = 引擎_.分析(字, 現代)
            項目.append(report.轉字典(字, 現代, 反演, 條目們, 引擎_.擬音庫, 評估結果, 上限, set()))

    預測 = 推演(字們) if 字們 else {}
    for 項 in 項目:
        if "錯誤" in 項:
            continue
        鍵 = (項["字"], 項["現代音"]["規範"])
        項["推演"] = 預測.get(鍵)

    return {"ok": True, "查詢": 問題, "項目": 項目, "截斷": len(項目) >= 條目上限,
            "推演可用": bool(_重建())}


def 文本報告(引擎_: 引擎, 問題: str, 上限: int) -> dict:
    結果 = 查詢(引擎_, 問題, 上限)
    if not 結果.get("ok"):
        return 結果
    片段 = []
    問題 = 結果["查詢"]
    是字 = all(是漢字(c) for c in 問題)
    for 項 in 結果["項目"]:
        if "錯誤" in 項:
            片段.append(f"「{項['字']}」：{項['錯誤']}")
            continue
        字 = 項["字"] if 是字 else None
        音節 = 拆解(項["現代音"]["拼音"])
        反演 = 引擎_.索引.查(音節, 字=字)
        條目們 = 引擎_.廣韻.查字(字) if 字 else []
        讀音集 = {拆解(x).帶調數字() for x in 引擎_.現代音.讀音(字)} if 字 else set()
        評估結果 = 引擎_.分析(字, 音節)[2]
        片段.append(report.渲染(字, 音節, 反演, 條目們, 引擎_.擬音庫, 評估結果, 上限, 讀音集))
    return {"ok": True, "text": "\n\n".join(片段)}


def 建處理器(引擎_):
    class 處理器(BaseHTTPRequestHandler):
        server_version = "mc-web/1.0"

        def do_GET(self):  # noqa: N802 - http.server 的命名
            u = urlparse(self.path)
            參數 = parse_qs(u.query)
            問題 = 參數.get("q", [""])[0]
            try:
                上限 = int(參數.get("top", ["5"])[0])
            except ValueError:
                上限 = 5
            上限 = max(1, min(上限, 20))

            if u.path in ("/", "/index.html"):
                return self._發文件("index.html")
            if u.path == "/api":
                return self._發json(查詢(引擎_, 問題, 上限))
            if u.path == "/api/text":
                return self._發json(文本報告(引擎_, 問題, 上限))
            if u.path == "/api/ml":
                器 = _重建()
                if not 器:
                    return self._發json({"ok": False, "error": "尚未訓練重建模型"})
                try:
                    if len(問題) == 1 and 是漢字(問題):
                        return self._發json({"ok": True, "字": 問題, "項目": 器.預測字(問題)})
                    return self._發json({"ok": True, "音節": 問題, "項目": [器.預測音節(問題)]})
                except Exception as e:  # 模型輸入異常不應打斷服務
                    return self._發json({"ok": False, "error": f"推演失敗：{e}"})
            if u.path == "/favicon.ico":
                self.send_response(204)
                self.end_headers()
                return None
            if u.path.startswith("/"):
                return self._發文件(u.path.lstrip("/"))
            return self._發json({"ok": False, "error": "未知路徑"}, 404)

        def _發文件(self, 名: str):
            目標 = (靜態目錄 / 名).resolve()
            if not 目標.is_relative_to(靜態目錄.resolve()) or not 目標.is_file():
                return self._發json({"ok": False, "error": f"找不到 {名}"}, 404)
            內容 = 目標.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", 類型.get(目標.suffix, "application/octet-stream"))
            self.send_header("Content-Length", str(len(內容)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(內容)
            return None

        def _發json(self, 物件: dict, 狀態: int = 200):
            內容 = json.dumps(物件, ensure_ascii=False).encode("utf-8")
            self.send_response(狀態)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(內容)))
            self.end_headers()
            self.wfile.write(內容)
            return None

        def log_message(self, fmt, *args):
            pass

    return 處理器


def 啟動(端口: int = 默認端口, 開瀏覽器: bool = True, 引擎_: 引擎 | None = None):
    if 引擎_ is None:
        print("正在載入《廣韻》與擬音資料…", flush=True)
        引擎_ = 引擎()
    處理器 = 建處理器(引擎_)
    for 偏移 in range(12):
        嘗試 = 端口 + 偏移
        try:
            httpd = ThreadingHTTPServer(("127.0.0.1", 嘗試), 處理器)
            break
        except OSError:
            continue
    else:
        raise SystemExit(f"端口 {端口}-{端口 + 11} 均被佔用，請用 --port 指定其他端口")
    實際端口 = httpd.server_address[1]
    網址 = f"http://127.0.0.1:{實際端口}/"
    print(f"中古音反演器界面已啟動：{網址}", flush=True)
    print("按 Ctrl+C 結束。", flush=True)
    if 開瀏覽器:
        threading.Timer(0.8, lambda: webbrowser.open(網址)).start()
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\n已停止。", flush=True)
    finally:
        httpd.server_close()
    return httpd


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="mc.web", description="啟動本地網頁界面")
    ap.add_argument("--port", type=int, default=默認端口, help=f"端口（默認 {默認端口}，被佔用時自動順延）")
    ap.add_argument("--no-browser", action="store_true", help="不要自動打開瀏覽器")
    args = ap.parse_args(argv)
    啟動(args.port, not args.no_browser)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

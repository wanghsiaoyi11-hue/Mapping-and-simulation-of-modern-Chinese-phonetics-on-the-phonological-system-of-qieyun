import json
import threading
import unittest
import urllib.error
import urllib.parse
import urllib.request
import warnings
from http.server import ThreadingHTTPServer

from mc import web

warnings.filterwarnings("ignore", category=ResourceWarning)  # 測試內 urllib 連接的收尾噪音


class 網頁界面測試(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.httpd = ThreadingHTTPServer(("127.0.0.1", 0), web.建處理器(web.引擎()))
        cls.端口 = cls.httpd.server_address[1]
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()

    def _取(self, 路徑: str) -> tuple[int, bytes]:
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{self.端口}{路徑}", timeout=30) as r:
                return r.status, r.read()
        except urllib.error.HTTPError as e:
            return e.code, e.read()

    def _api(self, 查詢: str, top: int = 5) -> dict:
        狀態, 內容 = self._取("/api?" + urllib.parse.urlencode({"q": 查詢, "top": top}))
        self.assertEqual(狀態, 200)
        return json.loads(內容.decode("utf-8"))

    def test_首頁與靜態資源(self):
        for 路徑, 關鍵 in (("/", "中古音反演器"), ("/app.css", "--accent"), ("/app.js", "addEventListener")):
            狀態, 內容 = self._取(路徑)
            self.assertEqual(狀態, 200, 路徑)
            self.assertIn(關鍵, 內容.decode("utf-8"), 路徑)

    def test_漢字查詢(self):
        d = self._api("中")
        self.assertTrue(d["ok"])
        self.assertEqual(len(d["項目"]), 2)          # 中 有兩讀
        self.assertEqual(d["項目"][0]["字"], "中")
        self.assertEqual(d["項目"][0]["候選"][0]["音韻地位"], "知三東平")
        self.assertEqual(d["項目"][0]["判定"]["首選"], "知三東平")
        self.assertTrue(d["項目"][0]["判定"]["相合"])
        for 欄 in ("聲母", "等", "呼", "韻系", "調", "重紐", "後驗", "擬音"):
            self.assertIn(欄, d["項目"][0]["候選"][0])

    def test_音節查詢(self):
        d = self._api("zhong1")
        self.assertTrue(d["ok"])
        self.assertIsNone(d["項目"][0]["字"])
        self.assertEqual(d["項目"][0]["廣韻"], [])

    def test_多字查詢(self):
        d = self._api("中東")
        self.assertTrue(d["ok"])
        self.assertEqual(len(d["項目"]), 3)            # 中 兩讀 + 東 一讀
        self.assertEqual({x["字"] for x in d["項目"]}, {"中", "東"})

    def test_候選數參數(self):
        self.assertEqual(len(self._api("shi4", top=2)["項目"][0]["候選"]), 2)
        全部 = len(self._api("shi4", top=20)["項目"][0]["候選"])
        self.assertGreater(全部, 2)
        self.assertLessEqual(len(self._api("shi4", top=99)["項目"][0]["候選"]), 20)  # 服務端上限 20

    def test_錯誤輸入(self):
        d = self._api("@@@")
        self.assertFalse(d["ok"])
        self.assertIn("無法解析", d["error"])
        d = self._api(" ")
        self.assertFalse(d["ok"])

    def test_文本報告(self):
        狀態, 內容 = self._取("/api/text?" + urllib.parse.urlencode({"q": "東"}))
        self.assertEqual(狀態, 200)
        d = json.loads(內容.decode("utf-8"))
        self.assertTrue(d["ok"])
        self.assertIn("中古音反演", d["text"])
        self.assertIn("端一東平", d["text"])

    def test_路徑與越界(self):
        self.assertEqual(self._取("/nope.js")[0], 404)
        self.assertEqual(self._取("/../mc/position.py")[0], 404)


if __name__ == "__main__":
    unittest.main()

import json
import subprocess
import sys
import unittest
from pathlib import Path

根目錄 = Path(__file__).resolve().parent.parent


def 執行(*args):
    return subprocess.run(
        [sys.executable, "-m", "mc", *args],
        cwd=根目錄, capture_output=True, text=True, encoding="utf-8",
    )


class 命令列測試(unittest.TestCase):
    def test_漢字_json(self):
        p = 執行("中", "--json")
        self.assertEqual(p.returncode, 0, p.stderr)
        data = json.loads(p.stdout)
        self.assertIsInstance(data, list)          # 中 有兩讀
        self.assertEqual(data[0]["字"], "中")
        self.assertEqual(data[0]["候選"][0]["音韻地位"], "知三東平")
        for 欄 in ("聲母", "等", "呼", "韻系", "調", "重紐"):
            self.assertIn(欄, data[0]["候選"][0])
        self.assertIn("可信度", data[0])

    def test_音節_json(self):
        p = 執行("xue2", "--json")
        self.assertEqual(p.returncode, 0, p.stderr)
        data = json.loads(p.stdout)
        self.assertIsInstance(data, list)
        self.assertIsNone(data[0]["字"])
        self.assertEqual(data[0]["廣韻"], [])

    def test_文本報告(self):
        p = 執行("東", "-k", "3")
        self.assertEqual(p.returncode, 0, p.stderr)
        for 關鍵 in ("現代標準音拆解", "音變算子鏈", "候選中古音音素張量", "廣韻", "擬音", "可信度"):
            self.assertIn(關鍵, p.stdout)

    def test_非法輸入(self):
        p = 執行("qqq")
        self.assertNotEqual(p.returncode, 0)

    def test_無讀音之字(self):
        p = 執行("々")
        self.assertNotEqual(p.returncode, 0)


if __name__ == "__main__":
    unittest.main()

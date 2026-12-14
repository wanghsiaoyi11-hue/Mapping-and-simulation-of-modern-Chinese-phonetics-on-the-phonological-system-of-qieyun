import unittest
from pathlib import Path

from mc.recon import 擬音庫, 抽特徵, 系統

數據 = Path(__file__).resolve().parent.parent / "data"


class 擬音測試(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.庫 = 擬音庫.載入(數據 / "oracle.json")

    def test_三家齊備(self):
        音 = self.庫.擬音("端一東平")
        self.assertEqual(set(音), set(系統))
        for v in 音.values():
            self.assertNotIn("缺", v)

    def test_特徵抽取(self):
        f = 抽特徵("tuŋ")
        self.assertEqual(f["韻尾"], "ŋ")
        self.assertFalse(f["濁"])
        self.assertFalse(f["送氣"])
        self.assertTrue(抽特徵("dʱuŋ")["濁"])
        self.assertTrue(抽特徵("tuŋk")["韻尾"] == "k")
        self.assertEqual(抽特徵("tuwng")["韻尾"], "ŋ")   # 白一平 ng
        self.assertFalse(抽特徵("trjuwngH")["送氣"])      # 去聲記號不影響聲母特徵
        self.assertTrue(抽特徵("trhjuwng")["送氣"])

    def test_共識(self):
        東 = self.庫.共識("端一東平")
        self.assertEqual(東["共識度"], 1.0)
        # 匣母：王力 ɣ、白一平 h、潘悟雲 ɦ 三家皆爲濁
        self.assertTrue(self.庫.共識("匣開一唐平")["維度"]["濁"]["一致"])

    def test_缺項不拋錯(self):
        音 = self.庫.擬音("幫三B仙平")   # 廣韻無此小韻
        self.assertIn("缺", "".join(音.values()))
        self.assertEqual(self.庫.共識("幫三B仙平")["可比項"], 0)


if __name__ == "__main__":
    unittest.main()

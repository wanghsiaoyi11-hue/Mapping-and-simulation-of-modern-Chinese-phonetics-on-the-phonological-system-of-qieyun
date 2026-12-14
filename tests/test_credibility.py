import json
import unittest
from pathlib import Path

from mc.credibility import 評估, 取先驗
from mc.inverse import 反演索引
from mc.lexicon import 廣韻
from mc.pinyin import 拆解
from mc.recon import 擬音庫

數據 = Path(__file__).resolve().parent.parent / "data"


class 可信度測試(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.廣韻 = 廣韻.載入(數據 / "guangyun.csv")
        地位 = json.loads((數據 / "positions.json").read_text(encoding="utf-8"))
        cls.索引 = 反演索引(cls.廣韻, 地位)
        cls.擬音庫 = 擬音庫.載入(數據 / "oracle.json")

    def _評估(self, 字, 拼音):
        r = self.索引.查(拆解(拼音), 字=字)
        條 = self.廣韻.查字(字)
        共 = self.擬音庫.共識(r.最優.音韻地位)
        return 評估(r, 條, 共, None)

    def test_範圍與等級(self):
        e = self._評估("中", "zhong1")
        self.assertGreaterEqual(e.總分, 0.0)
        self.assertLessEqual(e.總分, 1.0)
        self.assertEqual(len(e.檢查點), 5)
        self.assertEqual(e.等級, "高")

    def test_有字證優於無字證(self):
        有 = self._評估("中", "zhong1").總分
        無 = 評估(self.索引.查(拆解("zhong1")), [], {}, None).總分
        self.assertGreater(有, 無)

    def test_取先驗(self):
        self.assertIsNone(取先驗(None, "平"))
        self.assertEqual(取先驗({"正演覆蓋率": {"按調": {"平": 0.83}}}, "平"), 0.83)


if __name__ == "__main__":
    unittest.main()

import json
import unittest
from pathlib import Path

from mc.inverse import 反演索引
from mc.lexicon import 廣韻
from mc.pinyin import 拆解

數據 = Path(__file__).resolve().parent.parent / "data"


class 反演測試(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.廣韻 = 廣韻.載入(數據 / "guangyun.csv")
        地位 = json.loads((數據 / "positions.json").read_text(encoding="utf-8"))
        cls.索引 = 反演索引(cls.廣韻, 地位)

    def test_字證優先(self):
        r = self.索引.查(拆解("zhong1"), 字="中")
        self.assertEqual(r.最優.音韻地位, "知三東平")
        self.assertGreater(r.最優.後驗, 0.9)

    def test_無字證仍可反演(self):
        r = self.索引.查(拆解("dong1"))
        self.assertTrue(r.候選)
        self.assertEqual(r.最優.音韻地位, "端一東平")
        self.assertEqual(len(r.候選), 2)  # 端一東平、透一東平

    def test_原像統計(self):
        r = self.索引.查(拆解("zhong1"), 字="中")
        self.assertIn("知", r.原像統計["母"])
        self.assertEqual(set(r.原像統計["攝"]), {"通"})
        self.assertEqual(sum(r.原像統計["母"].values()), len(r.候選))

    def test_後驗歸一(self):
        for s in ["zhong1", "xue2", "shi4", "guo2", "ren2"]:
            r = self.索引.查(拆解(s))
            if r.候選:
                self.assertAlmostEqual(sum(c.後驗 for c in r.候選), 1.0, places=6, msg=s)
                self.assertEqual(r.候選, sorted(r.候選, key=lambda c: -c.後驗))

    def test_候選與現代音一致(self):
        r = self.索引.查(拆解("xue2"), 字="學")
        for c in r.候選:
            from mc.operators import 推導現代音
            self.assertEqual(推導現代音(c.地位).音節, "xue2")

    def test_入聲也在索引中(self):
        r = self.索引.查(拆解("xue2"), 字="學")
        self.assertIn("匣二江入", [c.音韻地位 for c in r.候選])


if __name__ == "__main__":
    unittest.main()

import unittest

from mc.position import Position, 母_序, 韻_序, 韻_攝


class 音韻地位測試(unittest.TestCase):
    def test_解析與還原(self):
        for s in ["端一東平", "曉合三C虞平", "幫三A仙平", "匣開二江入", "日三B脂去"]:
            self.assertEqual(Position.parse(s).describe(), s)

    def test_非法描述(self):
        for s in ["端東平", "端一東", "X一東平", "端一X平"]:
            with self.assertRaises(ValueError):
                Position.parse(s)

    def test_派生屬性(self):
        p = Position.parse("匣開二江入")
        self.assertEqual(p.攝, "江")
        self.assertEqual(p.舒促, "入聲")
        p = Position.parse("知三東平")
        self.assertEqual(p.攝, "通")
        self.assertEqual(p.舒促, "舒聲")

    def test_術語(self):
        p = Position.parse("曉合三C虞平")
        self.assertTrue(p.屬於("合口"))
        self.assertTrue(p.屬於("三四等"))
        self.assertTrue(p.屬於("牙喉音"))
        self.assertTrue(p.屬於("遇攝"))
        self.assertTrue(p.屬於("C類"))
        self.assertTrue(p.屬於("清音"))
        self.assertTrue(p.屬於("非 開口"))
        self.assertFalse(p.屬於("開口"))
        self.assertFalse(p.屬於("(合口 或 灰魂韻) 非 虞文凡韻"))

    def test_表達式優先級(self):
        p = Position.parse("見開一歌平")
        self.assertTrue(p.屬於("合口 或 開口"))          # 或 分開兩個且組
        self.assertTrue(p.屬於("一等 非 合口"))
        self.assertFalse(p.屬於("一等 非 開口"))
        self.assertTrue(p.屬於("見母 或 溪母"))
        self.assertFalse(p.屬於("見母 溪母"))

    def test_陰陽聲韻(self):
        self.assertTrue(Position.parse("端一東平").屬於("陽聲韻"))
        self.assertTrue(Position.parse("明一模平").屬於("陰聲韻"))
        # 入聲另成一類，既不屬陰聲韻也不屬陽聲韻
        self.assertFalse(Position.parse("端一東入").屬於("陽聲韻"))
        self.assertFalse(Position.parse("端一東入").屬於("陰聲韻"))
        self.assertTrue(Position.parse("端一東入").屬於("入聲"))

    def test_聲調與濁上(self):
        self.assertTrue(Position.parse("並一東上").屬於("全濁"))
        self.assertTrue(Position.parse("明一東上").屬於("次濁"))
        self.assertTrue(Position.parse("端一東上").屬於("全清"))
        self.assertTrue(Position.parse("透一東上").屬於("次清"))

    def test_音類完整(self):
        self.assertEqual(len(母_序), 38)
        self.assertEqual(len(韻_序), 58)
        self.assertEqual(set(韻_攝), set(韻_序))


if __name__ == "__main__":
    unittest.main()

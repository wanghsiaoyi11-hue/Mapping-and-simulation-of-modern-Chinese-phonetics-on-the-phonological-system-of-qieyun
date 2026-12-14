import unittest

from mc.pinyin import 拆解, 音節


class 拼音測試(unittest.TestCase):
    def test_拆解(self):
        樣本 = {
            "zhōng": ("zh", "ueng", 1),
            "zhong1": ("zh", "ueng", 1),
            "wēng": ("", "ueng", 1),
            "wu2": ("", "u", 2),
            "yong3": ("", "iong", 3),
            "xue2": ("x", "üe", 2),
            "jun1": ("j", "ün", 1),
            "liu2": ("l", "iou", 2),
            "dui4": ("d", "uei", 4),
            "lun2": ("l", "uen", 2),
            "ér2": ("", "er", 2),
            "nü3": ("n", "ü", 3),
            "zi3": ("z", "i", 3),
        }
        for 輸入, 期望 in 樣本.items():
            got = 拆解(輸入)
            self.assertEqual((got.聲母, got.韻母, got.調), 期望, 輸入)

    def test_規範形(self):
        self.assertEqual(拆解("zhōng").帶調數字(), "zhong1")
        self.assertEqual(拆解("lüè4").帶調數字(), "lüe4")

    def test_四呼(self):
        self.assertEqual(拆解("zhong1").四呼, "合口呼")
        self.assertEqual(拆解("ji1").四呼, "齊齒呼")
        self.assertEqual(拆解("ju1").四呼, "撮口呼")
        self.assertEqual(拆解("ge1").四呼, "開口呼")

    def test_回拼(self):
        for s in ["zhong1", "xue2", "jun1", "wu2", "yong3", "er2", "nü3", "lüe4", "weng1"]:
            self.assertEqual(拆解(拆解(s).拼音()).帶調數字(), s)

    def test_非法(self):
        for s in ["", "zhuang5x", "xyz"]:
            with self.assertRaises(ValueError):
                拆解(s)


if __name__ == "__main__":
    unittest.main()

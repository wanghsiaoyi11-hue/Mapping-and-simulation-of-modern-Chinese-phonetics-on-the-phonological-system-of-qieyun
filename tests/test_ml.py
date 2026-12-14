import json
import unittest
from pathlib import Path

from mc.ml.dataset import _小韻分區, 建集, 詞表
from mc.ml.phonemes import 切分, 拼回

根 = Path(__file__).resolve().parent.parent
數據 = 根 / "data"


class 音素切分測試(unittest.TestCase):
    def test_全部擬音可切分(self):
        oracle = json.loads((數據 / "oracle.json").read_text(encoding="utf-8"))
        失敗 = []
        for 地位, 記錄 in oracle.items():
            try:
                槽 = 切分(記錄["wangli"])
            except ValueError as e:
                失敗.append((地位, str(e)))
                continue
            self.assertEqual(拼回(槽), 記錄["wangli"], 地位)
        self.assertEqual(失敗, [])

    def test_槽位樣本(self):
        槽 = 切分("ȶĭuŋ")
        self.assertEqual(槽["聲母"], "ȶ")
        self.assertEqual(槽["介音"], "ĭ")
        self.assertEqual(槽["韻腹"], "u")
        self.assertEqual(槽["韻尾"], "ŋ")
        self.assertEqual(切分("ɣiwen")["介音"], "iw")


class 數據集測試(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.樣本們, cls.統計 = 建集(數據)

    def test_規模與分區(self):
        self.assertGreater(len(self.樣本們), 20000)
        分區: dict[str, set] = {}
        for s in self.樣本們:
            分區.setdefault(_小韻分區(s.小韻), set()).add(s.小韻)
        self.assertEqual(分區["train"] & 分區["test"], set())
        self.assertEqual(分區["val"] & 分區["test"], set())

    def test_對齊與目標(self):
        精確 = sum(1 for s in self.樣本們 if s.對齊 == "精確")
        self.assertGreater(精確, 15000)
        s = next(x for x in self.樣本們 if x.字 == "東")
        self.assertEqual(s.目標["聲母"], "t")
        self.assertIn("yue", s.來源)

    def test_詞表(self):
        分區 = [s for s in self.樣本們 if _小韻分區(s.小韻) == "train"]
        詞 = 詞表(分區)
        for k in ("zh", "yue", "ja", "ko", "vi", "聲母", "介音", "韻腹", "韻尾", "調"):
            self.assertIn(k, 詞)
        self.assertIn("<unk>", 詞["yue"])


class 模型與預測測試(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            import torch  # noqa: F401
        except ImportError:  # pragma: no cover
            raise unittest.SkipTest("未安裝 torch")
        cls.模型路徑 = 根 / "models" / "mc_recon.pt"

    def test_前向形狀(self):
        import torch

        from mc.ml.model import 重建模型, 槽名

        模型 = 重建模型(64, {k: (5 if k != "調" else 4) for k in 槽名})
        詞 = torch.randint(1, 60, (3, 11))
        變 = torch.zeros(3, 11, dtype=torch.long)
        遮 = torch.ones(3, 11, dtype=torch.bool)
        存在 = torch.ones(3, 5)
        分布, 表徵 = 模型.前向(詞, 變, 遮, 存在)
        self.assertEqual(表徵.shape, (3, 192))
        for k in 槽名:
            self.assertEqual(分布[k].shape[0], 3)

    def test_預測輸出(self):
        if not self.模型路徑.exists():
            self.skipTest("尚未訓練模型")
        from mc.ml.predict import 重建器

        器 = 重建器(self.模型路徑)
        項 = 器.預測字("學")
        self.assertTrue(項)
        首 = 項[0]
        for k in ("音素", "槽位", "槽分布", "候選", "熵", "可信度", "變體歸因"):
            self.assertIn(k, 首)
        self.assertGreaterEqual(首["熵"], 0.0)
        self.assertLessEqual(首["熵"], 1.0)
        self.assertTrue(0.0 <= 首["候選"][0]["判別器"] <= 1.0)
        # 粵語保留了入聲韻尾，模型應傾向給出 -k/-p/-t 之一
        self.assertIn(首["槽位"]["韻尾"], ("k", "p", "t", ""))

    def test_音節預測(self):
        if not self.模型路徑.exists():
            self.skipTest("尚未訓練模型")
        from mc.ml.predict import 重建器

        器 = 重建器(self.模型路徑)
        it = 器.預測音節("dong1")
        self.assertIn("候選", it)
        self.assertEqual(it["使用變體"], ["zh"])

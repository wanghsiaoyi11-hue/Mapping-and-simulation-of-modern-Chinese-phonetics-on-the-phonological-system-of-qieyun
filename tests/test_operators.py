import json
import unittest
from pathlib import Path

from mc.operators import 推導現代音
from mc.position import Position

數據 = Path(__file__).resolve().parent.parent / "data"


class 算子鏈測試(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.oracle = json.loads((數據 / "oracle.json").read_text(encoding="utf-8"))

    def test_與上游推導方案逐條一致_除本地修正(self):
        """除下述本地修正外，3801 個音韻地位的正演結果須與上游 putonghua.js 完全一致。"""
        不一致 = []
        應修正 = set()
        for 地位, 記錄 in self.oracle.items():
            p = Position.parse(地位)
            實際 = 推導現代音(p).音節
            if 實際 != 記錄["putonghua"]:
                不一致.append((地位, 記錄["putonghua"], 實際))
            if p.母 == "見" and p.攝 == "通" and p.等 == "三" and p.聲 != "入":
                應修正.add(地位)
        self.assertEqual({x[0] for x in 不一致}, 應修正, f"非預期的偏差：{不一致[:5]}")
        for 地位, 上游, 本地 in 不一致:
            # 修正的方向：上游 jiong，本地 gong
            self.assertTrue(上游.startswith("jiong") and 本地 == "gong" + 上游[-1], (地位, 上游, 本地))

    def test_音變樣本(self):
        樣本 = {
            "端一東平": "dong1",
            "知三東平": "zhong1",
            "幫三C微平": "fei1",      # 輕唇化
            "並三C文平": "fen2",      # 全濁平聲送氣
            "並三C文去": "fen4",
            "見開四青平": "jing1",    # 見組細音顎化
            "精開三清平": "jing1",    # 精組細音顎化
            "章開三清平": "zheng1",   # 章組捲舌化
            "匣開二庚平": "heng2",    # 匣母清化歸曉
            "透一談上": "tan3",
            "從開一寒去": "zan4",
            "影開二麻去": "ya4",
            "見三C東平": "gong1",    # 本地修正：弓宮一系
            "見三C鍾平": "gong1",    # 恭龔
            "溪三C東平": "qiong1",   # 穹：溪母不受修正影響
            "來開一寒入": "la4",      # 入聲塞尾消失
            "心開一寒入": "sa1",      # 清入派陰平
        }
        for 地位, 期望 in 樣本.items():
            self.assertEqual(推導現代音(Position.parse(地位)).音節, 期望, 地位)

    def test_預調整(self):
        # 明母尤東韻已入一等，不再走微母化
        self.assertEqual(推導現代音(Position.parse("明三C東去")).音節, "meng4")
        # 云母通攝舒聲與匣母三等合流
        self.assertEqual(推導現代音(Position.parse("云三C東平")).音節, "xiong2")

    def test_軌跡(self):
        r = 推導現代音(Position.parse("端一東平"), 記錄軌跡=True)
        self.assertTrue(any("通攝" in t for t in r.軌跡))
        self.assertTrue(any("平聲" in t for t in r.軌跡))


if __name__ == "__main__":
    unittest.main()

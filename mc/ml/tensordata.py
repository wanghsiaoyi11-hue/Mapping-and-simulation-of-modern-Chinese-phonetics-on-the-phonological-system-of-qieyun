"""把樣本張量化：共享詞表 + 變體標記 + 序列表徵。"""
from __future__ import annotations

import torch
from torch.utils.data import Dataset

from .model import 槽名, 變體列表

特殊詞 = ("<pad>", "<unk>", "<空>", "<SEP>", "<缺>")


class 張量化:
    def __init__(self, 詞表: dict, 最大長度: int = 96):
        # 各變體共用同一張詞表（並集），以利跨語源共享子串模式
        共享 = set()
        for 名 in 變體列表:
            共享.update(詞表[名])
        self.詞 = [t for t in 特殊詞] + [t for t in sorted(共享) if t not in 特殊詞]
        self.詞序 = {t: i for i, t in enumerate(self.詞)}
        self.槽表 = {k: 詞表[k] for k in 槽名}
        self.槽序 = {k: {v: i for i, v in enumerate(self.槽表[k])} for k in 槽名}
        self.變體序 = {v: i for i, v in enumerate(變體列表)}
        self.最大長度 = 最大長度

    def 編碼(self, 樣本, 啟用變體: set[str] | None = None):
        詞id, 變體id = [], []
        缺 = self.詞序["<缺>"]
        分隔 = self.詞序["<SEP>"]
        for 名 in 變體列表:
            變 = self.變體序[名]
            詞id.append(缺)
            變體id.append(變)
            if 啟用變體 is not None and 名 not in 啟用變體:
                continue
            for i, 序列 in enumerate(樣本.來源.get(名, [])):
                if i:
                    詞id.append(分隔)
                    變體id.append(變)
                for t in 序列:
                    詞id.append(self.詞序.get(t, self.詞序["<unk>"]))
                    變體id.append(變)
        詞id = 詞id[: self.最大長度]
        變體id = 變體id[: self.最大長度]
        存在 = [1.0 if (名 in 樣本.來源 and (啟用變體 is None or 名 in 啟用變體)) else 0.0 for 名 in 變體列表]
        目標 = [self.槽序[k][樣本.目標[k]] for k in 槽名]
        return 詞id, 變體id, 存在, 目標

    def 槽id(self, 槽: dict[str, int]) -> dict[str, torch.Tensor]:
        return {k: torch.tensor([槽[k]]) for k in 槽名}


class 樣本集(Dataset):
    def __init__(self, 樣本們, 張量: 張量化, 啟用變體: set[str] | None = None):
        self.樣本們 = 樣本們
        self.張量 = 張量
        self.啟用變體 = 啟用變體

    def __len__(self):
        return len(self.樣本們)

    def __getitem__(self, i):
        詞id, 變體id, 存在, 目標 = self.張量.編碼(self.樣本們[i], self.啟用變體)
        return 詞id, 變體id, 存在, 目標


def 批處理(batch):
    長 = max(len(b[0]) for b in batch)
    詞 = torch.zeros((len(batch), 長), dtype=torch.long)
    變 = torch.zeros((len(batch), 長), dtype=torch.long)
    遮 = torch.zeros((len(batch), 長), dtype=torch.bool)
    for i, (詞id, 變體id, _, _) in enumerate(batch):
        詞[i, : len(詞id)] = torch.tensor(詞id)
        變[i, : len(變體id)] = torch.tensor(變體id)
        遮[i, : len(詞id)] = True
    存在 = torch.tensor([b[2] for b in batch], dtype=torch.float)
    目標 = {k: torch.tensor([b[3][j] for b in batch]) for j, k in enumerate(槽名)}
    return 詞, 變, 遮, 存在, 目標

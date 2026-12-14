"""重建模型：多語源反映式序列 → 中古音音素槽位分布 + 重建可信度判別器。

生成器給出每個音素槽位的分布（可枚舉出候選重建），
判別器（critic）學會區分「真實擬音」與「擾動後的重建」，其輸出即該重建的可能性分數。
"""
from __future__ import annotations

import itertools
import math

import torch
import torch.nn as nn

槽名 = ("聲母", "介音", "韻腹", "韻尾", "調")
變體列表 = ("zh", "yue", "ja", "ko", "vi")
槽嵌入維 = 16


class 重建模型(nn.Module):
    def __init__(self, 詞表大小: int, 槽表大小: dict[str, int], 維度: int = 64, 隱層: int = 128,
                 槽嵌入維度: int = 槽嵌入維, 丟棄: float = 0.2):
        super().__init__()
        self.詞嵌入 = nn.Embedding(詞表大小, 維度, padding_idx=0)
        self.變體嵌入 = nn.Embedding(len(變體列表), 維度)
        self.循環 = nn.GRU(維度, 隱層, num_layers=1, batch_first=True, bidirectional=True)
        # 輸入 = 遮罩平均池化 + 遮罩最大池化（各 2×隱層）+ 變體存在向量
        self.共享 = nn.Sequential(nn.Linear(4 * 隱層 + len(變體列表), 192), nn.ReLU(), nn.Dropout(丟棄))
        self.頭 = nn.ModuleDict({k: nn.Linear(192, n) for k, n in 槽表大小.items()})
        self.槽嵌入 = nn.ModuleDict({k: nn.Embedding(n, 槽嵌入維度) for k, n in 槽表大小.items()})
        self.評判 = nn.Sequential(
            nn.Linear(192 + len(槽名) * 槽嵌入維度, 128), nn.ReLU(), nn.Dropout(丟棄), nn.Linear(128, 1))

    def 編碼(self, 詞id: torch.Tensor, 變體id: torch.Tensor, 遮罩: torch.Tensor, 存在: torch.Tensor):
        詞 = self.詞嵌入(詞id) + self.變體嵌入(變體id)
        輸出, _ = self.循環(詞)
        權 = 遮罩.unsqueeze(-1).float()
        平均 = (輸出 * 權).sum(1) / 權.sum(1).clamp(min=1.0)
        最大 = (輸出 + (權 - 1.0) * 1e4).max(1).values
        return self.共享(torch.cat([平均, 最大, 存在.float()], dim=-1))

    def 前向(self, 詞id, 變體id, 遮罩, 存在):
        表徵 = self.編碼(詞id, 變體id, 遮罩, 存在)
        分布 = {k: self.頭[k](表徵) for k in 槽名}
        return 分布, 表徵

    def 評分(self, 表徵: torch.Tensor, 槽id: dict[str, torch.Tensor]) -> torch.Tensor:
        嵌入 = torch.cat([self.槽嵌入[k](槽id[k]) for k in 槽名], dim=-1)
        return self.評判(torch.cat([表徵, 嵌入], dim=-1)).squeeze(-1)


def 組合打分(模型: 重建模型, 表徵: torch.Tensor, 分布: dict[str, torch.Tensor],
             各槽id: dict[str, torch.Tensor], 權重: float = 1.0) -> torch.Tensor:
    """候選重建的對數後驗：Σ log P(槽) + 權重 × 判別器 logit。"""
    對數後驗 = sum(torch.log_softmax(分布[k], -1).gather(1, 各槽id[k].unsqueeze(-1)).squeeze(-1) for k in 槽名)
    return 對數後驗 + 權重 * 模型.評分(表徵, 各槽id)


def 標準化熵(分布: dict[str, torch.Tensor]) -> torch.Tensor:
    """各槽位歸一化熵的平均：0 = 完全確定，1 = 均勻分布。"""
    值 = []
    for k in 槽名:
        p = torch.softmax(分布[k], -1)
        ent = -(p * torch.log(p.clamp(min=1e-9))).sum(-1)
        值.append(ent / math.log(p.shape[-1]))
    return torch.stack(值, -1).mean(-1)

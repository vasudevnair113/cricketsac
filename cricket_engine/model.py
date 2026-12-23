"""Shared categorical embeddings and three probabilistic output heads."""
import numpy as np
import torch
from torch import nn
from .data import CATEGORICAL, N_JOINT


class ShotNetwork(nn.Module):
    def __init__(self, encoder):
        super().__init__()
        sizes = [len(encoder.vocabs[c]) + 1 for c in encoder.categorical]
        dims = [min(24, max(3, int(s ** .5))) for s in sizes]
        self.embeddings = nn.ModuleList([nn.Embedding(s, d, padding_idx=0) for s,d in zip(sizes,dims)])
        self.body = nn.Sequential(nn.Linear(sum(dims) + 4, 128), nn.ReLU(), nn.Dropout(.15),
                                  nn.Linear(128, 96), nn.ReLU())
        self.heads = nn.ModuleDict({'joint': nn.Linear(96, N_JOINT),
                                   'shot': nn.Linear(96, len(encoder.shots)), 'wicket': nn.Linear(96, 2)})

    def forward(self, cats, nums):
        if self.training:
            # Teach a pooled fallback for players / conditions absent from training.
            cats = cats.masked_fill(torch.rand_like(cats, dtype=torch.float32) < .08, 0)
        h = self.body(torch.cat([emb(cats[:,i]) for i,emb in enumerate(self.embeddings)] + [nums], dim=1))
        return {k: head(h) for k,head in self.heads.items()}


def probabilities(model, encoded, temperatures=None):
    model.eval()
    cats, nums = encoded
    chunks = {k: [] for k in model.heads}
    with torch.no_grad():
        for start in range(0, len(cats), 4096):
            out = model(torch.from_numpy(cats[start:start+4096]), torch.from_numpy(nums[start:start+4096]))
            for k, v in out.items():
                chunks[k].append(torch.softmax(v / (temperatures or {}).get(k, 1.), -1).numpy())
    return {k: np.concatenate(v) for k,v in chunks.items()}

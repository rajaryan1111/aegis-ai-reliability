"""Offline detector and graph-ranking comparisons. Inference has no gold-file argument."""

import time

import numpy as np
import torch
from torch import nn

from aegis.benchmark import choose
from research.experiments.p7.fixtures import batch


def scaling(x):
    normal = x[:, :17].reshape(-1, 3)
    center = np.median(normal, axis=0)
    return center, np.maximum(
        1.4826 * np.median(abs(normal - center), axis=0),
        np.array([1, 0.001, 1], dtype=np.float32),
    )


def labels(targets):
    y = np.zeros((len(targets), 26, 6), dtype=bool)
    for i, target in enumerate(targets):
        y[i, 14:18, target] = True
    return y


class Temporal(nn.Module):
    def __init__(self, name):
        super().__init__()
        self.name = name
        if name == "mlp":
            self.layer = nn.Linear(12, 8)
        elif name == "cnn":
            self.layer = nn.Conv1d(3, 8, 2)
        elif name == "attention":
            self.project = nn.Linear(3, 8)
            self.position = nn.Parameter(torch.zeros(4, 8))
            self.layer = nn.MultiheadAttention(8, 1, batch_first=True)
        else:
            cls = {"gru": nn.GRU, "order_gru": nn.GRU, "lstm": nn.LSTM, "rnn": nn.RNN}[
                name
            ]
            self.layer = cls(3, 8, batch_first=True)
        self.decode = nn.Linear(8, 3)

    def forward(self, x):
        if self.name == "mlp":
            z = self.layer(x.flatten(1)).relu()
        elif self.name == "cnn":
            z = self.layer(x.transpose(1, 2)).relu().mean(-1)
        elif self.name == "attention":
            seq = self.project(x) + self.position
            z = self.layer(seq[:, -1:], seq, seq, need_weights=False)[0][:, 0]
        else:
            if self.name == "order_gru":
                hist = x[:, :3]
                hist = torch.where((x[:, -1:, 0:1] > 0), hist.flip(1), hist)
                x = torch.cat((hist, x[:, -1:]), dim=1)
            z = self.layer(x)[0][:, -1]
        return self.decode(z)


def train_steps(model, loss, validate, n, seed):
    params = sum(v.numel() for v in model.parameters())
    if params > 1024:
        raise ValueError("parameter budget exceeded")
    opt = torch.optim.Adam(model.parameters(), lr=0.001)
    generator = torch.Generator().manual_seed(seed)
    start = time.perf_counter()
    curve = []
    for step in range(1, 49):
        idx = torch.randint(n, (32,), generator=generator)
        opt.zero_grad()
        loss(idx).backward()
        opt.step()
        if step in (12, 24, 48):
            with torch.no_grad():
                curve.append([step, float(validate()), time.perf_counter() - start])
    model.eval()
    return {"curve": curve, "parameters": params}


def temporal(data, arm, seed):
    train = batch(data, "train", "x")
    center, scale = scaling(train)

    def seq(x):
        return (
            torch.from_numpy((x - center) / scale)
            .unfold(1, 4, 1)
            .permute(0, 1, 2, 4, 3)
            .contiguous()
        )

    tr = seq(train)[:, :14].reshape(-1, 4, 3)
    val = seq(batch(data, "val", "x"))
    valid = val[:, :14].reshape(-1, 4, 3)
    info = {"parameters": 0, "curve": []}
    t = time.perf_counter()
    if arm in ("robust", "mask"):

        def static_score(x):
            return x[:, -1].abs().amax(1) if arm == "robust" else torch.zeros(len(x))

        score = static_score
    elif arm == "pca":
        flat = tr.flatten(1)
        mean = flat.mean(0)
        v = torch.linalg.svd(flat - mean, full_matrices=False).Vh[:2]
        info["parameters"] = mean.numel() + v.numel()

        def pca_score(x):
            a = x.flatten(1) - mean
            return (a - (a @ v.T) @ v)[:, -3:].square().mean(1)

        score = pca_score
    else:
        model = Temporal(arm)

        def error(x):
            return (model(x) - x[:, -1]).square().mean(1)

        info = train_steps(
            model,
            lambda ids: error(tr[ids]).mean(),
            lambda: error(valid).mean(),
            len(tr),
            seed,
        )
        score = error
    info["fit_seconds"] = time.perf_counter() - t
    with torch.no_grad():

        def scores(x):
            return score(x.reshape(-1, 4, 3)).reshape(x.shape[:3]).numpy()

        threshold, _ = choose(scores(val), labels(batch(data, "val", "y")))
        test = seq(batch(data, "test", "x"))
        start = time.perf_counter()
        flags = (scores(test) > np.float64(threshold)).tolist()
        info.update(
            inference_seconds=time.perf_counter() - start,
            threshold=threshold,
            flags=flags,
        )
    return info


class NodeRanker(nn.Module):
    def __init__(self):
        super().__init__()
        self.node = nn.Sequential(nn.Linear(6, 8), nn.ReLU(), nn.Linear(8, 1))

    def forward(self, x, g):
        incoming = g.transpose(1, 2)
        messages = (incoming @ x) / incoming.sum(-1, keepdim=True).clamp_min(1)
        return self.node(torch.cat((x, messages), dim=-1)).squeeze(-1)


def edges(data, split, arm):
    g = torch.from_numpy(batch(data, split, "s" if arm == "shuffled" else "g"))
    if arm == "identity":
        return torch.eye(6).expand_as(g)
    return torch.zeros_like(g) if arm == "none" else g


def topology(data, arm, seed):
    train = batch(data, "train", "x")
    _, scale = scaling(train)
    target = torch.from_numpy(batch(data, "train", "y"))
    vt = torch.from_numpy(batch(data, "val", "y"))

    def features(split):
        x = train if split == "train" else batch(data, split, "x")
        return torch.from_numpy((x[:, 20 if split == "train" else 1] - x[:, 0]) / scale)

    x = features("train")
    v = features("val")
    t = time.perf_counter()
    info = {"parameters": 0, "curve": []}
    model = NodeRanker()
    name = nn.Linear(6, 1)
    slots = torch.eye(6)
    prior = target.bincount(minlength=6).float()
    ce = nn.functional.cross_entropy
    if arm in ("true", "none", "identity", "shuffled"):
        g = edges(data, "train", arm)
        gv = edges(data, "val", arm)
        info = train_steps(
            model,
            lambda i: ce(model(x[i], g[i]), target[i]),
            lambda: ce(model(v, gv), vt),
            len(x),
            seed,
        )
    elif arm == "name":

        def name_loss(y):
            return ce(name(slots).T.expand(len(y), 6), y)

        info = train_steps(
            name, lambda i: name_loss(target[i]), lambda: name_loss(vt), len(x), seed
        )
    info["fit_seconds"] = time.perf_counter() - t

    def run(split):
        x = features(split)
        g = edges(data, split, arm)
        if arm == "prior":
            scores = prior.expand(len(x), 6)
        elif arm == "name":
            scores = name(slots).T.expand(len(x), 6)
        elif arm == "deviation":
            scores = x.abs().amax(-1)
        else:
            scores = model(x, g)
            rename = [3, 0, 5, 1, 4, 2]
            if not torch.allclose(
                model(x[:, rename], g[:, rename][:, :, rename]),
                scores[:, rename],
                atol=1e-6,
            ):
                raise ValueError("masked service relabeling changed scores")

        def rank(s):
            return torch.argsort(s, descending=True, stable=True).tolist()

        ranks = {"primary": rank(scores)}
        if arm == "true":
            for a in ("none", "shuffled"):
                ranks[a] = rank(model(x, edges(data, split, a)))
        return ranks

    with torch.no_grad():
        start = time.perf_counter()
        ranks = {s: run(s) for s in ("test", "transfer")}
        info.update(inference_seconds=time.perf_counter() - start, ranks=ranks)
    return info

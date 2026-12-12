"""Evaluator-only, matched incident-level comparisons from sealed predictions."""

import numpy as np

from aegis.benchmark import outcomes
from research.experiments.p7.arms import labels
from research.experiments.p7.design import SEEDS, TEMPORAL, TOPOLOGY
from research.experiments.p7.fixtures import batch


def contrast(left, right, strata):
    delta = (np.asarray(left) - np.asarray(right)).mean(axis=0)
    rng = np.random.default_rng(17)
    groups = [delta[np.asarray(strata) == s] for s in sorted(set(strata))]
    draws = sum(
        rng.choice(g, (10000, len(g)), replace=True).sum(1) for g in groups
    ) / len(delta)
    return {
        "incidents": len(delta),
        "micro": float(delta.mean()),
        "macro": float(np.mean([g.mean() for g in groups])),
        "per_system": {
            s: float(g.mean()) for s, g in zip(sorted(set(strata)), groups, strict=True)
        },
        "ci95": np.quantile(draws, [0.025, 0.975]).tolist(),
    }


def score(study, gold, records):
    arms = TEMPORAL if study == "temporal" else TOPOLOGY
    if set(records) != set(arms):
        raise ValueError("missing or unexpected arm")
    summary = {}
    hits = {}
    splits = ("test",) if study == "temporal" else ("test", "transfer")
    for arm in arms:
        record = records[arm]
        ok = record["status"] == "completed"
        if ok and set(record["seeds"]) != {str(s) for s in SEEDS}:
            raise ValueError("incomplete seed roster")
        summary[arm] = {
            "status": record["status"],
            "peak_bytes": record["peak_bytes"],
            "seeds": {},
        }
        hits[arm] = {split: [] for split in splits}
        for seed in SEEDS:
            row = record["seeds"][str(seed)] if ok else {}
            metrics = {}
            for split in splits:
                target = batch(gold, split, "y")
                n = len(target)
                if not ok:
                    hit = np.zeros(n, dtype=bool)
                    metrics[split] = {"eligible": n, "failed": n, "hits": 0}
                elif study == "temporal":
                    truth = labels(target)
                    flags = np.asarray(row["flags"])
                    if flags.shape != truth.shape or flags.dtype != bool:
                        raise ValueError("invalid detector flags")
                    metrics[split] = outcomes(flags, truth, 0.5)
                    hit = (flags & truth).any(axis=(1, 2))
                    metrics[split]["per_system"] = {
                        str(s): outcomes(flags[part], truth[part], 0.5)
                        for s, part in enumerate(np.array_split(np.arange(n), 2))
                    }
                else:
                    for control, ranks in row["ranks"][split].items():
                        r = np.asarray(ranks)
                        if r.shape != (n, 6) or not np.array_equal(
                            np.sort(r, axis=1), np.tile(np.arange(6), (n, 1))
                        ):
                            raise ValueError("invalid complete ranking")
                        rank = (r == target[:, None]).argmax(axis=1) + 1
                        metrics.setdefault(split, {})[control] = {
                            "eligible": n,
                            "top1": float((rank == 1).mean()),
                            "mrr": float((1 / rank).mean()),
                        }
                    hit = np.asarray(row["ranks"][split]["primary"])[:, 0] == target
                hits[arm][split].append(hit.astype(int).tolist())
            summary[arm]["seeds"][str(seed)] = {
                **{k: v for k, v in row.items() if k not in ("flags", "ranks")},
                **metrics,
            }
    left, right, split = (
        ("gru", "mlp", "test") if study == "temporal" else ("true", "none", "transfer")
    )
    strata = [
        k.split("_")[1].split("-")[0]
        for k in sorted(gold)
        if k.startswith(split + "_") and k.endswith("_y")
    ]
    return {
        "arms": summary,
        "primary": contrast(hits[left][split], hits[right][split], strata),
    }

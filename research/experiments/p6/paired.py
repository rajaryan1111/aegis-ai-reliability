"""Prespecified common-cohort G minus D incident top-1 scoring and grouped CI.

Input is evaluator-only, after predictions have been frozen. The roster includes
every eligible incident once. Each arm supplies a ranking or explicit failure.
"""

import random
from collections import defaultdict
from statistics import fmean, quantiles


def paired(roster, predictions):
    cases = {c["id"]: c for c in roster}
    if not cases or len(cases) != len(roster) or set(predictions) != set("DEFG"):
        raise ValueError("unique nonempty roster and all diagnosis arms required")
    for c in roster:
        candidates = c["candidates"]
        if (
            not c["group"]
            or not c["system"]
            or not candidates
            or len(set(candidates)) != len(candidates)
            or c["truth"] not in candidates
        ):
            raise ValueError("invalid case, group or candidate universe")
    scores = {}
    arms = {}
    for arm, rows in predictions.items():
        hits = {}
        ranks = []
        statuses = defaultdict(int)
        for row in rows:
            case = row["id"]
            if case not in cases or case in hits:
                raise ValueError("unexpected or duplicate result")
            c = cases[case]
            status, ranking = row["status"], row["ranking"]
            if not isinstance(ranking, list) or status not in {
                "ranked",
                "failed",
                "abstained",
                "timeout",
            }:
                raise ValueError("unregistered outcome")
            if status == "ranked":
                if set(ranking) != set(c["candidates"]) or len(ranking) != len(
                    c["candidates"]
                ):
                    raise ValueError("rank the complete frozen candidate universe")
                rank = ranking.index(c["truth"]) + 1
            else:
                if ranking:
                    raise ValueError("failure with predictions")
                rank = None
            hits[case] = int(rank == 1)
            ranks.append(rank)
            statuses[status] += 1
        if hits.keys() != cases.keys():
            raise ValueError("missing outcome; record failures explicitly")
        accuracy = [
            sum(rank is not None and rank <= k for rank in ranks) / len(ranks)
            for k in range(1, 6)
        ]
        scores[arm] = hits
        arms[arm] = {
            "eligible": len(ranks),
            "outcomes": dict(statuses),
            "top1_hits": sum(hits.values()),
            "ac1": accuracy[0],
            "ac3": accuracy[2],
            "ac5": accuracy[4],
            "avg5": fmean(accuracy),
            "mrr": fmean(1 / r if r is not None else 0 for r in ranks),
        }
    systems = defaultdict(lambda: defaultdict(list))
    for key, c in sorted(cases.items()):
        systems[c["system"]][c["group"]].append(scores["G"][key] - scores["D"][key])
    groups = {
        sys: [(sum(v), len(v)) for _, v in sorted(mapping.items())]
        for sys, mapping in sorted(systems.items())
    }
    system_delta = {
        sys: sum(a for a, _ in pairs) / sum(b for _, b in pairs)
        for sys, pairs in groups.items()
    }
    interval = None
    if all(len(pairs) >= 2 for pairs in groups.values()):
        rng = random.Random(17)
        values = []
        for _ in range(10000):
            total = count = 0
            for pairs in groups.values():
                for _ in pairs:
                    numerator, denominator = rng.choice(pairs)
                    total += numerator
                    count += denominator
            values.append(total / count)
        interval = [quantiles(values, n=40, method="inclusive")[i] for i in (0, 38)]
    return {
        "arms": arms,
        "paired_incidents": len(cases),
        "groups_per_system": {k: len(v) for k, v in groups.items()},
        "per_system_delta": system_delta,
        "macro_delta": fmean(system_delta.values()),
        "micro_delta": (sum(scores["G"].values()) - sum(scores["D"].values()))
        / len(cases),
        "group_bootstrap_95pct_micro": interval,
    }

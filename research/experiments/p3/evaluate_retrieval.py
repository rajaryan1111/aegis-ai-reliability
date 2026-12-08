"""Score the scoped native BM25 retriever after independent grades are frozen."""

import argparse
import hashlib
import json
import math
import os
from pathlib import Path
from statistics import fmean
from uuid import UUID

from aegis.read_tools import CORPUS_SHA256, scoped_reviewed_passages
from aegis.retrieval import lexical
from aegis.store import FoundationStore
from research.experiments.p3 import freeze_grades as intake


def dcg(grades: list[int]) -> float:
    return sum(
        (2**grade - 1) / math.log2(rank + 1) for rank, grade in enumerate(grades[:5], 1)
    )


def metrics(grades: dict[str, dict[str, int]], rankings: dict[str, list[str]]) -> dict:
    recall1 = []
    recall5 = []
    reciprocal = []
    normalized = []
    counts = {}
    empty = abstained = 0
    for qid, judgments in grades.items():
        order = rankings[qid]
        relevant = sum(g > 0 for g in judgments.values())
        gains = [judgments[key] for key in order]
        hits1 = sum(g > 0 for g in gains[:1])
        hits5 = sum(g > 0 for g in gains[:5])
        first = next((rank for rank, g in enumerate(gains, 1) if g > 0), None)
        ideal = dcg(sorted(judgments.values(), reverse=True))
        observed = dcg(gains)
        counts[qid] = {
            "relevant": relevant,
            "retrieved": len(order),
            "hits_at_1": hits1,
            "hits_at_5": hits5,
            "first_relevant_rank": first,
            "dcg_at_5": observed,
            "ideal_dcg_at_5": ideal,
        }
        if relevant:
            recall1.append(hits1 / relevant)
            recall5.append(hits5 / relevant)
            reciprocal.append(1 / first if first else 0)
            normalized.append(observed / ideal)
        else:
            empty += 1
            abstained += not order
    return {
        "positive_queries": len(reciprocal),
        "recall_at_1": fmean(recall1) if recall1 else None,
        "recall_at_5": fmean(recall5) if recall5 else None,
        "mrr": fmean(reciprocal) if reciprocal else None,
        "ndcg_at_5": fmean(normalized) if normalized else None,
        "empty_relevance": {
            "queries": empty,
            "abstained": abstained,
            "rate": abstained / empty if empty else None,
        },
        "counts": counts,
    }


def evaluate(
    store: FoundationStore, incident: UUID, directory: Path, digest: str
) -> dict:
    if store.can_ingest():
        raise ValueError("reader_required")
    template = intake.template_rows()
    submitted = intake.frozen_rows(directory, digest, template)
    queries = {r[0]: r[1] for r in template}
    candidates = {r[2] for r in template}
    pool = scoped_reviewed_passages(store, incident)
    if (
        len(pool) != len(candidates)
        or {p["content_sha256"] for p in pool.values()} != candidates
    ):
        raise ValueError("corpus_mismatch")
    # Rank only the authorized snapshot and the ungraded template text.
    rankings = {
        qid: [
            pool[key]["content_sha256"] for key in lexical(list(pool.values()), query)
        ]
        for qid, query in queries.items()
    }
    if scoped_reviewed_passages(store, incident) != pool:
        raise ValueError("corpus_changed")
    grades: dict[str, dict[str, int]] = {qid: {} for qid in queries}
    for qid, _, key, _, grade in submitted:
        grades[qid][key] = int(grade)
    result = {
        "profile": "scoped-bm25-v1",
        "incident_id": str(incident),
        "template_sha256": intake.TEMPLATE_SHA256,
        "grades_sha256": digest,
        "corpus_sha256": CORPUS_SHA256,
        "queries": rankings,
        "metrics": metrics(grades, rankings),
    }
    result["result_sha256"] = hashlib.sha256(
        json.dumps(
            result, sort_keys=True, separators=(",", ":"), allow_nan=False
        ).encode()
    ).hexdigest()
    return result


def main():
    from aegis.investigation import local_socket_dsn

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("incident", type=UUID)
    parser.add_argument("private_directory", type=Path)
    parser.add_argument("grades_sha256")
    args = parser.parse_args()
    store = FoundationStore(local_socket_dsn(os.environ["AEGIS_RUN_DSN"]))
    print(
        json.dumps(
            evaluate(store, args.incident, args.private_directory, args.grades_sha256),
            allow_nan=False,
        )
    )


if __name__ == "__main__":
    main()

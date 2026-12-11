"""Score scoped retrieval after independent grades are frozen."""

import argparse
import hashlib
import json
import math
import os
import subprocess
from pathlib import Path
from statistics import fmean
from tempfile import gettempdir
from time import perf_counter_ns
from uuid import UUID

from aegis.read_tools import CORPUS_SHA256, scoped_reviewed_passages
from aegis.retrieval import fuse, lexical, vector_literal
from aegis.store import FoundationStore
from research.experiments.p3 import encode_pilot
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


def study_vectors(python: Path, snapshot: Path, texts: list[str]) -> list[list[float]]:
    proc = subprocess.run(
        [
            python.absolute(),
            "-I",
            encode_pilot.__file__,
            snapshot.absolute(),
            "--study-batch",
        ],
        input=json.dumps(texts).encode(),
        stdout=subprocess.PIPE,
        env={
            "PATH": os.defpath,
            "TMPDIR": gettempdir(),
            "OMP_NUM_THREADS": "1",
            "TOKENIZERS_PARALLELISM": "false",
        },
        check=True,
        timeout=90,
    )
    payload = json.loads(proc.stdout)
    vectors = payload["vectors"]
    if (
        payload["model_sha256"]
        != encode_pilot.MODEL_FILES["model.safetensors"]["sha256"]
        or not isinstance(vectors, list)
        or len(vectors) != len(texts)
    ):
        raise ValueError("encoder_mismatch")
    for vector in vectors:
        vector_literal(vector)
    return vectors


def evaluate(
    store: FoundationStore,
    incident: UUID,
    directory: Path,
    digest: str,
    *,
    compare: tuple[Path, Path] | None = None,
    durations_ns: dict[str, int] | None = None,
) -> dict:
    if store.can_ingest():
        raise ValueError("reader_required")
    template = intake.template_rows()
    submitted = intake.frozen_rows(directory, digest, template)
    queries = {r[0]: r[1] for r in template}
    candidates = {r[2] for r in template}
    pool = scoped_reviewed_passages(store, incident, registered=True)
    if (
        len(pool) != len(candidates)
        or {p["content_sha256"] for p in pool.values()} != candidates
    ):
        raise ValueError("corpus_mismatch")
    # Rank only the authorized snapshot and the ungraded template text.
    start = perf_counter_ns()
    words = {qid: lexical(list(pool.values()), query) for qid, query in queries.items()}
    after_bm25 = perf_counter_ns()
    if durations_ns is not None:
        durations_ns["bm25_batch"] = after_bm25 - start
    arms = {"bm25": words}
    keys = sorted(pool)
    if compare:
        before_encode = perf_counter_ns()
        vectors = study_vectors(
            *compare, [pool[k]["body"] for k in keys] + list(queries.values())
        )
        after_encode = perf_counter_ns()
        docs = dict(zip(keys, vectors[: len(keys)], strict=True))
        norms = {key: math.hypot(*vec) for key, vec in docs.items()}
        dense = {}
        for qid, vec in zip(queries, vectors[len(keys) :], strict=True):
            # The query norm is constant across documents for this ordering.
            dense[qid] = sorted(
                keys, key=lambda k: (-math.sumprod(vec, docs[k]) / norms[k], k)
            )
        after_cosine = perf_counter_ns()
        arms.update(
            dense=dense, fusion={qid: fuse(words[qid], dense[qid]) for qid in queries}
        )
        if durations_ns is not None:
            durations_ns.update(
                encoding_batch=after_encode - before_encode,
                cosine_batch=after_cosine - after_encode,
                fusion_batch=perf_counter_ns() - after_cosine,
            )
    grades: dict[str, dict[str, int]] = {qid: {} for qid in queries}
    for qid, _, key, _, grade in submitted:
        grades[qid][key] = int(grade)
    result: dict = {
        "profile": "scoped-exact-comparison-v1" if compare else "scoped-bm25-v1",
        "incident_id": str(incident),
        "template_sha256": intake.TEMPLATE_SHA256,
        "grades_sha256": digest,
        "corpus_sha256": CORPUS_SHA256,
        "passage_sha256_by_uuid_order": [pool[k]["content_sha256"] for k in keys],
    }
    reports = {}
    for name, orders in arms.items():
        rankings = {
            qid: [pool[key]["content_sha256"] for key in order]
            for qid, order in orders.items()
        }
        reports[name] = {"queries": rankings, "metrics": metrics(grades, rankings)}
    if compare:
        result.update(
            arms=reports,
            model_revision=encode_pilot.REVISION,
            model_sha256=encode_pilot.MODEL_FILES["model.safetensors"]["sha256"],
        )
    else:
        result.update(reports["bm25"])
    result["result_sha256"] = hashlib.sha256(
        json.dumps(
            result, sort_keys=True, separators=(",", ":"), allow_nan=False
        ).encode()
    ).hexdigest()
    if scoped_reviewed_passages(store, incident, registered=True) != pool:
        raise ValueError("corpus_changed")
    return result


def main():
    from aegis.investigation import local_socket_dsn

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("incident", type=UUID)
    parser.add_argument("private_directory", type=Path)
    parser.add_argument("grades_sha256")
    parser.add_argument(
        "--compare", type=Path, nargs=2, metavar=("ENCODER_PYTHON", "SNAPSHOT")
    )
    args = parser.parse_args()
    store = FoundationStore(local_socket_dsn(os.environ["AEGIS_RUN_DSN"]))
    print(
        json.dumps(
            evaluate(
                store,
                args.incident,
                args.private_directory,
                args.grades_sha256,
                compare=tuple(args.compare) if args.compare else None,
            ),
            allow_nan=False,
        )
    )


if __name__ == "__main__":
    main()

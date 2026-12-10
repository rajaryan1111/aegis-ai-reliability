"""Approved external SciFact study. Run prepare, encode, rank, then score."""

import argparse
import hashlib
import json
import math
import os
import resource
import subprocess
import sys
import tarfile
import time
from collections import Counter, defaultdict
from itertools import combinations
from pathlib import Path
from shutil import disk_usage
from statistics import fmean
from uuid import UUID

from research.experiments.p3 import encode_pilot

ARCHIVE = "11c621288d41ac144d29b13b0f8503b3820b7d6e8b1f6ff24dff335c196d76be"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def write(root, name, value):
    raw = json.dumps(
        value, sort_keys=True, allow_nan=False, separators=(",", ":")
    ).encode()
    path = root / name
    if path.exists():
        if path.read_bytes() != raw:
            raise ValueError("existing artifact differs")
    else:
        with path.open("xb") as f:
            f.write(raw)
    return digest(raw)


def rows(root, member):
    path = root / "data.tar.gz"
    if path.stat().st_size != 3115079 or digest(path.read_bytes()) != ARCHIVE:
        raise ValueError("archive mismatch")
    with tarfile.open(path) as tar:
        items = [m for m in tar if m.name == member]
        if len(items) != 1 or not items[0].isreg() or items[0].size > 32 * 1024**2:
            raise ValueError("member mismatch")
        stream = tar.extractfile(items[0])
        assert stream is not None
        raw = stream.read()
    return [json.loads(line) for line in raw.splitlines()], digest(raw)


def prepare(root):
    docs, doc_hash = rows(root, "data/corpus.jsonl")
    claims, claim_hash = rows(root, "data/claims_dev.jsonl")
    corpus = sorted((r["doc_id"], " ".join([r["title"], *r["abstract"]])) for r in docs)
    queries = sorted((r["id"], r["claim"]) for r in claims)
    for pairs, n in [(corpus, 5183), (queries, 300)]:
        if (
            len(pairs) != n
            or len({k for k, _ in pairs}) != n
            or any(type(k) != int or not v.strip() for k, v in pairs)
        ):
            raise ValueError("invalid collection")
    ids = {k for k, _ in corpus}
    for c in claims:
        if any(int(k) not in ids for k in c["evidence"]):
            raise ValueError("dangling reference")
    sha = write(root, "inputs.json", [corpus, queries])
    write(
        root,
        "manifest.json",
        {
            "archive": ARCHIVE,
            "corpus": doc_hash,
            "claims": claim_hash,
            "inputs": sha,
            "model": encode_pilot.REVISION,
            "model_files": encode_pilot.MODEL_FILES,
            "encoder_lock": digest(encode_pilot.encoder_lock().read_bytes()),
            "app_lock": digest(Path("uv.lock").read_bytes()),
            "commit": subprocess.check_output(
                ["git", "rev-parse", "HEAD"], text=True
            ).strip(),
            "machine": os.uname().machine,
            "python": sys.version,
            "threads": 1,
            "batch": 8,
            "license": "Wadden et al. 2020; claims and annotations CC BY 4.0, corpus ODC-By 1.0",
        },
    )


def encode(root, snapshot, texts):
    import numpy as np
    import torch
    from sentence_transformers import SentenceTransformer

    start = time.monotonic()
    encode_pilot.verify_runtime()
    torch.set_num_threads(1)
    with encode_pilot.verified_snapshot(snapshot) as stage:
        model = SentenceTransformer(
            str(stage),
            device="cpu",
            local_files_only=True,
            trust_remote_code=False,
            model_kwargs={"use_safetensors": True},
        )
        limit = model.max_seq_length
        vectors = []
        truncated = 0
        for i in range(0, len(texts), 8):
            if disk_usage(root).free < 10 * 1024**3:
                raise ValueError("reserve")
            batch = texts[i : i + 8]
            lengths = model.tokenizer(
                batch, truncation=False, return_length=True, verbose=False
            )["length"]
            truncated += sum(v > limit for v in lengths[: max(0, 5183 - i)])
            vectors.extend(
                model.encode(
                    batch,
                    batch_size=8,
                    normalize_embeddings=True,
                    show_progress_bar=False,
                )
            )
        matrix = np.stack(vectors)
        if matrix.shape != (len(texts), 384) or not np.all(
            np.abs(np.linalg.norm(matrix, axis=1) - 1) < 1e-5
        ):
            raise ValueError("vectors")
        with (root / "vectors.npy").open("xb") as f:
            np.save(f, matrix, allow_pickle=False)
    write(
        root,
        "encoding.json",
        {
            "seconds": time.monotonic() - start,
            "max_tokens": limit,
            "truncated_documents": truncated,
            "vectors": digest((root / "vectors.npy").read_bytes()),
            "peak_rss_bytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        },
    )


def bm25(docs):
    from aegis.retrieval import tokens

    postings = defaultdict(list)
    sizes = {}
    for key, body in docs:
        counts = Counter(tokens(body))
        sizes[key] = counts.total()
        for term, tf in counts.items():
            postings[term].append((key, tf))
    avg = fmean(sizes.values())

    def order(query):
        scores = defaultdict(float)
        for term in sorted(set(tokens(query))):
            hits = postings.get(term, [])
            weight = math.log1p((len(docs) - len(hits) + 0.5) / (len(hits) + 0.5))
            for key, tf in hits:
                scores[key] += (
                    weight * tf * 2.2 / (tf + 1.2 * (0.25 + 0.75 * sizes[key] / avg))
                )
        return sorted(scores, key=lambda k: (-scores[k], k))[:20]

    return order


def rank(root, docs, queries):
    import numpy as np

    from aegis.retrieval import fuse

    start = time.monotonic()
    if (
        digest((root / "vectors.npy").read_bytes())
        != json.loads((root / "encoding.json").read_bytes())["vectors"]
    ):
        raise ValueError("vector cache")
    vectors = np.load(root / "vectors.npy", allow_pickle=False).astype("float64")
    vectors /= np.linalg.norm(vectors, axis=1, keepdims=True)
    index = bm25(docs)
    runs = {arm: {} for arm in ("bm25", "cosine", "fusion")}
    for i, (qid, query) in enumerate(queries):
        lexical = index(query)
        scores = vectors[: len(docs)] @ vectors[len(docs) + i]
        dense = [docs[j][0] for j in np.argsort(-scores, kind="stable")[:20]]
        merged = fuse([UUID(int=k) for k in lexical], [UUID(int=k) for k in dense])
        for arm, order in zip(
            runs, (lexical, dense, [k.int for k in merged]), strict=True
        ):
            runs[arm][str(qid)] = order
    hashes = {arm: write(root, arm + ".json", r) for arm, r in runs.items()}
    write(
        root,
        "runs.json",
        {
            "hashes": hashes,
            "seconds": time.monotonic() - start,
            "peak_rss_bytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        },
    )


def measures(order, pos):
    gains = [int(k in pos) for k in order[:5]]
    hits = sum(gains)
    ideal = sum(1 / math.log2(i + 2) for i in range(min(5, len(pos))))
    return {
        "ndcg5": sum(v / math.log2(i + 2) for i, v in enumerate(gains)) / ideal,
        "recall1": sum(gains[:1]) / len(pos),
        "recall5": hits / len(pos),
        "mrr5": next((1 / (i + 1) for i, v in enumerate(gains) if v), 0.0),
    }


def score(root):
    hashes = json.loads((root / "runs.json").read_bytes())["hashes"]
    runs = {}
    for arm, sha in hashes.items():
        raw = (root / (arm + ".json")).read_bytes()
        if digest(raw) != sha:
            raise ValueError("ranking changed")
        runs[arm] = json.loads(raw)
    claims, _ = rows(root, "data/claims_dev.jsonl")
    per = {arm: {} for arm in runs}
    empty = Counter()
    no_pos = 0
    for c in claims:
        q = str(c["id"])
        pos = {
            int(k)
            for k, rs in c["evidence"].items()
            if any(
                r["sentences"] and r["label"] in ("SUPPORT", "CONTRADICT") for r in rs
            )
        }
        if not pos:
            no_pos += 1
        for arm, ranks in runs.items():
            order = ranks[q]
            if pos:
                per[arm][q] = dict(
                    relevant=len(pos),
                    hits5=len(set(order[:5]) & pos),
                    **measures(order, pos),
                )
            elif not order[:5]:
                empty[arm] += 1
    fields = ("ndcg5", "recall1", "recall5", "mrr5")
    summary = {
        a: {k: fmean(r[k] for r in results.values()) for k in fields}
        for a, results in per.items()
    }
    contrasts = {}
    for a, b in combinations(sorted(per), 2):
        contrast = {}
        for metric in fields:
            delta = [per[a][q][metric] - per[b][q][metric] for q in per[a]]
            contrast[metric] = {
                "mean": fmean(delta),
                "win": sum(v > 0 for v in delta),
                "tie": delta.count(0),
                "loss": sum(v < 0 for v in delta),
            }
        contrasts[a + " minus " + b] = contrast
    write(root, "per-query.json", per)
    write(
        root,
        "scores.json",
        {
            "arms": summary,
            "paired": contrasts,
            "positive": len(claims) - no_pos,
            "no_positive": no_pos,
            "empty_lists": {a: empty[a] for a in runs},
        },
    )
    print(json.dumps(summary))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("prepare", "encode", "rank", "score"))
    parser.add_argument("root", type=Path)
    parser.add_argument("--snapshot", type=Path)
    args = parser.parse_args()
    root = args.root
    if disk_usage(root).free < 10 * 1024**3 + 256 * 1024**2:
        raise ValueError("reserve")
    if args.mode == "prepare":
        prepare(root)
        return
    manifest = json.loads((root / "manifest.json").read_bytes())
    if (
        manifest["commit"]
        != subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    ):
        raise ValueError("analysis revision changed")
    raw = (root / "inputs.json").read_bytes()
    if digest(raw) != manifest["inputs"]:
        raise ValueError("inputs changed")
    docs, queries = json.loads(raw)
    if args.mode == "encode":
        encode(root, args.snapshot, [t for _, t in docs + queries])
    elif args.mode == "rank":
        rank(root, docs, queries)
    else:
        score(root)


if __name__ == "__main__":
    main()

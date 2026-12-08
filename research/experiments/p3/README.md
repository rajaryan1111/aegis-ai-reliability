# T06 local retrieval pilot

The local profile uses six short AEGIS-authored synthetic runbook passages and two development queries. Each passage is one document. The artifact contains its author, simulated acquisition time, validity, development rights and expected result IDs. The checks use zero-based indices. Review was automated. All text and expected results are visible to developers. The fixture registration is internal only.

| Input | SHA-256 |
|---|---|
| [Plain text](../../../fixtures/runbooks/pilot.json) | 255e11db1e0d534eaab8b2d7b86a79bd28ac8bc9152677f8f9aa7a38c476ae29 |
| [Headings](../../../fixtures/runbooks/headings.json) | b553e621f40528148f9becb44a65f7796257009526a40a23172d99a09548667f |
| MiniLM safetensors | 53aa51172d142c89d9012cce15ae4d6cc0ca6895895114379cacb4fab128d9db |

The cached [all-MiniLM-L6-v2 revision](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2/tree/c9745ed1d9f207416be6d2e6f8de32d1f16199bf) declares Apache-2.0. The separate encoder checks the snapshot directory and weights digest and uses offline CPU inference with remote code disabled. The local pilot trusts the provisioned tokenizer and ML environment. Packaging, independent artifact review and a clean ML lock are pending.

## Measured on 7 December 2026

| Revision and query | Target | BM25 order | Exact cosine order | Fused top five |
|---|---|---|---|---|
| 1 identifier | 0 | 0 | 0 3 2 5 1 4 | 0 3 2 5 1 |
| 1 paraphrase | 1 | empty | 4 1 5 0 3 2 | 4 1 5 0 3 |
| 2 identifier | 0 | 0 | 0 3 1 5 2 4 | 0 3 1 5 2 |
| 2 paraphrase | 1 | empty | 1 4 5 0 3 2 | 1 4 5 0 3 |

The original top-result assertion failed on the paraphrase. The memory passage ranked ahead of queue backlog. After observing that failure, revision 2 added a heading to each passage, keeping both questions and expected answers fixed. BM25 Recall@1 and MRR were 0.5 on each revision. Dense and fused Recall@1 rose from 0.5 to 1 and MRR from 0.75 to 1. With one relevant passage per question, dense and fused nDCG@5 were 0.815 and 1 respectively. This is a post-hoc comparison on two development queries. Independent blinded qrels, larger hard-negative sets and empty-relevance questions are pending.

Each dense ranking matched an independent normalized dot-product reference on all six eligible candidates. Four inaccessible passages carried vectors identical to the paraphrase query. Zero escaped into results. Revoking the queue passage removed it from subsequent dense reads. PostgreSQL role checks denied direct vector-table access. The optional profile recorded one pass and one failure on revision 1 and two passes on revision 2. Revision 2 took 2.06 seconds wall time and 106,414,080 bytes maximum test-process RSS with zero reported swaps. This excludes encoding and database memory.

## Reproduction

Use the [isolated PostgreSQL 16 and pgvector 0.8.7 staging procedure](../feasibility/README.md) and the recorded separate CPU embedding environment. Run from the repository root. Supply the local snapshot, staged binary directory and ML interpreter using the variables below. Keep the generated vectors private. Set AEGIS_PILOT_REVISION to 1 to reproduce the original adverse result.

```sh
export AEGIS_PILOT_REVISION=2
export AEGIS_PILOT_VECTORS="$(mktemp)"
HF_HUB_OFFLINE=1 OMP_NUM_THREADS=1 TOKENIZERS_PARALLELISM=false \
  "$mlpy" research/experiments/feasibility/read_cached_wheels.py sentence-transformers \
  research/experiments/p3/encode_pilot.py "$snapshot" > "$AEGIS_PILOT_VECTORS"
env PATH="$staged_bin:$PATH" .venv/bin/pytest -q -s tests/dense_profile.py
```

The core lab migration installs scoped passage reads. The operator can run `python -m aegis.lab dense` for a local database provisioned with the staged extension files. The optional profile loads fixtures into a disposable database. Runtime logins receive only scoped functions. The [local operator path](../../../docs/LOCAL_FOUNDATION.md) now registers the pinned headed corpus for scoped evidence reads. General steward ingestion is pending.

## Independent retrieval grading

The [blank grading packet](retrieval_grading.csv) pairs eight new English queries with all six headed passages. The blank file's SHA-256 is `e4b53237f6486b7e1033913d5a80c8e31abfb8375a0cf33c83cc8672f73d5aa1`. The queries were authored with knowledge of the development corpus. They support a small query-level assessment on familiar synthetic documents. They cannot establish generalization to new incidents or new documents.

Give an independent reviewer the blank CSV and the following rubric. Keep the packet internal. Each row contains one query and one passage. In a copy, fill only the grade column. Assign 2 when the passage directly answers the query, 1 when it provides relevant but incomplete evidence, and 0 when it provides no useful evidence for that query. Grade each pair on its own. Any number of passages can receive any grade, including zero for every passage. Candidate order varies deterministically by query and passage digest. The packet contains no model rankings or expected labels.

Freeze the completed grades before running retrieval for these queries. Reject missing, duplicate or extra pairs, modified text and grades outside 0/1/2. Count grades 1 and 2 as relevant for Recall@K and reciprocal rank. Use the ordinal grades for nDCG. Report all-zero queries separately for abstention. Retain the original two-query pilot as development evidence.

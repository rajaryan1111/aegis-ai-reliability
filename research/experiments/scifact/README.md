# External SciFact evidence retrieval · 10 December 2026

The approved [reference protocol](../../../docs/P3_PUBLIC_BENCHMARK_AND_P4_AMENDMENT.md) ran at ce0ea58 on the Apple M3. The full pool contained 5,183 abstracts. All 300 original development claims received rankings. The 188 claims with annotated evidence contributed to the quality metrics. For the other 112 claims all three arms returned candidates. The annotations establish no ground truth for whether abstention would have been correct on those claims.

| Arm | nDCG@5 | Recall@1 | Recall@5 | MRR@5 |
|---|---:|---:|---:|---:|
| BM25 | 0.7812 | 0.6738 | 0.8582 | 0.7599 |
| Exact cosine | 0.7590 | 0.6126 | 0.8685 | 0.7259 |
| Reciprocal rank fusion | 0.8020 | 0.6671 | 0.8965 | 0.7778 |

Fusion gained 0.0208 mean paired nDCG@5 over BM25, with 29 wins, 141 ties and 18 losses. BM25 retained a 0.0066 mean Recall@1 advantage over fusion. The 256-token encoder limit truncated 3,681 documents. No adjustments followed inspection of scores. Ranking took 1.53 seconds after 95.26 seconds of encoding; peak encoder RSS was 680,509,440 bytes. Private artifacts occupied 19,196 KiB. The immutable runs produced identical per-query and aggregate scores on repeat. A scalar exhaustive cosine cross-check on the first, middle and last queries matched the stored top 20. [Complete paired differences, counts, provenance and digests](results.json)

Use Python 3.12 and the original repository checkout at ce0ea58 for exact replay. Set APP to the absolute application Python, ENCODER to the qualified encoder Python, SNAPSHOT to the verified MiniLM directory and OUT to a new owner-only directory outside Git with the pinned data.tar.gz. Keep the original artifacts in their existing study directory.

```sh
"$APP" -m research.experiments.scifact.study prepare "$OUT"
env HF_HUB_OFFLINE=1 HF_HUB_DISABLE_TELEMETRY=1 TOKENIZERS_PARALLELISM=false OMP_NUM_THREADS=1 \
  "$ENCODER" -I -c 'import os,runpy,sys; sys.path.insert(0,os.getcwd()); runpy.run_module("research.experiments.scifact.study",run_name="__main__")' encode "$OUT" --snapshot "$SNAPSHOT"
env VECLIB_MAXIMUM_THREADS=1 OPENBLAS_NUM_THREADS=1 "$APP" -m research.experiments.scifact.study rank "$OUT"
"$APP" -m research.experiments.scifact.study score "$OUT"
```

The ranker only consumed claim strings, document text and opaque source IDs. Unjudged abstracts can contain relevant evidence, and pretrained-model exposure is unknown. These are descriptive results for scientific claims; the AEGIS runbook packet still awaits 48 independent judgments. Its manifest SHA-256 before and after was 9b2b42db2c703f85a0be60bfb9579b96cb89a2bfe586385d86f5bcd5a7f2ae3d. The operational fallback remains BM25. [Wadden et al., 2020](https://aclanthology.org/2020.emnlp-main.609/) · [Source license](https://github.com/allenai/scifact/blob/68b98a56d93e0f9da0d2aab4e6c3294699a0f72e/LICENSE.md)

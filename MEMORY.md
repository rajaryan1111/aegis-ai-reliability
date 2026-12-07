# Continuation snapshot

The owner authorized P1 and gate-dependent P2–P7 on 7 December 2026. PR #1 merged at 4743f11. P1 at c3b1928 on codex/native-foundation is open for review in PR #2. Its [native lab](docs/LOCAL_FOUNDATION.md) passed 25 local tests. Keep implementation PRs separate from main pending review.

P2 branch codex/p2-causal-baselines. The [development comparison](docs/P2_DEVELOPMENT.md) frozen at 4e72cae has run. All 38 configurations are archived. Do not retrain for routine checks. T03 passed in the native lab. PR #3 stacks on #2. T05 passed in the trusted local harness. Both GitHub workflows passed at 2a91187 including exact Linux feature reconstruction. P2 passed the local software gate. See [tracker](TRACKER.md).

The three explored RCAEval incidents and the P1 fixture remain development-only. No model promotion, paid calls, target mutations, public release or production deployment. Preserve 10 GiB of free disk and run expensive jobs sequentially.

Active branch codex/p3-scoped-retrieval. R06 has a [local hybrid pilot](research/experiments/p3/README.md). The first corpus missed the semantic top result. The headed development corpus passed. The T07 single-trigger worker now has a committed read reservation, lease fencing, tenant admission and a tested CLI. R08 now independently recomputes the latency observation and checks scoped quote spans. Next integrate a bounded graph with persisted transitions and terminal offline reporting. Independent retrieval grading, a clean ML environment and general corpus registration remain open. Keep the P2 archival lock digest tied to the historical lock when introducing new dependencies.

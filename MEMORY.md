# Continuation snapshot

The owner authorized P1 and gate-dependent P2–P7 on 7 December 2026. PR #1 merged at 4743f11. P1 at c3b1928 on codex/native-foundation is open for review in PR #2. Its [native lab](docs/LOCAL_FOUNDATION.md) passed 25 local tests. Keep implementation PRs separate from main pending review.

Active branch codex/p2-causal-baselines. The [development comparison](docs/P2_DEVELOPMENT.md) frozen at 4e72cae has run. All 38 configurations are archived. Do not retrain for routine checks. T03 passed in the native lab. PR #3 stacks on #2. T05 passed in the trusted local harness. Check Linux CI on the latest P2 head for exact feature reconstruction before advancing to P3 R06 scoped retrieval. See [tracker](TRACKER.md).

The three explored RCAEval incidents and the P1 fixture remain development-only. No model promotion, paid calls, target mutations, public release or production deployment. Preserve 10 GiB of free disk and run expensive jobs sequentially.

PR #2 review corrected request scope and upload authorization, retryable storage failures, and directory durability. The CI checkout action now uses its pinned Node 24 runtime. Owner integration review remains open.

PR #3 review brought the all-positive threshold, coverage and archival replay guards, and incident response authorization to the P2 branch. Keep the archived development measurements. Owner approval of the stacked local software gates remains pending.

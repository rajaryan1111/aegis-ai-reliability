# Delivery roadmap

The owner approved a separate private P6 MVP gate for sealed synthetic cases, actual local inference and AI-assisted software review. The original real-cohort, human calibration and external distribution gates remain open. [P6 decision](P6_PRIVATE_MVP_PROPOSAL.md)

The owner authorized implementation on 7 December 2026 after reviewing P0. Advance only through satisfied phase gates. Effort ranges are engineering estimates for one developer. Each row specifies the deliverable, test and stop condition. Advance when the artifacts and measurements are reviewed, even if a model comparison yields a negative result.

| Phase / dependency | Objective, proposed modules and technology | Requirements and acceptance | Effort and stop condition |
|---|---|---|---|
| P0 research / supplied materials | Preserve inputs, audit sources and artifacts, validate bounded experiments, freeze contracts and branch for review | Manifest, reproducible scoped probes, linked requirements and independent audit. Document remaining gates. | Research checkpoint; conclude at readiness verdict. |
| P1 foundation / authorization received after P0 | Set up isolated native environment, migrations, scoped API/queue, data adapter, schema and one owner-authored replay. Modules: ingestion, control store, audit, auth and local CI. Python 3.12, PostgreSQL, Pydantic, Parquet, DuckDB. | R01/02/09/14/18. Pass T01/02/09 and relevant audit/retention fixtures. Reimport produces one case, enforce two-tenant isolation, emit a durable incident-ready snapshot. | 30–50 h. Stop on unresolved artifact rights, invalid split or widespread unmapped channels. Reforecast at two weeks. |
| P2 models / P1 | Produce rule, Isolation Forest, small PyTorch autoencoder and non-LLM RCA in offline models and experiment modules. Freeze features, masked labels and split. | R03–05, T03–05. Recreate manifest; compare full eligible candidate sets and blind-name/culprit controls. Include failures and explain one candidate. | 35–65 h. Stop comparative claims on leakage, insufficient groups or selection on test. |
| P3 retrieval and agent / P1 + P2 | Index owned runbooks, fuse BM25 and exact vectors, implement scoped tool registry, one bounded LangGraph and evidence verification. | R06–08/18, T06–08/18. Demonstrate an interrupted read, a supported claim, an abstention and no cross-tenant passage. | 35–65 h. Keep fallback when model, clean lock or judge reliability fails. |
| P4 complete minimal incident loop / P1–P3 | Minimal operator review screen, exact human consent, isolated target flag, idempotent runner and independent observer. Modules: approval, sandbox, recovery. Docker Compose or separately validated equivalent host. | R10–12/17, T10–12/17. One live authorized healthy verdict, one unresolved case and audited reconcile/rollback. | 35–65 h. Deny writes on any policy, egress, host or health failure. Offline workflow remains eligible. |
| P5 operator and lifecycle / P4 | React/TypeScript evidence explorer, keyboard flows, versioned MLflow release, trace/usage, drift and restore drill. | R13–15, T13–15. Perform case-to-verdict walkthrough, roll model back by digest and reconcile ordered audit history. | 30–50 h. Stop promotion on integrity or data exposure. |
| P6 evaluation and release / P1–P5 | Frozen benchmark, software/security regression, independent review, cost report, sanitized replay and portfolio write-up. | R16/17, T01–18 applicable. Publish eligibility, intervals, failures and artifact hashes. Legal/privacy review and restore precede any distribution. | 30–55 h. Hold live or public release on missing rights, safety or verification evidence. |
| P7 advanced / reviewed P6 · [approved two-study milestone](P7_ADVANCED.md) | Separate optional experiments for CNN/RNN/LSTM/GRU/GNN, alternative models, reranker, remote MCP or Kubernetes. | Each extension has one preregistered hypothesis, rollback path and matched resource/quality comparison. | 12–40 h per bounded study; terminate at its resource or sample cap. |

P1–P6 total 195–350 hours or roughly 16–30 weeks at 12 h/week, before scheduling delays. The supplied 14-week gates, 17-week slice, 16–24-week planning range and 9–15-month broad scope use different inclusions. None is measured velocity. Keep optional experiments off the critical path until P4 works. [Research corrections](../research/verification/ERRATA.md) · [Current milestone](../TRACKER.md)

The [approved amendment for an external SciFact study and offline P4 engineering](P3_PUBLIC_BENCHMARK_AND_P4_AMENDMENT.md) permits offline P4 engineering before P3 acceptance. The original live and phase acceptance dependencies above remain active.

The owner subsequently authorized an additional offline P5 exception: a read-only operator view of scoped synthetic incident evidence, decisions, independent simulated observer verdicts and audit history, including isolation and keyboard tests. Use a separate implementation branch with offline labeling. P5 acceptance, lifecycle promotion, P6/P7 product implementation, deployment and live adjudication retain their original dependencies.

### Proposed further exception · awaiting owner decision

Allow only offline P6 report validation against invented fixtures on a separate branch. Check that a report rejects missing arms, inconsistent denominators, duplicate cases, unbound artifact hashes and omitted failures. Mark every input and output as synthetic. Keep held-out cases, private grades, rankings and measured study artifacts outside this workstream. Stop if a test would require reading them or revising a frozen criterion. This permits testing the reporting code before real results are accessible, reducing pressure to revise checks after seeing outcomes.

This proposal grants no study runs, scientific credit, distribution or promotion. Retain the P1–P5 acceptance dependencies for real P6 work and the reviewed P6 baseline for optional P7 comparisons.

### Accepted separate amendment · 12 December 2026

The owner approved [controlled release investigation](../research/experiments/controlled/README.md) only, after PR #13. This supersedes the pending status of roadmap items 01–05. All prior accepted percentages, other pending proposals and external release gates remain unchanged.

### Accepted separate amendment · 12 December 2026 after PR #14

Owner approved the [industry integration and experience plan](../research/experiments/integration/README.md), 06–08 and bounded local investigation aids. Rehearse the responder protocol in software pending separately authorized participants. Preserve existing delivery gates. Neither the governed recovery expansion nor a company pilot is included.

### Owner-approved amendment · 13 December 2026

[Advanced diagnostics and product qualification](../research/experiments/diagnostics/PROTOCOL.md). Separate bounded work after PR #16. P0–P7 and external gates retain their status.

### Accepted amendment · 13 December 2026 after PR #17

[Cross-architecture diagnostic replication and complete product experience](../research/experiments/replication/PROTOCOL.md). Separate bounded work after PR #17. Preserve P0–P7. No pilot or recovery.

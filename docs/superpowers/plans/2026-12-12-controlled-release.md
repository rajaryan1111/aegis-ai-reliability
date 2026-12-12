# Controlled release investigation implementation plan

**Goal** — Identify a checkout regression, reject a coincident release and explicitly defer an unsupported decision.
**Architecture** — A native HTTP chain produces bounded measurements for one owner. A time-filtered reader returns reproducible decisions to an authenticated local viewer. Keep the seven-file hosted build, P0–P7, model defaults and all execution authority unchanged.
**Tech stack** — CPython 3.12, OpenTelemetry SDK, P1 immutable publication, P2 ranking and the P5 visual system.
**Spec** — [Accepted amendment and preregistration](../../../research/experiments/controlled/README.md).

1. Write denial, propagation, metric parity and shutdown tests in `tests/test_live_workload.py`. Implement `aegis/live/workload.py` and `instrument.py` and verify against the locked SDK.
2. Test duplicate, scope, bounds, skew and delay handling in `tests/test_live_ledger.py`. Implement the closed observation and signed publication in `aegis/live/ledger.py`. Verify historical reads and tamper rejection after restart.
3. Test A–D and contradictory cases without scenario input. Implement `aegis/live/diagnosis.py` over immutable snapshots and compare medians, trace edges and matched exposure. Confirm complete citations and deterministic ranking.
4. Test the loopback API and browser journey. Serve the separate local investigation view in `aegis/live/ui` with a short-lived viewer grant. Verify denial, focus, mobile overflow, contrast, exports and refresh.
5. Freeze the runner and scorer in `research/experiments/controlled` before the acceptance run. Check resource stops, two clean sessions, archive replay and accuracy against the fixed gates. Preserve failures. Run the existing regression and supply chain checks, record results and review the diff before PR, CI and conditional merge.

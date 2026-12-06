# Operator experience

The default dashboard puts unresolved incidents before charts. Show environment and replay/live mode, latest observed UTC timestamp, affected resource, severity and missing-telemetry status. Filter by system, state, resource and time. Preserve query and selected incident through navigation. The experiment view is reachable separately so a benchmark score cannot masquerade as live confidence.

| Surface | Information priority | Essential action and fallback |
|---|---|---|
| Incident detail | Time-aligned signal chart with observation cut, trigger and candidate services | Move cursor or keyboard selection to inspect exact values, units and missing intervals. Provide equivalent table and CSV only under export ACL. |
| Evidence explorer | Source identity, revision, span, validity, access and support judgment | Open supporting or contradictory evidence. Flag missing, stale, deleted, restricted or truncated content explicitly. |
| Diagnosis | Ranked candidate, alternatives, score type, confidence coverage and missing modalities | Explain score contributions. Separate observed facts from mechanism hypotheses. Abstention displays a concrete missing check. |
| Approval | Server-rendered target, current and desired values, expiry, policy, rollback plan, expected impact | Decline and approve are distinct. Show stale/revoked outcomes and refresh on conflict. Never preselect approval. |
| Verification | Baseline, before/after windows, counts, error rate, latency, health verdict and receipt | Offer manual review when unresolved. Preserve the observer's identity independently from the model summary. |
| Experiments | Split hash, candidate set, metric definitions, intervals, cost and memory | Compare compatible arms side by side. Disable comparison on incompatible labels or units. |

**Visual system.** Neutral canvas, high-contrast text, one accent for selection, semantic red for errors and amber for uncertainty. Pair all colors with text and icons. Use Inter for prose and IBM Plex Mono for IDs and tabular timestamps, a 4 px spacing increment, 16 px base and visible keyboard focus. Use resizable panels on desktop and sequential panels on narrow screens. Maintain WCAG AA contrast, reduced motion, logical headings, labelled errors, polite updates and focus return on dialog close.

Loading shows the current stage and cancellable reads. Empty lists explain filters and last refresh. Network failures preserve the last snapshot with its age. Stale actions disable pending review and require a fresh server read. Missing samples leave chart gaps. [Lifecycle](APP_FLOW.md) · [T13](TEST_PLAN.md)

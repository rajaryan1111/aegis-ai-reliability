# Investigation graph

A single bounded graph owns read-only diagnosis. Persist tenant, resource, incident revision, run ID, node and attempt, graph/prompt/model/tool registry digests, evidence references, redacted hypotheses, contradiction flags, status, monotonic usage counters and absolute deadline. Persist context references in a scoped checkpointer, never model-generated credentials or unbounded transcripts.

| Node | Input → output and route |
|---|---|
| Load | Authorize actor, load signed case reference and budgets. Refuse stale revision or unavailable scope. |
| Rank | Export top candidates, evidence handles, missingness masks and observation cut to the investigator. |
| Retrieve | Hybrid search against the permitted revision. Empty corpus yields an evidence gap. |
| Investigate | Request one registered read or a typed hypothesis with supporting and conflicting references. Enforce quota outside the model. |
| Validate | Resolve individual spans, check scope, compare observation and document validity times to the cut, reconcile contradictory facts and require explicit uncertainty. A causal mechanism requires independent support. |
| Decide | Unsupported or stale critical evidence, failed policy, no remaining quota or missing required telemetry leads to abstention or manual review. A supported recommendation may enter the independent review API. |
| Finish | Terminal states are supported, abstained, budget_exhausted, denied, failed or cancelled. Only the server advances the incident. |

**Closed registry.** Reads are `read_window(service_ref,start,end,channel)`, `find_passages(query,limit)` and `read_evidence(evidence_ref)`. References are opaque scoped UUIDs, channel is an enum, times UTC within the incident cut and at most 15 minutes apart, query ≤512 Unicode characters, limit 1–10. Cap each tool result at 16 KiB with explicit truncation. Additional properties, arbitrary query languages, external URLs and workspace paths fail validation. Authorize resource and scope again after resolution. Every response carries evidence ID, valid time, content digest and provenance.

**Initial engineering limits.** One run per incident revision, six model requests, eight reads, at most two validation repairs within the same totals, 90 seconds active elapsed, 10 seconds per read and 20 seconds per model request. Reserve a maximum 12,000 input and 2,000 output tokens across all requests. Enforce a separate approved monetary cap before dispatch. Retry one transient read once within these limits. Consecutive repeated proposals stop the run. No automatic model retries on ambiguous billing. Run a deterministic diagnostic fallback when inference is unavailable.

Persist each budget reservation before making the call. Checkpoint with expected graph version and expire on authorization change. A resumed graph revalidates scope, revision, budget and evidence. Never repeat side effects at node entry. Human consent lives outside the graph; a pending incident can wait for a decision after investigation terminates. Remote MCP is optional and read-only under [SEC-01/02](../research/verification/SECURITY_RESEARCH.md). [Enforcement](SECURITY.md) · [Evidence scoring](EVALUATION_PLAN.md)

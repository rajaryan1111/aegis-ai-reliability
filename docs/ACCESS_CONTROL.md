# Resource permissions

Default deny. Each permission below also requires active tenant membership, matching resource and allowed incident state. Separate service identities from human sessions. Scope grants to a single environment. A user with multiple roles still cannot approve their own proposal.

| Principal | May read | May change | Explicit denial |
|---|---|---|---|
| Viewer | Scoped redacted timeline, evidence and results | None | Approval, raw telemetry, other tenants |
| Investigator | Viewer data and permitted signal windows | Start investigation, submit typed proposal | Approve own proposal, execute |
| Approver | Scoped case, exact action and policy basis | Approve or decline after reauthentication | Edit proposed fields, issue execution credentials |
| Reconciliation officer | Scoped target receipts and independent observations | Record outcome or retain lock when proof is ambiguous; cannot approve own proposal or write the target | Substitute testimony for a durable receipt or observer evidence |
| Data steward | Source metadata, validation errors | Register source, quarantine, revoke and expire | Promote models or execute |
| Evaluator | Sealed labels only in evaluation context, frozen predictions | Commit evaluation report | Send labels back into model inputs |
| Release reviewer | Approved artifacts and validation reports | Change versioned model release or restore prior version | Change evaluation results or action policy |
| Agent worker | Gateway-filtered evidence and assigned checkpoint | Append typed hypotheses and usage | Direct infrastructure, privileged database, approval and execution |
| Policy service | Membership, catalogue, proposal, grant and live preconditions | Record decisions and consume grants into dispatch | Operate fixture or assert recovery |
| Runner | Assigned fenced dispatch and receipt status | Single authorized target transition and receipt | Approve, verify recovery or read corpus |
| Observer | Direct read-only health path and pre-action windows | Publish signed observation and verdict | Change target or grant |
| Auditor | Redacted append-only history and anchors | Verify integrity and raise discrepancy | Rewrite events or issue grants |

Privileges end on membership removal, token expiry, incident closure or scope change. Cancel queued first effects if authority has lapsed. Recheck active identity on every checkpoint reload, cached read and conditional GET. For T09, parameterize each denied cell and replay with a valid ID from another tenant using the actual non-owner database role.

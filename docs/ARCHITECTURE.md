# System architecture

P7 temporal and graph models run as serial offline research workers. The evaluator reads sealed predictions and separate fixture truth. The model runner has no live service integration. Promotion would require a separate validated decision. [P7 scope](P7_ADVANCED.md)

AEGIS supports two scientifically different tasks. Offline cases measure detection, ranking and evidence quality. A live, owned fault fixture supports a controlled intervention and independent observation of recovery. Static replay presents a sanitized recording. It cannot authorize actions or generate a new live verdict.

```mermaid
flowchart TD
  A[Licensed case or owned telemetry] --> B[Validate, normalize, redact]
  B --> C[Versioned Parquet snapshots]
  C --> D[Classical detector and service ranker]
  D --> E[Incident and candidates in PostgreSQL]
  E --> F[Bounded read-only investigation]
  G[Scoped corpus and vector index] --> F
  F --> H[Claim verifier and abstention]
  H --> I[Operator review and proposal]
  I --> J[Policy and authenticated human grant]
  J --> K[Durable dispatch to isolated runner]
  K --> L[Owned demonstration target]
  L --> M[Independent health observer]
  M --> E
  E --> N[Scoped UI and append-only audit]
```

The analyst works with versioned partitions and frozen manifests. The observer uses its own credentials, clock and measurement path. A live Collector or external source enters through a tenant-scoped adapter. The resource controller and observer do not take instructions from telemetry. Private provider egress passes through a redacting broker. Only a sanitized immutable export may cross the public replay boundary.

| Alternative | Benefit | Operating cost and failure behavior | Decision |
|---|---|---|---|
| Modular application, one PostgreSQL control store and separately permissioned execution components | Shared contracts, transactional transitions, possible on a small host | Store becomes a dependency; workers recover from durable lease/outbox state. Explicit process identities maintain isolation. | Selected, ADR-01/04 |
| Per-stage services, broker and cluster | Independent scaling and deployment | More resident services, distributed consistency, credentials and latency; no demonstrated throughput need | Revisit on measured queue saturation or separate scaling requirements |
| Notebook or static replay alone | Cheap reproducibility and display | Cannot establish authorization, isolation or live recovery | Keep as an evaluation/presentation profile |

The read path can return ranked evidence when the model is unavailable. Missing policy, audit, permission or preconditions halt all changes. A timeout after dispatch is an unknown outcome, which triggers reconciliation. The operator can always decline or request review. [Decisions](DECISIONS.md) · [Interfaces and failure behavior](TECHNICAL_ARCHITECTURE.md)

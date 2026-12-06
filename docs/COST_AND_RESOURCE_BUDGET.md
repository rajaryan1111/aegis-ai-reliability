# Cost and resource budget

**Default authorization is $0 in paid services.** The first milestone uses native replay on the measured 8 GiB M3. The limits below are proposed operating gates. Timings in the [experiment record](../research/experiments/feasibility/README.md) cover individual fixtures. Concurrent application performance remains open.

## Resource profiles

| Profile | Components and isolation | Proposed operating gate |
|---|---|---|
| Local development | Native PostgreSQL 16.16 and pgvector 0.8.7, API, single worker and local UI. Bind locally. Keep secrets out of fixtures and logs. | Target ≤2 GiB aggregate application RSS, preserve 10 GiB free disk. Stop on persistent pressure or swap growth. |
| Offline experiments | Immutable replay partition, one CPU or MPS job at a time. Load one embedding or generation model at a time. | Target ≤2 GiB per job and ≤1 GiB scratch per pilot. Check free disk before extraction. Stop at the declared case, time or storage limit. |
| Live demonstration | Use an instrumented, owned disposable service, isolated database and independent verifier. Start the telemetry path before admitting load. | Qualify health, recovery and rollback on a dedicated runner. The upstream Demo alone specifies about 3 GB minimal RAM and 14 GB disk. Require reserve after allocation and measure ten-minute usage before admission. |
| Public replay | Static, sanitized, permitted fixtures with an explicit replay label. Omit private data, auth material, provider credentials, live APIs and mutation paths. | Target ≤25 MiB published assets, $0 paid runtime. Recheck hosting quotas and license before publication. |
| Production | No deployment authorized or validated. | Separate traffic, durability, redundancy, storage, support, region and contractual review required for any estimate. |

Record cold and warm process RSS, VM consumption, disk growth, wall time, swap change and load with each profile. The desktop Docker allocation is unknown. The initial free-space snapshot was 17 GiB. A 14 GB download and working set would breach the reserve. Keep local development independent of the upstream full demo. [Host and Compose audit](../research/verification/HARDWARE_AUDIT.md)

Use versioned environment templates with explicit database endpoint, local artifact root, circuit breakers and offline provider default. Validate configuration before startup, run migrations under a separate role and start in read-only mode on incompatibility. Back up the database and manifest together to approved encrypted storage before migration. Restore to a clean instance, verify row counts, lineage hashes and tenant boundaries, and roll back to the last compatible schema and artifact versions after draining work. Disable dispatch throughout recovery until replay and verification checks pass. [Deployment](DEPLOYMENT.md)

## Hosted model arithmetic

Official published standard short-context rates checked **6 December 2026**, USD per million uncached input and billable output tokens. IDs below are catalog entries. Account entitlement, launch-region availability, rate limits and actual cost per case require a separately authorized pilot. No live provider credentials or billable inference were used. [OpenAI pricing](https://developers.openai.com/api/docs/pricing) · [Luna](https://developers.openai.com/api/docs/models/gpt-6-luna) · [Claude pricing](https://platform.claude.com/docs/en/about-claude/pricing) · [Claude model IDs](https://platform.claude.com/docs/en/models/overview)

| Published API IDs | Input / output | Cost at 40k input and 3k output | 2,205 identical investigations |
|---|---:|---:|---:|
| `gpt-6-luna` or `claude-haiku-5-5` | $0.10 / $0.50 | $0.0055 | $12.13 |
| `gpt-6.2-sol` or `claude-sonnet-5-5` | $2 / $10 | $0.1100 | $242.55 |
| `gpt-6.2-astra` or `claude-fable-5-2` | $8 / $40 | $0.4400 | $970.20 |
| `claude-opus-5-5` | $4 / $20 | $0.2200 | $485.10 |

For Volume 6's historical sweep, assume 735 cases × three model-consuming arms × one repeat. Use total prompt and output tokens across **all** calls per investigation, including repeated context. The tiered estimate allocates 16k input and all 3k output to reasoning, plus 24k input to extraction. It effectively budgets zero cheap-tier output. Each provider's calculation is independent.

| Routing | Per investigation | 150 cases × 3 | 735 cases × 3 |
|---|---:|---:|---:|
| OpenAI Sol + Luna | (16,000×2 + 3,000×10 + 24,000×0.10) / 1,000,000 = $0.0644 | $28.98 | $142.002 |
| Anthropic Sonnet + Haiku | (16,000×2 + 3,000×10 + 24,000×0.10) / 1,000,000 = $0.0644 | $28.98 | $142.002 |

The supplied ~$140 figure describes tiering. Flagship-only processing costs $970.20 at these assumptions. Adding a further 1,000 extraction output tokens costs $0.0005 per investigation and brings the tiered total to $143.10. One full repeat doubles base spend. At four model-consuming arms, the same hypothetical 735 cases cost $189.34 tiered. Use the actual eligible held-out denominator and actual model-consuming arms in the seven-arm evaluation. Preserve a separate line for local compute. No reported dataset count implies permission to use every case for testing.

For any proposed run, sum uncached input, cached reads, cache writes, total billable output including reasoning, tool fees and storage separately across providers. Add regional uplifts, tax and paid hosting if applicable. Haiku pricing above 100k prompt tokens changes. Re-fetch launch-day rates, capture the price version and reserve the worst permitted cost before dispatch. Count retries and parallel work against the same atomically reserved budget. Reject calls with unknown rates, exhausted allowance or unavailable metering. Reconcile invoices against actual usage and log the reason for a skipped arm. Paid allocation requires separate approval even for a single pilot.

Neon lists 1 GB storage and 100 CU-hours per free project per month. Fly.io describes a one-time $1 credit without a card expiring after seven days and $5 of monthly usage on its eligible Free plan with a card. These allowances do not establish a warm-service quote. Size compute, retained disk, backups, network transfer and inactivity behavior for the proposed region before selecting hosting. [Neon](https://neon.com/pricing) · [Fly.io](https://docs.fly.io/about/free-plan)

## Statistical budget

For two independent equal-sized arms, baseline 0.35, two-sided α = 0.05, 80% power, solve for positive difference d using p₁ = 0.35, p₂ = p₁ + d and m = (p₁ + p₂)/2. The planning approximation is d = 1.960√(2m(1−m)/n) + 0.842√((p₁(1−p₁)+p₂(1−p₂))/n). For paired binary success with discordance q, first-order MDE ≈ 2.802√(q/n). All values below are percentage points. [Normal power model](https://www.statsmodels.org/stable/generated/statsmodels.stats.power.NormalIndPower.html) · [Paired test](https://www.statsmodels.org/stable/generated/statsmodels.stats.contingency_tables.mcnemar.html)

| n per arm | Single-arm normal 95% half-width | Independent MDE | Paired MDE at q = 0.10 / 0.25 / 0.40 |
|---:|---:|---:|---:|
| 147 | 7.71 | 16.12 | 7.31 / 11.55 / 14.61 |
| 245 | 5.97 | 12.43 | 5.66 / 8.95 / 11.32 |
| 735 | 3.45 | 7.11 | 3.27 / 5.17 / 6.54 |
| 1,430 | 2.47 | 5.07 | 2.34 / 3.70 / 4.69 |

The earlier 7-point estimate assumes 735 observations **per arm** under independence. Reusing identical held-out incidents creates pairing. Estimate disagreement on a development pilot, freeze the primary comparison and minimum worthwhile effect before testing, and recalculate with the actual independent groups. Use exact McNemar for independent paired binary outcomes with few discordances, paired group resampling for correlated incidents, and separate intervals for ranking metrics. Correct secondary comparisons or present them descriptively. Failure to exceed an MDE alone does not determine significance. [Evaluation plan](EVALUATION_PLAN.md)

## Maximum model spend at the proposed agent limits

At 12,000 input and 2,000 output tokens total per investigation, the published rates above imply USD 0.0022 / 0.044 / 0.176 at the low, middle and flagship tiers. For 2,205 investigations this gives USD 4.851 / 97.02 / 388.08 if each consumes its full allowance at one tier. Retries consume the same persisted token reservation. The operative paid-spend limit remains zero.

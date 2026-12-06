# Claims matrix

The [verbatim matrix](coverage/claims.csv) indexes 1,236 passages, including 1,041 without an inline evidence marker. The [line inventory](coverage/line_coverage.csv) accounts for all 2,364 lines in the seven Markdown volumes. The [48 decision findings](coverage/decisions.csv) give the scoped reasoning, methods, evidence, decisions and follow-ups behind 378 mapped passages. Unmapped proposals and lower-priority passages received a classification screen. Counts describe coverage of text, not an independently verified percentage of atomic assertions.

| Volume | Matrix rows | Main decision |
|---|---:|---|
| V1 | 100 | Which claims about users, competition and prior work can be defended? |
| V2 | 183 | Which baselines, units, data rights, metrics and controls support a fair comparison? |
| V3 | 168 | Where must deterministic authorization, evidence checks and reproducible state be enforced? |
| V4 | 232 | Which profiles, assumptions, costs and gates can be measured? |
| V5 | 306 | Which milestones are feasible and what constitutes career evidence? |
| V6 | 144 | Which later corrections survive comparison with the primary record? |
| V7 | 103 | Which remaining risks materially affect scope and evaluation? |

## Reading an entry

A stable identifier such as `V6-L028` points to a one-based line in the normalized original volume. Each paragraph, list item or table row stays intact so caveats and numbers can be read together. The inventory also includes 145 example/diagram lines and the thirteen phase headings that encode estimates. Other headings, separators, blanks, table headers, fences and introductory metadata are explicitly accounted for outside the matrix.

Read the exact passage with all of its finding IDs. `direct_registry_ids` captures literal inline links, including URL aliases. `review_source_ids` records sources used for the review even when absent in the original. The ordered URL, supplied date and type columns follow `all_sources`. Dates such as “Dec 2026” are supplied catalog metadata until an independently checked publication or revision is identified. Internal proposals have no independent publication date or URL. The check date is the audit date and includes failed access attempts. Use [source metadata and access results](coverage/source_audit.csv) and the [supplement](coverage/additional_sources.csv) for provenance.

The matrix preserves the author's [F] documented fact, [V] vendor claim, [I] inference and [U] unverified markers. A “none” citation indicates that no direct inline URL or named review source was assigned in that field. Several sentences can share a paragraph and carry different determinations. The displayed outcome prioritizes a correction, unresolved limitation or action when findings overlap. Only the named subclaims in the linked findings have the stated evidence. An outcome on a compound passage cannot certify all of its clauses. References in the original are never silently replaced.

| Screen or finding outcome | Passages | Interpretation |
|---|---:|---|
| VERIFIED | 2 | Narrow publication-level observation directly supported |
| VERIFIED WITH QUALIFICATION | 217 | Evidence supports a bounded aspect or corrects its scope |
| INCORRECT | 13 | A specific assertion fails an arithmetic, attribution or method check |
| OUTDATED | 2 | Prior licensing assumption depends on version |
| CONTRADICTED | 5 | A primary requirement conflicts with the proposed deployment |
| INFERENCE | 747 | Proposed design, example, scenario, task or judgment |
| VENDOR CLAIM | 47 | Self-report or derivative case description |
| UNVERIFIABLE | 17 | Unresolved at this audit depth, including secondary claims that need better evidence |
| REQUIRES EXPERIMENT | 149 | Decision depends on a controlled measurement or validation |
| NOT DECISION-RELEVANT | 37 | Peripheral market and role context excluded from gates |

## Decision map

| Question | Finding IDs | Decision rule |
|---|---|---|
| OpenRCA versions and FSE benchmark | Q01–03, Q09, Q35 | Preserve query scope, exact/partial semantics, release, scorer, population and allowed use. |
| RCAEval evidence | Q04–07, Q39, Q48 | Check feature coverage before aggregation. Separate prior performance, transfer, method version and current dataset rights. |
| Detection and ranking | Q08–12, Q42–44 | Lock incident-level comparisons and realistic healthy controls. Report negative results. |
| Dataset permissions and hardware | Q13–18, Q36, Q38 | Scope every dataset grant, use measured machine evidence and isolate Kubernetes work. |
| Security, MLOps, retrieval and agents | Q19–23, Q30, Q37, Q45–47 | Verify exact data access, tool authority, citation support and recovery outside the model. |
| Pricing, power and timeline | Q24–28, Q40 | Recompute denominators, holdout size and total hours. Published rates are inputs to a model. |
| Product and career | Q29–34, Q41 | No verified customer, commercial or production outcome. Require actual product evidence. |

The [errata](ERRATA.md) record supersession and affected contracts. [Research additions](ADDITIONAL_RESEARCH.md) provide independent reading and statistical assumptions. [Gap dispositions](GAP_REGISTER.md) take precedence over historical open/closed labels for future work.

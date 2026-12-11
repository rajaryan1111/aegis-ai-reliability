# P3 automated MVP evaluation · 11 December 2026

The owner authorized AI-assisted judgments in place of the human requirement for MVP engineering acceptance. Independent human evaluation remains a separate research milestone. Retain its blank packet, the human-only intake checks and the private d5d9044 evaluation manifest. Keep this run outside the human intake directory.

Before scoring, grade the eight frozen queries against all six passages with three fresh AI contexts. Each receives just the original rubric and independently shuffled pair text, using seeds 202612111–3 in Python. No rankings, answer key, benchmark outputs or algorithm names enter grading. Require an ordinal score and rationale per pair. Use the median of three, including for three-way disagreements. Review disagreements and flagged uncertainty with an additional blind pass and report sensitivity using each grader, the adjudicator on flagged pairs, and attainable bounds on disputed labels. Freeze the complete automated CSV, input and vote hashes before scoring. Reject any changed text, missing or duplicate row, malformed label or mismatched identity.

Use the existing scoped three-arm scorer with its frozen settings, eligibility and denominator rules. Preserve BM25 as fallback. Retain negative findings and avoid tuning on these labels. Software checks, comparison and verification of the amended gate may support MVP acceptance. These judgments share possible model and development biases. They cannot establish independent scientific validation, generalization or production readiness. Live P4 actions retain exact grant, independent observation, isolation and recovery gates.

## Frozen run and limitations

The registration commit was a1bd54e. Run f1216db used the existing private d5d9044 input registration, verified against the scoped reader with the same corpus, model, encoder lock and application lock. The three fresh grading contexts used the default Codex model, GPT-6.1 Terra and GPT-6.2 Sol. A fresh fourth context reassessed the whole first shuffle without seeing other judgments. No paid inference API was used. Shared development context, common model ancestry and six positive queries limit interpretation.

The initial votes were unanimous for 46/48 pairs (95.83%). Both disagreements were between grades 1 and 2. The median gave 42 zero, two partial and four direct judgments. The fourth pass preferred direct on both disputes. All three individual ballots, the flagged reassessment and all four disputed-label combinations produced identical aggregate metrics. Each positive query had one relevant passage, so changing its nonzero grade cancels in normalized DCG. Two queries had no relevant passage.

| Arm | Recall@1 | Recall@5 | MRR | nDCG@5 | Empty-query abstention |
|---|---:|---:|---:|---:|---:|
| BM25 | 0.8333 | 1 | 0.9167 | 0.9385 | 0/2 |
| Exact cosine | 1 | 1 | 1 | 1 | 0/2 |
| Fusion | 0.8333 | 1 | 0.9167 | 0.9385 | 0/2 |

All three returned irrelevant candidates on both empty queries. The existing evidence verifier must still abstain on unsupported claims. Retain BM25 and the deterministic verification fallback. These observations support neither a general superiority claim nor a promotion or scoring change. The separate SciFact evidence and human study remain independent of this run.

The owner-private directory p3-ai-20261211 holds the shuffled inputs, four raw votes, SHA-bound receipt, CSV and full per-query output. The frozen CSV SHA-256 is `cde52bff3db8b98b21e5382e4d43dd7bb6652c146b4bcf0af6cd2d3defd6a956`. Two runs returned `095d0a61de93a92f5bc12ee53a64e7fc959c03e7c12f39742500135e453ba33f` and identical immutable reports. First-run batch times in milliseconds were 0.542 lexical, 7558.007 encoding including startup, 0.159 exact cosine and 0.078 fusion. Timing excludes database reads and metric calculation.

For an exact replay use clean f1216db with the registered socket lab and private files. Set the same encoder variables as in the [original study](../research/experiments/p3/README.md). This command always checks the original votes and refuses a conflicting frozen result.

```sh
.venv/bin/python -m research.experiments.p3.ai_mvp \
  "$HOME/AEGIS-private/p3-ai-20261211" \
  "$HOME/AEGIS-private/p3-study-d5d9044/study-inputs.json" \
  "$encoder_python" "$snapshot"
```

## Downstream decision and MVP disposition

The application returns BM25 passage references. Each passage search records an explicit abstention in the hashed provenance because the search cannot verify an answer. The regression runs frozen Q07 and Q08 against the six registered passages through the scoped resolver. Both return candidates and both abstain. This checks the evidence boundary only. Ranking abstention remains 0/2 in each arm.

The owner accepted the automated methodology for MVP engineering and limited the optional LangGraph dependency to isolated testing. The production worker retains its checkpoint and report contracts using bounded deterministic transitions. Independent human validation, generalization beyond the eight queries, and deployment readiness remain open.

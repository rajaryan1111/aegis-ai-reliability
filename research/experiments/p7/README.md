# Bounded offline P7 studies

The owner approved two independently preregistered studies for this milestone on 12 December 2026. The temporal and topology protocols in this directory specify distinct hypotheses, controls, budgets and rollback paths. The existing models environment is sufficient. Experimental modules have no product imports into the live API, executor or operator. Private fixtures, responses and reports stay outside Git.

Use a clean checkout of the preregistration commit and a new owner-private directory outside the repository. Run the four steps in order. Preparation seals model inputs and evaluator-only truth separately. Run uses only pinned inputs. Each variant gets one serial CPU worker, ≤1.5 GiB selected RSS, 120 seconds wall time, and the whole experiment gets 12 minutes. Keep at least 10 GiB free. An interrupted or over-budget arm is recorded as a failure. Do not restart held-out inference to replace an unfavorable result. Score only after sealing every variant outcome. Review recomputes the report from those receipts without inference.

```sh
umask 077
for step in prepare run score review; do
  "$python" -m research.experiments.p7.study "$step" "$private_study"
done
```

Use an empty output directory path for preparation. Freeze the source revision, dependency lock, runtime versions, host, input and code hashes before prediction. Predeclare one failure per eligible seed and case for an incomplete variant, with zero hit credit and unavailable runtime-specific measurements. Keep all negative or inconclusive findings. The owner authorized synthetic software evaluation only. Independent scientific evaluation and external distribution retain their existing gates.

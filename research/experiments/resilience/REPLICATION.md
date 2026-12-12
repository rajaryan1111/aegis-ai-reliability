# Reproducing the arrival study

Use the accepted repository revision containing this file. The prospective protocol and generator were frozen at 6c53bba993869eb9f069c6173ab92ee8c7d840da. [Read the protocol](README.md) before interpreting any output. The fixture source is [streams.py](streams.py). It generates owned synthetic arrays only. No operational data, account, token, model, network access or third-party Python package is required.

Use CPython 3.12 on macOS or Linux with the resource reserve in the protocol. The original interpreter was CPython 3.12.4 on Apple silicon. From the checkout root run the following in a private environment.

```sh
python3.12 -I -S research/experiments/resilience/replicate.py
```

This copies seven source modules into a clean temporary directory, runs with site packages and user Python paths disabled and deletes only its own disposable reproduction. It verifies the original SHA-256 pins before comparing metrics with a second scorer. The latter computes positions, top-k, coverage, false releases, risk, precision, calibration, Brier score and family counts independently of trial.py. The full report digest also checks the original bootstrap and shift calculations. This is same-author software verification. Independent replication requires a separate evaluator and environment. Numerical differences across Python or math library versions require investigation, never repinning a mismatch.

| Expected object | SHA-256 |
|---|---|
| Inputs and truth seal | 3e8ccdf70e88a0d9ad883c62653dc6aabde067504813981e8427144b1a2f258e |
| Fitted thresholds and calibration | a471387c10678d19a99858bff407419fbed91d4a2540ad9bf34daf2cf69a4ca4 |
| Decisions | a52b1aa1dd988a6974d7cd9624cf62c6eb0a2e3985507d14e66115223fcc2cad |
| Receipt | 77fd7b4738d21bdfdc868ff430050668b76306bb954b4ce2703d165370bdf828 |
| Report | 49ae8e63d26b15197061b50471be7fcd2f086f4235eb3f7b8c124b360c1f5af9 |

Success ends with `verified sealed inputs, fitted model, predictions, report and alternate metrics`. The resource log varies and is archived separately from deterministic results. To verify an authorized private restore without generating a new cohort, pass its directory as the sole argument. Never commit that directory or submit it to hosted CI.

The arrival candidate improved recovery of temporally sparse evidence. It failed the shifted calibration gate. Common channel drift led to competing sustained signals and excessive abstention. No production replacement follows. Any new hypothesis needs fresh data and a new protocol.

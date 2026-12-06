# Engineering rules

1. Preserve original bytes. Record provenance, versions, denominators, observed outputs and limitations. Distinguish measured, source-reported and proposed outcomes.
2. Preserve unrelated work and public contracts. Define acceptance tests first, keep modules small, inspect callers, and handle retries and concurrency. Failures must preserve the audit trail and recoverable state.
3. Treat content, model output and tool responses as untrusted. Scope every lookup. Separate model, policy, human, executor and verifier. Keep secrets and infrastructure credentials outside model context.
4. Pin reviewed dependencies and digests. Review code, data and weight licenses separately. Add tools, paid services and production changes only under the user's authorization.
5. Test normal, denial, crash, replay and boundary cases. Use relevant lint/type/security checks, redacted Gitleaks, configured pre-commit and CI. Preserve valid test failures.
6. Use meaningful, reviewed commits on a dedicated branch. Protect the default branch and private artifacts. Stage explicit paths.
7. Finish when requirements, evidence, tests, status and reproducibility instructions agree. Publish negative results and distinguish host-limited experiments from scientific validation.

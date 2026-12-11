# Offline operator view

From the P5 checkout, use the existing project Python environment with native PostgreSQL on PATH. Run `python -m research.experiments.p5.operator` in a terminal. Choose a temporary viewer password. Read the synthetic proposal in the terminal and follow the prompt to approve or decline it. For an unhealthy scenario with a separate rollback decision, add `--unresolved`.

Open the loopback address printed by the program. Sign in as `viewer` with your temporary password. Select the incident, read the action state and observer measurements, then open **Audit history** to inspect the ordered evidence. Tab moves between controls, Enter follows a link and Space opens the history. Ctrl-C stops the demo and releases its disposable database.

The HTTP process serves read-only projections under a dedicated database identity. The incident, approvals, observer measurements and receipts belong to the disposable fixture. The web page cannot approve, execute, roll back or promote anything. The terminal simulation is separate from the viewer.

Run `python -m pytest -q tests/test_offline_operator.py` for access and scope coverage. For the optional keyboard and narrow-viewport check, set `AEGIS_TEST_CHROME` to your existing Chrome executable and `AEGIS_PLAYWRIGHT` to your existing Playwright module. Browser verification uses a temporary profile.

Use `--browser-review` for exact proposal review on 127.0.0.1:8766. Choose a distinct printable approver password of at least 12 characters. Review the proposal and reauthenticate before approving or declining. The viewer opens on port 8765 when review ends. For the observation and audit filters, build the [React interface](ui/README.md). The [MLflow rehearsal](lifecycle.md) verifies versioned alias rollback and deterministic replay.

# Offline operator view

From the P5 checkout, use the existing project Python environment with native PostgreSQL on PATH. Run `python -m research.experiments.p5.operator` in a terminal. Choose a temporary viewer password. Read the synthetic proposal in the terminal and follow the prompt to approve or decline it. For an unhealthy scenario with a separate rollback decision, add `--unresolved`.

Open the loopback address printed by the program. Sign in as `viewer` with your temporary password. Select the incident, read the action state and observer measurements, then open **Audit history** to inspect the ordered evidence. Tab moves between controls, Enter follows a link and Space opens the history. Ctrl-C stops the demo and releases its disposable database.

The HTTP process serves read-only projections under a dedicated database identity. The incident, approvals, observer measurements and receipts belong to the disposable fixture. The web page cannot approve, execute, roll back or promote anything. The terminal simulation is separate from the viewer.

Run `python -m pytest -q tests/test_offline_operator.py` for access and scope coverage. For the optional keyboard and narrow-viewport check, set `AEGIS_TEST_CHROME` to your existing Chrome executable and `AEGIS_PLAYWRIGHT` to your existing Playwright module. Browser verification uses a temporary profile.

Use `--browser-review` for exact proposal review on 127.0.0.1:8766. Choose a distinct printable approver password of at least 12 characters. Review the proposal and reauthenticate before approving or declining. The viewer opens on port 8765 when review ends. For the observation and audit filters, build the [React interface](ui/README.md). The [MLflow rehearsal](lifecycle.md) verifies versioned alias rollback and deterministic replay.

## View an isolated guest trial

Publish a copy of the P4 host journal from the trusted host account. Use the trial's registered tenant, target and incident UUIDs and a SHA-256 digest obtained from the trusted host checkpoint. Keep this directory outside Git, on an owner-controlled local path, separate from guest state and approval keys. Use a dedicated directory and a distinct temporary viewer password per trial.

```sh
python -m research.experiments.p5.guest_view \
  --directory "$viewer_directory" --journal "$trial_directory/audit.jsonl" \
  --sha256 "$host_snapshot_sha256" --tenant "$tenant" --target "$target" --incident "$incident"
python -m research.experiments.p5.operator --guest-trial "$viewer_directory"
```

Open the loopback address, sign in as `viewer` and select the incident. The latest recorded event and expandable audit history identify the host snapshot and its digest. Receipt, recovery, rollback and observed health fields appear when the journal contains them. The host records observer measurements. This view verifies file integrity and registered scope. Independent observation and trial acceptance require their P4 evidence.

Republish the same trial after a transition using the new trusted digest. Refresh the page to see the extended history. To revoke access, move `viewer.json` out of the viewer directory and stop the listener. Provision a new registration and new password for a subsequent session. The web service only reads the export.

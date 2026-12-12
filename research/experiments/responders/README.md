# Responder study toolkit

[Recruitment brief for future authorized use](RECRUITMENT.md) · No enrollment or contact under the current software rehearsal.

[Preregistered protocol](PROTOCOL.md) · [Participant sheet](PARTICIPANT.md)

Only the automated rehearsal is authorized for this milestone. A person must never be enrolled through this repository without separate study authorization, consent, privacy review and an isolated workstation. Scripts and their outputs do not constitute participants.

## Coordinator workflow

Use the locked Python 3.12 environment. Keep all inputs, session directories, assignments and response files in restricted, non-synchronized local storage outside Git. Run as an unprivileged coordinator. Each block needs three separate first-cut packets from the fresh approved workload and a separately controlled reference key. Do not reopen prior benchmark archives. Supply the following verified inputs only.

- The packet file is a JSON array of three output records from the local investigation reader. Each has an opaque string ID, version 1, response counts, the E1–E6 observations and the generated summary, uncertainty, candidates, gaps and next check. Add `chart` from the P2 median comparator on the same cut. Never include raw headers, fault labels or arbitrary external documents. Review the projected text before allowing access.
- The controller key is a JSON object mapping each ID to an independently established disposition. Include exactly one of each of `release`, `dependency` and `abstain`. Only the coordinator reads it. Task views use a field allowlist and exclude source IDs and extra metadata.
- Every output directory must be new. Set the path variables privately. The commands below take paths, never credential contents.

```sh
umask 077
uv run --no-sync python -m research.experiments.responders dry "$NEW_REHEARSAL" \
  --packets "$OBSERVATIONS" --key "$REFERENCE"
uv run --no-sync python -m research.experiments.responders analyze "$NEW_REHEARSAL"
```

The equivalent private Python entry point is `dry_run(packets, key, directory)`. It assigns all 18 schedules, creates 54 tasks, scripts choices and durations independently of the key and verifies the accounting. Inspect `summary.json` for **software coverage only**. The nine unsafe test choices, nine invalid actions and nine timeouts are deliberately scripted. The terminal, response parser and timing boundaries also have focused tests in `tests/test_responders.py`. Neither the dry time values nor any between-view differences measure usefulness.

## Future authorized human feasibility block

1. Register the approved data handling period and withdrawal contact separately. Establish the correct labels and evidence rubric with independent reviewers before showing any cases. Freeze verified inputs and retain their hashes in coordinator custody. Rehearsal files cannot be reused.
2. Run the first command above using `prepare` instead of `dry` and choose a fresh directory. Keep `control.json` private. It binds task content, allocation and the evaluator key. Participant directories have random names. Assign them in the pre-randomized order, without replacement, to consenting responders. Track aggregate eligibility, recruitment, refusals, withdrawals and missingness separately under the approved policy. Do not write identifying information into this toolkit.
3. On an isolated unprivileged account with no access to the coordinator directory, source checkout or other participants, provide only one assigned `tasks.json`, a copy of `participant.py` and [the instructions](PARTICIPANT.md). Run the supplied script from a POSIX terminal. The consent prompt precedes case display. Keep the displayed session supervised, the task files read-only and the response location writable. Timing assumes a trusted workstation. It is no defense against someone who can edit the program or clock.
4. Return only the assigned anonymous `responses.jsonl` to the matching coordinator folder. No free text, names or raw keystrokes are collected. Separate consent administration from assignment data. Honor withdrawal and document attrition without retaining withdrawn responses. The scoring command includes only folders with a consent record. Once consent is recorded, incomplete tasks are counted at the cap. Foreign IDs, mixed origins, malformed artifacts and altered task digests reject analysis. Retain the failure for authorized review instead of silently dropping the session.
5. Run `uv run --no-sync python -m research.experiments.responders analyze "$STUDY"`. Counts use assigned tasks as the primary denominator. For localization, abstention, unsupported answers, citation coverage and false release attribution use `eligible`, `must_abstain`, `submissions`, `submissions` and `non_release`, respectively. Workload is optional self-reported difficulty. At a full block, the analysis resamples participants, preserving their three responses together. Intervals describe only this fixed task set. A complete study still needs independent adjudication and a larger, independently powered incident pool.

A private directory and write-once allocation protect against accidental disclosure. An administrator with write access can change both the manifest and its hashes. Production study operation, independent custody, respondent authentication and permission to distribute data are outside this toolkit.

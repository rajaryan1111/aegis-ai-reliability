# T06 local retrieval pilot

The local profile uses six short AEGIS-authored synthetic runbook passages and two development queries. Each passage is one document. The artifact contains its author, simulated acquisition time, validity, development rights and expected result IDs. The checks use zero-based indices. Review was automated. All text and expected results are visible to developers. The fixture registration is internal only.

| Input | SHA-256 |
|---|---|
| [Plain text](../../../fixtures/runbooks/pilot.json) | 255e11db1e0d534eaab8b2d7b86a79bd28ac8bc9152677f8f9aa7a38c476ae29 |
| [Headings](../../../fixtures/runbooks/headings.json) | b553e621f40528148f9becb44a65f7796257009526a40a23172d99a09548667f |
| MiniLM safetensors | 53aa51172d142c89d9012cce15ae4d6cc0ca6895895114379cacb4fab128d9db |

The cached [all-MiniLM-L6-v2 revision](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2/tree/c9745ed1d9f207416be6d2e6f8de32d1f16199bf) declares Apache-2.0. The separate encoder checks the snapshot directory and weights digest and uses offline CPU inference with remote code disabled. The original pilot trusted the host tokenizer and ML environment. The subsequent native packaging check below pins the tokenizer, configuration, weights and Python dependencies.

## Measured on 7 December 2026

| Revision and query | Target | BM25 order | Exact cosine order | Fused top five |
|---|---|---|---|---|
| 1 identifier | 0 | 0 | 0 3 2 5 1 4 | 0 3 2 5 1 |
| 1 paraphrase | 1 | empty | 4 1 5 0 3 2 | 4 1 5 0 3 |
| 2 identifier | 0 | 0 | 0 3 1 5 2 4 | 0 3 1 5 2 |
| 2 paraphrase | 1 | empty | 1 4 5 0 3 2 | 1 4 5 0 3 |

The original top-result assertion failed on the paraphrase. The memory passage ranked ahead of queue backlog. After observing that failure, revision 2 added a heading to each passage, keeping both questions and expected answers fixed. BM25 Recall@1 and MRR were 0.5 on each revision. Dense and fused Recall@1 rose from 0.5 to 1 and MRR from 0.75 to 1. With one relevant passage per question, dense and fused nDCG@5 were 0.815 and 1 respectively. This is a post-hoc comparison on two development queries. Independent blinded qrels, larger hard-negative sets and empty-relevance questions are pending.

Each dense ranking matched an independent normalized dot-product reference on all six eligible candidates. Four inaccessible passages carried vectors identical to the paraphrase query. Zero escaped into results. Revoking the queue passage removed it from subsequent dense reads. PostgreSQL role checks denied direct vector-table access. The optional profile recorded one pass and one failure on revision 1 and two passes on revision 2. Revision 2 took 2.06 seconds wall time and 106,414,080 bytes maximum test-process RSS with zero reported swaps. This excludes encoding and database memory.

## Reproduction

For dense database reproduction, use the [isolated PostgreSQL 16 and pgvector 0.8.7 staging procedure](../feasibility/README.md). Run from the repository root. The encoder has a [separate wheel lock](encoder/requirements-macos-arm64.txt) for CPython 3.12 on Apple Silicon. Supply the pinned snapshot directory, a fresh scratch environment path and the staged binary directory. Keep the generated vectors private.

```sh
uv venv --no-python-downloads --python .venv/bin/python "$encoder_env"
uv pip sync --no-config --default-index https://pypi.org/simple --only-binary :all: --require-hashes --strict \
  --python "$encoder_env/bin/python" research/experiments/p3/encoder/requirements-macos-arm64.txt
OMP_NUM_THREADS=1 TOKENIZERS_PARALLELISM=false "$encoder_env/bin/python" -I \
  research/experiments/p3/encode_pilot.py "$snapshot" --smoke
```

On 8 December the empty environment installed 45 distributions with no system site packages. Its dependencies passed `uv pip check`. An OSV batch lookup returned no known advisories for the 45 package/version pairs at check time. The lock SHA-256 is `eed5dba4739f510b303f5f75365bf357d1815f6d4e9b8e25f4aa793f448e0f63`. It was resolved with uv 0.13.10 from the [three direct pins](encoder/requirements.in) using `uv pip compile --no-config --no-python-downloads --python .venv/bin/python --only-binary :all: --generate-hashes --no-header --no-annotate --default-index https://pypi.org/simple`.

The encoder stages only the [ten pinned files](encoder/model-files.json) into a private directory before loading the model. Each cached file matched its size and Git blob identity or LFS SHA-256 from the [publisher's revision](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2/tree/c9745ed1d9f207416be6d2e6f8de32d1f16199bf). Only safetensors weights are enabled. A single packaging input produced a unit-length vector with 384 dimensions. The timed repeat with warm filesystem caches took 4.56 seconds and peaked at 477,528,064 bytes process RSS with zero reported swaps. The smoke check measures local loading and inference. It supplies no retrieval rankings or independent relevance evidence.

The Linux x86-64 CPython 3.12 [input](encoder/requirements-linux-x86_64.in) reuses the native versions and pins the official manylinux 2.28 PyTorch CPU wheel with its SHA-256. The [Linux lock](encoder/requirements-linux-x86_64.txt) contains 45 packages. Its SHA-256 is `9fd2d36a85a2672c6d0fbca327d1ee50d0da0bfac15a8711958b1ccf35e99fa1`. To regenerate it, use the compile options above with `--python-platform x86_64-manylinux_2_28` and the Linux input. OSV returned zero advisories for the 45 base package versions at lookup on 8 December.

On a Linux CPU host, run `bash research/experiments/p3/encoder/check_linux.sh` from the repository root. The [smoke check](encoder/check_linux.sh) installs wheel-only dependencies in a private scratch environment, checks the CPU build, downloads the allowlisted files at the frozen model revision and invokes the same single-input offline encoder. The existing Ubuntu push job runs the check when encoder files change. The job reports measured time, RSS, swaps and on-disk footprint.

[Ubuntu verification at 7752316](https://github.com/rajaryan1111/aegis-ai-reliability/actions/runs/48042166053) installed 45 wheels under CPython 3.12.16, passed the dependency check and encoded one packaging input into a unit-length 384-dimensional vector. The timed process took 8.96 seconds, peaked at 587,404 KiB RSS and reported zero swaps. The fresh environment and cache used 1,267,992 KiB combined at the final check. Free space at entry, after installation and after inference was 12,485,768, 11,386,948 and 11,212,040 KiB respectively. These are sampled disk measurements. The profile now requires 1.5 GiB packaging headroom above the 10 GiB reserve and reports the environment separately from other files. The [final space preflight at f96bb08](https://github.com/rajaryan1111/aegis-ai-reliability/actions/runs/48093942137) passed. Of 1,267,996 KiB remaining in the workspace after the smoke, 1,178,360 KiB was the installed environment and 89,636 KiB was other storage. Verified model staging had already been cleaned up at that measurement. The clean-install total exceeds the 1 GiB pilot scratch target if the environment itself is charged to that target.

The following commands rerun the development pilot only when needed. Use revision 1 for the original adverse result.

```sh
export AEGIS_PILOT_REVISION=2
export AEGIS_PILOT_VECTORS="$(mktemp)"
OMP_NUM_THREADS=1 TOKENIZERS_PARALLELISM=false "$encoder_env/bin/python" -I \
  research/experiments/p3/encode_pilot.py "$snapshot" > "$AEGIS_PILOT_VECTORS"
env PATH="$staged_bin:$PATH" .venv/bin/pytest -q -s tests/dense_profile.py
```

The core lab migration installs scoped passage reads. The operator can run `python -m aegis.lab dense` for a local database provisioned with the staged extension files. The optional profile loads fixtures into a disposable database. Runtime logins receive only scoped functions. The [local operator path](../../../docs/LOCAL_FOUNDATION.md) now registers the pinned headed corpus for scoped evidence reads. General steward ingestion is pending.

## Independent retrieval grading

The [blank grading packet](retrieval_grading.csv) pairs eight new English queries with all six headed passages. The blank file's SHA-256 is `e4b53237f6486b7e1033913d5a80c8e31abfb8375a0cf33c83cc8672f73d5aa1`. The queries were authored with knowledge of the development corpus. They support a small query-level assessment on familiar synthetic documents. They cannot establish generalization to new incidents or new documents.

Give an independent reviewer the blank CSV and the [reviewer instructions](GRADING_INSTRUCTIONS.md). Keep the packet internal. Each row contains one query and one passage. In a copy, fill only the grade column. Assign 2 when the passage directly answers the query, 1 when it provides relevant but incomplete evidence, and 0 when it provides no useful evidence for that query. Grade each pair on its own. Any number of passages can receive any grade, including zero for every passage. Candidate order varies deterministically by query and passage digest. The packet contains no model rankings or expected labels.

Freeze the completed grades before running retrieval for these queries. Reject missing, duplicate or extra pairs, modified text and grades outside 0/1/2. Count grades 1 and 2 as relevant for Recall@K and reciprocal rank. Use the ordinal grades for nDCG. Report all-zero queries separately for abstention. Retain the original two-query pilot as development evidence.

### Recruiting and collecting the review

Ask one colleague outside the project who can read English incident runbooks, such as an on-call engineer or technical support practitioner. Familiarity with operational language is enough. No machine-learning or spreadsheet expertise is required. Check independence privately before sharing the packet. A project contributor or someone exposed to study rankings cannot supply the independent review.

A neutral invitation is “Would you be willing to read eight short technical questions and judge how well six passages answer each one? You would work alone using a short written guide. Before I send the files, please tell me about any involvement in creating these materials or prior exposure to expected answers or rankings.”

Use an existing private, access-controlled transfer channel restricted to the named reviewer and evaluator, or hand the files over directly on encrypted storage. Confirm the recipient. Send only the two reviewer files, with no examples drawn from the study, baseline results, repository links or suggested number of positive grades. Receive the completed CSV by the same private route and collect the disclosure separately. Save both outside Git in the evaluator's owner-only directory. If a format correction is needed, return just the formatting issue to the original reviewer. Preserve the returned bytes and keep any correction separately.

### Evaluator handoff

#### Prepare the owned fixture on the evaluation Mac

The operator can check the existing encoder and all ten model files without a database, temporary model copy or inference. Run from the repository root in a private terminal. The encoder environment is temporary, so repeat the check before intake. On another qualified host, set the two paths to its existing locked environment and pinned snapshot.

```sh
encoder_python=/tmp/aegis-p3-encoder-env.kKSp0kMe/venv/bin/python
snapshot="$HOME/.cache/huggingface/hub/models--sentence-transformers--all-MiniLM-L6-v2/snapshots/c9745ed1d9f207416be6d2e6f8de32d1f16199bf"
"$encoder_python" -I research/experiments/p3/encode_pilot.py "$snapshot" --check-inputs
```

Reserve at least 10.25 GiB before initializing the private local PostgreSQL lab. Preparation and scoring need room for the 91,567,913-byte model stage above the 10 GiB reserve. Use `.venv/bin/python -m aegis.lab init` once for a fresh lab. An already initialized, stopped lab uses `.venv/bin/python -m aegis.lab start`. Preserve an existing running lab. After the checkout is clean, run these commands before collecting the CSV.

```sh
private_grade_directory="$HOME/AEGIS-private/p3-study-$(git rev-parse --short HEAD)"
mkdir -m 700 -p "$private_grade_directory"
.venv/bin/python -m research.experiments.p3.prepare_local_study "$private_grade_directory"
```

This operator-only command registers the six runbooks, ingests and replays the owned telemetry under tenant A, then verifies the incident and publishes the private manifest with the restricted reader. Retain the same lab, checkout and directory for scoring. The scoped corpus and study definitions must match the recorded manifest. Earlier manifests remain in their original private directories.

1. Select a human who had no role in developing the queries, passages or retrieval system and has had no exposure to expected labels or study rankings. Give them just `GRADING_INSTRUCTIONS.md` and `retrieval_grading.csv` as files. The repository and this evaluator protocol contain development results.
2. Before receiving grades, use a clean tracked checkout, the registered incident, a restricted reader in `AEGIS_RUN_DSN`, and an existing owner-only evaluator directory outside Git. Run the preparation command below. It verifies the six scoped passage identities and records their order, the incident, analysis commit, model revision, template digest and lock digests. It reads no grades and runs no rankings.

   ```sh
   .venv/bin/python -m research.experiments.p3.study_workflow prepare "$incident_id" "$private_grade_directory"
   ```

3. Collect the CSV and separate disclosure privately. Record the reviewer's identifier, date, involvement and prior exposure. An evaluator must decide whether independence is established. Return incomplete or invalid submissions to the reviewer before any ranking.
4. From the pinned checkout, use the qualified local encoder environment for the recorded platform lock and the pinned snapshot. After confirming independence, run the following command. The confirmation flag records a human decision at invocation. Keep the actual disclosure separately in private storage.

   ```sh
   .venv/bin/python -m research.experiments.p3.study_workflow finish "$incident_id" "$private_grade_directory" \
     "$completed_csv" "$encoder_python" "$snapshot" --independence-confirmed
   ```

The workflow checks the pinned inputs, freezes the exact returned bytes, binds the receipt to the input manifest, runs all three arms and saves the result. It atomically publishes owner-read-only `study-inputs.json`, `intake-receipt.json` and `comparison.json`. Identical retries verify the existing files. A different receipt cannot replace an earlier receipt or be scored in the same study directory. Each successful run writes a separate timing record linked to the result digest. Its monotonic batch durations cover BM25, encoding (including process startup), exhaustive cosine and fusion over the available orders. Database reads and metric calculation lie outside those stage measurements. Keep these records with the frozen grades and disclosure. The result includes per-query orders, counts, Recall@1/5, MRR, nDCG@5 and all-zero-query abstention. Take the outcome and operational fallback to the owner for a separate P3 decision.

For the local lab above, save the genuine returned file as `completed.csv` in the private directory and retain the separate disclosure. Once the evaluator has verified independence, use the same three path variables from preparation. Run the following block in a private operator terminal. It passes only the tenant reader connection to the evaluator process.

```sh
(
  set +x
  incident_id=$(.venv/bin/python -c 'import json, sys; print(json.load(open(sys.argv[1]))["incident_id"])' "$private_grade_directory/study-inputs.json") || exit 1
  AEGIS_RUN_DSN=$(.venv/bin/python -c 'from aegis.lab import STATE, connections; print(connections(STATE)["a_reader"])') || exit 1
  export AEGIS_RUN_DSN
  .venv/bin/python -m research.experiments.p3.study_workflow finish "$incident_id" "$private_grade_directory" \
    "$private_grade_directory/completed.csv" "$encoder_python" "$snapshot" --independence-confirmed
)
```

### Individual evaluator commands

Use the [grading intake command](freeze_grades.py) on the evaluator's machine after independent review. Supply the completed regular CSV file and an existing private directory owned by the evaluator (mode 0700). Keep both outside Git working trees. Intake checks the physical parent directories of the submitted CSV and freeze destination for a `.git` directory or worktree marker file. The evaluator applies the same check when reading frozen grades. Save the printed receipt and subsequent report in the private evaluator directory.

```sh
(
  set -C
  umask 077
  .venv/bin/python research/experiments/p3/freeze_grades.py "$completed_csv" "$private_grade_directory" \
    > "$private_grade_directory/manual-intake.json"
)
```

The command checks all 48 pairs against the pinned blank template and accepts only literal grades 0, 1 and 2. Row order may vary. A successful run publishes the exact submitted bytes as a read-only, SHA-256-named CSV and prints a receipt containing the template digest, submitted digest and pair count. Preserve the receipt separately before ranking. Repeating the command verifies the existing file. File validation establishes content integrity. Reviewer identity and independence must be established separately.

### Score the scoped lexical baseline

Register the six headed passages for the chosen incident’s tenant before receiving grades. After independent grading and freeze, use that registration for scoring. On the evaluator's machine, set `AEGIS_RUN_DSN` to the lab's restricted reader over its local Unix socket. Use the grade digest from the retained intake receipt and keep the output in the private evaluator directory.

```sh
.venv/bin/python -m research.experiments.p3.evaluate_retrieval \
  "$incident_id" "$private_grade_directory" "$grades_sha256"
```

Use the report only when the command exits successfully. The evaluator verifies the frozen bytes, file permissions and all query–passage pairs. BM25 receives the blank template's query text and the six reviewed passages visible to the reader at the incident cut. It uses the native tokenization, scoring and passage-UUID tie order. If the authorized corpus differs at the final check, evaluation stops. Per-query output records ranked passage digests, relevant and retrieved counts, hits, first relevant rank, DCG and ideal DCG. Macro Recall@1, Recall@5, MRR and nDCG@5 average over queries with relevant passages. All-zero queries have a separate abstention numerator and denominator. Undefined rates are JSON null. The report digest covers the sorted, compact JSON before adding `result_sha256`.

The scorer has been exercised with invented queries and labels. Independent study scores remain pending. The separate two-query development results above retain their original status.

### Compare BM25, exact cosine and reciprocal rank fusion

After freezing the independent grades, run all three arms together using the local reader, the Python executable from the qualified encoder environment and the pinned snapshot directory. Retain the report with the receipt, Git revision and platform lock in the evaluator's private directory.

```sh
grades_sha256=$(.venv/bin/python -c 'import json,sys; print(json.load(sys.stdin)["grades_sha256"])' \
  < "$private_grade_directory/manual-intake.json")
(
  set -C
  umask 077
  .venv/bin/python -m research.experiments.p3.evaluate_retrieval \
    "$incident_id" "$private_grade_directory" "$grades_sha256" \
    --compare "$encoder_python" "$snapshot" > "$private_grade_directory/manual-comparison.json"
)
```

Accept the receipt and report only after their commands exit successfully. Both scoring profiles record the six passage digests in ascending passage-UUID order in `passage_sha256_by_uuid_order`. This preserves the actual tie order for replay. The result digest covers this field. Verify the archived report by hashing its sorted, compact UTF-8 JSON with the `result_sha256` field removed and comparing against that field.

The evaluator checks the frozen grades, the scoped database registration and all six registered document and passage identifiers before encoding and verifies the corpus again before returning a result. The isolated CPU process receives only the six passage bodies, followed by the ungraded query texts. It verifies the ten model files. The parent checks the weight digest, vector count, 384 dimensions and unit norms, and rechecks corpus access before returning results.

The `scoped-exact-comparison-v1` profile computes cosine order exhaustively in Python over the authorized passages. Equal scores use ascending passage UUID. This measures offline ranking quality. The pgvector query path has separate development evidence above. BM25 and fusion reuse the native ranking functions. Fusion adds reciprocal ranks with constant 60 and returns up to five passages. Dense retrieval returns all six. Both arms always return candidates for a complete pool, so every all-zero query counts as a failed abstention for those arms. The comparison records the model revision and weight digest plus the rankings, counts and metrics for each arm.

A separate pgvector parity control ran the scoped native dense and fused paths against the three-arm evaluator on the same six registered documents. Two invented queries used orthogonal unit vectors with repeated document directions. Both complete dense orders and both top-five fused orders matched, including UUID tie-breaking. This is software validation on invented inputs. The independent eight-query study awaits human grading.

### If a reviewer is hard to find

An eligible volunteer can complete the existing packet in several sittings. Before sharing it, ask whether they helped create the retrieval system, questions or passages, or have seen expected answers or rankings. A colleague can introduce an eligible reviewer without handling the grades. The owner can hand the evaluator the two returned files by private path. The evaluator handles file checks, receipt creation and scoring. Ask the reviewer to correct their own file if validation fails.

Two possible amendments address different constraints. Both require a prospective owner decision before any labels or rankings are examined.

- If several independent volunteers can each spend a little time, assign whole queries to named reviewers in advance. Keep all six passages for each query together. Specify assignment, independence checks, completion rules and any overlap for assessing disagreement. Reviewer differences would then affect comparisons across queries. The current single-reviewer intake would need new provenance records.
- If no volunteer is available, propose a separate retrieval benchmark with existing independent human judgments. Preselect a rights-cleared collection, its exact topics, documents, human judgments and treatment of unjudged documents. Fix metrics and resource limits before running any system. This measures performance on that collection. The local eight-query study would still have 0/48 independent grades. Check the origin of judgments when choosing a collection because some published tracks mix manual and machine-assisted assessment. [NIST TREC collections](https://trec.nist.gov/faq.html) · [TREC assessment conditions](https://trec.nist.gov/data/rag2024.html)

AI labels, project-author labels and invented fixtures have no standing as independent human judgments in this study. The separate causal-judge calibration retains its own reviewers and acceptance criteria.

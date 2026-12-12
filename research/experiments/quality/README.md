# Engineering quality milestone · prospective criteria

Use the previous engineering judgments as anchors. There was no calibrated numerical rubric. Keep each score unchanged unless a demonstrated gap closes on the same task. Allow 0.1 per distinct verified improvement, at most 0.3 per category. Require repeated evidence across environments and no material untested requirement for 9.5. The overall anchor of 8.7 can gain 0.1 for each gate passed below. This is a self-assessment.

1. Replay correctness and accessibility. All 36 case and minute combinations match, navigation restores state, and the authenticated browser matrix has no horizontal overflow. Check both themes, keyboard, narrow screens and error recovery. Record three matched reloads, LCP and CLS. Require median LCP ≤2500 ms and CLS ≤0.1.
2. Delivery and isolation. Verify release contents, domain denial and authenticated operation, local contract tests, final Linux CI and post-merge smoke. No new dependencies, exposure or paid services.
3. Diagnosis. Require a positive lower paired 95% limit against the strongest deterministic comparator, no unsupported responses, and independent replication before awarding overall improvement for AI.

Architecture and code quality require fewer coupled states and enforced schemas. Reliability requires real browser and failure tests. Security requires fail-closed policy and negative tests. Reproducibility requires pinned and independently replayable computations. Scientific strength requires uncontaminated comparisons and generalization. Production requires operations and recovery under representative load. Complexity and innovation require new demonstrated capability. Portfolio quality requires an inspectable, accurately scoped walkthrough.

## Frozen exploratory probe

P6's final calls all abstained normally. A six-service sort, exact number copying and evidence selection were bundled. Passage choice was channel based, and even the arm without passages abstained. These observations do not establish an internal cause. P7 topology evaluation used two snapshots and the generator injected weaker secondary effects. The deviation control already saturated the sample. A distinct stress test asks whether temporal support helps when a single distractor spikes.

Use new standardized observations only. Two systems, six anonymous services, three channels and three consecutive cuts. Development seed 81031 has four examples. Holdout seed 91073 has 12 single persistent events, six with a larger last-cut distractor, plus two ties and two quiet controls. Shuffle service identities and case order. Development checks execution only. Freeze code before generation, seal inputs separately from evaluation labels and run each case once. Exclude gold and split identity from prompts. No tuning or promotion. These fixtures test the rule, not external validity.

Compare latest peak and median-of-three with the same score ≥3 and margin ≥1 requirements. Compare Qwen on the P6 E instruction with latest changes versus one service/channel selection on per-channel temporal medians. Verify structure and cited channel against source observations. No substitution for model failures or abstention. This bundled change cannot identify a prompt-only effect. Model controls share CPU-only llama-completion, ChatML, temperature 0, seed 17, 2 threads, 2048 context and 160 output tokens. Alternate order. Stop at 40 calls, 20 seconds per call or 10 minutes total. Check 10 GiB free and 2 GiB peak child RSS. Preserve failures. Keep owner-private output outside Git.

Primary endpoint is correct released service / all 12 positives. Compare compact vs median with 10,000 paired resamples within system, seed 17. Also report coverage, selective risk and control false positives. No calibrated probabilities. No credit for empty or invalid answers. Recompute without inference. Keep P6, P7 and product defaults unchanged.

**Pre-holdout runtime correction.** Eight development completions failed during Metal initialization even with zero GPU layers. Keep all eight failures. An independent one-token runtime check succeeded with explicit CPU device selection and offloading disabled. Use these flags for the original 32 reserved held-out attempts. No development retries or changes to predictions, prompts or acceptance thresholds. The resource measurement is process-wide child high-water RSS, not incremental arm memory. Input pins are checked before generation. The procedure uses exclusive files and refuses an existing output directory.

## Output transport correction · independent second sample

The initial instrument at 5e37fee recorded 32 empty stdout streams. Its sealed receipt remains a failed software run, unsuitable for judging the model. A neutral JSON control with and without log suppression isolated the cause. Remove log suppression, accept only one complete JSON object with an optional exact JSON fence and CLI end marker, reject duplicate keys and retain all schema and evidence tests. Retain both original prompts. Do not regenerate the original observations.

Before generating new cases, freeze a second independent diagnostic under the same comparisons and scoring. Development seed 76109, one case per system. Require four nonempty captures or stop. Seed 84197, two systems, three persistent incidents per system with one isolated stronger late distractor in each, one ambiguity control and one quiet control in total. Persistent values are [6 + system, 5, 6], late distraction is 10. Maximum four development and 16 test calls, serial, 20 seconds each, total wall caps 70 and 300 seconds respectively. Use only this new set to assess the corrected instrument. This is a small exploratory follow-up, with no model promotion. No further tuning or inference rounds.

## Reproduction and limitations

The two frozen remote revisions are `5e37fee` (failed capture) and `323acef` (corrected). The local commits recorded in receipts have equivalent trees. For the corrected run, use Python 3.12 in the existing models environment on the qualified Mac. Both the CLI binary from the reviewed b13171 archive and the local Qwen GGUF are hashed before use. CPU startup is included in each call. The post-study type cleanup leaves the reproduced score unchanged.

Use `python -m research.experiments.quality.probe score "$existing_private_directory"` for receipt verification and offline scoring. Compare the receipt and score against trusted hashes in the worklog. No inference is required. For an independent reproduction on a qualified host only, use a clean checkout of the frozen revision and new private directories outside Git. Run the same command with `dev` instead of `score`, confirm all four development output fields are nonempty, then use `test` once with a different directory. Never replace failed cases. The generator has access to labels. The subprocess receives only standardized measurements and a fixed instruction. The CLI probe differs from the P6 JSON server. It cannot explain the internal cause of an abstention. Confidence calibration is unavailable for categorical abstain/select outputs. The tiny balanced control set and injection rule preclude claims about field rates.

## Browser regression

Use the locked Python project and a local Node environment with Playwright and Chromium already installed. No credentials, server or network connection are needed. From the repository root run the following.

```sh
python -m research.experiments.quality.browser_cases | node --input-type=module -e '
import { chromium } from "playwright";
import { verifyReplay } from "./research/experiments/quality/browser.mjs";
let input = "";
for await (const chunk of process.stdin) input += chunk;
const browser = await chromium.launch();
try { console.log(await verifyReplay(await browser.newPage(), JSON.parse(input))); }
finally { await browser.close(); }'
```

The harness supplies actual WSGI responses to the browser at an isolated test origin. It checks all case-minute combinations against the rendered counts, chart, service rows, ranking and history. Only fault tests replace responses with explicit denials, bad data and an unavailable service. The lab measurements cover rendering. Check hosted authorization, headers and network behavior separately.

# Advanced diagnostic intelligence and product qualification

Owner approval, 13 December 2026 IST, after PR #16 at
`4e81ddf45e9e8ba0f48bf8a143fcc3d2ba4c8c97`. Read-only. Preserve [RS2](../stack/RESULTS.md)
including its failed result. No promotion, recovery changes, human contact, paid
services, model downloads, public release, private evidence upload or pilot.

## AD1–2 · preregistration before sampling

Use the same instrumented three-service HTTP application and accepted decision
rules, local rollout clock and official Prometheus 3.17.0. V2 executes a
controlled synchronous lookup. This tests a revision-specific intervention in
one codebase. It is not an independently built binary or a GitHub deployment.
The previous sealed fixtures stay closed. Development uses constructed unit
inputs. One disjoint validation batch exercises wiring. Freeze code before
one sealed run of four independently shuffled batches, new random delays and
fresh requests. No fitting, reseeding for a better score or retesting misses.
Keep labels and intervention schedules in the controller and signed plan.
Pass only eligible observations and changes to inference. A separate command
opens the key after all receipts are sealed. This is procedural separation
on one machine. Archive interrupted batches, stop and report incomplete runs.

Each batch uses 15 windows of 16 baseline and 16 subsequent requests with
eight randomly interleaved v2 exposures balanced across four time blocks.
Use actual spans and recordings. All cases include a real local switch.
Validation uses distinct delays. Sealed families and expected first disposition:

| Family | Intervention | Expected |
|---|---|---|
| release | v2 wait 70–100 ms | release, checkout |
| restart | restart monitor, wait for new up, v2 wait 72–102 ms | release, checkout |
| shifted-release | elevated stable inventory plus v2 wait 74–104 ms | release, checkout |
| shared | inventory delay 36–54 ms across revisions | dependency, inventory |
| cascade | inventory failures and wait propagated through parents | dependency, inventory |
| gradual | inventory wait rises from 8 ms by 4–6 ms/order | dependency, inventory |
| local | gateway wait 38–56 ms across revisions | service, gateway |
| dual | inventory and v2 waits together | abstain, inspect both |
| missing | v2 wait with inventory withheld | abstain |
| delayed | v2 wait with delayed scrape publication and inventory arrivals | abstain, then release on reversed arrival |
| confounded | only inventory slow on v2 traffic | abstain |
| quiet | baseline traffic | healthy |
| noise | two isolated waits | healthy |
| drift | common small extra wait, 3–6 ms per hop | healthy |
| shifted | stable elevated inventory in both windows | healthy |

Measure disturbance as any affected service, including upstream symptoms.
Controls are the last four. Positive single-source coverage and top-1 use
all seven resolvable cases per batch, abstentions count as misses. Also report
all-incident coverage, selective error among issued leads, erroneous holds,
and precision and recall for isolated v2, plus intervention recall including
dual, missing and delayed. Count attribution against all other cases and
against truly coincidental exposures. No credit for universal abstention.
Never include later versions in first-cut denominators. Report Wilson 95%
intervals on pooled binary proportions, descriptive only given repeated
families. Report onset proxy, actual switch-to-written-decision and projection
latencies separately. Check every signed version and factual citation.

Compare P2 max deviation, earliest service threshold crossing, and observed
parent-child exclusive duration/error excess ranking on eligible first cuts.
Use three candidates, stable service order for ties, top-1, top-2 and mean
reciprocal rank. Test whether the latter can also surface both dual signals
without forcing a single diagnosis. Treat a revision contrast explained by
its child as confounded. Flag elevated reference medians at 25 ms and broad
small shifts across all three services separately. The production engine
emits no probabilities. For an offline calibration stress test use the
fraction of four chronological request groups agreeing with the exclusive
rank leader as a proxy for correctness. Report Brier and fixed-bin absolute
calibration error ([0,.5), [.5,.75), [.75,1), {1}) with bin sizes. Small
samples and non-independent votes preclude any probability or promotion claim.
The earlier failed shift-aware gate stays closed.

**Local gates.** Require ≥90% detection precision and recall, ≥90% eligible
coverage and localization, ≥90% isolated release precision and recall, zero
false releases or wrong issued leads, all required holds, late recoveries,
fresh restarts, references and signed replays. A failed gate remains failed.
Shadow ranks and calibration are exploratory only. No canonical T04/T05,
human, external or promotion gate is replaced.

## AD3–4 · application boundaries

Use a separate loopback authority with short-lived read credentials against
real monitoring. Require denial for stale, withdrawn and insufficient access,
no redirects, no secret persistence in packets, bounded requests and clean
recovery. Check anonymous hosting from a clean client and signed-in readiness
and billing through authorized views only. Preserve protected deployment.
Measure a bounded comparison and export task, keyboard and mobile behavior,
offline failure and study readiness. Reuse the prior sustained results.
Require standard CI, checks, private receipts, and record outstanding gates.

One native serial workload, vendor binaries below 1 GiB, scratch below 1 GiB,
aggregate sampled RSS below 2 GiB and free disk above 10 GiB. Use existing
two-sample stop below 10% available or swap growth over 768 MiB, 15-minute
capture ceiling and per-source limits. Use owner-only receipts under existing
30-day retention. No raw case data in Git. One viewer, no new database or agent.

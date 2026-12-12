# RS2 follow-up · restart readiness, declared after the negative result

The sealed capture at 81a6684 remains the primary result. The isolated release
abstained at 18:26:58 UTC, two seconds after restarting the TSDB. Zero rows
arrived. The next case had four rows. The initial helper accepted any successful
`up` instant value. Prometheus can return a prior scrape after reopening its WAL.
This hypothesis concerns controller readiness only. Leave diagnosis thresholds,
timing gates, archive decisions and comparator unchanged.

Before any new capture, specify one separate regression. Prime a fresh monitor
with healthy traffic, restart with the same TSDB and measure the first successful
up time and its sample timestamp. A historical up must not release the workload.
Require a new successful scrape after restart, then a different v2 rollout
(101 ms lookup and a different balanced traffic order) with complete measurements,
matching OTel and official gauges, checkout identified as a candidate and a
verified signed replay. Record the readiness interval and any failures. Do not
pool this targeted check with the original denominator. No further tuning.

Use these fresh complete packets for a separate responder compatibility check if
the sealed guided release lacked its source data. Preserve the initial rehearsal
as an incomplete evidence condition. No human comparisons will be inferred.

# Qualify an independently administered monitoring reader

Use this runbook only with a separately authorized administrator and a dedicated
test tenant. Agree on project scope, allowed service labels, two endpoints,
purpose, retention, withdrawal and a time window first. The administrator
controls grants and a disposable monitoring target. The reader runs the
commands. Never disrupt production, send grants to a different host or make
a write request to discover whether it would succeed.

## Prepare two registrations

Follow [source onboarding](INTEGRATION.md#connect-an-authorized-source). Keep
two owner-only Prometheus registration files in a private, unsynchronized
directory. Use matching service maps, different host or port pairs, separate
absolute token file paths and a meaningful freshness bound such as 30 seconds.
Use HTTPS with verified public addresses. Numeric loopback is for owned tests.
The command uses only the four configured recording gauges from the latest
60 seconds. Leave GitHub and Grafana out of these registrations to avoid
contacting unrelated services during denial tests. Where separately authorized,
check the original combined registration with `python -m aegis.live check`
and verify the Grafana service, UTC range and signed-in view using the
[existing procedure](STACK.md).

Use the locked environment. The directory for this run must be new. Run each
step separately in a private shell. The commands never issue, withdraw, change
or print a credential.

```sh
umask 077
private_dir="$HOME/AEGIS-private"
primary="$private_dir/primary.json"
alternate="$private_dir/alternate.json"
study="$private_dir/reader-trial-01"
uv run --no-sync python -m scripts.qualify_reader register "$study" "$primary" "$alternate"
```

Registration binds the two source identities without connecting. At each
checkpoint below, use the existing secure provisioning process to atomically
replace the relevant token file with the designated grant. Keep it owner-only.
Do not change a file during a request. The administrator must independently
confirm read scope and lack of write permissions from the grant policy. Keep
grant identifiers and provider audit logs separate from reader output.

| Step | Administrator and reader preparation | Expected |
|---|---|---|
| read | Initial read grant A and fresh samples | ok |
| rotate | Replace A with a distinct read grant B | ok |
| revoke | Withdraw A at the provider, then present A on the original endpoint | denied |
| restricted | Use a distinct test grant C without query permission | denied |
| offline | Restore B. Administrator isolates only the disposable test listener | unavailable |
| recover | Restore service. Wait for each mapped service to publish a new observation after the failed check. Keep B | ok |
| move | Use only the alternate registration and an endpoint-specific grant D | ok |

For each of the first six steps set `stage` to the exact step name, then run
the primary command. Run the last two commands after the primary sequence.

```sh
stage=read
uv run --no-sync python -m scripts.qualify_reader "$stage" "$study" "$primary"
```

```sh
uv run --no-sync python -m scripts.qualify_reader move "$study" "$alternate"
uv run --no-sync python -m scripts.qualify_reader verify "$study"
```

Stop on any nonzero exit. A measured mismatch is retained and prevents
continuation. Keep the failed trial and investigate before any fresh trial.
Verification checks the signed sequence offline. Receipts store source and
response digests, arrival times and study-specific keyed credential tags for
equality checks. Keep all receipts and keys private. Preserve a redacted
summary only where authorized. The 30-day reader limit does not delete files.
Follow the agreed retention policy, remove trial keys at expiry and withdraw
all temporary grants.

## What counts as independent evidence?

Match the read times and roles against the administrator's records. A generic
denial can include certificate, routing, registration or access failures.
An unavailable response can also indicate throttling. Require provider
confirmation of withdrawal, the reason for each denial, the controlled outage
and fresh recovery before reporting success. A successful GET alone cannot
prove absence of write access. Clock alignment matters for the freshness check.
The local tests use two owned HTTP peers. They verify command behavior only.
No independent infrastructure or administrator participated in that check.

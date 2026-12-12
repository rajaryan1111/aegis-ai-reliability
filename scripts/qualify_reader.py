"""One bounded, owner-registered Prometheus read per administrator checkpoint."""

import argparse
import hmac
import json
import os
import re
import time
from pathlib import Path
from urllib.parse import urlsplit
from uuid import UUID

from aegis.live.archive import Archive, write_private
from aegis.live.ledger import signed, verified
from aegis.live.session import digest, source_id
from aegis.live.sources import Config, fetch, load_config
from aegis.live.sources.config import private

EXPECT = {
    "read": "ok",
    "rotate": "ok",
    "revoke": "denied",
    "restricted": "denied",
    "offline": "unavailable",
    "recover": "ok",
    "move": "ok",
}


def _endpoint(cfg: Config):
    origin = urlsplit(cfg.prometheus)
    return origin.hostname, origin.port or (443 if origin.scheme == "https" else 80)


def register(root: Path, primary: Path, alternate: Path):
    first, second = load_config(primary), load_config(alternate)
    if (
        any(
            c.github or c.grafana or not c.prometheus_token_file
            for c in (first, second)
        )
        or first.prometheus_token_file == second.prometheus_token_file
        or _endpoint(first) == _endpoint(second)
        or first.services != second.services
    ):
        raise ValueError("use two distinct registered readers and matching services")
    root.mkdir(mode=0o700)
    a = Archive.create(root)
    a.write("plan", {"primary": source_id(first), "alternate": source_id(second)})
    write_private(root / "owner", a.id.bytes)


def _history(root: Path, until: str):
    a = Archive.open(root, UUID(bytes=private(root / "owner", 16)))
    plan = a.read("plan")
    previous = digest(plan)
    rows = {}
    for name, expected in EXPECT.items():
        if name == until:
            if (a.directory / name).exists():
                raise ValueError("stage already measured")
            break
        if not (a.directory / name).is_file():
            raise ValueError("missing prior stage")
        record = verified(a.id, a.key, private(a.directory / name, 4096))
        if (
            record["name"] != name
            or record["previous"] != previous
            or record["status"] != expected
        ):
            raise ValueError("unexpected stage result")
        previous = digest(record)
        rows[name] = record
    return a, plan, previous, rows


def _tag(a: Archive, cfg: Config):
    if not cfg.prometheus_token_file:
        raise ValueError("missing token file")
    token = private(Path(cfg.prometheus_token_file), 4096).strip()
    if not re.fullmatch(rb"[A-Za-z0-9._~+/=-]+", token):
        raise ValueError("invalid credential")
    return hmac.digest(a.key, b"reader/v1\0" + token, "sha256").hex()


def qualify(root: Path, name: str, config: Path) -> str:
    if name not in EXPECT:
        raise ValueError("unknown stage")
    a, plan, previous, rows = _history(root, name)
    cfg = load_config(config)
    if source_id(cfg) != plan["alternate" if name == "move" else "primary"]:
        raise ValueError("unexpected scope")
    tag = _tag(a, cfg)
    reuse = {"revoke": "read", "offline": "rotate", "recover": "rotate"}.get(name)
    if reuse:
        if tag != rows[reuse]["tag"]:
            raise ValueError("expected earlier grant")
    elif any(r["tag"] == tag for r in rows.values()):
        raise ValueError("expected new grant")

    end = int(time.time())
    data = fetch(cfg, end - 60, end)["prometheus"]
    status = data["status"]
    if not hmac.compare_digest(tag, _tag(a, cfg)):
        status = "changed"
    if name == "recover" and status == "ok":
        fresh = {
            r["service"]
            for r in data["rows"]
            if r["observed_s"] > rows["offline"]["arrival"]
        }
        if fresh != set(cfg.services.values()):
            status = "stale"
    record = {
        "name": name,
        "previous": previous,
        "tag": tag,
        "status": status,
        "arrival": data["arrival_ns"] / 1e9,
        "digest": data["digest"],
    }
    write_private(a.directory / name, signed(a.id, a.key, record))
    return status


def verify(root: Path) -> dict:
    """Offline verification only. Denials still need independent provider logs."""
    *_, rows = _history(root, "verify")
    return {name: record["status"] for name, record in rows.items()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=["register", *EXPECT, "verify"])
    parser.add_argument("root", type=Path)
    parser.add_argument("configs", nargs="*", type=Path)
    args = parser.parse_args()
    os.umask(0o077)
    if os.geteuid() == 0:
        raise SystemExit("Use an unprivileged reader.")
    expected = {"register": 2, "verify": 0}.get(args.stage, 1)
    if len(args.configs) != expected:
        parser.error(f"This stage takes {expected} registration files.")
    if args.stage == "register":
        register(args.root, *args.configs)
        print("Registered two scopes. No network request made.")
    elif args.stage == "verify":
        print(json.dumps(verify(args.root)))
    else:
        status = qualify(args.root, args.stage, args.configs[0])
        print(json.dumps({args.stage: status}))
        if status != EXPECT[args.stage]:
            raise SystemExit("Unexpected result retained. Stop and review the source.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, TypeError, KeyError, RuntimeError):
        raise SystemExit(
            "Check registration, permissions, grant, order and receipt integrity."
        ) from None

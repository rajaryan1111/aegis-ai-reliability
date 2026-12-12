"""Owner-only integration entry point. Browsers never configure or initiate network pulls."""

import argparse
import json
import os
import time
from pathlib import Path
from uuid import UUID

from aegis.live.archive import Archive, write_private
from aegis.live.ledger import SERVICES
from aegis.live.session import Session, restore, source_id
from aegis.live.sources import Config, fetch, load_config
from aegis.live.viewer import Viewer

ROOT = Path.home() / "AEGIS-private" / "integration"
CONFIG = ROOT / "sources.json"


def setup(path: Path):
    path.parent.mkdir(mode=0o700, exist_ok=True, parents=True)
    template = {
        "prometheus": "http://127.0.0.1:9090",
        "services": {s: s for s in SERVICES},
        "step_s": 5,
        "fresh_s": 30,
    }
    write_private(path, (json.dumps(template, indent=2) + "\n").encode())
    print(f"Edit {path} locally. Map recording labels to services. Then run check.")


def capture(
    archive: Archive, config: Config, start: int, end: int, previous: Archive | None
):
    session = Session(archive, source_id(config), previous)
    response = fetch(config, start, end)
    session.append(response, start, end, time.time_ns(), len(session.packets) + 1, 1)
    session.seal()
    return session.packets


def serve(archive: Archive, demo: bool):
    with Viewer(archive.directory) as viewer:
        print(f"Open http://127.0.0.1:{viewer.port}/")
        print(f"Read the temporary local code from {viewer.code_path}", flush=True)
        if demo:
            from research.experiments.integration.lab import collect

            print(
                "Owned HTTP lab starts in 10 seconds. No configured sources will be contacted.",
                flush=True,
            )
            time.sleep(10)
            collect(archive, viewer=viewer)
        else:
            viewer.update("recorded", restore(archive))
        print(
            "Recorded evidence ready. Access ends after 15 minutes. Stop with Ctrl-C.",
            flush=True,
        )
        while time.monotonic() < viewer.expires:
            time.sleep(0.5)


def main():
    parser = argparse.ArgumentParser(description="Local read-only investigation")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser(
        "demo", help="Run owned HTTP services and compatible source peers"
    )
    for name in ("view", "verify"):
        commands.add_parser(name).add_argument("run", type=UUID)
    for name in ("setup", "check", "collect"):
        p = commands.add_parser(name)
        p.add_argument("--config", type=Path, default=CONFIG)
        if name != "setup":
            p.add_argument("--end", type=int, help="UTC Unix second, defaults to now")
            p.add_argument("--seconds", type=int, default=60)
        if name == "collect":
            p.add_argument("--previous", type=UUID, help="Earlier same-source run")
    args = parser.parse_args()
    if os.geteuid() == 0:
        parser.error("Use a non-root account.")
    if args.command == "setup":
        setup(args.config)
        return
    if args.command in ("verify", "view"):
        archive = Archive.open(ROOT, args.run)
        if args.command == "verify":
            print(f"Verified {len(restore(archive))} recorded decisions.")
            return
    elif args.command == "demo":
        archive = Archive.create(ROOT)
    else:
        config = load_config(args.config)
        end = int(time.time()) if args.end is None else args.end
        start = end - args.seconds
        if args.command == "check":
            data = fetch(config, start, end)
            ok = True
            for name in ("prometheus", "github"):
                record = data[name]
                print(f"{name} · {record['status']} · {record['message']}")
                if name == "prometheus" or config.github:
                    ok &= record["status"] == "ok"
            if not ok:
                raise SystemExit(1)
            return
        parent = Archive.open(ROOT, args.previous) if args.previous else None
        archive = Archive.create(ROOT)
        capture(archive, config, start, end, parent)
    print(f"Private run {archive.id}", flush=True)
    serve(archive, args.command == "demo")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("Stopped. Completed records remain private.")
    except FileExistsError:
        raise SystemExit(
            "File already exists. Edit the private file instead of overwriting it."
        ) from None
    except (ValueError, OSError, RuntimeError):
        raise SystemExit(
            "Stopped safely. Check owner-only files, range, available resources and verified run ID. See docs/INTEGRATION.md."
        ) from None

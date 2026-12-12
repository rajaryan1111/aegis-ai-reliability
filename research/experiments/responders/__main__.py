"""Coordinator entry point. Keep all inputs in the trusted private workspace."""

import argparse
import json
from pathlib import Path

from aegis.live.ledger import read_private

from . import analyze, dry_run, prepare


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["dry", "prepare", "analyze"])
    parser.add_argument("directory", type=Path)
    parser.add_argument("--packets", type=Path)
    parser.add_argument("--key", type=Path)
    args = parser.parse_args()
    if args.mode == "analyze":
        result = analyze(args.directory)
    else:
        if not args.packets or not args.key:
            parser.error("supply --packets and --key separately")
        packets = json.loads(read_private(args.packets))
        key = json.loads(read_private(args.key))
        if args.mode == "prepare":
            prepare(packets, key, args.directory)
            return
        result = dry_run(packets, key, args.directory)
    if result["origin"] == "automated":
        print("SOFTWARE REHEARSAL ONLY. Scripted answers and synthetic times.")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()

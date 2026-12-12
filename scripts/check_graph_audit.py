"""Enforce the documented disposable-only exception for the pinned uv audit format."""

import re
import subprocess
import sys

KNOWN = {f"PYSEC-2026-{i}" for i in range(4403, 4407)}


def quarantined(report: str) -> bool:
    # Fail closed on a changed version, finding, patch availability or output format.
    return (
        re.search(
            r"^Found 4 known vulnerabilities and no adverse project statuses in \d+ packages$",
            report,
            re.MULTILINE,
        )
        is not None
        and re.findall(r"^(.+ has \d+ known vulnerabilit.+)$", report, re.MULTILINE)
        == ["orjson 3.13.0 has 4 known vulnerabilities:"]
        and sorted(re.findall(r"^- (\S+): ", report, re.MULTILINE)) == sorted(KNOWN)
        and report.count("No fix versions available") == 4
    )


def main() -> int:
    result = subprocess.run(
        ["uv", "audit", "--frozen", "--only-group", "graph-test"],
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        check=False,
    )
    print(result.stdout)
    if result.returncode == 1 and quarantined(result.stdout):
        print(
            "::warning::Four unresolved orjson advisories in the disposable graph test only"
        )
        return 0
    return result.returncode


if __name__ == "__main__":
    sys.exit(main())

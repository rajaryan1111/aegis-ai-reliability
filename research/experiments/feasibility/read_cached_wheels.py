"""Use compatible already-extracted wheels in the local uv cache without installation."""

import runpy
import sys
from collections import defaultdict
from importlib.metadata import PathDistribution
from pathlib import Path

from packaging.requirements import Requirement
from packaging.tags import compatible_tags, cpython_tags, mac_platforms, parse_tag
from packaging.utils import canonicalize_name
from packaging.version import Version

available = defaultdict(list)
platforms = list(mac_platforms((26, 1), "arm64"))
ok = set(cpython_tags((3, 12), platforms=platforms)) | set(
    compatible_tags((3, 12), interpreter="cp312", platforms=platforms)
)
for info in sorted((Path.home() / ".cache/uv/archive-v0").glob("*/*.dist-info")):
    wheel = info / "WHEEL"
    if not wheel.exists():
        continue
    tags = set().union(
        *(
            parse_tag(line.split()[1])
            for line in wheel.read_text().splitlines()
            if line.startswith("Tag:")
        )
    )
    if not tags & ok:
        continue
    d = PathDistribution(info)
    available[canonicalize_name(d.metadata["Name"])].append(
        (Version(d.version), d, info.parent)
    )


def choose(req):
    r = Requirement(req)
    name = canonicalize_name(r.name)
    if r.marker and not r.marker.evaluate({"extra": ""}):
        return
    if name in seen:
        return
    candidates = [c for c in available[name] if c[0] in r.specifier]
    if not candidates:
        return
    _, d, path = max(candidates, key=lambda c: c[0])
    seen.add(name)
    sys.path.append(str(path))
    for item in d.requires or []:
        choose(item)


seen = set()
for req in sys.argv[1].split(","):
    choose(req)
sys.argv = sys.argv[2:]
runpy.run_path(sys.argv[0], run_name="__main__")

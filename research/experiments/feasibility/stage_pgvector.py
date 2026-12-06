"""Stage a compiled extension beside a disposable copy of the existing PostgreSQL binaries."""

import shutil
import subprocess
import sys
from pathlib import Path

src = Path(sys.argv[1]).resolve()
dst = Path(sys.argv[2]).resolve()
dst.mkdir(mode=0o700, exist_ok=False)
prefix = Path(subprocess.check_output(["brew", "--prefix"], text=True).strip())


def stage_directory(flag: str) -> Path:
    installed = Path(subprocess.check_output(["pg_config", flag], text=True).strip())
    target = dst / installed.relative_to(prefix)
    shutil.copytree(installed, target, symlinks=True)
    return target


stage_directory("--bindir")
control = stage_directory("--sharedir") / "extension"
library = stage_directory("--pkglibdir")
shutil.copy2(src / "vector.control", control)
shutil.copy2(src / "sql/vector--0.8.7.sql", control)
shutil.copy2(src / "vector.dylib", library)

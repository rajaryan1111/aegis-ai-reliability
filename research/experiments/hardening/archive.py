"""Copy private experiment files into a new owner-only archive and verify restoration."""

import hashlib
import json
import os
import shutil
import tarfile
from pathlib import Path


def digest(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def inventory(root: Path) -> dict[str, str]:
    if root.is_symlink() or not root.is_dir():
        raise ValueError("directory required")
    result = {}
    for path in sorted(root.rglob("*")):
        if path.is_symlink() or not (path.is_dir() or path.is_file()):
            raise ValueError("unexpected file type")
        if path.is_file():
            result[path.relative_to(root).as_posix()] = digest(path)
    if not result:
        raise ValueError("empty evidence")
    return result


def archive(source: Path, destination: Path) -> str:
    if destination.resolve().is_relative_to(source.resolve()):
        raise ValueError("separate destination required")
    files = inventory(source)
    destination.mkdir(mode=0o700)
    bundle = destination / "files.tar.gz"
    with tarfile.open(bundle, "x:gz", dereference=True) as output:
        for name in files:
            output.add(source / name, arcname=name, recursive=False)
    manifest = destination / "manifest.json"
    with manifest.open("x") as stream:
        json.dump({"sha256": digest(bundle), "files": files}, stream, sort_keys=True)
    return digest(manifest)


def restore(source: Path, destination: Path, expected: str) -> None:
    manifest = source / "manifest.json"
    bundle = source / "files.tar.gz"
    if digest(manifest) != expected:
        raise ValueError("manifest digest mismatch")
    data = json.loads(manifest.read_bytes())
    if digest(bundle) != data["sha256"]:
        raise ValueError("archive digest mismatch")
    destination.mkdir(mode=0o700)
    with tarfile.open(bundle, "r:gz") as archive_file:
        for item in archive_file:
            parts = item.name.split("/")
            if (
                not item.isfile()
                or any(p in ("", ".", "..") for p in parts)
                or item.name not in data["files"]
            ):
                raise ValueError("unexpected member")
            target = destination / item.name
            target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            member = archive_file.extractfile(item)
            if member is None:
                raise ValueError("missing member")
            with member, target.open("xb") as out:
                shutil.copyfileobj(member, out)
    if inventory(destination) != data["files"]:
        raise ValueError("restored file mismatch")


if __name__ == "__main__":
    import sys

    os.umask(0o077)
    command, src, dst, *pin = sys.argv[1:]
    if command == "save" and not pin:
        print(archive(Path(src), Path(dst)))
    elif command == "restore" and len(pin) == 1:
        restore(Path(src), Path(dst), pin[0])
    else:
        raise SystemExit(
            "save SOURCE NEW_ARCHIVE or restore ARCHIVE NEW_DIRECTORY SHA256"
        )

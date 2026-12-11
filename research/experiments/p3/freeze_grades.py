"""Freeze a completed P3 human grading packet in a private evaluator directory."""

import argparse
import csv
import hashlib
import io
import json
import os
import re
import stat
from contextlib import contextmanager
from pathlib import Path
from uuid import uuid4

TEMPLATE = Path(__file__).with_name("retrieval_grading.csv")
TEMPLATE_SHA256 = "e4b53237f6486b7e1033913d5a80c8e31abfb8375a0cf33c83cc8672f73d5aa1"
HEADER = ["query_id", "query", "passage_sha256", "passage", "grade"]
MAX_BYTES = 64 * 1024


def rows(raw: bytes) -> list[list[str]]:
    reader = csv.reader(io.StringIO(raw.decode("utf-8-sig"), newline=""), strict=True)
    if next(reader, None) != HEADER:
        raise ValueError("invalid_header")
    return list(reader)


def template_rows() -> list[list[str]]:
    blank = TEMPLATE.read_bytes()
    if hashlib.sha256(blank).hexdigest() != TEMPLATE_SHA256:
        raise ValueError("template_integrity")
    return rows(blank)


def validated_rows(data: bytes, template: list[list[str]]) -> list[list[str]]:
    if len(data) > MAX_BYTES:
        raise ValueError("invalid_packet_size")
    expected = {tuple(row[:-1]) for row in template}
    remaining = expected.copy()
    submitted = rows(data)
    for row in submitted:
        if len(row) != len(HEADER) or tuple(row[:-1]) not in remaining:
            raise ValueError("unexpected_pair")
        if row[-1] not in ("0", "1", "2"):
            raise ValueError("invalid_grade")
        remaining.remove(tuple(row[:-1]))
    if remaining:
        raise ValueError("missing_pairs")

    return submitted


@contextmanager
def external_directory(directory: Path, *, private: bool):
    flags = os.O_RDONLY | os.O_DIRECTORY
    fd = os.open(directory, flags | (os.O_NOFOLLOW if private else 0))
    try:
        info = os.fstat(fd)
        if private and (info.st_uid != os.getuid() or info.st_mode & 0o077):
            raise ValueError("private_directory_required")
        # Inspect the physical parents of the directory used for the file operation.
        ancestor = os.dup(fd)
        try:
            while True:
                try:
                    os.stat(".git", dir_fd=ancestor, follow_symlinks=False)
                except FileNotFoundError:
                    pass
                else:
                    raise ValueError("outside_worktree_required")
                parent = os.open("..", flags, dir_fd=ancestor)
                os.close(ancestor)
                ancestor = parent
                parent_info = os.fstat(ancestor)
                if os.path.samestat(info, parent_info):
                    break
                info = parent_info
        finally:
            os.close(ancestor)
        yield fd
    finally:
        os.close(fd)


def frozen_rows(
    directory: Path, digest: str, template: list[list[str]]
) -> list[list[str]]:
    if not re.fullmatch(r"[0-9a-f]{64}", digest):
        raise ValueError("invalid_grade_digest")
    flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
    with (
        external_directory(directory, private=True) as fd,
        os.fdopen(os.open(digest + ".csv", flags, dir_fd=fd), "rb") as f,
    ):
        info = os.fstat(f.fileno())
        if (
            not stat.S_ISREG(info.st_mode)
            or stat.S_IMODE(info.st_mode) != 0o400
            or info.st_uid != os.getuid()
        ):
            raise ValueError("invalid_frozen_packet")
        data = f.read(MAX_BYTES + 1)
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError("grade_integrity")
    return validated_rows(data, template)


def freeze(submission: Path, directory: Path) -> dict:
    flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
    with (
        external_directory(submission.parent, private=False) as source_fd,
        os.fdopen(os.open(submission.name, flags, dir_fd=source_fd), "rb") as source,
    ):
        if not stat.S_ISREG(os.fstat(source.fileno()).st_mode):
            raise ValueError("regular_file_required")
        data = source.read(MAX_BYTES + 1)
    submitted = validated_rows(data, template_rows())
    digest = hashlib.sha256(data).hexdigest()
    name = digest + ".csv"
    publish_private(directory, name, data)
    return {
        "template_sha256": TEMPLATE_SHA256,
        "grades_sha256": digest,
        "pairs": len(submitted),
    }


def publish_private(directory: Path, name: str, data: bytes) -> None:
    """Atomically publish one immutable file or verify an identical retry."""
    if Path(name).name != name or name in ("", ".", ".."):
        raise ValueError("invalid_private_name")
    with external_directory(directory, private=True) as directory_fd:
        temp = "." + uuid4().hex
        fd = os.open(
            temp, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600, dir_fd=directory_fd
        )
        try:
            with os.fdopen(fd, "wb") as f:
                f.write(data)
                f.flush()
                os.fchmod(f.fileno(), 0o400)
                os.fsync(f.fileno())
            try:
                os.link(temp, name, src_dir_fd=directory_fd, dst_dir_fd=directory_fd)
            except FileExistsError:
                flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
                with os.fdopen(os.open(name, flags, dir_fd=directory_fd), "rb") as f:
                    info = os.fstat(f.fileno())
                    if (
                        not stat.S_ISREG(info.st_mode)
                        or stat.S_IMODE(info.st_mode) != 0o400
                        or info.st_uid != os.getuid()
                        or f.read(len(data) + 1) != data
                    ):
                        raise ValueError("freeze_conflict") from None
        finally:
            os.unlink(temp, dir_fd=directory_fd)
        os.fsync(directory_fd)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("completed_csv", type=Path)
    parser.add_argument("private_directory", type=Path)
    args = parser.parse_args()
    print(json.dumps(freeze(args.completed_csv, args.private_directory)))


if __name__ == "__main__":
    main()

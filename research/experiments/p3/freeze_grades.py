"""Freeze a completed P3 human grading packet in a private evaluator directory."""

import argparse
import csv
import hashlib
import io
import json
import os
import stat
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


def freeze(submission: Path, directory: Path) -> dict:
    blank = TEMPLATE.read_bytes()
    if hashlib.sha256(blank).hexdigest() != TEMPLATE_SHA256:
        raise ValueError("template_integrity")
    flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
    with os.fdopen(os.open(submission, flags), "rb") as source:
        if not stat.S_ISREG(os.fstat(source.fileno()).st_mode):
            raise ValueError("regular_file_required")
        data = source.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ValueError("invalid_packet_size")
    expected = {tuple(row[:-1]) for row in rows(blank)}
    remaining = expected.copy()
    for row in rows(data):
        if len(row) != len(HEADER) or tuple(row[:-1]) not in remaining:
            raise ValueError("unexpected_pair")
        if row[-1] not in ("0", "1", "2"):
            raise ValueError("invalid_grade")
        remaining.remove(tuple(row[:-1]))
    if remaining:
        raise ValueError("missing_pairs")

    digest = hashlib.sha256(data).hexdigest()
    name = digest + ".csv"
    directory_fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        info = os.fstat(directory_fd)
        if info.st_uid != os.getuid() or info.st_mode & 0o077:
            raise ValueError("private_directory_required")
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
                with os.fdopen(os.open(name, flags, dir_fd=directory_fd), "rb") as f:
                    info = os.fstat(f.fileno())
                    if (
                        not stat.S_ISREG(info.st_mode)
                        or stat.S_IMODE(info.st_mode) != 0o400
                        or info.st_uid != os.getuid()
                        or f.read(MAX_BYTES + 1) != data
                    ):
                        raise ValueError("freeze_conflict") from None
        finally:
            os.unlink(temp, dir_fd=directory_fd)
        os.fsync(directory_fd)
    finally:
        os.close(directory_fd)
    return {
        "template_sha256": TEMPLATE_SHA256,
        "grades_sha256": digest,
        "pairs": len(expected),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("completed_csv", type=Path)
    parser.add_argument("private_directory", type=Path)
    args = parser.parse_args()
    print(json.dumps(freeze(args.completed_csv, args.private_directory)))


if __name__ == "__main__":
    main()

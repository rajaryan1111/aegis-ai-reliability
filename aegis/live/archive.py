"""Private, write-once run receipts and independently scoped signing material."""

import os
import secrets
import time
from dataclasses import dataclass, field
from pathlib import Path
from uuid import UUID, uuid4

from aegis.live.ledger import read_private, signed, verified

TTL = 30 * 86400


def _private(directory: Path):
    if (
        directory.resolve() != directory.absolute()
        or not directory.is_dir()
        or directory.stat().st_uid != os.getuid()
        or directory.stat().st_mode & 0o077
    ):
        raise PermissionError("owner-only, non-symlink directory required")


def write_private(path: Path, data: bytes) -> None:
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "wb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    parent = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(parent)
    finally:
        os.close(parent)


@dataclass(frozen=True)
class Archive:
    directory: Path
    id: UUID
    key: bytes = field(repr=False)

    @classmethod
    def create(cls, root: Path):
        root.mkdir(mode=0o700, parents=True, exist_ok=True)
        _private(root)
        owner = uuid4()
        directory = root / str(owner)
        directory.mkdir(mode=0o700)
        keys = root / "keys"
        keys.mkdir(mode=0o700, exist_ok=True)
        _private(keys)
        key = secrets.token_bytes(32)
        write_private(keys / str(owner), key)
        return cls(directory, owner, key)

    @classmethod
    def open(cls, root: Path, owner: UUID):
        if not isinstance(owner, UUID):
            raise TypeError("invalid_scope")
        directory = root / str(owner)
        for folder in (root, directory, root / "keys"):
            _private(folder)
        return cls(directory, owner, read_private(root / "keys" / str(owner), 32))

    def write(self, name: str, record: dict) -> None:
        if name not in ("plan", "receipt", "failure", "scores"):
            raise ValueError("record")
        write_private(
            self.directory / name,
            signed(
                self.id,
                self.key,
                {"name": name, "created": time.time(), "record": record},
            ),
        )

    def read(self, name: str) -> dict:
        if name not in ("plan", "receipt", "failure", "scores"):
            raise ValueError("record")
        data = verified(self.id, self.key, read_private(self.directory / name))
        if data["name"] != name or not 0 <= time.time() - data["created"] < TTL:
            raise ValueError("expired_or_wrong_record")
        return data["record"]

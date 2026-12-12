"""Owner-only source registration. Never accept configuration via a browser request."""

import json
import os
import re
import stat
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from types import MappingProxyType
from urllib.parse import urlsplit

from aegis.live.ledger import SERVICES


def private(path: Path, cap: int) -> bytes:
    """Check the opened file itself so a chmod or replacement cannot reuse stale trust."""
    with os.fdopen(
        os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb"
    ) as file:
        metadata = os.fstat(file.fileno())
        if (
            not stat.S_ISREG(metadata.st_mode)
            or metadata.st_uid != os.getuid()
            or metadata.st_mode & 0o077
        ):
            raise ValueError("Expected an owner-only regular file.")
        data = file.read(cap + 1)
        if not data or len(data) > cap:
            raise ValueError("Unexpected file size.")
        return data


def _unique(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError("Duplicate field.")
        obj[key] = value
    return obj


def parse(data: bytes):
    return json.loads(data.decode("utf-8"), object_pairs_hook=_unique)


def label(text: str) -> str:
    if not isinstance(text, str) or not re.fullmatch(
        r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}", text
    ):
        raise ValueError("Invalid label.")
    return text


def _origin(url: str, *, dashboard: bool = False) -> str:
    if (
        not isinstance(url, str)
        or len(url) > 400
        or not re.fullmatch(
            r"https?://[a-zA-Z0-9.-]+(?::[0-9]{1,5})?(?:/[a-zA-Z0-9._/-]*)?", url
        )
    ):
        raise ValueError("Use a trusted origin without credentials, query or fragment.")
    parts = urlsplit(url)
    host = parts.hostname
    if (
        not host
        or parts.port == 0
        or (parts.scheme == "http" and host != "127.0.0.1")
        or any(
            not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", s)
            for s in host.split(".")
        )
    ):
        raise ValueError("Only HTTPS or numeric loopback HTTP is supported.")
    if dashboard:
        if not re.fullmatch(
            r"/d/[A-Za-z0-9_-]{1,40}(?:/[A-Za-z0-9_-]{1,100})?", parts.path
        ):
            raise ValueError("Provide the /d/UID/dashboard URL without parameters.")
    elif parts.path not in ("", "/"):
        raise ValueError("Use an origin without a path.")
    return url.rstrip("/")


@dataclass(frozen=True)
class Config:
    prometheus: str
    services: Mapping[str, str]
    github: str | None = None
    repository: str | None = None
    environment: str | None = None
    service: str | None = None
    grafana: str | None = None
    step_s: int = 5
    fresh_s: int = 30
    prometheus_token_file: str | None = field(default=None, repr=False)
    github_token_file: str | None = field(default=None, repr=False)

    def __post_init__(self):
        _origin(self.prometheus)
        if (
            not isinstance(self.services, Mapping)
            or not 1 <= len(self.services) <= len(SERVICES)
            or not all(label(k) and v in SERVICES for k, v in self.services.items())
            or len(set(self.services.values())) != len(self.services)
        ):
            raise ValueError("Map source service labels to distinct known services.")
        object.__setattr__(self, "services", MappingProxyType(dict(self.services)))
        if self.github is not None:
            origin = _origin(self.github)
            if not (
                origin == "https://api.github.com"
                or urlsplit(origin).hostname == "127.0.0.1"
            ):
                raise ValueError("Use the GitHub API origin or an owned loopback test.")
            if (
                not isinstance(self.repository, str)
                or len(self.repository.split("/")) != 2
                or not all(label(k) for k in self.repository.split("/"))
                or not self.environment
                or not label(self.environment)
                or self.service not in self.services.values()
            ):
                raise ValueError("Pin one repository, environment and mapped service.")
        elif any(
            v is not None
            for v in (
                self.repository,
                self.environment,
                self.service,
                self.github_token_file,
            )
        ):
            raise ValueError("Missing GitHub origin.")
        if self.grafana is not None:
            _origin(self.grafana, dashboard=True)
        if (
            type(self.step_s) is not int
            or not 1 <= self.step_s <= 60
            or type(self.fresh_s) is not int
            or not 1 <= self.fresh_s <= 600
        ):
            raise ValueError("Invalid step or freshness limit.")
        for path in (self.prometheus_token_file, self.github_token_file):
            if path is not None and (
                not isinstance(path, str)
                or not Path(path).is_absolute()
                or "\x00" in path
            ):
                raise ValueError("Use an absolute token file path.")


def load_config(path: Path) -> Config:
    """Load a closed 16 KiB JSON config. Reopen token files on every authorized pull."""
    try:
        fields = parse(private(path, 16_384))
        return Config(**fields)
    except (OSError, TypeError, ValueError, RecursionError):
        raise ValueError(
            "Check source JSON, owner-only permissions, origins and service mapping."
        ) from None

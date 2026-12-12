"""Read-only JSON transport. No proxy environment, redirect, cookies or unbounded response."""

import http.client
import json
import re
import time
from pathlib import Path
from urllib.parse import urlencode, urlsplit

from .config import parse, private

TIMEOUT = 1.5
MAX_BYTES = 256 * 1024


class SourceError(Exception):
    """The only recoverable wire error exposed to the projection layer."""


def _read(
    url: str,
    path: str,
    params: dict,
    credential: str | None,
    github: bool,
    deadline: float,
):
    headers = {"Accept": "application/json", "User-Agent": "aegis-read-only"}
    if github:
        headers.update(
            {
                "Accept": "application/vnd.github+json",
                "X-GitHub-Api-Version": "2026-03-10",
            }
        )
    token = b""
    if credential:
        try:
            token = private(Path(credential), 4096).strip()
            if not re.fullmatch(rb"[A-Za-z0-9._~+/=-]+", token):
                raise ValueError("token format")
            headers["Authorization"] = "Bearer " + token.decode("ascii")
        except (ValueError, OSError):
            raise SourceError("denied") from None
    parts = urlsplit(url)
    if not parts.hostname:
        raise SourceError("invalid")
    connection = (
        http.client.HTTPSConnection
        if parts.scheme == "https"
        else http.client.HTTPConnection
    )
    client = connection(
        parts.hostname,
        parts.port,
        timeout=min(TIMEOUT, max(0.01, deadline - time.monotonic())),
    )
    try:
        client.request("GET", path + "?" + urlencode(params), headers=headers)
        with client.getresponse() as response:
            if response.status in (401, 403, 404):
                raise SourceError("denied")
            # Never spend the one retry against an explicit rate or backoff signal.
            if response.status == 429 or (
                response.status in (408, 500, 502, 503, 504)
                and response.headers.get("Retry-After") is not None
            ):
                raise SourceError("backoff")
            if response.status in (408, 500, 502, 503, 504):
                raise SourceError("unavailable")
            if (
                response.status != 200
                or response.headers.get_content_type() != "application/json"
                or response.headers.get("Content-Encoding", "identity") != "identity"
                or 'rel="next"' in response.headers.get("Link", "")
            ):
                raise SourceError("invalid")
            body = bytearray()
            while chunk := response.read1(MAX_BYTES + 1 - len(body)):
                body.extend(chunk)
                if len(body) > MAX_BYTES:
                    raise SourceError("invalid")
                if time.monotonic() > deadline:
                    raise SourceError("unavailable")
            if response.length or time.monotonic() > deadline:
                raise SourceError("unavailable")
            decoded = parse(bytes(body))
            # A malicious or misconfigured peer can echo its own bearer in a label.
            if token and token.decode("ascii") in json.dumps(decoded):
                raise SourceError("invalid")
            return decoded
    finally:
        client.close()


def get(
    url: str,
    path: str,
    params: dict,
    credential: str | None,
    deadline: float,
    *,
    github: bool = False,
):
    for attempt in range(2):
        if time.monotonic() >= deadline:
            break
        try:
            return _read(url, path, params, credential, github, deadline)
        except (OSError, http.client.HTTPException):
            pass
        except SourceError as exc:
            if str(exc) == "backoff":
                raise SourceError("unavailable") from None
            if str(exc) != "unavailable":
                raise
        if attempt == 0:
            time.sleep(0.05)
    raise SourceError("unavailable")

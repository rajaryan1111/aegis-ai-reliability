"""Operator-owned Apple Container adapter. Exposes only observer and dispatch calls."""

import hashlib
import json
import os
import re
import selectors
import subprocess
import time
from pathlib import Path
from shutil import disk_usage
from uuid import UUID

from research.experiments.feasibility.host_preflight import RESERVE_BYTES

APP = "/opt/aegis/guest_endpoint.py"
PYTHON = ["/usr/local/bin/python", "-I", "-B"]
TARGET = "10001:10004"
OBSERVER = "10002:10004"
RELAY = "10003:10003"


def verify_volume(config, mounts, raw):
    name = config["volume"]
    if not re.fullmatch("aegis-state-[0-9a-f]{12}", name):
        raise ValueError("invalid volume name")
    volume = raw["configuration"]
    source = str(Path(config["runtime_volume"]) / "volumes" / name / "volume.img")
    expected = [
        {
            "destination": "/tmp",
            "source": "tmpfs",
            "options": [],
            "type": {"tmpfs": {}},
        },
        {
            "destination": "/var/lib/aegis-target",
            "source": source,
            "options": [],
            "type": {
                "volume": {
                    "name": name,
                    "format": "ext4",
                    "cache": {"on": {}},
                    "sync": {"fsync": {}},
                }
            },
        },
    ]
    if (
        raw["id"] != name
        or volume["source"] != source
        or volume["format"] != "ext4"
        or volume["sizeInBytes"] != 32 * 2**20
        or volume["driver"] != "local"
        or len(mounts) != len(expected)
        or any(m not in mounts for m in expected)
    ):
        raise ValueError("volume confinement mismatch")


class Guest:
    def __init__(self, directory):
        directory = Path(directory)
        if (
            directory.is_symlink()
            or directory.stat().st_uid != os.getuid()
            or directory.stat().st_mode & 0o077
        ):
            raise PermissionError("private guest registration required")
        self.directory = directory
        file = directory / "guest.json"
        if (
            file.is_symlink()
            or file.stat().st_uid != os.getuid()
            or file.stat().st_mode & 0o077
        ):
            raise PermissionError("private registration file required")
        self.config = json.loads(file.read_bytes())
        self.name = self.config["name"]
        if not re.fullmatch("aegis-target-[0-9a-f]{12}", self.name):
            raise ValueError("invalid guest name")

    def check_reserve(self):
        free = min(
            disk_usage(self.config["runtime_volume"]).free,
            disk_usage(self.directory).free,
        )
        if free < RESERVE_BYTES:
            raise ValueError("runtime_disk_reserve")
        return free

    def verify(self):
        self.check_reserve()
        item = json.loads(
            subprocess.check_output(["container", "inspect", self.name], timeout=10)
        )[0]
        c = item["configuration"]
        if (
            item["status"]["state"] != "running"
            or c["image"]["descriptor"]["digest"] != self.config["image_sha256"]
            or c["networks"]
            or c["publishedPorts"]
            or c["publishedSockets"]
            or c["ssh"]
            or c["virtualization"]
            or not c["readOnly"]
            or c["capDrop"] != ["ALL"]
            or c["capAdd"]
            or c["resources"]["cpus"] != 1
            or c["resources"]["memoryInBytes"] != 256 * 2**20
            or c["initProcess"]["user"]["raw"]["userString"] != TARGET
            or c["initProcess"]["executable"] != PYTHON[0]
            or c["initProcess"]["arguments"] != [*PYTHON[1:], APP, "serve"]
            or c["mounts"] != self.config["mounts"]
        ):
            raise ValueError("guest confinement mismatch")
        volume = json.loads(
            subprocess.check_output(
                ["container", "volume", "inspect", self.config["volume"]], timeout=10
            )
        )[0]
        verify_volume(self.config, c["mounts"], volume)
        return c

    def command(self, user, args, interactive=False):
        return [
            "container",
            "exec",
            *(["-i"] if interactive else []),
            "--user",
            user,
            self.name,
            *PYTHON,
            APP,
            *args,
        ]

    def observe(self, proposal=None):
        self.verify()
        args = (
            ["observe"] if proposal is None else ["observe", str(UUID(str(proposal)))]
        )
        return json.loads(
            subprocess.check_output(self.command(OBSERVER, args), timeout=10)
        )

    def dispatch(self, raw: bytes, signature: bytes):
        from research.experiments.p4.live_admission import admitted

        admitted(self)
        if (
            not self.config.get("observer_public_key")
            or self.config["purpose"] != "live"
            or not 0 < len(raw) <= 4096
            or not 0 < len(signature) <= 2048
        ):
            raise PermissionError("live authority required")
        from research.experiments.p4.live_admission import SCOPE
        from research.experiments.p4.live_outbox import Control

        grant = json.loads(raw)
        control = Control(self.directory, {k: self.config[k] for k in SCOPE})
        if control.packet(grant["proposal"]) != (raw, signature):
            raise PermissionError("packet differs from recorded consent")
        response = json.loads(
            subprocess.check_output(
                self.command(RELAY, ["forward"], True),
                input=raw + b"\n" + signature,
                timeout=10,
            )
        )
        if response.get("receipt", {}).get("digest") != hashlib.sha256(raw).hexdigest():
            raise PermissionError("dispatch denied or receipt unresolved")
        return response["receipt"]

    def start_windows(self, count):
        if type(count) is not int or not 1 <= count <= 30:
            raise ValueError("invalid window count")
        self.verify()
        with subprocess.Popen(
            self.command(OBSERVER, ["windows", str(count)]), stdout=subprocess.PIPE
        ) as p:
            assert p.stdout is not None
            try:
                with selectors.DefaultSelector() as selector:
                    selector.register(p.stdout, selectors.EVENT_READ)
                    for _ in range(count):
                        deadline = time.monotonic() + 68
                        line = bytearray()
                        while not line.endswith(b"\n"):
                            free = self.check_reserve()
                            with (self.directory / "observer-reserve.jsonl").open(
                                "a"
                            ) as out:
                                out.write(
                                    json.dumps(
                                        {"epoch_ns": time.time_ns(), "free_bytes": free}
                                    )
                                    + "\n"
                                )
                            remaining = deadline - time.monotonic()
                            if remaining <= 0:
                                raise TimeoutError("observer stalled")
                            if not selector.select(timeout=min(5, remaining)):
                                continue
                            data = os.read(p.stdout.fileno(), 65536)
                            if not data or len(line) + len(data) > 131072:
                                raise ValueError("incomplete observer window")
                            line.extend(data)
                        from research.experiments.p4 import (
                            observer_attestation as observer,
                        )

                        window = json.loads(line)
                        if window.get("samples_sha256") != observer.digest(
                            window["samples"]
                        ):
                            raise ValueError("observer sample digest mismatch")
                        observer.verify(
                            self.config["observer_public_key"],
                            observer.WINDOW,
                            observer.window_body(window),
                            window["observer_signature"],
                        )
                        yield window
                if p.wait(timeout=8) != 0:
                    raise ValueError("observer failed")
            finally:
                if p.poll() is None:
                    p.kill()

    def verdict(self, proposal, windows, event, reason):
        from research.experiments.p4 import observer_attestation as observer
        from research.experiments.p4.live_approval import Journal
        from research.experiments.p4.target_store import canonical

        grant = proposal["grant"]
        parent = grant["parent"]
        recovery = (
            Journal(self.directory, self.config).proposal(parent)["grant"]
            if parent
            else grant
        )
        receipt = self.observe(grant["proposal"])
        if not receipt:
            raise ValueError("missing durable receipt")
        proof = json.loads(
            subprocess.check_output(
                self.command(OBSERVER, ["verdict"], True),
                input=canonical([grant, recovery]),
                timeout=10,
            )
        )
        expected = {
            "proposal": grant["proposal"],
            "grant_sha256": observer.digest(grant),
            "receipt_sha256": observer.digest(receipt),
            "event": event,
            "reason": reason,
            "windows": [w["sha256"] for w in windows],
        }
        if canonical(proof["data"]) != canonical(expected):
            raise ValueError("independent observer verdict differs from host")
        observer.verify(
            self.config["observer_public_key"],
            observer.VERDICT,
            expected,
            proof["signature"],
        )
        return proof

    def windows(self, count):
        return list(self.start_windows(count))

    def window(self):
        return self.windows(1)[0]

"""Fixed guest-side transport. The relay cannot access the target's SQLite directory."""

import json
import os
import socket
import sqlite3
import struct
import subprocess
import sys
from contextlib import closing
from pathlib import Path

# Installed on the read-only image by the fixture operator.
sys.path.insert(0, "/opt/aegis")
if __package__:
    from . import target_store
else:
    import target_store

SOCKET = "/tmp/aegis-dispatch.sock"
TARGET_UID = 10001
OBSERVER_UID = 10002
RELAY_UID = 10003
PACKET_LIMIT = 6145


def read_packet(stream):
    data = bytearray()
    while len(data) <= PACKET_LIMIT:
        chunk = stream.recv(PACKET_LIMIT + 1 - len(data))
        if not chunk:
            break
        data.extend(chunk)
    if len(data) > PACKET_LIMIT:
        raise ValueError("oversized packet")
    return bytes(data)


def serve():
    if os.getuid() != TARGET_UID:
        raise PermissionError("wrong target identity")
    with closing(socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)) as server:
        server.bind(SOCKET)
        os.chmod(SOCKET, 0o666)
        server.listen(4)
        while True:
            conn, _ = server.accept()
            with conn:
                conn.settimeout(2)
                try:
                    _, peer, _ = struct.unpack(
                        "3i", conn.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12)
                    )
                    if peer != RELAY_UID:
                        raise PermissionError("wrong relay identity")
                    packet = read_packet(conn)
                    raw, _, signature = packet.partition(b"\n")
                    response = {"receipt": target_store.apply(raw, signature)}
                except (ValueError, OSError, sqlite3.Error, subprocess.SubprocessError):
                    response = {"error": "dispatch_denied"}
                try:
                    conn.sendall(json.dumps(response).encode())
                except OSError:
                    continue


def forward():
    if os.getuid() != RELAY_UID:
        raise PermissionError("wrong relay identity")
    packet = sys.stdin.buffer.read(PACKET_LIMIT + 1)
    if len(packet) > PACKET_LIMIT:
        raise ValueError("oversized packet")
    with closing(socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)) as conn:
        conn.settimeout(4)
        conn.connect(SOCKET)
        conn.sendall(packet)
        conn.shutdown(socket.SHUT_WR)
        sys.stdout.buffer.write(read_packet(conn))


def init_state(tenant, target, incident):
    from uuid import UUID

    # Preparation VM only. The running target receives no capabilities.
    if os.getuid() != 0 or target_store.DATABASE.exists():
        raise PermissionError("fresh volume required")
    target_store.provision(UUID(tenant), UUID(target), UUID(incident))
    set_access()


def set_access():
    directory = target_store.DATABASE.parent
    os.chmod(target_store.DATABASE, 0o640)
    os.chown(target_store.DATABASE, TARGET_UID, 10004)
    os.chmod(directory, 0o750)
    os.chown(directory, TARGET_UID, 10004)


def attest():
    import hashlib

    uid, gid = os.getuid(), os.getgid()
    if (uid, gid) not in (
        (TARGET_UID, 10004),
        (OBSERVER_UID, 10004),
        (RELAY_UID, RELAY_UID),
    ):
        raise PermissionError("unexpected identity")
    if [name for _, name in socket.if_nameindex()] != ["lo"]:
        raise ValueError("external network present")
    if not os.statvfs("/").f_flag & os.ST_RDONLY or any(
        fs in Path("/proc/mounts").read_text() for fs in ("virtiofs", "9p")
    ):
        raise ValueError("root or mount confinement mismatch")
    statuses = Path("/proc/self/status").read_text().splitlines()
    if any(int(row.split()[1], 16) for row in statuses if row.startswith("Cap")):
        raise ValueError("unexpected guest capability")
    cgroup = Path("/sys/fs/cgroup")
    quota, period = map(int, (cgroup / "cpu.max").read_text().split())
    if (
        not 0 < quota <= period
        or not 0 < int((cgroup / "memory.max").read_text()) <= 256 * 2**20
    ):
        raise ValueError("unbound resources")
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
        try:
            probe.connect(("192.0.2.1", 9))
        except OSError as exc:
            import errno

            if exc.errno != errno.ENETUNREACH:
                raise
        else:
            raise ValueError("egress route present")
    path = target_store.DATABASE
    if os.access(path, os.R_OK) != (uid != RELAY_UID) or os.access(path, os.W_OK) != (
        uid == TARGET_UID
    ):
        raise PermissionError("database access mismatch")
    if uid != TARGET_UID:
        try:
            with path.open("r+b"):
                pass
        except PermissionError:
            pass
        else:
            raise PermissionError("database writable")
    return {
        "uid": uid,
        "gid": gid,
        "key_sha256": hashlib.sha256(target_store.SIGNERS.read_bytes()).hexdigest(),
        "can_read": os.access(path, os.R_OK),
        "can_write": os.access(path, os.W_OK),
    }


def snapshot():
    path = target_store.DATABASE
    if os.getuid() != OBSERVER_UID or not os.statvfs(path).f_flag & os.ST_RDONLY:
        raise PermissionError("read-only source volume required")
    if any(
        path.with_name(path.name + suffix).exists()
        for suffix in ("-wal", "-shm", "-journal")
    ):
        raise ValueError("database requires recovery before export")
    if not 0 < path.stat().st_size <= 32 * 2**20:
        raise ValueError("invalid database size")
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
        if db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
            raise ValueError("invalid database integrity")
    return path.read_bytes()


def restore_copy(digest):
    import hashlib

    if os.getuid() != 0:
        raise PermissionError("fresh verification volume required")
    data = sys.stdin.buffer.read(32 * 2**20 + 1)
    if not 0 < len(data) <= 32 * 2**20 or hashlib.sha256(data).hexdigest() != digest:
        raise ValueError("restoration digest mismatch")
    with target_store.DATABASE.open("xb") as db:
        db.write(data)
        db.flush()
        os.fsync(db.fileno())
    set_access()


if __name__ == "__main__":
    args = sys.argv[1:]
    if args == ["serve"]:
        serve()
    elif args == ["attest"]:
        print(json.dumps(attest()))
    elif args == ["snapshot"]:
        sys.stdout.buffer.write(snapshot())
    elif len(args) == 2 and args[0] == "restore-copy":
        restore_copy(args[1])
    elif args == ["observer-init"] and os.getuid() == OBSERVER_UID:
        import observer_attestation

        print(observer_attestation.initialize())
    elif args == ["verdict"] and os.getuid() == OBSERVER_UID:
        import observer_attestation

        packet = sys.stdin.buffer.read(8193)
        if len(packet) > 8192:
            raise ValueError("oversized verdict request")
        grant, recovery = json.loads(packet)
        print(json.dumps(observer_attestation.verdict(grant, recovery)))
    elif args == ["forward"]:
        forward()
    elif len(args) == 4 and args[0] == "init":
        init_state(*args[1:])
    elif args[:1] == ["observe"] and len(args) <= 2 and os.getuid() == OBSERVER_UID:
        print(json.dumps(target_store.observe(args[1] if len(args) == 2 else None)))
    elif (
        args[:1] == ["health"]
        and args[1:] in (["recoverable"], ["persistent"])
        and os.getuid() == OBSERVER_UID
    ):
        import health_service

        with health_service.server(persistent=args[1] == "persistent") as workload:
            workload.serve_forever()
    elif args[:1] == ["windows"] and len(args) == 2 and os.getuid() == OBSERVER_UID:
        import health_probe
        import observer_attestation

        for result in health_probe.windows(int(args[1])):
            print(
                json.dumps(
                    observer_attestation.record_window(result), separators=(",", ":")
                ),
                flush=True,
            )
    else:
        raise SystemExit("unknown fixed operation")

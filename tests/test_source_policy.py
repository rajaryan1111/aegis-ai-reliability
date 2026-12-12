"""Owned address fixtures only, no outbound calls."""

import socket
import ssl
import time

import pytest

from aegis.live.sources import Config, fetch, transport


@pytest.mark.parametrize(
    "address",
    [
        "127.0.0.2",
        "10.0.0.1",
        "169.254.169.254",
        "::1",
        "::ffff:127.0.0.1",
        "224.1.1.1",
        "192.0.2.2",
        "fd00::10",
        "100.64.0.1",
    ],
)
def test_mixed_dns_denied_before_connect(address, monkeypatch):
    def resolve(*args, **kwargs):
        return [
            (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("8.8.8.8", 443)),
            (socket.AF_INET, socket.SOCK_STREAM, 6, "", (address, 443)),
        ]

    monkeypatch.setattr(socket, "getaddrinfo", resolve)
    monkeypatch.setattr(socket, "socket", lambda *a, **kw: pytest.fail("network"))
    end = int(time.time())
    result = fetch(Config("https://source.example", {"s": "inventory"}), end - 10, end)
    assert result["prometheus"]["status"] == "denied"


def test_tls_error_never_retries(monkeypatch):
    attempts = []

    def fail(*args):
        attempts.append(1)
        raise ssl.SSLCertVerificationError("certificate")

    monkeypatch.setattr(transport, "_read", fail)
    with pytest.raises(transport.SourceError, match="denied"):
        transport.get(
            "https://source.example", "/api/v1/query", {}, None, time.monotonic() + 1
        )
    assert len(attempts) == 1


def test_exact_peer_and_tls_name_are_bound(monkeypatch):
    calls = []

    class Peer:
        def settimeout(self, seconds):
            assert 0 < seconds <= transport.TIMEOUT

        def connect(self, address):
            calls.append(address)

        def close(self):
            pass

    class TLS:
        def wrap_socket(self, sock, server_hostname):
            calls.append(server_hostname)
            return Peer()

    def resolve(host, port, **kwargs):
        calls.append(host)
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("8.8.8.8", port))]

    monkeypatch.setattr(socket, "getaddrinfo", resolve)
    monkeypatch.setattr(socket, "socket", lambda *args: Peer())
    monkeypatch.setattr(ssl, "create_default_context", TLS)
    conn = transport._PublicTLS("source.example", None, time.monotonic() + 2)
    conn.connect()
    conn.close()
    assert calls == ["source.example", ("8.8.8.8", 443), "source.example"]

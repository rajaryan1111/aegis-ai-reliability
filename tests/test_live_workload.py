"""Exercise only the ephemeral, in-process owned application."""

import errno
import socket
from http.client import HTTPConnection
from http.server import HTTPServer
from time import time_ns

import pytest
from opentelemetry.sdk.metrics.export import InMemoryMetricReader
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from aegis.live.workload import Workload


def test_real_chain_and_revision_isolation():
    with Workload() as app:
        start = time_ns()
        first = app.request("v2", checkout_ms=25)
        stop = time_ns()
        gateway, checkout, inventory = first
        assert [row.service for row in first] == ["gateway", "checkout", "inventory"]
        assert [row.revision for row in first] == ["v1", "v2", "v1"]
        assert len({row.trace for row in first}) == 1
        assert len({row.span for row in first}) == 3
        assert [row.parent for row in first] == ["", gateway.span, checkout.span]
        assert all(
            start <= row.event_ns < row.event_ns + row.duration_ns <= stop
            for row in first
        )
        assert gateway.duration_ns >= checkout.duration_ns >= 25_000_000
        assert checkout.duration_ns > inventory.duration_ns
        assert not any(row.error for row in first)
        failed = app.request("v1", inventory_error=True)
        assert all(row.error and row.revision == "v1" for row in failed)
        assert not any(row.error for row in app.request("v1"))
        assert failed[0].trace != gateway.trace
        assert app.totals() == {"gateway": 3, "checkout": 3, "inventory": 3}
        assert app.totals() == {"gateway": 3, "checkout": 3, "inventory": 3}


def test_loopback_authentication_redaction_and_shutdown(capsys):
    with Workload() as app:
        ports = tuple(app.ports.values())
        assert len(set(ports)) == 3
        for name, route in {
            "gateway": "/quote",
            "checkout": "/price",
            "inventory": "/stock",
        }.items():
            conn = HTTPConnection("127.0.0.1", app.ports[name], timeout=2)
            conn.request(
                "GET",
                route,
                headers={
                    "Authorization": "canary",
                    "X-Sku": "tea",
                    "X-Units": "1",
                    "traceparent": "canary",
                    "baggage": "canary",
                },
            )
            response = conn.getresponse()
            assert response.status == 403
            assert b"canary" not in response.read()
            conn.close()
        assert not any(app.totals().values())
        assert "canary" not in repr(app.request("v1"))
    assert "canary" not in str(capsys.readouterr())
    for port in ports:
        with pytest.raises(ConnectionRefusedError):
            socket.create_connection(("127.0.0.1", port), timeout=1)
    with pytest.raises(RuntimeError):
        app.request("v1")


def test_limits_and_no_client_selected_targets():
    with Workload() as app:
        with pytest.raises(ValueError):
            app.request("https://example.invalid")
        for value in (-1, True, 151):
            with pytest.raises(ValueError):
                app.request("v1", inventory_ms=value)
        for _ in range(64):
            app.request("v1")
        with pytest.raises(RuntimeError):
            app.request("v1")
        assert app.totals() == {"gateway": 64, "checkout": 64, "inventory": 64}


def test_failed_bind_releases_the_first_server(monkeypatch):
    bound = []
    bind = HTTPServer.server_bind

    def conflict(server):
        if bound:
            server.server_address = ("127.0.0.1", bound[0])
        bind(server)
        bound.append(server.server_port)

    monkeypatch.setattr(HTTPServer, "server_bind", conflict)
    with pytest.raises(OSError) as exc, Workload():
        pytest.fail("occupied port was accepted")
    assert exc.value.errno == errno.EADDRINUSE
    with pytest.raises(ConnectionRefusedError):
        socket.create_connection(("127.0.0.1", bound[0]), timeout=1)


def test_span_loss_prevents_retry_contamination(monkeypatch):
    monkeypatch.setattr(InMemorySpanExporter, "get_finished_spans", lambda self: ())
    with Workload() as app:
        with pytest.raises(RuntimeError, match="missing server span"):
            app.request("v1")
        with pytest.raises(RuntimeError, match="inactive"):
            app.request("v2")


def test_missing_metrics_fail_completion(monkeypatch):
    monkeypatch.setattr(InMemoryMetricReader, "get_metrics_data", lambda self: None)
    with pytest.raises(RuntimeError, match="counts disagree"), Workload() as app:
        app.request("v1")


def test_only_v2_consults_the_discount_table(monkeypatch):
    from aegis.live.workload import _Service

    lookups = []
    lookup = _Service.discount_percent

    def track(server, units):
        percent = lookup(server, units)
        lookups.append((server.name, server.revision, units, server.delay, percent))
        return percent

    monkeypatch.setattr(_Service, "discount_percent", track)
    with Workload() as app:
        for revision in ("v1", "v2", "v2", "v1"):
            app.request(revision, checkout_ms=5)
    assert lookups == [
        ("checkout", "v2", 1, 5, 0),
        ("checkout", "v2", 2, 5, 10),
    ]

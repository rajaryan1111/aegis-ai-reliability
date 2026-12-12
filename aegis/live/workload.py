"""Owned quote application. Only its in-process driver can schedule delays."""

import secrets
from contextlib import ExitStack
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, HTTPServer
from threading import Lock, Thread
from time import sleep

from aegis.live.instrument import PROPAGATION, Instruments
from aegis.live.ledger import SERVICES, Observation

_HOST = "127.0.0.1"
_ROUTES = {"gateway": "/quote", "checkout": "/price", "inventory": "/stock"}
_PRICES = {"tea": 450, "coffee": 650}
# Each pair of revisions sees the same baskets when assigned in ABBA order.
_BASKETS = (("tea", 1), ("tea", 1), ("coffee", 2), ("coffee", 2))


class _Service(HTTPServer):
    request_queue_size = 4

    def __init__(self, name: str, instruments: Instruments, peer: "_Service | None"):
        self.name = name
        self.route = _ROUTES[name]
        self.instruments = instruments
        self.peer = peer
        self.key = secrets.token_hex(32)
        self.revision = "v1"
        self.delay = 0
        self.unavailable = False
        super().__init__((_HOST, 0), _Handler)

    def get_request(self):
        client, addr = super().get_request()
        client.settimeout(1)
        return client, addr

    def handle_error(self, request, client_address):
        # A broken connection is visible to the driver. Never log request data.
        pass

    def query(self, sku: str, units: int) -> tuple[int, int]:
        headers = {"Authorization": self.key, "X-Sku": sku, "X-Units": str(units)}
        if self.name != "gateway":
            PROPAGATION.inject(headers)
        client = HTTPConnection(_HOST, self.server_port, timeout=2)
        try:
            client.request("GET", self.route, headers=headers)
            response = client.getresponse()
            body = response.read(16)
            if response.status not in (200, 503) or not body.isdigit():
                raise RuntimeError("invalid service response")
            return response.status, int(body)
        finally:
            client.close()

    def discount_percent(self, units: int) -> int:
        # v2 introduces a synchronous lookup. Only the wait is injected.
        if self.delay:
            sleep(self.delay / 1000)
        return {1: 0, 2: 10}[units]

    def serve(self, sku: str, units: int) -> tuple[int, int]:
        discount = 0
        if self.revision == "v2":
            discount = self.discount_percent(units)
        elif self.delay:
            # Generic service stalls are also possible without a rollout.
            sleep(self.delay / 1000)
        if self.peer is None:
            stock = {"tea": 12, "coffee": 8}
            return (503, 0) if self.unavailable else (200, stock[sku])
        status, value = self.peer.query(sku, units)
        if self.name == "gateway" or status != 200:
            return status, value
        if value < units:
            return 503, 0
        subtotal = _PRICES[sku] * units
        return 200, subtotal - subtotal * discount // 100


class _Handler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        pass

    def do_GET(self):
        app = self.server
        if not isinstance(app, _Service):
            raise TypeError("invalid loopback server")
        token = self.headers.get("Authorization", "")
        sku = self.headers.get("X-Sku", "")
        units = self.headers.get("X-Units", "")
        if (
            not token.isascii()
            or not secrets.compare_digest(token, app.key)
            or self.headers.get("Host") != f"{_HOST}:{app.server_port}"
            or self.path != app.route
            or sku not in _PRICES
            or units not in ("1", "2")
        ):
            status, value = 403, 0
        else:
            status, value = app.instruments.measure(
                app.name,
                app.revision,
                app.route,
                self.headers.get("traceparent", ""),
                lambda: app.serve(sku, int(units)),
            )
        body = str(value).encode("ascii")
        self.send_response_only(status)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(body)


class Workload:
    """One serial run, at most 64 three-hop requests. No external source or target."""

    def __init__(self):
        self._stack = ExitStack()
        self._services: dict[str, _Service] = {}
        self._lock = Lock()
        self._count = 0
        self._active = False

    def __enter__(self):
        if self._services:
            raise RuntimeError("use a new workload for each run")
        with ExitStack() as stack:
            self._instruments = Instruments()
            stack.callback(self._instruments.close)
            peer = None
            for name in reversed(SERVICES):
                server = _Service(name, self._instruments, peer)
                self._services[name] = peer = server
                stack.callback(server.server_close)
                thread = Thread(target=server.serve_forever, args=(0.01,), name=name)
                thread.start()
                stack.callback(thread.join)
                stack.callback(server.shutdown)
            self._stack = stack.pop_all()
        self._active = True
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        with self._lock:
            try:
                if self._active and exc_type is None:
                    self._instruments.totals()
            finally:
                self._active = False
                self._stack.close()

    @property
    def ports(self) -> dict[str, int]:
        return {name: app.server_port for name, app in self._services.items()}

    def request(
        self,
        revision: str,
        *,
        checkout_ms: int = 0,
        inventory_ms: int = 0,
        gateway_ms: int = 0,
        inventory_error: bool = False,
    ) -> list[Observation]:
        delays = (gateway_ms, checkout_ms, inventory_ms)
        if revision not in ("v1", "v2") or type(inventory_error) is not bool:
            raise ValueError("invalid local revision or failure setting")
        if any(type(delay) is not int or not 0 <= delay <= 150 for delay in delays):
            raise ValueError("delay must be an integer from 0 to 150 ms")
        with self._lock:
            if not self._active or self._count >= 64:
                raise RuntimeError("workload inactive or exhausted")
            # On transport or export failure never mix in-flight data with a retry.
            self._active = False
            for name, delay in zip(SERVICES, delays, strict=True):
                self._services[name].delay = delay
            self._services["checkout"].revision = revision
            self._services["inventory"].unavailable = inventory_error
            basket = _BASKETS[self._count % len(_BASKETS)]
            self._count += 1
            self._services["gateway"].query(*basket)
            records = self._instruments.collect()
            self._active = True
            return records

    def totals(self) -> dict[str, int]:
        with self._lock:
            return self._instruments.totals()

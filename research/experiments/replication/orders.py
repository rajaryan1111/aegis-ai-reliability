"""Real HTTP orders with private OTel component spans and explicit worker parents."""

import secrets
import time
from concurrent.futures import ThreadPoolExecutor
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, HTTPServer
from threading import Event, Lock, Thread

from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from opentelemetry.trace import SpanKind, set_span_in_context

HOST = "127.0.0.1"


class Orders:
    def __init__(self, *, measure_waits=False):
        self.waits: list[float] | None = [] if measure_waits else None
        self.provider = TracerProvider(shutdown_on_exit=False)
        self.exporter = InMemorySpanExporter(max_spans=12)
        self.provider.add_span_processor(SimpleSpanProcessor(self.exporter))
        self.tracer = self.provider.get_tracer(__name__)
        self.workers = ThreadPoolExecutor(max_workers=2)
        self.queue = ThreadPoolExecutor(max_workers=1)
        self.slot = Lock()
        self.layout = ""
        self.token = secrets.token_hex(32)
        self.delays = {}
        self.revision = "v1"
        app = self

        class Handler(BaseHTTPRequestHandler):
            timeout = 2

            def log_message(self, format, *args):
                pass

            def do_GET(self):
                if (
                    self.path != "/order"
                    or self.headers.get("Host") != f"{HOST}:{app.port}"
                    or not secrets.compare_digest(
                        self.headers.get("Authorization", "").encode("latin1"),
                        app.token.encode(),
                    )
                ):
                    self.send_error(403)
                    return
                total = app.call("front", None)
                self.send_response(200)
                self.end_headers()
                self.wfile.write(str(total).encode())

        self.http = HTTPServer((HOST, 0), Handler)
        self.port = self.http.server_port
        self.thread = Thread(target=self.http.serve_forever, args=(0.05,))

    def __enter__(self):
        self.thread.start()
        return self

    def __exit__(self, *exc):
        self.http.shutdown()
        self.thread.join()
        self.http.server_close()
        for pool in [self.queue, self.workers]:
            pool.shutdown(wait=True, cancel_futures=True)
        self.provider.shutdown()

    def route(self, layout):
        self.layout = layout
        self.handlers = {"front": ["checkout"], "checkout": ["pricing", "stock"]}
        if layout == "chain":
            self.handlers.update(checkout=["pricing"], pricing=["stock"])
        if layout == "diamond":
            self.handlers.update(pricing=["cache"], stock=["cache"])

    def queued_call(self, service, parent, submitted):
        if self.waits is None:
            raise RuntimeError("unmeasured queue")
        delay = (time.monotonic_ns() - submitted) / 1e6
        self.waits[-1] = max(self.waits[-1], delay)
        return self.call(service, parent)

    def call(self, service, parent):
        revision = self.revision if service == "checkout" else "v1"
        with self.tracer.start_as_current_span(
            service,
            context=parent,
            kind=SpanKind.SERVER if service == "front" else SpanKind.INTERNAL,
            attributes={"service.version": revision},
        ) as span:
            wait = self.delays.get(service, 0)
            if wait:
                time.sleep(wait / 1000)
            children = self.handlers.get(service, [])
            ctx = set_span_in_context(span)
            if service == "checkout":
                # The changed code path adds a synchronous discount lookup.
                if revision == "v2" and self.delays.get("lookup"):
                    time.sleep(self.delays["lookup"] / 1000)
                if self.waits is not None:
                    self.waits.append(0.0)
                other = None
                if self.delays.get("slot") and self.layout != "queue":
                    acquired = Event()

                    def reserve():
                        with self.slot:
                            acquired.set()
                            time.sleep(self.delays["slot"] / 1000)

                    other = self.queue.submit(reserve)
                    if not acquired.wait(1):
                        raise TimeoutError("shared slot")
                if self.layout != "queue" and (
                    self.delays.get("slot") or self.waits is not None
                ):
                    start = time.monotonic_ns()
                    with self.slot:
                        if self.waits is not None:
                            self.waits[-1] = (time.monotonic_ns() - start) / 1e6
                if other is not None:
                    other.result(timeout=1)
                if self.layout in ("parallel", "queue"):
                    pool = self.queue if self.layout == "queue" else self.workers
                    blocker = (
                        pool.submit(time.sleep, self.delays["slot"] / 1000)
                        if self.layout == "queue" and self.delays.get("slot")
                        else None
                    )
                    if self.waits is not None and self.layout == "queue":
                        tasks = [
                            pool.submit(self.queued_call, c, ctx, time.monotonic_ns())
                            for c in children
                        ]
                    else:
                        tasks = [pool.submit(self.call, c, ctx) for c in children]
                    values = [task.result(timeout=1) for task in tasks]
                    if blocker:
                        blocker.result(timeout=1)
                    return sum(values)
            if children:
                return sum(self.call(c, ctx) for c in children)
            return {"pricing": 100, "stock": 2, "cache": 4}[service]

    def order(self, revision, delays):
        self.revision = revision
        self.delays = delays
        self.exporter.clear()
        client = HTTPConnection(HOST, self.port, timeout=2)
        try:
            client.request("GET", "/order", headers={"Authorization": self.token})
            r = client.getresponse()
            if r.status != 200 or not r.read(16).isdigit():
                raise RuntimeError("order error")
        finally:
            client.close()
        spans = self.exporter.get_finished_spans()
        contexts = [s.context for s in spans if s.context is not None]
        if (
            len(contexts) != len(spans)
            or len(spans) != (6 if self.layout == "diamond" else 4)
            or len({x.trace_id for x in contexts}) != 1
        ):
            raise RuntimeError("incomplete instrumentation")
        ids = {c.span_id: i for i, c in enumerate(contexts)}
        return [
            [
                s.name,
                i,
                ids[s.parent.span_id] if s.parent else -1,
                s.start_time,
                s.end_time,
                s.attributes["service.version"],
            ]
            for i, s in enumerate(spans)
        ]

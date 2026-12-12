"""Private OpenTelemetry providers for a single serial workload."""

from collections import Counter
from collections.abc import Callable
from time import perf_counter_ns

from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import Histogram, InMemoryMetricReader
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from opentelemetry.sdk.trace.sampling import ALWAYS_ON
from opentelemetry.trace import SpanKind, StatusCode
from opentelemetry.trace.propagation.tracecontext import TraceContextTextMapPropagator

from aegis.live.ledger import SERVICES, Observation

PROPAGATION = TraceContextTextMapPropagator()


class Instruments:
    """Sample each server in the bounded window. Never install global providers."""

    def __init__(self):
        resource = Resource({"deployment.environment.name": "owned-loopback"})
        self.reader = InMemoryMetricReader()
        self.metrics = MeterProvider(
            metric_readers=[self.reader], resource=resource, shutdown_on_exit=False
        )
        self.duration = self.metrics.get_meter(__name__).create_histogram(
            "http.server.request.duration", unit="s"
        )
        self.traces = TracerProvider(
            sampler=ALWAYS_ON, resource=resource, shutdown_on_exit=False
        )
        self.exporter = InMemorySpanExporter(max_spans=3)
        self.traces.add_span_processor(SimpleSpanProcessor(self.exporter))
        self.tracer = self.traces.get_tracer(__name__)
        self.observed: Counter[tuple[str, str, bool]] = Counter()

    def measure(
        self,
        service: str,
        revision: str,
        route: str,
        traceparent: str,
        serve: Callable[[], tuple[int, int]],
    ) -> tuple[int, int]:
        # Explicit propagation excludes baggage and unrelated ambient attributes.
        context = PROPAGATION.extract(
            {"traceparent": traceparent} if traceparent else {}
        )
        labels = {
            "service.name": service,
            "service.version": revision,
            "http.route": route,
            "http.request.method": "GET",
        }
        with self.tracer.start_as_current_span(
            f"GET {route}",
            context=context,
            kind=SpanKind.SERVER,
            attributes=labels,
            record_exception=False,
            set_status_on_exception=False,
        ) as span:
            start = perf_counter_ns()
            status, value = serve()
            elapsed = (perf_counter_ns() - start) / 1e9
            span.set_attribute("http.response.status_code", status)
            if status >= 500:
                span.set_status(StatusCode.ERROR)
            # The histogram's count, split by response code, also counts errors.
            self.duration.record(
                elapsed, {**labels, "http.response.status_code": status}
            )
            return status, value

    def collect(self) -> list[Observation]:
        records = {}
        spans = self.exporter.get_finished_spans()
        self.exporter.clear()
        for span in spans:
            attrs = span.attributes
            if (
                not attrs
                or not span.context
                or not span.start_time
                or not span.end_time
            ):
                raise RuntimeError("incomplete server span")
            service, revision = (
                str(attrs["service.name"]),
                str(attrs["service.version"]),
            )
            row = Observation(
                service=service,
                revision=revision,
                event_ns=span.start_time,
                duration_ns=span.end_time - span.start_time,
                error=span.status.status_code == StatusCode.ERROR,
                trace=f"{span.context.trace_id:032x}",
                span=f"{span.context.span_id:016x}",
                parent=f"{span.parent.span_id:016x}" if span.parent else "",
            )
            records[service] = row
            self.observed[service, revision, row.error] += 1
        if records.keys() != set(SERVICES):
            raise RuntimeError("missing server span")
        return [records[name] for name in SERVICES]

    def totals(self) -> dict[str, int]:
        """Reconcile cumulative SDK metric counts with exported server spans."""
        values: Counter[tuple[str, str, bool]] = Counter()
        data = self.reader.get_metrics_data()
        for resource in data.resource_metrics if data else ():
            for scope in resource.scope_metrics:
                for metric in scope.metrics:
                    if not isinstance(metric.data, Histogram):
                        continue
                    for point in metric.data.data_points:
                        labels = point.attributes or {}
                        service = str(labels["service.name"])
                        revision = str(labels["service.version"])
                        error = labels["http.response.status_code"] == 503
                        values[service, revision, error] += point.count
        if values != self.observed:
            raise RuntimeError("metric and trace counts disagree")
        totals: dict[str, int] = {name: 0 for name in SERVICES}
        for (name, _, _), count in values.items():
            totals[name] += count
        return totals

    def close(self) -> None:
        self.traces.shutdown()
        self.metrics.shutdown()

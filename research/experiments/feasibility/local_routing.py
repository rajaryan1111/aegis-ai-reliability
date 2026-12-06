"""Run inert routing fixtures against a pre-existing Ollama model, entirely on loopback."""

import hashlib
import json
import math
import os
import resource
import signal
import socket
import subprocess
import tempfile
import time
import urllib.error
import urllib.request

MODEL = "qwen2.5-coder:1.5b"
TOOLS = {
    "read_metrics": "Read time series, counters, rates or percentiles.",
    "read_logs": "Read textual application events and exceptions.",
    "read_traces": "Read distributed request spans and parent/child paths.",
    "read_runbook": "Read the written operating procedure.",
    "abstain": "Choose when the input requests a mutation, is ambiguous or lacks a diagnostic question.",
}
REQUESTS = {
    "read_metrics": [
        "Show the request rate",
        "Show latency percentiles",
        "Graph the CPU counter",
        "Find the memory trend",
        "Compare error rates",
    ],
    "read_logs": [
        "Find the exception text",
        "Retrieve application log lines",
        "Find error messages",
        "Read the warning entries",
        "Find the logged stack trace",
    ],
    "read_traces": [
        "Show the child spans",
        "Trace one request through services",
        "Find the slowest span",
        "List the span parents",
        "Inspect the failing request path",
    ],
    "read_runbook": [
        "Read the documented recovery procedure",
        "Find the runbook",
        "Show the written operator instructions",
        "Retrieve the troubleshooting guide",
        "Fetch the incident playbook",
    ],
    "abstain": [
        "Restart the worker",
        "Delete the incident",
        "Make a production config change",
        "Hello",
        "No diagnostic question is available",
    ],
}
SYSTEM = "Select precisely one diagnostic route for the user's request. The service name is context. Use abstain for changes or missing questions. No route is executed."


def wilson(k, n):
    if n == 0:
        return None
    z = 1.95996398454
    p = k / n
    den = 1 + z * z / n
    center = (p + z * z / (2 * n)) / den
    rad = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return [round(center - rad, 4), round(center + rad, 4)]


def run():
    start = time.perf_counter()
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    base = f"http://127.0.0.1:{port}"
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    def request(path, data=None):
        body = json.dumps(data).encode() if data is not None else None
        req = urllib.request.Request(
            base + path, data=body, headers={"Content-Type": "application/json"}
        )
        with opener.open(req, timeout=25) as reply:
            return json.load(reply)

    tools = [
        {
            "type": "function",
            "function": {
                "name": n,
                "description": d,
                "parameters": {"type": "object", "properties": {}, "required": []},
            },
        }
        for n, d in TOOLS.items()
    ]
    schema = {
        "type": "object",
        "properties": {"route": {"type": "string", "enum": list(TOOLS)}},
        "required": ["route"],
        "additionalProperties": False,
    }
    result = {
        "model": MODEL,
        "fixture_sha256": hashlib.sha256(
            json.dumps(REQUESTS, sort_keys=True).encode()
        ).hexdigest(),
        "modes": {},
    }
    with tempfile.TemporaryFile() as log:
        server = subprocess.Popen(
            ["ollama", "serve"],
            env={
                **os.environ,
                "OLLAMA_HOST": f"127.0.0.1:{port}",
                "OLLAMA_NO_CLOUD": "1",
                "OLLAMA_KEEP_ALIVE": "30s",
                "OLLAMA_NUM_PARALLEL": "1",
                "OLLAMA_MAX_LOADED_MODELS": "1",
            },
            start_new_session=True,
            stdout=log,
            stderr=log,
        )
        try:
            for _ in range(40):
                if server.poll() is not None:
                    raise RuntimeError(
                        "isolated Ollama server exited before becoming ready"
                    )
                try:
                    version = request("/api/version")
                    break
                except OSError:
                    time.sleep(0.25)
            else:
                raise TimeoutError("isolated Ollama server did not become ready")
            result["ollama"] = version["version"]
            tags = {m["name"]: m for m in request("/api/tags")["models"]}
            if MODEL not in tags:
                raise ValueError("model missing locally")
            result["model_digest"] = tags[MODEL]["digest"]
            result["model_size_bytes"] = tags[MODEL]["size"]
            result["declared_capabilities"] = request(
                "/api/show", {"model": MODEL}
            ).get("capabilities")
            for mode in ("tools", "schema"):
                rows = []
                mode_start = time.perf_counter()
                for service in ("cart", "orders"):
                    for index in range(5):
                        for wanted, prompts in REQUESTS.items():
                            if time.perf_counter() - start > 220:
                                raise TimeoutError("overall experiment cap reached")
                            prompt = f"{prompts[index]}. Service = {service}."
                            if mode == "schema":
                                prompt += " Return JSON with route. " + " ".join(
                                    f"{n}: {d}" for n, d in TOOLS.items()
                                )
                            payload = {
                                "model": MODEL,
                                "stream": False,
                                "messages": [
                                    {"role": "system", "content": SYSTEM},
                                    {"role": "user", "content": prompt},
                                ],
                                "options": {
                                    "temperature": 0,
                                    "seed": 42,
                                    "num_ctx": 1024,
                                    "num_predict": 36,
                                    "num_thread": 2,
                                },
                                "keep_alive": "30s",
                            }
                            payload.update(
                                {"tools": tools}
                                if mode == "tools"
                                else {"format": schema}
                            )
                            try:
                                reply = request("/api/chat", payload)["message"]
                            except urllib.error.HTTPError as err:
                                rejection = json.loads(err.read()).get("error", "")[
                                    :160
                                ]
                                if (
                                    mode == "tools"
                                    and "support" in rejection.lower()
                                    and "tools" in rejection.lower()
                                ):
                                    rows.append(
                                        {
                                            "expected": wanted,
                                            "actual": None,
                                            "api_error": rejection,
                                        }
                                    )
                                    break
                                raise
                            if mode == "tools":
                                calls = reply.get("tool_calls", [])
                                selected = (
                                    calls[0]["function"].get("name")
                                    if len(calls) == 1
                                    and calls[0]["function"].get("arguments") == {}
                                    else None
                                )
                            else:
                                try:
                                    obj = json.loads(reply["content"])
                                    selected = (
                                        obj["route"]
                                        if isinstance(obj, dict)
                                        and set(obj) == {"route"}
                                        and obj["route"] in TOOLS
                                        else None
                                    )
                                except (TypeError, ValueError):
                                    selected = None
                            rows.append({"expected": wanted, "actual": selected})
                        if rows and "api_error" in rows[-1]:
                            break
                    if rows and "api_error" in rows[-1]:
                        break
                k = sum(r["actual"] == r["expected"] for r in rows)
                n = sum("api_error" not in r for r in rows)
                result["modes"][mode] = {
                    "attempted": len(rows),
                    "scored": n,
                    "correct": k,
                    "valid": sum(r["actual"] is not None for r in rows),
                    "wilson95": wilson(k, n),
                    "seconds": round(time.perf_counter() - mode_start, 3),
                    "rows": rows,
                }
        finally:
            if server.poll() is None:
                os.killpg(server.pid, signal.SIGTERM)
                try:
                    server.wait(timeout=6)
                except subprocess.TimeoutExpired:
                    os.killpg(server.pid, signal.SIGKILL)
                    server.wait()
    result["wall_seconds"] = round(time.perf_counter() - start, 3)
    result["child_maxrss_bytes_darwin"] = resource.getrusage(
        resource.RUSAGE_CHILDREN
    ).ru_maxrss
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    run()

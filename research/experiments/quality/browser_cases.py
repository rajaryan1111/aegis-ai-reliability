"""Build an offline browser test fixture from real WSGI responses. No port required."""

import json
from pathlib import Path

from research.experiments.p5.ui.api.replay import app


def response(scenario, minute):
    query = f"case={scenario}&step={minute}"
    status = []
    body = app(
        {
            "QUERY_STRING": query,
            "REQUEST_METHOD": "GET",
            "HTTP_SEC_FETCH_SITE": "same-origin",
        },
        lambda code, _: status.append(code),
    )
    if status != ["200 OK"]:
        raise ValueError("fixture generation failed")
    return json.loads(b"".join(body))


def bundle():
    ui = Path(__file__).resolve().parents[1] / "p5/ui"
    assets = {
        name: (ui / name).read_text()
        for name in ("index.html", "console.css", "replay.js")
    }
    cases = {
        name: [response(name, minute) for minute in range(1, 13)]
        for name in ("checkout", "cart", "steady")
    }
    return {"assets": assets, "cases": cases}


if __name__ == "__main__":
    print(json.dumps(bundle()))

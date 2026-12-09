"""Exercise the owned fixture on a running loopback P1 server."""

import http.client
import json
from pathlib import Path


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    manifest = json.loads((root / "fixtures/owned/manifest.json").read_bytes())
    payload = {
        key: manifest[key] for key in ("source_id", "external_case_id", "revision")
    }
    payload.update(
        expected_sha256=manifest["source_sha256"], artifact_handle="owned-v1"
    )
    encoded = json.dumps(payload).encode()
    token = (root / ".aegis/a.token").read_text().strip()
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
    }
    client = http.client.HTTPConnection("127.0.0.1", 8000, timeout=10)
    try:
        receipts = []
        for _ in range(2):
            client.request("POST", "/v1/cases", encoded, headers)
            response = client.getresponse()
            if response.status != 202:
                raise SystemExit(f"Ingestion failed with HTTP {response.status}")
            receipts.append(json.loads(response.read()))
        if receipts[0] != receipts[1]:
            raise SystemExit("Duplicate import returned a different receipt")
        print(json.dumps(receipts[0], indent=2))
    finally:
        client.close()


if __name__ == "__main__":
    main()

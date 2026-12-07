"""Encode only the registered synthetic retrieval fixture in the separate ML environment."""

import hashlib
import json
import os
import sys
from pathlib import Path

from sentence_transformers import SentenceTransformer

REVISION = "c9745ed1d9f207416be6d2e6f8de32d1f16199bf"
WEIGHTS = "53aa51172d142c89d9012cce15ae4d6cc0ca6895895114379cacb4fab128d9db"


def main():
    snapshot = Path(sys.argv[1])
    with (snapshot / "model.safetensors").open("rb") as f:
        if (
            snapshot.name != REVISION
            or hashlib.file_digest(f, "sha256").hexdigest() != WEIGHTS
        ):
            raise ValueError("model_integrity")
    name = {"1": "pilot.json", "2": "headings.json"}[
        os.environ.get("AEGIS_PILOT_REVISION", "2")
    ]
    raw = (
        Path(__file__).resolve().parents[3] / "fixtures/runbooks" / name
    ).read_bytes()
    fixture = json.loads(raw)
    model = SentenceTransformer(
        str(snapshot),
        device="cpu",
        local_files_only=True,
        trust_remote_code=False,
        model_kwargs={"use_safetensors": True},
    )
    texts = fixture["passages"] + fixture["queries"]
    vectors = model.encode(texts, normalize_embeddings=True, show_progress_bar=False)
    print(
        json.dumps(
            {
                "fixture_sha256": hashlib.sha256(raw).hexdigest(),
                "model_sha256": WEIGHTS,
                "vectors": vectors.tolist(),
            },
            allow_nan=False,
        )
    )


if __name__ == "__main__":
    main()

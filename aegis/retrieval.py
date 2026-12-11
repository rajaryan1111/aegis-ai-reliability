"""Incident-authorized lexical retrieval and reciprocal rank fusion."""

import json
import math
import re
from collections import Counter, defaultdict
from uuid import UUID

from aegis.store import FoundationStore


def tokens(text: str) -> list[str]:
    return re.findall(r"\w+(?:[-.]\w+)*", text.casefold())


def lexical(rows: list[dict], query: str) -> list[UUID]:
    if not 1 <= len(query) <= 512 or not query.strip():
        raise ValueError("invalid_query")
    terms = sorted(set(tokens(query)))
    counts = {row["passage_id"]: Counter(tokens(row["body"])) for row in rows}
    if not counts or not terms:
        return []
    average = sum(doc.total() for doc in counts.values()) / len(counts)
    if not average:
        return []
    scores: dict[UUID, float] = defaultdict(float)
    for term in terms:
        frequency = sum(term in doc for doc in counts.values())
        weight = math.log1p((len(counts) - frequency + 0.5) / (frequency + 0.5))
        for key, doc in counts.items():
            if tf := doc[term]:
                scores[key] += (
                    weight
                    * tf
                    * 2.2
                    / (tf + 1.2 * (0.25 + 0.75 * doc.total() / average))
                )
    return sorted(scores, key=lambda key: (-scores[key], key))[:20]


def fuse(*orders: list[UUID]) -> list[UUID]:
    scores: dict[UUID, float] = defaultdict(float)
    for order in orders:
        for position, key in enumerate(list(dict.fromkeys(order))[:20], 1):
            scores[key] += 1 / (60 + position)
    return sorted(scores, key=lambda key: (-scores[key], key))[:5]


def vector_literal(values: list[float]) -> str:
    if len(values) != 384 or any(
        type(v) is not float or not math.isfinite(v) for v in values
    ):
        raise ValueError("invalid_embedding")
    if abs(math.hypot(*values) - 1) >= 1e-5:
        raise ValueError("invalid_norm")
    return json.dumps(values, separators=(",", ":"), allow_nan=False)


def search(
    store: FoundationStore,
    incident_id: UUID,
    query: str,
    *,
    embedding: list[float] | None = None,
) -> list[dict]:
    rows = store.passages(incident_id)
    keywords = lexical(rows, query)
    dense = (
        store.nearest_passages(incident_id, vector_literal(embedding))
        if embedding is not None
        else []
    )
    ordered = fuse(keywords, dense)
    if not ordered:
        return []
    ranked_snapshot = {row["passage_id"]: row for row in rows}
    current = {row["passage_id"]: row for row in store.passages(incident_id)}
    # Release only the same authorized revision and content that entered ranking.
    return [
        current[key]
        for key in ordered
        if key in current and current[key] == ranked_snapshot.get(key)
    ]

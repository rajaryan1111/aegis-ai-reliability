"""Strictly decode one CLI completion. Reject duplicate keys and trailing prose."""

import json
import re


def unique(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("duplicate key")
    return result


def decode(raw: str):
    text = raw.strip().removesuffix("[end of text]").strip()
    fenced = re.fullmatch(r"```(?:json)?\s*(\{.*\})\s*```", text, re.DOTALL)
    return json.loads(fenced[1] if fenced else text, object_pairs_hook=unique)

"""No model or historical evidence is needed for the output boundary checks."""

import json

import pytest

from research.experiments.quality.capture import decode
from research.experiments.quality.probe import SERVICES, decide, summary, verify


def test_capture_rejects_repeated_keys_or_prose():
    answer = '{"service":"s0","channel":"latency"}'
    assert decode("```json\n" + answer + "\n``` [end of text]\n") == json.loads(answer)
    for invalid in (
        "",
        answer + answer,
        answer + " because",
        '{"service":"s1","service":"s0"}',
    ):
        with pytest.raises(ValueError):
            decode(invalid)


def test_transient_change_cannot_release_an_unsupported_temporal_claim():
    rows = {s: {"latency": [0, 0, 0], "requests": [0, 0, 0]} for s in SERVICES}
    rows["s2"]["latency"] = [4, 4, 5]
    rows["s1"]["requests"] = [0, 0, 9]
    values = summary(rows, True)
    assert decide(summary(rows, False)) == "s1"
    assert decide(values) == "s2"
    assert (
        verify({"service": "s1", "channel": "requests"}, values, True) == "unsupported"
    )
    assert (
        verify({"service": "s2", "channel": "requests"}, values, True) == "unsupported"
    )
    claim = {"service": "s2", "channel": "latency"}
    assert verify(claim, values, True) == "s2"
    assert verify({"abstain": True}, values, True) == "abstained"
    assert verify({"abstain": 1}, values, True) == "invalid"
    assert (
        verify({**claim, "ranking": ["s2"] * 6, "value": 4}, values, False) == "invalid"
    )
    values["s3"]["requests"] = 4
    assert decide(values) is None
    assert verify(claim, values, True) == "unsupported"

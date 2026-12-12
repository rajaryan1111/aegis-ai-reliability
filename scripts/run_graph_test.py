"""Quarantine both serializer entry points before importing even the test runner."""

import sys
from importlib import import_module


def main():
    if "orjson" in sys.modules or "orjson.orjson" in sys.modules:
        raise RuntimeError("unexpected early serializer import")
    calls = []

    def deny(*args, **kwargs):
        calls.append(True)
        raise AssertionError("orjson is quarantined")

    for module in ("orjson", "orjson.orjson"):
        target = import_module(module)
        for function in ("loads", "dumps"):
            setattr(target, function, deny)
    import pytest

    code = pytest.main(["-q", "tests/isolated_graph_profile.py"])
    if calls:
        raise RuntimeError("unexpected serializer use in isolated graph process")
    return code


if __name__ == "__main__":
    sys.exit(main())

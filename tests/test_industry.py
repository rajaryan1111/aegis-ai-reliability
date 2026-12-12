import json
import time
from pathlib import Path

import pytest
from test_workspace import BASE, sources

from aegis.live.__main__ import capture, setup
from aegis.live.archive import Archive
from aegis.live.session import Session, restore
from aegis.live.sources import load_config


def test_signed_input_replay_and_scope(tmp_path):
    a = Archive.create(tmp_path)
    session = Session(a, "lab")
    data = sources()
    session.append(data, BASE - 6, BASE + 1, (BASE + 2) * 10**9, 1, 1)
    session.seal()
    assert session.packets == restore(Archive.open(tmp_path, a.id))
    with pytest.raises(ValueError):
        Session(Archive.create(tmp_path), "other", previous=a)
    current = Session(Archive.create(tmp_path), "lab", previous=a)
    current.append(data, BASE - 6, BASE + 1, (BASE + 3) * 10**9, 2, 1)
    assert current.packets[1]["similar"]
    record = a.directory / "input-01"
    record.write_bytes(record.read_bytes() + b"!")
    with pytest.raises(ValueError):
        restore(a)


def test_setup_does_not_overwrite_or_expose_tokens(tmp_path: Path):
    f = tmp_path / "sources.json"
    setup(f)
    assert f.stat().st_mode & 0o077 == 0
    cfg = load_config(f)
    assert cfg.github is None and "token" not in f.read_text()
    with pytest.raises(FileExistsError):
        setup(f)
    contents = json.loads(f.read_text())
    contents["prometheus"] = "http://127.0.0.1:1"
    f.write_text(json.dumps(contents))
    a = Archive.create(tmp_path)
    report = capture(a, load_config(f), int(time.time()) - 60, int(time.time()), None)
    assert report[0]["outcome"] == "abstain"
    assert report[0]["sources"][0]["status"] == "unavailable"
    assert report == restore(a)


def test_real_http_bridge_and_late_cut(tmp_path):
    from research.experiments.integration.lab import collect

    a = Archive.create(tmp_path)
    packets = collect(a, ["delayed"])
    assert [p["outcome"] for p in packets] == ["abstain", "release"]
    assert len(packets[0]["edges"]) == 1 and len(packets[1]["edges"]) == 2
    assert packets == restore(a)
    assert packets[-1]["sources"][0]["status"] == "ok"
    assert "delayed" not in json.dumps(packets)
    assert "Bearer " not in json.dumps(packets)


def test_process_meter_excludes_unrelated_and_preserves_cpu():
    from research.experiments.integration.trial import tree

    samples = {}
    rss, n = tree(
        "10 1 20 0:03.00\n11 10 55 0:02.15\n12 11 23 0:00.45\n13 1 333 0:55.00",
        10,
        samples,
    )
    assert (rss, n) == (98 * 1024, 3)
    tree("10 1 22 0:04.00", 10, samples)
    assert sum(samples.values()) == pytest.approx(6.60)

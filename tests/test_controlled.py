import json
from http.client import HTTPConnection

import pytest

from aegis.live.archive import Archive
from aegis.live.viewer import Viewer
from research.experiments.controlled.run import collect, replay


def test_viewer_is_loopback_only_and_read_only(tmp_path):
    with Viewer(tmp_path) as viewer:

        def get(path="/packets", method="GET", **headers):
            connection = HTTPConnection("127.0.0.1", viewer.port, timeout=2)
            connection.request(method, path, headers=headers)
            result = connection.getresponse()
            data = result.read()
            connection.close()
            return result.status, data, result.headers

        assert get()[0] == 401
        assert get(Host="external.invalid")[0] == 403
        assert get(Origin="https://external.invalid")[0] == 403
        assert get("/../.key")[0] == 404
        assert get("/packets?case=1")[0] == 404
        assert get("/packets", "POST")[0] == 405
        code = viewer.code_path.read_text().strip()
        assert code and code.encode() not in get("/")[1]
        status, data, headers = get(Authorization="Bearer " + code)
        assert status == 200 and json.loads(data) == {
            "mode": "collecting",
            "packets": [],
        }
        assert "no-store" in headers["Cache-Control"]
        assert "default-src 'none'" in headers["Content-Security-Policy"]
        assert get("/live.js")[0] == 200
    assert not viewer.code_path.exists()


def test_archive_restart_and_denial(tmp_path):
    owner = Archive.create(tmp_path)
    result = collect(owner, ["delayed"])
    assert [p["outcome"] for p in result] == ["abstain", "release"]
    assert result[0]["received"] == 80 and result[1]["received"] == 96
    assert replay(Archive.open(tmp_path, owner.id)) == result
    assert "delayed" not in json.dumps(result)
    (owner.directory / "receipt").write_bytes(b"changed")
    with pytest.raises(ValueError):
        replay(owner)


def test_private_scope_and_deadline(tmp_path):
    from research.experiments.controlled.run import Budget

    tmp_path.chmod(0o755)
    with pytest.raises(PermissionError):
        Archive.create(tmp_path)
    tmp_path.chmod(0o700)
    book = Archive.create(tmp_path)
    budget = Budget(book.directory)
    budget.started -= 190
    with pytest.raises(RuntimeError, match="budget"):
        budget.check()
    with pytest.raises(ValueError):
        collect(book, ["unknown"])
    assert not (book.directory / "receipt").exists()


def test_scoring_keeps_misses_and_noisy_controls():
    from research.experiments.controlled.score import grade

    result = grade(
        "coincidence",
        {
            "outcome": "release",
            "lead": "checkout",
            "onset": "instant",
            "deployment": "instant",
        },
        "inventory",
    )
    assert result["wrong_release"] and not result["localized"] and result["chart_hit"]
    assert not result["correct"] and result["latest_wrong"]
    control = grade(
        "noisy",
        {"outcome": "healthy", "lead": None, "onset": None, "deployment": "instant"},
        "gateway",
    )
    assert (
        control["correct"]
        and control["detection_correct"]
        and not control["false_lead"]
    )
    assert control["localized"] is None

"""verify and status on a derived library that exists (the example has no
code yet, and its check and interpreter need the application's stack)."""

import datetime
import json


def triage_all(project, knork):
    assert knork("tests", "add", "--json", project.test_line()).code == 0
    ported = project.test_line(test="tests/core/test_a.py", status="ported", local="src/slim/test_core.py", reason="")
    assert knork("tests", "add", "--json", ported).code == 0


def test_verify_is_not_as_good_while_upstream_tests_are_untriaged(project, knork):
    res = knork("verify")
    assert res.code == 1, res
    assert res.json["as_good"] is False and res.json["untriaged"] == 2
    assert res.json["check"] == {"cmd": "true", "exit": 0}


def test_verify_passes_and_says_where_the_library_is_better(project, knork):
    triage_all(project, knork)
    res = knork("verify")
    assert res.code == 0, res
    doc = res.json
    assert doc["as_good"] is True and doc["worse"] == []
    # the registered fix whose test passes, and the measure tied to the speed motive
    assert doc["better"][0] == "D1: empty input returns None"
    assert any(b.startswith("modules_loaded 0.") for b in doc["better"])
    assert len(json.loads((project.dir / "scorecard.json").read_text())["runs"]) == 1


def test_verify_fails_when_the_check_fails(project, knork):
    triage_all(project, knork)
    project.write_scope(check="echo boom && false")
    res = knork("verify")
    assert res.code == 1
    # the measures still count; the fix divergence does not, since its test did not pass
    assert res.json["as_good"] is False
    assert not any(b.startswith("D1") for b in res.json["better"])
    assert any(b.startswith("modules_loaded") for b in res.json["better"])
    assert "boom" in res.json["check"]["tail"]


def test_verify_fails_on_a_missed_target(project, knork):
    triage_all(project, knork)
    project.write_scope(max_ratio=0.0001)
    res = knork("verify")
    assert res.code == 1
    assert res.json["as_good"] is True
    assert res.json["worse"][0].startswith("target modules_loaded:")


def test_status_runs_exit_probes_and_reports_held_changes(project, knork):
    project.write_scope(probe="true")
    today = datetime.date.today()
    held = project.ledger_line(
        verdict="held", local_commit=None, seen=(today - datetime.timedelta(days=40)).isoformat(),
        recheck_after=(today - datetime.timedelta(days=1)).isoformat(),
    )
    assert knork("ledger", "add", "--json", held).code == 0
    (project.dir / "briefs").mkdir()
    (project.dir / "briefs" / "2026-12-17_open.md").write_text("# Open\n\n## Recommendation\n\nassess\n\n## Decision\n\n<!-- accepted or rejected, date, by whom -->\n")
    (project.dir / "briefs" / "2026-12-10_done.md").write_text("# Done\n\n## Decision\n\nRejected 2026-12-11, by M.\n")

    res = knork("status")
    assert res.code == 0, res
    doc = res.json
    assert doc["exits"][0] == {"kind": "rejoin", "when": "the upstream ships a small core", "met": True}
    assert doc["exits"][1]["met"] is None
    assert doc["held"] == [{
        "id": "up#11", "class": "bugfix", "seen": held and json.loads(held)["seen"],
        "recheck_after": json.loads(held)["recheck_after"], "due": True,
    }]
    # a bugfix has waited 40 days against a 30-day limit
    assert doc["lag"]["bugfix"] == {"days": 40, "limit": 30, "ok": False}
    assert doc["lag"]["security"]["ok"] is True
    assert doc["briefs_undecided"] == ["briefs/2026-12-17_open.md"]
    assert doc["upstreams"][0]["pin_tag"] == "v1.0.0"

"""The append-only logs: ledger.jsonl, tests.jsonl and log.jsonl."""

import json
import re

UTC = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")


def lines(path) -> list[dict]:
    return [json.loads(raw) for raw in path.read_text().splitlines()] if path.exists() else []


def test_ledger_add_appends_a_valid_line(project, knork):
    res = knork("ledger", "add", "--json", project.ledger_line())
    assert res.code == 0, res
    assert [row["id"] for row in lines(project.dir / "ledger.jsonl")] == ["up#11"]
    assert knork("validate").code == 0


def test_a_port_without_a_call_site_is_refused(project, knork):
    res = knork("ledger", "add", "--json", project.ledger_line(cites=[]))
    assert res.code == 1
    assert "needs a call site from inventory.json" in res.err and "out_of_scope" in res.err
    assert lines(project.dir / "ledger.jsonl") == []


def test_a_cite_must_be_a_site_the_inventory_recorded(project, knork):
    res = knork("ledger", "add", "--json", project.ledger_line(cites=["src/app/client.py:99"]))
    assert res.code == 1 and "is not a call or reference site" in res.err
    # the same site named from the scan root is the same site
    assert knork("ledger", "add", "--json", project.ledger_line(cites=["app/client.py:7"])).code == 0


def test_ledger_enums_and_references_are_checked(project, knork):
    bad = {
        "an unknown verdict": project.ledger_line(verdict="merged"),
        "an unknown class": project.ledger_line(**{"class": "chore"}),
        "an undeclared capability": project.ledger_line(capability="streaming"),
        "an unknown upstream": project.ledger_line(upstream="elsewhere"),
        "held without a recheck date": project.ledger_line(verdict="held", local_commit=None),
        "a divergence that is not registered": project.ledger_line(verdict="diverged", divergence="D9"),
        "a brief that does not exist": project.ledger_line(verdict="briefed", brief="briefs/2026-12-17_x.md"),
        "security without vex": project.ledger_line(**{"class": "security"}),
        "not_affected without a justification": project.ledger_line(
            verdict="not_applicable", vex={"status": "not_affected"}, **{"class": "security"},
        ),
        "noted for a used capability": project.ledger_line(verdict="noted"),
        "a missing key": json.dumps({"id": "up#11"}),
    }
    for what, line in bad.items():
        res = knork("ledger", "add", "--json", line)
        assert res.code == 1, f"{what} was accepted"
    assert lines(project.dir / "ledger.jsonl") == []


def test_only_a_held_line_can_be_followed_by_another(project, knork):
    held = project.ledger_line(verdict="held", action="auto", local_commit=None, recheck_after="2026-12-24")
    assert knork("ledger", "add", "--json", held).code == 0
    assert knork("ledger", "add", "--json", project.ledger_line()).code == 0
    res = knork("ledger", "add", "--json", project.ledger_line())
    assert res.code == 1 and "already has a terminal line" in res.err
    assert [row["verdict"] for row in lines(project.dir / "ledger.jsonl")] == ["held", "ported"]
    assert knork("validate").code == 0


def test_a_diverged_line_names_a_registered_divergence(project, knork):
    line = project.ledger_line(verdict="diverged", divergence="D1", local_commit=None)
    assert knork("ledger", "add", "--json", line).code == 0


def test_a_security_line_carries_its_applicability(project, knork):
    line = project.ledger_line(
        id="GHSA-xxxx-yyyy-zzzz", verdict="not_applicable", capability=None, cites=[], action=None, local_commit=None,
        vex={"status": "not_affected", "justification": "vulnerable_code_not_present"}, **{"class": "security"},
    )
    assert knork("ledger", "add", "--json", line).code == 0


def test_tests_add_needs_a_reason_unless_ported(project, knork):
    res = knork("tests", "add", "--json", project.test_line(reason=""))
    assert res.code == 1 and "needs a reason" in res.err
    res = knork("tests", "add", "--json", project.test_line(status="ported", reason=""))
    assert res.code == 1 and "needs 'local'" in res.err
    res = knork("tests", "add", "--json", project.test_line(status="done"))
    assert res.code == 1
    assert lines(project.dir / "tests.jsonl") == []


def test_tests_add_refuses_a_second_line_for_the_same_test(project, knork):
    assert knork("tests", "add", "--json", project.test_line()).code == 0
    res = knork("tests", "add", "--json", project.test_line(status="skipped"))
    assert res.code == 1 and "already has a line" in res.err
    assert len(lines(project.dir / "tests.jsonl")) == 1


def test_a_revises_line_corrects_the_line_before_it(project, knork):
    assert knork("tests", "add", "--json", project.test_line()).code == 0
    res = knork("tests", "add", "--json", project.test_line(status="skipped", revises=True))
    assert res.code == 0, res
    assert res.json["revises"] is True
    core = knork("tests", "status").json["capabilities"][0]
    assert (core["skipped"], core["not_applicable"]) == (1, 0)
    assert knork("validate").code == 0


def test_revises_needs_a_line_to_revise(project, knork):
    res = knork("tests", "add", "--json", project.test_line(revises=True))
    assert res.code == 1 and "has no line to revise" in res.err
    res = knork("tests", "add", "--json", project.test_line(revises=False))
    assert res.code == 1 and "'revises' must be true" in res.err
    assert lines(project.dir / "tests.jsonl") == []


def test_validate_refuses_a_hand_written_duplicate(project, knork):
    line = project.test_line() + "\n"
    (project.dir / "tests.jsonl").write_text(line + line)
    res = knork("validate")
    assert res.code == 1 and "tests.jsonl: line 2: duplicate entry for up: tests/core/test_b.py" in res.err
    (project.dir / "tests.jsonl").write_text(project.test_line(revises=True) + "\n")
    res = knork("validate")
    assert res.code == 1 and "tests.jsonl: line 1: revises up: tests/core/test_b.py but no earlier line" in res.err


def test_tests_add_file_writes_all_or_nothing(project, knork):
    good = [
        project.test_line(),
        project.test_line(test="tests/core/test_a.py", status="ported", local="src/slim/test_core.py", reason=""),
        project.test_line(status="skipped", revises=True),
    ]
    batch = project.root / "batch.jsonl"
    batch.write_text(good[0] + "\n\n" + project.test_line(status="done") + "\n" + good[1] + "\n")
    res = knork("tests", "add", "--file", batch)
    assert res.code == 1 and "tests line refused: line 2: status \"done\"" in res.err
    assert lines(project.dir / "tests.jsonl") == []
    batch.write_text("\n".join(good) + "\n")
    res = knork("tests", "add", "--file", batch)
    assert res.code == 0, res
    assert res.json == {"added": 3}
    assert len(lines(project.dir / "tests.jsonl")) == 3


def test_tests_add_file_reads_stdin_and_takes_one_source(project, knork):
    res = knork("tests", "add", "--file", "-", input=project.test_line() + "\n")
    assert res.code == 0 and res.json == {"added": 1}, res
    res = knork("tests", "add", "--json", project.test_line(), "--file", "-", input="")
    assert res.code != 0 and "pass --json or --file, not both" in res.err
    assert len(lines(project.dir / "tests.jsonl")) == 1


def write_runs(project, *derived: dict):
    runs = [
        {"date": "2026-12-01", "commit": None, "upstream": {"import_ms": 1000}, "derived": d,
         "errors": {}, "ratios": None if d is None else {k: v / 1000 for k, v in d.items()}, "targets": []}
        for d in derived
    ]
    (project.dir / "scorecard.json").write_text(json.dumps({"schema": 1, "runs": runs}))


def log_line(**fields) -> str:
    return json.dumps({"action": "port", "summary": "ported the core", **fields})


def test_log_add_stamps_the_stage_time_and_no_commit_outside_git(project, knork):
    res = knork("log", "add", "--json", log_line())
    assert res.code == 0, res
    row = res.json
    assert list(row) == ["at", "action", "summary", "stage", "commit", "metrics"]
    assert UTC.match(row["at"]) and row["stage"] == "shadow"
    assert row["commit"] is None and row["metrics"] is None
    assert lines(project.dir / "log.jsonl") == [row]


def test_log_add_snapshots_the_last_measured_run(app, knork):
    assert knork("measure").code == 0
    assert knork("measure").code == 0
    res = knork("log", "add", "--json", log_line(version="2026.12.0", duration_s=12.5))
    assert res.code == 0, res
    row = res.json
    assert row["commit"] == app.head[:12]
    assert row["metrics"]["run"] == 1 and row["metrics"]["commit"] == app.head[:12]
    assert set(row["metrics"]) == {"run", "date", "commit", "upstream", "derived", "ratios"}
    assert list(row) == ["at", "action", "summary", "stage", "commit", "version", "duration_s", "metrics"]


def test_log_add_keeps_what_it_is_given(project, knork):
    write_runs(project, None, {"import_ms": 5})
    given = {"at": "2026-12-19T07:39:38Z", "commit": "5df26a6754d1", "scorecard_run": 0, "meta": {"note": "x"}}
    res = knork("log", "add", "--json", log_line(**given))
    assert res.code == 0, res
    row = res.json
    assert row["at"] == given["at"] and row["commit"] == given["commit"]
    assert row["metrics"]["run"] == 0 and row["metrics"]["derived"] is None
    assert "scorecard_run" not in row and row["meta"] == {"note": "x"}


def test_log_add_takes_the_stage_it_is_given(project, knork):
    # written after the stage moved on: the Contract says shadow
    res = knork("log", "add", "--json", log_line(action="cutover", stage="oracle"))
    assert res.code == 0, res
    assert res.json["stage"] == "oracle" and res.json["action"] == "cutover"
    assert knork("validate").code == 0


def test_log_add_refusals_write_nothing(project, knork):
    write_runs(project, {"import_ms": 5})
    bad = {
        "an unknown action": (log_line(action="merge"), 'action "merge"'),
        "an empty summary": (log_line(summary=""), "'summary' must be a non-empty string"),
        "a negative token count": (log_line(tokens={"input": -1}), "'tokens' must be"),
        "an unknown stage": (log_line(stage="live"), 'stage "live"; allowed: baseline'),
        "an unknown key": (log_line(cost=1), "unknown keys: cost"),
        "a run that is not there": (log_line(scorecard_run=5), "scorecard_run 5: scorecard.json has 1 runs"),
    }
    for what, (line, message) in bad.items():
        res = knork("log", "add", "--json", line)
        assert res.code == 1, f"{what} was accepted"
        assert f"log line refused: {message}" in res.err, what
    assert not (project.dir / "log.jsonl").exists()


def test_log_list_totals_and_one_point_per_run(project, knork):
    write_runs(project, {"import_ms": 5})
    assert knork("log", "add", "--json", log_line(duration_s=10, tokens={"output": 1}, cost_usd=0.5)).code == 0
    assert knork("log", "add", "--json", log_line(duration_s=20, tokens={"output": 2}, cost_usd=0.25)).code == 0
    res = knork("log", "list")
    assert res.code == 0, res
    assert len(res.json["entries"]) == 2
    assert res.json["totals"] == {"entries": 2, "duration_s": 30, "cost_usd": 0.75, "tokens": {"output": 3}}
    first = res.json["entries"][0]
    assert res.json["series"] == {"import_ms": [
        {"at": first["at"], "commit": None, "version": None, "run": 0, "derived": 5, "ratio": 0.005},
    ]}


def test_validate_checks_a_hand_written_log_line(project, knork):
    assert knork("log", "add", "--json", log_line()).code == 0
    row = lines(project.dir / "log.jsonl")[0]
    (project.dir / "log.jsonl").write_text(json.dumps({**row, "action": "merge"}) + "\n")
    res = knork("validate")
    assert res.code == 1
    assert any(p.startswith("log.jsonl: line 1: ") for p in res.json["problems"])


def test_status_reports_the_last_log_line(project, knork):
    assert knork("status").json["log"] is None
    assert knork("log", "add", "--json", log_line(cost_usd=1.5)).code == 0
    log = knork("status").json["log"]
    assert log["last"]["action"] == "port" and log["last"]["summary"] == "ported the core"
    assert log["totals"]["entries"] == 1 and log["totals"]["cost_usd"] == 1.5

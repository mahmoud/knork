"""kind = "fork": a tree that started as the upstream's and kept changing.
Drift is computed, upstream changes carry evidence against the fork's tree,
and topics hold the stance."""

import json

import pytest

from conftest import DIVERGENCES

REGISTER = DIVERGENCES + """
## D3 (add): extra returns 2
- Stance: keep
- Decided: 2026-12-01 @someone
- Why: we needed it before the upstream had it.
- Paths: pkg/extra/**
- Test: none
- Checked: 0000000

## D4 (omit): empty input handling
- Stance: undecided
- Proposed: take (applies cleanly)
- Why: the upstream fixed it after the fork point.
- Test: none
- Checked: 0000000
"""


@pytest.fixture
def run(fork, knork):
    return lambda *args: knork(*args, cwd=fork.root)


def edit_scope(fork, old: str, new: str):
    scope = fork.dir / "SCOPE.md"
    text = scope.read_text()
    assert old in text
    scope.write_text(text.replace(old, new, 1))


def candidates(res) -> dict:
    return {c["subject"]: c for c in res.json["upstreams"][0]["candidates"]}


def triage_rest(fork, run, to: str, skip: tuple = ()):
    """A line for every change up to ``to`` that has none, as the refused bump lists them."""
    res = run("lock", "bump", "--upstream", "up", "--to", to)
    assert res.code == 1, res
    for cid in res.err.strip().splitlines()[1:]:
        assert cid not in skip
        line = fork.ledger_line(id=cid, verdict="not_applicable", capability=None, action=None, **{"class": "internal"})
        assert run("ledger", "add", "--json", line).code == 0


def test_the_fork_fixture_is_valid(fork, run):
    res = run("validate")
    assert res.code == 0, res
    assert res.json["warnings"] == []


def test_a_fork_is_born_detached_from_one_anchor(fork, run):
    edit_scope(fork, 'stage = "detached"', 'stage = "shadow"')
    res = run("validate")
    assert res.code == 1
    assert 'Contract: top level: a fork is born at the last stage; set stage = "detached"' in res.err.splitlines()

    edit_scope(fork, 'stage = "shadow"', 'stage = "detached"')
    edit_scope(fork, 'roles = ["anchor", "oracle", "data"]', 'roles = ["oracle", "data"]')
    res = run("validate")
    assert res.code == 1
    assert (
        'Contract: [[upstream]]: a fork needs one git upstream with the role "anchor": '
        "the repository it was forked from"
    ) in res.err.splitlines()


def test_the_first_bump_sets_the_base_and_later_ones_leave_it(fork, run, upstream):
    lock = fork.dir / "lock.toml"
    assert f'base = "{upstream.sha["init"]}"' in lock.read_text()

    triage_rest(fork, run, "v1.2.0")
    res = run("lock", "bump", "--upstream", "up", "--to", "v1.2.0")
    assert res.code == 0, res
    assert res.json["pin"] == upstream.sha["prices"] and res.json["base"] == upstream.sha["init"]
    assert f'base = "{upstream.sha["init"]}"' in lock.read_text()
    assert run("validate").code == 0

    res = run("lock", "bump", "--upstream", "up", "--to", "v1.2.0", "--base", "v1.1.0")
    assert res.code == 0, res
    assert res.json["base"] == upstream.sha["proxy13"] and res.json["pin"] == upstream.sha["prices"]
    assert f'base = "{upstream.sha["proxy13"]}"' in lock.read_text()


def test_base_is_only_for_a_fork(project, knork):
    res = knork("lock", "bump", "--upstream", "up", "--to", "v1.0.0", "--base", "v1.0.0")
    assert res.code == 1 and '--base is for kind = "fork"' in res.err
    assert "base" not in (project.dir / "lock.toml").read_text()


def test_drift_is_the_forks_own_changes(fork, run, upstream):
    (fork.dir / "DIVERGENCES.md").write_text(REGISTER)
    res = run("drift")
    assert res.code == 0, res
    doc = res.json
    assert doc["upstream"] == "up" and doc["against"] == upstream.sha["init"]
    assert doc["head"] == fork.head and doc["dirty"] is False
    assert doc["counts"] == {"identical": 2, "modified": 2, "removed": 1, "added": 1}
    files = {f["path"]: f for f in doc["files"]}
    assert list(files) == ["pkg/core/ours.py", "pkg/extra/b.py", "pkg/other/o.py", "tests/core/test_b.py"]
    other = files["pkg/other/o.py"]
    assert other["state"] == "modified" and other["lines"] == {"added": 1, "removed": 0}
    assert other["capabilities"] == [] and other["divergences"] == []
    assert files["pkg/core/ours.py"]["state"] == "added" and files["pkg/core/ours.py"]["capabilities"] == ["core"]
    assert files["tests/core/test_b.py"]["state"] == "removed"
    extra = files["pkg/extra/b.py"]
    assert extra["lines"] == {"added": 1, "removed": 1} and extra["divergences"] == ["D3"]
    assert doc["capabilities"] == [
        {"capability": "core", "identical": 2, "modified": 0, "removed": 1, "added": 1},
        {"capability": "extra", "identical": 0, "modified": 1, "removed": 0, "added": 0},
    ]


def test_drift_against_a_later_upstream_commit(fork, run, upstream):
    doc = run("drift", "--against", "v1.1.0").json
    assert doc["against"] == upstream.sha["proxy13"]
    states = {f["path"]: f["state"] for f in doc["files"]}
    # the upstream's #12 made the change the fork had made itself
    assert "pkg/extra/b.py" not in states
    assert states["pkg/core/a.py"] == "modified" and states["tests/core/test_b.py"] == "removed"


def test_drift_sees_uncommitted_work(fork, run):
    (fork.root / "pkg" / "core" / "a.py").write_text("def run(x):\n    return x\n\n\nEXTRA = 1\n")
    doc = run("drift").json
    assert doc["dirty"] is True and doc["counts"]["modified"] == 3


def test_drift_needs_a_fork(project, knork):
    res = knork("drift")
    assert res.code == 1
    assert 'drift compares a tree that started as the upstream\'s; it needs kind = "fork"' in res.err


def test_changes_say_how_each_commit_meets_the_fork(fork, run):
    (fork.dir / "DIVERGENCES.md").write_text(REGISTER)
    res = run("changes")
    assert res.code == 0, res
    found = candidates(res)

    fix = found["fix(core): handle empty input (#11)"]
    assert fix["applies"] == "clean" and fix["conflicts"] == [] and fix["overlaps"] == []
    assert fix["divergences"] == [] and fix["topic"] is None

    extra = found["feat(extra): add a thing (#12)"]
    assert extra["applies"] == "present" and extra["overlaps"] == ["pkg/extra/b.py"]
    assert extra["divergences"] == ["D3"]

    regression = found["fix(core): regression in empty input (#14)"]
    assert regression["applies"] == "conflict" and regression["conflicts"] == ["pkg/core/a.py"]
    assert regression["overlaps"] == []

    tests = found["test(core): more cases (#15)"]
    assert tests["applies"] == "conflict" and tests["overlaps"] == ["tests/core/test_b.py"]


def test_changes_carry_no_evidence_outside_a_fork(project, knork):
    first = knork("changes").json["upstreams"][0]["candidates"][0]
    assert not {"applies", "conflicts", "overlaps", "divergences", "topic"} & set(first)


def test_a_topic_keeps_its_commits_after_the_pin_passes_them(fork, run, upstream):
    (fork.dir / "DIVERGENCES.md").write_text(REGISTER)
    held = {"verdict": "held", "action": "digest", "divergence": "D4", "recheck_after": "2027-01-17"}
    bad = fork.ledger_line(sha=upstream.sha["fix11"][:12], **held)
    res = run("ledger", "add", "--json", bad)
    assert res.code == 1 and "'sha' must be the upstream commit's full sha (40 hex characters)" in res.err

    with_sha = fork.ledger_line(sha=upstream.sha["fix11"], **held)
    res = run("ledger", "add", "--json", with_sha)
    assert res.code == 0, res
    assert list(res.json)[-1] == "sha" and res.json["sha"] == upstream.sha["fix11"]
    assert run("ledger", "add", "--json", fork.ledger_line(id="up#14", **held)).code == 0
    assert run("validate").code == 0

    found = candidates(run("changes"))
    assert found["fix(core): handle empty input (#11)"]["topic"] == "D4"
    assert found["feat(extra): add a thing (#12)"]["topic"] is None
    listed = run("divergences", "list").json["entries"][3]["upstream"]
    assert listed == [
        {"id": "up#11", "verdict": "held", "sha": upstream.sha["fix11"]},
        {"id": "up#14", "verdict": "held", "sha": None},
    ]

    triage_rest(fork, run, "v1.2.0", skip=("up#11", "up#14"))
    assert run("lock", "bump", "--upstream", "up", "--to", "v1.2.0").code == 0
    assert run("changes").json["upstreams"][0]["candidates"] == []

    res = run("changes", "--topic", "D4")
    assert res.code == 0, res
    up = res.json["upstreams"][0]
    assert up["topic"] == "D4" and up["pin"] == upstream.sha["prices"]
    assert up["unresolved"] == ["up#14"]
    (only,) = up["candidates"]
    assert only["id"] == "up#11" and only["sha"] == upstream.sha["fix11"] and only["in_ledger"] is True
    assert only["applies"] == "clean" and only["topic"] == "D4"
    assert only["files"] == ["pkg/core/a.py", "tests/core/test_a.py"]
    assert only["maturity"]["releases"] == 2


def test_topic_is_refused_where_it_means_nothing(fork, run, project, knork):
    res = run("changes", "--topic", "D9")
    assert res.code == 1 and "D9: no such entry in DIVERGENCES.md" in res.err
    res = knork("changes", "--topic", "D1")
    assert res.code == 1 and '--topic needs kind = "fork"' in res.err


def test_watch_ports_nothing_unasked(fork, run):
    readme = (fork.dir / "README.md").read_text()
    assert (
        "| What may happen without a person | security pr, bugfix digest, data digest, perf digest, "
        "deprecation digest, feature digest, breaking digest, internal ignore |"
    ) in readme
    assert "| What shows a departure | `knork changes`, `knork advisories`, `knork drift` |" in readme
    assert "| What stays true | The fork's own check passes" in readme

    line = fork.ledger_line(verdict="not_applicable", capability=None, action="digest", note="already in the fork")
    assert run("ledger", "add", "--json", line).code == 0
    res = run("ledger", "add", "--json", fork.ledger_line(id="up#12", verdict="not_applicable", action="merge"))
    assert res.code == 1 and "allowed: auto, pr, brief, digest, ignore or null" in res.err


def test_an_upstream_test_the_fork_still_holds_is_kept(fork, run):
    res = run("tests", "status")
    assert res.code == 0, res
    core = res.json["capabilities"][0]
    assert core["capability"] == "core" and core["files"] == 2
    assert core["kept"] == 1 and core["untriaged"] == 1
    assert core["untriaged_files"] == ["tests/core/test_b.py"]

    dropped = fork.test_line(reason="we do not run the proxy cases")
    assert run("tests", "add", "--json", dropped).code == 0
    core = run("tests", "status").json["capabilities"][0]
    assert (core["kept"], core["not_applicable"], core["untriaged"]) == (1, 1, 0)


def test_tests_status_has_no_kept_outside_a_fork(project, knork):
    assert "kept" not in knork("tests", "status").json["capabilities"][0]


def test_verify_judges_a_fork_by_its_own_check(fork, run):
    res = run("verify")
    assert res.code == 1 and res.json["untriaged"] == 1

    assert run("tests", "add", "--json", fork.test_line(reason="we do not run the proxy cases")).code == 0
    res = run("verify")
    assert res.code == 0, res
    doc = res.json
    assert doc["as_good"] is True and doc["ratios"] is None and doc["worse"] == []
    assert doc["check"] == {"cmd": "true", "exit": 0}
    last = json.loads((fork.dir / "scorecard.json").read_text())["runs"][-1]
    assert last["upstream"] is None and last["derived"]["modules_loaded"] > 0


def test_a_fork_has_no_upstream_measurement(fork, run):
    edit_scope(fork, 'derived = "', 'upstream = "true"\nderived = "')
    res = run("validate")
    assert res.code == 1
    assert res.err.strip() == "Contract: [[measure]] modules_loaded: a fork has no upstream measurement; remove 'upstream'"


def test_tradeoff_for_a_fork_has_no_baseline_and_no_inventory(fork, run):
    res = run("tradeoff", "--write")
    assert res.code == 0, res
    scope = (fork.dir / "SCOPE.md").read_text()
    assert "A fork has no baseline to beat: it is judged by its own check and by its recorded stances." in scope
    assert "No inventory: a fork carries the upstream's whole tree; `knork drift` reports what has changed" in scope
    assert "- Upstream commits in scope (up):" in scope
    assert run("validate").code == 0

"""changes, churn, tests status and lock bump against a real upstream."""

import json


def candidates(res) -> dict:
    return {c["subject"]: c for c in res.json["upstreams"][0]["candidates"]}


def test_changes_lists_only_commits_touching_mapped_paths(project, knork, upstream):
    res = knork("changes")
    assert res.code == 0, res
    up = res.json["upstreams"][0]
    found = candidates(res)
    assert list(found) == [
        "fix(core): handle empty input (#11)",
        "feat(extra): add a thing (#12)",
        "fix(core): regression in empty input (#14)",
        "test(core): more cases (#15)",
        "feat(core): new mode (#16)",
        'Revert "feat(core): new mode (#16)"',
    ]
    # docs, the excluded proxy commit, the data file and the unrelated chore
    assert up["unmapped_count"] == 4
    assert up["pin"] == upstream.sha["init"]
    assert up["head"] == upstream.sha["other"]


def test_changes_describes_each_candidate(project, knork, upstream):
    found = candidates(knork("changes"))
    fix = found["fix(core): handle empty input (#11)"]
    assert fix["id"] == "up#11" and fix["pr"] == 11
    assert fix["files"] == ["pkg/core/a.py", "tests/core/test_a.py"]
    assert fix["capabilities"] == ["core"] and fix["tiers"] == ["used"]
    assert fix["touches_tests"] is True and fix["tests_only"] is False
    assert fix["in_ledger"] is False

    assert found["feat(extra): add a thing (#12)"]["tiers"] == ["reserved"]
    assert found["test(core): more cases (#15)"]["tests_only"] is True
    revert = found['Revert "feat(core): new mode (#16)"']
    assert revert["id"] == "up@" + upstream.sha["revert16"][:12] and revert["pr"] is None


def test_changes_maturity_counts_releases_followups_and_reverts(project, knork):
    found = candidates(knork("changes"))
    fix = found["fix(core): handle empty input (#11)"]["maturity"]
    # in v1.1.0 and v1.2.0; the rc tag is not a release
    assert fix["releases"] == 2
    assert fix["age_days"] in (26, 27, 28)  # v1.1.0 was cut 27 days ago
    # the regression fix and the revert both touched pkg/core/a.py afterwards
    assert fix["followups"] == 2
    assert fix["reverted"] is False

    feature = found["feat(core): new mode (#16)"]["maturity"]
    assert feature["reverted"] is True
    assert feature["releases"] == 1

    tests_only = found["test(core): more cases (#15)"]["maturity"]
    assert tests_only["followups"] == 0


def test_changes_reports_the_data_file(project, knork, upstream):
    data = knork("changes").json["upstreams"][0]["data"]
    assert data == [{
        "path": "prices.json", "local": "data/prices.json", "changed": True,
        "commit": upstream.sha["prices"], "id": "up@" + upstream.sha["prices"][:12], "in_ledger": False,
    }]


def test_changes_up_to_a_target(project, knork, upstream):
    res = knork("changes", "--target", "v1.1.0")
    up = res.json["upstreams"][0]
    assert [c["id"] for c in up["candidates"]] == ["up#11", "up#12"]
    assert up["head"] == upstream.sha["proxy13"]
    assert up["data"][0]["changed"] is False
    # the later fix and revert are outside the scanned range
    assert up["candidates"][0]["maturity"]["followups"] == 0


def test_changes_sees_new_upstream_commits_and_offline_does_not(project, knork, upstream):
    assert len(knork("changes").json["upstreams"][0]["candidates"]) == 6
    upstream.commit("fix17", "fix(core): another (#17)", {"pkg/core/a.py": "def run(x):\n    return x\n"}, days_ago=0)
    assert len(knork("changes", "--offline").json["upstreams"][0]["candidates"]) == 6
    assert len(knork("changes").json["upstreams"][0]["candidates"]) == 7


def test_churn_per_capability(project, knork):
    res = knork("churn")
    assert res.code == 0, res
    up = res.json["upstreams"][0]
    areas = {a["capability"]: a for a in up["areas"]}
    core = areas["core"]
    assert core["tier"] == "used"
    # init, #11, #14, #16 and the revert; the proxy commit is excluded
    assert core["commits_6mo"] == core["commits_12mo"] == 5
    assert core["commits_since_pin"] == 4
    assert core["test_files"] == 2
    assert core["authors_90d"] == 1
    assert areas["extra"]["tier"] == "reserved" and areas["extra"]["commits_since_pin"] == 1
    assert up["last_release"]["tag"] == "v1.2.0"
    assert up["releases_per_month"] == 0.2  # three releases in the last twelve months
    assert up["totals"]["used"] == {"commits_12mo": 5, "test_files": 2}


def test_churn_before_a_contract_groups_by_upstream_directory(tmp_path, knork, upstream):
    inventory = tmp_path / "inv.json"
    inventory.write_text(json.dumps({"schema": 1, "upstreams": {"up": {
        "files": [], "symbols": {},
        "executed": {"files": {"pkg/core/a.py": 2, "pkg/extra/b.py": 1}, "file_count": 2, "line_count": 3},
    }}}))
    res = knork("churn", "--url", upstream.url, "--pin", "v1.0.0", "--inventory", inventory)
    assert res.code == 0, res
    areas = {a["path"]: a for a in res.json["upstreams"][0]["areas"]}
    assert set(areas) == {"pkg/core/*", "pkg/extra/*"}
    assert areas["pkg/core/*"]["commits_since_pin"] == 4
    assert areas["pkg/extra/*"]["commits_since_pin"] == 1

    # when nothing says which upstream files are reached, there is one area, the whole repository: no runtime
    # pass; a pass that ran no upstream line; a pass over built files the repository does not hold
    for executed in (
        None,
        {"files": {}, "file_count": 0, "line_count": 0},
        {"files": {"dist/index.mjs": 564}, "file_count": 1, "line_count": 564},
    ):
        inventory.write_text(json.dumps({"schema": 1, "upstreams": {"up": {"files": [], "symbols": {}, "executed": executed}}}))
        res = knork("churn", "--url", upstream.url, "--pin", "v1.0.0", "--inventory", inventory)
        assert res.code == 0, res
        (whole,) = res.json["upstreams"][0]["areas"]
        assert whole["path"] == "**" and whole["commits_since_pin"] == 10


def test_churn_and_tradeoff_for_a_library_built_from_references(tmp_path, knork, upstream):
    # no inventory at all: the reference's whole repository is the one area
    res = knork("churn", "--url", upstream.url, "--pin", "v1.0.0")
    assert res.code == 0, res
    (whole,) = res.json["upstreams"][0]["areas"]
    assert whole["path"] == "**" and whole["commits_since_pin"] == 10
    (tmp_path / "churn.json").write_text(res.out)
    # and the sheet can be drawn from the churn alone, before a scope doc exists
    res = knork("tradeoff", "--churn", tmp_path / "churn.json")
    assert res.code == 0, res
    assert "No baseline yet" in res.out
    assert "No inventory: this derived library is built from references" in res.out
    assert "- Upstream commits in the parts you use" in res.out and "a month" in res.out


def test_tests_status_counts_files_and_finds_partly_recorded_ones(project, knork):
    res = knork("tests", "status")
    assert res.code == 0, res
    core = res.json["capabilities"][0]
    assert core["capability"] == "core" and core["files"] == 2 and core["untriaged"] == 2
    assert sorted(core["untriaged_files"]) == ["tests/core/test_a.py", "tests/core/test_b.py"]
    assert res.json["untriaged"] == 2

    assert knork("tests", "add", "--json", project.test_line()).code == 0
    ported = project.test_line(
        test="tests/core/test_a.py::test_one", status="ported", local="src/slim/test_core.py::test_one", reason="",
    )
    assert knork("tests", "add", "--json", ported).code == 0
    core = knork("tests", "status").json["capabilities"][0]
    assert core["not_applicable"] == 1 and core["untriaged"] == 1
    # one of test_a.py's two tests at the pin has no line yet
    assert core["partial"] == {"tests/core/test_a.py": ["test_two"]}

    skipped = project.test_line(test="tests/core/test_a.py::test_two", status="skipped", reason="needs a live key")
    assert knork("tests", "add", "--json", skipped).code == 0
    res = knork("tests", "status")
    core = res.json["capabilities"][0]
    assert (core["ported"], core["not_applicable"], core["untriaged"]) == (1, 1, 0)
    assert res.json["untriaged"] == 0


def test_a_single_test_needs_the_command_that_lists_a_files_tests(project, knork):
    project.write_scope(lister="")
    scope = project.dir / "SCOPE.md"
    scope.write_text(scope.read_text().replace('tests = ""\n', ""))
    message = (
        "a single test (file::name) needs [tools].tests, the command that lists a file's tests; "
        "record the whole file"
    )
    single = project.test_line(test="tests/core/test_a.py::test_one", status="skipped", reason="needs a live key")
    res = knork("tests", "add", "--json", single)
    assert res.code == 1 and res.err.strip() == f"tests line refused: {message}"
    assert not (project.dir / "tests.jsonl").exists()
    # the whole file needs no lister
    assert knork("tests", "add", "--json", project.test_line(test="tests/core/test_a.py")).code == 0
    with open(project.dir / "tests.jsonl", "a") as f:
        f.write(single + "\n")
    res = knork("validate")
    assert res.code == 1 and res.err.strip() == f"tests.jsonl: line 2: {message}"


def test_the_lister_is_any_command_that_prints_ids(project, knork, tmp_path):
    # a file of another language, listed by a tool of that language: names may hold spaces
    ids = tmp_path / "ids.txt"
    ids.write_text("adds two numbers\n\n  rejects a string  \n")
    project.write_scope(lister=f"cat {ids} #")
    one = project.test_line(test="tests/core/test_a.py::adds two numbers", status="skipped", reason="needs a live key")
    assert knork("tests", "add", "--json", one).code == 0
    core = knork("tests", "status").json["capabilities"][0]
    assert core["partial"] == {"tests/core/test_a.py": ["rejects a string"]}

    project.write_scope(lister="sh -c 'echo cannot parse >&2; exit 4' --")
    res = knork("tests", "status")
    assert res.code == 1 and "[tools].tests failed (exit 4)" in res.err and "cannot parse" in res.err


def test_lock_bump_refuses_until_every_change_has_a_ledger_line(project, knork, upstream):
    res = knork("lock", "bump", "--upstream", "up", "--to", "v1.2.0")
    assert res.code == 1
    missing = res.err.strip().splitlines()[1:]
    assert missing == [
        "up#11", "up#12", "up#14", "up#15", "up#16",
        "up@" + upstream.sha["revert16"][:12], "up@" + upstream.sha["prices"][:12],
    ]
    assert f'pin = "{upstream.sha["init"]}"' in (project.dir / "lock.toml").read_text()

    for cid in missing:
        line = project.ledger_line(
            id=cid, verdict="out_of_scope", capability=None, cites=[], action=None, local_commit=None, **{"class": "internal"},
        )
        assert knork("ledger", "add", "--json", line).code == 0
    # the data file was synced by hand to the target's content
    (project.root / "data").mkdir()
    (project.root / "data" / "prices.json").write_text('{"m": 2}\n')

    res = knork("lock", "bump", "--upstream", "up", "--to", "v1.2.0")
    assert res.code == 0, res
    assert res.json["pin"] == upstream.sha["prices"]
    assert res.json["pin_tag"] == "v1.2.0"
    data = res.json["data"][0]
    assert data["commit"] == upstream.sha["prices"] and len(data["sha256"]) == 64

    # from the new pin only the unrelated chore is left, and it is unmapped
    up = knork("changes").json["upstreams"][0]
    assert up["candidates"] == [] and up["unmapped_count"] == 1
    assert knork("validate").code == 0


def test_before_shadow_the_pin_follows_the_installed_version(project, knork, upstream):
    scope = project.dir / "SCOPE.md"  # the fixture library is at shadow
    scope.write_text(scope.read_text().replace('stage = "shadow"', 'stage = "baseline"'))
    res = knork("lock", "bump", "--upstream", "up", "--to", "v1.1.0")
    assert res.code == 0, res
    assert res.json["pin"] == upstream.sha["proxy13"] and res.json["pin_tag"] == "v1.1.0"


def test_lock_bump_to_an_unknown_ref_fails(project, knork):
    res = knork("lock", "bump", "--upstream", "up", "--to", "v9.9.9")
    assert res.code == 1 and "v9.9.9" in res.err

"""DIVERGENCES.md: the entry format validate enforces, the stance a ledger
line may lean on, and the commit each entry was last checked against."""

import json

import pytest

from conftest import CLIENT, DIVERGENCES, commit

D1_STANCE = "- Stance: keep\n- Decided: 2026-12-01 @someone\n- Why: the spec says so.\n"
D1_CHECKED = "- Test: `src/slim/test_core.py::test_empty`\n- Checked: 0000000\n"


def edit(project, old: str, new: str):
    path = project.dir / "DIVERGENCES.md"
    text = path.read_text()
    assert old in text
    path.write_text(text.replace(old, new, 1))


def test_the_fixture_register_is_valid(project, knork):
    res = knork("validate")
    assert res.code == 0, res
    assert res.json["warnings"] == []


@pytest.mark.parametrize("old, new, message", [
    ("## D1 (fix):", "## D1 (bug):", 'DIVERGENCES.md: D1: kind "bug"; allowed: fix, add, design, omit'),
    ("## D2 (omit):", "## D1 (omit):", "DIVERGENCES.md: D1 appears twice; ids are never reused"),
    ("- Stance: keep\n", "", "DIVERGENCES.md: D1: missing '- Stance:'"),
    ("- Why: the spec says so.\n", "", "DIVERGENCES.md: D1: missing '- Why:'"),
    ("- Test: `src/slim/test_core.py::test_empty`\n", "", "DIVERGENCES.md: D1: missing '- Test:'"),
    ("- Checked: 0000000\n", "", "DIVERGENCES.md: D1: missing '- Checked:'"),
    (
        "- Stance: keep\n- Decided: 2026-12-01 @someone\n", "- Stance: maybe\n",
        'DIVERGENCES.md: D1: stance "maybe"; allowed: undecided, keep, take, retired',
    ),
    (
        "- Decided: 2026-12-01 @someone\n", "",
        "DIVERGENCES.md: D1: stance \"keep\" needs '- Decided: YYYY-MM-DD <who>'",
    ),
    (
        "- Decided: 2026-12-01 @someone\n", "- Decided: last week\n",
        "DIVERGENCES.md: D1: stance \"keep\" needs '- Decided: YYYY-MM-DD <who>'",
    ),
    ("- Stance: keep\n", "- Stance: undecided\n", "DIVERGENCES.md: D1: '- Decided:' is set but the stance is undecided"),
    (
        D1_STANCE, D1_STANCE + "- Proposed: maybe (it might help)\n",
        "DIVERGENCES.md: D1: '- Proposed:' must start with keep, take or retired",
    ),
    (
        "- Stance: keep\n", "- Stance: retired\n",
        "DIVERGENCES.md: D1: a retired entry needs '- Retired: YYYY-MM-DD <reason>'",
    ),
    (
        D1_CHECKED, D1_CHECKED + "- Retired: 2026-12-02 ported\n",
        "DIVERGENCES.md: D1: '- Retired:' is set but the stance is keep",
    ),
    ("- Checked: 0000000\n", "- Checked: yesterday\n", "DIVERGENCES.md: D1: '- Checked:' must be none or a commit sha"),
    (D1_CHECKED, D1_CHECKED + "- Offered: PR 8\n", "DIVERGENCES.md: D1: '- Offered:' must be a URL"),
    (
        D1_CHECKED, D1_CHECKED + "- Detail: notes/D1.md\n",
        "DIVERGENCES.md: D1: '- Detail:' must be divergences/D1-<slug>.md",
    ),
    (
        D1_CHECKED, D1_CHECKED + "- Detail: divergences/D2-no-proxy.md\n",
        "DIVERGENCES.md: D1: '- Detail:' must be divergences/D1-<slug>.md",
    ),
    (
        D1_CHECKED, D1_CHECKED + "- Detail: divergences/D1-empty-input.md\n",
        "DIVERGENCES.md: D1: '- Detail:' divergences/D1-empty-input.md does not exist",
    ),
    (D1_CHECKED, D1_CHECKED + "- Owner: me\n", "DIVERGENCES.md: D1: unknown or repeated field 'Owner'"),
    (D1_CHECKED, D1_CHECKED + "- Why: again\n", "DIVERGENCES.md: D1: unknown or repeated field 'Why'"),
    (
        D1_CHECKED, D1_CHECKED + "It also matters because of a long story.\n",
        'DIVERGENCES.md: D1: text outside a field ("It also matters because of a long story."); move it to a Detail file',
    ),
])
def test_a_malformed_entry_fails_validate(project, knork, old, new, message):
    edit(project, old, new)
    res = knork("validate")
    assert res.code == 1, res
    assert message in res.err.splitlines()


def test_a_detail_file_is_linked_and_titled_by_its_entry(project, knork):
    edit(project, D1_CHECKED, D1_CHECKED + "- Detail: divergences/D1-empty-input.md\n")
    detail = project.dir / "divergences" / "D1-empty-input.md"
    detail.parent.mkdir()
    detail.write_text("# Empty input\n\nWhy it matters.\n")
    res = knork("validate")
    assert res.code == 1
    assert "DIVERGENCES.md: D1: divergences/D1-empty-input.md must start with '# D1: '" in res.err.splitlines()

    detail.write_text("# D1: empty input returns None\n\nWhy it matters.\n")
    assert knork("validate").code == 0

    (project.dir / "divergences" / "D9-stray.md").write_text("# D9: stray\n")
    res = knork("validate")
    assert res.code == 1
    assert "divergences/D9-stray.md: no entry in DIVERGENCES.md links to it" in res.err.splitlines()


def test_a_field_value_continues_on_indented_lines(project, knork):
    edit(project, "- Why: the spec says so.\n", "- Why: the spec\n  says so,\n\n  twice.\n- Paths: src/slim/a.py,\n  `src/slim/b/**`\n")
    assert knork("validate").code == 0
    d1 = knork("divergences", "list").json["entries"][0]
    assert d1["why"] == "the spec says so, twice."
    assert d1["paths"] == ["src/slim/a.py", "src/slim/b/**"]


def test_an_entry_never_checked_warns(project, knork):
    edit(project, "- Checked: 0000000\n", "- Checked: none\n")
    res = knork("validate")
    assert res.code == 0, res
    assert res.json["warnings"] == [
        "DIVERGENCES.md: D1 has never been checked; run `knork divergences check --id D1`"
    ]
    # a retired entry is not asked for a check
    edit(project, "- Stance: keep\n", "- Stance: retired\n")
    edit(project, "- Checked: none\n", "- Checked: none\n- Retired: 2026-12-02 the upstream took the fix\n")
    res = knork("validate")
    assert res.code == 0 and res.json["warnings"] == []


def test_divergences_list_joins_the_ledger(project, knork):
    line = project.ledger_line(verdict="diverged", divergence="D1", local_commit=None)
    assert knork("ledger", "add", "--json", line).code == 0
    res = knork("divergences", "list")
    assert res.code == 0, res
    d1, d2 = res.json["entries"]
    assert d1["id"] == "D1" and d1["kind"] == "fix" and d1["stance"] == "keep"
    assert d1["decided"] == "2026-12-01 @someone" and d1["checked"] == "0000000"
    assert d1["test"] == "src/slim/test_core.py::test_empty" and d2["test"] == ""
    assert d1["upstream"] == [{"id": "up#11", "verdict": "diverged", "sha": None}]
    assert d2["upstream"] == [] and d1["stale"] is None
    assert "fields" not in d1 and "extra" not in d1
    assert res.json["counts"] == {"undecided": 0, "keep": 2, "take": 0, "retired": 0}


def test_check_writes_head_and_nothing_else(app, knork):
    edit(app, D1_CHECKED, D1_CHECKED.replace("0000000", "none") + "- Paths: src/app/**\n")
    before = (app.dir / "DIVERGENCES.md").read_text()
    res = knork("divergences", "check", "--id", "D1")
    assert res.code == 0, res
    assert res.json == {"checked": app.head[:12], "ids": ["D1"]}
    after = (app.dir / "DIVERGENCES.md").read_text()
    assert after == before.replace("- Checked: none", f"- Checked: {app.head[:12]}", 1)
    assert "- Checked: 0000000" in after  # D2 was not named


def test_check_stale_stamps_only_the_entries_that_need_it(app, knork):
    edit(app, D1_CHECKED, D1_CHECKED.replace("0000000", "none") + "- Paths: src/app/**\n")
    text = (app.dir / "DIVERGENCES.md").read_text()
    (app.dir / "DIVERGENCES.md").write_text(text.replace("- Checked: 0000000", f"- Checked: {app.head[:12]}"))
    res = knork("divergences", "check", "--stale")
    assert res.code == 0, res
    assert res.json == {"checked": app.head[:12], "ids": ["D1"]}
    assert knork("divergences", "check", "--stale").json == {"checked": app.head[:12], "ids": []}
    res = knork("divergences", "check", "--id", "D1", "--stale")
    assert res.code != 0 and "pass --id or --stale, not both" in res.err


def test_check_is_refused_when_there_is_nothing_to_check_against(project, app, knork):
    assert knork("divergences", "check").code != 0
    res = knork("divergences", "check", "--id", "D9")
    assert res.code == 1 and "D9: no such entry in DIVERGENCES.md" in res.err

    edit(app, "## D2 (omit): no proxy\n- Stance: keep\n", "## D2 (omit): no proxy\n- Stance: retired\n- Retired: 2026-12-02 we run one now\n")
    res = knork("divergences", "check", "--id", "D2")
    assert res.code == 1 and "D2 is retired" in res.err

    edit(app, D1_CHECKED, D1_CHECKED + "- Paths: src/app/**\n")
    app.client.write_text(CLIENT + "\n# edited\n")
    res = knork("divergences", "check", "--id", "D1")
    assert res.code == 1
    assert "D1: src/app/client.py has uncommitted changes; commit first (an entry is checked against a commit)" in res.err
    assert "- Checked: 0000000" in (app.dir / "DIVERGENCES.md").read_text()


def test_check_needs_a_git_repository(project, knork):
    res = knork("divergences", "check", "--id", "D1")
    assert res.code == 1
    assert "divergences check needs a git repository with a commit at the current directory" in res.err


def test_an_entry_goes_stale_when_its_paths_change(app, knork):
    edit(app, D1_CHECKED, D1_CHECKED + "- Paths: src/app/**\n")
    assert knork("divergences", "check", "--id", "D1").code == 0
    res = knork("validate")
    assert res.code == 0 and res.json["warnings"] == [], res
    assert knork("status").json["divergences"]["stale"] == []

    app.client.write_text(CLIENT + "\n\ndef load(text):\n    return fatlib.loads(text)\n")
    commit(app.root, "a second call")
    res = knork("validate")
    assert res.code == 0, res
    assert res.err.startswith(
        "warning: DIVERGENCES.md: D1 (empty input returns None): 1 file(s) under its Paths "
        f"changed since it was checked at {app.head[:12]}; re-read it, then run `knork divergences check --id D1`"
    )
    assert knork("status").json["divergences"]["stale"] == ["D1"]
    assert knork("divergences", "list").json["entries"][0]["stale"] is True

    assert knork("divergences", "check", "--id", "D1").code == 0
    res = knork("validate")
    assert res.code == 0 and res.json["warnings"] == []
    assert knork("divergences", "list").json["entries"][0]["stale"] is False


def test_a_checked_commit_that_is_not_in_the_repository_is_stale(app, knork):
    edit(app, D1_CHECKED, D1_CHECKED + "- Paths: src/app/**\n")
    res = knork("validate")
    assert res.code == 0
    assert res.json["warnings"] == ["DIVERGENCES.md: D1: Checked commit 0000000 is not in this repository"]


def test_a_diverged_line_needs_a_kept_divergence(project, knork):
    edit(project, "- Stance: keep\n- Decided: 2026-12-01 @someone\n", "- Stance: undecided\n- Proposed: keep (the spec agrees)\n")
    assert knork("validate").code == 0
    line = project.ledger_line(verdict="diverged", divergence="D1", local_commit=None)
    res = knork("ledger", "add", "--json", line)
    assert res.code == 1
    assert (
        "a diverged line needs a divergence whose stance is keep; D1 is undecided: "
        "use verdict held until it is decided"
    ) in res.err
    # until the owner decides, the change waits under the same entry
    held = project.ledger_line(verdict="held", divergence="D1", local_commit=None, recheck_after="2027-01-17")
    assert knork("ledger", "add", "--json", held).code == 0

    edit(project, "- Stance: undecided\n", "- Stance: keep\n- Decided: 2026-12-18 @someone\n")
    assert knork("ledger", "add", "--json", line).code == 0
    assert knork("validate").code == 0


def test_a_ledger_line_cannot_name_a_retired_divergence(project, knork):
    edit(project, "## D2 (omit): no proxy\n- Stance: keep\n", "## D2 (omit): no proxy\n- Stance: retired\n- Retired: 2026-12-02 we run one now\n")
    line = project.ledger_line(verdict="held", divergence="D2", local_commit=None, recheck_after="2027-01-17")
    res = knork("ledger", "add", "--json", line)
    assert res.code == 1 and 'divergence "D2" is retired' in res.err


def test_a_retired_fix_is_not_counted_as_better(project, knork):
    assert knork("tests", "add", "--json", project.test_line()).code == 0
    ported = project.test_line(test="tests/core/test_a.py", status="ported", local="src/slim/test_core.py", reason="")
    assert knork("tests", "add", "--json", ported).code == 0
    assert knork("verify").json["better"][0] == "D1: empty input returns None"

    edit(project, "- Stance: keep\n", "- Stance: retired\n- Retired: 2026-12-02 the upstream took the fix\n")
    res = knork("verify")
    assert res.code == 0, res
    assert not any(b.startswith("D1") for b in res.json["better"])


def test_status_lists_the_entries_that_need_a_person(project, knork):
    assert knork("status").json["divergences"] == {"undecided": [], "take": [], "stale": []}
    (project.dir / "DIVERGENCES.md").write_text(
        DIVERGENCES
        + "\n## D3 (omit): streaming\n- Stance: undecided\n- Proposed: take (two callers want it)\n"
        "- Why: not built yet.\n- Test: none\n- Checked: 0000000\n"
        "\n## D4 (omit): retries\n- Stance: take\n- Decided: 2026-12-10 @someone\n"
        "- Why: wanted.\n- Test: none\n- Checked: 0000000\n"
    )
    assert knork("validate").code == 0
    assert knork("status").json["divergences"] == {"undecided": ["D3"], "take": ["D4"], "stale": []}
    assert json.loads(knork("divergences", "list").out)["counts"] == {"undecided": 1, "keep": 2, "take": 1, "retired": 0}

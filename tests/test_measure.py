"""Measures: commands the Contract declares, whose last stdout line is a
number. The fixture's one measure runs the Python recipe on a heavy and a
light package."""

import json

from conftest import MEASURE


def scope_edit(project, old: str, new: str):
    scope = project.dir / "SCOPE.md"
    text = scope.read_text()
    assert old in text
    scope.write_text(text.replace(old, new, 1))


def test_measure_dir_records_ratios_against_the_upstream(project, knork):
    res = knork("measure", "--check")
    assert res.code == 0, res
    run = res.json
    assert list(run) == ["date", "commit", "upstream", "derived", "errors", "ratios", "targets"]
    assert run["commit"] is None  # the project is not a git repository
    assert run["errors"] == {}
    assert run["derived"]["modules_loaded"] < run["upstream"]["modules_loaded"]
    assert run["ratios"]["modules_loaded"] < 1
    assert run["targets"] == [
        {"metric": "modules_loaded", "max_ratio": 0.9, "ratio": run["ratios"]["modules_loaded"], "ok": True},
    ]
    card = json.loads((project.dir / "scorecard.json").read_text())
    assert card["runs"] == [run]


def test_measure_check_fails_a_missed_target(project, knork):
    project.write_scope(max_ratio=0.0001)
    res = knork("measure", "--check")
    assert res.code == 1, res
    assert res.json["targets"][0]["ok"] is False
    # without --check the same run only reports
    assert knork("measure").code == 0


def test_ratios_stay_against_the_first_upstream_measurement(project, knork):
    first = knork("measure").json
    card = json.loads((project.dir / "scorecard.json").read_text())
    card["runs"][0]["upstream"]["modules_loaded"] = first["upstream"]["modules_loaded"] * 100
    (project.dir / "scorecard.json").write_text(json.dumps(card))
    second = knork("measure").json
    assert second["ratios"]["modules_loaded"] < first["ratios"]["modules_loaded"] / 50


def test_a_measure_whose_command_fails_is_null_with_its_error(project, knork):
    project.write_scope(measure="false")
    res = knork("measure", "--check")
    assert res.code == 0, res  # nothing was measured, so no target was missed
    run = res.json
    assert run["upstream"]["modules_loaded"] > 1 and run["derived"] == {"modules_loaded": None}
    assert run["errors"] == {
        "derived.modules_loaded": "[[measure]] modules_loaded: derived failed (exit 1): `false modules_loaded slimlib`",
    }
    assert run["ratios"] == {"modules_loaded": None} and run["targets"][0]["ok"] is None

    project.write_scope(measure="echo")
    run = knork("measure").json
    assert run["errors"]["derived.modules_loaded"] == (
        "[[measure]] modules_loaded: derived: the last line `echo modules_loaded slimlib` printed is not a number"
    )


def test_a_measures_file_prints_a_run_and_writes_nothing(project, knork, tmp_path):
    measures = tmp_path / "measures.toml"
    measures.write_text(
        f'[[measure]]\nname = "modules_loaded"\nunit = "modules loaded on import"\n'
        f'upstream = "{MEASURE} modules_loaded fatlib"\n\n'
        '[[measure]]\nname = "bundle_kb"\nupstream = "echo building; echo 41.5"\n'
    )
    res = knork("measure", "--measures", measures)
    assert res.code == 0, res
    run = res.json
    assert run["upstream"]["modules_loaded"] > 1 and run["upstream"]["bundle_kb"] == 41.5
    assert run["derived"] is None and run["ratios"] is None and run["targets"] == [] and run["errors"] == {}
    assert not (project.dir / "scorecard.json").exists()

    measures.write_text('[[measure]]\nname = "a"\nupstream = "true"\n\n[[measure]]\nname = "a"\n\n[[other]]\n')
    res = knork("measure", "--measures", measures)
    assert res.code != 0 and res.out == ""
    for problem in ("[[measure]] a: declared twice", "[[measure]] a: needs 'upstream' or 'derived'", "unknown key 'other'"):
        assert f"{measures}: " in res.err and problem in res.err


def test_measures_and_targets_are_checked_by_validate(project, knork):
    scope_edit(project, 'metric = "modules_loaded"', 'metric = "import_ms"')
    res = knork("validate")
    assert res.code == 1
    assert res.err.strip() == 'Contract: [[target]] #1: metric "import_ms" is not a declared [[measure]]'

    project.write_scope(measure_upstream="")
    scope_edit(project, f'derived = "{MEASURE} modules_loaded slimlib"\n', "")
    res = knork("validate")
    assert res.code == 1
    assert res.err.strip() == "Contract: [[measure]] modules_loaded: needs 'upstream' or 'derived'"

    project.write_scope()
    scope_edit(project, "[[target]]", '[[measure]]\nname = "modules_loaded"\nderived = "true"\n\n[[target]]')
    res = knork("validate")
    assert res.code == 1 and res.err.strip() == "Contract: [[measure]] modules_loaded: declared twice"


def test_the_python_only_keys_are_gone(project, knork):
    scope_edit(project, "[motive]", '[env]\npython = "python3"\n\n[motive]')
    scope_edit(project, 'schema = 1\n', 'schema = 1\nmodule = "slimlib"\n')
    res = knork("validate")
    assert res.code == 1
    assert res.err.splitlines() == ["Contract: top level: unknown key 'module'", "Contract: top level: unknown key 'env'"]

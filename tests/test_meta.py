"""`meta`: the one place for keys knork does not define. It is carried and
never read; everything else unknown is still refused."""

import json

from knork import contract


def test_meta_round_trips_on_a_ledger_line(project, knork):
    meta = {"model": "some-model-1", "run": {"url": "https://ci.example/runs/7"}}
    res = knork("ledger", "add", "--json", project.ledger_line(meta=meta))
    assert res.code == 0, res
    assert res.json["meta"] == meta
    assert json.loads((project.dir / "ledger.jsonl").read_text())["meta"] == meta
    assert knork("validate").code == 0


def test_meta_round_trips_on_a_tests_line(project, knork):
    meta = {"ported_by": "some-model-1"}
    res = knork("tests", "add", "--json", project.test_line(meta=meta))
    assert res.code == 0, res
    assert json.loads((project.dir / "tests.jsonl").read_text())["meta"] == meta
    assert knork("validate").code == 0
    # the line still counts
    assert knork("tests", "status").json["capabilities"][0]["not_applicable"] == 1


def test_meta_round_trips_in_the_contract(project, knork):
    scope = project.dir / "SCOPE.md"
    table = '\n[meta]\nmodel = "some-model-1"\nreviewer = "@someone"\ninterview = { rounds = 5 }\n```\n'
    text = scope.read_text()
    assert text.endswith("```\n")
    scope.write_text(text[: -len("```\n")] + table)
    assert knork("validate").code == 0
    # the one command that rewrites SCOPE.md leaves the table as it was
    assert knork("tradeoff", "--write").code == 0
    loaded, problems = contract.load(scope.read_text())
    assert problems == []
    assert loaded["meta"] == {"model": "some-model-1", "reviewer": "@someone", "interview": {"rounds": 5}}
    assert knork("status").code == 0


def test_a_meta_that_is_not_an_object_fails(project, knork):
    res = knork("ledger", "add", "--json", project.ledger_line(meta="some-model-1"))
    assert res.code == 1 and "'meta' must be an object" in res.err
    res = knork("tests", "add", "--json", project.test_line(meta=["a"]))
    assert res.code == 1 and "'meta' must be an object" in res.err
    assert not (project.dir / "ledger.jsonl").exists() and not (project.dir / "tests.jsonl").exists()

    scope = project.dir / "SCOPE.md"
    scope.write_text(scope.read_text().replace('schema = 1\n', 'schema = 1\nmeta = "some-model-1"\n'))
    res = knork("validate")
    assert res.code == 1 and "'meta' must be a table" in res.err


def test_meta_in_a_log_file_is_checked_by_validate(project, knork):
    (project.dir / "ledger.jsonl").write_text(project.ledger_line(meta=3) + "\n")
    res = knork("validate")
    assert res.code == 1 and "ledger.jsonl: line 1: 'meta' must be an object" in res.err


def test_other_unknown_keys_are_still_refused(project, knork):
    res = knork("ledger", "add", "--json", project.ledger_line(model="some-model-1"))
    assert res.code == 1 and "unknown keys: model" in res.err
    res = knork("tests", "add", "--json", project.test_line(model="some-model-1"))
    assert res.code == 1 and "unknown keys: model" in res.err
    scope = project.dir / "SCOPE.md"
    scope.write_text(scope.read_text().replace('schema = 1\n', 'schema = 1\nmodel = "some-model-1"\n'))
    res = knork("validate")
    assert res.code == 1 and "unknown key 'model'" in res.err
    # and so is a thirteenth heading
    scope.write_text(scope.read_text().replace('model = "some-model-1"\n', "").replace("## Contract", "## Notes\n\n## Contract"))
    res = knork("validate")
    assert res.code == 1 and "unexpected heading '## Notes'" in res.err

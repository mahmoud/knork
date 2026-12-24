"""`knork answers`: the check of a canned-answers file, the answers a run
without questions takes."""

import pytest

SAMPLE = """who = "@mahmoud"
unanswered = "propose"

[interview]
go = true
override_stop = ""
confirm_divergences = true
scratch = "/abs/dir"

[interview.ways_out]
dspy = "accept"

[contract]
kind = "synthetic"
name = "knork-index"

[contract.motive]
reasons = ["language"]

[[contract.exit]]
kind = "rejoin"
when = "the upstream ships one"

[contract.tools]
tests = "bun run tools/tests.ts"

[[contract.measure]]
name = "bundle_kb"

[stance]
D9 = "take"
D10 = "keep"
D11 = "later"
"""


@pytest.fixture
def check(tmp_path, knork):
    def run(text: str):
        path = tmp_path / "answers.toml"
        path.write_text(text)
        return knork("answers", "--file", path)

    return run


def test_the_sample_is_ok(check):
    res = check(SAMPLE)
    assert res.code == 0, res
    assert res.json == {"ok": True, "problems": []} and res.err == ""
    # everything but `who` is optional
    assert check('who = "@mahmoud"\n').code == 0


@pytest.mark.parametrize("old, new, problem", [
    ('who = "@mahmoud"\n', "", "answers: 'who' is required: the person these answers are from"),
    ('who = "@mahmoud"\n', 'who = ""\n', "answers: 'who' is required: the person these answers are from"),
    ('who = "@mahmoud"\n', 'who = "@mahmoud"\nmodel = "x"\n', "answers: unknown key 'model'"),
    ('unanswered = "propose"', 'unanswered = "guess"', "answers: 'unanswered' is \"guess\"; allowed: propose, stop"),
    ("go = true", "go = true\nfast = true", "answers: [interview]: unknown key 'fast'"),
    ("go = true", 'go = "yes"', "answers: [interview]: 'go' must be true or false"),
    ("confirm_divergences = true", "confirm_divergences = 1", "answers: [interview]: 'confirm_divergences' must be true or false"),
    ('override_stop = ""', "override_stop = true", "answers: [interview]: 'override_stop' must be a string"),
    ('scratch = "/abs/dir"', "scratch = 3", "answers: [interview]: 'scratch' must be a string"),
    ('dspy = "accept"', 'dspy = "ignore"',
     'answers: [interview.ways_out]: dspy is "ignore"; allowed: upgrade, knork, drop, accept'),
    ('[interview.ways_out]\ndspy = "accept"', 'ways_out = "accept"',
     "answers: [interview]: 'ways_out' must be a table ([interview.ways_out])"),
    ('kind = "synthetic"', 'kind = "synthetic"\nmodule = "x"', "answers: [contract]: unknown key 'module'"),
    ('D9 = "take"', 'nine = "take"', "answers: [stance]: 'nine' is not an entry id (D<n>)"),
    ('D9 = "take"', 'D9 = "maybe"', 'answers: [stance]: D9 is "maybe"; allowed: keep, take, later'),
])
def test_each_problem_is_named(check, old, new, problem):
    assert old in SAMPLE
    res = check(SAMPLE.replace(old, new, 1))
    assert res.code == 1, res
    assert res.err.strip() == problem
    assert res.json == {"ok": False, "problems": [problem]}


def test_values_inside_contract_are_left_to_validate(check):
    assert check(SAMPLE.replace('kind = "synthetic"', 'kind = "brand-new"')).code == 0


def test_a_file_that_is_missing_or_not_toml(check, tmp_path, knork):
    res = knork("answers", "--file", tmp_path / "nope.toml")
    assert res.code == 1 and res.err.strip() == f"answers: {tmp_path / 'nope.toml'}: no such file"
    res = check("who = \n")
    assert res.code == 1 and res.err.startswith("answers: not valid TOML: ")
    res = check('who = "@m"\ninterview = "yes"\n')
    assert res.code == 1 and res.err.strip() == "answers: 'interview' must be a table ([interview])"


def test_the_file_defaults_to_the_environment_variable(tmp_path, knork, monkeypatch):
    monkeypatch.delenv("KNORK_ANSWERS", raising=False)
    res = knork("answers")
    assert res.code != 0 and "--file is required (or set KNORK_ANSWERS)" in res.err
    path = tmp_path / "answers.toml"
    path.write_text(SAMPLE.replace('D9 = "take"', 'D9 = "maybe"'))
    monkeypatch.setenv("KNORK_ANSWERS", str(path))
    res = knork("answers")
    assert res.code == 1 and "D9 is \"maybe\"" in res.err
    path.write_text(SAMPLE)
    assert knork("answers").code == 0

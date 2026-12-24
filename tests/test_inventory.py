"""`knork inventory`: the facts come from the command the Contract records.
knork checks what the command prints against the files here, stamps it and
stores it; it never reads the tool."""

import json
import os

import pytest

from conftest import CLIENT, INVENTORY, INVENTORY_TOOL

SITE = {"path": "src/app/client.py", "line": 5}


def write_client(project):
    client = project.root / "src" / "app" / "client.py"
    client.parent.mkdir(parents=True)
    client.write_text(CLIENT)
    return client


def stored(project) -> dict:
    return json.loads((project.dir / "inventory.json").read_text())


def test_inventory_runs_the_recorded_command_and_writes_the_file(project, knork):
    write_client(project)
    res = knork("inventory")
    assert res.code == 0, res
    doc = res.json
    assert doc == stored(project)
    assert list(doc) == ["schema", "commit", "dirty", "cmd", "upstreams"]
    assert doc["cmd"] == INVENTORY_TOOL
    # outside a git repository there is no commit to record
    assert doc["commit"] is None and doc["dirty"] is None
    # defaults are filled in: the tool printed a call with a path and a line, and no refs
    assert doc["upstreams"] == {"up": {
        "files": ["src/app/client.py"], "test_files": [],
        "symbols": {"dumps": {"calls": [{**SITE, "args": [], "spread": False}], "refs": []}},
        "executed": None,
    }}
    # the command ran with its scratch directory, which exists
    assert (project.dir / ".cache" / "ran").exists()


def test_an_application_that_does_not_use_the_upstream_has_an_empty_inventory(project, knork):
    res = knork("inventory")
    assert res.code == 0, res
    assert res.json["upstreams"] == {"up": {"files": [], "test_files": [], "symbols": {}, "executed": None}}


@pytest.mark.parametrize("output, message", [
    (
        {"upstreams": {"up": {"files": ["src/app/nope.py"], "symbols": {}}}},
        "inventory: upstreams.up.files: src/app/nope.py is not a file here",
    ),
    (
        {"upstreams": {"up": {"files": ["src/app/client.py"], "symbols": {"dumps": {"calls": [{**SITE, "line": 6}]}}}}},
        "inventory: upstreams.up.symbols.dumps.calls[0]: line 6 is past the end of src/app/client.py (5 lines)",
    ),
    (
        {"upstreams": {"up": {"files": ["src/app/client.py"], "symbols": {"dumps": {"refs": [{**SITE, "line": 0}]}}}}},
        "inventory: upstreams.up.symbols.dumps.refs[0]: 'line' must be an integer of 1 or more",
    ),
    (
        {"upstreams": {"up": {"files": ["src/app/client.py"], "symbols": {"dumps": {"calls": [{**SITE, "kwargs": []}]}}}}},
        "inventory: upstreams.up.symbols.dumps.calls[0]: unknown key 'kwargs'",
    ),
    (
        {"upstreams": {"up": {"files": [], "symbols": {"dumps": {"calls": [SITE]}}}}},
        "inventory: upstreams.up.symbols.dumps.calls[0]: path src/app/client.py is not in 'files'",
    ),
    (
        {"upstreams": {"up": {"files": [], "test_files": ["src/app/test_client.py"], "symbols": {}}}},
        "inventory: upstreams.up.test_files: path src/app/test_client.py is not in 'files'",
    ),
    (
        {"upstreams": {"up": {"files": [], "symbols": {}, "executed": {"files": {"fatlib/__init__.py": 0}}}}},
        "inventory: upstreams.up.executed.files: fatlib/__init__.py: must be a positive integer",
    ),
    (
        {"upstreams": {"up": {"files": [], "symbols": {}}, "fatlib": {"files": [], "symbols": {}}}},
        'inventory: upstream "fatlib" is not in the Contract',
    ),
    (
        {"upstreams": {"up": {"files": "src/app/client.py"}}},
        "inventory: upstreams.up: 'files' must be a list of strings\ninventory: upstreams.up: 'symbols' must be an object",
    ),
    ({"modules": {}}, "inventory: 'upstreams' must be an object"),
])
def test_what_a_tool_prints_is_checked_against_the_files_here(project, knork, tmp_path, output, message):
    write_client(project)
    printed = tmp_path / "printed.json"
    printed.write_text(json.dumps(output))
    project.write_scope(inventory=f"cat {printed}")
    res = knork("inventory")
    assert res.code == 1, res
    assert res.err.strip() == message and res.out == ""
    assert stored(project) == INVENTORY  # the file is as it was


def test_a_tool_that_fails_or_prints_something_else_is_an_error(project, knork):
    project.write_scope(inventory="sh -c 'echo no parser for this >&2; exit 2'")
    res = knork("inventory")
    assert res.code == 1
    assert "knork: [tools].inventory failed (exit 2): `sh -c 'echo no parser for this >&2; exit 2'`\nno parser for this" in res.err
    project.write_scope(inventory="echo three files")
    res = knork("inventory")
    assert res.code == 1 and "[tools].inventory: `echo three files` did not print one JSON object" in res.err
    assert stored(project) == INVENTORY


def test_a_rerun_keeps_the_last_runtime_pass(project, knork, monkeypatch):
    write_client(project)
    monkeypatch.setenv("KNORK_TEST_EXECUTED", "1")
    first = knork("inventory").json["upstreams"]["up"]["executed"]
    assert first == {"files": {"fatlib/__init__.py": 3}, "file_count": 1, "line_count": 3}
    monkeypatch.delenv("KNORK_TEST_EXECUTED")
    assert knork("inventory").json["upstreams"]["up"]["executed"] == first


def test_cmd_without_dir_prints_and_writes_nothing(project, knork):
    write_client(project)
    res = knork("inventory", "--cmd", INVENTORY_TOOL)
    assert res.code == 0, res
    assert res.json["cmd"] == INVENTORY_TOOL
    assert res.json["upstreams"]["up"]["symbols"]["dumps"]["calls"][0]["line"] == 5
    assert stored(project) == INVENTORY
    assert not (project.dir / ".cache").exists()  # its scratch space is in the temp directory

    # with no Contract to name the upstreams, any id is taken
    other = knork("inventory", "--cmd", """echo '{"upstreams": {"anything": {"files": [], "symbols": {}}}}'""")
    assert other.code == 0 and list(other.json["upstreams"]) == ["anything"]

    # with --dir the same command is run for that library and recorded
    slim = os.path.join(".knork", "slim")
    res = knork("inventory", "--dir", slim, "--cmd", f"env X=1 {INVENTORY_TOOL}")
    assert res.code == 0, res
    assert stored(project)["cmd"] == f"env X=1 {INVENTORY_TOOL}"


def test_a_replace_contract_needs_its_inventory_command(project, knork):
    scope = project.dir / "SCOPE.md"
    text = scope.read_text()
    scope.write_text(text.replace(f'inventory = "{INVENTORY_TOOL}"\n', ""))
    res = knork("validate")
    assert res.code == 1
    assert res.err.strip() == (
        "Contract: [tools]: kind = \"replace\" needs 'inventory': "
        "the command that prints what the application uses of the upstream"
    )
    # and only a replace has one
    scope.write_text(text.replace('kind = "replace"', 'kind = "synthetic"'))
    res = knork("validate")
    assert res.code == 1 and res.err.strip() == "Contract: [tools]: 'inventory' is for kind = \"replace\""
    scope.write_text(text.replace("[tools]\n", '[tools]\nlinter = "ruff"\n'))
    res = knork("validate")
    assert res.code == 1 and res.err.strip() == "Contract: [tools]: unknown key 'linter'"


def test_a_fork_has_no_inventory_command(fork, knork):
    res = knork("inventory", cwd=fork.root)
    assert res.code == 1
    assert 'knork: the Contract has no [tools].inventory (it is for kind = "replace"); pass --cmd' in res.err
    assert not (fork.dir / "inventory.json").exists()


def test_cites_are_refused_while_there_is_no_inventory(project, knork):
    (project.dir / "inventory.json").unlink()
    res = knork("ledger", "add", "--json", project.ledger_line())
    assert res.code == 1
    assert f"no inventory.json; run `knork inventory --dir {os.path.join('.knork', 'slim')}`" in res.err
    assert not (project.dir / "ledger.jsonl").exists()
    # a line that cites nothing does not need one
    line = project.ledger_line(verdict="out_of_scope", capability=None, cites=[], action=None, local_commit=None)
    assert knork("ledger", "add", "--json", line).code == 0

"""Cites against an application that lives in git: they name a symbol so
they survive edits, and they are only judged against an inventory of the
application's HEAD."""

import json
import os

from conftest import CLIENT, commit, git


def ledger(project) -> list[dict]:
    return [json.loads(raw) for raw in (project.dir / "ledger.jsonl").read_text().splitlines()]


def test_inventory_outside_a_git_repo_records_no_commit(project, knork):
    (project.root / "src").mkdir()
    res = knork("inventory")
    assert res.code == 0, res
    assert res.json["commit"] is None and res.json["dirty"] is None


def test_inventory_says_when_a_listed_file_is_uncommitted(app, knork):
    app.client.write_text(CLIENT + "\n# edited\n")
    res = knork("inventory")
    assert res.json["commit"] == app.head and res.json["dirty"] is True
    # a change outside the files it lists does not count
    git(app.root, "checkout", "--", "src")
    (app.root / "src" / "app" / "other.py").write_text("X = 1\n")
    assert knork("inventory").json["dirty"] is False


def test_cited_at_is_the_app_repos_head(app, knork):
    res = knork("ledger", "add", "--json", app.ledger_line(cites=["src/app/client.py#dumps"]))
    assert res.code == 0, res
    assert res.json["cited_at"] == app.head
    assert ledger(app)[0]["cited_at"] == app.head
    assert knork("validate").code == 0


def test_the_caller_never_supplies_cited_at(app, knork):
    res = knork("ledger", "add", "--json", app.ledger_line(cites=["src/app/client.py#dumps"], cited_at=app.head))
    assert res.code == 1 and "'cited_at' is filled by knork" in res.err


def test_a_line_without_cites_gets_no_cited_at(app, knork):
    line = app.ledger_line(verdict="out_of_scope", capability=None, cites=[], action=None, local_commit=None)
    res = knork("ledger", "add", "--json", line)
    assert res.code == 0, res
    assert "cited_at" not in ledger(app)[0]


def test_a_symbol_cite_must_be_a_symbol_the_file_uses(app, knork):
    for cite in ("src/app/client.py#loads", "src/app/elsewhere.py#dumps", "src/app/client.py"):
        res = knork("ledger", "add", "--json", app.ledger_line(cites=[cite]))
        assert res.code == 1, cite
    assert not (app.dir / "ledger.jsonl").exists()


def test_a_symbol_cite_is_accepted_after_the_cited_line_moves(app, knork):
    assert knork("ledger", "add", "--json", app.ledger_line(cites=["src/app/client.py#dumps", "src/app/client.py:5"])).code == 0

    app.client.write_text("import fatlib\n\nLIMIT = 10\nRETRIES = 2\n\n\ndef save(value):\n    return fatlib.dumps(value)\n")
    moved = commit(app.root, "the call moves from line 5 to line 8")
    assert knork("inventory").code == 0

    by_line = app.ledger_line(id="up#14", cites=["src/app/client.py:5"])
    res = knork("ledger", "add", "--json", by_line)
    assert res.code == 1 and 'cite "src/app/client.py:5" is not a call or reference site' in res.err

    by_symbol = app.ledger_line(id="up#14", cites=["src/app/client.py#dumps"])
    res = knork("ledger", "add", "--json", by_symbol)
    assert res.code == 0, res
    assert res.json["cited_at"] == moved
    # the earlier line is not rewritten, and validate does not recheck its cites
    first, second = ledger(app)
    assert first["cites"] == ["src/app/client.py#dumps", "src/app/client.py:5"] and first["cited_at"] == app.head
    assert second["cited_at"] == moved
    assert knork("validate").code == 0


def test_a_stale_inventory_is_refused_until_inventory_is_rerun(app, knork):
    app.client.write_text(CLIENT + "\n\ndef load(text):\n    return fatlib.loads(text)\n")
    head = commit(app.root, "a second call")
    line = app.ledger_line(cites=["src/app/client.py#dumps"])

    res = knork("ledger", "add", "--json", line)
    assert res.code == 1
    assert f"inventory is stale; run `knork inventory --dir {os.path.join('.knork', 'slim')}`" in res.err
    assert app.head[:12] in res.err and head[:12] in res.err
    assert not (app.dir / "ledger.jsonl").exists()

    assert knork("inventory", "--dir", os.path.join(".knork", "slim")).code == 0
    res = knork("ledger", "add", "--json", line)
    assert res.code == 0, res
    assert res.json["cited_at"] == head


def test_uncommitted_changes_in_a_listed_file_make_the_inventory_stale(app, knork):
    app.client.write_text("# a comment pushes the call down\n" + CLIENT)
    line = app.ledger_line(cites=["src/app/client.py#dumps"])
    res = knork("ledger", "add", "--json", line)
    assert res.code == 1 and "inventory is stale; run `knork inventory --dir" in res.err
    assert "uncommitted changes" in res.err

    # an inventory of a dirty file describes no commit: it stays stale until the edit is committed
    assert knork("inventory").json["dirty"] is True
    assert knork("ledger", "add", "--json", line).code == 1
    head = commit(app.root, "the comment")
    assert knork("inventory").json["dirty"] is False
    res = knork("ledger", "add", "--json", line)
    assert res.code == 0 and res.json["cited_at"] == head


def test_a_line_without_cites_does_not_need_a_fresh_inventory(app, knork):
    app.client.write_text(CLIENT + "\n# edited\n")
    commit(app.root, "an edit")
    line = app.ledger_line(verdict="out_of_scope", capability=None, cites=[], action=None, local_commit=None)
    assert knork("ledger", "add", "--json", line).code == 0

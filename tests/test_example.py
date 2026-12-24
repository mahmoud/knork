"""validate, tradeoff and status against the worked example and against
broken copies of it."""

import json
import sys

from knork.gitcache import matcher

from conftest import BQ, EXAMPLE, FIXTURES, RECIPES

CHURN = FIXTURES / "churn_litellm.json"


def edit(example, old: str, new: str):
    scope = example / "SCOPE.md"
    text = scope.read_text()
    assert old in text
    scope.write_text(text.replace(old, new, 1))


def test_the_example_is_valid(knork):
    res = knork("validate", "--dir", EXAMPLE)
    assert res.code == 0, res
    assert res.json == {"ok": True, "problems": [], "warnings": []}


def test_a_missing_heading_fails(example, knork):
    edit(example, "## Risk record\n", "")
    res = knork("validate", "--dir", example)
    assert res.code == 1
    assert res.err.strip() == "SCOPE.md: missing heading '## Risk record'"


def test_headings_out_of_order_fail(example, knork):
    edit(example, "## Publication\n", "## Amendments\n")
    edit(example, "\n## Amendments\n\n- 2026", "\n## Publication\n\n- 2026")
    res = knork("validate", "--dir", example)
    assert res.code == 1 and "out of order" in res.err


def test_a_comment_in_the_contract_is_not_a_heading(example, knork):
    edit(example, 'schema = 1\n', '# the contract\n## really\nschema = 1\n')
    assert knork("validate", "--dir", example).code == 0


def test_an_unknown_enum_value_fails(example, knork):
    edit(example, 'stage = "baseline"', 'stage = "production"')
    res = knork("validate", "--dir", example)
    assert res.code == 1
    assert "'stage' is \"production\"; allowed: baseline, oracle, shadow, cutover, detached" in res.err


def test_a_duplicate_ledger_id_fails(example, knork):
    line = json.dumps({
        "id": "litellm#55166", "upstream": "litellm", "seen": "2026-12-17", "class": "bugfix",
        "capability": "errors", "cites": ["app/src/app/llm.py:178"],
        "maturity": {"age_days": 9, "releases": 1, "followups": 0, "reverted": False},
        "verdict": "ported", "action": "auto", "local_commit": "abc1234", "divergence": None,
        "brief": None, "vex": None, "recheck_after": None, "note": "",
    })
    (example / "ledger.jsonl").write_text(line + "\n")
    assert knork("validate", "--dir", example).code == 0
    (example / "ledger.jsonl").write_text(line + "\n" + line + "\n")
    res = knork("validate", "--dir", example)
    assert res.code == 1 and 'ledger.jsonl: line 2: duplicate id "litellm#55166"' in res.err


def test_a_map_for_an_undeclared_capability_fails(example, knork):
    edit(example, 'capability = "stt"\ncode', 'capability = "speech"\ncode')
    res = knork("validate", "--dir", example)
    assert res.code == 1 and 'capability "speech" is not declared in [[capability]]' in res.err


def test_a_reserved_capability_needs_its_expected_use(example, knork):
    edit(example, 'why = "provider-side caching is a request parameter we may start sending"\n', "")
    res = knork("validate", "--dir", example)
    assert res.code == 1 and "a reserved capability needs 'why'" in res.err


def test_an_upstream_missing_from_the_lock_fails(example, knork):
    lock = example / "lock.toml"
    lock.write_text(lock.read_text().replace("[upstream.gemini-api]", "[upstream.gemini]"))
    res = knork("validate", "--dir", example)
    assert res.code == 1
    assert "lock.toml: no [upstream.gemini-api] entry" in res.err


def test_a_copyleft_upstream_in_shipped_code_warns_but_passes(example, knork):
    edit(example, 'license = "MIT"', 'license = "GPL-3.0-only"')
    assert knork("validate", "--dir", example).json["warnings"] == []  # internal: the license is only recorded
    edit(example, 'distribution = "internal"', 'distribution = "shipped"')
    res = knork("validate", "--dir", example)
    assert res.code == 0, res
    assert res.err.startswith("warning: upstream litellm is GPL-3.0-only and distribution is \"shipped\"")


def test_a_network_copyleft_upstream_warns_even_when_internal(example, knork):
    edit(example, 'license = "MIT"', 'license = "AGPL-3.0-only"')
    res = knork("validate", "--dir", example)
    assert res.code == 0 and "serving over a network counts as distribution" in res.err


def test_commands_that_act_refuse_a_broken_contract(example, knork):
    edit(example, 'stage = "baseline"', 'stage = "production"')
    res = knork("status", "--dir", example)
    assert res.code == 1 and "run `knork validate`" in res.err


def test_tradeoff_sheet_for_the_example(knork):
    res = knork("tradeoff", "--dir", EXAMPLE, "--churn", CHURN)
    assert res.code == 0, res
    rows = {line.split("|")[1].strip(): [c.strip() for c in line.split("|")[2:-1]] for line in res.out.splitlines() if line.startswith("| `")}
    assert rows["`import_rss_mb` (memory after import, MB)"] == ["245", "target: at most 85.8", "target: at most 0.35"]
    assert rows["`import_ms` (import time, ms)"][:2] == ["1,600", "not built yet"]
    assert "Upstream baseline measured 2026-12-16. litellm 1.113.3 in the application's api container" in res.out
    churn = json.loads(CHURN.read_text())["upstreams"][0]
    per_month = round(churn["totals"]["used"]["commits_12mo"] / 12, 1)
    assert per_month > 0
    assert f"- Upstream commits in scope (litellm): {per_month} a month in the used capabilities" in res.out
    assert "- This is more work than a dependency; you will own every line in scope." in res.out
    assert "| `completion` | 5 | 1 |" in res.out


def test_tradeoff_write_replaces_only_the_generated_blocks(example, knork):
    scope = example / "SCOPE.md"
    stale = scope.read_text().replace("| `import_rss_mb`", "| `stale_row`")
    scope.write_text(stale)
    assert knork("tradeoff", "--write", "--dir", example, "--churn", CHURN).code == 0
    written = scope.read_text()
    assert "stale_row" not in written and "| `import_rss_mb`" in written
    assert written == (EXAMPLE / "SCOPE.md").read_text()  # the committed example is what --write produces
    assert knork("validate", "--dir", example).code == 0


def test_tradeoff_before_a_scope_doc_exists(tmp_path, knork):
    recipe = f"{sys.executable} -B {RECIPES / 'python' / 'inventory.py'} --upstream litellm=litellm --root ."
    inventory = knork("inventory", "--cmd", recipe, cwd=FIXTURES / "thin_client")
    assert inventory.code == 0, inventory
    (tmp_path / "inv.json").write_text(inventory.out)
    # a saved `knork measure --measures` run: no Contract yet, so no units and nothing derived
    (tmp_path / "measure.json").write_text(json.dumps({
        "date": "2026-12-17", "upstream": {"modules_loaded": 2908, "import_ms": 1600.5, "installed_mb": None},
        "derived": None, "errors": {"upstream.installed_mb": "[[measure]] installed_mb: upstream failed (exit 1): `x`"},
        "ratios": None, "targets": [],
    }))
    res = knork("tradeoff", "--inventory", tmp_path / "inv.json", "--scorecard", tmp_path / "measure.json")
    assert res.code == 0, res
    assert "| `import_ms` | 1,600.5 | not built yet |  |\n| `modules_loaded` | 2,908 | not built yet |  |" in res.out
    assert "installed_mb" not in res.out  # nothing was measured for it
    assert "Upstream baseline measured 2026-12-17." in res.out
    assert "2 importing files, 6 symbols, 3 call sites" in res.out
    assert "more work than a dependency" in res.out


def test_status_of_the_example(knork):
    res = knork("status", "--dir", EXAMPLE)
    assert res.code == 0, res
    doc = res.json
    assert doc["name"] == "yllm" and doc["stage"] == "baseline"
    assert doc["upstreams"][0]["pin_tag"] == "v1.113.3"
    assert [e["met"] for e in doc["exits"]] == [None, None]
    assert doc["held"] == [] and doc["briefs_undecided"] == [] and doc["ratios"] is None


# --- the fork example (examples/bq-fork) -------------------------------

def bq_entries(knork) -> list[dict]:
    res = knork("divergences", "list", "--dir", BQ)
    assert res.code == 0, res
    return res.json["entries"]


def test_the_fork_example_is_valid(knork):
    res = knork("validate", "--dir", BQ)
    assert res.code == 0, res
    assert res.json == {"ok": True, "problems": [], "warnings": []}
    assert knork("index", "--dir", BQ).out == (BQ / "README.md").read_text()


def test_the_fork_example_records_the_owners_stances(knork):
    entries = bq_entries(knork)
    declined = [e for e in entries if e["kind"] == "omit" and e["stance"] == "keep"]
    assert len(declined) == 1 and "asyncio" in declined[0]["what"]
    wanted = [e for e in entries if e["stance"] == "take"]
    assert len(wanted) == 1 and "SIGTERM" in wanted[0]["what"]
    undecided = [e for e in entries if e["stance"] == "undecided"]
    assert len(undecided) >= 2 and all(e["proposed"].split()[0] in ("keep", "take") for e in undecided)
    # the commits of each topic are filed under it; a declined topic's are terminal, the rest wait
    assert {u["verdict"] for u in declined[0]["upstream"]} == {"diverged"}
    assert [u["verdict"] for u in wanted[0]["upstream"]] == ["held"]
    assert wanted[0]["upstream"][0]["sha"].startswith("c039e71db0dd")
    # what was offered upstream and then dropped is a tombstone, not a deletion
    (retired,) = [e for e in entries if e["stance"] == "retired"]
    assert retired["offered"] == "https://github.com/LaunchPlatform/bq/pull/8" and retired["retired"].startswith("2026-07-09 ")


def test_the_fork_example_has_a_line_for_every_recorded_change():
    recorded = json.loads((FIXTURES / "changes_bq.json").read_text())["upstreams"][0]
    ledger = [json.loads(raw) for raw in (BQ / "ledger.jsonl").read_text().splitlines()]
    assert recorded["candidates"] and {c["id"] for c in recorded["candidates"]} <= {row["id"] for row in ledger}
    assert all(len(row["sha"]) == 40 for row in ledger)
    by_id = {c["id"]: c for c in recorded["candidates"]}
    assert all(by_id[row["id"]]["sha"] == row["sha"] for row in ledger)

    # recorded with the pin at the base: the SIGTERM commit met a file the fork had changed
    drift = json.loads((FIXTURES / "drift_bq.json").read_text())
    changed = {f["path"] for f in drift["files"] if f["state"] in ("modified", "removed")}
    (sigterm,) = [c for c in recorded["candidates"] if c["sha"].startswith("c039e71db0dd")]
    assert sigterm["applies"] is not None
    assert sigterm["overlaps"] == [f for f in sigterm["files"] if f in changed] == ["bq/app.py"]


def test_the_fork_example_explains_all_of_its_drift(knork):
    drift = json.loads((FIXTURES / "drift_bq.json").read_text())
    assert drift["counts"]["modified"] > 0
    paths = [f["path"] for f in drift["files"]]
    assert any(path.startswith("bq/") for path in paths)
    covers = [matcher(e["paths"]) for e in bq_entries(knork) if e["paths"] and e["stance"] != "retired"]
    # code and tests alike: a changed or dropped file that no entry explains is a gap in the register
    assert [path for path in paths if not any(match(path) for match in covers)] == []


def test_status_of_the_fork_example(knork):
    res = knork("status", "--dir", BQ)
    assert res.code == 0, res
    doc = res.json
    assert doc["name"] == "bq" and doc["stage"] == "detached" and doc["lag"] == {}
    assert doc["upstreams"][0]["pin_tag"] == "2.0.0rc2"
    entries = bq_entries(knork)
    assert doc["divergences"]["undecided"] == [e["id"] for e in entries if e["stance"] == "undecided"]
    assert doc["divergences"]["take"] == [e["id"] for e in entries if e["stance"] == "take"]
    assert len(doc["held"]) == 9 and doc["ratios"] is None


def test_a_library_built_from_references_is_synthetic(example, knork):
    edit(example, 'kind = "replace"', 'kind = "synthetic"')
    # built from references: there is no dependency to take an inventory of
    edit(example, 'inventory = "python3 .knork/yllm/tools/inventory.py --upstream litellm=litellm --root app/src"\n', "")
    assert knork("index", "--write", "--dir", example).code == 0
    assert knork("validate", "--dir", example).code == 0
    assert "Kind `synthetic`, stage `baseline`." in (example / "README.md").read_text()
    # it may still record how to look at the one application it serves
    edit(example, "[tools]\n", '[tools]\ncoupling = "python3 tools/coupling.py --package PyPI:litellm"\n')
    assert knork("validate", "--dir", example).code == 0

    edit(example, 'kind = "synthetic"', 'kind = "new"')
    res = knork("validate", "--dir", example)
    assert res.code == 1
    assert "'kind' is \"new\"; allowed: replace, synthetic, fork" in res.err

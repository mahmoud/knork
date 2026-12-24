"""The ``knork`` command tree. Every command prints one JSON document to
stdout unless its docstring says otherwise; problems go to stderr."""

import json
import os
import shutil
import sys

from face import Command, Flag, UsageError, echo

from knork import advisories as kadv
from knork import answers as kanswers
from knork import changes as kchanges
from knork import churn as kchurn
from knork import contract as kc
from knork import coupling as kcoupling
from knork import divergences as kdiv
from knork import drift as kdrift
from knork import index as kindex
from knork import inventory as kinv
from knork import measure as kmeasure
from knork import tradeoff as ktradeoff
from knork import tools as ktools
from knork import triage, verify as kverify
from knork.gitcache import GitError
from knork.state import Lib, StateError, find_dir, log_summary
from knork.validate import validate as run_validate

DOC = "knork lets you fork, vendor, and agentically maintain a derived dependency."
ERRORS = (
    StateError, GitError, kcoupling.CouplingError,
    kadv.AdvisoryError, kchanges.LockRefused, ktools.ToolError,
)


def _out(doc):
    echo(json.dumps(doc, indent=2, ensure_ascii=False))


def _lib(dir) -> Lib:
    return Lib(find_dir(dir))


def _read_json(path: str):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError) as e:
        raise UsageError(f"{path}: {e}") from None


def _row(json_) -> dict:
    if not json_:
        raise UsageError("--json is required: one line as a JSON object")
    try:
        row = json.loads(json_)
    except ValueError as e:
        raise UsageError(f"--json is not JSON: {e}") from None
    if not isinstance(row, dict):
        raise UsageError("--json must be a JSON object")
    return row


def _fail(problems: list[str]):
    for p in problems:
        echo(p, err=True)
    sys.exit(1)


# --- setup ------------------------------------------------------------

def _skill_source() -> str:
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), "skill")


def _link(source: str, dest: str):
    if os.path.islink(dest):
        current = os.readlink(dest)
        if os.path.realpath(dest) == os.path.realpath(source):
            echo(f"✓ Skill already installed: {dest} → {source}")
            return
        os.unlink(dest)
        echo(f"  Updated symlink (was → {current})")
    elif os.path.exists(dest):
        backup = dest + ".bak"
        if os.path.exists(backup):
            raise UsageError(f"{dest} exists and so does {backup}; move one away")
        os.rename(dest, backup)
        echo(f"  Backed up the existing {dest} to {backup}")
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    os.symlink(source, dest)
    echo(f"✓ Skill installed: {dest} → {source}")


def setup(repo=False):
    """Install the knork skill for your agents (plain text output).

    Symlinks the packaged skill to ~/.omp/agent/skills/knork, and to
    ~/.claude/skills/knork when ~/.claude/skills exists. With --repo, copies
    it to ./.agents/skills/knork instead (CI needs it in the repo).
    """
    source = _skill_source()
    if not os.path.exists(os.path.join(source, "SKILL.md")):
        raise UsageError(f"skill source not found at {source}")
    if repo:
        dest = os.path.join(".agents", "skills", "knork")
        if os.path.lexists(dest):
            shutil.rmtree(dest) if os.path.isdir(dest) and not os.path.islink(dest) else os.unlink(dest)
        shutil.copytree(source, dest, ignore=shutil.ignore_patterns("__pycache__"))
        echo(f"✓ Skill copied to {dest}")
        return
    _link(source, os.path.expanduser("~/.omp/agent/skills/knork"))
    if os.path.isdir(os.path.expanduser("~/.claude/skills")):
        _link(source, os.path.expanduser("~/.claude/skills/knork"))


# --- evidence ---------------------------------------------------------

def coupling(dir, facts, cmd):
    """The coupling guard, judged from facts: a JSON file (--facts), a command that prints them
    (--cmd), or the Contract's [tools].coupling. Exit 0 go, 10 caution, 20 stop. With --facts or
    --cmd, pass --dir to apply the [[co_dependent]] decisions of that directory's Contract."""
    lib = _lib(dir) if dir else None
    if facts:
        doc = _read_json(facts)
    elif cmd:
        doc = ktools.run_json(cmd, "--cmd", lib)
    else:
        if lib is None:
            try:
                lib = _lib(None)
            except StateError:
                pass
        recorded = kc.tool(lib.contract, "coupling") if lib is not None else None
        if not recorded:
            raise UsageError("--facts or --cmd is required: the coupling facts as JSON")
        doc = ktools.run_json(recorded, "[tools].coupling", lib)
    result = kcoupling.judge(doc, lib.contract.get("co_dependent", []) if lib is not None else [])
    _out(result)
    sys.exit(kcoupling.EXIT[result["verdict"]])


def inventory(dir, cmd):
    """What the application uses of each upstream, from the command the Contract records
    ([tools].inventory). Writes inventory.json; with --cmd and no --dir it only prints."""
    if cmd and not dir:
        out = ktools.run_json(cmd, "--cmd")
        problems = kinv.check(out, None)
        if problems:
            _fail(problems)
        _out(kinv.build(out, cmd, None))
        return
    lib = _lib(dir)
    c = lib.contract
    recorded = cmd or kc.tool(c, "inventory")
    if not recorded:
        raise StateError(
            'the Contract has no [tools].inventory (it is for kind = "replace"); '
            "pass --cmd to run a command without one"
        )
    out = ktools.run_json(recorded, "--cmd" if cmd else "[tools].inventory", lib)
    problems = kinv.check(out, {u["id"] for u in c["upstream"]})
    if problems:
        _fail(problems)
    # a run without a runtime pass keeps the executed files of the last one
    doc = kinv.build(out, recorded, lib.inventory())
    with open(lib.file("inventory.json"), "w", encoding="utf-8") as f:
        json.dump(doc, f, indent=2)
        f.write("\n")
    _out(doc)


def churn(dir, url, pin, inventory, offline):
    """How much the upstream changes in the parts in scope."""
    if url:
        if not pin:
            raise UsageError("--pin is required with --url: the installed version's tag or sha")
        _out(kchurn.for_url(url, pin, _read_json(inventory) if inventory else None, offline))
        return
    lib = _lib(dir)
    _out(kchurn.for_contract(lib.contract, lib.lock(), offline))


def measure(dir, measures, check):
    """Run the Contract's [[measure]] commands and append the run to scorecard.json.
    --measures FILE runs the [[measure]] tables of a TOML file instead and writes nothing."""
    if measures:
        try:
            with open(measures, encoding="utf-8") as f:
                tables, problems = kc.load_measures(f.read(), measures)
        except OSError as e:
            raise UsageError(f"{measures}: {e}") from None
        if problems:
            raise UsageError("\n".join(problems))
        _out(kmeasure.run({"measure": tables}, {"schema": 1, "runs": []}))
        return
    lib = _lib(dir)
    run = kmeasure.run(lib.contract, lib.scorecard(), lib)
    lib.add_run(run)
    _out(run)
    if check and any(t["ok"] is False for t in run["targets"]):
        sys.exit(1)


def tradeoff(dir, write, inventory, scorecard, churn, offline):
    """The tradeoff sheet (Markdown). --write refreshes the generated blocks in SCOPE.md."""
    loose = inventory or scorecard
    if churn and not loose and not dir:
        # a library built from references has only churn to show before its scope doc exists
        try:
            find_dir(None)
        except StateError:
            loose = True
    if loose and not dir:
        if write:
            raise UsageError("--write needs --dir")
        blocks = ktradeoff.render(
            None,
            _read_json(inventory) if inventory else None,
            {"schema": 1, "runs": [_read_json(scorecard)] if scorecard else []},
            _read_json(churn) if churn else None,
        )
        echo(ktradeoff.sheet(blocks))
        return
    lib = _lib(dir)
    c = lib.contract
    churned = _read_json(churn) if churn else kchurn.for_contract(c, lib.lock(), offline)
    blocks = ktradeoff.render(c, lib.inventory(), lib.scorecard(), churned)
    if write:
        with open(lib.file("SCOPE.md"), "w", encoding="utf-8") as f:
            f.write(ktradeoff.write(lib.scope, blocks))
    echo(ktradeoff.sheet(blocks))


# --- state ------------------------------------------------------------

def validate(dir):
    """Check the directory against the scope doc spec. Exit 1 on problems."""
    problems, warnings = run_validate(_lib(dir))
    for w in warnings:
        echo(f"warning: {w}", err=True)
    for p in problems:
        echo(p, err=True)
    _out({"ok": not problems, "problems": problems, "warnings": warnings})
    if problems:
        sys.exit(1)


def index(dir, write):
    """The map of the directory (README.md), from the Contract. Plain text.
    --write saves it, with the directory's .gitignore and .gitattributes."""
    lib = _lib(dir)
    files = kindex.files(lib.contract)
    if write:
        for name, text in files.items():
            with open(lib.file(name), "w", encoding="utf-8") as f:
                f.write(text)
    echo(files["README.md"], nl=False)


def ledger_add(dir, json):
    """Validate one ledger line and append it to ledger.jsonl."""
    problems, written = _lib(dir).add_ledger(_row(json))
    if problems:
        _fail([f"ledger line refused: {p}" for p in problems])
    _out(written)


def _jsonl_rows(path: str) -> list[dict]:
    try:
        if path == "-":
            raw = sys.stdin.read()
        else:
            with open(path, encoding="utf-8") as f:
                raw = f.read()
    except OSError as e:
        raise UsageError(f"{path}: {e}") from None
    rows = []
    for n, line in enumerate(raw.splitlines(), 1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except ValueError as e:
            raise UsageError(f"{path}: line {n} is not JSON: {e}") from None
        if not isinstance(row, dict):
            raise UsageError(f"{path}: line {n} is not a JSON object")
        rows.append(row)
    return rows


def tests_add(dir, json, file):
    """Validate upstream-test lines and append them to tests.jsonl: one (--json) or a file of them (--file)."""
    if json and file:
        raise UsageError("pass --json or --file, not both")
    if not json and not file:
        raise UsageError("--json or --file is required")
    problems, written = _lib(dir).add_tests([_row(json)] if json else _jsonl_rows(file))
    if problems:
        _fail([f"tests line refused: {p}" for p in problems])
    _out(written[0] if json else {"added": len(written)})


def log_add(dir, json):
    """Validate one maintenance log line, stamp it, and append it to log.jsonl."""
    problems, written = _lib(dir).add_log(_row(json))
    if problems:
        _fail([f"log line refused: {p}" for p in problems])
    _out(written)


def log_list(dir):
    """The maintenance log: every line, the totals of time, tokens and cost, and each measure across the snapshots."""
    lines, problems = _lib(dir).log()
    for p in problems:
        echo(p, err=True)
    snapshots, runs = [], set()
    for row in lines:
        m = row.get("metrics")
        if not isinstance(m, dict) or m.get("run") in runs:
            continue
        runs.add(m.get("run"))
        snapshots.append((row, m))
    names = sorted({name for _, m in snapshots for name in [*(m.get("derived") or {}), *(m.get("ratios") or {})]})
    series = {
        name: [
            {
                "at": row.get("at"), "commit": row.get("commit"), "version": row.get("version"), "run": m.get("run"),
                "derived": (m.get("derived") or {}).get(name) if m.get("derived") is not None else None,
                "ratio": (m.get("ratios") or {}).get(name) if m.get("ratios") is not None else None,
            }
            for row, m in snapshots
        ]
        for name in names
    }
    _out({"entries": lines, "totals": log_summary(lines), "series": series})


def tests_status(dir, offline):
    """Upstream test files in scope: ported, not applicable, skipped, untriaged."""
    _out(triage.status(_lib(dir), offline))


def divergences_list(dir):
    """Every DIVERGENCES.md entry: its stance, whether it is stale, and the upstream changes filed under it."""
    _out(kdiv.listing(_lib(dir)))


def divergences_check(dir, id, stale):
    """Record HEAD as the commit the named entries (--id), or every entry never checked or stale (--stale),
    were last read against."""
    ids = [i.strip() for i in (id or "").split(",") if i.strip()]
    if ids and stale:
        raise UsageError("pass --id or --stale, not both")
    if not ids and not stale:
        raise UsageError("--id or --stale is required")
    lib = _lib(dir)
    _out(kdiv.stamp(lib, kdiv.stale_ids(lib) if stale else ids))


def lock_bump(dir, upstream, to, base, offline):
    """Move an upstream's pin in lock.toml. Refused while a change before it is untriaged."""
    if not upstream:
        raise UsageError("--upstream is required")
    _out(kchanges.bump(_lib(dir), upstream, to, offline, base))


# --- sync -------------------------------------------------------------

def changes(dir, target, topic, offline):
    """Upstream commits since the pin that touch mapped paths; --topic: the commits filed under one entry."""
    _out(kchanges.scan(_lib(dir), target, offline, topic))


def drift(dir, against, offline):
    """A fork's files in scope that differ from the upstream at its base."""
    _out(kdrift.scan(_lib(dir), against, offline))


def advisories(dir, offline):
    """Advisories for each upstream package that the ledger has no line for."""
    if offline:
        raise UsageError("advisories needs the network (OSV); drop --offline")
    _out(kadv.pending(_lib(dir)))


def verify(dir, offline):
    """Run check, test triage and measures. Exit 0 when as good and nothing worse."""
    result = kverify.verify(_lib(dir), offline)
    _out(result)
    if not result["as_good"] or result["worse"]:
        sys.exit(1)


def status(dir):
    """Stage, pin age, lag, held changes, undecided briefs, exit probes, ratios, the maintenance log's totals."""
    _out(kverify.status(_lib(dir)))


def answers(file):
    """Check a canned-answers file: the answers a run without questions takes. Exit 1 on problems."""
    path = file or os.environ.get("KNORK_ANSWERS")
    if not path:
        raise UsageError("--file is required (or set KNORK_ANSWERS)")
    _, problems = kanswers.load(path)
    for p in problems:
        echo(p, err=True)
    _out({"ok": not problems, "problems": problems})
    if problems:
        sys.exit(1)


def _command(func, name: str, *flags: Flag) -> Command:
    cmd = Command(func, name=name)
    for flag in flags:
        cmd.add(flag)
    return cmd


def build() -> Command:
    cmd = Command(None, name="knork", doc=DOC)
    cmd.add("--dir", parse_as=str, missing=None,
            doc="the derived library's directory; default: the single one under ./.knork/")
    cmd.add("--offline", parse_as=True, missing=False,
            doc="never touch the network; git commands use the cache as it is")

    json_flag = Flag("--json", parse_as=str, missing=None, doc="the line, as one JSON object")

    cmd.add(_command(setup, "setup", Flag("--repo", parse_as=True, missing=False,
                                          doc="copy the skill into ./.agents/skills/knork instead")))
    cmd.add(_command(
        coupling, "coupling",
        Flag("--facts", parse_as=str, missing=None, doc="a JSON file of coupling facts"),
        Flag("--cmd", parse_as=str, missing=None,
             doc="a command that prints the coupling facts; default: the Contract's [tools].coupling"),
    ))
    cmd.add(_command(
        inventory, "inventory",
        Flag("--cmd", parse_as=str, missing=None,
             doc="the command that prints the inventory; default: the Contract's [tools].inventory"),
    ))
    cmd.add(_command(
        churn, "churn",
        Flag("--url", parse_as=str, missing=None, doc="upstream git URL (before a contract exists)"),
        Flag("--pin", parse_as=str, missing=None, doc="with --url: the installed version's tag or sha"),
        Flag("--inventory", parse_as=str, missing=None, doc="with --url: a saved `knork inventory` output"),
    ))
    cmd.add(_command(
        measure, "measure",
        Flag("--measures", parse_as=str, missing=None,
             doc="a TOML file of [[measure]] tables to run before a Contract exists; writes nothing"),
        Flag("--check", parse_as=True, missing=False, doc="exit 1 when a [[target]] is missed"),
    ))
    cmd.add(_command(
        tradeoff, "tradeoff",
        Flag("--write", parse_as=True, missing=False, doc="replace the generated blocks in SCOPE.md"),
        Flag("--inventory", parse_as=str, missing=None, doc="a saved `knork inventory` output"),
        Flag("--scorecard", parse_as=str, missing=None, doc="a saved `knork measure --measures` output"),
        Flag("--churn", parse_as=str, missing=None, doc="a saved `knork churn` output"),
    ))
    cmd.add(_command(validate, "validate"))
    cmd.add(_command(index, "index", Flag("--write", parse_as=True, missing=False,
                                          doc="write README.md, .gitignore and .gitattributes in the derived library's directory")))
    cmd.add(_command(
        changes, "changes",
        Flag("--target", parse_as=str, missing=None, doc="scan up to this tag or sha; default: the upstream's head"),
        Flag("--topic", parse_as=str, missing=None,
             doc="kind = \"fork\" only: a DIVERGENCES.md id; list the upstream commits the ledger files under it"),
    ))
    cmd.add(_command(drift, "drift", Flag("--against", parse_as=str, missing=None,
                                          doc="compare with this upstream tag or sha; default: the base in lock.toml")))
    cmd.add(_command(advisories, "advisories"))

    tests = Command(None, name="tests", doc="Upstream tests in scope.")
    tests.add(_command(tests_status, "status"))
    tests.add(_command(
        tests_add, "add", json_flag,
        Flag("--file", parse_as=str, missing=None,
             doc="a JSONL file of lines (- for stdin), validated together and written all or nothing"),
    ))
    cmd.add(tests)

    divergences = Command(None, name="divergences", doc="The register of differences from the upstream.")
    divergences.add(_command(divergences_list, "list"))
    divergences.add(_command(
        divergences_check, "check",
        Flag("--id", parse_as=str, missing=None, doc="entry ids, comma-separated, e.g. D1,D2"),
        Flag("--stale", parse_as=True, missing=False,
             doc="every entry never checked or stale since its Checked commit"),
    ))
    cmd.add(divergences)

    ledger = Command(None, name="ledger", doc="The append-only record of triaged upstream changes.")
    ledger.add(_command(ledger_add, "add", json_flag))
    cmd.add(ledger)

    log = Command(None, name="log", doc="The maintenance log: one line per significant knork action.")
    log.add(_command(log_add, "add", json_flag))
    log.add(_command(log_list, "list"))
    cmd.add(log)

    lock = Command(None, name="lock", doc="Upstream pins.")
    lock.add(_command(
        lock_bump, "bump",
        Flag("--upstream", parse_as=str, missing=None, doc="upstream id from the Contract"),
        Flag("--to", parse_as=str, missing=None, doc="tag or sha to pin (git upstreams)"),
        Flag("--base", parse_as=str, missing=None,
             doc="kind = \"fork\" only: the upstream commit the fork started from; default on the first bump: --to"),
    ))
    cmd.add(lock)

    cmd.add(_command(verify, "verify"))
    cmd.add(_command(status, "status"))
    cmd.add(_command(
        answers, "answers",
        Flag("--file", parse_as=str, missing=None, doc="the answers file (TOML); default: $KNORK_ANSWERS"),
    ))
    return cmd


def main(argv=None):
    cmd = build()
    try:
        cmd.run(argv=argv)
    except ERRORS as e:
        echo(f"knork: {e}", err=True)
        sys.exit(1)

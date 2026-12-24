"""The divergence register (``DIVERGENCES.md``): the checks ``knork
validate`` runs on it, whether an entry still describes the code it was
last read against, and ``knork divergences``."""

import os
import re

from knork import gitcache
from knork import inventory as kinv
from knork import state
from knork.contract import DATED
from knork.state import Lib, StateError

REQUIRED = ("Stance", "Why", "Test", "Checked")
DECIDED_STANCES = ("keep", "take", "retired")
_SHA = re.compile(r"^[0-9a-f]{7,40}$")
_URL = re.compile(r"^https?://\S+$")


def freshness(entry: dict, root: str = ".") -> tuple[bool | None, str]:
    """(stale, why). None when it cannot be judged: a retired entry, one
    with no Paths or never checked, or no git work tree at ``root``."""
    if entry["stance"] == "retired" or not entry["paths"] or not entry["checked"]:
        return None, ""
    if kinv.app_git(root, "rev-parse", "--is-inside-work-tree") != "true":
        return None, ""
    sha = entry["checked"]
    if kinv.app_git(root, "cat-file", "-e", f"{sha}^{{commit}}") is None:
        return True, f"{entry['id']}: Checked commit {sha} is not in this repository"
    changed = kinv.app_git(root, "diff", "--name-only", sha, "HEAD", "--", *gitcache.pathspecs(entry["paths"]))
    n = len((changed or "").splitlines())
    if n:
        return True, (
            f"{entry['id']} ({entry['what']}): {n} file(s) under its Paths changed since it was checked at {sha}; "
            f"re-read it, then run `knork divergences check --id {entry['id']}`"
        )
    return False, ""


def check(lib: Lib, root: str = ".") -> tuple[list[str], list[str]]:
    """(problems, warnings) of DIVERGENCES.md and ``divergences/``."""
    problems, warnings = [], []
    seen: set[str] = set()
    twice: set[str] = set()
    linked: set[str] = set()
    for e in lib.divergences():
        did, fields = e["id"], e["fields"]
        bad = lambda msg: problems.append(f"DIVERGENCES.md: {did}: {msg}")  # noqa: E731
        if did in seen and did not in twice:
            twice.add(did)
            problems.append(f"DIVERGENCES.md: {did} appears twice; ids are never reused")
        seen.add(did)
        if e["kind"] not in state.DIVERGENCE_KINDS:
            bad(f"kind \"{e['kind']}\"; allowed: {', '.join(state.DIVERGENCE_KINDS)}")
        for name in REQUIRED:
            if not fields.get(name):
                bad(f"missing '- {name}:'")
        stance = e["stance"]
        if stance and stance not in state.STANCES:
            bad(f"stance \"{stance}\"; allowed: {', '.join(state.STANCES)}")
        if stance in DECIDED_STANCES and not DATED.match(e["decided"]):
            bad(f"stance \"{stance}\" needs '- Decided: YYYY-MM-DD <who>'")
        if stance == "undecided" and "Decided" in fields:
            bad("'- Decided:' is set but the stance is undecided")
        if "Proposed" in fields and (e["proposed"].split() or [""])[0] not in DECIDED_STANCES:
            bad("'- Proposed:' must start with keep, take or retired")
        if stance == "retired" and not DATED.match(e["retired"]):
            bad("a retired entry needs '- Retired: YYYY-MM-DD <reason>'")
        if "Retired" in fields and stance in state.STANCES and stance != "retired":
            bad(f"'- Retired:' is set but the stance is {stance}")
        if fields.get("Checked") and fields["Checked"] != "none" and not _SHA.match(fields["Checked"]):
            bad("'- Checked:' must be none or a commit sha")
        if "Offered" in fields and not _URL.match(e["offered"]):
            bad("'- Offered:' must be a URL")
        if "Detail" in fields:
            detail = e["detail"]
            if not re.fullmatch(rf"divergences/{did}-[a-z0-9][a-z0-9-]*\.md", detail):
                bad(f"'- Detail:' must be divergences/{did}-<slug>.md")
            else:
                linked.add(detail)
                try:
                    with open(lib.file(detail), encoding="utf-8") as f:
                        first = f.readline()
                except FileNotFoundError:
                    bad(f"'- Detail:' {detail} does not exist")
                else:
                    if not first.startswith(f"# {did}: "):
                        bad(f"{detail} must start with '# {did}: '")
        for item in e["extra"]:
            if item in fields:
                bad(f"unknown or repeated field '{item}'")
            else:
                bad(f"text outside a field (\"{item}\"); move it to a Detail file")
        if stance != "retired" and fields.get("Checked") == "none":
            warnings.append(
                f"DIVERGENCES.md: {did} has never been checked; run `knork divergences check --id {did}`"
            )
        stale, why = freshness(e, root)
        if stale:
            warnings.append("DIVERGENCES.md: " + why)
    folder = lib.file("divergences")
    for name in sorted(os.listdir(folder)) if os.path.isdir(folder) else []:
        if name.endswith(".md") and f"divergences/{name}" not in linked:
            problems.append(f"divergences/{name}: no entry in DIVERGENCES.md links to it")
    return problems, warnings


def listing(lib: Lib, root: str = ".") -> dict:
    """``knork divergences list``: every entry, whether it is stale, and
    the upstream changes the ledger files under it."""
    upstream: dict[str, list[dict]] = {}
    for rid, row in lib.ledger_current().items():
        if row.get("divergence"):
            upstream.setdefault(row["divergence"], []).append(
                {"id": rid, "verdict": row.get("verdict"), "sha": row.get("sha")}
            )
    entries, counts = [], dict.fromkeys(state.STANCES, 0)
    for e in lib.divergences():
        entry = {k: v for k, v in e.items() if k not in ("fields", "extra")}
        entry["stale"] = freshness(e, root)[0]
        entry["upstream"] = upstream.get(e["id"], [])
        entries.append(entry)
        if e["stance"] in counts:
            counts[e["stance"]] += 1
    return {"entries": entries, "counts": counts}


def stale_ids(lib: Lib, root: str = ".") -> list[str]:
    """Every entry not retired that was never checked, or is stale since
    its Checked commit, in register order."""
    return [
        e["id"] for e in lib.divergences()
        if e["stance"] != "retired" and (e["checked"] == "" or freshness(e, root)[0] is True)
    ]


def stamp(lib: Lib, ids: list[str], root: str = ".") -> dict:
    """``knork divergences check``: record HEAD as the commit the named
    entries were read against. Only their ``- Checked:`` values change."""
    head = kinv.app_git(root, "rev-parse", "--verify", "--quiet", "HEAD")
    if not head:
        raise StateError("divergences check needs a git repository with a commit at the current directory")
    entries = {e["id"]: e for e in lib.divergences()}
    for did in ids:
        entry = entries.get(did)
        if entry is None:
            raise StateError(f"{did}: no such entry in DIVERGENCES.md")
        if entry["stance"] == "retired":
            raise StateError(f"{did} is retired")
        if entry["paths"]:
            dirty = kinv.app_git(
                root, "status", "--porcelain", "--untracked-files=all", "--", *gitcache.pathspecs(entry["paths"]),
            )
            if dirty:
                path = dirty.splitlines()[0].split(None, 1)[-1]
                raise StateError(
                    f"{did}: {path} has uncommitted changes; commit first (an entry is checked against a commit)"
                )
    sha = head[:12]
    with open(lib.file("DIVERGENCES.md"), encoding="utf-8", newline="") as f:
        text = f.read()
    # last entry first, so earlier offsets stay valid as values change length
    found = list(state._DIVERGENCE.finditer(text))
    for i in range(len(found) - 1, -1, -1):
        if found[i].group(1) not in ids:
            continue
        end = found[i + 1].start() if i + 1 < len(found) else len(text)
        line = re.compile(r"^- Checked:[ \t]*([^\r\n]*)", re.M).search(text, found[i].end(), end)
        if line is None:
            raise StateError(f"{found[i].group(1)}: missing '- Checked:'; add `- Checked: none` first")
        text = text[: line.start(1)] + sha + text[line.end(1):]
    with open(lib.file("DIVERGENCES.md"), "w", encoding="utf-8", newline="") as f:
        f.write(text)
    return {"checked": sha, "ids": ids}

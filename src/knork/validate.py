"""``knork validate``: is this directory a well-formed derived library?"""

import os
import re

from knork import contract as kc
from knork import divergences as kdiv
from knork import index as kindex
from knork.state import Lib, StateError, check_ledger_line, check_log_line, check_test_line

_COPYLEFT = re.compile(r"(?<![A-Za-z])(LGPL|GPL|MPL)", re.I)
_NETWORK_COPYLEFT = re.compile(r"(AGPL|SSPL)", re.I)


def block_span(scope: str, name: str) -> tuple[int, int] | None:
    """Offsets of the text between a generated block's two markers."""
    m = re.search(rf"<!-- knork:{name} -->\n?(.*?)<!-- /knork:{name} -->", scope, re.S)
    return (m.start(1), m.end(1)) if m else None


def _headings(scope: str) -> list[str]:
    problems = []
    text = kc.strip_fences(scope)
    h1 = re.findall(r"^# (.+?)\s*$", text, re.M)
    if len(h1) != 1 or not h1[0].endswith(" scope"):
        problems.append("SCOPE.md: the title must be '# <name> scope' and the only level-1 heading")
    h2 = [(m.group(1), m.start()) for m in re.finditer(r"^## (.+?)\s*$", text, re.M)]
    names = [n for n, _ in h2]
    if names != list(kc.HEADINGS):
        before = len(problems)
        for want in kc.HEADINGS:
            if want not in names:
                problems.append(f"SCOPE.md: missing heading '## {want}'")
        for got in names:
            if got not in kc.HEADINGS:
                problems.append(f"SCOPE.md: unexpected heading '## {got}'")
        if len(problems) == before:
            problems.append("SCOPE.md: headings are repeated or out of order; expected " + ", ".join(kc.HEADINGS))
    starts = dict(h2)
    order = sorted(starts.values())
    for block, heading in kc.BLOCKS.items():
        span = block_span(scope, block)
        if span is None:
            problems.append(f"SCOPE.md: missing generated block <!-- knork:{block} --> … <!-- /knork:{block} -->")
        elif heading in starts:
            begin = starts[heading]
            end = next((o for o in order if o > begin), len(scope))
            if not begin < span[0] <= span[1] < end:
                problems.append(f"SCOPE.md: the knork:{block} block must sit under '## {heading}'")
    return problems


def _license_warnings(c: dict) -> list[str]:
    out = []
    for u in c.get("upstream", []):
        lic = u.get("license")
        if not isinstance(lic, str):
            continue
        if _NETWORK_COPYLEFT.search(lic):
            out.append(
                f"upstream {u.get('id')} is {lic}: serving over a network counts as distribution, "
                "so its terms can apply at any distribution setting"
            )
        elif _COPYLEFT.search(lic) and c.get("distribution") != "internal":
            out.append(
                f"upstream {u.get('id')} is {lic} and distribution is \"{c.get('distribution')}\": "
                "its terms can apply to code derived from it once that code leaves your servers"
            )
    return out


def validate(lib: Lib) -> tuple[list[str], list[str]]:
    """(problems, warnings)."""
    try:
        scope = lib.scope
    except StateError as e:
        return [str(e)], []
    problems = _headings(scope)
    c, contract_problems = lib.loaded()
    problems += contract_problems
    if c is None:
        return problems, []
    warnings = _license_warnings(c)
    if contract_problems:
        return problems, warnings

    title = re.search(r"^# (.+?) scope\s*$", kc.strip_fences(scope), re.M)
    if title and title.group(1) != c["name"]:
        problems.append(f"SCOPE.md: the title names '{title.group(1)}' but the Contract's name is '{c['name']}'")

    for name, text in kindex.files(c).items():
        try:
            with open(lib.file(name), encoding="utf-8") as f:
                current = f.read() == text
        except FileNotFoundError:
            current = False
        if not current:
            problems.append(f"{name}: missing or out of date; run `knork index --write --dir {lib.path}`")

    lock = lib.lock()
    if not os.path.exists(lib.file("lock.toml")):
        problems.append("lock.toml: missing; create it with `knork lock bump`")
    else:
        for u in c["upstream"]:
            entry = lock["upstream"].get(u["id"])
            if entry is None:
                problems.append(f"lock.toml: no [upstream.{u['id']}] entry")
            elif u["kind"] == "git" and not entry.get("pin"):
                problems.append(f"lock.toml: [upstream.{u['id']}] has no pin")
            for d in u.get("data", []):
                if not any(x.get("upstream") == u["id"] and x.get("path") == d["upstream"] for x in lock["data"]):
                    problems.append(f"lock.toml: no [[data]] entry for {u['id']}: {d['upstream']}")
        for uid in lock["upstream"]:
            if kc.upstream(c, uid) is None:
                problems.append(f"lock.toml: [upstream.{uid}] is not in the Contract")

    ledger, bad = lib.ledger()
    problems += bad
    divergences = {d["id"] for d in lib.divergences()}
    last: dict[str, str] = {}
    for n, row in enumerate(ledger, 1):
        for msg in check_ledger_line(row, c):
            problems.append(f"ledger.jsonl: line {n}: {msg}")
        rid = row.get("id")
        if rid in last and last[rid] != "held":
            problems.append(f"ledger.jsonl: line {n}: duplicate id \"{rid}\" (only a held line may be followed by another)")
        last[rid] = row.get("verdict")
        if row.get("divergence") and row["divergence"] not in divergences:
            problems.append(f"ledger.jsonl: line {n}: divergence \"{row['divergence']}\" is not in DIVERGENCES.md")
        if row.get("brief") and not os.path.exists(lib.file(row["brief"])):
            problems.append(f"ledger.jsonl: line {n}: brief \"{row['brief']}\" does not exist")

    found, stale = kdiv.check(lib)
    problems += found
    warnings += stale

    tests, bad = lib.tests()
    problems += bad
    seen = set()
    for n, row in enumerate(tests, 1):
        for msg in check_test_line(row, c):
            problems.append(f"tests.jsonl: line {n}: {msg}")
        key = (row.get("upstream"), row.get("test"))
        if row.get("revises") is True:
            if key not in seen:
                problems.append(f"tests.jsonl: line {n}: revises {key[0]}: {key[1]} but no earlier line records it")
        elif key in seen:
            problems.append(f"tests.jsonl: line {n}: duplicate entry for {key[0]}: {key[1]}")
        seen.add(key)

    log, bad = lib.log()
    problems += bad
    for n, row in enumerate(log, 1):
        for msg in check_log_line(row):
            problems.append(f"log.jsonl: line {n}: {msg}")
    return problems, warnings

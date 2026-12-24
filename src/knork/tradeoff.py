"""The tradeoff sheet: what the derived library buys, measured against the
upstream, and what it costs to keep. Also the two generated blocks of
SCOPE.md, which are the same sheet."""

from knork import measure
from knork.validate import block_span

MORE_WORK = "This is more work than a dependency; you will own every line in scope."


def _num(v) -> str:
    if v is None:
        return "not measured"
    return f"{v:,.3f}".rstrip("0").rstrip(".") if isinstance(v, float) else f"{v:,}"


def _table(head: list[str], rows: list[list[str]]) -> list[str]:
    return ["| " + " | ".join(head) + " |", "|" + "---|" * len(head), *("| " + " | ".join(r) + " |" for r in rows)]


def _is_fork(c: dict | None) -> bool:
    return c is not None and c["kind"] == "fork"


def buys(c: dict | None, card: dict) -> list[str]:
    if _is_fork(c):
        return ["A fork has no baseline to beat: it is judged by its own check and by its recorded stances."]
    base = measure.baseline(card)
    if not base:
        return ["No baseline yet: run `knork measure` before any code is written."]
    last = card["runs"][-1]
    derived = last.get("derived") or {}
    ratios = last.get("ratios") or {}
    wanted = {t["metric"]: t["max_ratio"] for t in (c or {}).get("target", [])}
    # the Contract's measures in its order; before one exists, whatever was measured
    units = {m["name"]: m.get("unit") for m in c["measure"]} if c and c.get("measure") else dict.fromkeys(sorted(base))
    rows = []
    for name, unit in units.items():
        up = base.get(name)
        target = wanted.get(name)
        if derived.get(name) is not None:
            got = _num(derived[name])
            ratio = _num(ratios.get(name)) if ratios.get(name) is not None else ""
            if target is not None:
                ratio += f" (target: at most {_num(float(target))})"
        elif target is not None and up is not None:
            got = f"target: at most {_num(round(up * target, 1))}"
            ratio = f"target: at most {_num(float(target))}"
        else:
            got, ratio = "not built yet", ""
        rows.append([f"`{name}` ({unit})" if unit else f"`{name}`", _num(up), got, ratio])
    first = next(r for r in card["runs"] if any(v is not None for v in (r.get("upstream") or {}).values()))
    out = _table(["Measure", "Upstream", "Derived", "Derived / upstream"], rows)
    out += ["", f"Upstream baseline measured {first['date']}."]
    if first.get("note"):
        out[-1] += " " + first["note"]
    return out


def costs(c: dict | None, churn: dict | None) -> list[str]:
    out = []
    for up in (churn or {}).get("upstreams", []):
        name = up["id"] or up["url"]
        totals = up.get("totals")
        if totals:
            used, reserved = totals["used"], totals["reserved"]
            out.append(
                f"- Upstream commits in scope ({name}): {_num(round(used['commits_12mo'] / 12, 1))} a month in the "
                f"used capabilities, {_num(round(reserved['commits_12mo'] / 12, 1))} a month in the reserved ones "
                "(12-month average). Each one is triaged."
            )
            out.append(
                f"- Upstream test files in scope ({name}): {_num(used['test_files'])}. "
                "Each is ported or recorded with a reason, and kept passing."
            )
        else:
            total = sum(a["commits_12mo"] for a in up["areas"])
            out.append(
                f"- Upstream commits in the parts you use ({name}): about {_num(round(total / 12, 1))} a month "
                "(12-month average, summed over the areas below)."
            )
        if up.get("releases_per_month") is not None:
            last = up.get("last_release")
            out.append(
                f"- Upstream releases ({name}): {_num(up['releases_per_month'])} a month"
                + (f"; the latest is {last['tag']} ({last['date']})." if last else ".")
            )
    if not out:
        out.append("- Upstream change in scope: not measured (run `knork churn`).")
    if c is not None:
        limits = c["policy"]["limits"]
        out.append(
            f"- Sync: {c['cadence']['schedule']}, capped at ${_num(limits['max_run_usd'])} a run; "
            f"ports over {limits['max_auto_lines']} changed lines wait for review."
        )
    out.append(f"- {MORE_WORK}")
    return out


def inventory_block(inv: dict | None, churn: dict | None, c: dict | None = None) -> list[str]:
    out = []
    if inv is None and _is_fork(c):
        out.append(
            "No inventory: a fork carries the upstream's whole tree; `knork drift` reports what has changed "
            "since the fork point."
        )
    elif inv is None:
        out.append("No inventory: this derived library is built from references, not cut from a dependency.")
    for uid, entry in (inv or {}).get("upstreams", {}).items():
        symbols = entry["symbols"]
        calls = sum(len(s["calls"]) for s in symbols.values())
        tests = len(entry.get("test_files", []))
        line = (
            f"`{uid}`: {len(entry['files'])} importing files"
            + (f" ({tests} of them tests)" if tests else "")
            + f", {len(symbols)} symbols, {calls} call sites."
        )
        ex = entry.get("executed")
        line += (
            f" Under the application's tests {_num(ex['file_count'])} upstream files run ({_num(ex['line_count'])} lines)."
            if ex else " No coverage pass recorded, so code reached only at runtime is not counted."
        )
        out += [line, "", "Importing files: " + ", ".join(f"`{f}`" for f in entry["files"]) + ".", ""]
        rows = []
        for name, s in symbols.items():
            args = sorted({a for call in s["calls"] for a in call["args"]})
            spreads = [f"{call['path'].rsplit('/', 1)[-1]}:{call['line']}" for call in s["calls"] if call["spread"]]
            detail = ", ".join(f"`{a}`" for a in args)
            if spreads:
                detail += ("; " if detail else "") + "spread at " + ", ".join(spreads)
            rows.append([f"`{name}`", str(len(s["calls"])), str(len(s["refs"])), detail])
        out += _table(["Symbol", "Calls", "Other references", "Arguments"], rows) + [""]
    for up in (churn or {}).get("upstreams", []):
        rows = [
            [
                f"`{a['capability']}`" if a["capability"] else f"`{a['path']}`",
                *([a["tier"]] if a["tier"] else []),
                _num(a["commits_6mo"]), _num(a["commits_12mo"]), _num(a["commits_since_pin"]),
                _num(a["test_files"]), _num(a["authors_90d"]),
            ]
            for a in up["areas"]
        ]
        if not rows:
            continue
        by_capability = up["areas"][0]["capability"] is not None
        head = ["Capability", "Tier"] if by_capability else ["Upstream area"]
        out.append(f"Upstream change in those parts ({up['id'] or up['url']}, pin `{up['pin'][:12]}`):")
        out.append("")
        out += _table(
            [*head, "Commits, 6 months", "Commits, 12 months", "Commits since pin", "Test files", "Authors, 90 days"],
            rows,
        ) + [""]
    while out and not out[-1]:
        out.pop()
    return out


def render(c: dict | None, inv: dict | None, card: dict, churn: dict | None) -> dict[str, str]:
    """block name -> Markdown."""
    sheet = ["**What it buys**", "", *buys(c, card), "", "**What it costs**", "", *costs(c, churn)]
    return {"tradeoff": "\n".join(sheet), "inventory": "\n".join(inventory_block(inv, churn, c))}


def sheet(blocks: dict[str, str]) -> str:
    return f"## Tradeoff\n\n{blocks['tradeoff']}\n\n## Inventory\n\n{blocks['inventory']}\n"


def write(scope: str, blocks: dict[str, str]) -> str:
    """SCOPE.md with both generated blocks replaced."""
    for name, body in blocks.items():
        span = block_span(scope, name)
        if span is None:
            raise ValueError(f"SCOPE.md has no <!-- knork:{name} --> block")
        scope = scope[: span[0]] + body + "\n" + scope[span[1]:]
    return scope

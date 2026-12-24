"""Measures: each ``[[measure]]`` of the Contract names up to two commands,
one for the upstream and one for the derived library, whose last stdout
line is a number. Lower is better. knork runs them and keeps the numbers;
what they measure, and how, is the command's business."""

from knork import tools
from knork.state import Lib, head, today


def _side(c: dict, side: str, lib: Lib | None, errors: dict[str, str]) -> dict | None:
    """name -> number (None when its command failed) over the measures that
    have a command for this side; None when none has one."""
    out = {}
    for m in c.get("measure", []):
        cmd = m.get(side)
        if not cmd:
            continue
        try:
            value = tools.run_number(cmd, f"[[measure]] {m['name']}: {side}", lib)
            out[m["name"]] = int(value) if value.is_integer() else value
        except tools.ToolError as e:
            out[m["name"]] = None
            errors[f"{side}.{m['name']}"] = str(e).splitlines()[0]
    return out or None


def baseline(card: dict) -> dict[str, float]:
    """Each measure's upstream value as first measured; every ratio is
    against it."""
    out: dict[str, float] = {}
    for run in card["runs"]:
        for name, value in (run.get("upstream") or {}).items():
            if value is not None:
                out.setdefault(name, value)
    return out


def ratios(derived: dict | None, against: dict[str, float]) -> dict | None:
    if derived is None or not against:
        return None
    return {
        name: round(value / against[name], 3) if value is not None and against.get(name) else None
        for name, value in derived.items()
    }


def targets(c: dict, r: dict | None) -> list[dict]:
    out = []
    for t in c.get("target", []):
        ratio = r.get(t["metric"]) if r else None
        out.append({
            "metric": t["metric"], "max_ratio": t["max_ratio"], "ratio": ratio,
            "ok": None if ratio is None else ratio <= t["max_ratio"],
        })
    return out


def run(c: dict, card: dict, lib: Lib | None = None) -> dict:
    """One scorecard run: every measure's commands, and the derived values
    as ratios of the baseline. A command that fails leaves a null and a
    line under ``errors``; it does not fail the run."""
    errors: dict[str, str] = {}
    upstream = _side(c, "upstream", lib, errors)
    derived = _side(c, "derived", lib, errors)
    r = ratios(derived, baseline({"runs": [*card["runs"], {"upstream": upstream}]}))
    return {
        "date": today(), "commit": head(), "upstream": upstream, "derived": derived,
        "errors": errors, "ratios": r, "targets": targets(c, r),
    }

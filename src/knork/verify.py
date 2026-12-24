"""``knork verify`` (is the derived library at least as good as the
upstream in scope, and better where it set out to be) and ``knork status``."""

import datetime
import subprocess

from knork import divergences as kdiv
from knork import measure, triage
from knork.state import Lib, log_summary, today


def _days_since(date: str) -> int | None:
    try:
        return (datetime.date.today() - datetime.date.fromisoformat(date)).days
    except (TypeError, ValueError):
        return None


def verify(lib: Lib, offline: bool = False) -> dict:
    c = lib.contract
    check = subprocess.run(c["check"], shell=True, capture_output=True, text=True)
    tests = triage.status(lib, offline=offline)
    run = measure.run(c, lib.scorecard(), lib)
    lib.add_run(run)

    as_good = check.returncode == 0 and tests["untriaged"] == 0
    better, worse = [], []
    if check.returncode == 0:
        better += [
            f"{d['id']}: {d['what']}" for d in lib.divergences()
            if d["kind"] == "fix" and d["test"] and d["stance"] == "keep"
        ]
    ratios = run["ratios"] or {}
    # a measure counts toward better or worse when it is tied to a declared motive
    reasons = set(c["motive"]["reasons"])
    judged = [m["name"] for m in c.get("measure", []) if reasons & set(m.get("motives", []))]
    for metric in judged:
        ratio = ratios.get(metric)
        if ratio is not None:
            (better if ratio < 1 else worse).append(f"{metric} {ratio}")
    for t in run["targets"]:
        if t["ok"] is False:
            worse.append(f"target {t['metric']}: {t['ratio']} is over {t['max_ratio']}")
    out = {
        "check": {"cmd": c["check"], "exit": check.returncode},
        "untriaged": tests["untriaged"],
        "derived": run["derived"], "ratios": run["ratios"], "targets": run["targets"],
        "as_good": as_good, "better": better, "worse": worse,
    }
    if check.returncode != 0:
        out["check"]["tail"] = (check.stdout + check.stderr)[-2000:]
    return out


def status(lib: Lib) -> dict:
    c, lock = lib.contract, lib.lock()
    ups, synced = [], []
    for up in c["upstream"]:
        entry = lock["upstream"].get(up["id"], {})
        ago = _days_since(entry.get("synced_at", ""))
        if ago is not None:
            synced.append(ago)
        ups.append({
            "id": up["id"], "pin": entry.get("pin", ""), "pin_tag": entry.get("pin_tag", ""),
            "pin_age_days": _days_since(entry.get("pin_date", "")), "synced_days_ago": ago,
        })
    now = today()
    held = [
        {"id": row["id"], "class": row["class"], "seen": row["seen"],
         "recheck_after": row["recheck_after"], "due": row["recheck_after"] <= now}
        for row in lib.ledger_current().values() if row.get("verdict") == "held"
    ]
    # Lag per class: how long a change of that class may have gone unported.
    # Unseen changes are bounded by the last sync, seen ones by the oldest held line.
    unsynced = max(synced) if synced else None
    lag = {}
    for cls, limit in c["policy"]["limits"]["lag_days"].items():
        waiting = [_days_since(h["seen"]) or 0 for h in held if h["class"] == cls]
        days = max([unsynced or 0, *waiting])
        lag[cls] = {"days": days, "limit": limit, "ok": days <= limit}
    exits = []
    for e in c["exit"]:
        met = None
        if e.get("probe"):
            met = subprocess.run(e["probe"], shell=True, capture_output=True).returncode == 0
        exits.append({"kind": e["kind"], "when": e["when"], "met": met})
    runs = lib.scorecard()["runs"]
    entries = lib.divergences()
    log = lib.log()[0]
    return {
        "name": c["name"], "stage": c["stage"], "upstreams": ups, "lag": lag,
        "co_dependents": [
            {k: d.get(k) for k in ("name", "way_out", "decided", "note")} for d in c.get("co_dependent", [])
        ],
        "held": held, "briefs_undecided": lib.briefs_undecided(), "exits": exits,
        "divergences": {
            "undecided": [d["id"] for d in entries if d["stance"] == "undecided"],
            "take": [d["id"] for d in entries if d["stance"] == "take"],
            "stale": [d["id"] for d in entries if kdiv.freshness(d)[0]],
        },
        "ratios": runs[-1].get("ratios") if runs else None,
        "log": {
            "last": {k: log[-1].get(k) for k in ("at", "action", "summary")},
            "totals": log_summary(log),
        } if log else None,
    }

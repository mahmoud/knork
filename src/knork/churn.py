"""How much the upstream changes in the parts the application uses."""

import datetime

from knork import contract as kc
from knork import gitcache


def _ago(days: int) -> str:
    return (datetime.date.today() - datetime.timedelta(days=days)).isoformat()


def _area(repo: gitcache.Repo, pin: str, head: str, code: list[str], tests: list[str], exclude: list[str]) -> dict:
    specs = gitcache.pathspecs(code, exclude)
    year = repo.dated(head, specs, since=_ago(365))  # one walk for the three windows
    half, quarter = _ago(182), _ago(90)
    return {
        "commits_6mo": sum(1 for date, _ in year if date >= half),
        "commits_12mo": len(year),
        "commits_since_pin": repo.count(f"{pin}..{head}", specs),
        "test_files": len(repo.files(pin, tests)),
        "authors_90d": len({author for date, author in year if date >= quarter}),
    }


def _releases(repo: gitcache.Repo, pattern: str) -> tuple[float, dict | None]:
    tags = repo.release_tags(pattern)
    year = [t for t in tags if t["date"] >= _ago(365)]
    return round(len(year) / 12, 1), (tags[-1] if tags else None)


def upstream_areas(files: list[str], depth: int = 3) -> dict[str, list[str]]:
    """label -> globs. Files ``depth`` directories down or deeper group into
    that directory (``pkg/llms/gemini/**``); files nearer the top are
    counted one by one under ``pkg/*``, since their directory holds
    everything else too."""
    out: dict[str, list[str]] = {}
    for path in sorted(files):
        parts = path.split("/")
        if len(parts) > depth:
            label = "/".join(parts[:depth]) + "/**"
            out[label] = [label]
        else:
            out.setdefault("/".join([*parts[:-1], "*"]), []).append(path)
    return out


def for_contract(c: dict, lock: dict, offline: bool = False) -> dict:
    """One area per ``[[upstream.map]]`` of every git upstream, plus two
    totals over the union of the used and of the reserved maps."""
    tiers = kc.capabilities(c)
    out = {"upstreams": []}
    for up in c["upstream"]:
        if up["kind"] != "git":
            continue
        repo = gitcache.open_upstream(up, lock, offline=offline, fetch=True)
        pin = gitcache.pinned(repo, lock, up["id"])
        head = repo.head()
        exclude = kc.excludes(c, up["id"])
        pattern = up.get("release_tags", "v*")
        rate, last = _releases(repo, pattern)
        areas = []
        for m in up.get("map", []):
            areas.append({
                "capability": m["capability"], "tier": tiers[m["capability"]], "path": None,
                **_area(repo, pin, head, m["code"], m["tests"], exclude),
            })
        totals = {}
        for tier in kc.TIERS:
            maps = [m for m in up.get("map", []) if tiers[m["capability"]] == tier]
            code = sorted({g for m in maps for g in m["code"]})
            tests = sorted({g for m in maps for g in m["tests"]})
            specs = gitcache.pathspecs(code, exclude)
            totals[tier] = {
                "commits_12mo": repo.count(head, specs, since=_ago(365)) if code else 0,
                "test_files": len(repo.files(pin, tests)),
            }
        out["upstreams"].append({
            "id": up["id"], "url": up["url"], "pin": pin, "head": head,
            "releases_per_month": rate, "last_release": last,
            "areas": areas, "totals": totals,
        })
    return out


def for_url(url: str, pin_ref: str, inventory: dict | None, offline: bool = False) -> dict:
    """Before a contract exists: one area per upstream directory that holds
    the files the inventory saw executed. One area, the whole repository,
    when there is nothing to go by: no inventory (a library built from
    references), no runtime pass, or a pass whose files the repository does
    not hold (a package installed as built files)."""
    repo = gitcache.Repo(url, offline=offline).ensure(since=gitcache.since_for(None), fetch=True)
    pin = repo.resolve(pin_ref)
    head = repo.head()
    tracked = {p for p, _ in repo.files(pin, ["**"])}
    groups: dict[str, list[str]] = {} if inventory is not None else {"**": ["**"]}
    for entry in (inventory or {}).get("upstreams", {}).values():
        executed = [p for p in (entry.get("executed") or {}).get("files", {}) if p in tracked]
        if executed:
            groups.update(upstream_areas(executed))
        else:  # nothing says which of the upstream's files are reached
            groups["**"] = ["**"]
    rate, last = _releases(repo, "v*")
    areas = []
    for label, globs in sorted(groups.items()):
        areas.append({"capability": None, "tier": None, "path": label, **_area(repo, pin, head, globs, [], [])})
    return {"upstreams": [{
        "id": None, "url": url, "pin": pin, "head": head,
        "releases_per_month": rate, "last_release": last, "areas": areas,
    }]}

"""Upstream commits since the pin that touch mapped paths, and the pin
itself (``knork lock bump``)."""

import os

from knork import contract as kc
from knork import drift as kdrift
from knork import gitcache
from knork.state import Lib, StateError, sha256_file, today


class LockRefused(Exception):
    """The bump would skip changes nobody has triaged."""


def _mapped(c: dict, up: dict) -> list[str]:
    """The pathspecs that make a commit of this upstream a candidate; empty
    when it maps nothing."""
    globs = sorted({g for m in up.get("map", []) for g in m["code"] + m["tests"]})
    return gitcache.pathspecs(globs, kc.excludes(c, up["id"])) if globs else []


def _candidates(
    c: dict, up: dict, commits: list[dict], ledger_ids: set[str], evidence: "kdrift.Evidence | None" = None,
) -> list[dict]:
    """One candidate per commit (each already carrying ``maturity``). With
    ``evidence`` (a fork) each also says how it meets the fork's tree."""
    tiers = kc.capabilities(c)
    maps = up.get("map", [])
    excluded = gitcache.matcher(kc.excludes(c, up["id"]))
    code = [(m["capability"], gitcache.matcher(m["code"])) for m in maps]
    tests = [(m["capability"], gitcache.matcher(m["tests"])) for m in maps]
    candidates, used_ids = [], set()
    for commit in commits:
        files = [f for f in commit["files"] if not excluded(f)]
        test_files = [f for f in files if any(match(f) for _, match in tests)]
        caps = sorted({cap for f in files for cap, match in code + tests if match(f)})
        cid, pr = gitcache.commit_id(up["id"], commit)
        if cid in used_ids:  # a second commit carrying the same PR number
            cid = f"{up['id']}@{commit['sha'][:12]}"
        used_ids.add(cid)
        candidates.append({
            "id": cid, "sha": commit["sha"], "pr": pr, "date": commit["date"], "subject": commit["subject"],
            "files": files, "capabilities": caps, "tiers": sorted({tiers[cap] for cap in caps}),
            "touches_tests": bool(test_files), "tests_only": bool(files) and len(test_files) == len(files),
            "in_ledger": cid in ledger_ids, "maturity": commit["maturity"],
        })
        if evidence is not None:
            candidates[-1].update(evidence.for_candidate(candidates[-1]))
    return candidates


def scan_upstream(
    c: dict, up: dict, repo: gitcache.Repo, pin: str, target: str, ledger_ids: set[str],
    evidence: "kdrift.Evidence | None" = None,
) -> dict:
    """The ``knork changes`` entry for one git upstream over pin..target."""
    rng = f"{pin}..{target}"
    specs = _mapped(c, up)
    commits = repo.log(rng, specs) if specs else []
    repo.maturity(pin, target, commits, up.get("release_tags", "v*"))
    candidates = _candidates(c, up, commits, ledger_ids, evidence)

    data = []
    for d in up.get("data", []):
        changed = repo.blob_id(pin, d["upstream"]) != repo.blob_id(target, d["upstream"])
        last = did = None
        if changed:
            last, _, subject = repo.git("log", "-1", "--format=%H%x1f%s", rng, "--", d["upstream"]).strip().partition("\x1f")
            did = gitcache.commit_id(up["id"], {"sha": last, "subject": subject})[0] if last else None
        data.append({
            "path": d["upstream"], "local": d["local"], "changed": changed, "commit": last,
            "id": did, "in_ledger": did in ledger_ids if did else None,
        })
    return {
        "id": up["id"], "git_dir": repo.path, "pin": pin, "head": target,
        "unmapped_count": repo.count(rng) - len(candidates),
        "candidates": candidates, "data": data,
    }


def scan(lib: Lib, target: str | None = None, offline: bool = False, topic: str | None = None) -> dict:
    """``knork changes``. For a fork every candidate of the anchor upstream
    carries evidence; ``topic`` lists the commits the ledger files under one
    DIVERGENCES.md entry instead, wherever the pin is."""
    c, lock = lib.contract, lib.lock()
    fork = kc.anchor(c) if c["kind"] == "fork" else None
    if topic:
        if fork is None:
            raise StateError("--topic needs kind = \"fork\"")
        if topic not in {d["id"] for d in lib.divergences()}:
            raise StateError(f"{topic}: no such entry in DIVERGENCES.md")
        return {"upstreams": [_topic(lib, fork, topic, offline)]}
    ledger_ids = lib.ledger_ids()
    out = {"upstreams": []}
    for up in c["upstream"]:
        if up["kind"] != "git":
            continue
        repo = gitcache.open_upstream(up, lock, offline=offline, fetch=True)
        pin = gitcache.pinned(repo, lock, up["id"])
        head = repo.resolve(target) if target else repo.head()
        evidence = kdrift.Evidence(lib, repo, up, offline=offline) if up is fork else None
        out["upstreams"].append(scan_upstream(c, up, repo, pin, head, ledger_ids, evidence))
    return out


def _topic(lib: Lib, up: dict, topic: str, offline: bool) -> dict:
    """The upstream commits filed under one entry, oldest first, with
    evidence. A ledger line without ``sha``, or whose commit no longer
    touches a mapped path, is ``unresolved``."""
    c, lock = lib.contract, lib.lock()
    repo = gitcache.open_upstream(up, lock, offline=offline, fetch=True)
    base, head = gitcache.based(repo, lock, up["id"]), repo.head()
    specs = _mapped(c, up)
    commits, ids, unresolved = [], {}, []
    for rid, row in lib.ledger_current().items():
        if row.get("divergence") != topic or row.get("upstream") != up["id"]:
            continue
        found = repo.log(f"{row['sha']}^!", specs) if row.get("sha") and specs else []
        if not found:
            unresolved.append(rid)
            continue
        ids[found[0]["sha"]] = rid
        commits += found
    commits.sort(key=lambda commit: commit["date"])
    repo.maturity(base, head, commits, up.get("release_tags", "v*"))
    evidence = kdrift.Evidence(lib, repo, up, offline=offline)
    candidates = _candidates(c, up, commits, set(ids.values()))
    for candidate in candidates:
        candidate["id"], candidate["in_ledger"] = ids[candidate["sha"]], True  # the id it was filed under
        candidate.update(evidence.for_candidate(candidate))
    return {
        "id": up["id"], "git_dir": repo.path, "pin": gitcache.pinned(repo, lock, up["id"]), "head": head,
        "topic": topic, "candidates": candidates, "unresolved": unresolved,
    }


def bump(lib: Lib, uid: str, to: str | None, offline: bool = False, base: str | None = None) -> dict:
    """Move an upstream's pin. From the shadow stage on it is refused while
    a change between the old pin and the new one has no ledger line; before
    that the upstream itself still serves the application, nothing is
    ported, and the pin simply follows the installed version.

    A fork also has a ``base``: the upstream commit its tree started from.
    The first bump sets it to the pin; later only ``base`` moves it."""
    c, lock = lib.contract, lib.lock()
    up = kc.upstream(c, uid)
    if up is None:
        raise LockRefused(f"upstream \"{uid}\" is not in the Contract")
    if base and c["kind"] != "fork":
        raise LockRefused("--base is for kind = \"fork\"")
    entry = lock["upstream"].setdefault(uid, {"pin": "", "pin_tag": "", "pin_date": "", "synced_at": ""})
    if up["kind"] == "git":
        if not to:
            raise LockRefused(f"--to is required: {uid} is a git upstream")
        repo = gitcache.open_upstream(up, lock, offline=offline, fetch=True)
        sha = repo.resolve(to)
        if entry["pin"] and c["stage"] not in ("baseline", "oracle"):
            old = repo.resolve(entry["pin"])
            found = scan_upstream(c, up, repo, old, sha, lib.ledger_ids())  # no evidence: only ids are read
            missing = [x["id"] for x in found["candidates"] if not x["in_ledger"]]
            missing += [d["id"] for d in found["data"] if d["changed"] and not d["in_ledger"]]
            if missing:
                raise LockRefused(
                    f"{len(missing)} change(s) between the pin and {to} have no ledger line:\n" + "\n".join(missing)
                )
        entry.update(pin=sha, pin_tag=repo.tag_at(sha, up.get("release_tags", "v*")), pin_date=repo.commit_date(sha))
        if base:
            entry["base"] = repo.resolve(base)
        elif c["kind"] == "fork" and not entry.get("base"):
            entry["base"] = sha
        for d in up.get("data", []):
            row = next((x for x in lock["data"] if x.get("upstream") == uid and x.get("path") == d["upstream"]), None)
            if row is None:
                row = {"upstream": uid, "path": d["upstream"], "sha256": "", "commit": ""}
                lock["data"].append(row)
            row["local"] = d["local"]
            if os.path.exists(d["local"]):
                row["sha256"] = sha256_file(d["local"])
                with open(d["local"], "rb") as f:
                    same = repo.blob_id(sha, d["upstream"]) and f.read() == repo.read(sha, d["upstream"])
                if same:
                    row["commit"] = sha
    entry["synced_at"] = today()
    lib.write_lock(lock)
    return {"upstream": uid, **entry, "data": [x for x in lock["data"] if x.get("upstream") == uid]}

"""``knork tests status``: which upstream tests in scope are accounted for."""

from knork import contract as kc
from knork import drift as kdrift
from knork import gitcache
from knork import tools
from knork.state import Lib

# when a file's tests carry different statuses, the file counts as the first of these present
_RANK = ("ported", "skipped", "not_applicable")


def status(lib: Lib, offline: bool = False) -> dict:
    """A fork is read at its base, not its pin: the upstream tests it
    started with. One it still holds byte for byte is ``kept`` and needs no
    line; one it changed or dropped is untriaged until it has a reason.
    Tests the upstream added after the base are not listed."""
    c, lock = lib.contract, lib.lock()
    fork = c["kind"] == "fork"
    tiers = kc.capabilities(c)
    lister = kc.tool(c, "tests")  # prints the test ids of one upstream file, one per line
    whole: dict[tuple[str, str], str] = {}  # (upstream, file) -> status
    single: dict[tuple[str, str], dict[str, str]] = {}  # (upstream, file) -> {test: status}
    for row in lib.tests()[0]:
        path, sep, name = row["test"].partition("::")
        if sep:
            single.setdefault((row["upstream"], path), {})[name] = row["status"]
        else:
            whole[(row["upstream"], path)] = row["status"]

    out = {"capabilities": [], "untriaged": 0}
    for up in c["upstream"]:
        if up["kind"] != "git":
            continue
        used = [m for m in up.get("map", []) if tiers[m["capability"]] == "used"]
        if not used:
            continue
        repo = gitcache.open_upstream(up, lock, offline=offline)
        pin = gitcache.based(repo, lock, up["id"]) if fork else gitcache.pinned(repo, lock, up["id"])
        listed = {m["capability"]: repo.files(pin, m["tests"]) for m in used}
        # only files recorded test by test need reading
        repo.prefetch(sorted({
            oid for files in listed.values() for path, oid in files
            if (up["id"], path) in single and (up["id"], path) not in whole
        }))
        for m in used:
            counts = dict.fromkeys((*_RANK, *(("kept",) if fork else ()), "untriaged"), 0)
            ours = kdrift.local_blobs(".", m["tests"], kc.excludes(c, up["id"])) if fork else {}
            untriaged, partial = [], {}
            for path, oid in listed[m["capability"]]:
                key = (up["id"], path)
                if key in whole:
                    counts[whole[key]] += 1
                    continue
                recorded = single.get(key)
                if not recorded and ours.get(path) == oid:
                    counts["kept"] += 1
                    continue
                if not recorded:
                    counts["untriaged"] += 1
                    untriaged.append(path)
                    continue
                listed_ids = tools.run(lister, "[tools].tests", lib, args=(path,), input=repo.read(pin, path)) if lister else ""
                names = [line.strip() for line in listed_ids.splitlines() if line.strip()]
                lacking = [n for n in names if n not in recorded]
                if lacking:
                    counts["untriaged"] += 1
                    partial[path] = lacking
                else:
                    counts[next(s for s in _RANK if s in recorded.values())] += 1
            out["capabilities"].append({
                "capability": m["capability"], "upstream": up["id"], "files": len(listed[m["capability"]]),
                **counts, "untriaged_files": untriaged, "partial": partial,
            })
            out["untriaged"] += counts["untriaged"]
    return out

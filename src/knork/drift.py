"""A fork against the upstream tree it started from: ``knork drift`` (what
the fork has changed, computed, never registered by hand) and the evidence
``knork changes`` attaches to each upstream commit for a fork (does its
patch apply here, and does it touch what the fork changed)."""

import difflib
import hashlib
import os
import subprocess

from knork import contract as kc
from knork import gitcache
from knork import inventory as kinv
from knork.state import Lib, StateError


def local_blobs(root: str, globs: list[str], exclude: list[str]) -> dict[str, str]:
    """path -> git blob id of the files under ``root`` that match ``globs``
    and not ``exclude``. Inside a git work tree: tracked files and
    untracked ones git does not ignore."""
    if not globs:
        return {}
    listed = None
    if kinv.app_git(root, "rev-parse", "--is-inside-work-tree") == "true":
        listed = kinv.app_git(root, "ls-files", "-z", "--cached", "--others", "--exclude-standard")
    if listed is not None:
        paths = [p for p in listed.split("\0") if p]
    else:
        paths = []
        for base, dirs, files in os.walk(root):
            dirs[:] = sorted(d for d in dirs if d != ".git" and d not in kinv.SKIP_DIRS)
            paths += [os.path.relpath(os.path.join(base, f), root).replace(os.sep, "/") for f in sorted(files)]
    wanted, excluded = gitcache.matcher(globs), gitcache.matcher(exclude)
    out = {}
    for path in paths:
        if not wanted(path) or excluded(path):
            continue
        full = os.path.join(root, path)
        if os.path.islink(full):
            data = os.readlink(full).encode()
        elif os.path.isfile(full):
            with open(full, "rb") as f:
                data = f.read()
        else:
            continue  # in the index, deleted from the work tree
        out[path] = hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()
    return out


def _globs(c: dict, up: dict) -> list[str]:
    """Everything the Contract puts in scope: each map's paths and the
    library's own ``code`` and ``tests`` (a fork keeps the upstream's layout)."""
    found = {g for m in up.get("map", []) for g in m["code"] + m["tests"]}
    return sorted(found | set(c["code"]) | set(c["tests"]))


def _states(c: dict, up: dict, repo: gitcache.Repo, ref: str, root: str) -> tuple[dict[str, str], dict[str, str]]:
    """(path -> state, path -> upstream blob id) over the files in scope."""
    globs, exclude = _globs(c, up), kc.excludes(c, up["id"])
    excluded = gitcache.matcher(exclude)
    theirs = {path: oid for path, oid in repo.files(ref, globs) if not excluded(path)}
    ours = local_blobs(root, globs, exclude)
    states = {}
    for path in sorted(theirs.keys() | ours.keys()):
        if path not in ours:
            states[path] = "removed"
        elif path not in theirs:
            states[path] = "added"
        else:
            states[path] = "identical" if ours[path] == theirs[path] else "modified"
    return states, theirs


def _lines(theirs: bytes, ours: bytes) -> dict | None:
    """Lines the fork added and removed in one file; None for a binary one."""
    if b"\0" in theirs or b"\0" in ours:
        return None
    added = removed = 0
    ops = difflib.SequenceMatcher(None, theirs.splitlines(), ours.splitlines(), autojunk=False).get_opcodes()
    for tag, i1, i2, j1, j2 in ops:
        if tag in ("replace", "delete"):
            removed += i2 - i1
        if tag in ("replace", "insert"):
            added += j2 - j1
    return {"added": added, "removed": removed}


def _fork(lib: Lib, what: str) -> tuple[dict, dict]:
    c = lib.contract
    if c["kind"] != "fork":
        raise StateError(what)
    return c, kc.anchor(c)


def scan(lib: Lib, against: str | None = None, offline: bool = False, root: str = ".") -> dict:
    """``knork drift``: every file in scope that differs from the upstream
    at the base (or at ``against``). A file the fork renamed shows as
    ``removed`` plus ``added``."""
    c, up = _fork(lib, "drift compares a tree that started as the upstream's; it needs kind = \"fork\"")
    lock = lib.lock()
    repo = gitcache.open_upstream(up, lock, offline=offline)
    ref = repo.resolve(against) if against else gitcache.based(repo, lock, up["id"])
    states, theirs = _states(c, up, repo, ref, root)

    maps = [(m["capability"], gitcache.matcher(m["code"] + m["tests"])) for m in up.get("map", [])]
    entries = [(d["id"], gitcache.matcher(d["paths"])) for d in lib.divergences() if d["stance"] != "retired" and d["paths"]]
    per_cap: dict[str, dict] = {}
    for cap, _ in maps:
        per_cap.setdefault(cap, {"capability": cap, "identical": 0, "modified": 0, "removed": 0, "added": 0})
    counts = dict.fromkeys(("identical", "modified", "removed", "added"), 0)
    repo.prefetch(sorted({theirs[p] for p, s in states.items() if s == "modified"}))
    files = []
    for path, state in states.items():
        caps = sorted({cap for cap, match in maps if match(path)})
        counts[state] += 1
        for cap in caps:
            per_cap[cap][state] += 1
        if state == "identical":
            continue
        lines = None
        if state == "modified":
            try:
                with open(os.path.join(root, path), "rb") as f:
                    lines = _lines(repo.read(ref, path), f.read())
            except (gitcache.GitError, OSError):
                lines = None  # the blob is not in the cache (--offline), or the path is a link
        files.append({
            "path": path, "state": state, "capabilities": caps, "lines": lines,
            "divergences": [did for did, match in entries if match(path)],
        })
    head, dirty = kinv.repo_state(root, [f["path"] for f in files])
    return {
        "upstream": up["id"], "against": ref, "head": head, "dirty": dirty,
        "counts": counts, "files": files, "capabilities": list(per_cap.values()),
    }


class Evidence:
    """What the fork's tree says about an upstream commit: whether its
    patch applies, and whether it touches files the fork changed. "Applies
    cleanly" is not "works": nothing here runs a test."""

    def __init__(self, lib: Lib, repo: gitcache.Repo, up: dict, root: str = ".", offline: bool = False):
        c, lock = lib.contract, lib.lock()
        self.repo, self.root, self.offline = repo, root, offline
        states, _ = _states(c, up, repo, gitcache.based(repo, lock, up["id"]), root)
        self.changed = {path for path, state in states.items() if state in ("modified", "removed")}
        self.entries = [
            (d["id"], gitcache.matcher(d["paths"]))
            for d in lib.divergences() if d["stance"] != "retired" and d["paths"]
        ]
        self.topics = {rid: row.get("divergence") for rid, row in lib.ledger_current().items()}

    def _git(self, *args: str) -> subprocess.CompletedProcess:
        env = {**os.environ, **({"GIT_NO_LAZY_FETCH": "1"} if self.offline else {})}
        return subprocess.run(["git", "--git-dir", self.repo.path, *args], capture_output=True, env=env)

    def _prefetch(self, sha: str, files: list[str]):
        """The blobs on both sides of the commit, in one request."""
        raw = self._git("diff-tree", "-r", "--no-renames", "--no-abbrev", f"{sha}^", sha, "--", *files)
        if raw.returncode != 0:
            return
        oids = set()
        for line in raw.stdout.decode(errors="replace").splitlines():
            meta = line.split("\t", 1)[0].split()
            if len(meta) >= 4:
                oids.update(o for o in meta[2:4] if o.strip("0"))
        self.repo.prefetch(sorted(oids))

    def _applies(self, sha: str, path: str) -> str | None:
        """``present`` (the fork already holds the change), ``clean``,
        ``conflict``, or None when the patch could not be produced."""
        patch = self._git("diff", "--binary", "--full-index", "--no-renames", f"{sha}^", sha, "--", path)
        if patch.returncode != 0 or not patch.stdout.strip():
            return None
        for flags, verdict in ((("--reverse",), "present"), ((), "clean")):
            res = subprocess.run(
                ["git", "apply", "--check", *flags, "-"], cwd=self.root, input=patch.stdout, capture_output=True,
            )
            if res.returncode == 0:
                return verdict
        return "conflict"

    def for_candidate(self, candidate: dict) -> dict:
        files = candidate["files"]
        self._prefetch(candidate["sha"], files)
        per_file = {path: self._applies(candidate["sha"], path) for path in files}
        conflicts = [path for path, verdict in per_file.items() if verdict == "conflict"]
        if conflicts:
            applies = "conflict"
        elif None in per_file.values() or not per_file:
            applies = None
        else:
            applies = "present" if all(v == "present" for v in per_file.values()) else "clean"
        return {
            "applies": applies, "conflicts": conflicts,
            "overlaps": [path for path in files if path in self.changed],
            "divergences": [did for did, match in self.entries if any(match(path) for path in files)],
            "topic": self.topics.get(candidate["id"]),
        }

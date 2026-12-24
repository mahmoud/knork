"""``inventory.json``: what the application uses of each upstream. The
facts come from the command the Contract records (``[tools].inventory``),
written for the language being knorked; this module checks what that
command prints and stamps it with the application's commit."""

import os
import subprocess

SKIP_DIRS = {
    "node_modules", "site-packages", "__pycache__", "venv", "env", "dist", "build", "vendor",
}


def app_git(root: str, *args: str) -> str | None:
    """Stripped stdout of a git command run in the application's (or the
    fork's) own repository; None when it fails."""
    try:
        res = subprocess.run(["git", "-C", root, *args], capture_output=True, text=True)
    except OSError:
        return None
    return res.stdout.strip() if res.returncode == 0 else None


def repo_state(root: str, files: list[str]) -> tuple[str | None, bool | None]:
    """(HEAD sha, dirty) of the application repo that holds ``root``.
    ``dirty`` is about ``files`` only (paths under root): modified, staged
    or untracked. (None, None) outside a git repo or before a first commit."""
    head = app_git(root, "rev-parse", "--verify", "--quiet", "HEAD")
    if not head:
        return None, None
    changed = app_git(root, "status", "--porcelain", "--untracked-files=all", "--", *files) if files else ""
    return head, bool(changed)


def listed_files(inventory: dict) -> list[str]:
    return sorted({f for entry in inventory.get("upstreams", {}).values() for f in entry.get("files", [])})


def stale(inventory: dict) -> str | None:
    """Why this inventory no longer describes the application's HEAD, or
    None. Only an inventory that recorded a commit can be judged. Its paths
    are relative to the current directory, where the command ran."""
    recorded = inventory.get("commit")
    if not recorded:
        return None
    head, dirty = repo_state(".", listed_files(inventory))
    if head is None:
        return "there is no git repository here"
    if head != recorded:
        return f"it was taken at {recorded[:12]} and HEAD is {head[:12]}"
    if dirty:
        return "a file it lists has uncommitted changes; commit them first, since a cite is recorded against a commit"
    if inventory.get("dirty"):
        return "it was taken while a file it lists had uncommitted changes"
    return None


# --- what an inventory command prints ----------------------------------

_UPSTREAM_KEYS = ("files", "test_files", "symbols", "executed")
_SITE_KEYS = {"calls": ("path", "line", "args", "spread"), "refs": ("path", "line")}


def _strings(v) -> bool:
    return isinstance(v, list) and all(isinstance(item, str) for item in v)


def _whole(v) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def _is_file(path: str) -> bool:
    return not os.path.isabs(path) and os.path.isfile(path)


def check(out: dict, upstream_ids: set[str] | None) -> list[str]:
    """Problems in what an inventory command printed. Empty: it can be
    stored. Every path must be a file under the current directory and every
    site a line of a listed file, so an invented site never reaches
    ``inventory.json``."""
    problems: list[str] = []

    def bad(where: str, msg: str):
        problems.append(f"inventory: {where}: {msg}")

    def known(table: dict, where: str, allowed: tuple):
        for key in table:
            if key not in allowed:
                bad(where, f"unknown key '{key}'")

    ups = out.get("upstreams")
    if not isinstance(ups, dict):
        return ["inventory: 'upstreams' must be an object"]
    known(out, "top level", ("upstreams",))
    lengths: dict[str, int] = {}

    def length(path: str) -> int:
        if path not in lengths:
            with open(path, "rb") as f:
                lengths[path] = sum(1 for _ in f)
        return lengths[path]

    for uid, entry in ups.items():
        where = f"upstreams.{uid}"
        if upstream_ids is not None and uid not in upstream_ids:
            problems.append(f"inventory: upstream \"{uid}\" is not in the Contract")
        if not isinstance(entry, dict):
            bad("upstreams", f"'{uid}' must be an object")
            continue
        known(entry, where, _UPSTREAM_KEYS)
        files, symbols, tests = entry.get("files"), entry.get("symbols"), entry.get("test_files", [])
        if not _strings(files):
            bad(where, "'files' must be a list of strings")
            files = []
        if not isinstance(symbols, dict):
            bad(where, "'symbols' must be an object")
            symbols = {}
        if not _strings(tests):
            bad(where, "'test_files' must be a list of strings")
            tests = []
        listed = set(files)
        for path in files:
            if not _is_file(path):
                bad(f"{where}.files", f"{path} is not a file here")
        for path in tests:
            if path not in listed:
                bad(f"{where}.test_files", f"path {path} is not in 'files'")
        for name, sym in symbols.items():
            sw = f"{where}.symbols.{name}"
            if not isinstance(sym, dict):
                bad(f"{where}.symbols", f"'{name}' must be an object")
                continue
            known(sym, sw, tuple(_SITE_KEYS))
            for kind, allowed in _SITE_KEYS.items():
                sites = sym.get(kind, [])
                if not isinstance(sites, list):
                    bad(sw, f"'{kind}' must be a list")
                    continue
                for i, site in enumerate(sites):
                    w = f"{sw}.{kind}[{i}]"
                    if not isinstance(site, dict):
                        bad(sw, f"'{kind}[{i}]' must be an object")
                        continue
                    known(site, w, allowed)
                    path, line = site.get("path"), site.get("line")
                    if not isinstance(path, str):
                        bad(w, "'path' must be a string")
                    elif path not in listed:
                        bad(w, f"path {path} is not in 'files'")
                    if not _whole(line) or line < 1:
                        bad(w, "'line' must be an integer of 1 or more")
                    elif isinstance(path, str) and path in listed and _is_file(path) and line > length(path):
                        bad(w, f"line {line} is past the end of {path} ({length(path)} lines)")
                    if "args" in site and not _strings(site["args"]):
                        bad(w, "'args' must be a list of strings")
                    if "spread" in site and not isinstance(site["spread"], bool):
                        bad(w, "'spread' must be true or false")
        ex = entry.get("executed")
        if ex is None:
            continue
        if not isinstance(ex, dict):
            bad(where, "'executed' must be an object")
            continue
        known(ex, f"{where}.executed", ("files",))
        if not isinstance(ex.get("files"), dict):
            bad(f"{where}.executed", "'files' must be an object")
            continue
        for path, lines in ex["files"].items():
            if not _whole(lines) or lines < 1:
                bad(f"{where}.executed.files", f"{path}: must be a positive integer")
    return problems


def build(out: dict, cmd: str, previous: dict | None) -> dict:
    """``inventory.json`` from checked tool output: sorted, defaults filled
    in, stamped with the command and the application's commit. An upstream
    the tool gave no ``executed`` for keeps the last runtime pass."""
    doc = {"schema": 1, "commit": None, "dirty": None, "cmd": cmd, "upstreams": {}}
    kept = (previous or {}).get("upstreams", {})
    for uid, entry in out["upstreams"].items():
        symbols = {}
        for name in sorted(entry["symbols"]):
            sym = entry["symbols"][name]
            symbols[name] = {
                "calls": sorted(
                    ({"path": s["path"], "line": s["line"], "args": list(s.get("args", [])), "spread": s.get("spread", False)}
                     for s in sym.get("calls", [])),
                    key=lambda s: (s["path"], s["line"]),
                ),
                "refs": sorted(
                    ({"path": s["path"], "line": s["line"]} for s in sym.get("refs", [])),
                    key=lambda s: (s["path"], s["line"]),
                ),
            }
        ex = entry.get("executed")
        if ex is None:
            executed = (kept.get(uid) or {}).get("executed")
        else:
            files = dict(sorted(ex["files"].items()))
            executed = {"files": files, "file_count": len(files), "line_count": sum(files.values())}
        doc["upstreams"][uid] = {
            "files": sorted(entry["files"]), "test_files": sorted(entry.get("test_files", [])),
            "symbols": symbols, "executed": executed,
        }
    doc["commit"], doc["dirty"] = repo_state(".", listed_files(doc))
    return doc

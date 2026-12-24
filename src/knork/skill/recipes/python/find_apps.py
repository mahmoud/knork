#!/usr/bin/env python3
"""Find the applications on this machine that have a package installed.

    find_apps.py --package <ecosystem>:<name> [--home DIR]

For a library that is built on its own, before the coupling guard: the
guard judges one application at a time, and this finds them. It walks the
home directory, opens lockfiles (poetry.lock, uv.lock, package-lock.json)
and nothing else, and makes no network call. It prints a JSON list, one
object per lockfile that holds the package: `lock`, `version`, and
`co_dependents`, the other packages in it that require the package. A
poetry.lock does not say which optional extras the application asked for,
so the guard may name one more than this does. Standard library only;
needs `coupling.py` and `_pyscan.py` beside it."""

import argparse
import json
import os
import sys

from coupling import LOCKFILES, read_lock

DEPTH = 5
SKIP_DIRS = {
    "node_modules", "site-packages", "__pycache__", "venv", "env",
    "Library", "Applications", "Movies", "Music", "Pictures", "Videos",
}


def lockfiles(home: str, eco: str):
    """Every lockfile of the ecosystem up to ``DEPTH`` directories below
    ``home``. Hidden directories and linked git worktrees (their ``.git`` is
    a file) are left out: a worktree holds a copy of the same lockfile."""
    names = [name for name, lock_eco in LOCKFILES.items() if lock_eco == eco.lower()]
    for base, dirs, files in os.walk(home):
        if ".git" in files:
            dirs[:] = []
            continue
        deep = os.path.relpath(base, home).count(os.sep) + 1 if base != home else 0
        dirs[:] = [] if deep >= DEPTH else sorted(d for d in dirs if not d.startswith(".") and d not in SKIP_DIRS)
        for name in names:
            if name in files:
                yield os.path.join(base, name)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--package", required=True, metavar="ECOSYSTEM:NAME", help="e.g. PyPI:litellm, npm:react")
    ap.add_argument("--home", default="~", help="where to look; default: your home directory")
    args = ap.parse_args(argv)
    eco, _, name = args.package.partition(":")
    if eco.lower() not in LOCKFILES.values() or not name:
        sys.exit(f"--package is \"{args.package}\"; expected PyPI:<name> or npm:<name>")
    out = []
    for path in lockfiles(os.path.normpath(os.path.expanduser(args.home)), eco):
        try:
            version, dependents = read_lock(path, name, manifest=False)
        except (OSError, ValueError, KeyError) as e:
            print(f"{path}: skipped, not readable: {e}", file=sys.stderr)
            continue
        if version is not None:
            out.append({"lock": path, "version": version, "co_dependents": [d["name"] for d in dependents]})
    json.dump(out, sys.stdout, indent=2)
    sys.stdout.write("\n")


if __name__ == "__main__":
    main()

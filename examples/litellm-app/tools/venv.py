#!/usr/bin/env python3
"""Venv recipe: prints the command that runs Python in a clean venv,
creating or refreshing the venv first. For measures that need an
environment of their own: the upstream, the floor (only the runtime
dependencies the derived library needs), or a standalone library.

    venv.py [--python PY] [--env K=V ...] [REQ ...]
    venv.py [--python PY] [--env K=V ...] --project DIR [--watch PATH ...]

The first form holds only the REQs (no REQ: a bare venv). The second
installs DIR non-editable, and reinstalls it when a file under a watched
path (default: pyproject.toml and src, relative to DIR) is newer than the
last install. Use it as `--python "$(python3 venv.py litellm==1.113.3)"`.

Venvs live under $KNORK_CACHE, which knork sets for the commands it runs,
one per interpreter and requirement set. uv is used when it is on PATH,
else venv and pip. Installer output goes to stderr; stdout is one line:
`env K=V ... <venv>/bin/python` with --env, else `<venv>/bin/python`.
Standard library only."""

import argparse
import hashlib
import json
import os
import shlex
import shutil
import subprocess
import sys


def _run(cmd: list[str]):
    res = subprocess.run(cmd, stdout=sys.stderr)
    if res.returncode != 0:
        sys.exit(f"venv.py: {shlex.join(cmd)} exited {res.returncode}")


def _newest(paths: list[str]) -> float:
    newest = 0.0
    for path in paths:
        if os.path.isfile(path):
            newest = max(newest, os.path.getmtime(path))
        for root, _, files in os.walk(path):
            for name in files:
                try:
                    newest = max(newest, os.path.getmtime(os.path.join(root, name)))
                except OSError:
                    pass
    return newest


def main(argv=None):
    ap = argparse.ArgumentParser(prog="venv.py", description="Print the command that runs Python in a clean venv.")
    ap.add_argument("--python", default=sys.executable, help="the interpreter the venv is made from (default: this one)")
    ap.add_argument("--env", action="append", default=[], metavar="K=V", help="an environment variable for the command")
    ap.add_argument("--project", metavar="DIR", help="install this directory (non-editable) instead of REQs")
    ap.add_argument("--watch", action="append", metavar="PATH",
                    help="with --project: reinstall when a file under PATH (relative to DIR) changes")
    ap.add_argument("reqs", nargs="*", metavar="REQ", help="requirements to install")
    args = ap.parse_args(argv)
    if args.project and args.reqs:
        ap.error("pass REQs or --project, not both")
    if args.watch and not args.project:
        ap.error("--watch needs --project")
    for kv in args.env:
        if "=" not in kv:
            ap.error(f"--env {kv}: expected K=V")

    cache = os.environ.get("KNORK_CACHE")
    if not cache:
        print(
            "venv.py: KNORK_CACHE is not set; knork sets it for recorded commands. "
            "By hand: KNORK_CACHE=.knork/<name>/.cache python3 venv.py …",
            file=sys.stderr,
        )
        sys.exit(2)

    project = os.path.abspath(args.project) if args.project else None
    key = json.dumps([args.python, project or sorted(args.reqs)])
    venv = os.path.join(os.path.abspath(cache), "venv-" + hashlib.sha1(key.encode()).hexdigest()[:12])
    python = os.path.join(venv, "bin", "python")
    stamp = os.path.join(venv, ".stamp")

    # a venv whose last install did not finish has no stamp, so it is rebuilt
    stale = not os.path.exists(python) or not os.path.exists(stamp)
    if not stale and project:
        watched = [os.path.join(project, p) for p in (args.watch or ["pyproject.toml", "src"])]
        stale = _newest(watched) > os.path.getmtime(stamp)

    if stale:
        uv = shutil.which("uv")
        if uv:
            _run([uv, "venv", "--quiet", "--clear", "--python", args.python, venv])
            install = [uv, "pip", "install", "--python", python, "--compile-bytecode"]
        else:
            shutil.rmtree(venv, ignore_errors=True)
            _run([args.python, "-m", "venv", venv])
            install = [python, "-m", "pip", "install"]
        targets = [project] if project else args.reqs
        if targets:
            _run([*install, *targets])
        with open(stamp, "w"):
            pass

    print(shlex.join(["env", *args.env, python]) if args.env else shlex.quote(python))


if __name__ == "__main__":
    main()

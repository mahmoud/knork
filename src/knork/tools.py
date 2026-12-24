"""Running the commands a Contract records (``[tools]``, ``[[measure]]``).
This is the one place such a command is run: knork checks what a tool
prints and never reads its code."""

import json
import os
import shlex
import subprocess
import tempfile

from knork.state import Lib


class ToolError(Exception):
    """A recorded command failed, or printed something other than what was asked."""


def run(cmd: str, what: str, lib: Lib | None = None, args: tuple[str, ...] = (), input: bytes | None = None) -> str:
    """Stdout of ``cmd`` (plus quoted ``args``), run by the shell from the
    current directory. The command gets ``KNORK_CACHE``, a scratch directory
    that exists, and, with ``lib``, ``KNORK_DIR``. Its stdin is ``input``,
    or empty: a tool never reads knork's own stdin."""
    env = dict(os.environ)
    if lib is not None:
        env["KNORK_DIR"] = os.path.abspath(lib.path)
        env["KNORK_CACHE"] = os.path.join(env["KNORK_DIR"], ".cache")
    else:
        env["KNORK_CACHE"] = os.path.join(tempfile.gettempdir(), "knork-cache")
    os.makedirs(env["KNORK_CACHE"], exist_ok=True)
    line = " ".join([cmd, *map(shlex.quote, args)])
    stdin = {"input": input} if input is not None else {"stdin": subprocess.DEVNULL}
    res = subprocess.run(line, shell=True, env=env, capture_output=True, **stdin)
    if res.returncode != 0:
        stderr = res.stderr.decode("utf-8", errors="replace")
        raise ToolError(f"{what} failed (exit {res.returncode}): `{cmd}`\n{stderr[-2000:]}")
    return res.stdout.decode("utf-8", errors="replace")


def run_json(cmd: str, what: str, lib: Lib | None = None) -> dict:
    """The one JSON object the command prints."""
    try:
        doc = json.loads(run(cmd, what, lib))
    except ValueError:
        doc = None
    if not isinstance(doc, dict):
        raise ToolError(f"{what}: `{cmd}` did not print one JSON object")
    return doc


def run_number(cmd: str, what: str, lib: Lib | None = None) -> float:
    """The number on the last non-blank line the command prints."""
    lines = [line for line in run(cmd, what, lib).splitlines() if line.strip()]
    try:
        return float(lines[-1])
    except (IndexError, ValueError):
        raise ToolError(f"{what}: the last line `{cmd}` printed is not a number") from None

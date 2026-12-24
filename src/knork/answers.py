"""Canned answers: a TOML file that lets a whole run ask nothing. It is a
development and test path (``KNORK_ANSWERS=<file>``, or a file named in the
request). The file says who is answering, gives a partial Contract whose
present keys are the answers to the interview's questions, a few interview
switches, and stances by entry id. This module checks the file's shape; the
skill (``reference/answers.md``) says how a run uses it."""

import re
import tomllib

from knork import contract as kc

TOP_KEYS = ("who", "unanswered", "interview", "contract", "stance")
UNANSWERED = ("propose", "stop")
# later: leave the entry undecided
STANCES = ("keep", "take", "later")
_INTERVIEW_BOOLS = ("go", "confirm_divergences")
_INTERVIEW_STRINGS = ("override_stop", "scratch")
_ENTRY_ID = re.compile(r"^D\d+$")


def check(doc: dict) -> list[str]:
    """Problems in a parsed answers file. Empty: a run can use it. Values
    inside ``[contract]`` are not judged here: ``knork validate`` does that
    once the scope doc is written."""
    p = []
    for key in doc:
        if key not in TOP_KEYS:
            p.append(f"unknown key '{key}'")
    if not isinstance(doc.get("who"), str) or not doc["who"].strip():
        p.append("'who' is required: the person these answers are from")
    unanswered = doc.get("unanswered", "propose")
    if unanswered not in UNANSWERED:
        p.append(f"'unanswered' is \"{unanswered}\"; allowed: {', '.join(UNANSWERED)}")

    tables = {}
    for key in ("interview", "contract", "stance"):
        tables[key] = doc.get(key, {})
        if not isinstance(tables[key], dict):
            p.append(f"'{key}' must be a table ([{key}])")
            tables[key] = {}
    for key, value in tables["interview"].items():
        if key in _INTERVIEW_BOOLS:
            if not isinstance(value, bool):
                p.append(f"[interview]: '{key}' must be true or false")
        elif key in _INTERVIEW_STRINGS:
            if not isinstance(value, str):
                p.append(f"[interview]: '{key}' must be a string")
        elif key == "ways_out":  # co-dependent -> what to do about it
            if not isinstance(value, dict):
                p.append(f"[interview]: '{key}' must be a table ([interview.{key}])")
                continue
            for package, way in value.items():
                if way not in kc.WAYS_OUT:
                    p.append(f"[interview.{key}]: {package} is \"{way}\"; allowed: {', '.join(kc.WAYS_OUT)}")
        else:
            p.append(f"[interview]: unknown key '{key}'")
    for key in tables["contract"]:
        if key not in kc.TOP_KEYS:
            p.append(f"[contract]: unknown key '{key}'")
    for entry, stance in tables["stance"].items():
        if not _ENTRY_ID.match(entry):
            p.append(f"[stance]: '{entry}' is not an entry id (D<n>)")
        elif stance not in STANCES:
            p.append(f"[stance]: {entry} is \"{stance}\"; allowed: {', '.join(STANCES)}")
    return [f"answers: {msg}" for msg in p]


def load(path: str) -> tuple[dict | None, list[str]]:
    """(answers, problems). The answers are None when the file is missing
    or is not TOML."""
    try:
        with open(path, "rb") as f:
            doc = tomllib.load(f)
    except FileNotFoundError:
        return None, [f"answers: {path}: no such file"]
    except tomllib.TOMLDecodeError as e:
        return None, [f"answers: not valid TOML: {e}"]
    return doc, check(doc)

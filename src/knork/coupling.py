"""The coupling guard: is this upstream a library the application calls,
or an ecosystem the application lives in? The facts come from a command
written for the ecosystem being knorked; this module checks them and gives
the verdict. A co-dependent (another installed package that requires the
upstream) keeps the upstream installed after the knork, so it stops
everything until the Contract records a way out for it."""

import re

EXIT = {"go": 0, "caution": 10, "stop": 20}
INVERSION_STOP = 10
IMPORTERS_CAUTION = 10

_REQUIRED = ("package", "co_dependents", "importers")
# optional key -> the value an absent one takes
_DEFAULTS = {
    "version": None, "test_importers": [], "inversion": None, "inversion_sites": [],
    "type_leak": None, "dependents_global": None, "lock": None,
}
# the same, for the optional keys of one co-dependent
_CO_DEFAULTS = {
    "plugin_like": False, "version": None, "requires": None, "via": [], "importers": None,
    "latest": None, "free_since": None,
}
_PACKAGE = re.compile(r"^[^:\s]+:\S+$")


class CouplingError(Exception):
    """The coupling facts are not in the shape knork judges."""


def _strings(v) -> bool:
    return isinstance(v, list) and all(isinstance(item, str) for item in v)


def _whole(v) -> bool:
    return isinstance(v, int) and not isinstance(v, bool) and v >= 0


def check_facts(facts) -> list[str]:
    """Problems in coupling facts. Empty: they can be judged."""
    if not isinstance(facts, dict):
        return ["coupling facts: must be one JSON object"]
    p = []
    for key in facts:
        if key not in _REQUIRED and key not in _DEFAULTS:
            p.append(f"unknown key '{key}'")
    for key in _REQUIRED:
        if key not in facts:
            p.append(f"missing required key '{key}'")
    f = {**_DEFAULTS, **facts}
    if "package" in f and not (isinstance(f["package"], str) and _PACKAGE.match(f["package"])):
        p.append("'package' must be <ecosystem>:<name>, e.g. npm:uqr")
    for key in ("version", "lock"):
        if f[key] is not None and not isinstance(f[key], str):
            p.append(f"'{key}' must be a string or null")
    co = f.get("co_dependents", [])
    if not isinstance(co, list):
        p.append("'co_dependents' must be a list")
    else:
        for i, d in enumerate(co):
            p += [f"co_dependents[{i}]: {msg}" for msg in _check_co_dependent(d)]
    for key in ("importers", "test_importers"):
        if key in f and not _strings(f[key]):
            p.append(f"'{key}' must be a list of strings")
    if f["inversion"] is not None and not _whole(f["inversion"]):
        p.append("'inversion' must be an integer of 0 or more, or null")
    if not isinstance(f["inversion_sites"], list) or not all(isinstance(s, dict) for s in f["inversion_sites"]):
        p.append("'inversion_sites' must be a list of objects")
    if f["type_leak"] is not None and not _strings(f["type_leak"]):
        p.append("'type_leak' must be a list of strings or null")
    if f["dependents_global"] is not None and not _whole(f["dependents_global"]):
        p.append("'dependents_global' must be an integer of 0 or more, or null")
    return [f"coupling facts: {msg}" for msg in p]


def _check_co_dependent(d) -> list[str]:
    if not isinstance(d, dict) or not isinstance(d.get("name"), str):
        return ["must be an object with a 'name'"]
    p = [f"unknown key '{key}'" for key in d if key != "name" and key not in _CO_DEFAULTS]
    f = {**_CO_DEFAULTS, **d}
    if not isinstance(f["plugin_like"], bool):
        p.append("'plugin_like' must be true or false")
    for key in ("version", "requires", "latest", "free_since"):
        if f[key] is not None and not isinstance(f[key], str):
            p.append(f"'{key}' must be a string or null")
    if not _strings(f["via"]):
        p.append("'via' must be a list of strings")
    if f["importers"] is not None and not _strings(f["importers"]):
        p.append("'importers' must be a list of strings or null")
    if f["free_since"] is not None and f["latest"] is None:
        p.append("'free_since' needs 'latest', the newest release looked at")
    return p


def upgrade(d: dict) -> str:
    """Would upgrading this co-dependent free the upstream?"""
    if d["latest"] is None:
        return "unknown"
    return "available" if d["free_since"] is not None else "none"


def judge(facts: dict, decisions: list[dict] = ()) -> dict:
    """The facts with defaults filled in, plus ``verdict``, ``fired``, the
    co-dependents without a decision (``undecided``) and those a release
    without the upstream exists for (``freed``). ``decisions`` are the
    Contract's ``[[co_dependent]]`` tables."""
    problems = check_facts(facts)
    if problems:
        raise CouplingError("\n".join(problems))
    out = {
        "package": facts["package"],
        "version": facts.get("version"),
        "co_dependents": [{"name": d["name"], **_CO_DEFAULTS, **d} for d in facts["co_dependents"]],
        "importers": facts["importers"],
        **{key: facts.get(key, default) for key, default in _DEFAULTS.items() if key != "version"},
    }
    for d in out["co_dependents"]:
        d["upgrade"] = upgrade(d)
    decided = {d["name"] for d in decisions}
    out["undecided"] = [d["name"] for d in out["co_dependents"] if d["name"] not in decided]
    out["freed"] = [d["name"] for d in out["co_dependents"] if d["upgrade"] == "available"]
    out["verdict"], out["fired"] = verdict(out)
    return out


def verdict(s: dict) -> tuple[str, list[str]]:
    """First match wins: stop, caution, go. A co-dependent whose way out is
    decided is a caution: the stop was for the decision."""
    inversion = s["inversion"] or 0
    fired = []
    if s["undecided"]:
        fired.append("co_dependents")
    if inversion >= INVERSION_STOP:
        fired.append("inversion")
    if fired:
        return "stop", fired
    if s["co_dependents"]:
        fired.append("co_dependents")
    if len(s["importers"]) > IMPORTERS_CAUTION:
        fired.append("importers")
    if inversion:
        fired.append("inversion")
    if s["type_leak"]:
        fired.append("type_leak")
    return ("caution" if fired else "go"), fired

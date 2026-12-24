"""The Contract: the one fenced ``toml`` block under ``## Contract`` in
SCOPE.md. Parsing, the schema check, and the resolved policy table."""

import re
import tomllib

HEADINGS = (
    "Summary",
    "Tradeoff",
    "Inventory",
    "Surface and exclusions",
    "References",
    "Verification and divergences",
    "Adoption policy",
    "Risk record",
    "Publication",
    "Amendments",
    "Contract",
)
# generated block name -> the heading it lives under
BLOCKS = {"tradeoff": "Tradeoff", "inventory": "Inventory"}

# fork: the directory lives in a fork of the anchor upstream, whose whole tree it carries
KINDS = ("replace", "synthetic", "fork")
STAGES = ("baseline", "oracle", "shadow", "cutover", "detached")
DISTRIBUTIONS = ("internal", "shipped", "published")
REASONS = ("size", "speed", "security", "control", "license", "language", "api-fit", "abandoned")
EXIT_KINDS = ("rejoin", "detach")
TIERS = ("used", "reserved")
ROLES = ("anchor", "inspiration", "spec", "data", "oracle")
UPSTREAM_KINDS = ("git", "docs")
TRANSFORMS = ("mirror", "adapt", "reimagine")
LEVELS = ("wire", "api", "behavior")
ORACLES = ("ported-tests", "differential", "cassettes")
PRESETS = ("conservative", "balanced", "eager", "watch")
# digest: file the change under a topic in DIVERGENCES.md; no code, no brief
ACTIONS = ("auto", "pr", "brief", "digest", "ignore")
SCHEDULES = ("daily", "weekly", "monthly", "manual")
CLASSES = ("security", "bugfix", "data", "perf", "deprecation", "feature", "breaking", "internal")
# the commands that produce evidence, recorded in [tools]; knork runs them and checks what they print
TOOLS = ("inventory", "coupling", "tests")
# what to do about another installed package that requires the upstream; accept: it keeps the upstream installed
WAYS_OUT = ("upgrade", "knork", "drop", "accept")

# class -> (action, soak_days, min_releases) per preset
PRESET_TABLE = {
    "conservative": {
        "security": ("pr", 0, 0),
        "bugfix": ("pr", 14, 0),
        "data": ("pr", 7, 0),
        "perf": ("brief", 30, 0),
        "deprecation": ("brief", 0, 0),
        "feature": ("brief", 90, 3),
        "breaking": ("brief", 0, 0),
        "internal": ("ignore", 0, 0),
    },
    "balanced": {
        "security": ("pr", 0, 0),
        "bugfix": ("auto", 7, 0),
        "data": ("auto", 3, 0),
        "perf": ("pr", 14, 0),
        "deprecation": ("brief", 0, 0),
        "feature": ("brief", 30, 2),
        "breaking": ("brief", 0, 0),
        "internal": ("ignore", 0, 0),
    },
    "eager": {
        "security": ("auto", 0, 0),
        "bugfix": ("auto", 3, 0),
        "data": ("auto", 1, 0),
        "perf": ("auto", 7, 0),
        "deprecation": ("pr", 0, 0),
        "feature": ("pr", 14, 1),
        "breaking": ("brief", 0, 0),
        "internal": ("ignore", 0, 0),
    },
    # nothing is ported unasked; security still stops for review
    "watch": {
        "security": ("pr", 0, 0),
        "bugfix": ("digest", 0, 0),
        "data": ("digest", 0, 0),
        "perf": ("digest", 0, 0),
        "deprecation": ("digest", 0, 0),
        "feature": ("digest", 0, 0),
        "breaking": ("digest", 0, 0),
        "internal": ("ignore", 0, 0),
    },
}

_FENCE = re.compile(r"^(```+|~~~+)[ \t]*([^\n`]*)\n(.*?)^\1[ \t]*$", re.M | re.S)
DATED = re.compile(r"^\d{4}-\d{2}-\d{2} \S")
_MEASURE_NAME = re.compile(r"^[a-z][a-z0-9_]*$")


def strip_fences(text: str) -> str:
    """The text with every fenced block blanked, line count kept, so a
    ``#`` comment inside the Contract is never read as a heading."""
    return _FENCE.sub(lambda m: "\n" * m.group(0).count("\n"), text)


def contract_block(scope_text: str) -> tuple[str | None, list[str]]:
    """The body of the single ``toml`` block after ``## Contract``."""
    m = re.search(r"^## Contract[ \t]*$", strip_fences(scope_text), re.M)
    if not m:
        return None, ["SCOPE.md: no '## Contract' heading"]
    blocks = [b for b in _FENCE.finditer(scope_text, m.end()) if b.group(2).strip() == "toml"]
    if len(blocks) != 1:
        return None, [f"SCOPE.md: '## Contract' must hold exactly one ```toml block, found {len(blocks)}"]
    return blocks[0].group(3), []


class _Check:
    """Collects problems while walking the parsed block."""

    def __init__(self, source: str = "Contract"):
        self.source = source
        self.problems: list[str] = []

    def bad(self, where: str, msg: str):
        self.problems.append(f"{self.source}: {where}: {msg}")

    def keys(self, table: dict, where: str, required: tuple, optional: tuple = ()):
        for k in required:
            if k not in table:
                self.bad(where, f"missing required key '{k}'")
        for k in table:
            if k not in required and k not in optional:
                self.bad(where, f"unknown key '{k}'")

    def typed(self, table: dict, key: str, where: str, kind, nonempty=False):
        if key not in table:
            return None
        v = table[key]
        ok = isinstance(v, kind) and not (isinstance(v, bool) and kind is not bool and bool not in _astuple(kind))
        if not ok:
            self.bad(where, f"'{key}' must be {_name(kind)}")
            return None
        if nonempty and not v:
            self.bad(where, f"'{key}' must not be empty")
        return v

    def enum(self, table: dict, key: str, where: str, allowed: tuple):
        v = self.typed(table, key, where, str)
        if v is not None and v not in allowed:
            self.bad(where, f"'{key}' is \"{v}\"; allowed: {', '.join(allowed)}")
        return v

    def strlist(self, table: dict, key: str, where: str, allowed: tuple | None = None, nonempty=False):
        v = self.typed(table, key, where, list)
        if v is None:
            return None
        if nonempty and not v:
            self.bad(where, f"'{key}' needs at least one entry")
        for item in v:
            if not isinstance(item, str):
                self.bad(where, f"'{key}' entries must be strings")
            elif allowed is not None and item not in allowed:
                self.bad(where, f"'{key}' has \"{item}\"; allowed: {', '.join(allowed)}")
        return v

    def tables(self, table: dict, key: str, where: str) -> list[dict]:
        v = table.get(key, [])
        if not isinstance(v, list) or not all(isinstance(t, dict) for t in v):
            self.bad(where, f"'{key}' must be an array of tables ([[{key}]])")
            return []
        return v

    def table(self, table: dict, key: str, where: str) -> dict:
        v = table.get(key, {})
        if not isinstance(v, dict):
            self.bad(where, f"'{key}' must be a table ([{key}])")
            return {}
        return v


def _astuple(kind):
    return kind if isinstance(kind, tuple) else (kind,)


def _name(kind) -> str:
    names = {str: "a string", int: "an integer", float: "a number", bool: "true or false", list: "an array", dict: "a table"}
    return " or ".join(names[k] for k in _astuple(kind))


_TOP_REQUIRED = (
    "schema", "name", "kind", "stage", "distribution", "code", "tests", "check",
    "motive", "exit", "capability", "upstream", "verify", "policy", "cadence",
)
_TOP_OPTIONAL = ("target", "exclude", "meta", "tools", "measure", "co_dependent")
TOP_KEYS = _TOP_REQUIRED + _TOP_OPTIONAL


def check_measures(tables: list, kind: str | None, k: _Check) -> set[str]:
    """Checks ``[[measure]]`` tables and returns the names they declare. A
    measure is one or two commands whose last stdout line is a number;
    lower is better."""
    names: set[str] = set()
    for i, m in enumerate(tables):
        w = f"[[measure]] #{i + 1}"
        name = k.typed(m, "name", w, str, nonempty=True)
        if name:
            w = f"[[measure]] {name}"
            if not _MEASURE_NAME.match(name):
                k.bad(w, "'name' must be lowercase letters, digits and underscores, starting with a letter")
            if name in names:
                k.bad(w, "declared twice")
            names.add(name)
        k.keys(m, w, ("name",), ("unit", "motives", "upstream", "derived"))
        k.typed(m, "unit", w, str, nonempty=True)
        k.strlist(m, "motives", w, REASONS)
        k.typed(m, "upstream", w, str, nonempty=True)
        k.typed(m, "derived", w, str, nonempty=True)
        if "upstream" not in m and "derived" not in m:
            k.bad(w, "needs 'upstream' or 'derived'")
        if kind == "fork" and "upstream" in m:
            k.bad(w, "a fork has no upstream measurement; remove 'upstream'")
    return names


def load_measures(text: str, source: str) -> tuple[list[dict], list[str]]:
    """(the ``[[measure]]`` tables of a TOML document, problems): measures
    declared before there is a Contract to hold them."""
    try:
        doc = tomllib.loads(text)
    except tomllib.TOMLDecodeError as e:
        return [], [f"{source}: not valid TOML: {e}"]
    k = _Check(source)
    k.keys(doc, "top level", ("measure",))
    tables = k.tables(doc, "measure", "top level")
    check_measures(tables, None, k)
    return tables, k.problems


def check(c: dict) -> list[str]:
    """Problems in a parsed Contract block against the schema. Empty: valid."""
    k = _Check()
    k.keys(c, "top level", _TOP_REQUIRED, _TOP_OPTIONAL)
    if "schema" in c and c["schema"] != 1:
        k.bad("top level", f"'schema' is {c['schema']!r}; this knork reads schema 1")
    k.typed(c, "name", "top level", str, nonempty=True)
    k.enum(c, "kind", "top level", KINDS)
    k.enum(c, "stage", "top level", STAGES)
    k.enum(c, "distribution", "top level", DISTRIBUTIONS)
    k.strlist(c, "code", "top level", nonempty=True)
    k.strlist(c, "tests", "top level")
    k.typed(c, "check", "top level", str, nonempty=True)

    tools = k.table(c, "tools", "top level")
    if "tools" in c:
        k.keys(tools, "[tools]", (), TOOLS)
        for key in TOOLS:
            k.typed(tools, key, "[tools]", str, nonempty=True)
    if c.get("kind") == "replace":
        if "inventory" not in tools:
            k.bad(
                "[tools]",
                "kind = \"replace\" needs 'inventory': the command that prints what the application uses of the upstream",
            )
    elif "kind" in c:
        if "inventory" in tools:
            k.bad("[tools]", "'inventory' is for kind = \"replace\"")
        if "coupling" in tools and c["kind"] == "fork":
            k.bad("[tools]", "'coupling' is for kind = \"replace\" or \"synthetic\"")

    decided: set[str] = set()
    for i, d in enumerate(k.tables(c, "co_dependent", "top level")):
        w = f"[[co_dependent]] #{i + 1}"
        name = k.typed(d, "name", w, str, nonempty=True)
        if name:
            w = f"[[co_dependent]] {name}"
            if name in decided:
                k.bad(w, "declared twice")
            decided.add(name)
        k.keys(d, w, ("name", "way_out", "decided"), ("note",))
        k.enum(d, "way_out", w, WAYS_OUT)
        when = k.typed(d, "decided", w, str)
        if when is not None and not DATED.match(when):
            k.bad(w, "'decided' must be \"YYYY-MM-DD <who>\"")
        k.typed(d, "note", w, str)
    if "co_dependent" in c and c.get("kind") == "fork":
        k.bad("[[co_dependent]]", "is for kind = \"replace\" or \"synthetic\": a fork replaces no installed package")

    motive = k.table(c, "motive", "top level")
    if "motive" in c:
        k.keys(motive, "[motive]", ("reasons", "note"))
        k.strlist(motive, "reasons", "[motive]", REASONS, nonempty=True)
        k.typed(motive, "note", "[motive]", str, nonempty=True)

    measures = check_measures(k.tables(c, "measure", "top level"), c.get("kind"), k)
    for i, t in enumerate(k.tables(c, "target", "top level")):
        w = f"[[target]] #{i + 1}"
        k.keys(t, w, ("metric", "max_ratio"))
        metric = k.typed(t, "metric", w, str, nonempty=True)
        if metric and metric not in measures:
            k.bad(w, f"metric \"{metric}\" is not a declared [[measure]]")
        r = k.typed(t, "max_ratio", w, (int, float))
        if r is not None and r <= 0:
            k.bad(w, "'max_ratio' must be above 0")

    exits = k.tables(c, "exit", "top level")
    for i, e in enumerate(exits):
        w = f"[[exit]] #{i + 1}"
        k.keys(e, w, ("kind", "when"), ("probe",))
        k.enum(e, "kind", w, EXIT_KINDS)
        k.typed(e, "when", w, str, nonempty=True)
        k.typed(e, "probe", w, str)
    if "exit" in c:
        for kind in EXIT_KINDS:
            if not any(e.get("kind") == kind for e in exits):
                k.bad("[[exit]]", f"needs at least one entry with kind = \"{kind}\"")

    caps = k.tables(c, "capability", "top level")
    names: dict[str, str] = {}
    for i, cap in enumerate(caps):
        w = f"[[capability]] #{i + 1}"
        k.keys(cap, w, ("name", "tier"), ("why",))
        name = k.typed(cap, "name", w, str, nonempty=True)
        tier = k.enum(cap, "tier", w, TIERS)
        k.typed(cap, "why", w, str)
        if name:
            w = f"[[capability]] {name}"
            if name in names:
                k.bad(w, "declared twice")
            names[name] = tier or ""
            if tier == "reserved" and not cap.get("why"):
                k.bad(w, "a reserved capability needs 'why' (the expected use)")
    if "capability" in c and "used" not in names.values():
        k.bad("[[capability]]", "needs at least one entry with tier = \"used\"")

    ups = k.tables(c, "upstream", "top level")
    ids: set[str] = set()
    if "upstream" in c and not ups:
        k.bad("[[upstream]]", "needs at least one entry")
    for i, u in enumerate(ups):
        w = f"[[upstream]] #{i + 1}"
        uid = k.typed(u, "id", w, str, nonempty=True)
        if uid:
            w = f"[[upstream]] {uid}"
            if uid in ids:
                k.bad(w, "declared twice")
            ids.add(uid)
        k.keys(
            u, w,
            ("id", "roles", "kind", "url", "license", "precedence"),
            ("package", "release_tags", "map", "data"),
        )
        roles = k.strlist(u, "roles", w, ROLES, nonempty=True) or []
        kind = k.enum(u, "kind", w, UPSTREAM_KINDS)
        k.typed(u, "url", w, str, nonempty=True)
        k.typed(u, "license", w, str, nonempty=True)
        k.typed(u, "precedence", w, int)
        k.typed(u, "release_tags", w, str, nonempty=True)
        pkg = k.typed(u, "package", w, str, nonempty=True)
        if pkg and ":" not in pkg:
            k.bad(w, f"'package' is \"{pkg}\"; expected <ecosystem>:<name>, e.g. PyPI:litellm")
        maps = k.tables(u, "map", w)
        for j, m in enumerate(maps):
            mw = f"{w} [[upstream.map]] #{j + 1}"
            k.keys(m, mw, ("capability", "code", "tests", "local", "transform"))
            cap = k.typed(m, "capability", mw, str, nonempty=True)
            if cap and "capability" in c and cap not in names:
                k.bad(mw, f"capability \"{cap}\" is not declared in [[capability]]")
            k.strlist(m, "code", mw, nonempty=True)
            k.strlist(m, "tests", mw)
            k.strlist(m, "local", mw)
            k.enum(m, "transform", mw, TRANSFORMS)
        if maps and kind == "docs":
            k.bad(w, "a docs upstream has no files to map; remove [[upstream.map]]")
        data = k.tables(u, "data", w)
        for j, d in enumerate(data):
            dw = f"{w} [[upstream.data]] #{j + 1}"
            k.keys(d, dw, ("upstream", "local", "validate"))
            for key in ("upstream", "local", "validate"):
                k.typed(d, key, dw, str, nonempty=True)
        if "data" in roles and not data:
            k.bad(w, "roles has \"data\" but there is no [[upstream.data]]")
    if c.get("kind") == "fork":
        if "stage" in c and c["stage"] != "detached":
            k.bad("top level", "a fork is born at the last stage; set stage = \"detached\"")
        if "upstream" in c and anchor(c) is None:
            k.bad(
                "[[upstream]]",
                "a fork needs one git upstream with the role \"anchor\": the repository it was forked from",
            )

    for i, x in enumerate(k.tables(c, "exclude", "top level")):
        w = f"[[exclude]] #{i + 1}"
        k.keys(x, w, ("area", "upstream", "paths", "why"))
        k.typed(x, "area", w, str, nonempty=True)
        up = k.typed(x, "upstream", w, str, nonempty=True)
        if up and "upstream" in c and up not in ids:
            k.bad(w, f"upstream \"{up}\" is not declared in [[upstream]]")
        k.strlist(x, "paths", w, nonempty=True)
        k.typed(x, "why", w, str, nonempty=True)

    verify = k.table(c, "verify", "top level")
    if "verify" in c:
        k.keys(verify, "[verify]", ("level", "oracle", "oracle_isolated"))
        k.enum(verify, "level", "[verify]", LEVELS)
        k.strlist(verify, "oracle", "[verify]", ORACLES, nonempty=True)
        k.typed(verify, "oracle_isolated", "[verify]", bool)

    policy = k.table(c, "policy", "top level")
    if "policy" in c:
        k.keys(policy, "[policy]", ("preset", "limits"), CLASSES)
        k.enum(policy, "preset", "[policy]", PRESETS)
        for cls in CLASSES:
            if cls not in policy:
                continue
            o = k.table(policy, cls, "[policy]")
            w = f"[policy.{cls}]"
            k.keys(o, w, (), ("action", "soak_days", "min_releases"))
            k.enum(o, "action", w, ACTIONS)
            for key in ("soak_days", "min_releases"):
                n = k.typed(o, key, w, int)
                if n is not None and n < 0:
                    k.bad(w, f"'{key}' must be 0 or more")
        limits = k.table(policy, "limits", "[policy]")
        if "limits" in policy:
            w = "[policy.limits]"
            k.keys(limits, w, ("max_auto_lines", "max_run_usd", "lag_days"))
            k.typed(limits, "max_auto_lines", w, int)
            k.typed(limits, "max_run_usd", w, (int, float))
            lag = k.table(limits, "lag_days", w)
            for cls, days in lag.items():
                if cls not in CLASSES:
                    k.bad(w, f"lag_days has \"{cls}\"; allowed: {', '.join(CLASSES)}")
                elif not isinstance(days, int) or isinstance(days, bool) or days < 0:
                    k.bad(w, f"lag_days.{cls} must be an integer of 0 or more")

    cadence = k.table(c, "cadence", "top level")
    if "cadence" in c:
        k.keys(cadence, "[cadence]", ("schedule", "review"))
        k.enum(cadence, "schedule", "[cadence]", SCHEDULES)
        k.strlist(cadence, "review", "[cadence]")

    k.table(c, "meta", "top level")  # carried, never read: any keys, but it must be a table
    return k.problems


def load(scope_text: str) -> tuple[dict | None, list[str]]:
    """(contract, problems). The contract is None when the block is missing
    or is not TOML; a contract returned with problems is still usable for
    reporting but not for acting."""
    body, problems = contract_block(scope_text)
    if body is None:
        return None, problems
    try:
        c = tomllib.loads(body)
    except tomllib.TOMLDecodeError as e:
        return None, [f"Contract: not valid TOML: {e}"]
    return c, check(c)


def policy(c: dict) -> dict[str, dict]:
    """The preset with the contract's overrides applied:
    class -> {action, soak_days, min_releases}."""
    p = c["policy"]
    out = {}
    for cls, (action, soak, rel) in PRESET_TABLE[p["preset"]].items():
        o = p.get(cls, {})
        out[cls] = {
            "action": o.get("action", action),
            "soak_days": o.get("soak_days", soak),
            "min_releases": o.get("min_releases", rel),
        }
    return out


def tool(c: dict, name: str) -> str | None:
    """The command recorded under ``[tools]`` for this job, if any."""
    return c.get("tools", {}).get(name)


def capabilities(c: dict) -> dict[str, str]:
    """name -> tier."""
    return {cap["name"]: cap["tier"] for cap in c["capability"]}


def upstream(c: dict, uid: str) -> dict | None:
    return next((u for u in c["upstream"] if u["id"] == uid), None)


def anchor(c: dict) -> dict | None:
    """The first git upstream with the role ``anchor``: for a fork, the
    repository it was forked from."""
    ups = c.get("upstream")
    for u in ups if isinstance(ups, list) else []:
        if isinstance(u, dict) and u.get("kind") == "git" and "anchor" in (u.get("roles") or []):
            return u
    return None


def excludes(c: dict, uid: str) -> list[str]:
    """The ``[[exclude]]`` paths declared against one upstream."""
    return [p for x in c.get("exclude", []) if x["upstream"] == uid for p in x["paths"]]

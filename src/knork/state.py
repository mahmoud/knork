"""The files of one derived library (``.knork/<name>/``): readers, and the
validating appenders for the three append-only logs."""

import datetime
import hashlib
import json
import os
import re
import tomllib

from knork import contract as kc
from knork import inventory as kinv

VERDICTS = ("ported", "diverged", "out_of_scope", "noted", "held", "briefed", "not_applicable", "rejected")
TEST_STATUSES = ("ported", "not_applicable", "skipped")
VEX_STATUSES = ("not_affected", "affected", "fixed", "under_investigation")
VEX_JUSTIFICATIONS = (
    "component_not_present",
    "vulnerable_code_not_present",
    "vulnerable_code_not_in_execute_path",
    "vulnerable_code_cannot_be_controlled_by_adversary",
    "inline_mitigations_already_exist",
)
# verdicts that claim the change bears on the application, so need a call site
CITED_VERDICTS = ("ported", "diverged", "briefed", "held")
LEDGER_KEYS = (
    "id", "upstream", "seen", "class", "capability", "cites", "maturity", "verdict",
    "action", "local_commit", "divergence", "brief", "vex", "recheck_after", "note",
)
TEST_KEYS = ("upstream", "test", "status", "local", "reason", "sha")
# cited_at is filled by `knork ledger add`; meta is carried and never read;
# sha is the upstream commit, which lets `knork changes --topic` find it after the pin has passed it
LEDGER_OPTIONAL = ("cited_at", "meta", "sha")
# revises: true corrects the line before it for the same test; the last line wins
TEST_OPTIONAL = ("meta", "revises")
LOG_ACTIONS = ("scope", "amend", "sync", "adopt", "port", "stage", "cutover", "release", "other")
# the input to `knork log add`: action and summary required, the rest optional;
# stage is for a line written after the stage it describes (default: the Contract's)
LOG_INPUT = (
    "action", "summary", "at", "stage", "commit", "scorecard_run", "version", "duration_s",
    "tokens", "cost_usd", "model", "session", "meta",
)
LOG_KEYS = ("at", "action", "summary", "stage", "commit", "metrics")
LOG_OPTIONAL = ("version", "duration_s", "tokens", "cost_usd", "model", "session", "meta")
# a stored line's key order; optional keys appear only when given
LOG_ORDER = (
    "at", "action", "summary", "stage", "commit", "version", "duration_s",
    "tokens", "cost_usd", "model", "session", "metrics", "meta",
)
LOG_METRICS = ("run", "date", "commit", "upstream", "derived", "ratios")

# add: we have something the upstream lacks; omit: the upstream has something we lack
DIVERGENCE_KINDS = ("fix", "add", "design", "omit")
STANCES = ("undecided", "keep", "take", "retired")
DIVERGENCE_FIELDS = (
    "Stance", "Proposed", "Decided", "Why", "Revisit", "Paths", "Offered", "Test", "Checked", "Detail", "Retired",
)

_DIVERGENCE = re.compile(r"^## (D\d+) \((\w+)\): (.+?)\s*$", re.M)
_DIVERGENCE_FIELD = re.compile(r"^- ([A-Za-z][\w-]*):[ \t]*(.*?)\s*$")
_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_FULL_SHA = re.compile(r"^[0-9a-f]{40}$")
_SHA = re.compile(r"^[0-9a-f]{7,40}$")
_UTC = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")
_CITE_LINE = re.compile(r"^(.+):(\d+)$")
_CITE_SYMBOL = re.compile(r"^(.+)#([A-Za-z_][\w.]*)$")


class StateError(Exception):
    """A missing or unreadable file the command cannot work without."""


def today() -> str:
    return datetime.date.today().isoformat()


def now_utc() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def head(root: str = ".") -> str | None:
    """HEAD of the repository at ``root``, 12 characters; None outside git."""
    return (kinv.app_git(root, "rev-parse", "--verify", "--quiet", "HEAD") or "")[:12] or None


def find_dir(given: str | None, cwd: str = ".") -> str:
    """``--dir``, else the single directory under ``.knork/``."""
    if given:
        if not os.path.isdir(given):
            raise StateError(f"{given}: no such directory")
        return given
    base = os.path.join(cwd, ".knork")
    found = sorted(d for d in os.listdir(base) if os.path.isdir(os.path.join(base, d))) if os.path.isdir(base) else []
    if len(found) == 1:
        return os.path.normpath(os.path.join(base, found[0]))
    if not found:
        raise StateError("no derived library here: .knork/ has no directory; pass --dir")
    raise StateError(f".knork/ has several derived libraries ({', '.join(found)}); pass --dir")


def _jsonl(path: str) -> tuple[list[dict], list[str]]:
    lines, problems = [], []
    if not os.path.exists(path):
        return lines, problems
    name = os.path.basename(path)
    with open(path, encoding="utf-8") as f:
        for n, raw in enumerate(f, 1):
            if not raw.strip():
                continue
            try:
                row = json.loads(raw)
            except json.JSONDecodeError as e:
                problems.append(f"{name}:{n}: not JSON: {e.msg}")
                continue
            if not isinstance(row, dict):
                problems.append(f"{name}:{n}: not a JSON object")
                continue
            lines.append(row)
    return lines, problems


def _append(path: str, row: dict):
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")


class Lib:
    """One derived library's directory. Files are read on first use."""

    def __init__(self, path: str):
        self.path = path
        self._scope: str | None = None
        self._contract: tuple[dict | None, list[str]] | None = None

    def file(self, *parts: str) -> str:
        return os.path.join(self.path, *parts)

    # --- SCOPE.md -----------------------------------------------------
    @property
    def scope(self) -> str:
        if self._scope is None:
            try:
                with open(self.file("SCOPE.md"), encoding="utf-8") as f:
                    self._scope = f.read()
            except FileNotFoundError:
                raise StateError(f"{self.file('SCOPE.md')}: missing") from None
        return self._scope

    def loaded(self) -> tuple[dict | None, list[str]]:
        if self._contract is None:
            self._contract = kc.load(self.scope)
        return self._contract

    @property
    def contract(self) -> dict:
        """The contract, or StateError: commands that act refuse a contract
        with problems (``knork validate`` lists them)."""
        c, problems = self.loaded()
        if c is None or problems:
            raise StateError(
                f"{self.file('SCOPE.md')}: the Contract has problems; run `knork validate`\n  "
                + "\n  ".join(problems[:5])
            )
        return c

    # --- lock.toml ----------------------------------------------------
    def lock(self) -> dict:
        try:
            with open(self.file("lock.toml"), "rb") as f:
                lock = tomllib.load(f)
        except FileNotFoundError:
            lock = {}
        lock.setdefault("upstream", {})
        lock.setdefault("data", [])
        return lock

    def write_lock(self, lock: dict):
        out = ["# Written by `knork lock bump`. Do not edit by hand.", ""]
        for uid in sorted(lock["upstream"]):
            out.append(f"[upstream.{_toml_key(uid)}]")
            for key in ("pin", "pin_tag", "pin_date", "synced_at"):
                out.append(f"{key} = {_toml_str(lock['upstream'][uid].get(key, ''))}")
            if lock["upstream"][uid].get("base"):
                out.append(f"base = {_toml_str(lock['upstream'][uid]['base'])}")
            out.append("")
        for d in lock["data"]:
            out.append("[[data]]")
            for key in ("upstream", "path", "local", "sha256", "commit"):
                out.append(f"{key} = {_toml_str(d.get(key, ''))}")
            out.append("")
        with open(self.file("lock.toml"), "w", encoding="utf-8") as f:
            f.write("\n".join(out))

    # --- ledger.jsonl -------------------------------------------------
    def ledger(self) -> tuple[list[dict], list[str]]:
        return _jsonl(self.file("ledger.jsonl"))

    def ledger_current(self) -> dict[str, dict]:
        """id -> its latest line (a held line may be superseded)."""
        return {row.get("id"): row for row in self.ledger()[0]}

    def ledger_ids(self) -> set[str]:
        return {row.get("id") for row in self.ledger()[0]}

    def add_ledger(self, row: dict) -> tuple[list[str], dict | None]:
        """(problems, the line as written). A line with cites is judged
        against an inventory of the application's HEAD or not at all, and is
        stamped with that commit as ``cited_at``."""
        if "cited_at" in row:
            return ["'cited_at' is filled by knork from inventory.json; remove it"], None
        inventory = self.inventory()
        has_cites = isinstance(row.get("cites"), list) and bool(row["cites"])
        if has_cites and inventory is None and self.contract["kind"] == "replace":
            return [f"no inventory.json; run `knork inventory --dir {self.path}`"], None
        if has_cites and inventory is not None:
            why = kinv.stale(inventory)
            if why:
                return [f"inventory is stale; run `knork inventory --dir {self.path}` ({why})"], None
        problems = check_ledger_line(row, self.contract, self)
        prior = self.ledger_current().get(row.get("id"))
        if prior is not None and prior.get("verdict") != "held":
            problems.append(f"id \"{row['id']}\" already has a terminal line (verdict {prior.get('verdict')})")
        if problems:
            return problems, None
        written = {k: row[k] for k in LEDGER_KEYS}
        if "sha" in row:
            written["sha"] = row["sha"]
        if has_cites:
            written["cited_at"] = (inventory or {}).get("commit")
        if "meta" in row:
            written["meta"] = row["meta"]
        _append(self.file("ledger.jsonl"), written)
        return [], written

    # --- tests.jsonl --------------------------------------------------
    def tests(self) -> tuple[list[dict], list[str]]:
        return _jsonl(self.file("tests.jsonl"))

    def add_tests(self, rows: list[dict]) -> tuple[list[str], list[dict]]:
        """(problems, the lines as written). All or nothing: one bad row
        and nothing is written."""
        seen = {(t.get("upstream"), t.get("test")) for t in self.tests()[0]}
        problems, written = [], []
        for i, row in enumerate(rows, 1):
            prefix = f"line {i}: " if len(rows) > 1 else ""
            found = check_test_line(row, self.contract)
            key = (row.get("upstream"), row.get("test"))
            if row.get("revises") is True:
                if key not in seen:
                    found.append(f"{key[0]}: {key[1]} has no line to revise")
            elif key in seen:
                found.append(f'{key[0]}: {key[1]} already has a line; add a line with "revises": true to correct it')
            seen.add(key)
            problems += [prefix + p for p in found]
            written.append({k: row[k] for k in (*TEST_KEYS, *TEST_OPTIONAL) if k in row})
        if problems:
            return problems, []
        for row in written:
            _append(self.file("tests.jsonl"), row)
        return [], written

    # --- log.jsonl ----------------------------------------------------
    def log(self) -> tuple[list[dict], list[str]]:
        return _jsonl(self.file("log.jsonl"))

    def add_log(self, row: dict) -> tuple[list[str], dict | None]:
        """(problems, the line as written). Stamped with the stage, the
        time and HEAD unless given, and a snapshot of a scorecard run."""
        extra = [k for k in row if k not in LOG_INPUT]
        if extra:
            return [f"unknown keys: {', '.join(extra)}"], None
        runs = self.scorecard()["runs"]
        n = row.get("scorecard_run")
        if "scorecard_run" in row:
            if not isinstance(n, int) or isinstance(n, bool):
                return ["'scorecard_run' must be an index into scorecard.json runs"], None
            if not 0 <= n < len(runs):
                return [f"scorecard_run {n}: scorecard.json has {len(runs)} runs"], None
        elif runs:
            n = len(runs) - 1
        metrics = None
        if n is not None:
            run = runs[n]
            metrics = {
                "run": n, "date": run.get("date"), "commit": run.get("commit"),
                "upstream": run.get("upstream"), "derived": run.get("derived"), "ratios": run.get("ratios"),
            }
        stamped = {
            **row, "at": row.get("at", now_utc()), "stage": row.get("stage", self.contract["stage"]),
            "commit": row["commit"] if "commit" in row else head(), "metrics": metrics,
        }
        written = {k: stamped[k] for k in LOG_ORDER if k in stamped}
        problems = check_log_line(written)
        if problems:
            return problems, None
        _append(self.file("log.jsonl"), written)
        return [], written

    # --- scorecard.json -----------------------------------------------
    def scorecard(self) -> dict:
        try:
            with open(self.file("scorecard.json"), encoding="utf-8") as f:
                return json.load(f)
        except FileNotFoundError:
            return {"schema": 1, "runs": []}

    def add_run(self, run: dict):
        card = self.scorecard()
        card["runs"].append(run)
        with open(self.file("scorecard.json"), "w", encoding="utf-8") as f:
            json.dump(card, f, indent=2)
            f.write("\n")

    # --- inventory.json -----------------------------------------------
    def inventory(self) -> dict | None:
        try:
            with open(self.file("inventory.json"), encoding="utf-8") as f:
                return json.load(f)
        except FileNotFoundError:
            return None

    def sites(self) -> set[tuple[str, int, str]]:
        """Every (path, line, symbol) where the application calls or
        references an upstream."""
        inv = self.inventory() or {}
        out = set()
        for up in inv.get("upstreams", {}).values():
            for name, sym in up.get("symbols", {}).items():
                for site in sym.get("calls", []) + sym.get("refs", []):
                    out.add((site["path"], site["line"], name))
        return out

    # --- DIVERGENCES.md, briefs/ --------------------------------------
    def divergences(self) -> list[dict]:
        """The entries of DIVERGENCES.md, unjudged (``divergences.check``
        does that). An absent field is ``""``; ``fields`` holds every
        ``- Name: value`` as written, and ``extra`` what an entry may not
        hold: unknown or repeated field names, and the start of any line
        that is neither a field nor the continuation of one."""
        try:
            with open(self.file("DIVERGENCES.md"), encoding="utf-8") as f:
                text = f.read()
        except FileNotFoundError:
            return []
        out = []
        found = list(_DIVERGENCE.finditer(text))
        for i, m in enumerate(found):
            body = text[m.end(): found[i + 1].start() if i + 1 < len(found) else len(text)]
            parts: dict[str, list[str]] = {}
            extra: list[str] = []
            value: list[str] | None = None  # the field a continuation line belongs to
            for line in body.splitlines():
                if not line.strip():
                    continue
                field = _DIVERGENCE_FIELD.match(line)
                if field:
                    name = field.group(1)
                    if name in parts or name not in DIVERGENCE_FIELDS:
                        extra.append(name)
                    value = [] if name in parts else parts.setdefault(name, [])
                    value.append(field.group(2))
                elif line.startswith("  ") and value is not None:
                    value.append(line.strip())
                else:
                    extra.append(line.strip()[:60])
            fields = {name: " ".join(p for p in value if p) for name, value in parts.items()}
            test_id = fields.get("Test", "").strip("`")
            checked = fields.get("Checked", "")
            out.append({
                "id": m.group(1), "kind": m.group(2), "what": m.group(3),
                "stance": fields.get("Stance", ""), "proposed": fields.get("Proposed", ""),
                "decided": fields.get("Decided", ""), "why": fields.get("Why", ""),
                "revisit": fields.get("Revisit", ""),
                "paths": [p.strip().strip("`") for p in fields.get("Paths", "").split(",") if p.strip()],
                "offered": fields.get("Offered", ""),
                "test": "" if test_id.lower().startswith("none") else test_id,
                "checked": "" if checked == "none" else checked,
                "detail": fields.get("Detail", ""), "retired": fields.get("Retired", ""),
                "fields": fields, "extra": extra,
            })
        return out

    def briefs_undecided(self) -> list[str]:
        folder = self.file("briefs")
        out = []
        for name in sorted(os.listdir(folder)) if os.path.isdir(folder) else []:
            if not name.endswith(".md"):
                continue
            with open(os.path.join(folder, name), encoding="utf-8") as f:
                text = kc.strip_fences(f.read())
            m = re.search(r"^## Decision[ \t]*$(.*?)(?=^## |\Z)", text, re.M | re.S)
            decided = m and re.sub(r"<!--.*?-->", "", m.group(1), flags=re.S).strip()
            if not decided:
                out.append(f"briefs/{name}")
        return out


def _toml_str(s: str) -> str:
    return json.dumps(s, ensure_ascii=False)


def _toml_key(s: str) -> str:
    return s if re.fullmatch(r"[A-Za-z0-9_-]+", s) else json.dumps(s)


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def parse_cite(cite) -> tuple[str, int | None, str | None] | None:
    """``path:line`` or ``path#symbol`` as (path, line, symbol); None when
    it is neither."""
    if not isinstance(cite, str):
        return None
    m = _CITE_LINE.match(cite)
    if m:
        return m.group(1).replace(os.sep, "/"), int(m.group(2)), None
    m = _CITE_SYMBOL.match(cite)
    if m:
        return m.group(1).replace(os.sep, "/"), None, m.group(2)
    return None


def cite_matches(cite: str, sites: set[tuple[str, int, str]]) -> bool:
    """Is this cite a site the inventory recorded? ``path#symbol`` matches
    any use of that upstream symbol in the file, so it survives the line
    moving. The path may carry a longer or shorter prefix than the
    inventory's (repo-relative against scan-root-relative)."""
    parsed = parse_cite(cite)
    if parsed is None:
        return False
    path, line, symbol = parsed
    for spath, sline, ssymbol in sites:
        if (sline == line if symbol is None else ssymbol == symbol) and (
            path == spath or path.endswith("/" + spath) or spath.endswith("/" + path)
        ):
            return True
    return False


def check_ledger_line(row: dict, contract: dict, lib: "Lib | None" = None) -> list[str]:
    """Problems in one ledger line. With ``lib`` the references it makes
    (call sites, divergence, brief) are checked against the files too."""
    p = []
    missing = [k for k in LEDGER_KEYS if k not in row]
    extra = [k for k in row if k not in LEDGER_KEYS and k not in LEDGER_OPTIONAL]
    if missing:
        p.append(f"missing keys: {', '.join(missing)}")
    if extra:
        p.append(f"unknown keys: {', '.join(extra)}")
    if missing:
        return p
    if not isinstance(row["id"], str) or not row["id"]:
        p.append("'id' must be a non-empty string")
    if kc.upstream(contract, row["upstream"]) is None:
        p.append(f"upstream \"{row['upstream']}\" is not in the contract")
    if not isinstance(row["seen"], str) or not _DATE.match(row["seen"]):
        p.append("'seen' must be a date, YYYY-MM-DD")
    if row["class"] not in kc.CLASSES:
        p.append(f"class \"{row['class']}\"; allowed: {', '.join(kc.CLASSES)}")
    verdict = row["verdict"]
    if verdict not in VERDICTS:
        p.append(f"verdict \"{verdict}\"; allowed: {', '.join(VERDICTS)}")
    if row["action"] is not None and row["action"] not in kc.ACTIONS:
        p.append(f"action \"{row['action']}\"; allowed: {', '.join(kc.ACTIONS)} or null")
    caps = kc.capabilities(contract)
    cap = row["capability"]
    if cap is not None and cap not in caps:
        p.append(f"capability \"{cap}\" is not declared in the contract")
    if not isinstance(row["cites"], list) or not all(parse_cite(c) for c in row["cites"]):
        p.append("'cites' must be a list of \"path#symbol\" or \"path:line\" strings")
    else:
        sites = lib.sites() if lib is not None else set()
        judged = lib is not None and contract["kind"] == "replace" and lib.inventory() is not None
        if verdict in CITED_VERDICTS and row["class"] != "data":
            if cap is None:
                p.append(f"verdict \"{verdict}\" needs a capability; without one the verdict is out_of_scope")
            if judged and not row["cites"]:
                p.append(f"verdict \"{verdict}\" needs a call site from inventory.json in 'cites'; without one the verdict is out_of_scope")
        if judged:
            for cite in row["cites"]:
                if not cite_matches(cite, sites):
                    p.append(f"cite \"{cite}\" is not a call or reference site in inventory.json")
    if row.get("cited_at") is not None and not isinstance(row["cited_at"], str):
        p.append("'cited_at' must be a commit sha or null")
    if "meta" in row and not isinstance(row["meta"], dict):
        p.append("'meta' must be an object")
    if "sha" in row and not (isinstance(row["sha"], str) and _FULL_SHA.match(row["sha"])):
        p.append("'sha' must be the upstream commit's full sha (40 hex characters)")
    if verdict == "noted" and cap is not None and caps.get(cap) != "reserved":
        p.append(f"verdict \"noted\" is for reserved capabilities; \"{cap}\" is used")
    m = row["maturity"]
    if m is not None and not (
        isinstance(m, dict)
        and all(isinstance(m.get(k), int) and not isinstance(m.get(k), bool) for k in ("age_days", "releases", "followups"))
        and isinstance(m.get("reverted"), bool)
    ):
        p.append("'maturity' must be null or {age_days, releases, followups, reverted}")
    if verdict == "held":
        if not isinstance(row["recheck_after"], str) or not _DATE.match(row["recheck_after"]):
            p.append("a held line needs 'recheck_after', YYYY-MM-DD")
    elif row["recheck_after"] is not None:
        p.append("'recheck_after' is only for held lines")
    if verdict == "ported" and not row["local_commit"]:
        p.append("a ported line needs 'local_commit'")
    if verdict == "diverged" and not row["divergence"]:
        p.append("a diverged line needs a 'divergence' id")
    if row["divergence"] and lib is not None:
        entry = next((d for d in lib.divergences() if d["id"] == row["divergence"]), None)
        if entry is None:
            p.append(f"divergence \"{row['divergence']}\" is not in DIVERGENCES.md")
        elif entry["stance"] == "retired":
            p.append(f"divergence \"{entry['id']}\" is retired")
        elif verdict == "diverged" and entry["stance"] != "keep":
            p.append(
                f"a diverged line needs a divergence whose stance is keep; {entry['id']} is "
                f"{entry['stance'] or 'unset'}: use verdict held until it is decided"
            )
    if verdict == "briefed" and not row["brief"]:
        p.append("a briefed line needs 'brief'")
    if row["brief"] and lib is not None and not os.path.exists(lib.file(row["brief"])):
        p.append(f"brief \"{row['brief']}\" does not exist in {lib.path}")
    vex = row["vex"]
    if row["class"] == "security" and vex is None and verdict != "held":
        p.append("a security line needs 'vex'")
    if vex is not None:
        if not isinstance(vex, dict) or vex.get("status") not in VEX_STATUSES:
            p.append(f"vex.status must be one of: {', '.join(VEX_STATUSES)}")
        elif vex["status"] == "not_affected" and vex.get("justification") not in VEX_JUSTIFICATIONS:
            p.append(f"vex.status not_affected needs a justification: {', '.join(VEX_JUSTIFICATIONS)}")
    if not isinstance(row["note"], str):
        p.append("'note' must be a string")
    return p


def _number(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and v >= 0


def check_log_line(row: dict) -> list[str]:
    """Problems in one stored log.jsonl line."""
    p = []
    missing = [k for k in LOG_KEYS if k not in row]
    extra = [k for k in row if k not in LOG_KEYS and k not in LOG_OPTIONAL]
    if missing:
        p.append(f"missing keys: {', '.join(missing)}")
    if extra:
        p.append(f"unknown keys: {', '.join(extra)}")
    if missing:
        return p
    if not isinstance(row["at"], str) or not _UTC.match(row["at"]):
        p.append("'at' must be a UTC time, YYYY-MM-DDTHH:MM:SSZ")
    if row["action"] not in LOG_ACTIONS:
        p.append(f"action \"{row['action']}\"; allowed: {', '.join(LOG_ACTIONS)}")
    if not isinstance(row["summary"], str) or not row["summary"].strip():
        p.append("'summary' must be a non-empty string")
    if row["stage"] not in kc.STAGES:
        p.append(f"stage \"{row['stage']}\"; allowed: {', '.join(kc.STAGES)}")
    if row["commit"] is not None and not (isinstance(row["commit"], str) and _SHA.match(row["commit"])):
        p.append("'commit' must be a commit sha (7 to 40 hex characters) or null")
    m = row["metrics"]
    if m is not None and not (isinstance(m, dict) and sorted(m) == sorted(LOG_METRICS)):
        p.append(f"'metrics' must be null or an object with the keys {', '.join(LOG_METRICS)}")
    for key in ("version", "model", "session"):
        if key in row and not isinstance(row[key], str):
            p.append(f"'{key}' must be a string")
    for key in ("duration_s", "cost_usd"):
        if key in row and not _number(row[key]):
            p.append(f"'{key}' must be a number, 0 or more")
    if "tokens" in row:
        t = row["tokens"]
        if not (
            isinstance(t, dict) and t
            and all(isinstance(k, str) and isinstance(v, int) and not isinstance(v, bool) and v >= 0 for k, v in t.items())
        ):
            p.append("'tokens' must be a non-empty object of counts, 0 or more (input, output, cache_read, cache_write)")
    if "meta" in row and not isinstance(row["meta"], dict):
        p.append("'meta' must be an object")
    return p


def log_summary(lines: list[dict]) -> dict:
    """Totals over the lines that carry each figure."""
    duration = sum(row["duration_s"] for row in lines if _number(row.get("duration_s")))
    cost = sum(row["cost_usd"] for row in lines if _number(row.get("cost_usd")))
    tokens: dict[str, int] = {}
    for row in lines:
        if isinstance(row.get("tokens"), dict):
            for k, v in row["tokens"].items():
                if isinstance(v, int):
                    tokens[k] = tokens.get(k, 0) + v
    return {"entries": len(lines), "duration_s": duration, "cost_usd": round(cost, 2), "tokens": tokens}


def check_test_line(row: dict, contract: dict) -> list[str]:
    p = []
    missing = [k for k in TEST_KEYS if k not in row]
    extra = [k for k in row if k not in TEST_KEYS and k not in TEST_OPTIONAL]
    if "meta" in row and not isinstance(row["meta"], dict):
        p.append("'meta' must be an object")
    if "revises" in row and row["revises"] is not True:
        p.append("'revises' must be true")
    if missing:
        p.append(f"missing keys: {', '.join(missing)}")
    if extra:
        p.append(f"unknown keys: {', '.join(extra)}")
    if missing:
        return p
    if kc.upstream(contract, row["upstream"]) is None:
        p.append(f"upstream \"{row['upstream']}\" is not in the contract")
    if not isinstance(row["test"], str) or not row["test"]:
        p.append("'test' must be an upstream test file, or file::test")
    elif "::" in row["test"] and not kc.tool(contract, "tests"):
        p.append(
            "a single test (file::name) needs [tools].tests, the command that lists a file's tests; "
            "record the whole file"
        )
    if row["status"] not in TEST_STATUSES:
        p.append(f"status \"{row['status']}\"; allowed: {', '.join(TEST_STATUSES)}")
    elif row["status"] == "ported":
        if not row["local"]:
            p.append("a ported test needs 'local' (the test in the derived library)")
    elif not row["reason"]:
        p.append(f"status \"{row['status']}\" needs a reason")
    for key in ("local", "reason", "sha"):
        if not isinstance(row[key], str):
            p.append(f"'{key}' must be a string")
    return p

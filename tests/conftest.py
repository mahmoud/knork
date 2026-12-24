"""Shared fixtures. No mocks: the CLI runs as a subprocess against real
directories, and upstreams are real git repositories built in tmp_path and
reached through file:// URLs."""

import datetime
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
FIXTURES = ROOT / "tests" / "fixtures"
EXAMPLE = ROOT / "examples" / "litellm-app"
BQ = ROOT / "examples" / "bq-fork"
RECIPES = ROOT / "src" / "knork" / "skill" / "recipes"
# a stand-in for a tool an agent wrote: sh and awk, upstream id `up`, one call per `fatlib.<name>(` under ./src
INVENTORY_TOOL = f"sh {FIXTURES / 'tools' / 'inventory.sh'}"
LISTER = f"{sys.executable} {RECIPES / 'python' / 'tests.py'}"
# the measure recipe, run where the two fixture packages (fatlib, slimlib) import
MEASURE = f"env PYTHONPATH={FIXTURES / 'measure_pkgs'} {sys.executable} {RECIPES / 'python' / 'measure.py'}"

GIT_ENV = {
    "GIT_CONFIG_GLOBAL": os.devnull,
    "GIT_CONFIG_SYSTEM": os.devnull,
    "GIT_AUTHOR_NAME": "Up Stream",
    "GIT_AUTHOR_EMAIL": "up@example.com",
    "GIT_COMMITTER_NAME": "Up Stream",
    "GIT_COMMITTER_EMAIL": "up@example.com",
}


class Result:
    def __init__(self, proc: subprocess.CompletedProcess):
        self.code = proc.returncode
        self.out = proc.stdout
        self.err = proc.stderr

    @property
    def json(self):
        return json.loads(self.out)

    def __repr__(self):
        return f"<exit {self.code}\nstdout: {self.out}\nstderr: {self.err}>"


@pytest.fixture
def knork(tmp_path, monkeypatch):
    """Run the CLI. The git cache lives under tmp_path; cwd is tmp_path
    unless given."""
    cache = tmp_path / "cache"

    def run(*args, cwd=None, input: str | None = None) -> Result:
        env = {**os.environ, **GIT_ENV, "XDG_CACHE_HOME": str(cache)}
        proc = subprocess.run(
            [sys.executable, "-m", "knork", *map(str, args)],
            cwd=cwd or tmp_path, env=env, capture_output=True, text=True, input=input,
        )
        return Result(proc)

    return run


class Upstream:
    """A small upstream with a release history. ``sha`` maps the names used
    in the tests to commits."""

    def __init__(self, path: Path):
        self.path = path
        self.url = path.as_uri()
        self.sha: dict[str, str] = {}
        path.mkdir()
        self._git("init", "--quiet", "--initial-branch", "main")

    def _git(self, *args, days_ago: int | None = None) -> str:
        env = {**os.environ, **GIT_ENV}
        if days_ago is not None:
            when = datetime.datetime.now(datetime.timezone.utc).replace(hour=12, minute=0, second=0, microsecond=0)
            stamp = (when - datetime.timedelta(days=days_ago)).strftime("%Y-%m-%dT%H:%M:%S+0000")
            env["GIT_AUTHOR_DATE"] = env["GIT_COMMITTER_DATE"] = stamp
        return subprocess.run(
            ["git", *args], cwd=self.path, env=env, check=True, capture_output=True, text=True,
        ).stdout.strip()

    def commit(self, name: str, subject: str, files: dict[str, str], days_ago: int) -> str:
        for rel, text in files.items():
            target = self.path / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(text)
        self._git("add", "-A")
        self._git("commit", "--quiet", "-m", subject, days_ago=days_ago)
        self.sha[name] = self._git("rev-parse", "HEAD")
        return self.sha[name]

    def revert(self, name: str, of: str, days_ago: int) -> str:
        self._git("revert", "--no-edit", self.sha[of], days_ago=days_ago)
        self.sha[name] = self._git("rev-parse", "HEAD")
        return self.sha[name]

    def tag(self, tag: str):
        self._git("tag", tag)


TEST_A = "def test_one():\n    assert True\n\n\ndef test_two():\n    assert True\n"
TEST_B = "def test_three():\n    assert True\n"


@pytest.fixture
def upstream(tmp_path) -> Upstream:
    """History, oldest first (the pin in the tests is v1.0.0):

    v1.0.0      init
                fix11     core code + its test             (#11)
                docs      unmapped
                feat12    reserved capability              (#12)
                proxy13   excluded path                    (#13)
    v1.1.0
                fix14     follow-up fix to core            (#14)
                test15    core tests only                  (#15)
                feat16    core feature                     (#16)
                revert16  reverts feat16
                prices    the data file
    v1.2.0-rc.1, v1.2.0
                other     unmapped
    """
    up = Upstream(tmp_path / "upstream")
    up.commit("init", "initial import", {
        "pkg/core/a.py": "def run(x):\n    return x\n",
        "pkg/extra/b.py": "def extra():\n    return 1\n",
        "pkg/proxy/p.py": "def serve():\n    pass\n",
        "pkg/other/o.py": "X = 1\n",
        "tests/core/test_a.py": TEST_A,
        "tests/core/test_b.py": TEST_B,
        "docs/x.md": "docs\n",
        "prices.json": '{"m": 1}\n',
    }, days_ago=40)
    up.tag("v1.0.0")
    up.commit("fix11", "fix(core): handle empty input (#11)", {
        "pkg/core/a.py": "def run(x):\n    return x or None\n",
        "tests/core/test_a.py": TEST_A + "\n\ndef test_empty():\n    assert True\n",
    }, days_ago=30)
    up.commit("docs", "docs: update the readme", {"docs/x.md": "docs 2\n"}, days_ago=29)
    up.commit("feat12", "feat(extra): add a thing (#12)", {"pkg/extra/b.py": "def extra():\n    return 2\n"}, days_ago=28)
    up.commit("proxy13", "feat(proxy): new route (#13)", {"pkg/proxy/p.py": "def serve():\n    return 1\n"}, days_ago=27)
    up.tag("v1.1.0")
    up.commit("fix14", "fix(core): regression in empty input (#14)", {
        "pkg/core/a.py": "def run(x):\n    return x if x else None\n",
    }, days_ago=15)
    up.commit("test15", "test(core): more cases (#15)", {"tests/core/test_b.py": TEST_B + "\n\ndef test_four():\n    assert True\n"}, days_ago=14)
    up.commit("feat16", "feat(core): new mode (#16)", {
        "pkg/core/a.py": "def run(x, mode=None):\n    return x if x else None\n",
    }, days_ago=13)
    up.revert("revert16", "feat16", days_ago=12)
    up.commit("prices", "chore: bump prices", {"prices.json": '{"m": 2}\n'}, days_ago=6)
    up.tag("v1.2.0-rc.1")
    up.tag("v1.2.0")
    up.commit("other", "chore: unrelated", {"pkg/other/o.py": "X = 2\n"}, days_ago=2)
    return up


SCOPE = """# {name} scope

## Summary

A test library.

## Tradeoff

Knorking is more work than depending.

<!-- knork:tradeoff -->
<!-- /knork:tradeoff -->

## Inventory

<!-- knork:inventory -->
<!-- /knork:inventory -->

## Surface and exclusions

## References

## Verification and divergences

## Adoption policy

## Risk record

## Publication

## Amendments

## Contract

```toml
schema = 1
name = "{name}"
kind = "replace"
stage = "shadow"
distribution = "internal"
code = ["src/slim/**"]
tests = ["src/slim/test_*.py"]
check = "{check}"

[tools]
inventory = "{inventory}"
tests = "{lister}"

[motive]
reasons = ["size", "speed"]
note = "Smaller and faster."

[[measure]]
name = "modules_loaded"
unit = "modules loaded on import"
motives = ["speed"]
{measure_upstream}derived = "{measure} modules_loaded slimlib"

[[target]]
metric = "modules_loaded"
max_ratio = {max_ratio}

[[exit]]
kind = "rejoin"
when = "the upstream ships a small core"
probe = "{probe}"

[[exit]]
kind = "detach"
when = "the upstream is abandoned"

[[capability]]
name = "core"
tier = "used"

[[capability]]
name = "extra"
tier = "reserved"
why = "we may want it next quarter"

[[exclude]]
area = "proxy"
upstream = "up"
paths = ["pkg/proxy/**"]
why = "we run no gateway"

[[upstream]]
id = "up"
roles = ["anchor", "oracle", "data"]
kind = "git"
url = "{url}"
package = "PyPI:fatlib"
license = "{license}"
precedence = 1

[[upstream.map]]
capability = "core"
code = ["pkg/core/**", "pkg/proxy/**"]
tests = ["tests/core/**"]
local = []
transform = "adapt"

[[upstream.map]]
capability = "extra"
code = ["pkg/extra/**"]
tests = []
local = []
transform = "adapt"

[[upstream.data]]
upstream = "prices.json"
local = "data/prices.json"
validate = "true"

[verify]
level = "behavior"
oracle = ["ported-tests"]
oracle_isolated = true

[policy]
preset = "balanced"

[policy.limits]
max_auto_lines = 80
max_run_usd = 5
lag_days = {{ security = 2, bugfix = 30 }}

[cadence]
schedule = "weekly"
review = ["@someone"]
```
"""

INVENTORY = {
    "schema": 1, "commit": None, "dirty": None, "cmd": INVENTORY_TOOL,
    "upstreams": {"up": {
        "files": ["src/app/client.py"], "test_files": [],
        "symbols": {"dumps": {"calls": [{"path": "src/app/client.py", "line": 7, "args": [], "spread": False}], "refs": []}},
        "executed": None,
    }},
}


DIVERGENCES = """# slim divergences

## D1 (fix): empty input returns None
- Stance: keep
- Decided: 2026-12-01 @someone
- Why: the spec says so.
- Test: `src/slim/test_core.py::test_empty`
- Checked: 0000000

## D2 (omit): no proxy
- Stance: keep
- Decided: 2026-12-01 @someone
- Why: unused.
- Test: none yet
- Checked: 0000000
"""


class Project:
    """A consuming repo in tmp_path with one derived library, `.knork/slim`."""

    def __init__(self, root: Path, upstream: Upstream):
        self.root = root
        self.upstream = upstream
        self.dir = root / ".knork" / "slim"
        self.dir.mkdir(parents=True)
        self.settings = {
            "name": "slim", "url": upstream.url, "check": "true", "probe": "", "license": "MIT",
            "max_ratio": 0.9, "inventory": INVENTORY_TOOL, "lister": LISTER,
            "measure": MEASURE, "measure_upstream": f'upstream = "{MEASURE} modules_loaded fatlib"\n',
        }
        self.write_scope()
        (self.dir / "inventory.json").write_text(json.dumps(INVENTORY))
        (self.dir / "DIVERGENCES.md").write_text(DIVERGENCES)

    def write_scope(self, **changes):
        self.settings.update(changes)
        (self.dir / "SCOPE.md").write_text(SCOPE.format(**self.settings))

    def ledger_line(self, **fields) -> str:
        line = {
            "id": "up#11", "upstream": "up", "seen": datetime.date.today().isoformat(), "class": "bugfix",
            "capability": "core", "cites": ["src/app/client.py:7"],
            "maturity": {"age_days": 9, "releases": 1, "followups": 0, "reverted": False},
            "verdict": "ported", "action": "auto", "local_commit": "abc1234", "divergence": None,
            "brief": None, "vex": None, "recheck_after": None, "note": "",
        }
        line.update(fields)
        return json.dumps(line)

    def test_line(self, **fields) -> str:
        line = {
            "upstream": "up", "test": "tests/core/test_b.py", "status": "not_applicable",
            "local": "", "reason": "covers the proxy only", "sha": self.upstream.sha["init"],
        }
        line.update(fields)
        return json.dumps(line)


@pytest.fixture
def project(tmp_path, upstream, knork) -> Project:
    """Pinned at v1.0.0."""
    p = Project(tmp_path, upstream)
    res = knork("lock", "bump", "--upstream", "up", "--to", "v1.0.0")
    assert res.code == 0, res
    assert knork("index", "--write").code == 0
    return p


CLIENT = "import fatlib\n\n\ndef save(value):\n    return fatlib.dumps(value)\n"


def git(root, *args) -> str:
    return subprocess.run(
        ["git", *args], cwd=root, env={**os.environ, **GIT_ENV}, check=True, capture_output=True, text=True,
    ).stdout.strip()


def commit(root, message: str) -> str:
    git(root, "add", "src")
    git(root, "commit", "--quiet", "-m", message)
    return git(root, "rev-parse", "HEAD")


@pytest.fixture
def app(project, knork):
    """The project as a git repo whose one upstream call is committed and
    inventoried: `fatlib.dumps` at src/app/client.py:5."""
    client = project.root / "src" / "app" / "client.py"
    client.parent.mkdir(parents=True)
    client.write_text(CLIENT)
    git(project.root, "init", "--quiet", "--initial-branch", "main")
    project.head = commit(project.root, "the app")
    project.client = client
    res = knork("inventory")
    assert res.code == 0, res
    assert res.json["commit"] == project.head and res.json["dirty"] is False
    return project


FORK_EDITS = (
    ('kind = "replace"', 'kind = "fork"'),
    ('stage = "shadow"', 'stage = "detached"'),
    ('code = ["src/slim/**"]', 'code = ["pkg/**"]'),
    ('tests = ["src/slim/test_*.py"]', 'tests = ["tests/**"]'),
    ('preset = "balanced"', 'preset = "watch"'),
    (f'inventory = "{INVENTORY_TOOL}"\n', ""),  # a fork has no inventory; its test lister stays
)


class Fork(Project):
    """A clone of the upstream at v1.0.0 that went its own way, with
    `.knork/slim` inside it. A fork has no inventory."""

    def __init__(self, root: Path, upstream: Upstream):
        super().__init__(root, upstream)
        (self.dir / "inventory.json").unlink()

    def write_scope(self, **changes):
        # a fork and its upstream are one tree: there is no upstream measurement
        self.settings.update(changes, measure_upstream="")
        text = SCOPE.format(**self.settings)
        for old, new in FORK_EDITS:
            assert old in text
            text = text.replace(old, new, 1)
        (self.dir / "SCOPE.md").write_text(text)

    def ledger_line(self, **fields) -> str:
        return super().ledger_line(**{"cites": [], "local_commit": None, **fields})


@pytest.fixture
def fork(tmp_path, upstream, knork) -> Fork:
    """Forked at v1.0.0 (base and pin), then four commits of its own:

    pkg/other/o.py        one line added
    pkg/core/ours.py      new
    tests/core/test_b.py  deleted
    pkg/extra/b.py        the same change the upstream made in #12
    """
    root = tmp_path / "fork"
    git(tmp_path, "clone", "--quiet", str(upstream.path), str(root))
    git(root, "checkout", "-q", "-b", "mine", "v1.0.0")

    def change(message: str, path: str, text: str | None):
        target = root / path
        if text is None:
            target.unlink()
        else:
            target.write_text(text)
        git(root, "add", "-A")
        git(root, "commit", "--quiet", "-m", message)

    change("a second constant", "pkg/other/o.py", "X = 1\nY = 2\n")
    change("our own helper", "pkg/core/ours.py", "def ours():\n    return 1\n")
    change("drop a test we do not run", "tests/core/test_b.py", None)
    change("extra returns 2", "pkg/extra/b.py", "def extra():\n    return 2\n")
    f = Fork(root, upstream)
    f.head = git(root, "rev-parse", "HEAD")
    res = knork("lock", "bump", "--upstream", "up", "--to", "v1.0.0", cwd=root)
    assert res.code == 0, res
    assert knork("index", "--write", cwd=root).code == 0
    return f


@pytest.fixture
def example(tmp_path) -> Path:
    """A copy of the worked example to break."""
    dest = tmp_path / "example"
    shutil.copytree(EXAMPLE, dest)
    return dest

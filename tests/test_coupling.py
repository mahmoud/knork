"""The coupling guard. knork judges facts; here most of them come from the
Python recipe, run as the command it is, on a framework-shaped app, on a
thin client, and on an app whose other dependency requires the upstream too.

Re-record the release lookup with KNORK_RECORD=once after deleting its
cassette. The recorded bodies keep only what the recipe reads."""

import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
import vcr

from conftest import FIXTURES, RECIPES

RECIPE = f"{sys.executable} -B {RECIPES / 'python' / 'coupling.py'}"


@pytest.fixture
def recipe(monkeypatch):
    monkeypatch.syspath_prepend(str(RECIPES / "python"))  # it imports _pyscan from beside it
    spec = importlib.util.spec_from_file_location("coupling_recipe", RECIPES / "python" / "coupling.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def names(dependents: list[dict]) -> list[str]:
    return [d["name"] for d in dependents]


def guard(knork, package: str, root):
    return knork("coupling", "--cmd", f"{RECIPE} --package {package} --root {root} --offline")


def test_django_app_is_a_stop(knork):
    res = guard(knork, "PyPI:django", FIXTURES / "django_app")
    assert res.code == 20, res
    doc = res.json
    assert doc["verdict"] == "stop"
    assert [(d["name"], d["plugin_like"], d["requires"]) for d in doc["co_dependents"]] == [
        ("django-extensions", True, ">=4.2"), ("djangorestframework", False, ">=4.2"),
    ]
    # no pyproject.toml beside the lock: nothing says what the application asked for
    assert all(d["via"] == [] for d in doc["co_dependents"])
    # twelve models.Model subclasses and one upstream decorator
    assert doc["inversion"] == 13
    assert sum(1 for s in doc["inversion_sites"] if s["kind"] == "subclass" and s["of"] == "models.Model") == 12
    assert doc["fired"] == ["co_dependents", "inversion"]
    assert doc["version"] == "5.2.4"


def test_thin_client_is_a_go(knork):
    res = guard(knork, "PyPI:litellm", FIXTURES / "thin_client")
    assert res.code == 0, res
    doc = res.json
    assert doc["verdict"] == "go" and doc["fired"] == []
    # opik lists litellm only as an optional extra: not a co-dependent
    assert doc["co_dependents"] == []
    assert doc["importers"] == ["app/llm.py", "app/stt.py"]
    assert doc["inversion"] == 0 and doc["type_leak"] == []
    assert doc["dependents_global"] is None


def test_a_package_missing_from_the_lock_is_an_error(knork):
    res = guard(knork, "PyPI:requests", FIXTURES / "thin_client")
    assert res.code == 1 and "requests is not in" in res.err and res.out == ""


def test_upstream_types_in_other_files_annotations_are_a_caution(tmp_path, knork):
    app = tmp_path / "app"
    app.mkdir()
    (tmp_path / "poetry.lock").write_text((FIXTURES / "thin_client" / "poetry.lock").read_text())
    (app / "llm.py").write_text("from litellm import ModelResponse\n\n\ndef ask() -> ModelResponse:\n    ...\n")
    (app / "views.py").write_text(
        "from app.llm import ModelResponse, ask\n\n\ndef render(response: ModelResponse) -> str:\n    return str(response)\n"
    )
    (app / "clean.py").write_text("from app.llm import ask\n\n\ndef go() -> str:\n    return str(ask())\n")
    res = guard(knork, "PyPI:litellm", tmp_path)
    assert res.code == 10, res
    assert res.json["type_leak"] == ["app/views.py"]
    assert res.json["fired"] == ["type_leak"]


def test_a_package_that_requires_the_upstream_too_is_a_stop(knork):
    res = guard(knork, "PyPI:litellm", FIXTURES / "dspy_app")
    assert res.code == 20, res
    doc = res.json
    assert doc["fired"] == ["co_dependents"] and doc["undecided"] == ["dspy"] and doc["freed"] == []
    # dspy-ai is what the application declares; dspy is what requires litellm
    assert doc["co_dependents"] == [{
        "name": "dspy", "plugin_like": False, "version": "3.2.1", "requires": ">=1.64.0",
        "via": ["dspy-ai ^3.0.0"], "importers": ["app/grade.py"],
        "latest": None, "free_since": None, "upgrade": "unknown",
    }]
    assert doc["importers"] == ["app/ask.py"]
    assert doc["lock"].endswith("dspy_app/poetry.lock")


def _slim(response):
    if response["status"]["code"] == 200:
        body = json.loads(response["body"]["string"])
        response["body"]["string"] = json.dumps({
            "info": {k: body["info"][k] for k in ("name", "version", "requires_dist")},
            "releases": {v: [{"yanked": f["yanked"]} for f in files] for v, files in body.get("releases", {}).items()},
            "urls": [{"packagetype": f["packagetype"]} for f in body["urls"]],
        }).encode()
    response["headers"] = {"Content-Type": ["application/json"]}
    return response


def test_the_first_release_that_no_longer_requires_the_upstream(recipe):
    pypi = vcr.VCR(
        record_mode=os.environ.get("KNORK_RECORD", "none"), decode_compressed_response=True, before_record_response=_slim,
    )
    dspy = {"name": "dspy", "version": "3.2.1", "extras": []}
    with pypi.use_cassette(str(Path(__file__).parent / "cassettes" / "pypi_dspy.yaml"), allow_playback_repeats=True):
        latest, since = recipe.free_since("PyPI", dspy, "litellm")
        assert since == "3.5.0" and recipe._order(latest) >= recipe._order(since)
        # with its litellm extra asked for, no release is free of it
        assert recipe.free_since("PyPI", {**dspy, "extras": ["litellm"]}, "litellm") == (latest, None)
        # nothing newer than the locked version to look at
        assert recipe.free_since("PyPI", {**dspy, "version": latest}, "litellm") == (latest, None)


UV_LOCK = """version = 1

[[package]]
name = "myapp"
version = "0.1.0"
source = {{ editable = "." }}
dependencies = [{{ name = "litellm" }}, {{ name = "dspy"{extra} }}]

[package.metadata]
requires-dist = [{{ name = "litellm", specifier = ">=1.60" }}, {{ name = "dspy"{extras}, specifier = ">=3.5" }}]

[[package]]
name = "dspy"
version = "3.5.0"
source = {{ registry = "https://pypi.org/simple" }}

[package.optional-dependencies]
litellm = [{{ name = "litellm" }}]

[[package]]
name = "litellm"
version = "1.113.3"
source = {{ registry = "https://pypi.org/simple" }}
dependencies = [{{ name = "httpx" }}]

[[package]]
name = "litellm-proxy-extras"
version = "0.2.0"
source = {{ registry = "https://pypi.org/simple" }}
dependencies = [{{ name = "litellm" }}]
"""


def test_uv_lock_skips_the_project_itself(tmp_path, recipe):
    lock = tmp_path / "uv.lock"
    lock.write_text(UV_LOCK.format(extra="", extras=""))
    version, dependents = recipe.read_lock(str(lock), "litellm")
    # dspy lists litellm only as an extra nobody asked for
    assert version == "1.113.3" and names(dependents) == ["litellm-proxy-extras"]


def test_an_extra_that_is_asked_for_counts(tmp_path, recipe):
    lock = tmp_path / "uv.lock"
    lock.write_text(UV_LOCK.format(extra=', extra = ["litellm"]', extras=', extras = ["litellm"]'))
    _, dependents = recipe.read_lock(str(lock), "litellm")
    assert names(dependents) == ["dspy", "litellm-proxy-extras"]
    assert dependents[0]["via"] == ["dspy[litellm] >=3.5"]

    lock = tmp_path / "poetry.lock"
    lock.write_text(
        '[[package]]\nname = "opik"\nversion = "1.8.0"\n\n[package.dependencies]\n'
        'litellm = {version = ">=1.0", optional = true, markers = "extra == \\"proxy\\""}\n\n'
        '[[package]]\nname = "litellm"\nversion = "1.113.3"\n\n'
        '[[package]]\nname = "tracing-kit"\nversion = "2.0"\n\n[package.dependencies]\n'
        'opik = {version = "*", extras = ["proxy"]}\n'
    )
    # asked for by another package
    _, dependents = recipe.read_lock(str(lock), "litellm")
    assert names(dependents) == ["opik"] and dependents[0]["requires"] == ">=1.0"
    # asked for by the application, in either way pyproject.toml has to say it
    lock.write_text(lock.read_text().replace(', extras = ["proxy"]', ""))
    assert recipe.read_lock(str(lock), "litellm")[1] == []
    for text, via in (
        ('[project]\ndependencies = ["opik[proxy] (>=1.8,<2)"]\n', "opik[proxy] >=1.8,<2"),
        ('[tool.poetry.group.dev.dependencies]\nopik = {version = "^1.8", extras = ["proxy"]}\n', "opik[proxy] ^1.8"),
    ):
        (tmp_path / "pyproject.toml").write_text(text)
        assert [d["via"] for d in recipe.read_lock(str(lock), "litellm")[1]] == [[via]]


def test_two_lockfiles_are_refused_until_one_is_named(tmp_path, knork):
    for name in ("poetry.lock", "pyproject.toml"):
        (tmp_path / name).write_text((FIXTURES / "dspy_app" / name).read_text())
    (tmp_path / "uv.lock").write_text(UV_LOCK.format(extra="", extras=""))
    (tmp_path / "package-lock.json").write_text("{}")  # another ecosystem's: not in question
    res = guard(knork, "PyPI:litellm", tmp_path)
    assert res.code == 1 and res.out == ""
    assert "poetry.lock and " in res.err and "uv.lock: two lockfiles" in res.err and "package-lock" not in res.err
    res = guard(knork, "PyPI:litellm", f"{tmp_path} --lock {tmp_path / 'uv.lock'}")
    assert res.code == 20 and names(res.json["co_dependents"]) == ["litellm-proxy-extras"]


def test_find_apps_lists_every_application_that_has_it(tmp_path):
    home = tmp_path / "home"

    def put(rel: str, text: str):
        (home / rel).parent.mkdir(parents=True, exist_ok=True)
        (home / rel).write_text(text)

    dspy_lock = (FIXTURES / "dspy_app" / "poetry.lock").read_text()
    react = json.dumps({"packages": {"": {}, "node_modules/react": {"version": "19.1.0"}, "node_modules/react-dom": {
        "version": "19.1.0", "peerDependencies": {"react": "^19.1.0"}}}})
    put("work/api/poetry.lock", dspy_lock)
    put("work/tool/uv.lock", UV_LOCK.format(extra="", extras=""))
    put("work/site/package-lock.json", react)
    put("work/other/poetry.lock", (FIXTURES / "django_app" / "poetry.lock").read_text())  # does not have it
    put("work/broken/uv.lock", "version = \n")
    put("work/api-branch/.git", "gitdir: /home/work/api/.git/worktrees/api-branch\n")
    put("work/api-branch/poetry.lock", dspy_lock)
    put(".cache/api/poetry.lock", dspy_lock)
    put("a/b/c/d/e/poetry.lock", dspy_lock)
    put("a/b/c/d/e/f/poetry.lock", dspy_lock)  # too deep

    def find(package: str) -> subprocess.CompletedProcess:
        return subprocess.run(
            [sys.executable, "-B", RECIPES / "python" / "find_apps.py", "--package", package, "--home", home],
            capture_output=True, text=True,
        )

    res = find("PyPI:litellm")
    assert res.returncode == 0, res.stderr
    assert json.loads(res.stdout) == [
        {"lock": str(home / "a/b/c/d/e/poetry.lock"), "version": "1.93.0", "co_dependents": ["dspy"]},
        {"lock": str(home / "work/api/poetry.lock"), "version": "1.93.0", "co_dependents": ["dspy"]},
        {"lock": str(home / "work/tool/uv.lock"), "version": "1.113.3", "co_dependents": ["litellm-proxy-extras"]},
    ]
    assert "work/broken/uv.lock: skipped" in res.stderr
    assert json.loads(find("npm:react").stdout) == [
        {"lock": str(home / "work/site/package-lock.json"), "version": "19.1.0", "co_dependents": ["react-dom"]},
    ]
    assert find("cargo:serde").returncode == 1


def test_package_lock_reads_dependencies_and_peers(tmp_path, knork):
    (tmp_path / "package-lock.json").write_text(json.dumps({"lockfileVersion": 3, "packages": {
        "": {"name": "site", "dependencies": {"react": "^19.0.0"}},
        "node_modules/react": {"version": "19.1.0"},
        "node_modules/react-dom": {"version": "19.1.0", "peerDependencies": {"react": "^19.1.0"}},
        "node_modules/left-pad": {"version": "1.3.0"},
    }}))
    src = tmp_path / "src"
    src.mkdir()
    (src / "app.tsx").write_text("import { useState } from 'react';\nexport const App = () => null;\n")
    (src / "util.ts").write_text("export const pad = require('left-pad');\n")
    res = guard(knork, "npm:react", tmp_path)
    assert res.code == 20, res
    doc = res.json
    assert doc["co_dependents"] == [{
        "name": "react-dom", "plugin_like": True, "version": "19.1.0", "requires": "^19.1.0",
        # the project does not declare it, and no file imports it
        "via": [], "importers": [], "latest": None, "free_since": None, "upgrade": "unknown",
    }]
    assert doc["importers"] == ["src/app.tsx"]
    assert doc["inversion"] is None and doc["type_leak"] is None


# --- facts from anywhere: knork only judges -----------------------------

UQR = {"package": "npm:uqr", "co_dependents": [], "importers": ["src/lib/qr/render.ts"]}


def test_facts_from_a_file_are_judged_with_defaults_filled_in(tmp_path, knork):
    facts = tmp_path / "facts.json"
    facts.write_text(json.dumps(UQR))
    res = knork("coupling", "--facts", facts)
    assert res.code == 0, res
    assert res.json == {
        **UQR, "version": None, "test_importers": [], "inversion": None, "inversion_sites": [],
        "type_leak": None, "dependents_global": None, "lock": None,
        "undecided": [], "freed": [], "verdict": "go", "fired": [],
    }

    facts.write_text(json.dumps({**UQR, "importers": [f"src/f{n}.ts" for n in range(11)], "inversion": 2}))
    res = knork("coupling", "--facts", facts)
    assert res.code == 10 and res.json["fired"] == ["importers", "inversion"]

    facts.write_text(json.dumps({**UQR, "co_dependents": [{"name": "uqr-svelte"}]}))
    res = knork("coupling", "--facts", facts)
    assert res.code == 20 and res.json["co_dependents"] == [{
        "name": "uqr-svelte", "plugin_like": False, "version": None, "requires": None, "via": [], "importers": None,
        "latest": None, "free_since": None, "upgrade": "unknown",
    }]


def test_what_an_upgrade_would_do(tmp_path, knork):
    facts = tmp_path / "facts.json"
    facts.write_text(json.dumps({**UQR, "co_dependents": [
        {"name": "a", "latest": "3.6.0", "free_since": "3.5.0"}, {"name": "b", "latest": "3.6.0"}, {"name": "c"},
    ]}))
    res = knork("coupling", "--facts", facts)
    assert res.code == 20, res
    assert [d["upgrade"] for d in res.json["co_dependents"]] == ["available", "none", "unknown"]
    assert res.json["undecided"] == ["a", "b", "c"] and res.json["freed"] == ["a"]


def decide(project, *names: str, way_out: str = "accept"):
    scope = project.dir / "SCOPE.md"
    tables = "".join(
        f'[[co_dependent]]\nname = "{n}"\nway_out = "{way_out}"\ndecided = "2026-12-22 @someone"\n\n' for n in names
    )
    scope.write_text(scope.read_text().replace("[tools]\n", tables + "[tools]\n"))


def test_a_recorded_way_out_turns_the_stop_into_a_caution(project, knork, tmp_path):
    facts = tmp_path / "facts.json"
    two = [{"name": "dspy", "latest": "3.6.0", "free_since": "3.5.0"}, {"name": "crewai"}]
    facts.write_text(json.dumps({**UQR, "co_dependents": two}))
    decide(project, "dspy")
    res = knork("coupling", "--facts", facts, "--dir", project.dir)
    assert res.code == 20 and res.json["fired"] == ["co_dependents"] and res.json["undecided"] == ["crewai"], res

    decide(project, "crewai", way_out="drop")
    res = knork("coupling", "--facts", facts, "--dir", project.dir)
    assert res.code == 10 and res.json["fired"] == ["co_dependents"] and res.json["undecided"] == [], res
    assert res.json["freed"] == ["dspy"]
    # facts with no directory named have no decisions to go by
    assert knork("coupling", "--facts", facts).code == 20
    # a decision covers its package, not the application's own coupling
    facts.write_text(json.dumps({**UQR, "co_dependents": two, "inversion": 10}))
    res = knork("coupling", "--facts", facts, "--dir", project.dir)
    assert res.code == 20 and res.json["fired"] == ["inversion"]

    # a decision about a package that is gone is not a finding
    facts.write_text(json.dumps(UQR))
    res = knork("coupling", "--facts", facts, "--dir", project.dir)
    assert res.code == 0 and res.json["fired"] == [] and res.json["undecided"] == []
    assert [(d["name"], d["way_out"]) for d in knork("status").json["co_dependents"]] == [
        ("dspy", "accept"), ("crewai", "drop"),
    ]


def test_a_malformed_decision_fails_validate(project, knork):
    decide(project, "dspy")
    assert knork("validate").code == 0
    scope = project.dir / "SCOPE.md"
    good = scope.read_text()
    for old, new, problem in (
        ('way_out = "accept"', 'way_out = "ignore"', "'way_out' is \"ignore\"; allowed: upgrade, knork, drop, accept"),
        ('decided = "2026-12-22 @someone"', 'decided = "yes"', "'decided' must be \"YYYY-MM-DD <who>\""),
        ('decided = "2026-12-22 @someone"\n', "", "missing required key 'decided'"),
        ('way_out = "accept"', 'way_out = "accept"\nwhy = "x"', "unknown key 'why'"),
    ):
        assert old in good
        scope.write_text(good.replace(old, new))
        res = knork("validate")
        assert res.code == 1 and f"Contract: [[co_dependent]] dspy: {problem}" in res.err, res
    scope.write_text(good)
    decide(project, "dspy")
    assert "[[co_dependent]] dspy: declared twice" in knork("validate").err


def test_a_fork_has_no_co_dependents(fork, knork):
    decide(fork, "dspy")
    scope = fork.dir / "SCOPE.md"
    scope.write_text(scope.read_text().replace("[tools]\n", '[tools]\ncoupling = "true"\n'))
    res = knork("validate", cwd=fork.root)
    assert res.code == 1
    assert "[[co_dependent]]: is for kind = \"replace\" or \"synthetic\"" in res.err
    assert "[tools]: 'coupling' is for kind = \"replace\" or \"synthetic\"" in res.err


def test_facts_in_another_shape_are_refused(tmp_path, knork):
    facts = tmp_path / "facts.json"
    facts.write_text(json.dumps({**UQR, "lockfile": "package-lock.json"}))
    res = knork("coupling", "--facts", facts)
    assert res.code == 1 and res.out == ""
    assert res.err.strip() == "knork: coupling facts: unknown key 'lockfile'"

    facts.write_text(json.dumps({**UQR, "co_dependents": [
        "dspy", {"name": "dspy", "via": "dspy-ai", "free_since": "3.5.0", "since": "3.5.0"},
    ]}))
    res = knork("coupling", "--facts", facts)
    assert res.code == 1
    assert res.err.strip().splitlines() == [
        "knork: coupling facts: co_dependents[0]: must be an object with a 'name'",
        "coupling facts: co_dependents[1]: unknown key 'since'",
        "coupling facts: co_dependents[1]: 'via' must be a list of strings",
        "coupling facts: co_dependents[1]: 'free_since' needs 'latest', the newest release looked at",
    ]

    facts.write_text(json.dumps({"package": "uqr", "importers": "src/lib/qr/render.ts", "inversion": -1}))
    res = knork("coupling", "--facts", facts)
    assert res.code == 1
    assert res.err.strip().splitlines() == [
        "knork: coupling facts: missing required key 'co_dependents'",
        "coupling facts: 'package' must be <ecosystem>:<name>, e.g. npm:uqr",
        "coupling facts: 'importers' must be a list of strings",
        "coupling facts: 'inversion' must be an integer of 0 or more, or null",
    ]


def test_without_facts_the_contracts_command_is_run(project, knork, tmp_path):
    res = knork("coupling")
    assert res.code != 0 and "--facts or --cmd is required: the coupling facts as JSON" in res.err

    facts = tmp_path / "facts.json"
    facts.write_text(json.dumps(UQR))
    scope = project.dir / "SCOPE.md"
    scope.write_text(scope.read_text().replace("[tools]\n", f'[tools]\ncoupling = "cat {facts}"\n'))
    res = knork("coupling")
    assert res.code == 0, res
    assert res.json["package"] == "npm:uqr" and res.json["verdict"] == "go"

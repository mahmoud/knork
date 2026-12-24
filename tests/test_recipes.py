"""The Python recipes the skill ships: standalone scripts an agent copies
into `.knork/<name>/tools/`. They are run here as the commands they are."""

import json
import os
import subprocess
import sys

from conftest import EXAMPLE, FIXTURES, MEASURE, RECIPES

PY = RECIPES / "python"
THIN = FIXTURES / "thin_client"
INVENTORY = f"{sys.executable} -B {PY / 'inventory.py'} --upstream litellm=litellm"


def recipe(name: str, *args, cwd=None, input: str | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "-B", str(PY / name), *map(str, args)], cwd=cwd, input=input, capture_output=True, text=True,
    )


def test_inventory_lists_files_symbols_and_call_shapes():
    res = recipe("inventory.py", "--upstream", "litellm=litellm", "--root", ".", cwd=THIN)
    assert res.returncode == 0, res.stderr
    up = json.loads(res.stdout)["upstreams"]["litellm"]
    assert up["files"] == ["app/llm.py", "app/stt.py"] and up["test_files"] == []
    symbols = up["symbols"]
    assert set(symbols) == {
        "APIConnectionError", "Timeout", "completion", "get_max_tokens", "model_cost", "transcription",
    }
    assert symbols["completion"]["calls"] == [
        {"path": "app/llm.py", "line": 13, "args": ["model", "messages", "max_tokens"], "spread": True},
    ]
    # passed to asyncio.to_thread, not called
    assert symbols["completion"]["refs"] == [{"path": "app/llm.py", "line": 17}]
    assert symbols["transcription"]["calls"] == [
        {"path": "app/stt.py", "line": 5, "args": ["model", "file", "api_key", "timeout"], "spread": False},
    ]
    # `litellm.model_cost.get(...)` is a use of model_cost, not a call of it
    assert symbols["model_cost"] == {"calls": [], "refs": [{"path": "app/llm.py", "line": 21}]}
    assert symbols["Timeout"]["refs"] == [{"path": "app/llm.py", "line": 8}]
    assert "executed" not in up  # no runtime pass this run


def test_inventory_adds_upstream_files_the_tests_executed():
    res = recipe(
        "inventory.py", "--upstream", "litellm=litellm", "--root", ".", "--coverage-json", "coverage.json", cwd=THIN,
    )
    assert res.returncode == 0, res.stderr
    # the proxy file has no executed line; httpx is another package
    assert json.loads(res.stdout)["upstreams"]["litellm"]["executed"] == {
        "files": {"litellm/llms/gemini/chat/transformation.py": 3, "litellm/main.py": 5},
    }


def test_inventory_paths_are_from_the_current_directory():
    res = recipe("inventory.py", "--upstream", "litellm=litellm", "--root", "thin_client", cwd=FIXTURES)
    up = json.loads(res.stdout)["upstreams"]["litellm"]
    assert up["files"] == ["thin_client/app/llm.py", "thin_client/app/stt.py"]
    assert up["symbols"]["transcription"]["calls"][0]["path"] == "thin_client/app/stt.py"


def test_knork_accepts_what_the_inventory_recipe_prints(knork):
    cmd = f"{INVENTORY} --root . --coverage-json coverage.json"
    res = knork("inventory", "--cmd", cmd, cwd=THIN)
    assert res.code == 0, res
    doc = res.json
    assert doc["cmd"] == cmd
    up = doc["upstreams"]["litellm"]
    assert up["files"] == ["app/llm.py", "app/stt.py"] and len(up["symbols"]) == 6
    assert up["executed"]["file_count"] == 2 and up["executed"]["line_count"] == 8


def measure(metric: str, module: str) -> subprocess.CompletedProcess:
    return subprocess.run(f"{MEASURE} {metric} {module}", shell=True, capture_output=True, text=True)


def test_measure_prints_one_number():
    res = measure("modules_loaded", "fatlib")
    assert res.returncode == 0, res.stderr
    assert int(res.stdout) > 1
    assert float(measure("import_ms", "fatlib").stdout) > 0
    assert float(measure("import_rss_mb", "fatlib").stdout) >= 0
    # a module that is not a distribution of its own: its files, no dependencies
    assert measure("installed_mb", "fatlib").stdout == "0.0\n"
    assert measure("exclusive_deps", "fatlib").stdout == "0\n"


def test_measure_a_module_that_is_not_there():
    for metric in ("modules_loaded", "installed_mb"):
        res = measure(metric, "no_such_module_here")
        assert res.returncode == 1 and res.stdout == ""
        assert "ModuleNotFoundError" in res.stderr


def test_tests_lists_the_ids_in_a_python_test_file():
    source = (
        "import pytest\n\n\ndef helper():\n    pass\n\n\ndef test_one():\n    pass\n\n\n"
        "async def test_two():\n    pass\n\n\n"
        "class TestGroup:\n    def setup_method(self):\n        pass\n\n    def test_three(self):\n        pass\n\n\n"
        "class Other:\n    def test_not_collected(self):\n        pass\n"
    )
    res = recipe("tests.py", "tests/test_x.py", input=source)
    assert res.returncode == 0, res.stderr
    assert res.stdout.splitlines() == ["test_one", "test_two", "TestGroup::test_three"]
    # a file that does not parse lists nothing
    res = recipe("tests.py", "tests/test_x.py", input="def broken(:\n")
    assert res.returncode == 0 and res.stdout == ""


def venv(*args, cache=None) -> subprocess.CompletedProcess:
    env = {k: v for k, v in os.environ.items() if k != "KNORK_CACHE"}
    if cache is not None:
        env["KNORK_CACHE"] = str(cache)
    return subprocess.run(
        [sys.executable, "-B", str(PY / "venv.py"), *map(str, args)], env=env, capture_output=True, text=True,
    )


def test_venv_needs_the_knork_cache():
    res = venv()
    assert res.returncode == 2 and "KNORK_CACHE is not set" in res.stderr and res.stdout == ""


def test_venv_prints_one_line_and_reuses_the_venv(tmp_path):
    # no REQ and this interpreter: nothing is downloaded
    first = venv(cache=tmp_path)
    assert first.returncode == 0, first.stderr
    assert len(first.stdout.splitlines()) == 1
    python = first.stdout.strip()
    prefix = subprocess.run([python, "-c", "import sys; print(sys.prefix)"], capture_output=True, text=True)
    assert os.path.realpath(prefix.stdout.strip()).startswith(os.path.realpath(tmp_path))
    again = venv(cache=tmp_path)
    assert again.returncode == 0 and again.stdout == first.stdout
    assert venv("--env", "A=b c", cache=tmp_path).stdout == f"env 'A=b c' {python}\n"


def test_the_example_carries_the_recipes_as_its_tools():
    # find_apps.py runs before there is a library: no Contract records it
    recipes = sorted(p.name for p in PY.glob("*.py") if p.name != "find_apps.py")
    assert recipes and sorted(p.name for p in (EXAMPLE / "tools").glob("*.py")) == recipes
    for name in recipes:
        assert (EXAMPLE / "tools" / name).read_text() == (PY / name).read_text(), name

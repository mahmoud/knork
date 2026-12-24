"""Running a recorded command: its environment, and what counts as a result."""

import os

import pytest

from knork import tools
from knork.state import Lib


def test_a_failing_command_raises_with_its_stderr():
    with pytest.raises(tools.ToolError) as e:
        tools.run("echo boom >&2; exit 3", "[tools].inventory")
    assert str(e.value) == "[tools].inventory failed (exit 3): `echo boom >&2; exit 3`\nboom\n"


def test_a_number_is_the_last_non_blank_line():
    assert tools.run_number("printf 'a\\n3.5\\n\\n'", "m") == 3.5
    with pytest.raises(tools.ToolError, match="the last line `echo x` printed is not a number"):
        tools.run_number("echo x", "m")
    with pytest.raises(tools.ToolError, match="is not a number"):
        tools.run_number("true", "m")


def test_json_is_one_object():
    assert tools.run_json("echo '{\"a\": 1}'", "facts") == {"a": 1}
    for cmd in ("echo x", "echo '[1]'", "echo '{}'; echo '{}'"):
        with pytest.raises(tools.ToolError, match="did not print one JSON object"):
            tools.run_json(cmd, "facts")


def test_args_are_quoted_and_input_is_stdin():
    assert tools.run("cat; echo", "t", args=("a b",), input=b"in\n") == "in\na b\n"
    # without input a command that reads stdin gets end of file, not knork's own stdin
    assert tools.run("cat", "t") == ""


def test_a_command_gets_the_directory_and_a_cache_that_exists(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / ".knork" / "slim").mkdir(parents=True)
    lib = Lib(os.path.join(".knork", "slim"))
    out = tools.run("sh -c 'echo \"$KNORK_DIR|$KNORK_CACHE\"'", "t", lib).strip()
    directory = os.path.abspath(lib.path)
    assert out == f"{directory}|{os.path.join(directory, '.cache')}"
    assert os.path.isdir(os.path.join(directory, ".cache"))


def test_without_a_directory_the_cache_is_in_the_temp_directory():
    cache, directory = tools.run("echo \"$KNORK_CACHE\"; echo \"[$KNORK_DIR]\"", "t").splitlines()
    assert os.path.isdir(cache) and os.path.basename(cache) == "knork-cache"
    assert directory == "[]"

"""Installing the packaged skill."""

import os
import subprocess
import sys


def test_setup_repo_copies_the_skill_into_the_repo(tmp_path, knork):
    res = knork("setup", "--repo")
    assert res.code == 0, res
    skill = tmp_path / ".agents" / "skills" / "knork"
    assert (skill / "SKILL.md").read_text().startswith("---\nname: knork\n")
    for ref in ("interview.md", "sync.md", "adopt.md", "brief-template.md", "scope-template.md"):
        assert (skill / "reference" / ref).is_file()
    assert (skill / "ci" / "github-workflow.yml").is_file()
    assert not skill.is_symlink()
    assert knork("setup", "--repo").code == 0  # a second run replaces the copy


def test_setup_links_the_skill_for_the_agents_that_are_installed(tmp_path):
    home = tmp_path / "home"
    (home / ".claude" / "skills").mkdir(parents=True)
    env = {**os.environ, "HOME": str(home)}
    for _ in range(2):  # idempotent
        proc = subprocess.run([sys.executable, "-m", "knork", "setup"], env=env, capture_output=True, text=True)
        assert proc.returncode == 0, proc.stderr
    for dest in (home / ".omp" / "agent" / "skills" / "knork", home / ".claude" / "skills" / "knork"):
        assert dest.is_symlink() and (dest / "SKILL.md").is_file()
    assert "already installed" in proc.stdout

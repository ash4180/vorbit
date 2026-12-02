from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

import pytest


REPO_ROOT = Path(__file__).resolve().parents[1]
MANIFEST_NAME = ".vorbit-managed-links.json"
AGENTS = ["codex", "gemini"]

CLAUDE_STUB = """#!/bin/sh
case "$*" in
  "plugin marketplace list --json") echo '[{"name": "local"}]' ;;
  "plugin list --json") echo '[{"id": "vorbit@local"}]' ;;
esac
"""
QUIET_STUB = "#!/bin/sh\nexit 0\n"


def _run_dev_setup(temp_home: Path) -> subprocess.CompletedProcess[str]:
    # The stubs come first on PATH, so the real claude, asdf and pip never run.
    stub_dir = temp_home / "stubs"
    stub_dir.mkdir()
    for name, body in {
        "claude": CLAUDE_STUB,
        "asdf": QUIET_STUB,
        "pip": QUIET_STUB,
        "pip3": QUIET_STUB,
    }.items():
        stub = stub_dir / name
        stub.write_text(body)
        stub.chmod(0o755)

    environment = os.environ.copy()
    for agent in AGENTS:
        environment.pop(f"{agent.upper()}_HOME", None)
    environment["HOME"] = str(temp_home)
    environment["PATH"] = f"{stub_dir}{os.pathsep}{environment['PATH']}"
    return subprocess.run(
        ["bash", str(REPO_ROOT / "dev-setup.sh")],
        cwd=REPO_ROOT,
        env=environment,
        capture_output=True,
        text=True,
    )


def _install_links(agent: str, temp_home: Path) -> Path:
    agent_home = temp_home / f".{agent}"
    environment = os.environ.copy()
    environment["HOME"] = str(temp_home)
    environment[f"{agent.upper()}_HOME"] = str(agent_home)
    subprocess.run(
        ["bash", str(REPO_ROOT / "scripts" / f"sync-{agent}-skills.sh")],
        env=environment,
        check=True,
        capture_output=True,
    )
    return agent_home


def _record_removed_skill(agent: str, agent_home: Path) -> Path:
    """Leave the link and manifest entry of a skill the repo no longer has."""
    relative = "skills/vorbit-removed-skill"
    source = REPO_ROOT / agent / "skills" / "vorbit-removed-skill"
    stale = agent_home / relative
    stale.symlink_to(source)
    manifest_path = agent_home / MANIFEST_NAME
    manifest = json.loads(manifest_path.read_text())
    manifest["links"][relative] = str(source)
    manifest_path.write_text(json.dumps(manifest))
    return stale


@pytest.mark.parametrize("agent", AGENTS)
def test_setup_removes_the_link_of_a_removed_skill(agent, temp_home):
    agent_home = _install_links(agent, temp_home)
    stale = _record_removed_skill(agent, agent_home)

    result = _run_dev_setup(temp_home)

    assert result.returncode == 0, result.stderr
    assert not stale.is_symlink()
    assert (agent_home / "skills" / "vorbit-prd").resolve().is_dir()


def test_setup_never_adds_links_for_a_tool_without_vorbit_links(temp_home):
    (temp_home / ".codex").mkdir()

    result = _run_dev_setup(temp_home)

    assert result.returncode == 0, result.stderr
    assert list((temp_home / ".codex").iterdir()) == []
    assert not (temp_home / ".gemini").exists()


def test_setup_finishes_when_a_link_conflict_stops_the_sync(temp_home):
    agent_home = _install_links("codex", temp_home)
    user_owned = agent_home / "skills" / "vorbit-prd"
    user_owned.unlink()
    user_owned.mkdir()
    gemini_stale = _record_removed_skill("gemini", _install_links("gemini", temp_home))

    result = _run_dev_setup(temp_home)

    assert result.returncode == 0, result.stderr
    assert user_owned.is_dir() and not user_owned.is_symlink()
    assert "codex links were not synced" in result.stdout
    assert not gemini_stale.is_symlink()
    assert "Done!" in result.stdout

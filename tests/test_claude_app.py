"""The Claude app installs vorbit from `claude-app/`, through the marketplace file.

The daily Claude Code copy reads the same marketplace file. One wrong name there
switches vorbit off in every session, or loads it twice, so the names are fixed
here.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from vorbit_core import claude_app

REPO_ROOT = Path(__file__).resolve().parents[1]
APP_SKILLS = sorted(path.name for path in (REPO_ROOT / "claude-app" / "skills").glob("*"))
CANONICAL = {path.parent.name for path in (REPO_ROOT / "skills").glob("*/SKILL.md")}


def _json(path: str) -> dict:
    return json.loads((REPO_ROOT / path).read_text())


def test_marketplace_file_keeps_the_daily_copy_installed():
    """`~/.vorbit/live` is registered in Claude Code as the marketplace `local`
    with the plugin `vorbit`. Rename either one and daily sessions lose vorbit."""
    marketplace = _json(".claude-plugin/marketplace.json")
    assert marketplace["name"] == "local"
    assert {plugin["name"]: plugin["source"] for plugin in marketplace["plugins"]} == {
        "vorbit": "./",
        "vorbit-app": "./claude-app",
    }


def test_app_plugin_never_loads_beside_the_full_plugin():
    """An account plugin also reaches Claude Code. Two plugins with one name in
    their manifests: Claude Code keeps the installed one and skips the other."""
    assert _json("claude-app/.claude-plugin/plugin.json")["name"] == _json(".claude-plugin/plugin.json")["name"]


def test_app_plugin_has_no_fixed_version():
    """With a fixed version, a new commit does not count as an update."""
    assert "version" not in _json("claude-app/.claude-plugin/plugin.json")
    assert not [p for p in _json(".claude-plugin/marketplace.json")["plugins"] if "version" in p]


def test_every_skill_is_in_the_app_or_left_out_on_purpose():
    assert set(APP_SKILLS) == CANONICAL - claude_app.NOT_IN_APP
    assert claude_app.NOT_IN_APP <= CANONICAL


@pytest.mark.parametrize("name", APP_SKILLS)
def test_app_skill_sends_the_user_only_to_commands_that_exist_there(name):
    wrong = []
    for path in (REPO_ROOT / "claude-app" / "skills" / name).rglob("*.md"):
        text = path.read_text()
        for match in re.finditer(r"`?/vorbit:([a-z:-]+)[^`\n]*`?( \(in Claude Code\))?", text):
            if match.group(1) not in APP_SKILLS and not match.group(2):
                wrong.append(f"{path.relative_to(REPO_ROOT)}: {match.group(0)}")
        if "run `/mcp` to reconnect" in text:
            wrong.append(f"{path.relative_to(REPO_ROOT)}: /mcp")
    assert not wrong, "\n".join(wrong)

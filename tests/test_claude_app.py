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


def _tracked(folder: Path) -> list[Path]:
    return [p for p in folder.rglob("*") if p.is_file() and p.name != ".DS_Store" and "__pycache__" not in p.parts]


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
    """The desktop app also gives an account plugin to its Claude Code. Two plugins
    with one name in their manifests: Claude Code loads only the account one."""
    assert _json("claude-app/.claude-plugin/plugin.json")["name"] == _json(".claude-plugin/plugin.json")["name"]


def test_app_plugin_has_no_fixed_version():
    """With a fixed version, a new commit does not count as an update."""
    assert "version" not in _json("claude-app/.claude-plugin/plugin.json")
    assert not [p for p in _json(".claude-plugin/marketplace.json")["plugins"] if "version" in p]


def test_app_plugin_is_complete():
    """It replaces the installed vorbit in the desktop app's Claude Code. With 13 of
    20 skills and no hooks, `implement` and always-on ADHD mode were gone there."""
    assert set(APP_SKILLS) == CANONICAL
    for part in ("agents", "commands", "hooks/scripts"):
        source = {p.relative_to(REPO_ROOT / part): p.read_bytes() for p in _tracked(REPO_ROOT / part)}
        copied = {p.relative_to(REPO_ROOT / "claude-app" / part): p.read_bytes() for p in _tracked(REPO_ROOT / "claude-app" / part)}
        assert source and copied == source, part
    assert _json("claude-app/hooks/hooks.json") == _json("hooks/hooks.json")


def test_every_file_a_hook_or_command_names_is_in_the_app():
    app = REPO_ROOT / "claude-app"
    texts = [(app / "hooks/hooks.json").read_text(), *(p.read_text() for p in (app / "commands").rglob("*.md"))]
    named = {path for text in texts for path in re.findall(r"\$\{CLAUDE_PLUGIN_ROOT\}/([\w./-]+)", text)}
    assert named
    assert not [path for path in sorted(named) if not (app / path).is_file()]


def test_always_on_adhd_text_from_the_app_copy_is_short_enough():
    """Claude Code shows at most 10,000 characters of a hook's text. The app keeps
    the plugin in a folder with a path of about 270 characters."""
    text = (REPO_ROOT / "claude-app/skills/adhd/SKILL.md").read_text().split("---\n", 2)[2]
    assert len(text) + 700 < 10_000


@pytest.mark.parametrize("name", APP_SKILLS)
def test_a_skill_that_needs_a_project_says_so_first(name):
    text = (REPO_ROOT / "claude-app" / "skills" / name / "SKILL.md").read_text()
    assert (claude_app.PROJECT_NOTE in text) == (name in claude_app.NEEDS_PROJECT)


@pytest.mark.parametrize("name", APP_SKILLS)
def test_app_skill_sends_the_user_only_to_commands_that_exist_there(name):
    wrong = []
    for path in (REPO_ROOT / "claude-app" / "skills" / name).rglob("*.md"):
        text = path.read_text()
        for match in re.finditer(r"/vorbit:([a-z:-]+)", text):
            if match.group(1) not in APP_SKILLS:
                wrong.append(f"{path.relative_to(REPO_ROOT)}: {match.group(0)}")
        if "run `/mcp` to reconnect" in text:
            wrong.append(f"{path.relative_to(REPO_ROOT)}: /mcp")
    assert not wrong, "\n".join(wrong)

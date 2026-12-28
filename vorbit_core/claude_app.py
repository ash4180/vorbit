"""Build the vorbit plugin for the Claude app in `claude-app/`.

In a chat, a skill can read only its own folder. So the app gets the
self-contained copies that `bundle_skills` makes, together as one plugin.
`.claude-plugin/marketplace.json` offers that plugin as `vorbit-app`.

The plugin is complete: every skill, command, agent and hook. The desktop app
also gives account plugins to its Claude Code. There this copy replaces the
installed vorbit, because both have the same name. A part that is missing here
is then missing in Claude Code too.

Nothing in `claude-app/` is written by hand. This rebuilds it:
    python3 -m vorbit_core.project_skills --write
"""

from __future__ import annotations

import json
import re
import shutil
import tempfile
from pathlib import Path

from vorbit_core.bundle_skills import CANONICAL_SKILLS, IGNORED, REPO_ROOT, build_bundle

APP_PLUGIN = REPO_ROOT / "claude-app"

# These need a terminal, git and a project folder. A normal chat has none of them.
NEEDS_PROJECT = frozenset({"implement", "implement-loop", "pr-watch", "prepare-pr", "qa", "review", "tutorial"})
PROJECT_NOTE = (
    "This skill needs a terminal, git and the project folder. "
    "A normal chat has none of them. There, say so, tell the user to open the project in Claude Code "
    "(the Code tab of the desktop app also works), and stop.\n"
)

# The parts of the full plugin that are copied as they are.
COPIED = ("agents", "commands", "hooks/hooks.json", "hooks/scripts")

DESCRIPTION = (
    "Vorbit for the Claude app: explore ideas, write requirements and task plans, draw concepts and "
    "prototypes, and work in Figma, FigJam, Webflow and Linear. In Claude Code also: build, review and test."
)
COMMAND = re.compile(r"/vorbit:(?:[a-z]+:)?([a-z-]+)")
# A command whose skill has another name.
SKILL_OF_COMMAND = {"code-review": "review"}


def app_skills() -> list[str]:
    return sorted(path.parent.name for path in CANONICAL_SKILLS.glob("*/SKILL.md"))


def _for_app(text: str) -> str:
    """Name each command by its skill: a chat knows the skills, not the command folders."""

    def command(match: re.Match[str]) -> str:
        name = match.group(1)
        return f"/vorbit:{SKILL_OF_COMMAND.get(name, name)}"

    return COMMAND.sub(command, text).replace(
        "run `/mcp` to reconnect", "reconnect it (in the app: Customize, then Connectors; in Claude Code: `/mcp`)"
    )


def _add_project_note(entry: Path) -> None:
    _, header, body = entry.read_text().split("---\n", 2)
    paths_line, rest = body.lstrip("\n").split("\n", 1)
    entry.write_text(f"---\n{header}---\n\n{paths_line}\n\n{PROJECT_NOTE}{rest}")


def build_plugin(target: Path) -> None:
    if target.exists():
        shutil.rmtree(target)
    for name in app_skills():
        for text_file in build_bundle(name, target / "skills").rglob("*.md"):
            text_file.write_text(_for_app(text_file.read_text()))
        if name in NEEDS_PROJECT:
            _add_project_note(target / "skills" / name / "SKILL.md")

    for part in COPIED:
        source, dest = REPO_ROOT / part, target / part
        if source.is_dir():
            shutil.copytree(source, dest, ignore=IGNORED)
        else:
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, dest)

    # The same name as the full plugin, so Claude Code never loads both.
    # No version: then every new commit on main counts as an update.
    full = json.loads((REPO_ROOT / ".claude-plugin" / "plugin.json").read_text())
    manifest = {"name": full["name"], "description": DESCRIPTION, "author": full["author"]}
    manifest_file = target / ".claude-plugin" / "plugin.json"
    manifest_file.parent.mkdir(parents=True)
    manifest_file.write_text(json.dumps(manifest, indent=2) + "\n")


def _files(folder: Path) -> dict[str, bytes]:
    return {
        path.relative_to(folder).as_posix(): path.read_bytes()
        for path in folder.rglob("*")
        if path.is_file() and path.name != ".DS_Store" and "__pycache__" not in path.parts
    }


def stale_files() -> list[str]:
    """Files in `claude-app/` that differ from a fresh build."""
    with tempfile.TemporaryDirectory() as folder:
        fresh_folder = Path(folder) / APP_PLUGIN.name
        build_plugin(fresh_folder)
        fresh, kept = _files(fresh_folder), _files(APP_PLUGIN)
    return sorted(f"{APP_PLUGIN.name}/{path}" for path in fresh.keys() | kept.keys() if fresh.get(path) != kept.get(path))

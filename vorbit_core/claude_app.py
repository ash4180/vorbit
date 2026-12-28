"""Build the vorbit plugin for the Claude app in `claude-app/`.

In a chat, a skill can read only its own folder. So the app gets the
self-contained copies that `bundle_skills` makes, together as one plugin.
`.claude-plugin/marketplace.json` offers that plugin as `vorbit-app`.

Nothing in `claude-app/` is written by hand. This rebuilds it:
    python3 -m vorbit_core.project_skills --write
"""

from __future__ import annotations

import json
import re
import shutil
import tempfile
from pathlib import Path

from vorbit_core.bundle_skills import CANONICAL_SKILLS, REPO_ROOT, build_bundle

APP_PLUGIN = REPO_ROOT / "claude-app"

# These need a terminal, git and a project folder. A chat in the app has none of them.
NOT_IN_APP = frozenset({"implement", "implement-loop", "pr-watch", "prepare-pr", "qa", "review", "tutorial"})

DESCRIPTION = (
    "Vorbit for the Claude app: explore ideas, write requirements and task plans, draw concepts "
    "and prototypes, and work in Figma, FigJam, Webflow and Linear."
)
COMMAND = re.compile(r"`/vorbit:(?:[a-z]+:)?([a-z-]+)([^`\n]*)`")


def app_skills() -> list[str]:
    return sorted({path.parent.name for path in CANONICAL_SKILLS.glob("*/SKILL.md")} - NOT_IN_APP)


def _for_app(text: str) -> str:
    """Name each command the way the app knows it, and say which ones it does not have."""

    def command(match: re.Match[str]) -> str:
        name, arguments = match.groups()
        return f"`/vorbit:{name}{arguments}`" if name in app_skills() else f"{match.group(0)} (in Claude Code)"

    return COMMAND.sub(command, text).replace(
        "run `/mcp` to reconnect", "reconnect it in the app (Customize, then Connectors)"
    )


def build_plugin(target: Path) -> None:
    if target.exists():
        shutil.rmtree(target)
    for name in app_skills():
        for text_file in build_bundle(name, target / "skills").rglob("*.md"):
            text_file.write_text(_for_app(text_file.read_text()))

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

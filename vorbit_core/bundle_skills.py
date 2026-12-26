"""Build one self-contained download per skill.

A canonical skill reads shared files in `skills/_shared/` and sometimes another
skill (`../concept/`). A downloaded folder has neither, so this module copies
what each skill needs into its own folder and rewrites the paths:

    <name>/SKILL.md                     the skill
    <name>/references/, scripts/, ...   its own files
    <name>/references/shared/<path>     the shared files it reads
    <name>/references/skills/<other>/   another skill it uses. Its SKILL.md is
                                        renamed INSTRUCTIONS.md, so a download
                                        holds exactly one SKILL.md.

The copies sit in `references/`, and one line on top says where paths start.
With a top folder `_shared/` and no such line, the model looked for the shared
files outside the skill folder in 8 of 8 test chats. With both: in 0 of 12.

Usage:
    python3 -m vorbit_core.bundle_skills --out dist   # one folder and one zip per skill
"""

from __future__ import annotations

import argparse
import re
import shutil
import sys
import zipfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
CANONICAL_SKILLS = REPO_ROOT / "skills"
SHARED = (CANONICAL_SKILLS / "_shared").resolve()
REPO_URL = "https://github.com/ash4180/vorbit/blob/main/"

# implement-loop runs on a Claude Code Stop hook that only the plugin installs.
NOT_BUNDLED = frozenset({"implement-loop"})
HELPER_FILE = "INSTRUCTIONS.md"
SHARED_COPY = "references/shared"
SKILLS_COPY = "references/skills"
NOTICE_FILES = ("ATTRIBUTION.md", "LICENSE", "LICENSE.md", "NOTICE.md")
IGNORED = shutil.ignore_patterns("__pycache__", ".DS_Store")
# The Claude app refuses a skill whose header has any other field.
HEADER_FIELDS = frozenset({"name", "description", "license", "compatibility", "metadata", "allowed-tools"})

SHARED_LINK = re.compile(r"_shared/([\w./-]*[\w-])")
SIBLING_LINK = re.compile(r"[\w./-]+\.(?:md|py|json)")
SKILL_LINK = re.compile(r"(?<![\w./-])\.\./([a-z][\w-]*)/")


def _all_skills() -> set[str]:
    return {p.name for p in CANONICAL_SKILLS.iterdir() if (p / "SKILL.md").is_file()}


def skill_names() -> list[str]:
    return sorted(_all_skills() - NOT_BUNDLED)


def _texts(folder: Path) -> list[str]:
    return [path.read_text() for path in sorted(folder.rglob("*.md"))]


def skills_used(name: str) -> list[str]:
    """Other skills this skill reads, and the skills those read in turn."""
    known = _all_skills()
    found: set[str] = set()
    todo = [name]
    while todo:
        for text in _texts(CANONICAL_SKILLS / todo.pop()):
            for other in SKILL_LINK.findall(text):
                if other in known and other != name and other not in found:
                    found.add(other)
                    todo.append(other)
    return sorted(found)


def shared_used(folders: list[Path]) -> list[Path]:
    """Shared files the folders name, the shared files those name, and their notices."""
    todo = [SHARED / rel for folder in folders for text in _texts(folder) for rel in SHARED_LINK.findall(text)]
    found: set[Path] = set()
    while todo:
        path = todo.pop().resolve()
        if path in found or not path.exists() or not path.is_relative_to(SHARED):
            continue
        found.add(path)
        todo.extend(parent / notice for parent in path.parents if parent.is_relative_to(SHARED) for notice in NOTICE_FILES)
        for text_file in sorted(path.rglob("*.md")) if path.is_dir() else [path]:
            if text_file.suffix == ".md":
                todo.extend(text_file.parent / token for token in SIBLING_LINK.findall(text_file.read_text()))
    return sorted(found)


def rewrite(text: str, helpers: list[str], in_helper: bool) -> str:
    """Point a skill's paths at the copies inside its download folder."""
    to_shared = "../../shared/" if in_helper else f"{SHARED_COPY}/"
    to_skills = "../" if in_helper else f"{SKILLS_COPY}/"

    def helper_path(match: re.Match[str]) -> str:
        if match.group(1) not in helpers:
            return match.group(0)
        file = HELPER_FILE if match.group(2) else ""
        return f"{to_skills}{match.group(1)}/{file}"

    text = text.replace("**/skills/_shared/", f"**/{SHARED_COPY}/")
    text = re.sub(r"(?<![\w./-])(?:\.\./)?_shared/", to_shared, text)
    text = re.sub(r"(?<![\w./-])\.\./([a-z][\w-]*)/(SKILL\.md)?", helper_path, text)
    return re.sub(r"\]\((?:\.\./)+(?=skills/)", f"]({REPO_URL}", text)


def standalone_entry(text: str, file_name: str) -> str:
    """Keep only the header fields the app accepts, and say where paths start."""
    _, header, body = text.split("---\n", 2)
    kept, keep = [], True
    for line in header.splitlines(keepends=True):
        if not line[0].isspace():  # an indented line belongs to the field above it
            keep = line.split(":", 1)[0] in HEADER_FIELDS
        if keep:
            kept.append(line)
    paths = f"Every path in this file starts in this skill's own folder, next to this `{file_name}`."
    return f"---\n{''.join(kept)}---\n\n{paths}\n{body}"


def build_bundle(name: str, out: Path) -> Path:
    target = out / name
    if target.exists():
        shutil.rmtree(target)
    shutil.copytree(CANONICAL_SKILLS / name, target, ignore=IGNORED)

    helpers = skills_used(name)
    for helper in helpers:
        dest = target / SKILLS_COPY / helper
        shutil.copytree(CANONICAL_SKILLS / helper, dest, ignore=IGNORED)
        (dest / "SKILL.md").rename(dest / HELPER_FILE)

    for path in shared_used([CANONICAL_SKILLS / skill for skill in [name, *helpers]]):
        dest = target / SHARED_COPY / path.relative_to(SHARED)
        if path.is_dir():
            shutil.copytree(path, dest, ignore=IGNORED, dirs_exist_ok=True)
        else:
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, dest)

    for text_file in target.rglob("*.md"):
        if text_file.is_relative_to(target / SHARED_COPY):
            continue
        in_helper = text_file.is_relative_to(target / SKILLS_COPY)
        text_file.write_text(rewrite(text_file.read_text(), helpers, in_helper))
    for entry in [target / "SKILL.md", *(target / SKILLS_COPY / helper / HELPER_FILE for helper in helpers)]:
        entry.write_text(standalone_entry(entry.read_text(), entry.name))
    return target


def zip_bundle(folder: Path) -> Path:
    archive = folder.parent / f"{folder.name}.zip"
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as zipped:
        for path in sorted(folder.rglob("*")):
            if path.is_file():
                zipped.write(path, path.relative_to(folder.parent).as_posix())
    return archive


def build_all(out: Path) -> list[Path]:
    out.mkdir(parents=True, exist_ok=True)
    return [zip_bundle(build_bundle(name, out)) for name in skill_names()]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", type=Path, default=REPO_ROOT / "dist", help="folder for the bundles and zips")
    args = parser.parse_args(argv)
    zips = build_all(args.out)
    print(f"built {len(zips)} skill downloads in {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

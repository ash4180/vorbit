"""A downloaded skill must work without the rest of vorbit.

Each bundle is one folder (and one zip) that holds the skill, the shared files
it reads and any other skill it uses. Every path the instructions name must
exist inside that folder, and the folder must hold exactly one SKILL.md.
"""

from __future__ import annotations

import re
import zipfile
from pathlib import Path

import pytest

from vorbit_core import bundle_skills

REPO_ROOT = Path(__file__).resolve().parents[1]
CANONICAL_SKILLS = REPO_ROOT / "skills"
SKILL_NAMES = sorted(
    path.name for path in CANONICAL_SKILLS.iterdir() if (path / "SKILL.md").is_file()
)

# A path the instructions name: a shared file, a helper skill, or `../<skill>/`.
LINK = re.compile(
    r"(?<![\w./-])((?:\.\./)+[a-z_][\w-]*/[\w./-]*[\w-]|references/(?:shared|skills)/[\w./-]*[\w-])"
)


@pytest.fixture(scope="module")
def dist(tmp_path_factory) -> Path:
    out = tmp_path_factory.mktemp("dist")
    bundle_skills.build_all(out)
    return out


def _owner_root(bundle: Path, path: Path) -> Path:
    """Paths in a skill's text are relative to that skill's own folder."""
    relative = path.relative_to(bundle).parts
    if relative[:2] == ("references", "skills"):
        return bundle.joinpath(*relative[:3])
    return bundle


def test_every_skill_except_the_loop_gets_a_zip(dist):
    expected = [name for name in SKILL_NAMES if name not in bundle_skills.NOT_BUNDLED]
    assert sorted(path.stem for path in dist.glob("*.zip")) == expected


@pytest.mark.parametrize("name", [n for n in SKILL_NAMES if n not in bundle_skills.NOT_BUNDLED])
def test_bundle_holds_exactly_one_skill_file(dist, name):
    assert sorted(p.relative_to(dist / name).as_posix() for p in (dist / name).rglob("SKILL.md")) == [
        "SKILL.md"
    ]


@pytest.mark.parametrize("name", [n for n in SKILL_NAMES if n not in bundle_skills.NOT_BUNDLED])
def test_the_claude_app_accepts_the_header(dist, name):
    """The app refuses a skill with one unknown header field, with a name that
    is not its folder name, or with a description over 1,024 characters."""
    header = (dist / name / "SKILL.md").read_text().split("---\n")[1]
    fields = dict(re.findall(r"^([\w-]+):[ ]?(.*)$", header, re.M))
    assert set(fields) <= {"name", "description", "license", "compatibility", "metadata", "allowed-tools"}
    assert fields["name"] == name
    assert 0 < len(fields["description"]) <= 1024


@pytest.mark.parametrize("name", [n for n in SKILL_NAMES if n not in bundle_skills.NOT_BUNDLED])
def test_every_named_path_exists_inside_the_bundle(dist, name):
    bundle = dist / name
    missing = []
    for text_file in bundle.rglob("*.md"):
        owner = _owner_root(bundle, text_file)
        for link in LINK.findall(text_file.read_text()):
            first = link.lstrip("./").split("/", 1)[0]
            if first not in {"shared", "references", *SKILL_NAMES}:
                continue  # an example path such as ../etc/passwd, not a link
            candidates = [(owner / link).resolve(), (text_file.parent / link).resolve()]
            inside = [c for c in candidates if c.is_relative_to(bundle.resolve()) and c.exists()]
            if not inside:
                missing.append(f"{text_file.relative_to(bundle)}: {link}")
    assert not missing, "\n".join(missing)


@pytest.mark.parametrize("name", [n for n in SKILL_NAMES if n not in bundle_skills.NOT_BUNDLED])
def test_bundle_says_where_its_paths_start(dist, name):
    """Without the line on top, the model looked for `_shared/` outside the
    skill folder in 8 of 8 test chats and worked without the shared rules."""
    bundle = dist / name
    for entry in [bundle / "SKILL.md", *bundle.glob("references/skills/*/INSTRUCTIONS.md")]:
        body = entry.read_text().split("---\n", 2)[2].lstrip()
        assert body.startswith("Every path in this file starts in this skill's own folder"), entry
    leftovers = [str(p.relative_to(bundle)) for p in bundle.rglob("*.md") if re.search(r"_(?:shared|skills)/", p.read_text())]
    assert not leftovers, "\n".join(leftovers)


@pytest.mark.parametrize("name", [n for n in SKILL_NAMES if n not in bundle_skills.NOT_BUNDLED])
def test_zip_holds_one_folder_named_like_the_skill(dist, name):
    with zipfile.ZipFile(dist / f"{name}.zip") as archive:
        roots = {member.split("/", 1)[0] for member in archive.namelist()}
        assert roots == {name}
        assert f"{name}/SKILL.md" in archive.namelist()

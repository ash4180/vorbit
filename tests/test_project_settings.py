"""Where the chat message about a new pull request goes: one answer per person and project."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = "skills/_shared/scripts/project_settings.py"
MIRRORS = [f"{agent}/skills/vorbit-shared/references/scripts/project_settings.py" for agent in ("codex", "gemini")]


def call(repo: Path, home: Path, *arguments: str, script: str = SCRIPTS) -> tuple[int, dict]:
    done = subprocess.run(
        [sys.executable, "-B", str(ROOT / script), "pr-message", *arguments],
        cwd=repo, env={**os.environ, "HOME": str(home)}, capture_output=True, text=True,
    )
    print(done.stdout, done.stderr)
    return done.returncode, json.loads(done.stdout or "{}")


def set_origin(repo: Path, url: str) -> None:
    subprocess.run(["git", "remote", "set-url", "origin", url], cwd=repo, check=True)


@pytest.fixture
def repo(temp_project):
    subprocess.run(["git", "remote", "add", "origin", "git@github.com:ExampleOrg/Client.git"], cwd=temp_project, check=True)
    return temp_project


@pytest.mark.parametrize("script", [SCRIPTS, *MIRRORS])
def test_nobody_chose_yet_and_looking_writes_nothing(repo, temp_home, script):
    code, answer = call(repo, temp_home, script=script)

    assert (code, answer["pr_message"]) == (0, None)
    assert answer["file"] == str(temp_home / ".vorbit/projects/github.com/exampleorg/client/settings.json")
    assert not (temp_home / ".vorbit").exists()


def test_a_channel_is_saved_with_id_and_name_then_replaced(repo, temp_home):
    channel = {"to": "channel", "app": "discord", "id": "C123", "name": "reviews"}
    assert call(repo, temp_home, "--to", "channel", "--app", "Discord", "--id", "C123", "--name", "#reviews")[1]["pr_message"] == channel
    assert call(repo, temp_home)[1]["pr_message"] == channel

    call(repo, temp_home, "--to", "dm", "--app", "slack")
    assert call(repo, temp_home)[1]["pr_message"] == {"to": "dm", "app": "slack"}, "no old channel id stays behind"
    call(repo, temp_home, "--to", "none")
    assert call(repo, temp_home)[1]["pr_message"] == {"to": "none"}, "none is an answer, not a missing one"


def test_same_named_projects_keep_their_own_setting(repo, temp_home):
    call(repo, temp_home, "--to", "dm", "--app", "slack")
    set_origin(repo, "git@github.com:other/client.git")
    assert call(repo, temp_home)[1]["pr_message"] is None
    set_origin(repo, "https://github.com/exampleorg/client")
    assert call(repo, temp_home)[1]["pr_message"] == {"to": "dm", "app": "slack"}, "the https and ssh addresses are one project"


def test_other_settings_in_the_file_survive(repo, temp_home):
    path = Path(call(repo, temp_home, "--to", "dm", "--app", "slack")[1]["file"])
    path.write_text(json.dumps({"other": 1}))
    call(repo, temp_home, "--to", "none")
    assert json.loads(path.read_text()) == {"other": 1, "pr_message": {"to": "none"}}


@pytest.mark.parametrize("broken", ["{", "[]"])
def test_a_broken_file_is_reported_and_kept(repo, temp_home, broken):
    path = Path(call(repo, temp_home, "--to", "dm", "--app", "slack")[1]["file"])
    path.write_text(broken)
    code, answer = call(repo, temp_home, "--to", "none")
    assert code == 1 and str(path) in answer["error"]
    assert path.read_text() == broken


@pytest.mark.parametrize("arguments", [
    ["--to", "channel"], ["--to", "channel", "--app", "slack", "--id", "C1"], ["--to", "channel", "--id", "C1", "--name", "x"],
    ["--to", "dm"], ["--to", "dm", "--app", "slack", "--id", "C1"], ["--to", "none", "--app", "slack"], ["--app", "slack"],
    ["--id", "C1", "--name", "x"],
])
def test_half_an_answer_is_refused(repo, temp_home, arguments):
    assert call(repo, temp_home, *arguments)[0] == 2
    assert not (temp_home / ".vorbit").exists()

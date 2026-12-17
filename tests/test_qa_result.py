"""The QA run folder and its result file: private, checked, with a verdict the script decides."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
RESULT = ROOT / "skills/_shared/scripts/qa_result.py"
REVIEW = ROOT / "skills/qa/scripts/review_recording.py"
NOT_TESTED = ROOT / "skills/_shared/scripts/not_tested.py"

PLAN = """# QA Plan: Plants

Branch: feature
Updated: 2026-01-01

## Feature flows

- [ ] QA1: Add a plant
  1. Click "Add plant".
  You should see: the new plant in the list.
  Needs: nothing.
  Parallel: yes

- [x] QA2: Search a plant
  1. Type a name.
  You should see: only that plant.
  Result: Passed, 2026-01-01, agent

- [ ] QA3: Use it on a real phone
  1. Open the list on a phone.
  You should see: the list.
  **Needs human:** a real phone
"""


def call(repo: Path, home: Path, *arguments: object) -> tuple[int, dict]:
    done = subprocess.run(
        [sys.executable, "-B", str(RESULT), *map(str, arguments)],
        cwd=repo, env={**os.environ, "HOME": str(home)}, capture_output=True, text=True,
    )
    print(done.stdout, done.stderr)
    return done.returncode, json.loads(done.stdout)


@pytest.fixture
def repo(temp_project):
    def git(*arguments: str) -> None:
        subprocess.run(["git", "-c", "user.email=t@t", "-c", "user.name=t", *arguments], cwd=temp_project, check=True)

    git("checkout", "--quiet", "-b", "feature")
    (temp_project / "app.txt").write_text("app\n")
    git("add", "-A")
    git("commit", "--quiet", "-m", "init")
    git("remote", "add", "origin", "git@github.com-ash:VibraniumLabs/Client.git")
    return temp_project


@pytest.fixture
def run(repo, temp_home):
    code, started = call(repo, temp_home, "start", "--pr", 12)
    assert code == 0
    folder = Path(started["run"])
    (folder / "QA1-add.webm").write_bytes(b"clip")
    (folder / "bug1.png").write_bytes(b"picture")
    (folder / "batch1-results.json").write_text("{}")
    return folder


def check(**fields) -> dict:
    return {"id": "QA1", "name": "Add a plant", "result": "Passed", "clip": "QA1-add.webm", **fields}


def bug(**fields) -> dict:
    return {
        "number": 1, "title": "Save shows no loading sign", "check": "QA1", "origin": "branch", "kind": "function",
        "steps": ["Click Add plant.", "Type a name and click Save.", "You see nothing for 2 seconds. It should show a loading sign."],
        "bug_step": 3, "screenshot": "bug1.png", "box": 0, **fields,
    }


def write(repo: Path, home: Path, run: Path, checks: list, bugs: list | None = None, *extra: object,
          marked: bool = True, **top) -> tuple[int, dict]:
    draft = run / "draft.json"
    draft.write_text(json.dumps({"summary": "Adding a plant works.", "checks": checks, "bugs": bugs or [], **top}))
    if marked:
        # What mark_bugs.py leaves, after the draft is written: one marked picture per bug that has a box.
        for entry in bugs or []:
            if entry.get("box") is not None:
                (run / f"bug-{entry['number']}.png").write_bytes(b"marked picture")
    return call(repo, home, "write", "--run", run, "--draft", draft, *extra)


def test_a_run_folder_is_private_and_the_same_for_every_clone(repo, temp_home):
    code, started = call(repo, temp_home, "start", "--pr", 12)

    assert code == 0
    assert started["repo"] == "client", "the name comes from the remote, not from the folder"
    home = temp_home / ".vorbit" / "qa" / "github.com-ash" / "vibraniumlabs" / "client"
    assert Path(started["run"]).parent == home / "runs" / "pr-12"
    assert call(repo, temp_home, "home")[1]["home"] == str(home)
    assert not str(started["run"]).startswith(str(repo)), "QA files never live in the repository"
    assert (Path(started["run"]) / "run.json").is_file()

    again = call(repo, temp_home, "start", "--pr", 12)[1]
    assert again["run"] != started["run"], "an earlier run is never overwritten"
    assert Path(call(repo, temp_home, "start")[1]["run"]).parent.name == "feature", "without a PR the branch names the folder"


def test_same_named_projects_cannot_read_each_others_runs(repo, temp_home, run):
    assert write(repo, temp_home, run, [check()])[0] == 0
    for remote in ("https://github.com-ash/other/client.git", "git@other.test:VibraniumLabs/Client.git"):
        subprocess.run(["git", "remote", "set-url", "origin", remote], cwd=repo, check=True)
        assert call(repo, temp_home, "latest", "--pr", 12)[0] == 3
        assert call(repo, temp_home, "latest")[0] == 3

    remote = "https://user:dummy@github.com-ash/vibraniumlabs/client"
    subprocess.run(["git", "remote", "set-url", "origin", remote], cwd=repo, check=True)
    assert call(repo, temp_home, "latest")[1]["run"] == str(run)


def test_local_worktrees_share_settings_only_with_their_own_repo(repo, temp_home, tmp_path):
    subprocess.run(["git", "remote", "remove", "origin"], cwd=repo, check=True)
    other = tmp_path / "other" / repo.name
    subprocess.run(["git", "init", "-q", other], check=True)
    linked = tmp_path / "linked"
    subprocess.run(["git", "worktree", "add", "--detach", linked], cwd=repo, check=True)

    folder = call(repo, temp_home, "home")[1]["home"]
    assert call(linked, temp_home, "home")[1]["home"] == folder
    assert call(other, temp_home, "home")[1]["home"] != folder
    assert not Path(folder).exists(), "looking up settings must not start a run"


def test_a_clean_run_is_ready_and_leaves_the_three_files(repo, temp_home, run):
    code, written = write(repo, temp_home, run, [check()], playwright_reports=["batch1-results.json"])

    assert (code, written["verdict"]) == (0, "ready")
    result = json.loads((run / "qa-result.json").read_text())
    assert (result["repo"], result["pr"], result["branch"], result["mode"]) == ("client", 12, "feature", "pr")
    assert len(result["commit"]) == 40
    assert result["counts"] == {"Passed": 1, "Failed": 0, "Not done": 0}
    assert result["playwright_reports"] == ["batch1-results.json"]
    text = (run / "pr-text.md").read_text()
    assert text.startswith("## QA\n\n**Ready to merge.** Adding a plant works.")
    assert "| QA1: Add a plant | Passed |" in text
    assert "—" not in text and "–" not in text, "no long dash in text for other readers"
    assert str(temp_home) not in text, "the pull request text never shows a private path"


def test_the_review_recording_script_accepts_the_manifest(repo, temp_home, run):
    write(repo, temp_home, run, [check(), check(id="QA3", name="On a phone", result="Not done", reason="needs a real phone", cause="person", clip=None)])

    sys.dont_write_bytecode = True
    import importlib.util
    spec = importlib.util.spec_from_file_location("review_recording_for_result", REVIEW)
    review = importlib.util.module_from_spec(spec)
    sys.modules["review_recording_for_result"] = review
    spec.loader.exec_module(review)
    manifest = review.load_manifest(run / "review-manifest.json")
    assert manifest["verdict"] == "Ready"
    assert [flow["id"] for flow in manifest["flows"]] == ["QA1", "QA3"]


@pytest.mark.parametrize("fields, verdict, blocks", [
    ({}, "not_ready", True),
    ({"origin": "old", "number": 1}, "ready", False),
    ({"kind": "ux", "ux_check": "words"}, "not_ready", True),
    ({"fixed": True}, "ready", False),
])
def test_only_an_open_bug_from_this_branch_blocks(repo, temp_home, run, fields, verdict, blocks):
    failed = check(result="Failed", reason="step 3: no loading sign")
    if fields.get("fixed"):
        failed = check()
    code, written = write(repo, temp_home, run, [failed], [bug(**fields)])

    assert (code, written["verdict"]) == (0, verdict)
    result = json.loads((run / "qa-result.json").read_text())
    assert result["bugs"][0]["blocks"] is blocks
    assert result["bugs"][0]["screenshot"] == "bug1.png"


def test_an_open_bug_on_a_screen_needs_its_marked_picture(repo, temp_home, run):
    failed = [check(result="Failed", reason="step 3: no loading sign")]

    code, refused = write(repo, temp_home, run, failed, [bug(box=None)])
    assert code == 2 and any("needs 'screenshot' and 'box'" in error for error in refused["errors"]), refused

    code, refused = write(repo, temp_home, run, failed, [bug()], marked=False)
    assert code == 2 and any("no marked picture bug-1.png. Run mark_bugs.py" in error for error in refused["errors"]), refused

    code, written = write(repo, temp_home, run, failed, [bug()])
    assert code == 0
    assert written["marked"] == [str(run / "bug-1.png")]
    saved = json.loads((run / "qa-result.json").read_text())["bugs"][0]
    assert (saved["box"], saved["marked"]) == (0, "bug-1.png")


def test_a_marked_picture_drawn_before_the_draft_changed_is_refused(repo, temp_home, run):
    (run / "bug-1.png").write_bytes(b"marked picture")
    os.utime(run / "bug-1.png", (1, 1))

    code, refused = write(repo, temp_home, run, [check(result="Failed", reason="step 3: no loading sign")], [bug()], marked=False)

    assert code == 2 and any("Run mark_bugs.py again" in error for error in refused["errors"]), refused
    assert not (run / "qa-result.json").exists()


def test_a_fixed_bug_and_a_bug_of_a_test_command_need_no_picture(repo, temp_home, run):
    checks = [check(), check(id="QP1", name="Unit tests", result="Failed", reason="2 of 40 fail", kind="command", clip=None)]
    bugs = [bug(fixed=True, screenshot=None, box=None), bug(number=2, check="QP1", title="Two unit tests fail", screenshot=None, box=None)]

    code, _ = write(repo, temp_home, run, checks, bugs)

    assert code == 0
    assert [entry["marked"] for entry in json.loads((run / "qa-result.json").read_text())["bugs"]] == [None, None]


def test_a_before_picture_is_kept_with_its_bug_and_must_exist(repo, temp_home, run):
    """A thing that should stay the same changed: the bug carries a picture of the screen before the change."""
    failed = [check(result="Failed", reason="step 2: Reconnect is gone")]

    code, refused = write(repo, temp_home, run, failed, [bug(before="before-1.png")])
    assert code == 2 and any("bug 1 before picture: file is missing or empty" in error for error in refused["errors"]), refused

    (run / "before-1.png").write_bytes(b"the screen before the change")
    code, _ = write(repo, temp_home, run, failed, [bug(before="before-1.png"), bug(number=2, title="No error message")])
    assert code == 0
    saved = json.loads((run / "qa-result.json").read_text())["bugs"]
    assert [entry["before"] for entry in saved] == ["before-1.png", None]


def test_the_result_names_the_playwright_report_when_the_run_made_one(repo, temp_home, run):
    code, written = write(repo, temp_home, run, [check()])
    assert (code, written["report"]) == (0, None)

    (run / "report").mkdir()
    (run / "report/index.html").write_text("<html>")
    code, written = write(repo, temp_home, run, [check()])
    assert (code, written["report"]) == (0, str(run / "report"))
    assert json.loads((run / "qa-result.json").read_text())["report"] == "report"


def test_a_quick_ux_problem_never_blocks_and_the_check_stays_passed(repo, temp_home, run):
    code, written = write(repo, temp_home, run, [check()], [bug(kind="ux", ux_check="keyboard-and-focus", title="Escape does not close the form")])

    assert (code, written["verdict"]) == (0, "ready")
    text = (run / "pr-text.md").read_text()
    assert "**Bug 1: Escape does not close the form** (keyboard and focus; does not block)" in text
    assert "The bug is step 3." in text


def test_a_run_where_nothing_ran_is_not_tested(repo, temp_home, run):
    blocked = check(result="Not done", reason="cannot sign in as the admin account", cause="environment", clip=None)
    code, written = write(repo, temp_home, run, [blocked])

    assert (code, written["verdict"]) == (0, "not_tested")
    assert written["review_manifest"] is None, "no clip, no review recording"
    assert "**Not tested.**" in (run / "pr-text.md").read_text()


@pytest.mark.parametrize("checks, bugs, problem", [
    ([check(clip=None)], [], "A pass needs a recording"),
    ([check(clip="missing.webm")], [], "file is missing or empty"),
    ([check(result="Failed", reason="broken")], [], "Failed needs an open bug"),
    ([check(result="Failed")], [bug()], "Failed needs a reason"),
    ([check(result="Not done", reason="no phone", clip=None)], [], "needs a cause"),
    ([check()], [bug()], "cannot be Passed"),
    ([check(result="Failed", reason="broken")], [bug(kind="ux")], "needs ux_check"),
    ([check(result="Failed", reason="broken")], [bug(check="QA9")], "must name a check of this run"),
    ([check(result="Failed", reason="broken")], [bug(bug_step=9)], "bug_step must be"),
    ([check(result="Failed", reason="broken")], [bug(number=2), bug(number=1, origin="old")], "from this branch first"),
    ([check(), check()], [], "appears twice"),
    ([], [], "at least one check"),
])
def test_a_draft_that_does_not_add_up_is_refused_and_writes_nothing(repo, temp_home, run, checks, bugs, problem):
    code, refused = write(repo, temp_home, run, checks, bugs)

    assert code == 2
    assert any(problem in error for error in refused["errors"]), refused["errors"]
    assert not (run / "qa-result.json").exists()
    assert not (run / "pr-text.md").exists()


def test_the_plan_gets_each_result_and_the_not_tested_list_follows(repo, temp_home, run):
    plan = repo / "qa-plan.md"
    plan.write_text(PLAN)
    checks = [
        check(),
        check(id="QA2", name="Search a plant", result="Failed", reason="step 1: every plant stays", clip=None),
        check(id="QA3", name="Use it on a real phone", result="Not done", reason="needs a real phone", cause="person", clip=None),
    ]
    code, _ = write(repo, temp_home, run, checks, [bug(check="QA2")], "--plan", plan)

    assert code == 0
    text = plan.read_text()
    day = json.loads((run / "qa-result.json").read_text())["finished_at"][:10]
    assert f"- [x] QA1: Add a plant\n  1. Click \"Add plant\".\n  You should see: the new plant in the list.\n  Needs: nothing.\n  Parallel: yes\n  Result: Passed, {day}, agent, [Watch]({run / 'QA1-add.webm'})" in text
    assert f"- [ ] QA2: Search a plant\n  1. Type a name.\n  You should see: only that plant.\n  Result: Failed (step 1: every plant stays), {day}, agent\n" in text
    assert text.count("Result:") == 3, "an old result line is replaced, not kept beside the new one"
    assert f"  **Needs human:** a real phone\n  Result: Not done (needs a real phone), {day}, agent" in text
    assert f"Updated: {day}" in text

    listed = subprocess.run([sys.executable, "-B", str(NOT_TESTED), "block", "--plan", "qa-plan.md"], cwd=repo, capture_output=True, text=True)
    assert listed.returncode == 0, listed.stdout
    assert "Search a plant (QA2, Failed: step 1: every plant stays)" in listed.stdout
    assert "Use it on a real phone (QA3, Not done: needs a real phone)" in listed.stdout
    assert "Add a plant" not in listed.stdout


def test_a_check_the_plan_does_not_have_is_refused(repo, temp_home, run):
    plan = repo / "qa-plan.md"
    plan.write_text(PLAN)
    code, refused = write(repo, temp_home, run, [check(id="QA7")], [], "--plan", plan)

    assert code == 2
    assert "the plan has no check named QA7" in refused["errors"]
    assert plan.read_text() == PLAN


def test_latest_finds_the_run_and_says_when_the_code_moved_on(repo, temp_home, run):
    assert call(repo, temp_home, "latest")[0] == 3, "a run with no result is not a finished run"

    write(repo, temp_home, run, [check()])
    code, found = call(repo, temp_home, "latest")
    assert (code, found["fresh"], found["verdict"]) == (0, True, "ready")
    assert found["pr_text"] == str(run / "pr-text.md")

    (repo / "app.txt").write_text("changed\n")
    subprocess.run(["git", "-c", "user.email=t@t", "-c", "user.name=t", "commit", "--quiet", "-am", "more"], cwd=repo, check=True)
    assert call(repo, temp_home, "latest", "--pr", 12)[1]["fresh"] is False
    assert call(repo, temp_home, "latest", "--pr", 99)[0] == 3


def commit_all(repo: Path, message: str) -> str:
    subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
    subprocess.run(["git", "-c", "user.email=t@t", "-c", "user.name=t", "commit", "--quiet", "-m", message], cwd=repo, check=True)
    return subprocess.run(["git", "rev-parse", "HEAD"], cwd=repo, capture_output=True, text=True, check=True).stdout.strip()


def test_a_draft_that_leaves_out_a_check_of_the_plan_is_refused(repo, temp_home, run):
    """A re-test after a push cannot say ready while an earlier failed check is left out."""
    plan = repo / "qa-plan.md"
    plan.write_text(PLAN)
    code, refused = write(repo, temp_home, run, [check()], [], "--plan", plan)

    assert code == 2
    assert any("leaves out the plan's QA2, QA3" in error for error in refused["errors"]), refused["errors"]
    assert plan.read_text() == PLAN
    assert not (run / "qa-result.json").exists()


def test_a_re_test_keeps_the_result_of_a_check_it_did_not_run_again(repo, temp_home, run, tmp_path):
    plan = repo / "qa-plan.md"
    plan.write_text(PLAN)
    old_clip = tmp_path / "old-run" / "qa2-search.webm"
    old_clip.parent.mkdir()
    old_clip.write_bytes(b"old clip")
    checks = [
        check(),
        check(id="QA2", name="Search a plant", clip=str(old_clip), commit="abc1234def5678"),
        check(id="QA3", name="Use it on a real phone", result="Not done", reason="needs a real phone", cause="person", clip=None),
    ]
    code, _ = write(repo, temp_home, run, checks, [], "--plan", plan)

    assert code == 0
    text = plan.read_text()
    assert "- [x] QA2: Search a plant\n  1. Type a name.\n  You should see: only that plant.\n  Result: Passed, 2026-01-01, agent\n" in text, "a kept result keeps its own date"
    result = json.loads((run / "qa-result.json").read_text())
    assert result["checks"][1]["commit"] == "abc1234def5678"
    assert result["checks"][1]["clip"] == str(old_clip), "the clip of the earlier run is still named"
    assert "| QA2: Search a plant | Passed | result kept from `abc1234` |" in (run / "pr-text.md").read_text()

    code, refused = write(repo, temp_home, run, [check(commit="the last one")])
    assert code == 2 and any("commit must be" in error for error in refused["errors"])


def test_ready_is_not_said_over_checks_that_nobody_ran(repo, temp_home, run):
    not_done = check(id="QA2", name="Search a plant", result="Not done", reason="the search test could not run", cause="test", clip=None)
    code, written = write(repo, temp_home, run, [check(), not_done])

    assert (code, written["verdict"]) == (0, "ready"), "the verdict rule stays: no bug blocks"
    text = (run / "pr-text.md").read_text()
    assert "**No blocking bug, but 1 of 2 checks was not tested.**" in text
    assert "Ready to merge" not in text


def test_the_result_names_the_code_as_it_was_when_the_run_ended(repo, temp_home, run):
    """A fix made during the run is part of what was tested."""
    (repo / "app.txt").write_text("fixed during the run\n")
    fix = commit_all(repo, "fix")
    (repo / "new-screen.txt").write_text("not committed yet\n")
    write(repo, temp_home, run, [check()])

    result = json.loads((run / "qa-result.json").read_text())
    assert result["commit"] == fix, "not the commit the run started on"
    assert result["uncommitted"] is True
    assert "plus changes not committed then" in (run / "pr-text.md").read_text()
    status = subprocess.run(["git", "status", "--porcelain"], cwd=repo, capture_output=True, text=True).stdout
    assert status == "?? new-screen.txt\n", "reading the files never stages anything"


def test_a_result_stays_fresh_when_the_same_files_get_a_new_commit_id(repo, temp_home, run):
    """Committing the tested files, or a rebase, gives a new commit id for the same code."""
    (repo / "new-screen.txt").write_text("not committed yet\n")
    write(repo, temp_home, run, [check()])
    tested = commit_all(repo, "the tested files")

    found = call(repo, temp_home, "latest")[1]
    assert (found["fresh"], found["changed_files"]) == (True, [])

    (repo / "app.txt").write_text("changed after QA\n")
    (repo / "docs.md").write_text("a doc\n")
    commit_all(repo, "after QA")
    found = call(repo, temp_home, "latest")[1]
    assert (found["fresh"], found["changed_files"]) == (False, ["app.txt", "docs.md"])
    assert call(repo, temp_home, "latest", "--head", tested)[1]["fresh"] is True, "--head compares with a named commit"

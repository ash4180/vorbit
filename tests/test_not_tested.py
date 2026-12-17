"""The shared not_tested script: checks a PR skips stay listed until a release tests them."""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "skills/_shared/scripts/not_tested.py"

PLAN = """# QA Plan: Billing

Source: prd.md
Branch: feature
Updated: 2026-12-02

## US-001: Upgrade

### Story flows

- [x] QA1: Upgrade from Free with a new card
  1. Open Billing.
  You should see: "Card saved".
  Needs: admin.
  Parallel: yes
  Result: Passed, 2026-12-02, agent, [Watch](qa-screenshots/a.webm)

- [ ] QA2: Card declined on the first charge
  1. Save the card.
  You should see: "Card declined".
  Result: Failed (step 1: the plan started, then stopped), 2026-12-02, agent, [Watch](qa-screenshots/b.webm)

- [ ] QA3: Notification sound
  **Needs human:** a real phone
  Result: Not done (needs a person), 2026-12-02, agent

- [ ] QA4: Invoice list stays stable
  1. Refresh.

## Automated checks

- [ ] QP1: run `npx playwright test a.spec.ts`. You should see: all tests pass. Covers: QA1
- suggested: no spec covers QA2

## Open items

- Not in this plan: Small screens (size limit)
- TBD-001: a second workspace. Who: Ash. Impact: QA4.
"""


def git(repo: Path, *args: str) -> str:
    done = subprocess.run(
        ["git", "-c", "user.name=t", "-c", "user.email=t@t", *args],
        cwd=repo, capture_output=True, text=True, check=True,
    )
    return done.stdout.strip()


def commit(repo: Path, name: str) -> str:
    (repo / name).write_text(name)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", name)
    return git(repo, "rev-parse", "HEAD")


def run(repo: Path, *arguments: object) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "-B", str(SCRIPT), *map(str, arguments)], cwd=repo, capture_output=True, text=True,
    )


@pytest.fixture
def repo(temp_project):
    commit(temp_project, "base.txt")
    git(temp_project, "branch", "-M", "main")
    git(temp_project, "tag", "v1")
    git(temp_project, "checkout", "-q", "-b", "feature")
    return temp_project


def block(repo: Path, plan: str = PLAN, body: str | None = None) -> str:
    (repo / "qa-plan.md").write_text(plan)
    arguments: list[object] = ["block", "--plan", "qa-plan.md"]
    if body is not None:
        (repo / "body.md").write_text(body)
        arguments += ["--pr-body", "body.md"]
    done = run(repo, *arguments)
    assert done.returncode == 0, done.stdout + done.stderr
    return done.stdout


def items(text: str) -> list[str]:
    return [line for line in text.splitlines() if line.startswith("- ")]


# --- block: what the PR text lists -----------------------------------------------------------


def test_lists_every_check_that_did_not_pass_with_its_reason(repo):
    assert items(block(repo)) == [
        "- NT1: Card declined on the first charge (QA2, Failed: step 1: the plan started, then stopped)",
        "- NT2: Notification sound (QA3, Not done: needs a person)",
        "- NT3: Invoice list stays stable (QA4, not run)",
        "- NT4: run `npx playwright test a.spec.ts` (QP1, not run)",
        "- NT5: Small screens (not in the plan: size limit)",
    ]


def test_the_block_names_the_commit_it_was_made_for(repo):
    head = git(repo, "rev-parse", "HEAD")
    text = block(repo)
    assert text.startswith(f"<!-- not-tested {head} -->\n")
    assert text.rstrip().endswith("<!-- /not-tested -->")


def test_says_so_when_every_check_passed(repo):
    plan = "Branch: feature\n\n- [x] QA1: One task\n  Result: Passed, 2026-12-02, agent\n"
    text = block(repo, plan)
    assert items(text) == []
    assert "Every planned check passed." in text


def test_a_tick_without_a_passed_result_is_not_a_pass(repo):
    plan = (
        "Branch: feature\n\n- [x] QA1: One task\n\n"
        "- [x] QA2: Other task\n  Result: Failed (step 2: blank page), 2026-12-02, agent\n"
    )
    assert items(block(repo, plan)) == [
        "- NT1: One task (QA1, ticked with no result)",
        "- NT2: Other task (QA2, Failed: step 2: blank page)",
    ]


def test_a_pass_whose_steps_changed_is_listed_again(repo):
    plan = (
        "Branch: feature\n\n- [ ] QA1: One task\n"
        "  Result: Passed, 2026-12-01, agent, [Watch](a.webm) (steps changed since)\n"
    )
    assert items(block(repo, plan)) == ["- NT1: One task (QA1, steps changed since it passed)"]


def test_a_box_without_an_id_still_counts(repo):
    plan = "Branch: feature\n\n- [ ] Try it on a tablet\n"
    assert items(block(repo, plan)) == ["- NT1: Try it on a tablet (not run)"]


def test_a_plan_where_no_check_can_be_read_is_an_error(repo):
    (repo / "qa-plan.md").write_text("Branch: feature\n\n* QA1: One task\n")
    done = run(repo, "block", "--plan", "qa-plan.md")
    assert done.returncode == 1
    assert "no checks" in json.loads(done.stdout)["error"]


def test_a_since_plan_with_no_checks_is_fine(repo):
    plan = "Branch: feature\n\n## New changes\n\nNo checks: only one code comment changed.\n"
    assert items(block(repo, plan)) == []


def test_another_branchs_plan_is_refused(repo):
    (repo / "qa-plan.md").write_text(PLAN.replace("Branch: feature", "Branch: other"))
    done = run(repo, "block", "--plan", "qa-plan.md")
    assert done.returncode == 1
    assert "other" in json.loads(done.stdout)["error"]


# --- block: updating the list that is already in the PR text -----------------------------------


def test_an_update_drops_passed_checks_and_keeps_the_numbers_of_the_rest(repo):
    body = "## Summary\n\n" + block(repo) + "\n## Test plan\n- [ ] not part of the list\n"
    passed = PLAN.replace(
        "Result: Failed (step 1: the plan started, then stopped), 2026-12-02",
        "Result: Passed, 2026-12-03",
    ).replace("- [ ] QA2", "- [x] QA2")
    assert items(block(repo, passed, body))[0] == "- NT2: Notification sound (QA3, Not done: needs a person)"
    assert len(items(block(repo, passed, body))) == 4


def test_a_check_the_new_plan_does_not_hold_stays_listed(repo):
    body = block(repo)
    since_plan = "Branch: feature\n\n## New changes\n\n- [ ] QA2: A different flow\n  Result: Not done (not reached), 2026-12-03, agent\n"
    text = items(block(repo, since_plan, body))
    assert text[0] == "- NT1: Card declined on the first charge (QA2, Failed: step 1: the plan started, then stopped)"
    assert text[-1] == "- NT6: A different flow (QA2, Not done: not reached)"
    assert len(text) == 6


def test_a_pass_does_not_remove_a_different_check_with_a_longer_name(repo):
    body = "<!-- not-tested abc1234 -->\n- NT1: Upgrade (mobile) (QA1, not run)\n<!-- /not-tested -->\n"
    plan = "Branch: feature\n\n- [x] QA2: Upgrade\n  Result: Passed, 2026-12-02, agent\n"
    assert items(block(repo, plan, body)) == ["- NT1: Upgrade (mobile) (QA1, not run)"]


def test_two_checks_with_one_name_stay_listed_until_both_pass(repo):
    plan = (
        "Branch: feature\n\n- [ ] QA1: Members page\n\n"
        "- [x] QR1: Members page\n  Result: Passed, 2026-12-02, agent\n"
    )
    assert items(block(repo, plan, block(repo, plan))) == ["- NT1: Members page (QA1, not run)"]


def test_a_result_in_free_words_keeps_its_words_and_drops_the_evidence(repo):
    plan = "Branch: feature\n\n- [ ] QA1: One task\n  Result: Skipped for now, 2026-12-02, agent, [Watch](qa-screenshots/a.webm)\n"
    assert items(block(repo, plan)) == ["- NT1: One task (QA1, Skipped for now)"]


def test_a_line_a_person_added_to_the_list_stays(repo):
    body = "<!-- not-tested abc1234 -->\r\n- NT1: Old one (not run)\r\n- Try it on an iPad\r\n<!-- /not-tested -->\r\n"
    plan = "Branch: feature\n\n- [x] QA1: One task\n  Result: Passed, 2026-12-02, agent\n"
    assert items(block(repo, plan, body)) == ["- NT1: Old one (not run)", "- NT2: Try it on an iPad"]


# --- collect: what the release must test -------------------------------------------------------


def pr(number: int, body: str, merge: str, head: str = "h", **extra) -> dict:
    return {
        "number": number, "title": f"Change {number}", "url": f"https://example.test/pull/{number}",
        "body": body, "headRefOid": head, "mergeCommit": {"oid": merge},
        "headRefName": f"branch-{number}", "baseRefName": "main", **extra,
    }


def listed(head: str, *lines: str) -> str:
    return "## Not tested yet\n\n" + "\n".join([f"<!-- not-tested {head} -->", *lines, "<!-- /not-tested -->", ""])


def collect(repo: Path, prs: list[dict], *arguments: object, code: int = 0) -> dict:
    (repo.parent / "prs.json").write_text(json.dumps(prs))
    done = run(repo, "collect", "--prs", repo.parent / "prs.json", "--since", "v1", *arguments)
    assert done.returncode == code, done.stdout + done.stderr
    return json.loads(done.stdout)


def test_every_skipped_check_of_the_merged_prs_is_collected(repo):
    first, second = commit(repo, "a.txt"), commit(repo, "b.txt")
    result = collect(repo, [
        pr(12, listed("h", "- NT1: Notification sound (QA3, Not done: needs a person)"), first),
        pr(13, listed("h", "- NT2: Small screens (not in the plan: size limit)"), second),
    ])
    assert [(i["ref"], i["item"]) for i in result["must_test"]] == [
        ("PR #12 NT1", "Notification sound (QA3, Not done: needs a person)"),
        ("PR #13 NT2", "Small screens (not in the plan: size limit)"),
    ]
    assert result["must_test"][0]["url"] == "https://example.test/pull/12"
    assert (result["no_list"], result["changed_after_list"], result["commits_without_pr"]) == ([], [], [])


def test_prs_of_an_earlier_release_are_left_out(repo):
    released = git(repo, "rev-parse", "v1")
    merged = commit(repo, "a.txt")
    result = collect(repo, [
        pr(1, listed("h", "- NT1: Already released (not run)"), released),
        pr(2, listed("h", "- NT1: Waiting (not run)"), merged),
    ])
    assert [i["ref"] for i in result["must_test"]] == ["PR #2 NT1"]


def test_a_pr_merged_into_another_prs_branch_is_collected_too(repo):
    merged = commit(repo, "squashed.txt")
    result = collect(repo, [
        pr(2, listed("h", "- NT1: Outer (not run)"), merged, headRefName="outer"),
        pr(3, listed("h", "- NT1: Inner (not run)"), "0" * 40, baseRefName="outer", headRefName="inner"),
        pr(4, listed("h", "- NT1: Innermost (not run)"), "1" * 40, baseRefName="inner"),
    ])
    assert [i["ref"] for i in result["must_test"]] == ["PR #2 NT1", "PR #3 NT1", "PR #4 NT1"]


def test_gaps_in_the_lists_are_named(repo):
    first, second, third = commit(repo, "a.txt"), commit(repo, "b.txt"), commit(repo, "direct.txt")
    result = collect(repo, [
        pr(5, "No list here", first),
        pr(6, listed("old", "- NT1: One (not run)"), second, head="new"),
    ])
    assert [p["number"] for p in result["no_list"]] == [5]
    assert [p["number"] for p in result["changed_after_list"]] == [6]
    assert result["commits_without_pr"] == [{"sha": third, "subject": "direct.txt"}]


def test_a_null_body_counts_as_no_list(repo):
    merged = commit(repo, "a.txt")
    assert [p["number"] for p in collect(repo, [pr(5, None, merged)])["no_list"]] == [5]


def test_a_list_that_lost_its_end_mark_is_still_read(repo):
    merged = commit(repo, "a.txt")
    body = "<!-- not-tested h -->\n- NT1: One (not run)\n\n## Test plan\n- [ ] not part of the list\n"
    assert [i["item"] for i in collect(repo, [pr(5, body, merged)])["must_test"]] == ["One (not run)"]


def test_two_lines_with_the_same_number_are_both_kept(repo):
    merged = commit(repo, "a.txt")
    body = listed("h", "- NT1: One (not run)", "- NT1: Two (not run)")
    assert [i["ref"] for i in collect(repo, [pr(5, body, merged)])["must_test"]] == ["PR #5 NT1", "PR #5 NT2"]


def test_a_release_plan_that_misses_an_item_fails(repo):
    merged = commit(repo, "a.txt")
    prs = [pr(12, listed("h", "- NT1: One (not run)", "- NT11: Two (not run)"), merged)]
    plan = repo / "release-plan.md"

    plan.write_text("- [ ] QA1: Two\n  From: PR #12 NT11\n")
    assert collect(repo, prs, "--plan", plan, code=3)["missing_from_plan"] == ["PR #12 NT1"]

    plan.write_text("- [ ] QA1: One and two\n  From: PR #12 NT1, PR #12 NT11\n")
    assert collect(repo, prs, "--plan", plan)["missing_from_plan"] == []


def test_a_ref_outside_a_from_line_does_not_count_as_planned(repo):
    merged = commit(repo, "a.txt")
    plan = repo / "release-plan.md"
    plan.write_text("## Open items\n\n- PR #12 NT1 was dropped\n")
    result = collect(repo, [pr(12, listed("h", "- NT1: One (not run)"), merged)], "--plan", plan, code=3)
    assert result["missing_from_plan"] == ["PR #12 NT1"]


@pytest.mark.parametrize("arguments", [["--since", "v9"], ["--since", "v1", "--head", "nope"]])
def test_an_unknown_release_point_is_an_error(repo, arguments):
    (repo.parent / "prs.json").write_text("[]")
    done = run(repo, "collect", "--prs", repo.parent / "prs.json", *arguments)
    assert done.returncode == 1
    assert "is not a commit" in json.loads(done.stdout)["error"]


# --- the skills that use it --------------------------------------------------------------------


@pytest.mark.parametrize("skill", ["prepare-pr", "qa"])
def test_the_skills_call_the_script_by_a_path_that_exists(skill):
    canonical = ROOT / "skills" / skill / "SKILL.md"
    projected = [ROOT / agent / "skills/vorbit-shared/workflows" / f"{skill}.md" for agent in ("codex", "gemini")]
    for document in (canonical, *projected):
        paths = re.findall(r"python3 (\.\./\S+/not_tested\.py)", document.read_text())
        assert paths, f"{document} does not call not_tested.py"
        for path in paths:
            assert (document.parent / path).resolve().is_file(), (document, path)
        if skill == "qa":
            result_step = document.read_text().split("## Step 6: Result")[1]
            assert re.search(r"not_tested\.py block --plan [^\n]+ --pr-body ", result_step), document
            assert "## Not tested yet" in result_step

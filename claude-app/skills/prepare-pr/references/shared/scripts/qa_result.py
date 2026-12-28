#!/usr/bin/env python3
"""A QA run's private folder and its small result file.

Every flow runs through Playwright, so the main result is Playwright's own JSON
report. This script adds what Playwright cannot know: the judged result of each
check, the bugs (old or new, a UX check or a function), the plain words for the
reader, and the pull request and commit. It also decides the verdict, so no
model has to.

Everything lives in ~/.vorbit/qa/<repo>/, outside every worktree. It never goes
to GitHub. Run the script inside the repository.

  home
      Prints the project's private folder without creating a run.

  start [--pr <number>] [--mode pr|release]
      Makes a new run folder, ~/.vorbit/qa/<repo>/runs/<pr-N or branch>/<time>/,
      and prints JSON with "home" and "run".

  write --run <folder> --draft <draft.json> [--plan <qa-plan.md>]
      Checks the draft, then writes into the run folder:
        qa-result.json        the result file (fields below)
        pr-text.md            the "## QA" section for the pull request text
        review-manifest.json  input for review_recording.py, when a check has a clip
      With --plan it also sets each check's box and Result line in the plan, and
      the draft must then hold every check of the plan.
      qa-result.json is written last: a run folder that has it is a finished run.
      Exit 2 prints every problem of the draft as JSON, and writes nothing.

  latest [--pr <number>] [--head <commit>]
      Prints JSON for the newest finished run of this branch (or that pull
      request): its paths, its commit, "changed_files" (the files that differ
      between the tested files and --head, default HEAD) and "fresh" (true when
      no file differs). Exit 3 when there is none.

The draft, written by the session that judged the run:
  summary             1 to 3 short sentences in plain words
  title, ticket       optional; the title defaults to the pull request or branch
  assumed             optional list: choices made without asking
  playwright_reports  the Playwright JSON reports of this run, paths in the run folder
  kept_tests          optional list: flow test files kept in the project
  checks[]            id (QA1), name, result (Passed | Failed | Not done), reason,
                      cause (Not done only: test | data | person | environment | skipped),
                      clip (the recording), kind (optional: command | person, no recording),
                      commit (optional: the earlier commit of a result this run kept
                      and did not test again; the plan keeps that check's lines)
  bugs[]              number, title, check (the check's id), origin (branch | old),
                      kind (function | ux), ux_check (one of the 12, for kind ux),
                      steps (list of short sentences), bug_step (which step shows it),
                      fixed (optional, true when this run fixed it),
                      screenshot and box: needed for an open bug on a screen. box is the
                      `n` of one part in the screenshot's boxes file. mark_bugs.py draws
                      bug-<number>.png from them, before write
                      before (optional): a picture of the same screen before the change,
                      for a thing that should have stayed the same

qa-result.json holds the draft plus: schema_version, repo, pr, branch, mode,
started_at, finished_at, plan, verdict, counts, "blocks" and "marked" (the marked
picture) on each bug, "report" (the Playwright HTML report, when the run made one), and the
code that was tested, read when the result is written: commit (HEAD), tree (the
git tree of the files as they were, committed or not) and uncommitted.
  verdict  ready       no open bug from this branch blocks, and a check ran
           not_ready   an open bug from this branch blocks the merge
           not_tested  no check passed or failed
  A bug blocks when it is from this branch, not fixed, and is a function bug or
  one of the 6 main UX checks. Old bugs and the 6 quick UX checks never block.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

EXIT_ERROR, EXIT_BAD_DRAFT, EXIT_NO_RUN = 1, 2, 3
SCHEMA_VERSION = 1
RESULTS = ("Passed", "Failed", "Not done")
CAUSES = ("test", "data", "person", "environment", "skipped")
NO_CLIP_KINDS = ("command", "person")
MAIN_UX = {
    "consistent": "consistent with the design system",
    "nothing-extra": "nothing extra",
    "words": "words on the screen",
    "layout": "placement, spacing and alignment",
    "feedback-and-state": "feedback after an action, and the right state",
    "needed-information": "the needed information is there",
}
QUICK_UX = {
    "long-text": "long text",
    "keyboard-and-focus": "keyboard and focus",
    "screen-size": "screen size",
    "confirm-before-delete": "confirm before delete",
    "empty-state": "empty state",
    "error-message": "error message",
}
VERDICT_LINES = {"ready": "Ready to merge.", "not_ready": "Not ready.", "not_tested": "Not tested."}
VERDICT_CARDS = {"ready": "Ready", "not_ready": "Not ready", "not_tested": "Not tested"}
CHECK_ID = re.compile(r"^Q[A-Z]+\d+$")
PLAN_CHECK = re.compile(r"^(\s*)- \[[ xX]\] (Q[A-Z]+\d+): ")
PLAN_RESULT = re.compile(r"^\s+Result:")
PLAN_UPDATED = re.compile(r"^Updated:.*$", re.MULTILINE)


class Problem(Exception):
    pass


def git(*args: str, env: dict[str, str] | None = None) -> str:
    done = subprocess.run(["git", *args], capture_output=True, text=True, env=env)
    if done.returncode != 0:
        raise Problem(f"git {' '.join(args[:3])} failed: {done.stderr.strip()}")
    return done.stdout.strip()


def tree_of_files(worktree: str) -> str:
    """The git tree of the files as they are now, committed or not.

    A commit id changes with every rebase. The tree does not, so it says whether
    the tested files are still the files of the branch. The real index stays as it is.
    """
    with tempfile.TemporaryDirectory() as folder:
        index = Path(folder) / "index"
        real = Path(git("-C", worktree, "rev-parse", "--path-format=absolute", "--git-path", "index"))
        if real.is_file():
            shutil.copy(real, index)
        env = {**os.environ, "GIT_INDEX_FILE": str(index)}
        git("-C", worktree, "add", "-A", env=env)
        return git("-C", worktree, "write-tree", env=env)


def project_folder(area: str) -> Path:
    """The project's folder in ~/.vorbit/<area>/, outside every worktree.

    Share by remote host and path, or by common Git directory for local projects.
    """
    root = Path.home() / ".vorbit" / area
    remote = subprocess.run(["git", "remote", "get-url", "origin"], capture_output=True, text=True).stdout.strip()
    if "://" not in remote:
        remote = re.sub(r"^([^/:]+):", r"ssh://\1/", remote)
    url = urlsplit(remote)
    if not url.hostname or url.scheme == "file":
        common = git("rev-parse", "--path-format=absolute", "--git-common-dir")
        key = hashlib.sha256(common.encode()).hexdigest()[:20]
        return root / "local" / key / Path(common).parent.name

    host = url.hostname if url.port is None else f"{url.hostname}:{url.port}"
    parts = url.path.strip("/").lower().removesuffix(".git").split("/")
    if any(part in ("", ".", "..") for part in (host, *parts)):
        raise Problem("invalid repository path in origin")
    return root.joinpath(host, *parts)


def qa_home() -> Path:
    return project_folder("qa")


def home(args: argparse.Namespace) -> int:
    print(json.dumps({"home": str(qa_home())}))
    return 0


def now() -> datetime:
    """Local time with its offset, so the date in a text is the reader's date."""
    return datetime.now().astimezone()


def write_json(path: Path, data: dict[str, Any]) -> None:
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(json.dumps(data, indent=2) + "\n")
    temporary.replace(path)


# --- start --------------------------------------------------------------------------------------


def start(args: argparse.Namespace) -> int:
    branch = git("branch", "--show-current")
    target = f"pr-{args.pr}" if args.pr else re.sub(r"[^A-Za-z0-9._-]+", "-", branch or "detached")
    stamp = now().strftime("%Y-%m-%d-%H%M%S")
    folder = qa_home()
    parent = folder / "runs" / target
    run, suffix = parent / stamp, 1
    while run.exists():
        suffix += 1
        run = parent / f"{stamp}-{suffix}"
    run.mkdir(parents=True)
    identity = {
        "schema_version": SCHEMA_VERSION, "repo": folder.name, "pr": args.pr, "branch": branch,
        "commit": git("rev-parse", "HEAD"), "mode": args.mode,
        "started_at": now().isoformat(timespec="seconds"), "worktree": git("rev-parse", "--show-toplevel"),
    }
    write_json(run / "run.json", identity)
    print(json.dumps({"home": str(folder), "run": str(run), **identity}, indent=2))
    return 0


# --- the draft ------------------------------------------------------------------------------------


def file_in_run(run: Path, value: Any, what: str, errors: list[str]) -> str | None:
    """The path as kept in the result: inside the run folder when it is there."""
    if value in (None, ""):
        return None
    path = (run / str(value)).resolve()
    if not path.is_file() or path.stat().st_size == 0:
        errors.append(f"{what}: file is missing or empty: {value}")
        return str(value)
    return str(path.relative_to(run)) if path.is_relative_to(run) else str(path)


def read_checks(draft: dict[str, Any], run: Path, errors: list[str]) -> list[dict[str, Any]]:
    checks = []
    for raw in draft.get("checks") or []:
        name = str(raw.get("id", "?"))
        if not CHECK_ID.match(name):
            errors.append(f"check {name}: the id must look like QA1")
        if name in [check["id"] for check in checks]:
            errors.append(f"check {name}: appears twice")
        if not str(raw.get("name") or "").strip():
            errors.append(f"check {name}: needs a name")
        result, kind, cause = raw.get("result"), raw.get("kind"), raw.get("cause")
        if result not in RESULTS:
            errors.append(f"check {name}: result must be one of {', '.join(RESULTS)}")
        if result in ("Failed", "Not done") and not str(raw.get("reason") or "").strip():
            errors.append(f"check {name}: {result} needs a reason")
        if kind not in (None, *NO_CLIP_KINDS):
            errors.append(f"check {name}: kind must be one of {', '.join(NO_CLIP_KINDS)}")
        if (result == "Not done") != (cause is not None) or cause not in (None, *CAUSES):
            errors.append(f"check {name}: Not done, and only Not done, needs a cause: {', '.join(CAUSES)}")
        commit = raw.get("commit")
        if commit is not None and not (isinstance(commit, str) and re.fullmatch(r"[0-9a-f]{7,40}", commit)):
            errors.append(f"check {name}: commit must be the commit id of the earlier result")
        clip = file_in_run(run, raw.get("clip"), f"check {name} clip", errors)
        if result == "Passed" and not clip and kind not in NO_CLIP_KINDS:
            errors.append(f"check {name}: Passed without a clip. A pass needs a recording.")
        checks.append({
            "id": name, "name": raw.get("name"), "result": result, "reason": raw.get("reason") or "",
            "cause": cause, "clip": clip, "kind": kind, "commit": commit,
        })
    if not checks:
        errors.append("the draft needs at least one check")
    return checks


def marked_picture(run: Path, raw: dict[str, Any], draft_time: float, label: str, errors: list[str]) -> str | None:
    """The picture a reader of the pull request sees: the screenshot with the bug's box and number on it."""
    box, name = raw.get("box"), f"bug-{raw.get('number')}.png"
    if not raw.get("screenshot") or isinstance(box, bool) or not isinstance(box, int) or box < 0:
        errors.append(f"{label}: an open bug on a screen needs 'screenshot' and 'box', the `n` of a part in its boxes file")
    elif not (run / name).is_file() or (run / name).stat().st_size == 0:
        errors.append(f"{label}: no marked picture {name}. Run mark_bugs.py, then write again")
    elif (run / name).stat().st_mtime < draft_time:
        errors.append(f"{label}: the draft changed after {name} was drawn. Run mark_bugs.py again")
    else:
        return name
    return None


def read_bugs(draft: dict[str, Any], run: Path, checks: list[dict[str, Any]], draft_time: float,
              errors: list[str]) -> list[dict[str, Any]]:
    results = {check["id"]: check["result"] for check in checks}
    on_a_screen = {check["id"] for check in checks if check["kind"] is None}
    bugs = []
    for raw in draft.get("bugs") or []:
        number, kind, origin, ux_check = raw.get("number"), raw.get("kind"), raw.get("origin"), raw.get("ux_check")
        label = f"bug {number}"
        if not isinstance(number, int) or number < 1 or number in [bug["number"] for bug in bugs]:
            errors.append(f"{label}: the number must be a whole number used once")
        if not str(raw.get("title") or "").strip():
            errors.append(f"{label}: needs a title")
        if raw.get("check") not in results:
            errors.append(f"{label}: 'check' must name a check of this run")
        if origin not in ("branch", "old"):
            errors.append(f"{label}: origin must be branch or old")
        if kind not in ("function", "ux"):
            errors.append(f"{label}: kind must be function or ux")
        if (kind == "ux") != (ux_check is not None) or ux_check not in (None, *MAIN_UX, *QUICK_UX):
            errors.append(f"{label}: a ux bug, and only a ux bug, needs ux_check: {', '.join([*MAIN_UX, *QUICK_UX])}")
        steps, bug_step = raw.get("steps"), raw.get("bug_step")
        if not isinstance(steps, list) or not steps or not all(isinstance(step, str) and step.strip() for step in steps):
            errors.append(f"{label}: steps must be a list of short sentences")
        elif not isinstance(bug_step, int) or not 1 <= bug_step <= len(steps):
            errors.append(f"{label}: bug_step must be the number of one of its steps")
        fixed = raw.get("fixed") is True
        blocks = origin == "branch" and not fixed and (kind == "function" or ux_check in MAIN_UX)
        if blocks and results.get(raw.get("check")) == "Passed":
            errors.append(f"{label}: it blocks the merge, so check {raw.get('check')} cannot be Passed")
        needs_picture = not fixed and raw.get("check") in on_a_screen
        bugs.append({
            "number": number, "title": raw.get("title"), "check": raw.get("check"), "origin": origin, "kind": kind,
            "ux_check": ux_check, "steps": steps, "bug_step": bug_step, "fixed": fixed, "blocks": blocks,
            "screenshot": file_in_run(run, raw.get("screenshot"), f"{label} screenshot", errors),
            "box": raw.get("box"),
            "before": file_in_run(run, raw.get("before"), f"{label} before picture", errors),
            "marked": marked_picture(run, raw, draft_time, label, errors) if needs_picture else None,
        })
    branch_numbers = [bug["number"] for bug in bugs if bug["origin"] == "branch" and isinstance(bug["number"], int)]
    old_numbers = [bug["number"] for bug in bugs if bug["origin"] == "old" and isinstance(bug["number"], int)]
    if branch_numbers and old_numbers and max(branch_numbers) > min(old_numbers):
        errors.append("bugs: number the bugs from this branch first, then the old ones")
    open_checks = {bug["check"] for bug in bugs if not bug["fixed"]}
    for check in checks:
        if check["result"] == "Failed" and check["id"] not in open_checks:
            errors.append(f"check {check['id']}: Failed needs an open bug that names it")
    return bugs


def verdict_of(checks: list[dict[str, Any]], bugs: list[dict[str, Any]]) -> str:
    if any(bug["blocks"] for bug in bugs):
        return "not_ready"
    if not any(check["result"] in ("Passed", "Failed") for check in checks):
        return "not_tested"
    return "ready"


# --- the files a run leaves -------------------------------------------------------------------------


def bug_heading(bug: dict[str, Any]) -> str:
    kind = "function" if bug["kind"] == "function" else {**MAIN_UX, **QUICK_UX}[bug["ux_check"]]
    if bug["fixed"]:
        effect = "fixed in this run"
    elif bug["origin"] == "old":
        effect = "was there before this branch, does not block"
    else:
        effect = "blocks the merge" if bug["blocks"] else "does not block"
    old = ", old" if bug["origin"] == "old" else ""
    return f"**Bug {bug['number']}{old}: {bug['title']}** ({kind}; {effect})"


def headline(result: dict[str, Any]) -> str:
    """The first words a reader sees. "Ready" is never said over checks nobody ran."""
    blocking = sum(bug["blocks"] for bug in result["bugs"])
    if blocking:
        return f"Not ready: {blocking} bug{'s' if blocking != 1 else ''} from this branch."
    not_done, total = result["counts"]["Not done"], len(result["checks"])
    if result["verdict"] == "ready" and not_done:
        return f"No blocking bug, but {not_done} of {total} checks {'was' if not_done == 1 else 'were'} not tested."
    return VERDICT_LINES[result["verdict"]]


def pr_text(result: dict[str, Any]) -> str:
    counts, bugs = result["counts"], result["bugs"]
    tested = f"Tested commit `{result['commit'][:7]}` on {result['finished_at'][:10]}."
    if result["uncommitted"]:
        tested = f"Tested on {result['finished_at'][:10]}: commit `{result['commit'][:7]}` plus changes not committed then."
    lines = [
        "## QA", "", f"**{headline(result)}** {result['summary']}", "",
        f"{tested} "
        f"{len(result['checks'])} checks: {counts['Passed']} passed, {counts['Failed']} failed, {counts['Not done']} not done.",
        "", "| Check | Result | Note |", "|---|---|---|",
    ]
    for check in result["checks"]:
        numbers = ", ".join(f"Bug {bug['number']}" for bug in bugs if bug["check"] == check["id"])
        kept = f"result kept from `{check['commit'][:7]}`" if check["commit"] else ""
        note = "; ".join(part for part in (numbers, check["reason"] if check["result"] != "Passed" else "", kept) if part)
        lines.append(f"| {check['id']}: {check['name']} | {check['result']} | {note.replace('|', '/')} |")
    for bug in bugs:
        lines += ["", bug_heading(bug), "", "To see it:", ""]
        lines += [f"{index}. {step}" for index, step in enumerate(bug["steps"], 1)]
        lines += ["", f"The bug is step {bug['bug_step']}."]
    if result.get("assumed"):
        lines += ["", "Chosen without asking:", "", *[f"- {line}" for line in result["assumed"]]]
    return "\n".join(lines) + "\n"


def review_manifest(result: dict[str, Any], title: str) -> dict[str, Any]:
    flows = [
        {key: check[key] for key in ("id", "name", "result", "reason", "clip", "kind", "commit")}
        for check in result["checks"]
    ]
    return {
        "title": title, "commit": result["commit"][:7], "ticket": result.get("ticket"),
        "verdict": VERDICT_CARDS[result["verdict"]], "flows": flows,
    }


def plan_with_results(plan: str, checks: list[dict[str, Any]], run: Path, day: str) -> str:
    """The plan text with the box and Result line of each check this run tested.

    The plan and the draft must hold the same checks, so a check that failed
    before cannot drop out of a later result. A check with a "commit" was not
    tested again: its lines stay as they are.
    """
    by_id = {check["id"]: check for check in checks}
    lines = plan.splitlines()
    in_plan = [found[2] for line in lines if (found := PLAN_CHECK.match(line))]
    unknown = sorted(set(by_id) - set(in_plan))
    if unknown:
        raise Problem(f"the plan has no check named {', '.join(unknown)}")
    left_out = [name for name in in_plan if name not in by_id]
    if left_out:
        raise Problem(
            f"the draft leaves out the plan's {', '.join(left_out)}: give each a result, "
            "or copy it from the last result file with its commit"
        )
    out: list[str] = []
    index = 0
    while index < len(lines):
        found = PLAN_CHECK.match(lines[index])
        check = by_id.get(found[2]) if found else None
        if not check or check["commit"]:
            out.append(lines[index])
            index += 1
            continue
        box = "x" if check["result"] == "Passed" else " "
        out.append(re.sub(r"\[[ xX]\]", f"[{box}]", lines[index], count=1))
        index += 1
        indent = found[1] + "  "
        while index < len(lines) and lines[index].startswith(indent) and lines[index].strip():
            if not PLAN_RESULT.match(lines[index]):
                out.append(lines[index])
            index += 1
        text = check["result"] if check["result"] == "Passed" else f"{check['result']} ({check['reason']})"
        watch = f", [Watch]({(run / check['clip']).resolve()})" if check["clip"] else ""
        out.append(f"{indent}Result: {text}, {day}, agent{watch}")
    text = "\n".join(out) + ("\n" if plan.endswith("\n") else "")
    return PLAN_UPDATED.sub(f"Updated: {day}", text, count=1)


def write(args: argparse.Namespace) -> int:
    run = args.run.resolve()
    try:
        identity = json.loads((run / "run.json").read_text())
        draft = json.loads(args.draft.read_text())
    except (OSError, ValueError) as error:
        raise Problem(f"cannot read the run or the draft: {error}")

    errors: list[str] = []
    if not str(draft.get("summary") or "").strip():
        errors.append("the draft needs a summary")
    checks = read_checks(draft, run, errors)
    bugs = read_bugs(draft, run, checks, args.draft.stat().st_mtime, errors)
    reports = [file_in_run(run, report, "playwright report", errors) for report in draft.get("playwright_reports") or []]
    finished = now()
    day = finished.strftime("%Y-%m-%d")
    plan_text = None
    if args.plan and not errors:
        try:
            plan_text = plan_with_results(args.plan.read_text(), checks, run, day)
        except (OSError, Problem) as error:
            errors.append(str(error))
    if errors:
        print(json.dumps({"errors": errors}, indent=2))
        return EXIT_BAD_DRAFT

    worktree = identity["worktree"]
    commit, tree = git("-C", worktree, "rev-parse", "HEAD"), tree_of_files(worktree)
    result = {
        **{key: identity[key] for key in ("schema_version", "repo", "pr", "branch", "mode", "started_at")},
        "commit": commit, "tree": tree, "uncommitted": tree != git("-C", worktree, "rev-parse", "HEAD^{tree}"),
        "finished_at": finished.isoformat(timespec="seconds"),
        "plan": str(args.plan.resolve()) if args.plan else None,
        "verdict": verdict_of(checks, bugs),
        "counts": {name: sum(check["result"] == name for check in checks) for name in RESULTS},
        "summary": draft["summary"].strip(), "ticket": draft.get("ticket"), "assumed": draft.get("assumed") or [],
        "checks": checks, "bugs": bugs, "playwright_reports": reports, "kept_tests": draft.get("kept_tests") or [],
        "report": "report" if (run / "report/index.html").is_file() else None,
    }
    title = draft.get("title") or (f"PR #{identity['pr']}" if identity["pr"] else identity["branch"])
    (run / "pr-text.md").write_text(pr_text(result))
    has_clip = any(check["clip"] for check in checks)
    if has_clip:
        write_json(run / "review-manifest.json", review_manifest(result, title))
    if plan_text is not None:
        args.plan.write_text(plan_text)
    write_json(run / "qa-result.json", result)
    print(json.dumps({
        "result": str(run / "qa-result.json"), "pr_text": str(run / "pr-text.md"),
        "review_manifest": str(run / "review-manifest.json") if has_clip else None,
        "report": str(run / "report") if result["report"] else None,
        "marked": [str(run / bug["marked"]) for bug in bugs if bug["marked"]],
        "verdict": result["verdict"], "counts": result["counts"],
    }, indent=2))
    return 0


# --- latest -----------------------------------------------------------------------------------------


def changed_since(tree: str, head: str) -> list[str] | None:
    """The files that differ between the tested files and a commit. None when git no longer has them."""
    done = subprocess.run(["git", "diff", "--name-only", tree, head], capture_output=True, text=True)
    return done.stdout.split("\n")[:-1] if done.returncode == 0 else None


def latest(args: argparse.Namespace) -> int:
    branch, head = git("branch", "--show-current"), git("rev-parse", args.head)
    found = []
    for path in (qa_home() / "runs").glob("*/*/qa-result.json"):
        result = json.loads(path.read_text())
        if (result["pr"] == args.pr) if args.pr else (result["branch"] == branch):
            found.append((result["finished_at"], path, result))
    if not found:
        print(json.dumps({"error": f"no finished QA run for {f'PR #{args.pr}' if args.pr else branch}"}))
        return EXIT_NO_RUN
    _, path, result = max(found, key=lambda item: item[0])
    changed = changed_since(result["tree"], head)
    print(json.dumps({
        "run": str(path.parent), "result": str(path), "pr_text": str(path.parent / "pr-text.md"),
        "verdict": result["verdict"], "commit": result["commit"], "head": head,
        "changed_files": changed, "fresh": changed == [],
    }, indent=2))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="action", required=True)
    commands.add_parser("home").set_defaults(handler=home)
    starter = commands.add_parser("start")
    starter.add_argument("--pr", type=int)
    starter.add_argument("--mode", choices=("pr", "release"), default="pr")
    starter.set_defaults(handler=start)
    writer = commands.add_parser("write")
    writer.add_argument("--run", type=Path, required=True)
    writer.add_argument("--draft", type=Path, required=True)
    writer.add_argument("--plan", type=Path)
    writer.set_defaults(handler=write)
    finder = commands.add_parser("latest")
    finder.add_argument("--pr", type=int)
    finder.add_argument("--head", default="HEAD")
    finder.set_defaults(handler=latest)
    args = parser.parse_args()
    try:
        return args.handler(args)
    except Problem as error:
        print(json.dumps({"error": str(error)}))
        return EXIT_ERROR


if __name__ == "__main__":
    sys.exit(main())

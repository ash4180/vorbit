#!/usr/bin/env python3
"""Checks a pull request did not test, kept until a release tests them.

Read-only. Run it inside the repository.

  block --plan <qa-plan.md> [--pr-body <file>] [--head <ref>]
      Prints the list for the pull request text: every check of the plan without
      a Passed result, and every `Not in this plan` line. With --pr-body, an item
      already in that text stays listed, under its number, until the plan holds a
      check with the same name that passed.

  collect --since <ref> [--head <ref>] [--prs <file>] [--plan <qa-plan.md>]
      Prints JSON: the listed items of every pull request merged in
      <since>..<head>, plus the pull requests with no list, those that got
      commits after their list was made, and commits that came from no pull
      request. --prs reads saved `gh pr list` JSON instead of calling gh. With
      --plan, exits 3 when an item has no `From: PR #<n> NT<n>` line in that plan.

Exit codes: 0 done, 1 error (JSON with "error"), 3 items missing from --plan.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

EXIT_ERROR, EXIT_MISSING = 1, 3
PR_FIELDS = "number,title,url,body,headRefOid,headRefName,baseRefName,mergeCommit"
PR_LIMIT = 1000
# A stacked PR can merge into its parent long before the parent reaches the release.
LOOKBACK_DAYS = 90

CHECK = re.compile(r"^- \[([ xX])\] (?:(Q[A-Z]+\d+): )?(.+)$")
RESULT = re.compile(r"^\s+Result:\s*(.+)$")
RESULT_TEXT = re.compile(r"^(Failed|Not done)\s*(?:\((.*)\))?$")
EVIDENCE = re.compile(r",\s*\d{4}-\d{2}-\d{2}")
DETAILS = re.compile(r" \((?:Q[A-Z]+\d+, |not run\)|not in the plan|ticked|box not|steps changed|failed|not done)", re.IGNORECASE)
LEFT_OUT = re.compile(r"^\s*(?:- )?Not in this plan: (.+?)(?: \(([^()]*)\))?\s*$")
BRANCH = re.compile(r"^Branch:\s*(.+?)\s*$", re.MULTILINE)
LIST = re.compile(r"<!-- not-tested(?: (\S+))? -->\n(.*?)(?=<!-- /not-tested -->|^## |\Z)", re.DOTALL | re.MULTILINE)
ITEM = re.compile(r"^- (?:NT(\d+): )?(.+?)\s*$")
FROM = re.compile(r"^\s*From:(.*)$", re.MULTILINE)
REF = re.compile(r"PR #\d+ NT\d+")


class Problem(Exception):
    pass


def run(*command: str) -> subprocess.CompletedProcess:
    try:
        return subprocess.run(command, capture_output=True, text=True, errors="replace")
    except FileNotFoundError:
        raise Problem(f"{command[0]} is not installed")


def git(*args: str) -> str:
    done = run("git", "--no-optional-locks", *args)
    if done.returncode != 0:
        raise Problem(f"git {args[0]} failed: {done.stderr.strip()}")
    return done.stdout.strip()


def commit_sha(ref: str) -> str:
    done = run("git", "rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}")
    if done.returncode != 0:
        raise Problem(f"{ref} is not a commit in this repository")
    return done.stdout.strip()


def key(name: str) -> str:
    return " ".join(name.split()).casefold()


# --- the plan ---------------------------------------------------------------------------------


def reason(ticked: bool, result: str | None) -> str | None:
    """Why a check does not count as passed; None when it passed."""
    if result is None:
        return "ticked with no result" if ticked else "not run"
    if result.startswith("Passed"):
        if ticked:
            return None
        return "steps changed since it passed" if "steps changed since" in result else "box not ticked"
    text = EVIDENCE.split(result)[0].strip()
    parts = RESULT_TEXT.match(text)
    if not parts:
        return text
    return f"{parts[1]}: {parts[2]}" if parts[2] else parts[1]


def read_plan(text: str) -> list[tuple[str, str | None]]:
    """(name, text for the list) of each check; the text is None when it passed."""
    checks: list[dict[str, Any]] = []
    left_out: list[tuple[str, str | None]] = []
    for line in text.splitlines():
        check, result, skipped = CHECK.match(line), RESULT.match(line), LEFT_OUT.match(line)
        if check:
            name = check[3].split(". You should see:")[0].strip()
            checks.append({"ticked": check[1] != " ", "id": check[2], "name": name, "result": None})
        elif result and checks:
            checks[-1]["result"] = result[1].strip()
        elif skipped:
            why = f"not in the plan: {skipped[2]}" if skipped[2] else "not in the plan"
            left_out.append((skipped[1], f"{skipped[1]} ({why})"))
    if not checks and not re.search(r"^No checks:", text, re.MULTILINE):
        raise Problem("no checks found in the plan")

    read = []
    for check in checks:
        why = reason(check["ticked"], check["result"])
        details = ", ".join(part for part in (check["id"], why) if part)
        read.append((check["name"], f"{check['name']} ({details})" if why else None))
    return read + left_out


def check_branch(text: str) -> None:
    planned, current = BRANCH.search(text), git("branch", "--show-current")
    if planned and current and planned[1] != current:
        raise Problem(f"the plan belongs to branch {planned[1]}, not {current}")


# --- the list in the pull request text ----------------------------------------------------------


def read_list(body: str | None) -> tuple[str | None, dict[int, str]] | None:
    """(commit the list was made for, items by number); None when the text has no list."""
    found = list(LIST.finditer((body or "").replace("\r\n", "\n")))
    if not found:
        return None
    lines = [ITEM.match(line) for match in found for line in match[2].splitlines()]
    items: dict[int, str] = {}
    unnumbered = []
    for line in filter(None, lines):
        number = int(line[1]) if line[1] else None
        if number is None or number in items:
            unnumbered.append(line[2])
        else:
            items[number] = line[2]
    for text in unnumbered:
        items[max(items, default=0) + 1] = text
    return found[0][1], items


def same_check(item: str, name: str) -> bool:
    """The item is the name alone, or the name and this script's own details."""
    item, name = key(item), key(name)
    return item == name or (item.startswith(name) and bool(DETAILS.match(item, len(name))))


def merge(old: dict[int, str], checks: list[tuple[str, str | None]]) -> dict[int, str]:
    items = dict(old)
    passed_first = sorted(checks, key=lambda check: check[1] is not None)
    for name, text in passed_first:
        number = next((n for n, item in old.items() if same_check(item, name)), None)
        if text is not None:
            items[number or max([*items, *old], default=0) + 1] = text
        elif number is not None:
            items.pop(number, None)
    return dict(sorted(items.items()))


def block(args: argparse.Namespace) -> int:
    plan = args.plan.read_text()
    check_branch(plan)
    previous = read_list(args.pr_body.read_text()) if args.pr_body else None
    items = merge(previous[1] if previous else {}, read_plan(plan))
    lines = [f"- NT{number}: {text}" for number, text in items.items()] or ["Every planned check passed."]
    print("\n".join([f"<!-- not-tested {commit_sha(args.head)} -->", *lines, "<!-- /not-tested -->"]))
    return 0


# --- the release ----------------------------------------------------------------------------------


def merged_prs(since: str) -> list[dict[str, Any]]:
    committed = datetime.fromtimestamp(int(git("log", "-1", "--format=%ct", since)), timezone.utc)
    start = (committed - timedelta(days=LOOKBACK_DAYS)).date()
    done = run(
        "gh", "pr", "list", "--state", "merged", "--search", f"merged:>={start}",
        "--limit", str(PR_LIMIT), "--json", PR_FIELDS,
    )
    if done.returncode != 0:
        raise Problem(f"gh pr list failed: {done.stderr.strip()}")
    prs = json.loads(done.stdout)
    if len(prs) >= PR_LIMIT:
        raise Problem(f"more than {PR_LIMIT} merged pull requests since {start}; name a later --since")
    return prs


def in_release(prs: list[dict[str, Any]], commits: set[str]) -> list[dict[str, Any]]:
    """PRs whose merge is in the release, and PRs merged into the branch of one of those."""
    picked = {pr["number"]: pr for pr in prs if (pr["mergeCommit"] or {}).get("oid") in commits}
    while True:
        branches = {pr["headRefName"] for pr in picked.values()}
        more = [pr for pr in prs if pr["number"] not in picked and pr["baseRefName"] in branches]
        if not more:
            return [picked[number] for number in sorted(picked)]
        picked.update((pr["number"], pr) for pr in more)


def collect(args: argparse.Namespace) -> int:
    since, head = commit_sha(args.since), commit_sha(args.head)
    prs = json.loads(args.prs.read_text()) if args.prs else merged_prs(since)
    prs = in_release(prs, set(git("rev-list", f"{since}..{head}").split()))

    must_test, no_list, changed = [], [], []
    for pr in prs:
        facts = {field: pr[field] for field in ("number", "title", "url")}
        found = read_list(pr["body"])
        if found is None:
            no_list.append(facts)
            continue
        made_for, items = found
        if made_for != pr["headRefOid"]:
            changed.append(facts)
        must_test += [{"ref": f"PR #{pr['number']} NT{n}", "item": text, **facts} for n, text in items.items()]

    from_prs = {(pr["mergeCommit"] or {}).get("oid") for pr in prs}
    own_line = git("log", "--first-parent", "--format=%H%x1f%s", f"{since}..{head}").splitlines()
    direct = [dict(zip(("sha", "subject"), line.split("\x1f", 1))) for line in own_line]
    result: dict[str, Any] = {
        "since": since,
        "head": head,
        "must_test": must_test,
        "no_list": no_list,
        "changed_after_list": changed,
        "commits_without_pr": [commit for commit in direct if commit["sha"] not in from_prs],
    }
    if args.plan:
        planned = {ref for line in FROM.findall(args.plan.read_text()) for ref in REF.findall(line)}
        result["missing_from_plan"] = [item["ref"] for item in must_test if item["ref"] not in planned]
    print(json.dumps(result, indent=2))
    return EXIT_MISSING if result.get("missing_from_plan") else 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)

    one = commands.add_parser("block", help="the list for the pull request text")
    one.add_argument("--plan", type=Path, required=True)
    one.add_argument("--pr-body", type=Path, help="the pull request's current text")
    one.add_argument("--head", default="HEAD")
    one.set_defaults(run=block)

    every = commands.add_parser("collect", help="the items a release must test")
    every.add_argument("--since", required=True, help="the last release users have")
    every.add_argument("--head", default="HEAD", help="the release to test")
    every.add_argument("--prs", type=Path, help=f"saved `gh pr list --json {PR_FIELDS}`")
    every.add_argument("--plan", type=Path, help="the release plan to check for a From line per item")
    every.set_defaults(run=collect)

    args = parser.parse_args()
    try:
        return args.run(args)
    except (Problem, OSError, json.JSONDecodeError) as error:
        print(json.dumps({"error": str(error)}))
        return EXIT_ERROR


if __name__ == "__main__":
    sys.exit(main())

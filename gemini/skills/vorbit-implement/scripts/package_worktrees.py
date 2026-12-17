#!/usr/bin/env python3
"""Create and update the package worktrees of one parallel implement run.

Run it inside the parent worktree. The parent's committed HEAD is the start of
every package.

Usage:
  python3 package_worktrees.py create --run-dir <dir> --ticket <id> <package>...
  python3 package_worktrees.py sync --run-dir <dir>

create makes one Orca child worktree per package, named <ticket>-<package> on
branch wip/<ticket>-<package>, shown under the parent worktree in Orca. Orca
adds the files its repo settings name and runs the repo's Orca setup in each
package's Setup tab. When the repo has a setup command, create waits for every
setup and reads its real exit code in that tab. A package whose worktree
already exists is reused, and a setup that passed before is not waited on
again, so a re-run finishes a create that stopped halfway. It makes
<run-dir>/<package>/ and writes <run-dir>/worktrees.json.

sync fast-forwards a package to the parent's HEAD only while its worker is
still in Prepare (no <run-dir>/<package>/worker-session.json, or phase
"prepare") and its worktree has no changes. Every other package is skipped
with the reason; it gets the change at merge.

Prints one JSON object. Exits 1 when the parent is not ready or a package
failed.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

PACKAGE_NAME = re.compile(r"^[a-z0-9][a-z0-9-]*$")
RUNNER_LINE = re.compile(r"^(?P<prompt>.*\S)\s+bash\s+\S*setup-runner\.sh\s*$")
EXIT_LINE = re.compile(r"^vorbit-setup-exit:(?P<code>\d+)\s*$")
EXIT_ECHO = 'echo "vorbit-setup-exit:$?"'
STATE_FILE = "worktrees.json"
SETUP_TIMEOUT_SECONDS = 30 * 60
POLL_SECONDS = 3


class RunError(Exception):
    pass


def run_git(cwd: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["git", "--no-optional-locks", *args], cwd=cwd, capture_output=True, text=True,
    )


def git(cwd: Path, *args: str) -> str:
    done = run_git(cwd, *args)
    if done.returncode != 0:
        raise RunError(f"git {' '.join(args)} failed in {cwd}: {done.stderr.strip()}")
    return done.stdout.strip()


def orca(*args: str, cwd: Path | None = None) -> dict[str, Any]:
    command = [os.environ.get("ORCA_CLI_COMMAND") or "orca", *args, "--json"]
    try:
        done = subprocess.run(command, cwd=cwd, capture_output=True, text=True)
    except FileNotFoundError as error:
        raise RunError(f"Orca CLI not found ({command[0]}); parallel packages need Orca") from error
    try:
        reply = json.loads(done.stdout)
    except json.JSONDecodeError:
        reply = {}
    if done.returncode != 0 or not reply.get("ok"):
        raise RunError(f"orca {' '.join(args[:2])} failed: {(done.stderr or done.stdout).strip()}")
    return reply["result"]


def has_changes(worktree: Path) -> bool:
    return git(worktree, "status", "--porcelain") != ""


def read_parent() -> dict[str, str]:
    root = Path(git(Path.cwd(), "rev-parse", "--show-toplevel"))
    branch = git(root, "branch", "--show-current")
    if not branch:
        raise RunError("the parent worktree is not on a branch")
    return {"worktree": str(root), "branch": branch, "head": git(root, "rev-parse", "HEAD")}


def worktrees_by_branch(parent: Path) -> dict[str, Path]:
    found: dict[str, Path] = {}
    path: Path | None = None
    for line in git(parent, "worktree", "list", "--porcelain").splitlines():
        if line.startswith("worktree "):
            path = Path(line[len("worktree "):])
        elif line.startswith("branch refs/heads/") and path is not None:
            found[line[len("branch refs/heads/"):]] = path
    return found


def setup_command(parent: Path) -> str:
    repo_id = orca("worktree", "show", "--worktree", f"path:{parent}")["worktree"]["repoId"]
    repo = orca("repo", "show", "--repo", f"id:{repo_id}")["repo"]
    return ((repo.get("hookSettings") or {}).get("scripts") or {}).get("setup") or ""


def orca_create(parent: Path, name: str, branch: str, base: str, setup: str) -> Path:
    result = orca(
        "worktree", "create", "--name", name, "--branch", branch, "--base-branch", base,
        "--parent-worktree", f"path:{parent}", "--setup", setup, cwd=parent,
    )
    return Path(result["worktree"]["path"])


def terminal_lines(handle: str, *window: str) -> list[str]:
    return orca("terminal", "read", "--terminal", handle, *window)["terminal"]["tail"]


def advance_setup(job: dict[str, Any]) -> bool:
    """Move one package's setup check a step. True once its exit code is known."""
    package = job["package"]
    if job["terminal"] is None:
        terminals = orca("terminal", "list", "--worktree", f"path:{package['worktree']}")["terminals"]
        job["terminal"] = next((t["handle"] for t in terminals if t.get("title") == "Setup"), None)
        if job["terminal"] is None:
            return False
    if job["prompt"] is None:
        for line in terminal_lines(job["terminal"], "--cursor", "0", "--limit", "40"):
            match = RUNNER_LINE.match(line)
            if match:
                job["prompt"] = match["prompt"].strip()
                break
        if job["prompt"] is None:
            return False
    tail = terminal_lines(job["terminal"], "--limit", "5")
    for line in tail:
        match = EXIT_LINE.match(line)
        if match:
            package["setup"] = {"exit": int(match["code"]), "terminal": job["terminal"]}
            return True
    if not job["sent"] and tail and tail[-1].strip() == job["prompt"]:
        orca("terminal", "send", "--terminal", job["terminal"], "--text", EXIT_ECHO, "--enter")
        job["sent"] = True
    return False


def wait_for_setups(packages: list[dict[str, Any]]) -> None:
    jobs = [{"package": package, "terminal": None, "prompt": None, "sent": False} for package in packages]
    deadline = time.monotonic() + SETUP_TIMEOUT_SECONDS
    while jobs and time.monotonic() < deadline:
        jobs = [job for job in jobs if not advance_setup(job)]
        if jobs:
            time.sleep(POLL_SECONDS)
    for job in jobs:
        job["package"]["setup"] = {"exit": None, "terminal": job["terminal"]}


def load_state(run_dir: Path) -> dict[str, Any]:
    path = run_dir / STATE_FILE
    return json.loads(path.read_text()) if path.is_file() else {}


def save_state(run_dir: Path, state: dict[str, Any]) -> None:
    run_dir.mkdir(parents=True, exist_ok=True)
    temporary = run_dir / f"{STATE_FILE}.tmp"
    temporary.write_text(json.dumps(state, indent=2) + "\n")
    os.replace(temporary, run_dir / STATE_FILE)


def create(args: argparse.Namespace) -> dict[str, Any]:
    parent = read_parent()
    root = Path(parent["worktree"])
    if has_changes(root):
        raise RunError("commit the parent worktree first: packages start from its committed HEAD")
    names: list[str] = args.packages
    for name in names:
        if not PACKAGE_NAME.match(name):
            raise RunError(f"package name {name!r} must be lowercase letters, digits and dashes")
    if len(set(names)) != len(names):
        raise RunError("package names must be unique")

    setup = setup_command(root)
    run_dir = Path(args.run_dir).resolve()
    previous = {package["name"]: package for package in load_state(run_dir).get("packages", [])}
    existing = worktrees_by_branch(root)
    label = args.ticket.lower()
    packages: list[dict[str, Any]] = []
    problems: list[str] = []
    for name in names:
        branch = f"wip/{label}-{name}"
        worktree = existing.get(branch)
        reused = worktree is not None
        if worktree is None:
            worktree = orca_create(root, f"{label}-{name}", branch, parent["branch"], "run" if setup else "skip")
        head = git(worktree, "rev-parse", "HEAD")
        if not reused and head != parent["head"]:
            problems.append(f"{name} starts at {head}, not the parent HEAD {parent['head']}")
        (run_dir / name).mkdir(parents=True, exist_ok=True)
        earlier = previous.get(name, {})
        packages.append({
            "name": name, "worktree": str(worktree), "branch": branch, "head": head, "reused": reused,
            "setup": earlier.get("setup") if earlier.get("worktree") == str(worktree) else None,
        })

    if setup:
        pending = [package for package in packages if (package["setup"] or {}).get("exit") != 0]
        wait_for_setups(pending)
        for package in pending:
            code, terminal = package["setup"]["exit"], package["setup"]["terminal"]
            if code is None:
                problems.append(f"{package['name']} setup did not finish in time; read its Orca Setup tab {terminal}")
            elif code != 0:
                problems.append(f"{package['name']} setup failed with exit {code}; read its Orca Setup tab {terminal}")

    save_state(run_dir, {"ticket": args.ticket, "parent": parent, "setup": setup, "packages": packages})
    return {"status": "failed" if problems else "ok", "parent": parent, "packages": packages, "problems": problems}


def worker_phase(session_file: Path) -> str:
    if not session_file.is_file():
        return "prepare"
    try:
        return str(json.loads(session_file.read_text()).get("phase") or "unknown")
    except (OSError, json.JSONDecodeError):
        return "unreadable"


def sync_one(package: dict[str, Any], target: str, session_file: Path) -> dict[str, str]:
    worktree = Path(package["worktree"])
    phase = worker_phase(session_file)
    if phase != "prepare":
        return {"result": "skipped", "reason": f"worker phase is {phase}; it gets the change at merge"}
    if has_changes(worktree):
        return {"result": "skipped", "reason": "worktree has changes; it gets the change at merge"}
    head = git(worktree, "rev-parse", "HEAD")
    if head == target:
        return {"result": "up_to_date", "reason": "already at the parent HEAD"}
    if run_git(worktree, "merge-base", "--is-ancestor", head, target).returncode != 0:
        return {"result": "skipped", "reason": "its branch is not behind the parent HEAD"}
    git(worktree, "merge", "--ff-only", "--quiet", target)
    package["head"] = target
    return {"result": "updated", "reason": f"fast-forwarded from {head} to {target}"}


def sync(args: argparse.Namespace) -> dict[str, Any]:
    parent = read_parent()
    run_dir = Path(args.run_dir).resolve()
    state = load_state(run_dir)
    if not state.get("packages"):
        raise RunError(f"no packages in {run_dir / STATE_FILE}; run create first")
    results = []
    for package in state["packages"]:
        outcome = sync_one(package, parent["head"], run_dir / package["name"] / "worker-session.json")
        results.append({"name": package["name"], **outcome})
    state["parent"] = parent
    save_state(run_dir, state)
    return {"status": "ok", "parent": parent, "packages": results}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Package worktrees for a parallel implement run.")
    commands = parser.add_subparsers(dest="command", required=True)
    make = commands.add_parser("create")
    make.add_argument("--run-dir", required=True)
    make.add_argument("--ticket", required=True)
    make.add_argument("packages", nargs="+")
    update = commands.add_parser("sync")
    update.add_argument("--run-dir", required=True)
    args = parser.parse_args(argv)
    try:
        report = create(args) if args.command == "create" else sync(args)
    except RunError as error:
        print(json.dumps({"status": "error", "error": str(error)}, indent=2))
        return 1
    print(json.dumps(report, indent=2))
    return 0 if report["status"] == "ok" else 1


if __name__ == "__main__":
    sys.exit(main())

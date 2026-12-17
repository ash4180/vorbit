#!/usr/bin/env python3
"""Create and update the package worktrees of one parallel implement run.

Run it inside the parent worktree. The parent's committed HEAD is the start of
every package.

Usage:
  python3 package_worktrees.py create --run-dir <dir> --ticket <id>
      [--copy <file>]... [--install "<command>"] <package>...
  python3 package_worktrees.py sync --run-dir <dir>

create makes one Orca child worktree per package, named <ticket>-<package> on
branch wip/<ticket>-<package>, shown under the parent worktree in Orca. It
copies each --copy file from the parent when the package lacks it. With
--install it skips Orca's setup hook and runs the command in every package at
once, so two installs never share a folder; without it Orca's setup policy
applies. A package whose worktree already exists is reused, so a re-run
finishes a create that stopped halfway. It makes <run-dir>/<package>/ and
writes <run-dir>/worktrees.json.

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
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

PACKAGE_NAME = re.compile(r"^[a-z0-9][a-z0-9-]*$")
STATE_FILE = "worktrees.json"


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


def orca_create(parent: Path, name: str, branch: str, base: str, setup: str) -> Path:
    command = [
        os.environ.get("ORCA_CLI_COMMAND") or "orca", "worktree", "create",
        "--name", name, "--branch", branch, "--base-branch", base,
        "--parent-worktree", f"path:{parent}", "--setup", setup, "--json",
    ]
    try:
        done = subprocess.run(command, cwd=parent, capture_output=True, text=True)
    except FileNotFoundError as error:
        raise RunError(f"Orca CLI not found ({command[0]}); parallel packages need Orca") from error
    try:
        reply = json.loads(done.stdout)
    except json.JSONDecodeError:
        reply = {}
    if done.returncode != 0 or not reply.get("ok"):
        raise RunError(f"orca worktree create {name} failed: {(done.stderr or done.stdout).strip()}")
    return Path(reply["result"]["worktree"]["path"])


def load_state(run_dir: Path) -> dict[str, Any]:
    path = run_dir / STATE_FILE
    return json.loads(path.read_text()) if path.is_file() else {}


def save_state(run_dir: Path, state: dict[str, Any]) -> None:
    run_dir.mkdir(parents=True, exist_ok=True)
    temporary = run_dir / f"{STATE_FILE}.tmp"
    temporary.write_text(json.dumps(state, indent=2) + "\n")
    os.replace(temporary, run_dir / STATE_FILE)


def run_installs(packages: list[dict[str, Any]], command: str, run_dir: Path) -> None:
    running = []
    for package in packages:
        log = run_dir / package["name"] / "install.log"
        log.parent.mkdir(parents=True, exist_ok=True)
        handle = log.open("w")
        process = subprocess.Popen(
            command, shell=True, cwd=package["worktree"], stdout=handle, stderr=subprocess.STDOUT,
        )
        running.append((package, log, handle, process))
    for package, log, handle, process in running:
        package["install"] = {"exit": process.wait(), "log": str(log)}
        handle.close()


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
            setup = "skip" if args.install else "inherit"
            worktree = orca_create(root, f"{label}-{name}", branch, parent["branch"], setup)
        head = git(worktree, "rev-parse", "HEAD")
        if not reused and head != parent["head"]:
            problems.append(f"{name} starts at {head}, not the parent HEAD {parent['head']}")
        copied = []
        for relative in args.copy:
            source, target = root / relative, worktree / relative
            if source.is_file() and not target.exists():
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(source, target)
                copied.append(relative)
        (run_dir / name).mkdir(parents=True, exist_ok=True)
        earlier = previous.get(name, {})
        install = earlier.get("install") if earlier.get("worktree") == str(worktree) else None
        packages.append({
            "name": name, "worktree": str(worktree), "branch": branch, "head": head,
            "reused": reused, "copied": copied, "install": install,
        })

    if args.install:
        pending = [package for package in packages if (package["install"] or {}).get("exit") != 0]
        run_installs(pending, args.install, run_dir)
        for package in pending:
            if package["install"]["exit"] != 0:
                problems.append(f"{package['name']} install failed; see {package['install']['log']}")

    save_state(run_dir, {"ticket": args.ticket, "parent": parent, "packages": packages})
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
    make.add_argument("--copy", action="append", default=[])
    make.add_argument("--install")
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

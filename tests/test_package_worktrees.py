"""implement's package_worktrees script on real git worktrees: create reuse, env copy, install, and the sync rule."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "skills/implement/scripts/package_worktrees.py"
MISSING_ORCA = "/nonexistent/orca"


def git(repo: Path, *args: str) -> str:
    done = subprocess.run(
        ["git", "-c", "user.name=t", "-c", "user.email=t@t", *args],
        cwd=repo, capture_output=True, text=True, check=True,
    )
    return done.stdout.strip()


def commit(repo: Path, name: str, text: str = "one\n") -> str:
    (repo / name).write_text(text)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", name)
    return git(repo, "rev-parse", "HEAD")


def run(parent: Path, *arguments: str) -> tuple[int, dict]:
    env = {**os.environ, "ORCA_CLI_COMMAND": MISSING_ORCA}
    done = subprocess.run(
        [sys.executable, "-B", str(SCRIPT), *arguments], cwd=parent, capture_output=True, text=True, env=env,
    )
    return done.returncode, json.loads(done.stdout)


@pytest.fixture
def parent(temp_project):
    """A parent worktree on feature/t-1 with .env.local and install output ignored."""
    (temp_project / ".gitignore").write_text(".env.local\ninstalled.txt\n")
    commit(temp_project, "base.txt")
    git(temp_project, "checkout", "-q", "-b", "feature/t-1")
    (temp_project / ".env.local").write_text("SECRET=1\n")
    return temp_project


@pytest.fixture
def package(parent, tmp_path):
    """The p1 package worktree as Orca leaves it: wip/t-1-p1 at the parent HEAD."""
    path = tmp_path / "t-1-p1"
    git(parent, "worktree", "add", "-q", "-b", "wip/t-1-p1", str(path), "HEAD")
    return path.resolve()


def create(parent: Path, run_dir: Path, *extra: str) -> tuple[int, dict]:
    return run(parent, "create", "--run-dir", str(run_dir), "--ticket", "T-1", *extra, "p1")


def test_create_reuses_the_package_worktree_copies_env_and_installs_once(parent, package, tmp_path):
    run_dir = tmp_path / "run"
    code, report = create(parent, run_dir, "--copy", ".env.local", "--install", "echo first >> installed.txt")

    assert code == 0, report
    [p1] = report["packages"]
    assert (p1["name"], p1["branch"], p1["reused"]) == ("p1", "wip/t-1-p1", True)
    assert Path(p1["worktree"]).resolve() == package
    assert (package / ".env.local").read_text() == "SECRET=1\n"
    assert p1["install"]["exit"] == 0
    assert json.loads((run_dir / "worktrees.json").read_text())["packages"][0]["install"]["exit"] == 0

    code, report = create(parent, run_dir, "--copy", ".env.local", "--install", "echo again >> installed.txt")
    assert code == 0, report
    assert report["packages"][0]["copied"] == [], "an existing env file is never overwritten"
    assert (package / "installed.txt").read_text() == "first\n", "a passed install does not run twice"


def test_create_reports_a_failed_install(parent, package, tmp_path):
    code, report = create(parent, tmp_path / "run", "--install", "echo broken; exit 7")

    assert code == 1
    assert report["status"] == "failed"
    assert report["packages"][0]["install"]["exit"] == 7
    assert "broken" in Path(report["packages"][0]["install"]["log"]).read_text()
    assert any("p1 install failed" in problem for problem in report["problems"])


def test_create_refuses_a_parent_with_uncommitted_changes(parent, package, tmp_path):
    (parent / "base.txt").write_text("edited\n")

    code, report = create(parent, tmp_path / "run")

    assert code == 1
    assert report["status"] == "error"
    assert "commit the parent worktree first" in report["error"]


def test_create_needs_orca_for_a_new_package(parent, tmp_path):
    code, report = create(parent, tmp_path / "run")

    assert code == 1
    assert "need Orca" in report["error"]


def test_sync_fast_forwards_a_clean_package_in_prepare_and_a_rerun_changes_nothing(parent, package, tmp_path):
    run_dir = tmp_path / "run"
    assert create(parent, run_dir)[0] == 0
    shared = commit(parent, "shared.txt", "shared piece\n")

    code, report = run(parent, "sync", "--run-dir", str(run_dir))

    assert code == 0, report
    assert report["packages"][0]["result"] == "updated"
    assert git(package, "rev-parse", "HEAD") == shared
    assert (package / "shared.txt").read_text() == "shared piece\n"
    assert json.loads((run_dir / "worktrees.json").read_text())["packages"][0]["head"] == shared

    code, report = run(parent, "sync", "--run-dir", str(run_dir))
    assert code == 0, report
    assert report["packages"][0]["result"] == "up_to_date"


def test_sync_never_touches_a_package_whose_worker_reached_execute(parent, package, tmp_path):
    run_dir = tmp_path / "run"
    assert create(parent, run_dir)[0] == 0
    start = git(package, "rev-parse", "HEAD")
    (run_dir / "p1" / "worker-session.json").write_text(json.dumps({"phase": "execute", "status": "prepared"}))
    commit(parent, "shared.txt")

    code, report = run(parent, "sync", "--run-dir", str(run_dir))

    assert code == 0, report
    assert report["packages"][0]["result"] == "skipped"
    assert "execute" in report["packages"][0]["reason"]
    assert git(package, "rev-parse", "HEAD") == start


def test_sync_skips_a_package_with_changes_and_keeps_them(parent, package, tmp_path):
    run_dir = tmp_path / "run"
    assert create(parent, run_dir)[0] == 0
    start = git(package, "rev-parse", "HEAD")
    (package / "base.txt").write_text("worker edit\n")
    commit(parent, "shared.txt")

    code, report = run(parent, "sync", "--run-dir", str(run_dir))

    assert code == 0, report
    assert report["packages"][0]["result"] == "skipped"
    assert git(package, "rev-parse", "HEAD") == start
    assert (package / "base.txt").read_text() == "worker edit\n"

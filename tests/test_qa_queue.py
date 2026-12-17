"""The browser test queue: one pull request at a time, two when the computer is idle.

Every test starts real processes and reads the times they wrote, so the order
is what really happened.
"""

from __future__ import annotations

import json
import os
import signal
import subprocess
import sys
import time
from contextlib import suppress
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
QUEUE = ROOT / "skills/qa/scripts/qa_queue.py"
WORK = "import sys, time; f = open(sys.argv[1], 'w'); f.write(f'{time.time()} '); f.flush(); time.sleep(float(sys.argv[2])); f.write(f'{time.time()}'); f.close()"


def queue(home: Path, *arguments: object, idle: int = 0) -> subprocess.Popen:
    env = {**os.environ, "HOME": str(home), "VORBIT_QA_IDLE_SECONDS": str(idle)}
    return subprocess.Popen(
        [sys.executable, "-B", str(QUEUE), *map(str, arguments)], env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
    )


def work(home: Path, key: str, log: Path, seconds: float, grace: float = 0, idle: int = 0) -> subprocess.Popen:
    """One queued command that writes when it started and when it ended."""
    return queue(
        home, "run", "--key", key, "--grace-seconds", grace, "--poll-seconds", 0.1, "--",
        sys.executable, "-c", WORK, log, seconds, idle=idle,
    )


def times(log: Path) -> tuple[float, float]:
    started, ended = log.read_text().split()
    return float(started), float(ended)


def finish(*runs: subprocess.Popen) -> None:
    for run in runs:
        out, err = run.communicate(timeout=30)
        print(f"exit {run.returncode}\nstdout: {out}\nstderr: {err}")
        assert run.returncode == 0


def test_a_second_pull_request_waits_for_the_first(temp_home, tmp_path):
    first = work(temp_home, "app#1", tmp_path / "first", 1.0)
    time.sleep(0.4)
    second = work(temp_home, "app#2", tmp_path / "second", 0.1)
    finish(first, second)

    assert times(tmp_path / "second")[0] >= times(tmp_path / "first")[1], "the second run started before the first ended"


def test_two_pull_requests_run_together_when_nobody_uses_the_computer(temp_home, tmp_path):
    first = work(temp_home, "app#1", tmp_path / "first", 1.5, idle=601)
    time.sleep(0.4)
    second = work(temp_home, "app#2", tmp_path / "second", 1.5, idle=601)
    time.sleep(0.4)
    third = work(temp_home, "app#3", tmp_path / "third", 0.1, idle=601)
    finish(first, second, third)

    first_ended, second_ended = times(tmp_path / "first")[1], times(tmp_path / "second")[1]
    assert times(tmp_path / "second")[0] < first_ended, "an idle computer has a second place"
    assert times(tmp_path / "third")[0] >= min(first_ended, second_ended), "but never a third"


def test_two_commands_of_one_pull_request_never_run_together(temp_home, tmp_path):
    first = work(temp_home, "app#1", tmp_path / "first", 1.0, idle=601)
    time.sleep(0.4)
    second = work(temp_home, "app#1", tmp_path / "second", 0.1, idle=601)
    finish(first, second)

    assert times(tmp_path / "second")[0] >= times(tmp_path / "first")[1], "they share one test output folder"


def test_a_pull_request_keeps_its_place_for_its_next_command(temp_home, tmp_path):
    finish(work(temp_home, "app#1", tmp_path / "first", 0.1, grace=3))
    other = work(temp_home, "app#2", tmp_path / "other", 0.1)
    time.sleep(0.5)
    again = work(temp_home, "app#1", tmp_path / "again", 0.1, grace=0)
    finish(again, other)

    assert times(tmp_path / "again")[0] < times(tmp_path / "other")[0], "the second try went behind another pull request"
    assert times(tmp_path / "other")[0] - times(tmp_path / "first")[1] < 2.5, "the place was not given back after the last command"


def test_a_kept_place_does_not_run_beside_another_when_the_user_is_back(temp_home, tmp_path):
    first = work(temp_home, "app#1", tmp_path / "first", 0.3, grace=20, idle=601)
    second = work(temp_home, "app#2", tmp_path / "second", 0.3, grace=20, idle=601)
    finish(first, second)

    first = work(temp_home, "app#1", tmp_path / "first-next", 1.0, idle=0)
    time.sleep(0.4)
    second = work(temp_home, "app#2", tmp_path / "second-next", 0.1, idle=0)
    finish(first, second)

    assert times(tmp_path / "second-next")[0] >= times(tmp_path / "first-next")[1], "two kept places ran together with one place left"


def test_done_gives_the_place_back_at_once(temp_home, tmp_path):
    finish(work(temp_home, "app#1", tmp_path / "first", 0.1, grace=30))
    finish(queue(temp_home, "done", "--key", "app#1"))
    other = work(temp_home, "app#2", tmp_path / "other", 0.1)
    finish(other)

    assert times(tmp_path / "other")[0] - times(tmp_path / "first")[1] < 5


@pytest.mark.parametrize("cancel", [signal.SIGTERM, signal.SIGINT, signal.SIGHUP])
def test_cancel_stops_even_a_worker_that_ignores_termination(temp_home, cancel):
    worker = (
        "import os, signal, time; signal.signal(signal.SIGTERM, signal.SIG_IGN); "
        "print(os.getpid(), flush=True); time.sleep(20)"
    )
    command = f"import subprocess, sys; subprocess.run([sys.executable, '-c', {worker!r}])"
    first = queue(temp_home, "run", "--key", "app#1", "--", sys.executable, "-c", command)
    pid = int(first.stdout.readline())
    probe = f"import os; os.kill({pid}, 0)"
    second = queue(temp_home, "run", "--key", "app#1", "--poll-seconds", 0.05, "--", sys.executable, "-c", probe)
    try:
        first.send_signal(cancel)
        assert first.wait(timeout=10) == 128 + cancel
        with pytest.raises(ProcessLookupError):
            os.kill(pid, 0)
        _, err = second.communicate(timeout=5)
        assert second.returncode == 1 and "ProcessLookupError" in err, "the next command saw the old worker"
    finally:
        with suppress(ProcessLookupError):
            os.kill(pid, signal.SIGKILL)
        first.communicate(timeout=5)
        second.terminate()
        second.communicate(timeout=5)


def test_a_run_that_died_does_not_block_the_queue(temp_home, tmp_path):
    gone = subprocess.Popen([sys.executable, "-c", "pass"])
    gone.wait()
    folder = temp_home / ".vorbit" / "qa" / "queue"
    folder.mkdir(parents=True)
    dead = {"id": "x", "key": "app#9", "pid": gone.pid, "created": time.time() - 60, "started": time.time() - 50}
    (folder / "state.json").write_text(json.dumps({"tickets": [dead], "holds": {}}))

    began = time.time()
    finish(work(temp_home, "app#1", tmp_path / "first", 0.1))
    assert times(tmp_path / "first")[0] - began < 5


def test_the_command_runs_at_low_priority_and_its_exit_code_comes_back(temp_home):
    shown = queue(temp_home, "run", "--key", "app#1", "--grace-seconds", 0, "--", sys.executable, "-c", "import os; print(os.nice(0))")
    out, _ = shown.communicate(timeout=30)
    assert int(out) >= min(os.nice(0) + 10, 19), "browsers and recording must not slow the person down"

    failed = queue(temp_home, "run", "--key", "app#1", "--grace-seconds", 0, "--", sys.executable, "-c", "raise SystemExit(7)")
    failed.communicate(timeout=30)
    assert failed.returncode == 7


def test_a_wait_that_is_too_long_gives_up_with_its_own_exit_code(temp_home, tmp_path):
    first = work(temp_home, "app#1", tmp_path / "first", 2.0)
    time.sleep(0.4)
    second = queue(temp_home, "run", "--key", "app#2", "--poll-seconds", 0.1, "--max-wait-minutes", 0.005, "--", sys.executable, "-c", "pass")
    _, err = second.communicate(timeout=30)
    finish(first)

    assert second.returncode == 75
    assert "app#1" in err, "it says who it was waiting for"


def test_status_names_who_runs_and_who_waits(temp_home, tmp_path):
    first = work(temp_home, "app#1", tmp_path / "first", 1.5)
    time.sleep(0.4)
    second = work(temp_home, "app#2", tmp_path / "second", 0.1)
    time.sleep(0.4)
    shown = queue(temp_home, "status")
    out, _ = shown.communicate(timeout=30)
    finish(first, second)

    report = json.loads(out)
    assert (report["places"], report["running"], report["waiting"]) == (1, ["app#1"], ["app#2"])

#!/usr/bin/env python3
"""Run browser tests one pull request at a time, at low priority.

Every QA run on this computer starts its browser test commands through this
script: a person's session and an unattended bot run alike. The queue is one
folder for the whole computer, ~/.vorbit/qa/queue/.

  run --key <key> -- <command...>
      Waits for a free place, then runs the command at low priority (nice +10,
      so the browsers and the recording it starts are low priority too). Exits
      with the command's own exit code. <key> names the pull request or branch,
      for example client#1480.

  done --key <key>
      Gives the place back at once, when this run has no more test commands.

  status
      Prints JSON: places, seconds since the last key or mouse use, and who is
      running, holding and waiting.

Rules:
  1. One key runs at a time. Two keys when nobody has touched the keyboard or
     mouse for 10 minutes.
  2. Two commands of the same key never run together. They would write to the
     same test output folder.
  3. A key keeps its place for --grace-seconds after its command ends, so its
     next command (a second try, a fixed test) does not wait behind another
     pull request. An unused place frees itself.
  4. A run whose process is gone is dropped from the queue. No place stays
     locked after a crash.

Exit codes: the command's own code; 75 when the wait was longer than
--max-wait-minutes; 2 for a wrong call.
"""

from __future__ import annotations

import argparse
import fcntl
import json
import os
import re
import signal
import subprocess
import sys
import time
import uuid
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

EXIT_WAITED_TOO_LONG = 75
IDLE_SECONDS_FOR_TWO = 600
NICE_STEP = 10
IDLE_TIME = re.compile(r'"HIDIdleTime"\s*=\s*(\d+)')


def queue_dir() -> Path:
    folder = Path.home() / ".vorbit" / "qa" / "queue"
    folder.mkdir(parents=True, exist_ok=True)
    return folder


@contextmanager
def locked_state() -> Iterator[dict[str, Any]]:
    """The queue state, read and saved under one file lock."""
    folder = queue_dir()
    with open(folder / "lock", "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        path = folder / "state.json"
        state = json.loads(path.read_text()) if path.is_file() else {"tickets": [], "holds": {}}
        drop_dead(state)
        yield state
        temporary = folder / "state.json.tmp"
        temporary.write_text(json.dumps(state, indent=2))
        temporary.replace(path)


def alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def drop_dead(state: dict[str, Any]) -> None:
    now = time.time()
    state["tickets"] = [ticket for ticket in state["tickets"] if alive(ticket["pid"])]
    state["holds"] = {key: until for key, until in state["holds"].items() if until > now}


def idle_seconds() -> float:
    """Seconds since the last key or mouse use. 0 when it cannot be read."""
    override = os.environ.get("VORBIT_QA_IDLE_SECONDS")
    if override is not None:
        return float(override)
    try:
        done = subprocess.run(["ioreg", "-c", "IOHIDSystem"], capture_output=True, text=True, timeout=10)
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return 0.0
    found = IDLE_TIME.search(done.stdout)
    return int(found[1]) / 1_000_000_000 if found else 0.0


def places() -> int:
    return 2 if idle_seconds() >= IDLE_SECONDS_FOR_TWO else 1


def holders(state: dict[str, Any]) -> list[str]:
    """Keys that have a place now: a running command, or one that just ended."""
    running = [ticket["key"] for ticket in state["tickets"] if ticket["started"]]
    return list(dict.fromkeys([*running, *state["holds"]]))


def may_start(state: dict[str, Any], mine: dict[str, Any], free_places: int) -> bool:
    running = {ticket["key"] for ticket in state["tickets"] if ticket["started"]}
    if mine["key"] in running:
        return False
    held = holders(state)
    if mine["key"] in held:
        # A kept place is a turn, not a right to run: the places can drop to 1 when the user comes back.
        return len(running) < free_places
    waiting = [ticket["key"] for ticket in sorted(state["tickets"], key=lambda t: t["created"]) if ticket["key"] not in held]
    in_line = list(dict.fromkeys(waiting))
    return in_line.index(mine["key"]) < free_places - len(held)


def ahead_of(state: dict[str, Any], mine: dict[str, Any]) -> str:
    others = [key for key in holders(state) if key != mine["key"]]
    return ", ".join(others) or "an earlier run"


def wait_for_place(ticket: dict[str, Any], poll_seconds: float, max_wait_seconds: float) -> bool:
    said = None
    while True:
        with locked_state() as state:
            mine = next(t for t in state["tickets"] if t["id"] == ticket["id"])
            if may_start(state, mine, places()):
                mine["started"] = time.time()
                state["holds"].pop(mine["key"], None)
                return True
            ahead = ahead_of(state, mine)
        if ahead != said:
            print(f"qa_queue: waiting for {ahead}", file=sys.stderr, flush=True)
            said = ahead
        if time.time() - ticket["created"] > max_wait_seconds:
            print(f"qa_queue: gave up after {max_wait_seconds / 60:.0f} minutes, still waiting for {ahead}", file=sys.stderr)
            return False
        time.sleep(poll_seconds)


def stop_group(child: subprocess.Popen) -> None:
    """A package manager may exit before its test workers."""
    for signum in (signal.SIGTERM, signal.SIGKILL):
        try:
            os.killpg(child.pid, signum)
        except ProcessLookupError:
            break
        deadline = time.monotonic() + 2
        while time.monotonic() < deadline and alive(-child.pid):
            child.poll()
            time.sleep(0.05)
    child.wait()


def run(args: argparse.Namespace) -> int:
    if not args.command:
        print("qa_queue: give the command after --", file=sys.stderr)
        return 2
    ticket = {"id": uuid.uuid4().hex, "key": args.key, "pid": os.getpid(), "created": time.time(), "started": None}
    with locked_state() as state:
        state["tickets"].append(ticket)

    child = None
    started = False
    cancelled = 0

    def stop(signum: int, frame: Any) -> None:
        nonlocal cancelled
        cancelled = 128 + signum
        # Let Popen return the group ID before starting cleanup.
        if not started or child is not None:
            raise SystemExit(cancelled)

    # SIGHUP: a closed terminal no longer reaches the command's own group.
    for signum in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
        signal.signal(signum, stop)
    try:
        started = wait_for_place(ticket, args.poll_seconds, args.max_wait_minutes * 60)
        if not started:
            return EXIT_WAITED_TOO_LONG
        child = subprocess.Popen(args.command, start_new_session=True, preexec_fn=lambda: os.nice(NICE_STEP))
        if cancelled:
            return cancelled
        return child.wait()
    finally:
        for signum in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
            signal.signal(signum, signal.SIG_IGN)
        if child is not None and (cancelled or child.poll() is None):
            stop_group(child)
        with locked_state() as state:
            state["tickets"] = [t for t in state["tickets"] if t["id"] != ticket["id"]]
            if started and not cancelled:
                state["holds"][args.key] = time.time() + args.grace_seconds


def done(args: argparse.Namespace) -> int:
    with locked_state() as state:
        state["holds"].pop(args.key, None)
    return 0


def status(args: argparse.Namespace) -> int:
    with locked_state() as state:
        now = time.time()
        report = {
            "places": places(),
            "idle_seconds": round(idle_seconds()),
            "running": [t["key"] for t in state["tickets"] if t["started"]],
            "holding": {key: round(until - now) for key, until in state["holds"].items()},
            "waiting": [t["key"] for t in sorted(state["tickets"], key=lambda t: t["created"]) if not t["started"]],
        }
    print(json.dumps(report, indent=2))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="action", required=True)
    runner = commands.add_parser("run")
    runner.add_argument("--key", required=True)
    runner.add_argument("--grace-seconds", type=float, default=120)
    runner.add_argument("--poll-seconds", type=float, default=3)
    runner.add_argument("--max-wait-minutes", type=float, default=60)
    runner.add_argument("command", nargs=argparse.REMAINDER)
    runner.set_defaults(handler=run)
    finisher = commands.add_parser("done")
    finisher.add_argument("--key", required=True)
    finisher.set_defaults(handler=done)
    commands.add_parser("status").set_defaults(handler=status)
    args = parser.parse_args()
    if args.action == "run" and args.command[:1] == ["--"]:
        args.command = args.command[1:]
    return args.handler(args)


if __name__ == "__main__":
    sys.exit(main())

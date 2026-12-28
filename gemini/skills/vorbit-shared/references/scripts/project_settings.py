#!/usr/bin/env python3
"""One person's settings for one project, kept on their own computer.

The file is ~/.vorbit/projects/<host>/<owner>/<repo>/settings.json. Every
worktree of a repository shares it, and it never goes to GitHub. Run the script
inside the repository.

  pr-message
      Prints JSON with "file" and "pr_message": where the chat message about a
      new pull request goes. null means nobody chose yet.

  pr-message --to channel --app <chat app> --id <channel id> --name <channel name>
  pr-message --to dm --app <chat app>
  pr-message --to none
      Saves the choice over the old one, and prints the same JSON.

Exit codes: 0 done, 1 error (JSON with "error"), 2 wrong arguments.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from qa_result import EXIT_ERROR, Problem, project_folder, write_json

DESTINATIONS = ("channel", "dm", "none")


def read(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    try:
        settings = json.loads(path.read_text())
    except ValueError as error:
        raise Problem(f"{path} is not valid JSON: {error}") from error
    if not isinstance(settings, dict):
        raise Problem(f"{path} must hold a JSON object")
    return settings


def pr_message(args: argparse.Namespace) -> int:
    path = project_folder("projects") / "settings.json"
    settings = read(path)
    if args.to:
        choice = {"to": args.to}
        if args.app:
            choice["app"] = args.app.lower()
        if args.to == "channel":
            choice.update(id=args.id, name=args.name.removeprefix("#"))
        settings["pr_message"] = choice
        path.parent.mkdir(parents=True, exist_ok=True)
        write_json(path, settings)
    print(json.dumps({"file": str(path), "pr_message": settings.get("pr_message")}))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="action", required=True)
    message = commands.add_parser("pr-message")
    message.add_argument("--to", choices=DESTINATIONS)
    message.add_argument("--app", help="the chat app, such as slack, discord or teams")
    message.add_argument("--id")
    message.add_argument("--name")
    message.set_defaults(handler=pr_message)
    args = parser.parse_args()
    if args.to == "channel" and not (args.id and args.name):
        message.error("--to channel needs --id and --name")
    if args.to != "channel" and (args.id or args.name):
        message.error("--id and --name go with --to channel")
    if bool(args.app) != (args.to in ("channel", "dm")):
        message.error("--app goes with --to channel and --to dm, and both need it")
    try:
        return args.handler(args)
    except Problem as error:
        print(json.dumps({"error": str(error)}))
        return EXIT_ERROR


if __name__ == "__main__":
    sys.exit(main())

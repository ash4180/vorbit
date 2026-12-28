# Vorbit

Skills that take an idea from research to a merged pull request.
They work in Claude Code, Codex CLI and Gemini CLI.

![A concept frame on a canvas: a checked task slides down to its own Done list](.github/assets/concept-loop.gif)

*A concept frame from `/vorbit:design:concept`. Each change in the idea plays as a short loop.*

## Install

For Claude Code:

```bash
git clone https://github.com/ash4180/vorbit.git
cd vorbit
bash dev-setup.sh
```

Then restart Claude Code. You need Python 3.9 or newer.

For Codex CLI and Gemini CLI, see [docs/setup.md](docs/setup.md).
For the Claude app, see [docs/claude-app.md](docs/claude-app.md).

## Skills

Run them in this order, or pick the one you need.

### Design

| Command | What it does |
|---|---|
| `/vorbit:design:explore` | Studies real apps first, then asks the open questions. Saves a research file and a visual page. |
| `/vorbit:design:concept` | Draws an idea, options or findings as frames on a canvas. |
| `/vorbit:design:prd` | Writes user stories with acceptance criteria. |
| `/vorbit:design:journey` | Draws the user flows in FigJam. |
| `/vorbit:design:figma` | Syncs the design system, or builds screens in Figma. |
| `/vorbit:design:prototype` | Builds a clickable flow on a canvas. It matches the real screen. |

### Build

| Command | What it does |
|---|---|
| `/vorbit:implement:epic` | Turns the PRD into an ordered task plan. |
| `/vorbit:ticket` | Posts one short Linear ticket per story. |
| `/vorbit:implement:implement` | Writes the code test first, one task at a time. Commits each task after review. Add `--loop` for the whole plan. |
| `/vorbit:implement:code-review` | Reviews the code without changing it. Findings come ranked by severity. |

### Test and ship

| Command | What it does |
|---|---|
| `/vorbit:implement:qa` | Plans the browser checks, runs and records each one, and writes the result for the pull request. Commits its own fixes. The tests it keeps wait for prepare-pr. |
| `/vorbit:implement:prepare-pr` | Asks about files left uncommitted, then shows you the plan and the PR text. Runs the checks locally, pushes, and opens the pull request after your yes. |
| `/vorbit:implement:tutorial` | Writes the how-to for the people who use the feature. |

### Any time

| Command | What it does |
|---|---|
| `/vorbit:implement:pr-watch` | Reviews and tests a teammate's pull request, then drafts the Slack reply. |
| `/vorbit:design:ui-patterns` | Rules for fast, accessible screens. |
| `/vorbit:design:webflow` | Builds Webflow pages, templates, CMS and components. |
| `/vorbit:teach` | Explains the last answer in plain words, or teaches one word. Draws a whole topic as concept frames. Reply `draw it` for a picture of any answer. |

Some skills have no command. The agent loads them when they fit: `adhd`, `ux` and `implement-loop`.
In Codex or Gemini, call the matching `$vorbit-*` skill. Or describe what you want.

## How it works

1. Each skill writes its files into a `.vorbit/` folder in your repo.
2. It holds the PRD, the plan and the QA plan.
3. Git ignores the folder, so these files stay on your computer. QA recordings and results stay in `~/.vorbit/qa/`, outside the repo.
4. The next skill in the chain reads them.
5. The first time `prepare-pr` opens a pull request in a project, it asks where the message about it goes: a channel, only your DM, or no message. It works with the chat app you connected, such as Slack, Discord or Teams. With none connected, it tells you how to connect one. It saves your answer in `~/.vorbit/projects/<host>/<owner>/<repo>/settings.json`, on your computer only. To change it, say "change the PR channel".

Details: [docs/spec-files.md](docs/spec-files.md).

## When a skill needs you

1. Two rules clash, or a rule blocks a step: the skill stops and asks you.
2. A preview, such as the PR text, needs your yes after you see it. Asking for a PR at the start is not that yes.
3. Before you decide about a bug, you see it: a concept frame, and QA's picture with a red box on the problem.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). It covers the folder layout, editing a skill, and the tests.

## License

MIT. See [LICENSE](LICENSE).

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
| `/vorbit:implement:implement` | Writes the code test first, one task at a time. Add `--loop` for the whole plan. |
| `/vorbit:implement:code-review` | Reviews the code without changing it. Findings come ranked by severity. |
| `/vorbit:implement:cleanup-mocks` | Connects the real backend, then removes the mock data. |

### Test and ship

| Command | What it does |
|---|---|
| `/vorbit:implement:qa-plan` | Writes a test plan that a person or the agent can run. |
| `/vorbit:implement:qa-report` | Runs each flow, records it, and writes a short report. |
| `/vorbit:implement:prepare-pr` | Runs the checks locally, pushes, and opens the pull request. |
| `/vorbit:implement:tutorial` | Writes the how-to for the people who use the feature. |

### Any time

| Command | What it does |
|---|---|
| `/vorbit:implement:pr-watch` | Reviews and tests a teammate's pull request, then drafts the Slack reply. |
| `/vorbit:design:ui-patterns` | Rules for fast, accessible screens. |
| `/vorbit:design:webflow` | Builds Webflow pages, templates, CMS and components. |
| `/vorbit:teach` | Explains the last answer in plain words, or teaches one word. Draws a whole topic as concept frames. |

Some skills have no command. The agent loads them when they fit: `adhd`, `ux`, `react-best-practices` and `implement-loop`.
In Codex or Gemini, call the matching `$vorbit-*` skill. Or describe what you want.

## How it works

1. Each skill writes its files into a `.vorbit/` folder in your repo.
2. It holds the PRD, the plan, the QA plan and the reports.
3. Git ignores the folder, so these files stay on your computer.
4. The next skill in the chain reads them.

Details: [docs/spec-files.md](docs/spec-files.md).

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). It covers the folder layout, editing a skill, and the tests.

## License

MIT. See [LICENSE](LICENSE).

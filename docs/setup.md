# Setup for Codex CLI and Gemini CLI

Claude Code setup is in the [README](../README.md#install).

## Codex CLI

```bash
cd /path/to/vorbit
bash scripts/setup-codex.sh
```

This installs Vorbit skills, the deterministic rule resolver, and GitHub MCP.
GitHub MCP reads each repository's `origin` owner and uses the matching account
already saved by `gh auth login`. No GitHub token is stored by Vorbit.

To sync only skills and managed helper links, run:

```bash
bash scripts/sync-codex-skills.sh
```

## Gemini CLI

```bash
cd /path/to/vorbit
bash scripts/sync-gemini-skills.sh
```

This syncs Vorbit skills into `~/.gemini/skills/` and installs the deterministic
rule resolver at `~/.gemini/bin/vorbit-resolve-rules`.

`bash dev-setup.sh` also runs both sync commands, for each tool that already has
Vorbit links. Run it after a skill is added or removed.

Both sync commands preserve user-owned entries. They only replace or prune links
recorded in Vorbit's managed-link manifest (plus legacy links into the current
Vorbit checkout). Preview or validate an installation without changing it:

```bash
bash scripts/sync-codex-skills.sh --dry-run
bash scripts/sync-codex-skills.sh --check
```

Resolve the exact ordered rule set for a project as JSON:

```bash
~/.codex/bin/vorbit-resolve-rules --agent codex --project-root /path/to/project
~/.gemini/bin/vorbit-resolve-rules --agent gemini --project-root /path/to/project
```

The output labels each rule's tier, authority, and specificity. File read order
is deterministic, but it does not let agent guidance override shared policy.

## Shared rules for Codex and Gemini

`rules/universal/` holds versioned copies of the rules Codex and Gemini read from
`~/.vorbit/rules/` at run time (plain-language output, writing rules). Install or
update them on a machine:

```bash
mkdir -p ~/.vorbit/rules/universal
cp rules/universal/*.md ~/.vorbit/rules/universal/
```

Claude Code reads `.claude/rules/` in each project instead.

## Requirements

- Python >= 3.9
- At least one supported agent CLI: Claude Code, Codex CLI, or Gemini CLI
- **External capabilities used by workflows:**
  - **Mobbin MCP and web search**: explore research. Explore stops and asks when Mobbin is not connected
  - **Linear**: optional summary tickets (ticket), task status for implement and loops, PR status updates, follow-up checks in review and qa. Spec files stay canonical
  - **Figma/FigJam**: Figma design work and journey diagrams. Journey must load the connector's current `figma-generate-diagram` prerequisite
  - **Webflow**: Webflow page, template, and component mutation
  - **GitHub CLI or equivalent authenticated GitHub tooling**: prepare-pr
  - **Playwright**: qa runs every check as a recorded Playwright test. Without it, qa needs a browser tool that records video
  - **Slack**: optional. review, qa and pr-watch search prior discussion before they suggest a follow-up ticket. pr-watch reads the thread and saves a draft reply
  - **A chat app, such as Slack, Discord or Teams**: optional. prepare-pr sends a short message about the new pull request. It asks once per project where that goes: a channel, only your DM, or no message. The answer is in `~/.vorbit/projects/<host>/<owner>/<repo>/settings.json` on your computer. To change it, say "change the PR channel" or edit the file. Without a chat app, prepare-pr tells you how to connect one. Pick "no message" and it does not ask again
  - **Orca CLI**: pr-watch only. It uploads screenshots into a PR comment through the Orca browser
  - **ffmpeg and Pillow**: qa only. They join the QA clips into the review recording
  - **Notion or Anytype**: optional copies of exploration docs and tutorials. They are not canonical PRD providers

Every mutating workflow preflights its required capability and current schema before external writes. Missing optional storage degrades to a chat/local artifact; missing required mutation capability returns a blocked status before destructive work.

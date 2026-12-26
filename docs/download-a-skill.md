# Use one skill without the plugin

You can use any vorbit skill on its own.
You don't need the plugin or the setup script.

## Download

Each skill is one zip file. The link always has this shape:

```text
https://github.com/ash4180/vorbit/releases/download/skills/<skill>.zip
```

For example, the concept skill:
https://github.com/ash4180/vorbit/releases/download/skills/concept.zip

All zips are on the [Skill downloads](https://github.com/ash4180/vorbit/releases/tag/skills) release.

## Claude app (web and desktop)

Want all the skills, with updates? See [claude-app.md](claude-app.md). For one skill:

1. Turn on code execution: Settings, then Capabilities.
2. Open Customize, then Skills.
3. Press "+", then "Create skill", then "Upload a skill".
4. Pick the zip. Do not unzip it first.

## Claude Code

1. Unzip the file.
2. Move the folder into `~/.claude/skills/` to use it in every project.
   Or move it into `.claude/skills/` inside one project.
3. Start a new Claude Code session.

## What a zip holds

- `SKILL.md`: the skill itself.
- `references/shared/`: the shared rules this skill reads.
- `references/skills/`: another skill it uses. For example, explore and teach use concept.

Nothing else from vorbit is needed.

## What only the plugin gives you

- **Slash commands**, such as `/vorbit:design:concept`. A downloaded skill starts when you name it or describe the task.
- **`implement-loop`.** It needs a hook (a script Claude Code runs at set moments). Only the plugin installs it.
- **The hooks** that format code after each edit and warn before a push.

## Good to know

- Skills that use Figma, Linear, Mobbin or Notion still need those connected.
- The zips are rebuilt each time `main` changes.
- For Codex CLI and Gemini CLI, see [setup.md](setup.md).

# Contributing

## How the parts fit

Vorbit packages four layers:
- **Commands** (`commands/`): slash command entry points, thin dispatchers
- **Skills** (`skills/`, `codex/skills/`, `gemini/skills/`): `skills/` is the single authored source. Codex and Gemini workflow files are generated from it (see "Editing Skills" below)
- **Hooks** (`hooks/`): formatting, type checks, push warnings, ADHD output mode, and loop mode
- **Core** (`vorbit_core/`): shared configuration, rule resolution, skill projection, and safe agent-asset sync

- **Hooks (Claude Code)**: Python scripts run after each edit (auto-format with Biome or Prettier; advisory type checks with tsc, mypy, pyright, or go build that report errors but never block an edit), before a push (warning), and on session start (ADHD output mode when `~/.claude/.vorbit-adhd-always` exists). A Stop hook drives implement loop mode from a state file.
- **Multi-agent**: Claude Code, Codex CLI, and Gemini CLI share workflow contracts, stable requirement IDs, and deterministic rule precedence. Agent-specific projections adapt connector and runtime details.

## Repository Layout
```text
vorbit/
├── .claude-plugin/            # Claude Code plugin manifest, and the marketplace file that offers both plugins
├── vorbit_core/               # Config, rule resolution, skill projection, GitHub MCP, safe sync
├── skills/                    # Canonical skills (single authored source)
│   └── _shared/               # Contracts and knowledge every skill reads
├── commands/                  # Claude Code slash commands (design/, implement/, teach, ticket)
├── hooks/                     # Claude Code hooks (hooks.json + scripts/)
├── rules/                     # Versioned copies of shared rules for ~/.vorbit/rules/ (Codex, Gemini)
├── codex/skills/              # Codex CLI skills (workflows GENERATED from skills/)
├── gemini/skills/             # Gemini CLI skills (workflows GENERATED from skills/)
├── claude-app/                # Plugin for the Claude app (all GENERATED from skills/)
├── ClaudeApp/                 # Old hand-made copies for the Claude desktop app. claude-app/ replaces them
├── scripts/
│   ├── setup-codex.sh         # Install Codex skills and GitHub MCP
│   ├── sync-codex-skills.sh   # Install Codex skills
│   ├── sync-gemini-skills.sh  # Install Gemini skills
│   ├── sync-agent-assets.py   # Safe managed-link sync used by the two sync scripts
│   ├── vorbit-github-mcp      # Account-aware GitHub MCP launcher
│   └── vorbit-resolve-rules   # Resolve enabled rules + precedence metadata
├── tests/                     # Runtime and cross-agent skill-contract tests
├── pyproject.toml             # Python package and dev dependencies
├── AGENTS.md                  # Codex CLI instructions
├── dev-setup.sh               # Claude Code plugin install
└── README.md
```

## Editing Skills

`skills/<name>/SKILL.md` is the single source of truth. After editing a canonical
skill, regenerate the Codex/Gemini projections and the Claude app plugin. Never edit
the generated files under `<agent>/skills/vorbit-shared/workflows/`, the mirrored asset
directories or `claude-app/`:

```bash
python3 -m vorbit_core.project_skills --write   # regenerate
python3 -m vorbit_core.project_skills --check   # exit 1 if anything is stale
```

One thing is synced by hand: the `description` line in `codex/skills/vorbit-<name>/SKILL.md` and `gemini/skills/vorbit-<name>/SKILL.md`. `pytest` (`test_agent_skill_sets_and_descriptions_stay_in_sync`) fails when they drift.

`pytest` fails (`test_projected_outputs_are_fresh`) when a canonical edit lands
without regeneration. The only hand-written agent workflow is `implement-loop.md`.
Its Claude implementation depends on a Stop hook other runtimes do not have.

## Testing

```bash
# Install dev dependencies first
pip install -e ".[dev]"

# Run all tests
pytest
```

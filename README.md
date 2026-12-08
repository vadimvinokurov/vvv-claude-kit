# vvv-claude-kit

A personal collection of skills and hooks for Claude Code, designed as a
companion to the `superpowers` plugin: superpowers owns the process pipelines,
this kit carries the operating layer around them (rules, testability
contracts, release gates).

## Install

```text
/plugin marketplace add vadimvinokurov/vvv-claude-kit
```

then in `/plugins` install **vvv-claude-kit** (or with the command):

```text
/plugin install vvv-claude-kit@vvv-claude-kit
```

Installing the plugin also installs its dependencies from the official `anthropic-plugin-directory` marketplace:

- **superpowers** — disciplined skill-driven workflow
- [web-design-guidelines](https://github.com/vercel-labs/agent-skills) — pre-ship web audit; not a plugin dependency, install with `npx skills add vercel-labs/agent-skills --skill web-design-guidelines`

## Updating

The plugin version lives in `.claude-plugin/plugin.json`; after a push — if you installed it, `/plugins` shows an **Update** button for the marketplace.

## Releasing

This repository uses the kit it ships: `.claude/settings.json` in this repo
registers the `release-tag-gate` project-local hook (installed by the kit's
own `/release-tag-gate` skill — dogfooding), root `release_gates.sh` runs all
hook/skill tests and writes the `.release-gates/last-run.json` marker, and
the hook refuses to publish a tag without a green marker for the exact commit
being tagged. The same test list runs on GitHub Actions
(`.github/workflows/tests.yml`).

## What's inside

| Skill | Purpose |
|---|---|
| `common-rules` | The operating rules for every session: never fabricate, think before coding, simplicity first, surgical changes, goal-driven execution, commit conventions, direct communication style, when to ask versus proceed. Injected into every session by the `load-common-rules` SessionStart hook; also trigger-based by description. |
| `release-gates` | A release tag is published only after the project's `release_gates.sh` ran green on the exact commit being tagged (marker file as evidence); the gate list is the script, never memory; after publication a CI failure is an environment-diff task, not another tag push. Installer: `release-tag-gate`; the template script and the project-local gate hook ship in that skill. |
| `init-secrets-gate` | Per-project secrets guard, init-only: scans the project for secret-shaped files and directories, asks the user via AskUserQuestion which findings to protect (multi-select over concrete findings, free-form additions via "Other"; no default set — the engine's template ships empty), then compiles the confirmed set into the copied engine at `.claude/hooks/protect_secrets.py`, registers the PreToolUse hook in the project's `.claude/settings.json` (stops the agent) and installs the same engine as the project's real git pre-commit hook respecting `core.hooksPath` (stops the human at the terminal). A `.gitignore` merge and an informational `CLAUDE.md`/`AGENTS.md` section complete it; `.example`/`.template` always allowed. Unselected findings appear in the report only, installed nowhere. No plugin hook — the guard lives in the project. |
| `release-tag-gate` | Per-project release gate: an installer skill that discovers gate commands, asks what a release must run (full suite → strict type check → interface tests → goldens by default), writes the project's `release_gates.sh` with filled `GATES` and installs the project-local tag hook; publication of a tag is refused until a green marker exists for the tagged commit. Companion protocol: `release-gates`. |

## Hooks

| Hook | Purpose |
|---|---|
| `load-session-rules` | SessionStart hook that injects the session rules into every session's context — `common-rules` (operating policy). Guaranteed present, not probabilistically triggered. |

The plugin ships exactly one hook (`load-session-rules`); project-level
guards are installed per project by the `init-secrets-gate` and
`release-tag-gate` skills (engine/script copied into `.claude/` or the
project's hooks dir, registration merged into the project's
`.claude/settings.json`).

## Structure

```
.claude-plugin/marketplace.json   # marketplace manifest
.claude-plugin/plugin.json        # plugin manifest (version lives here)
skills/                           # skills (auto-discovered); installer skills carry
                                  # their hook engine + templates in references/
hooks/hooks.json                  # SessionStart-only hook registration (auto-registered)
release_gates.sh                  # THIS repository's own release gates (dogfooding)
.github/workflows/tests.yml       # CI running the same test list
tests/test_protect_secrets.py     # secret-protection hook tests (python3 tests/test_protect_secrets.py)
tests/test_common_rules_skill.py  # common-rules skill migration tests (python3 tests/test_common_rules_skill.py)
tests/test_session_rules_hook.py  # SessionStart session-rules injection wiring tests
tests/test_release_tag_gate.py    # release-tag-gate hook tests (real temp git repo)
```

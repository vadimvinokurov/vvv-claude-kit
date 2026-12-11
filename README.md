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
registers the tag-gate project-local hook (installed by the kit's
own `/init-release-gate` skill — dogfooding), root `release_gates.sh` runs all
hook/skill tests and writes the `.release-gates/last-run.json` marker, and
the hook refuses to publish a tag without a green marker for the exact commit
being tagged. The same test list runs on GitHub Actions
(`.github/workflows/tests.yml`).

## What's inside

| Skill | Purpose |
|---|---|
| `common-rules` | The operating rules for every session: never fabricate, think before coding, simplicity first, surgical changes, goal-driven execution, commit conventions, direct communication style, when to ask versus proceed, advisor conduct — a stated solution is first evaluated (risks, gaps, alternatives) and the agent's own reasoned conclusion is stated before executing, agreement and disagreement are never performative. Injected into every session by the `load-common-rules` SessionStart hook; also trigger-based by description. |
| `init-release-gate` | Per-project release gate, init-only: scans the repo (tag history, verified-runnable gate commands, the CI line), asks what a release must run via AskUserQuestion (multiSelect over verified candidates + "Other"; zero gates → install stops, nothing to gate; no tag releases → rules only, the hook stays tag-only), then writes `release_gates.sh` with the confirmed `GATES` (existing script updated in place, never duplicated), runs the gates once — a red gate stops the install and the hook is never registered —, registers the tag-gate hook in `.claude/settings.json` (refusing tag publication until the marker says `ok:true` for the checked-out HEAD), and writes the Release rules into the project's `CLAUDE.md`/`AGENTS.md` (rewritten on update, never skipped). Gates before hook registration, so a partially-installed state can never block every push. |
| `init-secrets-gate` | Per-project secrets guard, init-only: scans the project for secret-shaped files and directories, asks the user via AskUserQuestion which findings to protect (multi-select over concrete findings, free-form additions via "Other"; no default set — the engine's template ships empty), then compiles the confirmed set into the copied engine at `.claude/hooks/protect_secrets.py`, registers the PreToolUse hook in the project's `.claude/settings.json` (stops the agent) and installs the same engine as the project's real git pre-commit hook respecting `core.hooksPath` (stops the human at the terminal). A `.gitignore` merge and an informational `CLAUDE.md`/`AGENTS.md` section complete it; `.example`/`.template` always allowed. Unselected findings appear in the report only, installed nowhere. No plugin hook — the guard lives in the project. |

## Hooks

| Hook | Purpose |
|---|---|
| `load-session-rules` | SessionStart hook that injects the session rules into every session's context — `common-rules` (operating policy). Guaranteed present, not probabilistically triggered. |

The plugin ships exactly one hook (`load-session-rules`); project-level
guards are installed per project by the `init-secrets-gate` and
`init-release-gate` skills (engine/script copied into `.claude/` or the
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
tests/test_release_tag_gate.py    # release-gate hook tests (real temp git repo)
```

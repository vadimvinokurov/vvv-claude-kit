---
name: init-secrets-gate
description: Use when the user asks to protect secrets in a project, init a secrets gate, or set up secret guards (.env, keys, credentials): scans the project, asks the user via AskUserQuestion which findings to protect, then installs a per-project guard — a PreToolUse hook stopping the agent, a real git pre-commit hook stopping a human commit, a .gitignore merge and an informational CLAUDE.md section.
---

# Init Secrets Gate — install a per-project secrets guard

**What this skill provisions:** a hook-level secret guard living **in the
project**, not in any plugin: the engine at `.claude/hooks/protect_secrets.py` (copied from this skill's `references/protect_secrets.py` with the user-confirmed set compiled in), a PreToolUse registration in the project's `.claude/settings.json` (stops the agent), and a real git pre-commit hook (stops the human at the terminal). A `.gitignore` merge and an informational `CLAUDE.md` section complete the install. Nothing generic: the protected set is exactly what the user confirms — the engine's template ships an empty set, and nothing is assumed on the agent's part.

## Step 1 — scan before any question

Collect findings as candidates only, neither protected nor remembered:

1. Files already matching obvious secret shapes: `.env*`, `*.pem`, `*.key`, `*.pem`-style vendor keys, `.secrets*/`, `.secret/` directories (case-sensitive, project-wide, respecting nothing but existence — a candidate may already be in `.gitignore`; say so in its option label).
2. A bounded grep over project files for suspicious basenames: `*secret*`, `*credential*`, `*token*`, `id_rsa*`, `.netrc`, `*.p12` (exclude dependency/vendor directories and `.git`).
3. A bounded grep for embedded secret-like constants: `(API_KEY|SECRET|TOKEN|PASSWORD|PRIVATE_KEY)[A-Z0-9_]*\s*=\s*['"][^'"]+` in source files (exclude the same dirs; report the file, not the value — never quote the matched text into the questionnaire).
4. Note the current `.gitignore` state: which candidates are already ignored.

Do not add patterns you did not find and the user did not name. The empty-scan case is normal: the questionnaire then has its pattern(s) typed by the user via "Other".

## Step 2 — questionnaire (AskUserQuestion, multiSelect)

Build one or more AskUserQuestion calls, `multiSelect: true`, with the scan findings as options (max 4 options per question — when more are found, split across several questions; every option shows the concrete found file or directory, not an abstract pattern). The user ticks what must be protected and may append free-form glob patterns or paths via "Other" (e.g. `credentials*.json`, `.netrc`). Findings the user does not tick are installed nowhere; they reappear only in the final report.

After the selection: read the confirmed set back to the user in one line (patterns + dirs) and proceed — no second round unless the user wants edits.

## Step 3 — install (exact, per confirmed set)

1. `mkdir -p .claude/hooks`, copy this skill's `references/protect_secrets.py` → `.claude/hooks/protect_secrets.py`.
2. **Compile the confirmed set into the copy** (Edit, text-level): `PROTECTED_FILE_PATTERNS` ← the confirmed file-pattern list; `PROTECTED_DIR_NAMES` ← the confirmed dir names. The template ships both empty — never "keep the defaults" or merge with any generic list: what is in the list must be exactly what the user confirmed.
3. **Register the PreToolUse hook** in the project's `.claude/settings.json` — merge, never overwrite: read the file if it exists and preserve every key you did not touch. Add to `hooks.PreToolUse` (create levels as needed; if a group with the same matcher exists, append to its `hooks` array):
```json
{
  "matcher": "Read|Grep|Glob|Write|Edit|Bash",
  "hooks": [
    {
      "type": "command",
      "command": "python3 .claude/hooks/protect_secrets.py",
      "timeout": 15
    }
  ]
}
```
4. **Install the pre-commit hook** (guards the human): hooks directory = `git config core.hooksPath` when set, else `.git/hooks`. If a `pre-commit` file exists, never overwrite it — read it and insert one line immediately after the shebang: `python3 .claude/hooks/protect_secrets.py --pre-commit || exit 1` (the `|| exit 1` makes a blocking engine verdict abort the commit; without `exec` — an `exec` line would terminate the script there and silently disable the rest of the user's hook). If the script's very next line is an `exec` of its own, our line still runs first and its failure still blocks; report the composed layout to the user. Otherwise create the file with exactly:
```sh
#!/bin/sh
exec python3 .claude/hooks/protect_secrets.py --pre-commit
```
and `chmod +x` it.
5. **Merge `.gitignore`:** add each confirmed path if absent (the exact line, no duplicates); never rewrite existing lines.
6. **Append the informational section** to the project's `CLAUDE.md` (if absent, `AGENTS.md`; if both absent, create `CLAUDE.md`): the confirmed set, the engine and both hook locations, and that enforcement is mechanical at hook level — the section documents, it does not enforce. Merge idempotently (skip if the section already exists).

## Step 4 — verify with real calls

1. Probe the engine stdin: an `echo` of the Read payload with a confirmed path → deny JSON on stdout; the same with a plain file (e.g. `README.md`) → empty output, exit 0.
2. Probe the `.example`/`.template` exception on the confirmed set (e.g. if `env*` is confirmed): `X.example`/`X.template` → allowed.
3. Probe Bash: a command naming a confirmed path (`cat <path>`) → deny.
4. Probe the pre-commit hook as a human would: create a scratch file at a confirmed path, `git add` it, run the hooks-dir `pre-commit` executable → exit 1 with the file in stderr; unstage and remove the scratch file.
5. `core.hooksPath`: the probe above must run through the same hooks dir resolved in install step 4.

## Step 5 — report

- The confirmed set (patterns and dirs) and every install location: engine, PreToolUse registration, pre-commit hook, `.gitignore` lines, `CLAUDE.md`/`AGENTS.md` section.
- Probe results: commands and outputs, not claims.
- **Scan findings the user did not select** — informational: they are not protected, and the report says so in one line each.
- Idempotent re-run: re-running this skill rescan-and-reasks, recompiles the copy, and re-merges registration/`.gitignore`/docs without duplicates.
- Removal: delete the PreToolUse group from `.claude/settings.json`, delete `.claude/hooks/protect_secrets.py`, remove the exec line (or the created `pre-commit` script) from the hooks dir, remove the `.gitignore` lines and the docs section.

## Relation to the other skills

- Session-side rules (`CLAUDE.md` of this kit) never replace this guard: the prohibition is mechanical, at hook level, for both the agent and the human.
- Tests for the engine live in the plugin repo (`tests/test_protect_secrets.py`).

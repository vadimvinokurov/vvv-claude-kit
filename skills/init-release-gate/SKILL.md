---
name: init-release-gate
description: Use when the user asks to set up release gates, tag protection, or a release check for a project, or to init a release gate scans the repository, asks what a release must run via AskUserQuestion, installs release_gates.sh plus a project-local PreToolUse hook that refuses tag publication until the release-gates marker says ok:true for the current HEAD, and writes the Release rules into the project's CLAUDE.md.
---

# Init Release Gate — install per-project release gates

**What this skill provisions (all in the project):**

1. `release_gates.sh` at the project root — written from this skill's
`references/release_gates.sh` with the confirmed `GATES` array filled. An existing `release_gates.sh` found anywhere (e.g. `scripts/`) is updated in place at its current location — never duplicated.
2. The tag-gate engine at `.claude/hooks/release_tag_gate.py` (copied from this skill's `references/release_tag_gate.py`) — only when tags are the release vehicle.
3. Registration in the project's `.claude/settings.json`.
4. A **Release** section in the project's `CLAUDE.md` (fallback `AGENTS.md`, else create `CLAUDE.md`) carrying the release rules.

The design criterion: **a minimal release gate, not a check-everything suite** — a broken build cannot be tagged, and the must-do checks run mechanically. Nothing is gated that the scan cannot prove runnable and the user does not confirm.

## Step 1 — scan before any question

1. Release vehicle: the `git tag` history (a naming scheme like `v0.27.0` falls out of it — read, reported; never invented) and version-bearing files (`package.json` `version`, `pyproject.toml`, plugin manifests).
2. Gate command candidates, each **verified runnable before it is proposed** (a gate that isn't runnable is a false marker): test runners (`pytest`/`unittest`, `package.json` test scripts, `Makefile` targets), typecheck/lint entries, an existing `release_gates.sh` (→ update mode).
3. CI: whether `.github/workflows/*.yml` exists and what it runs — one line into the report; never auto-synced or edited.

## Step 2 — questionnaire (AskUserQuestion, one question per topic)

1. **Does this repo publish releases as git tags?** Recommended when the tag history shows tags. "No tag releases" is valid: no hook is installed (a publication rule without an enforcing event is prose anyway) — the script and the rules section are installed anyway, and the report states this limit.
2. **Gates and order** (`multiSelect`: true, options = the verified scan candidates, free-form additions via "Other"; 4 options per question max, the question continues when the topic continues). Default order — full suite first, everything else after: full test suite → typecheck/lint → goldens/interface (only when they exist). One shell command per gate, runnable from the repo root. Minimal-first: fewer, real, runnable gates beat a long list — marginal candidates ride as an "Other" hint, not as options. The full test suite is the one gate treated as non-negotiable when the project has any test suite at all.

**If zero gates survive** (no candidates verified and the user added nothing via "Other"): **nothing to gate** — install stops, nothing is written, and the report says so; a project with no runnable check cannot have a broken-build gate, and inventing one is out of design scope.

## Step 3 — install (exact; the hook is registered only after a green run, so a partially-installed state can never be a hook that blocks every push while the marker can never turn green)

1. Write `release_gates.sh` from the template with the confirmed `GATES` in release order; `chmod +x` (see step-1 location rules above).
2. `.release-gates/` appended to the project's `.gitignore` if absent (merge; the marker is a local artifact).
3. **Run the gates once:** `bash release_gates.sh` → all gates green, the marker `.release-gates/last-run.json` written with the current HEAD. **A red gate stops here and is reported** — the script stays for the user, the hook is not registered, and the user decides between fixing code and adjusting the questionnaire's `GATES` (never blank-check a red suite). The same stop applies in the no-tags branch.
4. If tags are the release vehicle (and gates are green): `mkdir -p .claude/hooks`, copy this skill's `references/release_tag_gate.py` → `.claude/hooks/release_tag_gate.py`, and register in the project's `.claude/settings.json` — merge, never overwrite (preserve every key you did not touch; append to an existing `Bash` matcher group when one matches):
```json
{
  "matcher": "Bash",
  "hooks": [
    {
      "type": "command",
      "command": "python3 .claude/hooks/release_tag_gate.py",
      "timeout": 15
    }
  ]
}
```
5. **Write the Release section** into the project's `CLAUDE.md` (fallback `AGENTS.md`, else create `CLAUDE.md`): on update mode a section already there is **rewritten in place** — never skipped (a stale gate list in the rules would break "the gate list is the script"); merge leaves the rest of the file untouched. The section, filled from the questionnaire:

- A release tag is published only after `bash release_gates.sh` ran green on the exact commit being tagged; the marker `.release-gates/last-run.json` carries that commit and `ok: true`. The publication refusal is mechanical (the hook), not agent discipline.
- The gate list is the `GATES` array in `release_gates.sh` — never memory: `<confirmed gates in order>`.
- A red gate stops the release: fix the code, or — with a stated reason — adjust `GATES`; a check is never silenced to get green.
- A CI failure after green local gates on the same commit is an environment-diff task, not a re-push.
- Full gates run once, at the release; while iterating, gates run scoped (the touched module's test file), never the whole list.

   This section is enforcement-adjacent documentation: the hook carries the publication refusal; the rest of the section is what the agent follows at a release task.

## Step 4 — verify with real calls

1. Hook probe (when the hook was registered): a fake `git push --tags` payload into `python3 .claude/hooks/release_tag_gate.py` with the green marker → empty output, exit 0; after touching a file (HEAD changes) → deny JSON.
2. Report: the gate list, script/hook/registration/`.gitignore`/docs locations, the gates-run result (commands and output, not claims), the observed tag scheme, the CI line, and that re-running the skill is update mode (re-scan, re-ask, gates re-run, the Release section rewritten, registration merged idempotently).
3. Removal: delete the `Bash` PreToolUse group entry from `.claude/settings.json`, delete `.claude/hooks/release_tag_gate.py`, remove the Release section, remove the `.gitignore` line; keep `release_gates.sh` and the marker if the project still releases.

Tests for the engine live in the plugin repo (`tests/test_release_tag_gate.py`).

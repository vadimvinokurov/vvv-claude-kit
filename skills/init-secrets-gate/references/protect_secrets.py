#!/usr/bin/env python3
"""Project-local secrets guard: PreToolUse hook + git pre-commit check.

Installed into the project by the /init-secrets-gate skill
(.claude/hooks/protect_secrets.py): registered in the project's
.claude/settings.json for every Read/Grep/Glob/Write/Edit/Bash call, and
called with `--pre-commit` as the project's git pre-commit hook (the
human at the terminal is guarded by the same engine).

Stdin mode: reads the hook payload JSON; on denial prints a PreToolUse
permission decision (exit 0), otherwise prints nothing and exits 0.
Malformed input fails open silently. `--pre-commit` mode: exits 1 with a
message per protected staged path when the index holds a protected path,
exits 0 otherwise; a git failure fails open.

What is protected: exactly the set the user confirmed when the
/init-secrets-gate skill installed this copy — it rewrites
PROTECTED_FILE_PATTERNS / PROTECTED_DIR_NAMES below (the template ships
them empty; a canonical install comment sits beside each). Paths match
any path segment, `..` is resolved; a basename ending in `.example` or
`.template` (e.g. `.env.example`) is always allowed.

Rules: file-giving tools are denied by path; other Bash commands are
denied when a token names a protected path; `git add/commit/rm/mv/cp/stash`
are decided by the real git index (staged / dirty files), not by the
command text, so a commit message mentioning a secret path stays allowed.
For Grep *pattern* input (a content regex, not a file selection) only the
protected dirs and the strict prefix part of the confirmed set apply
(see pattern_segment_protected) — an ordinary code regex like `api\.key`
must not be blocked by a `*.key` confirmation. Glob patterns are file
selections and get the full check. Guards against ordinary agent
behavior, not adversarial obfuscation.

Tests: tests/test_protect_secrets.py (run `python3 tests/test_protect_secrets.py`).
"""

import fnmatch
import json
import os
import re
import subprocess
import sys

# The protected set, compiled by the /init-secrets-gate skill at install
# from the set the user confirmed (text-level edit of the project copy).
# The template ships empty — no built-in defaults; a list comment shows a
# canonical install for guidance:
PROTECTED_FILE_PATTERNS = []  # e.g. [".env", ".env.*", "*.pem", "*.key"]
PROTECTED_DIR_NAMES = set()  # e.g. {".secrets", ".secret"}
SAFE_SUFFIXES = (".example", ".template")

# Tools whose input is a path or pattern string. The `pattern` key of Grep
# is a content regex (strict .env/dir check only, see
# pattern_mentions_protected_name); Glob patterns select files and keep the
# full check.
TOOLS_WITH_STRING_INPUT = {
    "Read": ("file_path",),
    "Write": ("file_path",),
    "Edit": ("file_path",),
    "Grep": ("path", "pattern"),
    "Glob": ("path", "pattern"),
}
STRICT_PATTERN_KEYS = {("Grep", "pattern")}

# Bash segments containing these git subcommands are decided by scanning
# the real index (git status --porcelain), not the command text — so a
# legitimate commit message may mention `.env` without being blocked.
GIT_INDEX_SUBCOMMANDS = {"add", "commit", "rm", "mv", "cp", "stash"}

# Shell segment separators for compound commands.
SEGMENT_SPLIT = re.compile(r"\|\||&&|;|\|")
# Token separators within one shell segment.
TOKEN_SPLIT = re.compile("[\\s='\"|:&,()]+")

DENIED_TOOLS_FOR_BASH_MESSAGE = "Protected secrets path blocked: {what}"


def name_protected(name):
    """True if a single path component is a protected file name.

    Matching is fnmatch against the install-compiled PROTECTED_FILE_PATTERNS
    (case-sensitive regardless of platform); a `.example`/`.template` name
    is always allowed first. A glob-style selection token (e.g. `*.env*`
    from a Glob pattern input) is normalized by stripping edge `*` before a
    second fnmatch attempt.
    """
    if name.endswith(SAFE_SUFFIXES):
        return False
    if any(fnmatch.fnmatchcase(name, p) for p in PROTECTED_FILE_PATTERNS):
        return True
    stripped = name.strip("*")
    if stripped == name or stripped.endswith(SAFE_SUFFIXES):
        return False
    return any(fnmatch.fnmatchcase(stripped, p) for p in PROTECTED_FILE_PATTERNS)


def path_segments(raw):
    """Split a path-ish string into resolved dot-path components."""
    segments = []
    for part in raw.split("/"):
        part = part.strip()
        if part in ("", "."):
            continue
        if part == "..":
            if segments:
                segments.pop()
            continue
        segments.append(part)
    return segments


def is_protected_path(raw):
    """True if any component of a path/pattern is a protected name or dir."""
    for segment in path_segments(raw):
        if segment in PROTECTED_DIR_NAMES:
            return True
        if name_protected(segment):
            return True
    return False


def mentions_protected_name(text):
    """True if a free-form string (regex pattern, etc.) names a protected path."""
    normalized = text.replace("\\", "")
    return any(
        is_protected_path(token)
        for token in TOKEN_SPLIT.split(normalized)
        if token
    )


def pattern_mentions_protected_name(text):
    """Grep-pattern variant: a content regex, not a file path.

    A Grep pattern does not select files, so the loose `*.pem`/`*.key`
    suffix check does not apply (`api\\.key` as a code regex is ordinary
    search). The `.env` family and the secret dirs stay absolute: a
    pattern that names them is probing env/secret state. Glob patterns
    are file selections and use the full check instead.
    """
    normalized = text.replace("\\", "")
    return any(
        pattern_segment_protected(segment)
        for token in TOKEN_SPLIT.split(normalized)
        if token
        for segment in path_segments(token)
    )


def pattern_segment_protected(segment):
    """Grep-pattern check on one segment: dirs plus strict patterns only.

    Strict check (a content regex, not a file selection): a pattern
    applies strictly iff it is an exact literal (no wildcards) or of
    form `L*` (one trailing `*`, no other wildcards) — a segment matches
    strictly iff it is `base` or starts with `base + "."`. Suffix and
    infix patterns (e.g. `*.pem`) never restrict a Grep content regex —
    an ordinary code search for `api\\.key` must stay allowed. Dirs stay
    protected in both modes.
    """
    if segment in PROTECTED_DIR_NAMES:
        return True
    for pattern in PROTECTED_FILE_PATTERNS:
        base = pattern_base(pattern)
        if base is not None and (
            segment == base or segment.startswith(base + ".")
        ):
            return True
    return False


def pattern_base(pattern):
    """The prefix that drives the strict check for one pattern.

    Exact literals (no wildcards) match themselves and their `.`-prefixed
    children; `L*` matches `L` and `L.`-prefixed children; other shapes
    (suffix `*X`, infix `A*B`, `?`) never restrict a content regex.
    """
    if "*" not in pattern and "?" not in pattern:
        return pattern
    if pattern.endswith("*") and "*" not in pattern[:-1] and "?" not in pattern:
        return pattern[:-1]
    return None


def parse_porcelain(status_output):
    """Paths (one per line, renames resolved) from porcelain output lines."""
    paths = []
    for line in status_output.splitlines():
        if len(line) < 4:
            continue
        path = line[3:]
        if " -> " in path:
            path = path.split(" -> ", 1)[1]
        paths.append(path.strip().strip('"'))
    return paths


def index_has_protected_files(status_output):
    """True if `git status --porcelain` output lists any protected path."""
    return any(is_protected_path(p) for p in parse_porcelain(status_output))


def git_output(args, cwd):
    """stdout of a git command in cwd, or None on any failure."""
    try:
        proc = subprocess.run(args, cwd=cwd, capture_output=True, text=True)
    except OSError:
        return None
    if proc.returncode != 0:
        return None
    return proc.stdout


def porcelain_paths(cwd, include_untracked):
    """Paths shown by `git status --porcelain` in cwd, None on git failure."""
    status = git_output(
        ["git", "-c", "core.quotePath=false", "status", "--porcelain"], cwd
    )
    if status is None:
        return None
    lines = status.splitlines()
    if not include_untracked:
        lines = [line for line in lines if not line.startswith("??")]
    return parse_porcelain("\n".join(lines))


def decide_git(tokens, cwd):
    """Decide one shell segment that starts with `git`. None = not denied."""
    subcommands = [t for t in tokens[1:] if t in GIT_INDEX_SUBCOMMANDS]

    def deny_paths(paths, label):
        for path in paths:
            if is_protected_path(path):
                return denied(f"protected secrets files would be {label}: {path}")
        return None

    if not subcommands:
        for token in tokens[1:]:
            if mentions_protected_name(token):
                return denied(f"protected secrets path in command: {token}")
        return None

    for sub in subcommands:
        if sub == "commit":
            staged = git_output(["git", "diff", "--cached", "--name-only"], cwd)
            if staged:
                decision = deny_paths(staged.splitlines(), "committed")
                if decision:
                    return decision
            if "-a" in tokens:
                tracked = porcelain_paths(cwd, include_untracked=False)
                if tracked is not None:
                    decision = deny_paths(tracked, "committed")
                    if decision:
                        return decision
            continue

        if sub == "stash":
            include_untracked = any(t in ("-u", "-a") for t in tokens)
            paths = porcelain_paths(cwd, include_untracked)
            if paths is not None:
                decision = deny_paths(paths, "stashed")
                if decision:
                    return decision
            continue

        # add / rm / mv / cp: operands name the paths directly; only a
        # wildcard operand would pull in other files, so scan the status.
        operands = [
            t for t in tokens[1:]
            if t not in GIT_INDEX_SUBCOMMANDS and not t.startswith("-")
        ]
        decision = deny_paths(operands, "added")
        if decision:
            return decision
        if any(t in (".", "./", "*", "-A", "-a", "-all") for t in tokens):
            wildcard = porcelain_paths(cwd, include_untracked=True)
            if wildcard is not None:
                decision = deny_paths(wildcard, "added")
                if decision:
                    return decision
    return None


def decide_bash(command, cwd):
    decision_or_none = None
    for segment in SEGMENT_SPLIT.split(command):
        tokens = [t for t in TOKEN_SPLIT.split(segment) if t]
        if tokens and tokens[0] == "git":
            decision_or_none = decide_git(tokens, cwd)
        else:
            for token in tokens:
                if is_protected_path(token) or mentions_protected_name(token):
                    decision_or_none = denied(f"protected secrets path in command: {token}")
                    break
        if decision_or_none:
            break
    return decision_or_none or allowed()


def denied(reason):
    return {"decision": "deny", "reason": reason}


def allowed():
    return {"decision": "allow"}


def decide(payload):
    tool = payload.get("tool_name") or ""
    tool_input = payload.get("tool_input") or {}
    if not isinstance(tool_input, dict):
        return allowed()

    if tool == "Bash":
        command = tool_input.get("command")
        if isinstance(command, str):
            cwd = payload.get("cwd") or os.getcwd()
            return decide_bash(command, cwd)
        return allowed()

    if tool in TOOLS_WITH_STRING_INPUT:
        for key in TOOLS_WITH_STRING_INPUT[tool]:
            value = tool_input.get(key)
            if not isinstance(value, str):
                continue
            if (tool, key) in STRICT_PATTERN_KEYS:
                if pattern_mentions_protected_name(value):
                    return denied(
                        f"protected secrets path blocked: {key}={value}"
                    )
            elif is_protected_path(value) or mentions_protected_name(value):
                return denied(f"protected secrets path blocked: {key}={value}")
    return allowed()


def pre_commit_verdict(cwd):
    """The git pre-commit check: (exit_code, protected staged paths).

    Lists the staged tree (`git diff --cached --name-status`); a git
    failure fails open (exit 0), consistent with the hook's
    ordinary-behavior stance. A staged deletion of a protected path is
    remediation, not a leak — it never blocks the commit. Any other
    staged protected path blocks it.
    """
    status = git_output(
        [
            "git", "-c", "core.quotePath=false",
            "diff", "--cached", "--name-status",
        ], cwd,
    )
    if status is None:
        return 0, []
    protected = []
    for line in status.splitlines():
        change, _, path = line.partition("\t")
        path = path.rpartition("\t" if " -> " in path else "\t")[2].strip('"')
        if change.lstrip("0123456789") == "D":
            continue
        if is_protected_path(path):
            protected.append(path)
    return (1 if protected else 0), protected


def main():
    if "--pre-commit" in sys.argv[1:]:
        code, protected = pre_commit_verdict(os.getcwd())
        for path in protected:
            print(
                f"commit blocked: protected secrets file staged: {path}",
                file=sys.stderr,
            )
        return code
    try:
        payload = json.load(sys.stdin)
    except Exception:
        return 0
    result = decide(payload)
    if result["decision"] == "deny":
        decision = {
            "hookSpecificOutput": {
                "hookEventName": "PreToolUse",
                "permissionDecision": "deny",
                "permissionDecisionReason": result["reason"],
            }
        }
        print(json.dumps(decision))
    return 0


if __name__ == "__main__":
    sys.exit(main())

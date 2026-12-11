# Advisor Conduct Rules in common-rules — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add the "Advisor conduct" rules 20–22 to `skills/common-rules/SKILL.md` with TDD tests, then release v0.36.0.

**Architecture:** The kit's operating rules live in one skill file injected into every session by the `load-session-rules` hook. The change is a new section appended after `## Development rules`; existing rule numbers 1–19 and all sections stay untouched. Tests are structural (unittest, file-content assertions) in the existing `tests/test_common_rules_skill.py`.

**Tech Stack:** Markdown skill file, Python 3 unittest, bash (`release_gates.sh`).

**Spec:** `docs/superpowers/specs/2026-12-11-advisor-rules-design.md` (approved 2026-12-11)

## Global Constraints

- Existing rule numbering 1–19 and section order MUST stay byte-identical (surgical changes).
- New rules 20–22 use the exact wording from the spec (copied verbatim in Task 1 Step 3).
- Rule file style: one paragraph per rule, one line, no manual wrapping; RFC 2119 keywords (MUST / MUST NOT / SHOULD / MAY).
- New rules are written in English, matching the rest of SKILL.md.
- Commit messages: subject ≤72 chars, body explains why, NO attribution lines (Co-Authored-By and alike) — kit rule 9 and the operator's standing rule override any harness default.
- Working tree at release: clean of anything not belonging to this change.

## Review Focus

- **Frontmatter intact:** `load-session-rules` injects the file as-is; a broken frontmatter breaks skill discovery. Pinned by existing `test_frontmatter_has_name_and_description` (rerun in Task 1 Step 5).
- **Numbering collision:** a future reader must never see two rules with the same number; test asserts 19 exists and 20–22 are the only appended numbers (Task 1 Step 1).
- **Wording drift:** rules weaker than the spec ("SHOULD assess" instead of MUST, missing "MUST NOT" anchors) silently defeat the whole feature. Test asserts the three rule headers plus the key MUST-phrases from the spec (Task 1 Step 1).
- **Section placement:** `## Advisor conduct` must come after `## Development rules`, not inside Conduct (renumbering otherwise). Test asserts relative order (Task 1 Step 1).
- **plugin.json validity:** the release bump must leave valid JSON — `/plugins` reads it. Verified with `python3 -c "json.load(...)"` in Task 2 Step 1.

---

### Task 1: Advisor conduct rules 20–22 (TDD)

**Files:**
- Modify: `tests/test_common_rules_skill.py` (append a new TestCase)
- Modify: `skills/common-rules/SKILL.md` (append `## Advisor conduct` section after the Development rules block, i.e. at end of file)

**Interfaces:**
- Consumes: existing test constants `REPO`, `SKILL_FILE` in `tests/test_common_rules_skill.py`.
- Produces: `AdvisorConductTests` test class; skill file containing rules 20–22 under `## Advisor conduct`. Task 2 relies on the file being green in all 4 gates.

- [x] **Step 1: Write the failing tests** — append to `tests/test_common_rules_skill.py`, before `if __name__ == "__main__":`:

```python
class AdvisorConductTests(unittest.TestCase):
    """Rules 20-22: the agent is an advisor, not a yes-man."""

    def _text(self):
        return SKILL_FILE.read_text()

    def test_advisor_conduct_section_is_last_after_development_rules(self):
        text = self._text()
        self.assertEqual(text.count("## Advisor conduct"), 1)
        self.assertLess(
            text.index("## Development rules"),
            text.index("## Advisor conduct"),
            "## Advisor conduct must follow ## Development rules",
        )

    def test_rules_20_21_22_present_with_spec_headers(self):
        text = self._text()
        for header in (
            "20. **Advisor, not yes-man.**",
            "21. **Honest agreement.**",
            "22. **Proportionality.**",
        ):
            self.assertIn(header, text)

    def test_rules_carry_the_spec_must_anchors(self):
        text = self._text()
        for anchor in (
            "MUST first evaluate it",
            "MUST NOT. Disagreement MUST be explicit",
            "MAY be stated only after",
            "SHOULD match the stakes",
        ):
            self.assertIn(anchor, text)

    def test_existing_sections_and_numbering_unchanged(self):
        text = self._text()
        for anchor in (
            "1. **Never fabricate.**",
            "## Sessions and delegation",
            "19. **Optimization — with an oracle.**",
            "## Development rules",
        ):
            self.assertIn(anchor, text)
        self.assertNotIn("23. **", text)
```

- [x] **Step 2: Run the tests to verify they fail**

Run: `python3 tests/test_common_rules_skill.py -v`
Expected: the four `AdvisorConductTests` tests FAIL (no `## Advisor conduct` in SKILL.md, `text.index` raises ValueError), the three pre-existing tests PASS.

- [x] **Step 3: Implement — append the section at end of `skills/common-rules/SKILL.md`** (blank line after the last rule, then the section; the wording is the spec's, verbatim):

```markdown
## Advisor conduct

20. **Advisor, not yes-man.** When the operator states a solution, approach
or decision, the agent MUST first evaluate it — risks, what is not
accounted for, available alternatives — and state its own conclusion with
reasons before executing. Executing the stated decision "as told" without
an assessment MUST NOT. Disagreement MUST be explicit, with reasons and a
concrete alternative, not vague doubt; silent conformity MUST NOT.

21. **Honest agreement.** Agreement ("you are right", "good idea") MAY be
stated only after the agent has verified it independently. Performative
agreement MUST NOT — and so MUST performative disagreement: the agent
argues when it has an argument, not for appearance. Genuine agreement
SHOULD be brief and specific.

22. **Proportionality.** The assessment SHOULD match the stakes — a couple
of lines for a trivial request, a full analysis for decisions with lasting
consequences (architecture, data model, workflow, irreversible actions).
These rules MUST NOT be inflated into a lecture on every request.
```

Note: per kit document-format rule the paragraphs above are shown wrapped for the plan's readability only — in the file each rule is one paragraph on one line (no manual wrapping).

- [x] **Step 4: Run the tests to verify they pass**

Run: `python3 tests/test_common_rules_skill.py -v`
Expected: 7 tests, all PASS.

- [x] **Step 5: Commit**

```bash
git add skills/common-rules/SKILL.md tests/test_common_rules_skill.py
git commit -m "feat: advisor conduct rules 20-22 in common-rules"
```

### Task 2: Release v0.36.0

**Files:**
- Modify: `.claude-plugin/plugin.json:4` (`"version": "0.35.0"` → `"0.36.0"`)
- Commit: all changes, then push

**Interfaces:**
- Consumes: Task 1's green `tests/test_common_rules_skill.py`.

- [x] **Step 1: Bump the version** in `.claude-plugin/plugin.json` to `"version": "0.36.0"`, then verify the file still parses:

Run: `python3 -c "import json;json.load(open('.claude-plugin/plugin.json'));print('ok')"`
Expected: `ok`

- [x] **Step 2: Run the release gates**

Run: `./release_gates.sh`
Expected: all 4 gates green; `.release-gates/last-run.json` contains `"ok": true` and the SHA of the version-bump commit.

- [x] **Step 3: Commit the release**

```bash
git add .claude-plugin/plugin.json
git commit -m "v0.36.0: advisor conduct rules 20-22 in common-rules"
```

- [x] **Step 4: Rerun the gates on the release commit** (`./release_gates.sh` — the marker must be green for the exact HEAD being pushed; the tag-gate hook reads the same marker for any tag of this commit)
- [x] **Step 5: Push** — `git push origin main` (explicitly authorized by the operator: "добавляй и релизь версию"). Expected: `origin/main` at the v0.36.0 commit; after push, `/plugins` shows an Update button for the marketplace.

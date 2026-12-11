"""Tests for the common-rules skill migration.

The plugin's operating rules (formerly common_agent_rules.md at the
plugin root, injected by SessionStart hook) live in the trigger-based
skill skills/common-rules/SKILL.md. The using-skills mandate and its
SessionStart hook were removed; the skill triggers by its description
at conversation start.
"""

import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SKILL_FILE = REPO / "skills" / "common-rules" / "SKILL.md"
OLD_RULES_FILE = REPO / "common_agent_rules.md"


class CommonRulesSkillTests(unittest.TestCase):
    """The rules live as the trigger-based common-rules skill."""

    def test_skill_file_exists_and_is_not_empty(self):
        self.assertTrue(
            SKILL_FILE.exists(), "skills/common-rules/SKILL.md is missing"
        )
        body = SKILL_FILE.read_text().strip()
        self.assertGreater(len(body), 0)

    def test_frontmatter_has_name_and_description(self):
        self.assertTrue(SKILL_FILE.exists(), "skills/common-rules/SKILL.md is missing")
        text = SKILL_FILE.read_text()
        self.assertTrue(text.startswith("---"), "SKILL.md lacks frontmatter")
        fm = text.split("---", 2)[1]
        self.assertIn("name: common-rules", fm)
        self.assertIn("description:", fm)

    def test_old_rules_file_is_removed(self):
        self.assertFalse(
            OLD_RULES_FILE.exists(),
            "common_agent_rules.md should be deleted after the migration"
        )


class AdvisorConductTests(unittest.TestCase):
    """Rules 20-22: the agent is an advisor, not a yes-man."""

    def _text(self):
        return SKILL_FILE.read_text()

    def test_advisor_conduct_section_is_the_last_section(self):
        text = self._text()
        idx = text.index("## Advisor conduct")
        self.assertLess(
            text.index("## Development rules"),
            idx,
            "## Advisor conduct must follow ## Development rules",
        )
        self.assertNotIn(
            "## ",
            text[idx + 1:],
            "## Advisor conduct must be the last section",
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

    def test_every_section_heading_is_preceded_by_a_blank_line(self):
        lines = self._text().splitlines()
        for i, line in enumerate(lines):
            if line.startswith("## "):
                self.assertTrue(
                    i == 0 or lines[i - 1] == "",
                    f"heading {line!r} at line {i + 1} needs a blank line before it",
                )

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


if __name__ == "__main__":
    unittest.main()

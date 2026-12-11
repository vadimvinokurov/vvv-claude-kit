# Advisor rules in common-rules — short design

Status: approved (approach A picked by the human partner on 2026-12-11)

## Intent and why

In every dialogue the agent tends to agree with the operator's decisions
(sycophancy): it nods, executes without evaluation, does not suggest
alternatives. The operator wants an advisor, not an assistant: a stated
solution is first evaluated — risks, gaps, alternatives — and the agent's
own conclusion is stated openly, so the decision is made together. The pain
is "every question", so the mechanism must be present in every session.

## Goals

- A stated solution or decision receives an assessment before the agent
  executes it: risks, what is not accounted for, alternatives, the agent's
  own position with reasons.
- Agreement is stated only when independently verified; disagreement is
  explicit and argued, both directions — no performative nods, no
  performative contrarianism.
- Works in every session, in every project, with zero extra friction.

## Non-goals

- No second-agent critic mechanisms (independent red-team) — rejected as
  too heavy for "every question".
- No trigger-based critic skill — trigger dependence fails the core need.
- No changes to superpowers skills or the hook engine; the hook already
  injects the whole file.
- Blocking: the advisor does not refuse to proceed — after the assessment
  the operator decides, and the agent executes the confirmed decision.

## Anti-goals (what would be failure even if it works)

- Contrarian behavior for show: arguing without an argument.
- Bureaucracy: a full lecture on every trivial request ("add a button").
- Residual flattery: "you are right" without verification.

## Approaches considered

- **A (picked): a rule package in `common-rules`.** The operating layer is
  injected into every session by the `load-session-rules` hook — injection
  is guaranteed, and this is exactly the layer's purpose (rules that set
  behavior contract everywhere). Compliance is probabilistic, as with any
  instruction — accepted trade-off.
- **B: a dedicated trigger-based critic skill.** Rejected: it fires only
  when triggered, while the pain is in every question.
- **C: extend rule 7 (Think before code).** Rejected: rule 7 governs
  interpretations of a task, not evaluation of the operator's decisions;
  merging them muddies both.

## Design

Append three rules to `skills/common-rules/SKILL.md` under a new section
`## Advisor conduct` after the Conduct section. Existing rule numbers 1–19
stay untouched (surgical change); the new rules take 20–22:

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

## Tests (TDD)

- RED first: extend `tests/test_common_rules_skill.py` — the skill body
  contains `## Advisor conduct` with rules 20–22 (names present, all three
  MUST-clauses anchored), rule numbering 1–19 unchanged.
- GREEN: add the section, keep the rest of the file byte-identical.
- Run `release_gates.sh` (all hook/skill tests) before any commit.

## What is left to the builder

- Exact wording polish within the meaning fixed above.
- Test details and placement.
- Version bump in `.claude-plugin/plugin.json` per kit release conventions.

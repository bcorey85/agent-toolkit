# Spec template

**`## Phase Status` is hoisted to the top** — the one deviation
from `plan-format.md`, which otherwise applies in full.

Everything below the fence is the file to write.

```markdown
# Title

> Jira: JIRAPROJECT-TICKETNUMBER (if applicable)
> Research: ./02-research.md (goal-blind, produced before design began)
> Decisions: ./03-decisions.md (the decision log)
> Date: YYYY-MM-DD
> Size: <low>–<high> lines of feature code added plus deleted, without tests, docs, config or generated files
> ADR: yes|no

<!-- Source precedence: the user's rulings in the decision log win; on anything else concrete, THIS file wins over the log (which records why, not what). A disagreement between them is a spec bug — report it. -->

## Summary

One paragraph on what this accomplishes and what it is for. Then, from the decision log's `## Intent`: one line per `Read as:`, what is not built, and each ticket line that changed, with who ruled and when.

## Phase Status

- [ ] Phase 1: [first working result; estimated feature lines] (risk: low|high)
- [ ] Phase 2: [related cases; estimated feature lines] (risk: low|high)
- [ ] Phase N: Close pass (copy the row in plan-format.md)

## Decisions

<!-- One line per block in 03-decisions.md's ## Resolved: `N. [Topic] — [Choice]`, `(user <date>)` when the user ruled it, plus `Trade-off: …` only where it changes code. Reasoning and alternatives stay in the decision log's four-field blocks. -->

## Domain Language

<!-- Skip without a tracked glossary. Read it in its own format. One row per touched domain concept; no concepts: `None: <reason>`. Check the definition and a caller where they exist. Fill Use from `breakdown.md`, a ruling or the glossary, otherwise from existing code. Keep output labels and fixed keys in their own columns. Leave Retired blank unless ruled out. -->

| Concept | Use | Retired | Output word | Contract-bound keys |
| ------- | --- | ------- | ----------- | ------------------- |

## Constraints

<!-- Fixed-before-design non-negotiables: platform limits, existing contracts. A "decision" with no real alternative belongs HERE.

Self-sufficient: probe-verified facts an implementation step needs go here with evidence (a fix coder gets no decision log), each tagged `exercised` (observed) or `declared-only` (asserted). -->

## External Contracts

<!-- Mandatory: every touched provider/API/platform contract + its invariant + what breaks if violated, claims tagged `exercised`/`declared-only`. Accepted-by-the-tool claims may NOT rest on declared-only: upgrade the evidence or add a check to the phase that needs it, one that runs the real tool before rollout, and say which. Wide-blast-radius internal invariants too. "None" stated explicitly. -->

## Approach

- The design by area, here only: the Implementation Plan slices vertically
- Specific patterns to follow
- API contract (fullstack: fixed here, frontend designs against it)

## Dependencies

- Each approved dependency change and the source of the user's ruling. Cite `## Dependencies` in each affected phase.
- Internal modules to build on

## Implementation Plan

<!-- Follow plan-format.md: `## What We're NOT Doing`, `## Acceptance Criteria` (when behavioral), one section per phase above (Changes Required + Success Criteria with real commands, ending with Close pass from closing-phases.md), `## Testing Strategy`, `## Plan Deviations` (on first deviation), and `## References`. No second summary or Phase Status. -->
```

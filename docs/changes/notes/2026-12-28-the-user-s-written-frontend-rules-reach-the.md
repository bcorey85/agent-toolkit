---
type: "Change"
change_type: "changed"
title: "The user's written frontend rules reach the planner and the builder"
description: "The user's written rules on where frontend code goes, on function names, on shared types and on tests at the HTTP boundary now stand in the files that the planner, builder and structure reviewer read."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-28T10:26:38-06:00"}
seq: 24
origin: "user"
kind: "user-rule"
components: ["agent/coder", "agent/smell-reviewer", "rule/frontend-style", "rule/testing", "rule/typescript"]
evidence: ["user rule", "code read"]
watches: []
asked: "2026-12-28: the toolkit must build by the engineering standard that is already written down"
unmeasured: "No comparison run. The next builds with a frontend show whether state logic stays out of components and whether the reviewer asks for moves that a repo's own layout does not want."
queue: "1091"
---

## Change

- `rules/frontend-style.md` has a new section, Where UI code goes. It holds the user's written rules on: state logic outside the component, a folder for each component, grouping by feature, when to split a component, small contracts for reusable components, server data read through one query, derived values, props passed through layers, and one configured HTTP client. A layout the repo already follows wins. The old line on colocating tests and types is folded into it.
- `skills/_shared/reviewer/packs/smell.md`, smell:S4: UI code that breaks that section is a finding.
- `agents/coder.md`, Names: a function's name starts with a verb and a yes/no function's name reads as a question. Only the reviewer had this rule.
- `rules/typescript.md`: two features that mean the same thing share one type.
- `rules/testing.md`: run real code up to the HTTP boundary and check the outgoing payload. "One assertion per test" becomes "a test checks one behavior, with as many assertions as that takes", so that it no longer asks for more tests than the test rule of 2026-12-28.

## Evidence

The user wrote these rules in ENGINEERING.md. A line-by-line pass over that file found no text that carried them to the planner or the builder; the reviewer held the ones on names, passed props and copied server data.

## Result

Not measured.

## Watch

Nothing.

## Back-out

Revert the commit.

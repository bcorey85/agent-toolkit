---
type: "Change"
change_type: "added"
title: "Lint fails on a skill or agent header that is no valid YAML"
description: "Lint fails on a skill, agent or rule file whose header is no valid YAML; before, lint, suite and CI all passed it."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-29T14:05:43-06:00"}
seq: 11
origin: "session-report"
kind: "fix"
components: ["script/run-sh"]
evidence: ["session report"]
watches: []
test: ""
queue: "1117"
---

## Change

- `tests/toolkit_lint.py` has a check TL009. It reads the header of each agent, rule, skill and reviewer pack file, and fails on a line that is no valid YAML or repeats a key.
- The toolkit has no YAML parser, so TL009 knows only the header forms the toolkit uses. It also refuses a valid form that is new here, until that form is added.

## Evidence

On 2026-12-29 an apostrophe that was not doubled in the header of the test-audit skill passed lint, suite and CI. A second reader found it. The change of 2026-12-09 had fixed the same kind of fault in two skills.

## Result

- All 57 headers pass, and the fault of 2026-12-29 fails.
- Compared with PyYAML on 200,000 headers with one random edit each: TL009 accepted 125,744, and PyYAML read every one of them as a set of fields. TL009 refused the other 74,256; 38,790 of those are valid YAML in a form the toolkit does not use.

## Watch

-

## Back-out

Revert the commit.

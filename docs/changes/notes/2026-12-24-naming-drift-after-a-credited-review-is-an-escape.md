---
type: "Change"
change_type: "added"
title: "Naming drift found after a credited review is logged as an escape"
description: "/glossary drift logs each clash the branch brought in through log_escape.py, with the new class naming and a mark that a check found it, not the user."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-24T21:52:04-06:00"}
seq: 36
origin: "bench"
kind: "feature"
components: ["skill/glossary", "script/log_escape", "agent/domain-language-reviewer"]
evidence: ["tests/scripts/test_log_escape.py"]
watches: []
proof: ["2026-12-24 run in a copy with scratch row files: six of issue 7's seven clashes logged as escapes after credit, two as pre-credit findings without it, and an item with both finders refused."]
---

## Change

- `lib/review_row_vocab.py`: a new finding class `naming`. The domain-language reviewer files its findings under it in place of `smell`.
- `lib/escape_findings.py` and `telemetry/log_escape.py`: an item with `found_by_check` true is logged as well, and its row says `user_reported: 0`. An item with both marks is refused. A file without the key is handled as before.
- `/glossary drift` writes one item per clash that the branch brought in against the glossary, with the stage `glossary-drift`. Older clashes and concepts the glossary does not cover are left out.

## Result

Expected: naming drift that review let through shows up in the escape counts under its own class, and never as a find of the user.

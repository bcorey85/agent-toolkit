---
type: "Change"
change_type: "fixed"
title: "Collapse lib/transcript_pages.py and lib/ask_outcome_words.py"
description: "Split lib/transcript_pages.py (903 -> 651 lines) into page_text.py (256 lines, stdlib only), transcript_rows.py (81 lines), and transcript_pages.py; updated 8 callers to direct imports and updated scripts/CLAUDE.md (#833). Deleted 7 dead constants from lib/ask_outcome_words.py (20 -> 4 lines), leaving only ACCEPTED and REJECTED (#838)."
generated: {"by": "antigravity/gemini", "at": "2026-12-19T21:24:30-06:00"}
seq: 7
origin: "user"
kind: "fix"
components: ["script/transcript-pages", "script/ask-outcome-words"]
evidence: ["agent-evals#833: transcript_pages.py was 903 lines (limit 800)", "agent-evals#838: ask_outcome_words.py had 5 fix commits in 90 days and 7 unreferenced legacy constants"]
watches: []
test: ""
asked: ""
proof: []
unmeasured: ""
impact: {"metric": "", "before": "", "after": "", "unit": "", "finding": ""}
queue: "833"
---

## Change

- `#833` (`claude/.claude/scripts/lib/transcript_pages.py`, 903 -> 651 lines): extracted standard-library page-text primitives (`escape_text`, `text_hash`, `utf8_size`, `ref_of`, `page_spans`, `check_quote`, `scrub_base64_text`, `Window`, `OPEN_WINDOW`, `Rendering`, `plain_rendering`, JSON/image helpers) into `lib/page_text.py` (256 lines) and numbered/timed row reading plus `is_silent_hook` into `lib/transcript_rows.py` (81 lines). Updated direct callers (`read_run_store.py`, `hillclimb_cli.py`, `page_print.py`, `transcript_anchors.py`, `transcript_waste.py`, `run_rendering.py`, `hillclimb_reads.py`, `hillclimb_waste.py`) to import directly from the concern modules while keeping explicit re-exports in `transcript_pages.py`. Updated `claude/.claude/scripts/CLAUDE.md`.
- `#838` (`claude/.claude/scripts/lib/ask_outcome_words.py`, 20 -> 4 lines): deleted 7 dead constants left over from the retired review loop (`WANTED_CHANGE_KEY`, `SESSION_MAY_REJECT_WANTED`, `CRITERIA_KEY`, `APPROVAL_REASON`, `RELAYED_BY_FLAG`, `RETIRED_QUOTE_FLAG`, `RELAY_USAGE`), leaving only `ACCEPTED` and `REJECTED`.

## Evidence

- `agent-evals#833`: `transcript_pages.py` stood at 903 lines against the 800-line limit, mixing page-text primitives, timed row streaming, and full transcript rendering.
- `agent-evals#838`: `ask_outcome_words.py` had 5 fix commits in 90 days; `callers.py` and workspace greps confirmed zero code importers for all 7 removed constants (`review_core.py` and `verifier_rows_store.py` use only `ACCEPTED` and `REJECTED`).

## Result

`bash tests/lint.sh` passed with 0 errors across all 12 changed and added Python files. `python3 tests/parallel_tests.py` passed 348 tests across 10 test files (0 failed). Line counts: `transcript_pages.py` 651, `page_text.py` 256, `transcript_rows.py` 81, `ask_outcome_words.py` 4.

## Watch

`~/dotfiles/docs/glossary.md:174` still mentions `RELAYED_BY_FLAG` (no code callers in any repo); clean up in dotfiles if desired.

## Back-out

Revert the commit on `collapse/lib-transcript-ask-833-838`.

---
type: "Change"
change_type: "changed"
title: "The research file before a plan is a map"
description: "The research file of /eng-spec says where things are and what no single place shows, in at most 800 words, and the architect is told what it may take from it without checking."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-25T12:21:00-06:00"}
seq: 17
origin: "user"
kind: "fix"
components: ["agent/spec-research", "skill/architect-core"]
evidence: ["home evidence", "census"]
watches: []
asked: "2026-12-25: make the research file a thin map, because later agents open the code again anyway (asked by the orchestrating session)"
unmeasured: "Smoke test only: four tickets, one plan a side. The rule meter did not run. The rule on full paths came after the test."
---

## Change

- `agents/spec-research.md`: three sections in place of four. `## Places` holds one line a place, `## Not visible in one place` holds what is missing, unused, kept twice or written elsewhere, and `## Reuse Inventory` stays. A line on something absent names the search that shows it. No field tables, signatures, snippets or accounts of how the code works.
- The list of patterns and the list of code references are gone. Unused code moves from an extra step into the second section. The frontmatter loses three fields that nothing reads.
- `architect-core`: the research file was "factual ground truth". It is now a map. The architect takes the places and the second section without checking, does not run a named search again, and opens the code for what a place does. The code wins over the map.
- Every path is written in full. Two of the four maps of the test had shortened most paths to fit the 800 words, though a path counts as one word.
- The line form, a name and then `path:line` in brackets, is the one that `spec_surfaces.py research` reads. A test pins it.

## Evidence

census: 2026-11-22, 36 planning runs. The architect opened 51% of the files the research names again, and 3% of the files a plan cites came from the research alone.

home evidence: 4 saved planning runs. The file had 3,525 to 4,635 words. The plans cite 32 to 40 files, and of these at most one came from the research file and was opened by nobody. Where the researcher's own searches were kept (2 runs), the architect repeated 2 of 23 and 2 of 44, so most repeat reading is of files and not of searches.

## Result

Smoke test, 2026-12-25: four tickets of three apps, each planned once with the old file and once with the map, on the same toolkit, questions and answers. Research and plan together:

| | Old file | Map |
| --- | --- | --- |
| Minutes | 108.1 | 113.5 |
| Dollars | 59.80 | 56.87 |
| Opus output, tokens | 698,755 | 794,717 |
| Blockers and gaps, review round 1 | 32 | 31 |
| of them a wrong fact about the code, first reader | 7 | 1 |
| of them a wrong fact about the code, second reader | 9 | 2 |

- What it gains is fewer wrong facts: 3 against 16, the two readers' counts added. It saves no time overall, and Opus writes 14% more, most of it on one ticket.
- The bar set before the runs: drop the map if the review finds more wrong facts, or if it saves neither minutes nor dollars. It stays.
- The map was cheaper on three tickets of four and faster on two. On the fourth ticket the architect read far more, and the plan took 9.6 minutes and 3.11 USD more.
- The research step alone fell from 13.8 minutes and 7.53 USD to 8.0 minutes and 4.41 USD.
- The two readers did not know the sides and gave 60 of 64 finds the same label. Finds that a plan misses a part of the code: 4 old, 5 new, with both.
- One of the four tickets again, once, with this change, full paths and the plan file that the architect writes once, all together: 22.4 minutes, 10.41 USD, 2 blockers and 10 gaps. With neither: 27.9 minutes, 14.47 USD, 5 and 11. With the map alone: 28.8 minutes, 12.66 USD, 2 and 11. Its last scripted answer had two words changed to fit the conversation.
- One plan a side cannot tell a gain of 5% from chance. Cutting the research step altogether lost: 27% more Opus output (2026-11-26).

## Watch

-

## Back-out

Revert the commit.

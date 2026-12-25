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
unmeasured: "No researcher has written a map under this text and no plan has used one. The rule meter did not run. A trial of old against new is planned and not started."
---

## Change

- `agents/spec-research.md`: three sections in place of four. `## Places` holds one line a place, `## Not visible in one place` holds what is missing, unused, kept twice or written elsewhere, and `## Reuse Inventory` stays. A line on something absent names the search that shows it. No field tables, signatures, snippets or accounts of how the code works.
- The list of patterns and the list of code references are gone. Unused code moves from an extra step into the second section. The frontmatter loses three fields that nothing reads.
- `architect-core`: the research file was "factual ground truth". It is now a map. The architect takes the places and the second section without checking, does not run a named search again, and opens the code for what a place does. The code wins over the map.
- The line form, a name and then `path:line` in brackets, is the one that `spec_surfaces.py research` reads. A test pins it.

## Evidence

census: 2026-11-22, 36 planning runs. The architect opened 51% of the files the research names again, and 3% of the files a plan cites came from the research alone.

home evidence: 4 saved planning runs. The file had 3,525 to 4,635 words. The plans cite 32 to 40 files, and of these at most one came from the research file and was opened by nobody. Where the researcher's own searches were kept (2 runs), the architect repeated 2 of 23 and 2 of 44, so most repeat reading is of files and not of searches.

## Result

- Not run. Cutting the research step altogether lost: 27% more Opus output (2026-11-26).
- The planning tree goes from 8,698 to 8,694 words of the 8,700 allowed.

## Watch

-

## Back-out

Revert the commit.

---
type: "Change"
change_type: "fixed"
title: "Helper catalog reads TypeScript trees with NUL bytes and large trees"
description: "The shape-clone helper catalog no longer comes back empty on TypeScript trees: tree-sitter XML with control characters or a trailing error line now parses, and large trees run in batches under the memory cap."
generated: {"by": "claude-code/claude-opus-5-5", "at": "2026-12-14T11:12:49-06:00"}
seq: 2
origin: "bench"
kind: "fix"
components: ["skill/refactor", "script/refactor-flow"]
evidence: ["bench"]
watches: []
test: "tests/scripts/test_typescript_catalog.py::TypescriptCatalogTest.test_branch_prep_catalogs_typescript_helpers_when_a_source_holds_a_nul_byte"
queue: "648"
---

## Change

`tree_sitter_xml.run_tree_sitter` replaces characters XML 1.0 forbids (a NUL a source file holds reaches the XML text verbatim) and cuts the output at `</sources>`, since tree-sitter prints an error summary line after the XML when the last file has a syntax error. `shape_clones.read_typescript` runs tree-sitter 200 files at a time, so a large tree no longer holds its whole XML in memory.

## Evidence

bench: for the smell-reviewer's helper catalog, the `.ts` tree-sitter run failed whole on 6 of the 34 nativerev trees that hold TypeScript (XML not well-formed), so only `.tsx` functions were read there. With the parse fixed, holding one tree's whole XML passed the 6 GB script memory cap on the largest tree.

## Result

All 34 nativerev TypeScript trees now parse with no note. Counts are all TypeScript functions read (`.ts` and `.tsx`). wake-clean-780 goes from 191 to 6592 functions read; neocom-desk-4962 from 0 to 24198; td-operations-649 from 3518 to 14104 at 1.5 GB peak (over 6 GB without batching). The other trees read the same count as before.

## Watch

-

## Back-out

Revert the commit.

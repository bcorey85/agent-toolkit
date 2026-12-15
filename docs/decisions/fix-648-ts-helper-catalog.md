# fix-648: TypeScript helper catalog reads real trees

- **Status**: Accepted
- **Ticket**: bcorey85/agent-evals#648
- **PR**: [agent-toolkit#20](https://github.com/bcorey85/agent-toolkit/pull/20)
- **Date**: 2026-12-14
- **Reversibility**: two-way door — two small edits in two files, no stored data or published contract

## TL;DR

The smell-reviewer's helper catalog came back empty on TypeScript trees because tree-sitter's XML did not parse. Control characters are now replaced and the output is cut at `</sources>` in the one shared reader. TypeScript files are parsed in batches of 200 so a large tree stays under the script memory cap.

## Problem

`shape_clones.read_typescript` parsed every `.ts` (and every `.tsx`) file of a repo in one `tree-sitter parse --xml` run and read the whole output with `ElementTree`. On 6 of 34 nativerev TypeScript trees the `.ts` run failed whole, so the catalog listed no `.ts` helper. Two causes: tree-sitter copies source bytes into XML text unchanged, so a NUL in one file made the document not well-formed; and when the last file has a syntax error, tree-sitter prints its error summary line after `</sources>`.

With parsing fixed, a whole large tree's XML no longer fit: td-operations-649 passed the 6 GB script memory cap and was killed.

## Decision

`tree_sitter_xml.run_tree_sitter` replaces the characters XML 1.0 forbids with U+FFFD and parses only up to the last `</sources>`. Every caller reads spans from the node attributes, never from the text, so the replacement changes no span. `bash_ast_parse` shares the `SOURCES_END_TAG` constant.

`shape_clones.read_typescript` calls `run_tree_sitter` once per `TREE_SITTER_BATCH_FILES` (200) files and keeps only the function shapes between batches. Measured on all 34 trees: every tree parses with no note, peak 1.5 GB; wake-clean-780 goes from 191 to 6592 functions read.

## Alternatives rejected

- **Stream the XML with `iterparse`** — bounds memory without batching, but changes `run_tree_sitter`'s return from one root to an iterator for all three callers. Batching kept the shared API and was enough on the largest tree measured.
- **Skip a file whose source holds a control character** — loses every helper in that file, and the first NUL found sat in an ordinary source file of a real tree.
- **Batch inside `tree_sitter_xml`** — would give `helper_hints` the same bound, but `run_tree_sitter` returns one root, and merging batch roots holds the whole tree again. Left as a follow-up.

## Assumptions

- Valid while tree-sitter escapes `<`, `>` and `&` in node text, so the last raw `</sources>` is the real end tag (checked live on 0.26.9).
- Valid while no caller reads node text for content: spans come from `srow`, `scol`, `erow` and `ecol`.
- Revisit if one 200-file batch of some tree passes the memory cap or the 60 s tree-sitter timeout.

## Watch out for

- `helper_hints.read_helpers` still runs one unbatched tree-sitter call. It reads only the changed files today, so it stays small.
- No test drives more than one batch: a bug in the batch loop would shorten the catalog with no note.
- A source file that is not valid UTF-8 still raises from `text=True` decoding; no session has hit it.
- `bash_ast_parse._parse_via_cli` does not replace control characters. It is the fallback behind the in-process parser.

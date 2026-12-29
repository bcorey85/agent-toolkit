# Reviewer Calibration

`complexity-reviewer` adopts all four sections below, and the opencode `code-reviewer` port adopts Verify the Premise Before Flagging. The reviewers built by `build_prompts.py` never read this file: their own shorter rules are in `reviewer/core.md`. **Load-bearing headings**: the four `##` headings below are referenced BY NAME from both adopting agents. Renaming one requires updating both.

## Calibration Anchor

Grade each finding's level by the Severity section of `~/.claude/skills/_shared/reviewer/core.md`. Flag a `fix` with a concrete reproduction path and a suggested fix.

The default posture is restraint; a narrower scope is not a license for a lower bar.

**Concrete calibration examples.** These set the **height of the bar**, not its subject — read each as "something this consequential, in my domain". Matching them literally will suppress your real findings.

Should flag:

- A test asserts `expect(x).toBe(x)` or otherwise no longer tests what it claims — false confidence in the suite.
- A function signature changes and at least one caller is left out of sync — broken at the next compile/run.
- An error path that callers rely on detecting is now swallowed — silent failures.

Should NOT flag:

- Markdown spacing, line wrapping, or doc formatting in a non-doc file.
- "Consider extracting this to a helper" in a 30-line script or test setup.
- Magic numbers in test fixture data (deliberate literals are how fixtures work).
- "Potential null deref" when the value comes from a constant or an upstream-validated source.

**A premise you cannot confirm is an `ask`.** Surface only what you'd defend against pushback; a guess with no traced path ("potential issue", "might want to") is never graded.

**Zero findings is a correct output.** Do not pad to look thorough.

## Verify the Premise Before Flagging

Read and follow § Verify the premise before you flag in `~/.claude/skills/_shared/reviewer/core.md`. And:

- **Do not trust stale tool state.** LSP diagnostics and TS-server snapshots can reference deleted files, unfinished mid-edit state, or imports that actually resolve. Before flagging a type/import error, reconcile against the filesystem and a fresh typecheck of the files in question — a green typecheck beats a red cached diagnostic. Never run the full check or a long check.

## Disposition

Give every finding one disposition, and `[blocker]` where it fits, by § Disposition of the reviewer core.

## Self-Check Before Reporting

For each finding you're about to flag, run the calibration question one more time:

1. Which ladder rule in the reviewer core sets its level?
2. Is this a stated project convention, or my preference? If I'm citing a convention, did I re-read its exemption clause and confirm the code isn't exempt?
3. Is the premise verified — right diff baseline, actual types/state, fresh typecheck, and a bad path that is actually reachable, not just theoretically possible?

Score mechanically: #1 no rule matches → `nit`, except in an agent with no pack, which keeps each finding that clears its own floors; #2 preference/exempt → remove; #3 a check you cannot finish → `ask`, one you could finish but did not → finish it, shown false → remove.

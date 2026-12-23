# Mandatory Closing Phase

Every `/eng-spec` plan ends with ONE closing phase — **never omitted**. A real `## Phase Status` entry; `/code` invokes the named skill instead of a coder. Numbered continuing from the last feature phase.

## The phase

**Close pass** (risk: high) — `/close-branch`: scripts first, then two report-only reviewers in parallel on the whole branch diff (structure, test intent), ONE `coder` that fixes their blocking findings, then the review loop over the whole branch (review rounds and fix passes, plan-verifier verdicts on the ticket's and plan's criteria, full check, close run, review credit), then the recap sheet. **Root-cause rule:** a cast/`?? default` papering a fixable wide type or loose structure is a finding; fix the source.

Before writing or ticking the ticket AC criterion, read `~/.claude/skills/_shared/ac-proof.md` for the proof each AC needs. Never copy that path into the plan.

Success Criteria: quality checks green; every reviewer finding fixed, shown wrong, or (an ask that changes a ticket AC) put to the user; the review loop ended done with no blocker, open finding or failing check; every ticket AC covered by a test, settled from the code with the reason no test applies, proven by a person's captured evidence, overridden with its sign-off, or listed as not checked yet by the person who must; concentration counts stated; recap and smoke-test checklist delivered. Autonomous close requires recorded credit. Interactive close reports the credit outcome without waiting.

A scope box diffs two recorded commit ids, never a branch name (`main...HEAD` is empty once the branch merges), and fails on an empty diff: `test -n "$(git diff --name-only <base-sha>..<head-sha>)"`. `plan check` fails a box that diffs a branch name.

When the skill reports no open finding, a coder ticks each open Success Criteria box whose check passed, with one evidence line under it.

A plan with the older four closing phases (Refactor pass, Test audit, Verify pass, Recap) runs them as written, except its Recap phase runs `/close-branch`, which also covers the Verify pass: tick that with the evidence line `covered by the Recap phase's /close-branch`.

No phase follows. After the recap, follow `/close-branch` Step 7 for guarded cleanup and saved done. An autonomous Close pass under `/code` continues at `prepare-cleanup` after the caller ticks it.

## Phase Status line (copy verbatim, renumbering)

```markdown
- [ ] Phase N: Close pass — /close-branch review, full check and criteria through the review loop, recap (risk: high)
```

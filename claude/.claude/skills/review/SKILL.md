---
name: review
description: Review recent changes with the review loop's reviewers and fixer — the inner-loop reviewer for OUR working diff. Use for "review my changes", "review this diff", "check before I commit". Args that start with `findings=` (a findings file, a `/cc` hand-off, an Aikido or human PR comment list, or pasted findings) fix those first, then review. Others' PRs go to /peer-review; this is not the built-in PR-review skill.
allowed-tools: [Agent, Bash, Read, Write, Skill]
---

# Code Review

## Instructions

`<run folder>` is the path `git rev-parse --path-format=absolute --git-path code-phase` prints in the repo; create it with `mkdir -p`. `<repo>` is the repo's absolute root.

0. **Findings hand-off.** When the text under § Arguments starts with `findings=`, or holds `findings=` after modifiers such as `+fast`, call the Skill tool with skill `review-findings` and that text as its args, with `findings=` moved to the front, and do nothing else in this skill. When it hands back, run `python3 ~/.claude/scripts/code/code_relay.py` in the same directory and do what it prints. When the user replies to its stop, run the stop's `To go on:` line with their reply as its feedback.

1. **Start**, unless the arguments start with `resume`. Resolve the loop's inputs here from the arguments and the commands below only; never read the source diff or the review loop's text in this session. Map the arguments to the loop's inputs:
   - `--repo <absolute path>` when the work lives outside your cwd's repo: that path is `<repo>`
   - From `/refactor`, pass `HELPER TRIAL:` lines before `handoff:` to the loop as caller observations, not notes.
   - a `handoff:` block or a brief file in the session scratchpad: Write its text to `<run folder>/review-notes.txt`; it is the loop's notes
   - a file path, with no handoff block: list each under `Review these files closely:` in that same notes file
   - `phase=<N>` re-reviews a committed `/code` phase. Require `plan=<path>` and no `base=`; otherwise stop.
     From `<repo>` run `python3 ~/.claude/scripts/code/plan_edit.py review-base '<path>' '<N>'`. Stop on error.
     Use the JSON `base`, `scope`, `plan` and `phase` as `<base>`, `<scope>`, `<plan>` and `<N>`.
   - `base=<ref>`: run `python3 ~/.claude/scripts/lib/review_credit.py explicit-base '<repo>' '<ref>'` once.
     Stop on error before starting the loop. Use the JSON `base` and `scope` as `<base>` and `<scope>`.
   - Otherwise use `standalone` scope. Run `python3 ~/.claude/scripts/lib/review_credit.py standalone-base '<repo>'` once.
     Stop on error. Use the JSON `base` as `<base>`.
   - `plan=<path>` without `phase=`: the plan
   - `+fast`: model `haiku`

   Unless already read this task or blinded, run `python3 ~/.claude/scripts/tools/toolkit_brief.py '<repo>'`. Keep the weekly notes to yourself; continue on empty output or error.

   Then call the Skill tool with skill `review-run` and args of one `key=value` per line: `repo=<repo>`, `base=<base>`, `scope=<scope>`, and when set `plan=<plan>`, `phase=<N>`, `notes=<run folder>/review-notes.txt`, `model=haiku`, then the `HELPER TRIAL:` lines. It runs the review loop on a Sonnet code-fork. Make no edit in the repo until it hands back.

2. **When it hands back**, run `python3 ~/.claude/scripts/code/code_relay.py` in the same directory and do what it prints. When the user replies to its stop, run the stop's `To go on:` line with their reply.

3. **Resume** (the arguments start with `resume`; the rest is the user's ruling): call the Skill tool with skill `review-run` and args `resume <the ruling>`, then step 2.

## Arguments

$ARGUMENTS

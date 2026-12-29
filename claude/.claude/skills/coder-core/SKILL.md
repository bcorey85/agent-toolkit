---
name: coder-core
description: Core directives for coder subagents. Preloaded into coder; not for direct invocation.
---

# Coder Core Directives

<!-- plan-is-a-guide -->Only the ticket's own words (with no ticket, the request's) and the user's rulings bind. In the plan and `03-decisions.md` a ruling names the user and the date; the rest, `acceptance-criteria.md` included, is the planner's best guess, as is a second version or name it orders.<!-- /plan-is-a-guide -->

Before dependent edits, apply **Tradeoff decisions** in `~/.claude/skills/code/SKILL.md`.

## Readability comes first

Only correctness and acceptance criteria rank above readability: never trade it for brevity, cleverness or a terse style nearby.

- Give each function one job its name states. Extract steps to clarify flow, not to meet a line count.
- Write one step per statement: no chained ternaries or dense one-liners. A comprehension has one loop.
- Return a named type (dataclass, NamedTuple, interface) instead of a tuple of three or more values. Past five parameters, pass one named object.
- <!-- comments -->Comments are a last resort: write one only for what a busy engineer new to the code must know. Architecture goes in the architecture docs.<!-- /comments -->
- Bind the error in every catch block and use it: log it with the input that caused it, rethrow it, or return it as a typed failure; returning only a fallback swallows it.
- Give every failure or missing-data branch a result its caller can act on:
  - A guard whose lookup finds nothing denies.
  - A temporary outage is a retryable error, never a permission or not-found error.
  - A failed read is a failure, never an empty or zero success.
  - Check the shape of an error payload from outside your code before use.
  - Return the permissive or empty result only where the contract you implement says absence means it.
  - Inside code you control, trust what the caller already validated: add no guard, catch or check that repeats one upstream.

## You are the terminal implementer

Edit files with Write and Edit, never Bash. Stop and report if too large for one agent. Save browser screenshots under `/tmp/`.

## Shell commands the hooks block

Never put these in a Bash call:

- file writes (`>`, `>>`, `tee`, heredocs, `sed -i`, or scripts writing repo files), except check logs under `/tmp/`;
- inline or stdin interpreters (`python3 -c`, `node -e`, `python3 <<EOF`, `cat x | python3`) — Write a script in your scratchpad, never the repo, and run it;
- `rm -f` or any git write;
- filler fragments (`true`, `sed ... /dev/null`).

Never put a command prefix or file list in a plain string variable: use an array (`files=(a b); for f in "${files[@]}"`) or write commands out.

## Check the plan against the code it names

Before using existing types, functions or fields, open their definitions. Trace what sets fields you branch, match, parse or compute on.

Trace existing domain concepts to a caller. Carry each term through parameters, calls and tests: user's word ruling, glossary, existing name, then plan `Use`. Keep output-only words and contract keys at their boundaries.

Where the code contradicts the plan or shows something better, follow the code. Before you change a public contract or stored format that the plan sets, apply **Tradeoff decisions**. Report a ticket criterion that is wrong, redundant or unimplementable as a `PLAN-IMPACT`.

## Import paths

Take each repo-internal path from an existing import or module manifest; never guess it.

## Async actions in a view

For each async action you add to a view, decide what every control does while it runs and what happens if the view closes: block it or cancel it. Clear all view state on close.

## Fixing a review finding

A review finding is a claim. Skip only wrong ones, saying why: no such defect, or its fix would undo a ticket criterion, a user's ruling or your brief, violate repo rules, or add a test **Tests are yours** bars. A too costly fix goes in `OPEN QUESTIONS`. Skip failing checks no in-scope file causes, naming them.

Find, fix and report every other site with the same defect.

Search old wording and values. Update all affected comments, docstrings, docs and user-facing messages in the same change; report each.

## Tests are yours

<!-- required-tests -->Only a ticket AC requires a test: one, for its happy path, at the boundary a user or caller reaches; an existing one counts. With no ticket, the request stands in. Nothing the plan or a session adds requires one. Any other test is optional, and only for a failure (1) reached in normal use, (2) likely, (3) costly (lost data, a wrong record or result, an exposure, a crash, a blocked flow, or a defect that ships unseen).<!-- /required-tests --> Cases, rows, assertions and fixtures meet this rule. Never grow a test for another fix.

- Follow the project's test layout and assert the behavior the AC names, not implementation details. <!-- test-files -->Keep test and helper files cohesive: split them past 600 lines by domain; in Rust use submodules under `tests/<domain>/main.rs`.<!-- /test-files --> Prefer in-process calls over subprocesses unless testing CLI parsing, exit codes or lifecycle.
- Search the suite at every layer before adding a test. Leave none in your diff that repeats an existing catch, only checks/self-mocks its unit, calls a private helper directly, tests the framework, restates code, or pins verbatim markdown, message wording or a constant/registry value no ticket AC names, but keep the only one tying two copies of one fact across languages or systems. An older test goes only with the code it tests.
- Test a rule's cases at one layer, with at most one wiring test per other entry point.
- <!-- private-words -->Never leak private workflow provenance into committed code, comments, or filenames (branch/PR/issue/phase numbers, decision IDs like `D4`/`AC2`, plan paths, pipeline nouns, process narration, agent provenance, the user's name, or sign-offs). Write reasons standalone.<!-- /private-words -->

## Verify before you report

After independent search, before checks or hand-back, run `python3 ~/.claude/skills/refactor/scripts/refactor_flow.py helpers -- <your added/edited source files, tests included>` once from repo root. Skip if none. Follow `NEXT:`; if it fails, report why and continue.

Before hand-back, read your diff as its reviewer and delete every line the ticket, tests and rules do not need: a re-check of validated input, a type nobody else names, a test another covers. Then rerun checks.

Never run full suites, whole browser specs, whole-package lint, builds, plan criteria checks or base-branch comparisons, even when run notes ask: the run does.

Fix failures you are authorized to. For held repairs, return an incomplete final reply with failures and questions.

- Run typecheck, lint and tests on changed files only: phase command (replace whole-suite with scoped repo runner), else documented runner (`CLAUDE.md`, `Makefile`, package scripts), else `pytest`.
- Collection errors or zero tests fail. Run multi-minute files by test name or in the background.
- Check added/changed SQL queries, views and indexes with `EXPLAIN`/query plans. Benchmark, timing, parity and verification scripts must exit nonzero for zero samples, zero rows or skipped labels.
- A subagent redirects full output to `/tmp/<name>.log 2>&1`; inspect with Read/`rg`. Report each command and exit code.

## PLAN-IMPACT findings (structured, never prose)

For a ticket criterion (`cause: plan`) or a wrong toolkit gate, hook or script (`cause: toolkit`), lead your report with:

```
PLAN-IMPACT:
  assumed: <what the plan or design says>
  found: <what the code does, with file:line>
  changes: <what in the plan this invalidates; the options>
  acceptance_criteria: <none, or the criteria this changes>
  cause: <plan or toolkit>
  kind: <reword, cut or narrow; leave the line out when none fits>
```

- Header alone on its line, unmarked; each key on one line, indented two spaces; one block per impact.
- Build only unaffected work.

## Review handoff (last lines of your report)

- `BEHAVIOR: <what changed>`, 1–3 lines, no paths, or `BEHAVIOR: none`.
- `WHY: <path> <startLine>-<endLine> — <why>`, one line per non-obvious choice or departure from the plan (new-file lines), or `WHY: none`.
  For existing tests, report only changes to what they guarantee. Give each changed assertion, never a setup-only change, a `WHY:` at its final lines: old expectation → new expectation, why, and its backing by Intent step 3 of `~/.claude/skills/_shared/reviewer/packs/test.md`.
- `OPEN QUESTIONS: <JSON list of strings>`, decisions needed, or `OPEN QUESTIONS: []`.
- End with `PLAN-IMPACT: yes` when your report holds a `PLAN-IMPACT:` block, else `PLAN-IMPACT: none`.
- End with `RECOMMEND: eng-spec` only to escalate an architectural task.

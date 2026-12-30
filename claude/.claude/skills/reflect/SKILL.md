---
name: reflect
description: Audit the current branch's changes against the engineering philosophy in ~/agent-evals/ENGINEERING.md and report each violation with its line and the principle it breaks. Changes no file in the repo; its only write is its log rows. Use when the user types /reflect or asks to check a branch against the engineering philosophy.
disable-model-invocation: true
---

# Reflect

Report where this branch's changes break `~/agent-evals/ENGINEERING.md`. Change no file in the repo: the log rows are your only write.

The rows go through `python3 ~/.claude/scripts/telemetry/reflect_rows.py <verb>`, run from the repo. On exit 2, fix the input and rerun. On exit 4, report the failure and go on without rerunning `log`: a rerun would write a second run row.

## Steps

1. **Find the branch's changes.** `tip` is `HEAD`, or the branch the user names. From the repo, run:

   ```bash
   tip=HEAD
   default=$(git symbolic-ref --short refs/remotes/origin/HEAD) && base=$(git merge-base "$tip" "$default")
   if [ "$base" = "$(git rev-parse "$tip")" ]; then
     merge=$(git rev-list --first-parent --ancestry-path --merges "$tip..$default" | tail -1)
     [ -z "$merge" ] || base=$(git merge-base "$merge^1" "$tip")
   fi
   echo "$base" && git diff --stat "$base" "$tip" && git status --short
   ```

   The `if` is for a merged branch: its base is where it left the default branch before the merge that took it in. If `origin/HEAD` is unset, set `default` by hand to `origin/main`, then `origin/master`. The scope is `git diff <base> <tip>`, plus the uncommitted and untracked files when `tip` is `HEAD`. Judge no `NOTE: Review <n>` line: it is a temporary walk that goes before the commit. Done when you hold the base hash and the changed-file list.

   If the diff is empty but the branch has commits, it was merged with no merge commit: take as base the commit the branch was created at, the last line of `git reflog show --format=%H <branch>`, or ask the user for it. Run `log --stopped`, say so and stop only when the branch has no commit and no uncommitted change of its own. When `tip` is not the checked-out branch, pass `--branch <branch>` to `list`, `log` and `catch`.

2. **Read `~/agent-evals/ENGINEERING.md` in full.** Each finding quotes it, so read it now and never quote from memory. If the file is missing, run `log --stopped`, say so and stop. Skip a section that cannot apply to this repo, such as the UI sections in a repo with no frontend, and name what you skipped in the report.

3. **Read the changes in context.** Read the full diff, then for each changed function, type or module read its callers and its nearest neighbors. Most violations (one rule with two homes, a misplaced owner, a name that drifts across layers) show only beside the code that existed before the branch. Done when every changed file has been read.

4. **Judge each change against the document.** First run `list`, which prints the violations already logged for this branch:
   - An open one that is still there keeps its id.
   - A declined one is left out of the findings; name it in one line.
   - A fixed one that came back gets no id.
   - For an open one whose code no longer breaks the rule, run `outcome --id <id> fixed`.

   Then for each candidate:
   - Name the line and the exact sentence of ENGINEERING.md it breaks.
   - Say what a reader or maintainer pays for it: what they would misread, change in two places, or fail to find.
   - Drop it if you cannot name that cost, if the document's own example says that case is fine, or if the ticket, the user's own ruling or a repo rule settled it. Look for that ruling in the decision log under `docs/plans/` on the branch before you flag a design choice.
   - Give it a class. Run `classes` once and pick the approved class that fits. When none fits, use `no-class-fits`, with a `proposed_class` of a few words and a `closest_class_problem`: the closest approved class and why it is wrong. Reuse a proposed name that means the same. Never force a class, and never run `approve`: only the user adds one.
   - Find the reason it got through: a cause someone can act on, such as "the existing owner was never searched for", not the defect again. Take it from evidence: the plan, the brief, or the rule that should have caught it. Without evidence, write `not known`.

   Count a change that the branch's ticket or plan does not ask for as an Autonomy violation (an out-of-scope edit), unless `~/.claude/agents/coder.md`, `coder-core` or `~/.claude/skills/code/SKILL.md` orders it.

5. **Log.** Run `log` once with every violation you are about to report, an empty list included, through a quoted heredoc:

   ```bash
   python3 ~/.claude/scripts/telemetry/reflect_rows.py log <<'EOF'
   {"findings": [{"section": "UI state", "file": "src/a.ts", "line": 12, "component": "agent/coder", "failure_class": "<slug>", "reason": "<one line>", "pattern": "<one line>", "detail": "<quoted sentence, reader cost, fix>"}]}
   EOF
   ```

   `section` is the nearest heading above the quoted sentence. `component` is what should have prevented the violation, as `<agent|skill|script|shared|rule|method>/<name>`; use `agent/coder` when none is clearer. Add `"finding_id"` only to reuse an open violation's id. `log` prints each violation's id, category and `file:line`.

6. **Report.** Order findings by cost to the reader, highest first. Each finding has:
   - its id
   - `path:line`
   - the principle, as `Section: "quoted sentence"`
   - its class by name, not its slug, and the reason it got through
   - what goes wrong for the reader
   - the smallest change that fixes it

   After the findings, list the sections you skipped and why. If nothing survives step 4, say the branch has no violations. Never pad the report to have something to show. End on the line `To fix these: /review findings= <ids>`, with the id of each finding that has a change to make; never on a question or an offer. Never edit code yourself. A finding with nothing left to change stays open: say so, and never ask the user to decline it. When the user turns a violation down, run `outcome --id <id> declined`. It also sends the pattern to the sightings ledger, so never run `gh_queue.py sighting` for it yourself.

   When the user names a violation you missed, record it with `catch`, which reads the step 5 JSON without `finding_id`. Never use `log` for it: `log` adds a run and credits the find to `/reflect`.

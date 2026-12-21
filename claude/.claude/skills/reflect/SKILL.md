---
name: reflect
description: Audit the current branch's changes against the engineering philosophy in ~/agent-evals/ENGINEERING.md and report each violation with its line and the principle it breaks. Read-only; changes no file. Use when the user types /reflect or asks to check a branch against the engineering philosophy.
disable-model-invocation: true
---

# Reflect

Report where this branch's changes break `~/agent-evals/ENGINEERING.md`. Change no file.

## Steps

1. **Find the branch's changes.** From the repo, run:

   ```bash
   git rev-parse --show-toplevel && default=$(git symbolic-ref --short refs/remotes/origin/HEAD) && base=$(git merge-base HEAD "$default") && echo "$base" && git diff --stat "$base" && git -C "$(git rev-parse --show-toplevel)" ls-files --others --exclude-standard
   ```

   The scope is `git diff <base>` (committed and uncommitted) plus the untracked files listed. If `origin/HEAD` is unset, the command stops at `git symbolic-ref`: run it again with `default` set by hand to `origin/main`, then `origin/master`. Done when you hold the base hash and the changed-file list. If that list is empty, say so and stop.

2. **Read `~/agent-evals/ENGINEERING.md` in full.** Each finding quotes it, so read it now and never quote from memory. If the file is missing, say so and stop. Skip a section that cannot apply to this repo, such as the UI sections in a repo with no frontend, and name what you skipped in the report.

3. **Read the changes in context.** Read the full diff, then for each changed function, type or module read its callers and its nearest neighbors. Most violations (one rule with two homes, a misplaced owner, a name that drifts across layers) show only beside the code that existed before the branch. Done when every changed file has been read.

4. **Judge each change against the document.** For each candidate:
   - Name the line and the exact sentence of ENGINEERING.md it breaks.
   - Say what a reader or maintainer pays for it: what they would misread, change in two places, or fail to find.
   - Drop it if you cannot name that cost, if the document's own example says that case is fine, or if a ticket, plan decision or repo rule settled it. Look for a decision log under `docs/plans/` on the branch before you flag a design choice.

   Count a change that the branch's ticket or plan does not ask for as an Autonomy violation (an out-of-scope edit).

5. **Report.** Order findings by cost to the reader, highest first. Each finding has:
   - `path:line`
   - the principle, as `Section: "quoted sentence"`
   - what goes wrong for the reader
   - the smallest change that fixes it

   After the findings, list the sections you skipped and why. If nothing survives step 4, say the branch has no violations. Never pad the report to have something to show. End by offering to hand the findings to `/review findings=`; never edit code yourself.

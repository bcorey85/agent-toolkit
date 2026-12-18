# agent-evals #627: Per-repo queue claims

- **Status**: Accepted
- **Ticket**: bcorey85/agent-evals#627
- **PR**: [agent-toolkit#14](https://github.com/bcorey85/agent-toolkit/pull/14)
- **Date**: 2026-12-13
- **Reversibility**: two-way door. The claim comment format on issues is unchanged; only how scripts read it changed.

## TL;DR

A queue item that spans two repos now gets one claim per repo. The toolkit's `lib/issue_claims.py` owns the claim-comment grammar. agent-evals' gh_queue reads it through `lane_pr.py claims` rather than parsing comments itself.

## Problem

On 2026-12-13, items #605 and #585 each spanned agent-toolkit and agent-evals. The landing check looked only at the newest `**Claimed (` comment overall. After the second repo claimed, the first repo's PR failed with "must be recorded by an open issue's claim". gh_queue also bound the item to the first repo's PR, so a second repo's claim was refused outright. Both items were split by hand into extra issues (#616, #626).

Claim comments were parsed in three places (`lane_pr.py`, `gh_queue.py` and `collapse_queue.py`), and those copies already disagreed on legacy and malformed comments.

## Decision

`lib/issue_claims.py` reads an issue's comments into per-repo records:
- **Reservations:** the oldest `**Claim setup:**` per repo.
- **Claims:** the newest PR claim per repo, keyed `owner/name` casefolded, with a released flag.

`lane_pr.active_pr_claim` counts only the claim for the PR's own repo. A newer Unclaimed comment, or a newer claim with no PR line, still releases every repo, so the landing check fails closed as before. `lane_pr.py claims [--identity]` prints the records and the lane's key as JSON. That is the only bridge to agent-evals.

gh_queue claim lets a second repo claim an in-progress item when another repo holds an active claim. gh_queue close refuses until every claimed repo's PR has merged. lane_pr refuses a returned PR that is outside the lane's repo.

## Alternatives rejected

- **One claim comment listing every repo, edited in place**: two lanes race on the edit. It would also change the comment id that `land_lane.LandingAttempt.prepare_pr` compares.
- **Accept any PR whose body `Tracks` an in-progress issue**: this loosens the landing check, because any PR in any repo would land.
- **Auto-split a cross-repo item into child issues**: this keeps the manual workaround the ticket set out to delete.
- **A copy of the parser in each repo, or agent-evals as owner**: copies drift, as the three existing ones had. With agent-evals as owner, landing would need an agent-evals checkout, and the work machine may not have one.

## Assumptions

- Valid while `gh issue view --json comments` returns comments in creation order.
- Valid while agent-evals keeps running the deployed toolkit's `lane_pr.py` as a subprocess (`DOTFILES_ROOT`).
- Revisit if a third writer of claim comments appears outside gh_queue.

## Watch out for

- **Deploy order:** the toolkit half must be deployed before agent-evals' gh_queue claims a second repo. An older lane_pr has no `claims` mode, and gh_queue then fails with "issue PR helper failed".
- A claim made in the wrong repo blocks close until its PR merges. The recovery is `close --drop` or editing the comment by hand (orchestrating session ruling, 2026-12-13).
- unclaim still releases the whole item, so each repo must reclaim.
- A malformed claim link stops claim, close and landing only when it is the newest claim for its repo. An older one behind a valid claim is skipped silently.
- `collapse_queue.Issue.claimed_on` still matches `Branch:` text directly. It is the one reader left outside the owner (refactor candidate).
- The concentration gate tripped on `lib/` (145 added lines). A `/refactor simplify claude/.claude/scripts/lib` pass is due.

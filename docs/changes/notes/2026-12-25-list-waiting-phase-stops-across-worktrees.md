---
type: "Change"
change_type: "added"
title: "List waiting phase and close stops across worktrees"
description: "Run waiting-stops to see which phase reviews, close decisions and cleanup approvals need a reply, oldest first."
generated: {"by": "pi/gpt-6.3-astra", "at": "2026-12-25T22:46:05-06:00"}
seq: 26
origin: "user"
kind: "procedure-rule"
components: ["script/waiting-stops", "skill/code", "skill/close-branch"]
evidence: ["user request", "command run"]
watches: []
test: ""
proof: ["Local two-checkout walk: write_stop.py wrote both records; waiting-stops --check printed waiting for each and not waiting after a reply. The list retained both rows through a commit, then removed only the answered one.", "Local close walk: the list showed Close and Close hold, then No marked waits after both replies. Three unmarked records stayed on one line throughout."]
unmeasured: "The walk supplied the stops and replies. It does not measure whether a builder always records a reply, or how long a person spends reviewing."
---

## Change

`waiting-stops` reads the latest phase and close stops of each checkout, including linked worktrees. It shows age, branch, stop, risk, feature lines added plus deleted, ask count and checkout. The command neither starts nor releases work.

`/code` starts the stop with its waiting state. Only a reply that sends the same task back to work changes that state. A lane going straight on writes a nonwaiting stop. A direct handoff to `/close-branch` uses the same reply step. The rest of the stop stays in place for a fresh session and for the close.

`/close-branch` records each wait for the user separately from the findings list. `Close hold` means a decision during the close. `Close` means approval of the commit and cleanup. A refusal can end a wait without granting approval. A fresh request for approval appears again.

## Evidence

A commit can leave a phase waiting. Conversely, the user can send the builder on before any file or commit changes. Git, file age and an idle session cannot distinguish those two histories. A read-only list needs an explicit answer in the record the builder already writes.

## Result

In a local walk with disposable repositories, an ordinary checkout and a linked checkout in a bare layout appeared together, oldest first. The answered row disappeared before any further Git change. A new hold on the same branch appeared. A misplaced stop failed the check. A missing checkout and a damaged stop each left the other row visible and returned a nonzero status.

A close awaiting approval appeared again when cleanup needed another answer. A broken close mark left a valid hold and the unmarked count visible and failed the scan. Unmarked records alone returned success.

## Watch

Unmarked stops share one line with their count and current branches. They do not fail the scan. A damaged mark or unreadable file still does. A missed update can leave a stale row; a lost header looks like an older file.

## Back-out

Revert the change. The extra line in an existing stop does not replace the task, review text or continuation instructions.

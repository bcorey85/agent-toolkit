---
type: "Change"
change_type: "fixed"
title: "A bare issue number uses the current checkout’s GitHub origin"
description: "A bare issue number uses the checkout's GitHub origin when neither --repo nor GH_QUEUE_REPO names the repository."
generated: {"by": "pi/gpt-6.3-astra", "at": "2026-12-27T18:41:48-06:00"}
seq: 4
origin: "session-report"
kind: "fix"
components: ["script/queue-ticket"]
evidence: ["reproduction", "command run"]
watches: []
test: ""
---

## Change

`queue_ticket.py` reads a bare number in the repository named by `--repo`, then `GH_QUEUE_REPO`, then the GitHub `origin` of the current checkout. An issue URL or `owner/name#n` names its own repository.

## Evidence

The ticket command stopped at a bare number even in a checkout with a GitHub origin.

## Result

From a checkout subdirectory, the command passed the right repository to a stand-in for `gh` and wrote the matching source URL. Without a GitHub origin it named both overrides, called no `gh` and wrote nothing.

## Watch

In a fork, `origin` may not own the issue. Name the upstream repository explicitly in that case.

## Back-out

Revert the ticket lookup change and pass `--repo` for bare numbers.

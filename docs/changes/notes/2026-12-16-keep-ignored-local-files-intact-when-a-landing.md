---
type: "Change"
change_type: "fixed"
title: "Keep ignored local files intact when a landing fast-forwards main"
description: "Both landing commands protect ignored files during main sync. Confirmed PRs recheck the checkout after fetching."
generated: {"by": "pi/gpt-6.3-astra", "at": "2026-12-16T21:08:47-06:00"}
seq: 2
origin: "session-report"
kind: "fix"
components: ["script/land-lane", "script/merge-gate"]
evidence: ["tests", "local Git replay"]
watches: []
test: ""
queue: "767"
---

## Change

The landing commands now fast-forward to a single fetched commit without autostash or overwriting ignored files. Confirmed PRs recheck branch, repository, tracking and status after the fetch. The gate gives guarded recovery instructions, indexes notes by component and derives history recording from the landing type.

Malformed `FETCH_HEAD` entries report the line number and the expected tab-separated fields: commit SHA, merge marker (empty or `not-for-merge`), and description. If the finish lock times out, the gate says the main checkout sync did not run.

The preflight checks for local changes that overlap paths changed by the supplied lane or selected base revisions. It does not predict what a direct main sync will bring in from main's configured upstream.

## Evidence

Existing landing and gate tests plus disposable Git checkouts with incoming tracked files, an excluded upstream, multiple candidates, a failed fetch and checkout changes during fetch.

## Result

Ignored local bytes, HEAD and stash survived collisions. Direct sync failed; confirmed PR sync warned without failing publication. Direct sync preserved unrelated edits and refused zero or multiple candidates. Gate history and component checks retained their previous outcomes.

## Watch

-

## Back-out

Revert the landing tools and their matching command expectations together.

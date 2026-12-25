---
type: "Change"
change_type: "fixed"
title: "A close takes every open point of an older stop, and starts fresh from an older saved state"
description: "A stop file written before 2.0 has other headings; the close now carries over its open points too. A close that an older version left half done starts again."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-24T22:25:00-06:00"}
seq: 36
origin: "session-report"
kind: "fix"
components: ["skill/close-branch"]
evidence: ["read of the old and the new flow"]
watches: []
---

## Change

`skills/close-branch/SKILL.md`:

- A `stop.md` with no `Still uncertain:` heading gives every limit, untested part and open point it names to the list.
- A resume also needs `reviewed_through` in the saved state. Without it, it asks for a fresh close.
- Ten sentences are shorter, with the same rules.

## Evidence

Old stop files name limits and tests that did not run under other headings, which the close did not read. An old saved state passes the tree check but lacks the tree that round 2 compares with. Two readers agree.

## Result

Not run: no session has closed a branch that began on the old version.

## Watch

-

## Back-out

Revert the commit.

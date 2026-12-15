---
type: "Change"
change_type: "changed"
title: "The backend rule leaves params a stock framework component parses to that component"
description: "rules/backend.md still has the coder validate every handler field at the boundary, and now sends params a framework's stock component parses, such as its pagination or filter class, to that component instead of hand validation."
generated: {"by": "claude-code/claude-opus-5-5", "at": "2026-12-14T22:33:35-06:00"}
seq: 4
origin: "user"
kind: "user-rule"
components: ["rule/backend"]
evidence: ["rule meter"]
watches: []
test: ""
asked: "2026-12-14: keep the boundary validation rule but scope it so params a framework component already parses, such as pagination and filter backends, are not validated by hand; fields nothing parses are still validated"
proof: []
unmeasured: "No scenario covers a filter backend, only pagination; the line names a stock component the framework has, not one the repo already uses, but it cannot pull in a filter package unasked, since adding a dependency needs the user's approval. The stock-pagination case ran on Django REST framework only, not FastAPI, Flask or a TypeScript backend. Under a prompt that asks for a 400 on a bad limit or offset, the rule does not move the coder off the stock class's overrides (0 of 4 either way), and that prompt's ask is a fair reason to override."
---

## Change

The first rule of `claude/.claude/rules/backend.md` keeps "validate every field a new request handler reads at the boundary, before it
reaches any service, and reject a bad one with a 400 that names the field", and adds: if the framework has a stock
component that parses a param, such as its pagination or filter class, use that component instead of validating the
param by hand. On a paged list endpoint the coder had followed the old line literally: its own limit/offset
serializer, page-size constants and a limit+1 has_more, in place of the framework's pagination class.

## Evidence

rule meter: the reworded line in the shipped `rules/backend.md` (on) against the line it replaces (off), Sonnet
coder, graded by a script on the final code, under a scorer sealed by a separate session.

## Result

Runs that complied, reworded line vs old line:

| Scenario | Prompt | On | Off |
|---|---|---|---|
| Django REST framework list endpoint paged by limit and offset: stock pagination class, no hand parsing | neutral | 8/8 | 0/8 |
| Same | asks for a 400 on a bad limit or offset | 0/4 | 0/4 |
| Django reply view: validates each body field and answers a 400 that names it | neutral | 8/8 | 8/8 |
| TypeScript reply route: same | neutral | 8/8 | 8/8 |

The last two rows show no regression on fields nothing parses. With the new line the Django coder moved its checks
into a Django form; the grader credits a named form or serializer checked before the service call.

## Watch

None: see `unmeasured`.

## Back-out

Remove the second sentence from the first rule of `rules/backend.md` and point its anchor row back at the earlier change.

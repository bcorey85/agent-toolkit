---
type: "Change"
change_type: "added"
title: "/glossary unify settles one meaning per word for an area"
description: "A new /glossary unify mode finds words with several meanings and names that hide what the code does, agrees one meaning per word with the user, then renames in one batch."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-22T20:33:35-06:00"}
seq: 10
origin: "user"
kind: "user-rule"
components: ["skill/glossary"]
evidence: ["user request"]
watches: []
test: ""
asked: "2026-12-22: the user asked to commit the unify mode and open its pull request"
unmeasured: "No rule-meter run: the mode was not measured before this commit. No intake number reads it."
---

## Change

`skills/glossary/SKILL.md` gains a fourth mode, `/glossary unify [area]`, whose steps live in `skills/glossary/unify.md`:

- read the settled words, the rejected names and the frozen words (keys, codes and output that another program reads);
- collect the area's public names, and compare each with what its body does;
- show the user the language, the renames and the frozen words as one set, and rename nothing until they rule;
- record the ruled words, then hand every rename to `/refactor` as one batch and search for the retired names.

The skill description names the new mode and its trigger phrases. The rule on glossary files now says never to create
one outside `setup`, because `unify` writes ruled words to a glossary that exists.

## Evidence

user request.

## Result

Not measured.

## Watch

None: see `unmeasured`.

## Back-out

Delete `skills/glossary/unify.md` and restore `skills/glossary/SKILL.md`.

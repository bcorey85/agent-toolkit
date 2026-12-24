---
type: "Change"
change_type: "changed"
title: "/glossary setup writes one bullet per term"
description: "The /glossary setup template now puts each term on one line, in place of a heading and up to three paragraphs."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-23T18:30:00-06:00"}
seq: 17
origin: "user"
kind: "user-rule"
components: ["skill/glossary"]
evidence: ["user request"]
watches: []
test: ""
asked: "2026-12-23: the user asked for a glossary layout that wastes less space, and approved one bullet per term"
unmeasured: "No rule-meter run: a layout change to a template. No intake number reads it."
---

## Change

The template in `skills/glossary/SKILL.md` gives each term one bullet: the term, its kind, its meaning, the names to
avoid and the defining symbol. It was a `###` heading with a blank line between each part. A 50-term glossary went from
over 300 lines to 76 with no text removed. Existing glossaries keep their own format, as the skill already says.

## Evidence

user request.

## Result

Not measured.

## Watch

None: see `unmeasured`.

## Back-out

Restore the template in `skills/glossary/SKILL.md`.

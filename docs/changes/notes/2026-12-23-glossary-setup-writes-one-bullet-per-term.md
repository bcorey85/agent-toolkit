---
type: "Change"
change_type: "changed"
title: "/glossary setup writes one bullet per term"
description: "The /glossary setup template now puts each term on one line, in place of a heading and up to three paragraphs."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-23T18:30:00-06:00"}
seq: 17
origin: "user"
kind: "procedure-rule"
components: ["skill/glossary"]
evidence: ["user request", "procedure run"]
proof: ["2026-12-23: a fresh agent followed the new setup text on the backend of a small web app (evals/domain-lang-439/fixture) and wrote four terms, each one bullet on one unwrapped line, sorted A to Z under area headings"]
watches: []
test: ""
asked: "2026-12-23: the user asked for a glossary layout that wastes less space, and approved one bullet per term"
unmeasured: "One dry run of four terms, none with two names to avoid. The sort and path wording was added after that run, which had asked for both. No intake number reads the layout."
---

## Change

The template in `claude/.claude/skills/glossary/SKILL.md` gives each term one bullet: the term, its kind, its meaning, the names to
avoid and the defining symbol. It was a `###` heading with a blank line between each part. A 50-term glossary went from
over 300 lines to 76 with no text removed. Existing glossaries keep their own format, as the skill already says.

The sort ignores case, and each file is a path from the repo root.

These files cited the dotfiles glossary's removed term headings, and now name the glossary entry:

- `claude/.claude/agents/architect.md`
- `claude/.claude/agents/complexity-reviewer.md`
- `claude/.claude/agents/smell-reviewer.md`
- `claude/.claude/skills/_shared/reviewer/packs/smell.md`
- `claude/.claude/skills/architect-core/SKILL.md`

## Evidence

user request.

## Result

The dry run named in `proof` wrote the new layout. The time and tokens saved were not measured.

## Watch

None: see `unmeasured`.

## Back-out

Restore the template in `skills/glossary/SKILL.md`.

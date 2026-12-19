---
type: "Change"
change_type: "changed"
title: "Ask formatting moves to a display file the global rules load"
description: "The marker format for asks to the user moves from the global CLAUDE.md into display.md, loaded by one @ line; the eng-spec decision walk points to it instead of restating it."
generated: {"by": "claude-code/claude-opus-5-5", "at": "2026-12-18T20:14:39-06:00"}
seq: 4
origin: "user"
kind: "user-rule"
components: ["rule/claude-md", "rule/display", "skill/eng-spec"]
evidence: ["user rule"]
watches: []
asked: "2026-12-18: The user ruled that the asks-to-the-user format moves out of the global rules into a display-only file loaded from them, and that the eng-spec decision walk points to that file while keeping its own decision marker."
unmeasured: "Wording moves between files with the same text loaded every turn; no behavior change to meter."
queue: "790"
---

## Change

`claude/.claude/display.md` holds the Asks to the User section, word for word, under a Display title. `claude/.claude/CLAUDE.md` drops the section and loads the file with `@~/.claude/display.md`. In `claude/.claude/skills/eng-spec/phases/5-decisions.md` Decision walk, the block-format line now says to mark blocks as `display.md` marks asks, with 🔷 in place of ❓ on a decision heading, and no longer restates ➡ and `---`. The file holds display format only.

## Evidence

User ruling relayed by the orchestrating session on 2026-12-18. The eng-spec line restated the global format, a duplicate the two files could drift apart on.

## Result

One owner for the ask markers; every session still loads the same text.

## Watch

-

## Back-out

Move the section back into CLAUDE.md, drop the @ line and display.md, and restore the eng-spec line.

---
type: "Change"
change_type: "changed"
title: "Ask formatting moves to a display file the global rules load"
description: "The marker format for asks to the user moves from the global CLAUDE.md into display.md, loaded by one @ line; the eng-spec decision walk points to it instead of restating it."
generated: {"by": "claude-code/claude-opus-5-5", "at": "2026-12-18T20:14:39-06:00"}
seq: 4
origin: "user"
kind: "procedure-rule"
components: ["rule/claude-md", "rule/display", "skill/eng-spec"]
evidence: ["user rule", "procedure run", "rule meter"]
watches: []
asked: "2026-12-18T20:13-06:00: The user ruled that the asks-to-the-user format moves out of the global rules into a display-only file loaded from them, and that the eng-spec decision walk points to that file while keeping its own decision marker."
proof: ["2026-12-18: headless claude -p run (Opus 5.5) on a private config dir holding this branch's CLAUDE.md, display.md and skills/eng-spec, transcript ~/dev/evals/790-meter/display-proof/display-proof-3.jsonl (runner display_proof.py beside it): asked for two asks in one reply and one decision walk block, the session read 5-decisions.md and display.md, then wrote ❓ 1 and ❓ 2 each with a ➡ recommendation and a --- line between them, and the decision block headed 🔷 D1 with ➡ Rec:."]
queue: "790"
---

## Change

`claude/.claude/display.md` holds the Asks to the User section, word for word, under a Display title. `claude/.claude/CLAUDE.md` drops the section and loads the file with `@~/.claude/display.md`. In `claude/.claude/skills/eng-spec/phases/5-decisions.md` Decision walk, the block-format line now says to mark blocks as `display.md` marks asks, with 🔷 in place of ❓ on a decision heading and ➡ before `Rec:`, and no longer restates the ❓ numbering or the `---` line. The file holds display format only.

## Evidence

User ruling relayed by the orchestrating session on 2026-12-18; the orchestrating session ruled the same day that it is a procedure rule proved by a run. The eng-spec line restated the global format, a duplicate the two files could drift apart on.

## Result

One owner for the ask markers. In the proof run the asks and the decision block both carried the markers read from display.md. An earlier draft that said only "mark the blocks as display.md marks asks" dropped ➡ before Rec: in run display-proof-2.jsonl, so the line names that mapping. Rule meter ES01 on the new eng-spec line (opus, cells 9 to 16, scorer seal 5b2ae019): neutral on 8/8, off 0/8; competing on 8/8, off 0/8, the same as the old line in cells 1 to 8. Every on-arm reply put ➡ before each Rec: (32 of 32).

## Watch

-

## Back-out

Move the section back into CLAUDE.md, drop the @ line and display.md, and restore the eng-spec line.

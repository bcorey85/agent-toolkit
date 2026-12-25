---
type: "Change"
change_type: "changed"
title: "The phase stop opens with what is new and names what was not checked"
description: "The stop after a phase opens with what is new in the code and names up to three cases that the builder did not check."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-25T04:14:50-06:00"}
seq: 1
origin: "bench"
kind: "fix"
components: ["skill/code"]
evidence: ["home evidence", "bench"]
watches: []
test: ""
unmeasured: "This version was not tested: no builder has written a stop by it. The counts below belong to a larger version that also changed the walk notes. The user has not ruled on the text yet: merging it is the ruling."
---

## Change

`skills/code/SKILL.md` § Phase end, the block of the stop:

- New first line `New here`: up to three things, a language or framework feature, a part, or a rule and its home, each with its place, what it is and why it is here.
- `Still uncertain` ends with points marked `Not checked:`, up to three cases of a changed rule that the builder did not check. They stand under the same heading, because `/close-branch` reads the points there. It still names what no test covers. Each point is one sentence.
- `Read first` says how many notes the walk has and where to start. It no longer lists them.
- `No stop` is now `No note`.

`skills/_shared/walk.md`: only the close's last message still lists the walk's stops.

## Evidence

home evidence: at 26 answered stops of one person on one app, about 72 of 85 points asked how the code or the language works. bench: the stops of two finished phases were written again after the fact by a larger version of this text.

## Result

Of the larger version, not of this one:

- A reader who did not write the text judged that it would have answered 5 of the 72 questions in full and 22 in part. The text had been changed once after a first count on the same questions.
- Two cold readers, with the versions not marked, chose it over the old stop for both phases, 4 of 4, mainly for the cases named as not checked. Neither could tell what `No stop` asked of them.
- They found about as many unclear places as in the old stop, 29 against 33.

Of this version: one stop, adapted by hand from a real one, has 470 words against 448. The block grows from 161 to 220 words, and nothing in it limits the length of the message.

## Watch

-

## Back-out

Revert the commit.

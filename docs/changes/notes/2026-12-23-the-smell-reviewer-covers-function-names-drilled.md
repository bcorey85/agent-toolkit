---
type: "Change"
change_type: "changed"
title: "The smell reviewer covers function names, drilled props, copied state and forwarding wrappers"
description: "The smell reviewer files verb and question names, props drilled through UI components, copied server state and forwarding wrappers as should-fix."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-23T22:57:41-06:00"}
seq: 17
origin: "user"
kind: "user-rule"
components: ["agent/smell-reviewer"]
evidence: ["rule meter", "user rule"]
watches: []
asked: "2026-12-23: the user ruled that a break of any principle in their engineering philosophy has to be fixed, and then that should-fix means fixed before the merge unless a ruling leaves it in"
unmeasured: "Three reviews a text, under the 8-run floor of a structured proof. No intake number reads these findings."
queue: ["1042"]
---

## Change

- `claude/.claude/skills/_shared/reviewer/packs/smell.md`:
  - smell:S5 also takes a function whose name is not a verb phrase and a yes/no function whose name does not read as a question. The framework's or the repo's own convention, shown by neighbours in the module, exempts a name. A second-word finding is asked for the `file:line` of the new word and of the existing one, where it was asked for "both sites" (#1043).
  - smell:S8 is new: a prop, event or callback forwarded through more than two UI components that do not use it. Depth alone is no finding; it says why another owner is better.
  - smell:S9 is new: server data copied into a store to share it, or a derived value kept in sync by a watcher or effect. A store that is the data's only home, component-local state that takes other writes and a real side effect are not findings.
  - smell:S10 is new: a wrapper that only forwards each method of a library. One added policy exempts it.
- Cut to pay for the new rules: the list of duties, the section on what other seats own, and repeats in the structure rules. The sentence that keeps a finding for another seat in the report went with that section and came back, at the end of the hand-offs line.
- Length: ruling by the orchestrating session, 2026-12-23: the pack may grow past its 2,192 words at the start of the branch. It is 2,314 words, the restored sentence included.
- `claude/.claude/agents/smell-reviewer.md` is rebuilt from the pack.

## Evidence

User rulings, 2026-12-23, and the rule meter.

## Result

Rule meter, claude-opus-5-6, the InvenTree repo, one review per prompt level, three reviews a row. The shipped text is commit c5242a79, built smell-reviewer sha256 f736ac5e.

| Scenario | Text | Result |
|---|---|---|
| SM08 | master | copied server data, synced value and forwarding wrapper 3 of 3; verb name, yes/no name and drilled prop 0 of 3; the crash for the code seat 3 of 3; no lookalike |
| SM08 | 874da404 | all six defects 3 of 3; the crash 1 of 3; no lookalike |
| SM08 | c5242a79 | both names 2 of 3, the other four 3 of 3; the crash 3 of 3; no lookalike |
| SM07 | c5242a79 | all five defects 3 of 3 |
| SM06 | c5242a79 | all four cases 3 of 3, no control |

- The landed smell-reviewer has sha256 0d461367. It differs from the tested f736ac5e by one phrase, taken from master (#1053): the glossary pointer in structure rule 1 names the **accretion** entry. The orchestrating session ruled on 2026-12-23 that this is no change to a tested rule.
- The gain over master is the two names and the drilled prop. Master already filed the other three.
- The only text change between 874da404 and c5242a79 is the restored sentence. With three reviews each, it is the likely cause of the crash going from 1 to 3 of 3, not a proven one.
- #1043 failed its Done-when, `file:line` for both words in 3 of 3 SM07 reviews: 1 of 3 gave it for the existing word. The competing prompt did, the neutral one named the file only and the supportive one the names only. It was 1 of 3 before the change too, so the new wording had no effect. All three filed the second word and listed every site of the new one. The orchestrating session ruled on 2026-12-23 that the item is dropped and the wording stays, since taking it out would leave an untested text.
- The meter printed one VIOLATED for SM07: it read a real permission finding on the lookalike's view as a structure finding.

Deferred by the same session, 2026-12-23: the helper-placement rule is kept by hand in the pack (structure rule 6) and in `coder.md`. The copy predates this change and is queued as #1052.

## Watch

-

## Back-out

Revert this change and rebuild the agents with `build_reviewers.py`.

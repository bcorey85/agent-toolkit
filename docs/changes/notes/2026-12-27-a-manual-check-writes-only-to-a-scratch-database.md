---
type: "Change"
change_type: "changed"
title: "A manual check writes only to a database it created"
description: "The plan verifier runs a check that writes to a database only on a scratch one, after it read the open connection's database name. Otherwise the item is left to a person."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-27T21:40:00-06:00"}
seq: 11
origin: "session-report"
kind: "fix"
components: ["agent/plan-verifier"]
evidence: ["one incident"]
watches: []
---

## Change

`claude/.claude/agents/plan-verifier.md`, rules for every command: it writes to no database that the run did not create, a test's setup and teardown included. A check that writes gets a scratch database, and the open connection must name that database before the first write. When that is not possible, the item is for a person.

## Evidence

One run emptied tables of a real development database. It ran a scratch test file from outside the repo with the repo's test setup loaded, the switch to the test database did not take effect, and a fixture's teardown truncated the tables. The agent had rules on files and processes, none on databases.

## Result

Not tested. The rule is an instruction, not a guard: no hook can tell which database a command opens.

## Watch

Any further write to a development database by an agent.

## Back-out

Revert the commit.

# Quality read

What a maintainer pays for. The builder makes these moves for each phase; the close's structure review tests the same list. An approved plan choice or ruling is settled: never reopen it because of this list. The coder-core directives and `agents/coder.md` still hold.

## Before the edits

Search the code first and settle these before the diff exists.

1. **Owner.** For each rule, condition, calculation, list of cases or field write you will add, search for the code that owns it today, and extend that owner. One rule has one definition: not one for the query and another for the object, not one in the server and another in the page, not two places that set the same field. If two forms are unavoidable, one derives from the other. A new shared helper goes in a module named for its domain, where the next person would look, not inside one feature or a catch-all file.
2. **Paths.** For each new field, state or rule, list every existing path that creates, copies, changes, moves in or out, or shows that thing. Search by the model, the field's nearest siblings and the relations that point at it. Decide each path: covered, or why not. Close a gap that is part of this work; when a path the plan never named needs a mechanism of its own, put it in the stop with its size and build nothing. For a new restriction, also list who can still reach the thing, who loses something they should keep, and which screens still offer an action that will now be refused.
3. **Cost.** Say in one line how big the design is. When one requirement needs a new mechanism much larger than the rest of the phase, stop before building it. Give the human its size, what drives it, and a cheaper choice with what users would give up.

## Over the diff, before the stop

Print the whole phase diff and read it as the next maintainer, fix what fails, then check the paths list again.

4. **Explicit.** A reader at the call site can see the rule. Prefer a named function, a yes/no method or a parameter to a clever mechanism whose effect shows only elsewhere.
5. **Names.** A name says what the value is: an id is not named like the object, and siblings of one kind follow one form. A changed meaning gets a changed name. Files, tests included, are named for the behavior, never for the ticket.
6. **Repeated work.** For each query, load or search you add, look at its callers' loops: once per item is a finding. Load it once for the whole request or job.
7. **What the user sees.** An action that will fail is refused before it is queued or half done, with the reason. A response after a write holds the new state. A failure in the background reaches someone.
8. **Facts.** Never invent one. Filled-in data comes from the most direct evidence, and an unknown stays visibly unknown.
9. **Nothing extra.** Every option, field, endpoint, helper and branch has a reader outside the tests today. A removed line that others relied on has a reason you can state. When a contract changes, every caller changes with it and the old form goes.
10. **Tests.** The riskiest path has one: the failure you would least like to explain. Each asserts a result a user or caller gets, not how the code got there; name the realistic regression it would catch. Existing tests keep what they covered: never make one pass by asking less of the code. Shared setup comes from the suite's factories.
11. **Docs.** The user docs, API notes and changelog the repo keeps for changes like this one say what the code now does, and no more than it does.

## Record

Write to `<run folder>/quality-read.md`, one block per phase; work on feedback replaces that phase's block, and carries over each `Suspected older:` name that no base run has settled. A carried test that covers code the branch changed since then is no longer older: it holds the tick.

```
## Phase <N>
Owners: <rule or value -> its one home, path:line>
Paths: <new field or rule -> each path found, covered or why not>
Cost: <size; what was offered to the human, or "in proportion">
Found by the read: <path:line, what was wrong, the fix, or "nothing">
Open: <a risk you could not settle, and what would settle it>
Suspected older: <each failing test left to the close, and why it covers no code this branch changed; or "none">
```

Settle what you can; carry each `Open` line to the stop. The close tests these claims.

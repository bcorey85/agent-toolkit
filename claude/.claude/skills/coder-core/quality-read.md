# Quality read

What a maintainer pays for. `/close-branch` tests the branch and its own fixes against each line. A user ruling is settled: never reopen it because of this list. A plan that orders a second version or a second name does not excuse it. The coder-core directives and `agents/coder.md` still hold.

1. **Owner.** The change extends the code that owns the rule today, as `agents/coder.md` says. One rule has one definition: not one for the query and another for the object, not one in the server and another in the page, not two places that set the same field. If two forms are unavoidable, one derives from the other.
2. **Paths.** Before you judge the paths, Read the paths rule in `~/.claude/agents/coder.md`, make its list for this branch and check it.
3. **Cost.** A mechanism that **Tradeoff decisions** holds for its size has the user's ruling.
4. **Explicit.** A reader at the call site can see the rule. Prefer a named function, a yes/no method or a parameter to a clever mechanism whose effect shows only elsewhere.
5. **Names.** Each new or changed name follows the names rule in `~/.claude/agents/coder.md`.
6. **Repeated work.** For each query, load or search you add, look at its callers' loops: once per item is a finding. Load it once for the whole request or job.
7. **What the user sees.** An action that will fail is refused before it is queued or half done, with the reason. A response after a write holds the new state. A failure in the background reaches someone.
8. **Facts.** Never invent one. Filled-in data comes from the most direct evidence, and an unknown stays visibly unknown.
9. **Nothing extra.** Every option, field, endpoint, helper and branch has a reader outside the tests today. A removed line that others relied on has a reason you can state. When a contract changes, every caller changes with it and the old form goes.
10. **Tests.** Which behavior has one is ruled by **Tests are yours** in `coder-core`. Each asserts a result a user or caller gets, not how the code got there; name the realistic regression it would catch. Existing tests keep what they covered. Shared setup comes from the suite's factories.
11. **Docs.** The user docs, API notes and changelog the repo keeps for changes like this one say what the code now does, and no more than it does.

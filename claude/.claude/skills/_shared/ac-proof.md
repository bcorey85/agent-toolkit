# What proof a ticket AC needs

The one place that decides which final proof a ticket AC needs. Your own file says where you write the result, its severity, its verdict name and its evidence format.

Take the first line that fits the AC, and each part of it on its own: a part that a test can check never goes to a person. A ticket promise in a comment or under `## Manual only` is judged the same way.

1. **A test can check it**: a test that the suite collects and runs, and that would fail if the promise broke. This comes first, also for what a user sees.
2. **Only a person can check it**: the captured evidence of that person's check. A line on a checklist is no evidence.
3. **No test can apply to it**, such as a README typo: the code itself, read, with a one-line reason why no test applies.

For "this keeps working as before", name the existing tests that cover it, or the code that shows the change cannot reach it. Only behavior that the change can reach and no test covers needs a new test.

Judge what the change can do, never its file type: a config default can change permissions, and a test can check that. A passing lint or type check is no test.

This is the proof the finished branch needs, not when a test runs. It never asks a planner or a test reviewer to run the suite. A scheduled run is neither a failure nor proof, and a test marked pending or skipped has not run.

Your own file decides which non-ticket criteria need a test. When one does, the same test proof applies.

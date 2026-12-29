# What proof a ticket AC needs

The one place that decides which final proof a ticket AC needs. Your own file says where you write the result, its severity, its verdict name and its evidence format.

Take the first line that fits the AC, and each part of it on its own: a part that a test can check never goes to a person. A ticket promise in a comment or under `## Manual only` is judged the same way.

1. **A test can check it**: a test that the suite collects and runs, and that would fail if the promise broke. This comes first, also for what a user sees. One test of the AC's happy path is enough: settle its other cases by reading the code.
2. **Only a person can check it**: the word of the person who checked it that it passed, typed or listed by `phase_rulings.py`. A line on a checklist is no evidence.
3. **No test can apply to it**, such as a README typo: the code itself, read, with a one-line reason why no test applies.

For "this keeps working as before", name the existing tests that cover it, or the code that shows the change cannot reach it. Only behavior that the change can reach and no test covers needs a new test.

Judge what the change can do, never its file type: a config default can change permissions, and a test can check that. A passing lint or type check is no test.

This is the proof the finished branch needs, not when a test runs. A scheduled run is neither a failure nor proof, and a test marked pending or skipped has not run.

A criterion from outside the ticket needs no test: the code, read, settles it.

# The look after a phase

1. Run `python3 ~/.claude/scripts/code/phase_look.py lay <plan folder>`. It prints a folder → send one
   `phase-look-reviewer` that path and nothing else. Save its report as `<run folder>/look-<phase>.md`.
2. **Mend each A row now,** at every place that does the same job or has the old word, by the merge rules of
   `agents/coder.md`. A line of the plan, small size and an older pattern are no reason to leave one. Change no shown
   text, stored value or returned value that the ticket did not ask to change.
   - The repeat rule holds it → its line in the stop, as for any repeat.
   - You hold it to be wrong → leave it, with one line under **For you:**, the row and what shows it wrong.
3. **Add each B row to the page** with its one home, under `## New since your page`. On the user's go, write
   `Ruled by the user on <date>` there.
4. Rerun the checks that the mending touches, then run `phase_look.py done`.

# The look after a phase

1. `python3 ~/.claude/scripts/code/phase_look.py lay <plan folder>` prints a folder → send one `phase-look-reviewer`
   that path alone.
2. **Mend each A row now,** at every place that does the same job or has the old word, by the merge rules of
   `agents/coder.md`. A line of the plan, small size and an older pattern are no reason to leave one. Change no text
   shown in any language, stored value or returned value that the ticket did not ask to change.
   - The repeat rule holds it → its line in the stop.
   - It would change one of those, the code leaves what was signed, or you hold the row to be wrong → leave it, and ask under YOUR CALL and in the reply: what it found, why you left it. This ask holds no tick.
3. **Add each B row to the page,** a line of its tree (file, name) under `# NEW SINCE YOUR PAGE`; what decides a
   result, as code there too. On the user's go, write
   `Approved by the user on <date>` there.
4. Rerun the checks that the mending touches, then run `phase_look.py done`.

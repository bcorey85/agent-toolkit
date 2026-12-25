"""code_run_names.py: the /code run folder's name and file names, the verb of code_wait.py and the first words of its
answers that hold no report. Imports nothing. Owner of these names. Import them; never write a second copy."""

# The /code run folder under the git dir: `git rev-parse --git-path code-phase`.
RUN_FOLDER_NAME = "code-phase"
PHASE_BASE_FILE = "phase-base"
CLOSE_RECAP_FILE = "close-recap.md"
RULINGS_FILE = "rulings.jsonl"
WAIT_AGENT_VERB = "agent"
# The first words of a `code_wait.py agent` result that holds no report: the agent still runs, or left none.
STILL_WORKING = "Still working. Run the same command again."
NO_REPORT = "The agent finished with no report."

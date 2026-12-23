"""The names of the stop files, the loop-dir file, the review state files and the run notes files in a /code run
folder. No imports: the Write gate loads this module on every code-fork Write, so it must stay free of anything
slow."""

STOP_FILE = "stop.md"
REVIEW_STOP_FILE = "review-stop.md"
STOP_FILES = (STOP_FILE, REVIEW_STOP_FILE)
LOOP_DIR_FILE = "loop-dir"  # holds the path of the running loop's folder, where its reviewer requests go
CLOSE_REVIEW_STATE_FILE = "close-review-loop.md"
REVIEW_RUN_STATE_FILE = "review-run-loop.md"  # /review's own, so it never writes over a /code phase's
SEEDED_STATE_FILE = "seeded-loop.md"
CLOSE_REVIEW_STOP_FILE = "close-review-stop.md"
RUN_NOTES_FILE = "run-notes.txt"  # the run's notes the fork wrote, and the copy in each review loop's folder
# Each run file -> the name it is moved aside to.
PREVIOUS_NAMES = {
    STOP_FILE: "stop.prev.md",
    REVIEW_STOP_FILE: "review-stop.prev.md",
    LOOP_DIR_FILE: "loop-dir.prev",
    "review-loop.md": "review-loop.prev.md",
    CLOSE_REVIEW_STATE_FILE: "close-review-loop.prev.md",
    REVIEW_RUN_STATE_FILE: "review-run-loop.prev.md",
    SEEDED_STATE_FILE: "seeded-loop.prev.md",
    CLOSE_REVIEW_STOP_FILE: "close-review-stop.prev.md",
    RUN_NOTES_FILE: "run-notes.prev.txt",
}
# Where phase_start moves a stale stop.md. Outside STOP_FILES: the relay reads it to exit 1 on a run that wrote no new
# stop, and relays it only once, as a bounced stop.md. A review-stop.md that `write_stop.py --start` moved aside is
# read the same way.
PREVIOUS_STOP_FILE = PREVIOUS_NAMES[STOP_FILE]
# Each moved-aside stop name -> (the stop it was moved from, the script that moved it).
MOVED_ASIDE_STOPS = {
    PREVIOUS_NAMES[stop]: (stop, mover)
    for stop, mover in ((STOP_FILE, "phase_start"), (REVIEW_STOP_FILE, "write_stop"))
}
PREVIOUS_STOP_FILES = tuple(MOVED_ASIDE_STOPS)
PREVIOUS_LOOP_DIR_FILE = PREVIOUS_NAMES[LOOP_DIR_FILE]  # where phase_start.py moves the last phase's loop-dir
PREVIOUS_RUN_NOTES_FILE = PREVIOUS_NAMES[RUN_NOTES_FILE]  # where phase_start.py --new-run moves the last run's notes
# What a review loop resumes from.
REVIEW_STATE_FILES = ("review-loop.md", CLOSE_REVIEW_STATE_FILE, REVIEW_RUN_STATE_FILE)
# The files a review run may start over. A /code phase's files stay out: they may hold its pending asks.
REVIEW_RUN_FILES = (
    REVIEW_RUN_STATE_FILE,
    CLOSE_REVIEW_STATE_FILE,
    SEEDED_STATE_FILE,
    REVIEW_STOP_FILE,
    CLOSE_REVIEW_STOP_FILE,
)

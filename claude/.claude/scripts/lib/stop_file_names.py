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
PREVIOUS_STOP_FILE = PREVIOUS_NAMES[STOP_FILE]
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

"""Fix-commit churn: how many bug-fix commits touched each file in a recent window.

A fix commit is one whose subject has fix wording anywhere: fix or fixes, bug, wrong, false positive, refuses or stops.
Only these noun uses of fix are left out, and any other counts: after a, the, 's, review, "-" or "_", or before coder,
pass, diff, induced, finding, only or churn. A collapse pass resets a file's count, and git shows it in two ways:

- A merge: a collapse lane works on a `collapse/<name>` branch and merges master into it before it lands, and git names
  that merge `Merge ... into collapse/<name>`. It resets every file its branch changed.
- A commit: a non-merge commit whose subject starts with the word `Collapse` resets every file it touches and every
  file path its subject names (punctuation stripped from both ends of each word). A collapse that lands as a single
  commit resets the files it touches. A collapse that needs no change, because the file is already under the line
  limit, records itself as an empty commit:
  `git commit --allow-empty -m "Collapse bin/x.py: already under the line limit"`.

Only fix commits newer than the newest reset of the file count.
"""

import pathlib
import re
import sys

sys.path[:0] = [str(pathlib.Path(__file__).resolve().parent)]
from script_utils import git_output, repo_root
from source_paths import is_gate_counted, module_of

CHURN_WINDOW_DAYS = 90
DEFAULT_SINCE = f"{CHURN_WINDOW_DAYS} days ago"
COLLAPSE_THRESHOLD = 5
LISTED_FILES = 10
FIX_SUBJECT = re.compile(
    r"(?<![-_])(?<!\ba )(?<!\bthe )(?<!'s )(?<!\breview )\bfix(es)?\b"
    r"(?![\s-]+(coders?|pass(es)?|diffs?|induced|findings?|only|churn)\b)"
    r"|\b(bugs?|wrong|refuses|stops|false positives?)\b",
    re.IGNORECASE,
)
COLLAPSE_MERGE_SUBJECT = re.compile(r"^Merge .* into collapse/\S+$")
COLLAPSE_COMMIT_SUBJECT = re.compile(r"^Collapse\b")
SUBJECT_WORD_PUNCTUATION = ".,;:()[]\"'`"
COMMIT_START = "\x1e"


def commit_log(repo_dir, *args):
    """[(commit time, subject, touched paths)] of the non-merge commits in the default window, with `args` added to
    the `git log` call, or None when git cannot read the log."""
    log_text = git_output(
        repo_dir,
        "log",
        "--no-merges",
        f"--since={DEFAULT_SINCE}",
        f"--format={COMMIT_START}%ct %s",
        "--name-only",
        *args,
    )
    if log_text is None:
        return None

    commits = []
    for commit in log_text.split(COMMIT_START):
        lines = [line.strip() for line in commit.splitlines() if line.strip()]
        if not lines:
            continue
        commit_time, _, subject = lines[0].partition(" ")
        commits.append((int(commit_time), subject, set(lines[1:])))
    return commits


def collapse_times(repo_dir):
    """{path: newest collapse time that reset the path}, or None when git cannot read the log."""
    merges_text = git_output(repo_dir, "log", "--merges", f"--since={DEFAULT_SINCE}", "--format=%H %ct %s")
    collapse_commits = commit_log(repo_dir, "-E", "--grep=^Collapse")
    if merges_text is None or collapse_commits is None:
        return None

    times = {}
    for line in merges_text.splitlines():
        merge, commit_time, subject = line.split(" ", 2)
        if not COLLAPSE_MERGE_SUBJECT.match(subject):
            continue
        branch_paths = git_output(repo_dir, "diff", "--name-only", "--no-renames", f"{merge}^2", merge)
        if branch_paths is None:
            return None
        for file_path in branch_paths.splitlines():
            times[file_path] = max(times.get(file_path, 0), int(commit_time))

    for commit_time, subject, touched_paths in collapse_commits:
        if not COLLAPSE_COMMIT_SUBJECT.match(subject):
            continue
        named_paths = {word.strip(SUBJECT_WORD_PUNCTUATION) for word in subject.split()}
        for file_path in touched_paths | named_paths:
            times[file_path] = max(times.get(file_path, 0), commit_time)
    return times


def fix_commit_counts(repo_dir, paths=()):
    """{path: fix commits in the default window newer than the file's last collapse} for the gate-counted files
    under `paths` (the whole repo when empty) that still exist, or None when git cannot read the log."""
    path_args = ["--", *paths] if paths else []
    commits = commit_log(repo_dir, *path_args)
    work_tree = repo_root(repo_dir)
    reset_times = collapse_times(repo_dir)
    if commits is None or work_tree is None or reset_times is None:
        return None

    counts = {}
    for commit_time, subject, touched_paths in commits:
        if not FIX_SUBJECT.search(subject):
            continue
        for file_path in touched_paths:
            if commit_time <= reset_times.get(file_path, 0):
                continue
            if is_gate_counted(file_path) and (work_tree / file_path).exists():
                counts[file_path] = counts.get(file_path, 0) + 1
    return counts


def churn_summary(counts, minimum=1):
    """The churn lines for the files with at least `minimum` fix commits, most first, or [] when none has."""
    ranked = sorted((-count, path) for path, count in counts.items() if count >= minimum)
    if not ranked:
        return []

    lines = [
        f"Churn: fix commits per file in the last {CHURN_WINDOW_DAYS} days since its last collapse pass. A file "
        f"with {COLLAPSE_THRESHOLD} or more shows Accretion: a change to it weighs a Collapse pass against one "
        "more patch."
    ]
    for negative_count, path in ranked[:LISTED_FILES]:
        count = -negative_count
        mark = f"  Collapse pass: `/refactor simplify {module_of(path)}`" if count >= COLLAPSE_THRESHOLD else ""
        lines.append(f"  {count:3d}  {path}{mark}")
    if len(ranked) > LISTED_FILES:
        lines.append(f"  ... and {len(ranked) - LISTED_FILES} more")
    return lines

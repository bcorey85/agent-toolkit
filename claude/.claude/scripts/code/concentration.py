#!/usr/bin/env python3
"""concentration.py <base-sha>: the concentration gate of the Close pass (`/close-branch` Step 1).

Prints the added source lines of the branch's largest module and of the whole branch (`git diff <base-sha>...HEAD`),
leaving out the lines git's move detection marks as moved, then either the module to run `/refactor simplify` on and
why, or that the gate does not trigger. A module is a directory; tests, lockfiles, generated files (migration
snapshots and journals included), Markdown, data/config files (.json, .jsonl, .yml, .yaml, .toml) and anything under a
docs folder do not count. Only committed work counts: uncommitted and untracked changes are left out, so commit the
finished phase before running the gate.

A second line splits the same committed diff's added lines into docs, tests and code:
`Diff split: docs <n> (<p>%), tests <n> (<p>%), code <n> (<p>%) of <total> added lines.` A test file is tests, any other
Markdown file or file under a docs folder is docs, every other file is code; lockfiles, generated files and binary files
count nowhere. At 300 or more added lines, a docs or tests share from new files is oversized only if its rounded
whole percentage of that total exceeds 40%. The line ends with `OVERSIZED: new <part> files <p>% (limit 40%): ...`
for each oversized part, docs first; otherwise with `No part over 40%.` Lines added to an existing file do not count
toward the new-file share.

Then the churn lines of `fix_churn.py` for the files the branch touches: fix commits per file in the last 90 days since
the file's last collapse pass, for the files the gate counts.

  concentration.py churn [<path>...]   only the churn lines: for the given paths, or with none for the repo's files
                                       with 5 or more fix commits. Prints that no file qualifies when none does.
"""

import dataclasses
import pathlib
import re
import sys

sys.path[:0] = [str(pathlib.Path(__file__).resolve().parent.parent / "lib")]
from file_growth import collapse_findings as collapse_findings
from fix_churn import COLLAPSE_THRESHOLD, churn_summary, fix_commit_counts
from moved_lines import moved_added_lines
from numstat import added_lines_by_group, changed_lines_by_path
from script_utils import git_output, rounded_percent
from source_paths import is_doc_path, is_gate_counted, is_test_path, is_uncounted_path, module_of

MODULE_TRIGGER_LINES = 100
BRANCH_TRIGGER_LINES = 300
SPLIT_SHARE_LIMIT = 40
RUST_MOD_COMMON = re.compile(r"\bmod\s+common\s*;")
SPLIT_PARTS = ("docs", "tests", "code")
OVERSIZED_PARTS = ("docs", "tests")
ADDED_LINES_EVIDENCE = "added lines"
USAGE = "usage: concentration.py <base-sha>\n       concentration.py churn [<path>...]"


@dataclasses.dataclass(frozen=True)
class RecapLine:
    label: str
    counts: tuple[str, ...]
    clear: str
    flagged: str

    def present(self, text):
        return (
            text.startswith(self.label)
            and all(token in text for token in self.counts)
            and ADDED_LINES_EVIDENCE in text
            and (self.clear in text or self.flagged in text)
        )


GATE = RecapLine("Concentration gate:", ("largest module", "branch"), "Not triggered", "TRIGGERED")
SPLIT = RecapLine("Diff split:", SPLIT_PARTS, "No part over", "OVERSIZED:")


def require_recap_lines(recap_file, lines):
    """Check the evidence in a saved recap, not a new diff that may have changed since the gate ran."""
    texts = []
    for line in lines:
        text = line.strip()
        if text.startswith(("- ", "* ")):
            text = text[2:]
        texts.append(text.replace("*", "").replace("`", "").strip())
    for required in (GATE, SPLIT):
        if not any(required.present(text) for text in texts):
            raise ValueError(
                f"{recap_file}: `### Concentration` lacks a `{required.label}` line with "
                f"counts and a verdict (`{required.clear}` or `{required.flagged}`)"
            )


def concentration_gate(repo_dir, base):
    """Counts and both verdicts for the diff `base...HEAD`, or None when git
    cannot read it. `largest` and `branch` leave out the added lines git marks as moved. `trigger` is "concentrated",
    "distributed" or None. `split` is the added-line counts
    {"docs": n, "tests": n, "code": n}; `new_split` counts only new files, `oversized` lists their excess shares."""
    numstat_text = git_output(repo_dir, "diff", "--numstat", "-z", "--no-renames", f"{base}...HEAD")
    new_files_numstat = git_output(
        repo_dir, "diff", "--numstat", "-z", "--no-renames", "--diff-filter=A", f"{base}...HEAD"
    )
    moved = moved_added_lines(repo_dir, "--no-renames", f"{base}...HEAD")
    if numstat_text is None or new_files_numstat is None or moved is None:
        return None

    by_module = added_lines_by_group(numstat_text, module_of, lambda path: not is_gate_counted(path), moved)
    module, largest = max(by_module.items(), key=lambda pair: pair[1], default=("-", 0))
    branch = sum(by_module.values())
    trigger = None
    if largest >= MODULE_TRIGGER_LINES:
        trigger = "concentrated"
    elif branch >= BRANCH_TRIGGER_LINES:
        trigger = "distributed"
    new_paths = set(changed_lines_by_path(new_files_numstat))
    split = split_counts(numstat_text)
    new_split = split_counts(new_files_numstat)
    split_total = sum(split.values())
    return {
        "module": module,
        "largest": largest,
        "branch": branch,
        "trigger": trigger,
        "split": split,
        "new_split": new_split,
        "oversized": oversized_parts(split_total, new_split),
        "test_fanout": rust_test_fanout_warnings(repo_dir, new_paths),
        "numstat": numstat_text,
    }


def committed_file_text(repo_dir, path):
    return git_output(repo_dir, "show", f"HEAD:{path}")


def rust_test_fanout_warnings(repo_dir, new_paths):
    if not (repo_dir / "Cargo.toml").is_file():
        return []

    warnings = []
    for path in sorted(new_paths):
        parts = pathlib.PurePosixPath(path).parts
        if len(parts) != 2 or parts[0] != "tests" or not path.endswith(".rs"):
            continue
        text = committed_file_text(repo_dir, path)
        if text is not None and RUST_MOD_COMMON.search(text):
            warnings.append(
                f"TEST-FANOUT: {path} adds a standalone Rust integration binary importing mod common; "
                "add a submodule under an existing tests/<domain>/main.rs instead."
            )
    return warnings


def split_counts(numstat_text):
    split = added_lines_by_group(numstat_text, part_of, is_uncounted_path)
    return {part: split.get(part, 0) for part in SPLIT_PARTS}


def part_of(path):
    # Tests come first, so a test file under a docs folder counts as tests.
    if is_test_path(path):
        return "tests"
    if is_doc_path(path):
        return "docs"
    return "code"


def oversized_parts(total, new_split):
    if total < BRANCH_TRIGGER_LINES:
        return []
    shares = {part: rounded_percent(new_split[part], total) for part in OVERSIZED_PARTS}
    return [(part, share) for part, share in shares.items() if share > SPLIT_SHARE_LIMIT]


def split_line(gate):
    split = gate["split"]
    total = sum(split.values())
    shares = {part: rounded_percent(split[part], total) for part in SPLIT_PARTS}
    counts = ", ".join(f"{part} {split[part]} ({shares[part]}%)" for part in SPLIT_PARTS)
    line = f"{SPLIT.label} {counts} of {total} {ADDED_LINES_EVIDENCE}."
    if not gate["oversized"]:
        return f"{line} {SPLIT.clear} {SPLIT_SHARE_LIMIT}%."

    verdicts = [
        f"{SPLIT.flagged} new {part} files {share}% (limit {SPLIT_SHARE_LIMIT}%): check each new {part} file against a "
        "phase, AC or finding, and cut the rest."
        for part, share in gate["oversized"]
    ]
    return f"{line} {' '.join(verdicts)}"


def gate_line(gate):
    counts = (
        f"largest module {gate['module']} {gate['largest']} {ADDED_LINES_EVIDENCE} (trigger {MODULE_TRIGGER_LINES}), "
        f"branch {gate['branch']} {ADDED_LINES_EVIDENCE} (trigger {BRANCH_TRIGGER_LINES}), moved lines left out"
    )
    if gate["trigger"] is None:
        return f"{GATE.label} {counts}. {GATE.clear}: no simplify run needed."
    return (
        f"{GATE.label} {counts}. {GATE.flagged} ({gate['trigger']}): run `/refactor simplify {gate['module']}` "
        "on that one module."
    )


def churn_lines(repo_dir, paths):
    """The churn lines for `paths`, or with none for the repo's files at the collapse threshold; a stop when git cannot
    read the log."""
    minimum = 1 if paths else COLLAPSE_THRESHOLD
    counts = fix_commit_counts(repo_dir, paths=paths)
    if counts is None:
        sys.exit("concentration: git could not read the log, so the churn counts cannot be computed.")
    return churn_summary(counts, minimum) or [f"Churn: no file has {minimum} or more fix commits in the window."]


def main(argv):
    if argv[:1] == ["churn"]:
        print("\n".join(churn_lines(pathlib.Path.cwd(), argv[1:])))
        return
    if len(argv) != 1:
        sys.exit(USAGE)

    gate = concentration_gate(pathlib.Path.cwd(), argv[0])
    if gate is None:
        sys.exit(
            f"concentration: git could not diff {argv[0]}...HEAD, so the counts cannot be computed. Give a base "
            "commit that exists in this repo."
        )

    print(gate_line(gate))
    print(split_line(gate))
    for warning in gate["test_fanout"]:
        print(warning)
    touched = sorted(changed_lines_by_path(gate["numstat"]))
    if touched:
        print("\n".join(churn_lines(pathlib.Path.cwd(), touched)))


if __name__ == "__main__":
    main(sys.argv[1:])

"""The phase-end scope check: the tracked files a /code phase changed that no phase so far names.

Run from the repo root as `phase_scope.py [<plan> <N>]`. The unnamed files are the tracked files that differ from HEAD,
without the files phase_start.py recorded as dirty before the run and unchanged since, and without the allowed set: the
files phase N and the phases before it name, the files under a backticked folder they name, and the plan's own folder
(the plan file itself when it has none; neither when the plan lies outside the repo). A backticked span names a file
when, without a `:<line>` suffix, it is the file's repo path, or it holds a `/` and the path ends with it at a `/`
boundary. A dependency manifest or lockfile is allowed only by its exact path. With no plan arguments the allowed set
is empty and only dependency files are checked. Untracked files are left out; nothing is changed.
Exit 0 lists each unnamed file, or says there are none. Exit 1 when an unnamed dependency file changed, or more than
MAX_UNNAMED_FILES files did: it prints the reason, every unnamed file (dependency files marked) and the next step.
Exit 2 when git fails, the start record does not parse, the plan cannot be read, the phase has no section or the
arguments are wrong, with the reason on stderr."""

import argparse
import pathlib
import re
import sys
from typing import NamedTuple

SCRIPTS_DIR = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(SCRIPTS_DIR / folder) for folder in ("lib", "code")]

import expected_red
import finding_paths
import phase_change_file
import phase_start
import plan_format
import script_text
import script_utils
import source_paths

SPAN_LINE_SUFFIX = re.compile(script_text.line_suffix() + "$")
MAX_UNNAMED_FILES = 20
NONE_LINE = "no unnamed files"
NONE_DEPENDENCY_LINE = "no unnamed dependency files (no plan given, so only dependency files are checked)"
DEPENDENCY_REASON = "Dependency files changed that no phase names."
DEPENDENCY_MARK = " (dependency file)"
NEXT_STEP_LINE = "Revert these files by hand, or name them in the phase's `**Files**:` entry, then resume."


class ScopeCheckError(Exception):
    """The check could not run; the message says why."""


class AllowedFiles(NamedTuple):
    names: frozenset
    folders: tuple

    def covers(self, changed_path):
        """Whether a phase names the path, whole, by its tail or by a folder; a dependency file needs its exact path."""
        if changed_path in self.names:
            return True
        if source_paths.is_dependency_file(changed_path):
            return False
        if any("/" in name and finding_paths.path_has_tail(changed_path, name) for name in self.names):
            return True
        return changed_path.startswith(self.folders)


def read_plan(plan_argument, repo):
    """(the plan's lines, its path relative to the repo with `/`, or None when the plan lies outside the repo)."""
    plan_file = plan_format.plan_file_of(pathlib.Path(plan_argument))
    try:
        plan_lines = plan_file.read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeDecodeError) as error:
        raise ScopeCheckError(f"cannot read the plan {plan_argument}: {error}") from error

    plan_relative = script_utils.repo_relative(pathlib.Path(repo).resolve(), plan_file.resolve())
    return plan_lines, plan_relative


def allowed_files(repo, plan_argument, phase_id):
    plan_lines, plan_relative = read_plan(plan_argument, repo)
    if plan_format.phase_section(plan_lines, phase_id) is None:
        raise ScopeCheckError(f"the plan {plan_argument} has no section for Phase {phase_id}")

    phase_paths = expected_red.plan_phase_paths(plan_lines, phase_id)
    names = {SPAN_LINE_SUFFIX.sub("", span) for span in phase_paths.spans}
    names.update(phase_paths.earlier, phase_paths.own)
    folders = set(phase_paths.folders)
    if plan_relative is not None:
        plan_folder = plan_format.plan_folder(plan_relative)
        if plan_folder:
            folders.add(plan_folder)
        else:
            names.add(plan_relative)
    return AllowedFiles(frozenset(names), tuple(sorted(folders)))


def unnamed_files(repo, plan_arguments):
    """The sorted unnamed tracked files; with no plan arguments, only the unnamed dependency files."""
    start_record = phase_start.read_start_record(repo)
    changes = phase_change_file.changed_tracked_paths(repo, start_record)
    if changes is None:
        raise ScopeCheckError("git could not list the work tree's changes")

    if plan_arguments:
        plan_argument, phase_id = plan_arguments
        allowed = allowed_files(repo, plan_argument, phase_id)
        return sorted(changed_path for _, changed_path in changes if not allowed.covers(changed_path))

    return sorted(changed_path for _, changed_path in changes if source_paths.is_dependency_file(changed_path))


def refusal_reasons(unnamed, has_plan):
    reasons = []
    if any(source_paths.is_dependency_file(changed_path) for changed_path in unnamed):
        reasons.append(DEPENDENCY_REASON)
    if has_plan and len(unnamed) > MAX_UNNAMED_FILES:
        reasons.append(f"{len(unnamed)} tracked files changed that no phase names; the limit is {MAX_UNNAMED_FILES}.")
    return reasons


def listing_line(changed_path):
    if source_paths.is_dependency_file(changed_path):
        return changed_path + DEPENDENCY_MARK
    return changed_path


def main(argv=None):
    parser = argparse.ArgumentParser(description="List the tracked files a phase changed that no phase names.")
    parser.add_argument("plan_and_phase", nargs="*", metavar="PLAN_OR_PHASE", help="<plan> <N>, or nothing for no plan")
    args = parser.parse_args(argv)
    if len(args.plan_and_phase) not in (0, 2):
        parser.error("give a plan and a phase number, or neither")

    repo = script_utils.git_output(pathlib.Path.cwd(), "rev-parse", "--show-toplevel")
    if repo is None:
        print("phase_scope.py: not inside a git work tree", file=sys.stderr)
        return 2

    try:
        unnamed = unnamed_files(repo, args.plan_and_phase)
    except (ScopeCheckError, phase_start.StartRecordError, plan_format.PlanFormatError) as error:
        print(f"phase_scope.py: {error}", file=sys.stderr)
        return 2

    has_plan = bool(args.plan_and_phase)
    reasons = refusal_reasons(unnamed, has_plan)
    if not reasons:
        if unnamed:
            print("\n".join(unnamed))
        else:
            print(NONE_LINE if has_plan else NONE_DEPENDENCY_LINE)
        return 0

    print("\n".join(reasons))
    print("\n".join(listing_line(changed_path) for changed_path in unnamed))
    print(NEXT_STEP_LINE)
    return 1


if __name__ == "__main__":
    sys.exit(main())

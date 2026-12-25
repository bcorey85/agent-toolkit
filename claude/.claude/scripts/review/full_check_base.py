"""The repo's full check command, resolved for code/plan_check.py, and whether its full suite runs in CI."""

import collections
import pathlib
import re

import local_check
import script_utils

# The marker line in any of its markdown forms: bare, a list item, a heading, bold or in backticks, in any case.
FULL_SUITE_IN_CI_LINE = re.compile(r"^\s*(?:[-*]\s+)?(?:#{1,6}\s+)?[*`]*full suite[*`]*:[*`]*\s*[*`]*ci[*`]*\s*$", re.I)
# A heading that names the full suite (`## Full suite`, `## Full test suite`); its section says where it runs.
FULL_SUITE_HEADING = re.compile(r"^\s*#{1,6}\s+.*\bfull(?:\s+test)?\s+suite\b", re.I)
ANY_HEADING = re.compile(r"^\s*#{1,6}\s")
CI_WORD = re.compile(r"\bCI\b")
NO_CHECK_REMEDY = "Add the line `Quality check (<repo name>): `<command>`` to your machine-local CLAUDE.local.md."


# Where the command came from, kept in the receipt's started row.
ResolvedCheck = collections.namedtuple("ResolvedCheck", "command source")
SOURCE_DISCOVERED = "discovered"


def documents_full_suite_section_in_ci(lines):
    """True when a heading names the full suite and its heading or the prose under it, up to the next heading,
    names CI."""
    in_section = False
    for line in lines:
        if ANY_HEADING.match(line):
            in_section = bool(FULL_SUITE_HEADING.match(line))
        if in_section and CI_WORD.search(line):
            return True
    return False


def full_suite_runs_in_ci(repo):
    """True when the machine-local CLAUDE.local.md holds the repo's `Full suite (<repo name>): CI` entry
    (lib/local_check.py). Else true when the repo's CLAUDE.md holds the line `Full suite: CI`: alone, as a list item,
    as a heading, in bold or in backticks, in any case, or when a heading names the full suite and the section under
    it names CI."""
    if local_check.local_full_suite_in_ci(repo):
        return True

    claude_md = pathlib.Path(repo) / "CLAUDE.md"
    if not claude_md.is_file():
        return False

    lines = claude_md.read_text(errors="replace").splitlines()
    if any(FULL_SUITE_IN_CI_LINE.match(line) for line in lines):
        return True
    return documents_full_suite_section_in_ci(lines)


def resolved_check(repo, base=None, left_out_steps=()):
    """(the full check command, where it came from) for the repo: the repo's entry in the machine-local
    CLAUDE.local.md, else the CLAUDE.md `Quality check:` line, else what the repo's own files give
    (check_discovery.py), unless the repo's full suite runs in CI. (None, None) when none is found. With `base`, the
    discovered check runs only the parts the paths changed against that revision touch; with none it runs every part.
    `left_out_steps` are taken out of each part of a discovered check. A local or CLAUDE.md command is run as
    written."""
    declared = local_check.declared_quality_check(repo)
    if declared:
        return ResolvedCheck(declared.command, declared.source)

    if full_suite_runs_in_ci(repo):
        return ResolvedCheck(None, None)

    # Imported here: the hooks that import this module never discover a check.
    import check_discovery

    changed_paths = changed_paths_since(repo, base)
    discovered = check_discovery.discovered_check_command(repo, changed_paths, left_out_steps)
    if discovered:
        return ResolvedCheck(discovered, SOURCE_DISCOVERED)
    return ResolvedCheck(None, None)


def changed_paths_since(repo, base):
    """The paths changed against `base`, or None with no base (every part of a discovered check runs). Deletions
    count: removing a Python module can break the Python suite."""
    if not base:
        return None
    return script_utils.changed_files(repo, base, with_deleted=True)


def resolved_check_command(repo, base=None):
    """The command resolved_check gives for `base`, or None when it finds none."""
    return resolved_check(repo, base).command

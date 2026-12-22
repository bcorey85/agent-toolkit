"""Read the loop-end file /review writes, and match its findings to a file and line."""

import json

NO_BLOCKER = "none"
FIXED = "fixed"
SKIPPED = "skipped"
REJECTED = "rejected"
STATUSES = (FIXED, SKIPPED, REJECTED, "open", "advisory")
FINDING_KEYS = ("file", "line", "title", "status")
RULED_BY_USER = "user"
RULED_BY_SESSION = "session"
RULERS = (RULED_BY_USER, RULED_BY_SESSION)


class LoopEndError(Exception):
    """The file could not be read as JSON or failed a loop-end field check."""


def load_loop_end(path):
    """Read a JSON object with a string repo, a truthy reason, and a findings list.

    Each finding must have file, line, title, and status keys, with a string file,
    an integer line, and a status in STATUSES.
    """
    try:
        with open(path, encoding="utf-8") as handle:
            loop_end = json.load(handle)
    except (OSError, ValueError) as error:
        raise LoopEndError(f"{path}: {error}") from error
    if not isinstance(loop_end, dict) or not isinstance(loop_end.get("repo"), str) or not loop_end.get("reason"):
        raise LoopEndError(f'{path}: expected an object with "repo" and "reason"')
    blocker = loop_end.get("blocker")
    if isinstance(blocker, str) and blocker.strip().lower() == NO_BLOCKER:
        loop_end["blocker"] = None
    findings = loop_end.get("findings")
    if not isinstance(findings, list):
        raise LoopEndError(f'{path}: "findings" must be a list')
    for index, item in enumerate(findings):
        missing = [key for key in FINDING_KEYS if not isinstance(item, dict) or key not in item]
        if missing:
            raise LoopEndError(f"{path}: findings[{index}] lacks {', '.join(missing)}")
        if item["status"] not in STATUSES:
            allowed = ", ".join(STATUSES)
            raise LoopEndError(f"{path}: findings[{index}] status {item['status']!r} is not one of {allowed}")
        if not isinstance(item["file"], str):
            raise LoopEndError(f"{path}: findings[{index}] file must be a string")
        if not isinstance(item["line"], int):
            raise LoopEndError(f"{path}: findings[{index}] line must be a number")
    return loop_end


def place_of(item):
    """The (file, line) of a record with those keys, the file without a leading ./."""
    return item["file"].removeprefix("./"), item["line"]


def findings_at(findings, file_path, line):
    """The findings on the file and line, a leading ./ ignored on both sides."""
    place = place_of({"file": file_path, "line": line})
    return [finding for finding in findings if place_of(finding) == place]


def result_at(findings, file_path, line, title=None):
    """The finding that says how the file and line ended, or None when none does. A title that matches narrows several
    findings; those left must agree on status and ruled_by."""
    matches = findings_at(findings, file_path, line)
    if len(matches) > 1:
        titled = [finding for finding in matches if finding["title"] == title]
        matches = titled or matches

    endings = {(finding["status"], finding.get("ruled_by")) for finding in matches}
    if len(endings) != 1:
        return None
    return matches[0]

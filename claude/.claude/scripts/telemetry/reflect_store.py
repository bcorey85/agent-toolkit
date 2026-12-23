"""reflect_store.py: the stored /reflect rows and what every reader of them shares."""

import pathlib
import sys
from typing import NamedTuple

sys.path[:0] = [str(pathlib.Path(__file__).resolve().parent.parent / "lib")]
import failure_classes
import review_findings_file
import script_utils

RUN_KIND = "reflect-run"
FINDING_KIND = "reflect-finding"
CLASS_KIND = "reflect-class"
OPEN = "open"
FIXED = "fixed"
DECLINED = "declined"
SOURCE_REFLECT = "reflect"
SOURCE_USER = "user"
USER_CATCH_MARK = "caught by the user"


class BadInputError(Exception):
    """The command's input is wrong; nothing was written."""


class FailedError(Exception):
    """A read or an append failed."""


class ClassNames(NamedTuple):
    by_slug: dict
    problem: str | None


def read_stored_rows():
    """(rows, skipped line count) of the findings file; a missing file holds neither."""
    path = review_findings_file.findings_path()
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except FileNotFoundError:
        return [], 0
    except OSError as error:
        raise FailedError(f"could not read {path}: {error}") from error

    return script_utils.parse_jsonl(text)


def source_of(row):
    """Who found the violation; rows logged before the field existed are /reflect's."""
    return row.get("source") or SOURCE_REFLECT


def pattern_of(text):
    # The first line is the pattern; the rest is detail.
    return text.strip().splitlines()[0]


def stored_classes(rows):
    """{finding id: the newest failure class stored for it}. `rows` are every repo's, in append order."""
    classes = {}
    for row in rows:
        if row.get("kind") not in (FINDING_KIND, CLASS_KIND):
            continue

        finding_id = row.get("finding_id")
        failure_class = row.get("failure_class")
        if finding_id and failure_class:
            classes[finding_id] = failure_class
    return classes


def class_of(row, classes):
    """The class of a violation, given `stored_classes`; a row with no id has only its own."""
    stored = classes.get(row.get("finding_id")) or row.get("failure_class")
    return str(stored or failure_classes.UNCLASSED)


def required_classes():
    try:
        return failure_classes.approved_classes()
    except failure_classes.FailureClassesError as error:
        raise BadInputError(str(error)) from error


def class_names():
    """The display names by slug. With a list that cannot be read, only the fixed one, and why."""
    try:
        classes = failure_classes.approved_classes()
    except failure_classes.FailureClassesError as error:
        return ClassNames(failure_classes.display_names({}), str(error))

    return ClassNames(failure_classes.display_names(classes), None)

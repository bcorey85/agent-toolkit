"""The change-note fields and sections shared by landing checks and the weekly toolkit brief."""

import json
import re
from typing import NamedTuple

RESULT_SECTION_PATTERN = re.compile(r"^## Result\s*\n(.*?)(?=^## |\Z)", re.MULTILINE | re.DOTALL)
CHANGE_SECTION_PATTERN = re.compile(r"^## Change\s*\n(.*?)(?=^## |\Z)", re.MULTILINE | re.DOTALL)


class ChangeNote(NamedTuple):
    meta: dict
    result: str
    change: str


EMPTY_NOTE = ChangeNote({}, "", "")


class DuplicateChangeNoteFieldError(ValueError):
    """A strict change-note read found a repeated frontmatter key."""


def parse_change_note(text, *, reject_duplicate_fields=False):
    """Return a note's frontmatter, Result and Change; optionally reject repeated frontmatter keys
    even when a value failed to parse."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return EMPTY_NOTE
    meta = {}
    seen = set()
    body_start = None
    for index in range(1, len(lines)):
        if lines[index].strip() == "---":
            body_start = index + 1
            break
        if ":" not in lines[index]:
            continue
        key, raw_value = lines[index].split(":", 1)
        key = key.strip()
        if reject_duplicate_fields:
            if key in seen:
                raise DuplicateChangeNoteFieldError(f"line {index + 1}: repeated {key!r} field")
            seen.add(key)
        try:
            meta[key] = json.loads(raw_value.strip())
        except ValueError:
            continue
    if body_start is None:
        return EMPTY_NOTE
    body = "\n".join(lines[body_start:])
    result_match = RESULT_SECTION_PATTERN.search(body)
    change_match = CHANGE_SECTION_PATTERN.search(body)
    return ChangeNote(
        meta,
        result_match.group(1).strip() if result_match else "",
        change_match.group(1).strip() if change_match else "",
    )

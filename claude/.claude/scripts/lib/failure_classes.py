"""failure_classes.py: the one reader and writer of the approved failure classes, <agent-evals>/failure-classes.json."""

import json
from typing import NamedTuple

import script_utils

LIST_FILE_NAME = "failure-classes.json"
NO_CLASS_FITS = "no-class-fits"
NO_CLASS_FITS_NAME = "No class fits"
UNCLASSED = "unclassed"


class FailureClassesError(Exception):
    """The list cannot be read, or a name cannot be a class; the message says why."""


class ApprovedClass(NamedTuple):
    slug: str
    is_new: bool


def list_path():
    return script_utils.agent_evals_dir() / LIST_FILE_NAME


def is_class_entry(entry):
    if not isinstance(entry, dict):
        return False

    slug = entry.get("slug")
    name = entry.get("name")
    if not isinstance(slug, str) or not isinstance(name, str):
        return False
    return bool(slug.strip() and name.strip()) and slug != NO_CLASS_FITS


def approved_classes():
    """{slug: name} of the approved classes, in file order."""
    path = list_path()
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError as error:
        pull = f"git -C {script_utils.agent_evals_dir()} pull"
        raise FailureClassesError(f"{path} is missing: pull agent-evals ({pull})") from error
    except (OSError, UnicodeDecodeError) as error:
        raise FailureClassesError(f"could not read {path}: {error}") from error

    try:
        entries = json.loads(text)
    except ValueError as error:
        raise FailureClassesError(f"{path} is not JSON: {error}") from error

    if not isinstance(entries, list) or not all(is_class_entry(entry) for entry in entries):
        raise FailureClassesError(f'{path} is not a list of {{"slug", "name"}} classes')
    return {entry["slug"]: entry["name"] for entry in entries}


def display_names(classes):
    return {**classes, NO_CLASS_FITS: NO_CLASS_FITS_NAME}


def approved_slug(classes, name):
    """The slug of the approved class that `name` names, else None."""
    wanted = script_utils.slugify(name)
    for slug, approved_name in classes.items():
        if wanted in (slug, script_utils.slugify(approved_name)):
            return slug
    return None


def add_class(name):
    """Adds `name` to the list unless a class already has it. Raises OSError when the list cannot be written."""
    classes = approved_classes()
    existing = approved_slug(classes, name)
    if existing is not None:
        return ApprovedClass(existing, is_new=False)

    slug = script_utils.slugify(name)
    if slug in ("", NO_CLASS_FITS, UNCLASSED):
        raise FailureClassesError(f"{name!r} cannot name a class")

    classes[slug] = name
    entries = [{"slug": key, "name": value} for key, value in classes.items()]
    # One object per line: the file is reviewed and committed by hand.
    body = ",\n".join(f"  {json.dumps(entry, ensure_ascii=False)}" for entry in entries)
    script_utils.write_text_atomically(list_path(), f"[\n{body}\n]\n")
    return ApprovedClass(slug, is_new=True)

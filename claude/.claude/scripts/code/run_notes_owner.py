"""Which /code run owns <run folder>/run-notes.txt.

A run's id lives in start.json ("run_id"); phase_start.py stamps the notes with it in run-notes.id. Notes whose stamp
differs from the start record's id, or that have no stamp, belong to an earlier run and are never read as this run's.
"""

import json
import pathlib

import script_utils
import stop_file_names

START_FILE = "start.json"
NOTES_ID_FILE = "run-notes.id"


def stamp_notes(run_folder, run_id):
    script_utils.write_text_atomically(pathlib.Path(run_folder) / NOTES_ID_FILE, run_id + "\n")


def start_run_id(run_folder):
    """The run id in start.json; None when the file is missing, unreadable, not an object, or carries no id."""
    start_file = pathlib.Path(run_folder) / START_FILE
    try:
        record = json.loads(start_file.read_text())
    except (OSError, ValueError):
        return None
    if not isinstance(record, dict):
        return None
    run_id = record.get("run_id")
    if not isinstance(run_id, str) or not run_id:
        return None
    return run_id


def notes_run_id(run_folder):
    """The run id stamped on the notes; None when there is no stamp or it is empty."""
    id_file = pathlib.Path(run_folder) / NOTES_ID_FILE
    try:
        stamped = id_file.read_text().strip()
    except OSError:
        return None
    return stamped or None


def notes_belong_to_run(run_folder):
    start_id = start_run_id(run_folder)
    notes_id = notes_run_id(run_folder)
    if start_id is None or notes_id is None:
        return False
    return start_id == notes_id


def owned_notes_path(run_folder):
    """The run's notes file when it exists and belongs to the run in start.json; else None."""
    notes_path = pathlib.Path(run_folder) / stop_file_names.RUN_NOTES_FILE
    if not notes_path.is_file():
        return None
    if not notes_belong_to_run(run_folder):
        return None
    return notes_path

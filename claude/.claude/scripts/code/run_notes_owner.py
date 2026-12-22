"""Which /code run owns <run folder>/run-notes.txt.

A run's id lives in start.json ("run_id"); phase_start.py stamps the notes with it in run-notes.id. Notes whose stamp
differs from the start record's id, or that have no stamp, belong to an earlier run: phase_start.py moves them aside.
"""

import pathlib

import script_utils

START_FILE = "start.json"
NOTES_ID_FILE = "run-notes.id"


def stamp_notes(run_folder, run_id):
    script_utils.write_text_atomically(pathlib.Path(run_folder) / NOTES_ID_FILE, run_id + "\n")


def notes_run_id(run_folder):
    """The run id stamped on the notes; None when there is no stamp or it is empty."""
    id_file = pathlib.Path(run_folder) / NOTES_ID_FILE
    try:
        stamped = id_file.read_text().strip()
    except OSError:
        return None
    return stamped or None

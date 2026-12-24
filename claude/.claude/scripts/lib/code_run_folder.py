"""code_run_folder.py: locates a repo's /code run folder (<git dir>/code-phase), reads its phase binding and renews its
review run id."""

import sys
import uuid

import code_run_names
import script_utils


def phase_dir_or_none(repo):
    """<git dir>/code-phase, which stays right in a linked worktree, where .git is a file; None when git cannot say."""
    return script_utils.git_path(repo, code_run_names.RUN_FOLDER_NAME)


def phase_binding(repo, report_torn=True):
    """The run folder's phase.json (plan, phase, base), empty when there is none."""
    folder = phase_dir_or_none(repo)
    if folder is None:
        return {}
    return script_utils.read_json_object(folder / code_run_names.PHASE_BINDING_FILE, report_torn=report_torn) or {}


def phase_dir(repo, caller="code_run_folder"):
    folder = phase_dir_or_none(repo)
    if folder is None:
        sys.exit(f"{caller}: {repo} is not inside a git checkout")
    return folder


def renew_review_run_id(repo):
    """Mark the start of a new /review or /close-branch run. Rulings recorded before it are no longer confirmed, unless
    the run folder holds a start.json from /code: phase_rulings.py then uses that file's run id."""
    folder = phase_dir(repo)
    folder.mkdir(parents=True, exist_ok=True)
    script_utils.write_text_atomically(folder / code_run_names.REVIEW_RUN_ID_FILE, uuid.uuid4().hex + "\n")

"""Test helpers: a throwaway git work tree, and a passing targeted check planted in it."""

import pathlib
import subprocess
import sys
import tempfile

import toolkit_paths

sys.path.insert(0, str(toolkit_paths.LIB_DIR))
import full_check_receipt


def make_repo(test, files=None):
    """A git work tree in a temp dir (deleted when `test` ends) holding `files` ({name: text}); returns its path."""
    tmp = tempfile.TemporaryDirectory()
    test.addCleanup(tmp.cleanup)
    subprocess.run(["git", "init", "-q", tmp.name], check=True)
    for name, text in {"app.py": "x = 1\n", **(files or {})}.items():
        pathlib.Path(tmp.name, name).write_text(text)
    return tmp.name


def plant_targeted_check(repo, log, base="HEAD", plan=None, phase=None):
    """Write one passing targeted check of the tree as it stands into the repo's targeted evidence."""
    base = subprocess.check_output(["git", "-C", str(repo), "rev-parse", base], text=True).strip()
    run_id = full_check_receipt.start_targeted_evidence(repo, base, plan, phase)
    pathlib.Path(log).write_text("passed\n")
    tree = full_check_receipt.current_fingerprint(repo, log)
    full_check_receipt.write_targeted_evidence(repo, run_id, log, tree, base, plan, phase, tested=True)

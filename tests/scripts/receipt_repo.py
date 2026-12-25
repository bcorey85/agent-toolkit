"""Test helpers: a throwaway git work tree, and full-check receipts planted in it through the receipt module."""

import pathlib
import subprocess
import sys
import tempfile

import toolkit_paths

sys.path.insert(0, str(toolkit_paths.LIB_DIR))
import check_scan
import check_scope
import full_check_receipt

NO_RECEIPT_REASON = "No valid full-check receipt exists"


def make_repo(test, files=None):
    """A git work tree in a temp dir (deleted when `test` ends) holding `files` ({name: text}); returns its path."""
    tmp = tempfile.TemporaryDirectory()
    test.addCleanup(tmp.cleanup)
    subprocess.run(["git", "init", "-q", tmp.name], check=True)
    for name, text in {"app.py": "x = 1\n", **(files or {})}.items():
        pathlib.Path(tmp.name, name).write_text(text)
    return tmp.name


def plant_receipt(repo, result="passed", satisfied=True, finish=True, steps=("npm test",)):
    """Write one full check run into the repo's receipts for the tree as it stands now."""
    run_id = full_check_receipt.write_started_row(repo, steps[0], " && ".join(steps))
    for index, step in enumerate(steps):
        full_check_receipt.write_step_row(repo, run_id, index, step, True, "whole")
    if finish:
        tree = full_check_receipt.current_fingerprint(repo)
        full_check_receipt.write_finished_row(repo, run_id, result, 0, False, False, satisfied, tree, "")
    return run_id


def write_step_rows(repo, run_id, check_command):
    """One receipt row per && step of the command, with whether it runs tests and its check scope."""
    for index, (step, scope) in enumerate(check_scan.and_step_scopes(check_command, pathlib.Path(repo))):
        full_check_receipt.write_step_row(repo, run_id, index, step, check_scope.runs_tests(step), scope)


def plant_targeted_check(repo, log, base="HEAD", plan=None, phase=None):
    """Write one passing targeted check of the tree as it stands into the repo's targeted evidence."""
    base = subprocess.check_output(["git", "-C", str(repo), "rev-parse", base], text=True).strip()
    run_id = full_check_receipt.start_targeted_evidence(repo, base, plan, phase)
    pathlib.Path(log).write_text("passed\n")
    tree = full_check_receipt.current_fingerprint(repo, log)
    full_check_receipt.write_targeted_evidence(repo, run_id, log, tree, base, plan, phase, tested=True)


def plant_skipped_run(repo, skipped_by=""):
    """Write one run the caller, or with `skipped_by="setting"` the setting, turned off."""
    run_id = full_check_receipt.write_started_row(repo, None, None)
    tree = full_check_receipt.current_fingerprint(repo)
    result = "not run (skipped)"
    full_check_receipt.write_finished_row(repo, run_id, result, 0, False, False, True, tree, "", True, skipped_by)

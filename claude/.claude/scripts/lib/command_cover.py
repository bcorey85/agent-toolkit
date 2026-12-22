"""Which one `manage.py test` run can prove several listed commands, and what a finished run proved. The run holds every
label each command names, so Django loads each as it would alone and runs a test once. Anything unclear runs as
written."""

import command_targets
import test_run_output

# What Django loads for a command with no label.
_EVERYTHING = "."


def shared_runs(commands, repo):
    """{command: the command whose run it can stand on}, for each command that need not run as written. That command
    is one of `commands`, or one built to hold the labels of every command standing on it."""
    groups = {}
    for command in commands:
        run = command_targets.read_django_run(command, repo)
        # With no label, discovery starts at the folder the command runs in, so elsewhere it stays on its own.
        if not run or (not run.labels and run.run_folder != run.project_folder):
            continue
        setup = (run.run_folder, run.project_folder, run.prefix, run.options)
        groups.setdefault(setup, {})[command] = run

    shared = {}
    for members in groups.values():
        merged = _merged_command(members, repo) if len(members) > 1 else None
        if merged:
            shared.update({command: merged for command in members if command != merged})
    return shared


def labels_that_ran(run_command, repo, output):
    """The labels of the run that had at least one test in its output."""
    ids = test_run_output.ran_test_ids(output)
    return [label for label in _labels(command_targets.read_django_run(run_command, repo)) if _holds_any(label, ids)]


def ran_any_of(command, repo, ran_labels):
    """Whether a run whose `ran_labels` had tests ran a test the command would run."""
    return any(label in ran_labels for label in _labels(command_targets.read_django_run(command, repo)))


def _labels(run):
    return run.labels or (_EVERYTHING,)


def _holds_any(label, ids):
    if label == _EVERYTHING:
        return bool(ids)
    return any(test_id == label or test_id.startswith(f"{label}.") for test_id in ids)


def _merged_command(members, repo):
    """The command that runs every label of `members`, or None when it cannot be built."""
    labels = tuple(dict.fromkeys(label for run in members.values() for label in _labels(run)))
    for command, run in members.items():
        if set(_labels(run)) == set(labels):
            return command

    first_command, first_run = next((command, run) for command, run in members.items() if run.labels)
    merged = command_targets.with_django_labels(first_command, repo, labels)
    built = command_targets.read_django_run(merged, repo) if merged else None
    return merged if built == first_run._replace(labels=labels) else None

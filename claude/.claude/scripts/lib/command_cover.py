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
        # A run at verbosity 0 or 1 names no test, so it could prove nothing.
        if command_targets.django_verbosity(run.options) in ("0", "1"):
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
    """The labels of the run that loaded at least one test its output names."""
    ids = test_run_output.ran_test_ids(output)
    labels = _labels(command_targets.read_django_run(run_command, repo))
    return [label for label in labels if _loaded_a_test(label, labels, ids)]


def ran_any_of(command, repo, ran_labels):
    """Whether a run whose `ran_labels` had tests ran a test the command would run."""
    return any(label in ran_labels for label in _labels(command_targets.read_django_run(command, repo)))


def _labels(run):
    return run.labels or (_EVERYTHING,)


def _loaded_a_test(label, labels, ids):
    """Whether the label itself loaded a test: a test under it may be there only because a narrower label of the run
    named it, since discovery skips a folder that is no package."""
    others = [other for other in labels if other != label]
    if label == _EVERYTHING:
        # A label whose ids read otherwise may have loaded any of the tests that look unclaimed.
        every_other_loaded = all(any(_is_under(test_id, other) for test_id in ids) for other in others)
        return every_other_loaded and any(not _is_under_any(test_id, others) for test_id in ids)

    narrower = [other for other in others if _is_under(other, label)]
    under = [test_id for test_id in ids if _is_under(test_id, label)]
    return any(_loads_with(label, test_id) or not _is_under_any(test_id, narrower) for test_id in under)


def _loads_with(label, test_id):
    """Whether loading the label's own module or class loads the test: at most a class and a method follow it."""
    return test_id.removeprefix(label).count(".") <= 2


def _is_under(name, label):
    return name == label or name.startswith(f"{label}.")


def _is_under_any(name, labels):
    return any(_is_under(name, label) for label in labels)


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

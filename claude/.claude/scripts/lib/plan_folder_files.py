"""The files of a plan folder: the plan-file name grammar, and the files that grammar does not name."""

import re

PLAN_FILE_PATTERN = re.compile(
    r"^(?:00-ticket|01-questions|01-leak-check|02-research|03-decisions|04-exploration|breakdown(?:-notes)?|05-plan-review-r[0-9]+"
    r"|plan-review-round[0-9]+|plan|spec|acceptance-criteria|(?:(?:spec|plan)-)?review-shard-[A-Za-z]+"
    r"|[0-9]+-(?:backend|frontend)-plan|review-round[0-9]+-shard-[A-Za-z]+)\.md$"
)
PRIOR_WORK_FILE = "prior-work.md"


def is_plan_file(name, *, closing=False):
    return bool(PLAN_FILE_PATTERN.match(name)) or (closing and name == PRIOR_WORK_FILE)


def extra_files(task_dir):
    """The sorted names of the top-level files and symlinks of `task_dir` that a close does not name as plan files."""
    return sorted(
        path.name
        for path in task_dir.iterdir()
        if (path.is_symlink() or not path.is_dir()) and not is_plan_file(path.name, closing=True)
    )

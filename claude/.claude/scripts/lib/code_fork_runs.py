"""code_fork_runs.py: whether a Skill call starts /code, and the plan its arguments name. Standard library only."""

import os

CODE_SKILLS = frozenset({"code", "claude:code"})
RESUME_WORD = "resume"
PLAN_SUFFIX = ".md"


def is_code_skill(skill):
    """True when a Skill call's `skill` value names the code skill, plain or namespaced."""
    return isinstance(skill, str) and skill in CODE_SKILLS


def first_operand(words):
    """The first word after the `+` words and one `resume`, or None."""
    resume = False
    for word in words:
        if word.startswith("+"):
            continue
        if word == RESUME_WORD and not resume:
            resume = True
            continue
        return word
    return None


def plan_operand(operand):
    """The operand without its trailing dots when it names a plan file, else None."""
    stripped = operand.rstrip(".")
    if stripped.endswith(PLAN_SUFFIX):
        return stripped
    return None


def parse_launch_args(args, cwd):
    """The real path of the plan that the first operand of a code Skill call names, or None."""
    if not isinstance(args, str):
        return None
    words = args.split()
    operand = first_operand(words)
    if operand is None:
        return None
    plan_word = plan_operand(operand)
    if plan_word is None:
        return None

    expanded = os.path.expanduser(plan_word)
    if not os.path.isabs(expanded):
        if not isinstance(cwd, str) or not cwd:
            return None
        expanded = os.path.join(cwd, expanded)
    return os.path.realpath(expanded)

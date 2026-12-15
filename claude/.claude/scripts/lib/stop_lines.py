"""The lines of a /code stop that other scripts read: `To go on:` and `Repeat stop:`. No imports: the Write gate loads
this module on every code-fork stop.md Write, so it must stay free of anything slow."""

GO_ON_PREFIX = "To go on:"
REPEAT_STOP_PREFIX = "Repeat stop:"


def go_on_line(text):
    """The first `To go on:` line of a stop, or None for a finished run."""
    for line in text.splitlines():
        if line.startswith(GO_ON_PREFIX):
            return line
    return None


def same_go_on(first, second):
    """True when both `To go on:` lines exist and read the same once whitespace runs are collapsed."""
    if first is None or second is None:
        return False
    return " ".join(first.split()) == " ".join(second.split())


def repeat_stop_line(text):
    """The step named after `Repeat stop:` on its own line, or None when no such line has text after the prefix."""
    for line in text.splitlines():
        if not line.startswith(REPEAT_STOP_PREFIX):
            continue
        step = line[len(REPEAT_STOP_PREFIX) :].strip()
        if step:
            return step
    return None

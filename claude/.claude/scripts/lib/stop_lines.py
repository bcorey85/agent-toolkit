"""The line of a /code stop that other scripts read: `To go on:`. Imports nothing."""

GO_ON_PREFIX = "To go on:"


def go_on_line(text):
    """The first `To go on:` line of a stop, or None for a finished run."""
    for line in text.splitlines():
        if line.startswith(GO_ON_PREFIX):
            return line
    return None

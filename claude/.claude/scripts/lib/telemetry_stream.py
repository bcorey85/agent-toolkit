"""Python access to the streams defined by append-jsonl-row."""

import json
import pathlib
import subprocess
import sys

APPEND_ROW = pathlib.Path(__file__).resolve().parent.parent / "telemetry" / "append-jsonl-row"


class NoLocalPathError(OSError):
    """The writer has no local file for this stream."""


def local_path(row_type, *, cwd=None):
    """Resolve relative overrides in the writer's working directory (by default the caller's)."""
    done = subprocess.run(["bash", str(APPEND_ROW), "--local-path", row_type], cwd=cwd, capture_output=True, text=True)
    if done.returncode != 0:
        raise NoLocalPathError(done.stderr.strip() or f"no local file for {row_type}")
    path = pathlib.Path(done.stdout.strip())
    return cwd / path if cwd is not None else path


def append_row(row_type, row, *, cwd=None, strict=False, timeout=None):
    argv = ["bash", str(APPEND_ROW), "--strict"] if strict else [str(APPEND_ROW)]
    return subprocess.run(
        [*argv, row_type], input=json.dumps(row), cwd=cwd, capture_output=True, text=True, timeout=timeout
    )


def append_strict(root, row_type, row):
    """Forward the writer's diagnostics and return a failure reason or None."""
    done = append_row(row_type, row, cwd=root, strict=True)
    if done.stderr:
        sys.stderr.write(done.stderr)
    if done.returncode == 0:
        return None
    return done.stderr.strip() or f"append-jsonl-row exited {done.returncode}"

"""The hand-back gate's state file, kept in the repo's git dir, and the session pointer to it.

With a session id, `set` also writes a pointer to its gate file, so the hand-back hook finds it from any cwd. One
pointer per session, the last `set` wins: a stale pointer (a run that died before `clear`, or a second concurrent run
in the same session) gates every later coder hand-back of that session with that gate until `clear` or the gate's age
limit."""

import json
import os
import pathlib
import sys

import script_utils

CODER_GATE_FILE = "coder-gate.json"
# The folder under the home's .claude that holds one pointer file per session: the gate file its `set` wrote.
SESSION_POINTER_DIR = ".claude/coder-gate-sessions"
# The stored gate key that says the commands are derived from the phase at each run.
DERIVED_KEY = "derivedFromPhase"


class PhaseBindingError(Exception):
    """phase.json names no phase the commands can be derived from, so the gate denies."""


def gate_path(cwd):
    return script_utils.git_path(cwd, CODER_GATE_FILE)


def session_pointer_dir():
    # Read at call time: the tests patch HOME.
    return pathlib.Path.home() / SESSION_POINTER_DIR


def session_pointer_path(session_id):
    return script_utils.session_state_path(session_pointer_dir(), session_id)


def write_session_pointer(session_id, gate_file):
    # No session id, no pointer: the hook then uses the cwd's gate.
    pointer = {"gateFile": str(pathlib.Path(gate_file).resolve())}
    script_utils.write_session_state(session_pointer_dir(), session_id, pointer)


def read_session_pointer(session_id):
    # Return the path even after clear: a missing target must not fall back to a different checkout's gate.
    # Fail-open: a pointer that cannot be read is reported on stderr and the cwd's gate is used, as with no pointer.
    pointer = script_utils.read_session_state(
        session_pointer_dir(), session_id, "coder-gate: unreadable session pointer"
    )
    if pointer is None:
        return None
    if not isinstance(pointer.get("gateFile"), str):
        print(f"coder-gate: session pointer {session_pointer_path(session_id)} has no gateFile", file=sys.stderr)
        return None
    return pathlib.Path(pointer["gateFile"])


def read_gate(gate_file):
    # Only a missing gate is a pass, including when clear raced the reader. Corrupt state must still block.
    if gate_file is None:
        return None
    try:
        gate = json.loads(gate_file.read_text())
    except FileNotFoundError:
        return None
    if not isinstance(gate, dict):
        raise ValueError(f"{gate_file}: expected a gate object")
    return gate


def write_gate(gate_file, gate):
    script_utils.write_text_atomically(gate_file, json.dumps(gate, indent=1))


def store_gate(gate_file, gate):
    # A new gate, as apart from a rewrite after a run: it also moves this session's pointer to it.
    write_gate(gate_file, gate)
    write_session_pointer(os.environ.get("CLAUDE_CODE_SESSION_ID"), gate_file)


def delete_gate(gate_file):
    gate_file.unlink()
    gate_file.with_suffix(".lock").unlink(missing_ok=True)
    session_id = os.environ.get("CLAUDE_CODE_SESSION_ID")
    if read_session_pointer(session_id) == gate_file.resolve():
        session_pointer_path(session_id).unlink(missing_ok=True)

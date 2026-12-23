"""session_registry.py: the live Claude Code session registry and the config folders it sits in.

A live session has one `<pid>.json` row in the sessions folder (fields `name`, `sessionId`, `pid`).
`LiveRegistry.load()` snapshots the live rows once so callers can query by id, name or owner label without
re-scanning the folder; `row_for_name`, `row_for_session_id`, `live_row`, `session_display_name` and
`live_owner_label` are single-call helpers over it. The sessions and projects folders are under `$CLAUDE_CONFIG_DIR`
when it is set, else under the home config folder. Standard library and `process_group`, `script_utils` and
`transcript_lines` only (none imports any other toolkit module at load time)."""

import json
import os
import pathlib

import script_utils
import transcript_lines
from process_group import pid_is_alive

FILE_WRITE_TOOLS = frozenset({"Edit", "Write", "MultiEdit", "NotebookEdit"})


class SessionLookupError(Exception):
    """A session name or id that does not name exactly one live session, or a live session that cannot own a lane.
    The message says why; the refusals of `live_row` and of a session with no name list the live names."""


def non_empty_text(value):
    return value if isinstance(value, str) and value else None


def config_dir_override():
    """`$CLAUDE_CONFIG_DIR` as a path, or None when it is unset or empty."""
    config_dir = os.environ.get("CLAUDE_CONFIG_DIR")
    return pathlib.Path(config_dir) if config_dir else None


def sessions_dir():
    """The live-session registry folder: `$CLAUDE_CONFIG_DIR/sessions`, else `~/.claude/sessions`."""
    override = config_dir_override()
    return override / "sessions" if override is not None else pathlib.Path.home() / ".claude" / "sessions"


def config_dir():
    """The config folder: the one that holds the sessions folder."""
    return sessions_dir().parent


def projects_dir():
    """The transcript folder: `projects` in the config folder."""
    return config_dir() / "projects"


def session_transcripts(session_id):
    """Every `<session_id>.jsonl` transcript under any project folder, sorted by path."""
    return sorted(projects_dir().glob(f"*/{session_id}.jsonl"))


def session_subagents_dir(session_id):
    """The `subagents` folder of a session's transcripts (first match under any project), None when it has none."""
    return next(projects_dir().glob(f"*/{session_id}/subagents"), None)


def session_transcript(session_id):
    """First sorted `<session_id>.jsonl` under any project, or None."""
    if not non_empty_text(session_id):
        return None
    found = session_transcripts(session_id)
    return found[0] if found else None


def session_and_subagent_transcripts(session_id):
    """Main and subagent transcripts of `session_id`; empty when it has no main transcript."""
    transcript = session_transcript(session_id)
    if transcript is None:
        return []
    subagent_pattern = pathlib.Path(script_utils.subagent_transcript_path(str(transcript), "*"))
    return [transcript, *sorted(subagent_pattern.parent.glob(subagent_pattern.name))]


def live_session_rows():
    """Readable `<pid>.json` objects in `sessions_dir()` whose integer `pid` is alive."""
    rows = []
    for row_file in sorted(sessions_dir().glob("*.json")):
        try:
            row = json.loads(row_file.read_text())
        except (OSError, ValueError):
            continue
        if isinstance(row, dict) and script_utils.is_int(row.get("pid")) and pid_is_alive(row["pid"]):
            rows.append(row)
    return rows


def live_names(rows):
    """The sorted, distinct non-empty string names of `rows`."""
    return sorted({name for row in rows if (name := non_empty_text(row.get("name")))})


def live_names_text(rows):
    """The live names of `rows` joined by `, `, or `none`."""
    return ", ".join(live_names(rows)) or "none"


def holder_label(row):
    """Display label for a registry row: name, else sessionId, else `pid <n>`, else `unknown session`."""
    pid = row.get("pid")
    return row.get("name") or row.get("sessionId") or (f"pid {pid}" if pid is not None else "unknown session")


class LiveRegistry:
    """One snapshot of the live session rows in `sessions_dir()`, queried without re-scanning the folder."""

    def __init__(self, rows):
        self.rows = tuple(rows)

    @classmethod
    def load(cls):
        return cls(live_session_rows())

    def identified_rows(self):
        return [row for row in self.rows if non_empty_text(row.get("sessionId"))]

    def row_for_id(self, session_id):
        return next((row for row in self.rows if row.get("sessionId") == session_id), None)

    def rows_for_name(self, name):
        return [row for row in self.rows if row.get("name") == name]

    def display_name(self, session_id):
        for row in self.rows:
            if row.get("sessionId") == session_id and (name := non_empty_text(row.get("name"))):
                return name
        return None

    def owner_label(self, session_id):
        name = self.display_name(session_id)
        if name:
            return name
        return session_id if self.row_for_id(session_id) is not None else None

    def resolve_row(self, name_or_id):
        """The live row of `name_or_id`: exact session id first, else a name one session holds (several rows of one
        id are one session). Raises SessionLookupError for empty text, no match, or an ambiguous name."""
        rows = self.identified_rows()
        names_text = live_names_text(rows)
        if not name_or_id:
            raise SessionLookupError(f"a session name or id is needed; live sessions: {names_text}")
        id_row = next((row for row in rows if row["sessionId"] == name_or_id), None)
        if id_row is not None:
            return id_row
        named = [row for row in rows if row.get("name") == name_or_id]
        session_ids = sorted({row["sessionId"] for row in named})
        if len(session_ids) == 1:
            return named[0]
        if session_ids:
            raise SessionLookupError(
                f"{len(session_ids)} live sessions are named {name_or_id} "
                f"({', '.join(session_ids)}); give a session id; live sessions: {names_text}"
            )
        raise SessionLookupError(f"no live session has the name or id {name_or_id}; live sessions: {names_text}")


def identified_session_rows():
    return LiveRegistry.load().identified_rows()


def row_for_name(name):
    matches = LiveRegistry.load().rows_for_name(name)
    return matches[0] if matches else None


def row_for_session_id(session_id):
    return LiveRegistry.load().row_for_id(session_id)


def process_start_epoch(session_id):
    """Live process start of `session_id` in epoch seconds (`startedAt` is ms), or None."""
    row = row_for_session_id(session_id)
    if row is None:
        return None
    started_at = row.get("startedAt")
    if isinstance(started_at, bool) or not isinstance(started_at, (int, float)):
        return None
    return started_at / 1000


def live_row(name_or_id):
    return LiveRegistry.load().resolve_row(name_or_id)


def session_display_name(session_id):
    return LiveRegistry.load().display_name(session_id)


def live_owner_label(session_id):
    return LiveRegistry.load().owner_label(session_id)


def other_live_sessions_in(folder, own_session_id):
    """Live rows other than `own_session_id` whose `cwd` is `folder` or inside it, in registry order."""
    folder_path = pathlib.Path(folder).resolve()
    return [
        row
        for row in live_session_rows()
        if row.get("sessionId") != own_session_id
        and (cwd := non_empty_text(row.get("cwd")))
        and pathlib.Path(cwd).resolve().is_relative_to(folder_path)
    ]


def _record_edited_inside(record, folder_path):
    for block in script_utils.record_blocks(record, "tool_use"):
        if block.get("name") not in FILE_WRITE_TOOLS:
            continue
        tool_input = script_utils.block_input(block)
        target = tool_input.get("file_path") or tool_input.get("notebook_path")
        if isinstance(target, str) and pathlib.Path(target).resolve().is_relative_to(folder_path):
            return True
    return False


def edited_inside(session_id, folder):
    """True when the session or one of its subagents made an Edit, Write, MultiEdit or NotebookEdit call on a file
    inside `folder`. False for a session with no transcript or with no such call."""
    folder_path = pathlib.Path(folder).resolve()
    for transcript in session_and_subagent_transcripts(session_id):
        with transcript_lines.mapped_file(transcript) as mapped:
            for found in transcript_lines.records_forward(mapped, b'"tool_use"'):
                if _record_edited_inside(found.record, folder_path):
                    return True
    return False


def checkout_holder_refusal(repo, own_session_id, caller):
    """Refusal text when another live session holds `repo` (cwd inside `repo` and wrote a file inside it), else None."""
    if not own_session_id:
        return None
    in_checkout = other_live_sessions_in(repo, own_session_id)
    others = [row for row in in_checkout if edited_inside(row.get("sessionId"), repo)]
    if not others:
        return None
    holders = ", ".join(dict.fromkeys(holder_label(row) for row in others))
    return (
        f"{caller}: checkout {repo} is already held by live session {holders}. "
        "One live session per checkout: start work in a separate worktree, or close the other session first."
    )

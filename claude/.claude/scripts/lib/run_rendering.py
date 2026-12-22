"""run_rendering.py: the items of a hillclimb run (transcripts and stored results) rendered into pages, one transcript
at a time. A transcript prints only the rows near its anchors (`transcript_anchors`). A pass yields `(entry, rendering
or None)` and drops the rendering before it makes the next one; each consumer deletes its own name for it. A rendering
of None means the item's file or text is gone. A transcript last written before the run's window is not opened: it
renders as an empty text. Only new stored items depend on which files the transcripts name; existing items keep
their place even when later named. Standard library, `agy_transcripts`, `number_runs`, `page_groups`, `page_text`,
`read_run_store`, `reader_compaction`, `run_transcripts`, `session_registry`, `transcript_anchors` and
`transcript_pages`."""

import collections
import pathlib
from typing import NamedTuple

import agy_transcripts
import number_runs
import page_groups
import page_text
import read_run_store
import reader_compaction
import run_transcripts
import session_registry
import transcript_anchors
import transcript_pages

TRANSCRIPT = "transcript"
STORED = "stored result"
SAME_NAME_NOTE = "\n[same name in another project folder]\n"


class ItemSummary(NamedTuple):
    """What the caller of a page pass keeps of one rendering. `page_chars` holds the length of each
    page; `opened` is False for a transcript that was not read because it was last written before
    the window."""

    chars: int
    page_chars: tuple
    first_time: str | None
    last_time: str | None
    left_out: dict
    opened: bool


def summarize(run, entry, rendering):
    """The ItemSummary of a rendering; None for a rendering of None (gone)."""
    if rendering is None:
        return None
    opened = not (entry["kind"] == TRANSCRIPT and is_stale(run, entry))
    page_chars = tuple(len(body) for body in rendering.bodies())
    return ItemSummary(
        len(rendering.text),
        page_chars,
        rendering.first_time,
        rendering.last_time,
        {kind: list(found) for kind, found in rendering.left_out.items()},
        opened,
    )


def is_stale(run, entry):
    """Whether a transcript's file was last written before the run's window."""
    return run_transcripts.written_before(pathlib.Path(entry["path"]), run["since_epoch"])


def counts_as_transcript(summary):
    """Whether a transcript counts in `transcripts: N` and `read X of Y`: it has a page, or it is gone (no summary).
    One with no row in the window has nothing to read and is left out."""
    return summary is None or bool(summary.page_chars)


def transcript_entries(run):
    return [entry for entry in run["items"] if entry["kind"] == TRANSCRIPT]


def run_window(run):
    return page_text.Window(run["since_epoch"], run["until_epoch"])


def counted_transcripts(run, summaries):
    """The transcript entries of the run that count in `transcripts: N` and `read X of Y`."""
    return [entry for entry in transcript_entries(run) if counts_as_transcript(summaries.get(entry["item"]))]


def set_labels(run):
    """Name each transcript by its file name, or by its item id when two transcripts share the file name."""
    transcripts = transcript_entries(run)
    names = collections.Counter(pathlib.Path(entry["path"]).name for entry in transcripts)
    for entry in transcripts:
        name = pathlib.Path(entry["path"]).name
        entry["label"] = name if names[name] == 1 else entry["item"]


def entry_label(entry):
    """The name of an item as the reader types it."""
    if entry.get("label"):
        return entry["label"]
    if entry["kind"] == TRANSCRIPT:
        return pathlib.Path(entry["path"]).name
    return entry["item"]


def stored_reader(session):
    """A reader of the stored results of one session by file name, for the renderer. It looks the name up on the disk
    now, in every project folder of the session; each distinct text is returned, one after the other."""

    def read(name):
        texts = []
        for stored_path in run_transcripts.stored_file_paths(session, name):
            text = read_stored_text(stored_path)
            if text is not None and text not in texts:
                texts.append(text)
        if not texts:
            return None
        return SAME_NAME_NOTE.join(texts)

    return read


def read_stored_text(stored_path):
    """The text of a stored file; None when it cannot be read."""
    try:
        return pathlib.Path(stored_path).read_bytes().decode("utf-8", errors="surrogateescape")
    except OSError:
        return None


def render_transcript_entry(run, entry):
    """The Rendering of one transcript entry as the run's window reads it; an empty one when the file is stale; None
    when the file cannot be read."""
    if is_stale(run, entry):
        return page_text.plain_rendering("")
    window = run_window(run)
    try:
        transcript_path = pathlib.Path(entry["path"])
        status = transcript_path.stat()
        raw = transcript_path.read_bytes()
        saved = entry.get("shown")
        shown = _shown_rows(entry, status, raw, window)
    except OSError:
        return None
    if entry["shown"] != saved:
        read_run_store.save_shown(run["run_id"], entry["item"], entry["shown"])
    return transcript_pages.render_transcript(raw, window, stored_reader(entry["session"]), shown)


def _shown_rows(entry, status, raw, window):
    """The shown rows saved in the entry, scanned again and saved in it when the file's size or mtime changed."""
    file_key = [status.st_size, status.st_mtime_ns]
    saved = entry.get("shown")
    if saved and saved["file_key"] == file_key:
        return number_runs.numbers_of(saved["rows"])
    shown = transcript_anchors.shown_rows(pathlib.Path(entry["path"]), raw, window)
    entry["shown"] = {"file_key": file_key, "rows": number_runs.runs_of(shown)}
    return shown


def render_one(run, entry):
    """The Rendering of one item of any kind; None when its file or text is gone."""
    if entry["kind"] == TRANSCRIPT:
        return render_transcript_entry(run, entry)
    text = read_stored_text(entry["path"])
    return None if text is None else page_text.plain_rendering(text, undecodable=True)


def iter_items(run, entries, named=None):
    """Render in entry order.

    When supplied, `named` collects (session, name) pairs even from transcripts with no pages.
    """
    for entry in entries:
        rendering = render_one(run, entry)
        if named is not None and rendering is not None:
            named.update((entry["session"], name) for name in rendering.named_stored)
        yield entry, rendering
        del rendering


def new_stored_entries(run, named):
    """Yield unlisted stored files whose `(session, name)` pairs are absent from `named`."""
    known = {entry["item"] for entry in run["items"]}
    for stored in sorted(run["stored_files"], key=lambda found: found["path"]):
        item = f"stored:{stored['project']}/{stored['session']}/{stored['name']}"
        if (stored["session"], stored["name"]) in named or item in known:
            continue
        known.add(item)
        yield {"item": item, "kind": STORED, "session": stored["session"], "path": stored["path"], "agent_type": STORED}


def collect_new_items(run, entries, named):
    """Collect `named` stored refs across all `entries`, returning non-excluded entries that count as transcripts."""
    kept, excluded = reader_compaction.partition_new_entries(run, entries)
    for _entry, rendering in iter_items(run, excluded, named):
        del rendering
    new_items = []
    for entry, rendering in iter_items(run, kept, named):
        if counts_as_transcript(summarize(run, entry, rendering)):
            new_items.append(entry)
        del rendering
    return new_items


def settle(run, excluded=()):
    """Render the pages, add the unnamed stored files and give new items their group. `excluded` holds skipped new
    subagents whose stored-file references still count as named. Returns {item id: ItemSummary or None}; None is a
    gone item."""
    set_labels(run)
    named = set()
    summaries = {}
    for entry, rendering in iter_items(run, run["items"], named):
        summaries[entry["item"]] = summarize(run, entry, rendering)
        del rendering
    for _entry, rendering in iter_items(run, excluded, named):
        del rendering
    for entry in new_stored_entries(run, named):
        run["items"].append(entry)
        summaries[entry["item"]] = summarize(run, entry, render_one(run, entry))
    assign_groups(run, summaries)
    return summaries


def start_key(entry, summaries):
    """The sort key of an item in start order: its first row time, items with no row last."""
    summary = summaries.get(entry["item"])
    first_time = summary.first_time if summary else None
    return (first_time or "~", entry["item"])


def group_kind(entry):
    """The page_groups kind of an item: top-level, or subagent and stored."""
    if entry.get("top_level"):
        return page_groups.TOP_LEVEL_KIND
    return page_groups.OTHER_KIND


def assign_groups(run, summaries):
    """Give every page that no group holds a group (`page_groups.add_groups`): top-level transcripts in run order,
    then the rest in start order. Groups already in the run never change."""
    in_order = [entry for entry in run["items"] if group_kind(entry) != page_groups.OTHER_KIND]
    others = [entry for entry in run["items"] if group_kind(entry) == page_groups.OTHER_KIND]
    others.sort(key=lambda entry: start_key(entry, summaries))
    items = []
    for entry in in_order + others:
        summary = summaries.get(entry["item"])
        if summary is not None:
            kind = group_kind(entry)
            items.append(page_groups.ItemPages(entry["item"], kind, summary.page_chars))
    run["groups"] = page_groups.add_groups(run["groups"], items)


def item_groups(run):
    """{item id: [group names that hold a page of it]}, in group order."""
    found = collections.defaultdict(list)
    for name, ranges in run["groups"].items():
        for item, _first, _last in ranges:
            if name not in found[item]:
                found[item].append(name)
    return found


def item_id_of(transcript_file):
    """The item id of a transcript: `transcript:` and its path below the projects or agy brain folder. The prefix keeps
    an id from starting with `-`, so a command line reads it as a positional word."""
    path = pathlib.Path(transcript_file)
    projects = session_registry.projects_dir()
    if path.is_relative_to(projects):
        return f"{TRANSCRIPT}:{path.relative_to(projects).as_posix()}"
    brain = agy_transcripts.brain_dir()
    if path.is_relative_to(brain):
        return f"{TRANSCRIPT}:agy/{path.relative_to(brain).as_posix()}"
    return f"{TRANSCRIPT}:{path.relative_to(projects).as_posix()}"


def transcript_entry(transcript):
    """The run.json entry of a transcript file."""
    return {
        "item": item_id_of(transcript.path),
        "kind": TRANSCRIPT,
        "path": str(transcript.path),
        "session": transcript.session_id,
        "agent_type": page_text.escape_text(transcript.agent_type),
        "top_level": transcript.top_level,
    }


def new_transcript_entries(run, files):
    """The run.json entries of the transcripts of `files` that the run does not hold yet."""
    known = {entry["item"] for entry in run["items"]}
    return [
        transcript_entry(transcript) for transcript in files.transcripts if item_id_of(transcript.path) not in known
    ]


def apply_file_facts(run, files):
    """Set the run's stored files, bench count and other files from `files`."""
    run["stored_files"] = [
        {"session": stored.session_id, "project": stored.project, "name": stored.name, "path": str(stored.path)}
        for stored in files.stored
        if not run_transcripts.written_before(stored.path, run["since_epoch"])
    ]
    run["bench"] = {"count": files.bench_count, "bytes": files.bench_bytes}
    run["other_files"] = [[str(path), size] for path, size in files.other_files]


def add_discovered(run, files):
    """Add non-excluded new transcripts of `files` to the run, update file facts, and return excluded entries."""
    kept, excluded = reader_compaction.partition_new_entries(run, new_transcript_entries(run, files))
    run["items"].extend(kept)
    apply_file_facts(run, files)
    return excluded


def find_item(run, target):
    """The entry that `target` names: an item id, or the file name of one transcript. None when it names none; a file
    name that two transcripts share is a stop."""
    for entry in run["items"]:
        if entry["item"] == target:
            return entry
    named = [entry for entry in transcript_entries(run) if pathlib.Path(entry["path"]).name == target]
    if len(named) > 1:
        items = ", ".join(entry["item"] for entry in named)
        raise read_run_store.RunStoreError(f"{target} names {len(named)} transcripts; give one of: {items}")
    return named[0] if named else None


def require_item(run, target):
    """The entry that `target` names, or RunStoreError when the run holds no such transcript."""
    entry = find_item(run, target)
    if entry is None:
        raise read_run_store.RunStoreError(
            f"run {run['run_id']} has no transcript {target}; `list --run {run['run_id']}` names them"
        )
    return entry

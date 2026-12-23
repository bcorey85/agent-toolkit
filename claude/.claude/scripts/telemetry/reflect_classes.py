"""reflect_classes.py: the reflect_rows.py verbs about failure classes: counts, classes, classify and approve."""

import collections
import pathlib
import sys
from typing import NamedTuple

sys.path[:0] = [str(pathlib.Path(__file__).resolve().parent.parent / "lib")]
import failure_classes
import review_findings_file
import script_utils
import telemetry_stream
from reflect_store import (
    DECLINED,
    FINDING_KIND,
    FIXED,
    OPEN,
    RUN_KIND,
    SOURCE_REFLECT,
    SOURCE_USER,
    USER_CATCH_MARK,
    BadInputError,
    FailedError,
    class_names,
    class_of,
    read_stored_rows,
    required_classes,
    source_of,
    stored_classes,
)

CLASS_ROW_TYPE = "reflect_class"
COUNT_COLUMNS = ("class", "violations", "per run", FIXED, DECLINED, OPEN)
USER_COUNT_COLUMNS = ("class", "violations", FIXED, DECLINED, OPEN)
READY_COUNT = 2


class Notes(NamedTuple):
    """What the text rows hold about the classes of violations."""

    reasons: dict
    proposed: dict
    first_spellings: dict


class ClassReport(NamedTuple):
    """What the tables print beside their rows. `texts` is None unless each violation gets its own line."""

    classes: dict
    names: dict
    notes: Notes
    texts: dict | None


def read_notes():
    path = review_findings_file.finding_text_path()
    try:
        rows = script_utils.read_jsonl(path)
    except OSError as error:
        raise FailedError(f"could not read {path}: {error}") from error

    notes = Notes(reasons={}, proposed={}, first_spellings={})
    for row in rows:
        finding_id = row.get("finding_id")
        if not finding_id:
            continue

        reason = row.get("reason")
        if isinstance(reason, str):
            notes.reasons[finding_id] = reason
        name = row.get("proposed_class")
        if isinstance(name, str):
            notes.proposed[finding_id] = name
            notes.first_spellings.setdefault(failure_classes.slug_of(name), name)
    return notes


# ---- counts


def count_line(name, violations, counted_runs):
    """One table row. With counted_runs None it has no per-run column."""
    outcomes = [row.get("outcome") for row in violations]
    columns = [name, len(violations)]
    if counted_runs is not None:
        rate = f"{len(violations) / counted_runs:.2f}" if counted_runs else "-"
        columns.append(rate)
    columns += [outcomes.count(FIXED), outcomes.count(DECLINED), outcomes.count(OPEN)]
    return "\t".join(str(column) for column in columns)


def violation_line(row, report):
    finding_id = row.get("finding_id")
    text = report.texts.get(finding_id)
    # The first line is the pattern; the rest is detail.
    pattern = text.strip().splitlines()[0] if text else "-"
    columns = [
        finding_id,
        row.get("outcome"),
        row.get("repo"),
        f"{row.get('file')}:{row.get('line')}",
        pattern,
        f"reason: {report.notes.reasons.get(finding_id, 'not known')}",
    ]
    return "  " + "\t".join(str(column) for column in columns)


def print_table(header, violations, report, counted_runs=None):
    by_name = {}
    for row in violations:
        slug = class_of(row, report.classes)
        name = report.names.get(slug, slug)
        by_name.setdefault(name, []).append(row)

    print("\t".join(header))
    for name, rows_of_class in sorted(by_name.items(), key=lambda entry: (-len(entry[1]), entry[0])):
        print(count_line(name, rows_of_class, counted_runs))
        if report.texts is None:
            continue

        for row in rows_of_class:
            print(violation_line(row, report))
    print(count_line("total", violations, counted_runs))


def print_proposed(violations, classes, notes):
    """The proposed names of the violations no class fits; prints nothing when there are none."""
    pending = [row for row in violations if class_of(row, classes) == failure_classes.NO_CLASS_FITS]
    if not pending:
        return

    counts = collections.Counter()
    unnamed = 0
    for row in pending:
        name = notes.proposed.get(row.get("finding_id"))
        if name is None:
            unnamed += 1
            continue
        counts[failure_classes.slug_of(name)] += 1

    print()
    print("proposed classes (no class fits)")
    print("proposed name\tviolations")
    for slug, count in sorted(counts.items(), key=lambda entry: (-entry[1], notes.first_spellings[entry[0]])):
        line = f"{notes.first_spellings[slug]}\t{count}"
        if count >= READY_COUNT:
            line += "\tready for the user to decide"
        print(line)
    if unnamed:
        print(f"name not stored\t{unnamed}")


def run_counts(args):
    rows, skipped = read_stored_rows()
    runs = [row for row in rows if row.get("kind") == RUN_KIND]
    stopped_runs = sum(1 for row in runs if row.get("n_findings") is None)
    counted_runs = len(runs) - stopped_runs

    violations = review_findings_file.latest_findings(rows, FINDING_KIND)
    reflect_violations = [row for row in violations if source_of(row) == SOURCE_REFLECT]
    user_catches = [row for row in violations if source_of(row) == SOURCE_USER]

    texts = None
    if args.violations:
        text_path = review_findings_file.finding_text_path()
        try:
            texts = review_findings_file.stored_finding_texts(text_path)
        except OSError as error:
            raise FailedError(f"could not read {text_path}: {error}") from error

    names = class_names()
    report = ClassReport(classes=stored_classes(rows), names=names.by_slug, notes=read_notes(), texts=texts)

    print(f"counted runs: {counted_runs}")
    print(f"stopped early: {stopped_runs}")
    if names.problem:
        print(names.problem)
    print_table(COUNT_COLUMNS, reflect_violations, report, counted_runs)
    if user_catches:
        print()
        print(f"{USER_CATCH_MARK} (not in the runs or rate above)")
        print_table(USER_COUNT_COLUMNS, user_catches, report)
    print_proposed(violations, report.classes, report.notes)
    if skipped:
        print(f"skipped unreadable lines: {skipped}")
    return 0


# ---- the approved list


def run_classes(_args):
    approved = required_classes()
    rows, _skipped = read_stored_rows()
    violations = review_findings_file.latest_findings(rows, FINDING_KIND)
    notes = read_notes()

    for slug, name in failure_classes.display_names(approved).items():
        print(slug, name, sep="\t")
    print_proposed(violations, stored_classes(rows), notes)
    return 0


def append_class_row(finding_id, slug):
    row = {"finding_id": finding_id, "failure_class": slug}
    done = telemetry_stream.append_row(CLASS_ROW_TYPE, row, strict=True)
    if done.returncode != 0:
        raise FailedError(f"the class of {finding_id} was not logged: {done.stderr.strip()}")


def run_classify(args):
    approved = required_classes()
    if args.slug not in approved:
        raise BadInputError(f"{args.slug!r} is not an approved class: {', '.join(approved)}")

    rows, _skipped = read_stored_rows()
    logged = {row.get("finding_id") for row in review_findings_file.latest_findings(rows, FINDING_KIND)}
    unknown = [finding_id for finding_id in args.ids if finding_id not in logged]
    if unknown:
        raise BadInputError(f"not a logged violation: {', '.join(unknown)}")

    classes = stored_classes(rows)
    for finding_id in args.ids:
        if classes.get(finding_id) == args.slug:
            print(finding_id, "unchanged", sep="\t")
            continue

        append_class_row(finding_id, args.slug)
        classes[finding_id] = args.slug
        print(finding_id, approved[args.slug], sep="\t")
    return 0


def run_approve(args):
    """Moves the violations of a proposed name under an approved class. A rerun finishes an interrupted move."""
    rows, _skipped = read_stored_rows()
    classes = stored_classes(rows)
    notes = read_notes()

    wanted = failure_classes.slug_of(args.name)
    pending = []
    for row in review_findings_file.latest_findings(rows, FINDING_KIND):
        proposed = notes.proposed.get(row.get("finding_id"))
        if proposed is None or failure_classes.slug_of(proposed) != wanted:
            continue
        if class_of(row, classes) == failure_classes.NO_CLASS_FITS:
            pending.append(row["finding_id"])
    if not pending:
        none_found = f"no violation under {failure_classes.NO_CLASS_FITS} has the proposed name {args.name!r}"
        raise BadInputError(none_found)

    try:
        added = failure_classes.add_class(notes.first_spellings[wanted])
    except failure_classes.FailureClassesError as error:
        raise BadInputError(str(error)) from error
    except OSError as error:
        raise FailedError(f"could not write {failure_classes.list_path()}: {error}") from error

    if added.added:
        print(f"{failure_classes.list_path()} changed: commit it in agent-evals")
    for finding_id in pending:
        append_class_row(finding_id, added.slug)
    print(f"violations moved: {len(pending)}")
    return 0

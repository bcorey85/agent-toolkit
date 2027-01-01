#!/usr/bin/env python3
"""learning_log.py: private conceptual learning log with weekly digest and spaced-repetition scheduling.

Stores entries in ${XDG_DATA_HOME:-$HOME/.local/share}/cc-learning/log.jsonl (override via CC_LEARNING_LOG).
Schema omits repo/file/line/branch fields by design so work-machine logs hold concepts only.
"""

import argparse
import datetime
import json
import os
import pathlib
import secrets
import sys

sys.path[:0] = [str(pathlib.Path(__file__).resolve().parent.parent / "lib")]
import iso_time
import script_utils

DEFAULT_EASE = 2.5
MIN_EASE = 1.3
VALID_RATINGS = (1, 2, 3, 4)
REMEMBERED = 3
TAUGHT_SHOWN = 60
# A page asks a card this often, on about day 1, 2, 8 and 23; `quiz` goes on with it.
PAGE_RECALLS = 4


def log_path():
    override = os.environ.get("CC_LEARNING_LOG")
    if override:
        return pathlib.Path(override)
    xdg_data = os.environ.get("XDG_DATA_HOME")
    if xdg_data and pathlib.Path(xdg_data).is_absolute():
        base = pathlib.Path(xdg_data)
    else:
        base = pathlib.Path(os.environ.get("HOME", str(pathlib.Path.home()))) / ".local" / "share"
    return base / "cc-learning" / "log.jsonl"


def parse_iso_date(value):
    if len(value) != 10:
        raise argparse.ArgumentTypeError(f"invalid ISO date {value!r} (expected YYYY-MM-DD)")
    try:
        return iso_time.parse_iso_timestamp(value).date()
    except iso_time.IsoTimestampError as error:
        raise argparse.ArgumentTypeError(f"invalid ISO date {value!r} (expected YYYY-MM-DD)") from error


def today_date(override=None):
    return override if override is not None else datetime.date.today()


def read_entries(path):
    if not path.is_file():
        return []
    return [row for row in script_utils.read_jsonl(path) if isinstance(row, dict) and row.get("id")]


def write_entries(path, entries):
    text = "".join(json.dumps(entry, ensure_ascii=False) + "\n" for entry in entries)
    script_utils.write_text_atomically(path, text)


def initial_srs(entry_date):
    due = entry_date + datetime.timedelta(days=1)
    return {
        "reps": 0,
        "interval_days": 1,
        "ease": DEFAULT_EASE,
        "due": due.isoformat(),
        "last_reviewed": None,
    }


def apply_sm2(srs, rating, review_date):
    reps = int(srs.get("reps", 0))
    interval = int(srs.get("interval_days", 1))
    ease = float(srs.get("ease", DEFAULT_EASE))

    if rating == 1:
        reps = 0
        interval = 1
        ease = max(MIN_EASE, round(ease - 0.2, 2))
    elif rating == 2:
        reps += 1
        interval = 1 if reps == 1 else max(2, round(interval * 1.2))
        ease = max(MIN_EASE, round(ease - 0.15, 2))
    elif rating == 3:
        reps += 1
        if reps == 1:
            interval = 1
        elif reps == 2:
            interval = 6
        else:
            interval = max(1, round(interval * ease))
    elif rating == 4:
        reps += 1
        interval = 4 if reps == 1 else max(1, round(interval * ease * 1.3))
        ease = round(ease + 0.15, 2)
    else:
        raise ValueError(f"rating must be one of {VALID_RATINGS}, got {rating!r}")

    due = review_date + datetime.timedelta(days=interval)
    return {
        "reps": reps,
        "interval_days": interval,
        "ease": ease,
        "due": due.isoformat(),
        "last_reviewed": review_date.isoformat(),
    }


def due_entries(entries, as_of):
    cutoff = as_of.isoformat()
    due = [entry for entry in entries if str((entry.get("srs") or {}).get("due") or "") <= cutoff]
    due.sort(key=lambda e: (str((e.get("srs") or {}).get("due") or ""), str(e.get("date") or ""), str(e["id"])))
    return due


def cmd_add(args):
    topic = args.topic.strip()
    question = args.question.strip()
    answer = args.answer.strip()
    if not topic or not question or not answer:
        print("learning_log: --topic, --question, and --answer must be non-empty", file=sys.stderr)
        return 2

    path = log_path()
    entries = read_entries(path)
    norm_key = (topic.casefold(), question.casefold())
    for existing in entries:
        existing_key = (str(existing.get("topic") or "").casefold(), str(existing.get("question") or "").casefold())
        if existing_key == norm_key:
            print(f"duplicate id={existing['id']}")
            return 0

    entry_date = today_date(args.date)
    entry_id = secrets.token_hex(4)
    entry = {
        "id": entry_id,
        "date": entry_date.isoformat(),
        "topic": topic,
        "question": question,
        "answer": answer,
        "srs": initial_srs(entry_date),
    }
    script_utils.append_jsonl(path, entry)
    print(f"id={entry_id}")
    return 0


def cmd_digest(args):
    as_of = today_date(args.today)
    if args.days < 1:
        print("learning_log: --days must be >= 1", file=sys.stderr)
        return 2
    cutoff = (as_of - datetime.timedelta(days=args.days - 1)).isoformat()
    entries = read_entries(log_path())
    recent = [entry for entry in entries if cutoff <= str(entry.get("date") or "") <= as_of.isoformat()]
    due_count = len(due_entries(entries, as_of))

    print(f"# Learning digest ({cutoff} to {as_of.isoformat()})")
    print()
    if not recent:
        print(f"No questions logged in the last {args.days} day(s). Due for review: {due_count}.")
        return 0

    by_topic = {}
    for entry in recent:
        by_topic.setdefault(str(entry.get("topic") or "general"), []).append(entry)
    for topic in sorted(by_topic):
        print(f"## {topic}")
        for entry in by_topic[topic]:
            print(f"- **Q:** {entry['question']} ({entry['date']}, `{entry['id']}`)")
            print(f"  **A:** {entry['answer']}")
        print()
    print(f"Logged: {len(recent)} | Due for review: {due_count}")
    return 0


def cmd_due(args):
    as_of = today_date(args.today)
    due = due_entries(read_entries(log_path()), as_of)
    if args.limit is not None:
        due = due[: args.limit]
    if not due:
        print("due: none")
        return 0
    for entry in due:
        srs = entry.get("srs") or {}
        cols = [str(entry["id"]), str(srs.get("due") or ""), str(entry.get("topic") or ""), entry["question"]]
        print("\t".join(cols))
    return 0


def cmd_recall(args):
    """Take the card that waits longest and count it as remembered, so no other page asks it too."""
    as_of = today_date(args.today)
    path = log_path()
    entries = read_entries(path)
    due = [card for card in due_entries(entries, as_of) if int((card.get("srs") or {}).get("reps", 0)) < PAGE_RECALLS]
    if due:
        card = due[0]
        print(f"id={card['id']} first asked {card['date']}\nQ: {card['question']}\nA: {card['answer']}")
        _grade_entry(path, entries, card["id"], REMEMBERED, as_of)
    else:
        print("recall: none")
    print("Already taught:")
    for entry in entries[-TAUGHT_SHOWN:]:
        print(f"- {entry.get('topic')}: {entry['question']} ({entry['id']})")
    return 0


def _grade_entry(path, entries, entry_id, rating, as_of):
    for entry in entries:
        if entry.get("id") == entry_id:
            entry["srs"] = apply_sm2(entry.get("srs") or {}, rating, as_of)
            write_entries(path, entries)
            return entry
    return None


def cmd_grade(args):
    as_of = today_date(args.today)
    path = log_path()
    entries = read_entries(path)
    updated = _grade_entry(path, entries, args.id, args.rating, as_of)
    if updated is None:
        print(f"learning_log: unknown id {args.id!r}", file=sys.stderr)
        return 1
    srs = updated["srs"]
    print(f"{updated['id']}\tdue={srs['due']}\tinterval={srs['interval_days']}d\tease={srs['ease']}")
    return 0


def _prompt_rating():
    while True:
        try:
            raw = input("Rate [1=Again 2=Hard 3=Good 4=Easy q=Quit]: ").strip().lower()
        except EOFError:
            return None
        if raw == "q":
            return None
        if raw in {"1", "2", "3", "4"}:
            return int(raw)
        print("Enter 1, 2, 3, 4, or q.")


def cmd_quiz(args):
    as_of = today_date(args.today)
    path = log_path()
    entries = read_entries(path)
    due = due_entries(entries, as_of)
    if args.limit is not None:
        due = due[: args.limit]
    if not due:
        print("quiz: nothing due")
        return 0

    reviewed = 0
    for idx, card in enumerate(due, 1):
        print(f"\n[{idx}/{len(due)}] ({card.get('topic', 'general')}) {card['question']}")
        try:
            input("Press Enter to reveal answer...")
        except EOFError:
            break
        print(f"Answer: {card['answer']}")
        rating = _prompt_rating()
        if rating is None:
            break
        updated = _grade_entry(path, entries, card["id"], rating, as_of)
        srs = updated["srs"]
        print(f"Saved: next due {srs['due']} (interval {srs['interval_days']}d, ease {srs['ease']})")
        reviewed += 1

    print(f"\nReviewed {reviewed} of {len(due)} due card(s).")
    return 0


def _learning_log_parser():
    parser = argparse.ArgumentParser(prog="learning_log.py")
    sub = parser.add_subparsers(dest="command", required=True)

    p_add = sub.add_parser("add", help="record one answered conceptual question")
    p_add.add_argument("--topic", required=True)
    p_add.add_argument("--question", required=True)
    p_add.add_argument("--answer", required=True)
    p_add.add_argument("--date", type=parse_iso_date, default=None)
    p_add.set_defaults(func=cmd_add)

    p_digest = sub.add_parser("digest", help="print a weekly digest grouped by topic")
    p_digest.add_argument("--days", type=int, default=7)
    p_digest.add_argument("--today", type=parse_iso_date, default=None)
    p_digest.set_defaults(func=cmd_digest)

    p_due = sub.add_parser("due", help="list cards due for spaced-repetition review")
    p_due.add_argument("--limit", type=int, default=None)
    p_due.add_argument("--today", type=parse_iso_date, default=None)
    p_due.set_defaults(func=cmd_due)

    p_recall = sub.add_parser("recall", help="take one due card for a page, and list what was taught already")
    p_recall.add_argument("--today", type=parse_iso_date, default=None)
    p_recall.set_defaults(func=cmd_recall)

    p_grade = sub.add_parser("grade", help="apply a spaced-repetition rating (1-4) to a card by id")
    p_grade.add_argument("id")
    p_grade.add_argument("rating", type=int, choices=VALID_RATINGS)
    p_grade.add_argument("--today", type=parse_iso_date, default=None)
    p_grade.set_defaults(func=cmd_grade)

    p_quiz = sub.add_parser("quiz", help="run an interactive self-quiz over due cards")
    p_quiz.add_argument("--limit", type=int, default=None)
    p_quiz.add_argument("--today", type=parse_iso_date, default=None)
    p_quiz.set_defaults(func=cmd_quiz)

    return parser


def main(argv=None):
    args = _learning_log_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())

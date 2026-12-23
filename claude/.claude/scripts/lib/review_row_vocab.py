"""review_row_vocab.py: the allowed values of a review finding's level, rule_id and class, the lanes and scopes a
review loop takes, and the result words of its rows. Imports only review_scope_names, the owner of the scope words.
Owner of the review-row vocabulary. Import it; never list these values again.

  review_row_vocab.py check KEY=VALUE ...   exit 0 when every value is valid, else 1 with one stderr line per bad field
  review_row_vocab.py check-labels --finding SEVERITY RULE_ID CLASS ...   one --finding per row of one report;
                                            with none, prints `no findings` and exits 0
"""

import argparse
import pathlib
import re
import sys

from review_scope_names import SCOPE_ADDENDUM, SCOPE_BRANCH_EXIT, SCOPE_PHASE, SCOPE_STANDALONE

MUST_FIX = "must-fix"
SHOULD_FIX = "should-fix"
NIT = "nit"
LEVELS = (MUST_FIX, SHOULD_FIX, NIT)

FIX = "fix"
ASK = "ask"
ADVISORY = "advisory"
VALID_SEVERITIES = (FIX, ASK, ADVISORY)

FINDING_CLASSES = (
    "bug",
    "smell",
    "duplication",
    "complexity",
    "plan-drift",
    "test-gap",
    "weak-assertion",
    "security",
    "perf",
    "correctness",
    "docs",
    "other",
)

REVIEWER_DIR = pathlib.Path(__file__).resolve().parents[2] / "skills" / "_shared" / "reviewer"
RULE_GRADE = r"(M[1-9][0-9]*|S[1-9][0-9]*|N)"
RULE_LINE = re.compile(rf"^- (([a-z]+):{RULE_GRADE}) ", re.MULTILINE)
RULE_LEVELS = {"M": MUST_FIX, "S": SHOULD_FIX, "N": NIT}


def _rule_order(rule_id):
    grade = rule_id.partition(":")[2]
    letter_rank = list(RULE_LEVELS).index(grade[0])
    number = int(grade[1:] or 0)
    return letter_rank, number


def _read_defined_rules(reviewer_dir):
    """Every defined rule ID, grouped by its prefix, which need not be the name of the file that defines it."""
    packs = sorted(path for path in (reviewer_dir / "packs").iterdir() if path.suffix == ".md")
    found = {}
    for path in (reviewer_dir / "core.md", *packs):
        text = path.read_text(encoding="utf-8")
        for rule_id, source, _ in RULE_LINE.findall(text):
            found.setdefault(source, set()).add(rule_id)
    if not found:
        raise RuntimeError(f"no '- <source>:<M<n>|S<n>|N> text' rule line in {reviewer_dir}")
    return {source: sorted(rule_ids, key=_rule_order) for source, rule_ids in found.items()}


DEFINED_RULES = _read_defined_rules(REVIEWER_DIR)
RULE_SOURCES = tuple(DEFINED_RULES)
RULE_ID_PATTERN = "^(" + "|".join(RULE_SOURCES) + f"):{RULE_GRADE}$"
RULE_ID_FORM = "<source>:M<n>, <source>:S<n> or <source>:N"


def defined_rules(source):
    return DEFINED_RULES[source]


def defined_rule_level(rule_id):
    match = re.fullmatch(RULE_ID_PATTERN, rule_id) if isinstance(rule_id, str) else None
    if not match or rule_id not in defined_rules(match[1]):
        return None
    return RULE_LEVELS[match[2][0]]


LANES = ("eng-spec", "code", "verify", "stage", "test-audit", "none")

SCOPES = (SCOPE_PHASE, SCOPE_BRANCH_EXIT, SCOPE_ADDENDUM, SCOPE_STANDALONE)

RESULT_NEEDS_CHANGES = "NEEDS CHANGES"
RESULT_PASS_WITH_WARNINGS = "PASS WITH WARNINGS"
RESULT_PASS = "PASS"
RESULT_NOT_DISPATCHED = "NOT DISPATCHED"

LEVEL_KEY = "level"
RULE_ID_KEY = "rule_id"
CLASS_KEY = "class"
ENUM_FIELDS = {LEVEL_KEY: LEVELS, CLASS_KEY: FINDING_CLASSES}
CHECK_FAILED = 1


def field_problem(key, value):
    """A message naming the field and its allowed form when `value` is not valid for `key`, else None."""
    if key in ENUM_FIELDS:
        allowed = ENUM_FIELDS[key]
        if value in allowed:
            return None
        return f"{key} {value!r} is not one of {', '.join(allowed)}"
    if key == RULE_ID_KEY:
        if isinstance(value, str) and re.fullmatch(RULE_ID_PATTERN, value):
            return None
        sources = ", ".join(RULE_SOURCES)
        return f"{key} {value!r} is not of the form {RULE_ID_FORM}, with <source> one of {sources}"
    return f"{key} is not a field with a checked vocabulary ({LEVEL_KEY}, {RULE_ID_KEY}, {CLASS_KEY})"


def check_pairs(pairs):
    """The problem lines for the `key=value` words in `pairs`; a word with no `=` is its own problem."""
    problems = []
    for pair in pairs:
        key, separator, value = pair.partition("=")
        if not separator:
            problems.append(f"{pair!r} is not KEY=VALUE")
            continue
        problem = field_problem(key, value)
        if problem:
            problems.append(problem)
    return problems


def unknown_rule_problem(idx, rule_id):
    """Error text for an undefined rule_id, naming the pack's defined IDs or the valid sources."""
    source, sep, _ = rule_id.partition(":") if isinstance(rule_id, str) else ("", "", "")
    if sep and source in RULE_SOURCES:
        valid_rules = defined_rules(source)
        valid = ", ".join(valid_rules)
        return f"findings[{idx}].rule_id {rule_id!r} is not a defined {source} rule ID (valid: {valid})"
    sources = ", ".join(RULE_SOURCES)
    return f"findings[{idx}].rule_id {rule_id!r} is not a defined rule ID (sources: {sources})"


def graded_fields(idx, raw):
    """Check one finding against the published rules before routing it."""
    if raw["severity"] not in VALID_SEVERITIES:
        raise ValueError(f"findings[{idx}].severity {raw['severity']!r} not in {VALID_SEVERITIES}")
    for key in (LEVEL_KEY, CLASS_KEY):
        problem = field_problem(key, raw[key])
        if problem:
            raise ValueError(f"findings[{idx}].{problem}")
    rule_id = raw[RULE_ID_KEY]
    rule_level = defined_rule_level(rule_id)
    if rule_level is None:
        raise ValueError(unknown_rule_problem(idx, rule_id))
    if raw[LEVEL_KEY] != rule_level:
        raise ValueError(f"findings[{idx}].level must be {rule_level!r} for rule_id {rule_id!r}")
    if raw[CLASS_KEY] in ("test-gap", "weak-assertion") and not (rule_id.startswith("test:") or rule_id == "core:M2"):
        test_rule_ids = defined_rules("test")
        test_rules = ", ".join(test_rule_ids)
        raise ValueError(
            f"findings[{idx}]: use a test pack rule ({test_rules}) for {raw[CLASS_KEY]} or core:M2 for a "
            "mandatory check; classify a live source bug as the bug instead"
        )
    return {key: raw[key] for key in (LEVEL_KEY, RULE_ID_KEY, CLASS_KEY)}


ROUTE_LEVEL_ERROR = "Keep asks as ask; for other findings, use advisory for nits and fix for must-fix or should-fix."
NIT_LIMIT_ERROR = "return at most two nits, and none alongside a fix"


def _route_problems(indexed_findings, fixes_by):
    nit_counts = {}
    for index, finding in indexed_findings:
        author = finding["reviewer"]
        severity = finding["severity"]
        is_nit = finding[LEVEL_KEY] == NIT
        if severity != ASK and is_nit != (severity == ADVISORY):
            yield index, ROUTE_LEVEL_ERROR
        elif severity == ADVISORY and author:
            nit_counts[author] = nit_counts.get(author, 0) + 1
            if author in fixes_by or nit_counts[author] > 2:
                yield index, NIT_LIMIT_ERROR


def validate_routes(findings):
    fixes_by = {finding["reviewer"] for finding in findings if finding["severity"] == FIX}
    for index, problem in _route_problems(enumerate(findings), fixes_by):
        raise ValueError(f"{findings[index]['reviewer'] or 'reviewer'}: {problem}")
    for finding in findings:
        finding["reviewer"] = finding["reviewer"] or "reviewer"


def _check_one_finding(index, severity, rule_id, category):
    level = defined_rule_level(rule_id)
    if level is None:
        return None, unknown_rule_problem(index, rule_id)
    raw = {"severity": severity, "level": level, "rule_id": rule_id, "class": category}
    try:
        graded_fields(index, raw)
    except ValueError as error:
        return None, str(error)
    return {"reviewer": "reviewer", **raw}, None


def check_labels(words):
    """Check a single dispatch before the live loop merges, filters or reroutes its findings."""
    parser = argparse.ArgumentParser(prog="review_row_vocab.py check-labels")
    parser.add_argument(
        "--finding",
        nargs=3,
        action="append",
        default=[],
        metavar=("SEVERITY", "RULE_ID", "CLASS"),
        help="one per finding; CLASS: " + ", ".join(FINDING_CLASSES),
    )
    args = parser.parse_args(words)
    if not args.finding:
        print("no findings")
        return 0
    checked = []
    errors = []
    for index, (severity, rule_id, category) in enumerate(args.finding):
        finding, error = _check_one_finding(index, severity, rule_id, category)
        if error is not None:
            errors.append(error)
        else:
            checked.append((index, finding))
    fixes_by = {"reviewer" for severity, _, _ in args.finding if severity == FIX}
    errors.extend(f"findings[{index}]: {problem}" for index, problem in _route_problems(checked, fixes_by))
    if errors:
        print("\n".join(errors), file=sys.stderr)
        return CHECK_FAILED
    for _, finding in checked:
        print(finding["severity"], finding[LEVEL_KEY], finding[RULE_ID_KEY], finding[CLASS_KEY])
    return 0


def main(argv=None):
    words = sys.argv[1:] if argv is None else argv
    if words and words[0] == "check-labels":
        return check_labels(words[1:])
    if not words or words[0] != "check" or len(words) < 2:
        print("usage: review_row_vocab.py check KEY=VALUE ...", file=sys.stderr)
        return 2
    problems = check_pairs(words[1:])
    for problem in problems:
        print(problem, file=sys.stderr)
    return CHECK_FAILED if problems else 0


if __name__ == "__main__":
    sys.exit(main())

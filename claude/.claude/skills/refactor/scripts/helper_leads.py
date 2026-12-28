"""Ranked pairs a builder opens before a change is done (`refactor_flow.py helpers`), no model call.

Combines shape pairs, same-name matches, alike bodies and jscpd repeated blocks into one ranked list per new site,
keeping the strongest lead for each pair of places.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "scripts" / "lib"))
from typing import NamedTuple

import changed_lines
import sequence_similarity
import shape_clones
import source_paths

# A neighbour is worth opening only when close and not a tiny accessor.
MAX_LEADS = 30
MAX_LEAD_SITES = 8
LEAD_ALIKE_FLOOR = 0.8
LEAD_ALIKE_MIN_TOKENS = 30
LEAD_SAME_NAME_FLOOR = 0.5
# Names a framework or an object literal hands out: sharing one says nothing. An arrow under an Effect `try:` or
# `catch:` key is not a function of its own at all.
EFFECT_KEYS = ("try", "catch")
STOCK_NAMES = frozenset([*EFFECT_KEYS, "run", "main", "render", "setUp", "tearDown", "handler", "loader"])
ASSERT_PREFIXES = ("expect(", "await expect(", "assert", "self.assert")


class Lead(NamedTuple):
    rank: int  # lower is stronger
    new: object  # a FunctionShape, or a jscpd site, which has no name
    other: object
    why: str


def _file_lines(root_dir, path):
    return (Path(root_dir) / path).read_text(errors="replace").split("\n")


def lead_site(site):
    return f"{site.path}:{site.first_line} {getattr(site, 'name', '')}".rstrip()


def is_fixture(root_dir, function):
    lines = _file_lines(root_dir, function.path)
    for line in reversed(lines[: function.first_line - 1]):
        text = line.strip()
        if not text or text.startswith(("def ", "async def ", "class ")):
            return False
        if text.startswith("@") and "fixture" in text:
            return True
    return False


def is_lead_function(root_dir, function):
    """Not a test itself, whose body repeats by design (a helper or a fixture in a test file is not one), and not a
    quoted or computed object key, which is no name."""
    if function.name in EFFECT_KEYS or function.name[0] in "'\"`[":
        return False
    if not (function.name.startswith("test_") and source_paths.is_test_path(function.path)):
        return True
    return is_fixture(root_dir, function)


def body_similarity(first, second):
    return sequence_similarity.multiset_similarity(
        sequence_similarity.ngram_counts(first.tokens, shape_clones.NGRAM_SIZE),
        sequence_similarity.ngram_counts(second.tokens, shape_clones.NGRAM_SIZE),
    )


def same_body_lead(new, other):
    if new.name == other.name:
        return Lead(0, new, other, "same name and body")
    return Lead(1, new, other, "same body")


def pair_leads(changed_functions, functions):
    for pair in shape_clones.find_pairs(changed_functions, functions, tests_pair=True):
        if pair.distance:
            yield Lead(4, pair.changed, pair.other, f"{pair.distance} edit(s) apart")
        else:
            yield same_body_lead(pair.changed, pair.other)


def same_name_leads(added_functions, functions):
    by_name = {}
    for function in functions:
        by_name.setdefault(function.name, []).append(function)
    for added in added_functions:
        if added.name in STOCK_NAMES or added.name.startswith("__"):
            continue
        for other in by_name[added.name]:
            if shape_clones.same_place(added, other) or body_similarity(added, other) < LEAD_SAME_NAME_FLOOR:
                continue
            # Source code never reuses a test's helper.
            if source_paths.is_test_path(other.path) and not source_paths.is_test_path(added.path):
                continue
            if added.tokens == other.tokens:
                yield same_body_lead(added, other)
            else:
                yield Lead(2, added, other, "same name")


def alike_leads(added_functions, functions, added_keys):
    """Every existing function close to an added one, by shape score alone. A test helper is compared with tests and
    source, source code with source alone."""
    existing = shape_clones.existing_helpers(functions, added_keys)
    source = [function for function in existing if not source_paths.is_test_path(function.path)]
    for in_tests, catalog in ((False, source), (True, existing)):
        wanted = [
            function
            for function in added_functions
            if len(function.tokens) >= LEAD_ALIKE_MIN_TOKENS and source_paths.is_test_path(function.path) == in_tests
        ]
        if not wanted:
            continue
        index = shape_clones.ngram_index(catalog)
        for added in wanted:
            scores = index.scores(sequence_similarity.ngram_counts(added.tokens, shape_clones.NGRAM_SIZE))
            for other, score in zip(catalog, scores, strict=True):
                if score >= LEAD_ALIKE_FLOOR and not shape_clones.same_place(added, other):
                    yield Lead(5, added, other, f"{score:.2f} alike")


def is_mostly_asserts(root_dir, site):
    lines = _file_lines(root_dir, site.path)
    body = [line.strip() for line in lines[site.first_line - 1 : site.last_line] if line.strip()]
    asserts = sum(line.startswith(ASSERT_PREFIXES) for line in body)
    return asserts * 2 > len(body)


def is_inside(inner, outer):
    return inner.path == outer.path and outer.first_line <= inner.first_line and inner.last_line <= outer.last_line


def block_leads(blocks, changed, root_dir, function_leads):
    """Leads from jscpd's repeated blocks. Left out: a block of one test's asserts repeated in another, and a block
    that lies inside an already listed pair of functions."""
    for block in sorted(blocks, key=lambda block: block.sites[0].first_line - block.sites[0].last_line):
        first, second = block.sites
        if not changed_lines.range_touched(changed, first.path, first.first_line, first.last_line):
            first, second = second, first
        both_tests = source_paths.is_test_path(first.path) and source_paths.is_test_path(second.path)
        if both_tests and is_mostly_asserts(root_dir, first):
            continue
        if any(
            is_inside(one, lead.new) and is_inside(two, lead.other)
            for lead in function_leads
            for one, two in ((first, second), (second, first))
        ):
            continue
        lines = first.last_line - first.first_line + 1
        yield Lead(3, first, second, f"same block, {lines} lines")


def work_tree_leads(diff_files, untracked, root_dir, blocks):
    """(leads, notes): one Lead for each pair of places, the strongest first. None when git cannot list the files."""
    change = shape_clones.read_change(diff_files, untracked, root_dir)
    if change is None:
        return None
    functions, changed_functions, added_functions = (
        [function for function in found if is_lead_function(root_dir, function)]
        for found in (change.functions, change.changed, change.added)
    )
    added_keys = {shape_clones.function_key(function) for function in change.added}
    leads = [
        *pair_leads(changed_functions, functions),
        *same_name_leads(added_functions, functions),
        *alike_leads(added_functions, functions, added_keys),
    ]
    leads += block_leads(blocks, change.changed_lines, root_dir, leads)
    strongest = {}
    for lead in sorted(leads, key=lambda lead: lead.rank):
        # Two new places that repeat each other are one pair.
        key = shape_clones.pair_key(lead.new, lead.other)
        strongest.setdefault(key, lead)
    return list(strongest.values()), change.notes


def lead_lines(leads):
    """One line for each new place, naming the places it may repeat."""
    groups = {}
    for lead in leads:
        groups.setdefault(lead_site(lead.new), []).append(lead)
    lines = []
    for new_site, found in groups.items():
        others = ", ".join(f"{lead_site(lead.other)} ({lead.why})" for lead in found[:MAX_LEAD_SITES])
        more = f", and {len(found) - MAX_LEAD_SITES} more not named" if len(found) > MAX_LEAD_SITES else ""
        lines.append(f"- {new_site} ~ {others}{more}")
    listed = lines[:MAX_LEADS]
    if len(lines) > len(listed):
        listed.append(f"{len(lines) - len(listed)} weaker place(s) not listed")
    return listed

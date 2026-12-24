#!/usr/bin/env python3
"""Fill the shared rules into the prompts that mark them, and build each reviewer agent from the core and its pack.

Usage: python3 build_prompts.py [--check]

Shared rules: skills/_shared/rules/<name>.md holds only the rule's text. A prompt under agents/, skills/ or rules/ takes
it between <!-- name --> and <!-- /name --> (lowercase letters, digits and hyphens, starting with a letter; any comment
of that shape is a marker). Edit the home file, never the filled text.

Reviewers: agents/<name>-reviewer.md = the frontmatter of skills/_shared/reviewer/packs/<name>.md, then
skills/_shared/reviewer/core.md, then the pack's duty text.

With --check, write nothing and exit 1 naming every file that differs from its build.
"""

import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "lib"))

from script_core import write_text_atomically

CLAUDE_DIR = pathlib.Path(__file__).resolve().parents[2]
SCANNED_DIRS = ("agents", "skills", "rules")
SHARED_RULES_DIR = CLAUDE_DIR / "skills" / "_shared" / "rules"
REVIEWER_DIR = CLAUDE_DIR / "skills" / "_shared" / "reviewer"
CORE_PATH = REVIEWER_DIR / "core.md"
PACKS_DIR = REVIEWER_DIR / "packs"
AGENTS_DIR = CLAUDE_DIR / "agents"
FRONTMATTER_FENCE = "---"
PACK_HEADING = "## Duty pack"
RULE_NAME = r"[a-z][a-z0-9-]*"
MARKER = re.compile(rf"<!-- /?{RULE_NAME} -->")
MARKER_PAIR = re.compile(rf"(?P<opening><!-- (?P<name>{RULE_NAME}) -->).*?(?P<closing><!-- /(?P=name) -->)", re.DOTALL)


def split_pack(pack_path, text):
    """The pack's frontmatter block and its duty pack text. Stops on a pack without either."""
    if not text.startswith(FRONTMATTER_FENCE + "\n"):
        sys.exit(f"build_prompts: {pack_path}: line 1 must be '{FRONTMATTER_FENCE}' (the agent's frontmatter)")
    fence_end = text.find("\n" + FRONTMATTER_FENCE + "\n", len(FRONTMATTER_FENCE))
    if fence_end < 0:
        sys.exit(f"build_prompts: {pack_path}: the frontmatter has no closing '{FRONTMATTER_FENCE}' line")
    frontmatter = text[: fence_end + len(FRONTMATTER_FENCE) + 1]
    pack_start = text.find(PACK_HEADING, fence_end)
    if pack_start < 0:
        sys.exit(f"build_prompts: {pack_path}: no '{PACK_HEADING}: <name>' heading after the frontmatter")
    return frontmatter, text[pack_start:]


def shared_rules():
    """Map each rule's name to its text. Stops on a home file that holds a marker."""
    rules = {}
    for home_path in sorted(SHARED_RULES_DIR.glob("*.md")):
        text = home_path.read_text()
        if MARKER.search(text):
            sys.exit(f"build_prompts: {home_path}: a shared rule must not hold a marker")
        rules[home_path.stem] = text.rstrip("\n")
    return rules


def paired_names(text):
    """The names of the rules that have a marker pair in the text."""
    return {pair["name"] for pair in MARKER_PAIR.finditer(text)}


def marked_names(path, text):
    """The names of the rules a prompt marks. Stops on an unclosed, nested or repeated marker."""
    markers = MARKER.findall(text)
    names = paired_names(text)
    if len(markers) != 2 * len(names):
        sys.exit(f"build_prompts: {path}: unclosed, nested or repeated marker in: {' '.join(markers)}")
    return names


def filled_prompts(built_paths):
    """Map each prompt that has a marker to its text with the shared rules filled in. Stops on a marker with no home
    file and on a home file that no prompt marks."""
    rules = shared_rules()

    def filled_pair(pair):
        return pair["opening"] + rules[pair["name"]] + pair["closing"]

    prompts = {}
    used_names = set()
    for folder in SCANNED_DIRS:
        for path in sorted((CLAUDE_DIR / folder).rglob("*.md")):
            if path.parent == SHARED_RULES_DIR or path in built_paths:
                continue
            text = path.read_text()
            names = marked_names(path, text)
            if not names:
                continue
            unknown_names = sorted(names - rules.keys())
            if unknown_names:
                sys.exit(f"build_prompts: {path}: no file in {SHARED_RULES_DIR} for: {', '.join(unknown_names)}")
            used_names |= names
            prompts[path] = MARKER_PAIR.sub(filled_pair, text)
    unused_names = sorted(rules.keys() - used_names)
    if unused_names:
        sys.exit(f"build_prompts: {SHARED_RULES_DIR}: no prompt marks: {', '.join(unused_names)}")
    return prompts


def built_prompts():
    """Map each filled prompt and each reviewer agent to the text its sources build."""
    agent_paths = {}
    for pack_path in sorted(PACKS_DIR.glob("*.md")):
        agent_paths[pack_path] = AGENTS_DIR / f"{pack_path.stem}-reviewer.md"
    built_paths = set(agent_paths.values())
    prompts = filled_prompts(built_paths)
    core = prompts.get(CORE_PATH) or CORE_PATH.read_text()
    for pack_path, agent_path in agent_paths.items():
        pack_text = prompts.get(pack_path) or pack_path.read_text()
        frontmatter, pack = split_pack(pack_path, pack_text)
        prompts[agent_path] = frontmatter + "\n\n" + core + pack
    return prompts


def stale_message(path, text):
    """Name the stale file and the home file of each rule it marks."""
    names = sorted(paired_names(text))
    homes = [str(SHARED_RULES_DIR / f"{name}.md") for name in names]
    rule_note = f" (shared rules: {', '.join(homes)})" if homes else ""
    return f"build_prompts: {path} differs from its sources{rule_note}; run build_prompts.py"


def main(argv):
    check = argv == ["--check"]
    if argv and not check:
        sys.exit(__doc__)
    prompts = built_prompts()
    stale = [path for path, text in prompts.items() if not path.exists() or path.read_text() != text]
    if check:
        for path in stale:
            message = stale_message(path, prompts[path])
            print(message, file=sys.stderr)
        return 1 if stale else 0
    for path in stale:
        write_text_atomically(path, prompts[path])
        print(f"built {path.relative_to(CLAUDE_DIR)}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

#!/usr/bin/env python3
"""Build each reviewer agent from the one shared core and its duty pack.

Usage: python3 build_reviewers.py [--check]

Sources: skills/_shared/reviewer/core.md (the shared core) and skills/_shared/reviewer/packs/<name>.md (the agent's
frontmatter, then its duty pack). Output: agents/<name>-reviewer.md = frontmatter, the core, the pack. With --check,
write nothing and exit 1 naming every agent file that differs from its build.
"""

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "lib"))

from script_core import write_text_atomically

CLAUDE_DIR = pathlib.Path(__file__).resolve().parents[2]
REVIEWER_DIR = CLAUDE_DIR / "skills" / "_shared" / "reviewer"
CORE_PATH = REVIEWER_DIR / "core.md"
PACKS_DIR = REVIEWER_DIR / "packs"
AGENTS_DIR = CLAUDE_DIR / "agents"
FRONTMATTER_FENCE = "---"
PACK_HEADING = "## Duty pack"


def split_pack(pack_path):
    """The pack's frontmatter block and its duty pack text. Stops on a pack without either."""
    text = pack_path.read_text()
    if not text.startswith(FRONTMATTER_FENCE + "\n"):
        sys.exit(f"build_reviewers: {pack_path}: line 1 must be '{FRONTMATTER_FENCE}' (the agent's frontmatter)")
    fence_end = text.find("\n" + FRONTMATTER_FENCE + "\n", len(FRONTMATTER_FENCE))
    if fence_end < 0:
        sys.exit(f"build_reviewers: {pack_path}: the frontmatter has no closing '{FRONTMATTER_FENCE}' line")
    frontmatter = text[: fence_end + len(FRONTMATTER_FENCE) + 1]
    pack_start = text.find(PACK_HEADING, fence_end)
    if pack_start < 0:
        sys.exit(f"build_reviewers: {pack_path}: no '{PACK_HEADING}: <name>' heading after the frontmatter")
    return frontmatter, text[pack_start:]


def built_agents():
    """Map each agent path to the text its core and pack build."""
    core = CORE_PATH.read_text()
    agents = {}
    for pack_path in sorted(PACKS_DIR.glob("*.md")):
        frontmatter, pack = split_pack(pack_path)
        agent_path = AGENTS_DIR / f"{pack_path.stem}-reviewer.md"
        agents[agent_path] = frontmatter + "\n\n" + core + pack
    return agents


def main(argv):
    check = argv == ["--check"]
    if argv and not check:
        sys.exit(__doc__)
    agents = built_agents()
    stale = [path for path, text in agents.items() if not path.exists() or path.read_text() != text]
    if check:
        for path in stale:
            print(f"build_reviewers: {path} differs from its core and pack; run build_reviewers.py", file=sys.stderr)
        return 1 if stale else 0
    for path in stale:
        write_text_atomically(path, agents[path])
        print(f"built {path.relative_to(CLAUDE_DIR)}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

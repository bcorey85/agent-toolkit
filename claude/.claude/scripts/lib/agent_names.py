"""The agent type names the gates and readers key on. No imports at module load: the gates load this module on every
Bash and Write call, so it must stay free of anything slow."""

# The agent the code, review-run and review-findings skills fork into (their `agent:` line). It has no Edit tool;
# fork_write_scope limits its Write calls to the run folder.
FORK_AGENT_TYPE = "code-fork"

REVIEW_LOOP_AGENT_TYPE = "review-loop"

BUG_REVIEWER_AGENT_TYPE = "bug-reviewer"

# The reviewers a close can send; the credit names those that ran.
CLOSE_REVIEWERS = (
    BUG_REVIEWER_AGENT_TYPE,
    "copy-reviewer",
    "test-reviewer",
    "test-intent-reviewer",
    "docs-reviewer",
    "domain-language-reviewer",
    "smell-reviewer",
)

# Old agent names that still appear in existing logs and transcripts -> their current canonical name.
# The one table that knows renamed agent names; every reader normalizes through canonical_agent_name.
AGENT_NAME_ALIASES = {
    "code-reviewer": BUG_REVIEWER_AGENT_TYPE,
}


def canonical_agent_name(name):
    """The current name for an agent type, mapping any retired name through AGENT_NAME_ALIASES."""
    return AGENT_NAME_ALIASES.get(name, name)


if __name__ == "__main__":
    import sys

    arguments = sys.argv[1:]
    if len(arguments) == 2 and arguments[0] == "canonical":
        print(canonical_agent_name(arguments[1]))
    elif arguments == ["aliases"]:
        for old_name, current_name in AGENT_NAME_ALIASES.items():
            print(f"{old_name}\t{current_name}")
    else:
        print("usage: agent_names.py canonical <name> | aliases", file=sys.stderr)
        raise SystemExit(2)

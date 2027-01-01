"""File names and headings of a plan folder, some of which a gate needs before it loads the plan parser. No imports: the
Write gate loads this module on every code-fork Write, so it must stay free of anything slow."""

TICKET_FILE_NAME = "00-ticket.md"
COMMENTS_HEADING = "## Comments"
SPEC_FILE_NAME = "spec.md"
RESEARCH_FILE_NAME = "02-research.md"
BREAKDOWN_FILE_NAME = "breakdown.md"
BREAKDOWN_NOTES_FILE_NAME = "breakdown-notes.md"
PLANS_DIR = "docs/plans/"
DECISIONS_DIR = "docs/decisions/"
PLAN_FILES_GLOB = f"{PLANS_DIR}*/{SPEC_FILE_NAME}"

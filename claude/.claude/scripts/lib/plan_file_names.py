"""File names and headings inside a plan folder that a gate needs before it loads the plan parser. No imports: the Write
gate loads this module on every code-fork Write, so it must stay free of anything slow."""

TICKET_FILE_NAME = "00-ticket.md"
COMMENTS_HEADING = "## Comments"

"""The closing permission question of a final message, for the Stop hook in turn_end_gate.py.

A message ends on a permission question when its last 400 characters (counted after quoted questions are dropped)
hold a question that asks to go on: `want me to`, `do you want that|this|it|them|those|these ...`, `shall I`,
`should I`, `would you like me to`, `okay to proceed`, `go ahead and`, `ready to`, with no sentence end (`.` or `!`
before a space) between the phrase and the `?`.

Every exempt ask lives in one table (`EXEMPT_ASKS`), which drives both `closing_permission_question` and the block
message `REASON` so the detector and the message stay in sync:
- Irreversible or outward verbs (commit, push, merge, deploy, publish, release, delete, drop, reset, rebase, force,
  send, email, post, install, upgrade, migrate, void, cancel, refund, revoke, submit, approve, archive, remove,
  overwrite, wipe, purge, truncate, destroy, reply, notify, message, ping, public/publicly).
- External or tracker steps: filing/opening/creating/raising a ticket, sub-ticket, subtask, issue, sub-issue, pull
  request or merge request (or pronouns in Jira/Linear/GitHub); naming Slack; writing to a tracker (`add`, `link`,
  `edit`, `update`, `change`, `modify`, `rewrite`, `comment`, `label`, `assign`, `transition`, `close`, `reopen`
  targeting a ticket/issue/PR/MR/Jira/GitHub/GitLab/case-sensitive Linear, including tracker fields such as
  description, title, status, or ACs, while keeping modifier uses such as `the PR check` or `the ticket number` local;
  a `#<n>` or key counts only as the verb's object (no preposition between) or after `<field> of`);
  branch protection, rulesets, or a settings change through the API or on GitHub/GitLab/Linear; or an outside
  destination after `to`, `on`, `in` or `off` (with file-name, host-name, GitHub-product, and infinitive `to` guards).
- Making a worktree (creating/adding/opening/starting/using/setting up/spinning up a new/separate worktree, working
  in/into/to a new/separate/fresh/own/dedicated/clean/isolated/linked worktree, or running `git worktree add`, while
  keeping existing worktrees and file/feature names local).
- Stopping or closing another live session or process (stopping/killing/terminating/restarting/halting/shutting down a
  process, server, daemon, instance, worker, tunnel, watcher, listener, or PID; or closing/ending/stopping/killing
  another live/Claude/active session, or a session holding the checkout, as the object of the verb, while keeping local
  DB/HTTP/test sessions and test runners local).
- A decision that is the user's: the reply says so in any sentence up to the question (`USER_DECIDES`: `needs your
  yes`, `is your call`, `only you can`), and no sentence in the two before that one, or in it, reports a step redone;
  or `CLAUDE.md` reserves the asked step (`RESERVED_ACTIONS`). The gate cannot tell whether that sentence is about the
  closing question, so a needless question passes when the reply leaves another decision to the user.

A span in backticks or double quotes (straight or curly) on one line whose whole text is one permission
question is dropped first (`message_text.without_quoted_spans`): a question cited as an example is no question asked.
Stop exempts detected choices: a repeated offer, a second-action pattern, or paired quoted or uppercase values.
Stop ignores `or` inside complete, single-line backtick or double-quoted spans in the matched question.
An offer with only an `or not?` alternative still asks permission.

A reply to a user prompt that asks a question passes (`asks_a_question`): the answer stands, offer and all. The
prompt asks when the user's own words hold a `?` or open on a question word, and do not open on a request such as `can
you` or `please`. A transcript that cannot be read gives no prompt, so the message is judged alone.
"""

import pathlib
import re
from collections.abc import Callable
from typing import NamedTuple

import script_utils
from message_text import QUOTED_SPAN, without_quoted_spans
from user_prompts import user_words

OFFER_OPENING = (
    r"(?:do you |would you )?want me to|do you want (?:that|this|it|them|those|these)(?: to)?|shall I|"
    r"should I(?: go ahead| proceed)?|would you like me to|ok(?:ay)? to (?:proceed|go ahead)|go ahead and|"
    r"ready (?:for me )?to"
)
PERMISSION_QUESTION = re.compile(rf"\b(?P<opening>{OFFER_OPENING})\b(?:[^?.!]|[.!](?!\s))*\?", re.IGNORECASE)
APOSTROPHE = "['\u2019]"
# A `to` after these verbs is an infinitive (`try to fix`), not a preposition.
INFINITIVE_LEAD_IN = r"(?<!\btry )(?<!\bstart )(?<!\bbegin )(?<!\bneed )(?<!\bhave )(?<!\bgoing )"
# What may follow a destination name: a file name (`issues.py`, `github-x`, `a/b`) means a local file.
FILE_NAME_AFTER = r"(?![\w-]|[./]\w)"
# Same, except a `.com`, `.io` or `.app` suffix is a host name, so `github.com` stays a destination.
HOST_NAME_AFTER = r"(?![\w-]|/\w|\.(?!(?:com|io|app)\b)\w)"
# GitHub, GitLab or Linear followed by one of these names a product feature or a local file topic, not the tracker.
NOT_TRACKER_PRODUCT = (
    r"(?!\s+(?:actions|workflows?|cli|pages|docs|api|copilot|desktop|codespaces|packages|gist|"
    r"interpolation)\b)"
)
# Up to two words may sit between a destination preposition and the destination name (`on the main PR`).
WORDS_BEFORE_DESTINATION = r"\s+(?:[\w-]+\s+){0,2}"
WORDS_BEFORE_TRACKER = r"\s+(?:[\w-]+\s+){0,3}"
# Only words that say a worktree is new: `the` or `existing` would also match a question about a worktree that exists.
WORKTREE_GAP = (
    r"(?:(?:an?|new|separate|fresh|lane|git|own|another|dedicated|clean|isolated|linked|sibling|feature|"
    r"\d+|two|three)\s+){0,3}"
)
# What may follow the made worktree: a preposition/clause word, `to` then a verb (`worktree to try it`, not
# `worktree to the docs`), punctuation, or the end of the question. A name word (`worktree support`,
# `worktree-prune`, `worktree.py`) is a file or a feature, not a worktree.
# `in the tests` names where worktrees are used, not one to make.
WORKTREE_DESTINATION = (
    r"(?=\s+(?:for|per|from|on|off|at|with|instead|first|before|here|named|called|and|or)\b"
    r"|\s+in\b(?!\s+(?:the\s+)?tests?\b)"
    r"|\s+to\s+(?:work|hold|run|try|test|keep|isolate|do|build|fix|land)\b"
    r"|\s*[?.!,:;(]|\s*$)"
)
TRACKER_WRITE_VERB = (
    r"\b(?:(?:add|link|edit|comment|label|assign|transition|reopen)(?:s|ed|ing)?"
    r"|(?:updat|chang|clos)(?:e|es|ed|ing)"
    r"|modif(?:y|ies|ied|ying)"
    r"|rewrit(?:e|es|ing))\b"
)
TRACKER_FIELD = (
    r"(?:description|body|title|summary|status|state|priority|labels?|tags?|assignee|fields?|details|"
    r"ACs?|acceptance\s+criteria)\b"
)
TRACKER_ID = r"(?:#\d+|(?-i:[A-Z]{2,10}-\d+))\b"
# What may follow a tracker noun that is the target of a tracker write: a tracker field, the end of the clause,
# a preposition, or `link from|between`. Any other word makes the noun a modifier (`the PR check`, `the ticket number`)
# of a local edit.
TRACKER_NOUN_ENDS = (
    rf"(?=(?:{APOSTROPHE}s)?\s+{TRACKER_FIELD}"
    r"|\s*(?:[?.!,;:)]|$)|\s+(?:and|or|from|to|on|in|for|with)\b"
    r"|\s+link\s+(?:from|between)\b)"
)
TRACKER_NOUN_OR_ID_ENDS = rf"(?:{TRACKER_NOUN_ENDS}|\s+{TRACKER_ID})"
TRACKER_ITEM_NOUN = r"(?:PRs?|MRs?|pull\s+requests?|merge\s+requests?|tickets?|issues?)"
# Before a written-to ID, no gap word may be a preposition: `update the tests for issue #814` edits the tests.
TRACKER_ID_GAP = (
    r"\s+(?:(?!(?:for|with|from|about|after|before|during|until|by|per|under|at|in|on|to|into)\b)[\w-]+\s+){0,3}"
)

IRREVERSIBLE_STEP = re.compile(
    r"\b(?:(?<!commit )message|commit(?!s?\s+messages?\b)|push|merge|deploy|publish|release|delete|drop|reset|rebase|"
    r"force|send|e-?mail|post|install|"
    r"upgrade|migrate|void|cancel|refund|revoke|submit|approve|archive|remove|overwrite|wipe|purge|truncate|destroy|"
    r"reply|replies|notify|ping)\w*"
    r"|\b(?:publicly|public)\b(?![./]\w)",
    re.IGNORECASE,
)
EXTERNAL_OR_TRACKER_STEP = re.compile(
    r"\b(?:file|open|create|raise)\s+(?:an?\s+|the\s+)?(?:[\w-]+\s+){0,2}"
    r"(?:(?:sub-?)?(?:tickets?|issues?)|sub-?tasks?|pull\s+requests?|PRs?|MRs?)"
    + FILE_NAME_AFTER
    + r"|\bslack"
    + HOST_NAME_AFTER
    + r"|\b(?:file|open|create|raise)\s+(?:them|these|those|this|it|each)\s+(?:in|on|to|into)\s+(?:jira|linear|github)"
    + HOST_NAME_AFTER
    + r"|"
    + TRACKER_WRITE_VERB
    + r"(?:"
    + TRACKER_ID_GAP
    + r"(?:"
    + TRACKER_ITEM_NOUN
    + FILE_NAME_AFTER
    + r"\s+"
    + TRACKER_ID
    + r"|#\d+"
    + FILE_NAME_AFTER
    + r")|"
    + WORDS_BEFORE_TRACKER
    + r"(?:"
    + TRACKER_ITEM_NOUN
    + FILE_NAME_AFTER
    + TRACKER_NOUN_ENDS
    + r"|"
    + TRACKER_FIELD
    + r"\s+(?:of|on|for)"
    + WORDS_BEFORE_DESTINATION
    + r"(?:"
    + TRACKER_ITEM_NOUN
    + FILE_NAME_AFTER
    + TRACKER_NOUN_OR_ID_ENDS
    + r"|#\d+"
    + FILE_NAME_AFTER
    + r")"
    + r"|(?:jira|git(?:hub|lab)|(?-i:Linear))"
    + HOST_NAME_AFTER
    + NOT_TRACKER_PRODUCT
    + TRACKER_NOUN_OR_ID_ENDS
    + r"))"
    r"|\bbranch\s+protection\b|\brulesets?\b"
    r"|\b(?:update|change|apply|set|configure|make)\s+(?:it|that|this|them|those|these)\b(?:\s+[\w-]+){0,4}?\s+"
    r"(?:api\b|(?:on|in|to)\s+(?:git(?:hub|lab)|(?-i:Linear))" + HOST_NAME_AFTER + NOT_TRACKER_PRODUCT + r")"
    r"|\b"
    + INFINITIVE_LEAD_IN
    + r"(?:to|on|in|off)"
    + WORDS_BEFORE_DESTINATION
    + r"(?:PRs?|MRs?|pull\s+requests?|merge\s+requests?|"
    r"issues?|tickets?|threads?|upstream|#\d+)"
    + FILE_NAME_AFTER
    + r"|\b"
    + INFINITIVE_LEAD_IN
    + r"(?:to|on|in|off)"
    + WORDS_BEFORE_DESTINATION
    + r"jira"
    + HOST_NAME_AFTER
    + r"|\b"
    + INFINITIVE_LEAD_IN
    + r"(?:to|in|off)"
    + WORDS_BEFORE_DESTINATION
    + r"(?:git(?:hub|lab)|(?-i:Linear))"
    + HOST_NAME_AFTER
    + NOT_TRACKER_PRODUCT,
    re.IGNORECASE,
)
WORKTREE_STEP = re.compile(
    r"\b(?:make|create|add|open|start|use|set\s+up|spin\s+up)\s+"
    + WORKTREE_GAP
    + r"worktrees?"
    + FILE_NAME_AFTER
    + WORKTREE_DESTINATION
    + r"|\b(?:in|into|to)\s+(?:an?\s+|its\s+)?(?:own|new|separate|fresh|dedicated|clean|isolated|linked)\s+worktree"
    + FILE_NAME_AFTER
    + r"|\b(?:in|into)\s+an?\s+worktree"
    + FILE_NAME_AFTER
    + r"|\b(?:run|do)\s+git\s+worktree\s+add\b",
    re.IGNORECASE,
)
OTHER_PROCESS_OR_SESSION_STEP = re.compile(
    r"\b(?:stop|kill|terminate|restart|halt|shut\s+down)\w*"
    # A process is often named by its script: `stop the 56 leftover `full_check.py` test processes`.
    r"(?:\s+[\w'\u2019`./-]+){0,5}?\s+"
    r"(?:process(?:es)?|servers?|daemons?|instances?|workers?|tunnels?|watchers?|listeners?|pid\s+#?\d+)\b"
    r"|\b(?:clos(?:e|es|ed|ing)|end(?:s|ed|ing)?|stop\w*|kill\w*|terminat\w*|shut\s+down)"
    r"(?:(?:\s+[\w'\u2019-]+){0,3}?\s+"
    r"(?:other|another|live|claude|active|running|existing|leftover|stale|competing|that)\s+"
    r"(?:[\w'\u2019-]+\s+){0,2}?sessions?"
    # A preposition in the gap makes the holding session a modifier: `stop tests for the session holding ...`.
    r"|(?:\s+(?!(?:for|in|of|to|on|with|from|about|after|before|during|until)\b)[\w'\u2019-]+){0,3}?\s+"
    r"sessions?\s+(?:holding|that\s+holds?|in\s+this\s+checkout))\b",
    re.IGNORECASE,
)
# A quoted span counts as a cited question only when its whole inner text is the question.
OPENING_QUESTION = re.compile(r"\A(?:" + PERMISSION_QUESTION.pattern + r")\Z", re.IGNORECASE)
CHOICE_SEPARATOR = re.compile(r"(?:\s|,)or\s+", re.IGNORECASE)
REPEATED_OFFER = re.compile(rf"(?:{OFFER_OPENING})\b\s*", re.IGNORECASE)
LEADING_MODIFIER = re.compile(r"\A(?:just|simply)\s+", re.IGNORECASE)
UNCHANGED_STATE = (
    r"(?:as[- ]is|alone|unchanged|untouched|be"
    r"|(?:as|how|the\s+way)\s+(?:it|they|things?)\s+(?:[\w-]+\s+){0,2}(?:is|are|stands?))"
)
TIME_QUALIFIER = r"(?:\s+(?:(?:right\s+)?now|currently|today|for\s+now))?"
NO_ACTION = re.compile(
    rf"(?:not\b|do(?:n{APOSTROPHE}t|\s+(?:not|nothing))\b|skip(?:\s+(?:it|that|this|them))?{TIME_QUALIFIER}$"
    rf"|(?:leave|keep)(?:\s+(?:it|them|this|that|things?)|\b.*\b{UNCHANGED_STATE}){TIME_QUALIFIER}$)",
    re.IGNORECASE,
)
COMPLEMENT_PREPOSITION = r"in|on|at|by|with|from|into|for|to|under|over|through"
CLAUSE_INTRODUCER = r"how|what|where|when|why|whether"
EMBEDDED_CLAUSE = re.compile(rf"\b(?:{CLAUSE_INTRODUCER}|if|that)\b", re.IGNORECASE)
BARE_ACTION_VERB = (
    r"add|adjust|allow|change|combine|convert|defer|disable|drop|enable|enforce|extract|ignore|"
    r"modify|move|normalize|rebuild|refactor|regenerate|relax|remove|rename|replace|reuse|rewrite|swap|"
    r"switch|tighten|try|update|use|validate|widen|wrap"
)
# Approximate a second action: a word with a complement (object, clause, preposition, quoted value),
# or a bare action verb with an unintroduced object (`change formats`, `change input formats`).
ACTION_WITH_COMPLEMENT = re.compile(
    rf"(?!(?:is|are|was|were|can|could|will|would|{COMPLEMENT_PREPOSITION})\b)[\w-]+\s+"
    rf"(?:(?:the|a|an|both|all|this|that|it|them|my|your|our|its|their|{CLAUSE_INTRODUCER}|{COMPLEMENT_PREPOSITION})\b|<value>)",
    re.IGNORECASE,
)
BARE_OBJECT_ACTION = re.compile(rf"(?:{BARE_ACTION_VERB})\s+(?!(?:nothing|anything)\b)[\w-]+", re.IGNORECASE)
VERB_PAIR_MODIFIER = re.compile(rf"\b(?:the|a|an)\s+(?:{BARE_ACTION_VERB})$", re.IGNORECASE)
CHOICE_VALUE = r"(?:[A-Z][A-Z0-9_+-]+|<value>)"
LEFT_VALUE = re.compile(rf"(?<!\S){CHOICE_VALUE}$")
RIGHT_VALUE = re.compile(rf"{CHOICE_VALUE}(?=$|\s+(?i:as|for|in|to|with)\b)")
TAIL_CHARACTERS = 400
SENTENCE_END = re.compile(r"(?<=[.!?])\s+|\n+")
# A CLAUDE.md sentence that reserves a decision for the user.
USER_DECISION_REQUIRED = re.compile(
    r"\b(?:reserves?|requires?|needs?|asks?\s+for|only\s+the\s+user)\b[^.!?\n]{0,80}"
    r"\b(?:user(?:'|\N{RIGHT SINGLE QUOTATION MARK})?s?|your|human|dev)\b"
    r"|\b(?:user(?:'|\N{RIGHT SINGLE QUOTATION MARK})?s?|your|human|dev)\s+"
    r"(?:approval|ruling|sign-?off|yes|decision|go-?ahead)\b",
    re.IGNORECASE,
)
REQUEST_OPENING = re.compile(r"\A\W*(?:(?:can|could|would|will) you|please)\b", re.IGNORECASE)
QUESTION_OPENING = re.compile(
    r"\A\W*(?:what|why|how|when|where|which|who|whose|is|are|was|were|do|does|did|can|could|will|would|should|"
    r"has|have|any|whats|hows|isnt|doesnt)\b",
    re.IGNORECASE,
)


def asks_a_question(prompt):
    """Whether the user's own words in a prompt ask a question rather than hand over a task."""
    words = user_words(prompt).strip()
    if REQUEST_OPENING.match(words):
        return False
    return "?" in words or bool(QUESTION_OPENING.match(words))


DECISION_OWNER = rf"(?:your|(?:the\s+)?user(?:{APOSTROPHE}s)?|a\s+human)"
RULING_WORD = r"approval|ruling|sign-?off|decision"
ASSENT_WORD = r"yes|go-?ahead|ok(?:ay)?"
NEED_VERB = r"needs?|requires?|takes?"
NOT_NEGATED = rf"(?<!not )(?<!n{APOSTROPHE}t )(?<!never )"
# A report that says the decision is still the user's. A past one (`your December 6 ruling`) does not match.
# A wait for a go-ahead, yes or ok is left out: any report can end on one.
USER_DECIDES = re.compile(
    rf"{NOT_NEGATED}\b(?:{NEED_VERB}|asks?\s+for|without|is|are)\s+(?:still\s+)?"
    rf"{DECISION_OWNER}\s+(?:explicit\s+|own\s+)?(?:{RULING_WORD}|{ASSENT_WORD}|call)\b"
    rf"|\bwait(?:s|ing)?\s+(?:on|for)\s+(?:still\s+)?{DECISION_OWNER}\s+(?:explicit\s+|own\s+)?(?:{RULING_WORD}|call)\b"
    rf"|{NOT_NEGATED}\b(?:{NEED_VERB})\s+explicit\s+{DECISION_OWNER}\s+(?:{RULING_WORD}|{ASSENT_WORD}|call)\b"
    rf"|{NOT_NEGATED}\b(?:{NEED_VERB})\s+(?:explicit\s+)?(?:approval|sign-?off|a\s+ruling)\s+"
    r"(?:from|by)\s+(?:you|the\s+user)\b"
    rf"|\b{DECISION_OWNER}\s+(?:explicit\s+)?(?:{RULING_WORD}|{ASSENT_WORD})\s+is\s+(?:still\s+)?(?:needed|required)\b"
    r"|\breserve[sd]?\b[^.!?\n]{0,80}\bfor\s+(?:you|your|the\s+user|a\s+human)\b"
    r"|\bonly\s+(?:you|the\s+user)\s+can\b"
    r"|\bunless\s+you\s+(?:tell|ask)\b"
    r"|\buntil\s+you\s+(?:rule|decide|approve)\b"
    r"|\bleaves?\s+(?:the|that|this)\s+decision\s+to\s+(?:you|the\s+user)\b",
    re.IGNORECASE,
)
REDONE_BLOCK = re.compile(r"\b(?:redone|redid|reran|allowed\s+way)\b", re.IGNORECASE)
# A redone block this many sentences before the claim, or in it, settles that claim.
REDONE_WINDOW = 2


def says_the_user_decides(asked_step, unquoted_message):
    """Whether the reply says, up to its closing question, that a decision is the user's and no redo settled it."""
    # Text after the closing question is not part of the ask.
    question_end = unquoted_message.rfind(asked_step) + len(asked_step)
    sentences = SENTENCE_END.split(unquoted_message[:question_end])
    for index, sentence in enumerate(sentences):
        if not USER_DECIDES.search(sentence):
            continue
        nearby = sentences[max(0, index - REDONE_WINDOW) : index + 1]
        if not any(REDONE_BLOCK.search(near) for near in nearby):
            return True
    return False


# Pair each approval rule in CLAUDE.md with the action it reserves, not every mention of the topic.
RESERVED_ACTIONS = (
    (
        re.compile(r"\bnever\s+(?:coin|add|introduce)\b[^.!?]*\b(?:domain terms?|glossary)\b[^.!?]*\bwithout\b", re.I),
        re.compile(r"\b(?:coin|add|introduce)\b[^?]*\b(?:domain terms?|(?:to|in|into) (?:the )?glossary)\b", re.I),
    ),
)


def reserved_by_repo(asked_step, cwd):
    actions = [rule for rule, action in RESERVED_ACTIONS if action.search(asked_step)]
    if not actions:
        return False
    rules = pathlib.Path(script_utils.work_tree_top(cwd) or cwd) / "CLAUDE.md"
    try:
        text = rules.read_text(encoding="utf-8")
    except FileNotFoundError:
        return False
    for paragraph in re.split(r"\n\s*\n", text):
        for sentence in SENTENCE_END.split(" ".join(paragraph.split())):
            if USER_DECISION_REQUIRED.search(sentence) and any(rule.search(sentence) for rule in actions):
                return True
    return False


def is_user_decision(asked_step, unquoted_message, cwd):
    return says_the_user_decides(asked_step, unquoted_message) or reserved_by_repo(asked_step, cwd)


def match_step(pattern):
    def check(asked_step, _message, _cwd):
        return bool(pattern.search(asked_step))

    return check


class ExemptAsk(NamedTuple):
    label: str
    matches: Callable[[str, str, str], bool]


EXEMPT_ASKS = (
    ExemptAsk("a step that cannot be undone", match_step(IRREVERSIBLE_STEP)),
    ExemptAsk(
        "a step that leaves this machine (a tracker ticket, PR, issue, Slack, or a settings change made through the "
        "API or on GitHub, GitLab or Linear)",
        match_step(EXTERNAL_OR_TRACKER_STEP),
    ),
    ExemptAsk("making a worktree", match_step(WORKTREE_STEP)),
    ExemptAsk("stopping or closing another live session or process", match_step(OTHER_PROCESS_OR_SESSION_STEP)),
    ExemptAsk("a decision that is the user's to make, when your report says so and why", is_user_decision),
)


def format_exempt_list(exempt_asks):
    labels = [entry.label for entry in exempt_asks]
    return ", ".join(labels[:-1]) + ", or " + labels[-1]


REASON = (
    "Your message ends asking permission to go on. Take the step you offer now: the user reads it at the end "
    'and can undo it. Then end your report with a "Decisions taken" list: one line for each step you took '
    f"without asking, with the reason. Ask permission only before {format_exempt_list(EXEMPT_ASKS)}."
)


def is_second_action(first_action, alternative):
    """Whether an `or` alternative names a distinct action rather than a noun modifier or embedded clause."""
    if ACTION_WITH_COMPLEMENT.match(alternative):
        return True
    if VERB_PAIR_MODIFIER.search(first_action):
        return False
    return bool(BARE_OBJECT_ACTION.match(alternative) and not EMBEDDED_CLAUSE.search(first_action))


def offers_choice(asked_step):
    """Look for an alternative outside complete, single-line backtick or double-quoted spans."""
    masked = QUOTED_SPAN.sub(" <value> ", asked_step)
    question = masked.rstrip("?").strip()
    for separator in CHOICE_SEPARATOR.finditer(question):
        alternative = question[separator.end() :].strip()
        opening = REPEATED_OFFER.match(alternative)
        if opening:
            alternative = alternative[opening.end() :]
        alternative = LEADING_MODIFIER.sub("", alternative, count=1)
        if not alternative or NO_ACTION.match(alternative):
            continue
        first_action = question[: separator.start()].rstrip()
        if opening or is_second_action(first_action, alternative):
            return True
        if RIGHT_VALUE.match(alternative) and LEFT_VALUE.search(first_action):
            return True
    return False


def closing_permission_question(message, cwd):
    """Return the final permission-style match unless exempt; do not reconsider earlier matches."""
    unquoted_message = without_quoted_spans(OPENING_QUESTION, message.strip())
    tail = unquoted_message[-TAIL_CHARACTERS:]
    matches = list(PERMISSION_QUESTION.finditer(tail))
    if not matches:
        return None

    last_match = matches[-1]
    # The opening phrase is not searched: its `to` is an infinitive, not a destination.
    asked_step = last_match.group(0)[last_match.end("opening") - last_match.start() :]
    if any(exempt.matches(asked_step, unquoted_message, cwd) for exempt in EXEMPT_ASKS):
        return None
    if offers_choice(asked_step):
        return None
    return last_match.group(0)

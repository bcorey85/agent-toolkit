# Refactor finder rows

One plain command per row, all rows of a round in one Bash call (after `EnterWorktree`, as the review loop's § Rows says); no `$HOME`, variable or `$(...)`; single-quote each path and each free-text value (`'file=<path>'`), and write no `'` inside it. A writer that refuses a row says why: fix that row and rerun only it. Check each value list against the writers' own vocabulary (`--help`) before writing it.

## Run row

The `Run row:` command the prep printed, with `gate=` changed to the finder's name for each other finder, plus `lane=<eng-spec|code|other> n_findings=<n> result=<PASS|PASS_WITH_WARNINGS|NEEDS_CHANGES>`. Empty-handed is `n_findings=0 result=PASS`.

## Finding row

One per finder finding. The heredoc is the only addition to the plain command: it carries the finder's text, the finding's title, a blank line, then the body exactly as written, never a summary:

```bash
~/.claude/skills/review/log-review-finding kind=finding lane=<lane> scope=<the run row's scope> iter=0 gate=<the run row's gate> disposition=<fix|ask|nit> class=<…> 'file=<path>' line=<n, 0 when none> actioned=<fixed|skipped_fp|deferred|ask|none> [level=<must-fix|should-fix|nit>] [rule_id=<pack>:<rule>] [failure_class=<kind>] desc=- <<'DESC'
<finding title>

<finding body>
DESC
```

Add `level` and `rule_id` only when you graded the finding by <!-- graded-by -->the Severity section of `~/.claude/skills/_shared/reviewer/core.md` and the Pack rules of the matching file in `~/.claude/skills/_shared/reviewer/packs/`, or, for a copy in app code, a name or a word, by `~/.claude/skills/_shared/reviewer/copies-and-names.md`<!-- /graded-by -->; otherwise omit both.

`class` is the one the finding carries; always `complexity` in simplify mode.

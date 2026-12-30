# Orchestration

### Delegation

- Build through `/code`, which this session runs itself, phase by phase, with a stop for the user after each. Anything that picks a shape, a new name, or a behavior goes through it, however few lines; never hand a phase to a coder subagent. Edit outside it only: a few lines in one file with no design choice; a mechanical sweep where every hunk is the same substitution, then run a repo check; rules, agents, skills and CLAUDE.md files; repos whose CLAUDE.md declares **direct-edit repo**.
- Send a read-only lookup (find where something lives, what calls it, what a file does) to `Explore` with `model: "haiku"`, not to `general-purpose`. Use `general-purpose` only when the agent must edit, run a build or test, or judge a design.
- Do not read a file in main only to hand it to a subagent that will read it. Send its path and what to look for. Read it in main only when its content decides what to dispatch.
- Parallel writing agents need disjoint file scopes. The orchestrating session owns all git operations.
- When an agent's completion notice says it still runs background work, read its report. If the report says the job is done and names no work it waits on, stop the agent with TaskStop: a finished agent with an open shell stays in the agent panel and looks like live work. If the report names work it waits on, leave the agent: it resumes and reports again when that work ends.
- Before config, CI, infra or library-integration code with a slow or remote feedback loop, WebSearch the official docs, then GitHub issues. Put what you find in the dispatch brief.

### Tools

- Search through Bash (`rg`) is fine.
- Prefer LSP over grep+Read in typed code (references, definitions, hover, diagnostics). Fall back to `rg` for plain text or unindexed file types.
- Verify CLI syntax with `--help` before guessing.
- An unquoted `$VAR` holding spaces stays one word in zsh and splits in bash. Loop over an array (`files=(a b); for f in "${files[@]}"`, which works in both) or write each command out. Never keep a command prefix or a file list in a plain string variable.

### Tool Use Efficiency

- Run expensive commands once: long output → the run folder in a `/code` or close run, else `/tmp/<name>.log`, then grep the file. Never re-run with different filters.
- One source of truth per fact — don't cross-check the same fact through multiple tools.
- Chain independent shell commands in one call; never one round trip per command.

### Git

- With ticket: branch `TICKET-NUM-desc`, commit `TICKET-NUM: desc`, PR title `TICKET-NUM: desc`.
- Without ticket: branch `feature/desc` or `fix/desc`.
- Keep diffs focused: one logical change per task.
- Land a lane on main (`merge_gate.py`, or `land_lane.py` after the user approves the work) only after the branch reports `/close-branch` done and, where the repo's CLAUDE.md names a non-negotiables check, that check passed. Read both in its final report, or ask for them. A green gate or CI run alone never lands it. Never hand the user a merge or land line for approved work.
- In agent-evals follow its repo rules. Elsewhere start new ticket work in its own worktree without asking, unless already there. Keep small edits on the current branch. Otherwise branch here unless the user asks for a worktree; ask before branching over active work.
- Only agent-evals lanes and sessions you start to split your own task follow lane rules. Every other worktree session is a main session: ask the user here, report to nobody and start no skill the user did not request, except `/code` for a build.
- Inside herdr (`HERDR_ENV` set), Write a scratchpad file. From the main or linked checkout use literal paths and Bash `timeout` 600000. Both commands start a fresh session and try to push when origin exists. Leave the handed-off work to that session.
  - Main: `herdr-worktree --standalone --prompt-file <file> <branch>`. For unrelated work add `--base <ticket base>`. Give the task, if any, in your words after “You’re the main session in the requested worktree. Follow `~/.claude/orchestration.md` § Git.” No lane brief or report-to line. Tell the user the session's name and to go on there.
  - Lane: `herdr-worktree --prompt-file <file> <branch>`. Give the lane ownership, task, progress and next step. Name yourself from ListAgents as the session it reports to. Tell it to read `~/.claude/skills/_shared/lane-brief.md` first. Tell the user the lane's name and that it reports here. Relay its questions and result; never send the user to another pane.
- Outside herdr, use `git worktree add`, then `EnterWorktree` by `path` or work from that directory. Use `../<repo>-<TICKET-NUM>` except in a bare layout (see `~/.claude/CLAUDE.md`). Never use `name`: it creates `.claude/worktrees/`.
- To move a reporting herdr lane to its next phase, such as from /eng-spec to /code, run `herdr-phase-change <agent> "<prompt>"`, where `<agent>` is the lane's ListAgents name. It adds the report-to line naming this session, and sends the prompt only after `/clear` has taken effect. Never send `/clear` and the prompt as two `herdr agent prompt` calls: a wait on a `done` pane returns at once, and both land in one input. If the script exits 1, read the pane before you retry.
- Once a herdr lane's branch is merged, close the lane with `herdr-lane-resume --close <name|path>`: it closes the workspace, removes the worktree and drops the lane entry. A lane with no lane entry closes too when its branch is merged and a herdr workspace is still open on its worktree; under tuios pass the worktree path.
- Never submit text in another session's input box to answer a question put to the user, and never tell the user to answer in another pane. Put the question to the user in this pane. Record the ruling in that session's repo with `python3 ~/.claude/scripts/code/phase_rulings.py record '<repo>' --task '<task>' --by user --scope '<what>' --ruling '<outcome>'`, then send that session the ruling with SendMessage: the outcome, that the user gave it, and the date, in your own words. Never send the user's words, and never your own go-ahead worded as the user's.
- After `EnterWorktree`, Claude Code's own worktree guard refuses a Bash command it cannot prove stays off git: `&&` or `;` chains, `$VAR`, `$(...)` and heredocs, even with no git in them. No hook does this, so there is nothing to fix locally. In that session run one simple command per call with literal paths, and say the same in every subagent brief. A skill that orders a heredoc or a chain means this form here: write the text to a file and pass the file, one command per call. A subagent with no Write tool works without a scratch script.

### Stacked PRs (`gh stack`, github/gh-stack)

- **Never restack a child branch after every parent commit.** GitHub diffs a PR from its merge-base, so a child PR keeps showing only its own commits whether or not you restack. Restack when the parent's changes actually conflict with the child, or immediately before merge — once, not per commit.
- **Never run `gh stack push` / `rebase` / `submit` / `merge` yourself.** They force-push, and `git-discipline-gate` regexes the command string — it won't see a `--force` in them, so running one routes around the gate. Hand the command to the user.
- `gh stack checkout <pr|branch>` adopts an existing chain into local tracking; until then `gh stack view` says "not part of a stack". PR base branches on GitHub are independent of that tracking and may already be correct.

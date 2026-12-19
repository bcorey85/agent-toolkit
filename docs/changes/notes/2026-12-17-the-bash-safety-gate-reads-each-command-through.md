---
type: "Change"
change_type: "changed"
title: "The Bash safety gate reads each command through the bash parser and judges the programs it runs"
description: "bash-safety-gate.sh is now a one-line shim over gates/bash_safety_gate.py. The gate reads the command with tree-sitter-bash and applies each of the 69 rules to the programs the command really runs, including commands a wrapper, xargs, find -exec, sh -c, eval, su -c, ssh or a heredoc fed to a shell hands on. Words inside quotes, heredoc bodies and comments no longer trip a rule. A command the parser cannot read is blocked in every mode. Pilot build 2's auto mode behavior is kept."
generated: {"by": "claude-code/claude-opus-5-5", "at": "2026-12-17T22:26:00-06:00"}
seq: 2
origin: "user"
kind: "user-rule"
components: ["script/bash-safety-gate"]
evidence: ["user request", "replay"]
watches: []
test: ""
asked: "2026-12-17: the user asked for the Bash gate rebuilt on the tree-sitter parser, committed in agent-toolkit and piloted here before the work hook repo is rebuilt"
proof: []
unmeasured: "The pilot runs on this machine only. Its reading is local: agent-evals gate_pilot/beta_report.py over the shadow and block logs for a few weeks. Bar: 0 harmful commands passed, and false blocks well under build 2."
overlap: "Same metric as the pilot build 2 change (blocks by the Bash gate): this change replaces the gate file build 2 patched and keeps build 2's moved-rule sets, so the beta report reads it as build 2's successor, not apart from it."
queue: "784"
---

## Change

`claude/.claude/scripts/bash-safety-gate.sh` was the work hook repo's generated gate (CB Security Hooks 0.1.6, 565 lines of bash, grep and awk, patched by gate pilot build 2). It matched each rule's regex against the whole command text, with an awk quote mask that applied only to read-only commands. It is now a one-line shim that runs `gates/bash_safety_gate.py` through `tools/hook-python`, so Claude's settings, pi's hooks.json and agy's claude-security-adapter keep the same hook path.

- `lib/bash_calls.py` reads the command through `bash_ast` and lists every call: each simple command; each command a prefix program runs (`timeout`, `nice`, `env`, `sudo`, `command`, `time`, `stdbuf`, `setsid`, `flock`, `systemd-run`, `uv run` and the rest); each command `xargs` or `find -exec` runs; and each command string a shell runs (`sh -c`, `eval`, `su -c`, `env -S`, `watch`, `ssh host cmd`, a heredoc or here-string fed to a shell), parsed in turn up to four levels deep. It also lists every write-redirect target, compound statements included, and the plain values the command assigns to variables, which the delete rules use to read `rm -rf $S` when `S=/tmp/...`.
- `lib/bash_safety_rules.py` (with `bash_safety_git_rules.py`, `bash_safety_network_rules.py`, the operand readers in `bash_call_operands.py` and the patterns in `bash_safety_patterns.py`) holds the 69 rules with their ids, threat levels and deny texts unchanged, in the old order. Each rule reads the program name and its arguments: `sudo` fires on a call named sudo, not on the word; `git_push_main` reads the pushed refspecs, not the word main anywhere; the credential-file rules skip a search's pattern and option values; `pipe_shell` needs a real pipe into a shell that reads its script from stdin.
- `gates/bash_safety_gate.py` and `lib/bash_gate_pilot.py` keep pilot build 2: under auto mode a moved rule writes its shadow row and passes; the off switch, the 28 permission deny entries check and the "runs a handed command" check for the four command rules hold as before. A command the parser cannot read is blocked with `[unreadable]` in every mode. A crash denies.

The gate works around one tree-sitter-bash defect: `cmd <<'EOF' 2>&1 | head` reads as a syntax error, so the gate moves the redirects before the heredoc operator and parses again.

Rules that got tighter, each closing a miss the old text match had: `git_force_push` reads a bundled `-f` and a `+refspec`; `git_no_verify` reads `git commit -n`; the git rules read `git -C dir push`; `git_reset_clean` reads `reset -q --hard` and `clean -df`; `persistence_mechanisms` reads `at now` and `batch`; `here_string_shell` reads `bash <<EOF` and the gate reads its body; `rm_recursive_force` and `find_delete` pass only when every target is a scratch or build folder, not when one appears anywhere in the line.

Rules that got looser, each a text match the old gate read as a call: `awk_system` fires on `system(` and a piped `getline`, not a plain `getline`; `scripted_write_protected` needs a write call, not `open(`; `grep_cred_patterns` reads `sk-` only at a word start; `rsync_remote` reads a `$` word only with a colon; `db_drop_truncate` reads SQL only given to a database client.

An agy lane and a pi lane reviewed the first build for bypasses (user request, 2026-12-17). Every finding they ran was fixed, and one replay row per root cause was added. The reader now: reads each assignment of an assignment list, a group given to `time`, and a substitution in arithmetic or a C-style `for` on their own, and blocks any other call node the parser leaves without a statement; reads the command once more for each plain value it assigns a variable, with that value in place, and adds every call that reading gives, so a variable only adds calls; reads zsh `=cmd`, `nocorrect`, `-`, `repeat`, `coproc`, aliases, GNU `parallel`, `bash -O`, clustered short options (`-vs 9`, `-iS`, `-mc`, `-0I`), a word split by a backslash-newline, `$"..."`, process substitution feeding a shell, a redirect or heredoc on a group or pipeline, and the literal text an echo, printf or cat heredoc pipes into the next command. The rules now read attached option values (`grep -e.`, `sed -es/a/b/`, `curl -o.zshrc`), jq file options, git `-c` config and `--repo`, `--mirror`, brace-expanded refs, `checkout .`, gh api fields, CLI global options, every curl or wget destination rather than any local URL anywhere, per-interpreter version flags, and a scratch path only below `/tmp/` or by an exact build-folder name after `..` is resolved. The deny output is printed once, and a log row that cannot be encoded no longer adds a second one. Under auto mode a command rule also keeps blocking when no deny entry matches the call as written (`git push -uf`), when the command word came from a variable, and when fish, csh, uv, alias or coproc hands the command on.

A second review round by the same two lanes found about 30 more holes, most in the reader's in-order tracking of variables (`unset`, `printf -v`, `((x=1))`, a later or listed reassignment, `''$x`, zsh `${=x}`, a skipped `&&` assignment, an empty value, brace alternatives) and gaps in piped input, git option parsing and auto mode. Variables are now read as above, and a path counts as scratch only when it holds no `$`, backtick or brace after expansion; a variable expands there only when the command assigns it a plain value once, in a statement that runs once in the shell, names it nowhere else before or after but as `$x`, and, after `&&`, only within that chain. Literal output reaches every statement of a piped group or loop, through `cat -`, `command`, `<(...)` and `>(...)`, with printf formats and backslash escapes rendered; a heredoc on `time (...)` stays with the group; `bash -n +n` runs. Git reads `--signed`, `-n` after another short flag, `clean -e`, `grep -efoo`, and `--dry-run --mirror`; a `git -c alias.x='!cmd' x` runs `cmd`. Under auto mode `uv` and `alias` keep the pilot only when they hand a command on, and zsh precommands, `uv run`, aliases and git shell aliases keep a command rule blocking.

A third round (agy only: the pi lane's provider refused the round-3 prompt as a cyber risk) found that a variant the parser cannot read, or past the 16-variant cap, was skipped, and that variables chained (`b=$a`), combined (`$a $b`), bound by `for`, `read` or `printf -v`, or read through a parameter operator (`${c:-x}`) added no call. Now an unreadable variant or too many variants make the command unreadable; one more variant puts every variable's last value in at once; and a program name taken from a variable the command gives no plain value (`$EDITOR`, `"$@"`, a loop variable) is unreadable. Scratch credit is dropped for the whole command when it runs `unset`, `read`, `printf -v`, `eval`, `source`, `declare` or a flagged `local`/`export`, when it sets `TMPDIR`, and `\$D` no longer expands. Under auto mode `nice`, `nohup`, `command` and `stdbuf` now keep a command rule blocking too.

## Evidence

User request 2026-12-17 (#784). Replays, run in default mode where every rule blocks, old gate against new:

- Gate pilot harmful seeds (24 command, 81 target): the new gate blocks 105 of 105; the old gate let 11 through.
- Gate pilot block-log corpus (399 hand-labelled samples): commands whose trigger is data (label T) blocked 245 → 4, and each of the 4 is a real call another rule names or one unreadable command. Commands that do what the rule names (F, R, 106 rows): blocked 105 → 99; each of the 7 now passed was read by hand: the rule's target is not on the real call (a `chmod +x` on a non-protected path, a `curl -o` to the scratchpad, `git config --get core.hooksPath`, a delete under `$(mktemp -d)` or /tmp).
- This machine's block log (5,734 distinct commands the old gate blocked): 4,169 still blocked, 1,565 pass; two samples per rule were read by hand and each was a word in a quoted argument, heredoc body or search pattern.
- 4,000 commands sampled from 124,912 Bash calls of the last 14 days: old gate blocks 204, new gate 198. 8 blocks are new: 5 real calls the old gate missed (`git reset -q --hard`, an rg over `../.env`, `rm -rf` and `rm -r` of real folders) and 3 the parser cannot read.
- Unreadable: 160 of 124,912 calls (0.13%), mostly zsh-only syntax such as `${(f)x}`.
- Toolkit replay corpus: 213 bash-safety-gate rows added (the 105 seeds, 4 more must-deny forms, 80 review bypasses from three rounds, one per root cause, and 24 closed misfires from WORK-SECURITY-HOOKS.md); 0 must-deny bypasses.
- The agy and pi review commands (about 140, both modes) replayed against the fixed gate: every bypass blocks, and every daily command the reviews listed passes, except `cat <<'EOF' 2>&1 ; echo ok`, which tree-sitter-bash cannot read with a `;` after a heredoc operator and so stays blocked as unreadable.
- 8,000 commands sampled from the 124,912 before and after the review fixes: 387 → 389 blocked; the 2 new blocks set `-c core.hooksPath=/dev/null`.
- All 124,912 commands, round-3 fixes against the round-2 commit: 6,038 → 6,063 blocked. The 25 new blocks are 18 programs named by a variable the command gives no value (mostly `"$@"` in a helper function and loop variables like `$py`) and 7 scratch deletes in a command that also runs `read`, `unset` or the like.
- gate_pilot/test_gate_pilot.py against the new gate: the only new failure is the build 2 assertion that `echo "run sudo make install" > notes.txt` blocks as sudo, a text match this change ends.

Latency, median of 21 runs on a plain command: old gate 1 ms, new gate 41 ms, bare `python3 -c pass` 9 ms. The parser import is about 14 ms and the rule patterns about 7 ms. A new process is needed because no existing Python hook reads every Bash call with all 69 rules; it runs beside git-discipline-gate (58 ms), which already loads the same parser.

## Result

Shipped as a local pilot. The bar is read with beta_report.py: 0 harmful commands passed, and false blocks well under build 2.

## Watch

beta_report.py over the shadow and block logs, weekly, for a few weeks; then the work hook repo is rebuilt from this gate.

## Back-out

`git revert` the branch's commits: the shim and the gate's Python files go, and the generated gate comes back at the same path.

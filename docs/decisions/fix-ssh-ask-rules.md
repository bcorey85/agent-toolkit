# Ask before ssh, scp, sftp and rsync through permission rules

- **Status**: Accepted
- **Ticket**: none (user ruling, 2026-12-19)
- **PR**: `(pending)`
- **Date**: 2026-12-19
- **Reversibility**: two-way door — removing the `permissions.ask` list restores the old behavior

## TL;DR

Under auto mode, Claude Code ran ssh, scp, sftp and rsync with no prompt. The user ruled that it must ask before each one. The fix is 10 `permissions.ask` entries in `claude/.claude/settings.json`, not a Bash safety gate block.

## Problem

The Bash safety gate's `ssh_scp_rsync` and `rsync_remote` rules are in `TARGET_RULES` in `claude/.claude/scripts/lib/bash_gate_pilot.py`, so under auto mode they log the command and pass it to the auto-mode classifier. No `permissions` entry covered these tools, so the classifier could run a remote command or copy with no prompt.

## Decision

`claude/.claude/settings.json` gets a `permissions.ask` list after `deny`:

- `Bash(ssh)`, `Bash(ssh *)`, `Bash(scp *)`, `Bash(sftp *)`, `Bash(rsync *)`;
- the full-path forms `Bash(*/ssh)`, `Bash(*/ssh *)`, `Bash(*/scp *)`, `Bash(*/sftp *)`, `Bash(*/rsync *)`.

Per code.claude.com/docs/en/permission-modes, no mode auto-approves a tool matched by an explicit ask rule, auto mode included. Per code.claude.com/docs/en/permissions, ask rules match any subcommand of a compound command and match after wrappers such as `timeout` and `nice` are stripped.

## Alternatives rejected

- **Block in the Bash safety gate** — move `ssh_scp_rsync` and `rsync_remote` out of the pilot's `TARGET_RULES`, so the gate blocks them. The user chose a prompt, not a block: SSH stays usable once the user approves.
- **A sandbox or an SSH-key confirm step** — these would also catch ssh run inside a script. The user ruled them out on 2026-12-19 and shipped the ask rules only.

## Assumptions

- Valid while Claude Code prompts on an explicit ask rule in every permission mode, auto mode included.
- Valid while the wrappers Claude Code strips before matching include `timeout`, `time`, `nice`, `nohup`, `stdbuf`, `command`, `builtin` and `noglob`.
- Revisit if the gate pilot moves these rules back to a block, since a block would then sit on top of the ask.

## Watch out for

- **Scripts**: ssh run inside a script (`bash deploy.sh`, `python3 sync.py`) gets no prompt.
- `env ... ssh` and `sh -c 'ssh ...'` are not stripped wrappers, so they are not matched.
- The docs call ask rules a guard on the usual invocation, not a security boundary around the program.
- No test checks that the ask list is still present; a later settings merge could drop it without anything failing.

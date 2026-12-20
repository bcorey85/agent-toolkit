---
type: "Change"
change_type: "security"
title: "Ask before every ssh, scp, sftp and rsync command"
description: "Claude Code now asks before every ssh, scp, sftp and rsync command, in auto mode too, through permissions.ask entries in settings.json."
generated: {"by": "claude-code/claude-opus-5-5", "at": "2026-12-19T13:18:57-06:00"}
seq: 4
origin: "user"
kind: "user-rule"
components: ["rule/settings-json"]
evidence: ["user request"]
watches: []
test: ""
asked: "2026-12-19: the user ruled that Claude Code must ask before every ssh, scp, sftp and rsync command, auto mode included, shipped through a toolkit release"
proof: []
unmeasured: "A permissions entry is not a prompt rule the rule meter can grade; the user ruled on the behavior itself."
---

## Change

`claude/.claude/settings.json` gains a `permissions.ask` list, after `deny`: `Bash(ssh)`, `Bash(ssh *)`, `Bash(scp *)`, `Bash(sftp *)` and `Bash(rsync *)`, plus the full-path forms `Bash(*/ssh)`, `Bash(*/ssh *)`, `Bash(*/scp *)`, `Bash(*/sftp *)` and `Bash(*/rsync *)`. Claude Code now prompts before each of these commands in every permission mode, auto mode included.

The Bash safety gate's `ssh_scp_rsync` and `rsync_remote` rules sit in the pilot's `TARGET_RULES`, so under auto mode they log and pass the command to the auto-mode classifier. No permissions entry stood in for them, so SSH ran with no prompt. The gate and its pilot lists are unchanged: the user chose ask entries, not a gate block.

## Evidence

user request

Claude Code docs: code.claude.com/docs/en/permission-modes (no mode auto-approves a tool matched by an explicit ask rule) and code.claude.com/docs/en/permissions (ask rules match any subcommand; wrappers stripped before matching)

## Result

Each ssh, scp, sftp or rsync command waits for the user's answer before it runs. Per code.claude.com/docs/en/permissions (Wrappers), Claude Code strips `timeout`, `time`, `nice`, `nohup`, `stdbuf`, `command`, `builtin` and `noglob` before matching, so those wrapped forms (for example `timeout 5 ssh`) prompt, and so does a compound command such as `cd x && ssh h`. A full-path form such as `/usr/bin/ssh` prompts through the `Bash(*/ssh ...)` entries. `env ... ssh` and `sh -c 'ssh ...'` are not matched and get no prompt.

Not covered: ssh, scp, sftp or rsync run inside a script. The ask entries match the command Claude Code is handed, so `bash deploy.sh` or `python3 sync.py` that runs ssh inside gets no prompt. By the user's ruling of 2026-12-19, this change adds no sandbox and no SSH-key confirm step.

## Watch

-

## Back-out

Remove the `permissions.ask` list from `claude/.claude/settings.json`.

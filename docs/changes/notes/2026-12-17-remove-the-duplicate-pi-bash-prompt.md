---
type: "Change"
change_type: "fixed"
title: "Remove the duplicate Pi Bash prompt"
description: "Pi no longer shows a duplicate Bash confirmation, and unanswered permission prompts default to denial after two minutes."
generated: {"by": "pi/gpt-6.3-astra", "at": "2026-12-17T08:22:58-06:00"}
seq: 1
origin: "user"
kind: "fix"
components: ["script/permission-gate"]
evidence: ["interactive Pi hook-only replay", "interactive Pi timeout replay", "pi-permission-system configuration schema"]
watches: []
test: ""
queue: "783"
---

## Change

Remove the duplicate “Dangerous command” selector in every Pi mode without adding a replacement. The installed Bash safety hook and independent permission rules still apply.

Separately, set `pi-permission-system`’s top-level `promptTimeoutMs` to `120000` without changing its rules. With this setting, `pi-permission-system` denies each unanswered request after two minutes in both headless and non-headless sessions. In the TUI, a keypress while the prompt is open cancels that prompt’s countdown, so it does not time out at the original deadline.

## Evidence

In real Pi InteractiveMode PTYs with only the configured Bash hook active, both with `HERDR_HEADLESS=1` and with it unset, the hook denied `d=$(mktemp -d); trap 'rm -rf "$d"' EXIT` with `[rm_recursive_force]`. The literal `rm -rf /tmp/x` reached the inert Bash execution boundary. Neither proposal prompted, and neither removal command ran. Reaching that boundary does not imply approval from independent permission rules.

In real Pi InteractiveMode PTYs, an unanswered prompt for a harmless `env`-wrapped command was denied after about 120 seconds with `HERDR_HEADLESS=1` and with it unset. Pressing Down in a separate replay canceled the countdown, and the prompt stayed open until explicitly denied at 125 seconds. The next command printed `continued` in all three sessions.

## Result

The duplicate prompt is gone. The change still relies on the installed Bash hook for its safety checks; it does not make a missing or broken hook fail closed or remove prompts from other guards.

## Watch

-

## Back-out

Restore the duplicate extension and remove the top-level `promptTimeoutMs` setting.

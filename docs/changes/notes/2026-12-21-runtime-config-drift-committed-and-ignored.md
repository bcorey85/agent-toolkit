---
type: "Change"
change_type: "fixed"
title: "Agent config files that tools rewrite at runtime are committed in the tools' own form or ignored, so the release checkout stays clean"
description: "The hcom and herdr hooks the tools installed into the agy config are committed with no $HOME path, hcom_once.py is tracked, pi's settings.json is committed in pi's own layout, and pi's crash log and herdr's pi extension are ignored."
generated: {"by": "claude-code/claude-opus-5-5", "at": "2026-12-21T09:00:00-06:00"}
seq: 1
origin: "user"
kind: "fix"
components: ["shared/agy-config", "shared/pi-config"]
evidence: ["release checkout at v1.12.0 showed 3 modified and 2 untracked files written by agy, hcom, herdr and pi"]
watches: []
test: ""
proof: []
asked: "2026-12-21: asked by the user (local changes must go through branch, merge, release)"
overlap: "none"
---

## Change

- `gemini/.gemini/config/hooks.json`: keeps the `hcom-lifecycle` hooks hcom installed and the `herdr` session hook, in the key order agy writes. The herdr hook ran `/home/brandon/.gemini/config/hooks/herdr-agent-state.sh`; it now runs `./hooks/herdr-agent-state.sh` when that file exists and prints `{}` when it does not.
- `gemini/.gemini/config/hooks/hcom_once.py`: tracked. hooks.json already called it, but it lived only on one machine.
- `gemini/.gemini/antigravity-cli/settings.json`: keeps the `hcom` and `uvx hcom` allow rules; `trustedWorkspaces` stays out, as `agy-settings-fold` already does.
- `pi/.pi/agent/settings.json`: committed in the layout pi writes (one key per line, no final newline) with pi-permission-system 52.0.0, so pi's next save does not show as a change.
- `.gitignore`: `pi/.pi/agent/crashes.json` and `pi/.pi/agent/extensions/herdr-agent-state.ts`.

## Evidence

The release checkout at v1.12.0 showed 3 modified and 2 untracked files written by agy, hcom, herdr and pi.

## Result

A fresh release checkout stays clean after the tools run.

## Watch

None.

## Back-out

Revert this change.

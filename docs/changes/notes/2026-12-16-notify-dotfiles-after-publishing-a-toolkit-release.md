---
type: "Change"
change_type: "fixed"
title: "Notify dotfiles after publishing a toolkit release"
description: "Published releases notify dotfiles to check the newest semver tag instead of waiting for a daily schedule."
generated: {"by": "pi/gpt-6.3-astra", "at": "2026-12-16T21:09:45-06:00"}
seq: 3
origin: "session-report"
kind: "fix"
components: ["script/toolkit-release"]
evidence: ["offline workflow replay"]
watches: []
test: ""
queue: "769"
---

## Change

After publishing, the release workflow mints a GitHub App token with Contents write for dotfiles only and sends the toolkit-release event. Dotfiles PR #156 added the receiver and an hourly fallback.

## Evidence

Both workflows parsed. A stubbed GitHub CLI received the expected event after publication, including a retry that reused a tag. A rejected request returned a nonzero exit code.

## Result

Notification failure fails the run without removing the release. If only notification failed, rerun the pin workflow rather than cutting another release. Live delivery awaits the next release.

## Watch

-

## Back-out

Remove the token and notification steps. Dotfiles still checks hourly and accepts manual dispatch.

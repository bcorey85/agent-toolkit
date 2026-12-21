---
type: "Change"
change_type: "fixed"
title: "Drop duplicate plan-format preamble and cap coder-core fallback read"
description: "Removes four unparsed duplicate intro headings from plan-format.md while keeping Phase Status hoisted at the top of spec-template.md, and stops coder-core fallback reads before Plan Deviations."
generated: {"by": "antigravity/gemini-neon-medium", "at": "2026-12-20T18:52:37-06:00"}
seq: 8
origin: "user"
kind: "fix"
components: ["shared/plan-format", "skill/eng-spec", "skill/coder-core"]
evidence: ["user ruling", "static parser check"]
watches: []
test: ""
queue: "873"
---

## Change

Removes `## Overview`, `## Current State Analysis`, `## Desired End State`, and `## Implementation Approach` from `claude/.claude/skills/_shared/plan-format.md`, which duplicated `spec-template.md` headings when embedded under `## Implementation Plan`. Updates `claude/.claude/skills/eng-spec/templates/spec-template.md` to go straight into `## What We're NOT Doing`, `## Acceptance Criteria`, and `Phase 0`..`Phase N` while keeping `## Phase Status` hoisted at the top. Updates `claude/.claude/skills/coder-core/SKILL.md` so non-packet fallback reads stop at `## Testing Strategy` instead of running into `## Plan Deviations`.

## Evidence

Static scan of `claude/.claude/scripts/` confirmed no parser reads the four removed headings (`What We're NOT Doing` is kept and parsed by `plan_sections.py` and `spec_surfaces.py`). `coder_packet.py` already bounds `Testing Strategy` and excludes `Plan Deviations`.

## Result

Specs written by `/eng-spec` no longer repeat a second intro block below `## Implementation Plan`, and non-packet coder fallback reads no longer pull `## Plan Deviations` into context.

## Watch

-

## Back-out

Restore the four headings in `plan-format.md`, the prior comment in `spec-template.md`, and `onward` in `coder-core/SKILL.md`.

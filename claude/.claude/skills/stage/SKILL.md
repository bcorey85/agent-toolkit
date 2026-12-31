---
name: stage
description: Mechanically stage the invariant-verifiable slice of a working-tree diff and tier the rest into an ordered reading queue. A deterministic classifier (no model verdicts) auto-stages only the SAFE tier — mechanical changes with a checkable invariant (re-export barrels) — and orders everything else by blast radius. Use when the user says "stage", "/stage", "what should I read", or is facing a large agent-written diff. Sizing triage (`/triage`) belongs to the triage skill.
---

# Stage

## Arguments

None required. `no-stage` — classify and report only; stage nothing.

## Instructions

### Phase 1: Run

Run once from the repo being staged:

```bash
node <skill-base-dir>/scripts/stage.mjs --run
```

Add `--no-stage` when the argument `no-stage` was given or the user only asked what to read. The call prints the finished `## Stage` report plus a `jump-queue` block.

The classifier is the single source of truth for tier + risk — never reclassify, promote to SAFE, or soften ESCALATE (disagreements go in the report). A non-zero exit means nothing was staged by this run: report the message and stop.

### Phase 2: Jump list

The `jump-queue` block holds one JSON row per queue entry that has a `line` (`tier`, `path`, `line`, `reason`), in reading order. Entries without a `line` (deleted files) are not in it.

Read `~/.claude/skills/_shared/nvim-jump.md`, then make one `hunk-notes` call for the whole list: each row at its `line` with `--note "<TIER>: <note>"`. Write the note in plain words from the diff and the builder's report:

- **READ and ESCALATE**: up to three short sentences: what the file is for and what changed in it; why it needs a human read (the decision, risk or assumption in it, and for ESCALATE the row's `reason`); what to check.
- **SKIM**: what changed, in a few words.
- **A file that only declares types**, in any tier: also say so and name what uses it.

### Phase 3: Report

Lead the reply with the `## Stage` report from the script. Past one screen, save it whole in `<git-dir>/stage-report.md` and print it as `display.md` says. Add one line per disagreement with a tier. If M is small, say so plainly. Do not recompute N, M or the log row.

### Phase 4: Calibration hook

Report a bug found later in a mechanically staged file through `/escape`; do not supply a gate field. On escape, the class leaves `stage.mjs` until fixed — tiers tighten on evidence, never loosen without it.
# Shared Plan Format (single source of truth)

The implementation-plan artifact contract. Producer `/eng-spec`; consumers `/code` (phase gates), `/close-branch` (reconciliation), humans.

## Risk tiers (assigned per phase, recorded on its Phase Status line)

- `high`: touches migrations or data mutation, auth/security surface, public
  API contracts, irreversible operations, or cross-service boundaries.
- `low`: internal logic, UI, tests, easily-reverted config.
- When in doubt, `high`; untagged = high. The tag says how closely to read; `/code` stops for the human after every phase.

## Format rules (hard)

- Keep `## Phase Status` with `(risk: low|high)` on every row.
- A phase that cannot start until an outside event (another branch merged, a flag turned on) appends `— gate: <condition>` to its Phase Status line. At a gated phase `/code`:
  - stops before it and names the condition;
  - unless the task text already holds the release, as `/code` defines it: then the phase starts, and its stop names that release.
- A phase moved to another ticket is marked `- [-] Phase N: <title> — moved to <KEY>`. A `## Plan Deviations` line names `Phase N` and `<KEY>` with the user's sign-off (who and when). `/code` never runs it, and `/close-branch` does not check it.
- Before planning a ticket AC's check, read `~/.claude/skills/_shared/ac-proof.md` for the proof it needs. One a unit test can practically check gets one test in the plan, an existing one where that file accepts it. One only an integration or end-to-end test can check gets that test. One only a person can check is listed under `## Manual only` in `acceptance-criteria.md` with the reason, and its phase's Manual Verification holds the scenario. One no test can apply to stays in its section with `No test applies: <reason>` on the next indented line. Non-ticket criteria there (such as damage-path additions) get no test. A phase with no behavior keeps its checks in Automated Verification.
- <!-- required-tests -->Only a ticket AC requires a test: one, for its happy path, at the boundary a user or caller reaches; an existing one counts. With no ticket, the request stands in. Nothing the plan or a session adds requires one. Any other test is optional, and only for a failure (1) reached in normal use, (2) likely, (3) costly (data loss, security, crash, wrong result, blocked flow).<!-- /required-tests --> A plan lists the required tests and no others.
- Every other behavior of a phase is stated in Changes Required, with no test listed. A test checks one behavior: a second input on the same path is not a test, and a case table never holds one. The exact value where a rule flips, such as an upload of exactly the size limit, is a behavior of its own: state it.
- A rule is tested at one layer. Each other entry point that applies it gets at most one wiring test.
- Plan one working commit per review: trigger → result → proof. First only the happy path or simplest ticket criterion. Prove the actual effect then (for a write, inspect saved contents, not just the reply). Prevent wrong writes, sends, deletions and disclosures now or block safely. Show what waits, why safe and any rollout limit.
- Group later cases by decision and consequence, costliest when wrong first. Combine tiny variants; split by state or caller, never layer. Later proofs may show distinct outcomes, never substitute for the first proof. No parallel builds before the first result.
- Bring shared pieces with first use. Only a rollout, parallel lane or public promise needing them earlier warrants a prerequisite: prove compatibility, then actual use. Freeze agreed contracts at approval; surface changes as Plan Deviations.
- If existing code blocks the first loop, first reshape one rule with current callers. Prove unchanged outcomes and failures. No future helpers.
- Once the files are listed, estimate feature additions plus deletions per file from the real length of a like file, never backwards from a limit. Status rows add them up; a branch stays under 2,000. Aim for ~200 per sitting, prep included through loop one. Tests separately; fit both in one read. Recut past ~10 substantive files or half the branch in commit one, the first two or through the first result. Trim to one caller and outcome, never safeguards. If inseparable, append `— atomic: <size and why>`. Never pad.
- Verify infrastructure-only steps fully in Automated Verification; state `Manual Verification: N/A (infra-only)`.
- Success Criteria give observable assertions and real project commands.
- Each Automated Verification item takes one of three shapes:
  - One backticked command that starts with a program on PATH plus at least one argument, or with an executable file in the repo (`./check`, `scripts/check`). Write the command plainly, never wrapped in `sh -c` or `bash -c`: the shell hook blocks the wrapper, and `/code` refuses it. A check that needs a pipeline goes in an executable repo script.
  - `N/A` with the reason.
  - A `**CI-verified**:` or `Human-only:` tag for a check that runs in another place.
  - An `**Agent-run**:` tag for a check an agent runs locally that the plan check must not run (real-data timing that waits on an orchestrating session slot, a run against the live home):
    - `/code` never runs it.
    - An Agent-run item is run by the session or by `/close-branch`, which records its output.
    - A `done` verifier row for it needs non-empty evidence.
    - `/code`'s close needs an evidence text for its open box.
- An `rg`/`grep`/`git grep` item:
  - is a ban (exit 1, no match, holds it);
  - unless its text says it checks presence ("present", "exists", "contains", "finds"), where exit 0 passes;
  - ban wording ("no match", "absent", `! rg`) wins.
- A wrapped search such as `test -n "$(git grep ...)"` is judged by its exit code.
- A command must end by itself: never `tail -f`, `watch`, `sleep`, an editor or `claude`.
- A phase whose change leaves a repo check failing until a later phase lands writes one line per check in its section: ``Expected red: `<command>` until Phase <id>``.
  - `<command>` is the repo's CLAUDE.md `Quality check:` command or one of its `&&` steps, copied exactly.
  - `<id>` is a later phase in Phase Status.
  - The review's full check leaves that check out until Phase `<id>` is done.
  - The plan check refuses any other form.
- With a tracked glossary, `spec.md` has `## Domain Language`; a word ruling is ``Word ruling by <who> at <YYYY-MM-DD>: use `<word>`[, not `<retired>`[, `<retired>`...]][ in output]``. `plan_check.py` checks both.
- Each new unit's `## Reuse Map` line carries its search (architect-core Reuse Map); `plan_check.py` reruns it and fails a count that differs.
- Name every file a phase changes in a `**File**:` or `**Files**:` entry of its own section: a file only a later phase's entries name is closed to this phase's coders.
- Manual Verification items are DRIVEABLE scenarios — exact command, request,
  or interaction plus expected result. Items only a human can judge (visual
  polish, UX feel) must say so explicitly so they route to the human-only
  list.
- Every plan ends with the mandatory Close pass phase from
  `~/.claude/skills/_shared/closing-phases.md`, appended after the last feature
  phase and numbered continuously — in `## Phase Status` and as a full Phase section.
- A feature phase lists only its own tests: those it adds or changes, and the named tests of the callers and
  screens it can affect. A wider regression run (a whole app, a whole suite, every browser test of a file) goes in
  the Close pass section. The close runs only its changed parts and leaves the rest to CI, or reports it as not run.
  `plan_check.py check --final` refuses a whole app or suite in a feature phase.

## Reading a plan

Rule: the `## Read the plan phase-scoped` section of `~/.claude/skills/coder-core/SKILL.md`.

## Template

Header links: whichever upstream artifacts exist. Do not invent links.

```markdown
# [Feature Name] Implementation Plan

**Ticket**: [path or key]
**Date**: YYYY-MM-DD
[optional upstream artifact links]

## Phase Status

- [ ] Phase 1: [first working result] (risk: low|high)
- [ ] Phase 2: [related cases] (risk: low|high)

- [ ] Phase N: Close pass — /close-branch review, fixes, criteria, checks, walk (risk: high)

## What We're NOT Doing

[Scope boundaries]

## Acceptance Criteria

<!-- Behavioral tickets only. `spec-criteria` alone writes stable ids in Phase 6 step 17, before coding. Link only; no ids in code. -->

- **Criteria file**: `acceptance-criteria.md` beside the plan

A test covers an AC by its behavior, never by a marker: it asserts at the public boundary a user or caller reaches, never an internal function. **No mocks inside such a test.**

## Phase 1: [Name]

### Overview

[What this phase accomplishes]

### Changes Required:

#### 1. [Component/File]

**File**: `path/to/file.ts`
**Changes**: [behavior, affected callers and required contracts or invariants. Show exact code only where requirements or cross-phase coordination depend on it.]

Separate tests to run unchanged from tests to add or change. Reuse coverage that catches the failure. For gaps meeting the Format rules, name the test file and observable result. Prefer existing fixtures over new machinery. Pin helper internals, syntax or wording only when contractual.

The coder must deliver all planned tests.

### Success Criteria

A phase that delivers an AC states the behavior in its own
words here — never the AC's id. The Close pass is what maps
criteria to tests.

#### Automated Verification:

- [ ] **Build-verified**: build succeeds with zero errors — `<project build cmd>`
- [ ] **Test-verified**: [a test Format rules allow] passes — `<project test cmd>`
- [ ] **Lint/type-verified**: no new errors — `<project lint/typecheck cmd>`

<!-- Only when this phase leaves a Quality check step failing until a later phase: -->
Expected red: `<Quality check step>` until Phase <later id>

#### Manual Verification:

- [ ] **Manual-verified**: [scenario] — "hit [endpoint/UI flow], confirm [expected behavior]"

---

[Same structure per remaining phase...]

## Testing Strategy

[Approach only.]

## Plan Deviations

<!-- Created on first deviation; absent until then. One dated entry per resolved PLAN-IMPACT (assumed → found, decision, owner). `/close-branch` reconciles against the plan AS AMENDED here. -->

## References

- [upstream artifact paths]
```

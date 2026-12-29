---
name: triage
description: Read-only sizing pass on one incoming issue — pull the ticket, bound the surface, give an LoE bucket, and route to /eng-spec, /code, or /debug.
disable-model-invocation: true
allowed-tools:
  [
    Bash,
    Read,
    Glob,
    Grep,
    Agent,
    Skill,
    mcp__jira__getJiraIssue,
    mcp__claude_ai_Atlassian__getJiraIssue,
  ]
---

# Triage — size it, then route it

One issue in, one routing verdict out — a **decision aid upstream of planning** (`/eng-spec` alone designs). Never designs, writes files, or touches code.

## Step 1: Get the issue

First match wins:

1. **Jira key/URL** in `$ARGUMENTS` or branch name → `Skill(pull-ticket)`. No MCP → continue on user text; none → stop.
2. **A `/pull-ticket` result already in the thread** → use it, don't re-fetch.
3. **Free text, a file path, a Slack/PR quote** → that is the issue. No ticket required.
4. **Nothing** → ask: "What am I sizing? Paste the ticket, link, or a description."

## Step 2: Bound the surface — HARD CAP

The estimate comes from knowing **which files change**, not from understanding how to change them.
Stop the moment you can name them.

- **≤8 read-only tool calls**, or **one** `Explore` dispatch (`model: "haiku"`) when the surface is
  genuinely unknown. Not both, never a second Explore.
- Grep entry points + nearest shipped analogue (that IS the estimate). Excerpts, not whole files.
- Hit the cap without a clear surface → that IS the finding: confidence `low`, and the unknown
  goes in the output.
- Do not run tests, do not reproduce the bug, do not read the whole module.

## Step 3: Size it

| Bucket | Shape | Default route |
| --- | --- | --- |
| **XS** | One value, string, flag, or line. Files already named. | `/code +fast` |
| **S** | One file or one layer. No new interface. | `/code` |
| **M** | Several files, interfaces already exist, approach is obvious. | `/code` |
| **L** | Crosses layers, or a new data/API shape, or an unresolved design fork. | `/eng-spec` + depth (below) |
| **XL** | Migration, or the ask is really several features wearing one ticket. | Split first, then `/eng-spec` + depth per piece |
| **?** | Bug whose root cause is unknown. | `/debug` first, re-triage after |

**Buckets are surface + uncertainty, not hours.** Hours only if asked — as a range naming what blows it.

### Overrides — these beat the table

- **Force `/eng-spec` DEEP** for a new or changed auth or tenancy boundary: who can call, what they can do, or which data they can access. Check actual access even if the guard is reused.
- **Size unchanged access by the table.** An AC preserving an existing guard or tenant scope adds no override. Paging an existing admin read using the established paging contract stays `/code` if otherwise S/M.
- **Force `/eng-spec`**: unresolved design fork; money or migration in surface; untestable-as-written AC.
- **Force `/debug`** on symptom-without-cause. An unestimated bug is unestimatable — say so.
- **Never upgrade on size alone**: a mechanical sweep across 40 files (rename, config, codemod) is still `/code`. Volume is not design.
- **Never downgrade on a confident-sounding ticket**: weigh the surface you found, not the prose.

### Depth — `/eng-spec` routes only, appended to the route

- **DEEP** for a migration, new dependency, or destructive action (reclaim/expire/evict/revoke/invalidate).
- A new endpoint forces **DEEP** unless it is read-only and matches a sibling's permissions, callers and scope.
  This exception affects only the endpoint trigger. Still size new data/API shapes and design forks by the table.
- Unless DEEP is forced, use **STANDARD** for a single layer or ≤3 phases, **DEEP** otherwise.
- Triage never emits GO-LEAN (trivial surface routes `/code`; leanness is
  `/eng-spec` Phase 3's call).

## Step 4: Report — explain the estimate and route

Use the ticket and Step 2 excerpts. Give one concrete example. Distinguish reported symptoms from
what the code confirms. If evidence is missing, name the gap rather than inventing a cause or count.

### <KEY or slug> — <requested outcome>

**Problem and impact:** What happens today, when it happens and who it affects.

**Evidence:** Point to the relevant path and symbol, ticket example or observed numbers.

**Expected change:** Contrast the outcome for the same example. Name what must stay unchanged.

**Scope: <XS|S|M|L|XL|?> · confidence <high|med|low>.** Explain what drives the size and confidence.
List the affected paths with each one's responsibility. Group mechanical repeats.

**Decisions and risks:** State the trade-off, who owns any open decision and what could change the
estimate. Omit this section if none applies. If blocked, the question that unblocks sizing comes last, just before the route line.

**Verification:** Describe one observable check that distinguishes the requested outcome from today's
behavior. Do not run it or claim a result.

End with this line, including depth only for `/eng-spec`:

→ <route>[ <depth>] — <why this route fits the scope and uncertainty>

## Step 5: Hand off

Offer the recommended route first, an adjacent one second, and `just the estimate` (stop). On choice:

- `/code`: offer and invoke a fresh task, not `resume` or a bare key. Use `/code Implement in <absolute repo root>: <resolved task details and constraints>. Acceptance criteria: <all supplied ACs>. <ticket key if any>`. For XS put `+fast` immediately after `/code`.
- `/eng-spec`: pass the key or issue text and depth.
- `/debug`: pass the key or issue text.

When the routing is L/XL and **no ticket exists**, add one line offering `/create-ticket` before the
spec.

## Arguments

$ARGUMENTS

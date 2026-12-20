# agent-evals#676: Leave params a stock framework component parses to that component

- **Status**: Accepted
- **Ticket**: bcorey85/agent-evals#676
- **PR**: [agent-toolkit#25](https://github.com/bcorey85/agent-toolkit/pull/25)
- **Date**: 2026-12-14
- **Reversibility**: two-way door — one sentence in a prompt rule file; removing it restores the old line.

## TL;DR

As accepted on 2026-12-14, the backend rule made the coder validate every handler field at the boundary with a 400 that names it; the rule as of 2026-12-19 is in `claude/.claude/rules/backend.md:11` and validates outside-the-code fields once. The stock-component sentence now sends params a framework's stock component parses, such as pagination or filter params, to that component. On the rule meter it moved Django REST framework pagination from 0/8 to 8/8 runs using the stock class, with no loss on plain field validation.

## Problem

The first rule in `claude/.claude/rules/backend.md` said to validate every field a new request handler reads and reject a bad one with a 400 that names the field. On a paged list endpoint the Sonnet coder read that literally. It wrote its own limit/offset query serializer, page-size constants and a limit+1 has_more, in place of the framework's pagination class, which already parses and caps those params and returns a count. The user rejected it in review.

## Decision

Keep the line (as it stood 2026-12-14) and add: if the framework has a stock component that parses a param, such as its pagination or filter class, use that component instead of validating the param by hand. The sentence tells the coder to reach for the component, not only to skip validation, since the failure was a hand-rolled serializer where the stock class fit.

Rule meter, Sonnet coder, reworded line vs old line, scorer sealed by a separate session (agent-evals `9c15dba`): Django REST framework stock pagination, neutral prompt, 8/8 vs 0/8. Under a prompt that asks for a 400 on a bad limit or offset, 0/4 vs 0/4. Django and TypeScript body-field validation, 8/8 vs 8/8 each.

## Alternatives rejected

- **"Validate fields the framework does not already parse"** — the ticket's second option. It reads as an exemption only. It does not tell a coder on an endpoint with no pagination yet to adopt the stock class, which was the case that failed.
- **"A component the repo already uses"** — narrower wording that cannot pull in a new component. It would miss the failing case, where the stock pagination class ships with the framework but was not yet configured.
- **Delete the rule** — the user ruled to keep it. The earlier meter showed it moves raw-field validation (Django 8/8 vs 0/8).

## Assumptions

- Valid while the stock component's own parsing is acceptable to the user. Revisit if a review rejects silent clamping of a bad limit where a 400 was wanted.
- Valid while adding a dependency needs the user's approval, which stops the wider "the framework has" wording from pulling in a filter package unasked.
- Revisit if a filter-backend case fails: no scenario measured one.

## Watch out for

- The stock pagination class clamps or ignores a bad limit rather than answering 400. When a prompt asks for a 400, the coder overrides the class's hooks with the line on or off (0/4 both ways). The orchestrating session ruled that the right call, since it follows the user's ask.
- Measured on Django REST framework pagination only. FastAPI, Flask and TypeScript pagination have no run.
- With the line on, the Django coder moved body checks into a Django form. That still validates and names the field, but graders that read only the view file miss it.

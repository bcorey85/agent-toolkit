---
type: "Change"
change_type: "changed"
title: "Run headless review transitions in process and resolve completion once"
description: "The review driver calls the core directly. Phase and wait now make one decision about the driver result."
generated: {"by": "pi/gpt-6.3-astra", "at": "2026-12-19T10:06:58-06:00"}
seq: 2
origin: "user"
kind: "fix"
components: ["skill/review", "skill/code"]
evidence: ["review_driver.py --findings and --resume", "review_core.py rule and check-final"]
watches: []
test: "tests/scripts/test_review_driver_resume.py::ReviewDriverResumeTest.test_resuming_after_the_last_ask_is_rejected_keeps_the_ruled_run_when_findings_are_passed_again"
asked: "2026-12-19: The user selected the headless review refactor, accepting the loss of per-command isolation and keeping the public CLI and the live review workflow."
queue: "806"
---

## Change

Start or resume before dispatch. Pass findings and skips directly to the same operations as the CLI. Choose the response action once before writing rows and the checkpoint. Share the completion decision without giving a phase the direct wait's exemption from PID freshness.

Keep review_core.py as the public command. Only command-line callers load review_core_cli.py to parse arguments, decode files and print results.

## Evidence

Before the change, a seeded ask paused review_driver.py. Rejecting it with review_core.py rule left the check for --resume. The driver rebuilt CLI arguments and sent each operation through a new process. A phase without a result checked again while reporting failure.

## Result

In a separate before-and-after CLI comparison, the same commands returned byte-identical JSON and saved the same final state. An unchanged check-final left its modification time intact. Claude, agy and Pi retained their protected file lists. Completion reads an eligible result at most once; failure reporting never rereads it.

## Watch

-

## Back-out

Revert the core, driver and completion changes together.

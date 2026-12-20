---
type: "Change"
change_type: "fixed"
title: "Share verification decisions across gates and receipts"
description: "Verification keeps one added-path inventory, one directory-placement rule shared by check scope and receipts, ordered Cargo arguments and one local entry filter. Stored fingerprints and check selection stay the same."
generated: {"by": "pi/gpt-6.3-astra", "at": "2026-12-20T10:07:35-06:00"}
seq: 7
origin: "user"
kind: "fix"
components: ["script/reviewed-tree", "script/check-scope", "script/gate-commands", "script/local-check"]
evidence: ["tests/scripts/test_tree_fingerprint.py", "tests/scripts/test_full_check_receipt.py", "tests/scripts/test_coder_gate_scope.py", "tests/scripts/test_gate_commands_packages.py", "tests/scripts/test_local_check.py"]
watches: []
test: ""
queue: "858"
---

## Change

The fingerprint keeps one inventory keyed by added path, with a kind and an object ID where applicable. Check scope and receipt progression use the same bare `cd` placement rule. Cargo commands merge targets before shell quoting. Machine-local settings use the same main-checkout filter.

## Evidence

The existing fingerprint cases compare the whole tree and the tree without the task directory against stored digests. The receipt, coder gate, package and local check cases cover command placement, target order, shared helpers and linked worktrees.

## Result

All 165 focused tests passed, including the two stored digests. A package folder flag still applies only to its command. When Cargo tests are derived, a shared integration-test helper replaces narrower derived test commands for that crate with one `cargo test --tests` run.

## Watch

-

## Back-out

Revert the four verification script changes together. No stored record needs conversion.

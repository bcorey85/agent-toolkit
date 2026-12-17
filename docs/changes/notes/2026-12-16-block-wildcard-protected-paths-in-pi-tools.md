---
type: "Change"
change_type: "fixed"
title: "Block wildcard-protected paths in Pi tools"
description: "The Pi path guard blocks wildcard-protected files before tool execution, including nested PEM files."
generated: {"by": "pi/gpt-6.3-astra", "at": "2026-12-16T22:23:46-06:00"}
seq: 5
origin: "session-report"
kind: "fix"
components: ["script/protected-paths"]
evidence: ["local SDK regression", "local SDK replay"]
watches: []
test: "tests/pi-protected-paths.test.mjs::ordinary Pi write blocks a nested PEM path before creating it"
queue: "770"
---

## Change

The guard matches filenames at any directory depth, including hidden names and root-relative, dot-slash, and absolute paths. Filename stars stay within a path component and can be separated by literals, as in `*.tfstate.*`. Double stars are supported only as a leading `**/`, and dots are literal. Exact home paths, protected prefixes and descendants, and nested `.env` suffixes keep their protections. Unavailable or invalid rules stop guarded calls.

## Evidence

With Pi 1.10.0, the regression failed before the fix: an ordinary write to `some/dir/key.pem` created the dummy file. After the fix, the same test passed: the guard denied the write and did not create the file.

An offline SDK replay also blocked hidden PEM paths, credentials, Terraform backups, tagged moves and removals, and targets with protected symlink entries. Safe text files and `key.pem.txt` remained writable.

## Result

Ordinary and tagged tools share the same path rules. The stock Hashline applier still reports a downstream `Bun.hash` error on permitted tagged edits under Node; the guard does not adapt it.

## Watch

-

## Back-out

Revert the path matcher and target-role changes in the protected-paths extension.

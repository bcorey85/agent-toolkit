---
type: "Change"
change_type: "fixed"
title: "Numbered Chrome profile stores are refused by the credential read hook"
description: "The credential read hook refuses Login Data, Cookies and Web Data in a numbered Chrome profile, and no longer prints a grep warning on each Read."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-23T01:19:57-06:00"}
seq: 1
origin: "hillclimb"
kind: "fix"
components: ["script/block-credential-read"]
evidence: ["about 40 readers of one hillclimb run recorded the grep warning", "a made-up Profile 12 path passed the old hook on 2026-12-23"]
watches: []
test: "tests/scripts/test_block_credential_read.py::BlockCredentialReadTest.test_a_numbered_chrome_profile_store_is_refused_with_no_grep_warning"
queue: "1005"
---

## Change

Both Chrome patterns in block-credential-read.sh match the profile number with [0-9] in place of a backslash-d.

## Evidence

GNU grep -E reads a backslash-d as the letter d and warns about a stray backslash. The numbered-profile alternative never matched, so those stores could be read.

## Result

The hook refuses the three stores in a numbered profile and prints nothing on stderr. No other pattern changed.

## Watch

-

## Back-out

Revert the commit. The hook comes from the work repo's CB Security Hooks package, so that package needs the same fix or a reinstall undoes this one.

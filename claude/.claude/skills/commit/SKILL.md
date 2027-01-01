---
name: commit
disable-model-invocation: true
description: Draft a commit message from the STAGED changes and commit; push only when asked. Use for "commit" or "commit and push".
allowed-tools: [Bash]
---

# Commit

Commit staged changes in one pass.

The user stages, never you; a skill may have staged files, such as removals. Take the message from the staged diff only.

With a ticket key in the branch, use the subject that § Git of `~/.claude/orchestration.md` gives, otherwise conventional commits (`type(scope): description`). Each commit, the first too, describes its own change.

## Instructions

1. Staged diff stat plus status short.
2. **Nothing staged:** tell the user to add first. Stop.
3. **Secret scan (blocking)**: run `git diff --cached -G'(AKIA[0-9A-Z]{16}|BEGIN (RSA|EC|OPENSSH|DSA|PGP) PRIVATE KEY|ghp_[A-Za-z0-9]{36}|github_pat_[A-Za-z0-9_]{20,}|sk-[A-Za-z0-9]{20,}|xox[baprs]-[A-Za-z0-9-]{10,}|AIza[0-9A-Za-z_-]{35}|sk-(ant|proj)-[A-Za-z0-9_-]{20,}|[sr]k_(test|live)_[A-Za-z0-9]{10,}|whsec_[A-Za-z0-9]{20,})' --name-only`. Any file listed → stop without a commit: name the files, never the values, and tell the user to move the secret out. With `gitleaks` installed, use its staged scan instead.
4. Create the commit. Pass the message by heredoc: `git commit -m "$(cat <<'EOF' ... EOF)"`.
5. **Push** only when the user says push: `python3 ~/.claude/scripts/tools/push_branch.py <repo>`.
6. Report commit hash, branch and any push result.

## Arguments

$ARGUMENTS

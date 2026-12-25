#!/usr/bin/env bash
# resolve-task-dir.sh — resolve the /eng-spec task directory under docs/plans/ or the git-dir plan root
# Shared by /close-branch, /code, /adr, /eng-spec (--home) and the test-reviewer agent. Do NOT reimplement inline.
#
# docs/eng-specs/ is the pre-rename root; both are searched so repos that have
# not migrated keep resolving. Drop the legacy root once none remain.
#
# A new plan folder always goes in docs/plans/<slug> at the repo top level, committed on the branch.
# /close-branch follows the ADR decision and runs guarded deletion before saving local done.
# Lookups also search the retired git-dir root,
# <git dir>/claude-plans/ (`git rev-parse --path-format=absolute --git-dir` of the current folder),
# so plan folders made there before still resolve. Lookups print docs/plans paths relative and
# git-dir paths absolute; --home always prints absolute.
#
# usage: resolve-task-dir.sh [<path-or-ticket>]
#        resolve-task-dir.sh --home <slug>
#        resolve-task-dir.sh --branch-home
#   <path>    existing directory -> used directly
#   <ticket>  e.g. ABC-400 (case-insensitive) -> glob docs/plans/ABC-400-*/
#             (task dir), then the same under docs/eng-specs and the git-dir root,
#             else docs/plans/ABC-400*.md (legacy flat plan)
#   (empty)   infer ticket from the current branch name (TICKET-NUM-prefix); a branch with no ticket prefix
#             resolves the folder --branch-home names when it exists, else the docs/plans folder the branch
#             added since its base (tools/branch-base), untracked ones included
#   --home    <slug> is non-empty, not '.' or '..', no '/'.
#             Prints, ABSOLUTE, where a new plan folder for <slug> goes: <top>/docs/plans/<slug>.
#             Outside a git repo: $PWD/docs/plans/<slug> when ./docs/plans exists, else exit 2
#   --branch-home  --home for the current branch: its ticket prefix, else the branch name with each '/' as '-'.
#             Exit 4 on a detached HEAD or outside a git repo.
#
# exit 0: exactly one task DIRECTORY match, printed on stdout. The plan inside
#         it is plan.md (spec.md in older folders); the ticket is 00-ticket.md. (--home: the path.)
# exit 5: no task dir, exactly one legacy flat plan FILE, printed
# exit 3: multiple matches, or several folders the branch added, all printed on stdout (caller asks the user)
# exit 4: nothing resolvable (caller asks the user for a path)
# exit 2: --home with a bad slug, or with no docs/plans and no git repo
set -euo pipefail

# Print the directories the globs match: one exits 0, several exit 3. None returns.
print_dir_matches() {
  local count=0 found="" d
  for d in "$@"; do
    [ -d "$d" ] || continue
    count=$((count + 1))
    found="${found}${d%/}
"
  done
  case "$count" in
    0) return 0 ;;
    1) printf '%s' "$found"; exit 0 ;;
    *) printf '%s' "$found"; exit 3 ;;
  esac
}

# Print the task folders under docs/plans, one per line, that the branch added since its base and that still exist.
folders_the_branch_added() {
  local base_line base added_files name
  base_line=$(bash "$(dirname "${BASH_SOURCE[0]}")/branch-base" 2>/dev/null) || return 0
  base=$(git merge-base "${base_line% *}" HEAD 2>/dev/null) || return 0
  added_files=$(
    git diff --relative --no-renames --name-only --diff-filter=A "$base" -- "$specs"
    git ls-files --others --exclude-standard -- "$specs"
  )
  printf '%s\n' "$added_files" | sed -n "s|^$specs/\([^/]*\)/.*|\1|p" | sort -u | while IFS= read -r name; do
    # A folder the base already holds is another task's, even when the branch added a file to it.
    git cat-file -e "$base:./$specs/$name" 2>/dev/null || printf '%s\n' "$specs/$name"
  done
}

specs="docs/plans"
legacy="docs/eng-specs"

git_dir=$(git rev-parse --path-format=absolute --git-dir 2>/dev/null || true)
plans_root=""
if [ -n "$git_dir" ]; then
  plans_root="$git_dir/claude-plans"
fi

arg="${1:-}"
ticket=""
slug=""
if [ "$arg" != "--home" ] && [ "$arg" != "--branch-home" ] && [ -d "$arg" ]; then
  printf '%s\n' "${arg%/}"
  exit 0
elif [[ "$arg" =~ ^[a-zA-Z]+-[0-9]+$ ]]; then
  ticket=$(printf '%s' "$arg" | tr '[:lower:]' '[:upper:]')
elif [ "$arg" != "--home" ]; then
  branch=$(git rev-parse --abbrev-ref HEAD 2>/dev/null || true)
  if [[ "$branch" =~ ^[a-zA-Z]+-[0-9]+ ]]; then
    ticket=$(printf '%s' "${BASH_REMATCH[0]}" | tr '[:lower:]' '[:upper:]')
  elif [ "$branch" != HEAD ]; then
    slug="${branch//\//-}"
  fi
fi

if [ "$arg" = "--branch-home" ]; then
  slug="${ticket:-$slug}"
  if [ -z "$slug" ]; then
    echo "no branch: --branch-home needs a checked-out branch" >&2
    exit 4
  fi
  set -- --home "$slug"
fi

if [ "${1:-}" = "--home" ]; then
  slug="${2:-}"
  case "$slug" in
    ""|.|..|*/*) echo "usage: resolve-task-dir.sh --home <slug>  (slug: non-empty, not '.' or '..', no '/')" >&2; exit 2 ;;
  esac
  top=$(git rev-parse --show-toplevel 2>/dev/null || true)
  if [ -n "$top" ]; then
    printf '%s\n' "$top/$specs/$slug"
    exit 0
  fi
  if [ -d "$PWD/$specs" ]; then
    printf '%s\n' "$PWD/$specs/$slug"
    exit 0
  fi
  echo "no $specs directory and not in a git repo: no place for a plan folder" >&2
  exit 2
fi

if [ -z "$ticket" ] && [ -z "$arg" ] && [ -n "$slug" ]; then
  branch_globs=("$specs/$slug/")
  if [ -n "$plans_root" ]; then
    branch_globs+=("$plans_root/$slug/")
  fi
  print_dir_matches "${branch_globs[@]}"
  added_folders=()
  while IFS= read -r folder; do
    added_folders+=("$folder")
  done < <(folders_the_branch_added)
  if [ "${#added_folders[@]}" -gt 0 ]; then
    print_dir_matches "${added_folders[@]}"
  fi
fi

if [ -z "$ticket" ]; then
  echo "no ticket in arguments or branch name" >&2
  exit 4
fi

task_globs=("$specs/$ticket/" "$specs/$ticket"-*/ "$legacy/$ticket/" "$legacy/$ticket"-*/)
if [ -n "$plans_root" ]; then
  task_globs+=("$plans_root/$ticket/" "$plans_root/$ticket"-*/)
fi

# No task dir: fall through to the eng-spec file lookup.
print_dir_matches "${task_globs[@]}"

fcount=0
ffound=""
for f in "$specs/$ticket"*.md "$legacy/$ticket"*.md; do
  [ -f "$f" ] || continue
  fcount=$((fcount + 1))
  ffound="${ffound}${f}
"
done

case "$fcount" in
  0) echo "no task directory or plan matching $specs/$ticket* (or $legacy/$ticket*)" >&2; exit 4 ;;
  1) printf '%s' "$ffound"; exit 5 ;;
  *) printf '%s' "$ffound"; exit 3 ;;
esac

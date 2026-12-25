# Editor follow (nvim-jump, hunk-notes)

Any `file:line`-anchored walkthrough drives the user's view to each anchor as presented. A walk of a change has its own file, `walk.md`. Otherwise pick the command by what you show:

- **`nvim-jump`** for planning and decisions (research, drill-downs, `/drive`, `/peer-review`). `]v`/`[v` step through the anchors.
- **`hunk-notes`** for the main checkout's diff (`/stage`, review asks). A note lands only on a line its diff shows: the unstaged changes, or the whole branch with `--base <ref>`.

```
nvim-jump  --note "TEXT" <path>:<line>[-<end>] [--note "TEXT" <path>:<line>[-<end>] ...]
hunk-notes [--base <ref>] --note "TEXT" <path>:<line>[-<end>] [--note "TEXT" <path>:<line>[-<end>] ...]
```

- **One call per item, before presenting**, with every anchor the item cites, primary first. A set presented together (a reading queue, an ask list, an evidence table) is one call, in presented order.
- **Each anchor gets a `--note`** before it, one line unless the calling skill sets its length, saying what that spot shows for the item. `<line>-<end>` covers only the lines that make the point.
- **Exit 1** (nothing could open it): say nothing about it, print the anchors as `file:line` and go on. Do the same for each `not posted:` line of `hunk-notes`. **Exit 2** (bad args, or hunk missing) stops jumping.
- **Never jump outside a presentation turn**: orchestrating session only, while stepping a list.
- Paths are repo-relative, from the repo root (main checkout for `/peer-review`: worktrees own no nvim instance).

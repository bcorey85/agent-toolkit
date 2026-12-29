---
paths:
  - "**/*.vue"
  - "**/*.ts"
  - "**/*.js"
  - "**/*.tsx"
  - "**/*.jsx"
---

# Frontend Style

- Always use curly braces `{}` on control flow blocks (`if`, `else`, `for`, `while`, `do`), even single-line. A braceless block fails lint only where the repo's eslint config enables `curly`: read that config before you call one a lint error or a CI break.
- `function` for declarations, arrow functions for callbacks.
- `const` over `let`; never `var`.
- Template literals over string concatenation.
- Strict equality (`===`/`!==`) only.
- Early returns over nested conditionals.
- Named exports only — no default exports.
- Sort imports: external → internal → relative.
- No semicolons unless project rules say otherwise.
- `index.ts` re-exports at leaf folders only — no large barrel files.

## Where UI code goes

A layout the repo already follows wins over these lines.

- A component holds presentation and local UI state, such as what is open. Loading, saving, polling, retry and stale-answer logic goes in its own composable or hook, and network calls in a service, however small the change; a pure calculation of more than two lines, used twice, or holding a business rule, in a domain module.
- Every component has its own folder, with a named file, such as `Button/Button.vue`. Its tests, types, styles, constants, validation and private state logic sit beside it. A private child gets a folder under its parent, as in `CancelOrderModal/CancellationReasonForm/`. When another caller needs the same concept, move it to the feature's `components/`.
- Group by feature, as in `src/features/orders/components/`. `src/components/` is already shared: add no `shared/` folder.
- Start a component as one file. Split out a part for reuse, for behavior of its own, or because the whole is hard to read.
- A reusable component has only the options its callers use today. For one caller's special case it offers a slot or a callback, and the logic stays with that caller.
- Read server data through the same query wherever it is needed. Never copy it into a store to share it.
- Derive a value from its source with pure code. Watchers and effects are for side effects only.
- A prop, event or callback passed through more than two components that do not use it needs a better owner: a composable or hook, the framework's context, or a store.
- Send HTTP through the repo's one configured client, which holds the timeout and the key casing, never through a raw `fetch` beside it.

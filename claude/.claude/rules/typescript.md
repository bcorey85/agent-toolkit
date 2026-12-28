---
paths:
  - "**/*.ts"
  - "**/*.tsx"
---

# TypeScript

- Prefer `interface` over `type` for object shapes.
- Two features that mean the same thing share one type. Split it when the contracts differ, not because they might. Use `Pick<>` only when following the other type's changes is the point.
- Never use `any` — use `unknown` and narrow, or define a proper type.

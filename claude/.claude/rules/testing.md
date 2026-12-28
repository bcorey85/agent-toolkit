---
paths:
  - "**/*.test.ts"
  - "**/*.test.js"
  - "**/*.spec.ts"
  - "**/*.spec.js"
  - "**/*.test.tsx"
  - "**/*.test.jsx"
  - "**/*.spec.tsx"
  - "**/*.spec.jsx"
---

# Testing

- `describe` mirrors the module under test.
- `toEqual` over `toBe` for objects/arrays.
- A test checks one behavior, with as many assertions as that takes.
- Run the real code up to the HTTP boundary: supply responses there, with MSW where the repo has it, and check the outgoing payload.

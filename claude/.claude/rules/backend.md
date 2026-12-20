---
paths:
  - "**/*.py"
  - "**/backend/**"
  - "**/server/**"
  - "**/api/**"
---

# Backend

- Validate each request field that comes from outside the code once, at the boundary, and reject a bad one with a 400 that names the field. A field an existing form, schema or framework converter already checks is validated: never check it again, there or below. If the framework has a stock component that parses a param, such as its pagination or filter class, use that component instead of validating the param by hand.
- Raise or throw the repo's own error class with its error code; never a built-in one such as Error or ValueError.
- Sort every list a new endpoint or query returns by an explicit key.

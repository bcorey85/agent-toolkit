# Dispatch Modifiers (+fast)

Semantics for `+fast` (dispatching skills reference this). Skills add only when-to-use + skill-specific modifiers.

## `+fast`

Pass `model: "haiku"` on every dispatch (deliberate downgrade; the agent-model-guard hook allows it). Trivial work only.

## Handling rules (all skills)

1. Parse modifiers from args first. A typed `+deep` is retired (`/peer-review` defines its own): strip it too; it changes nothing.
2. **Strip modifiers from the prompt** passed to subagents — they are dispatch instructions, not task content.
3. When chaining skills, pass the modifier through so the pipeline runs at one depth.

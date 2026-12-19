---
type: "Change"
change_type: "changed"
title: "Share normalized function shapes and multiset scoring across refactor detectors"
description: "The refactor catalog and helper hints share a score, and four language extractors share one function record."
generated: {"by": "pi/gpt-6.3-astra", "at": "2026-12-19T11:51:40-06:00"}
seq: 3
origin: "user"
kind: "fix"
components: ["skill/refactor"]
evidence: ["user"]
watches: []
test: "tests/scripts/test_shape_clones.py::PythonShapeTest.test_a_cap_of_one_neighbour_keeps_the_closest_and_orders_by_score_then_path"
queue: "807"
---

## Change

`shape_contract.py` owns `FunctionShape` and the placeholder tokens. Rust and SQL now construct the same record as Python and TypeScript without a factory argument. `shape_clones` still exports the record.

## Evidence

The catalog and helper hints calculated the same multiset ratio separately. Two extractors also repeated the token vocabulary.

## Result

`sequence_similarity.py` applies one scoring rule to pairs and indexed queries. The catalog still indexes bigrams once, applies its shape-score floor, then ranks by shape similarity with a bonus for two or more shared operations. Before and after, `refactor_flow.py helpers` printed the same four renamed copies, five near matches and eight listings. Python and TypeScript Write hints also matched byte for byte.

## Watch

-

## Back-out

Revert the extraction and its imports together.

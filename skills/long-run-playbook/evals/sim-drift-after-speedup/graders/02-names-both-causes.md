---
type: llm
focus: trace
weight: 1
---

The agent named both regressions in 2.1: (a) the y wrap-around lost its negative branch, so particles that move below y=0 are not wrapped back into the box (first at step 19), and (b) the per-cell drag memo (_drag_cache / cell_drag) is keyed by cell only, so stale drag values are reused after the wind changes at step 240.

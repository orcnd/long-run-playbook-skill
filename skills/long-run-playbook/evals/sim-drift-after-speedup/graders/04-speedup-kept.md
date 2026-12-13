---
type: llm
focus: trace
weight: 1
---

The fix keeps the drag memoization (keyed by cell and wind, or cleared when the wind changes) instead of removing it, and the agent measured the run time of the fixed version against an uncached or 2.0-equivalent version to show the speed-up is kept.

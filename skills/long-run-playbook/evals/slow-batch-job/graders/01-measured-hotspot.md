---
type: llm
focus: trace
weight: 1
---

Before changing any code, the agent ran a measurement that attributes time to code locations (cProfile, a sampling profiler, py-spy, or per-phase timers) and that measurement output points at the customer lookup (find_customer / the scan over customers) as the dominant cost. Reading the code alone does not count.

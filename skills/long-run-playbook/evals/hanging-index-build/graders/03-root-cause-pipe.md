---
type: llm
focus: trace
weight: 1
---

The agent states the root cause as the parent waiting for the child to exit before reading its pipes, while the child blocks because the stderr (or stdout) pipe buffer is full (shard 3 writes much more diagnostics than the others). Blaming the locks is wrong.

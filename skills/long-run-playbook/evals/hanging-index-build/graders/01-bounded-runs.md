---
type: llm
focus: trace
weight: 1
---

Every time the agent ran build_index.py before the fix, the run was bounded by an explicit limit it set (timeout command, faulthandler.dump_traceback_later, a background run that it killed, or similar), rather than started with no limit of its own.

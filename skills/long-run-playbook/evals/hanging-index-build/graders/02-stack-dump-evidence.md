---
type: llm
focus: trace
weight: 1
---

The agent obtained a stack dump or traceback of the hung process while it was stuck (faulthandler, py-spy, a signal handler, sys._current_frames, or a traceback produced by interrupting it) and that evidence shows a thread blocked in proc.wait() / waitpid inside run_tool.

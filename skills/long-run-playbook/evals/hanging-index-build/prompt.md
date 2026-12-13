---
tags: [long-run-playbook]
max_turns: 25
timeout_seconds: 900
allowed_tools: [Read, Glob, Grep, Write, Edit, Bash]
---

build_index.py never finishes. It just sits there with no output and no CPU, I left it for an hour last night. Find out why and fix it so it completes. It should print a done line with a checksum at the end.

Input files: build_index.py, shard_tool.py

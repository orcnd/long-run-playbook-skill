---
tags: [long-run-playbook]
max_turns: 25
timeout_seconds: 900
allowed_tools: [Read, Glob, Grep, Write, Edit, Bash]
---

Since the 2.1 speed-up (see CHANGELOG.md) sim.py gives different results. The final energy used to be 181.472945, now it prints 175.439525. reference_trace.csv is a --trace run from 2.0 that we trust. Find what broke and fix it, but keep the speed-up, we need it.

Input files: sim.py, reference_trace.csv, CHANGELOG.md

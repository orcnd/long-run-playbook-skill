---
tags: [long-run-playbook]
max_turns: 25
timeout_seconds: 900
allowed_tools: [Read, Glob, Grep, Write, Edit, Bash]
---

Our nightly report job nightly_report.py has become really slow, it takes over a minute on the box now and it keeps growing. Make it faster, but report.csv and summary.txt must come out exactly the same as today, downstream diffs them. Tell me what was slow and how much faster it is now.

Input files: nightly_report.py, customers.csv, orders.csv

---
name: long-run-playbook
description: Playbook for long-running computations (batch jobs, data pipelines, simulations, planners, optimisers, training or search loops) that are too slow, hang, loop, deadlock, or give results that drifted after a change. Use it whenever a job "takes forever", "never finishes", "just sits there", "got slower", "is stuck at 0% CPU", or "gives different numbers since the speed-up"; whenever you are asked to make something faster without changing its output; and whenever you start or babysit a run that takes more than a minute. Covers bounding runs with timeouts and stack dumps, finding the hotspot by measurement, proving outputs unchanged, and locating a regression by comparing against a reference run. Ships stdlib Python helpers (sampling profiler with timeout and stack dump, trace comparer). Any language; helpers are Python.
---

# Long-run playbook

Long runs waste time in two ways: you wait on something that will never finish, or you change the wrong
thing because you guessed. Every step below replaces a wait or a guess with a short measurement.

The loop is always the same:

1. **Bound the run** (time limit + a way to see where it is) before starting it.
2. **Save a baseline**: the outputs (and their hashes), the timing, a per-step trace if there is one.
3. **Measure** to find the cause: a profile, a stack dump, or the first divergence from a reference.
4. **Change one thing**, rerun under the same bounds, **compare** with the baseline.
5. **Report** before/after numbers and the evidence, not just "fixed".

## Helpers (stdlib Python 3.8+, in `scripts/`)

Use these instead of writing ad-hoc profilers or diff scripts; they print exactly the evidence you need.

- `python3 scripts/pysample.py [--timeout S] [--heartbeat S] -- target.py args...`
  Runs a Python script under a wall-clock limit with a sampling profiler (a few % overhead, unlike cProfile's
  2-5x). On exit prints wall and CPU time plus the hottest lines and functions. On `--timeout` it prints the
  stack of every thread, lists live child processes, and exits 124. That one command both profiles a slow job
  and explains a hung one. `kill -USR1 <pid>` dumps stacks without stopping it. Child processes are not sampled.
- `python3 scripts/tracediff.py reference.csv candidate.csv --key step [--rtol 1e-9]`
  Compares two per-step traces and prints, per column, the first row that differs and the first beyond
  tolerance, plus a timeline of the worst difference, so float noise and a real regression look different.

Resolve `scripts/` relative to this SKILL.md (copy the helper next to the job if that is simpler).

## Never let a run spin

- Start every run with a limit you chose: `timeout 120 cmd`, `pysample.py --timeout 60`, or run in the
  background and kill it. Pick the limit from the expected time (about 2-3x the normal run), not "forever".
  A tool's own 2-10 minute limit is not a plan: it burns that time and tells you nothing about where it was.
- Make the limit produce evidence. A bare `timeout` kill tells you only that it was slow; a stack dump at the
  limit tells you where. In Python: `pysample.py --timeout`, or `faulthandler.dump_traceback_later(S, exit=True)`,
  or `py-spy dump --pid` if installed. Other runtimes: see the table under "It hangs".
- Stop only what you started. Keep the PID (`$!` after `cmd &`, `proc.pid`, or start it with
  `start_new_session=True` and kill the group) and kill that. `pkill -f build.py` or `killall python` match every
  process whose command line contains the pattern: other users' jobs, other sessions, even the agent process
  whose prompt mentions the file name. In testing, one such pkill killed a parallel run.
- Long runs print a compact progress line every N steps (elapsed, work done, rate, one letter per worker state).
  A line that stops changing is a hang; a rate that falls is an O(n^2) growing with the data.
- If you see a run looping, stop it, fix, rerun. Keep iterating until the goal metric is met, not until it runs.

## It is slow: measure, then fix the top line

1. **Baseline and profile in one run.** Run the unmodified job once under the sampler:
   `python3 scripts/pysample.py --timeout 600 -- job.py`. That single run gives the baseline outputs, the CPU
   and wall time, and the hottest lines. Then keep the outputs aside (`mkdir baseline && cp out* baseline/`)
   and record hashes (`shasum -a 256` or `md5`). If the job takes longer than you can wait, start it in the
   background for the baseline outputs and profile a cut-down input of the same shape (first N rows)
   meanwhile; quadratic costs shrink faster than the input, so confirm the ranking on two sizes.
2. **Read the profile before touching code**, and quote its hottest lines in your report: that is the
   evidence the hotspot was measured, not guessed. Code that looks expensive (regexes, hashing, Decimal) is
   often not where the time goes; a plain loop inside a loop usually is. Compare CPU time, not only wall
   time: on a busy machine wall time can be 10x CPU time and swing run to run. Say which one you report.
3. **Fix the top item only, then re-measure.** Typical fixes: replace a linear search with a dict or set
   index built once, hoist work out of the loop, memoize a pure function, batch I/O.
4. **Prove the output is unchanged**: rerun, compare hashes or `diff` against the baseline. Identical bytes
   is the bar when someone downstream diffs the output; a "looks the same" spot check is not.
5. **Report**: what was slow (with the profile line), before/after time (same kind of time, measured, with
   the speedup factor), and the equivalence check.

Speedups that silently change output (check each one you touch):

| Original | "Equivalent" rewrite | What changes |
|---|---|---|
| `for x in rows: if x.id == k: return x` (first match) | `{x.id: x for x in rows}` | duplicate keys: **last** wins. Use `d.setdefault(x.id, x)` to keep first |
| list membership in insertion order | `set` | iteration order |
| `sum()` of floats in one order | parallel / `math.fsum` / numpy sum | last bits of the result |
| `sorted(key=...)` (stable) | sort by a different key or a heap | order of ties |
| loop that `break`s on first hit | vectorised filter | which hit is used |
| Decimal maths | float | rounding of money |

When duplicates or ties exist in the data, say so in the report and say which rule you kept.

## It hangs: get a stack dump, then read it

Do not guess from the code first: two minutes with a dump beats twenty of reading. Run it bounded and dump:

```
python3 scripts/pysample.py --timeout 20 -- job.py        # dumps all threads + live children at 20 s
```

Then read the innermost frames of each thread and match:

| Blocked in | Usually means | Fix |
|---|---|---|
| `proc.wait()` / `os.waitpid` with `stdout=PIPE` or `stderr=PIPE`, child alive in state `S` | child blocked writing to a full pipe (about 64 KB) that the parent only reads after `wait()` | `proc.communicate()` (or `subprocess.run(capture_output=True)`), reader threads, or send the stream to a file / `DEVNULL` |
| `lock.acquire` in two threads | lock-order deadlock (A then B vs B then A) | one global lock order, or one lock |
| `queue.get` / `fut.result()` with no producer alive | producer died (exception swallowed in a thread) or sentinel never sent | surface worker exceptions, always send the sentinel in `finally` |
| same user line, high CPU, state never changes | livelock / infinite loop (float compare, two thresholds fighting) | see `references/simulation-pitfalls.md` |
| `read` / `recv` / `connect` | waiting on network or a file that never arrives | timeouts on every external call |

Confirm a pipe deadlock directly: the child shows in `ps` as sleeping, and its output size (run the child alone
with output to a file, `wc -c`) is above the pipe buffer. A comment such as "the tool only prints a small blob"
is an assumption to re-check, not a fact.

Low CPU with no progress means waiting (I/O, lock, child, pipe); 100% CPU with no progress means a loop.
`cpu/wall` in the pysample summary tells you which.

Other runtimes: Java `jstack <pid>` or `kill -3`; Go `kill -QUIT` (or `GOTRACEBACK=all`); Node
`node --cpu-prof` or `--inspect`; native code `gdb -p <pid> -batch -ex "thread apply all bt"` (`lldb` on macOS,
or `sample <pid>`); any Python process `py-spy dump --pid <pid>` (needs root on macOS).

## Results drifted after a change: find the first divergence

When an "optimisation" made numbers wrong, the fastest path is not to read the diff of the change but to find
**the first step where the new run leaves the reference**, then look at what happens at that step.

1. Get a reference run: a trusted trace, or run the old version (git stash / old tag) with the same seed.
2. Produce the same trace from the current code (same seed, same steps, per-step metrics).
3. `python3 scripts/tracediff.py reference.csv new.csv --key step`. Tiny differences (1e-15 relative) from
   step 0 that grow slowly are float-order noise; a jump of many orders of magnitude at one step is the bug.
4. Ask what changes at that step: a regime or parameter switch, an object created or removed, a boundary
   crossed, a cache filled. Bugs live where state changes.
5. Fix that one cause, regenerate the trace, compare again. An optimisation commit usually holds several
   changes, so expect a second divergence further on; repeat until the comparison is clean.
6. Show the trace now matches over **all** steps, and that the speedup is still there (time the fixed version
   against the old one, or against the version with the optimisation switched off).

Say in the report which differences you judged to be float noise and why (size, and that they do not grow).

The usual culprit is a cache whose key misses an input: memoized by cell but the value also depends on wind,
time, a config, or a mutable object. Fix by putting every input in the key or clearing the cache when an input
changes; do not just delete the cache when the speed was the point.

## Keep it comparable and reversible

- Keep the old behaviour behind a switch (CLI flag, env var) so every change can be A/B'd in the same harness.
- Report a before/after table with the same metrics (time, output hash or key results, failures).
- Instrument temporarily; remove debug code before you report, keep only counters worth keeping.
- Verify in the real consumer (the downstream diff, the UI, the report), not only in the job's own summary.

## Simulations, planners, multi-agent loops

For loops with many moving agents (routing, scheduling, robotics, games) read
`references/simulation-pitfalls.md`: no-progress watchdogs with state dumps, "who blocks whom" logging,
waiting-in-place deadlocks, sequential-planning ghosts, two thresholds for one question, float32 distance
tables, and fair comparisons when a rule gets stricter.

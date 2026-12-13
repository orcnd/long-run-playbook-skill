# long-run-playbook

![demo](docs/demo.gif)

A Claude skill for long-running jobs that are too slow, hang, or give different numbers after a change. It
makes the agent bound every run with a time limit that leaves evidence, find the hotspot by measurement before
touching code, prove the output is byte-identical after a speed-up, read a stack dump instead of guessing why
something hangs, and locate a regression by finding the first step where a run leaves a trusted reference.
It ships two small stdlib Python helpers so the agent does not rewrite a profiler or a trace comparer each time.

## Install

Plugin marketplace (Claude Code):

```
/plugin marketplace add orcnd/long-run-playbook-skill
/plugin install long-run-playbook@long-run-playbook-skill
```

With the skills CLI:

```
npx skills add orcnd/long-run-playbook-skill
```

Manual: copy `skills/long-run-playbook` to `~/.claude/skills/`.

## Usage

Prompts that trigger it:

- "Our nightly report job has become really slow. Make it faster, but the output must stay exactly the same."
- "build_index.py never finishes. It just sits there with no output and no CPU. Find out why."
- "Since the speed-up commit the simulation gives a different final energy. Here is a trace from the old version."
- "Babysit this training run and stop it if it stalls."

The helpers also work on their own:

```
# profile a job, or explain a hang: hottest lines, CPU vs wall, and all thread stacks + live children at the limit
python3 skills/long-run-playbook/scripts/pysample.py --timeout 60 -- job.py --input data.csv

# where does a new run leave the reference? (float noise vs real divergence)
python3 skills/long-run-playbook/scripts/tracediff.py reference.csv new.csv --key step
```

## How it works

1. Bound the run: a time limit chosen from the expected duration, which dumps stacks when it fires.
2. Save a baseline: outputs and their hashes, CPU and wall time, a per-step trace.
3. Measure: a sampling profile for slow jobs, a stack dump for hangs, the first divergence for wrong results.
4. Change one thing, rerun under the same bounds, compare with the baseline.
5. Report before/after numbers with the evidence.

`SKILL.md` holds the loop, a table of "equivalent" rewrites that silently change output (dict last-wins vs
first-match scan, set order, float summation order), a table that maps where a thread is blocked to the usual
cause and fix, and stack-dump commands for other runtimes. `references/simulation-pitfalls.md` covers
multi-agent simulations and planners (watchdogs, who-blocks-whom logging, two thresholds for one question,
stale caches after a regime change).

## Tests

Sonnet (`claude -p --model sonnet`) ran each case with the new skill, with the original version of the skill,
and with no skill. Final iteration:

| Case | With skill | Original skill | Without skill |
|---|---|---|---|
| slow-batch-job: speed up an O(n^2) report job, output byte-identical | 4/4 | 2/4 | 4/4 |
| hanging-index-build: subprocess blocked on a full pipe | 5/5 | 2/5 | 3/5 |
| sim-drift-after-speedup: two regressions plus float noise against a reference trace | 4/4 | 3/4 | 3/4 |

Mean pass rate: 100% with the skill, 55% with the original version, 78% without a skill. Two baseline runs were
cut short (usage limit, and a parallel run's `pkill`), see `results/notes.md`. Raw numbers are in `results/`.

Each case ships deterministic input files in `skills/long-run-playbook/evals/<case>/files/`. Re-run them with
`claude plugin eval skills/long-run-playbook --scaffold --allow-tools Write,Edit,Bash`.

## Credits and licence

The simulation lessons come from the author's own work on a multi-vehicle planner. The sampling approach
(`sys._current_frames()` on a timer) is the standard stdlib technique that tools such as py-spy implement
natively. MIT licence, see `LICENSE`.

## Limitations

- The helpers are Python only. For other runtimes the skill lists the native tools (jstack, `kill -QUIT`,
  `node --cpu-prof`, gdb/lldb) but does not wrap them.
- `pysample.py` samples the process it runs, not its child processes; profile children separately.
- The stack dump at timeout shows where Python threads wait, not what the kernel is doing; a blocked C
  extension shows only its Python caller.
- Tests ran with Sonnet on a heavily loaded machine; wall times in transcripts are noisy, which is why the
  skill tells the agent to compare CPU time.

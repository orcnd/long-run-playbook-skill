<p align="center"><img src="assets/header.svg" alt="long-run-playbook: bound every run, measure before you change, catch the stuck one on the trace" width="100%"></p>

Long jobs waste time two ways. You wait on a run that will never finish, or you change the wrong thing because you guessed.
long-run-playbook is mission control for those runs.
Every run gets a time limit that leaves evidence, every fix starts from a measurement, and every speed-up is checked against a baseline.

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

## Alarms and instruments

A long job goes wrong in one of three ways. Each has its own instrument.

<p align="center"><img src="assets/three-alarms.svg" alt="Slow: the sampling profiler shows the hottest lines and CPU versus wall time. Hangs: a stack dump at the time limit shows every thread's stack and live children. Drifted: a trace comparison shows the first step that leaves the reference." width="100%"></p>

Prompts that trigger it:

- "Our nightly report job has become really slow. Make it faster, but the output must stay exactly the same."
- "build_index.py never finishes. It just sits there with no output and no CPU. Find out why."
- "Since the speed-up commit the simulation gives a different final energy. Here is a trace from the old version."
- "Babysit this training run and stop it if it stalls."

## The flight plan

<p align="center"><img src="assets/how-it-works.svg" alt="Bound the run, save a baseline, measure, change one thing and rerun under the same bounds, report before and after numbers with the evidence" width="100%"></p>

`SKILL.md` holds this loop, two lookup tables and a list of stack-dump commands:

| Table | What it answers |
|---|---|
| "Equivalent" rewrites | Which speed-ups silently change output: dict last-wins vs first-match scan, set order, float summation order |
| Where it is blocked | Which frame in a stack dump points to which cause and fix |
| Other runtimes (a list) | Stack-dump commands beyond Python |

`references/simulation-pitfalls.md` covers multi-agent simulations and planners: watchdogs,
who-blocks-whom logging, two thresholds for one question, stale caches after a regime change.

## Reading the trace

<p align="center"><img src="assets/first-divergence.svg" alt="Relative difference from the reference per step on a log scale: float noise stays tiny and grows slowly, a regression jumps many orders of magnitude at one step" width="100%"></p>

The skill does not start by reading the diff of the change.
It finds the first step where the new run leaves the reference, then asks what changes at that step.

## Ground tools

Two small stdlib Python helpers, so the agent does not rewrite a profiler or a trace comparer each time.
They also work on their own:

```
# profile a job, or explain a hang: hottest lines, CPU vs wall, and all thread stacks + live children at the limit
python3 skills/long-run-playbook/scripts/pysample.py --timeout 60 -- job.py --input data.csv

# where does a new run leave the reference? (float noise vs real divergence)
python3 skills/long-run-playbook/scripts/tracediff.py reference.csv new.csv --key step
```

## Test flights

<p align="center"><img src="assets/results.svg" alt="Test results: with the skill 100%, without a skill 78%" width="100%"></p>

Sonnet (`claude -p --model sonnet`) ran each case three ways: with the new skill, with the original version of the skill, and with no skill.
Mean pass rate: 100% with the skill, 55% with the original version, 78% without a skill.
In iteration 1 the original skill scored 63% and no skill 87%. The skill was rewritten after that run.
Two baseline runs were cut short (usage limit, and a parallel run's `pkill`), and one run was graded by hand. See `results/notes.md`.

<details>
<summary>Per case, and how to re-run</summary>

| Case | With skill | Original skill | Without skill |
|---|---|---|---|
| slow-batch-job: speed up an O(n^2) report job, output byte-identical | 4/4 | 2/4 | 4/4 |
| hanging-index-build: subprocess blocked on a full pipe | 5/5 | 2/5 | 3/5 |
| sim-drift-after-speedup: two regressions plus float noise against a reference trace | 4/4 | 3/4 | 3/4 |

Raw numbers are in `results/`.

Each case ships deterministic input files in `skills/long-run-playbook/evals/<case>/files/`. Re-run them with
`claude plugin eval skills/long-run-playbook --scaffold --allow-tools Write,Edit,Bash`.

</details>

## Known blind spots

- The helpers are Python only. For other runtimes the skill lists the native tools (jstack, `kill -QUIT`,
  `node --cpu-prof`, gdb/lldb) but does not wrap them.
- `pysample.py` samples the process it runs, not its child processes. Profile children separately.
- The stack dump at timeout shows where Python threads wait, not what the kernel is doing. A blocked C
  extension shows only its Python caller.
- Tests ran with Sonnet on a heavily loaded machine. Wall times in transcripts are noisy, which is why the
  skill tells the agent to compare CPU time.

## Credits

The simulation lessons come from the author's own work on a multi-vehicle planner. The sampling approach
(`sys._current_frames()` on a timer) is the standard stdlib technique that tools such as py-spy implement
natively.

## License

MIT licence, see `LICENSE`.

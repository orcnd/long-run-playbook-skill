# Test notes

- Iteration 1 compared the original skill with no skill. Two of its six runs were cut short and were graded as
  they stood: `slow-batch-job/with_skill` hit the account usage limit before its final message, and
  `hanging-index-build/without_skill` was killed by a `pkill -f build_index.py` issued from the parallel
  with_skill run (the prompt text contained that file name). That incident is why the skill now says to kill by PID.
- The grader of `sim-drift-after-speedup/with_skill` in iteration 1 also hit the usage limit; that run was graded by
  hand from its final message and output files (4/4).
- After iteration 1 the `sim-drift-after-speedup` case was made harder (one bug became two, plus float-order
  noise), because all configurations passed the original version. Its iteration 2 numbers for all three
  configurations come from new runs. A fifth assertion (kill only own PIDs) was added to `hanging-index-build`, and
  iteration 1 runs of that case were regraded with it.
- Iteration 2 reuses the iteration 1 runs for `slow-batch-job` and `hanging-index-build` as old_skill (original
  skill) and without_skill. Iteration 2 cost covers only its five new runs; grader costs are not included.
- The test machine was heavily loaded during iteration 1 (load average above 300 on 8 cores), so wall times are noisy.

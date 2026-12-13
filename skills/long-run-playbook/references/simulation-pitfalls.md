# Simulation, planner and multi-agent pitfalls

Lessons from a multi-vehicle simulation whose planner spun for about 90 minutes before these habits and later
reached its goal in about a minute. None of it is domain-specific.

## Watchdogs that explain themselves

- Give every run a wall-clock limit and a no-progress watchdog ("no completed task in 500 s of simulated time,
  stop").
- When the watchdog fires, dump the state: every agent's mode, current task, position, goal, how often and by
  whom it was held. One dump showed agents boxed in by an obstacle placed over their cells, a cause that would
  have taken hours to guess.
- Print a compact progress line every N steps: sim time, wall time, tasks done, replans, failures, and one
  letter per agent mode. A mode string that stops changing is a deadlock at a glance.

## Find the real bottleneck

- Measure time per phase and per worker before changing algorithms. In the source project the longest total time
  was not the expensive planner: one minor worker waited about 1700 s behind another it met head-on and behind an
  over-cautious rule. Fixing that one worker cut 36 minutes from a 2 h 20 min run.
- Log who blocks whom at the moment a wait starts (worker, time, blocker). Two log lines found each cause.
- Profile hot loops once; here the hotspots were a proximity check and a per-agent full-map Dijkstra.

## Failure patterns

- **Waiting in place cannot fix a head-on meeting.** A planner that only delays an agent where it stands waits
  forever if the other agent's path runs through that spot. Plan the whole task as a unit: if it had to wait too
  long, take it back and start it later from the previous safe spot (try growing delays, keep the earliest finish).
- **Sequential planning ghosts.** When agents are planned one after another, a not-yet-planned agent looks like it
  stands at its last known pose forever, and earlier agents route around a ghost. Ignore pending agents beyond the
  end of their plan; they will plan around the earlier ones.
- **Assumptions written in comments.** "Area X is clear long before the vehicles come back" was true for the old
  schedule and false for the faster one. When an upstream change makes something faster, re-check the assumptions
  of everything downstream. Better: give the planner alternatives (X first vs X last) and let it pick the earliest
  finish under current conditions.
- **Two thresholds for one question loop forever.** If "does the route touch the obstacle?" uses 1.7 m but a new
  route is accepted at 1.1 m, every accepted route is rejected again on the next tick (one run showed 1981
  re-routes). The reverse (accept stricter than detect) rejects good routes forever. Define the margins once, in
  one place, ordered: local guard < accept margin < detect margin; re-check a new plan with the same detector
  before using it.
- **Float32 distance tables** can make `nd < d[v]` true forever through rounding, an endless Dijkstra. Use float64.
- **Exact check vs raster.** Padding a raster by r misses lines that pass between cell centres; check segments
  exactly.
- **Comments inside one-line expressions.** A `//` comment in the middle of a long single-line expression swallows
  the rest of the line. Put comments on their own line.
- **Stale memo after a regime change.** A per-cell or per-edge cost cached once and reused after the weather,
  speed limit or map changed. Key caches by every input, or clear them on the event.

## Fair comparisons

- Fixes that tighten rules raise times. Making a rule more correct (no vehicle may cross any blocked line) can
  reveal that the old baseline was cheating. Change one rule at a time and report both numbers.
- Report before/after tables with the same metrics: completion, total time, minimum gap, contacts, planning time
  (median, worst), fallbacks, failures.
- Verify in the real consumer (the 3D scene, the UI), not only in the planner's own summary.

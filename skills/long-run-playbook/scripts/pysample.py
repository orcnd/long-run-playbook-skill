#!/usr/bin/env python3
"""Run a Python script under a wall-clock limit with a low-overhead sampling profiler.

  python3 pysample.py [options] -- target.py [target args...]
  python3 pysample.py [options] -m package.module [args...]

What you get on stderr when the target ends, raises, or hits --timeout:
  * wall time, CPU time, number of samples
  * the hottest lines (self time: the line that was executing) and the hottest
    functions (inclusive: on the stack), both as % of samples
  * on --timeout: the full stack of every thread (where it is stuck), plus any
    child processes that are still alive, then exit code 124

Why not cProfile: cProfile slows pure-Python loops 2-5x and spreads time over
call counts; sampling adds a few % and points at the exact line. Why not
py-spy: often missing, and needs root on macOS. Stdlib only, Python 3.8+.

Options:
  --timeout S      stop after S seconds of wall time and dump all stacks (default: none)
  --interval S     sampling interval in seconds (default 0.005)
  --top N          rows per table (default 12)
  --all-files      also count frames from the stdlib / site-packages (default: only your files,
                   but a stuck thread's stack is always shown in full)
  --heartbeat S    print "[pysample] t=..s cpu=..s top=file:line" every S seconds while running

Send SIGUSR1 to the process (kill -USR1 PID) to print all thread stacks without stopping it.
Child processes are not sampled; profile them separately.
"""
import argparse
import collections
import faulthandler
import os
import runpy
import signal
import subprocess
import sys
import sysconfig
import threading
import time
import traceback

_paths = sysconfig.get_paths()
_STD = sorted({os.path.realpath(p) for p in (_paths.get("stdlib"), _paths.get("platstdlib"), _paths.get("purelib"),
                                            _paths.get("platlib"), os.path.dirname(os.__file__)) if p},
              key=len, reverse=True)
_SELF = os.path.realpath(__file__)
_user_cache = {}


def _is_user(filename):
    r = _user_cache.get(filename)
    if r is None:
        real = os.path.realpath(filename)
        r = _user_cache[filename] = not (filename.startswith("<") or real == _SELF
                                         or any(real.startswith(p + os.sep) for p in _STD))
    return r


class Sampler(threading.Thread):
    def __init__(self, interval, all_files):
        super().__init__(daemon=True, name="pysample")
        self.interval, self.all_files = interval, all_files
        self.self_counts = collections.Counter()
        self.incl_counts = collections.Counter()
        self.samples = 0
        self.stop = threading.Event()

    def run(self):
        while not self.stop.wait(self.interval):
            mine = {t.ident for t in threading.enumerate() if t.name == "pysample"}
            for tid, frame in sys._current_frames().items():
                if tid in mine:
                    continue
                self.samples += 1
                leaf_done, seen = False, set()
                f = frame
                while f is not None:
                    co = f.f_code
                    if self.all_files or _is_user(co.co_filename):
                        if not leaf_done:
                            self.self_counts[(co.co_filename, f.f_lineno, co.co_name)] += 1
                            leaf_done = True
                        key = (co.co_filename, co.co_firstlineno, co.co_name)
                        if key not in seen:
                            seen.add(key)
                            self.incl_counts[key] += 1
                    f = f.f_back

    def top_line(self):
        if not self.self_counts:
            return "-"
        (fn, ln, name), _ = self.self_counts.most_common(1)[0]
        return f"{os.path.basename(fn)}:{ln} {name}"


def _short(fn):
    real = os.path.realpath(fn) if not fn.startswith("<") else fn
    for p in _STD:
        if real.startswith(p + os.sep):
            return "<lib>/" + real[len(p) + 1:]
    try:
        rel = os.path.relpath(fn)
        return rel if not rel.startswith("..") else fn
    except ValueError:
        return fn


def report(s, t0, c0, why, top, out=sys.stderr):
    wall, cpu = time.time() - t0, time.process_time() - c0
    sys.stdout.flush()
    p = lambda *a: print(*a, file=out)
    p(f"\n[pysample] {why}: wall={wall:.2f}s cpu={cpu:.2f}s samples={s.samples} "
      f"(cpu/wall={cpu / wall if wall else 0:.0%}; low ratio = waiting on I/O, locks, children or a busy machine)")
    if not s.samples:
        return
    if s.samples < 100:
        p(f"[pysample] only {s.samples} samples: too few to rank lines; use a bigger input or a smaller --interval")
    n = s.samples
    p(f"[pysample] hottest lines (self, % of samples):")
    for (fn, ln, name), c in s.self_counts.most_common(top):
        p(f"  {100 * c / n:5.1f}%  {_short(fn)}:{ln}  {name}")
    p(f"[pysample] hottest functions (inclusive, % of samples):")
    for (fn, ln, name), c in s.incl_counts.most_common(top):
        p(f"  {100 * c / n:5.1f}%  {name}  ({_short(fn)}:{ln})")


def dump_stacks(out=sys.stderr):
    names = {t.ident: t.name for t in threading.enumerate()}
    for tid, frame in sys._current_frames().items():
        if names.get(tid) == "pysample":
            continue
        print(f"\n--- thread {names.get(tid, tid)} ---", file=out)
        stack = [fs for fs in traceback.extract_stack(frame)
                 if os.path.realpath(fs.filename) != _SELF and not fs.filename.startswith("<frozen")]
        for fs in stack:
            print(f"  {_short(fs.filename)}:{fs.lineno} in {fs.name}" + (f"\n      {fs.line}" if fs.line else ""), file=out)


def dump_children(out=sys.stderr):
    try:
        kids = subprocess.run(["pgrep", "-P", str(os.getpid())], capture_output=True, text=True, timeout=5).stdout.split()
        kids = [k for k in kids if k]
        if not kids:
            print("[pysample] no live child processes", file=out)
            return
        ps = subprocess.run(["ps", "-o", "pid,stat,etime,command", "-p", ",".join(kids)],
                            capture_output=True, text=True, timeout=5).stdout
        print("[pysample] live child processes (stat S = sleeping/blocked, R = running):\n" + ps, file=out)
    except Exception as e:  # pgrep/ps missing (Windows) or failed
        print(f"[pysample] could not list child processes: {e}", file=out)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--timeout", type=float)
    ap.add_argument("--interval", type=float, default=0.005)
    ap.add_argument("--top", type=int, default=12)
    ap.add_argument("--all-files", action="store_true")
    ap.add_argument("--heartbeat", type=float)
    ap.add_argument("-m", dest="module")
    ap.add_argument("target", nargs=argparse.REMAINDER)
    a = ap.parse_args()
    target = [x for x in a.target if x != "--"] if a.target[:1] == ["--"] else a.target
    if not a.module and not target:
        ap.error("give a script (-- script.py args) or -m module")

    if a.module:
        sys.argv = [a.module] + target
    else:
        sys.argv = target
        sys.path.insert(0, os.path.dirname(os.path.abspath(target[0])))

    if hasattr(signal, "SIGUSR1"):
        faulthandler.register(signal.SIGUSR1, all_threads=True)

    s = Sampler(a.interval, a.all_files)
    t0, c0 = time.time(), time.process_time()
    s.start()

    def on_timeout():
        s.stop.set()
        print(f"\n[pysample] TIMEOUT after {a.timeout}s - stacks of all threads (innermost call last):", file=sys.stderr)
        dump_stacks()
        dump_children()
        report(s, t0, c0, "timeout", a.top)
        sys.stderr.flush()
        sys.stdout.flush()
        os._exit(124)

    if a.timeout:
        timer = threading.Thread(target=lambda: (time.sleep(a.timeout), on_timeout()), daemon=True, name="pysample")
        timer.start()

    if a.heartbeat:
        def beat():
            while not s.stop.wait(a.heartbeat):
                print(f"[pysample] t={time.time() - t0:.0f}s cpu={time.process_time() - c0:.1f}s top={s.top_line()}",
                      file=sys.stderr, flush=True)
        threading.Thread(target=beat, daemon=True, name="pysample").start()

    why, code = "finished", 0
    try:
        if a.module:
            runpy.run_module(a.module, run_name="__main__", alter_sys=True)
        else:
            runpy.run_path(target[0], run_name="__main__")
    except SystemExit as e:
        code = e.code if isinstance(e.code, int) else (0 if e.code is None else 1)
        why = f"exited ({code})"
    except KeyboardInterrupt:
        why, code = "interrupted", 130
        dump_stacks()
    except BaseException:
        traceback.print_exc()
        why, code = "raised", 1
    s.stop.set()
    report(s, t0, c0, why, a.top)
    sys.exit(code)


if __name__ == "__main__":
    main()

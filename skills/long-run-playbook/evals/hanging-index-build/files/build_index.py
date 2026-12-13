#!/usr/bin/env python3
"""Build a merged term index from all shards in parallel.

Usage: python3 build_index.py
Writes index.json and prints a one-line summary with a checksum.
"""
import hashlib
import json
import subprocess
import sys
import threading
from concurrent.futures import ThreadPoolExecutor

# shard id -> number of documents in that shard
SHARDS = {0: 40, 1: 55, 2: 30, 3: 4000, 4: 25, 5: 60}

index = {}
index_lock = threading.Lock()
stats_lock = threading.Lock()
stats = {"shards": 0, "docs": 0}


def run_tool(shard, ndocs):
    proc = subprocess.Popen(
        [sys.executable, "shard_tool.py", str(shard), str(ndocs)],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    # the tool only prints a small JSON blob, so waiting first is fine
    rc = proc.wait()
    out = proc.stdout.read()
    err = proc.stderr.read()
    if rc != 0:
        raise RuntimeError(f"shard {shard} failed: {err[-500:]}")
    return json.loads(out)


def merge(result):
    with index_lock:
        for term, n in result["counts"].items():
            index[term] = index.get(term, 0) + n
        with stats_lock:
            stats["shards"] += 1
            stats["docs"] += result["docs"]


def process(shard):
    merge(run_tool(shard, SHARDS[shard]))


def main():
    with ThreadPoolExecutor(max_workers=3) as pool:
        list(pool.map(process, sorted(SHARDS)))
    with open("index.json", "w") as f:
        json.dump(dict(sorted(index.items())), f, indent=1)
    digest = hashlib.sha256(json.dumps(dict(sorted(index.items()))).encode()).hexdigest()[:16]
    print(f"done: shards={stats['shards']} docs={stats['docs']} terms={len(index)} checksum={digest}")


if __name__ == "__main__":
    main()

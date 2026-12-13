#!/usr/bin/env python3
"""Compare a run's per-step trace against a trusted reference trace and say where they part.

  python3 tracediff.py reference.csv candidate.csv [--key step] [--rtol 1e-9] [--atol 1e-12] [--cols a,b]

Input: CSV (or TSV / whitespace) files with a header row. Rows are matched by --key if given,
otherwise by position. Non-numeric columns are compared as text.

Prints, per column: the first row that differs at all, the first row that differs beyond
tolerance, and the largest difference. Then a coarse timeline of the worst relative difference
per block of rows, so you can tell float noise (tiny, flat or slowly growing) from a real
regression (a jump of many orders of magnitude at one step). Exit code 0 = within tolerance,
1 = diverged, 2 = shape mismatch (different rows / columns).
"""
import argparse
import csv
import math
import sys


def load(path):
    with open(path, newline="") as f:
        sample = f.read(4096)
        f.seek(0)
        try:
            dialect = csv.Sniffer().sniff(sample, delimiters=",\t; ")
        except csv.Error:
            dialect = csv.excel
        rows = [r for r in csv.reader(f, dialect) if r]
    return rows[0], rows[1:]


def num(x):
    try:
        return float(x)
    except ValueError:
        return None


def rel(a, b):
    if a == b:
        return 0.0
    if math.isnan(a) or math.isnan(b):
        return math.inf
    return abs(a - b) / max(abs(a), abs(b), 1e-300)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("reference")
    ap.add_argument("candidate")
    ap.add_argument("--key", help="column that identifies a row (e.g. step, t, iteration)")
    ap.add_argument("--rtol", type=float, default=1e-9)
    ap.add_argument("--atol", type=float, default=1e-12)
    ap.add_argument("--cols", help="comma-separated subset of columns to compare")
    ap.add_argument("--blocks", type=int, default=12, help="rows of the timeline (default 12)")
    a = ap.parse_args()

    h1, r1 = load(a.reference)
    h2, r2 = load(a.candidate)
    cols = [c for c in h1 if c in h2 and c != a.key]
    if a.cols:
        cols = [c for c in a.cols.split(",") if c in cols]
    missing = sorted(set(h1) ^ set(h2))
    if missing:
        print(f"columns only in one file: {missing}")
    if a.key:
        k1, k2 = h1.index(a.key), h2.index(a.key)
        d2 = {r[k2]: r for r in r2}
        pairs = [(r[k1], r, d2.get(r[k1])) for r in r1]
        extra = len(set(d2) - {r[k1] for r in r1})
    else:
        pairs = [(str(i), x, y) for i, (x, y) in enumerate(zip(r1, r2))]
        extra = abs(len(r1) - len(r2))
    shape_bad = extra or any(y is None for _, _, y in pairs) or len(r1) != len(r2)
    if shape_bad:
        print(f"row mismatch: reference {len(r1)} rows, candidate {len(r2)} rows; "
              f"{sum(y is None for _, _, y in pairs)} reference rows missing in candidate")
    pairs = [p for p in pairs if p[2] is not None]

    worst_any = None
    timeline = [0.0] * max(1, a.blocks)
    nblk = len(timeline)
    print(f"{'column':<20} {'first diff':>12} {'first > tol':>12} {'max rel diff':>14} {'at':>10}")
    for c in cols:
        i1, i2 = h1.index(c), h2.index(c)
        first = first_tol = None
        maxd, maxat = 0.0, "-"
        for n, (key, x, y) in enumerate(pairs):
            va, vb = num(x[i1]), num(y[i2])
            if va is None or vb is None:
                d = 0.0 if x[i1] == y[i2] else math.inf
                bad = d > 0
            else:
                d = rel(va, vb)
                bad = abs(va - vb) > a.atol + a.rtol * max(abs(va), abs(vb))
            if d > 0 and first is None:
                first = key
            if bad and first_tol is None:
                first_tol = key
                if worst_any is None or n < worst_any[0]:
                    worst_any = (n, key, c)
            if d > maxd:
                maxd, maxat = d, key
            b = min(nblk - 1, n * nblk // max(1, len(pairs)))
            timeline[b] = max(timeline[b], d)
        print(f"{c:<20} {first or '-':>12} {first_tol or '-':>12} {maxd:>14.3e} {maxat:>10}")

    print("\nworst relative difference per block of rows (all columns):")
    for b, d in enumerate(timeline):
        lo = pairs[b * len(pairs) // nblk][0] if pairs else "-"
        mag = "identical" if d == 0 else f"{d:.1e}"
        bar = "" if d == 0 else "#" * (20 if d == math.inf else max(1, min(20, int(17 + math.log10(d)))))  # one # per decade above 1e-17
        print(f"  from {a.key or 'row'} {lo:>8}: {mag:>10} {bar}")

    if worst_any:
        n, key, c = worst_any
        print(f"\nFIRST DIVERGENCE beyond tolerance: {a.key or 'row'} {key} (column {c}). "
              f"Look at what the code does differently at or just before that point.")
        sys.exit(1)
    print("\nwithin tolerance" + (" (but rows/columns differ)" if shape_bad or missing else ""))
    sys.exit(2 if shape_bad or missing else 0)


if __name__ == "__main__":
    main()

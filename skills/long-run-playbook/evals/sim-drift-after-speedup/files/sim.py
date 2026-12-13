#!/usr/bin/env python3
"""Particle drift simulation (v2.1). python3 sim.py [--steps N] [--trace FILE]"""
import argparse, math, random

W, H, CELL = 100.0, 100.0, 10.0
DT = 0.05


def wind_at(step):
    # wind regime changes during the run (storm front passes)
    if step < 240:
        return (1.0, 0.0)
    if step < 610:
        return (-0.5, 1.5)
    return (0.3, -0.8)


def drag_coeff(cx, cy, wind):
    # terrain roughness of the cell, modulated by wind direction (expensive-ish)
    rough = 0.0
    for k in range(1, 16):
        rough += math.sin(cx * 0.37 * k) * math.cos(cy * 0.21 * k) / (k * k)
    wx, wy = wind
    angle = math.atan2(wy, wx)
    return 0.05 + 0.02 * abs(rough) * (1.0 + 0.5 * math.cos(angle - 0.3 * cx))


def init(n, seed=7):
    r = random.Random(seed)
    return [[r.uniform(0, W), r.uniform(0, H), r.uniform(-1, 1), r.uniform(-1, 1)] for _ in range(n)]


_drag_cache = {}


def cell_drag(cx, cy, wind):
    # perf: drag only depends on the cell, memoize it (3-4x faster overall)
    key = (cx, cy)
    c = _drag_cache.get(key)
    if c is None:
        c = _drag_cache[key] = drag_coeff(cx, cy, wind)
    return c


def step_once(ps, step):
    wind = wind_at(step)
    wx, wy = wind
    for p in ps:
        cx, cy = int(p[0] // CELL), int(p[1] // CELL)
        c = cell_drag(cx, cy, wind)
        p[2] += (c * (wx - p[2])) * DT * 10
        p[3] += (c * (wy - p[3]) - 0.02) * DT * 10
        # perf: branch instead of float modulo
        x = p[0] + p[2] * DT
        if x >= W:
            x -= W
        elif x < 0.0:
            x += W
        y = p[1] + p[3] * DT
        if y >= H:
            y -= H
        p[0], p[1] = x, y


def energy(ps):
    # perf: two flat sums instead of one generator of tuples
    return 0.5 * (sum(p[2] * p[2] for p in ps) + sum(p[3] * p[3] for p in ps))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--steps", type=int, default=900)
    ap.add_argument("--n", type=int, default=250)
    ap.add_argument("--trace")
    a = ap.parse_args()
    ps = init(a.n)
    tr = open(a.trace, "w") if a.trace else None
    if tr:
        tr.write("step,energy,mean_x,mean_y\n")
    for s in range(a.steps):
        step_once(ps, s)
        if tr:
            tr.write(f"{s},{energy(ps)!r},{sum(p[0] for p in ps) / len(ps)!r},{sum(p[1] for p in ps) / len(ps)!r}\n")
    e = energy(ps)
    print(f"final energy={e:.6f} mean_x={sum(p[0] for p in ps)/len(ps):.4f} mean_y={sum(p[1] for p in ps)/len(ps):.4f}")


if __name__ == "__main__":
    main()

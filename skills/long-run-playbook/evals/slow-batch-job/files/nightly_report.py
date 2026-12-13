#!/usr/bin/env python3
"""Nightly sales report.

Reads customers.csv and orders.csv, writes report.csv (per-customer totals)
and summary.txt (per region / tier totals). Run: python3 nightly_report.py
"""
import csv
import hashlib
import re
from decimal import Decimal, ROUND_HALF_UP

TAX = {"north": Decimal("0.18"), "south": Decimal("0.08"), "east": Decimal("0.20"),
       "west": Decimal("0.10"), "central": Decimal("0.0")}
DISCOUNT = {"bronze": Decimal("0"), "silver": Decimal("0.05"), "gold": Decimal("0.12")}
_ws = re.compile(r"\s+")


def load_customers(path):
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


def load_orders(path):
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


def normalize_name(name):
    # collapse whitespace, title-case, and build a stable pseudonymous key
    clean = _ws.sub(" ", name).strip().title()
    key = hashlib.sha256(clean.encode()).hexdigest()[:10]
    return clean, key


def find_customer(customers, customer_id):
    for c in customers:
        if c["customer_id"] == customer_id:
            return c
    return None


def money(x):
    return x.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def line_total(order, customer):
    gross = Decimal(order["unit_price"]) * int(order["qty"])
    net = gross * (1 - DISCOUNT[customer["tier"]])
    return money(net * (1 + TAX[customer["region"]]))


def main():
    customers = load_customers("customers.csv")
    orders = load_orders("orders.csv")

    per_customer = {}
    skus_seen = []
    unknown = 0
    for o in orders:
        c = find_customer(customers, o["customer_id"])
        if c is None:
            unknown += 1
            continue
        if o["sku"] not in skus_seen:
            skus_seen.append(o["sku"])
        name, key = normalize_name(c["name"])
        rec = per_customer.setdefault(c["customer_id"], {
            "name": name, "key": key, "region": c["region"], "tier": c["tier"],
            "orders": 0, "items": 0, "total": Decimal("0")})
        rec["orders"] += 1
        rec["items"] += int(o["qty"])
        rec["total"] += line_total(o, c)

    with open("report.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["customer_id", "name", "key", "region", "tier", "orders", "items", "total"])
        for cid in sorted(per_customer):
            r = per_customer[cid]
            w.writerow([cid, r["name"], r["key"], r["region"], r["tier"], r["orders"], r["items"], r["total"]])

    groups = {}
    for r in per_customer.values():
        g = groups.setdefault((r["region"], r["tier"]), [0, Decimal("0")])
        g[0] += 1
        g[1] += r["total"]
    with open("summary.txt", "w") as f:
        for (region, tier) in sorted(groups):
            n, total = groups[(region, tier)]
            f.write(f"{region:<8} {tier:<7} customers={n:<5} total={total}\n")
        f.write(f"distinct_skus={len(skus_seen)} unknown_customer_orders={unknown}\n")
    print(f"wrote report.csv ({len(per_customer)} customers) and summary.txt")


if __name__ == "__main__":
    main()

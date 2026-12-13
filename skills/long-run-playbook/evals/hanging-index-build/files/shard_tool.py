#!/usr/bin/env python3
"""Tokenize one shard of documents and print term counts as JSON on stdout.
Usage: python3 shard_tool.py SHARD_ID DOC_COUNT
Diagnostics go to stderr (one line per document)."""
import json, random, sys

WORDS = ("alpha beta gamma delta epsilon zeta eta theta iota kappa lambda mu nu xi omicron pi rho "
         "sigma tau upsilon phi chi psi omega").split()


def main():
    shard, n = int(sys.argv[1]), int(sys.argv[2])
    r = random.Random(1000 + shard)
    counts = {}
    for i in range(n):
        doc = [r.choice(WORDS) for _ in range(r.randint(20, 60))]
        for w in doc:
            counts[w] = counts.get(w, 0) + 1
        sys.stderr.write(f"[shard {shard}] doc {i}: {len(doc)} tokens, first={doc[0]} last={doc[-1]}\n")
    json.dump({"shard": shard, "docs": n, "counts": counts}, sys.stdout)


if __name__ == "__main__":
    main()

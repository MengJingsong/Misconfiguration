#!/usr/bin/env python3
"""A18: the agreement sample (CODEBOOK §7). Seeded and stratified by system; prints one group per line.

Usage: python3 paper/fix-patterns/sample.py   (reads paper/fix-patterns/raw.jsonl; run extract.py first)
"""
import json, os, random

HERE = os.path.dirname(os.path.abspath(__file__))
SEED = 20261211
SIZE = {'cassandra': 14, 'hadoop': 6, 'hbase': 4}   # owner, 2026-12-11


def sample():
    groups = {}
    for line in open(os.path.join(HERE, 'raw.jsonl'), encoding='utf-8'):
        r = json.loads(line)
        groups.setdefault(r['system'], []).append(r['group'])
    rng = random.Random(SEED)
    return [g for s in sorted(SIZE) for g in sorted(rng.sample(sorted(groups[s]), SIZE[s]))]


if __name__ == '__main__':
    print('\n'.join(sample()))

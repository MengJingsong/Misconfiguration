#!/usr/bin/env python3
"""The two draws of DESIGN.md §9, Amendment 12 (b) and (c); seed 20261218. Run from paper/baselines/.

    draw12.py scope   [--out results/scope-screen]   10 unverified P claims from the E, B and D kits
    draw12.py audit   [--out results/human-audit]    30 final rulings (10 M, 10 P, 10 N) from r1–r3, E, B, D

Inputs are the repository copies: claims/ (r1–r3), claims-ext/{e,b,d}/, results/bl1-rulings.csv (r1–r3),
results/bl1-ext-rulings.csv (E, B), results/bl1-deep-rulings.csv (D), verify/sample.csv. A kit whose files are
missing is left out and named in the output.

scope: eligible = final P claims of E, B, D, minus those that carry a V verdict (same constraint set as a claim of a
verified V case and a shared File.java:line, as bl1_ext_score.py). The 10 are split over the systems in proportion to
their share of the eligible claims (largest remainder); within a system the claims, sorted by claim id, are shuffled
and taken in order, skipping a claim with the same constraint set and a shared File.java:line as one already taken.
Writes <out>/draw.csv.

audit: for each of M, P, N in that order, all final rulings of that class across the kits, sorted by (kit, claim
id), are shuffled and the first 10 taken. The 30 get ids H01..H30 in a shuffled order. Writes <out>/sheet.csv (no AI
ruling, for the owner) and <out>/key.csv (kit, claim id, final ruling and matched rows; not to be opened before the
sheet is done).
"""
import csv
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from bl1_ext_score import locs, toks  # noqa: E402

SEED = 20261218
SYSTEMS = ('cassandra', 'hadoop', 'hbase')
CLAIMS = {'r1–r3': 'claims', 'E': 'claims-ext/e', 'B': 'claims-ext/b', 'D': 'claims-ext/d'}


def load_claims(kit):
    p = os.path.join(CLAIMS[kit], 'claims-all.csv')
    return {r['claim_id']: r for r in csv.DictReader(open(p, encoding='utf-8'))} if os.path.exists(p) else None


def load_rulings():
    out, missing = [], []
    for kit, path in (('r1–r3', 'results/bl1-rulings.csv'), ('E', 'results/bl1-ext-rulings.csv'),
                      ('B', 'results/bl1-ext-rulings.csv'), ('D', 'results/bl1-deep-rulings.csv')):
        cl = load_claims(kit)
        if cl is None or not os.path.exists(path):
            missing.append(kit)
            continue
        for r in csv.DictReader(open(path, encoding='utf-8')):
            if 'kind' in r and r['kind'] != kit:      # bl1-ext-rulings.csv holds E and B; r1–r3 has no kind
                continue
            if r['final'] == 'pending':
                raise SystemExit(f'{kit} {r["claim_id"]}: ruling pending')
            c = cl[r['claim_id']]
            out.append(dict(kit=kit, system=r['system'], claim_id=r['claim_id'], final=r['final'],
                            r_rows=r['r_rows'], r1_rows=r['r1_rows'], constraint=c['constraint'],
                            location=c['location'], description=c['description']))
    return out, missing


def v_claims():
    """(system, case, verdict, constraint tokens, locations) of every claim behind a verified V case."""
    cl = load_claims('r1–r3')
    key = {(s, r['adj_id']): r['claim_id'] for s in SYSTEMS
           for r in csv.DictReader(open(os.path.join('claims', s, 'claim-key.csv'), encoding='utf-8'))}
    out = []
    for r in csv.DictReader(open('verify/sample.csv', encoding='utf-8')):
        st = r['status']
        v = 'TP' if 'true positive' in st else 'FP' if 'false positive' in st else 'EX' if 'excluded' in st else ''
        for a in r['claims'].split(';'):
            c = cl[key[(r['system'], a.strip())]]
            out.append((r['system'], r['case'], v, toks(c['constraint']), locs(c['location'])))
    return out


def same(a, b):
    ta, tb = toks(a['constraint']), toks(b['constraint'])
    return bool(ta) and ta == tb and bool(locs(a['location']) & locs(b['location']))


def scope(out):
    rows, missing = load_rulings()
    vc = v_claims()
    pool = []
    for r in rows:
        if r['kit'] == 'r1–r3' or r['final'] != 'P':
            continue
        if any(s == r['system'] and tk and tk == toks(r['constraint']) and lc & locs(r['location'])
               for s, _, _, tk, lc in vc):
            continue
        pool.append(r)
    n = {s: sum(r['system'] == s for r in pool) for s in SYSTEMS}
    quota = {s: 10 * n[s] // len(pool) for s in SYSTEMS}
    rest = sorted(SYSTEMS, key=lambda s: -(10 * n[s] / len(pool) - quota[s]))
    for s in rest[:10 - sum(quota.values())]:
        quota[s] += 1
    rng = random.Random(SEED)
    drawn = []
    for s in SYSTEMS:
        sub = sorted((r for r in pool if r['system'] == s), key=lambda r: (r['kit'], r['claim_id']))
        rng.shuffle(sub)
        took = []
        for r in sub:
            if len(took) == quota[s]:
                break
            if any(same(r, t) for t in took):
                continue
            took.append(r)
        drawn += took
    os.makedirs(out, exist_ok=True)
    fields = ['screen_id', 'system', 'kit', 'claim_id', 'constraint', 'location', 'description']
    with open(os.path.join(out, 'draw.csv'), 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction='ignore'); w.writeheader()
        for i, r in enumerate(drawn, 1):
            w.writerow(dict(r, screen_id=f'S{i:02d}'))
    print(f'eligible P claims {len(pool)} {n}; quota {quota}; kits left out: {missing or "none"}')
    for i, r in enumerate(drawn, 1):
        print(f'S{i:02d}', r['system'], r['kit'], r['claim_id'], r['constraint'][:60])


def audit(out):
    rows, missing = load_rulings()
    rng = random.Random(SEED)
    drawn = []
    for cls in ('M', 'P', 'N'):
        sub = sorted((r for r in rows if r['final'] == cls), key=lambda r: (r['kit'], r['claim_id']))
        rng.shuffle(sub)
        drawn += sub[:10]
    rng.shuffle(drawn)
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(out, 'sheet.csv'), 'w', newline='', encoding='utf-8') as f, \
            open(os.path.join(out, 'key.csv'), 'w', newline='', encoding='utf-8') as g:
        w = csv.writer(f)
        w.writerow(['audit_id', 'system', 'rule', 'constraint', 'location', 'description',
                    'your_ruling', 'matched_case', 'evidence'])
        k = csv.writer(g)
        k.writerow(['audit_id', 'kit', 'claim_id', 'final', 'r_rows', 'r1_rows'])
        for i, r in enumerate(drawn, 1):
            rule = 'holder (ADJ-BRIEF-B)' if r['kit'] == 'B' else 'original (ADJ-BRIEF)'
            w.writerow([f'H{i:02d}', r['system'], rule, r['constraint'], r['location'], r['description'], '', '', ''])
            k.writerow([f'H{i:02d}', r['kit'], r['claim_id'], r['final'], r['r_rows'], r['r1_rows']])
    print(f'drawn {len(drawn)}; kits left out: {missing or "none"}')
    print({c: sum(r['final'] == c for r in drawn) for c in 'MPN'},
          {k: sum(r['kit'] == k for r in drawn) for k in CLAIMS})


if __name__ == '__main__':
    a = sys.argv[1:]
    what = a.pop(0)
    out = a[a.index('--out') + 1] if '--out' in a else f'results/{"scope-screen" if what == "scope" else "human-audit"}'
    {'scope': scope, 'audit': audit}[what](out)

#!/usr/bin/env python3
"""O7 spot audit: draw the true positives the owner and the advisor re-check by hand.

Usage: paper/spot-audit/draw.py [--paths]

Population: every phase-2 true positive that paper/results.py counts (the rows of
experiments/OOM-exp/<system>/cases/_INDEX.md whose verdict is "true positive").
Draw: 10 cases, split over the systems in proportion to their true-positive counts (largest
remainder), then a simple random sample inside each system. The cases of a system are sorted by
case id before sampling and the generator is seeded with SEED, so the draw repeats exactly and
nobody picks a case. SEED was fixed before the first draw and is never changed; a re-draw after
seeing the cases would defeat the audit.
"""
import hashlib, os, random, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import results  # noqa: E402

N = 10
SEED = 'O7 spot audit 2026-12-12'


def natural(cid):
    return [int(t) if t.isdigit() else t for t in re.split(r'(\d+)', cid)]


def population():
    pop = {}
    for s in sorted(os.listdir(results.OOM)):
        idx = os.path.join(results.OOM, s, 'cases', '_INDEX.md')
        if not os.path.isfile(idx):
            continue
        tp = [r for r in results.rows(idx) if '_bad' not in r and results.verdict(r) == 'true positive']
        pop[s] = sorted(tp, key=lambda r: natural(results.case_id(r)))
    return pop


def quotas(pop):
    total = sum(len(v) for v in pop.values())
    exact = {s: N * len(v) / total for s, v in pop.items()}
    q = {s: int(e) for s, e in exact.items()}
    for s in sorted(exact, key=lambda s: -(exact[s] - q[s]))[:N - sum(q.values())]:
        q[s] += 1
    return q


def main():
    pop = population()
    q = quotas(pop)
    rng = random.Random(int(hashlib.sha256(SEED.encode()).hexdigest(), 16))
    print('| # | System | Case | Mechanism | Evidence | Case file |\n|---|---|---|---|---|---|')
    n = 0
    for s in sorted(pop):
        for r in sorted(rng.sample(pop[s], q[s]), key=lambda r: natural(results.case_id(r))):
            n += 1
            m = re.search(r'\]\(([^)]+)\)', r['Link'])
            print('| %d | %s | %s | %s | %s · %s | %s |' % (
                n, s.capitalize(), results.case_id(r), results.mech(r), results.outcome(r), results.deploy(r),
                'experiments/OOM-exp/%s/cases/%s' % (s, m.group(1)) if m else r['Link']))
    print('\nPopulation: %s; drawn: %s; seed "%s".' % (
        ', '.join('%s %d' % (s, len(v)) for s, v in sorted(pop.items())),
        ', '.join('%s %d' % (s, q[s]) for s in sorted(q)), SEED))


if __name__ == '__main__':
    main()

#!/usr/bin/env python3
"""Check paper/v4-interventions/v4.jsonl against the repository.

1. Coverage: one row per phase-2 true positive of paper/results.py (matched by the case file), no row twice.
2. Evidence: each row's quote is found at its cited line of the case file (+-4 lines; ASCII stand-ins such as
   ">=", "x", "--" for the file's "≥", "×", "—" are accepted).
Prints the counts per system; exit status 1 if a check fails.   Usage: python3 paper/v4-interventions/check.py
"""
import collections, json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, 'paper'))
import results as R  # noqa: E402

SYSTEMS = ('cassandra', 'hadoop', 'hbase')


def load():
    with open(os.path.join(HERE, 'v4.jsonl'), encoding='utf-8') as f:
        return [json.loads(l) for l in f if l.strip()]


def folder(row):
    """Case file of an audit row, relative to the system's cases/ folder (from its evidence path)."""
    return row['evidence'].rsplit(':', 1)[0].split('/cases/')[1]


def tp_folders(system):
    """Case files (relative to cases/) of the true positives in the system's _INDEX.md."""
    out = []
    for r in R.rows(os.path.join(R.OOM, system, 'cases', '_INDEX.md')):
        if '_bad' in r or R.verdict(r) != 'true positive':
            continue
        m = re.search(r'\]\(([^)]+\.md)\)', r['Link'])
        out.append(m.group(1) if m else '?' + r['Case'][:40])
    return out


def norm(s):
    for a, b in (('≥', '>='), ('≤', '<='), ('×', 'x'), ('—', '--'), ('–', '-'), ('≈', '~'), ('…', '...')):
        s = s.replace(a, b)
    return re.sub(r'\s+', ' ', s).strip()


def main():
    rows, bad = load(), []
    for s in SYSTEMS:
        mine = [r for r in rows if r['system'] == s]
        have, want = collections.Counter(folder(r) for r in mine), set(tp_folders(s))
        for f in sorted(want - set(have)):
            bad.append('%s: true positive without an audit row: %s' % (s, f))
        for f in sorted(set(have) - want):
            bad.append('%s: audit row for a case that is not a true positive now: %s' % (s, f))
        for f, n in have.items():
            if n > 1:
                bad.append('%s: %d audit rows for %s' % (s, n, f))
        c = collections.Counter(r['v4'] for r in mine if folder(r) in want)
        print('%-10s true positives %2d   yes %2d   partial %d   other %d' % (
            s, len(want), c['yes'], c['partial'], sum(c.values()) - c['yes'] - c['partial']))
    for r in rows:
        path, line = r['evidence'].rsplit(':', 1)
        try:
            with open(os.path.join(ROOT, path), encoding='utf-8') as f:
                lines = f.read().split('\n')
        except OSError:
            bad.append('%s %s: no file %s' % (r['system'], r['case'], path))
            continue
        n = int(line)
        ctx = norm(' '.join(lines[max(0, n - 5):n + 4]))
        frags = [f for f in (norm(x) for x in norm(r['quote']).split('...')) if len(f) >= 20]
        if not any(f[:60] in ctx for f in frags):
            bad.append('%s %s: quote not found at %s:%s' % (r['system'], r['case'], os.path.basename(path), line))
    for b in bad:
        print('FAIL', b)
    print('%d rows, %d problems' % (len(rows), len(bad)))
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())

#!/usr/bin/env python3
"""file-stage4-attempt.py ORDER N DATE : file attempt N (N >= 2) of a retry-list case (redesign-playbook §4-5).

Input (outside the repo): ~/writeup-hbase/s4/o<ORDER>a<N>/
  filing.json (order, attempt, stem, node, unit, cluster, effect, outcome_class, stage4_cell, frozen_sha256, retry, ...)
  attempt-<N>-design.md, results-attempt-<N>.md, run-a<N>/ (excerpts), harness-a<N>/ (instruments)
Output (repository), the attempt-1 files untouched except for one pointer line:
  results/<stem>--attempt-<N>-design.md, results/<stem>--attempt-<N>.md, results/<stem>/attempt-<N>/, harness/<stem>/attempt-<N>/,
  _INDEX.md §1 "Stage 4" and "Outcome class" cells (class cell keeps the history), queue.csv `stage4` = new class,
  a case-notes.md row, the retry-list row closed (or re-opened with the new reason if `retry` is set: attempt N+1 needs the owner).
The case file is not changed (attempt N's design lives in its own file)."""
import csv, json, os, re, shutil, sys
order, n, date = sys.argv[1], int(sys.argv[2]), sys.argv[3]
W = os.path.expanduser('~/writeup-hbase/s4/o%sa%d' % (order, n))
HERE = os.path.dirname(os.path.abspath(__file__))
HB = os.path.abspath(os.path.join(HERE, '..', '..'))
S3 = os.path.join(HB, 'stage3-ai-deep-read', 'jingsong')
f = json.load(open(os.path.join(W, 'filing.json')))
stem, cls = f['stem'], f['outcome_class']
assert str(f['order']) == order and int(f['attempt']) == n
qp = os.path.join(S3, 'queue.csv')
row = next(r for r in csv.DictReader(open(qp)) if r['order'] == order)
assert row['case_file'] + '--autonomous' == stem, (row['case_file'], stem)
prev = row['stage4']
R = os.path.join(HERE, 'results')
for src, dst in (('attempt-%d-design.md' % n, '%s--attempt-%d-design.md' % (stem, n)),
                 ('results-attempt-%d.md' % n, '%s--attempt-%d.md' % (stem, n))):
    assert not os.path.exists(os.path.join(R, dst)), dst
    shutil.copyfile(os.path.join(W, src), os.path.join(R, dst))
for src, dst in (('run-a%d' % n, os.path.join(R, stem, 'attempt-%d' % n)),
                 ('harness-a%d' % n, os.path.join(HERE, 'harness', stem, 'attempt-%d' % n))):
    assert not os.path.exists(dst), dst
    shutil.copytree(os.path.join(W, src), dst)
# pointer in the attempt-1 results file (the only edit it gets)
a1 = os.path.join(R, stem + '.md')
ptr = '\n## Later attempt\n\nAttempt %d (%s): [%s--attempt-%d.md](%s--attempt-%d.md) (design [%s--attempt-%d-design.md](%s--attempt-%d-design.md)) — %s. The latest attempt\'s class is the case\'s class (redesign playbook §5).\n' % (
    n, date, stem, n, stem, n, stem, n, stem, n, cls)
open(a1, 'a').write(ptr)
# _INDEX §1 cells
res_link = '../../stage4-runtime-verification/jingsong/results/%s--attempt-%d.md' % (stem, n)
ip = os.path.join(S3, '_INDEX.md')
lines = open(ip).read().split('\n')
key = '](cases/%s.md)' % stem
hit = [i for i, l in enumerate(lines) if key in l and l.startswith('| [')]
assert len(hit) == 1, hit
cells = lines[hit[0]].split(' | ')
cells[-2] = '[%s](%s)' % (f['stage4_cell'], res_link)
cells[-1] = '%s (attempt %d; attempt %d %s) |' % (cls, n, n - 1, prev)
lines[hit[0]] = ' | '.join(cells)
open(ip, 'w').write('\n'.join(lines))
# queue.csv
rows = list(csv.DictReader(open(qp)))
for r in rows:
    if r['order'] == order:
        r['stage4'] = cls
with open(qp, 'w', newline='') as fh:
    w = csv.DictWriter(fh, list(rows[0].keys()), lineterminator='\n'); w.writeheader(); w.writerows(rows)
# case-notes row
cn = os.path.join(HERE, 'case-notes.md'); c = open(cn).read()
r = '| %s (attempt %d) | `%s` | `%s` | %s | %s | %s | [results](results/%s--attempt-%d.md) |' % (
    order, n, stem, f['node'], f['unit'], f['cluster'], cls, stem, n)
if r not in c:
    head, sep, tail = c.partition('\n\n## ')
    c = head.rstrip('\n') + '\n' + r + '\n' + (sep + tail if sep else ''); open(cn, 'w').write(c)
# retry-list row
rl = os.path.join(HB, 'stage4-runtime-verification', 'retry-list.md')
L = open(rl).read().split('\n')
hit = [i for i, l in enumerate(L) if re.match(r'\| \d+ \| ', l) and '(HB %s)' % order in l]
assert len(hit) == 1, hit
cells = L[hit[0]].rstrip().rstrip('|').rstrip().split(' | ')
if f.get('retry'):
    cells[-1] = cells[-1] + '; attempt %d (%s) → %s, did not settle: %s Attempt %d needs the owner\'s approval: %s' % (
        n, date, cls, f['retry']['why'], n + 1, f['retry']['change'])
    cells[-1] = 'open — ' + cells[-1]
else:
    cells[-1] = 'closed (%s) → %s, attempt %d ([results](jingsong/results/%s--attempt-%d.md))' % (date, cls, n, stem, n)
L[hit[0]] = ' | '.join(cells) + ' |'
open(rl, 'w').write('\n'.join(L))
print('filed attempt %d of order %s: %s (was %s)' % (n, order, cls, prev))

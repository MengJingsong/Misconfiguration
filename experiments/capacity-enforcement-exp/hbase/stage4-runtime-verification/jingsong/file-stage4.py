#!/usr/bin/env python3
"""File one finished HBase stage-4 case (Jingsong's share) into the repository, as Hadoop's stage-4 filing does.

Input: a worker folder outside the repository, ~/writeup-hbase/s4/o<ORDER>/, holding
  filing.json     order, stem (ends in --autonomous), node, unit, cluster, outcome_class, stage4_cell,
                  amendments, frozen_sha256, retry ({"why", "change"} or null)
  results.md      the results file, written for its place in results/
  case-amended.md the case file with its dated amendments and section D
  run1/           small raw excerpts (<= 5 MB)        harness/   the instruments
Output (repository): results/<stem>.md, results/<stem>/run1/, harness/<stem>/, the case file replaced by case-amended.md,
a new _INDEX.md §2 sha256 row, _INDEX.md §1 "Stage 4" and "Outcome class" cells, queue.csv `stage4` = outcome class,
a case-notes.md row, and a retry-list.md row when filing.json has `retry`.
Usage: file-stage4.py ORDER [DATE]          (does not commit)"""
import csv, hashlib, json, os, shutil, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))                     # hbase/stage4-runtime-verification/jingsong
HB = os.path.dirname(os.path.dirname(HERE))                            # hbase/
S3 = os.path.join(HB, 'stage3-ai-deep-read', 'jingsong')
order = sys.argv[1] if len(sys.argv) > 1 else sys.exit(__doc__)
date = sys.argv[2] if len(sys.argv) > 2 else '2026-12-08'
W = os.path.expanduser('~/writeup-hbase/s4/o%s' % order)
f = json.load(open(os.path.join(W, 'filing.json')))
stem = f['stem']
assert stem.endswith('--autonomous'), stem
cls = f['outcome_class']
assert cls in ('true positive', 'false positive', 'true negative', 'false negative', 'undetermined',
               'weak true positive', 'weak false positive', 'weak true negative', 'weak false negative'), cls

# queue row must match
qp = os.path.join(S3, 'queue.csv')
rows = list(csv.DictReader(open(qp)))
row = next(r for r in rows if r['order'] == str(order))
assert row['case_file'] + '--autonomous' == stem, (row['case_file'], stem)

for p in ('results.md', 'case-amended.md', 'run1', 'harness'):
    assert os.path.exists(os.path.join(W, p)), 'missing ' + p
size = int(subprocess.check_output(['du', '-sb', os.path.join(W, 'run1')]).split()[0])
assert size <= 5 * 2**20, 'run1/ is %d B; trim it' % size

# results, excerpts, harness
R = os.path.join(HERE, 'results')
os.makedirs(R, exist_ok=True)
shutil.copyfile(os.path.join(W, 'results.md'), os.path.join(R, stem + '.md'))
for src, dst in (('run1', os.path.join(R, stem, 'run1')), ('harness', os.path.join(HERE, 'harness', stem))):
    if os.path.exists(dst):
        shutil.rmtree(dst)
    shutil.copytree(os.path.join(W, src), dst)

# case file and sha row
case = os.path.join(S3, 'cases', stem + '.md')
shutil.copyfile(os.path.join(W, 'case-amended.md'), case)
sha = hashlib.sha256(open(case, 'rb').read()).hexdigest()
res_link = '../../stage4-runtime-verification/jingsong/results/%s.md' % stem
ip = os.path.join(S3, '_INDEX.md')
s = open(ip).read()
lines = s.split('\n')
key = '](cases/%s.md)' % stem
hit = [i for i, l in enumerate(lines) if key in l and l.startswith('| [')]
assert len(hit) == 1, 'index rows for %s: %d' % (stem, len(hit))
cells = lines[hit[0]].split(' | ')
cells[-2] = '[%s](%s)' % (f['stage4_cell'], res_link)
cells[-1] = cls + ' |'
lines[hit[0]] = ' | '.join(cells)
note = 'stage-4 amendments %s and section D (frozen version sha256 `%s`); filed with its results' % (
    f.get('amendments') or 'none', f['frozen_sha256'])
lines = '\n'.join(lines).rstrip('\n').split('\n')
lines.append('| `%s.md` | `%s` | %s, %s ([results](%s)) |' % (stem, sha, date, note, res_link))
open(ip, 'w').write('\n'.join(lines) + '\n')

row['stage4'] = cls
rows = list(csv.DictReader(open(qp)))                                   # re-read just before writing
for r in rows:
    if r['order'] == str(order):
        r['stage4'] = cls
with open(qp, 'w', newline='') as fh:
    w = csv.DictWriter(fh, list(rows[0].keys()), lineterminator='\n')
    w.writeheader()
    w.writerows(rows)

# case-notes.md row
cn = os.path.join(HERE, 'case-notes.md')
if not os.path.exists(cn):
    open(cn, 'w').write(
        '# Stage 4 — notes from the closed HBase cases (Jingsong\'s share)\n\n'
        'Read after the protocol, [`../../../stage4-runtime-verification/README.md`](../../../stage4-runtime-verification/README.md), '
        'and the node setup ([`environment.md`](environment.md)). One row per closed case (added by [`file-stage4.py`](file-stage4.py)); '
        'lessons below the table.\n\n'
        '| Order | Case (stem) | Node | Unit | Cluster | Outcome class | Results |\n|---|---|---|---|---|---|---|\n')
c = open(cn).read()
r = '| %s | `%s` | `%s` | %s | %s | %s | [results](results/%s.md) |' % (
    order, stem, f['node'], f['unit'], f['cluster'], cls, stem)
if r not in c:
    head, sep, tail = c.partition('\n\n## ')
    head = head.rstrip('\n') + '\n' + r + '\n'
    c = head + (sep + tail if sep else '')
    open(cn, 'w').write(c)

# retry list
if f.get('retry'):
    rl = os.path.join(HB, 'stage4-runtime-verification', 'retry-list.md')
    if not os.path.exists(rl):
        open(rl, 'w').write(
            '# Phase-1 retry list — HBase (capacity-enforcement-exp, stage 4)\n\n'
            '*Created %s with its first row.* Cases whose stage-4 doubt is unresolved and needs a new verification design. '
            'Process: [`../../stage4-runtime-verification/redesign-playbook.md`](../../stage4-runtime-verification/redesign-playbook.md). '
            '`HB n` = queue order in [`../stage3-ai-deep-read/jingsong/queue.csv`](../stage3-ai-deep-read/jingsong/queue.csv).\n\n'
            '## 1. Retry rows\n\n'
            '| # | Case (→ case file, results) | Class before | Entered | Why retry (doubt) | What attempt 2 must change | Status |\n'
            '|---|---|---|---|---|---|---|\n' % date)
    t = open(rl).read()
    if stem not in t:
        n = sum(1 for l in t.split('\n') if l.startswith('| ') and l[2:3].isdigit()) + 1
        base = stem[:-len('--autonomous')]
        t = t.rstrip('\n') + '\n| %d | [`%s`](../stage3-ai-deep-read/jingsong/cases/%s.md) ([results](jingsong/results/%s.md)) (HB %s) | %s | %s | %s | %s | open |\n' % (
            n, base, stem, stem, order, cls, date, f['retry']['why'], f['retry']['change'])
        open(rl, 'w').write(t)
print(order, stem, cls, sha[:12])

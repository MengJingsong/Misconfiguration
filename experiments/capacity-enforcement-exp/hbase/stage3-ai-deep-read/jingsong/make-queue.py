#!/usr/bin/env python3
"""Build Jingsong's HBase queue.csv: every band A, B, C unit of HBase stage 2, `if` and extension together.

HBase was banded in one run (2026-12-07), so unlike Hadoop (make-abc-queue.py, then
append-ext-to-queue.py) one script builds the whole queue. Read order: band A, then B, then C; within a
band the anchors last (already source-read, see ../../stage2-ai-preprocessing/anchors.md), then units
grouped by source file and line so siblings are written up together (a verdict unit sorts by its first
use site). Anchors are marked `anchor=yes` and are skipped by "start the next batch of N".

Columns as Hadoop's queue. Do not regenerate over a queue.csv with filled-in status columns: the script
refuses if queue.csv exists (pass --force only for a queue with no status filled in).

Usage (repo root): experiments/capacity-enforcement-exp/hbase/stage3-ai-deep-read/jingsong/make-queue.py
Needs codeql-queries/results/hbase/*.csv (gitignored).
"""
import csv
import importlib.util
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.normpath(os.path.join(HERE, *['..'] * 5))
RES = os.path.join(REPO, 'codeql-queries', 'results', 'hbase')
BANDS = os.path.join(REPO, 'experiments/capacity-enforcement-exp/hbase/stage2-ai-preprocessing/bands.csv')
QUEUE = os.path.join(HERE, 'queue.csv')

if os.path.exists(QUEUE) and '--force' not in sys.argv:
    sys.exit('%s exists; refusing to overwrite (see the docstring)' % QUEUE)

spec = importlib.util.spec_from_file_location('mk', os.path.join(REPO, 'codeql-queries', 'scripts', 'make-stage2-batches.py'))
mk = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mk)
cfg = mk.SYSTEMS['hbase']
units = {u['id']: u for u in mk.load(RES, cfg)}
units.update({u['id']: u for u in mk.load_extension(RES, cfg) if u['id'].startswith(('E:', 'C:'))})

# location of each unit for grouping: (path, line)
nar = mk.row_ids(list(csv.DictReader(open(os.path.join(RES, 'NarrowedIfStatements.csv')))))
hel = list(csv.DictReader(open(os.path.join(RES, 'HelperGuardedIfStatements.csv'))))
loc = {r['uid']: (r['path'], int(r['line'])) for r in nar}
for r in hel:
    loc.setdefault('helper:' + r['helper'], (r['path'], int(r['line'])))
for uid, u in units.items():
    if uid.startswith(('E:', 'C:')):
        p, _, ln = u['target'].split(' ')[0].rpartition(':')
        loc[uid] = (p, int(ln))

bands = [b for b in csv.DictReader(open(BANDS)) if b['band'] in ('A', 'B', 'C')]
missing = [b['uid'] for b in bands if b['uid'] not in units]
if missing:
    sys.exit('units not in the stage-1 CSVs (stale CSV?): %d, e.g. %s' % (len(missing), missing[:3]))
anchors = {b['uid'] for b in bands if b['model'] == 'source-read'}
bands.sort(key=lambda b: ('ABC'.index(b['band']), b['uid'] in anchors) + loc[b['uid']] + (b['uid'],))

cols = ['order', 'uid', 'kind', 'band', 'anchor', 'stage2_reason', 'text', 'case_file', 'estimate', 'stage4']
with open(QUEUE, 'w', newline='') as f:
    w = csv.DictWriter(f, cols, lineterminator='\n')
    w.writeheader()
    for i, b in enumerate(bands, 1):
        u = units[b['uid']]
        w.writerow(dict(order=i, uid=b['uid'], kind=u['kind'], band=b['band'],
                        anchor='yes' if b['uid'] in anchors else '', stage2_reason=b['reason'],
                        text=u['text'], case_file='', estimate='', stage4=''))
by = {}
for b in bands:
    by[b['band']] = by.get(b['band'], 0) + 1
print('units %d (anchors %d): %s' % (len(bands), len(anchors), by))

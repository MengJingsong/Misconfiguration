#!/usr/bin/env python3
"""Match each reference item (reference.csv) against pipeline stages 1-3 (mechanically).

Stage 4, stage 5 and phase 2 follow from the stage-3 case(s) and are filled in by
hand-checked columns in pipeline-match.csv (see README §3). This script writes
raw/pipeline-match-auto.csv with, per reference item:

  s1_units       stage-1 units whose comparison sits at the item (same file, |line diff| <= 1):
                 Narrowed / Enforcement rows at the line, HelperGuarded units whose helperLine is the line,
                 verdict units whose use site is the line
  s1_setunits    capacity-set units for the item's limit field (indirect only; reported, not counted)
  best_band      best band among s1_units (A < B < C < D)
  s3_status      per unit, from the stage-3 tracking files: case / read-not-case / queued-not-read / not-queued
  s3_cases       case files whose entry pointer is at the item (|line diff| <= 2)

Run from the repo root: python3 paper/recall-memtable/raw/match-pipeline.py
"""
import csv, os, re, sys, importlib.util

R = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..'))
HERE = os.path.join(R, 'paper', 'recall-memtable')
P = 'src/java/org/apache/cassandra/'
RES = os.path.join(R, 'codeql-queries', 'results', 'cassandra')
S3 = os.path.join(R, 'experiments', 'capacity-enforcement-exp', 'cassandra', 'stage3-ai-deep-read')
BANDS = os.path.join(R, 'experiments', 'capacity-enforcement-exp', 'cassandra', 'stage2-ai-preprocessing', 'bands.csv')
RANK = {'A': 0, 'B': 1, 'C': 2, 'D': 3}

bands = {r['uid']: r for r in csv.DictReader(open(BANDS))}

# ---- stage-1 units, all of them (not only in-scope call sites), keyed by comparison site
sites = {}   # (relpath, line) -> list of (unit, query, cmp)
def add(path, line, unit, q, cmpx):
    if path.startswith(P):
        path = path[len(P):]
    sites.setdefault((path, int(line)), []).append((unit, q, cmpx))

seen = {}
for r in csv.DictReader(open(os.path.join(RES, 'NarrowedIfStatements.csv'))):
    k = (r['path'], r['line']); seen[k] = seen.get(k, 0) + 1
    add(r['path'], r['line'], '%s:%s#%d' % (r['path'], r['line'], seen[k]), 'Narrowed', '%s %s %s' % (r['lhs'], r['op'], r['rhs']))

def helper_file(fqn):
    cls = fqn.rsplit('.', 1)[0].split('$')[0]          # org.apache.cassandra.x.Y
    return cls.replace('org.apache.cassandra.', '').replace('.', '/') + '.java'
for r in csv.DictReader(open(os.path.join(RES, 'HelperGuardedIfStatements.csv'))):
    if not r['helper'].startswith('org.apache.cassandra.'):
        continue
    add(helper_file(r['helper']), r['helperLine'], 'helper:' + r['helper'], 'HelperGuarded(helper body)', '%s %s %s' % (r['lhs'], r['op'], r['rhs']))
    add(r['path'], r['line'], 'helper:' + r['helper'], 'HelperGuarded(call site)', r['helper'])

spec = importlib.util.spec_from_file_location('m', os.path.join(R, 'codeql-queries', 'scripts', 'make-stage2-batches.py'))
m = importlib.util.module_from_spec(spec); sys.argv = ['x']; spec.loader.exec_module(m)
def rank(r):
    p = r['pattern']; return m.CONTEXT_ORDER.index(p.split('/', 1)[1]) if p.startswith('comparison/') else 0
prim = {}
for r in csv.DictReader(open(os.path.join(RES, 'EnforcementPlaces.csv'))):
    if r['pattern'].startswith('verdict-'):
        add(r['path'], r['line'], 'E:verdict:' + r['detail'].split(' ')[0], 'Enforcement verdict use site', r['detail'])
        continue
    key = (r['path'], int(r['line']), r['pattern'].split('/')[0], r['lhs'], r['op'], r['rhs'],
           '' if r['pattern'].startswith('comparison/') else r['detail'])
    if key not in prim or rank(r) < rank(prim[key]):
        prim[key] = r
seen = {}
for r in sorted(prim.values(), key=lambda r: (r['path'], int(r['line']), r['pattern'], r['lhs'], r['op'], r['rhs'], r['detail'])):
    k = (r['path'], r['line']); seen[k] = seen.get(k, 0) + 1
    add(r['path'], r['line'], 'E:%s:%s#%d' % (r['path'], r['line'], seen[k]), 'Enforcement ' + r['pattern'],
        ' '.join(x for x in (r['lhs'], r['op'], r['rhs']) if x))
capset = {}  # (relpath, target-field-short) -> unit
seen = {}
for r in sorted(csv.DictReader(open(os.path.join(RES, 'CapacitySetPlaces.csv'))),
                key=lambda r: (r['path'], int(r['line']), r['pattern'], r['detail'], r['target'], r['value'])):
    k = (r['path'], r['line']); seen[k] = seen.get(k, 0) + 1
    uid = 'C:%s:%s#%d' % (r['path'], r['line'], seen[k])
    if r['target']:
        capset.setdefault(r['target'].split('.')[-1], []).append(uid)

# ---- stage-3 tracking
status = {}   # unit -> (status, detail)
def put(u, s, d):
    order = ['case', 'read-not-case', 'queued-not-read', 'not-queued']
    if u not in status or order.index(s) < order.index(status[u][0]):
        status[u] = (s, d)
for f in ('writeup-set-A.csv', 'writeup-set-B.csv'):
    for r in csv.DictReader(open(os.path.join(S3, f))):
        t = r['target']
        keys = ['helper:' + t[len('helper '):]] if t.startswith('helper ') else [t]
        for k in keys:
            s = 'case' if r['case_file'] else 'read-not-case'
            put(k, s, '%s order %s: %s' % (f, r['order'], r['case_file'] or r['stage3_record'][:80]))
for f in ('band-d-progress-setA.csv', 'band-d-progress-setB.csv'):
    for r in csv.DictReader(open(os.path.join(S3, f))):
        st = r['status']
        s = {'case-filed': 'case', 'refused': 'read-not-case', 'covered': 'read-not-case',
             'unresolved': 'read-not-case', 'open': 'queued-not-read'}.get(st)
        if s:
            put(r['uid'], s, '%s: %s %s' % (f, st, r['pointer'] or r['ground'][:60]))
for r in csv.DictReader(open(os.path.join(S3, 'writeup-set-ext.csv'))):
    o = int(r['order'])
    if o > 239:
        s = 'queued-not-read'
    elif r['case_file']:
        s = 'case'
    else:
        s = 'read-not-case'
    put(r['uid'], s, 'writeup-set-ext order %d: %s' % (o, (r['case_file'] or r['stage3_record'])[:110]))

def unit_status(u):
    if u in status:
        return status[u]
    if u.startswith('E:') or u.startswith('C:'):
        b = bands.get(u, {}).get('band')
        return ('not-queued', 'extension band %s, not in writeup-set-ext' % b) if b == 'D' else ('?', 'extension unit not tracked')
    # if-corpus row with no tracking row: a pre-existing target (case pointer) or unknown
    return ('?', 'no tracking row')

# rows keyed by path:line (writeup sets use path:line, not uid)
def lookup(u):
    s = unit_status(u)
    if s[0] == '?' and '#' in u and not u.startswith(('E:', 'C:')):
        s2 = status.get(u.split('#')[0])
        if s2:
            return s2
    return s

cases = []
for line in open(os.path.join(HERE, 'raw', 'pipeline-stage3-cases-inscope.tsv')):
    f, p, l = line.rstrip('\n').split('\t')
    cases.append((f, p, int(l)))

ref = list(csv.DictReader(open(os.path.join(HERE, 'reference.csv'))))
out = []
for it in ref:
    f, l = it['file'], int(it['line'])
    units = []
    for d in (-1, 0, 1):
        for u in sites.get((f, l + d), []):
            if u[0] not in [x[0] for x in units]:
                units.append(u)
    bandsel = [bands[u[0]]['band'] for u in units if u[0] in bands]
    best = min(bandsel, key=lambda b: RANK[b]) if bandsel else ''
    st = [(u[0], ) + lookup(u[0]) for u in units]
    order = ['case', 'read-not-case', 'queued-not-read', 'not-queued', '?']
    best3 = min((s[1] for s in st), key=order.index) if st else ''
    cs = [c[0] for c in cases if c[1] == f and abs(c[2] - l) <= 2]
    lim = re.findall(r'[A-Za-z_][A-Za-z0-9_]*', it.get('limit_operand', '') or '')
    setu = sorted({u for w in lim for u in capset.get(w, []) if f.split('/')[-1] in u})
    out.append({
        'ref_id': it['ref_id'], 'file': f, 'line': l,
        's1_units': ' ; '.join('%s [%s, band %s]' % (u[0].replace(P, ''), u[1], bands.get(u[0], {}).get('band', '-')) for u in units),
        's1_setunits': ' ; '.join(x.replace(P, '') + ' [band %s]' % bands.get(x, {}).get('band', '-') for x in setu),
        'best_band': best,
        's3_best_status': best3,
        's3_status': ' ; '.join('%s: %s (%s)' % (s[0].replace(P, ''), s[1], s[2]) for s in st),
        's3_cases_at_line': ' '.join(cs),
    })
w = csv.DictWriter(open(os.path.join(HERE, 'raw', 'pipeline-match-auto.csv'), 'w'), fieldnames=list(out[0].keys()))
w.writeheader(); w.writerows(out)
from collections import Counter
print('items', len(out))
print('stage 1 hit', sum(1 for o in out if o['s1_units']))
print('bands', Counter(o['best_band'] for o in out))
print('stage 3', Counter(o['s3_best_status'] for o in out))
print('case at line', sum(1 for o in out if o['s3_cases_at_line']))

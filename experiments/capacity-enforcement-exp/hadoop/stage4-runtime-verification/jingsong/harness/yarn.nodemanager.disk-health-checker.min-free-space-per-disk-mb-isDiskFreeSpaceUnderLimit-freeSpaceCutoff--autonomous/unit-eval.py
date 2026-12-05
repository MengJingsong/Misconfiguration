#!/usr/bin/env python3
"""Order 61 unit-tier evaluator: applies B2f (A2) and the B2g rows U0-U4 (A3) to the FSV lines. Usage: unit-eval.py fsv-lines.txt surefire.txt"""
import re, sys
lines = open(sys.argv[1]).read().splitlines()
sure = open(sys.argv[2]).read() if len(sys.argv) > 2 else ''
def kv(line):
    d = {}
    for p in line.split(',')[1:]:
        if '=' in p:
            k, v = p.split('=', 1); d[k] = v
    return d
fsv = {}; dcs = []; svc = {}
for ln in lines:
    tag = ln.split(',')[0]; step = ln.split(',')[1] if ',' in ln else ''
    if tag == 'FSV': fsv[step] = kv(ln)
    elif tag == 'FSV-DC': dcs.append(kv(ln))
    elif tag == 'FSV-SVC': svc[step] = kv(ln)
expect = {'2a-pre': 0, '2b-written': 0, '2c-deleted': 0, '3a-pre': 0, '3b-written': 1, '3c-deleted': 0,
          '4a-Fs+1': 1, '4b-Fs': 0, '5a-pre': 0, '5b-written': 1, '5c-truncated200': 1, '5d-deleted': 0}
invalid, refute, notes, miss = [], [], [], []
ok_tests = re.search(r'Tests run: 1, Failures: 0, Errors: 0', sure)
if not ok_tests: invalid.append('surefire: test not run or failed')
if 'FSV-END' not in open(sys.argv[1]).read(): invalid.append('FSV-END missing')
for d in dcs:
    if d.get('diskFreeSpaceThresholdEnabled') != 'true': invalid.append('free-space flag not true: %s' % d)
for st, e in expect.items():
    r = fsv.get(st)
    if r is None: invalid.append('missing step ' + st); continue
    full = int(r['full']); good = int(r['good']); op = int(r['operand']); cut = int(r['cutoffInEffect'])
    lt = op < cut
    if abs(int(r['operandAfter']) - op) > 1: invalid.append('%s operand drift %s->%s' % (st, op, r['operandAfter']))
    if full and not r['msg'].startswith('free space below limit of %dMB' % cut):
        invalid.append('%s full with another cause: %s %s' % (st, r['cause'], r['msg']))
    if int(r['failed']) != full: invalid.append('%s failed=%s full=%s (another error)' % (st, r['failed'], full))
    if lt and good: refute.append('%s operand %d < cutoff %d but dir good' % (st, op, cut))
    if bool(full) != lt: miss.append('%s full=%d but operand %d vs cutoff %d' % (st, full, op, cut))
    if full != e: miss.append('%s full=%d, B2f expects %d' % (st, full, e))
    print('%-16s cutoff=%-6d operand=%-6d op<cut=%-5s good=%d full=%d expect_full=%d msg=%s' % (st, cut, op, lt, good, full, e, r['msg']))
sv = {k.split(',')[0]: v for k, v in svc.items()}
for st, (n, healthy, alloc) in {'6a-init': (1, 'true', 'ok'), '6b-written': (0, 'false', 'IOException'), '6c-deleted': (1, 'true', 'ok')}.items():
    r = sv.get(st)
    if r is None: invalid.append('missing ' + st); continue
    print('%-16s L=%s operandNow=%s localDirs=%s logDirs=%s healthy=%s alloc=%s' % (st, r['L'], r['operandNow'], r['localDirs'], r['logDirs'], r['areDisksHealthy'], r['getLocalPathForWrite'][:60]))
    got = (int(r['localDirs']), int(r['logDirs']), r['areDisksHealthy'], r['getLocalPathForWrite'].split(':')[0])
    if got != (n, n, healthy, alloc):
        m = '%s got %s, B2f expects %s' % (st, got, (n, n, healthy, alloc))
        (refute if st == '6b-written' else miss).append(m)
soft = [m for m in miss if m.startswith('5c') or m.startswith('4b')]
hard = [m for m in miss if m not in soft]
if invalid: row = 'U0 Invalid'
elif refute: row = 'U1 Refuted - does not cap'
elif not miss: row = 'U2 Confirmed - caps'
elif not hard: row = 'U3 Confirmed - caps (hysteresis/boundary not as traced; to section D)'
else: row = 'U4 Not confirmed - undetermined'
for x in invalid: print('INVALID:', x)
for x in refute: print('REFUTE:', x)
for x in miss: print('MISS:', x)
print('ROW:', row)

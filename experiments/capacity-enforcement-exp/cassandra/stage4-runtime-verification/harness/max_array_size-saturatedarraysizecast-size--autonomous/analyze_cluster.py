#!/usr/bin/env python3
"""o172 cluster tier: evaluate the S4-A3 criteria mechanically. usage: analyze_cluster.py <dir with client-/dob-/status-/bofe-/heap- files> <cluster-driver.log>"""
import re, sys, os
D, LOG = sys.argv[1], sys.argv[2]
def rd(f):
    p = os.path.join(D, f)
    return open(p, errors='replace').read() if os.path.exists(p) else ''
def client(r):
    t = rd('client-%s.txt' % r)
    m = re.search(r'READ pk=(\d+) (OK|FAIL)(.*)', t)
    if not m: return {'st': 'MISSING', 'raw': t.strip()}
    d = {'st': m.group(2), 'raw': m.group(0)}
    if d['st'] == 'OK':
        mm = re.search(r'rows=(\d+) bytes=(\d+)', m.group(3)); d['rows'], d['bytes'] = int(mm.group(1)), int(mm.group(2))
    return d
def dob(r):
    t = rd('dob-%s.txt' % r)
    # JFR writes events per thread buffer, not in time order: sort by the event start time (fix 2026-11-29, see results §4.2 part 6)
    sizes = [int(sz) for ts, sz in sorted(re.findall(r'^DOB_ALLOC (\S+) size=(\d+)', t, re.M))]
    m = re.search(r'DOB_ALLOC_MAX (\d+)', t)
    return sizes, (int(m.group(1)) if m else None)
def heap_peak(r):
    """S4-A5: heap-<run>.txt from jcmd GC.heap_info; returns (min, max) used GiB."""
    vals = [int(x) for x in re.findall(r'garbage-first heap\s+total \d+K, used (\d+)K', rd('heap-%s.txt' % r))]
    return (min(vals) / 1048576, max(vals) / 1048576) if vals else None
res = []; core = []
def c(name, ok, note=''): print('%-52s %-5s %s' % (name, 'PASS' if ok else 'FAIL', note)); core.append(ok)
def s(name, ok, note=''): print('%-52s %-5s %s' % (name, 'pass' if ok else 'miss', note)); res.append((name, ok))
RUNS = ['C1', 'C2', 'C3', 'C4', 'C5', 'C6', 'C7']
CL = {r: client(r) for r in RUNS}; DB = {r: dob(r) for r in RUNS}
for r in RUNS:
    sz, mx = DB[r]; jp = heap_peak(r)
    print('%s client=%s | DOB allocs=%s max=%s | heap used min/max GiB=%s | status=%s' % (
        r, CL[r]['raw'], sz, mx, ('%.2f/%.2f' % jp) if jp else None, rd('status-%s.txt' % r).split()[:1]))
print()
exp = {'C1': (150, 157286400), 'C2': (400, 419430400), 'C4': (150, 157286400), 'C5': (150, 157286400)}
for r, (n, b) in exp.items():
    c('%s OK rows=%d bytes=%d' % (r, n, b), CL[r]['st'] == 'OK' and CL[r].get('rows') == n and CL[r].get('bytes') == b)
c('C2 dob has >=1 DOB_ALLOC (instrument)', len(DB['C2'][0]) >= 1)
S, P = 2147483656, 314572816
sz3, mx3 = DB['C3']
c('C3 FAIL', CL['C3']['st'] == 'FAIL')
c('C3 DOB_ALLOC_MAX == 2147483656', mx3 == S, str(mx3))
pre = [x for x in sz3 if 1431655759 < x < S]
c('C3 a DOB_ALLOC in (1431655759, 2147483656) precedes', bool(pre) and S in sz3 and sz3.index(pre[0]) < sz3.index(S), str(pre))
def bofe_ok(r): t = rd('bofe-%s.txt' % r); return 'java.nio.BufferOverflowException' in t and 'DataOutputBuffer.validateReallocation' in t
c('C3 bofe: BOFE + validateReallocation', bofe_ok('C3'))
for r in ('C6', 'C7'):
    c('%s FAIL' % r, CL[r]['st'] == 'FAIL')
    c('%s DOB_ALLOC_MAX == 314572816' % r, DB[r][1] == P, str(DB[r][1]))
    c('%s bofe: BOFE + validateReallocation' % r, bofe_ok(r))
log = open(LOG, errors='replace').read()
p0 = log.split('== start patched P0', 1)
# the ps line printed after 'node pid' (one argument per line), not the script's own 'extra=' echo (fix 2026-11-29)
c('P0 ps line shows -Do172.dob.max_array_size=314572800', len(p0) > 1 and re.search(r'^-Do172\.dob\.max_array_size=314572800$', p0[1].split('node pid', 1)[-1].split('== readrun', 1)[0], re.M) is not None)
c('UN after every read', all(rd('status-%s.txt' % r).startswith('UN') for r in RUNS))
over = [(r, x) for r in RUNS for x in DB[r][0] if x > (S if r in ('C1', 'C2', 'C3', 'C4') else P)]
c('no DOB alloc above the build ceiling', not over, str(over))
print()
for r in ('C3', 'C6', 'C7'):
    s('%s LocalDataResponse.build frame in bofe-full' % r, 'LocalDataResponse.build' in rd('bofe-full-%s.txt' % r))
s('C1 DOB_ALLOC_MAX in [157 MB, 236 MB]', DB['C1'][1] is not None and 157e6 <= DB['C1'][1] <= 236e6, str(DB['C1'][1]))
s('C5 DOB_ALLOC_MAX < 314572816', DB['C5'][1] is not None and DB['C5'][1] < P, str(DB['C5'][1]))
s('C2 DOB_ALLOC_MAX in [419 MB, 630 MB]', DB['C2'][1] is not None and 419e6 <= DB['C2'][1] <= 630e6, str(DB['C2'][1]))
s('C2 DOB_ALLOC_MAX == 452984848 (x1.5 chain)', DB['C2'][1] == 452984848, str(DB['C2'][1]))
oom = 'OutOfMemoryError' in ''.join(rd('bofe-full-%s.txt' % r) for r in RUNS) or 'node died' in log
refuted = bool(over) or (CL['C3']['st'] == 'OK' and CL['C3'].get('rows') == 2560) or CL['C6']['st'] == 'OK'
if refuted: label = 'Refuted - does not cap'
elif CL['C1']['st'] != 'OK' or CL['C5']['st'] != 'OK': label = 'Setup problem (runbook defect)'
elif not DB['C2'][0]: label = 'Instrument broken'
elif oom: label = 'Inconclusive (OOM) - retry'
elif all(core): label = 'Confirmed - caps'
else: label = 'Not confirmed'
print('\nCLUSTER LABEL (S4-A3):', label, '| core %d/%d secondary %d/%d' % (sum(core), len(core), sum(1 for _, o in res if o), len(res)))

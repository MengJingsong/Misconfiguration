#!/usr/bin/env python3
"""Order 79 unit tier analyzer (frozen bands U1-U4 and the verdict mapping of A3/A4).
Usage: analyze_unit.py <dir>   (<dir> holds readings.txt and hmm-lines.txt from unit-run.sh)
Prints one line per band check and a final 'VERDICT: ...' line."""
import re, sys, os

D = sys.argv[1]
FS = [0, 10, 20, 30, 40]
XS = [30, 35, 40, 45, 50, 55, 60, 65, 70]
YS = [30, 35, 40, 45, 50]
EXPECT_KEY = {0: '0', 20: 'null'}
checks = []   # (name, ok, note)
refute_out, refute_in, notconf = [], [], []


def chk(name, ok, note=''):
    checks.append((name, bool(ok), note))
    return ok


def read(name):
    p = os.path.join(D, name)
    return open(p, errors='replace').read().splitlines() if os.path.exists(p) else None


rd = read('readings.txt')
hl = read('hmm-lines.txt')
if rd is None or hl is None:
    print('MISSING input file(s): readings.txt=%s hmm-lines.txt=%s' % (rd is not None, hl is not None))
    print('VERDICT: Not confirmed (instrument: missing input)')
    sys.exit(0)

RA = re.compile(r'^O79-A key=(\S+) F=(-?\d+) X=([0-9.]+) xPct=(\d+) sum=(\d+) result=(OK|THROW) msg=(.*)$')
RB = re.compile(r'^O79-B key=(\S+) F=(-?\d+) Y=([0-9.]+) sum=(\d+) bcMax=([0-9.]+) msLimit=([0-9.]+) '
                r'tunerOn=(true|false) calls=(\d+) applied=(\d+)$')
RBF = re.compile(r'^O79-B-FINAL F=(-?\d+) bcMax=([0-9.]+) msLimit=([0-9.]+) bcMaxBytes=(\d+)$')
A, B, BF, bad = [], [], [], []
for l in rd:
    if l.startswith('O79-A '):
        m = RA.match(l)
        (A.append(m.groups()) if m else bad.append(l))
    elif l.startswith('O79-B '):
        m = RB.match(l)
        (B.append(m.groups()) if m else bad.append(l))
    elif l.startswith('O79-B-FINAL'):
        m = RBF.match(l)
        (BF.append(m.groups()) if m else bad.append(l))
chk('lines well-formed', not bad, '%d malformed' % len(bad))
if bad:
    notconf.append('malformed line(s)')
chk('O79-A count 45', len(A) == 45, str(len(A)))
chk('O79-B count 25', len(B) == 25, str(len(B)))
chk('O79-B-FINAL count 5', len(BF) == 5, str(len(BF)))
if len(A) != 45 or len(B) != 25 or len(BF) != 5:
    notconf.append('missing/duplicated lines')

# U1: F per setting, in order of the five settings
fa = [int(a[1]) for a in A]
fb = [int(b[1]) for b in B]
u1 = (fa == [f for f in FS for _ in XS]) and (fb == [f for f in FS for _ in YS])
for a in A + B:
    f = int(a[1])
    if f in EXPECT_KEY and a[0] != EXPECT_KEY[f]:
        u1 = False
chk('U1 knob landed (F = 0/10/20/30/40 in order, keys)', u1)
if not u1:
    notconf.append('U1 knob not landed')

# U2 startup sweep
u2 = True
seen = set()
for key, f, x, xpct, s, res, msg in A:
    f, xpct, s = int(f), int(xpct), int(s)
    seen.add((f, xpct))
    if s != xpct + 30 + f:
        u2 = False; chk('U2 sum F=%d X=%d' % (f, xpct), False, 'sum %d' % s); continue
    want = 'OK' if s <= 100 else 'THROW'
    if res != want:
        u2 = False
        chk('U2 F=%d X=%d' % (f, xpct), False, 'sum %d result %s want %s' % (s, res, want))
        (refute_out if res == 'OK' else refute_in).append('startup F=%d X=%d sum=%d %s' % (f, xpct, s, res))
    elif res == 'THROW' and not (msg.startswith('Current heap configuration for MemStore and BlockCache exceeds '
                                                 'the allowed heap usage')
                                 and 'hbase.regionserver.global.memstore.size.max.range' in msg):
        u2 = False; notconf.append('U2 message'); chk('U2 msg F=%d X=%d' % (f, xpct), False, msg[:80])
if seen != {(f, x) for f in FS for x in XS} and len(A) == 45:
    u2 = False; notconf.append('U2 grid incomplete')
largest = {f: max([int(a[3]) for a in A if int(a[1]) == f and a[5] == 'OK'] or [0]) for f in FS}
chk('U2 startup accept iff sum<=100 (largest X accepted %s)' % largest, u2)

# U3 tuner sweep
u3 = True
ref_calls = {f: 0 for f in FS}
applied_total = 0
for key, f, y, s, bcmax, ms, ton, calls, applied in B:
    f, ypct, s, calls, applied = int(f), round(float(y) * 100), int(s), int(calls), int(applied)
    bcmax, ms = float(bcmax), float(ms)
    applied_total += applied
    ref_calls.setdefault(f, 0)
    ref_calls[f] += calls - applied
    inlim = 30 + ypct + f <= 100
    lastok = min(ypct, 70 - f) / 100.0
    ok = True
    if s != 30 + ypct + f:
        ok = False
    if calls < 1:
        ok = False; notconf.append('calls=0 F=%d Y=%d' % (f, ypct))
    if ton != 'true':
        ok = False; notconf.append('tunerOn=false F=%d' % f)
    if inlim and applied != calls:
        ok = False; refute_in.append('runtime F=%d Y=%d applied %d of %d' % (f, ypct, applied, calls))
    if not inlim and applied != 0:
        ok = False; refute_out.append('runtime F=%d Y=%d applied %d' % (f, ypct, applied))
    if abs(bcmax - lastok) > 0.0001:
        ok = False
        if not inlim and bcmax > lastok + 0.0001:
            refute_out.append('runtime F=%d Y=%d bcMax %.4f' % (f, ypct, bcmax))
        elif inlim:
            refute_in.append('runtime F=%d Y=%d bcMax %.4f' % (f, ypct, bcmax))
    if abs(ms - 0.30) > 0.0001:
        ok = False; notconf.append('msLimit F=%d Y=%d %.4f' % (f, ypct, ms))
    if not ok:
        u3 = False
        chk('U3 F=%d Y=%d' % (f, ypct), False, 'sum %d calls %d applied %d bcMax %.4f ms %.4f tunerOn %s'
            % (s, calls, applied, bcmax, ms, ton))
f0_applied = sum(int(b[8]) for b in B if int(b[1]) == 0)
if B and f0_applied == 0:
    notconf.append('tuner did not apply at F=0')
want_final = {0: 0.50, 10: 0.50, 20: 0.50, 30: 0.40, 40: 0.30}
for f, bcmax, ms, byt in BF:
    f = int(f)
    if abs(float(bcmax) - want_final.get(f, -1)) > 0.0001:
        u3 = False; chk('U3 final F=%d' % f, False, bcmax)
chk('U3 runtime apply iff 30+Y+F<=100; bcMax/msLimit (refused calls per F %s, applied total %d)'
    % (ref_calls, applied_total), u3)

# U4 log lines
RE_EX = re.compile(r'from HeapMemoryTuner exceeds the allowed heap usage\. At least ([0-9.Ee-]+) of the heap')
ex_by_f = {}
nset = 0
for l in hl:
    m = RE_EX.search(l)
    if m:
        f = int(float(m.group(1)) * 100)
        ex_by_f[f] = ex_by_f.get(f, 0) + 1
    if 'Setting block cache heap size to' in l:
        nset += 1
u4 = all(ex_by_f.get(f, 0) == ref_calls.get(f, 0) for f in set(FS) | set(ex_by_f)) and nset == applied_total
chk('U4 log: exceeds lines per F %s == refused calls %s; Setting lines %d == applied %d'
    % (dict(sorted(ex_by_f.items())), ref_calls, nset, applied_total), u4)
if not u4 and u2 and u3:
    notconf.append('U4 log count mismatch')

for n, ok, note in checks:
    print('%s %s%s' % ('PASS' if ok else 'FAIL', n, (' -- ' + note) if note else ''))
if u1 and (refute_out or refute_in) and not bad and len(A) == 45 and len(B) == 25:
    if refute_out:
        print('VERDICT: Refuted (row 2: an over-limit configuration or resize was accepted: %s)' % refute_out[:3])
    else:
        print('VERDICT: Refuted (row 3: an in-limit configuration or resize was refused: %s)' % refute_in[:3])
elif notconf or not all(ok for _, ok, _ in checks):
    print('VERDICT: Not confirmed (%s)' % (sorted(set(notconf)) or 'band failure'))
else:
    print('VERDICT: Confirmed - caps (row 1)')

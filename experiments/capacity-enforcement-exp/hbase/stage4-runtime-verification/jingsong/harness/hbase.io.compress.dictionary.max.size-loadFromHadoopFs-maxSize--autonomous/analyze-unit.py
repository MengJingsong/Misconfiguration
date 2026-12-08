#!/usr/bin/env python3
"""Unit tier analysis (B2f/B2g as amended A3/A4) for
hbase.io.compress.dictionary.max.size-loadFromHadoopFs-maxSize--autonomous.
Usage: analyze-unit.py <dir with U*.out>   -> prints one line per check and a final VERDICT line.
Frozen bands (A3): alloc in [pred - 256 KiB, pred + 2 MiB]; |U3-U2|, |U4-U2| <= 256 KiB; refused alloc <= 4*M;
retained accepted in [L - 1 MiB, L + 2 MiB]; retained refused in [-1 MiB, +2 MiB]."""
import os, re, sys

KiB, MiB = 1024, 1024 * 1024
LO, HI = 256 * KiB, 2 * MiB
D = sys.argv[1]

def cap(c):  # ByteArrayOutputStream capacity after buffering c bytes in 8192-byte writes (8192 * 2^k >= c)
    k = 8192
    while k < c:
        k *= 2
    return k

def pred_refused(buffered):
    return 2 * cap(buffered) - 8192

def pred_accepted(L):
    return 2 * cap(L) - 8192 + L

M0 = 10485760
# run: (M, L, expect, predicted alloc, buffered-or-None)
RUNS = {
    'U1': (M0, 10485760, 'OK', pred_accepted(10485760)),
    'U2': (M0, 10485761, 'FAIL', pred_refused(M0)),
    'U3': (M0, 67108864, 'FAIL', pred_refused(M0)),
    'U4': (M0, 536870912, 'FAIL', pred_refused(M0)),
    'U5': (67108864, 67108864, 'OK', pred_accepted(67108864)),
    'U6': (67108863, 67108864, 'FAIL', pred_refused(67108863 // 8192 * 8192)),
    'U7': (1073741824, 536870912, 'OOM', None),
}

def parse(f):
    r = {}
    for line in open(f, errors='replace'):
        m = re.match(r'^(PROBE|RESULT1|RESULT2|ALLOC1|ALLOC2|RETAINED1|RETAINED12|CONTAINS1|CONTAINS2|ROUNDTRIP|EXIT) ?(.*)$', line.rstrip('\n'))
        if m:
            r[m.group(1)] = m.group(2)
    return r

fails, refutes, notes = [], [], []
def check(name, ok, msg, refute=False):
    print(('PASS ' if ok else ('REFUTE ' if refute else 'MISS ')) + name + ': ' + msg)
    if not ok:
        (refutes if refute else fails).append(name)

allocs = {}
for rep in ['', '.r2', '.r3']:
    for u, (M, L, exp, pred) in RUNS.items():
        f = os.path.join(D, u + rep + '.out')
        if not os.path.exists(f):
            check(u + rep, False, 'missing output')
            continue
        r = parse(f)
        res = r.get('RESULT1', '')
        name = u + rep
        if exp == 'OOM':
            oom = 'OutOfMemoryError' in res
            check(name + ' outcome', oom and 'too large' not in res, 'expect OutOfMemoryError (positive control); got: ' + res[:200])
            continue
        alloc = int(r.get('ALLOC1', '-1'))
        ret = int(r.get('RETAINED1', '-1 ').split()[0])
        cont = r.get('CONTAINS1', '?')
        allocs[name] = alloc
        if exp == 'OK':
            ok = res == 'OK len=%d' % L
            check(name + ' outcome', ok, 'expect OK len=%d; got: %s' % (L, res[:200]), refute=not ok)
            check(name + ' retained', L - MiB <= ret <= L + HI, 'retained %d in [%d, %d]' % (ret, L - MiB, L + HI))
            check(name + ' contains', cont == 'true', 'contains=%s (expect true)' % cont)
        else:
            want = 'is too large, limit=%d' % M
            okf = res.startswith('FAIL') and want in res
            kept = res.startswith('OK')
            check(name + ' outcome', okf, 'expect FAIL with "%s"; got: %s' % (want, res[:240]), refute=kept)
            check(name + ' retained', -MiB <= ret <= HI, 'retained %d in [%d, %d]' % (ret, -MiB, HI), refute=ret > L // 2)
            check(name + ' contains', cont == 'false', 'contains=%s (expect false)' % cont, refute=cont == 'true')
            check(name + ' alloc<=4M', alloc <= 4 * M, 'alloc %d <= 4*M = %d' % (alloc, 4 * M))
        check(name + ' alloc band', pred - LO <= alloc <= pred + HI,
              'alloc %d, predicted %d, band [%d, %d], diff %+d' % (alloc, pred, pred - LO, pred + HI, alloc - pred))
    # independence of L (same M)
    a2, a3, a4 = allocs.get('U2' + rep), allocs.get('U3' + rep), allocs.get('U4' + rep)
    if None not in (a2, a3, a4):
        check('U3-U2' + rep, abs(a3 - a2) <= LO, 'diff %+d (|.| <= %d)' % (a3 - a2, LO))
        check('U4-U2' + rep, abs(a4 - a2) <= LO, 'diff %+d (|.| <= %d)' % (a4 - a2, LO), refute=(a4 - a2) >= 16 * MiB)
        check('U4 not >= 100 MiB' + rep, a4 < 100 * MiB, 'U4 alloc %d' % a4, refute=a4 >= 100 * MiB)

# repeat stability (B2e step 4, +-2 MiB): recorded
for u in ['U1', 'U2', 'U3', 'U4', 'U5', 'U6']:
    v = [allocs[k] for k in (u, u + '.r2', u + '.r3') if k in allocs]
    if v:
        print('REPEAT %s allocs %s spread %d (<= %d: %s)' % (u, v, max(v) - min(v), HI, max(v) - min(v) <= HI))

# recorded-only: U8 quirk, U9 gate
for u in ['U8', 'U9']:
    f = os.path.join(D, u + '.out')
    if os.path.exists(f):
        r = parse(f)
        print('RECORDED %s %s' % (u, {k: v[:220] for k, v in r.items() if k != 'PROBE'}))
if os.path.exists(os.path.join(D, 'U8.out')):
    r = parse(os.path.join(D, 'U8.out'))
    q = r.get('RESULT1', '') == 'OK len=1048576' and r.get('RESULT2', '').startswith('OK len=1048576 sameArray=false')
    print('U8 captured-path quirk (A3 step 7) %s' % ('CONFIRMED' if q else 'NOT SEEN'))
if os.path.exists(os.path.join(D, 'U9.out')):
    print('U9 gate for B3: %s' % parse(os.path.join(D, 'U9.out')).get('ROUNDTRIP', 'missing'))

if refutes:
    print('VERDICT Refuted (rows: %s)' % ', '.join(refutes))
elif fails:
    print('VERDICT Not confirmed (missed: %s)' % ', '.join(fails))
else:
    print('VERDICT Confirmed - caps')

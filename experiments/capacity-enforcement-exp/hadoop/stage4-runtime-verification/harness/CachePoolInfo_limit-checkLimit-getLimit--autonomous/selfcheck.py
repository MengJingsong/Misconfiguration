#!/usr/bin/env python3
"""Self-check for CachePoolInfo_limit-checkLimit-getLimit--autonomous (stage 4, run 1).

usage: selfcheck.py <unit-output.txt> <cluster-run.log>
Re-parses the raw IFCHK lines of the surefire -output.txt and the CLADD/CLPHASEA/CLCHK lines of
cluster-run.log and compares every value with B2f/B3f as amended (A4, A5). Prints PASS/FAIL per check.
"""
import re, sys

B = 65536
CB = 16777216
res = []


def chk(name, got, exp):
    ok = str(got) == str(exp)
    res.append(ok)
    print(f"{'PASS' if ok else 'FAIL'} {name}: got={got} expected={exp}")


def kv(line):
    d = {}
    for part in line.strip().split(','):
        if '=' in part:
            k, v = part.split('=', 1)
            d[k] = v
    return d


def rng(fmt, a, b):
    return ';'.join(fmt % i for i in range(a, b + 1)) if a <= b else '-'


unit = open(sys.argv[1], errors='replace').read().splitlines()
ifchk = [l for l in unit if l.startswith('IFCHK')]
print(f"# unit: {len(ifchk)} IFCHK lines")
rows = {}
for l in ifchk:
    if l.startswith('IFCHK,row,'):
        f = l.split(',')
        rows[(f[2], f[3])] = kv(l)
pa = {l.split(',')[2]: kv(l) | {'_raw': l} for l in ifchk if l.startswith('IFCHK,phaseA,')}
msg = "Caching path %s of size %d bytes at replication %d would exceed pool %s's remaining capacity of %d bytes."
for test, acc, rej in [('L4B-1', 3, msg % ('/o34/f04', B, 1, 'p34', 65535)),
                       ('L4B', 4, msg % ('/o34/f05', B, 1, 'p34', 0)),
                       ('L4B+1', 4, msg % ('/o34/f05', B, 1, 'p34', 1)),
                       ('unlimited', 10, None), ('dncap', 10, None)]:
    d = pa.get(test, {})
    chk(f"unit {test} accepted without force", d.get('accepted'), acc)
    chk(f"unit {test} directives after A", d.get('directives'), acc)
    if rej:
        chk(f"unit {test} rejection message", rej in d.get('_raw', ''), True)
    else:
        chk(f"unit {test} no rejection", d.get('reject'), '-')
U = {
    ('L4B-1', 'A'): dict(bytesNeeded=3*B, bytesCached=3*B, bytesOverlimit=0, dnCacheUsed=3*B, dnBlocks=3, skipWindow='-'),
    ('L4B-1', 'B'): dict(bytesNeeded=10*B, bytesCached=3*B, bytesOverlimit=393217, dnCacheUsed=3*B, dnBlocks=3,
                         skipWindow=rng('/o34/f%02d', 4, 10)),
    ('L4B', 'A'): dict(bytesNeeded=4*B, bytesCached=4*B, bytesOverlimit=0, dnCacheUsed=4*B, dnBlocks=4, skipWindow='-'),
    ('L4B', 'B'): dict(bytesNeeded=10*B, bytesCached=4*B, bytesOverlimit=393216, dnCacheUsed=4*B, dnBlocks=4,
                       skipWindow=rng('/o34/f%02d', 5, 10)),
    ('L4B', 'C'): dict(bytesNeeded=10*B, bytesCached=2*B, bytesOverlimit=524288, dnCacheUsed=2*B, dnBlocks=2,
                       skipWindow=rng('/o34/f%02d', 3, 10)),
    ('L4B+1', 'A'): dict(bytesNeeded=4*B, bytesCached=4*B, bytesOverlimit=0, dnCacheUsed=4*B, dnBlocks=4, skipWindow='-'),
    ('L4B+1', 'B'): dict(bytesNeeded=10*B, bytesCached=4*B, bytesOverlimit=393215, dnCacheUsed=4*B, dnBlocks=4,
                         skipWindow=rng('/o34/f%02d', 5, 10)),
    ('unlimited', 'A'): dict(bytesNeeded=10*B, bytesCached=10*B, bytesOverlimit=0, dnCacheUsed=10*B, dnBlocks=10,
                             skipWindow='-'),
    ('D', 'D'): dict(bytesNeeded=10*B, bytesCached=4*B, bytesOverlimit=393216, dnCacheUsed=4*B, dnBlocks=4,
                     skipWindow=rng('/o34/grow/g%02d', 5, 10)),
    ('E', 'E3B'): dict(bytesNeeded=3*B, bytesCached=3*B, bytesOverlimit=0, dnCacheUsed=3*B, dnBlocks=3,
                       perDn=f'{B};{B};{B}', skipWindow='-'),
    ('dncap', 'A'): dict(bytesNeeded=10*B, dnCacheUsed=393216, dnBlocks=6, perDn='131072;131072;131072', skipWindow='-'),
}
for key, exp in U.items():
    d = rows.get(key)
    if d is None:
        chk(f"unit row {key} present", False, True); continue
    chk(f"unit {key} settled", d.get('settled'), 'true')
    for k, v in exp.items():
        chk(f"unit {key} {k}", d.get(k), v)
    L = d.get('L')
    if L not in (None, 'unlimited') and key[1] != 'C':
        chk(f"unit {key} maxDnCacheUsed <= L", int(d['maxDnCacheUsed']) <= int(L), True)
adds = [l for l in ifchk if l.startswith('IFCHK,add,')]
dline = [l for l in adds if ',D,D,' in l]
chk("unit D directive on empty dir accepted with 0 needed", bool(dline) and 'accepted' in dline[0] and 'bytesNeededAfterAdd=0' in dline[0], True)
e2 = [l for l in adds if ',E,E2B,' in l]
chk("unit E L=2B repl 3 rejected", bool(e2) and (msg % ('/o34/f01', B, 3, 'p34r', 131072)) in e2[0] and 'directives=0' in e2[0], True)
e3 = [l for l in adds if ',E,E3B,' in l]
chk("unit E L=3B repl 3 accepted", bool(e3) and ',accepted,' in e3[0], True)
ufail = res.count(False); upass = res.count(True)

# ---- cluster
cl = open(sys.argv[2], errors='replace').read().splitlines()
start = max(i for i, l in enumerate(cl) if 'cluster-run.sh run start' in l)
cl = cl[start:]
print(f"# cluster: lines from the last 'run start' ({len(cl)} lines)")
ck = {}
for l in cl:
    if l.startswith('CLCHK,'):
        ck[l.split(',')[1]] = kv(l)
cpa = {l.split(',')[1]: kv(l) for l in cl if l.startswith('CLPHASEA,')}
cadd = [l for l in cl if l.startswith('CLADD,')]
for tag, acc, rej in [('L4B-1', 3, msg % ('/o34/f04', CB, 1, 'p34', 16777215)),
                      ('L4B', 4, msg % ('/o34/f05', CB, 1, 'p34', 0)),
                      ('unlimited', 16, None), ('dncap', 16, None)]:
    chk(f"cluster {tag} accepted without -force", cpa.get(tag, {}).get('accepted'), acc)
    r = [l for l in cadd if l.startswith(f'CLADD,{tag},A,') and 'rejected' in l]
    if rej:
        chk(f"cluster {tag} rejection message", bool(r) and rej in r[0], True)
    else:
        chk(f"cluster {tag} no rejection", len(r), 0)
chk("cluster B all -force adds rc=0", all(l.endswith('rc=0') for l in cadd if l.startswith('CLADD,L4B,B,')) and
    len([l for l in cadd if l.startswith('CLADD,L4B,B,')]) == 12, True)
chk("cluster D directive on empty dir rc=0", any(l.startswith('CLADD,D,D,') and l.endswith('rc=0') for l in cadd), True)
K = 1024
C = {
    'A-L4B-1': dict(BYTES_NEEDED=3*CB, BYTES_CACHED=3*CB, CacheUsed=3*CB, NumBlocksCached=3, VmLckDelta_kB=3*CB//K, skipWindow='-'),
    'A-L4B': dict(BYTES_NEEDED=4*CB, BYTES_CACHED=4*CB, CacheUsed=4*CB, NumBlocksCached=4, VmLckDelta_kB=4*CB//K, skipWindow='-'),
    'B': dict(BYTES_NEEDED=16*CB, BYTES_OVERLIMIT=201326592, BYTES_CACHED=4*CB, CacheUsed=4*CB, NumBlocksCached=4,
              VmLckDelta_kB=4*CB//K, skipWindow=rng('/o34/f%02d', 5, 16)),
    'C': dict(BYTES_NEEDED=16*CB, BYTES_OVERLIMIT=234881024, BYTES_CACHED=2*CB, CacheUsed=2*CB, NumBlocksCached=2,
              VmLckDelta_kB=2*CB//K, skipWindow=rng('/o34/f%02d', 3, 16)),
    'D': dict(BYTES_NEEDED=16*CB, BYTES_OVERLIMIT=201326592, BYTES_CACHED=4*CB, CacheUsed=4*CB, NumBlocksCached=4,
              VmLckDelta_kB=4*CB//K, skipWindow=rng('/o34/grow/g%02d', 5, 16)),
    'unlimited': dict(BYTES_NEEDED=16*CB, BYTES_CACHED=16*CB, CacheUsed=16*CB, NumBlocksCached=16, VmLckDelta_kB=16*CB//K,
                      skipWindow='-'),
    'dncap': dict(BYTES_NEEDED=16*CB, CacheUsed=4*CB, NumBlocksCached=4, VmLckDelta_kB=4*CB//K, skipWindow='-'),
}
LIM = {'A-L4B-1': 67108863, 'A-L4B': 4*CB, 'B': 4*CB, 'D': 4*CB}
for ph, exp in C.items():
    d = ck.get(ph)
    if d is None:
        chk(f"cluster CLCHK {ph} present", False, True); continue
    chk(f"cluster {ph} settled", d.get('settled'), 'True')
    for k, v in exp.items():
        chk(f"cluster {ph} {k}", d.get(k), v)
    chk(f"cluster {ph} VmLckDelta*1024 == CacheUsed", int(d['VmLckDelta_kB']) * K == int(d['CacheUsed']), True)
    if ph in LIM:
        chk(f"cluster {ph} maxCacheUsed <= L", int(d['maxCacheUsed']) <= LIM[ph], True)
        chk(f"cluster {ph} maxVmLckDelta <= L/1024", int(d['maxVmLckDelta_kB']) * K <= LIM[ph], True)
# A9 (2026-11-25, attempt 2): maxima over the whole phase window from the 1-s trace (TRACEMAX lines)
tm = {l.split(',')[1]: kv(l) for l in cl if l.startswith('TRACEMAX,')}
for ph, lim in LIM.items():
    d = tm.get(ph)
    if d is None or 'maxCacheUsed' not in d:
        chk(f"cluster trace {ph} present", False, True); continue
    chk(f"cluster trace {ph} max CacheUsed over phase <= L", int(d['maxCacheUsed']) <= lim, True)
    chk(f"cluster trace {ph} max VmLck over phase <= L/1024", int(d['maxVmLck_kB']) * K <= lim, True)
print(f"# unit: {upass} PASS, {ufail} FAIL")
print(f"# cluster: {res.count(True) - upass} PASS, {res.count(False) - ufail} FAIL")
print(f"# total: {res.count(True)} PASS, {res.count(False)} FAIL")

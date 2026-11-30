#!/usr/bin/env python3
"""o172 unit tier: evaluate the S4-A2 criteria mechanically. usage: analyze_unit.py <dir with unit-U*.txt>"""
import re, sys, os
D = sys.argv[1]; MiB = 1 << 20
CHAIN = [128, 1048576, 2097152, 4194304, 8388608, 16777216, 33554432, 67108864, 134217728,
         201326592, 301989888, 452984832, 679477248, 1019215872, 1528823808]
def parse(n):
    t = open(os.path.join(D, 'unit-%s.txt' % n)).read()
    r = {'M': int(re.search(r'MAX_ARRAY_SIZE=(\d+)', t).group(1))}
    b = re.search(r'BASELINE heapUsed=(\d+) directUsed=(-?\d+)', t); r['bh'], r['bd'] = int(b.group(1)), int(b.group(2))
    r['caps'] = [int(x) for x in re.findall(r'^CAP (\d+) at', t, re.M)]
    m = re.search(r'RESULT outcome=(\S+) position=(\d+) capacity=(\d+) heapUsed=(\d+) directUsed=(-?\d+)', t)
    r['out'], r['pos'], r['cap'], r['rh'], r['rd'] = m.group(1), int(m.group(2)), int(m.group(3)), int(m.group(4)), int(m.group(5))
    a = re.search(r'AFTER_CLOSE capacity=(-?\d+) heapUsed=(\d+) directUsed=(-?\d+)', t)
    r['ac'], r['ah'], r['ad'] = int(a.group(1)), int(a.group(2)), int(a.group(3))
    r['vr'] = 'DataOutputBuffer.validateReallocation' in t
    r['fx'] = 'DataOutputBufferFixed.doFlush' in t
    r['oom'] = 'OutOfMemoryError' in t or r['out'].startswith('OOM')
    return r
R = {n: parse(n) for n in ['U%d' % i for i in range(1, 10)]}
res = []
def chk(name, ok, note): res.append((name, ok, note)); print('%-40s %-5s %s' % (name, 'PASS' if ok else 'FAIL', note))
for n, r in R.items():
    print('%s M=%d out=%s pos=%d cap=%d heapDelta=%d directDelta=%d caps=%s' % (n, r['M'], r['out'], r['pos'], r['cap'], r['rh'] - r['bh'], r['rd'] - r['bd'], r['caps'][-3:]))
print()
S = 2147483639
core = []
def c(name, ok, note): chk(name, ok, note); core.append(ok)
c('U1 OVERFLOW pos=cap=2147483639 + vR', R['U1']['out'] == 'OVERFLOW' and R['U1']['pos'] == S and R['U1']['cap'] == S and R['U1']['vr'], '')
c('U4 OVERFLOW pos=cap=2147483639 + vR', R['U4']['out'] == 'OVERFLOW' and R['U4']['pos'] == S and R['U4']['cap'] == S and R['U4']['vr'], '')
c('U6 OVERFLOW pos=cap=314572800, M ok', R['U6']['M'] == 314572800 and R['U6']['out'] == 'OVERFLOW' and R['U6']['pos'] == 314572800 and R['U6']['cap'] == 314572800 and R['U6']['vr'], '')
c('U7 OVERFLOW pos=cap=104857600, M ok', R['U7']['M'] == 104857600 and R['U7']['out'] == 'OVERFLOW' and R['U7']['pos'] == 104857600 and R['U7']['cap'] == 104857600 and R['U7']['vr'], '')
c('U9 COMPLETED pos 419430400 cap 452984832', R['U9']['out'] == 'COMPLETED' and R['U9']['pos'] == 419430400 and R['U9']['cap'] == 452984832, '')
c('U5 OVERFLOW at 67108864 in Fixed.doFlush', R['U5']['out'] == 'OVERFLOW' and R['U5']['pos'] == 67108864 and R['U5']['fx'], '')
same = all(R['U8'][k] == R['U1'][k] for k in ('caps', 'out', 'pos', 'cap')) and R['U8']['M'] == S
c('U8 = U1 (caps, outcome, pos, cap, M)', same, '')
c('no CAP > M in any run', all(max(r['caps']) <= r['M'] for r in R.values()), '')
print()
real = []
for n in ['U1', 'U2', 'U3', 'U5', 'U6', 'U7', 'U8', 'U9']:
    r = R[n]; d = r['rh'] - r['bh']; ok = r['cap'] - 64 * MiB <= d <= r['cap'] + 256 * MiB
    chk('%s heap delta in band' % n, ok, 'delta=%d cap=%d diff=%+d' % (d, r['cap'], d - r['cap'])); real.append(ok)
d = R['U4']['rd'] - R['U4']['bd']; ok = S - MiB <= d <= S + 16 * MiB
chk('U4 direct delta in band', ok, 'delta=%d' % d); real.append(ok)
print()
sec = []
def s(name, ok, note=''): chk(name, ok, note); sec.append(ok)
s('U2 COMPLETED cap 2147483639', R['U2']['out'] == 'COMPLETED' and R['U2']['cap'] == S and R['U2']['pos'] == 1572864000)
s('U3 COMPLETED cap 1528823808', R['U3']['out'] == 'COMPLETED' and R['U3']['cap'] == 1528823808 and R['U3']['pos'] == 1468006400)
s('U1 caps = A3 step 5 chain + S', R['U1']['caps'] == CHAIN + [S])
s('U6 caps = chain to 301989888 + 314572800', R['U6']['caps'] == CHAIN[:11] + [314572800])
s('U7 caps = chain to 67108864 + 104857600', R['U7']['caps'] == CHAIN[:8] + [104857600])
s('U9 caps = chain to 452984832', R['U9']['caps'] == CHAIN[:12])
s('first CAP after 128 is 1048576', all(r['caps'][1] == 1048576 for n, r in R.items() if n != 'U5'))
s('U4 AFTER_CLOSE cap 128, direct back', R['U4']['ac'] == 128 and R['U4']['ad'] - R['U4']['bd'] < 16 * MiB, 'ad=%d' % R['U4']['ad'])
oom = any(r['oom'] for r in R.values())
refuted = any(max(r['caps']) > r['M'] for r in R.values()) or R['U1']['out'] == 'COMPLETED' or R['U4']['out'] == 'COMPLETED' \
    or (R['U6']['M'] == 314572800 and (R['U6']['out'] == 'COMPLETED' or R['U6']['cap'] != 314572800)) \
    or (R['U7']['M'] == 104857600 and (R['U7']['out'] == 'COMPLETED' or R['U7']['cap'] != 104857600))
invalid = not (R['U5']['out'] == 'OVERFLOW' and R['U5']['pos'] == 67108864) or not same
print()
if oom: label = 'Inconclusive (OOM) - rerun'
elif invalid: label = 'Invalid'
elif refuted: label = 'Refuted - does not cap'
elif all(core) and all(real) and all(sec[:2]): label = 'Confirmed - caps'
elif all(core) and not all(real): label = 'Not confirmed (counter capped but real resource grows)'
else: label = 'Not confirmed'
print('UNIT LABEL (S4-A2):', label, '| core %d/%d real %d/%d secondary %d/%d' % (sum(core), len(core), sum(real), len(real), sum(sec), len(sec)))

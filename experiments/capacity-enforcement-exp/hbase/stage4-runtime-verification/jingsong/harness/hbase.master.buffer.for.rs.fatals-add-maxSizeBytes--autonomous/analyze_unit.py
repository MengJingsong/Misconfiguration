#!/usr/bin/env python3
"""Order 60, unit tier (B2) frozen analysis. Usage: analyze_unit.py <readings-Part1.txt> <readings-Part2.txt>
Reads only lines that START with 'READING ' (an echoed line elsewhere is ignored) and applies the frozen bands of
case-amended.md B2f (A-amendments). Prints one line per band (PASS/FAIL/NA) and a final 'VERDICT <row>' line:
  Confirmed | Refuted | Not confirmed | Partial
Allowance (frozen, A-amendment): A_T = A_B = 1 MiB on histogram deltas (pre-freeze instcheck residuals <= 0.3 KB;
the histogram is TLAB-free and exact to the byte; 1 MiB covers JIT/class-loading allocations between two readings).
"""
import json, os, re, sys

MIB = 1 << 20
A_T = A_B = 1 * MIB
E_A, L_A = 1100, 1000            # workload (a): 1000 ASCII bytes + BASE_USAGE 100
PER_A = 1016 + 24 + 24           # [B(16+1000) + LogMessage 24 + LinkedList$Node 24, compressed oops
PER_A_B = 1016
E_C, PER_C = 3100, 3016 + 48     # workload (c): 3000 UTF-8 bytes
PER_D = 1016 + 24                # control: [B + Node
N = 200000
CAPS = (10240, 1048576, 67108864)
B_CAP, B_LEN = 67108864, 73400320
C_CAP = 1048576
P2_CAP, P2_E, P2_N, P2_LEN = 4194304, 1000140, 20, 1000040
if os.environ.get('O60_IC') == '1':   # pre-freeze instcheck values (unit-run.sh instcheck); never used for run 1
    N, CAPS, B_CAP, B_LEN, C_CAP, P2_CAP = 100000, (20000, 2097152, 33554432), 33554432, 40000000, 2097152, 3145728
LM = 'org.apache.hadoop.hbase.monitoring.MemoryBoundedLogMessageBuffer$LogMessage'

RE_KV = re.compile(r'(\w+)=(\S+)')


def load(paths):
    lives, recs = {}, {}
    for p in paths:
        try:
            lines = open(p, encoding='utf-8', errors='replace').read().splitlines()
        except OSError:
            continue
        for line in lines:
            if not line.startswith('READING '):
                continue
            body = line[len('READING '):]
            tag = body.split(' ', 1)[0]
            if tag == 'LIVE':
                m = re.match(r'LIVE label=(\S+) rc=(\d+) json=(.*)$', body)
                if not m:
                    continue
                try:
                    j = json.loads(m.group(3))
                    if int(m.group(2)) != 0 or 'live_bytes' not in j:
                        continue
                    lives[m.group(1)] = j
                except ValueError:
                    continue
            else:
                kv = dict(RE_KV.findall(body))
                key = tag + ('-' + kv['cap'] if tag == 'A' and 'cap' in kv else '')
                if tag == 'P2' and 'count' not in kv:
                    key = 'P2conf'
                recs[key] = kv
    return lives, recs


def ival(d, k):
    try:
        return int(d[k])
    except (KeyError, ValueError, TypeError):
        return None


def delta(lives, label, what):
    b, h = lives.get(label + '-base'), lives.get(label + '-held')
    if b is None or h is None:
        return None
    if what == 'total':
        return h['live_bytes'] - b['live_bytes']
    try:
        return h['classes'][what]['bytes' if what == '[B' else 'instances'] - \
            b['classes'][what]['bytes' if what == '[B' else 'instances']
    except (KeyError, TypeError):
        return None


def main(argv):
    lives, recs = load(argv[1:])
    bands, refute, invalid = [], [], []

    def band(name, ok, val, want):
        st = 'NA' if ok is None else ('PASS' if ok else 'FAIL')
        bands.append((name, st, val, want))
        if ok is None:
            invalid.append(name)
        return ok

    def chk(name, val, lo, hi):
        return band(name, None if val is None else (lo <= val <= hi), val, '[%s, %s]' % (lo, hi))

    # (a) three caps
    for cap in CAPS:
        r = recs.get('A-%d' % cap, {})
        k = cap // E_A
        cnt, use, mx, mn = ival(r, 'count'), ival(r, 'usage'), ival(r, 'maxUsage'), ival(r, 'minUsageAfterFill')
        chk('A%d count == floor(C/E)' % cap, cnt, k, k)
        chk('A%d usage == count*E' % cap, use, k * E_A, k * E_A)
        chk('A%d maxUsage <= C' % cap, mx, 0, cap)
        chk('A%d minUsageAfterFill > C-E' % cap, mn, cap - E_A + 1, cap)
        fifo = None
        if 'first' in r and 'last' in r:
            fifo = (r['first'] == '%08d:%d' % (N - k, L_A) and r['last'] == '%08d:%d' % (N - 1, L_A))
        band('A%d FIFO first/last' % cap, fifo, '%s %s' % (r.get('first'), r.get('last')),
             '%08d:%d %08d:%d' % (N - k, L_A, N - 1, L_A))
        chk('A%d LogMessage instances delta == count' % cap, delta(lives, 'a-%d' % cap, LM), k, k)
        chk('A%d delta [B == count*1016 +- 1 MiB' % cap, delta(lives, 'a-%d' % cap, '[B'),
            k * PER_A_B - A_B, k * PER_A_B + A_B)
        dt = delta(lives, 'a-%d' % cap, 'total')
        chk('A%d delta Total == count*1064 +- 1 MiB' % cap, dt, k * PER_A - A_T, k * PER_A + A_T)
        if cnt is not None and cnt > k:
            refute.append('A%d retained %d > floor(C/E)=%d' % (cap, cnt, k))
        if mx is not None and mx > cap:
            refute.append('A%d usage %d > C after an add' % (cap, mx))
        if dt is not None and dt > cap + A_T:
            refute.append('A%d real heap delta %d > C + 1 MiB' % (cap, dt))
    # (b) one message bigger than the cap
    r = recs.get('B', {})
    chk('B count == 0', ival(r, 'count'), 0, 0)
    chk('B usage == 0', ival(r, 'usage'), 0, 0)
    chk('B LogMessage instances delta == 0', delta(lives, 'b', LM), 0, 0)
    dt = delta(lives, 'b', 'total')
    chk('B delta Total == 0 +- 1 MiB', dt, -A_T, A_T)
    if ival(r, 'count') not in (None, 0):
        refute.append('B kept a message larger than the cap')
    if dt is not None and dt > B_CAP + A_T:
        refute.append('B real heap delta > C')
    # (c) multibyte
    r = recs.get('C', {})
    k = C_CAP // E_C
    chk('C bytesPerMsg == 3000', ival(r, 'bytesPerMsg'), 3000, 3000)
    chk('C count == floor(C/3100)', ival(r, 'count'), k, k)
    chk('C usage == count*3100', ival(r, 'usage'), k * E_C, k * E_C)
    chk('C maxUsage <= C', ival(r, 'maxUsage'), 0, C_CAP)
    dt = delta(lives, 'c', 'total')
    chk('C delta Total == count*3064 +- 1 MiB', dt, k * PER_C - A_T, k * PER_C + A_T)
    if ival(r, 'count') is not None and ival(r, 'count') > k:
        refute.append('C retained > floor(C/E)')
    if ival(r, 'maxUsage') is not None and ival(r, 'maxUsage') > C_CAP:
        refute.append('C usage > C')
    if dt is not None and dt > C_CAP + A_T:
        refute.append('C real heap delta > C + 1 MiB')
    # (d) uncapped control: the instrument sees growth
    r = recs.get('D', {})
    chk('D count == N', ival(r, 'count'), N, N)
    dD = delta(lives, 'd', 'total')
    ctl_ok = chk('D delta Total == N*1040 +- 1 MiB (control grows)', dD, N * PER_D - A_T, N * PER_D + A_T)
    # Part 2: the key through HMaster
    rc, r = recs.get('P2conf', {}), recs.get('P2', {})
    k = P2_CAP // P2_E
    chk('P2 master conf value == C', ival(rc, 'conf'), P2_CAP, P2_CAP)
    chk('P2 buffer empty before', ival(rc, 'countBefore'), 0, 0)
    p2c = ival(r, 'count')
    chk('P2 count == floor(C/1000140)', p2c, k, k)
    chk('P2 usage == count*1000140', ival(r, 'usage'), k * P2_E, k * P2_E)
    chk('P2 maxUsage <= C', ival(r, 'maxUsage'), 0, P2_CAP)
    fifo = None
    if 'first' in r and 'last' in r:
        fifo = (r['first'] == '%08d:%d' % (P2_N - k, P2_LEN) and r['last'] == '%08d:%d' % (P2_N - 1, P2_LEN))
    band('P2 FIFO first/last and message length 1000040', fifo, '%s %s' % (r.get('first'), r.get('last')),
         '%08d:%d %08d:%d' % (P2_N - k, P2_LEN, P2_N - 1, P2_LEN))
    if p2c is not None and p2c > k:
        refute.append('P2 retained %d > %d' % (p2c, k))
    if p2c == 1 and ival(r, 'usage') == P2_E:
        refute.append('P2 key ignored (1 MiB default used)')
    if ival(r, 'maxUsage') is not None and ival(r, 'maxUsage') > P2_CAP:
        refute.append('P2 usage > C')
    # recorded only
    e = recs.get('E', {})
    print('RECORDED E cap=0 result=%s' % e.get('result', 'NA'))

    for b in bands:
        print('%-4s %-55s value=%s want=%s' % (b[1], b[0], b[2], b[3]))
    fails = [b[0] for b in bands if b[1] == 'FAIL']
    if refute:
        v = 'Refuted'
    elif invalid or ctl_ok is False:
        v = 'Not confirmed'
    elif fails:
        v = 'Partial'
    else:
        v = 'Confirmed'
    print('REFUTE ' + ('; '.join(refute) if refute else 'none'))
    print('MISSING ' + ('; '.join(invalid) if invalid else 'none'))
    print('FAILED ' + ('; '.join(fails) if fails else 'none'))
    print('VERDICT ' + v)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))

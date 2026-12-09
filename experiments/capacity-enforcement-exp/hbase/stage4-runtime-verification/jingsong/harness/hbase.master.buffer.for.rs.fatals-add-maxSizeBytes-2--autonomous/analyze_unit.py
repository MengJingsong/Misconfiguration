#!/usr/bin/env python3
"""Order 61 unit-tier analysis (frozen with A3). Usage: analyze_unit.py [--waves N --limits L,.. --no-edge] <direct-lines> <vm1M-lines> <vm16M-lines> <vm256M-lines>
Each argument is an o61-lines.txt from unit-run.sh. Prints one line per band (PASS/FAIL/RECORDED) and a final
'VERDICT <row>' line from the B2g rows as amended by A3:
  Not confirmed      - a required sample is missing / NA / malformed, a JVM precondition fails (assertions off, no
                       compressed oops), the 256 MiB control did not grow, or viaMaster's maxSizeBytes != the key (wiring)
  Refuted            - at 1 or 16 MiB count or usage rises with sent (count(w8) > count(w2) or usage > limit), or
                       the heap delta at 1 or 16 MiB rises across waves (direct: dHeap(w8) - dHeap(w2) > A_U)
  Confirmed - caps   - every band passes
  Partial            - otherwise (some band missed without a refuting or invalidating pattern)
"""
import re, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import model

MiB = 1048576
A_U = 1 * MiB          # direct heap allowance (A3): instrument + surefire JVM noise
LIMITS = (MiB, 16 * MiB, 256 * MiB)
KEYS = ['method', 'limit', 'wave', 'sent', 'count', 'usage', 'maxUsageAfterAdd', 'dumpCount', 'first', 'last',
        'liveBytes', 'logMsgInstances', 'heapDelta']
SAMPLE_RE = re.compile(r'^O61 SAMPLE ' + ' '.join(k + r'=(\S+)' for k in KEYS) + r' epochMs=(\d+)$')

res = []   # (status, band text)
flags = {'invalid': [], 'refute': [], 'control': [], 'wiring': []}


def band(ok, text, kind=None):
    res.append(('PASS' if ok else 'FAIL', text))
    if not ok and kind:
        flags[kind].append(text)


def rec(text):
    res.append(('RECORDED', text))


def load(path):
    samples, other, malformed = {}, [], 0
    if not os.path.exists(path):
        flags['invalid'].append('missing file %s' % path)
        return samples, other
    for line in open(path, errors='replace'):
        line = line.rstrip('\n')
        if not line.startswith('O61 '):
            continue
        if line.startswith('O61 SAMPLE'):
            m = SAMPLE_RE.match(line)
            if not m:
                malformed += 1
                continue
            d = dict(zip(KEYS, m.groups()))
            try:
                key = (d['method'], int(d['limit']), int(d['wave']))
                for k in KEYS[1:]:
                    if k not in ('method', 'first', 'last'):
                        d[k] = int(d[k])
            except ValueError:
                malformed += 1
                continue
            samples[key] = d
        else:
            other.append(line)
    if malformed:
        rec('%s: %d malformed SAMPLE line(s) ignored' % (os.path.basename(os.path.dirname(path)) or path, malformed))
    return samples, other


def kv(line, k):
    m = re.search(r'\b' + k + r'=(\S+)', line)
    return m.group(1) if m else None


def check_start(other, label):
    st = [l for l in other if l.startswith('O61 START')]
    if not st:
        flags['invalid'].append('%s: no START line' % label); return
    s = st[0]
    ok = kv(s, 'assertions') == 'true' and kv(s, 'UseCompressedOops') == 'true'
    band(ok, '%s START assertions=%s UseCompressedOops=%s (footprint model needs compressed oops)' %
         (label, kv(s, 'assertions'), kv(s, 'UseCompressedOops')), 'invalid')
    rec('%s START maxHeap=%s gc=%s' % (label, kv(s, 'maxHeap'), kv(s, 'gc')))
    if not any(l.startswith('O61 END') for l in other):
        flags['invalid'].append('%s: no END line' % label)


def check_arm(method, L, samples, warm, heap_band, NW=8):
    mo, ws = model.simulate(L, warm, NW)
    lab = '%s L=%d' % (method, L)
    for r in mo:
        w = r['wave']
        s = samples.get((method, L, w))
        if s is None:
            flags['invalid'].append('%s w%d missing' % (lab, w)); continue
        if s['liveBytes'] < 0 or s['logMsgInstances'] < 0:
            flags['invalid'].append('%s w%d NA heap reading' % (lab, w)); continue
        band(s['count'] == r['count'], '%s w%d count %d == %d' % (lab, w, s['count'], r['count']))
        band(s['usage'] == r['usage'], '%s w%d usage %d == %d' % (lab, w, s['usage'], r['usage']))
        band(s['usage'] <= L, '%s w%d usage %d <= limit' % (lab, w, s['usage']), 'refute')
        if w >= 1:
            band(s['maxUsageAfterAdd'] <= L, '%s w%d maxUsageAfterAdd %d <= limit' % (lab, w, s['maxUsageAfterAdd']), 'refute')
        band(s['dumpCount'] == r['count'], '%s w%d dumpCount %d == %d' % (lab, w, s['dumpCount'], r['count']))
        band(s['first'] == r['first'] and s['last'] == r['last'],
             '%s w%d first/last %s %s == %s %s' % (lab, w, s['first'], s['last'], r['first'], r['last']))
        band(s['logMsgInstances'] == r['count'],
             '%s w%d live LogMessage instances %d == %d' % (lab, w, s['logMsgInstances'], r['count']))
        if w >= 1:
            if heap_band:
                d = s['heapDelta'] - r['dfp']
                band(abs(d) <= A_U, '%s w%d heapDelta %d vs model %d (diff %+d, allowance %d)' %
                     (lab, w, s['heapDelta'], r['dfp'], d, A_U))
            else:
                rec('%s w%d heapDelta %d (model %d, diff %+d)' % (lab, w, s['heapDelta'], r['dfp'], s['heapDelta'] - r['dfp']))
    # refuting / control patterns
    s2, s8 = samples.get((method, L, min(2, NW))), samples.get((method, L, NW))
    ctl = model.is_control(L, warm, NW)
    if s2 and s8 and not ctl:
        band(s8['count'] <= s2['count'], '%s count w%d %d <= w2 %d (no growth after fill)' % (lab, NW, s8['count'], s2['count']), 'refute')
        if heap_band:
            band(s8['heapDelta'] - s2['heapDelta'] <= A_U, '%s heapDelta w%d-w2 %+d <= %d (flat)' %
                 (lab, NW, s8['heapDelta'] - s2['heapDelta'], A_U), 'refute')
        else:
            rec('%s heapDelta w%d-w2 %+d' % (lab, NW, s8['heapDelta'] - s2['heapDelta']))
    if s8 and ctl:
        band(s8['count'] >= 250 * NW, '%s control count w%d %d >= %d' % (lab, NW, s8['count'], 250 * NW), 'control')
        if heap_band:
            band(s8['heapDelta'] >= 100 * MiB * NW // 8, '%s control heapDelta w%d %d >= %d' % (lab, NW, s8['heapDelta'], 100 * MiB * NW // 8), 'control')
        else:
            band(s8['logMsgInstances'] >= 250 * NW, '%s control live instances w%d %d >= %d' % (lab, NW, s8['logMsgInstances'], 250 * NW), 'control')


def main(argv):
    # optional (pre-freeze instchecks / known-answer inputs): --waves N --limits L1[,L2...] (then one viaMaster file per
    # limit) and --no-edge
    NW, limits, edge_on = 8, LIMITS, True
    while argv and argv[0].startswith('--'):
        if argv[0] == '--waves':
            NW = int(argv[1]); argv = argv[2:]
        elif argv[0] == '--limits':
            limits = tuple(int(x) for x in argv[1].split(',')); argv = argv[2:]
        elif argv[0] == '--no-edge':
            edge_on = False; argv = argv[1:]
        else:
            print(__doc__); return 2
    if len(argv) != 1 + len(limits):
        print(__doc__); return 2
    d_s, d_o = load(argv[0])
    check_start(d_o, 'direct')
    for L in limits:
        arm = [l for l in d_o if l.startswith('O61 ARM') and kv(l, 'limit') == str(L)]
        if arm:
            band(kv(arm[0], 'maxSizeBytesField') == str(L), 'direct L=%d maxSizeBytes field %s' % (L, kv(arm[0], 'maxSizeBytesField')))
        else:
            flags['invalid'].append('direct L=%d no ARM line' % L)
        check_arm('direct', L, d_s, False, True, NW)
    eb, ea = model.edge()
    e = [l for l in d_o if l.startswith('O61 EDGE')]
    if not edge_on:
        rec('edge case not part of this input (--no-edge)')
    elif e:
        got = tuple(int(kv(e[0], k)) for k in ('countBefore', 'usageBefore', 'countAfter', 'usageAfter'))
        band(got == eb + ea, 'direct edge (countBefore, usageBefore, countAfter, usageAfter) %s == %s' % (got, eb + ea))
    else:
        flags['invalid'].append('direct: no EDGE line')
    for path, L in zip(argv[1:], limits):
        s, o = load(path)
        lab = 'viaMaster L=%d' % L
        check_start(o, lab)
        arm = [l for l in o if l.startswith('O61 ARM')]
        if arm:
            band(kv(arm[0], 'maxSizeBytesField') == str(L), '%s maxSizeBytes field %s (key -> constructor wiring)' %
                 (lab, kv(arm[0], 'maxSizeBytesField')), 'wiring')
        else:
            flags['invalid'].append('%s no ARM line' % lab)
        wu = [l for l in o if l.startswith('O61 WARMUP')]
        _, ws = model.simulate(L, True, NW)
        if wu:
            band((kv(wu[0], 'count'), kv(wu[0], 'usage')) == (str(ws[0]), str(ws[1])),
                 '%s warm-up count/usage %s/%s == %d/%d' % (lab, kv(wu[0], 'count'), kv(wu[0], 'usage'), ws[0], ws[1]))
        else:
            flags['invalid'].append('%s no WARMUP line' % lab)
        check_arm('viaMaster', L, s, True, False, NW)
    for st, t in res:
        print(st, t)
    for k in ('invalid', 'control', 'wiring', 'refute'):
        for t in flags[k]:
            print('FLAG', k, t)
    npass = sum(1 for s, _ in res if s == 'PASS'); nfail = sum(1 for s, _ in res if s == 'FAIL')
    print('SUMMARY bands PASS=%d FAIL=%d RECORDED=%d' % (npass, nfail, sum(1 for s, _ in res if s == 'RECORDED')))
    if flags['invalid'] or flags['control'] or flags['wiring']:
        v = 'Not confirmed'
    elif flags['refute']:
        v = 'Refuted'
    elif nfail == 0:
        v = 'Confirmed - caps'
    else:
        v = 'Partial'
    print('VERDICT', v)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))

#!/usr/bin/env python3
"""Order 61 cluster-tier analysis (frozen with A5). Usage: analyze_cluster.py [--waves N] [--sessions TAG:L,...] <cluster-dir>
<cluster-dir> holds one sub-directory per session with its cluster-run.log: C1M-a C16M-a C256M-a C1M-b C16M-b C256M-b
(and K0, recorded only). Prints one line per band (PASS/FAIL/RECORDED) and 'VERDICT <row>' from the B3g rows (A5):
  Not confirmed     - a session/sample/dump/driver line is missing, NA or malformed; a driver call failed; the 256 MiB
                      control did not grow (instances w8 < 2000 or dHeap w8 < 100 MiB)
  Refuted           - at 1 or 16 MiB the live LogMessage count rises after the fill (inst w8 > inst w2), or the live heap
                      rises across waves (dHeap(w8) - dHeap(w2) > A_C)
  Confirmed - caps  - every band passes
  Partial           - otherwise (e.g. a plateau far from k x 65,648 B: the scale factor is printed)
"""
import os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import model

MiB = 1048576
A_C = 2 * MiB   # cluster heap allowance (A5): standalone HMaster background drift + instrument
SESSIONS = [('C1M-a', MiB), ('C16M-a', 16 * MiB), ('C256M-a', 256 * MiB),
            ('C1M-b', MiB), ('C16M-b', 16 * MiB), ('C256M-b', 256 * MiB)]
PFX = r'^\[[^\]]+\] '
SAMPLE_RE = re.compile(PFX + r'O61C SAMPLE session=(\S+) limit=(\d+) wave=(\d+) sent=(\d+) liveBytes=(\S+) '
                       r'logMsgInstances=(\S+) logDirBytes=(\d+) epochMs=(\d+)$')
DUMP_RE = re.compile(PFX + r'O61C DUMP session=(\S+) limit=(\d+) wave=(\d+) dumpCount=(\S+) first=(\S+) last=(\S+) '
                     r'dumpBytes=(\S+)$')
LOAD_RE = re.compile(r'^O61LOAD master=\S+ from=(\d+) to=(\d+) payload=(\d+) prefix=(\S+) perCall=(\S+) ok=(\d+) fail=(\d+) '
                     r'firstErr=(\S+) startMs=(\d+) endMs=(\d+)$')
KEY0_RE = re.compile(PFX + r'O61C KEY0 (.*)$')

res = []
flags = {'invalid': [], 'refute': [], 'control': []}


def band(ok, text, kind=None):
    res.append(('PASS' if ok else 'FAIL', text))
    if not ok and kind:
        flags[kind].append(text)


def rec(text):
    res.append(('RECORDED', text))


def num(x):
    try:
        return int(x)
    except (TypeError, ValueError):
        return None


def session(d, tag, L, NW=8):
    p = os.path.join(d, tag, 'cluster-run.log')
    if not os.path.exists(p):
        flags['invalid'].append('%s: missing %s' % (tag, p)); return
    samples, dump, loads, malformed = {}, None, [], 0
    for line in open(p, errors='replace'):
        line = line.rstrip('\n')
        if 'O61C SAMPLE' in line:
            m = SAMPLE_RE.match(line)
            if not m or m.group(1) != tag:
                malformed += 1; continue
            samples[int(m.group(3))] = {'sent': int(m.group(4)), 'live': num(m.group(5)), 'inst': num(m.group(6)),
                                        'logdir': int(m.group(7))}
        elif 'O61C DUMP' in line:
            m = DUMP_RE.match(line)
            if not m or m.group(1) != tag:
                malformed += 1; continue
            dump = {'count': num(m.group(4)), 'first': m.group(5), 'last': m.group(6), 'bytes': m.group(7)}
        elif line.startswith('O61LOAD'):
            m = LOAD_RE.match(line)
            if not m:
                malformed += 1; continue
            loads.append(tuple(int(m.group(i)) for i in (1, 2, 3, 6, 7)) + (m.group(4), m.group(8), m.group(5)))
        elif 'O61LOAD' in line or 'O61C ' in line:
            if 'O61C WARMUP' not in line and 'O61C IDLE' not in line:
                malformed += 1
    if malformed:
        rec('%s: %d malformed marker line(s) ignored' % (tag, malformed))
    mo, ws = model.simulate(L, True, NW)
    lab = '%s L=%d' % (tag, L)
    # driver validity
    exp_loads = [(0, model.WARM_N, 1024)] + [((w - 1) * 250, w * 250, 65536) for w in range(1, NW + 1)]
    for e in exp_loads:
        got = [l for l in loads if l[:3] == e]
        if not got:
            flags['invalid'].append('%s: no O61LOAD line for %s' % (lab, e)); continue
        ok, fail = got[0][3], got[0][4]
        band(ok == e[1] - e[0] and fail == 0, '%s driver %d..%d payload %d ok=%d fail=%d' % (lab, e[0], e[1], e[2], ok, fail),
             'invalid')
    base = samples.get(0)
    for r in mo:
        w = r['wave']
        s = samples.get(w)
        if s is None:
            flags['invalid'].append('%s w%d sample missing' % (lab, w)); continue
        if s['live'] is None or s['inst'] is None or base is None or base['live'] is None:
            flags['invalid'].append('%s w%d NA heap reading' % (lab, w)); continue
        band(s['inst'] == r['count'], '%s w%d live LogMessage instances %d == %d' % (lab, w, s['inst'], r['count']))
        if w >= 1:
            dh = s['live'] - base['live']
            band(abs(dh - r['dfp']) <= A_C, '%s w%d dHeap %d vs model %d (diff %+d, allowance %d)' %
                 (lab, w, dh, r['dfp'], dh - r['dfp'], A_C))
            s['dh'] = dh
    s2, s8 = samples.get(min(2, NW)), samples.get(NW)
    if s2 and s8 and 'dh' in s2 and 'dh' in s8:
        if not model.is_control(L, True, NW):
            band(s8['inst'] <= s2['inst'], '%s instances w%d %d <= w2 %d (no growth after fill)' % (lab, NW, s8['inst'], s2['inst']), 'refute')
            band(s8['dh'] - s2['dh'] <= A_C, '%s dHeap w%d-w2 %+d <= %d (flat)' % (lab, NW, s8['dh'] - s2['dh'], A_C), 'refute')
            rec('%s plateau dHeap w%d / model = %.3f' % (lab, NW, s8['dh'] / float(mo[NW]['dfp'])))
        else:
            band(s8['inst'] >= 250 * NW, '%s control instances w%d %d >= %d' % (lab, NW, s8['inst'], 250 * NW), 'control')
            band(s8['dh'] >= 100 * MiB * NW // 8, '%s control dHeap w%d %d >= %d' % (lab, NW, s8['dh'], 100 * MiB * NW // 8), 'control')
            rec('%s dHeap per wave (wN/N) %.0f B; model %d' % (lab, s8['dh'] / float(NW), mo[NW]['dfp'] // NW))
    if s8 and base:
        rec('%s logDirBytes growth w0->wN %d' % (lab, s8['logdir'] - base['logdir']))
    if dump is None or dump['count'] is None:
        flags['invalid'].append('%s: /dump reading missing or NA' % lab)
    else:
        r8 = mo[NW]
        band(dump['count'] == r8['count'], '%s /dump count at wN %d == %d' % (lab, dump['count'], r8['count']))
        band(dump['first'] == r8['first'] and dump['last'] == r8['last'],
             '%s /dump first/last %s %s == %s %s' % (lab, dump['first'], dump['last'], r8['first'], r8['last']))
        rec('%s /dump bytes %s' % (lab, dump['bytes']))
    return samples


def main(argv):
    # optional (pre-freeze instchecks / known-answer inputs): --waves N --sessions TAG:L[,TAG:L...]
    NW, sessions = 8, SESSIONS
    while argv and argv[0].startswith('--'):
        if argv[0] == '--waves':
            NW = int(argv[1])
        elif argv[0] == '--sessions':
            sessions = [(t.split(':')[0], int(t.split(':')[1])) for t in argv[1].split(',')]
        argv = argv[2:]
    if len(argv) != 1:
        print(__doc__); return 2
    d = argv[0]
    for tag, L in sessions:
        session(d, tag, L, NW)
    k0 = os.path.join(d, 'K0', 'cluster-run.log')
    if os.path.exists(k0):
        for line in open(k0, errors='replace'):
            m = KEY0_RE.match(line.rstrip('\n'))
            if m:
                rec('K0 (key = 0, recorded only): ' + m.group(1))
    else:
        rec('K0 (key = 0, recorded only): no session log')
    for st, t in res:
        print(st, t)
    for k in ('invalid', 'control', 'refute'):
        for t in flags[k]:
            print('FLAG', k, t)
    npass = sum(1 for s, _ in res if s == 'PASS'); nfail = sum(1 for s, _ in res if s == 'FAIL')
    print('SUMMARY bands PASS=%d FAIL=%d RECORDED=%d' % (npass, nfail, sum(1 for s, _ in res if s == 'RECORDED')))
    if flags['invalid'] or flags['control']:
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

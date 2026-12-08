#!/usr/bin/env python3
"""Stage-4 o11: checks run-1 readings against the frozen bands of A3 (unit) and A6 (cluster). Bands are typed here from
the frozen case file before any reading; nothing is fitted. Usage: analyze.py unit <unit-lines.txt> <predict.json>
                                                               analyze.py cluster <out-dir> <predict.json>"""
import json, re, sys, math
MiB = 1 << 20; GiB = 1 << 30
HU, HC, CELL, W, N = 10616, 10624, 10296, 64 * MiB, 20000
ok = {'V': [0, 0], 'T': [0, 0]}
def chk(kind, name, cond, detail=''):
    ok[kind][0 if cond else 1] += 1
    print('%s %-4s %s %s' % (kind, 'ok' if cond else 'MISS', name, detail))

def unit(lines, pred):
    P = json.load(open(pred))
    runs, conf, summ = {}, {}, {}
    for l in open(lines):
        m = re.match(r'ROUND (\w+) i=(\d+) heap=(\d+) rows=(\d+) sn=(\d+) sn2=(\d+) END=(\d+) SKIP=(\d+) resets=(\d+)', l)
        if m:
            runs.setdefault(m.group(1), []).append(tuple(int(x) for x in m.groups()[1:])); continue
        m = re.match(r'CONF (\w+) controller=(\S+) maxHeapSizeSubmit=(\d+) maxHeapSizePerRequest=(\d+) maxRowsPerRequest=(\d+)', l)
        if m: conf[m.group(1)] = (m.group(2),) + tuple(int(x) for x in m.groups()[2:]); continue
        m = re.match(r'SUBMITCAP (\w+) cap=(\d+) perReq=(\d+) perReqRows=(\d+) h=(\d+) total=(\d+) R=(\d+) max=(\d+)', l)
        if m: summ[m.group(1)] = tuple(int(x) for x in m.groups()[1:])
        if l.startswith('ENV'): print(l.strip())
    cfg = {'U1': (MiB, GiB, 1000000), 'U2': (4 * MiB, GiB, 1000000), 'U3': (16 * MiB, GiB, 1000000),
           'U4': (GiB, GiB, 1000000), 'U5': (16 * MiB, 4 * MiB, 1000000), 'U6': (4 * MiB, 4 * MiB, 2048)}
    T = 3072 * HU
    for u, (C, pr, rows) in cfg.items():
        if u not in runs: chk('V', u + ' ran', False); continue
        r = runs[u]; p = P[u]
        chk('V', u + ' CONF', conf.get(u, (None,))[1:] == (C, pr, rows) and conf[u][0] == 'SubmitCapCountingController', str(conf.get(u)))
        chk('V', u + ' h', summ[u][3] == HU, str(summ[u][3]))
        chk('V', u + ' sum=T', sum(x[1] for x in r) == T == summ[u][4], '%d' % sum(x[1] for x in r))
        raced = [x for x in r if x[6] > 0] if u not in ('U5',) else []
        exact = [(x[2], x[1], x[5]) for x in r] == [tuple(q[:3]) for q in p]
        tag = 'T' if u == 'U5' else 'V'
        if not raced:
            chk(tag, u + ' rounds exactly as predicted (rows, heap, END)', exact,
                'R=%d pred %d; first %s last %s' % (len(r), len(p), (r[0][2], r[0][1], r[0][5]), (r[-1][2], r[-1][1], r[-1][5])))
        else:
            print('INFO %s raced rounds (SKIP>0): %s' % (u, [x[0] for x in raced]))
        if u in ('U1', 'U2', 'U3', 'U6'):
            r0 = math.ceil(C / HU)
            endr = [x for x in r if x[5] == 1]
            chk('V', u + ' END rounds = r*h in [C, C+h)', all(x[1] == r0 * HU and C <= x[1] < C + HU for x in endr),
                'r=%d n_END=%d' % (r0, len(endr)))
            chk('V', u + ' END=0 rounds are last or raced', all(x[0] == len(r) - 1 or x[6] > 0 for x in r if x[5] == 0))
            chk('V', u + ' >= R0-1 END rounds', len(endr) >= len(p) - 1, '%d vs %d' % (len(endr), len(p) - 1))
            chk('V', u + ' no round >= C+h', all(x[1] < C + HU for x in r))
        if u == 'U6':
            chk('V', 'U6 END rounds include both servers, each < 4 MiB',
                all(x[3] > 0 and x[4] > 0 and x[3] < 4 * MiB and x[4] < 4 * MiB for x in r if x[5] == 1),
                'splits %s' % sorted(set((x[3], x[4]) for x in r if x[5] == 1)))
        if u == 'U4':
            chk('V', 'U4 one round = T', len(r) == 1 and r[0][1] == T, str(r))
        if u == 'U5':
            chk('T', 'U5 no END in any round', all(x[5] == 0 for x in r))
            chk('T', 'U5 every server <= 4194304 per round', all(x[3] <= 4194304 and x[4] <= 4194304 for x in r))
            chk('T', 'U5 every round < C', all(x[1] < C for x in r), 'max %d' % max(x[1] for x in r))
    mx = [max(x[1] for x in runs[u]) for u in ('U1', 'U2', 'U3', 'U4')]
    chk('V', 'max round heap rises with C (U1<U2<U3<U4)', mx == sorted(mx) and len(set(mx)) == 4, str(mx))

def jmxparse(f):
    d = {}
    for l in open(f):
        m = re.match(r'(BEFORE|AFTER) \S+ (\d+) (.*)', l)
        if m: d[(m.group(1), m.group(2))] = {k.lower(): float(v) for k, v in re.findall(r'(\w+)=([0-9.Ee+-]+)', m.group(3))}
        m = re.match(r'EXIT (\d+)', l)
        if m: d['exit'] = int(m.group(1))
    return d

def pollmax(f, port):
    v = [int(x) for x in re.findall(r' %s .*?RequestSize_max=(\d+)' % port, open(f).read())]
    return max(v) if v else None

def cluster(o, pred):
    P = json.load(open(pred))
    res = {}
    for run in ('A', 'B', 'C', 'D', 'F16', 'F1G', 'E4', 'E1G'):
        try:
            j = jmxparse('%s/%s.jmx' % (o, run))
        except FileNotFoundError:
            chk('V', run + ' ran', False); continue
        pe = open('%s/%s.pe.log' % (o, run), errors='replace').read()
        r = {'exit': j.get('exit'), 'oodm': pe.count('OutOfDirectMemoryError'),
             'retry': len(re.findall(r'attempt=\d+/\d+', pe)), 'exc': len(re.findall(r'Exception', pe)),
             'fin': re.findall(r'Finished .*? in \d+ms at offset \d+ for (\d+) rows', pe)}
        for port in ('16030', '16031'):
            if ('BEFORE', port) in j and ('AFTER', port) in j:
                b, a = j[('BEFORE', port)], j[('AFTER', port)]
                r[port] = {'dmulti': a['rpcmultirequestcount'] - b['rpcmultirequestcount'],
                           'dbytes': a['receivedbytes'] - b['receivedbytes'],
                           'dops': a['requestsize_num_ops'] - b['requestsize_num_ops'],
                           'max': pollmax('%s/%s.poll' % (o, run), port)}
        res[run] = r
        print('READ %s %s' % (run, r))
    for run, C in (('A', MiB), ('B', 4 * MiB), ('C', 16 * MiB), ('D', GiB)):
        r = res[run]; s = r['16030']; R0 = len(P[run]); rr = P[run][0][0]
        chk('V', run + ' valid: exit 0, 20000 rows, no retry/exception', r['exit'] == 0 and r['fin'] == ['20000'] and r['retry'] == 0 and r['exc'] == 0,
            'exit %s fin %s retry %d exc %d' % (r['exit'], r['fin'], r['retry'], r['exc']))
        chk('V', run + ' dmulti = %d' % R0, s['dmulti'] == R0, '%d' % s['dmulti'])
        lo, hi = (0.95 * C, C + 2 * HC) if run != 'D' else (0.95 * W, W + 2 * HC)
        chk('V', run + ' max RequestSize in [%d, %d]' % (lo, hi), s['max'] is not None and lo <= s['max'] <= hi, '%s' % s['max'])
        chk('V', run + ' conservation dbytes in [205920000, 210000000]', 205920000 <= s['dbytes'] <= 210000000, '%d' % s['dbytes'])
        chk('T', run + ' max >= cell-block floor r*10296 = %d' % (rr * CELL), s['max'] is not None and s['max'] >= rr * CELL,
            'bytes/action at max %.1f' % (s['max'] / rr if s['max'] else 0))
    mA, mB, mC, mD = (res[x]['16030']['max'] for x in 'ABCD')
    chk('V', 'ratio max(B)/max(A) in [3.5, 4.5]', 3.5 <= mB / mA <= 4.5, '%.3f' % (mB / mA))
    chk('V', 'ratio max(C)/max(B) in [3.5, 4.5]', 3.5 <= mC / mB <= 4.5, '%.3f' % (mC / mB))
    chk('V', 'max(D) > max(C) (positive control)', mD > mC, '%d > %d' % (mD, mC))
    f16, f1g = res['F16'], res['F1G']
    chk('V', 'F16 completes: exit 0, 20000 rows, 0 OutOfDirectMemoryError', f16['exit'] == 0 and f16['fin'] == ['20000'] and f16['oodm'] == 0,
        'exit %s fin %s oodm %d' % (f16['exit'], f16['fin'], f16['oodm']))
    chk('V', 'F1G fails on direct memory: OutOfDirectMemoryError and not completed', f1g['oodm'] > 0 and (f1g['exit'] != 0 or f1g['fin'] != ['20000']),
        'exit %s fin %s oodm %d' % (f1g['exit'], f1g['fin'], f1g['oodm']))
    e4, e1 = res['E4'], res['E1G']
    for port in ('16030', '16031'):
        chk('V', 'E4 %s valid' % port, e4['exit'] == 0 and e4['retry'] == 0 and e4['exc'] == 0, 'exit %s retry %d exc %d' % (e4['exit'], e4['retry'], e4['exc']))
        chk('V', 'E4 %s max RequestSize <= 0.8 C = 3355443' % port, e4[port]['max'] is not None and e4[port]['max'] <= 3355443, '%s' % e4[port]['max'])
        chk('V', 'E4 %s dmulti in [51, 56]' % port, 51 <= e4[port]['dmulti'] <= 56, '%d' % e4[port]['dmulti'])
        chk('V', 'E1G %s max RequestSize in [3853793, 4215552]' % port, e1[port]['max'] is not None and 3853793 <= e1[port]['max'] <= 4215552, '%s' % e1[port]['max'])
    chk('T', 'E conservation (sum of both RS dbytes) in [205920000, 210000000]',
        all(205920000 <= x['16030']['dbytes'] + x['16031']['dbytes'] <= 210000000 for x in (e4, e1)),
        '%d / %d' % (e4['16030']['dbytes'] + e4['16031']['dbytes'], e1['16030']['dbytes'] + e1['16031']['dbytes']))
    # recorded-only observables
    for run in ('A', 'B', 'C', 'D', 'E4', 'E1G'):
        try:
            v = [int(x) for x in re.findall(r'Internal \(reserved=\d+KB, committed=(\d+)KB\)', open('%s/%s.nmt' % (o, run)).read())]
            print('NMT %s samples=%d first=%dKB max=%dKB peak-first=%dKB' % (run, len(v), v[0], max(v), max(v) - v[0]) if v else 'NMT %s none' % run)
        except FileNotFoundError:
            print('NMT %s none' % run)
    for run in ('A', 'B', 'C', 'D', 'F16', 'F1G', 'E4', 'E1G'):
        try:
            rows = [l.split() for l in open('%s/%s.jstat' % (o, run)) if re.match(r'\s*[0-9]', l)]
            ou = [float(x[7]) for x in rows]; eu = [float(x[5]) for x in rows]
            print('JSTAT %s samples=%d maxOU=%.0fKB maxEU+OU=%.0fKB' % (run, len(rows), max(ou), max(a + b for a, b in zip(ou, eu))) if rows else 'JSTAT %s none' % run)
        except FileNotFoundError:
            print('JSTAT %s none' % run)

if __name__ == '__main__':
    (unit if sys.argv[1] == 'unit' else cluster)(sys.argv[2], sys.argv[3])
    print('SUMMARY V %d ok / %d miss; T %d ok / %d miss' % (ok['V'][0], ok['V'][1], ok['T'][0], ok['T'][1]))

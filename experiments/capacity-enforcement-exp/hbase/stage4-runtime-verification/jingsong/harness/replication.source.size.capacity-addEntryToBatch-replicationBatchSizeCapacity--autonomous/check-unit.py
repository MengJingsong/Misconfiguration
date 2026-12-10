#!/usr/bin/env python3
"""Frozen B2f/B2g check for order 107 (unit tier). Usage: check-unit.py <o107-lines.txt> <inited-lines.txt> <run|instcheck> [warn-per-peer.txt]
Reads O107-BATCH / O107-RESULT lines written by TestReplicationSourceBatchSizeCapacity and judges the B2f bands:
 size arms (U1-U6, IC1): k = ceil(C/e); every batch but the last has nb == k, C <= heap < C + e, used == heap;
   consumed == K; plateau P == used(b1) + used(b2) and P2 == P (1 s later); U3, U4: |(H1-H0) - P| <= 0.25 P.
 quota control (U7, IC7): batch 1 nb == ceil(Q/e), heap(b1) < C, P == used(b1); WARN for that peer > 0.
 count control (U8): every batch but the last has nb == 50 and heap < C; P == used(b1) + used(b2).
 effective value: an 'inited, replicationBatchSizeCapacity=<C>' line for the arm's peer id.
Verdict (B2g): Refuted if any batch of a size arm has heap >= C + e, or the batch entry count is the same
for all of U1-U4; Confirmed - caps if every band holds; Partial if the size-arm bands hold but a control or heap
band misses; Not confirmed otherwise (e.g. lines missing)."""
import math, re, sys

def kv(line):
    return dict(re.findall(r'(\w+)=(\S+)', line))

def main():
    lines = open(sys.argv[1]).read().splitlines()
    inited = open(sys.argv[2]).read()
    mode = sys.argv[3]
    warn = {}
    if len(sys.argv) > 4:
        for m in re.finditer(r'^\s*(\d+)\s+(\S+)$', open(sys.argv[4]).read(), re.M):
            warn[m.group(2)] = int(m.group(1))
    batches, results = {}, {}
    malformed = 0
    for l in lines:
        if l.startswith('O107-BATCH '):
            d = kv(l)
            try:
                batches.setdefault(d['case'], []).append((int(d['idx']), int(d['nb']), int(d['heap']), int(d['used'])))
            except (KeyError, ValueError):
                print('MALFORMED', l)
                malformed += 1
        elif l.startswith('O107-RESULT '):
            results[kv(l).get('case')] = kv(l)
    if mode == 'instcheck':
        size_arms, quota_arms, count_arms, heap_arms = ['IC1'], ['IC7'], [], []
    else:
        size_arms, quota_arms, count_arms, heap_arms = ['U1', 'U2', 'U3', 'U4', 'U5', 'U6'], ['U7'], ['U8'], ['U3', 'U4']
    ok = {}
    refuted = []
    def band(name, cond, txt):
        ok[name] = bool(cond)
        print('%-28s %s  %s' % (name, 'PASS' if cond else 'FAIL', txt))
    def num(r, key):
        try:
            return int(r[key])
        except (KeyError, ValueError, TypeError):
            return None
    for a in size_arms + quota_arms + count_arms:
        r = results.get(a)
        if r is None or a not in batches:
            band(a + ':present', False, 'no RESULT/BATCH lines')
            continue
        C, e, K, P, P2 = num(r, 'C'), num(r, 'e'), num(r, 'K'), num(r, 'P'), num(r, 'P2')
        if None in (C, e, K, P, P2) or e <= 0:
            band(a + ':present', False, 'NA field in RESULT: %s' % r)
            continue
        bs = sorted(batches[a])
        cons = sum(b[1] for b in bs)
        eff = re.search(r'ReplicationSourceWALReaderThread : %s inited, replicationBatchSizeCapacity=(\d+)' % re.escape(a), inited)
        print('%s: C=%d e=%d K=%d batches=%d consumed=%d P=%d P2=%d effC=%s' % (a, C, e, K, len(bs), cons, P, P2, eff.group(1) if eff else 'NA'))
        band(a + ':effective', eff is not None and int(eff.group(1)) == C, 'inited line shows C')
        band(a + ':consumed', cons == K, 'consumed %d == K %d' % (cons, K))
        band(a + ':plateau-stable', P == P2, 'P %d == P2 %d' % (P, P2))
        nonlast = bs[:-1]
        if a in size_arms:
            k = math.ceil(C / e)
            bad_nb = [b for b in nonlast if b[1] != k]
            bad_h = [b for b in nonlast if not (C <= b[2] < C + e)]
            bad_u = [b for b in bs if b[3] != b[2]]
            over = [b for b in bs if b[2] >= C + e]
            if over:
                refuted.append('%s: %d batches with heap >= C+e' % (a, len(over)))
            band(a + ':nb==k', nonlast and not bad_nb, 'k=ceil(C/e)=%d; non-last nb %s' % (k, sorted(set(b[1] for b in nonlast))))
            band(a + ':C<=heap<C+e', nonlast and not bad_h, 'non-last heap range [%s, %s], C=%d, C+e=%d' % (min((b[2] for b in nonlast), default='NA'), max((b[2] for b in nonlast), default='NA'), C, C + e))
            band(a + ':used==heap', not bad_u, 'mismatches %d' % len(bad_u))
            exp = bs[0][3] + (bs[1][3] if len(bs) > 1 else 0)
            band(a + ':P==2 batches', P == exp, 'P %d vs used(b1)+used(b2) %d' % (P, exp))
            print('   heap/C first batch = %.4f; 1+e/C = %.4f' % (bs[0][2] / C, 1 + e / C))
        if a in quota_arms:
            Q = num(r, 'quota')
            k1 = math.ceil(Q / e)
            band(a + ':b1 nb==ceil(Q/e)', bs[0][1] == k1, 'b1 nb %d vs ceil(Q/e) %d' % (bs[0][1], k1))
            band(a + ':b1 heap<C', bs[0][2] < C, 'b1 heap %d < C %d' % (bs[0][2], C))
            band(a + ':P==1 batch', P == bs[0][3], 'P %d vs used(b1) %d' % (P, bs[0][3]))
            band(a + ':WARN', warn.get(a, 0) > 0, 'quota WARN lines for peer %s: %d' % (a, warn.get(a, 0)))
        if a in count_arms:
            bad = [b for b in nonlast if b[1] != 50 or b[2] >= C]
            band(a + ':nb==50,heap<C', nonlast and not bad, 'non-last nb %s, max heap %s' % (sorted(set(b[1] for b in nonlast)), max((b[2] for b in nonlast), default='NA')))
            exp = bs[0][3] + (bs[1][3] if len(bs) > 1 else 0)
            band(a + ':P==2 batches', P == exp, 'P %d vs used(b1)+used(b2) %d' % (P, exp))
    for a in heap_arms:
        r = results.get(a)
        H0, H1, P = (num(r, 'H0'), num(r, 'H1'), num(r, 'P')) if r else (None, None, None)
        if None in (H0, H1, P) or H0 < 0 or H1 < 0:
            band(a + ':heap', False, 'NA heap reading')
            continue
        d = H1 - H0
        band(a + ':heap', abs(d - P) <= 0.25 * P, 'H1-H0 %d vs P %d (ratio %.3f; band 0.75-1.25)' % (d, P, d / P))
        print('   KV instances delta %s' % (int(r.get('KV1', -1)) - int(r.get('KV0', -1))))
    if mode != 'instcheck':
        nbs = []
        for a in ['U1', 'U2', 'U3', 'U4']:
            if a in batches and len(batches[a]) > 1:
                nbs.append(sorted(batches[a])[0][1])
        if len(nbs) == 4 and len(set(nbs)) == 1:
            refuted.append('batch entry count identical across U1-U4: %s' % nbs)
        size_ok = malformed == 0 and all(v for k_, v in ok.items() if k_.split(':')[0] in size_arms and not k_.endswith(':heap'))
        ctrl_ok = all(v for k_, v in ok.items() if k_.split(':')[0] in quota_arms + count_arms)
        heap_ok = all(v for k_, v in ok.items() if k_.endswith(':heap'))
        if refuted:
            verdict = 'Refuted - does not cap (%s)' % '; '.join(refuted)
        elif size_ok and ctrl_ok and heap_ok:
            verdict = 'Confirmed - caps'
        elif size_ok:
            verdict = 'Partial - caps at the operand; missed: %s' % ', '.join(k_ for k_, v in ok.items() if not v)
        else:
            verdict = 'Not confirmed (missed: %s%s)' % (', '.join(k_ for k_, v in ok.items() if not v), '; %d malformed lines' % malformed if malformed else '')
        print('VERDICT unit: ' + verdict)
    else:
        print('INSTCHECK bands: %d pass, %d fail' % (sum(ok.values()), len(ok) - sum(ok.values())))

main()

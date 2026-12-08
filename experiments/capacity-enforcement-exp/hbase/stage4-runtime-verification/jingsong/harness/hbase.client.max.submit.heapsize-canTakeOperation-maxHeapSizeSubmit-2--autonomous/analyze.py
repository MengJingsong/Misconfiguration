#!/usr/bin/env python3
"""Stage-4 harness o12: checks run 1's raw files against the frozen bands of the case file as amended A2/A3 (unit)
and A5/A6 (cluster). Usage: analyze.py unit <unit-lines.txt> | analyze.py cluster <out-dir>
V = verdict band, T = trace check (recorded, never decides the verdict)."""
import math, re, sys

def ceil(a, b): return -(-a // b)
res = []
def chk(kind, name, ok, detail):
    res.append((kind, name, bool(ok))); print("%s %-4s %-58s %s" % (kind, "PASS" if ok else "MISS", name, detail))

def unit(path):
    H_FROZEN, N = 10376, 800
    subs, caps, confs, env = {}, {}, {}, None
    for ln in open(path):
        ln = ln.strip()
        m = re.match(r'(ENV|CONF|SUBMIT|SUBMITCAP) cap=(\d+) twoServers=(\w+) submitAll=(\w+)(.*)', ln)
        if ln.startswith('ENV'): env = ln; continue
        if not m: continue
        kind, key, rest = m.group(1), (int(m.group(2)), m.group(3) == 'true', m.group(4) == 'true'), m.group(5)
        kv = dict(re.findall(r'(\w+)=([\w.$\[\], ]+?)(?= \w+=|$)', rest.strip()))
        if kind == 'CONF': confs[key] = kv
        elif kind == 'SUBMIT': subs.setdefault(key, []).append({k: int(v) for k, v in kv.items()})
        else: caps[key] = kv
    print("ENV:", env)
    chk('V', 'all 9 runs printed', len(caps) == 9 and len(confs) == 9, "%d SUBMITCAP, %d CONF" % (len(caps), len(confs)))
    ns = {}
    for key in sorted(caps):
        C, two, allp = key; kv = caps[key]; h = int(kv['h']); T = int(kv['total']); n = int(kv['n'])
        tag = "C=%d %s%s" % (C, '2srv' if two else '1srv', ' ALL' if allp else '')
        cf = confs.get(key, {})
        chk('V', tag + ' CONF limits', cf.get('maxHeapSizeSubmit') == str(C) and cf.get('maxHeapSizePerRequest') == str(1 << 40)
            and cf.get('maxRowsPerRequest') == str(1 << 30) and cf.get('controller', '').endswith('CountingController'), str(cf))
        chk('V', tag + ' h as frozen (10,376) and T = 800 h', h == H_FROZEN and T == N * h, "h=%d T=%d" % (h, T))
        S = subs.get(key, [])
        chk('V', tag + ' sum S = T (nothing lost or duplicated)', sum(s['S'] for s in S) == T and len(S) == n, "sum=%d n=%d" % (sum(s['S'] for s in S), n))
        if allp:
            chk('T', tag + ' bypass: one submission of all T, no checker', n == 1 and S[0]['S'] == T and kv['checkers'] == '0',
                "n=%d S=%s checkers=%s S/C=%.2f" % (n, S[0]['S'] if S else None, kv['checkers'], (S[0]['S'] / C) if S else 0))
            continue
        k = ceil(C, h) if C < T else N
        npred = ceil(N, k)
        ns.setdefault(two, {})[C] = n
        chk('V', tag + ' n = ceil(800/ceil(C/h))', n == npred, "n=%d pred=%d (k=%d)" % (n, npred, k))
        okfull = all(s['S'] == k * h and C <= s['S'] < C + h and s['end'] == 1 for s in S[:-1])
        chk('V', tag + ' every non-last S = k h in [C, C+h), END=1', okfull,
            "nonlast=%d values=%s ends=%s" % (len(S) - 1, sorted(set(s['S'] for s in S[:-1])), sorted(set(s['end'] for s in S[:-1]))))
        last = S[-1] if S else {'S': -1, 'end': -1}
        lastpred = (N - (npred - 1) * k) * h
        chk('V', tag + ' last S = remainder, END=0', last['S'] == lastpred and last['end'] == 0 and last['S'] < C + h,
            "last=%d pred=%d end=%d" % (last['S'], lastpred, last['end']))
        if two:
            ok = all(s['sSn'] > 0 and s['sSn2'] > 0 and max(s['sSn'], s['sSn2']) <= (ceil(k, 2) + 3) * h for s in S[:-1]) if len(S) > 1 else \
                 (S[0]['sSn'] > 0 and S[0]['sSn2'] > 0)
            chk('T', tag + ' per-server share <= (ceil(k/2)+3) h, both servers', ok,
                "max share=%d bound=%d" % (max(max(s['sSn'], s['sSn2']) for s in S), (ceil(k, 2) + 3) * h))
        chk('T', tag + ' SKIP count (task-counter race)', True, "skips=%s" % [s['skip'] for s in S if s['skip']])
    for two, d in ns.items():
        seq = [d[c] for c in sorted(d)]
        chk('V', ('2srv' if two else '1srv') + ' n falls as C rises (31>8>2>1)', all(a > b for a, b in zip(seq, seq[1:])), str(seq))

def jmxvals(f):
    out = {}
    for ln in open(f):
        p = ln.split(); 
        if len(p) < 3: continue
        out.setdefault(p[0], {}).update({k.lower(): float(v) for k, v in (x.split('=', 1) for x in p[3:] if '=' in x)})
    return out

def cluster(d):
    H, CELL = 10384, 10052          # pre-freeze HCalc: Put.heapSize(), KeyValue serialized length (no tags)
    ENTRY = CELL + 4                # KeyValueCodec: int length + KeyValue bytes per cell in the cell block
    N = 10000
    runs = {'K1': (1 << 20, 32 << 20, 'bm'), 'K2': (4 << 20, 32 << 20, 'bm'), 'K3': (16 << 20, 32 << 20, 'bm'),
            'K4': (64 << 20, 32 << 20, 'bm'), 'K5': (64 << 20, 8 << 20, 'bm'), 'K6': (1 << 20, 0, 'bypass')}
    mx = {}
    for id_, (C, B, mode) in runs.items():
        n = N if mode == 'bm' else 9000
        if mode == 'bm':
            m = B // H + 1                      # rows in the buffer when it first exceeds B
            k = ceil(C, H)                      # rows a submit takes before END
            r = k if k < m else m
            M = ceil(N, r)
            lim = min(C, B) if C < B else B
            lo, hi = 0.9 * lim, lim + 2 * H + 4096
        else:
            r, M, lo, hi = 3000, 3, None, None
        try:
            pe = open('%s/%s.pe' % (d, id_)).read(); poll = open('%s/%s.poll' % (d, id_)).read()
            jm = jmxvals('%s/%s.jmx' % (d, id_)); cnt = open('%s/%s.count' % (d, id_)).read()
        except IOError as e:
            chk('V', id_ + ' raw files present', False, str(e)); continue
        polled = [int(x) for x in re.findall(r'RequestSize_max=(\d+)', poll, re.I)]
        post = [jm['POST'].get('requestsize_max', 0)] if 'POST' in jm else []
        maxreq = int(max(polled + post)) if polled + post else -1
        mx[id_] = maxreq
        qs = [int(x) for x in re.findall(r'QueueSize=(\d+)', poll, re.I)]
        rows = re.findall(r'(\d+) row\(s\)', cnt)
        rb = jm['POST'].get('receivedbytes', 0) - jm['PRE'].get('receivedbytes', 0)
        pb = jm['POST'].get('putbatch_num_ops', 0) - jm['PRE'].get('putbatch_num_ops', 0)
        ops = jm['POST'].get('requestsize_num_ops', 0) - jm['PRE'].get('requestsize_num_ops', 0)
        exc = len(re.findall(r'attempt=\d+/\d+ failed|Exception', pe))
        tag = "%s C=%d B=%d %s" % (id_, C, B, mode)
        chk('V', tag + ' valid: count = n, no client exception', rows and int(rows[-1]) == n and exc == 0,
            "count=%s exceptions=%d" % (rows[-1] if rows else None, exc))
        chk('V', tag + ' all data reached the RS: d receivedBytes >= n*%d' % ENTRY, rb >= n * ENTRY, "d=%d need=%d" % (rb, n * ENTRY))
        if mode == 'bm':
            chk('V', tag + ' RS max request in [0.9 L, L+2h+4096], L=%s' % ('C' if C < B else 'B'), lo <= maxreq <= hi,
                "max=%d band=[%d, %d] (%.3f L)" % (maxreq, lo, hi, maxreq / lim))
        else:
            chk('T', tag + ' bypass: RS max request >= 2900*%d >> C' % ENTRY, maxreq >= 2900 * ENTRY,
                "max=%d (%.1f x C)" % (maxreq, maxreq / C))
        chk('T', tag + ' source band r*[%d, %d]+4096 (r=%d)' % (ENTRY, ENTRY + 100, r),
            r * ENTRY <= maxreq <= r * (ENTRY + 100) + 4096, "max=%d bytes/row=%.1f" % (maxreq, maxreq / r))
        chk('T', tag + ' multi calls: d PutBatch_num_ops in [M, M+2], M=%d' % M, M <= pb <= M + 2, "d=%d" % pb)
        chk('T', tag + ' d RequestSize_num_ops in [M, M+20]', M <= ops <= M + 20, "d=%d" % ops)
        chk('T', tag + ' polled QueueSize max <= one request', (max(qs) if qs else 0) <= (hi if hi else maxreq + 4096),
            "max=%d samples=%d nonzero=%d" % (max(qs) if qs else -1, len(qs), sum(1 for q in qs if q)))
        if pb > 0: print("     mean bytes per multi (d receivedBytes / d PutBatch) = %.0f; polls=%d" % (rb / pb, len(polled)))
    if all(x in mx for x in ('K1', 'K2', 'K3', 'K4')):
        r21, r32, r43 = mx['K2'] / mx['K1'], mx['K3'] / mx['K2'], mx['K4'] / mx['K3']
        chk('V', 'K1-K3 follow C: ratios K2/K1, K3/K2 in [3.5, 4.5]', 3.5 <= r21 <= 4.5 and 3.5 <= r32 <= 4.5, "%.3f %.3f" % (r21, r32))
        chk('V', 'K4 flattens at B: K4/K3 in [1.8, 2.2]', 1.8 <= r43 <= 2.2, "%.3f" % r43)

if __name__ == '__main__':
    unit(sys.argv[2]) if sys.argv[1] == 'unit' else cluster(sys.argv[2])
    v = [r for r in res if r[0] == 'V']; t = [r for r in res if r[0] == 'T']
    print("SUMMARY V %d/%d pass, T %d/%d pass; V misses: %s" % (sum(r[2] for r in v), len(v), sum(r[2] for r in t), len(t),
          [r[1] for r in v if not r[2]]))

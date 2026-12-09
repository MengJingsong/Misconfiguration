#!/usr/bin/env python3
"""Frozen band evaluator, case SpaceQuota_soft_limit-getTargetState-sizeLimitInBytes--autonomous (o63), amendments A3 and A5.
Usage: analyze.py unit <dir with unit-lines.txt and step0-mvn.log> [run|instcheck]
       analyze.py cluster <cluster out dir> [run|instcheck]
Prints BAND <id> <PASS|FAIL> <values>, REC lines (recorded only, never banded) and one VERDICT line per tier.
Written and tested on known-answer inputs before the freeze; not changed after it."""
import calendar
import os
import re
import sys
import time

MIB = 1024 * 1024
VALUE_PER_BATCH_U = 1024000      # unit: 10 x 102,400
VALUE_PER_BATCH_C = 4096000      # cluster: 40 x 102,400
EXPECTED_K = {1 * MIB: 2, 2 * MIB: 3, 8 * MIB: 9, 32 * MIB: 33}   # A3: k = floor(L/b)+1 for any b in [1,024,000, 1 MiB)

RESULTS = []


def band(bid, ok, msg):
    RESULTS.append((bid, bool(ok)))
    print(f"BAND {bid} {'PASS' if ok else 'FAIL'} {msg}")
    return bool(ok)


def num(x):
    try:
        return int(x)
    except (TypeError, ValueError):
        return None


def kv(line):
    return dict(re.findall(r'(\w+)=(\S+)', line))


# ----------------------------------------------------------------------------------------------- unit
def parse_csv(line):
    # CSV name,mode,L,batch,acceptedValueBytes,hfileBytes,usage,limit,inViolation,rejected t=.. [quota=..|syncWaitMs=..]
    m = re.match(r'^CSV ([^,\s]+),(\w+),(-?\d+),(\d+),(\d+),(-?\d+),([^,\s]*),([^,\s]*),([^,\s]*),(true|false)(.*)$', line)
    if not m:
        return None
    g = m.groups()
    d = dict(name=g[0], mode=g[1], L=int(g[2]), batch=int(g[3]), acc=int(g[4]), hfile=int(g[5]), usage=num(g[6]),
             limit=num(g[7]), inv=g[8], rejected=g[9] == 'true')
    d.update(kv(g[10]))
    return d


def unit(d, mode):
    lines = open(os.path.join(d, 'unit-lines.txt'), errors='replace').read().splitlines()
    rows = {}
    bad = 0
    for l in lines:
        if l.startswith('CSV '):
            r = parse_csv(l)
            if r is None:
                bad += 1
                print(f"REC malformed CSV line ignored: {l[:160]}")
                continue
            rows.setdefault(r['name'], []).append(r)
    starts = {}
    for l in lines:
        if l.startswith('START '):
            name = l.split()[1]
            starts[name] = kv(l)
    finals = {l.split()[1]: kv(l) for l in lines if l.startswith('FINAL ')}
    rejs = {}
    for l in lines:
        if l.startswith('REJ '):
            rejs.setdefault(l.split()[1], l)
    # Step 0
    s0 = os.path.join(d, 'step0-mvn.log')
    txt = open(s0, errors='replace').read() if os.path.exists(s0) else ''
    m = re.search(r'Tests run: (\d+), Failures: (\d+), Errors: (\d+), Skipped: (\d+).*?in org\.apache\.hadoop\.hbase\.quotas\.TestTableQuotaViolationStore', txt)
    band('S0', m is not None and m.groups() == ('1', '0', '0', '0'), f"surefire={m.group(0)[:90] if m else 'no TestTableQuotaViolationStore line'}")

    if mode == 'instcheck':
        sync_arms = [('ic_sync1m', 1 * MIB)]
        free_arm, free_ref = ('ic_free1m', 1 * MIB), 'ic_sync1m'
        ctl = ('ic_none', 4)
    else:
        sync_arms = [('sync2m', 2 * MIB), ('sync8m', 8 * MIB), ('sync32m', 32 * MIB)]
        free_arm, free_ref = ('free8m', 8 * MIB), 'sync8m'
        ctl = ('none', 48)

    over = {}
    for name, L in sync_arms:
        rs = rows.get(name, [])
        fin = finals.get(name)
        acc = [r for r in rs if not r['rejected']]
        rj = [r for r in rs if r['rejected']]
        if not rs or fin is None or name not in starts:
            band(f"U* {name}", False, 'missing START/CSV/FINAL lines')
            continue
        k = len(acc)
        ufin = num(fin.get('hfileBytes'))
        # U1: rejected (quota text) exactly at batch k+1; synced row k has usage > L, every earlier row usage <= L
        first_over = next((r['batch'] for r in acc if r['usage'] is not None and r['usage'] > L), None)
        u1 = (len(rj) == 1 and rj[0].get('quota') == 'true' and rj[0]['batch'] == k + 1 and first_over == k
              and all(r['batch'] == i + 1 for i, r in enumerate(acc)))
        band(f"U1 {name}", u1, f"accepted={k} rejectedBatch={rj[0]['batch'] if rj else '-'} quotaText={rj[0].get('quota') if rj else '-'} "
             f"firstSyncedRowUsage>L={first_over} rej={rejs.get(name, '-')[:220]}")
        # U2: L < U_final <= L + b_last
        b_last = acc[-1]['hfile'] - (acc[-2]['hfile'] if len(acc) > 1 else 0) if acc else None
        u2 = ufin is not None and b_last is not None and L < ufin <= L + b_last
        band(f"U2 {name}", u2, f"U_final={ufin} L={L} b_last={b_last} overshoot={ufin - L if ufin is not None else '-'} "
             f"U_final/L={ufin / L if ufin else 0:.4f}")
        if ufin is not None:
            over[name] = ufin - L
        # U3: inViolation == (usage > L) on every synced accepted row
        bad3 = [(r['batch'], r['usage'], r['inv']) for r in acc
                if r['usage'] is None or r['inv'] not in ('true', 'false') or (r['inv'] == 'true') != (r['usage'] > L)]
        band(f"U3 {name}", acc and not bad3, f"rows={len(acc)} inconsistent={bad3[:3]}")
        # U4: usage == hfileBytes on every synced accepted row (sync wait did not time out)
        bad4 = [(r['batch'], r['usage'], r['hfile'], r.get('syncWaitMs')) for r in acc
                if r['usage'] is None or r['usage'] != r['hfile'] or num(r.get('syncWaitMs')) is None or num(r.get('syncWaitMs')) < 0]
        band(f"U4 {name}", acc and not bad4, f"rows={len(acc)} mismatched={bad4[:3]} maxSyncWaitMs="
             f"{max([num(r.get('syncWaitMs')) or -1 for r in acc]) if acc else '-'}")
        # U5: final file-system walk == hfileBytes (allowance 0.1 %)
        fsb = num(fin.get('fsBytes'))
        band(f"U5 {name}", ufin is not None and fsb is not None and abs(fsb - ufin) <= 0.001 * ufin,
             f"fsBytes={fsb} hfileBytes={ufin} files={fin.get('fsFiles')}")
        # U6: accepted batches k as predicted from b in [1,024,000, 1 MiB)
        bmean = ufin / k if ufin and k else 0
        band(f"U6 {name}", k == EXPECTED_K.get(L), f"k={k} expected={EXPECTED_K.get(L)} b_mean={bmean:.1f} "
             f"b_in_[1024000,1048576)={VALUE_PER_BATCH_U <= bmean < MIB}")
        print(f"REC {name} per-batch b = {[acc[i]['hfile'] - (acc[i - 1]['hfile'] if i else 0) for i in range(len(acc))][:6]}... "
              f"finalSnap={fin.get('snap')}")
    # free-running arm
    name, L = free_arm
    rs = rows.get(name, [])
    fin = finals.get(name)
    if not rs or fin is None:
        band(f"F* {name}", False, 'missing CSV/FINAL lines')
    else:
        acc = [r for r in rs if not r['rejected']]
        rj = [r for r in rs if r['rejected']]
        k = len(acc)
        ufin = num(fin.get('hfileBytes'))
        band(f"F1 {name}", len(rj) == 1 and rj[0].get('quota') == 'true' and rj[0]['batch'] < 48,
             f"accepted={k} rejectedBatch={rj[0]['batch'] if rj else '-'} quotaText={rj[0].get('quota') if rj else '-'}")
        bmean = ufin / k if ufin and k else 0
        band(f"F2 {name}", ufin is not None and k > 0 and L < ufin <= L + 6 * bmean,
             f"U_final={ufin} L={L} b_mean={bmean:.1f} bound={L + 6 * bmean:.0f} overshoot={ufin - L if ufin is not None else '-'} "
             f"overshootBatches={(ufin - L) / bmean if bmean else 0:.2f}")
        ref = over.get(free_ref)
        band(f"F3 {name}", ufin is not None and ref is not None and ufin - L >= ref,
             f"overshoot_free={ufin - L if ufin is not None else '-'} overshoot_{free_ref}={ref}")
        print(f"REC {name} rows(batch,usage,inViolation)={[(r['batch'], r['usage'], r['inv']) for r in rs]}")
    # control
    name, n = ctl
    rs = rows.get(name, [])
    fin = finals.get(name)
    if not rs or fin is None:
        band(f"C* {name}", False, 'missing CSV/FINAL lines')
    else:
        acc = [r for r in rs if not r['rejected']]
        rj = [r for r in rs if r['rejected']]
        band(f"C1 {name}", len(acc) == n and not rj, f"accepted={len(acc)} of {n} rejected={len(rj)}")
        h = num(fin.get('hfileBytes'))
        fsb = num(fin.get('fsBytes'))
        band(f"C2 {name}", h is not None and fsb is not None and h >= n * VALUE_PER_BATCH_U and abs(fsb - h) <= 0.001 * h,
             f"hfileBytes={h} fsBytes={fsb} floor={n * VALUE_PER_BATCH_U} ({(h or 0) / MIB:.3f} MiB)")
    verdict(mode, 'UNIT')


# ----------------------------------------------------------------------------------------------- cluster
def logtime(line):
    # HBase log4j2 ISO8601 time, JVM default zone = node system zone Etc/UTC (A5)
    m = re.match(r'^(\d{4}-\d{2}-\d{2})T(\d{2}:\d{2}:\d{2}),(\d{3})', line)
    if not m:
        return None
    return calendar.timegm(time.strptime(m.group(1) + ' ' + m.group(2), '%Y-%m-%d %H:%M:%S')) + int(m.group(3)) / 1000.0


def writer(od, T):
    p = os.path.join(od, f"w-{T}.csv")
    oks, rej = [], None
    if not os.path.exists(p):
        return None, None
    for l in open(p, errors='replace'):
        m = re.match(r'^(\d+\.\d+),(\d+),(\d+),(ok|REJECTED)(.*)$', l.rstrip('\n'))
        if not m:
            continue
        if m.group(4) == 'ok':
            oks.append((float(m.group(1)), int(m.group(2)), int(m.group(3))))
        elif rej is None:
            rej = (float(m.group(1)), int(m.group(2)), int(m.group(3)), m.group(5))
    return oks, rej


def read_line(log, T):
    for l in open(log, errors='replace'):
        if f"READ final {T} " in l:
            return kv(l)
    return None


def jmx_usage(log, T):
    for l in open(log, errors='replace'):
        if f"JMX final {T} " in l:
            m = re.search(r'table=(?:default:)?' + re.escape(T) + r', usage=(\d+), limit=(\d+)', l)
            return (int(m.group(1)), int(m.group(2))) if m else (None, None)
    return (None, None)


def master_checks(text, T, L):
    """K4 data: per chore, sum of T's region reports (from the preceding 'Using N region space use reports' TRACE line;
    absent = 0, as filterBySubject) against the target status of 'Processing T with current=..., target=...'."""
    last_using = ''
    chores, bad, first_inv = 0, [], None
    for l in text.splitlines():
        if 'region space use reports' in l:
            last_using = l
        elif ('Processing ' + T + ' with current=') in l and 'target=' in l:
            tgt = l.split('target=', 1)[1]
            inv = 'inViolation=true' in tgt
            sums = re.findall(r"NAME => '" + re.escape(T) + r",[^}]*\}=(\d+)", last_using)
            ssum = sum(int(x) for x in sums)
            chores += 1
            if inv != (ssum > L):
                bad.append((l[:23], ssum, inv))
            if inv and first_inv is None:
                first_inv = (l[:23], ssum)
    mv = [l for l in text.splitlines() if (T + ' moved into violation') in l]
    rs = [l for l in text.splitlines() if ('Enabling violation policy enforcement on ' + T + ' ') in l
          or ('Enabling violation policy enforcement on default:' + T + ' ') in l]
    return chores, bad, first_inv, (logtime(mv[0]) if mv else None), (logtime(rs[0]) if rs else None), (mv[0][:160] if mv else '-')


def cluster(od, mode):
    log = os.path.join(od, f"cluster-run-{mode}.log")
    mf = open(os.path.join(od, 'master-fast.log.full'), errors='replace').read() if os.path.exists(os.path.join(od, 'master-fast.log.full')) else ''
    md = open(os.path.join(od, 'master-default.log.full'), errors='replace').read() if os.path.exists(os.path.join(od, 'master-default.log.full')) else ''
    if mode == 'instcheck':
        fast = [('qic8m', 8 * MIB)]
        ctl = ('qicnone', 4)
        dflt = ('qic8d', 8 * MIB, 8 * MIB + 210000000, 'qic8m')
    else:
        fast = [('qt32m', 32 * MIB), ('qt128m', 128 * MIB), ('qt512m', 512 * MIB)]
        ctl = ('qtnone', 160)
        dflt = ('qt128d', 128 * MIB, 345000000, 'qt128m')
    over = {}

    def arm(T, L, ids, bound_hi, text, pref):
        oks, rej = writer(od, T)
        rd = read_line(log, T) if os.path.exists(log) else None
        H = num(rd.get('data_bytes')) if rd else None
        if oks is None or rd is None or H is None:
            band(f"{ids[0]}* {T}", False, f"missing writer csv or READ line (oks={oks is not None}, read={rd is not None})")
            return None
        band(f"{ids[0]} {T}", rej is not None and rej[1] < 200 and ('NO_INSERTS' in rej[3] or 'SpaceLimitingException' in rej[3]),
             f"lastOk={oks[-1][1] if oks else 0} rejectedAt={rej[1] if rej else '-'} text={(rej[3][:200] if rej else 'no REJECTED line')}")
        band(f"{ids[1]} {T}", L < H <= bound_hi, f"U_final={H} L={L} bound={bound_hi} overshoot={H - L} ({(H - L) / 1e6:.3f} MB)")
        over[T] = H - L
        ju, jl = jmx_usage(log, T)
        if ids[2]:
            band(f"{ids[2]} {T}", ju is not None and abs(ju - H) <= 0.01 * H, f"jmxUsage={ju} jmxLimit={jl} U_final={H}")
        else:
            print(f"REC {T} jmxUsage={ju} jmxLimit={jl} U_final={H}")
        chores, bad, first_inv, t_dec, t_rs, mvl = master_checks(text, T, L)
        band(f"{ids[3]} {T}", chores > 0 and first_inv is not None and not bad,
             f"chores={chores} firstInViolation={first_inv} inconsistent={len(bad)} {bad[:2]}")
        last_ok = oks[-1][0] if oks else None
        lim = (t_dec + 2 * pref + 2.0) if t_dec is not None else None
        band(f"{ids[4]} {T}", t_dec is not None and last_ok is not None and last_ok <= lim,
             f"masterDecision={t_dec} lastOkBatchTime={last_ok} limit=decision+{2 * pref + 2:.0f}s "
             f"lastOkMinusDecision={(last_ok - t_dec) if (t_dec and last_ok) else '-'} rsEnforce-decision={(t_rs - t_dec) if (t_rs and t_dec) else '-'}")
        crossing = next((o for o in oks if o[2] > L), None)
        print(f"REC {T} lastAcceptedBatch={oks[-1][1] if oks else 0} firstBatchWithValueBytes>L={crossing[1] if crossing else '-'} "
              f"rejectAt={rej[0] if rej else '-'} decision={t_dec} rsEnforce={t_rs} movedLine={mvl} read={rd}")
        return H

    for T, L in fast:
        arm(T, L, ('K1', 'K2', 'K3', 'K4', 'K5'), L + 25000000, mf, 5.0)
    # control
    T, n = ctl
    oks, rej = writer(od, T)
    rd = read_line(log, T) if os.path.exists(log) else None
    H = num(rd.get('data_bytes')) if rd else None
    band(f"KC1 {T}", oks is not None and len(oks) == n and oks[-1][1] == n and rej is None,
         f"okLines={len(oks) if oks is not None else '-'} lastOk={oks[-1] if oks else '-'} rejected={rej[:3] if rej else None}")
    band(f"KC2 {T}", H is not None and H >= n * VALUE_PER_BATCH_C, f"U_final={H} floor={n * VALUE_PER_BATCH_C} ({(H or 0) / 1e6:.3f} MB)")
    # default chores
    T, L, hi, ref = dflt
    Hd = arm(T, L, ('KD1', 'KD2', None, 'KD4', 'KD5'), hi, md, 60.0)
    band(f"KD3 {T}", Hd is not None and ref in over and (Hd - L) > 2 * over[ref],
         f"overshoot_default={(Hd - L) if Hd is not None else '-'} overshoot_fast_{ref}={over.get(ref)} ratio="
         f"{((Hd - L) / over[ref]) if (Hd is not None and over.get(ref)) else '-'}")
    print(f"REC overshoots (bytes) {over}")
    verdict(mode, 'CLUSTER')


def verdict(mode, tier):
    ok = all(r[1] for r in RESULTS)
    failed = [r[0] for r in RESULTS if not r[1]]
    print(f"{tier} ALL BANDS {'PASS' if ok else 'FAIL'} failed={failed}")
    # The verdict words (A3/A5) are applied by hand from the failed list; this line only reports whether all bands passed.


if __name__ == '__main__':
    tier, path = sys.argv[1], sys.argv[2]
    mode = sys.argv[3] if len(sys.argv) > 3 else 'run'
    {'unit': unit, 'cluster': cluster}[tier](path, mode)

#!/usr/bin/env python3
"""Order 49 cluster-tier analysis (B3f/B3g as amended A7-A10).
Usage: analyze_cluster.py <cluster-dir> [run|instcheck]
Reads per arm <dir>/<arm>/: meta.txt, jmx-base.jsonl, jmx.jsonl, jmx-read.jsonl, jmx-after.jsonl, hist-base.txt,
hist-read.txt, rs-log-slice.txt, client.out. Prints PASS/FAIL per band and 'CLUSTER VERDICT: <row>'.
"""
import json
import math
import os
import re
import sys

MIB = 1048576
R_MAX = MIB + 65536          # one Get response: 1 MiB value + < 64 KiB key/codec/header (A9)
MODES = {
    'run': dict(arms=[('F0', 0), ('F32m', 33554432), ('F128m', 134217728), ('F512m', 536870912)],
                unc_pending_lo=200 * MIB, unc_pending_hi=272 * MIB, unc_calls_lo=190, unc_db_lo=48 * MIB),
    'instcheck': dict(arms=[('ic-F0', 0), ('ic-F16m', 16777216)],
                      unc_pending_lo=24 * MIB, unc_pending_hi=52 * MIB, unc_calls_lo=22, unc_db_lo=-20 * MIB),
}
CAP_DB_LO, CAP_DB_HI = -20 * MIB, 40 * MIB      # A9: heap noise allowance 20 MiB; <= 16 heap-held responses at 128 MiB
CAP_CALLS_SLACK = 8                              # in-flight meta/admin calls allowance


def jl(path):
    out = []
    if not os.path.exists(path):
        return out
    for line in open(path):
        line = line.strip()
        if not line:
            continue
        try:
            out.append(json.loads(line))
        except ValueError:
            out.append({'bad': line})
    return out


def num(rec, key):
    v = rec.get(key)
    return v if isinstance(v, (int, float)) else None


def hist(path):
    h = {'B': None, 'calls': 0, 'total': None, 'ok': False}
    if not os.path.exists(path):
        return h
    for line in open(path):
        f = line.split()
        if line.startswith('Total') and len(f) >= 3:
            h['total'] = int(f[2]); h['ok'] = True
        elif len(f) == 4 and f[3] == '[B':
            h['B'] = int(f[2])
        elif len(f) == 4 and f[3] == 'org.apache.hadoop.hbase.ipc.NettyServerCall':
            h['calls'] = int(f[1])
    h['ok'] = h['ok'] and h['B'] is not None
    return h


def meta(path):
    m = {}
    if os.path.exists(path):
        for line in open(path):
            if '=' in line:
                k, v = line.strip().split('=', 1)
                m[k] = v
    return m


def main():
    d = sys.argv[1]
    mode = sys.argv[2] if len(sys.argv) > 2 else 'run'
    P = MODES[mode]
    res = []

    def band(arm, name, ok, detail, kind):
        res.append((arm, name, bool(ok), detail, kind))

    for arm, F in P['arms']:
        A = os.path.join(d, arm)
        m = meta(os.path.join(A, 'meta.txt'))
        if not m:
            band(arm, 'arm present', False, 'no meta.txt', 'valid')
            continue
        stop = float(m.get('stop', 'nan'))
        band(arm, 'validity: F confirmed on the RS (log line or /conf)', m.get('config_confirmed') == '1' and m.get('F') == str(F),
             'confirmed=%s F=%s' % (m.get('config_confirmed'), m.get('F')), 'valid')
        band(arm, 'validity: client stopped (state T) at STOP', m.get('client_state', '').startswith('T'),
             'state=%s' % m.get('client_state'), 'valid')
        okb = 0
        for line in open(os.path.join(A, 'client.out')) if os.path.exists(os.path.join(A, 'client.out')) else []:
            mm = re.match(r'^(\d{13}) ok=(\d+) err=(\d+)$', line.strip())
            if mm and int(mm.group(1)) / 1000.0 < stop:
                okb = max(okb, int(mm.group(2)))
        band(arm, 'validity: client completed Gets before STOP (ok > 0)', okb > 0, 'ok_before_stop=%d' % okb, 'valid')
        base = [r for r in jl(os.path.join(A, 'jmx-base.jsonl')) if num(r, 'maxOutboundBytesExceeded') is not None]
        after = [r for r in jl(os.path.join(A, 'jmx-after.jsonl')) if num(r, 'maxOutboundBytesExceeded') is not None]
        reads = [r for r in jl(os.path.join(A, 'jmx-read.jsonl')) if num(r, 'nettyMaxPendingOutboundBytes') is not None]
        poll = [r for r in jl(os.path.join(A, 'jmx.jsonl')) if num(r, 'nettyMaxPendingOutboundBytes') is not None]
        band(arm, 'validity: JMX base/after/read readable, >= 20 polls', base and after and reads and len(poll) >= 20,
             'base=%d after=%d read=%d polls=%d' % (len(base), len(after), len(reads), len(poll)), 'valid')
        hb = hist(os.path.join(A, 'hist-base.txt'))
        hr = hist(os.path.join(A, 'hist-read.txt'))
        band(arm, 'validity: both histograms have [B and Total', hb['ok'] and hr['ok'], '', 'valid')
        if not (base and after and reads and hb['ok'] and hr['ok']):
            continue
        cdelta = int(after[-1]['maxOutboundBytesExceeded'] - base[0]['maxOutboundBytesExceeded'])
        warns = []
        for line in open(os.path.join(A, 'rs-log-slice.txt'), errors='replace'):
            mm = re.search(r'Closing connection because outbound buffer size of (\d+) exceeds fatal threshold of (\d+)', line)
            if mm:
                warns.append((int(mm.group(1)), int(mm.group(2))))
        pend_read = max(r['nettyMaxPendingOutboundBytes'] for r in reads)
        pend_max = max(r['nettyMaxPendingOutboundBytes'] for r in poll + reads)
        calls = hr['calls']
        dB = hr['B'] - hb['B']
        info = 'counterDelta=%d warns=%d pend_read=%d (%.1f MiB) pend_max=%.1f MiB calls_read=%d dB=%.1f MiB dTotal=%.1f MiB' % (
            cdelta, len(warns), pend_read, pend_read / MIB, pend_max / MIB, calls, dB / MIB, (hr['total'] - hb['total']) / MIB)
        print('READ %-8s %s' % (arm, info))
        if F == 0 or F >= 512 * MIB or (mode == 'instcheck' and F == 0):
            kind = 'ctrl0' if F == 0 else 'ctrl512'
            band(arm, 'U1 no close: no WARN, counterDelta = 0', not warns and cdelta == 0, 'warns=%d cdelta=%d' % (len(warns), cdelta), kind)
            band(arm, 'U2 pending at STOP+read in [%d, %d] MiB' % (P['unc_pending_lo'] // MIB, P['unc_pending_hi'] // MIB),
                 P['unc_pending_lo'] <= pend_read <= P['unc_pending_hi'], '%.1f MiB' % (pend_read / MIB), kind)
            band(arm, 'U3 live NettyServerCall at read >= %d' % P['unc_calls_lo'], calls >= P['unc_calls_lo'], 'calls=%d' % calls, kind)
            band(arm, 'U4 heap [B delta at read >= %d MiB' % (P['unc_db_lo'] // MIB), dB >= P['unc_db_lo'], '%.1f MiB' % (dB / MIB), kind)
        else:
            band(arm, 'C1 DISALLOW+CAP: >= 1 close WARN, every X in [F, F+R_MAX), threshold = F',
                 warns and all(F <= x < F + R_MAX and t == F for x, t in warns),
                 'X=%s' % [x for x, _ in warns][:6], 'cap')
            band(arm, 'C2 counterDelta = number of close WARN lines', cdelta == len(warns), 'cdelta=%d warns=%d' % (cdelta, len(warns)), 'cnt')
            band(arm, 'C3 CAP: every JMX nettyMaxPendingOutboundBytes sample < F + R_MAX', pend_max < F + R_MAX,
                 'max=%.2f MiB' % (pend_max / MIB), 'cap')
            lim = int(math.ceil(F / float(MIB))) + CAP_CALLS_SLACK
            band(arm, 'C4 RELEASE/CAP: live NettyServerCall at read <= ceil(F/1MiB)+8 = %d' % lim, calls <= lim, 'calls=%d' % calls, 'rel')
            band(arm, 'C5 RELEASE/CAP: heap [B delta at read in [-20, +40] MiB', CAP_DB_LO <= dB <= CAP_DB_HI, '%.1f MiB' % (dB / MIB), 'rel')

    for r in res:
        print('%-4s %-8s %-80s %s' % ('PASS' if r[2] else 'FAIL', r[0], r[1], r[3]))
    fails = [r for r in res if not r[2]]
    kinds = set(r[4] for r in fails)
    if 'valid' in kinds or 'ctrl0' in kinds:
        verdict = 'Not confirmed (invalid arm or positive control F=0 did not move: B3g row 3)'
    elif 'cap' in kinds:
        verdict = 'Refuted (B3g row 2: pending > F + R, X >= F + R, or no close)'
    elif 'rel' in kinds:
        verdict = 'Refuted (B3g row 4: close happens but memory stays high)'
    elif fails:
        verdict = 'Partial (a non-core band missed: %s)' % ', '.join(sorted(kinds))
    else:
        verdict = 'Confirmed — caps (B3g row 1)'
    print('BANDS: %d pass, %d fail' % (len(res) - len(fails), len(fails)))
    print('CLUSTER VERDICT: ' + verdict)


if __name__ == '__main__':
    main()

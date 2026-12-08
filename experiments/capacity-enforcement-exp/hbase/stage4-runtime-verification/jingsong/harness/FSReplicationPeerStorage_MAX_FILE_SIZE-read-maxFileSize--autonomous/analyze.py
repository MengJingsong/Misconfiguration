#!/usr/bin/env python3
"""Band check for order 18 (FSReplicationPeerStorage_MAX_FILE_SIZE-read-maxFileSize--autonomous), as frozen in A4 / A7.
Usage: analyze.py unit <dir with lines-TestRotateFileCapProbe.txt and lines-TestFSPeerStorageCapProbe.txt>
       analyze.py cluster <cluster dir with cluster-run-run.log and out/<jar>/jfr-<id>.txt>
Prints one line per check: CLAIM|SECONDARY|REC <name> PASS|MISS <details>, then VERDICT-INPUT lines."""
import re
import sys
import os

MIB = 1 << 20


def a8(x):
    return (x + 7) // 8 * 8


def kv(line):
    return dict(re.findall(r'(\w+)=(\S+)', line))


def unit(d):
    out = []
    claim_miss = 0
    ctrl_ok = True
    reach_ok = True
    refuted = False
    rows = open(os.path.join(d, 'lines-TestRotateFileCapProbe.txt')).read().splitlines()
    rows2 = open(os.path.join(d, 'lines-TestFSPeerStorageCapProbe.txt')).read().splitlines()
    for r in rows + rows2:
        if r.startswith('ENV'):
            out.append('REC ' + r[:300])
    for r in rows:
        if not r.startswith('ROW '):
            continue
        sec = r.split()[1]
        k = kv(r)
        msg = r[r.find('msg=[') + 5:-1] if 'msg=[' in r else ''
        delta = int(k['delta'])
        if sec == 'BASE':
            ok = delta < MIB
            out.append('CLAIM BASE %s delta=%d (band < 1 MiB)' % ('PASS' if ok else 'MISS', delta))
            claim_miss += not ok
        elif sec in ('HDR', 'CTRL'):
            m = int(k['M'])
            L = int(k['L'])
            if L <= m:
                lo = a8(L + 16)
                if sec == 'CTRL':
                    ok = k['outcome'] == 'null' and delta >= 268435472
                    ctrl_ok = ok
                    band = '>= 268435472'
                else:
                    ok = k['outcome'] == 'null' and lo <= delta < lo + MIB
                    band = '[%d, %d)' % (lo, lo + MIB)
                    if delta < lo:
                        reach_ok = False
                out.append('CLAIM %s M=%d L=%d accepted %s outcome=%s delta=%d band %s' % (
                    sec, m, L, 'PASS' if ok else 'MISS', k['outcome'], delta, band))
            else:
                ok = msg.startswith('Invalid file length %d,' % L) and delta < MIB
                if delta >= L:
                    refuted = True
                out.append('CLAIM %s M=%d L=%d rejected %s outcome=%s delta=%d msg=[%s] (band < 1 MiB, exact message)' % (
                    sec, m, L, 'PASS' if ok else 'MISS', k['outcome'], delta, msg[:90]))
            claim_miss += not ok
        elif sec == 'BND':
            D = int(k['L'])
            w = r[r.find('write=[') + 7:r.find('] len0')]
            len0 = int(k['len0'])
            len1 = int(k['len1'])
            if D == 16777204:
                ok = w == 'ok' and len0 == D + 20 and len1 == -1 and k['outcome'] == 'bytes' and int(k['len']) == D \
                    and k['allZero'] == 'true' and D <= delta <= 4 * D
                exp3 = a8(D + 12 + 16) + 2 * a8(D + 16)
                out.append('SECONDARY BND D=%d %s write=%s len0=%d outcome=%s len=%s delta=%d band [D,4D]; '
                           'recorded source count 3 arrays=%d, delta-3arrays=%d' % (
                               D, 'PASS' if ok else 'MISS', w, len0, k['outcome'], k['len'], delta, exp3, delta - exp3))
            elif D in (16777205, 16777216):
                ok = w == 'ok' and len0 == D + 20 and msg.startswith('Invalid file length %d,' % (D + 12)) and delta < MIB
                out.append('SECONDARY BND D=%d %s write=%s len0=%d outcome=%s delta=%d msg=[%s]' % (
                    D, 'PASS' if ok else 'MISS', w, len0, k['outcome'], delta, msg[:60]))
            else:
                ok = w.startswith('IOException:Data size 16777217 is greater than max allowed size 16777216') \
                    and len0 == -1 and len1 == -1
                out.append('SECONDARY BND D=%d %s write=[%s] len0=%d len1=%d' % (
                    D, 'PASS' if ok else 'MISS', w[:80], len0, len1))
    for r in rows2:
        if r.startswith('ROW PSHDR'):
            k = kv(r)
            L = int(k['L'])
            delta = int(k['delta'])
            oc = r[r.find('outcome=[') + 9:-1]
            if L <= 16 * MIB:
                lo = a8(L + 16)
                ok = oc == 'list=[]' and lo <= delta < lo + MIB
                if delta < lo:
                    reach_ok = False
            else:
                ok = 'Cannot get the list of peers' in oc and ('Invalid file length %d,' % L) in oc and delta < MIB
                if delta >= L:
                    refuted = True
            claim_miss += not ok
            out.append('CLAIM PSHDR L=%d %s delta=%d outcome=[%s]' % (L, 'PASS' if ok else 'MISS', delta, oc[:160]))
        elif r.startswith('ROW PSBIG-SIZE'):
            out.append('REC ' + r)
        elif r.startswith('ROW PSBIG '):
            k = kv(r)
            D = int(k['D'])
            add = r[r.find('add=[') + 5:r.find('] len0')]
            lst = r[r.find('list=[') + 6:r.find('] get=')]
            get = r[r.find('get=[') + 5:-1]
            ld = int(k['listDelta'])
            ok = (16777205 <= D <= 16777216 and add == 'ok' and int(k['len0']) == D + 20
                  and 'Invalid file length %d,' % (D + 12) in lst and 'Cannot get the list of peers' in lst
                  and 'Invalid file length %d,' % (D + 12) in get and 'Error getting configuration' in get
                  and ld < MIB)
            out.append('SECONDARY PSBIG D=%d %s add=%s len0=%s listDelta=%d list=[%s] get=[%s]' % (
                D, 'PASS' if ok else 'MISS', add, k['len0'], ld, lst[:150], get[:150]))
    for o in out:
        print(o)
    print('VERDICT-INPUT unit claimMisses=%d controlMoved=%s accessReached=%s refutedRow=%s' % (
        claim_miss, ctrl_ok, reach_ok, refuted))
    if refuted:
        v = 'Refuted — does not cap'
    elif claim_miss == 0:
        v = 'Confirmed — caps'
    else:
        v = 'Not confirmed'
    print('VERDICT unit -> ' + v)


CAPS = {'stock': 16777216, 'A': 67108864, 'U': 9223372036854775807}


def cluster(d):
    log = open(os.path.join(d, 'cluster-run-run.log')).read().splitlines()
    # post-reading fix (2026-12-08, results §3 defect 2): cluster-run.sh re-prints every CASE line in its final summary,
    # so each case appears twice in the log; count each distinct case once.
    cases = list(dict.fromkeys(l for l in log if l.startswith('CASE ')))
    miss = 0
    refuted = False
    u512 = False
    for c in cases:
        k = kv(c)
        tag = c.split()[1]
        cap = CAPS[tag]
        L = int(k['L'])
        pid = k['id']
        jf = os.path.join(d, 'out', tag, 'jfr-%s.txt' % pid)
        lines = open(jf).read().splitlines() if os.path.exists(jf) else []
        summ = [l for l in lines if l.startswith('SUMMARY')]
        allocs = [l for l in lines if l.startswith('ALLOC')]
        sizes80 = [int(kv(l)['size']) for l in allocs if 'line80=true' in l]
        rotmax = max([int(kv(l)['size']) for l in allocs] + [0])
        rec = 'add=%s remove=%s invalidLines=%s updateFailedLines=%s line80Sizes=%s summary=[%s]' % (
            k['add'], k['remove'], k['invalidLines'], k['updateFailedLines'], sizes80,
            summ[0][summ[0].find('allocEvents'):] if summ else 'NONE')
        if not summ:
            ok = False
            what = 'no JFR summary'
        elif L == 0:
            ok = rotmax < MIB
            what = 'baseline: RotateFile max %d < 1 MiB' % rotmax
        elif L <= cap:
            lo = a8(L + 16)
            n = sum(1 for s in sizes80 if lo <= s <= lo + 64)
            ok = n >= 1
            what = 'accepted: %d line-80 events in [%d, %d]' % (n, lo, lo + 64)
            if tag == 'U' and L == 536870912 and ok:
                u512 = True
        else:
            ok = rotmax < MIB and int(k['invalidLines']) >= 1
            if rotmax >= L:
                refuted = True
            what = 'rejected: RotateFile max %d (< 1 MiB) and exact log lines %s (>= 1)' % (rotmax, k['invalidLines'])
        miss += not ok
        print('CLAIM %s cap=%d L=%d %s %s | REC %s' % (tag, cap, L, 'PASS' if ok else 'MISS', what, rec))
    for l in log:
        if l.startswith('  RESULT addbig') or 'restart after' in l or l.startswith('  peer dir:') or 'log: ' in l and 'big' in l:
            print('REC ADDBIG ' + l.strip()[:300])
    print('VERDICT-INPUT cluster cases=%d claimMisses=%d controlU512=%s refutedRow=%s' % (len(cases), miss, u512, refuted))
    if refuted:
        v = 'Refuted — does not cap'
    elif miss == 0 and u512 and len(cases) == 15:
        v = 'Confirmed — caps'
    else:
        v = 'Not confirmed'
    print('VERDICT cluster -> ' + v)


if __name__ == '__main__':
    {'unit': unit, 'cluster': cluster}[sys.argv[1]](sys.argv[2])

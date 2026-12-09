#!/usr/bin/env python3
"""Known-answer inputs for analyze_unit.py and analyze_cluster.py (order 49). Builds the inputs under
<outdir>/known-answer/, runs both analysers on each, and checks the verdict line against the expected one.
Usage: known-answer.py <harness-dir> <outdir>"""
import json
import os
import subprocess
import sys

HD, OUT = sys.argv[1], sys.argv[2]
KA = os.path.join(OUT, 'known-answer')
os.makedirs(KA, exist_ok=True)
R = 65646
MIB = 1048576


def unit_lines(mode='instcheck', mutate=None):
    P = dict(instcheck=dict(N=24, F1=262144, F4=524288, OF=8, IH=1048576, BH=131072),
             run=dict(N=128, F1=1048576, F4=4194304, OF=32, IH=2097152, BH=524288))[mode]
    N = P['N']
    out = []
    t = 1796780000000
    for arm, F, low, high in [('off', 0, 0, 0), ('f1m', P['F1'], 0, 0), ('f4m', P['F4'], 0, 0),
                              ('ignored', P['F1'], 1, P['IH']), ('valid-bp', P['F1'], 1, P['BH']), ('online', P['F1'], 0, 0)]:
        if mutate == 'drop-online' and arm == 'online':
            continue
        out.append('O49MARK start %s epochms %d' % (arm, t))
        capped = arm in ('f1m', 'f4m', 'valid-bp', 'online')
        samples = []
        pend = 0
        for i in range(N):
            if capped and pend >= F and (arm != 'online' or i >= P['OF']):
                samples.append((0, 0))
                break
            pend += R
            samples.append((pend, 1))
        if mutate == 'overshoot' and arm == 'f1m':   # one more write passes above F
            samples = samples[:-1] + [(samples[-2][0] + R, 1), (0, 0)]
        if arm == 'ignored':
            out.append('2026-12-09T01:41:40,000 WARN  [Time-limited test] ipc.NettyRpcServer(255): Detected a hbase.server.netty.writable.watermark.fatal value of %d, which is lower than the hbase.server.netty.writable.watermark.high value of %d, ignoring.' % (F, high))
        if arm == 'online':
            out.append('2026-12-09T01:41:41,000 INFO  [Time-limited test] ipc.NettyRpcServer(270): Updated netty outbound write buffer watermarks: low=disabled, high=disabled, fatal=%d' % F)
            out.append('O49P online afterChange effF=%d probePending=%d probeOpen=%d' % (F, P['OF'] * R, 0 if mutate == 'probe-closed' else 1))
        peak = max(s[0] for s in samples)
        if capped:
            out.append('2026-12-09T01:41:42,000 WARN  [NettyRpcServer-5-1] ipc.RpcServer(101): /127.0.0.1:40000: Closing connection because outbound buffer size of %d exceeds fatal threshold of %d' % (peak, F))
        for i, (p, o) in enumerate(samples):
            out.append('O49S %s %d %d %d' % (arm, i, p, o))
        if mutate == 'malformed' and arm == 'f4m':
            out.append('O49S f4m x garbage')
        effF = 0 if arm in ('off', 'ignored') else F
        out.append('O49U label=%s mode=%s F=%d low=%d high=%d N=%d effFstart=%d effFend=%d R=%d nSamples=%d writes=%d maxPending=%d '
                   'firstZeroIdx=%d counterDelta=%d openConnsAfter=%d doneBeforeStop=%d dispatched=%d gateTimedOut=false ok=0 err=%d '
                   'latchDone=true probePending=-1 probeOpen=-1' % (
                       arm, mode, F, low, high, N, 0 if arm == 'online' else effF, effF, R, len(samples), len(samples), peak,
                       len(samples) - 1 if capped else -1, 1 if (capped or (mutate == 'ignored-capped' and arm == 'ignored')) else 0, 0 if capped else 1,
                       len(samples) if capped else 0, N, N))
        out.append('O49MARK end %s epochms %d' % (arm, t + 1000))
    return '\n'.join(out) + '\n'


UNIT_CASES = [
    ('unit-pass-instcheck.txt', unit_lines('instcheck'), 'instcheck', 'UNIT VERDICT: Confirmed — caps (B2g row 1)'),
    ('unit-pass-run.txt', unit_lines('run'), 'run', 'UNIT VERDICT: Confirmed — caps (B2g row 1)'),
    ('unit-overshoot.txt', unit_lines('instcheck', 'overshoot'), 'instcheck', 'UNIT VERDICT: Refuted (B2g row 2)'),
    ('unit-malformed.txt', unit_lines('instcheck', 'malformed'), 'instcheck', 'UNIT VERDICT: Not confirmed (workload broken or invalid arm: B2g row 3)'),
    ('unit-probe-closed.txt', unit_lines('instcheck', 'probe-closed'), 'instcheck', 'UNIT VERDICT: Partial (a non-core band missed)'),
    ('unit-ignored-capped.txt', unit_lines('instcheck', 'ignored-capped'), 'instcheck', 'UNIT VERDICT: Refuted (B2g row 2 / row 4: ignored arm capped)'),
    ('unit-missing-arm.txt', unit_lines('instcheck', 'drop-online'), 'instcheck', 'UNIT VERDICT: Not confirmed (workload broken or invalid arm: B2g row 3)'),
]


def cluster_dir(name, mutate=None):
    d = os.path.join(KA, name)
    arms = [('F0', 0), ('F32m', 33554432), ('F128m', 134217728), ('F512m', 536870912)]
    stop = 1796781000.0
    for arm, F in arms:
        A = os.path.join(d, arm)
        os.makedirs(A, exist_ok=True)
        capped = F in (33554432, 134217728)
        open(os.path.join(A, 'meta.txt'), 'w').write(
            'label=%s\nF=%d\nK=256\nconfig_confirmed=1\nstop=%.3f\nclient_state=T\n' % (arm, F, stop))
        open(os.path.join(A, 'client.out'), 'w').write('%d ok=500 err=%d\n%d ok=900 err=0\n' % (stop * 1000 - 5000, 3 if capped else 0, stop * 1000 + 70000))
        c0 = 7
        nclose = 2 if capped else 0
        cextra = 1 if (mutate == 'counter-mismatch' and arm == 'F32m') else 0
        rec = lambda p, c, extra=None: json.dumps(dict(epoch=stop, nettyMaxPendingOutboundBytes=p, nettyTotalPendingOutboundBytes=p,
                                                        maxOutboundBytesExceeded=c, numOpenConnections=2))
        open(os.path.join(A, 'jmx-base.jsonl'), 'w').write(rec(0, c0) + '\n')
        held = 0 if capped else 246 * 1048620
        poll = [rec(min(held, F - 1) if capped else held, c0 + nclose) for _ in range(70)]
        if mutate == 'pending-over' and arm == 'F32m':
            poll[10] = rec(F + 2 * MIB, c0 + nclose)
        open(os.path.join(A, 'jmx.jsonl'), 'w').write('\n'.join(poll) + '\n')
        if mutate == 'jmx-na' and arm == 'F0':
            open(os.path.join(A, 'jmx-read.jsonl'), 'w').write('{"epoch": 1, "err_IPC": "HTTP Error 500"}\n')
        else:
            open(os.path.join(A, 'jmx-read.jsonl'), 'w').write(rec(held, c0 + nclose) + '\n' + rec(held, c0 + nclose) + '\n')
        open(os.path.join(A, 'jmx-after.jsonl'), 'w').write(rec(0, c0 + nclose + cextra) + '\n')
        hb = 'epoch 1\n   1:   10000  60000000  [B\n   9:    1  100  java.nio.DirectByteBuffer\nTotal   900000  150000000\n'
        calls = 3 if capped else 246
        dB = 2 * MIB if capped else 128 * MIB
        if mutate == 'not-released' and arm == 'F128m':
            calls, dB = 240, 125 * MIB
        hr = 'epoch 2\n   1:   12000  %d  [B\n  40:   %d  %d  org.apache.hadoop.hbase.ipc.NettyServerCall\nTotal   900000  %d\n' % (
            60000000 + dB, calls, calls * 200, 150000000 + dB)
        if capped and calls == 0:
            hr = hr.replace('NettyServerCall', 'X')
        open(os.path.join(A, 'hist-base.txt'), 'w').write(hb)
        open(os.path.join(A, 'hist-read.txt'), 'w').write(hr)
        lines = []
        if capped:
            for j in range(nclose):
                x = F + 1048620 * j if not (mutate == 'x-over' and arm == 'F128m') else F + 2 * MIB
                x = F + 500 * j if mutate != 'x-over' or arm != 'F128m' else F + 2 * MIB
                lines.append('2026-12-08 19:00:0%d,000 WARN  [RS-EventLoopGroup-1-3] ipc.RpcServer: /127.0.0.1:5%d: Closing connection because outbound buffer size of %d exceeds fatal threshold of %d' % (j, j, x, F))
        lines.append('2026-12-08 19:00:09,000 INFO  [RS] ipc.NettyRpcServer: Updated netty outbound write buffer watermarks: low=disabled, high=disabled, fatal=%d' % F)
        open(os.path.join(A, 'rs-log-slice.txt'), 'w').write('\n'.join(lines) + '\n')
    return d


CLUSTER_CASES = [
    ('cl-pass', None, 'CLUSTER VERDICT: Confirmed — caps (B3g row 1)'),
    ('cl-x-over', 'x-over', 'CLUSTER VERDICT: Refuted (B3g row 2: pending > F + R, X >= F + R, or no close)'),
    ('cl-pending-over', 'pending-over', 'CLUSTER VERDICT: Refuted (B3g row 2: pending > F + R, X >= F + R, or no close)'),
    ('cl-not-released', 'not-released', 'CLUSTER VERDICT: Refuted (B3g row 4: close happens but memory stays high)'),
    ('cl-counter-mismatch', 'counter-mismatch', 'CLUSTER VERDICT: Partial (a non-core band missed: cnt)'),
    ('cl-jmx-na', 'jmx-na', 'CLUSTER VERDICT: Not confirmed (invalid arm or positive control F=0 did not move: B3g row 3)'),
]

allok = True
for fn, text, mode, want in UNIT_CASES:
    p = os.path.join(KA, fn)
    open(p, 'w').write(text)
    out = subprocess.run([sys.executable, '-I', os.path.join(HD, 'analyze_unit.py'), p, mode], capture_output=True, text=True).stdout
    got = [l for l in out.splitlines() if l.startswith('UNIT VERDICT')]
    ok = got == [want]
    allok &= ok
    print('%s unit %-24s expected [%s] got %s' % ('OK  ' if ok else 'BAD ', fn, want, got))
for name, mut, want in CLUSTER_CASES:
    d = cluster_dir(name, mut)
    out = subprocess.run([sys.executable, '-I', os.path.join(HD, 'analyze_cluster.py'), d, 'run'], capture_output=True, text=True).stdout
    got = [l for l in out.splitlines() if l.startswith('CLUSTER VERDICT')]
    ok = got == [want]
    allok &= ok
    print('%s cluster %-18s expected [%s] got %s' % ('OK  ' if ok else 'BAD ', name, want, got))
print('KNOWN-ANSWER: ' + ('ALL OK' if allok else 'FAILURES'))

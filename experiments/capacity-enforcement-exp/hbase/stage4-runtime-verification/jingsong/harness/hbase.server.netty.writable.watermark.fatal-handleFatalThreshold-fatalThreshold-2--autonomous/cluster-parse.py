#!/usr/bin/env python3
"""Cluster-tier (B3) band checker for case
hbase.server.netty.writable.watermark.fatal-handleFatalThreshold-fatalThreshold-2--autonomous.

Usage: cluster-parse.py [--w W] [--plateau-min BYTES] F=<armdir> [F=<armdir> ...]
Each arm dir holds arm.log (markers with epoch seconds, HISTO/NMT/JMX idle blocks, WARN lines) and
jmx.txt (one 'T <epoch> "name":value,...' line per second).  Prints one line per band:
  BAND <id> <arm> PASS|FAIL|MISSING <detail>
and 'CLUSTER VERDICT <Confirmed|Refuted|Partial|Not confirmed>' by the frozen rules (case-amended.md B3f/B3g).
"""
import re
import statistics
import sys

S_C = 1048605 + 4 + 96 + 96   # cell block of one 1 MiB Get + length prefix + header/PB allowance + entry overhead
TASK = 40
MIB = 1048576
HEAP_ALLOW = 16 * MIB          # live [B after full GC vs the idle baseline (RS background, histogram itself)
DIR_ALLOW = 12 * MIB           # NMT Internal (committed) vs idle: unpooled direct copies are freed on release;
                               # covers other JVM-internal mallocs (pre-freeze instcheck: +11 KB over 60 s)
FRAC = 0.85                    # F=0: each held copy >= 0.85 x the operand plateau

args = sys.argv[1:]
W = 256
PLATEAU_MIN = None
arms = []
while args:
    a = args.pop(0)
    if a == '--w':
        W = int(args.pop(0))
    elif a == '--plateau-min':
        PLATEAU_MIN = int(args.pop(0))
    else:
        f, d = a.split('=', 1)
        arms.append((int(f), d))


def up(F):
    return F + S_C + W * TASK


if PLATEAU_MIN is None:
    PLATEAU_MIN = up(134217728)

results = []
refuted = False


def band(bid, arm, ok, detail):
    st = 'MISSING' if ok is None else ('PASS' if ok else 'FAIL')
    results.append((bid, arm, st))
    print(f'BAND {bid} {arm} {st} {detail}')


NUM = re.compile(r'"(\w+)"\s*:\s*(-?\d+)')
WARN = re.compile(r'Closing connection because outbound buffer size of (\d+) exceeds fatal threshold of (\d+)')


def parse_arm(d):
    a = {'histo': {}, 'nmt': {}, 'warn': [], 'mark': {}, 'jmxidle': {}, 'jmx': [], 'malformed': []}
    try:
        lines = open(f'{d}/arm.log', errors='replace').read().splitlines()
    except OSError as e:
        a['err'] = str(e)
        return a
    cur = None
    for ln in lines:
        m = re.match(r'^\[(\d+\.\d+)\] (STOP sent|KILL sent|READER started|ARM END)', ln)
        if m:
            a['mark'][m.group(2).split()[0]] = float(m.group(1))
            continue
        m = re.match(r'^(HISTO|NMT|JMX) (\S+) (\d+\.\d+)$', ln)
        if m:
            cur = (m.group(1), m.group(2))
            continue
        if ln.startswith('WARN '):
            w = WARN.search(ln)
            if w:
                a['warn'].append((int(w.group(1)), int(w.group(2))))
            else:
                a['malformed'].append(ln)
            continue
        if cur and cur[0] == 'HISTO':
            f = ln.split()
            if len(f) == 4 and f[3] == '[B':
                a['histo'].setdefault(cur[1], {})['B'] = int(f[2])
            elif len(f) == 3 and f[0] == 'Total':
                a['histo'].setdefault(cur[1], {})['Total'] = int(f[2])
        elif cur and cur[0] == 'NMT':
            m = re.search(r'Internal \(reserved=(\d+)KB, committed=(\d+)KB\)', ln)
            if m:
                a['nmt'][cur[1]] = int(m.group(2)) * 1024
        elif cur and cur[0] == 'JMX':
            for k, v in NUM.findall(ln):
                a['jmxidle'][k] = int(v)
    try:
        for ln in open(f'{d}/jmx.txt', errors='replace'):
            m = re.match(r'^T (\d+\.\d+) (.*)$', ln.strip())
            if not m:
                a['malformed'].append(ln.strip())
                continue
            vals = dict((k, int(v)) for k, v in NUM.findall(m.group(2)))
            if 'nettyMaxPendingOutboundBytes' in vals:   # a failed/empty JMX read carries no values: skipped
                a['jmx'].append((float(m.group(1)), vals))
    except OSError as e:
        a['err'] = str(e)
    return a


for F, d in arms:
    name = f'F={F}'
    a = parse_arm(d)
    for ln in a['malformed'][:3]:
        print(f'MALFORMED {name} {ln[:160]}')
    if 'err' in a or 'STOP' not in a['mark'] or 'KILL' not in a['mark'] or not a['jmx']:
        band('C-arm', name, None, f'arm data incomplete: err={a.get("err")} marks={sorted(a["mark"])} jmx={len(a["jmx"])}')
        continue
    stop, kill = a['mark']['STOP'], a['mark']['KILL']
    jm = a['jmx']
    allmax = max(v['nettyMaxPendingOutboundBytes'] for _, v in jm)
    win = [v for t, v in jm if stop + 15 <= t < kill]
    late = [v for t, v in jm if stop + 30 <= t < kill]
    post = [v for t, v in jm if t >= kill + 15]
    ctr = jm[-1][1].get('maxOutboundBytesExceeded')
    idle_dir = a['jmxidle'].get('nettyDirectMemoryUsage')
    hb = a['histo'].get('idle2', {}).get('B')
    print(f'INFO {name} warns={len(a["warn"])} values={[v for v, _ in a["warn"]][:8]} counter={ctr} '
          f'allMaxPending={allmax} idleDirect={idle_dir} idleB={hb} histo={ {k: v.get("B") for k, v in a["histo"].items()} } '
          f'nmt={a["nmt"]} jmxSamples={len(jm)}')
    if F > 0:
        w = a['warn']
        okw = len(w) >= 1 and all(F <= v < up(F) and t == F for v, t in w)
        if any(v >= up(F) for v, _ in w):
            refuted = True
        band('C-warn', name, okw, f'n={len(w)} expect>=1, each value in [{F},{up(F)})')
        band('C-ctr', name, None if ctr is None else ctr == len(w), f'counter={ctr} expect=WARN lines={len(w)}')
        band('C-op', name, allmax < up(F), f'max nettyMaxPendingOutboundBytes={allmax} expect<{up(F)}')
        if allmax >= up(F) and not w:
            refuted = True
        rel = []
        for tag in ('stop+30', 'stop+40', 'stop+50'):
            b = a['histo'].get(tag, {}).get('B')
            rel.append(None if (b is None or hb is None) else b - hb)
        if None in rel:
            band('C-heapRel', name, None, f'histogram missing: {rel}')
        else:
            band('C-heapRel', name, max(rel) <= HEAP_ALLOW, f'd[B at stop+30/40/50={rel} expect<={HEAP_ALLOW}')
            if max(rel) > HEAP_ALLOW and w:
                refuted = True
        ni = a['nmt'].get('idle')
        nrel = [None if (a['nmt'].get(t) is None or ni is None) else a['nmt'][t] - ni
                for t in ('stop+30', 'stop+40', 'stop+50')]
        if None in nrel:
            band('C-dirRel', name, None, f'NMT Internal missing: {nrel}')
        else:
            band('C-dirRel', name, max(nrel) <= DIR_ALLOW, f'dInternal at stop+30/40/50={nrel} expect<={DIR_ALLOW}')
            if max(nrel) > DIR_ALLOW and w:
                refuted = True
    else:
        band('C0-warn', name, len(a['warn']) == 0 and ctr == 0, f'WARN lines={len(a["warn"])} counter={ctr} expect 0/0')
        if not win:
            band('C0-plateau', name, None, 'no JMX samples in [STOP+15,KILL)')
            continue
        p = [v['nettyMaxPendingOutboundBytes'] for v in win]
        pmed = statistics.median(p)
        band('C0-plateau', name, min(p) >= PLATEAU_MIN,
             f'min/median/max pending in [STOP+15,KILL)={min(p)}/{pmed}/{max(p)} expect min>={PLATEAU_MIN}')
        rel = []
        for tag in ('stop+30', 'stop+40', 'stop+50'):
            b = a['histo'].get(tag, {}).get('B')
            rel.append(None if (b is None or hb is None) else b - hb)
        if None in rel:
            band('C0-heap', name, None, f'histogram missing: {rel}')
        else:
            band('C0-heap', name, min(rel) >= FRAC * pmed, f'd[B at stop+30/40/50={rel} expect each>={FRAC}*{pmed}={FRAC * pmed:.0f}')
        ni = a['nmt'].get('idle')
        nrel = [None if (a['nmt'].get(t) is None or ni is None) else a['nmt'][t] - ni
                for t in ('stop+30', 'stop+40', 'stop+50')]
        if None in nrel:
            band('C0-dir', name, None, f'NMT Internal missing: {nrel}')
        else:
            band('C0-dir', name, min(nrel) >= FRAC * pmed, f'dInternal at stop+30/40/50={nrel} expect each>={FRAC * pmed:.0f}')
        b = a['histo'].get('post', {}).get('B')
        dpost = None if (a['nmt'].get('post') is None or ni is None) else a['nmt']['post'] - ni
        if b is None or hb is None or dpost is None:
            band('C0-rel', name, None, f'post readings missing: postB={b} postDirect={dpost}')
        else:
            band('C0-rel', name, b - hb <= HEAP_ALLOW and dpost <= DIR_ALLOW,
                 f'after kill: d[B={b - hb} (<= {HEAP_ALLOW}) dInternal={dpost} (<= {DIR_ALLOW})')

n_fail = sum(1 for r in results if r[2] == 'FAIL')
n_miss = sum(1 for r in results if r[2] == 'MISSING')
print(f'COUNTS pass={sum(1 for r in results if r[2] == "PASS")} fail={n_fail} missing={n_miss}')
if refuted:
    v = 'Refuted'
elif results and n_fail == 0 and n_miss == 0:
    v = 'Confirmed'
elif not results or n_miss == len(results):
    v = 'Not confirmed'
else:
    v = 'Partial'
print(f'CLUSTER VERDICT {v}')

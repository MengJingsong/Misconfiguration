#!/usr/bin/env python3
"""hbase:B2 A0 copy census (design §2.6): every heap allocation >= MIN bytes recorded by JFR
(jdk.ObjectAllocationOutsideTLAB and jdk.ObjectAllocationInNewTLAB) from `jfr print --json`.
Prints one line per allocation: time, thread, class, size, ratio to N, and the frames that identify the copy
(the first frames up to and including the first org.apache.hadoop.hbase frame, plus that frame).
Usage: census.py <census.json> <N> [--min BYTES]
"""
import json
import sys

path, N = sys.argv[1], int(sys.argv[2])
MIN = int(sys.argv[sys.argv.index('--min') + 1]) if '--min' in sys.argv else 1 << 20
d = json.load(open(path))
evs = d['recording']['events'] if 'recording' in d else d['events']
rows = []
for e in evs:
    v = e.get('values', e)
    size = v.get('allocationSize') or v.get('tlabSize')
    if v.get('allocationSize') is None:
        continue
    size = int(v['allocationSize'])
    if size < MIN:
        continue
    oc = v.get('objectClass') or {}
    cname = oc.get('name', '?') if isinstance(oc, dict) else str(oc)
    th = v.get('eventThread') or {}
    tname = th.get('javaName') or th.get('osName') or '?'
    frames = []
    st = v.get('stackTrace') or {}
    for fr in (st.get('frames') or []):
        mth = fr.get('method') or {}
        ty = (mth.get('type') or {}).get('name', '?')
        frames.append('%s.%s:%s' % (ty.split('.')[-1], mth.get('name', '?'), fr.get('lineNumber', '?')))
    key = []
    for f in frames:
        key.append(f)
        if f.split('.')[0] in ('MasterRpcServices', 'MemoryBoundedLogMessageBuffer', 'NettyRpcFrameDecoder',
                               'ServerRpcConnection', 'NettyServerRpcConnection') or len(key) >= 9:
            break
    rows.append((v.get('startTime'), tname, cname, size, ' < '.join(key), e.get('type', '')))
rows.sort(key=lambda r: str(r[0]))
tot = 0
for t, tn, cn, sz, k, ty in rows:
    tot += sz
    print('%s  %-55s %-8s %13d B  %6.3f N  %s' % (t, tn[:55], cn, sz, sz / N, k))
print('TOTAL %d allocations >= %d B: %d B = %.3f N' % (len(rows), MIN, tot, tot / N))

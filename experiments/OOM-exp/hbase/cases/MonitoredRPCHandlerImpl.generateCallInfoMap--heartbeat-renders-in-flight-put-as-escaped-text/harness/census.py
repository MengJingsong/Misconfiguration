#!/usr/bin/env python3
"""hbase:B11 A0 copy census (design §2.7, §2.8 A0): every heap allocation >= MIN bytes recorded by JFR
(jdk.ObjectAllocationOutsideTLAB / jdk.ObjectAllocationInNewTLAB) from `jfr print --json`. One line per allocation: time,
thread, class, size, ratio to V, the copy label (D2 toPut, D3 WAL buffer, D4 render, other) and the frames up to and
including the first frame that names the copy. Ends with per-label totals and the per-thread render bursts.
Usage: census.py <census.json> <V bytes> [--min BYTES]
"""
import collections
import json
import sys

path, V = sys.argv[1], int(sys.argv[2])
MIN = int(sys.argv[sys.argv.index('--min') + 1]) if '--min' in sys.argv else 1 << 20
d = json.load(open(path))
evs = d['recording']['events'] if 'recording' in d else d['events']
STOP = ('MonitoredRPCHandlerImpl', 'ProtobufUtil', 'WrapperAsyncFSOutput', 'AsyncProtobufLogWriter', 'FSHLog',
        'ProtobufLogWriter', 'NettyRpcFrameDecoder', 'ServerRpcConnection', 'HRegion', 'CellBlockBuilder', 'HFile')


def label(frames):
    s = ' '.join(frames)
    if 'MonitoredRPCHandlerImpl' in s or 'TextFormat' in s:
        return 'D4-render'
    if 'ProtobufUtil.toPut' in s:
        return 'D2-toPut'
    if 'WrapperAsyncFSOutput' in s or 'AsyncProtobufLogWriter' in s or 'ProtobufLogWriter' in s or 'FSHLog' in s:
        return 'D3-WAL'
    return 'other'


rows = []
seen = set()   # `jfr print` of a recording dumped with JFR.dump into its own startup file lists each event twice (A0)
for e in evs:
    v = e.get('values', e)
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
    for fr in ((v.get('stackTrace') or {}).get('frames') or []):
        mth = fr.get('method') or {}
        ty = (mth.get('type') or {}).get('name', '?')
        frames.append('%s.%s:%s' % (ty.replace('/', '.').split('.')[-1], mth.get('name', '?'), fr.get('lineNumber', '?')))
    key = []
    for f in frames:
        key.append(f)
        if f.split('.')[0].split('$')[0] in STOP or len(key) >= 12:
            break
    k2 = (str(v.get('startTime')), tname, cname, size, tuple(frames))
    if k2 in seen:
        continue
    seen.add(k2)
    rows.append((str(v.get('startTime')), tname, cname, size, label(frames), ' < '.join(key)))
rows.sort()
tot = collections.Counter()
for t, tn, cn, sz, lb, k in rows:
    tot[lb] += sz
    print('%s  %-45s %-8s %13d B  %6.3f V  %-9s %s' % (t, tn[:45], cn, sz, sz / V, lb, k))
print('--- totals by copy (allocated, not live):')
for lb, sz in sorted(tot.items()):
    print('  %-9s %15d B  %8.3f V' % (lb, sz, sz / V))
print('TOTAL %d allocations >= %d B: %d B = %.3f V' % (len(rows), MIN, sum(tot.values()), sum(tot.values()) / V))

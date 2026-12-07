#!/usr/bin/env python3
# Reads `jfr print --json --events jdk.ObjectAllocationOutsideTLAB <file>` output (B3d) and reports:
# - BLOCKARR: every Block[] allocation whose stack contains FSEditLogOp$AddCloseOp.readBlocks (exact allocationSize)
# - BIG: every outside-TLAB allocation >= 1 MiB (class, size, top frame)
# Usage: jfr_blocks.py <json-file>
import json, sys
d = json.load(open(sys.argv[1]))
evs = d.get('recording', {}).get('events', [])
def frames(v):
    st = v.get('stackTrace') or {}
    out = []
    for fr in st.get('frames', []):
        m = fr.get('method', {})
        t = (m.get('type') or {}).get('name', '?')
        out.append('%s.%s:%s' % (t, m.get('name', '?'), fr.get('lineNumber', '?')))
    return out, st.get('truncated')
def cname(v):
    oc = v.get('objectClass') or {}
    return oc.get('name', json.dumps(oc)) if isinstance(oc, dict) else str(oc)
n_all = 0; blocks = []; big = []
for e in evs:
    if e.get('type') != 'jdk.ObjectAllocationOutsideTLAB':
        continue
    n_all += 1
    v = e['values']; size = int(v.get('allocationSize', 0)); cn = cname(v); fr, trunc = frames(v)
    isblock = ('hdfs' in cn and 'protocol' in cn and 'Block' in cn and '[' in cn and 'BlockInfo' not in cn)
    viaread = any('AddCloseOp' in f and '.readBlocks:' in f for f in fr)
    if isblock and viaread:
        blocks.append((size, cn, fr[:12]))
    if size >= (1 << 20):
        big.append((size, cn, fr[0] if fr else '-'))
print('JFR outsideTLABEvents=%d blockArrFromReadBlocks=%d bigEvents(>=1MiB)=%d' % (n_all, len(blocks), len(big)))
for s, cn, fr in blocks:
    print('BLOCKARR size=%d class=%s' % (s, cn))
for s, cn, f0 in big:
    print('BIG size=%d class=%s top=%s' % (s, cn, f0))
if blocks:
    print('SAMPLESTACK ' + ' <- '.join(blocks[0][2]))

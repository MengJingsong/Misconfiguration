#!/usr/bin/env python3
# B9: offline class histogram of a HotSpot HPROF dump (replaces jhat's /histo/ for large object counts). Counts every
# INSTANCE / OBJ ARRAY / PRIM ARRAY record by class; shallow sizes estimated for a 64-bit JVM with compressed oops
# (instance: 12-B header + fields of the class chain, refs 4 B, aligned to 8; arrays: 16-B header + elements, refs 4 B,
# aligned to 8). Also a histogram of byte[] lengths (top 20 by total bytes) and the count of byte[] of given lengths.
# Usage: hprof-histo.py <dump.hprof> [top=40]
import struct, sys, collections
path = sys.argv[1]; TOP = int(sys.argv[2]) if len(sys.argv) > 2 else 40
f = open(path, 'rb', buffering=1 << 24)
while f.read(1) != b'\0': pass
IDS = struct.unpack('>I', f.read(4))[0]; f.read(8)
TS = {2: IDS, 4: 1, 5: 2, 6: 4, 7: 8, 8: 1, 9: 2, 10: 4, 11: 8}
CS = {2: 4, 4: 1, 5: 2, 6: 4, 7: 8, 8: 1, 9: 2, 10: 4, 11: 8}   # compressed-oops sizes
PRIM = {4: 'boolean[]', 5: 'char[]', 6: 'float[]', 7: 'double[]', 8: 'byte[]', 9: 'short[]', 10: 'int[]', 11: 'long[]'}
strings, cname, csuper, cfields = {}, {}, {}, {}
cnt = collections.Counter(); byt = collections.Counter(); blen = collections.Counter()
al = lambda x: (x + 7) & ~7
rid = lambda b, o: int.from_bytes(b[o:o + IDS], 'big')

def heap(buf):
    o = 0; n = len(buf)
    while o < n:
        t = buf[o]; o += 1
        if t == 0x21:
            cid = rid(buf, o + IDS + 4); nb = struct.unpack('>I', buf[o + 2 * IDS + 4:o + 2 * IDS + 8])[0]
            cnt[('I', cid)] += 1; o += 2 * IDS + 8 + nb
        elif t == 0x22:
            nel = struct.unpack('>I', buf[o + IDS + 4:o + IDS + 8])[0]; ec = rid(buf, o + IDS + 8)
            k = ('A', ec); cnt[k] += 1; byt[k] += al(16 + 4 * nel); o += 2 * IDS + 8 + nel * IDS
        elif t == 0x23:
            nel, ty = struct.unpack('>IB', buf[o + IDS + 4:o + IDS + 9])
            k = ('P', ty); cnt[k] += 1; sz = al(16 + nel * TS[ty]); byt[k] += sz
            if ty == 8: blen[nel] += 1
            o += IDS + 9 + nel * TS[ty]
        elif t == 0x20:
            cid = rid(buf, o); sup = rid(buf, o + IDS + 4); csuper[cid] = sup
            o += 7 * IDS + 4 + 4
            cp = struct.unpack('>H', buf[o:o + 2])[0]; o += 2
            for _ in range(cp): ty = buf[o + 2]; o += 3 + TS[ty]
            sc = struct.unpack('>H', buf[o:o + 2])[0]; o += 2
            for _ in range(sc): ty = buf[o + IDS]; o += IDS + 1 + TS[ty]
            fc = struct.unpack('>H', buf[o:o + 2])[0]; o += 2
            s = 0
            for _ in range(fc): s += CS[buf[o + IDS]]; o += IDS + 1
            cfields[cid] = s
        elif t in (0xFF, 0x05, 0x07): o += IDS
        elif t == 0x01: o += 2 * IDS
        elif t in (0x02, 0x03, 0x08): o += IDS + 8
        elif t in (0x04, 0x06): o += IDS + 4
        else: raise SystemExit('unknown subrecord 0x%x at %d' % (t, o))

while True:
    h = f.read(9)
    if len(h) < 9: break
    tag, _, ln = struct.unpack('>BII', h)
    if tag == 0x01:
        b = f.read(ln); strings[rid(b, 0)] = b[IDS:].decode('utf-8', 'replace')
    elif tag == 0x02:
        b = f.read(ln); cname[rid(b, 4)] = rid(b, 8 + IDS)
    elif tag in (0x0C, 0x1C):
        heap(f.read(ln))
    else:
        f.seek(ln, 1)

def name(cid): return strings.get(cname.get(cid), '0x%x' % cid).replace('/', '.')
def isize(cid):
    s = 0; c = cid
    while c and c in cfields: s += cfields[c]; c = csuper.get(c)
    return al(12 + s)
rows = []
for k, c in cnt.items():
    if k[0] == 'I': rows.append((c * isize(k[1]), c, name(k[1])))
    elif k[0] == 'A': rows.append((byt[k], c, name(k[1])))
    else: rows.append((byt[k], c, PRIM[k[1]]))
rows.sort(reverse=True)
tot = sum(r[0] for r in rows)
print('dump %s ids %d; classes %d; objects %d; estimated shallow total %d B (%.1f MiB)' % (path, IDS, len(rows), sum(cnt.values()), tot, tot / 2**20))
print('%14s %12s  %s' % ('bytes', 'count', 'class'))
for r in rows[:TOP]: print('%14d %12d  %s' % r)
print('--- byte[] lengths, top 20 by total bytes (length count total_shallow_B)')
for l, c in sorted(blen.items(), key=lambda x: -x[1] * al(16 + x[0]))[:20]: print(l, c, c * al(16 + l))

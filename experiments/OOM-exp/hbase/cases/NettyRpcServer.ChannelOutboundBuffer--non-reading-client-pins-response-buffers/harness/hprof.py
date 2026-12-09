#!/usr/bin/env python3
"""Small HPROF reader (U5 stage 2, §2.5 D-oom). Usage: hprof.py <dump.hprof> [top]
Prints: object totals; class histogram (approximate in-heap shallow size, compressed oops: 12-byte object header,
16-byte array header, 4-byte references, 8-byte alignment); byte[] length histogram (top lengths); counts of the U5
holder classes; every thread's name and top stack frames (ROOT THREAD OBJECT -> STACK TRACE), and the threads whose
frames are in an allocation path (ByteBuffAllocator, Netty allocation, OutOfMemory)."""
import mmap, struct, sys, collections
path = sys.argv[1]; TOP = int(sys.argv[2]) if len(sys.argv) > 2 else 30
f = open(path, 'rb'); m = mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ)
end0 = m.find(b'\0'); IDS = struct.unpack_from('>I', m, end0 + 1)[0]; pos = end0 + 1 + 4 + 8
assert IDS == 8, IDS
U4 = struct.Struct('>I').unpack_from; I4 = struct.Struct('>i').unpack_from; ID = struct.Struct('>Q').unpack_from
U2 = struct.Struct('>H').unpack_from
TS = {2: 8, 4: 1, 5: 2, 6: 4, 7: 8, 8: 1, 9: 2, 10: 4, 11: 8}   # hprof sizes (object = id size 8)
HS = {2: 4, 4: 1, 5: 2, 6: 4, 7: 8, 8: 1, 9: 2, 10: 4, 11: 8}   # in-heap sizes (compressed oops)
PRIM = {4: 'boolean[]', 5: 'char[]', 6: 'float[]', 7: 'double[]', 8: 'byte[]', 9: 'short[]', 10: 'int[]', 11: 'long[]'}
def al(x): return (x + 7) & ~7
strings = {}; cls_name = {}; cls_serial_name = {}; frames = {}; traces = {}
cls_super = {}; cls_fields = {}; cls_isize = {}
thread_roots = {}   # obj id -> (thread serial, trace serial)
cnt = collections.Counter(); size = collections.Counter(); blen = collections.Counter()
thread_inst = {}     # thread obj id -> field bytes
size_m = len(m)
while pos < size_m:
    tag = m[pos]; ln = U4(m, pos + 5)[0]; b = pos + 9; e = b + ln
    if tag == 0x01:
        strings[ID(m, b)[0]] = m[b + 8:e].decode('utf-8', 'replace')
    elif tag == 0x02:
        ser, cid, _, nid = struct.unpack_from('>IQIQ', m, b); cls_name[cid] = nid; cls_serial_name[ser] = nid
    elif tag == 0x04:
        fid, mn, sg, sf, cser, line = struct.unpack_from('>QQQQIi', m, b); frames[fid] = (mn, sf, cser, line)
    elif tag == 0x05:
        ser, tser, nf = struct.unpack_from('>III', m, b); traces[ser] = (tser, [ID(m, b + 12 + 8 * i)[0] for i in range(nf)])
    elif tag in (0x0C, 0x1C):
        p = b
        while p < e:
            st = m[p]; p += 1
            if st == 0x21:
                oid, _, cid, nb = struct.unpack_from('>QIQI', m, p); p += 24
                cnt[cid] += 1; size[cid] += 0  # sized after class info is known
                if oid in thread_roots: thread_inst[oid] = (cid, bytes(m[p:p + nb]))
                p += nb
            elif st == 0x23:
                oid, _, n, t = struct.unpack_from('>QIIB', m, p); p += 17
                key = ('P', t); cnt[key] += 1; size[key] += al(16 + n * HS[t])
                if t == 8: blen[n] += 1
                p += n * TS[t]
            elif st == 0x22:
                oid, _, n, acid = struct.unpack_from('>QIIQ', m, p); p += 24
                key = ('A', acid); cnt[key] += 1; size[key] += al(16 + 4 * n); p += 8 * n
            elif st == 0x20:
                cid = ID(m, p)[0]; sup = ID(m, p + 12)[0]; isz = U4(m, p + 60)[0]; q = p + 64
                ncp = U2(m, q)[0]; q += 2
                for _ in range(ncp): t = m[q + 2]; q += 3 + TS[t]
                ns = U2(m, q)[0]; q += 2
                for _ in range(ns): t = m[q + 8]; q += 9 + TS[t]
                nf = U2(m, q)[0]; q += 2; fl = []
                for _ in range(nf): fl.append((ID(m, q)[0], m[q + 8])); q += 9
                cls_super[cid] = sup; cls_fields[cid] = fl; cls_isize[cid] = isz; p = q
            elif st == 0x08:
                oid, tser, sser = struct.unpack_from('>QII', m, p); thread_roots[oid] = (tser, sser); p += 16
            elif st == 0xFF or st == 0x05 or st == 0x07: p += 8
            elif st == 0x01: p += 16
            elif st in (0x02, 0x03): p += 16
            elif st in (0x04, 0x06): p += 12
            else: raise SystemExit('unknown subtag 0x%x at %d' % (st, p - 1))
    pos = e
def cname(cid): return strings.get(cls_name.get(cid), '?%x' % cid).replace('/', '.')
def heap_isize(cid):
    s = 12; c = cid
    while c in cls_fields:
        s += sum(HS[t] for _, t in cls_fields[c]); c = cls_super.get(c, 0)
    return al(s)
hist = []
for k, c in cnt.items():
    if isinstance(k, tuple):
        nm = PRIM[k[1]] if k[0] == 'P' else cname(k[1]); sz = size[k]
    else:
        nm = cname(k); sz = c * heap_isize(k)
    hist.append((sz, c, nm))
hist.sort(reverse=True)
tot = sum(h[0] for h in hist); tobj = sum(h[1] for h in hist)
print('file %s  id size %d  objects %d  approx shallow bytes %d (%.1f MiB)' % (path, IDS, tobj, tot, tot / 2**20))
print('--- class histogram (top %d by bytes): bytes  count  class' % TOP)
for sz, c, nm in hist[:TOP]: print('%14d %10d  %s' % (sz, c, nm))
print('--- byte[] lengths (top 12 by count): length count bytes')
for ln, c in blen.most_common(12): print('%10d %10d %14d' % (ln, c, c * al(16 + ln)))
b66 = blen.get(66560, 0)
print('byte[66560]: %d arrays, %d bytes (%.1f%% of approx shallow total)' % (b66, b66 * al(16 + 66560), 100.0 * b66 * al(16 + 66560) / tot))
want = ['org.apache.hadoop.hbase.ipc.NettyServerCall', 'org.apache.hadoop.hbase.ipc.BufferChain',
        'org.apache.hadoop.hbase.io.ByteBufferListOutputStream', 'java.nio.HeapByteBuffer', 'java.nio.DirectByteBuffer',
        'org.apache.hbase.thirdparty.io.netty.channel.ChannelOutboundBuffer$Entry',
        'org.apache.hbase.thirdparty.io.netty.buffer.PooledUnsafeDirectByteBuf',
        'org.apache.hadoop.hbase.ipc.NettyServerRpcConnection', 'org.apache.hadoop.hbase.ipc.RpcServer$CallCleanup']
byname = {nm: (sz, c) for sz, c, nm in hist}
print('--- holder classes: count bytes')
for w in want: print('%-75s %10d %14d' % (w, byname.get(w, (0, 0))[1], byname.get(w, (0, 0))[0]))
# thread names (JDK 8: Thread.name is char[]): pass 2 reads the thread objects, pass 3 their name arrays
def cn(c): return cname(c).replace('/', '.')
def field_offset(cid, fname):
    off = 0; c = cid
    while c in cls_fields:
        for nid, t in cls_fields[c]:
            if cn(c) == 'java.lang.Thread' and strings.get(nid) == fname: return off, t
            off += TS[t]
        c = cls_super.get(c, 0)
    return None, None
def scan(on_inst, on_prim):
    pos = end0 + 1 + 4 + 8
    while pos < size_m:
        tag = m[pos]; ln = U4(m, pos + 5)[0]; b = pos + 9; e = b + ln
        if tag in (0x0C, 0x1C):
            p = b
            while p < e:
                st = m[p]; p += 1
                if st == 0x21:
                    oid = ID(m, p)[0]; nb = U4(m, p + 20)[0]
                    if on_inst: on_inst(oid, ID(m, p + 12)[0], p + 24, nb)
                    p += 24 + nb
                elif st == 0x23:
                    oid, _, n, t = struct.unpack_from('>QIIB', m, p)
                    if on_prim: on_prim(oid, t, p + 17, n)
                    p += 17 + n * TS[t]
                elif st == 0x22: n = U4(m, p + 12)[0]; p += 24 + 8 * n
                elif st == 0x20:
                    q = p + 64; ncp = U2(m, q)[0]; q += 2
                    for _ in range(ncp): t = m[q + 2]; q += 3 + TS[t]
                    ns = U2(m, q)[0]; q += 2
                    for _ in range(ns): t = m[q + 8]; q += 9 + TS[t]
                    nf = U2(m, q)[0]; q += 2 + 9 * nf; p = q
                elif st == 0x08: p += 16
                elif st == 0xFF or st == 0x05 or st == 0x07: p += 8
                elif st in (0x01, 0x02, 0x03): p += 16
                elif st in (0x04, 0x06): p += 12
                else: raise SystemExit('unknown subtag 0x%x' % st)
        pos = e
if not thread_inst:
    def oi(oid, cid, off, nb):
        if oid in thread_roots: thread_inst[oid] = (cid, bytes(m[off:off + nb]))
    scan(oi, None)
name_ids = {}
for oid, (cid, data) in thread_inst.items():
    off, t = field_offset(cid, 'name')
    if off is not None and t == 2: name_ids[ID(data, off)[0]] = oid
names = {}
def foff(cid, owner, fname):
    off = 0; c = cid
    while c in cls_fields:
        for nid, t in cls_fields[c]:
            if cn(c) == owner and strings.get(nid) == fname: return off, t
            off += TS[t]
        c = cls_super.get(c, 0)
    return None, None
val_ids = {}
def oi2(oid, cid, off, nb):   # Thread.name may be a String (8u) -> its char[] value
    if oid in name_ids and cn(cid) == 'java.lang.String':
        o2, t2 = foff(cid, 'java.lang.String', 'value')
        if o2 is not None: val_ids[ID(m, off + o2)[0]] = name_ids[oid]
def op(oid, t, off, n):
    if t == 5 and oid in name_ids: names[name_ids[oid]] = m[off:off + 2 * n].decode('utf-16-be', 'replace')
scan(oi2, op)
if val_ids:
    def op2(oid, t, off, n):
        if t == 5 and oid in val_ids: names[val_ids[oid]] = m[off:off + 2 * n].decode('utf-16-be', 'replace')
    scan(None, op2)
def fr(fid):
    mn, sf, cser, line = frames[fid]
    return '%s.%s(%s:%d)' % (strings.get(cls_serial_name.get(cser), '?'), strings.get(mn, '?'), strings.get(sf, '?'), line)
KEYS = ('ByteBuffAllocator', 'allocate', 'OutOfMemory', 'newDirectBuffer', 'PoolArena', 'ByteBufferListOutputStream')
print('--- threads (%d); allocation-path threads first, top 14 frames' % len(thread_roots))
rows = []
for oid, (tser, sser) in thread_roots.items():
    st = traces.get(sser, (0, []))[1]; fs = [fr(x) for x in st if x in frames]
    hot = any(any(k in s for k in KEYS) for s in fs[:6])
    rows.append((0 if hot else 1, names.get(oid, '?'), fs))
rows.sort(key=lambda r: (r[0], r[1]))
for hot, nm, fs in rows:
    if hot == 0 or nm.startswith('RpcServer') or 'EventLoop' in nm:
        print('[%s] "%s" frames=%d' % ('ALLOC' if hot == 0 else '-', nm, len(fs)))
        for s in fs[:14 if hot == 0 else 3]: print('      at ' + s)
print('--- thread name counts:', collections.Counter(n.split('-')[0].split('.')[0] for _, n, _ in rows).most_common(15))

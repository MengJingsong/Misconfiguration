#!/usr/bin/env python3
# V2 hprof analysis (stage 2). usage: v2hprof.py <file.hprof>
# Pass 1: names, class layouts, roots, threads, stack traces; per-class instance counts; byte[] buckets
#   (len 12,582,912 / 1,048,576 / 1,024 / other >= 8 MiB) and the ids of the 12 MiB arrays (the cell values).
# Pass 2: objects referencing a 12 MiB array (holders, normally ArrayCell/BufferCell); objects referencing those.
# Then a reverse chain, one level per pass, up to a Java-frame root (ROOT_JAVA_FRAME) or a thread object, giving the
# retaining thread, its name and its stack trace (the frames in the dump), and per level the class histogram.
import struct, sys, collections
FN = sys.argv[1]
MAXLEVEL = int(sys.argv[2]) if len(sys.argv) > 2 else 7
V12 = 12582912

def records(f, idsz, want_heap):
    """yield (tag, bytes) for top-level records; heap segments yielded whole."""
    f.seek(0)
    while f.read(1) != b'\0': pass
    f.read(12)
    while True:
        h = f.read(9)
        if len(h) < 9: return
        tag = h[0]; ln = struct.unpack('>I', h[5:9])[0]
        if tag in (0x0C, 0x1C) and not want_heap:
            f.seek(ln, 1); continue
        yield tag, f.read(ln)

f = open(FN, 'rb')
while f.read(1) != b'\0': pass
idsz = struct.unpack('>I', f.read(4))[0]
assert idsz in (4, 8)
IDF = '>Q' if idsz == 8 else '>I'
def rid(b, i): return int.from_bytes(b[i:i + idsz], 'big')
TSZ = {2: idsz, 4: 1, 5: 2, 6: 4, 7: 8, 8: 1, 9: 2, 10: 4, 11: 8}

strings = {}; cls_name = {}; cls_serial_to_id = {}; frames = {}; traces = {}
layout = {}   # class id -> (super id, [(type) ...] own instance fields)
thread_obj = {}  # thread obj id -> (thread serial, trace serial)
frame_roots = collections.defaultdict(list)  # obj id -> [(thread serial, depth)]
other_roots = {}

def walk(buf, on_inst=None, on_oarr=None, on_parr=None, on_cls=None, on_root=None):
    i = 0; n = len(buf)
    while i < n:
        t = buf[i]; i += 1
        if t == 0xFF: on_root and on_root(t, rid(buf, i), None, None); i += idsz
        elif t == 0x01: on_root and on_root(t, rid(buf, i), None, None); i += 2 * idsz
        elif t in (0x02, 0x03):
            on_root and on_root(t, rid(buf, i), struct.unpack_from('>I', buf, i + idsz)[0], struct.unpack_from('>i', buf, i + idsz + 4)[0]); i += idsz + 8
        elif t == 0x04: on_root and on_root(t, rid(buf, i), struct.unpack_from('>I', buf, i + idsz)[0], None); i += idsz + 4
        elif t in (0x05, 0x07): on_root and on_root(t, rid(buf, i), None, None); i += idsz
        elif t == 0x06: on_root and on_root(t, rid(buf, i), struct.unpack_from('>I', buf, i + idsz)[0], None); i += idsz + 4
        elif t == 0x08:
            on_root and on_root(t, rid(buf, i), struct.unpack_from('>I', buf, i + idsz)[0], struct.unpack_from('>I', buf, i + idsz + 4)[0]); i += idsz + 8
        elif t == 0x20:
            s = i; cid = rid(buf, i); i += idsz + 4; sup = rid(buf, i); i += 6 * idsz + 4
            ncp = struct.unpack_from('>H', buf, i)[0]; i += 2
            for _ in range(ncp):
                ty = buf[i + 2]; i += 3 + TSZ[ty]
            nst = struct.unpack_from('>H', buf, i)[0]; i += 2
            for _ in range(nst):
                ty = buf[i + idsz]; i += idsz + 1 + TSZ[ty]
            nf = struct.unpack_from('>H', buf, i)[0]; i += 2
            fl = []
            for _ in range(nf):
                fl.append((rid(buf, i), buf[i + idsz])); i += idsz + 1
            on_cls and on_cls(cid, sup, fl)
        elif t == 0x21:
            oid = rid(buf, i); cid = rid(buf, i + idsz + 4); ln = struct.unpack_from('>I', buf, i + 2 * idsz + 4)[0]
            d0 = i + 2 * idsz + 8
            on_inst and on_inst(oid, cid, buf, d0, ln)
            i = d0 + ln
        elif t == 0x22:
            oid = rid(buf, i); ne = struct.unpack_from('>I', buf, i + idsz + 4)[0]; cid = rid(buf, i + idsz + 8)
            d0 = i + 2 * idsz + 8
            on_oarr and on_oarr(oid, cid, buf, d0, ne)
            i = d0 + ne * idsz
        elif t == 0x23:
            oid = rid(buf, i); ne = struct.unpack_from('>I', buf, i + idsz + 4)[0]; ty = buf[i + idsz + 8]
            d0 = i + idsz + 9
            on_parr and on_parr(oid, ty, ne, buf, d0)
            i = d0 + ne * TSZ[ty]
        else:
            raise SystemExit('bad sub-tag %x at %d' % (t, i))

# ---- pass 1
cnt = collections.Counter(); shallow = collections.Counter()
bb = collections.Counter(); bbb = collections.Counter(); v12 = set(); inst_cls = {}
def p1_cls(cid, sup, fl): layout[cid] = (sup, fl)
def p1_inst(oid, cid, buf, d0, ln): cnt[cid] += 1; shallow[cid] += ln + 16
def p1_oarr(oid, cid, buf, d0, ne): cnt[('oarr', cid)] += 1; shallow[('oarr', cid)] += ne * 4 + 16
def p1_parr(oid, ty, ne, buf, d0):
    if ty != 8: return
    if ne == V12: k = '12MiB'; v12.add(oid)
    elif ne == 1048576: k = '1MiB'
    elif ne == 1024: k = '1KiB'
    elif ne >= 8 << 20: k = 'other>=8MiB'
    else: k = 'other'
    bb[k] += 1; bbb[k] += ne
def p1_root(t, oid, a, b):
    if t == 0x03: frame_roots[oid].append((a, b))
    elif t == 0x08: thread_obj[oid] = (a, b)
    else: other_roots.setdefault(oid, t)
for tag, b in records(f, idsz, True):
    if tag == 0x01: strings[rid(b, 0)] = b[idsz:].decode('utf-8', 'replace')
    elif tag == 0x04:
        fid = rid(b, 0); m = rid(b, idsz); src = rid(b, 3 * idsz); cser = struct.unpack_from('>I', b, 4 * idsz)[0]
        line = struct.unpack_from('>i', b, 4 * idsz + 4)[0]; frames[fid] = (m, cser, line)
    elif tag == 0x05:
        ser, tser, nf = struct.unpack_from('>III', b, 0); traces[ser] = (tser, [rid(b, 12 + k * idsz) for k in range(nf)])
    elif tag in (0x0C, 0x1C): walk(b, p1_inst, p1_oarr, p1_parr, p1_cls, p1_root)
# class names: LOAD_CLASS = serial(4) class id(idsz) stack serial(4) name id(idsz)
for tag, b in records(f, idsz, False):
    if tag == 0x02:
        ser = struct.unpack_from('>I', b, 0)[0]; cid = rid(b, 4); nid = rid(b, 8 + idsz)
        cls_name[cid] = strings.get(nid, '?').replace('/', '.'); cls_serial_to_id[ser] = cid
def cn(k):
    if isinstance(k, tuple): return cls_name.get(k[1], '?') + '(array)'
    return cls_name.get(k, '?')

# object-field offsets per class (own fields first, then super's)
offs_cache = {}
def offsets(cid):
    if cid in offs_cache: return offs_cache[cid]
    res = []; pos = 0; c = cid
    while c and c in layout:
        sup, fl = layout[c]
        for nid, ty in fl:
            if ty == 2: res.append((pos, strings.get(nid, '?')))
            pos += TSZ[ty]
        c = sup
    offs_cache[cid] = res; return res

print('== hprof', FN, 'idsize', idsz)
print('== byte[] buckets (count, total MiB)')
for k in ('12MiB', '1MiB', '1KiB', 'other>=8MiB', 'other'):
    print('  %-12s %8d %10.1f' % (k, bb[k], bbb[k] / 1048576))
print('== top classes by shallow bytes')
for k, v in shallow.most_common(12): print('  %-70s %9d %10.1f MiB' % (cn(k), cnt[k], v / 1048576))
want = ('org.apache.cassandra.db.rows.BTreeRow', 'org.apache.cassandra.db.rows.ArrayCell', 'org.apache.cassandra.db.rows.BufferCell',
        'org.apache.cassandra.utils.btree.BTree$Builder', 'org.apache.cassandra.db.partitions.PartitionUpdate',
        'org.apache.cassandra.db.Mutation', 'org.apache.cassandra.db.partitions.BTreePartitionData',
        'org.apache.cassandra.utils.MerkleTree', 'org.apache.cassandra.utils.MerkleTrees',
        'org.apache.cassandra.db.rows.ThrottledUnfilteredIterator', 'org.apache.cassandra.db.streaming.CassandraStreamReceiver')
print('== instances of named classes')
byname = collections.Counter()
for k, v in cnt.items():
    if not isinstance(k, tuple): byname[cn(k)] += v
for w in want: print('  %-70s %d' % (w, byname.get(w, 0)))
for k, v in byname.items():
    if k.startswith('org.apache.cassandra.utils.MerkleTree') and k not in want: print('  %-70s %d' % (k, v))

# thread names: Thread.name (String) -> String.value (byte[])
tname_str = {}
str_val = {}
thread_ids = set(thread_obj)
str_cid = [c for c, n in cls_name.items() if n == 'java.lang.String']
def p_thr(oid, cid, buf, d0, ln):
    if oid in thread_ids:
        for o, nm in offsets(cid):
            if nm == 'name': tname_str[oid] = rid(buf, d0 + o)
for tag, b in records(f, idsz, True):
    if tag in (0x0C, 0x1C): walk(b, on_inst=p_thr)
want_str = set(tname_str.values())
def p_str(oid, cid, buf, d0, ln):
    if oid in want_str:
        for o, nm in offsets(cid):
            if nm == 'value': str_val[oid] = rid(buf, d0 + o)
for tag, b in records(f, idsz, True):
    if tag in (0x0C, 0x1C): walk(b, on_inst=p_str)
want_val = set(str_val.values()); val_txt = {}
def p_val(oid, ty, ne, buf, d0):
    if oid in want_val: val_txt[oid] = bytes(buf[d0:d0 + ne * TSZ[ty]]).decode('latin-1').replace('\0', '')
for tag, b in records(f, idsz, True):
    if tag in (0x0C, 0x1C): walk(b, on_parr=p_val)
tser_name = {}
for toid, (tser, trser) in thread_obj.items():
    tser_name[tser] = val_txt.get(str_val.get(tname_str.get(toid)), '?')

# reverse chain from the 12 MiB arrays
level = v12; seen = set(v12); parents_of = {}; printed = False
for lv in range(1, MAXLEVEL + 1):
    found = collections.defaultdict(set); fcls = {}
    def p_inst(oid, cid, buf, d0, ln):
        for o, nm in offsets(cid):
            r = rid(buf, d0 + o)
            if r in level: found[oid].add(r); fcls[oid] = cid
    def p_oarr(oid, cid, buf, d0, ne):
        for k in range(ne):
            r = rid(buf, d0 + k * idsz)
            if r in level: found[oid].add(r); fcls[oid] = ('oarr', cid)
    for tag, b in records(f, idsz, True):
        if tag in (0x0C, 0x1C): walk(b, on_inst=p_inst, on_oarr=p_oarr)
    h = collections.Counter(cn(fcls[o]) for o in found)
    nxt = set(found) - seen
    rooted = [(o, frame_roots[o]) for o in found if o in frame_roots]
    print('== level %d: %d referrers of the level-%d objects; classes: %s' % (lv, len(found), lv - 1, dict(h.most_common(6))))
    if lv == 1:
        print('   12 MiB arrays referenced by a level-1 object: %d of %d' % (len(set().union(*found.values())) if found else 0, len(v12)))
    for o, fr in rooted[:5]:
        print('   Java-frame root: %s (%s) refs %d level-%d objects; thread serial/depth %s -> %s' %
              (hex(o), cn(fcls[o]), len(found[o]), lv - 1, fr, [tser_name.get(t, '?') for t, _ in fr]))
    lvroots = [o for o in found if o in other_roots or o in thread_obj]
    for o in lvroots[:3]: print('   other root: %s (%s) type %s' % (hex(o), cn(fcls[o]), other_roots.get(o, 'thread')))
    if rooted and not printed:
        printed = True
        tsers = sorted({t for _, fr in rooted for t, _ in fr})
        for ts in tsers:
            for trs, (tser, fids) in traces.items():
                if tser == ts:
                    print('   stack of thread serial %d "%s":' % (ts, tser_name.get(ts, '?')))
                    for fid in fids[:40]:
                        m, cser, line = frames.get(fid, (0, 0, 0))
                        print('      at %s.%s:%d' % (cls_name.get(cls_serial_to_id.get(cser), '?'), strings.get(m, '?'), line))
    if not nxt: break
    seen |= nxt; level = nxt

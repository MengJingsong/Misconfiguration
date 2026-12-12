"""B40 (OC-127) V3/V5 holder count from a HotSpot heap dump (design §2.6). SKETCH written at stage 1 (2026-12-11),
not run: stage 2 tests it first on the R0 dump against `jcmd GC.class_histogram` of the same process.

Streams a JAVA PROFILE 1.0.2 file (as written by -XX:+HeapDumpOnOutOfMemoryError or jmap -dump) with mmap, keeps
memory O(classes), and prints:
  - instance counts per class (top --top by count, plus the B40 classes always),
  - object arrays: count and elements per array class, and every array with >= --big elements (length listed),
  - primitive arrays: count and bytes per type, and every array of >= --bigbytes bytes (length listed).
Sizes are counts and lengths from the dump; shallow bytes for the B40 classes are the JDK 8 compressed-oops model of
the design (§2.4): AclEntryProto 48, AclEntry 32, UnknownFieldSet 16, TreeMap 48, TreeMap$Entry 40,
UnknownFieldSet$Field 32. A dump on OOM is taken after the failed full GC, so it is close to the live set; it also
contains unreachable objects not yet collected (stated as such in the case file).
Usage: python3 -I hprof-histo.py <dump.hprof> [--top 25] [--big 1000000] [--bigbytes 67108864]"""
import mmap, struct, sys, collections

B40 = ["org.apache.hadoop.hdfs.protocol.proto.AclProtos$AclEntryProto",
       "org.apache.hadoop.fs.permission.AclEntry",
       "org.apache.hadoop.thirdparty.protobuf.UnknownFieldSet",
       "org.apache.hadoop.thirdparty.protobuf.UnknownFieldSet$Field",
       "java.util.TreeMap", "java.util.TreeMap$Entry", "java.util.ArrayList",
       "org.apache.hadoop.hdfs.protocol.proto.AclProtos$AclEntryProto$Builder",
       "org.apache.hadoop.fs.permission.AclEntry$Builder",
       "org.apache.hadoop.ipc.Server$RpcCall"]
MODEL = {B40[0]: 48, B40[1]: 32, B40[2]: 16, B40[3]: 32, B40[4]: 48, B40[5]: 40}
PRIM = {4: ("boolean", 1), 5: ("char", 2), 6: ("float", 4), 7: ("double", 8), 8: ("byte", 1),
        9: ("short", 2), 10: ("int", 4), 11: ("long", 8)}

def main():
    path = sys.argv[1]; args = sys.argv[2:]
    opt = lambda k, d: int(args[args.index(k) + 1]) if k in args else d
    top, big, bigbytes = opt("--top", 25), opt("--big", 1000000), opt("--bigbytes", 64 << 20)
    f = open(path, "rb"); m = mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ)
    p = m.find(b"\0") + 1
    ids = struct.unpack_from(">I", m, p)[0]; p += 12
    if ids not in (4, 8): sys.exit("unexpected id size %d" % ids)
    rid = (lambda o: struct.unpack_from(">Q", m, o)[0]) if ids == 8 else (lambda o: struct.unpack_from(">I", m, o)[0])
    tsz = {2: ids, 4: 1, 5: 2, 6: 4, 7: 8, 8: 1, 9: 2, 10: 4, 11: 8}
    strings, cls_name_id, names = {}, {}, {}
    inst = collections.Counter(); oarr_n = collections.Counter(); oarr_el = collections.Counter()
    parr_n = collections.Counter(); parr_b = collections.Counter(); bigs = []
    size = len(m)
    while p + 9 <= size:
        tag = m[p]; ln = struct.unpack_from(">I", m, p + 5)[0]; body = p + 9; end = body + ln
        if tag == 0x01:
            strings[rid(body)] = m[body + ids:end].decode("utf-8", "replace")
        elif tag == 0x02:
            cls_name_id[rid(body + 4)] = rid(body + 8 + ids)
        elif tag in (0x0C, 0x1C):
            q = body
            while q < end:
                st = m[q]; q += 1
                if st == 0x21:                       # INSTANCE DUMP
                    c = rid(q + ids + 4); nb = struct.unpack_from(">I", m, q + 2 * ids + 4)[0]
                    inst[c] += 1; q += 2 * ids + 8 + nb
                elif st == 0x22:                     # OBJ ARRAY DUMP
                    n = struct.unpack_from(">I", m, q + ids + 4)[0]; c = rid(q + ids + 8)
                    oarr_n[c] += 1; oarr_el[c] += n
                    if n >= big: bigs.append(("obj", c, n))
                    q += 2 * ids + 8 + n * ids
                elif st == 0x23:                     # PRIM ARRAY DUMP
                    n = struct.unpack_from(">I", m, q + ids + 4)[0]; t = m[q + ids + 8]
                    nm, es = PRIM[t]; b = (16 + n * es + 7) // 8 * 8
                    parr_n[nm] += 1; parr_b[nm] += b
                    if b >= bigbytes: bigs.append(("prim", nm, n))
                    q += ids + 9 + n * es
                elif st == 0x20:                     # CLASS DUMP
                    q += 7 * ids + 8
                    cp = struct.unpack_from(">H", m, q)[0]; q += 2
                    for _ in range(cp): ty = m[q + 2]; q += 3 + tsz[ty]
                    ns = struct.unpack_from(">H", m, q)[0]; q += 2
                    for _ in range(ns): ty = m[q + ids]; q += ids + 1 + tsz[ty]
                    nf = struct.unpack_from(">H", m, q)[0]; q += 2 + nf * (ids + 1)
                elif st == 0xFF or st == 0x05 or st == 0x07: q += ids
                elif st == 0x01: q += 2 * ids
                elif st in (0x02, 0x03, 0x08): q += ids + 8
                elif st in (0x04, 0x06): q += ids + 4
                else: sys.exit("unknown sub-record 0x%02x at %d" % (st, q - 1))
        p = end
    nm = lambda c: strings.get(cls_name_id.get(c), "?%x" % c)
    by_name = collections.Counter({nm(c): k for c, k in inst.items()})
    print("--- instances (top %d by count)" % top)
    for name, k in by_name.most_common(top): print("  %-75s %12d" % (name, k))
    print("--- B40 classes (count, model bytes)")
    for name in B40:
        k = by_name.get(name, 0); print("  %-75s %12d %15s" % (name, k, (k * MODEL[name]) if name in MODEL else "-"))
    print("--- object arrays (count, elements) by array class")
    for c, k in sorted(oarr_n.items(), key=lambda x: -oarr_el[x[0]])[:10]: print("  %-75s %12d %15d" % (nm(c), k, oarr_el[c]))
    print("--- primitive arrays (count, bytes)")
    for t in sorted(parr_b, key=lambda x: -parr_b[x]): print("  %-10s %12d %15d" % (t, parr_n[t], parr_b[t]))
    print("--- big arrays")
    for kind, c, n in sorted(bigs, key=lambda x: -x[2]): print("  %s %s length %d" % (kind, nm(c) if kind == "obj" else c, n))
    print("SUMMARY AclEntryProto=%d AclEntry=%d UnknownFieldSet=%d" % (by_name.get(B40[0], 0), by_name.get(B40[1], 0), by_name.get(B40[2], 0)))

main()

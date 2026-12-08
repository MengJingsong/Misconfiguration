#!/usr/bin/env python3
# U32 streaming HPROF counter (amendment A3): for dumps too large for jhat (UF OOM dumps, ~70 M objects).
# Counts instances of chosen classes, byte[] by length, Object[] with length >= 1000 (chunk/unknown-field list backing
# arrays) and which of those are Java-frame roots (with the thread serial). Usage: hprof-count.py <dump>
import sys, mmap, struct, collections

WATCH = {'org.apache.hadoop.thirdparty.protobuf.ByteString$LiteralByteString',
         'org.apache.hadoop.thirdparty.protobuf.UnknownFieldSet$Field',
         'org.apache.hadoop.thirdparty.protobuf.UnknownFieldSet$Field$Builder',
         'java.util.ArrayList', 'org.apache.hadoop.hdfs.server.datanode.DataXceiver'}
TS = {2: None, 4: 1, 5: 2, 6: 4, 7: 8, 8: 1, 9: 2, 10: 4, 11: 8}

def main(p):
    f = open(p, 'rb'); m = mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ)
    z = m.find(b'\0'); idsz = struct.unpack_from('>I', m, z + 1)[0]; pos = z + 1 + 4 + 8
    TS[2] = idsz
    rid = '>Q' if idsz == 8 else '>I'
    def rd(o): return struct.unpack_from(rid, m, o)[0]
    strings = {}; cls_name = {}; inst = collections.Counter(); bylen = collections.Counter()
    big_obj_arrays = {}  # id -> (length, class name)
    frame_roots = {}     # obj id -> thread serial
    n_obj = 0; total = len(m)
    while pos < total:
        tag = m[pos]; ln = struct.unpack_from('>I', m, pos + 5)[0]; body = pos + 9; end = body + ln
        if tag == 0x01:
            strings[rd(body)] = m[body + idsz:end].decode('utf-8', 'replace')
        elif tag == 0x02:
            cls_name[rd(body + 4)] = strings.get(rd(body + 8 + idsz), '?').replace('/', '.')
        elif tag in (0x0C, 0x1C):
            q = body
            while q < end:
                st = m[q]; q += 1
                if st == 0x21:
                    cid = rd(q + idsz + 4); nb = struct.unpack_from('>I', m, q + 2 * idsz + 4)[0]
                    n = cls_name.get(cid)
                    if n in WATCH: inst[n] += 1
                    q += 2 * idsz + 8 + nb; n_obj += 1
                elif st == 0x23:
                    cnt = struct.unpack_from('>I', m, q + idsz + 4)[0]; ty = m[q + idsz + 8]
                    if ty == 8: bylen[cnt] += 1
                    q += idsz + 9 + cnt * TS[ty]; n_obj += 1
                elif st == 0x22:
                    oid = rd(q); cnt = struct.unpack_from('>I', m, q + idsz + 4)[0]
                    if cnt >= 1000: big_obj_arrays[oid] = (cnt, cls_name.get(rd(q + idsz + 8), '?'))
                    q += 2 * idsz + 8 + cnt * idsz; n_obj += 1
                elif st == 0x20:
                    q += 7 * idsz + 4 + 4
                    cp = struct.unpack_from('>H', m, q)[0]; q += 2
                    for _ in range(cp):
                        ty = m[q + 2]; q += 3 + TS[ty]
                    ns = struct.unpack_from('>H', m, q)[0]; q += 2
                    for _ in range(ns):
                        ty = m[q + idsz]; q += idsz + 1 + TS[ty]
                    nf = struct.unpack_from('>H', m, q)[0]; q += 2 + nf * (idsz + 1)
                elif st == 0x03:
                    frame_roots[rd(q)] = struct.unpack_from('>I', m, q + idsz)[0]; q += idsz + 8
                elif st == 0xFF or st == 0x05 or st == 0x07: q += idsz
                elif st == 0x01: q += 2 * idsz
                elif st == 0x02 or st == 0x08: q += idsz + 8
                elif st == 0x04 or st == 0x06: q += idsz + 4
                else:
                    print('unknown subtag', hex(st), 'at', q); return
        pos = end
    print('objects', n_obj)
    for k in sorted(inst): print('instances', k, inst[k])
    print('byte[] count by length (top 8):', ', '.join('%d x %d' % (l, c) for l, c in bylen.most_common(8)))
    print('byte[4096]', bylen.get(4096, 0), 'byte[1]', bylen.get(1, 0), 'byte[] >= 1 MiB:', sum(c for l, c in bylen.items() if l >= 1048576))
    print('Object[] with length >= 1000:', len(big_obj_arrays))
    big = sorted(big_obj_arrays.items(), key=lambda kv: -kv[1][0])
    print('Object[] with length >= 100000:', sum(1 for _, (c, _n) in big if c >= 100000), 'total slots', sum(c for _, (c, _n) in big if c >= 100000))
    for oid, (cnt, cn) in [b for b in big if b[1][0] >= 100000][:60]:
        print('  %#x len %d class %s java-frame-root thread-serial %s' % (oid, cnt, cn, frame_roots.get(oid, '-')))

main(sys.argv[1])

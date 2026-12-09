#!/usr/bin/env python3
# OOM-exp hbase:B3 HPROF summary (design §2.6 "U, holder"); stdlib only, run with python3 -I.
# Usage: hprof_summary.py <file.hprof> [C]
# Prints: every primitive byte[] >= 64 MiB with its length (and whether it matches a fingerprint length
# 3C*2^i or MAX_ARRAY_SIZE), their sum, totals by record kind, and every thread whose HPROF stack trace contains
# CellBlockBuilder.decompress (thread name, frames down to ByteBufferOutputStream).
import mmap, struct, sys

MAX_ARRAY = 2**31 - 1 - 8
TYPESZ = {2: None, 4: 1, 5: 2, 6: 4, 7: 8, 8: 1, 9: 2, 10: 4, 11: 8}

def main():
    path = sys.argv[1]
    C = int(sys.argv[2]) if len(sys.argv) > 2 else None
    f = open(path, 'rb')
    m = mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ)
    end = m.find(b'\0')
    hdr = m[:end].decode()
    idsz = struct.unpack_from('>I', m, end + 1)[0]
    TYPESZ[2] = idsz
    idfmt = '>Q' if idsz == 8 else '>I'
    pos0 = end + 1 + 4 + 8
    rid = lambda p: struct.unpack_from(idfmt, m, p)[0]

    strings, classnames, frames, traces = {}, {}, {}, {}
    classobj_name = {}
    classdumps = {}  # class id -> (super id, [(name id, type)])
    thread_roots = {}  # obj id -> (thread serial, trace serial)
    big = []  # (len, id, trace serial)
    totals = {'inst_n': 0, 'inst_bytes': 0, 'objarr_n': 0, 'objarr_bytes': 0, 'primarr_n': 0, 'primarr_bytes': 0}
    segments = []

    p = pos0
    n = len(m)
    while p < n:
        tag = m[p]; ln = struct.unpack_from('>I', m, p + 5)[0]; body = p + 9
        if tag == 0x01:
            strings[rid(body)] = m[body + idsz: body + ln].decode('utf-8', 'replace')
        elif tag == 0x02:
            serial, cid = struct.unpack_from('>I', m, body)[0], rid(body + 4)
            nid = rid(body + 8 + idsz)
            classobj_name[cid] = nid
        elif tag == 0x04:
            fid = rid(body); mn = rid(body + idsz); sig = rid(body + 2 * idsz); src = rid(body + 3 * idsz)
            cser, line = struct.unpack_from('>Ii', m, body + 4 * idsz)
            frames[fid] = (mn, sig, src, cser, line)
        elif tag == 0x05:
            ser, tser, nf = struct.unpack_from('>III', m, body)
            traces[ser] = (tser, [rid(body + 12 + i * idsz) for i in range(nf)])
        elif tag in (0x0C, 0x1C):
            segments.append((body, body + ln))
        p = body + ln

    # load class serial -> name via LOAD CLASS (serial order): rebuild map serial->name
    serial_name = {}
    p = pos0
    while p < n:
        tag = m[p]; ln = struct.unpack_from('>I', m, p + 5)[0]; body = p + 9
        if tag == 0x02:
            serial = struct.unpack_from('>I', m, body)[0]
            serial_name[serial] = strings.get(rid(body + 8 + idsz), '?')
        p = body + ln

    want_inst = set(); inst_bytes = {}
    def walk(collect_inst=None, collect_char=None, out_char=None):
        for (s, e) in segments:
            q = s
            while q < e:
                st = m[q]; q += 1
                if st == 0xFF: q += idsz
                elif st == 0x01: q += 2 * idsz
                elif st == 0x02: q += idsz + 8
                elif st == 0x03: q += idsz + 8
                elif st == 0x04: q += idsz + 4
                elif st == 0x05: q += idsz
                elif st == 0x06: q += idsz + 4
                elif st == 0x07: q += idsz
                elif st == 0x08:
                    oid = rid(q); ts, tr = struct.unpack_from('>II', m, q + idsz)
                    if collect_inst is None and collect_char is None: thread_roots[oid] = (ts, tr)
                    q += idsz + 8
                elif st == 0x20:
                    cid = rid(q); q2 = q + idsz + 4; sup = rid(q2); q2 += 6 * idsz; q2 += 4
                    ncp = struct.unpack_from('>H', m, q2)[0]; q2 += 2
                    for _ in range(ncp):
                        t = m[q2 + 2]; q2 += 3 + TYPESZ[t]
                    ns = struct.unpack_from('>H', m, q2)[0]; q2 += 2
                    for _ in range(ns):
                        t = m[q2 + idsz]; q2 += idsz + 1 + TYPESZ[t]
                    nf = struct.unpack_from('>H', m, q2)[0]; q2 += 2
                    fl = []
                    for _ in range(nf):
                        fl.append((rid(q2), m[q2 + idsz])); q2 += idsz + 1
                    if collect_inst is None and collect_char is None: classdumps[cid] = (sup, fl)
                    q = q2
                elif st == 0x21:
                    oid = rid(q); nb = struct.unpack_from('>I', m, q + idsz + 4 + idsz)[0]
                    if collect_inst is not None and oid in collect_inst:
                        inst_bytes[oid] = (rid(q + idsz + 4), m[q + 2 * idsz + 8: q + 2 * idsz + 8 + nb])
                    if collect_inst is None and collect_char is None:
                        totals['inst_n'] += 1; totals['inst_bytes'] += nb
                    q += 2 * idsz + 8 + nb
                elif st == 0x22:
                    cnt = struct.unpack_from('>I', m, q + idsz + 4)[0]
                    if collect_inst is None and collect_char is None:
                        totals['objarr_n'] += 1; totals['objarr_bytes'] += cnt * idsz
                    q += idsz + 8 + idsz + cnt * idsz
                elif st == 0x23:
                    oid = rid(q); trs, cnt = struct.unpack_from('>II', m, q + idsz); t = m[q + idsz + 8]
                    nbytes = cnt * TYPESZ[t]
                    if collect_inst is None and collect_char is None:
                        totals['primarr_n'] += 1; totals['primarr_bytes'] += nbytes
                        if t == 8 and cnt >= 64 * 2**20: big.append((cnt, oid, trs))
                    if collect_char is not None and oid in collect_char and t == 5:
                        out_char[oid] = m[q + idsz + 9: q + idsz + 9 + nbytes].decode('utf-16-be', 'replace')
                    q += idsz + 9 + nbytes
                else:
                    raise SystemExit('unknown subrecord 0x%x at %d' % (st, q - 1))
    walk()
    # thread names: Thread instance field 'name' (char[] on JDK 8, String on 9+)
    walk(collect_inst=set(thread_roots))
    def fields_of(cid):
        out = []
        while cid in classdumps:
            sup, fl = classdumps[cid]; out.extend(fl); cid = sup
        return out
    name_ref = {}
    for oid, (cid, data) in inst_bytes.items():
        off = 0
        for (fn, t) in fields_of(cid):
            sz = TYPESZ[t]
            if strings.get(fn) == 'name' and t == 2:
                name_ref[oid] = struct.unpack_from(idfmt, data, off)[0]
            off += sz
    chars = {}
    walk(collect_char=set(name_ref.values()), out_char=chars)
    # name may be a String (its 'value' is the char[]) rather than a char[]
    missing = set(r for r in name_ref.values() if r not in chars)
    str_val = {}
    if missing:
        inst_bytes.clear()
        walk(collect_inst=missing)
        for oid, (cid, data) in inst_bytes.items():
            off = 0
            for (fn, t) in fields_of(cid):
                if strings.get(fn) == 'value' and t == 2:
                    str_val[oid] = struct.unpack_from(idfmt, data, off)[0]
                off += TYPESZ[t]
        chars2 = {}
        walk(collect_char=set(str_val.values()), out_char=chars2)
        for s_oid, v in str_val.items():
            if v in chars2: chars[s_oid] = chars2[v]
    tname = {oid: chars.get(ref, '?') for oid, ref in name_ref.items()}
    serial_thread = {ts: tname.get(oid, '?') for oid, (ts, tr) in thread_roots.items()}

    print('file', path, 'header', hdr, 'idsize', idsz, 'size', n)
    print('totals', totals, 'sum_bytes', totals['inst_bytes'] + totals['objarr_bytes'] + totals['primarr_bytes'])
    fp = {}
    if C:
        c = 3 * C; i = 0
        while c <= MAX_ARRAY:
            fp[c] = 'c%d' % i; c *= 2; i += 1
        fp[MAX_ARRAY] = 'MAX'
        print('fingerprints (3C*2^i, MAX):', ', '.join('%s=%d' % (v, k) for k, v in sorted(fp.items())))
    big.sort(reverse=True)
    s = 0
    print('byte[] >= 64 MiB: %d' % len(big))
    for (cnt, oid, trs) in big:
        s += cnt
        print('  byte[%d] (%.1f MiB) id=0x%x %s' % (cnt, cnt / 2**20, oid, fp.get(cnt, '')))
    print('sum byte[] >= 64 MiB: %d B (%.2f GiB); share of dumped bytes %.1f %%' % (
        s, s / 2**30, 100.0 * s / max(1, totals['inst_bytes'] + totals['objarr_bytes'] + totals['primarr_bytes'])))

    def fmt(fid):
        mn, sig, src, cser, line = frames[fid]
        return '%s.%s(%s:%d)' % (serial_name.get(cser, '?').replace('/', '.'), strings.get(mn, '?'), strings.get(src, '?'), line)
    hits = 0
    for ser, (tser, fids) in sorted(traces.items()):
        fr = [fmt(x) for x in fids if x in frames]
        if any('CellBlockBuilder.decompress' in x for x in fr):
            hits += 1
            print('THREAD "%s" (trace %d):' % (serial_thread.get(tser, '?'), ser))
            for x in fr[:14]:
                print('    at', x)
    print('threads with CellBlockBuilder.decompress on stack:', hits)
    names = sorted(v for v in serial_thread.values())
    print('thread names resolved: %d of %d; OOM-raising threads:' % (sum(1 for v in names if v != '?'), len(names)),
          [serial_thread.get(t, '?') for ser, (t, fids) in traces.items()
           if any(x in frames and 'OutOfMemoryError.<init>' in fmt(x) for x in fids)])

main()

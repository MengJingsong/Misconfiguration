#!/usr/bin/env python3
"""Streaming (mmap) HPROF scanner for hbase:B1 first-OOM dumps.

Prints: object totals (approximate shallow bytes), byte[] counts by length for the lengths of interest
(10,485,701 = merged Append cell; 10,485,700 old value; 10,485,723 KeyValue array) and the largest byte[] lengths,
every thread (name from its Thread object) whose stack contains HRegion / RpcHandler frames, with its frames, and for
the thread(s) inside reckonDeltasByStore: the ArrayList/Object[] frame roots with their size and how many distinct
byte[10,485,701] each reaches within 4 references.
Usage: hprof_scan.py <file.hprof>
"""
import collections, mmap, struct, sys

MERGED, OLD, KV = 10485701, 10485700, 10485723
TSIZE = {2: None, 4: 1, 5: 2, 6: 4, 7: 8, 8: 1, 9: 2, 10: 4, 11: 8}

f = open(sys.argv[1], "rb")
m = mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ)
hdr_end = m.find(b"\0") + 1
IDS = struct.unpack_from(">I", m, hdr_end)[0]
TSIZE[2] = IDS
idfmt = ">Q" if IDS == 8 else ">I"


def rid(o):
    return struct.unpack_from(idfmt, m, o)[0]


strings, classname_sid, frames, traces = {}, {}, {}, {}
thread_obj = {}  # thread serial -> (obj id, trace serial)
frame_roots = collections.defaultdict(list)  # thread serial -> [(obj, frame#)]
classes = {}  # class id -> (super, [(name sid, type)], instance size)
objpos = {}  # obj id -> (kind, offset)   kind: 'i' instance, 'o' objarray, 'p' primarray
blen = collections.Counter()
nobj = collections.Counter()
shallow = collections.Counter()


def align(x):
    return (x + 7) & ~7


o = hdr_end + 4 + 8
end = len(m)
while o < end:
    tag = m[o]
    ln = struct.unpack_from(">I", m, o + 5)[0]
    b = o + 9
    if tag == 0x01:
        strings[rid(b)] = m[b + IDS:b + ln].decode("utf-8", "replace")
    elif tag == 0x02:
        classname_sid[rid(b + 4)] = rid(b + 8 + IDS)
    elif tag == 0x04:
        fid = rid(b)
        meth, sig, src = rid(b + IDS), rid(b + 2 * IDS), rid(b + 3 * IDS)
        cser, line = struct.unpack_from(">Ii", m, b + 4 * IDS)
        frames[fid] = (meth, cser, line)
    elif tag == 0x05:
        ser, tser, nf = struct.unpack_from(">III", m, b)
        traces[ser] = (tser, [rid(b + 12 + i * IDS) for i in range(nf)])
    elif tag in (0x0C, 0x1C):
        p, pe = b, b + ln
        while p < pe:
            st = m[p]; p += 1
            if st == 0xFF: p += IDS
            elif st == 0x01: p += 2 * IDS
            elif st == 0x02: p += IDS + 8
            elif st == 0x03:
                obj = rid(p); ts, fn = struct.unpack_from(">Ii", m, p + IDS)
                frame_roots[ts].append((obj, fn)); p += IDS + 8
            elif st == 0x04: p += IDS + 4
            elif st == 0x05: p += IDS
            elif st == 0x06: p += IDS + 4
            elif st == 0x07: p += IDS
            elif st == 0x08:
                obj = rid(p); ts, tr = struct.unpack_from(">II", m, p + IDS)
                thread_obj[ts] = (obj, tr); p += IDS + 8
            elif st == 0x20:
                cid = rid(p); sup = rid(p + 4 + IDS)
                isz = struct.unpack_from(">I", m, p + 4 + 7 * IDS)[0]
                q = p + 4 + 7 * IDS + 4
                ncp = struct.unpack_from(">H", m, q)[0]; q += 2
                for _ in range(ncp):
                    t = m[q + 2]; q += 3 + TSIZE[t]
                nst = struct.unpack_from(">H", m, q)[0]; q += 2
                for _ in range(nst):
                    t = m[q + IDS]; q += IDS + 1 + TSIZE[t]
                ni = struct.unpack_from(">H", m, q)[0]; q += 2
                flds = []
                for _ in range(ni):
                    flds.append((rid(q), m[q + IDS])); q += IDS + 1
                classes[cid] = (sup, flds, isz)
                p = q
            elif st == 0x21:
                obj = rid(p); cid = rid(p + 4 + IDS); nb = struct.unpack_from(">I", m, p + 4 + 2 * IDS)[0]
                objpos[obj] = ("i", p)
                nobj["instance"] += 1
                shallow["instance"] += 0  # filled from class sizes below
                nobj[("cls", cid)] += 1
                p += 4 + 2 * IDS + 4 + nb
            elif st == 0x22:
                obj = rid(p); n = struct.unpack_from(">I", m, p + IDS + 4)[0]
                objpos[obj] = ("o", p)
                nobj["objarray"] += 1; shallow["objarray"] += align(16 + 4 * n)
                p += IDS + 8 + IDS + n * IDS
            elif st == 0x23:
                obj = rid(p); n = struct.unpack_from(">I", m, p + IDS + 4)[0]; t = m[p + IDS + 8]
                objpos[obj] = ("p", p)
                nobj["primarray"] += 1; shallow["primarray"] += align(16 + n * TSIZE[t])
                if t == 8:
                    blen[n] += 1
                p += IDS + 9 + n * TSIZE[t]
            else:
                raise SystemExit(f"unknown subtag {st:#x} at {p - 1}")
    o = b + ln


def cname(cid):
    return strings.get(classname_sid.get(cid), "?%x" % cid)


inst_bytes = 0
for k, v in nobj.items():
    if isinstance(k, tuple):
        inst_bytes += v * align(max(classes.get(k[1], (0, [], 16))[2], 12))
shallow["instance"] = inst_bytes
total = sum(shallow.values())
print(f"file={sys.argv[1]} idsize={IDS} objects={nobj['instance'] + nobj['objarray'] + nobj['primarray']}")
print(f"approx shallow bytes: instances={shallow['instance']:,} objarrays={shallow['objarray']:,} "
      f"primarrays={shallow['primarray']:,} total={total:,}")
for L, label in ((MERGED, "merged cell value (old+1)"), (OLD, "old value"), (KV, "KeyValue array of old value")):
    print(f"byte[{L:,}] ({label}): count={blen[L]} bytes={blen[L] * align(16 + L):,} "
          f"share={blen[L] * align(16 + L) / total:.1%}")
print("largest byte[] lengths (len: count):", ", ".join(f"{L:,}:{c}" for L, c in sorted(blen.items())[-8:]))
big = sum(c * align(16 + L) for L, c in blen.items() if L >= 1 << 20)
print(f"all byte[] >= 1 MiB: {sum(c for L, c in blen.items() if L >= 1 << 20)} arrays, {big:,} bytes ({big / total:.1%})")


def fields_of(cid):
    out = []
    while cid and cid in classes:
        sup, flds, _ = classes[cid]
        out.extend(flds)
        cid = sup
    return out


def inst_fields(obj):
    kind, p = objpos[obj]
    assert kind == "i"
    cid = rid(p + 4 + IDS)
    q = p + 4 + 2 * IDS + 4
    vals = {}
    for sid, t in fields_of(cid):
        sz = TSIZE[t]
        if t == 2:
            v = rid(q)
        elif t == 10:
            v = struct.unpack_from(">i", m, q)[0]
        else:
            v = None
        vals.setdefault(strings.get(sid, "?"), (t, v))
        q += sz
    return cid, vals


def jstring(obj):
    try:
        _, v = inst_fields(obj)
        arr = v["value"][1]
        kind, p = objpos[arr]
        n = struct.unpack_from(">I", m, p + IDS + 4)[0]; t = m[p + IDS + 8]
        data = m[p + IDS + 9:p + IDS + 9 + n * TSIZE[t]]
        return data.decode("utf-16-be" if t == 5 else "latin-1", "replace")
    except Exception as e:  # noqa: BLE001
        return f"<{type(e).__name__}>"


def thread_name(obj):
    try:
        _, v = inst_fields(obj)
        return jstring(v["name"][1])
    except Exception as e:  # noqa: BLE001
        return f"<{type(e).__name__}>"


# class serial -> name (LOAD CLASS records carry serials; rebuild)
serial_name = {}
o = hdr_end + 4 + 8
while o < end:
    tag = m[o]; ln = struct.unpack_from(">I", m, o + 5)[0]; b = o + 9
    if tag == 0x02:
        serial_name[struct.unpack_from(">I", m, b)[0]] = strings.get(rid(b + 8 + IDS), "?")
    if tag in (0x0C, 0x1C):
        pass
    o = b + ln


def fstr(fid):
    meth, cser, line = frames[fid]
    return f"{serial_name.get(cser, '?').replace('/', '.')}.{strings.get(meth, '?')}({line})"


def refs(obj):
    kind, p = objpos.get(obj, (None, None))
    if kind == "o":
        n = struct.unpack_from(">I", m, p + IDS + 4)[0]
        return [rid(p + IDS + 8 + IDS + i * IDS) for i in range(n)]
    if kind == "i":
        _, v = inst_fields(obj)
        return [x[1] for x in v.values() if x[0] == 2 and x[1]]
    return []


def merged_reach(obj, depth=4):
    seen, front, hit = {obj}, [obj], set()
    for _ in range(depth):
        nxt = []
        for x in front:
            for r in refs(x):
                if r in seen or r not in objpos:
                    continue
                seen.add(r)
                k, p = objpos[r]
                if k == "p":
                    n = struct.unpack_from(">I", m, p + IDS + 4)[0]
                    if n == MERGED and m[p + IDS + 8] == 8:
                        hit.add(r)
                else:
                    nxt.append(r)
        front = nxt
    return len(hit)


print("\n== threads with HBase region/RPC frames (name; frames top first)")
for ts, (tobj, tr) in sorted(thread_obj.items()):
    fl = traces.get(tr, (0, []))[1]
    ss = [fstr(x) for x in fl if x in frames]
    joined = " ".join(ss)
    if not any(k in joined for k in ("HRegion", "RpcHandler", "reckonDeltas", "CallRunner", "OutOfMemoryError")):
        continue
    name = thread_name(tobj)
    inside = "reckonDeltasByStore" in joined
    if "OutOfMemoryError" in joined:
        print(f"** thread serial {ts} is constructing an OutOfMemoryError (the first-OOM thread)")
    if not inside and "RpcHandler" in joined and "HRegion" not in joined and "OutOfMemoryError" not in joined:
        continue  # idle handlers: count only
    print(f"-- thread serial {ts} name={name!r} frames={len(ss)} inReckon={inside}")
    for s in ss[:40]:
        print("     " + s)
    if inside:
        print("   frame roots of this thread (ArrayList / Object[] sizes; distinct byte[10,485,701] within 4 refs):")
        for obj, fn in frame_roots.get(ts, []):
            if obj not in objpos:
                continue
            k, p = objpos[obj]
            if k == "i":
                cid, v = inst_fields(obj)
                cn = cname(cid)
                size = v.get("size", (None, None))[1]
                if cn.endswith("ArrayList") or "Result" in cn or "Pair" in cn or "Cell" in cn or "KeyValue" in cn:
                    print(f"     frame#{fn} {fstr(fl[fn]) if 0 <= fn < len(fl) else '?'} -> {cn} size={size} "
                          f"merged-reach={merged_reach(obj)}")
            elif k == "o":
                n = struct.unpack_from(">I", m, p + IDS + 4)[0]
                print(f"     frame#{fn} {fstr(fl[fn]) if 0 <= fn < len(fl) else '?'} -> Object[{n}] "
                      f"merged-reach={merged_reach(obj)}")
idle = 0
for ts, (tobj, tr) in thread_obj.items():
    j = " ".join(fstr(x) for x in traces.get(tr, (0, []))[1] if x in frames)
    if "RpcHandler" in j and "HRegion" not in j:
        idle += 1
print(f"idle RPC handler threads (no HRegion frame): {idle}; threads total: {len(thread_obj)}")

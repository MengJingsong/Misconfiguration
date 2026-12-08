"""U31 (adapted from S1 amendment A4's hprof-paths.py; changes: LocatedBlockProto unit 10,001 = one c/legal
response, and per RpcCall its connection's responseQueue size, rpcCount, channel open flag and SelectionKey referrers).
S1 amendment A4: who keeps the protobuf response trees of answered NameNode calls reachable.
A small HPROF (JAVA PROFILE 1.0.2, `jmap -dump:live`) reader: builds the object graph (strong edges only; the
`referent` of java.lang.ref.Reference is not followed), runs a breadth-first search from the GC roots, and prints for
every instance of the target classes (default: the two large NameNode response protos and Server$RpcCall):
  - the shortest strong path from a GC root, one line per hop (class, field / array index, object id),
  - every direct referrer of the target and of each hop (class.field),
  - for each response proto, the LocatedBlockProto / object count reachable from it (in units of 10,001 = one c/legal getBlockLocations),
  - DOMINANCE: whether it is still reachable when the edges `java.nio.channels.SelectionKey.attachment` are removed
    (if not, the selection keys' attachments are the only strong holders).
Usage: hprof-paths.py <dump> [--targets cls1,cls2] [--max N]
Prints one line "SUMMARY ..." first (after the analysis)."""
import mmap, struct, sys, collections

path = sys.argv[1]
TARGETS = ["org.apache.hadoop.hdfs.protocol.proto.ClientNamenodeProtocolProtos$GetBatchedListingResponseProto",
           "org.apache.hadoop.hdfs.protocol.proto.ClientNamenodeProtocolProtos$GetBlockLocationsResponseProto",
           "org.apache.hadoop.ipc.Server$RpcCall"]
MAXN = 40
for i, a in enumerate(sys.argv):
    if a == "--targets": TARGETS = sys.argv[i + 1].split(",")
    if a == "--max": MAXN = int(sys.argv[i + 1])
LBP = "org.apache.hadoop.hdfs.protocol.proto.HdfsProtos$LocatedBlockProto"
SPECIAL = {("java.lang.ref.Reference", "referent"): "weak", ("java.nio.channels.SelectionKey", "attachment"): "attach"}

f = open(path, "rb"); mm = mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ)
p = mm.find(b"\0") + 1
idsz = struct.unpack_from(">I", mm, p)[0]; p += 12
assert idsz in (4, 8)
IDF = "Q" if idsz == 8 else "I"
TSZ = {2: idsz, 4: 1, 5: 2, 6: 4, 7: 8, 8: 1, 9: 2, 10: 4, 11: 8}
strings = {}; cls_name_id = {}; classes = {}   # class id -> (super, inst size, [(name, type)], statics [(name, value)])
roots = []                                      # (obj id, kind)
objcls = {}                                     # obj id -> class id (instances) / -1 obj array / -2 prim array
offs = {}                                       # obj id -> offset of its record (for field names)
size = {}                                       # obj id -> shallow size estimate (dump bytes)
recs = []
end = len(mm)
while p < end:
    tag, _, ln = struct.unpack_from(">BII", mm, p); p += 9
    if tag == 0x01:
        strings[struct.unpack_from(">" + IDF, mm, p)[0]] = mm[p + idsz:p + ln].decode("utf-8", "replace")
    elif tag == 0x02:
        cid, nid = struct.unpack_from(">" + IDF, mm, p + 4)[0], struct.unpack_from(">" + IDF, mm, p + 8 + idsz)[0]
        cls_name_id[cid] = nid
    elif tag in (0x0C, 0x1C):
        recs.append((p, p + ln))
    p += ln
name = lambda cid: strings.get(cls_name_id.get(cid, 0), "?cls%x" % cid).replace("/", ".")
ROOTSZ = {0xFF: idsz, 0x01: 2 * idsz, 0x02: idsz + 8, 0x03: idsz + 8, 0x04: idsz + 4, 0x05: idsz, 0x06: idsz + 4,
          0x07: idsz, 0x08: idsz + 8}
ROOTN = {0xFF: "unknown", 0x01: "JNI global", 0x02: "JNI local", 0x03: "Java frame", 0x04: "native stack",
         0x05: "sticky class", 0x06: "thread block", 0x07: "monitor used", 0x08: "thread object"}
inst_recs = []
# pass 1: classes, roots, object table
for (a, b) in recs:
    q = a
    while q < b:
        st = mm[q]; q += 1
        if st in ROOTSZ:
            oid = struct.unpack_from(">" + IDF, mm, q)[0]
            extra = struct.unpack_from(">I", mm, q + idsz)[0] if st in (0x02, 0x03, 0x08) else None
            roots.append((oid, ROOTN[st], extra)); q += ROOTSZ[st]
        elif st == 0x20:
            cid = struct.unpack_from(">" + IDF, mm, q)[0]; q += idsz + 4
            sup = struct.unpack_from(">" + IDF, mm, q)[0]; q += 6 * idsz
            isz = struct.unpack_from(">I", mm, q)[0]; q += 4
            n = struct.unpack_from(">H", mm, q)[0]; q += 2
            for _ in range(n):
                t = mm[q + 2]; q += 3 + TSZ[t]
            n = struct.unpack_from(">H", mm, q)[0]; q += 2
            stat = []
            for _ in range(n):
                nid = struct.unpack_from(">" + IDF, mm, q)[0]; t = mm[q + idsz]; q += idsz + 1
                if t == 2: stat.append((strings.get(nid, "?"), struct.unpack_from(">" + IDF, mm, q)[0]))
                q += TSZ[t]
            n = struct.unpack_from(">H", mm, q)[0]; q += 2
            flds = []
            for _ in range(n):
                nid = struct.unpack_from(">" + IDF, mm, q)[0]; t = mm[q + idsz]; q += idsz + 1
                flds.append((strings.get(nid, "?"), t))
            classes[cid] = (sup, isz, flds, stat)
        elif st == 0x21:
            oid, _, cid, nb = struct.unpack_from(">" + IDF + "I" + IDF + "I", mm, q)
            q0 = q; q += 2 * idsz + 8
            objcls[oid] = cid; offs[oid] = q0; size[oid] = 16 + nb; q += nb
        elif st == 0x22:
            oid, _, n, acid = struct.unpack_from(">" + IDF + "II" + IDF, mm, q)
            objcls[oid] = -1; offs[oid] = q; size[oid] = 16 + n * 4; q += 2 * idsz + 8 + n * idsz
        elif st == 0x23:
            oid, _, n, t = struct.unpack_from(">" + IDF + "IIB", mm, q)
            objcls[oid] = -2; offs[oid] = q; size[oid] = 16 + n * TSZ[t]; q += idsz + 9 + n * TSZ[t]
        else:
            raise SystemExit("unknown sub-record 0x%x at %d" % (st, q))
# per-class layout: list of (offset, field label, special kind) for object fields (this class first, then supers)
layout = {}
def lay(cid):
    if cid in layout: return layout[cid]
    out = []; off = 0; c = cid
    while c in classes:
        sup, isz, flds, _ = classes[c]; cn = name(c)
        for (fn, t) in flds:
            if t == 2: out.append((off, cn.rsplit(".", 1)[-1] + "." + fn, SPECIAL.get((cn, fn))))
            off += TSZ[t]
        c = sup
    layout[cid] = out; return out
PFMT = {4: ">?", 5: ">H", 6: ">f", 7: ">d", 8: ">b", 9: ">h", 10: ">i", 11: ">q"}
def prim(oid, fname):
    """value of the first field named fname (any type) of an instance, searching the class chain"""
    c = objcls.get(oid)
    if c is None or c < 0: return None
    q = offs[oid] + 2 * idsz + 8; off = 0; cc = c
    while cc in classes:
        sup, isz, flds, _ = classes[cc]
        for (fn, t) in flds:
            if fn == fname:
                if t == 2: return struct.unpack_from(">" + IDF, mm, q + off)[0]
                return struct.unpack_from(PFMT[t], mm, q + off)[0]
            off += TSZ[t]
        cc = sup
    return None
def children(oid):
    """[(child, label, special)] of one object (instances: object fields; object arrays: elements)."""
    c = objcls.get(oid)
    if c is None or c == -2: return []
    q = offs[oid]
    if c == -1:
        n = struct.unpack_from(">I", mm, q + idsz + 4)[0]; q += 2 * idsz + 8
        vals = struct.unpack_from(">%d%s" % (n, IDF), mm, q)
        return [(v, "[%d]" % i, None) for i, v in enumerate(vals) if v]
    q += 2 * idsz + 8
    out = []
    for (off, lab, sp) in lay(c):
        v = struct.unpack_from(">" + IDF, mm, q + off)[0]
        if v: out.append((v, lab, sp))
    return out
def cname(oid):
    c = objcls.get(oid)
    if c is None: return "class " + name(oid) if oid in classes else "?"
    if c == -1: return "Object[]"
    if c == -2: return "prim[]"
    return name(c)
def jstring(oid):
    """value of a java.lang.String (JDK 8: char[] value)"""
    for (v, lab, sp) in children(oid):
        if lab.endswith(".value") and objcls.get(v) == -2:
            q = offs[v]; n = struct.unpack_from(">I", mm, q + idsz + 4)[0]; t = mm[q + idsz + 8]
            raw = mm[q + idsz + 9:q + idsz + 9 + n * TSZ[t]]
            return raw.decode("utf-16-be" if t == 5 else "latin-1", "replace")
    return "?"
thread_name = {}
for (oid, kind, extra) in roots:
    if kind == "thread object" and oid in objcls:
        nm = [v for (v, lab, sp) in children(oid) if lab == "Thread.name"]
        thread_name[extra] = jstring(nm[0]) if nm else "?"
by_name = collections.defaultdict(list)
for oid, c in objcls.items():
    if c >= 0: by_name[name(c)].append(oid)

# graph: forward children lists (strong, non-attachment) + attachment edges; reverse edges for the hops we print
def bfs(follow_attach):
    parent = {}
    dq = collections.deque()
    for (oid, kind, extra) in roots:
        if oid not in parent and (oid in objcls or oid in classes):
            parent[oid] = ("ROOT", kind, extra); dq.append(oid)
    for cid, (_, _, _, stat) in classes.items():   # class statics (classes treated as roots, as jhat)
        if cid not in parent: parent[cid] = ("ROOT", "class", None); dq.append(cid)
    while dq:
        o = dq.popleft()
        if o in classes and o not in objcls:
            kids = [(v, "static " + fn, None) for (fn, v) in classes[o][3] if v]
        else:
            kids = children(o)
        for (v, lab, sp) in kids:
            if sp == "weak" or (sp == "attach" and not follow_attach): continue
            if v not in parent and (v in objcls or v in classes):
                parent[v] = (o, lab); dq.append(v)
    return parent
P1 = bfs(True)
P0 = bfs(False)
# reverse edges into the objects on printed paths (one extra scan, only for the wanted set)
def referrers(wanted):
    ref = collections.defaultdict(list)
    for o in objcls:
        for (v, lab, sp) in children(o):
            if v in wanted: ref[v].append((o, lab, sp))
    return ref
def reach_count(start):
    seen = {start}; dq = collections.deque([start]); n_lbp = 0; nbytes = 0
    while dq:
        o = dq.popleft(); nbytes += size.get(o, 0)
        c = objcls.get(o)
        if c is not None and c >= 0 and name(c) == LBP: n_lbp += 1
        for (v, lab, sp) in children(o):
            if sp == "weak": continue
            if v not in seen and v in objcls: seen.add(v); dq.append(v)
    return len(seen), n_lbp, nbytes
def path_of(oid, P):
    hops = []; o = oid
    while o in P and P[o][0] != "ROOT":
        par, lab = P[o]; hops.append((par, lab, o)); o = par
    root = P.get(o)
    return root, o, list(reversed(hops))

lines = []
tot = {"targets": 0, "reachable": 0, "dominated_by_attach": 0}
targets = []
for t in TARGETS:
    for oid in by_name.get(t, [])[:MAXN]: targets.append(oid)
wanted = set(targets)
paths = {}
for oid in targets:
    root, r0, hops = path_of(oid, P1); paths[oid] = (root, r0, hops)
    wanted.update(h[0] for h in hops)
ref = referrers(wanted)
for t in TARGETS:
    objs = by_name.get(t, [])
    lines.append("== %s: %d instances (showing %d)" % (t, len(objs), min(len(objs), MAXN)))
    for oid in objs[:MAXN]:
        tot["targets"] += 1
        root, r0, hops = paths[oid]
        reach = oid in P1; reach0 = oid in P0
        if reach: tot["reachable"] += 1
        if reach and not reach0: tot["dominated_by_attach"] += 1
        extra = ""
        if "ResponseProto" in t:
            n, nl, nb = reach_count(oid)
            extra = " reachable-from-it: %d objects, %d LocatedBlockProto (%.2f x 10001), ~%.1f MB (dump bytes)" % (n, nl, nl / 10001.0, nb / 1e6)
        lines.append("-- %s @%x reachable=%s reachable_without_SelectionKey.attachment=%s%s" % (t.rsplit(".", 1)[-1], oid, reach, reach0, extra))
        if not reach: continue
        lines.append("   root: %s %s%s" % (cname(r0), root[1], "" if root[2] is None else " (thread serial %s = \"%s\")" % (root[2], thread_name.get(root[2], "?"))))
        lines.append("   %s @%x" % (cname(r0), r0))
        for (par, lab, o) in hops:
            rs = ref.get(o, [])
            rsum = collections.Counter("%s.%s%s" % (cname(x).rsplit(".", 1)[-1], l.split(".")[-1] if not l.startswith("[") else "[]", "(" + sp + ")" if sp else "") for (x, l, sp) in rs)
            lines.append("     -> .%s  %s @%x   [referrers %d: %s]" % (lab, cname(o), o, len(rs), ", ".join("%s x%d" % kv for kv in rsum.most_common(6))))
# RpcCall details: which have rv set, and which responses they hold
rc = by_name.get("org.apache.hadoop.ipc.Server$RpcCall", [])
ref_all = referrers(set(rc))
stats = collections.Counter()
lines.append("== RpcCall fields")
for ii, oid in enumerate(rc):
    kids = {lab.split(".")[-1]: v for (v, lab, sp) in children(oid)}
    rv = kids.get("rv"); msg = None
    if rv:
        mk = {lab.split(".")[-1]: v for (v, lab, sp) in children(rv)}
        msg = mk.get("message") or mk.get("theMessage")
    conn = kids.get("connection", 0); rq = prim(conn, "responseQueue") if conn else None
    rqn = prim(rq, "size") if rq else None
    rc_ = prim(conn, "rpcCount") if conn else None; rcv = prim(rc_, "value") if rc_ else None
    ch = prim(conn, "channel") if conn else None; chopen = prim(ch, "open") if ch else None
    attach_refs = sum(1 for (x, l, sp) in ref_all.get(oid, []) if sp == "attach")
    if ii < MAXN: lines.append("   RpcCall @%x rv=%s (%s) message=%s rpcResponse=%s connection=@%x responseQueue.size=%s rpcCount=%s channel.open=%s attachedBySelectionKeys=%d" % (
                 oid, "@%x" % rv if rv else "null", cname(rv) if rv else "-",
                 cname(msg) if msg else "-", "set" if kids.get("rpcResponse") else "null", conn, rqn, rcv, chopen, attach_refs))
    if msg: stats["rv_set"] += 1
    if attach_refs: stats["attached"] += 1
    if attach_refs and msg: stats["attached_rv"] += 1
    if attach_refs and msg and not kids.get("rpcResponse") and rqn == 0 and rcv == 0 and chopen: stats["attached_rv_written_idle_open"] += 1
print("SUMMARY dump %s: %d objects, %d classes, %d roots; targets %d, reachable %d, reachable ONLY through SelectionKey.attachment %d; LocatedBlockProto live %d (%.2f x 10001); RpcCall %d" % (
    path.rsplit("/", 1)[-1], len(objcls), len(classes), len(roots), tot["targets"], tot["reachable"], tot["dominated_by_attach"],
    len(by_name.get(LBP, [])), len(by_name.get(LBP, [])) / 10001.0, len(rc)))
print("RPCCALLS (all %d): rv set %d; attached to a SelectionKey %d; attached with rv set %d; attached, rv set, rpcResponse null, queue 0, rpcCount 0, channel open %d" % (
    len(rc), stats["rv_set"], stats["attached"], stats["attached_rv"], stats["attached_rv_written_idle_open"]))
print("\n".join(lines))

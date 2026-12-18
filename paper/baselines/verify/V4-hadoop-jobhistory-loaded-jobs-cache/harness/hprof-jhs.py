"""V4 heap-dump reader (HPROF 1.0.2): who holds the parsed jobs.
Builds the strong object graph (java.lang.ref.Reference.referent not followed), then prints
  - live (reachable from GC roots) objects and bytes; total objects and bytes in the dump (an OOM dump also has garbage),
  - every CompletedJob instance: reachable?, its direct referrer classes, its exclusive reachable bytes and object count
    (objects reachable from it that are not reachable from the roots once every CompletedJob is removed, and not claimed
    by an earlier CompletedJob) and the TaskInfo / CompletedTask count under it,
  - DOMINANCE: the CompletedJobs that stay reachable when every edge out of a Guava LocalCache entry is removed,
  - the share of live bytes held exclusively by the CompletedJobs, and the top classes of live bytes.
Shallow size = the dump's own bytes per record + 16 (header estimate). Usage: hprof-jhs.py <dump>"""
import mmap, struct, sys, collections

path = sys.argv[1]
TARGET = "org.apache.hadoop.mapreduce.v2.hs.CompletedJob"
COUNT = ["org.apache.hadoop.mapreduce.jobhistory.JobHistoryParser$TaskInfo", "org.apache.hadoop.mapreduce.v2.hs.CompletedTask",
         "org.apache.hadoop.mapreduce.jobhistory.JobHistoryParser$TaskAttemptInfo", "org.apache.hadoop.mapreduce.v2.hs.CompletedTaskAttempt",
         "org.apache.hadoop.mapreduce.Counters"]
f = open(path, "rb"); mm = mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ)
p = mm.find(b"\0") + 1
idsz = struct.unpack_from(">I", mm, p)[0]; p += 12
IDF = ">Q" if idsz == 8 else ">I"
TSZ = {2: idsz, 4: 1, 5: 2, 6: 4, 7: 8, 8: 1, 9: 2, 10: 4, 11: 8}
strings = {}; cname = {}; classes = {}
roots = []
idx = {}            # obj id -> index
kind = bytearray()  # 0 instance, 1 obj array, 2 prim array, 3 class
offs = []; clsof = []; size = []
def add(oid, k, off, c, sz):
    idx[oid] = len(offs); kind.append(k); offs.append(off); clsof.append(c); size.append(sz)
end = len(mm)
while p < end:
    tag = mm[p]; ln = struct.unpack_from(">I", mm, p + 5)[0]; b = p + 9; p = b + ln
    if tag == 0x01:
        sid = struct.unpack_from(IDF, mm, b)[0]; strings[sid] = mm[b + idsz:b + ln].decode("utf-8", "replace")
    elif tag == 0x02:
        cid = struct.unpack_from(IDF, mm, b + 4)[0]; nid = struct.unpack_from(IDF, mm, b + 8 + idsz)[0]
        cname[cid] = strings.get(nid, "?").replace("/", ".")
    elif tag in (0x0C, 0x1C):
        q = b
        while q < b + ln:
            st = mm[q]; q += 1
            if st == 0xFF: roots.append(struct.unpack_from(IDF, mm, q)[0]); q += idsz
            elif st == 0x01: roots.append(struct.unpack_from(IDF, mm, q)[0]); q += 2 * idsz
            elif st in (0x02, 0x03): roots.append(struct.unpack_from(IDF, mm, q)[0]); q += idsz + 8
            elif st == 0x04: roots.append(struct.unpack_from(IDF, mm, q)[0]); q += idsz + 4
            elif st in (0x05, 0x07): roots.append(struct.unpack_from(IDF, mm, q)[0]); q += idsz
            elif st == 0x06: roots.append(struct.unpack_from(IDF, mm, q)[0]); q += idsz + 4
            elif st == 0x08: roots.append(struct.unpack_from(IDF, mm, q)[0]); q += idsz + 8
            elif st == 0x20:
                cid = struct.unpack_from(IDF, mm, q)[0]; q0 = q; q += idsz + 4 + 6 * idsz + 4
                ncp = struct.unpack_from(">H", mm, q)[0]; q += 2
                for _ in range(ncp):
                    t = mm[q + 2]; q += 3 + TSZ[t]
                nst = struct.unpack_from(">H", mm, q)[0]; q += 2
                statics = []
                for _ in range(nst):
                    t = mm[q + idsz]
                    if t == 2: statics.append(struct.unpack_from(IDF, mm, q + idsz + 1)[0])
                    q += idsz + 1 + TSZ[t]
                nf = struct.unpack_from(">H", mm, q)[0]; q += 2
                fl = []
                for _ in range(nf):
                    fn = strings.get(struct.unpack_from(IDF, mm, q)[0], "?"); t = mm[q + idsz]; fl.append((fn, t)); q += idsz + 1
                sup = struct.unpack_from(IDF, mm, q0 + 4 + idsz)[0]
                classes[cid] = (sup, fl, statics)
                add(cid, 3, 0, cid, 0)
            elif st == 0x21:
                oid = struct.unpack_from(IDF, mm, q)[0]; cid = struct.unpack_from(IDF, mm, q + idsz + 4)[0]
                nb = struct.unpack_from(">I", mm, q + 2 * idsz + 4)[0]
                add(oid, 0, q + 2 * idsz + 8, cid, nb + 16); q += 2 * idsz + 8 + nb
            elif st == 0x22:
                oid = struct.unpack_from(IDF, mm, q)[0]; n = struct.unpack_from(">I", mm, q + idsz + 4)[0]
                cid = struct.unpack_from(IDF, mm, q + idsz + 8)[0]
                add(oid, 1, q + 2 * idsz + 8, (cid, n), n * idsz + 16); q += 2 * idsz + 8 + n * idsz
            elif st == 0x23:
                oid = struct.unpack_from(IDF, mm, q)[0]; n = struct.unpack_from(">I", mm, q + idsz + 4)[0]; t = mm[q + idsz + 8]
                add(oid, 2, 0, -t, n * TSZ[t] + 16); q += idsz + 9 + n * TSZ[t]
            else:
                raise SystemExit("unknown subtag %x at %d" % (st, q))
N = len(offs)
print("parsed", N, "records", file=sys.stderr)
# per-class ref field offsets (skipping Reference.referent)
layout = {}
def lay(cid):
    if cid in layout: return layout[cid]
    refs = []; o = 0; c = cid
    while c and c in classes:
        sup, fl, _ = classes[c]
        for fn, t in fl:
            if t == 2 and not (cname.get(c) == "java.lang.ref.Reference" and fn == "referent"): refs.append((o, c, fn))
            o += TSZ[t]
        c = sup
    layout[cid] = refs; return refs
U = struct.Struct(IDF)
def edges(i):
    k = kind[i]
    if k == 0:
        o = offs[i]
        for (fo, c, fn) in lay(clsof[i]):
            v = U.unpack_from(mm, o + fo)[0]
            if v:
                j = idx.get(v)
                if j is not None: yield j, (c, fn)
    elif k == 1:
        o = offs[i]; n = clsof[i][1]
        for a in range(n):
            v = U.unpack_from(mm, o + a * idsz)[0]
            if v:
                j = idx.get(v)
                if j is not None: yield j, None
    elif k == 3:
        for v in classes[clsof[i]][2]:
            j = idx.get(v)
            if j is not None: yield j, None
def cn(i):
    k = kind[i]
    if k == 0: return cname.get(clsof[i], "?")
    if k == 1: return cname.get(clsof[i][0], "?") + "[]"
    if k == 2: return {4: "boolean", 5: "char", 6: "float", 7: "double", 8: "byte", 9: "short", 10: "int", 11: "long"}[-clsof[i]] + "[]"
    return "class " + cname.get(clsof[i], "?")
tcid = [c for c, n in cname.items() if n == TARGET]
jobs = [i for i in range(N) if kind[i] == 0 and clsof[i] in tcid]
jobset = set(jobs)
def bfs(starts, mark, blockset=None, blockfrom=None):
    st = [s for s in starts if not mark[s]]
    for s in st: mark[s] = 1
    while st:
        i = st.pop()
        bf = blockfrom is not None and kind[i] == 0 and clsof[i] in blockfrom
        for j, _ in edges(i):
            if mark[j] or (blockset is not None and j in blockset) or bf: continue
            mark[j] = 1; st.append(j)
rootidx = [idx[r] for r in roots if r in idx] + [i for i in range(N) if kind[i] == 3]
live = bytearray(N); bfs(rootidx, live)
lb = sum(size[i] for i in range(N) if live[i]); lo = sum(live)
tb = sum(size); print("dump", path.split("/")[-1], "records", N, "bytes", tb)
print("live objects", lo, "live bytes", lb, "(%.1f MiB)" % (lb / 2**20))
# referrers of jobs
refby = collections.defaultdict(list)
for i in range(N):
    if not live[i] or kind[i] not in (0, 1): continue
    for j, fld in edges(i):
        if j in jobset: refby[j].append(cn(i) + ("." + fld[1] if fld else ""))
# without jobs
nojob = bytearray(N); bfs(rootidx, nojob, blockset=jobset)
claimed = bytearray(N)
cnt_cids = {n: [c for c, m in cname.items() if m == n] for n in COUNT}
tot_excl = 0
for jn, j in enumerate(jobs):
    m = bytearray(N); m[j] = 1; st = [j]; ex = 0; eo = 0; cc = collections.Counter()
    while st:
        i = st.pop()
        if not nojob[i] and not claimed[i]:
            claimed[i] = 1; ex += size[i]; eo += 1
            if kind[i] == 0:
                for nme, cids in cnt_cids.items():
                    if clsof[i] in cids: cc[nme.split(".")[-1]] += 1
        for k, _ in edges(i):
            if m[k] or nojob[k] or k in jobset: continue
            m[k] = 1; st.append(k)
    if live[j]: tot_excl += ex
    print("CompletedJob #%d live=%s excl_bytes=%d (%.1f MiB) excl_objs=%d %s referrers=%s" % (
        jn, bool(live[j]), ex, ex / 2**20, eo, dict(cc), collections.Counter(refby.get(j, [])).most_common(4)))
lc = set(c for c, n in cname.items() if ".cache.LocalCache$" in n and ("Entry" in n or "ValueReference" in n))
dom = bytearray(N); bfs(rootidx, dom, blockfrom=lc)
still = [j for j in jobs if live[j] and dom[j]]
print("DOMINANCE: live CompletedJobs %d; still reachable with LocalCache entry edges removed: %d" % (sum(1 for j in jobs if live[j]), len(still)))
print("SHARE: live bytes held exclusively by CompletedJobs %d of %d = %.1f %%" % (tot_excl, lb, 100.0 * tot_excl / max(lb, 1)))
h = collections.Counter(); hn = collections.Counter()
for i in range(N):
    if live[i]: h[cn(i)] += size[i]; hn[cn(i)] += 1
for c, b in h.most_common(12): print("  %-75s %10d %12d" % (c, hn[c], b))

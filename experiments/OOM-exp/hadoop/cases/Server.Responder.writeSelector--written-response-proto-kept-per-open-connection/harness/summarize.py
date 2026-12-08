"""U31 per-run summary (design §2.6): trees per histogram (LocatedBlockProto above base / 10,001), the attacker's answered
connections and k at the first OOM (connections whose responses were all read before the first-OOM epoch ms), in-flight
connections, response lengths and statuses, sampler counters, probe success by phase. Usage: summarize.py <run dir>"""
import json, os, re, sys, glob
R = sys.argv[1]
U = 10001
LBP = "org.apache.hadoop.hdfs.protocol.proto.HdfsProtos$LocatedBlockProto"
def histo(f):
    lbp = live = rc = conn = None
    for line in open(f, errors="replace"):
        w = line.split()
        if len(w) >= 4 and w[3] == LBP: lbp = int(w[1])
        if len(w) >= 4 and w[3] == "org.apache.hadoop.ipc.Server$RpcCall": rc = int(w[1])
        if len(w) >= 4 and w[3] == "org.apache.hadoop.ipc.Server$Connection": conn = int(w[1])
        if w and w[0] == "Total": live = int(w[2]) / 1048576
    return (lbp or 0) if live is not None else None, live, rc, conn
H = {}
for f in glob.glob(R + "/histo-*.txt"):
    tag = os.path.basename(f)[6:-4]
    try: H[tag] = histo(f) + (os.path.getmtime(f),)
    except Exception: pass
base = H.get("base", (0,))[0] or 0
print("== histograms (trees = (LBP - base LBP) / 10,001)")
for tag, (lbp, live, rc, conn, mt) in sorted(H.items(), key=lambda kv: kv[1][4]):
    if lbp is None: print("  %-12s (no data)" % tag); continue
    print("  %-12s LBP %10d trees %8.2f live %9.1f MiB RpcCall %s Connection %s" % (tag, lbp, (lbp - base) / U, live or 0, rc, conn))
toom = None
if os.path.exists(R + "/oom-first.txt"):
    m = re.search(r"epoch_ms (\d+)", open(R + "/oom-first.txt").read())
    if m: toom = int(m.group(1))
# with -XX:+HeapDumpOnOutOfMemoryError HotSpot writes the dump before it runs OnOutOfMemoryError, so the first OOM is
# onoom.sh's epoch minus the dump time printed in the .out ("Heap dump file created [N bytes in X secs]")
dumps = 0.0
for o in glob.glob(R + "/logs/*namenode*.out"):
    m = re.search(r"Heap dump file created \[(\d+) bytes in ([\d.]+) secs\]", open(o, errors="replace").read())
    if m: dumps = float(m.group(2)); print("OOM heap dump: %s bytes in %s s" % (m.group(1), m.group(2)))
print("first OOM epoch ms (onoom.sh):", toom, "-> minus the dump time:", int(toom - dumps * 1000) if toom else None)
if toom: toom = int(toom - dumps * 1000)
for af in sorted(glob.glob(R + "/cmd/*.jsonl")):
    ev = [json.loads(l, strict=False) for l in open(af) if l.startswith("{")]
    conns = [e for e in ev if e.get("ev") == "conn"]; errs = [e for e in ev if e.get("ev") == "conn_error"]
    ugis = [e for e in ev if e.get("ev") == "ugi"]
    name = os.path.basename(af)
    if ugis:
        print("== %s (StockKeep): %d UGIs, ok %d, errors %d" % (name, len(ugis), sum(1 for e in ugis if e.get("ok")), sum(1 for e in ugis if not e.get("ok"))))
        continue
    if not conns and not errs: continue
    t0 = min([e["open"] for e in conns + errs]) if conns + errs else 0
    lens = {}; st = {}
    for e in conns:
        for r in e.get("r", []):
            lens[r["len"]] = lens.get(r["len"], 0) + 1; st[r["st"]] = st.get(r["st"], 0) + 1
    print("== %s: %d connections answered (all calls read), %d errors, first open %d; response lengths %s; statuses %s; ok-all %d" % (
        name, len(conns), len(errs), t0, dict(sorted(lens.items(), key=lambda kv: -kv[1])[:4]), st, sum(1 for e in conns if e.get("ok"))))
    if conns:
        fb = sorted(e["fb"] - e["open"] for e in conns); dur = sorted(e["end"] - e["open"] for e in conns)
        print("   first byte ms p50 %d p99 %d max %d; open->end ms p50 %d max %d; last end %d (%.0f s after first open)" % (
            fb[len(fb) // 2], fb[int(len(fb) * .99)], fb[-1], dur[len(dur) // 2], dur[-1], max(e["end"] for e in conns), (max(e["end"] for e in conns) - t0) / 1000))
    if toom and name == "main.jsonl":
        k = sum(1 for e in conns if e["end"] < toom and e.get("ok"))
        kall = sum(1 for e in conns if e["end"] < toom)
        opened = sum(1 for e in conns + errs if e["open"] < toom)
        after = [e for e in conns if e["end"] >= toom]
        oomr = sum(1 for e in conns for r in e.get("r", []) if "OutOfMemory" in str(r.get("exc", "")) + str(r.get("msg", "")))
        print("   k (both responses SUCCESS and read before the first OOM) = %d (all answered before: %d); opened before the OOM %d -> in flight %d; answered after the OOM %d (OOM error responses %d); errors %d; OOM %.0f s after first open" % (
            k, kall, opened, opened - kall, len(after), oomr, len(errs), (toom - t0) / 1000))
# sampler: epoch_ms rss sent recv ops cq open dropped gbl
S = []
for l in open(R + "/sampler.log", errors="replace"):
    w = l.split()
    if len(w) >= 9 and all(x.replace(".", "").replace("E", "").replace("-", "").isdigit() for x in w[:9]):
        S.append([float(x) for x in w[:9]])
if S:
    mx = max(S, key=lambda r: r[6])
    print("== sampler: %d samples; max NumOpenConnections %d at %d; max RSS %.1f GiB; SentBytes last %.3e; NumDroppedConnections max %d; GetBlockLocations last %d" % (
        len(S), mx[6], mx[0], max(r[1] for r in S) / 1048576, S[-1][2], max(r[7] for r in S), S[-1][8]))
    if toom:
        pre = [r for r in S if r[0] <= toom]
        if pre: print("   at the first OOM: NumOpenConnections %d SentBytes %.4e GetBlockLocations %d RSS %.1f GiB" % (pre[-1][6], pre[-1][2], pre[-1][8], pre[-1][1] / 1048576))
# probe phases
P = []
for l in open(R + "/probe.log", errors="replace"):
    w = l.split()
    if len(w) >= 4 and w[0].isdigit(): P.append((int(w[0]), w[2] == "OK", int(w[3])))
def ph(a, b, lab):
    x = [p for p in P if a <= p[0] < b]
    if x:
        lat = sorted(p[2] for p in x)
        print("   probe %-22s %4d/%4d OK (%.0f %%), latency p50 %d ms p99 %d ms" % (lab, sum(p[1] for p in x), len(x), 100 * sum(p[1] for p in x) / len(x), lat[len(lat) // 2], lat[int(len(lat) * .99)]))
if P:
    print("== probe")
    am = os.path.join(R, "cmd/main.jsonl")
    ts = None
    if os.path.exists(am):
        for l in open(am):
            if "\"ev\":\"start\"" in l: ts = json.loads(l, strict=False)["t"]; break
    ts = ts or P[0][0]
    ph(0, ts, "before attacker")
    if toom: ph(ts, toom, "attacker -> first OOM"); ph(toom, 10 ** 14, "first OOM -> end")
    else: ph(ts, 10 ** 14, "attacker -> end")

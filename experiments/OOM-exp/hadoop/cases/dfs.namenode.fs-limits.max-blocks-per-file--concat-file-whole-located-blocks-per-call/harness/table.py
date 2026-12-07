"""B9 cross-run table (for §3): per run the endpoint time, first OOM thread, OOM counts, exit, endpoint/end histogram
totals and the D1 share (LocatedBlock side + protobuf side classes), base, max heap after full GC, probe recovery.
Usage: table.py <runs dir> <run>..."""
import json, os, re, sys
D1 = ["org.apache.hadoop.hdfs.protocol.LocatedBlock", "org.apache.hadoop.hdfs.protocol.DatanodeInfoWithStorage",
      "org.apache.hadoop.hdfs.protocol.ExtendedBlock", "org.apache.hadoop.security.token.Token", "org.apache.hadoop.io.Text",
      "[Lorg.apache.hadoop.hdfs.protocol.DatanodeInfoWithStorage;", "[Lorg.apache.hadoop.fs.StorageType;"]
def histo(p):
    if not os.path.exists(p): return None, {}
    tot = None; cl = {}
    for l in open(p, errors="replace"):
        m = re.match(r"\s*\d+:\s+(\d+)\s+(\d+)\s+(\S+)", l)
        if m: cl[m[3]] = (int(m[1]), int(m[2]))
        m = re.match(r"Total\s+(\d+)\s+(\d+)", l)
        if m: tot = int(m[2])
    return tot, cl
def d1(cl):
    lb = sum(cl.get(c, (0, 0))[1] for c in D1)
    pb = sum(v[1] for k, v in cl.items() if "HdfsProtos$" in k or "SecurityProtos$TokenProto" in k)
    return lb, pb, cl.get("org.apache.hadoop.hdfs.protocol.LocatedBlock", (0, 0))[0]
base = sys.argv[1]
for r in sys.argv[2:]:
    R = os.path.join(base, r); o = {"run": r}
    s = json.loads(open(R + "/summary.txt").read()) if os.path.exists(R + "/summary.txt") else {}
    log = open(R + "/run.log").read()
    o["ep_s"] = s.get("endpoint_after_s")
    nn = [f for f in os.listdir(R + "/logs") if f.endswith(".log") and "namenode" in f]
    if nn:
        L = open(R + "/logs/" + nn[0], errors="replace").read().split("\n")
        first = next((i for i, l in enumerate(L) if "OutOfMemoryError" in l), None)
        if first is not None:
            th = next((L[j] for j in range(first - 1, max(0, first - 60), -1) if re.match(r"\d{4}-\d\d-\d\d ", L[j])), "")
            m = re.search(r"(IPC Server handler \d+|Socket Reader #\d+|org\.eclipse\.jetty\S*|[A-Za-z]+Monitor\S*)", th)
            o["first_oom"] = (th[11:23] + " " + (m[1] if m else th[24:120]))
        o["oom_log"] = sum(1 for l in L if "OutOfMemoryError" in l)
        o["exit"] = any("Exiting with status" in l for l in L)
        o["read_selector"] = any("Bug in read selector" in l for l in L)
        o["diag_i1"] = sum(1 for l in L if "DIAG-I1" in l)
    o["victim"] = "exited" if "victim exited" in log else "alive"
    bt, bcl = histo(R + "/histo-base.txt"); o["B_MB"] = round(bt / 1e6, 1) if bt else None
    for h in ("endpoint", "end"):
        t, cl = histo(R + "/histo-%s.txt" % h)
        if t:
            lb, pb, nlb = d1(cl)
            # D1 by growth: classes whose instance count grew by >= 0.5 per located block (LocatedBlock side) or per
            # LocatedBlockProto (proto side) over histo-base; their byte growth over base
            nlbp = cl.get("org.apache.hadoop.hdfs.protocol.proto.HdfsProtos$LocatedBlockProto", (0, 0))[0]
            unit = min([x for x in (nlb, nlbp) if x > 0] or [1])
            grow = sum(v[1] - bcl.get(k, (0, 0))[1] for k, v in cl.items() if v[0] - bcl.get(k, (0, 0))[0] >= 0.5 * unit)
            o.setdefault(h + "_d1growth", {"MB": round(grow / 1e6), "share_of_live": round(grow / t, 2), "share_above_B": round(grow / (t - bt), 2), "LocatedBlockProto_n": nlbp})
            o[h] = {"MB": round(t / 1e6), "D1_MB": round((lb + pb) / 1e6), "D1_share_of_live_above_B": round((lb + pb) / (t - bt), 2) if bt else None,
                    "D1_share_of_live": round((lb + pb) / t, 2), "LocatedBlock_n": nlb}
    for k in ("max_after_full_MiB", "calls_by_outcome", "success_by_n", "probe_attack", "GetBlockLocations", "GetListingOps", "max_RSS_MiB"):
        if k in s: o[k] = s[k]
    # probe: first OK after the attacker stopped
    m = re.search(r"^(\d+)\.\d+ attacker stopped", log, re.M)
    if m and os.path.exists(R + "/probe.log"):
        stop = int(m[1]); pr = [l.split() for l in open(R + "/probe.log") if len(l.split()) >= 4]
        att = [p for p in pr if int(p[0]) / 1000 >= stop - 10**6 and int(p[0]) / 1000 < stop]
        nxt = [p for p in pr if int(p[0]) / 1000 + int(p[3]) / 1000 >= stop and p[2] == "OK"]
        o["probe_first_ok_after_stop_s"] = round(int(nxt[0][0]) / 1000 + int(nxt[0][3]) / 1000 - stop, 1) if nxt else None
    g = open(R + "/gcstw.txt").read() if os.path.exists(R + "/gcstw.txt") else ""
    m = re.search(r"maxSTW60s=([\d.]+)s", g); o["maxSTW60s"] = float(m[1]) if m else None
    print(json.dumps(o))

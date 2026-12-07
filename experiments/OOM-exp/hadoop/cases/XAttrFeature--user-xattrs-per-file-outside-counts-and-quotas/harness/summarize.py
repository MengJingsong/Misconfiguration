#!/usr/bin/env python3
"""C7: one JSON summary line per run folder. Usage: python3 -I summarize.py <run-dir> ..."""
import json, os, re, sys, datetime as dt, glob, collections

R_PRED = 527416


def rd(p):
    try:
        return open(p, errors="replace").read()
    except OSError:
        return ""


def gc_events(path):
    """[(epoch_s, kind, after_K, total_K, cause)] for every GC with heap totals; plus STW list."""
    ev, stw = [], []
    for l in open(path, errors="replace") if os.path.exists(path) else []:
        m = re.match(r"(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{3}[+-]\d{4})", l)
        if not m:
            continue
        t = dt.datetime.strptime(m[1], "%Y-%m-%dT%H:%M:%S.%f%z").timestamp()
        s = re.search(r"Total time for which application threads were stopped: ([\d.]+)", l)
        if s:
            stw.append((t, float(s[1])))
            continue
        g = re.search(r"\[(Full GC|GC) \(([^)]+)\).*\] (\d+)K->(\d+)K\((\d+)K\)", l)
        if g:
            ev.append((t, g[1], int(g[4]), int(g[5]), g[2]))
    return ev, stw


def max_stw(stw, win=60):
    best, j, acc = 0.0, 0, 0.0
    for i in range(len(stw)):
        while j < len(stw) and stw[j][0] < stw[i][0] + win:
            acc += stw[j][1]; j += 1
        best = max(best, acc)
        acc -= stw[i][1]
    return best


def histo(p):
    h = rd(p)
    out = {}
    t = re.search(r"Total\s+(\d+)\s+(\d+)", h)
    if t:
        out["total_B"] = int(t[2])
    for cls, key in (("[B", "B"), ("org.apache.hadoop.fs.XAttr", "XAttr"),
                     ("org.apache.hadoop.hdfs.server.namenode.XAttrFeature", "XAttrFeature"),
                     ("org.apache.hadoop.hdfs.server.namenode.INodeFile", "INodeFile"),
                     ("org.apache.hadoop.hdfs.server.namenode.INodeFileAttributes$SnapshotCopy", "SnapshotCopy")):
        m = re.search(r"\n\s*\d+:\s+(\d+)\s+(\d+)\s+" + re.escape(cls) + r"\s*\n", h)
        if m:
            out[key] = [int(m[1]), int(m[2])]
    return out


def calls(p):
    """per-call CSV -> stats"""
    s = {"n": 0, "cls": collections.Counter(), "first_oom": None, "set_ok_first_ms": None, "set_ok_last_ms": None,
         "file_done_ms": {}, "set_lat": []}
    full = collections.Counter()
    if not os.path.exists(p):
        return s, []
    for l in open(p, errors="replace"):
        f = l.rstrip("\n").split(",", 6)
        if len(f) < 6 or f[0] == "thread" or f[5] == "HOOK":
            continue
        th, fi, x, t0, t1, c = int(f[0]), int(f[1]), int(f[2]), int(f[3]), int(f[4]), f[5]
        s["n"] += 1
        kind = "set" if x >= 0 else {-1: "create", -2: "close", -3: "get", -4: "snap", -5: "delete"}.get(x, "x")
        s["cls"][kind + ":" + c] += 1
        if c == "OOM" and (s["first_oom"] is None or t1 < s["first_oom"][1]):
            s["first_oom"] = (fi, t1, x, th)
        if x >= 0 and c == "OK":
            if s["set_ok_first_ms"] is None:
                s["set_ok_first_ms"] = t0
            s["set_ok_last_ms"] = t1
            full[fi] += 1
            if full[fi] == 32:
                s["file_done_ms"][fi] = t1
            if s["n"] % 50 == 0:
                s["set_lat"].append(t1 - t0)
    done = sorted(s["file_done_ms"].values())
    return s, done


def one(R):
    s = {"run": os.path.basename(R.rstrip("/"))}
    rl = rd(R + "/run.log")
    m = re.search(r"ARM=(\S+) HEAP=(\S+) MODE=(\S+) FILES=(\S+) KS=(\S+)", rl)
    if m:
        s.update(arm=m[1], heap=m[2], mode=m[3], files_cap=int(m[4]), ks=int(m[5]))
    mh = re.findall(r"MaxHeapSize\D*(\d+)", rd(R + "/vmflags.txt"))
    s["MaxHeapSize"] = int(mh[0]) if mh else None
    s["B_pre_histo"] = histo(R + "/histo-pre.txt").get("total_B")
    for tag in sorted(glob.glob(R + "/attack-*.json")):
        t = os.path.basename(tag)[7:-5]
        try:
            a = json.loads(rd(tag))
        except ValueError:
            a = {"raw": rd(tag)[:300]}
        s["atk_" + t] = {k: a.get(k) for k in ("files_created", "files_full", "first_bad", "check1", "check_end", "xattr33",
                                               "size16385", "counts", "elapsed_ms", "rounds_done", "check")}
    cs, done = calls(R + "/calls-main.csv") if os.path.exists(R + "/calls-main.csv") else calls(R + "/calls-b.csv")
    s["calls_n"] = cs["n"]
    s["first_oom_reply"] = cs["first_oom"]
    if cs["set_ok_first_ms"] and cs["set_ok_last_ms"]:
        okn = sum(v for k, v in cs["cls"].items() if k == "set:OK")
        s["set_ok_rate_per_s"] = round(okn / max(1, (cs["set_ok_last_ms"] - cs["set_ok_first_ms"]) / 1000), 1)
    lat = sorted(cs["set_lat"])
    if lat:
        s["set_lat_ms_p50_p99_max"] = [lat[len(lat) // 2], lat[int(len(lat) * .99)], lat[-1]]
    # GC: heap after each full GC vs files done before it
    ev, stw = [], []
    for g in sorted(glob.glob(R + "/gc*.log")):
        e, st = gc_events(g); ev += e; stw += st
    fulls = [e for e in ev if e[1] == "Full GC"]
    pts = []
    for (t, k, after, tot, cause) in fulls:
        if "Heap Inspection" in cause:
            continue
        n = sum(1 for d in done if d / 1000 <= t)
        pts.append((n, after * 1024))
    s["fullgc_n"] = len(fulls)
    s["fullgc_last"] = [(round(a / 1048576, 1), n) for (n, a) in pts[-3:]]
    sel = [(n, a) for (n, a) in pts if n >= 64]
    if len(sel) >= 3:
        mx = sum(n for n, _ in sel) / len(sel); my = sum(a for _, a in sel) / len(sel)
        sxx = sum((n - mx) ** 2 for n, _ in sel)
        if sxx > 0:
            sl = sum((n - mx) * (a - my) for n, a in sel) / sxx
            s["slope_B_per_file_fullgc"] = round(sl); s["slope_over_R"] = round(sl / R_PRED, 3)
            s["intercept_MiB"] = round((my - sl * mx) / 1048576, 1)
    s["stw_max60_s"] = round(max_stw(stw), 1)
    s["histos"] = {os.path.basename(h)[6:-4]: histo(h) for h in sorted(glob.glob(R + "/histo-*.txt"))}
    # NN log
    L = rd(next(iter(glob.glob(R + "/logs/hadoop-*-namenode-*.log")), "/dev/null"))
    i = L.find("java.lang.OutOfMemoryError")
    if i >= 0:
        ls = L.rfind("\n", 0, L.rfind("\n", 0, i))
        s["nn_first_oom_line"] = L[ls + 1:i + 80].replace("\n", " | ")[:400]
        s["nn_first_oom_frames"] = re.findall(r"\tat (\S+)", L[i:i + 3000])[:8]
    s["nn_oom_count"] = L.count("java.lang.OutOfMemoryError")
    s["nn_exit_markers"] = re.findall(r"(Exception while edit logging|Could not sync enough journals|RedundancyMonitor thread received|Bug in read selector|Exiting with status \d+)", L)[:5]
    ep = rd(R + "/endpoint.txt")
    s["victim"] = (re.search(r"victim=(\w+)", ep) or [0, None])[1]
    s["live_handlers"] = re.findall(r"live handlers: (\d+)", rl)
    s["oev"] = rd(R + "/oev-sum.txt").strip()[:400]
    es = rd(R + "/edits-size.txt").split()
    s["edits_B"] = int(es[0]) if es and es[0].isdigit() else None
    s["k_end"] = rd(R + "/k-end.txt").strip().replace("\n", " | ")[:300]
    # probe, per op; split before / after the first OOM reply
    t_oom = cs["first_oom"][1] if cs["first_oom"] else None
    pr = collections.defaultdict(lambda: {"n": 0, "ok": 0, "lat": [], "n_after": 0, "ok_after": 0, "lat_after": []})
    for l in rd(R + "/probe.log").splitlines():
        f = l.split()
        if len(f) < 5:
            continue
        d = pr[f[2]]; after = t_oom is not None and int(f[0]) >= t_oom
        d["n"] += 1; d["n_after"] += after
        if f[3] == "OK":
            d["ok"] += 1; d["lat"].append(int(f[4]))
            if after:
                d["ok_after"] += 1; d["lat_after"].append(int(f[4]))
    s["probe"] = {}
    for op, d in pr.items():
        a = sorted(d["lat"]); b = sorted(d["lat_after"])
        s["probe"][op] = {"ok_n": "%d/%d" % (d["ok"], d["n"]), "p50": a[len(a) // 2] if a else None,
                          "p99": a[int(len(a) * .99)] if a else None, "max": a[-1] if a else None,
                          "after_oom_ok_n": "%d/%d" % (d["ok_after"], d["n_after"]),
                          "after_p99": b[int(len(b) * .99)] if b else None}
    s["dumps_analysed"] = [os.path.basename(f) for f in glob.glob(R + "/dump-analysis-*.txt") if not f.endswith(".jhat.log")]
    return s


for R in sys.argv[1:]:
    print(json.dumps(one(R)))

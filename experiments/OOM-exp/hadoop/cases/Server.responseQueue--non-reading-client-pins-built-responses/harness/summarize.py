"""U6 per-run summary (one JSON line per run dir). Usage: python3 -I summarize.py <run dir>...
Reads run.log, attack-main.jsonl, NN .log/.out, probe.log, sampler.log, histo-*.txt, gcstw.txt, dump-analysis.txt."""
import glob, json, os, re, sys, datetime as dt

def histo(path):
    if not os.path.exists(path):
        return None
    t = open(path, errors="replace").read()
    m = re.search(r"Total\s+(\d+)\s+(\d+)", t)
    d = {"MB": round(int(m.group(2)) / 1e6, 1)} if m else {}
    for cls, key in (("HdfsProtos$HdfsFileStatusProto", "hfs"), ("org.apache.hadoop.ipc.Server$RpcCall", "rpccall")):
        mm = re.search(r"\d+:\s+(\d+)\s+(\d+)\s+\S*" + re.escape(cls) + r"\s*$", t, re.M)
        d[key] = int(mm.group(1)) if mm else 0
    return d

def nnts(line):
    m = re.match(r"(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d),(\d{3})", line)
    if not m:
        return None
    return dt.datetime.strptime(m.group(1), "%Y-%m-%d %H:%M:%S").replace(tzinfo=dt.timezone.utc).timestamp() + int(m.group(2)) / 1000

for R in sys.argv[1:]:
    s = {"run": os.path.basename(R.rstrip("/"))}
    rl = open(R + "/run.log").read()
    m = re.search(r"ARM=(\S+) HEAP=(\S+) N=(\S+) MODE=(\S+) TPATH=(\S+)", rl); s.update(dict(zip(["arm", "heap", "N", "mode", "path"], m.groups())))
    ev = {}
    if os.path.exists(R + "/attack-main.jsonl"):
        for line in open(R + "/attack-main.jsonl"):
            try:
                j = json.loads(line)
            except ValueError:
                continue
            ev.setdefault(j["ev"], j)
            if j["ev"] in ("sent", "recv"):
                ev["last_" + j["ev"]] = j
            if j["ev"] == "end":
                ev["end"] = j
    t0 = ev.get("start", {}).get("t", 0) / 1000
    s["frame_B"] = ev.get("start", {}).get("call_frame_bytes")
    s["sent"] = ev.get("end", {}).get("sent")
    s["received"] = ev.get("end", {}).get("received")
    s["send_s"] = round(ev["sent_done"]["t"] / 1000 - t0, 2) if "sent_done" in ev else None
    s["send_error"] = ev.get("send_error", {}).get("err")
    tclose = ev.get("close_file_seen", {}).get("t", 0) / 1000
    m = re.search(r"^(\d+\.\d+) endpoint seen", rl, re.M); tep = float(m.group(1)) if m else None
    s["endpoint_seen_s"] = round(tep - t0, 1) if tep and t0 else None
    logs = glob.glob(R + "/logs/hadoop-*-namenode-*.log"); outs = glob.glob(R + "/logs/hadoop-*-namenode-*.out")
    L = open(logs[0], errors="replace").read().splitlines() if logs else []
    O = open(outs[0], errors="replace").read() if outs else ""
    first = None
    for i, line in enumerate(L):
        if "OutOfMemoryError" in line:
            ctx = L[i] if nnts(L[i]) else L[i - 1]
            m = re.search(r"(IPC Server handler \d+|Socket Reader #\d+|IPC Server Responder|\S+): ?(?:call )?(?:Call#(\d+))?", ctx[24:])
            mc = re.search(r"[Cc]all Call#(\d+)", ctx)
            first = {"t_log_s": round(nnts(ctx) - t0, 1) if nnts(ctx) and t0 else None, "ctx": ctx[24:200],
                     "kind": re.search(r"OutOfMemoryError: ([^\n]*)", line).group(1)[:40] if ": " in line.split("OutOfMemoryError")[-1] else line[-40:],
                     "callid": int(mc.group(1)) if mc else None}
            break
    s["first_oom"] = first
    s["oom_lines_log"] = sum("OutOfMemoryError" in x for x in L)
    s["serialize_err"] = sum("Error serializing call response" in x for x in L)
    s["diag_i1"] = [x[24:180] for x in L if "DIAG-I1" in x][:3]
    s["n_diag_i1"] = sum("DIAG-I1" in x for x in L)
    s["out_first_oom"] = (re.search(r"OutOfMemoryError: [^\n]*", O) or [None])[0]
    s["uncaught_handlers"] = len(set(re.findall(r'Exception in thread "IPC Server handler (\d+) on default port 8020"', O)))
    s["uncaught_threads"] = sorted(set(re.sub(r"\d+", "N", x) for x in re.findall(r'Exception in thread "([^"]+)"', O)))
    s["exit_markers"] = [x[24:140] for x in L if re.search(r"Bug in read selector|Exiting with status|SHUTDOWN_MSG", x)][:3]
    s["out_of_memory_select"] = sum("Out of Memory in server select" in x for x in L)
    m = re.search(r"live handlers at hold end: (\d+)", rl); s["handlers_holdend"] = int(m.group(1)) if m else None
    m = re.search(r"live handlers at end: (\d+)", rl); s["handlers_end"] = int(m.group(1)) if m else None
    m = re.search(r"victim (alive|exited)", rl); s["victim"] = m.group(1) if m else None
    for h in ("holdend", "end", "afteraccept", "pause"):
        x = histo(R + "/histo-%s.txt" % h)
        if x:
            s["histo_" + h] = x
    # probe phases: baseline (before t0), attack+hold (t0..close), recovery (close..close+120), last 60 s of recovery
    P = []
    for line in open(R + "/probe.log", errors="replace"):
        p = line.split()
        if len(p) >= 4:
            P.append((int(p[0]) / 1000, p[2], int(p[3])))
    def ph(a, b):
        xs = [x for x in P if a <= x[0] < b]
        ok = [x[2] for x in xs if x[1] == "OK"]
        ok.sort()
        return {"ops": len(xs), "ok": len(ok), "secs": round(b - a), "ok_per_s": round(len(ok) / max(1, b - a), 2),
                "p50": ok[len(ok) // 2] if ok else None, "p99": ok[int(len(ok) * 0.99)] if ok else None,
                "max_ms": max([x[2] for x in xs], default=None)}
    if t0:
        s["probe_base"] = ph(t0 - 30, t0)
        tc = tclose or t0
        s["probe_attack_hold"] = ph(t0, tc)
        s["probe_recov"] = ph(tc, tc + 120)
        s["probe_recov_last60"] = ph(tc + 60, tc + 120)
    # sampler: max SentBytes, GetListingOps at end, max CallQueueLength, max NumOpenConnections
    S = [l.split() for l in open(R + "/sampler.log") if len(l.split()) == 9]
    if S:
        s["sentbytes_max"] = max(int(x[3]) for x in S); s["getlisting_last"] = int(S[-1][8])
        s["callq_max"] = max(int(x[5]) for x in S); s["openconn_max"] = max(int(x[6]) for x in S)
        s["recvbytes_last"] = int(S[-1][2])
    if os.path.exists(R + "/gcstw.txt"):
        s["gcstw"] = open(R + "/gcstw.txt").read().strip()[:160]
    if os.path.exists(R + "/dump-analysis.txt"):
        d = open(R + "/dump-analysis.txt").read()
        s["dump"] = d.splitlines()[0][len(R) + 6:] if d else None
        s["dump_queues"] = re.findall(r"q:(\d+), rpc:(\d+)", d)
        nums = re.findall(r"\n\s*([0-9.E]+)\s*\n", d)
        s["dump_counts"] = nums[:8]
    print(json.dumps(s))

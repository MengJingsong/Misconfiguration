#!/usr/bin/env python3
"""C1: one summary line (JSON) per run folder. Usage: python3 -I summarize.py <runs-dir> [run ...]"""
import glob, json, os, re, statistics, sys

MiB = 1048576
ARR = 134217744  # 128 MiB byte[] incl. 16 B header

def rd(p):
    try:
        return open(p, errors="replace").read()
    except OSError:
        return ""

def pct(v, q):
    if not v: return None
    v = sorted(v); return v[min(len(v) - 1, int(q * len(v)))]

def one(R):
    s = {"run": os.path.basename(R)}
    m = re.search(r"ARM=(\S+) HEAP=(\S+) N=(\S+) LEN=(\S+).*?DAEMON=(\S+) MAXCONN=(\S*) ", rd(R + "/run.log"))
    if m: s.update(arm=m[1], heap=m[2], N=int(m[3]), L=int(m[4]), daemon=m[5], maxconn=m[6] or "0")
    ep = rd(R + "/endpoint.txt")
    s["victim"] = (re.search(r"victim=(\w+)", ep) or [None, None])[1]
    s["oom"] = "OutOfMemoryError" in ep
    s["oom_at_2544"] = "readAndProcess(Server.java:2544)" in ep
    s["bug_in_read_selector"] = "Bug in read selector" in ep
    s["exit1"] = "Exiting with status 1" in ep
    t = re.search(r"\n\d+:(\S+ \S+) ERROR org.apache.hadoop.ipc.Server: Bug in read selector", ep)
    s["oom_time_utc"] = t[1] if t else None
    s["dmesg_oom"] = bool(re.search(r"dmesg oom\n.+", ep))
    dump = glob.glob(R + "/*.hprof"); s["dump_bytes"] = os.path.getsize(dump[0]) if dump else None
    da = rd(R + "/dump-analysis.txt")
    m = re.search(r"(\d+) 134217728\n", da)
    if m: s["arrays_in_dump"] = int(m[1]); s["k_dump"] = int(m[1]) + 1
    m = re.search(r"(\d+) org.apache.hadoop.ipc.Server\$Connection", da)
    if m: s["held_by_Connection"] = int(m[1])
    # attacker
    ev = [json.loads(l) for l in rd(R + "/stall.jsonl").splitlines() if l.strip()]
    end = [e for e in ev if e.get("ev") == "end"]
    if end: s.update(sent=end[-1]["sent"], closed_by_server=end[-1]["closed_by_server"], stop=end[-1]["stop_reason"])
    t_att = next((e["t"] for e in ev if e.get("ev") == "start"), None)
    t_done = next((e["t"] for e in ev if e.get("ev") == "sent_done"), None)
    t_end = end[-1]["t"] if end else None
    closes = [e for e in ev if e.get("ev") == "server_close"]
    if closes: s["first_server_close"] = [closes[0]["i"], round(closes[0]["t"] - t_att, 1), closes[0]["how"]]
    cf = [e for e in ev if e.get("ev") == "connect_fail"]
    if cf: s["connect_fail"] = [cf[0]["i"], cf[0]["err"][:60]]
    # sampler: ms rss swap open recv dropped
    rows = []
    for l in rd(R + "/sampler.log").splitlines():
        f = l.split()
        if len(f) == 6: rows.append(f)
    num = lambda x: int(x) if x.isdigit() else None
    oc = [num(r[3]) for r in rows if num(r[3]) is not None]
    rb = [num(r[4]) for r in rows if num(r[4]) is not None]
    dc = [num(r[5]) for r in rows if num(r[5]) is not None]
    s["open_conn_max"] = max(oc) if oc else None
    if rb: s["recv_bytes_min_max"] = [min(rb), max(rb)]
    s["dropped_max"] = max(dc) if dc else None
    rss = [num(r[1]) for r in rows if num(r[1]) is not None]; sw = [num(r[2]) for r in rows if num(r[2]) is not None]
    s["rss_peak_MiB"] = round(max(rss) / 1024) if rss else None
    s["swap_max_kB"] = max(sw) if sw else None
    # gc.log: heap after each GC event (K), and the exit printout
    gc = rd(R + "/gc.log")
    after = [int(b) for a, b in re.findall(r"\] (\d+)K->(\d+)K\(\d+K\)", gc)]
    full = [int(b) for a, b in re.findall(r"Full GC.*?\] (\d+)K->(\d+)K\(\d+K\)", gc)]
    s["n_gc"] = len(after); s["n_full_gc"] = len(full)
    if after: s["heap_after_gc_MiB_last3"] = [round(x / 1024) for x in after[-3:]]
    yu = re.findall(r"PSYoungGen\s+total (\d+)K, used (\d+)K", gc); ou = re.findall(r"ParOldGen\s+total (\d+)K, used (\d+)K", gc)
    if yu and ou:
        used = int(yu[-1][1]) + int(ou[-1][1]); s["exit_heap_used_MiB"] = round(used / 1024)
        s["exit_heap_capacity_MiB"] = round((int(yu[-1][0]) + int(ou[-1][0])) / 1024)
        s["k_est_from_exit_heap"] = round((used * 1024 - 45 * MiB) / ARR) + 1
    # jstat: peak used heap
    peak = 0
    for l in rd(R + "/jstat.log").splitlines():
        f = l.split()
        if len(f) >= 9 and f[0][0].isdigit():
            try: peak = max(peak, sum(float(f[i]) for i in (3, 4, 6, 8)))
            except ValueError: pass
    s["jstat_peak_used_MiB"] = round(peak / 1024) if peak else None
    # jstat at hold start (sent_done + 5 s) and hold end (end - 2 s): used heap and old gen, MiB
    m = re.search(r"(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d+)([-+]\d{4}): (\d+\.\d+):", gc)
    if m and t_done and t_end:
        import datetime
        st = datetime.datetime.strptime(m[1] + m[2], "%Y-%m-%dT%H:%M:%S.%f%z").timestamp() - float(m[3])
        js = []
        for l in rd(R + "/jstat.log").splitlines():
            f = l.split()
            if len(f) >= 9 and f[0][0].isdigit():
                try: js.append((st + float(f[0]), sum(float(f[i]) for i in (3, 4, 6, 8)) / 1024, float(f[8]) / 1024))
                except ValueError: pass
        def at(t):
            c = [x for x in js if x[0] <= t]
            return [round(c[-1][1]), round(c[-1][2])] if c else None
        a0, a1 = at(t_done + 5), at(t_end - 2)
        s["jstat_used_old_MiB_holdstart_holdend"] = [a0, a1]
        if a0 and a1 and t_end - t_done > 60:
            s["old_slope_MiB_per_min"] = round((a1[1] - a0[1]) / ((t_end - 2 - t_done - 5) / 60), 2)
    # probe
    pr = []
    for l in rd(R + "/probe.log").splitlines():
        f = l.split()
        if len(f) >= 3 and f[0].isdigit():
            if f[1] in ("OK", "ERR"):  # RM probe: t OK|ERR lat
                pr.append((int(f[0]) / 1000, f[1], int(f[2]) if f[2].isdigit() else None, ""))
            elif len(f) >= 4:
                pr.append((int(f[0]) / 1000, f[2], int(f[3]) if f[3].isdigit() else None, " ".join(f[4:6])))
    if pr and t_att:
        base = [p for p in pr if p[0] < t_att]; att = [p for p in pr if t_att <= p[0] <= (t_end or 1e12)]
        bl = [p[2] for p in base if p[1] == "OK" and p[2] is not None]
        al = [p[2] for p in att if p[1] == "OK" and p[2] is not None]
        s["probe_base"] = [len(bl), len(base), pct(bl, .5), pct(bl, .99)]
        s["probe_attack_ok_total_p50_p99"] = [len(al), len(att), pct(al, .5), pct(al, .99)]
        err = [p for p in att if p[1] == "ERR"]
        if err: s["probe_first_err"] = [round(err[0][0] - t_att, 1), err[0][3][:80]]
    if t_att and t_done: s["attack_send_s"] = round(t_done - t_att, 1)
    vf = rd(R + "/vmflags.txt")
    for k in ("MaxHeapSize", "InitialHeapSize", "NewSize", "OldSize", "MaxDirectMemorySize"):
        m = re.search(k + r"=(\d+)", vf)
        if m: s[k] = int(m[1])
    s["parallel_gc"] = "+UseParallelGC" in vf
    env = rd(R + "/env.txt")
    m = re.search(r"memory.swap.max (\S+)", env); s["swap_max_cgroup"] = m[1] if m else None
    m = re.search(r"Max open files\s+(\d+)", env); s["nofile"] = int(m[1]) if m else None
    return s

runs = sys.argv[2:] or sorted(os.path.basename(p) for p in glob.glob(sys.argv[1] + "/*"))
for r in runs:
    print(json.dumps(one(os.path.join(sys.argv[1], r))))

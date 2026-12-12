#!/usr/bin/env python3
"""C1 stage-2 (session 2): per OOM run, failing connection k by timing, exit timing, probe and K readings.
Usage: python3 -I kcheck.py <runs-dir> run...
Kerberos arm copy (2026-12-08): a run folder with no daemon log prints {"run": ..., "error": "no daemon log"}
instead of an IndexError (pre-freeze all-NA test)."""
import datetime, glob, json, re, sys, os
def rd(p):
    try: return open(p, errors="replace").read()
    except OSError: return ""
def utc(s):  # '2026-12-03 18:40:00,002' (daemon logs are UTC)
    return datetime.datetime.strptime(s, "%Y-%m-%d %H:%M:%S,%f").replace(tzinfo=datetime.timezone.utc).timestamp()
for run in sys.argv[2:]:
    R = os.path.join(sys.argv[1], run); o = {"run": run}
    Ls = glob.glob(R + "/logs/hadoop-*-namenode-*.log") + glob.glob(R + "/logs/hadoop-*-resourcemanager-*.log")
    if not Ls:
        o["error"] = "no daemon log"; print(json.dumps(o)); continue
    L = Ls[0]
    log = rd(L); out = rd(L[:-4] + ".out")
    m = re.search(r"\n(\S+ \S+) ERROR org.apache.hadoop.ipc.Server: Bug in read selector", log)
    t_oom = utc(m[1]) if m else None
    m2 = re.search(r"\n(\S+ \S+) INFO org.apache.hadoop.util.ExitUtil: Exiting with status 1", log)
    m3 = re.search(r"\n(\S+ \S+) INFO \S+: SHUTDOWN_MSG", log)
    o["thread_oom_out"] = re.findall(r'Exception in thread "([^"]+)" (java.lang.OutOfMemoryError: [^\n]+)', out)[:4]
    o["oom_lines_in_log"] = len(re.findall(r"OutOfMemoryError", log))
    o["exit1_after_s"] = round(utc(m2[1]) - t_oom, 3) if (m2 and t_oom) else None
    o["shutdown_after_s"] = round(utc(m3[1]) - t_oom, 1) if (m3 and t_oom) else None
    o["reject_lines"] = len(re.findall(r"longer than maximum configured RPC length", log))
    ev = [json.loads(l) for l in rd(R + "/stall.jsonl").splitlines() if l.strip()]
    st = next((e["t"] for e in ev if e.get("ev") == "start"), None)
    sent = [(e["i"], e["t"]) for e in ev if e.get("ev") == "sent"]
    if t_oom and sent:
        before = [i for i, t in sent if t <= t_oom]
        o["k_timing"] = max(before) + 0 if before else 0   # last connection sent before the OOM log line
        o["oom_s_after_attack_start"] = round(t_oom - st, 2)
        h = [e for e in ev if e.get("ev") in ("histo_begin", "histo_end")]
        if h: o["histo"] = [(e["ev"], e["i"], round(e["t"] - t_oom, 1)) for e in h]
    cl = [e for e in ev if e.get("ev") == "server_close"]
    if cl and t_oom: o["first_close_vs_oom_s"] = round(cl[0]["t"] - t_oom, 1)
    elif cl: o["first_close"] = [cl[0]["i"], round(cl[0]["t"] - st, 1), cl[0]["how"]]
    # sampler: epoch_ms rss swap open recv dropped ; values at attack start-1s and before OOM / at end of sending
    rows = [l.split() for l in rd(R + "/sampler.log").splitlines() if len(l.split()) == 6]
    def nm(x): return int(x) if x.isdigit() else None
    good = [(int(r[0]) / 1000, nm(r[3]), nm(r[4])) for r in rows if nm(r[3]) is not None]
    if good and st:
        pre = [g for g in good if g[0] < st]; t_lim = t_oom or 1e12
        dur = [g for g in good if st <= g[0] <= t_lim]
        if pre: o["K_pre_open_recv"] = pre[-1][1:]
        if dur: o["K_last_before_oom_open_recv_at_s"] = [dur[-1][1], dur[-1][2], round(dur[-1][0] - st, 1)]
        o["sampler_rows_attack_window"] = [len(dur), round(t_lim - st, 0) if t_oom else None]
    # probe (NN: epoch_ms seq OK|ERR lat ...)
    pr = []
    for l in rd(R + "/probe.log").splitlines():
        f = l.split()
        if len(f) >= 3 and f[0].isdigit():
            if f[1] in ("OK", "ERR"): pr.append((int(f[0]) / 1000, f[1], " ".join(f[3:6])))
            elif len(f) >= 4: pr.append((int(f[0]) / 1000, f[2], " ".join(f[4:7])))
    if pr and st:
        ok_b = [p for p in pr if st <= p[0] < (t_oom or 1e12)]
        o["probe_before_oom_ok_total"] = [sum(p[1] == "OK" for p in ok_b), len(ok_b)]
        if t_oom:
            aft = [p for p in pr if p[0] >= t_oom]
            o["probe_after_oom_ok_total"] = [sum(p[1] == "OK" for p in aft), len(aft)]
            e1 = next((p for p in pr if p[0] >= st and p[1] == "ERR"), None)
            if e1: o["probe_first_err_vs_oom_s"] = [round(e1[0] - t_oom, 1), e1[2][:70]]
    print(json.dumps(o))

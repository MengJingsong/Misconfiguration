#!/usr/bin/env python3
# U33 (U12's summarize.py, + k_done, AppsKilled/AppsCompleted, eviction lines): one JSON line per run folder: arm, heap, k (accepted apps), endpoint, first OOM (thread, error, top frame),
# RM exit, heap readings (histograms, jstat old gen, full GCs), K side (ReceivedBytes, AppsPending), probe and occupier
# heartbeat, restart check, dump analysis. Usage: python3 -I summarize.py <runs dir> [run ...]
import glob, json, os, re, statistics, sys

def rd(p, default=""):
    try:
        return open(p, errors="replace").read()
    except OSError:
        return default

def pct(v, q):
    if not v: return None
    v = sorted(v); return v[min(len(v) - 1, int(q * len(v)))]

def run_summary(R):
    s = {"run": os.path.basename(R)}
    rl = rd(f"{R}/run.log")
    m = re.search(r"ARM=(\S+) HEAP=(\S+) MODE=(\S+)", rl)
    s["arm"], s["heap"], s["mode"] = (m.group(1), m.group(2), m.group(3)) if m else ("?", "?", "?")
    s["hd"] = os.path.basename(re.search(r"HD=(\S+)", rl).group(1)) if "HD=" in rl else None
    vf = rd(f"{R}/vmflags.txt")
    for k in ("MaxHeapSize", "MaxNewSize", "OldSize"):
        m = re.search(rf"-XX:{k}=(\d+)", vf); s[k] = int(m.group(1)) if m else None
    dl = rd(f"{R}/driver.log")
    acc = re.findall(r"^(\d+) seq=(\d+) app=(\S+) clc_bytes=(\d+) t_start=(\d+) t_end=(\d+) submit_ms=(\d+) outcome=accepted", dl, re.M)
    acc += [(a, j, i, "-", ts, te, ms) for a, j, i, ts, te, ms in
            re.findall(r"^(\d+) job=(\d+) id=(\S+) files=\d+ t_start=(\d+) t_end=(\d+) submit_ms=(\d+) outcome=accepted", dl, re.M)]
    s["k_accepted"] = len(acc)
    s["k_done"] = len(re.findall(r"outcome=accepted accepted=\d+ (?:killed=KILLED|finished=FINISHED)", dl))
    s["not_done"] = re.findall(r"outcome=accepted accepted=\d+ ((?:killed|finished)=(?!KILLED|FINISHED)\S+)", dl)[:3]
    s["clc_bytes"] = acc[0][3] if acc else None
    sm = [int(a[6]) for a in acc]
    s["submit_ms_p50_max"] = (pct(sm, 0.5), max(sm)) if sm else None
    errs = re.findall(r"^(\d+) (?:seq|job)=(\d+).*?t_start=(\d+) t_end=(\d+).* outcome=ERR (.{0,220})", dl, re.M)
    s["n_err"] = len(errs)
    s["first_err"] = errs[0][4] if errs else None
    s["err_kinds"] = sorted(set(re.sub(r"application_\d+_\d+", "APP", e[4])[:90] for e in errs))[:4]
    m = re.findall(r"ENDPOINT (\w+)", dl); s["driver_endpoint"] = m[0] if m else None
    t_first = int(acc[0][4]) if acc else (int(errs[0][2]) if errs else None)
    s["t_first_submit"] = t_first
    m = re.search(r"endpoint=(\w+) dend=(\w+)", rl); s["endpoint"], s["dend"] = (m.group(1), m.group(2)) if m else (None, None)
    fl = rd(f"{R}/oom.flag").split(None, 1)
    s["flag_after_first_submit_ms"] = int(fl[0]) - t_first if fl and t_first else None
    s["flag"] = fl[1].strip()[:200] if len(fl) > 1 else None
    L = rd(f"{R}/logs/{[f for f in os.listdir(R + '/logs') if f.endswith('resourcemanager-rm1.log')][0]}") if os.path.isdir(R + "/logs") and any(f.endswith('resourcemanager-rm1.log') for f in os.listdir(R + "/logs")) else ""
    ooms = [(m.start(), m.group(0)) for m in re.finditer(r"[^\n]*\n?java\.lang\.OutOfMemoryError: [^\n]+(?:\n\s+at [^\n]+){0,6}", L)]
    s["n_oom_lines_rmlog"] = len(re.findall(r"OutOfMemoryError", L))
    if ooms:
        blk = ooms[0][1]
        th = re.search(r"(IPC Server handler \d+ on default port \d+|AsyncDispatcher event handler|Thread\[[^\]]+\])", blk)
        s["oom1"] = {"thread": th.group(1) if th else blk.split("\n")[0][:160], "error": re.search(r"java\.lang\.OutOfMemoryError: [^\n]+", blk).group(0),
                     "frames": [f.strip()[3:] for f in re.findall(r"\n\s+at [^\n]+", blk)][:6]}
        threads = re.findall(r"(IPC Server handler \d+ on default port \d+|AsyncDispatcher event handler|Socket Reader #\d+ for port \d+|Thread\[[^\],]+)", " ".join(b for _, b in ooms))
        s["oom_threads"] = sorted(set(threads))[:8]
    else:
        s["oom1"] = None
    s["dispatcher_error"] = "Error in dispatcher thread" in L
    s["evict_mem_lines"] = L.count("kept in memory met")
    m = re.search(r"completed apps listed at the end of the hold: (.{0,80})", rl); s["completed_listed_end"] = m.group(1) if m else None
    s["server_select_oom"] = "Out of Memory in server select" in L
    s["shutdown_msg"] = "SHUTDOWN_MSG" in L
    s["halt"] = "Halting due to Out Of Memory Error" in rd(f"{R}/rm1.out")
    ex = rd(f"{R}/rm1.exit").split()
    s["rm1_exit"] = ex[0] if ex else None
    s["rm1_exit_after_first_submit_ms"] = int(ex[1]) - t_first if ex and t_first else None
    m = re.search(r"victim\(rm1\)=(\w+)", rl); s["rm1_at_end_of_hold"] = m.group(1) if m else None
    m = re.search(r"rm2 pid=\S* up=(\w+) in (\d+) ms", rl); s["restart"] = (m.group(1), int(m.group(2))) if m else None
    m = re.search(r"restarted RM .* apps: (.{0,60})", rl); s["restart_apps"] = m.group(1) if m else None
    s["histo"] = {k: int(v) for k, v in re.findall(r"histogram (\S+): (\d+) B", rl)}
    ha = sorted((int(re.search(r"histo-after-(\d+)", f).group(1)), int(re.search(r"Total\s+\d+\s+(\d+)", rd(f)).group(1)))
                for f in glob.glob(f"{R}/histo-after-*.txt") if re.search(r"histo-after-\d+\.txt$", f) and re.search(r"Total\s+\d+\s+(\d+)", rd(f)))
    if ha: s["histo_after_seq"] = ha
    # jstat -gc -t: Timestamp S0C S1C S0U S1U EC EU OC OU MC MU CCSC CCSU YGC YGCT FGC FGCT GCT
    js = [l.split() for l in rd(f"{R}/jstat.log").splitlines()[1:] if l.strip() and l.split()[0][0].isdigit()]
    rows = [r for r in js if len(r) >= 18]
    if rows:
        s["OC_MiB"] = round(max(float(r[7]) for r in rows) / 1024, 1)
        s["OU_max_MiB"] = round(max(float(r[8]) for r in rows) / 1024, 1)
        s["FGC_end"] = int(rows[-1][15]); s["FGCT_end_s"] = float(rows[-1][16]); s["GCT_end_s"] = float(rows[-1][17])
    # sampler: K side
    sl = [l.split() for l in rd(f"{R}/sampler.log").splitlines() if l and l[0].isdigit()]
    full = [r for r in sl if len(r) >= 17 and r[3] != "-"]
    if full:
        rb = [int(r[9]) for r in full if r[9].isdigit()]
        s["ReceivedBytes_max"] = max(rb) if rb else None
        ap = [int(r[4]) for r in full if r[4].isdigit()]; s["AppsPending_max"] = max(ap) if ap else None
        ar = [int(r[5]) for r in full if r[5].isdigit()]; s["AppsRunning_max"] = max(ar) if ar else None
        am = [r[8] for r in full]; s["AMResourceLimitMB"] = am[0]
        ak = [int(r[6]) for r in full if r[6].isdigit()]; s["AppsKilled_max"] = max(ak) if ak else None
        ac = [int(r[17]) for r in full if len(r) > 17 and r[17].isdigit()]; s["AppsCompleted_max"] = max(ac) if ac else None
    hw = [int(r[2]) for r in sl if len(r) > 2 and r[2].isdigit()]
    s["VmHWM_MiB"] = round(max(hw) / 1024) if hw else None
    # probe (two calls per second)
    pl = [l.split() for l in rd(f"{R}/probe.log").splitlines() if l and l[0].isdigit()]
    if pl and t_first:
        base = [p for p in pl if int(p[0]) < t_first]
        aft = [p for p in pl if int(p[0]) >= t_first]
        lat = lambda v: [int(p[3]) for p in v if p[2] == "OK"]
        s["probe_base"] = (sum(p[2] == "OK" for p in base), len(base), pct(lat(base), .5), pct(lat(base), .99))
        s["probe_after"] = (sum(p[2] == "OK" for p in aft), len(aft), pct(lat(aft), .5), pct(lat(aft), .99), max(lat(aft) or [0]))
    # occupier heartbeats
    hb = []
    for f in glob.glob(f"{R}/nm-logs/*/*/stdout"):
        hb += [l.split() for l in rd(f).splitlines() if " hb " in l]
    if hb and t_first:
        a = [h for h in hb if int(h[0]) >= t_first]
        s["occ_hb_after"] = (sum(h[2] == "OK" for h in a), len(a), pct([int(h[3]) for h in a if h[2] == "OK"], .99),
                             max([int(h[3]) for h in a if h[2] == "OK"] or [0]))
    da = rd(f"{R}/dump-analysis.txt")
    if da:
        s["dump"] = {"objects_bytes": re.findall(r"histogram: \d+ classes, (\d+) objects, (\d+) bytes", da),
                     "slrmp": re.findall(r"StringLocalResourceMapProto\s+(\d+)\s+(\d+)", da),
                     "apps": re.findall(r"\[app [^\]]+\]", da)}
    m = re.search(r"dmesg oom\n(.*)", rd(f"{R}/endpoint.txt"), re.S); s["dmesg_oom"] = (m.group(1).strip()[:100] if m else "")
    return s

runs = sys.argv[2:] or sorted(os.listdir(sys.argv[1]))
for r in runs:
    R = os.path.join(sys.argv[1], r)
    if os.path.isdir(R):
        try:
            print(json.dumps(run_summary(R)))
        except Exception as e:
            print(json.dumps({"run": r, "error": repr(e)}))

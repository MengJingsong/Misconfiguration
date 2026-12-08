# U11: one JSON line of readings per run folder (argv[1:] = run folders). Run with python3 -I.
import json, os, re, sys, statistics
from datetime import datetime

def rd(p):
    try:
        with open(p, errors="replace") as f: return f.read()
    except OSError: return ""

def histo_total(p):
    t = rd(p); m = re.search(r"Total\s+(\d+)\s+(\d+)", t); c = re.search(r"^\s*\d+:\s+(\d+)\s+(\d+)\s+\[C\s*$", t, re.M)
    rm = re.search(r"^\s*\d+:\s+(\d+)\s+\d+\s+org\.apache\.hadoop\.yarn\.server\.resourcemanager\.rmapp\.RMAppImpl\s*$", t, re.M)
    if not m: return None
    return {"total": int(m.group(2)), "charr": int(c.group(2)) if c else None, "RMAppImpl": int(rm.group(1)) if rm else None}

def gc(p):
    t = rd(p); fulls = []
    for m in re.finditer(r"^(\S+): [\d.]+: \[Full GC \(([^)]*)\).*?\[ParOldGen: (\d+)K->(\d+)K\((\d+)K\)\]", t, re.M):
        fulls.append((m.group(1), m.group(2), int(m.group(3)), int(m.group(4)), int(m.group(5))))
    stops = []
    for m in re.finditer(r"^(\S+): [\d.]+: Total time for which application threads were stopped: ([\d.]+) seconds", t, re.M):
        ts = datetime.strptime(m.group(1)[:23], "%Y-%m-%dT%H:%M:%S.%f").timestamp(); stops.append((ts, float(m.group(2))))
    worst = 0.0
    if stops:
        j = 0; s = 0.0
        for i in range(len(stops)):   # windows of 60 s ending at each stop
            s += stops[i][1]
            while stops[i][0] - stops[j][0] > 60: s -= stops[j][1]; j += 1
            worst = max(worst, s / 60.0)
    return {"full_gcs": len(fulls), "old_cap_MiB": round(fulls[-1][4] / 1024, 1) if fulls else None,
            "max_old_after_full_MiB": round(max(f[3] for f in fulls) / 1024, 1) if fulls else None,
            "last_full": fulls[-1][:2] + (round(fulls[-1][3] / 1024, 1),) if fulls else None,
            "worst_60s_stw_share": round(worst, 3)}

def probe(p, t_end=None):
    rows = []
    for line in rd(p).splitlines():
        f = line.split()
        if len(f) >= 4 and f[0].isdigit(): rows.append((int(f[0]), f[1], f[2], int(f[3]) if f[3].isdigit() else -1))
    out = {}
    for call in ("metrics", "info", "submitkill"):
        r = [x for x in rows if x[1] == call]
        if not r: continue
        ok = [x[3] for x in r if x[2] == "OK"]; ok.sort()
        out[call] = {"ok": len(ok), "n": len(r), "p50": ok[len(ok) // 2] if ok else None,
                     "p99": ok[min(len(ok) - 1, int(len(ok) * 0.99))] if ok else None, "max": ok[-1] if ok else None,
                     "first_err": next((x[0] for x in r if x[2] != "OK"), None)}
    return out

def run(R):
    d = {"run": os.path.basename(R.rstrip("/"))}
    rl = rd(os.path.join(R, "run.log"))
    m = re.search(r"ARM=(\S+) HEAP=(\S+)", rl); d["arm"], d["heap"] = (m.group(1), m.group(2)) if m else (None, None)
    drv = rd(os.path.join(R, "driver.log")).splitlines()
    done = [l.split() for l in drv if re.match(r"^\d+ application_", l)]
    d["k_done"] = sum(1 for f in done if f[6] in ("KILLED", "FINISHED"))
    d["driver_end"] = [l[:240] for l in drv if re.match(r"^(DONE|KILLFAIL|UNREGFAIL|STOP)", l)]
    d["last_done_ms"] = int(done[-1][5]) if done else None
    if done:
        kd = [int(re.search(r"kill_dur=(\d+)", " ".join(f)).group(1)) for f in done if "kill_dur=" in " ".join(f)]
        sd = [int(re.search(r"submit_dur=(\d+)", " ".join(f)).group(1)) for f in done if "submit_dur=" in " ".join(f)]
        if kd: d["kill_dur_ms_med_max"] = [statistics.median(kd), max(kd)]
        if sd: d["submit_dur_ms_med"] = statistics.median(sd)
        d["sends"] = sorted(set(int(f[7]) for f in done if len(f) > 7 and f[7].isdigit()))
    d["reports"] = [l[:200] for l in drv if l.startswith("REPORT")][:12]
    ex = rd(os.path.join(R, "rm1.exit")).strip(); d["rm1_exit"] = ex
    if ex and d["last_done_ms"]:
        d["exit_after_last_done_ms"] = int(ex.split()[1]) - d["last_done_ms"]
    ep = rd(os.path.join(R, "endpoint.txt"))
    m = re.search(r"\n\d+-(.*)\n\d+:java\.lang\.OutOfMemoryError: (.*)\n((?:\d+-\s+at .*\n){1,6})", ep)
    if m: d["first_oom"] = {"line_before": m.group(1)[:200], "msg": m.group(2), "frames": [x.split("at ", 1)[1] for x in m.group(3).splitlines()]}
    m = re.search(r"counts: (.*)", ep); d["counts"] = m.group(1) if m else None
    d["dmesg_oom"] = ep.split("--- dmesg oom", 1)[-1].strip()
    vf = rd(os.path.join(R, "vmflags.txt"))
    for k in ("MaxHeapSize", "MaxNewSize", "OldSize", "UseParallelGC"):
        m = re.search(k + r"=?(\d*)", vf); d[k] = (int(m.group(1)) if m and m.group(1) else bool(m))
    d["histo"] = {os.path.basename(f)[6:-4]: histo_total(os.path.join(R, f)) for f in sorted(os.listdir(R)) if f.startswith("histo-") and f.endswith(".txt")}
    d["gc_rm1"] = gc(os.path.join(R, "gc-rm1.log"))
    d["probe"] = probe(os.path.join(R, "probe.log"))
    sm = [l.split() for l in rd(os.path.join(R, "sampler.log")).splitlines() if len(l.split()) >= 8]
    if sm:
        d["rss_max_MiB"] = round(max(int(x[1]) for x in sm) / 1024)
        try: d["rb8032_total"] = int(sm[-1][3]) - int(sm[0][3]); d["rb8030_total"] = int(sm[-1][4]) - int(sm[0][4])
        except ValueError: pass
        d["apps_killed_completed_end"] = sm[-1][5:7]
    js = [l.split() for l in rd(os.path.join(R, "jstat.log")).splitlines()[1:] if l.split() and l.split()[0][0].isdigit()]
    if js:
        try: d["jstat_OU_max_MiB"] = round(max(float(x[8]) for x in js) / 1024, 1)
        except (ValueError, IndexError): pass
    ll = [l.split() for l in rd(os.path.join(R, "list.log")).splitlines() if l.split()]
    if ll:
        tags = {}
        for f in ll:
            t = tags.setdefault(f[0], {"n": 0, "ok": 0, "reports": set(), "bytes": set(), "lat": [], "err": []})
            t["n"] += 1
            if f[4] in ("OK", "200"):
                t["ok"] += 1; t["lat"].append(int(f[3]))
                if f[4] == "OK": t["reports"].add(f[5]); t["bytes"].add(f[6])
                else: t["bytes"].add(f[5])
            else: t["err"].append(" ".join(f[4:])[:160])
        d["list"] = {k: {"n": v["n"], "ok": v["ok"], "reports": sorted(v["reports"]), "bytes": sorted(v["bytes"])[:3],
                         "lat_max": max(v["lat"]) if v["lat"] else None, "err": v["err"][:3]} for k, v in tags.items()}
    d["restart"] = [l[14:200] for l in rl.splitlines() if "rm2 pid" in l or "restarted RM apps" in l]
    dd = rd(os.path.join(R, "deleted-dumps.txt")).strip(); d["dumps"] = dd
    da = rd(os.path.join(R, "dump-analysis.txt"))
    m = re.search(r"OQL: select a\.length from \[C a where a\.length >= 1000000\n(.*)", da)
    if m:
        lens = [x for x in m.group(1).split() if x.isdigit() and x != "1000000"]
        c = {}
        for x in lens: c[x] = c.get(x, 0) + 1
        d["dump_big_char_arrays"] = c
    m = re.search(r"--- histogram: .*?(\d+) bytes in dump", da); d["dump_object_bytes"] = int(m.group(1)) if m else None
    return d

for R in sys.argv[1:]:
    print(json.dumps(run(R)))

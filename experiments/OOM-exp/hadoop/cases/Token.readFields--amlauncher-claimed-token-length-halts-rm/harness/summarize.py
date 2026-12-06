#!/usr/bin/env python3
# U3: one JSON line per run folder: arm, heap, outcome, OOM, exit, timings, jstat step at launch, probe, K proxies.
# Usage: python3 -I summarize.py <runs dir> [run ...]
import glob, json, os, re, statistics, sys

def rd(p, default=""):
    try:
        return open(p, errors="replace").read()
    except OSError:
        return default

def run_summary(R):
    s = {"run": os.path.basename(R)}
    rl = rd(f"{R}/run.log")
    m = re.search(r"ARM=(\S+) HEAP=(\S+)", rl); s["arm"], s["heap"] = (m.group(1), m.group(2)) if m else ("?", "?")
    s["hd"] = "i1" if "hadoop-i1" in rl else "stock"
    vf = rd(f"{R}/vmflags.txt")
    for k in ("MaxHeapSize", "NewSize", "MaxNewSize", "OldSize"):
        m = re.search(rf"-XX:{k}=(\d+)", vf); s[k] = int(m.group(1)) if m else None
    dl = rd(f"{R}/driver.log")
    m = re.search(r"bytes=(\d+)", dl); s["blob_bytes"] = int(m.group(1)) if m else None
    m = re.search(r"request_proto_bytes=(\d+)", dl); s["req_bytes"] = int(m.group(1)) if m else None
    m = re.search(r"^(\d+) submit app=", dl, re.M); t_sub = int(m.group(1)) if m else None
    s["t_submit"] = t_sub
    m = re.search(r"final app=\S+ state=(\S+) diag=(.{0,160})", dl); s["app_final"] = m.group(1) if m else None
    s["diag"] = m.group(2) if m else None
    m = re.findall(r"outcome=(\w+)", rl); s["outcome"] = m[-1] if m else None
    ex = rd(f"{R}/rm1.exit").split()
    if ex:
        s["rm1_exit"] = ex[0]; t_exit = int(ex[1])
        s["exit_after_submit_ms"] = t_exit - t_sub if t_sub else None
    else:
        t_exit = None; s["rm1_exit"] = None
    L = rd(glob.glob(f"{R}/logs/hadoop-*-resourcemanager-rm1.log")[0]) if glob.glob(f"{R}/logs/hadoop-*-resourcemanager-rm1.log") else ""
    m = re.search(r"Thread Thread\[([^\]]+)\] threw an Error.*\n(java\.lang\.OutOfMemoryError: [^\n]+)\n\s+at ([^\n]+)", L)
    s["oom"] = {"thread": m.group(1), "error": m.group(2), "top": m.group(3)} if m else None
    s["n_launch"] = len(re.findall(r"Launching masterappattempt", L))
    eofs = re.findall(r"Error launching (\S+)\. Got exception: ([^\n]+)\n(?:\s+at [^\n]+\n){0,3}?\s+at ([^\n]*(?:Token|Credentials|Text|WritableUtils)[^\n]*)", L)
    s["launch_errors"] = [(a[-6:], e[:90], top) for a, e, top in eofs]
    s["halt_line"] = "Halting due to Out Of Memory Error" in rd(f"{R}/rm1.out")
    s["shutdown_msg"] = "SHUTDOWN_MSG" in L
    nm = "".join(rd(p) for p in glob.glob(f"{R}/logs/*nodemanager*.log"))
    s["nm_container_starts"] = len(re.findall(r"Start request for container", nm))
    # jstat: uptime-based -> epoch via jvm-uptime-at
    up = rd(f"{R}/jvm-uptime-at.txt").split()
    js = [l.split() for l in rd(f"{R}/jstat.log").splitlines()[1:] if l.strip() and l.split()[0][0].isdigit()]
    if up and js:
        off = int(up[0]) / 1000 - float(up[1])
        rows = [(float(r[0]) + off, float(r[6]), float(r[8]), int(r[13]), int(r[15])) for r in js if len(r) >= 17]
        s["jstat_samples"] = len(rows)
        # largest single-sample increase of EU+OU (KiB) and its epoch
        best = (0, None)
        for a, b in zip(rows, rows[1:]):
            d = (b[1] + b[2]) - (a[1] + a[2])
            if d > best[0]: best = (d, b[0])
        s["max_step_KiB"] = round(best[0], 1); s["max_step_at_ms_after_submit"] = round(best[1] * 1000 - t_sub) if (best[1] and t_sub) else None
        before = [r for r in rows if t_sub and r[0] * 1000 < t_sub]
        s["max_step_baseline_KiB"] = round(max([(b[1] + b[2]) - (a[1] + a[2]) for a, b in zip(before, before[1:])] or [0]), 1)
        s["used_MiB_before_submit"] = round((before[-1][1] + before[-1][2]) / 1024, 1) if before else None
        s["used_MiB_last"] = round((rows[-1][1] + rows[-1][2]) / 1024, 1)
        s["OU_MiB_max"] = round(max(r[2] for r in rows) / 1024, 1)
        s["FGC_last"], s["YGC_last"] = rows[-1][4], rows[-1][3]
    gc = rd(f"{R}/gc-rm1.log")
    s["full_gc_alloc_failure"] = len(re.findall(r"Full GC \(Allocation Failure\)", gc))
    # probe
    pr = [l.split() for l in rd(f"{R}/probe.log").splitlines() if len(l.split()) >= 4]
    def stats(rows):
        ok = [int(r[3]) for r in rows if r[2] == "OK"]
        return {"ok": len(ok), "n": len(rows), "p50": statistics.median(ok) if ok else None,
                "p99": sorted(ok)[max(0, int(len(ok) * 0.99) - 1)] if ok else None}
    m = re.search(r"^(\d+) rm2 pid=\d* up=yes", rl, re.M); t_up2 = int(m.group(1)) if m else 10 ** 15
    if t_sub:
        cut = t_exit if t_exit else 10 ** 15
        s["probe_baseline"] = stats([r for r in pr if int(r[0]) < t_sub])
        s["probe_submit_to_exit"] = stats([r for r in pr if t_sub <= int(r[0]) < cut])
        s["probe_exit_to_restart"] = stats([r for r in pr if cut <= int(r[0]) < t_up2])
        s["probe_after_restart"] = stats([r for r in pr if int(r[0]) >= t_up2])
        errs = [int(r[0]) for r in pr if r[2] == "ERR"]
        s["probe_first_err_ms_after_submit"] = (errs[0] - t_sub) if errs else None
    # restart
    m = re.search(r"rm2 pid=\d* up=(\w+) in (\d+) ms", rl); s["rm2_up"] = (m.group(1), int(m.group(2))) if m else None
    m = re.search(r"restarted RM apps: (.{0,80})", rl); s["rm2_apps"] = m.group(1) if m else None
    s["rm_restarts"] = re.findall(r"rm(\d) exited: (exit=\d+)", rl)
    # K proxy: ReceivedBytes (sampler col 4)
    sm = [l.split() for l in rd(f"{R}/sampler.log").splitlines() if len(l.split()) >= 9]
    if sm:
        s["AMResourceLimitMB"] = sm[-1][8]; s["VmHWM_MiB"] = round(int(sm[-1][2]) / 1024)
        s["AppsSubmitted_last"], s["AppsFailed_last"] = sm[-1][5], sm[-1][6]
    da = rd(f"{R}/dump-analysis.txt")
    m = re.search(r"(\d+) bytes in dump", da); s["dump_objects_bytes"] = int(m.group(1)) if m else None
    m = re.search(r"empty = none\):\n(.*?)\n---", da, re.S)
    s["dump_big_bytearrays"] = m.group(1).replace("select a.length from [B a where a.length >= 1048576", "").strip()[:80] if m else None
    s["deleted_dumps"] = rd(f"{R}/deleted-dumps.txt").strip()
    s["dmesg_oom"] = rd(f"{R}/endpoint.txt").split("--- dmesg oom")[-1].strip()[:120]
    m = re.search(r"leftover: (\d+)", rl); s["leftover"] = m.group(1) if m else None
    return s

base = sys.argv[1]
runs = sys.argv[2:] or sorted(os.path.basename(p) for p in glob.glob(f"{base}/*") if os.path.isdir(p) and "aborted" not in p)
for r in runs:
    try:
        print(json.dumps(run_summary(f"{base}/{r}")))
    except Exception as e:
        print(json.dumps({"run": r, "error": repr(e)}))

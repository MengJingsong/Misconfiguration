"""V4 per-run summary. Usage: summarize.py <run dir>...
Prints: views (code, ms, mapsTotal), loading lines, first OutOfMemoryError (thread, location), halt line, exit file,
old gen after each full GC (MiB) between views, worst 60 s STW share (gc-jhs1.log), probe success / p50 / p99, histogram
totals and CompletedJob / TaskInfo counts, restart check."""
import re, sys, os, glob, datetime as dt, statistics

def rd(p):
    try: return open(p, errors="replace").read()
    except OSError: return ""

for R in sys.argv[1:]:
    name = os.path.basename(R.rstrip("/"))
    run = rd(R + "/run.log")
    ah = re.search(r"ARM=(\S+) HEAP=(\S+)", run); print("=" * 10, name, "|", ah.group(1, 2) if ah else "")
    t0 = None
    m = re.search(r"^(\d+) victim pid", run, re.M)
    drv = [l.split() for l in rd(R + "/driver.log").splitlines() if l.strip()]
    views = []
    for d in drv:
        i, j, s, e, code, tt = d[0], d[1], int(d[2]), int(d[3]), d[4], d[5]
        mt = d[-1].split("=")[1]
        views.append((int(i), j, s, e, code, mt))
    if views: t0 = views[0][2]
    for (i, j, s, e, code, mt) in views:
        print("  view %2d %s code=%s %6.1fs mapsTotal=%s" % (i, j[-9:], code, (e - s) / 1000, mt))
    for l in run.splitlines():
        if any(k in l for k in ("driver end", "hold done", "post:", "restart check", "loading-lines", "jhs1 exit", "up=")):
            print("  ", l[14:] if l[:13].isdigit() else l)
    log = rd(R + "/logs/jhs1.log") + rd(R + "/jhs1.out")
    oo = [l for l in log.splitlines() if "OutOfMemoryError" in l]
    print("  OOM lines:", len(oo))
    for l in oo[:3]: print("    ", l[:220])
    # first OOM with context in the JHS .log (thread name is in the log line)
    lg = rd(R + "/logs/jhs1.log").splitlines()
    for k, l in enumerate(lg):
        if "OutOfMemoryError" in l:
            ctx = [x for x in lg[max(0, k - 2):k + 12] if x.strip()]
            print("   first-OOM context:"); [print("      ", x[:200]) for x in ctx]; break
    for l in lg:
        if "Halting" in l or "Thread Thread[" in l: print("   ", l[:200]); break
    # GC
    g = rd(R + "/gc-jhs1.log")
    iv = []
    for mm in re.finditer(r"(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{3})([+-]\d{4}): [\d.]+: Total time for which application threads were stopped: ([\d.]+) seconds", g):
        t = dt.datetime.strptime(mm[1] + mm[2], "%Y-%m-%dT%H:%M:%S.%f%z").timestamp(); d = float(mm[3]); iv.append((t - d, t))
    best, bw = 0.0, None
    for (s0, _) in iv:
        w1 = s0 + 60; cov = sum(max(0.0, min(e, w1) - max(s, s0)) for (s, e) in iv if e > s0 and s < w1)
        if cov > best: best, bw = cov, s0
    fulls = [(dt.datetime.strptime(x[0] + x[1], "%Y-%m-%dT%H:%M:%S.%f%z").timestamp(), int(x[2]) // 1024, int(x[3]) // 1024)
             for x in re.findall(r"(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{3})([+-]\d{4}): [\d.]+: \[Full GC.*?\[ParOldGen: \d+K->(\d+)K\((\d+)K\)\]", g)]
    print("  full GCs: %d; worst 60 s STW = %.1f s (%.0f %%)" % (len(fulls), best, best / 60 * 100))
    if views and fulls:
        bounds = [v[2] / 1000 for v in views] + [1e18]
        seg = []
        for k in range(len(views)):
            fs = [f for f in fulls if bounds[k] <= f[0] < bounds[k + 1]]
            seg.append("v%d:%s" % (k + 1, ",".join(str(f[1]) for f in fs[-3:]) if fs else "-"))
        print("  old-after-fullGC MiB (last 3 per view interval; OldMax %s MiB):" % (fulls[0][2]), " ".join(seg))
    # probe
    pr = [l.split() for l in rd(R + "/probe.log").splitlines() if len(l.split()) >= 4]
    if pr:
        ok = [float(p[3]) for p in pr if p[2] == "200"]
        print("  probe: %d/%d ok (%.1f %%), p50 %.3f s p99 %.3f s, first failure %s" % (
            len(ok), len(pr), 100 * len(ok) / len(pr), statistics.median(ok) if ok else -1,
            sorted(ok)[int(0.99 * (len(ok) - 1))] if ok else -1,
            next(((int(p[0]) - (t0 or int(p[0]))) / 1000 for p in pr if p[2] != "200"), None)))
    for h in sorted(glob.glob(R + "/histo-*.txt")):
        t = rd(h); tot = re.search(r"Total\s+(\d+)\s+(\d+)", t)
        def c(cls):
            mm = re.search(r"\s(\d+)\s+(\d+)\s+" + re.escape(cls) + r"\s*$", t, re.M); return mm[1] if mm else "0"
        print("  %s total %.1f MiB; CompletedJob %s TaskInfo %s CompletedTask %s" % (os.path.basename(h),
              int(tot[2]) / 2**20 if tot else -1, c("org.apache.hadoop.mapreduce.v2.hs.CompletedJob"),
              c("org.apache.hadoop.mapreduce.jobhistory.JobHistoryParser$TaskInfo"), c("org.apache.hadoop.mapreduce.v2.hs.CompletedTask")))
    rss = [l.split() for l in rd(R + "/rss.log").splitlines() if len(l.split()) == 3]
    if rss: print("  VmHWM %.0f MiB" % (max(int(x[2]) for x in rss) / 1024))
    for d in glob.glob(R + "/*.hprof"): print("  dump", os.path.basename(d), os.path.getsize(d))
    print("  dmesg lines:", len(rd(R + "/dmesg.run").splitlines()))

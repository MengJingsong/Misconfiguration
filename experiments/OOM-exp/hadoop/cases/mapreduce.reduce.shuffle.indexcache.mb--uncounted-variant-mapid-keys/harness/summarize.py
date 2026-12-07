#!/usr/bin/env python3
# B8: one JSON line per run folder (usage: summarize.py <run dir> ...). Reads run.log, attacker.log, endpoint.txt,
# dump-analysis.txt, histo-*.txt, nm-gc.log, jstat.log, probe.log, victim*.log.
import json, os, re, sys, datetime

def rd(p):
    try: return open(p, errors="replace").read()
    except OSError: return ""

def histo(p):
    t = rd(p); d = {}
    for l in t.splitlines():
        s = l.split()
        if len(s) >= 4 and s[0].endswith(":"): d[s[3]] = (int(s[1]), int(s[2]))
        if l.startswith("Total"): d["Total"] = (int(s[1]), int(s[2]))
    if not d: return None
    g = lambda k: d.get(k, (0, 0))
    return {"IndexInformation": g("org.apache.hadoop.mapred.IndexCache$IndexInformation")[0],
            "charArr_bytes": g("[C")[1], "total_bytes": g("Total")[1]}

def stw(p):
    # max share of wall time in stop-the-world pauses over any 60 s window (PrintGCApplicationStoppedTime)
    ev = []
    for l in rd(p).splitlines():
        m = re.match(r"(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d+)[-+]\d{4}: .*Total time for which application threads were stopped: ([\d.]+) seconds", l)
        if m:
            t = datetime.datetime.strptime(m.group(1), "%Y-%m-%dT%H:%M:%S.%f").timestamp()
            ev.append((t, float(m.group(2))))
    best = (0.0, None); j = 0; s = 0.0
    for i, (t, d) in enumerate(ev):
        s += d
        while ev[j][0] < t - 60: s -= ev[j][1]; j += 1
        if s / 60 > best[0]: best = (s / 60, t)
    full = sum(1 for l in rd(p).splitlines() if "Full GC" in l)
    return {"max_stw_share_60s": round(best[0], 3), "full_gcs": full}

def jstat_peak(p):
    peak = 0.0
    for l in rd(p).splitlines():
        s = l.split()
        if len(s) > 10 and s[0][0].isdigit():
            try: peak = max(peak, float(s[3]) + float(s[4]) + float(s[6]) + float(s[8]))
            except ValueError: pass
    return round(peak / 1024, 1)  # MiB used (S0U+S1U+EU+OU)

for R in sys.argv[1:]:
    run = os.path.basename(R.rstrip("/"))
    rl = rd(f"{R}/run.log"); al = rd(f"{R}/attacker.log"); ep = rd(f"{R}/endpoint.txt"); da = rd(f"{R}/dump-analysis.txt")
    o = {"run": run}
    m = re.search(r"ARM=(\S+) HEAP=(\S+) MODE=(\S+) FMODE=(\S+) LEN=(\d+) KEYS=(\d+)", rl)
    if m: o.update(arm=m.group(1), heap=m.group(2), fmode=m.group(4), L=int(m.group(5)), keys=int(m.group(6)))
    m = re.search(r"MaxHeapSize=(\d+)", rl); o["MaxHeapSize"] = int(m.group(1)) if m else None
    tot = re.findall(r"TOTAL (.*)", al)
    if tot: o["attacker"] = dict(kv.split("=") for kv in tot[-1].split())
    m = re.search(r"FIRST FAILURE (.*)", al); o["first_failure"] = m.group(1)[:200] if m else None
    rates = [int(x) for x in re.findall(r"rps=(\d+)", al) if int(x) > 0]
    o["rps_median"] = sorted(rates)[len(rates) // 2] if rates else None
    m = re.search(r"attack end after (\d+) ms", rl); o["attack_ms"] = int(m.group(1)) if m else None
    m = re.search(r"victim NM=(\S+) ?(.*)", rl); o["nm"] = (m.group(1) + " " + m.group(2)).strip() if m else None
    m = re.search(r"\n\d+-(\S+ \S+) ERROR .*?Thread (Thread\[[^\]]*\]) threw an Error.*\n\d+[:-](java\.lang\.OutOfMemoryError: [^\n]*)", ep)
    if m: o["first_oom"] = {"time": m.group(1), "thread": m.group(2), "error": m.group(3)}
    else:
        m = re.search(r"\n\d+[-:](\S+ \S+) \S+ (.*)\n(?:.*\n)?\d+[:-](java\.lang\.OutOfMemoryError: [^\n]*)", ep)
        o["first_oom"] = {"time": m.group(1), "context": m.group(2)[:160], "error": m.group(3)} if m else None
    o["oom_lines_nmlog"] = len(re.findall(r"OutOfMemoryError", rd(f"{R}/logs/nm.log")))
    o["halting"] = "Halting due to Out Of Memory Error" in ep
    o["histos"] = {f[6:-4]: histo(f"{R}/{f}") for f in sorted(os.listdir(R)) if f.startswith("histo-")} if os.path.isdir(R) else {}
    if da:
        g = lambda pat: (re.search(pat, da) or [None, None])[1]
        o["dump"] = {"size": g(r"size (\d+)"), "charL": g(r"it\.length == \d+'\)\) ([\d.]+)"),
                     "IndexInformation": g(r"IndexInformation', false\)\) ([\d.]+)"),
                     "K_C_count_queue": g(r"from org\.apache\.hadoop\.mapred\.IndexCache x (\[[^\]]*\])"),
                     "dump_bytes": g(r"objects, (\d+) bytes in dump")}
    o["gc"] = stw(f"{R}/nm-gc.log"); o["jstat_peak_used_MiB"] = jstat_peak(f"{R}/jstat.log")
    o["victim_jobs"] = [re.sub(r"\s+", " ", x)[:200] for x in re.findall(r"victim job \d rc=\d+ in \d+ ms: ([^\n]*)", rl)]
    pr = rd(f"{R}/probe.log").splitlines()
    nm = [l.split() for l in pr if " nm " in l]
    o["probe"] = {"n": len(nm), "non200": sum(1 for s in nm if s[2] != "200"), "max_ms": max((int(s[3]) for s in nm), default=None)}
    o["netty_workers"] = rd(f"{R}/netty-workers.txt").strip() or None
    print(json.dumps(o))

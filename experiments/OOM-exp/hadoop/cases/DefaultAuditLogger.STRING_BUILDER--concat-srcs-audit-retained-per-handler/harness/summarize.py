#!/usr/bin/env python3
"""U2: one summary line per run folder. Usage: python3 -I summarize.py <run-dir> ..."""
import json, os, re, sys
def rd(p):
    try: return open(p, errors="replace").read()
    except OSError: return ""
def one(R):
    s = {"run": os.path.basename(R.rstrip("/"))}
    m = re.search(r"ARM=(\S+) HEAP=(\S+) CHAR=(\S+) WIRE=(\S+)", rd(R + "/run.log"))
    if m: s.update(arm=m[1], heap=m[2], char=m[3], W=int(m[4]))
    calls = [json.loads(l) for l in rd(R + "/attack-main.jsonl").splitlines() if l.startswith('{"i"')]
    s["calls"] = len(calls)
    s["k"] = next((c["i"] for c in calls if c["oom"]), None)
    s["seq"] = " ".join("%s%s" % (c["handlers"].split(":")[0] if c["handlers"] else "?",
                                  "O" if c["oom"] else ("A" if "AccessControl" in c["cls"] else "F" if "FileNotFound" in c["cls"] else "x"))
                        for c in calls)
    s["fat_ace"] = calls[-1]["fat"] if calls else ""
    s["call_ms"] = [c["ms"] for c in calls]
    s["W_seq"] = sorted(set(c["W"] for c in calls), reverse=True)
    L = rd(next((R + "/logs/" + f for f in os.listdir(R + "/logs") if f.endswith(".log") and "namenode" in f), "/dev/null"))
    i = L.find("java.lang.OutOfMemoryError")
    if i >= 0:
        head = L[L.rfind("\n", 0, L.rfind("\n", 0, i)) + 1:i]
        th = re.search(r"(IPC Server handler \d+|[\w\- #]+?) (on default port|$)", head)
        s["oom_thread"] = th[1] if th else head[-120:]
        frames = re.findall(r"\tat (\S+)", L[i:i + 4000])[:6]
        s["oom_frames"] = [f for f in frames if "hadoop" in f or "commons" in f][:2]
    s["n_oom_log"] = L.count("java.lang.OutOfMemoryError")
    s["writelock_lines"] = len(re.findall(r"write lock held|Longest write-lock", L))
    s["nn_log_bytes"] = len(L)
    ep = rd(R + "/endpoint.txt"); s["victim"] = (re.search(r"victim=(\w+)", ep) or [0, None])[1]
    s["handler_death"] = "Exception in thread \"IPC Server handler" in ep
    s["live_handlers"] = (re.search(r"live handlers: (\d+)", rd(R + "/run.log")) or [0, None])[1]
    g = rd(R + "/gc.log")
    fulls = re.findall(r"Full GC \(([^)]+)\).*?\] (\d+)K->(\d+)K\((\d+)K\)", g)
    nonhist = [f for f in fulls if "Heap Inspection" not in f[0]]
    s["fullgc_after_MiB_last_attack"] = round(int(nonhist[-1][2]) / 1024, 1) if nonhist else None
    hist = [f for f in fulls if "Heap Inspection" in f[0]]
    s["heap_after_hist_MiB"] = [round(int(f[2]) / 1024, 1) for f in hist]
    for tag in ("end", "live-end"):
        h = rd(R + "/histo-%s.txt" % tag)
        c = re.search(r"\n\s+\d+:\s+\d+\s+(\d+)\s+\[C\n", h); t = re.search(r"Total\s+\d+\s+(\d+)", h)
        s["histo_" + tag] = {"C": int(c[1]) if c else None, "total": int(t[1]) if t else None}
    mh = re.search(r"MaxHeapSize\D*(\d+)", rd(R + "/vmflags.txt")); s["MaxHeapSize"] = int(mh[1]) if mh else None
    s["swap_max"] = (re.search(r"memory.swap.max (\S+)", rd(R + "/env.txt")) or [0, None])[1]
    pr = [l.split() for l in rd(R + "/probe.log").splitlines() if len(l.split()) >= 4]
    ok = sorted(int(p[3]) for p in pr if p[2] == "OK")
    s["probe"] = {"n": len(pr), "ok": len(ok), "p50": ok[len(ok) // 2] if ok else None,
                  "p99": ok[int(len(ok) * .99)] if ok else None, "max": ok[-1] if ok else None}
    sw = [l.split() for l in rd(R + "/sampler.log").splitlines()]
    s["vmswap_kB_max"] = max((int(x[2]) for x in sw if len(x) > 2 and x[2].isdigit()), default=None)
    s["dumps"] = [f for f in os.listdir(R) if f.endswith(".hprof")]
    return s
for R in sys.argv[1:]:
    print(json.dumps(one(R)))

#!/usr/bin/env python3
"""U4: one summary line per run folder. Usage: python3 -I summarize.py <run-dir> ..."""
import glob, json, os, re, sys
def rd(p):
    try: return open(p, errors="replace").read()
    except OSError: return ""
def jl(p):
    out = []
    for l in rd(p).splitlines():
        try: out.append(json.loads(l))
        except ValueError: pass
    return out
def histo(p):
    h = rd(p)
    c = re.search(r"\n\s*\d+:\s+(\d+)\s+(\d+)\s+\[C\n", h); t = re.search(r"Total\s+(\d+)\s+(\d+)", h)
    b = re.search(r"\n\s*\d+:\s+(\d+)\s+(\d+)\s+\[B\n", h)
    return {"C_MB": round(int(c[2]) / 1e6, 2) if c else None, "C_n": int(c[1]) if c else None,
            "B_MB": round(int(b[2]) / 1e6, 2) if b else None, "total_MB": round(int(t[2]) / 1e6, 2) if t else None}
def gcfull(p):
    g = rd(p)
    fulls = re.findall(r"(\d\d:\d\d:\d\d)\.\d+[+-]\d{4}: [\d.]+: \[Full GC \(([^)]+)\).*?\] (\d+)K->(\d+)K\((\d+)K\)", g)
    allg = re.findall(r"\] (\d+)K->(\d+)K\((\d+)K\), [\d.]+ secs\]", g)
    return fulls, allg
def one(R):
    s = {"run": os.path.basename(R.rstrip("/"))}
    m = re.search(r"ARM=(\S+) HEAP=(\S+) MODE=(\S+) AMODE=(\S+)", rd(R + "/run.log"))
    if m: s.update(arm=m[1], heap=m[2], mode=m[3], amode=m[4])
    mh = re.search(r"MaxHeapSize\D*(\d+)", rd(R + "/vmflags.txt")); s["MaxHeapSize"] = int(mh[1]) if mh else None
    tot = 0
    for f in sorted(glob.glob(R + "/attack-*.jsonl")):
        tag = os.path.basename(f)[7:-6]; L = jl(f)
        calls = [c for c in L if "i" in c]
        if not calls and not any("remove" in c or "check" in c for c in L): continue
        a = {"calls": len(calls), "ok": sum(c["cls"] == "OK" for c in calls)}
        first = next((c for c in calls if c["oom"] or c["conn"]), None)
        if first: a["k"] = first["i"]; a["k_cum"] = tot + first["i"]; a["k_cls"] = first["cls"]; a["k_msg"] = first["msg"][:120]
        a["classes"] = sorted(set(c["cls"] for c in calls))
        if calls:
            ms = sorted(c["ms"] for c in calls if c["cls"] == "OK")
            if ms: a["ok_ms_p50"] = ms[len(ms) // 2]; a["ok_ms_max"] = ms[-1]
            a["ser"] = sorted(set(c["ser"] for c in calls))[:3]
            if len(calls) <= 60: a["seq"] = "".join("." if c["cls"] == "OK" else "O" if c["oom"] else "C" if c["conn"] else "x" for c in calls)
        for c in L:
            if "check" in c: a["check_" + c["check"]] = {k: c.get(k) for k in ("namedAccess", "namedDefault", "nameLengths", "err")}
            if "remove" in c: a["remove"] = {"removeAcl": c["removeAcl"], "delete": c["delete"]}
            if "done" in c: a["done"] = {k: c.get(k) for k in ("calls", "ok", "err", "oomReplies", "connErr", "stop")}
        s["atk_" + tag] = a; tot += a["ok"]
    L = rd(next(iter(glob.glob(R + "/logs/hadoop-*-namenode-*.log")), "/dev/null"))
    i = L.find("java.lang.OutOfMemoryError")
    if i >= 0:
        ls = L.rfind("\n", 0, i); head = L[L.rfind("\n", 0, ls - 1) + 1:i]
        th = re.search(r"\[([^\]]+)\] (?:WARN|ERROR|INFO|FATAL)", head)
        s["oom_first_ctx"] = head[-260:].replace("\n", " | ")
        s["oom_frames"] = re.findall(r"\tat (\S+)", L[i:i + 6000])[:8]
    s["n_oom_log"] = L.count("java.lang.OutOfMemoryError")
    for k, pat in (("sync_fail", "Could not sync enough journals"), ("write_op_failed", "write op failed"), ("read_selector", "Bug in read selector"),
                   ("exit_status", "Exiting with status"), ("map_full", "serial number map is full"), ("edit_logging_exc", "Exception while edit logging")):
        s[k] = L.count(pat)
    s["startups"] = [x for x in re.findall(r"NN #\d+ [^\n]*(?:ready|exited)[^\n]*", rd(R + "/run.log"))]
    ep = rd(R + "/endpoint.txt"); s["victim"] = (re.search(r"victim=(\w+)", ep) or [0, None])[1]
    s["handler_death"] = "Exception in thread \"IPC Server handler" in ep
    s["live_handlers"] = (re.search(r"live handlers: (\d+)", rd(R + "/run.log")) or [0, None])[1]
    for gl in sorted(glob.glob(R + "/gc*.log")):
        fulls, allg = gcfull(gl); tag = os.path.basename(gl)[:-4]
        nonh = [f for f in fulls if "Heap Inspection" not in f[1] and "Heap Dump" not in f[1]]
        s[tag] = {"fullGCs": len(nonh), "full_after_MiB": [round(int(f[3]) / 1024) for f in nonh][-6:],
                  "peak_before_MiB": round(max((int(x[0]) for x in allg), default=0) / 1024),
                  "hist_after_MiB": [round(int(f[3]) / 1024, 1) for f in fulls if "Heap Inspection" in f[1]]}
    for f in sorted(glob.glob(R + "/histo-*.txt")): s[os.path.basename(f)[:-4]] = histo(f)
    pr = [l.split() for l in rd(R + "/probe.log").splitlines() if len(l.split()) >= 11 and l[0].isdigit()]
    p = {"rounds": len(pr)}
    for k, idx in (("gfs", 3), ("mkdel", 6), ("acl", 9)):
        ok = sorted(int(x[idx + 1]) for x in pr if x[idx] == "OK")
        p[k] = {"ok": len(ok), "p50": ok[len(ok) // 2] if ok else None, "p99": ok[int(len(ok) * .99)] if ok else None, "max": ok[-1] if ok else None}
    errs = [l for l in rd(R + "/probe.log").splitlines() if " ERR " in l]
    p["first_err"] = errs[0][:220] if errs else None
    s["probe"] = p
    sw = [l.split() for l in rd(R + "/sampler.log").splitlines()]
    rb = [int(float(x[4])) for x in sw if len(x) > 4 and re.match(r"^[0-9.E]+$", x[4])]
    s["ReceivedBytes_max"] = max(rb) if rb else None
    s["rss_max_MiB"] = round(max((int(x[2]) for x in sw if len(x) > 2 and x[2].isdigit()), default=0) / 1024)
    s["vmswap_kB_max"] = max((int(x[3]) for x in sw if len(x) > 3 and x[3].isdigit()), default=None)
    oev = {}
    for f in glob.glob(R + "/oev-*.txt"):
        for mm in re.finditer(r"(OP_\w+)\s*\(\s*\d+\s*\):\s*(\d+)", rd(f)): oev[mm[1]] = oev.get(mm[1], 0) + int(mm[2])
    s["oev_SET_ACL"] = oev.get("OP_SET_ACL"); s["oev_REMOVE_ACL"] = oev.get("OP_REMOVE_ACL")
    es = re.findall(r"\s(\d+) \w+ +\d+ [\d:]+ (edits_\S+)", rd(R + "/edits-sizes.txt"))
    s["edits_bytes"] = sum(int(x[0]) for x in es)
    s["dumps"] = rd(R + "/deleted-dumps.txt").split("\n")[:-1]
    return s
for R in sys.argv[1:]:
    print(json.dumps(one(R)))

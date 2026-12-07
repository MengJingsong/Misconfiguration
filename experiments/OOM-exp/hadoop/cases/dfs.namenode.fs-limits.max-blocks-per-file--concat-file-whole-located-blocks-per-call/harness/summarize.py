"""B9 per-run summary: attacker calls by status/n, first OOM reply, probe success during attack and recovery,
heap after full GC (gc.log), GetBlockLocations delta (sampler). Usage: summarize.py <run dir>. Prints one JSON line."""
import json, re, sys, os, datetime as dt
R = sys.argv[1]
out = {"run": os.path.basename(R)}
log = open(R + "/run.log").read()
m = re.search(r"^(\d+\.\d+) attacker start", log, re.M)
ts = float(m[1]) if m else None
m = re.search(r"^(\d+\.\d+) attacker stopped", log, re.M)
tstop = float(m[1]) if m else None
m = re.search(r"^(\d+\.\d+) endpoint seen", log, re.M)
te = float(m[1]) if m else None
out["endpoint_after_s"] = round(te - ts, 1) if te and ts else None
calls = []; ev = {}
af = R + "/attack-main.jsonl"
if os.path.exists(af):
    for line in open(af):
        try: j = json.loads(line)
        except Exception: continue
        ev[j["ev"]] = ev.get(j["ev"], 0) + 1
        if j["ev"] == "call": calls.append(j)
        if j["ev"] == "decoded": out["decoded"] = {k: j[k] for k in ("blocks", "fileLength", "serialized_per_block") if k in j}
out["events"] = ev
by = {}
for c in calls:
    k = c.get("status", "?") + ("/" + c["exc"] if "exc" in c else "") + ("" if c.get("ok", True) else "/" + c.get("root", ""))
    by[k] = by.get(k, 0) + 1
out["calls_by_outcome"] = by
oomc = [c for c in calls if "OutOfMemoryError" in c.get("exc", "") + c.get("msg", "")]
if oomc:
    f = min(oomc, key=lambda c: c["t"])
    out["first_oom_reply"] = {"t_after_start_s": round(f["t"] / 1000 - ts, 1) if ts else None, "n": f.get("n"), "step": f.get("step")}
    out["oom_reply_n"] = sorted(set(c.get("n") for c in oomc))
succ = [c for c in calls if c.get("status") == "SUCCESS" or c.get("ok") is True]
if succ:
    ms = sorted(c["ms"] for c in succ)
    out["success_ms_p50_max"] = [ms[len(ms) // 2], ms[-1]]
    out["success_len"] = sorted(set(c.get("len") for c in succ))[:3]
    steps = {}
    for c in succ: steps[c.get("n")] = steps.get(c.get("n"), 0) + 1
    out["success_by_n"] = steps
# probe
pr = []
for line in open(R + "/probe.log", errors="replace"):
    p = line.split()
    if len(p) >= 3: pr.append((int(p[0]) / 1000, p[2], int(p[3]) if p[3].isdigit() else 0))
def win(a, b):
    w = [x for x in pr if a <= x[0] < b]
    ok = sum(1 for x in w if x[1] == "OK")
    lat = sorted(x[2] for x in w if x[1] == "OK")
    return {"ok": ok, "n": len(w), "p99_ms": lat[int(len(lat) * 0.99) - 1] if lat else None}
if ts and tstop:
    out["probe_attack"] = win(ts, tstop)
    out["probe_recovery"] = win(tstop, tstop + 130)
    out["probe_recovery_last60"] = win(tstop + 60, tstop + 130)
# heap after full GC
g = open(R + "/gc.log", errors="replace").read() if os.path.exists(R + "/gc.log") else ""
fulls = re.findall(r"(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{3})[+-]\d{4}: [\d.]+: \[Full GC \(([^)]+)\).*?\] (\d+)K->(\d+)K\((\d+)K\)", g)
if fulls:
    out["full_gcs"] = len(fulls)
    out["max_after_full_MiB"] = max(int(f[3]) for f in fulls) // 1024
    out["last_full"] = [fulls[-1][0][11:19], fulls[-1][1][:14], int(fulls[-1][3]) // 1024]
# sampler GetBlockLocations / GetListingOps deltas
s = [l.split() for l in open(R + "/sampler.log") if len(l.split()) >= 8]
def num(x):
    try: return float(x)
    except Exception: return None
if s:
    gb = [num(x[6]) for x in s if num(x[6]) is not None]; gl = [num(x[7]) for x in s if num(x[7]) is not None]
    sb = [num(x[2]) for x in s if num(x[2]) is not None]
    rss = [num(x[1]) for x in s if num(x[1]) is not None]
    if gb: out["GetBlockLocations"] = int(max(gb) - min(gb))
    if gl: out["GetListingOps"] = int(max(gl) - min(gl))
    if sb: out["SentBytes_MB"] = round((max(sb) - min(sb)) / 1e6, 1)
    if rss: out["max_RSS_MiB"] = int(max(rss) // 1024)
print(json.dumps(out))

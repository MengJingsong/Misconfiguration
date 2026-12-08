"""B30 per-run summary (S1's summarize.py + the B30 §2.6 retained-tree ledger at the end): attacker calls by outcome, waves, first OOM reply, decoded response, probe
success during attack and recovery, heap after full GC (gc.log), peak used heap (jstat), GetListingOps /
FilesInGetListingOps deltas (sampler), handler overlap (overlap.log), D1 classes in the endpoint/end histograms.
Usage: summarize.py <run dir>. Prints one JSON line."""
import json, re, sys, os
R = sys.argv[1]
out = {"run": os.path.basename(R)}
log = open(R + "/run.log").read()
def ts_of(pat):
    m = re.search(r"^(\d+\.\d+) " + pat, log, re.M)
    return float(m[1]) if m else None
ts, tstop, te = ts_of("attacker start"), ts_of("attacker stopped"), ts_of("endpoint seen")
out["endpoint_after_s"] = round(te - ts, 1) if te and ts else None
calls = []; ev = {}
af = R + "/attack-main.jsonl"
if os.path.exists(af):
    for line in open(af, errors="replace"):
        try: j = json.loads(line)
        except Exception: continue
        ev[j["ev"]] = ev.get(j["ev"], 0) + 1
        if j["ev"] == "call": calls.append(j)
        if j["ev"] == "decoded": out["decoded"] = {k: v for k, v in j.items() if k not in ("t", "ev")}
        if j["ev"] == "iterated": out["iterated"] = {k: v for k, v in j.items() if k not in ("t", "ev")}
out["events"] = ev
by = {}
for c in calls:
    if "status" in c:
        k = c["status"] + ("/" + c["exc"] if "exc" in c else "")
    else:
        k = ("ok" if c.get("ok") else "fail/" + c.get("root", "")[:90])
    by[k] = by.get(k, 0) + 1
out["calls_by_outcome"] = by
waves = {}
for c in calls:
    if "wave" in c: waves.setdefault(c["wave"], []).append(c)
if waves:
    out["waves_completed"] = len(waves)
    spreads = [max(x["t0"] for x in w) - min(x["t0"] for x in w) for w in waves.values() if len(w) > 1]
    if spreads: out["wave_send_spread_ms_max"] = max(spreads)
oomc = [c for c in calls if "OutOfMemoryError" in c.get("exc", "") + c.get("msg", "") + c.get("root", "") + c.get("err", "")]
if oomc:
    f = min(oomc, key=lambda c: c["t"])
    out["first_oom_reply"] = {"t_after_start_s": round(f["t"] / 1000 - ts, 1) if ts else None, "wave": f.get("wave")}
    out["oom_replies"] = len(oomc)
    out["oom_reply_waves"] = sorted(set(c.get("wave") for c in oomc if "wave" in c))[:10]
succ = [c for c in calls if c.get("status") == "SUCCESS" or c.get("ok") is True]
if succ:
    ms = sorted(c["ms"] for c in succ)
    out["success_ms_p50_max"] = [ms[len(ms) // 2], ms[-1]]
    out["success_len"] = sorted(set(c.get("len") for c in succ if "len" in c))[:3]
    if waves:
        out["success_waves"] = sorted(set(c.get("wave") for c in succ))[:5]
# probe
pr = []
for line in open(R + "/probe.log", errors="replace"):
    p = line.split()
    if len(p) >= 4: pr.append((int(p[0]) / 1000, p[2], int(p[3]) if p[3].isdigit() else 0))
def win(a, b):
    w = [x for x in pr if a <= x[0] < b]
    ok = sum(1 for x in w if x[1] == "OK")
    lat = sorted(x[2] for x in w if x[1] == "OK")
    return {"ok": ok, "n": len(w), "p50_ms": lat[len(lat) // 2] if lat else None, "p99_ms": lat[max(0, int(len(lat) * 0.99) - 1)] if lat else None}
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
# jstat peak used heap (S0U S1U EU OU columns)
if os.path.exists(R + "/jstat.log"):
    hdr = None; peak = 0; peak_ou = 0
    for line in open(R + "/jstat.log", errors="replace"):
        p = line.split()
        if p and p[0] == "Timestamp": hdr = p; continue
        if not hdr or len(p) != len(hdr): continue
        try:
            d = dict(zip(hdr, map(float, p)))
            used = d["S0U"] + d["S1U"] + d["EU"] + d["OU"]
            peak = max(peak, used); peak_ou = max(peak_ou, d["OU"])
            out["heap_capacity_MiB"] = int((d["S0C"] + d["S1C"] + d["EC"] + d["OC"]) // 1024)
        except Exception: pass
    out["peak_used_MiB"] = int(peak // 1024); out["peak_old_MiB"] = int(peak_ou // 1024)
# sampler deltas
def num(x):
    try: return float(x)
    except Exception: return None
s = [l.split() for l in open(R + "/sampler.log", errors="replace") if len(l.split()) >= 8]
if s:
    for idx, name in ((6, "GetListingOps"), (7, "FilesInGetListingOps")):
        v = [num(x[idx]) for x in s if num(x[idx]) is not None]
        if v: out[name] = int(max(v) - min(v))
    sb = [num(x[2]) for x in s if num(x[2]) is not None]
    if sb: out["SentBytes_GB"] = round((max(sb) - min(sb)) / 1e9, 2)
    rss = [num(x[1]) for x in s if num(x[1]) is not None]
    if rss: out["max_RSS_MiB"] = int(max(rss) // 1024)
# overlap
if os.path.exists(R + "/overlap.log"):
    best = None
    for line in open(R + "/overlap.log", errors="replace"):
        d = dict(kv.split("=") for kv in line.split()[1:] if "=" in kv)
        try:
            busy = sum(int(d.get(k, 0)) for k in ("build", "convert", "serialize", "write"))
            inb = sum(int(d.get(k, 0)) for k in ("build", "convert", "serialize"))
        except Exception: continue
        if best is None or inb > best[0]: best = (inb, busy, line.strip())
    if best: out["overlap_max_in_build_convert_serialize"] = best[0]; out["overlap_max_line"] = best[2]
# D1 classes in histograms
D1 = {"LocatedBlock": "org.apache.hadoop.hdfs.protocol.LocatedBlock", "DIWS": "org.apache.hadoop.hdfs.protocol.DatanodeInfoWithStorage",
      "LBP": "org.apache.hadoop.hdfs.protocol.proto.HdfsProtos$LocatedBlockProto",
      "DIP": "org.apache.hadoop.hdfs.protocol.proto.HdfsProtos$DatanodeInfoProto"}
for tag in ("endpoint", "end", "base"):
    f = R + "/histo-%s.txt" % tag
    if not os.path.exists(f): continue
    h = {}; total = None
    for line in open(f, errors="replace"):
        p = line.split()
        if len(p) == 4 and p[0].endswith(":"): h[p[3]] = (int(p[1]), int(p[2]))
        if p and p[0] == "Total" and len(p) >= 3: total = int(p[2])
    out["histo_" + tag] = {"total_MB": round(total / 1e6, 1) if total else None,
                           **{k: h.get(v, (0, 0))[0] for k, v in D1.items()},
                           "D1_MB": round(sum(h.get(v, (0, 0))[1] for v in D1.values()) / 1e6, 1)}
# B30 §2.6 retained-tree ledger (D7): n_ans = SUCCESS attack responses before the first OOM (A2 timer oom-first.txt, else
# the run log's "endpoint seen"); L_b / L_p = live LocatedBlock / LocatedBlockProto at the endpoint (histo-endpoint);
# h_c = handlers converting or serializing in the endpoint thread dump; R_t = max(0, L_p - h_c x 1e6) blocks, x 763 B;
# share of the live heap (histo-endpoint total). Attribution rule: counts for B30 if n_ans = 0 or R_t bytes <= 20 %.
N = 1_000_000; PB = 763
oom_ms = None
if os.path.exists(R + "/oom-first.txt"):
    m = re.search(r"epoch_ms (\d+)", open(R + "/oom-first.txt").read())
    if m: oom_ms = int(m[1])
# note N4: with a heap dump HotSpot writes the dump before it runs onoom.sh, so the A2 timer is late by the dump time; the
# first OOM is then the run log's "endpoint seen" (the .out's OutOfMemoryError line, polled every 1 s): take the earlier one
if te and (oom_ms is None or te * 1000 < oom_ms): oom_ms = int(te * 1000)
if oom_ms:
    out["first_oom_after_s"] = round(oom_ms / 1000 - ts, 1) if ts else None
    led = {"n_ans": sum(1 for c in succ if c["t"] < oom_ms)}
    he = out.get("histo_endpoint")
    if he:
        led["L_b"] = he["LocatedBlock"]; led["L_p"] = he["LBP"]
        led["L_b_calls"] = round(he["LocatedBlock"] / N, 2); led["L_p_calls"] = round(he["LBP"] / N, 2)
        hc = 0
        if os.path.exists(R + "/threads-endpoint.txt"):
            for b in re.split(r"\n(?=\")", open(R + "/threads-endpoint.txt", errors="replace").read()):
                if b.startswith('"IPC Server handler') and "FSNamesystem.getBatchedListing" not in b and (
                        "ServerSideTranslatorPB.getBatchedListing" in b or "setupResponse" in b):
                    hc += 1
        led["h_c"] = hc
        rt = max(0, he["LBP"] - hc * N)
        led["R_t_blocks"] = rt; led["R_t_MB"] = round(rt * PB / 1e6, 1)
        if he.get("total_MB"):
            led["R_t_share"] = round(rt * PB / 1e6 / he["total_MB"], 3)
        led["counts_for_B30"] = led["n_ans"] == 0 or led.get("R_t_share", 1) <= 0.20
    out["ledger"] = led
print(json.dumps(out))

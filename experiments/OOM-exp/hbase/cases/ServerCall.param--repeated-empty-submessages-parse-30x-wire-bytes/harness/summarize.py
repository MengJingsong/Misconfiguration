#!/usr/bin/env python3
"""One JSON line per hbase:B4 run folder: summarize.py <run-dir>...
Endpoint, timing (relative to the last frame byte = ALL_SENT), K (queueSize, receivedBytes), U (jstat old gen and heap,
GC log), attribution (jstack threads in mergeFrom), observer (other user's service), responses."""
import glob, json, re, sys


def lines(p):
    try:
        return open(p, errors="replace").read().splitlines()
    except OSError:
        return []


def histo_total(p):
    ls = lines(p)
    if ls and ls[-1].split() and ls[-1].split()[0] == "Total":
        return int(ls[-1].split()[-1])
    return None


for R in sys.argv[1:]:
    s = {"run": R.rstrip("/").split("/")[-1]}
    rl = lines(f"{R}/run.log")
    for ln in rl:
        if ln.startswith("RUN "):
            s["spec"] = ln.split(" start=")[0][4:]
        m = re.match(r"VICTIM_GONE t=(\d+)", ln)
        if m:
            s["gone"] = int(m.group(1))
        if ln.startswith("VICTIM alive at end"):
            s["aliveEnd"] = True
        if ln.startswith("VICTIM dead at end"):
            s["aliveEnd"] = False
        m = re.match(r"STEP (\d+)/\d+ .* t=(\d+)", ln)
        if m:
            s.setdefault("stepT", []).append(int(m.group(2)))
    s["B_pre"] = histo_total(f"{R}/histo-pre.txt")
    s["live_post"] = histo_total(f"{R}/histo-post.txt")
    cl = lines(f"{R}/client.log")
    sent = [int(x.split()[0]) for x in cl if " ALL_SENT" in x]
    tsent = sent[-1] if sent else None
    starts = [int(x.split()[0]) for x in cl if " SEND_START" in x]
    s["frames"] = [x.split(" ", 2)[2] for x in cl if " FRAME " in x]
    resp = [x for x in cl if " RESPONSE call=2" in x or " SOCKET_END" in x or " SEND_ERROR" in x]
    s["responses"] = sorted({re.sub(r"^\d+ \d+ ", "", x)[:160] for x in resp})
    s["nResp"] = len(resp)
    if tsent:
        s["sendDur_s"] = round((tsent - min(starts[-1:] or [tsent])) / 1000, 1) if starts else None
        if "gone" in s:
            s["goneAfterLastByte_s"] = round((s["gone"] - tsent) / 1000, 1)
        r2 = [int(x.split()[0]) for x in cl if " RESPONSE call=2" in x]
        if r2:
            s["lastRespAfterLastByte_s"] = round((max(r2) - tsent) / 1000, 1)
    # K: sampler
    smp = [json.loads(x) for x in lines(f"{R}/sampler.jsonl") if x.startswith("{")]
    ipc = [x for x in smp if "ipc" in x and "queueSize" in x.get("ipc", {})]
    t0 = (s.get("stepT") or [None])[-1]
    if ipc and t0:
        pre = [x for x in ipc if x["t"] < t0]
        aft = [x for x in ipc if x["t"] >= t0]
        if aft:
            s["K_queueSize_max"] = max(x["ipc"]["queueSize"] for x in aft)
            s["K_queueSize_nonzero_samples"] = sum(1 for x in aft if x["ipc"]["queueSize"])
            s["K_samples"] = len(aft)
            if pre:
                s["recvBytes_delta"] = aft[-1]["ipc"]["receivedBytes"] - pre[-1]["ipc"]["receivedBytes"]
            s["callQueueTooBig"] = aft[-1]["ipc"].get("exceptions.callQueueTooBig")
            s["maxOpenConns"] = max(x["ipc"].get("numOpenConnections", 0) for x in aft)
        s["rssMaxMB"] = round(max(x.get("rssKB", 0) for x in smp) / 1024, 1)
    # U: jstat (OU, heap used) peak after the attack started
    hdr, peakOU, peakUsed, OC = None, 0.0, 0.0, None
    for ln in lines(f"{R}/jstat.txt"):
        f = ln.split()
        if f and f[0] == "Timestamp":
            hdr = f
            continue
        if not hdr or len(f) != len(hdr):
            continue
        d = dict(zip(hdr, f))
        try:
            ou = float(d["OU"]); used = ou + float(d["EU"]) + float(d["S0U"]) + float(d["S1U"])
            OC = float(d["OC"])
        except ValueError:
            continue
        peakOU, peakUsed = max(peakOU, ou), max(peakUsed, used)
    # STW fraction from jstat GCT (uptime-stamped): max over 60-s windows, and the mean from the attack to the last row
    rows = []
    hdr2 = None
    for ln in lines(f"{R}/jstat.txt"):
        f = ln.split()
        if f and f[0] == "Timestamp":
            hdr2 = f; continue
        if hdr2 and len(f) == len(hdr2):
            try:
                rows.append((float(f[0]), float(f[hdr2.index("GCT")])))
            except ValueError:
                pass
    hp = [int(re.search(r"t=(\d+)", x).group(1)) for x in rl if x.startswith("HISTO_PRE")]
    if rows and hp and t0:
        ta = rows[0][0] + (t0 - hp[0]) / 1000.0
        best, j = 0.0, 0
        for i in range(len(rows)):
            while rows[i][0] - rows[j][0] > 60.0:
                j += 1
            if rows[i][0] - rows[j][0] >= 55.0:
                best = max(best, (rows[i][1] - rows[j][1]) / (rows[i][0] - rows[j][0]))
        s["stw60_max"] = round(best, 3)
        aft = [r for r in rows if r[0] >= ta]
        if len(aft) > 1 and aft[-1][0] > aft[0][0]:
            s["stw_mean_afterAttack"] = round((aft[-1][1] - aft[0][1]) / (aft[-1][0] - aft[0][0]), 3)
            s["jstat_span_afterAttack_s"] = round(aft[-1][0] - aft[0][0], 1)
    s["jstat_peakOU_MiB"] = round(peakOU / 1024, 1)
    s["jstat_peakHeapUsed_MiB"] = round(peakUsed / 1024, 1)
    s["jstat_OC_MiB"] = round(OC / 1024, 1) if OC else None
    # GC log
    vp = [re.search(r"VPID=(\d+)", x).group(1) for x in rl if x.startswith("READY ")]
    gcf = glob.glob(f"{R}/logs/gc-*-pid{vp[0]}.log") if vp else []
    fulls, cmf, maxafter, nfull = [], 0, 0, 0
    for ln in lines(gcf[0]) if gcf else []:
        if "Full GC" in ln:
            nfull += 1
        if "concurrent mode failure" in ln or "promotion failed" in ln:
            cmf += 1
        tot = re.findall(r"\] (\d+)K->(\d+)K\((\d+)K\)", ln)
        if "Full GC" in ln and tot:
            fulls.append((int(tot[-1][0]) * 1024, int(tot[-1][1]) * 1024))
    s["gcFull"] = nfull
    # STW from the GC log (PrintGCApplicationStoppedTime): max 60-s window share, and the share after the attack
    st = []
    for ln in lines(gcf[0]) if gcf else []:
        m = re.search(r": (\d+\.\d+): Total time for which application threads were stopped: (\d+\.\d+) seconds", ln)
        if m:
            st.append((float(m.group(1)), float(m.group(2))))
    if st:
        best, j, acc = 0.0, 0, 0.0
        ends = [(a + b, b) for a, b in st]
        for i in range(len(ends)):
            acc += ends[i][1]
            while ends[i][0] - ends[j][0] > 60.0:
                acc -= ends[j][1]; j += 1
            if ends[i][0] >= 60.0:
                best = max(best, min(1.0, acc / 60.0))
        s["gclog_stw60_max"] = round(best, 3)
    s["gcCMF_or_promoFail"] = cmf
    if fulls:
        s["gcFullMaxAfter_MiB"] = round(max(a for _, a in fulls) / 2**20, 1)
        s["gcLastFull_MiB"] = [round(b / 2**20, 1) for b in fulls[-1]]
    # attribution
    js = [json.loads(x) for x in lines(f"{R}/jst/jst.jsonl") if x.startswith("{")]
    np_ = [x.get("nparse", 0) for x in js]
    s["jst_maxParsingThreads"] = max(np_) if np_ else None
    thr = set()
    for x in js:
        for p in x.get("parse", []):
            thr.add(p["thread"])
    s["jst_parseThreads"] = sorted(thr)[:16]
    s["jst_parseSamples"] = sum(1 for n in np_ if n)
    # observer
    ob = lines(f"{R}/observer.log")
    recs = []
    for x in ob:
        f = x.split()
        if len(f) >= 3 and f[1].isdigit():
            recs.append((int(f[0]), int(f[1]), f[2], " ".join(f[3:])))
    if recs and t0:
        pre = [r for r in recs if r[0] < t0]
        dur = [r for r in recs if r[0] >= t0]
        s["obs_pre"] = f"{sum(1 for r in pre if r[2] == 'OK')}/{len(pre)}"
        s["obs_after"] = f"{sum(1 for r in dur if r[2] == 'OK')}/{len(dur)}"
        fails = [r for r in dur if r[2] != "OK"]
        if fails:
            s["obs_firstFail"] = f"+{round((fails[0][0] - (tsent or t0)) / 1000, 1)}s {fails[0][3][:120]}"
        lat = sorted(r[1] for r in dur if r[2] == "OK")
        if lat:
            s["obs_maxLat_ms"] = lat[-1]
    out = lines(f"{R}/endpoint.txt")
    s["oom"] = [ln[:200] for ln in out if ("OutOfMemoryError" in ln and "_OPTS" not in ln and "vmInputArg" not in ln
                                         and "-XX:" not in ln) or "Executing" in ln or "Killed" in ln][:6]
    s["unableToRead"] = sum(1 for ln in out if "unable to read call parameter" in ln and not ln.startswith("=="))
    print(json.dumps(s))

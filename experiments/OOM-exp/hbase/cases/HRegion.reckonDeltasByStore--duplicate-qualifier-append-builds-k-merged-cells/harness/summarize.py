#!/usr/bin/env python3
"""One JSON line per hbase:B1 run folder: summarize.py <run-dir>..."""
import glob, json, re, sys

U = 10485870  # bytes per merged cell (design §2.4)


def histo_total(p):
    try:
        last = open(p).read().strip().splitlines()[-1].split()
        return int(last[-1]) if last[0] == "Total" else None
    except Exception:  # noqa: BLE001
        return None


def lines(p):
    try:
        return open(p, errors="replace").read().splitlines()
    except OSError:
        return []


for R in sys.argv[1:]:
    s = {"run": R.rstrip("/").split("/")[-1]}
    rl = lines(f"{R}/run.log")
    for ln in rl:
        if ln.startswith("RUN "):
            s["spec"] = ln.split(" start=")[0][4:]
        m = re.match(r"RS_GONE t=(\d+)", ln)
        if m:
            s["rsGone"] = int(m.group(1))
        if ln.startswith("RS alive at end"):
            s["rsAliveEnd"] = True
        if ln.startswith("RS dead at end"):
            s["rsAliveEnd"] = False
    s["B_pre"] = histo_total(f"{R}/histo-pre.txt")
    s["live_post"] = histo_total(f"{R}/histo-post.txt")
    cl = lines(f"{R}/client.log")
    send = [ln for ln in cl if "APPEND_SEND" in ln]
    tsend = int(send[-1].split()[0]) if send else None
    s["client"] = [re.sub(r"^\d+ ", "", ln)[:240] for ln in cl if "APPEND" in ln or "GET" in ln or "ITP" in ln
                   or "PUT" in ln or "cause" in ln]
    if tsend and "rsGone" in s:
        s["goneAfterSend_s"] = round((s["rsGone"] - tsend) / 1000, 1)
    # jstat peak
    peak = 0
    for ln in lines(f"{R}/jstat.txt")[1:]:
        f = ln.split()
        try:
            peak = max(peak, sum(float(f[i]) for i in (3, 4, 6, 8)))
        except (ValueError, IndexError):
            pass
    s["jstatPeakUsedMB"] = round(peak * 1024 / 1e6, 1)
    # GC log: last full-GC after-occupancy (total heap)
    gcf = glob.glob(f"{R}/logs/*regionserver*.gc")
    fulls, maxafter = [], 0
    for ln in lines(gcf[0]) if gcf else []:
        tot = re.findall(r"\] (\d+)K->(\d+)K\((\d+)K\)", ln)
        if tot:
            a = int(tot[-1][1]) * 1024
            maxafter = max(maxafter, a)
            if "Full GC" in ln:
                fulls.append(a)
    s["gcFullCount"] = len(fulls)
    s["gcLastFullAfterMB"] = round(fulls[-1] / 1e6, 1) if fulls else None
    s["gcMaxAfterMB"] = round(maxafter / 1e6, 1)
    if fulls and s["B_pre"]:
        s["k_est_fromLastFull"] = round((fulls[-1] - s["B_pre"]) / U, 1)
    # sampler: receivedBytes delta over the append, memstore max
    smp = [json.loads(x) for x in lines(f"{R}/sampler.jsonl") if x.startswith("{")]
    if tsend and smp:
        before = [x for x in smp if x["t"] < tsend and "ipc" in x and "receivedBytes" in x["ipc"]]
        after = [x for x in smp if x["t"] >= tsend and "ipc" in x and "receivedBytes" in x["ipc"]]
        if before and after:
            s["recvBytesDelta_afterSend"] = after[-1]["ipc"]["receivedBytes"] - before[-1]["ipc"]["receivedBytes"]
            s["recvBytesDelta_first5s"] = max(x["ipc"]["receivedBytes"] for x in after if x["t"] < tsend + 5000) \
                - before[-1]["ipc"]["receivedBytes"] if any(x["t"] < tsend + 5000 for x in after) else None
        ms = [x["srv"].get("memStoreSize") for x in smp if x["t"] >= tsend and "srv" in x and "memStoreSize" in x["srv"]]
        b1 = [x for x in smp if x["t"] < tsend and "ipc" in x and "receivedBytes" in x["ipc"]]
        a1 = [x for x in smp if tsend <= x["t"] and "ipc" in x and "receivedBytes" in x["ipc"]]
        if b1 and a1:
            s["recvBytesDelta_1sample"] = a1[0]["ipc"]["receivedBytes"] - b1[-1]["ipc"]["receivedBytes"]
        s["memStoreMaxMB_afterSend"] = round(max(ms) / 1e6, 1) if ms else None
        s["rssMaxMB"] = round(max(x.get("rssKB", 0) for x in smp) / 1024, 1)
    # victim
    v = []
    for ln in lines(f"{R}/victim.log"):
        f = ln.split()
        if len(f) >= 4 and f[1] in ("put", "get"):
            v.append((int(f[0]), f[2] == "ok", int(f[3])))
    if tsend and v:
        endp = s.get("rsGone") or (tsend + 0)
        pre = [x for x in v if x[0] < tsend]
        dur = [x for x in v if tsend <= x[0] < (s.get("rsGone") or 10**15)]
        post = [x for x in v if x[0] >= s["rsGone"]] if "rsGone" in s else []
        def st(a):
            return f"{sum(1 for x in a if x[1])}/{len(a)}" if a else "0/0"
        s["victim_pre"] = st(pre)
        s["victim_during"] = st(dur)
        s["victim_afterGone"] = st(post)
        lat = sorted(x[2] for x in dur if x[1])
        if lat:
            s["victim_during_p99ms"] = lat[min(len(lat) - 1, int(0.99 * len(lat)))]
        if "rsGone" in s:
            obs = [ln for ln in rl if ln.startswith("OBSERVE start")]
            obs_end = int(re.search(r"t=(\d+)", obs[0]).group(1)) + 120000 if obs else None
            done_after = [x for x in v if x[0] + x[2] >= s["rsGone"]]
            last_done = max((x[0] + x[2] for x in v if x[0] + x[2] < s["rsGone"]), default=None)
            s["victim_opsCompletedAfterGone"] = f"{sum(1 for x in done_after if x[1])} ok / {len(done_after)}"
            if last_done and obs_end:
                s["victim_lastCompletion_beforeGone_s"] = round((s["rsGone"] - last_done) / 1000, 1)
                s["victim_noCompletion_window_s"] = round((obs_end - last_done) / 1000, 1) if not done_after else None
        if post:
            okp = [x for x in post if x[1]]
            s["victim_afterGone_lastOkDelay_s"] = round((okp[-1][0] - s["rsGone"]) / 1000, 1) if okp else None
    out = lines(f"{R}/endpoint.txt")
    s["oom"] = [ln[:160] for ln in out if ("OutOfMemoryError" in ln and "HBASE_REGIONSERVER_OPTS" not in ln and "vmInputArg" not in ln) or "Executing" in ln or "Killed" in ln][:4]
    s["dump"] = " ".join(lines(f"{R}/dump-info.txt"))[:200]
    print(json.dumps(s))

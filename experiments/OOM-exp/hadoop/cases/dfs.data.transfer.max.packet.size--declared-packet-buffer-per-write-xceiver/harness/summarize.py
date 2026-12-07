#!/usr/bin/env python3
"""C5: one JSON summary line per run folder. Usage: python3 -I summarize.py <runs-dir> [run ...]"""
import glob, json, os, re, sys, datetime

MiB = 1048576
ARR = 16777240  # byte[16777218] incl. 16 B header, 8-aligned


def rd(p):
    try:
        return open(p, errors="replace").read()
    except OSError:
        return ""


def pct(v, q):
    if not v:
        return None
    v = sorted(v)
    return v[min(len(v) - 1, int(q * len(v)))]


def utc(s):  # "2026-12-06 20:07:05,132" (daemon logs are UTC)
    return datetime.datetime.strptime(s, "%Y-%m-%d %H:%M:%S,%f").replace(tzinfo=datetime.timezone.utc).timestamp()


def one(R):
    s = {"run": os.path.basename(R)}
    rl = rd(R + "/run.log")
    m = re.search(r"ARM=(\S+) HEAP=(\S+) N=(\S+) LEN=(\S+) GAP=\S+ HOLD=(\S+) POST=(\S+) TRICKLE=(\S+) MAXXC=(\S*) DUMP=\S+ HISTO_AT=(\S+) MODE=(\S+)", rl)
    if m:
        s.update(arm=m[1], heap=m[2], N=int(m[3]), L=int(m[4]), hold=int(m[5]), post=m[6], trickle=m[7], maxxc=m[8] or "4096",
                 histo_at=int(m[9]), mode=m[10])
    ep = rd(R + "/endpoint.txt")
    s["victim_at_end"] = (re.search(r"victim=(\w+)", ep) or [None, None])[1]
    for k, pat in [("n_oom", "OutOfMemoryError"), ("n_xceiver_err", "DataXceiver error processing WRITE_BLOCK"),
                   ("n_accept_oom", "DataNode is out of memory"), ("n_bp_unexpected", "Unexpected exception in block pool"),
                   ("n_bp_end", "Ending block pool service"), ("n_exiting", "Exiting Datanode"), ("n_xc_limit", "exceeds the limit of concurrent xceivers"),
                   ("n_gc_overhead", "GC overhead limit exceeded"), ("n_payload_reject", "Incorrect value for packet payload size")]:
        mm = re.search(re.escape(pat) + r": (\d+)", ep)
        s[k] = int(mm[1]) if mm else None
    s["dmesg_oom"] = bool(re.search(r"dmesg oom\n.+", ep))
    # DataNode log: first OOM, its stack, and the src port of the xceiver that logged it
    L = (glob.glob(R + "/logs/hadoop-*-datanode-*.log") or [""])[0]
    dl = rd(L).splitlines()
    first = None
    for idx, line in enumerate(dl):
        if "java.lang.OutOfMemoryError" in line:
            first = idx
            break
    if first is not None:
        ctx = dl[max(0, first - 3):first + 1]
        hdr = next((c for c in reversed(ctx) if re.match(r"\d{4}-\d\d-\d\d ", c)), "")
        s["first_oom_hdr"] = hdr[:260]
        s["first_oom_msg"] = dl[first].strip()[:120]
        stack = [x.strip() for x in dl[first + 1:first + 14] if x.strip().startswith("at ")]
        s["first_oom_top"] = stack[:6]
        s["first_oom_at_282"] = any("reallocPacketBuf(PacketReceiver.java:282)" in x for x in stack)
        s["first_oom_in_xceiver"] = any("DataXceiver.run" in x for x in dl[first + 1:first + 40])
        mm = re.match(r"(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d,\d+)", hdr)
        if mm:
            s["first_oom_t"] = utc(mm[1])
        mm = re.search(r"src: /[\d.]+:(\d+)", hdr)
        s["first_oom_src_port"] = int(mm[1]) if mm else None
    # non-xceiver OOMs (other threads) in .out
    O = L[:-4] + ".out" if L else ""
    s["out_exception_threads"] = sorted(set(re.findall(r'Exception in thread "([^"]+)"', rd(O))))[:8]
    # dumps
    for f in sorted(glob.glob(R + "/dump-analysis-*.txt")):
        if f.endswith(".jhat.log"):
            continue
        da = rd(f); tag = os.path.basename(f)[len("dump-analysis-"):-4]
        d = {}
        mm = re.search(r"size (\d+) sha256 (\w+)", da)
        if mm:
            d["bytes"] = int(mm[1]); d["sha256"] = mm[2]
        sec = da.split("--- byte[] length >= 1 MiB (count by length)")[-1].split("---")[0]
        d["big_arrays"] = {ln: int(c) for c, ln in re.findall(r"(\d+) (\d+)\n", sec)}
        d["n_16777218"] = d["big_arrays"].get("16777218", 0)
        for lab, head in [("ref_bytes", "referrer classes of byte[]"), ("ref_hbb", "referrer classes of HeapByteBuffers"),
                          ("ref_pr", "referrer classes of PacketReceivers")]:
            sec = da.split("--- " + head)[-1].split("---")[0] if head in da else ""
            d[lab] = {k: int(c) for c, k in re.findall(r"(\d+) ([\w.$]+)\n", sec)}
        s.setdefault("dumps", {})[tag] = d
    # attacker (crafted streams)
    ev = [json.loads(l) for l in rd(R + "/stall.jsonl").splitlines() if l.strip().startswith("{")]
    if ev:
        t_att = next((e["t"] for e in ev if e["ev"] == "start"), None); s["t_attack"] = t_att
        opens = [e for e in ev if e["ev"] == "open"]
        port2i = {e["port"]: e["i"] for e in opens}
        a_end = next((e for e in ev if e["ev"] == "phaseA_end"), None)
        p_end = next((e for e in ev if e["ev"] == "phaseP_end"), None)
        end = next((e for e in ev if e["ev"] == "end"), None)
        if a_end:
            s["A"] = {k: a_end[k] for k in ("sent", "stop", "open", "closed_by_server", "refused_before_ack")}
            s["t_A_end"] = a_end["t"]
        if p_end:
            s["P"] = {k: p_end[k] for k in ("opened_total", "open", "closed_by_server", "refused_before_ack")}
            s["t_P_end"] = p_end["t"]
        if end:
            s["t_end"] = end["t"]
        cl = [e for e in ev if e["ev"] == "server_close" and e.get("after_prefix")]
        if cl:
            c0 = min(cl, key=lambda e: e["t"])
            s["first_server_close"] = {"i": c0["i"], "dt": round(c0["t"] - t_att, 1), "how": c0["how"][:50]}
            s["server_closes_in_A"] = sum(1 for e in cl if a_end and e["t"] <= a_end["t"])
            s["server_closes_before_R"] = sum(1 for e in cl if p_end and e["t"] <= p_end["t"])
        if s.get("first_oom_src_port") in port2i:
            s["k_from_log_port"] = port2i[s["first_oom_src_port"]]
        pa = [e for e in opens if e["phase"] == "P"]
        s["P_new_streams_opened"] = len(pa)
        s["P_new_streams_closed_by_server"] = sum(1 for e in cl if any(p["i"] == e["i"] for p in pa))
        af = [e for e in ev if e["ev"] in ("ack_fail", "open_fail", "ack_status")]
        if af:
            s["ack_or_open_fail"] = [len(af), af[0]["ev"], af[0].get("i"), af[0].get("err", af[0].get("status", ""))[:90]]
        tr = [e for e in ev if e["ev"] == "trickle"]
        if tr:
            s["trickle_ok_max"] = max(e["ok"] for e in tr); s["trickle_fail_total"] = sum(e["fail"] for e in tr)
        ad = [e["addblock_ms"] for e in opens]
        if ad:
            s["addblock_ms_p50_max"] = [pct(ad, .5), max(ad)]
    # arm L writers
    wv = [json.loads(l) for l in rd(R + "/writers.jsonl").splitlines() if l.strip().startswith("{")]
    if wv:
        t_att = next((e["t"] for e in wv if e["ev"] == "start"), None); s["t_attack"] = t_att
        a_end = next((e for e in wv if e["ev"] == "phaseA_end"), None)
        p_end = next((e for e in wv if e["ev"] == "phaseP_end"), None)
        end = next((e for e in wv if e["ev"] == "end"), None)
        if a_end: s["A"] = {k: a_end[k] for k in ("sent", "stop", "open")}; s["t_A_end"] = a_end["t"]
        if p_end: s["P"] = {k: p_end[k] for k in ("opened_total", "open", "fails")}; s["t_P_end"] = p_end["t"]
        if end: s["t_end"] = end["t"]
        wf = [e for e in wv if e["ev"] == "writer_fail"]
        if wf:
            s["first_writer_fail"] = {"i": wf[0]["i"], "dt": round(wf[0]["t"] - t_att, 1), "err": wf[0]["err"][:140]}
            s["writer_fails"] = len(wf)
        op = [e["ms"] for e in wv if e["ev"] == "open"]
        if op: s["writer_open_ms_p50_max"] = [pct(op, .5), max(op)]
    # sampler: ms rss threads active bytesW pkts wops neterr xceivers remaining
    rows = []
    for l in rd(R + "/sampler.log").splitlines():
        f = l.split()
        if len(f) == 10 and f[0].isdigit():
            rows.append(f)
    num = lambda x: int(x) if re.fullmatch(r"-?\d+", x) else None
    def col(i, lo=None, hi=None):
        return [num(r[i]) for r in rows if num(r[i]) is not None and (lo is None or int(r[0]) / 1000 >= lo) and (hi is None or int(r[0]) / 1000 <= hi)]
    t_att = s.get("t_attack")
    if rows:
        s["active_xceivers_max"] = max(col(3) or [None]) if col(3) else None
        s["xceivercount_max"] = max(col(8)) if col(8) else None
        bw = col(4); pk = col(5); rem = col(9)
        if t_att:
            bw0 = col(4, None, t_att); pk0 = col(5, None, t_att)
            bwA = col(4, t_att, s.get("t_A_end")); pkA = col(5, t_att, s.get("t_A_end"))
            if bw0 and bwA: s["bytesWritten_delta_in_A"] = bwA[-1] - bw0[-1]
            if pk0 and pkA: s["packetsReceived_delta_in_A"] = pkA[-1] - pk0[-1]
            r0 = col(9, None, t_att); rA = col(9, t_att, s.get("t_A_end"))
            if r0 and rA: s["remaining_drop_in_A_MiB"] = round((r0[-1] - min(rA)) / MiB)
        s["rss_peak_MiB"] = round(max(col(1)) / 1024) if col(1) else None
        s["threads_max"] = max(col(2)) if col(2) else None
    fds = [int(l.split()[1]) for l in rd(R + "/fds.log").splitlines() if len(l.split()) == 2 and l.split()[1].isdigit()]
    s["fds_max"] = max(fds) if fds else None
    nl = [l.split() for l in rd(R + "/nnlive.log").splitlines()]
    s["nn_live_min"] = min((int(x[1]) for x in nl if len(x) >= 3 and x[1].isdigit()), default=None)
    s["nn_dead_max"] = max((int(x[2]) for x in nl if len(x) >= 3 and x[2].isdigit()), default=None)
    # gc.log
    gc = rd(R + "/gc.log")
    m = re.search(r"(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d+)([-+]\d{4}): (\d+\.\d+):", gc)
    gst = datetime.datetime.strptime(m[1] + m[2], "%Y-%m-%dT%H:%M:%S.%f%z").timestamp() - float(m[3]) if m else None
    fulls = re.findall(r"(\d+\.\d+): \[Full GC.*?ParOldGen: (\d+)K->(\d+)K\((\d+)K\)\] (\d+)K->(\d+)K\((\d+)K\)", gc)
    s["n_full_gc"] = len(fulls)
    if fulls and gst:
        def full_at(lo, hi):
            c = [f for f in fulls if lo <= gst + float(f[0]) <= hi]
            return c
        if t_att:
            pre = full_at(0, t_att)
            s["heap_after_last_full_gc_before_attack_MiB"] = round(int(pre[-1][5]) / 1024, 1) if pre else None
        s["max_heap_after_full_gc_MiB"] = round(max(int(f[5]) for f in fulls) / 1024)
        s["heap_capacity_MiB"] = round(int(fulls[-1][6]) / 1024)
        if s.get("t_P_end"):
            rr = full_at(s["t_P_end"], 1e12)
            if rr: s["heap_after_full_gc_in_R_MiB"] = round(int(rr[-1][5]) / 1024, 1)
    # stopped-time fraction in windows (service-loss criterion)
    stops = [(float(a), float(b)) for a, b in re.findall(r"(\d+\.\d+): Total time for which application threads were stopped: (\d+\.\d+) seconds", gc)]
    if stops and gst and s.get("t_A_end") and s.get("t_P_end"):
        a, b = s["t_A_end"] - gst, s["t_P_end"] - gst
        st = sum(d for t, d in stops if a <= t <= b)
        s["stw_fraction_in_P"] = round(st / (b - a), 3) if b > a else None
        best = 0
        for t0, _ in stops:
            w = sum(d for t, d in stops if t0 <= t <= t0 + 60)
            best = max(best, w / 60)
        s["stw_max_60s_window"] = round(best, 3)
    # jstat: used heap & old at hold start/end (for CA flatness)
    js = []
    if gst:
        for l in rd(R + "/jstat.log").splitlines():
            f = l.split()
            if len(f) >= 9 and f[0][0].isdigit():
                try:
                    js.append((gst + float(f[0]), sum(float(f[i]) for i in (3, 4, 6, 8)) / 1024, float(f[8]) / 1024))
                except ValueError:
                    pass
    if js:
        s["jstat_peak_used_MiB"] = round(max(x[1] for x in js))
        if s.get("t_A_end") and s.get("t_P_end"):
            def at(t):
                c = [x for x in js if x[0] <= t]
                return [round(c[-1][1]), round(c[-1][2])] if c else None
            a0, a1 = at(s["t_A_end"] + 5), at(s["t_P_end"] - 2)
            s["jstat_used_old_MiB_Pstart_Pend"] = [a0, a1]
            if a0 and a1:
                s["old_slope_MiB_per_min"] = round((a1[1] - a0[1]) / ((s["t_P_end"] - 7 - s["t_A_end"]) / 60), 2)
    # probe: epoch_ms seq res tot ...
    pr = []
    for l in rd(R + "/probe.log").splitlines():
        f = l.split()
        if len(f) >= 4 and f[0].isdigit():
            pr.append((int(f[0]) / 1000, f[2], int(f[3]), " ".join(f[9:])[:100]))
    if pr and t_att:
        def win(lo, hi):
            w = [p for p in pr if lo <= p[0] < hi]
            ok = [p[3 - 1] for p in w if p[1] == "OK"]
            return [len(ok), len(w), pct(ok, .5), pct(ok, .99)]
        s["probe_base"] = win(0, t_att)
        tA = s.get("t_A_end", 1e12); tP = s.get("t_P_end", 1e12)
        s["probe_A"] = win(t_att, tA)
        s["probe_P"] = win(tA, tP)
        tE = s.get("t_end", 1e12)
        s["probe_R"] = win(tP, tE)
        s["probe_after_attacker_end"] = win(tE, 1e12)
        bad = [p for p in pr if t_att <= p[0] < tE and p[1] != "OK"]
        if bad:
            s["probe_first_fail"] = [round(bad[0][0] - t_att, 1), bad[0][1], bad[0][3][:100]]
        rr = [p for p in pr if p[0] >= tP]
        if rr:
            okr = [p for p in rr if p[1] == "OK"]
            s["probe_R_first_ok_after_s"] = round(okr[0][0] - tP, 1) if okr else None
    vf = rd(R + "/vmflags.txt")
    for k in ("MaxHeapSize", "InitialHeapSize", "NewSize", "OldSize", "MaxNewSize", "MaxDirectMemorySize"):
        mm = re.search(k + r"=(\d+)", vf)
        if mm:
            s[k] = int(mm[1])
    s["parallel_gc"] = "+UseParallelGC" in vf
    env = rd(R + "/env.txt")
    mm = re.search(r"Max open files\s+(\d+)", env); s["nofile"] = int(mm[1]) if mm else None
    mm = re.search(r"memory.swap.max (\S+)", env); s["swap_max_cgroup"] = mm[1] if mm else None
    s["leftover"] = (re.search(r"leftover: (\d+)", rl) or [None, None])[1]
    return s


if __name__ == "__main__":
    runs = sys.argv[2:] or sorted(os.path.basename(p) for p in glob.glob(sys.argv[1] + "/*"))
    for r in runs:
        print(json.dumps(one(os.path.join(sys.argv[1], r))))

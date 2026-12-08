"""B30 §3 table rows from the run folders (summary.txt, run.log, gcstw/stwpre, endpoint.txt). Usage: table.py <run dir>...
Prints one line per run: attack start (node clock), B, first OOM (s), live heap at the endpoint, LocatedBlock / LocatedBlockProto
in calls' worth (10^6 blocks), n_ans, h_c, R_t share, STW before the OOM (stwpre.py: worst 60 s window, share of attack time),
calls by outcome, probe during attack / last 60 s of recovery, heap after full GC max, end histogram, victim state."""
import json, os, re, subprocess, sys, datetime as dt
HN = os.path.dirname(os.path.abspath(__file__))
for R in sys.argv[1:]:
    s = json.loads(open(R + "/summary.txt").read().strip().splitlines()[-1])
    log = open(R + "/run.log").read()
    m = re.search(r"^(\d+\.\d+) attacker start", log, re.M)
    ts = float(m[1]) if m else None
    b = re.search(r"histo-base total Total\s+\d+\s+(\d+)", log)
    victim = "exited" if "victim exited" in log else "up"
    led = s.get("ledger", {})
    foom = s.get("first_oom_after_s")
    stw = ""
    if ts:
        cut = ts + foom if foom else ts + 3600
        try:
            stw = subprocess.run([sys.executable, "-I", HN + "/stwpre.py", R, str(ts), str(cut)], capture_output=True, text=True).stdout.strip()
        except Exception as e:
            stw = str(e)
    he = s.get("histo_endpoint", {}); hend = s.get("histo_end", {})
    row = {
        "run": s["run"], "start": dt.datetime.fromtimestamp(ts).strftime("%H:%M:%S") if ts else None,
        "B_MB": round(int(b[1]) / 1e6, 1) if b else None, "first_oom_s": foom,
        "endpoint_MB": he.get("total_MB"), "LB_calls": led.get("L_b_calls"), "LBP_calls": led.get("L_p_calls"),
        "n_ans": led.get("n_ans"), "h_c": led.get("h_c"), "R_t_share": led.get("R_t_share"),
        "calls": s.get("calls_by_outcome"), "waves": s.get("waves_completed"), "succ_ms_p50_max": s.get("success_ms_p50_max"),
        "succ_len": s.get("success_len"), "decoded": {k: s["decoded"].get(k) for k in ("listings", "blocks_total", "hasMore", "msg_len")} if "decoded" in s else None,
        "iterated": s.get("iterated"),
        "probe_attack": [s.get("probe_attack", {}).get(k) for k in ("ok", "n", "p50_ms", "p99_ms")],
        "probe_last60": [s.get("probe_recovery_last60", {}).get(k) for k in ("ok", "n")],
        "max_after_full_MiB": s.get("max_after_full_MiB"), "heap_cap_MiB": s.get("heap_capacity_MiB"),
        "end_MB": hend.get("total_MB"), "end_LB_calls": round(hend.get("LocatedBlock", 0) / 1e6, 2) if hend else None,
        "end_LBP_calls": round(hend.get("LBP", 0) / 1e6, 2) if hend else None,
        "GetListingOps": s.get("GetListingOps"), "FilesInGetListingOps": s.get("FilesInGetListingOps"),
        "overlap_max": s.get("overlap_max_in_build_convert_serialize"), "victim": victim, "stw": stw,
    }
    print(json.dumps(row))

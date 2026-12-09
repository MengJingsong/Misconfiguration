#!/usr/bin/env python3
"""C1 Kerberos arm (2026-12-08): apply the frozen pass/fail rule of DESIGN.md §6 to each run, then per arm and label.
Usage: python3 -I verdict.py <runs-dir> <summary.jsonl> <kcheck.jsonl> <auth.jsonl>
  summary.jsonl = summarize.py output, kcheck.jsonl = kcheck.py output, auth.jsonl = authcheck.py output (same runs).
  For K-NONE runs the histogram <runs-dir>/<run>/histo-at-<HISTO_AT>.txt is read (live byte[] bytes).
Per run: PASS / FAIL / INVALID with the criteria that decided. Arms: K-T2G (3 runs needed), K-NONE (1 run).
Missing inputs never count as PASS: a criterion that cannot be read is NA. A run with any False criterion is FAIL;
otherwise a run with an NA criterion is INVALID (rerun); otherwise PASS."""
import glob, json, os, re, sys

ARR = 134217744

def load(p):
    d = {}
    try:
        for l in open(p):
            if l.strip():
                j = json.loads(l); d[j["run"]] = j
    except OSError:
        pass
    return d

def histo_bytes(R):
    for f in glob.glob(R + "/histo-at-*.txt"):
        try:
            for l in open(f, errors="replace"):
                m = re.match(r"\s*\d+:\s+(\d+)\s+(\d+)\s+\[B\s*$", l)
                if m: return int(m[2])
        except OSError:
            pass
    return None

def tri(x):  # True / False / None(NA)
    return None if x is None else bool(x)

def run_verdict(run, s, k, a, R):
    arm = s.get("arm")
    v = {"run": run, "arm": arm}
    if arm == "K-T2G":
        oom = s.get("oom_at_2544"); brs = s.get("bug_in_read_selector")
        v["P1_oom_at_2544_in_reader"] = None if s.get("victim") is None else bool(oom and brs)   # no endpoint.txt -> NA
        v["endpoint"] = ("NA" if v["P1_oom_at_2544_in_reader"] is None else
                         ("O1 exit 1" if s.get("exit1") else "O3 no exit") if v["P1_oom_at_2544_in_reader"] else "no OOM at :2544")
        pl = a.get("payload_hex")
        p2a = None if pl is None else (pl[:12] == "687270630900" and pl[12:14] == "df" and a.get("auth") == -33)
        hits = a.get("audit_lines_on_attacker_ports")
        # audit must be live (the probe's victim Kerberos login is logged), else an empty list proves nothing -> NA
        live = a.get("victim_kerberos_auth")
        p2b = None if (hits is None or "no audit log" in a.get("error", []) or not live) else (len(hits) == 0)
        v["audit_live"] = live
        v["P2_sasl_byte_sent"] = p2a; v["P2_no_auth_line_on_attacker_ports"] = p2b
        v["P2_unauthenticated"] = None if (p2a is None or p2b is None) else (p2a and p2b)
        arr = s.get("arrays_in_dump"); held = s.get("held_by_Connection"); used = s.get("exit_heap_used_MiB")
        if arr is None or held is None:
            v["P3_holder"] = None
        else:
            share = (arr * ARR) / (used * 1048576) if used else None
            v["P3_share_of_used_heap"] = round(share, 3) if share else None
            v["P3_holder"] = arr >= 1 and held == arr and (share is None or share >= 0.85)
        crit = [v["P1_oom_at_2544_in_reader"], v["P2_unauthenticated"], v["P3_holder"]]
        # scored predictions (not part of the rule)
        v["k_dump"] = s.get("k_dump"); v["k_in_12_16"] = (12 <= s["k_dump"] <= 16) if s.get("k_dump") else None
        v["exit1_after_s"] = k.get("exit1_after_s")
        v["server_data_conns_before_oom"] = a.get("server_data_conns_before_oom")
        v["probe_after_oom_ok_total"] = k.get("probe_after_oom_ok_total")
    elif arm == "K-NONE":
        sent = a.get("sent")
        # N1: attacker side (replies and closes; no timing: the attacker polls, and pauses 3 s at HISTO_AT)
        v["N1_all_refused"] = None if (not a or "no stall.jsonl" in a.get("error", [])) else (
            a.get("auth") == 0 and sent == 32 and a.get("conns_reply_simple_refused") == sent
            and a.get("closed_by_server") == sent)
        # N2: server side, from the NN log: refusal on every attacker port, each <= 1.0 s after its send ("at once")
        n2 = a.get("nn_log_simple_refusals_on_attacker_ports"); dmax = a.get("nn_refusal_delay_max_s")
        v["N2_nn_refusal_delay_max_s"] = dmax
        v["N2_nn_log_refused_at_once"] = None if (n2 is None or "no NN log" in a.get("error", [])) else (
            n2 == sent and dmax is not None and dmax <= 1.0)
        v["N3_no_oom_nn_alive"] = None if not s or s.get("victim") is None else (not s.get("oom") and s.get("victim") == "alive")
        hb = histo_bytes(R)
        v["N4_live_byte_arrays_B"] = hb
        v["N4_no_128MiB_buffer"] = None if hb is None else hb < ARR
        hits = a.get("audit_lines_on_attacker_ports")
        v["no_auth_line_on_attacker_ports"] = None if hits is None else len(hits) == 0
        crit = [v["N1_all_refused"], v["N2_nn_log_refused_at_once"], v["N3_no_oom_nn_alive"], v["N4_no_128MiB_buffer"]]
    else:
        v["result"] = "NOT-SCORED (arm %s)" % arm
        return v
    # any criterion False -> FAIL (a run without OOM has no dump, so P3 NA must not hide P1 False);
    # else any NA -> INVALID (rerun); else PASS
    v["result"] = "FAIL" if any(c is False for c in crit) else ("INVALID" if any(c is None for c in crit) else "PASS")
    return v

R0, S, K, A = sys.argv[1:5]
S, K, A = load(S), load(K), load(A)
out = []
for run in sorted(set(S) | set(A)):
    v = run_verdict(run, S.get(run, {}), K.get(run, {}), A.get(run, {}), os.path.join(R0, run))
    out.append(v); print(json.dumps(v))
def arm(name, need):
    rs = [v["result"] for v in out if v.get("arm") == name]
    p = rs.count("PASS"); f = rs.count("FAIL"); i = rs.count("INVALID")
    if p + f < need: res = "INCOMPLETE"
    elif f == 0 and p >= need: res = "PASS"
    elif p == 0: res = "FAIL"
    else: res = "MIXED"
    return {"arm": name, "pass": p, "fail": f, "invalid": i, "need": need, "result": res}
t, n = arm("K-T2G", 3), arm("K-NONE", 1)
print(json.dumps(t)); print(json.dumps(n))
if t["result"] == "PASS" and n["result"] == "PASS":
    lab = "CONFIRMED: unauthenticated client under Kerberos"
elif t["result"] == "FAIL" and n["result"] == "PASS":
    lab = "REFUTED: no pre-authentication OOM under Kerberos"
elif n["result"] in ("FAIL", "INVALID", "INCOMPLETE") or t["result"] == "INCOMPLETE":
    lab = "UNDECIDED: K-NONE or K-T2G incomplete/failed (setup suspect)"
else:
    lab = "NOT CONFIRMED (mixed K-T2G): report n/N"
print(json.dumps({"label": lab}))

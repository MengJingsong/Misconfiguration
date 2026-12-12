#!/usr/bin/env python3
"""C1-shipped (2026-12-12): apply the pass/fail rule of C1-shipped/DESIGN.md §6 to each run, then per arm and label.
Copy of the 2 GiB arm's verdict.py (../../C1/harness/verdict.py). Changes: test arm K-TDEF (shipped heap) instead of K-T2G;
P3 (holder) is read from the class histogram <run>/histo-at-<HISTO_AT>.txt taken during the attack (a 30 GiB heap dump
cannot be read with jhat; stage 2 T-def had no dump either): live byte[] bytes >= P3_MIN_ARRAYS x 134,217,744 B,
>= 85 % of the histogram's total bytes, and org.apache.hadoop.ipc.Server$Connection instances >= the number of 128 MiB
arrays that byte[] total can hold. k is scored from the exit heap (summarize.py k_est_from_exit_heap, as stage 2 T-def).
Usage: python3 -I verdict.py <runs-dir> <summary.jsonl> <kcheck.jsonl> <auth.jsonl>
  summary.jsonl = summarize.py output, kcheck.jsonl = kcheck.py output, auth.jsonl = authcheck.py output (same runs).
  For K-NONE runs the histogram <runs-dir>/<run>/histo-at-<HISTO_AT>.txt is read (live byte[] bytes).
Per run: PASS / FAIL / INVALID with the criteria that decided. Arms: K-TDEF (3 runs needed), K-NONE (1 run).
Optional last argument --p3-min=N overrides P3_MIN_ARRAYS (pilots at a small heap only; counted runs use the default 100).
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

P3_MIN_ARRAYS = 100     # of the 150 connections sent when the histogram is taken (stage 2 D-def: Reader 21 behind at 213)

def histo_bytes(R):
    for f in glob.glob(R + "/histo-at-*.txt"):
        try:
            for l in open(f, errors="replace"):
                m = re.match(r"\s*\d+:\s+(\d+)\s+(\d+)\s+\[B\s*$", l)
                if m: return int(m[2])
        except OSError:
            pass
    return None

def histo_full(R):
    """(byte[] bytes, total bytes, Server$Connection instances) from the histogram, or None if absent/unreadable."""
    for f in glob.glob(R + "/histo-at-*.txt"):
        try:
            t = open(f, errors="replace").read()
        except OSError:
            continue
        b = re.search(r"^\s*\d+:\s+\d+\s+(\d+)\s+\[B\s*$", t, re.M)
        tot = re.search(r"^Total\s+\d+\s+(\d+)\s*$", t, re.M)
        c = re.search(r"^\s*\d+:\s+(\d+)\s+\d+\s+org\.apache\.hadoop\.ipc\.Server\$Connection\s*$", t, re.M)
        if b and tot:
            return int(b[1]), int(tot[1]), int(c[1]) if c else 0
    return None

def tri(x):  # True / False / None(NA)
    return None if x is None else bool(x)

def run_verdict(run, s, k, a, R):
    arm = s.get("arm")
    v = {"run": run, "arm": arm}
    if arm == "K-TDEF":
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
        h = histo_full(R)
        if h is None:
            v["P3_holder"] = None
        else:
            hb, ht, hc = h; m = hb // ARR
            v["P3_histo_byte_arrays_B"] = hb; v["P3_histo_128MiB_equiv"] = m; v["P3_histo_Connection_instances"] = hc
            v["P3_share_of_histo"] = round(hb / ht, 3) if ht else None
            v["P3_holder"] = m >= P3_MIN_ARRAYS and ht > 0 and hb >= 0.85 * ht and hc >= m
        crit = [v["P1_oom_at_2544_in_reader"], v["P2_unauthenticated"], v["P3_holder"]]
        # scored predictions (not part of the rule)
        v["k_exit_heap"] = s.get("k_est_from_exit_heap")
        v["k_in_190_225"] = (190 <= v["k_exit_heap"] <= 225) if v["k_exit_heap"] else None
        v["MaxHeapSize"] = s.get("MaxHeapSize")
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

args = [x for x in sys.argv[1:] if not x.startswith("--p3-min=")]
for x in sys.argv[1:]:
    if x.startswith("--p3-min="): P3_MIN_ARRAYS = int(x.split("=", 1)[1])
R0, S, K, A = args[0:4]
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
t, n = arm("K-TDEF", 3), arm("K-NONE", 1)
print(json.dumps(t)); print(json.dumps(n))
if t["result"] == "PASS" and n["result"] == "PASS":
    lab = "CONFIRMED: unauthenticated client under Kerberos at the shipped heap"
elif t["result"] == "FAIL" and n["result"] == "PASS":
    lab = "REFUTED: no pre-authentication OOM under Kerberos at the shipped heap"
elif n["result"] in ("FAIL", "INVALID", "INCOMPLETE") or t["result"] == "INCOMPLETE":
    lab = "UNDECIDED: K-NONE or K-TDEF incomplete/failed (setup suspect)"
else:
    lab = "NOT CONFIRMED (mixed K-TDEF): report n/N"
print(json.dumps({"label": lab}))

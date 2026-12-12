#!/usr/bin/env python3
"""B32-shipped (2026-12-12): copy of the 2 GiB arm's CORRECTED verdict-v2.py (owner call 1 of ../../B32/RESULTS.md: an
attacker OOM logged without frames makes S1 NA, not False -- used from the start here). Changes: S3 (holder) is read from the
class histogram at phaseA_end (histo-A-end.txt, authcheck-shipped.py histo_A_byte_arrays_n) instead of an OOM heap dump (a
30 GiB dump cannot be read with jhat; stage 2 T-def ran without dumps): byte[] instances >= 0.9 x (k - 1) x 32,768; the
dump-based S3 is used only if a dump analysis exists and no histogram does. k range scored 175-195 (stage 2 T-def 183-185).
Input: authcheck-shipped.py output. Header of the v2 copy follows.
B32 Kerberos arm (A7, 2026-12-09) -- v2, CORRECTED COPY run beside the frozen verdict.py (RESULTS.md owner call 1):
S1 reads the stack of the first attacker OOM that HAS a stack trace (authcheck-v2.py first_att_oom_with_stack); if the
attacker OOMs carry no stack at all, S1 is NA (cannot be read), not False. k is still the first attacker OOM. Input must be
authcheck-v2.py output. Original description: apply the frozen pass/fail rule of DESIGN.md §6 to each run, then per arm and label.
Usage: python3 -I verdict.py <auth.jsonl>      (auth.jsonl = authcheck.py output for the counted runs)
Per run: PASS / FAIL / INVALID with the criteria that decided. A criterion that cannot be read is NA (None); a run with
any False criterion is FAIL; otherwise a run with an NA criterion is INVALID (rerun); otherwise PASS.
Arms: K-SASL1 (3 counted runs needed), K-PLAIN (1)."""
import json, sys

ENC_PRE = "DE AD BE EF FF FF FF FF 07 12 80 C0 FF FF 07"
STALL_PRE = "00 1C 51 FF FF FF FF 07 0A 80 E0 FF FF 07 12 80 C0 FF FF 07"
X = 134217728
CHUNKS = 32768          # byte[4096] per 128 MiB held connection (stage-2 R0 a)

def all3(*xs):  # three-valued AND: False dominates, then None (NA), else True
    if any(x is False for x in xs): return False
    if any(x is None for x in xs): return None
    return True

def eq(a, b): return None if a is None else a == b

def run_verdict(a):
    arm = a.get("arm"); v = {"run": a.get("run"), "arm": arm}
    if "crash" in a: v["result"] = "INVALID (authcheck crash)"; return v
    if arm == "K-SASL1":
        f = a.get("first_att_oom")
        dnlog = a.get("att_oom_n") is not None
        # S1: an OOM in an attacker xceiver whose stack is the SASL step-1 parse (readSaslMessage <- doSaslHandshake <-
        #     getSaslStreams, CodedInputStream chunk loop, no Receiver/op frame)
        fs = a.get("first_att_oom_with_stack")
        v["S1_oom_in_sasl_step1"] = None if not dnlog else (False if not f else (None if not fs else bool(fs.get("in_sasl_step1"))))
        v["S1_stack_from_conn"] = fs.get("conn") if fs else None
        v["endpoint"] = a.get("endpoint")
        # S2: unauthenticated
        v["S2a_sasl_step1_bytes_sent"] = None if a.get("preamble") is None else (a["preamble"] == ENC_PRE and a.get("mode") == "enc")
        v["S2b_attacker_holds_nothing"] = all3(a.get("att_env_clean"), a.get("att_cp_clean"))
        v["S2c_no_server_byte_before_oom"] = None if a.get("server_bytes_conns_before_oom") is None else a["server_bytes_conns_before_oom"] == 0
        v["S2d_no_token_or_sasl_refusal_before_oom"] = None if not dnlog else (
            a.get("block_token_fail_before_oom") == 0 and a.get("sasl_refusals_att_before_oom") == 0)
        pb = a.get("probe_base_ok")
        v["S2e_security_in_force"] = all3(a.get("conf_secure"), a.get("dn_kerberos_login"), None if pb is None else pb >= 1)
        v["S2_unauthenticated"] = all3(v["S2a_sasl_step1_bytes_sent"], v["S2b_attacker_holds_nothing"], v["S2c_no_server_byte_before_oom"],
                                       v["S2d_no_token_or_sasl_refusal_before_oom"], v["S2e_security_in_force"])
        # S3: holder in the OOM dump: >= 0.9 (k-1) x 32,768 byte[4096] in >= k-1 chunk-list backing arrays
        k = f.get("conn") if f else None
        b4, ba = a.get("dump_byte4096"), a.get("dump_backing_arrays")
        v["k"] = k
        hn = a.get("histo_A_byte_arrays_n")
        v["S3_histo_byte_arrays_n"] = hn
        if hn is not None:
            v["S3_holder"] = None if k is None else hn >= 0.9 * (k - 1) * CHUNKS
            v["S3_source"] = "histogram at phaseA_end"
        else:
            v["S3_holder"] = None if (k is None or b4 is None or ba is None) else (b4 >= 0.9 * (k - 1) * CHUNKS and ba >= k - 1)
            v["S3_source"] = "dump" if v["S3_holder"] is not None else None
        crit = [v["S1_oom_in_sasl_step1"], v["S2_unauthenticated"], v["S3_holder"]]
        # scored, not part of the rule
        v["k_in_175_195"] = None if k is None else 175 <= k <= 195
        v["jstack_sasl_threads"] = a.get("jstack_sasl_threads")
        v["held_closed_before_oom"] = a.get("att_held_closed_before_oom")
        v["socket_timeout_lines"] = a.get("socket_timeout_lines")
        v["jstack_sasl_chunk_threads"] = a.get("jstack_sasl_chunk_threads")
        v["probe"] = [a.get("probe_base_ok"), a.get("probe_base_n"), a.get("probe_att_ok"), a.get("probe_att_n")]
    elif arm == "K-PLAIN":
        n = a.get("att_conns")
        v["N1_all_refused"] = None if a.get("preamble") is None else (
            a["preamble"] == STALL_PRE and n == 32 and a.get("att_closed_by_server") == 32 and a.get("att_ports_n") == 32)
        d = a.get("sasl_refusal_delay_max_s")
        v["N2_refusal_delay_max_s"] = d
        v["N2_dn_refused_each_at_once"] = None if a.get("sasl_refusals_att_ports") is None else (
            a["sasl_refusals_att_ports"] == 32 and d is not None and d <= 1.0)
        v["N3_no_oom_dn_alive"] = None if (a.get("att_oom_n") is None or a.get("victim") is None) else (
            a["att_oom_n"] == 0 and a["other_oom_n"] == 0 and a["victim"] == "alive")
        hb = a.get("histo_A_byte_arrays_B")
        v["N4_histo_byte_arrays_B"] = hb
        v["N4_no_buffer_held"] = None if hb is None else hb < X
        pn, po = a.get("probe_att_n"), a.get("probe_att_ok")
        v["N5_probe_unaffected"] = None if pn is None else (pn >= 10 and po >= 0.95 * pn)
        crit = [v["N1_all_refused"], v["N2_dn_refused_each_at_once"], v["N3_no_oom_dn_alive"], v["N4_no_buffer_held"], v["N5_probe_unaffected"]]
    else:
        v["result"] = "NOT-SCORED (arm %s)" % arm
        return v
    v["result"] = "FAIL" if any(c is False for c in crit) else ("INVALID" if any(c is None for c in crit) else "PASS")
    return v

out = []
for l in open(sys.argv[1]):
    if l.strip():
        v = run_verdict(json.loads(l)); out.append(v); print(json.dumps(v))

def arm(name, need):
    rs = [v["result"] for v in out if v.get("arm") == name]
    p = rs.count("PASS"); f = rs.count("FAIL"); i = len(rs) - p - f
    if p + f < need: res = "INCOMPLETE"
    elif f == 0: res = "PASS"
    elif p == 0: res = "FAIL"
    else: res = "MIXED"
    return {"arm": name, "pass": p, "fail": f, "invalid": i, "need": need, "result": res}
s, n = arm("K-SASL1", 3), arm("K-PLAIN", 1)
print(json.dumps(s)); print(json.dumps(n))
if n["result"] != "PASS":
    lab = "UNDECIDED: K-PLAIN not PASS (SASL protection not shown in force, or setup suspect)"
elif s["result"] == "PASS":
    lab = "CONFIRMED: unauthenticated client under Kerberos (SASL data-transfer protection) at the shipped heap"
elif s["result"] == "FAIL":
    lab = "REFUTED: no pre-authentication OOM under Kerberos with SASL data-transfer protection at the shipped heap"
elif s["result"] == "INCOMPLETE":
    lab = "UNDECIDED: K-SASL1 incomplete"
else:
    lab = "NOT CONFIRMED (mixed K-SASL1): report n/N"
print(json.dumps({"label": lab}))

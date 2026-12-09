#!/usr/bin/env python3
"""C5 Kerberos arm (A7, 2026-12-09): apply the frozen pass/fail rule of DESIGN.md §6 to authcheck.py output.
Usage: python3 -I verdict.py <auth.jsonl>
Per run: PASS / FAIL / INVALID with the criteria that decided. A criterion that cannot be read is NA (None). Any False
criterion -> FAIL; else any NA -> INVALID (rerun); else PASS. Then per arm (K-ANY: 3 counted runs, K-NOCRED: 1) and the
label consequence."""
import json, sys

def all3(*xs):  # three-valued AND: False dominates, then None (NA), else True
    if any(x is False for x in xs): return False
    if any(x is None for x in xs): return None
    return True

def cmp(x, f):
    return None if x is None else bool(f(x))

def kany(a, v):
    dnlog = a.get("att_oom_n") is not None
    fs = a.get("first_att_oom_with_stack")
    # K1 endpoint: an OOM in an attacker WRITE_BLOCK xceiver at the packet-buffer allocation; read from the first attacker OOM
    #    that has frames (an OOM printed without frames is NA, never "another stack")
    v["K1_packet_buffer_oom"] = None if not dnlog else (False if a["att_oom_n"] == 0 else (None if not fs else bool(fs.get("packet_buffer"))))
    # K2 authenticated as alice only, no superuser
    v["K2a_attacker_is_alice"] = all3(cmp(a.get("ugi_user"), lambda x: x == "alice@EXAMPLE.COM"), cmp(a.get("ugi_auth"), lambda x: x == "KERBEROS"),
                                      a.get("ugi_kerberos_creds"), cmp(a.get("ccache_principal"), lambda x: x == "alice@EXAMPLE.COM"))
    v["K2b_holds_only_alices_ticket"] = all3(a.get("att_env_ok"), a.get("att_cp_ok"), a.get("att_cmd_no_keytab"), a.get("att_conf_ok"))
    ap = a.get("audit_att_principals"); live = a.get("audit_live")
    if ap is None or live is None or live is False or not a.get("att_nn_ports"): k2c = None
    else: k2c = set(ap) == {"alice@EXAMPLE.COM/KERBEROS"} and a.get("audit_att_failed") == 0
    v["K2c_nn_audit_on_attacker_sockets_alice_only"] = k2c
    so = a.get("streams_opened")
    v["K2d_no_superuser_ops_alice_in_home"] = all3(cmp(a.get("audit_window_superuser"), lambda x: x == 0),
                                                   cmp(a.get("hdfs_audit_superuser_in_window"), lambda x: x == 0), a.get("hdfs_audit_alice_ok"),
                                                   None if (so is None or a.get("hdfs_audit_alice_creates") is None) else a["hdfs_audit_alice_creates"] >= so)
    v["K2e_own_write_token_sasl_each_stream"] = all3(None if so is None else (so >= 1 and a.get("streams_own_write_token_sasl") == so),
                                                     cmp(a.get("sasl_fail_before_oom"), lambda x: x == 0),
                                                     cmp(a.get("block_token_fail_before_oom"), lambda x: x == 0),
                                                     cmp(a.get("sasl_refusals_att"), lambda x: x == 0))
    v["K2f_security_in_force"] = all3(a.get("conf_secure"), a.get("dn_kerberos_login"), cmp(a.get("probe_base_ok"), lambda x: x >= 1))
    v["K2_alice_only"] = all3(v["K2a_attacker_is_alice"], v["K2b_holds_only_alices_ticket"], v["K2c_nn_audit_on_attacker_sockets_alice_only"],
                              v["K2d_no_superuser_ops_alice_in_home"], v["K2e_own_write_token_sasl_each_stream"], v["K2f_security_in_force"])
    # K3 holder in the OOM dump
    k = a.get("k"); d = a.get("dump")
    v["k"] = k
    if k is None or not d or d.get("n_16777218") is None: v["K3_holder_in_dump"] = None
    else: v["K3_holder_in_dump"] = (d["n_16777218"] >= 0.9 * (k - 1) and (d.get("hbb_ref_packetreceiver") or 0) >= 1
                                    and (d.get("pr_ref_blockreceiver") or 0) >= 1)
    v["dump_n_16777218"] = d.get("n_16777218") if d else None
    # scored, not part of the rule
    v["k_in_104_122"] = None if k is None else 104 <= k <= 122
    v["endpoint"] = a.get("endpoint"); v["victim"] = a.get("victim"); v["dn_exited"] = a.get("dn_exited")
    v["oom_after_start_s"] = a.get("oom_after_start_s"); v["server_closes_before_oom"] = a.get("server_closes_before_oom")
    v["first_att_oom_type"] = a.get("first_att_oom_type"); v["att_oom_nostack_n"] = a.get("att_oom_nostack_n")
    v["probe"] = a.get("probe")
    return [v["K1_packet_buffer_oom"], v["K2_alice_only"], v["K3_holder_in_dump"]]

def knocred(a, v):
    na, nb = a.get("na"), a.get("nb")
    v["N1_holds_nothing"] = all3(a.get("att_env_ok"), a.get("att_cp_ok"), a.get("att_cmd_clean"),
                                 cmp(a.get("att_self_env"), lambda x: x == "[PATH]"),
                                 None if "att_self_krb5_prop" not in a or a.get("t_attack") is None else a.get("att_self_krb5_prop") in (None, "null"))
    at = a.get("attempts")
    if at is None or na is None: v["N2_plain_refused_at_once"] = None
    else: v["N2_plain_refused_at_once"] = (at.get("plain", 0) == na and na >= 1 and a.get("plain_closed_by_server") == na
                                           and a.get("plain_close_max_s") is not None and a["plain_close_max_s"] <= 1.0
                                           and a.get("plain_dn_refusal_lines") == na)
    if at is None or nb is None: v["N3_sasl_refused"] = None
    else: v["N3_sasl_refused"] = (at.get("empty", 0) == nb and at.get("forged", 0) == nb and nb >= 1
                                  and a.get("empty_refused") == nb and a.get("forged_refused") == nb
                                  and a.get("forged_server_token_refusal") == nb
                                  and max(a.get("empty_refuse_max_s") or 99, a.get("forged_refuse_max_s") or 99) <= 5.0
                                  and a.get("sasl_ok_n") == 0 and a.get("prefix_sent_after_sasl_n") == 0)
    ld = a.get("live_dump")
    v["N4_live_dump_ge16MB_arrays"] = ld.get("n_ge_16000000") if ld else None
    v["N4_no_buffer_dn_unaffected"] = all3(cmp(a.get("oom_n"), lambda x: x == 0), cmp(a.get("victim"), lambda x: x == "alive"),
                                           None if not ld or ld.get("n_ge_16000000") is None else ld["n_ge_16000000"] == 0)
    p = a.get("probe")
    v["N5_probe_unaffected"] = None if not p else (p["att_n"] >= 10 and p["att_ok"] >= 0.95 * p["att_n"])
    # scored
    v["nn_refused_simple"] = a.get("nn_refused_simple"); v["plain_close_max_s"] = a.get("plain_close_max_s")
    v["empty_refuse_max_s"] = a.get("empty_refuse_max_s"); v["forged_refuse_max_s"] = a.get("forged_refuse_max_s")
    v["empty_errors"] = a.get("empty_errors"); v["forged_errors"] = a.get("forged_errors")
    v["empty_dn_lines"] = a.get("empty_dn_lines"); v["forged_dn_lines"] = a.get("forged_dn_lines"); v["probe"] = p
    v["_reached_allocation"] = bool((a.get("sasl_ok_n") or 0) > 0 or (a.get("oom_n") or 0) > 0 or (ld and (ld.get("n_ge_16000000") or 0) > 0))
    return [v["N1_holds_nothing"], v["N2_plain_refused_at_once"], v["N3_sasl_refused"], v["N4_no_buffer_dn_unaffected"], v["N5_probe_unaffected"]]

def run_verdict(a):
    arm = a.get("arm"); v = {"run": a.get("run"), "arm": arm}
    if "crash" in a: v["result"] = "INVALID (authcheck crash)"; return v
    if arm == "K-ANY": crit = kany(a, v)
    elif arm == "K-NOCRED": crit = knocred(a, v)
    else: v["result"] = "NOT-SCORED (arm %s)" % arm; return v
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
s, n = arm("K-ANY", 3), arm("K-NOCRED", 1)
print(json.dumps(s)); print(json.dumps(n))
reached = any(v.get("_reached_allocation") for v in out if v.get("arm") == "K-NOCRED")
if n["result"] == "FAIL" and reached:
    lab = "REFUTED (lower half): a peer without credentials reached the packet-buffer allocation under Kerberos"
elif n["result"] != "PASS":
    lab = "UNDECIDED: K-NOCRED not PASS (the no-credential refusal not shown cleanly)"
elif s["result"] == "PASS":
    lab = "CONFIRMED: any user name (a real principal, no grant) under Kerberos; no-credential peer refused before the allocation"
elif s["result"] == "FAIL":
    lab = "REFUTED (upper half): an ordinary principal did not reach the OOM under Kerberos as run; no-credential peer refused"
elif s["result"] == "INCOMPLETE":
    lab = "UNDECIDED: K-ANY incomplete"
else:
    lab = "NOT CONFIRMED (mixed K-ANY): report n/N"
print(json.dumps({"label": lab}))

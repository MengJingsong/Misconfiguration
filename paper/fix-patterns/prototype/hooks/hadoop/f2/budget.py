#!/usr/bin/env python3
"""A18 Hadoop F2: budget.py (DESIGN 7; inputs per DESIGN 2.3, 5.1, 5.3). Writes a DRAFT budget.json; nothing is frozen
here (the owner signs F2).

Inputs (a directory holding the F2 run directories, or copies of their small files):
  f2-wu-<case>-<i>/warmup.txt   OFF idle warm-ups: heap used after jcmd GC.run (L_base, R-M6)
  f2-h13-measure-1/h13.json     H-B13 per-entry size, candidate = with_names (owner ruling 2026-12-16)
  f2-*-stock-*/probe-nm.log, probe-victim.log, run.log   STOCK matched controls (P_ref), when present
Formulas:
  B = (1 - h) * Xmx - C_cache - L_base, h = 0.15, Xmx = 2 GiB, C_cache = 0 (Hadoop, DESIGN 2.3)
  L_base(case) = max over the case's warm-ups of (heap after full GC - cache occupancy - pool counters - ledger charges);
    in OFF the last two are 0 and Hadoop has no ledger-external cache; the IndexCache's idle entries are reported.
  L_base(NM) = max over both cases (one NM, one B for the pair and the combined attack).
  delta(case) = largest legitimate single D1 charge of the case's matched control + quantum x threads (D1 Hadoop
    charges are not batched: 0) + G1 rounding (Parallel: 0).
  feasibility (DESIGN 2.3, R-M5): B >= sum SYSTEM caps (Hadoop: none, 0) + 4 x largest legitimate single charge of the
    case's matched control. Owner ruling 2026-12-16: this is the HB-S8 chunk-pool rule; it does not apply to H-B13
    (delta(H-B13) informational); the H-B8 check is kept as computed.
  s (DESIGN 5.3) = min(0.6 * (Xmx - L_base), 0.95 * B); PARTITION separable iff s > B/2.
  K8 = s / e8 (e8 = 8,289 B, case-measured STOCK entry); N13 = s / (e13 + j13) (e13 = candidate shell + perchar x path chars of
    an attacker entry: container log dir path + '/' + 255-char name; j13 = 4 x 255, the D1 join charge per entry;
    owner ruling 2026-12-17).
  P_ref(case) = median over the 3 STOCK controls of the probe OK fraction over ops started in the attack window
    (H-B8: NM web probe; H-B13: victim-AM launch probe; combined: both probes together, each also reported).
Usage: budget.py <dir> [--out budget.json] [--path-chars N]
"""
import argparse, glob, json, os, re, statistics, sys

GiB = 1 << 30
XMX = 2 * GiB
H = 0.15
C_CACHE = 0
E8 = 8289                    # H-B8 STOCK bytes per entry (case R0 calibration, 4,000-char key)
E8_D1_ENTRY_CHARGE = 24 + (16 + 2 * 4000 + 7) // 8 * 8 + 32 + 40   # the largest single D1 charge of one key (entry site)


def align8(n):
    return (n + 7) // 8 * 8


def read_kv(p):
    d = {}
    for line in open(p):
        k, _, v = line.strip().partition(" ")
        d[k] = v
    return d


def warmups(d, case):
    out = []
    for p in sorted(glob.glob(os.path.join(d, "f2-wu-%s-*" % case, "warmup.txt"))):
        kv = read_kv(p)
        used = int(float(kv.get("heap_used_after_gc_bytes", "0") or 0))
        led = kv.get("ledger_used", "")
        out.append({"run": os.path.basename(os.path.dirname(p)), "heap_after_gc": used,
                    "heap_after_histo_gc": int(float(kv.get("heap_used_after_histo_gc_bytes", "0") or 0)),
                    "indexcache_entries": int(kv.get("indexcache_entries", "0") or 0),
                    "ledger_used": int(led) if led.isdigit() else 0,
                    "l_base": used - (int(led) if led.isdigit() else 0)})
    return out


def probe_fraction(run_dir):
    """OK fraction of NM-probe ops (and victim-probe ops) started inside the attack window of run.log."""
    rl = os.path.join(run_dir, "run.log")
    if not os.path.exists(rl):
        return None
    t0 = t1 = None
    for line in open(rl):
        ms = line.split(" ", 1)[0]
        if not ms.isdigit():
            continue
        t = int(ms) / 1000.0
        if t0 is None and ("H-B8 fetch keys=" in line or "submit H-B13 attacker" in line):
            t0 = t
        if "victim NM=" in line:          # cluster_stop: end of the run's window
            t1 = t
    if t0 is None or t1 is None:
        return None
    res = {"window_s": round(t1 - t0, 1)}
    for name in ("probe-nm.log", "probe-victim.log"):
        p = os.path.join(run_dir, name)
        if not os.path.exists(p):
            continue
        ok = n = 0
        for line in open(p):
            f = line.split()
            if len(f) < 3:
                continue
            try:
                t = float(f[0])
            except ValueError:
                continue
            t = t / 1000.0 if t > 1e11 else t
            if t0 <= t <= t1:
                n += 1
                ok += f[2] == "OK"
        res[name] = {"ops": n, "ok": ok, "P": round(ok / n, 4) if n else None}
    tot = sum(v["ops"] for k, v in res.items() if isinstance(v, dict))
    okk = sum(v["ok"] for k, v in res.items() if isinstance(v, dict))
    res["P_all"] = round(okk / tot, 4) if tot else None
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("dir")
    ap.add_argument("--out", default="budget.json")
    ap.add_argument("--path-chars", type=int, default=None,
                    help="attacker entry path length (default: from the measurement run's by_path_length max)")
    a = ap.parse_args()
    out = {"status": "DRAFT (not frozen; owner signs F2)", "xmx": XMX, "h": H, "c_cache": C_CACHE}

    wu = {c: warmups(a.dir, c) for c in ("b8", "b13")}
    out["warmups"] = wu
    lb = {c: max((w["l_base"] for w in v), default=None) for c, v in wu.items()}
    out["l_base_case"] = lb
    have = [v for v in lb.values() if v is not None]
    if not have:
        sys.exit("no warm-ups found")
    L = max(have)
    out["l_base_nm"] = L
    B = int((1 - H) * XMX - C_CACHE - L)
    out["B"] = B
    out["B_MiB"] = round(B / 2**20, 1)

    # H-B13 per-entry size (with_names candidate)
    hj = os.path.join(a.dir, "f2-h13-measure-1", "h13.json")
    e13 = None
    if os.path.exists(hj):
        h = json.load(open(hj))
        cand = h.get("candidate")
        out["h13"] = {"candidate": cand, "fs_graph_only": h.get("fs_graph_only"), "r2": h.get("r2"),
                      "n_entries": h.get("n_entries"), "by_path_length": h.get("by_path_length"),
                      "names": h.get("names")}
        pc = a.path_chars
        if pc is None and h.get("by_path_length"):
            pc = max(int(x) for x in h["by_path_length"])
        if cand and pc:
            e13 = cand["shell"] + cand["perchar"] * pc
            out["h13"]["attacker_path_chars"] = pc
            out["h13"]["e13_bytes_per_entry"] = round(e13, 1)

    # delta and feasibility per case (matched controls: H-B8 CA = one 4,000-char key; H-B13 CA1 = 200k files)
    cases = {}
    largest_b8 = E8_D1_ENTRY_CHARGE
    cases["H-B8"] = {"matched_control": "CA: one key (L = 4,000), 400,000 requests",
                     "largest_legit_single_charge": largest_b8,
                     "delta": largest_b8 + 0 + 0}
    if e13:
        n = 200000
        listing = align8(16 + 4 * n) + int(round(n * e13))
        join = 4 * n * 255
        largest_b13 = max(listing, join)
        cases["H-B13"] = {"matched_control": "CA1: one failing container, 200,000 files (255-char names)",
                          "listing_charge": listing, "join_charge": join,
                          "largest_legit_single_charge": largest_b13, "delta": largest_b13}
    for c, v in cases.items():
        need = 0 + 4 * v["largest_legit_single_charge"]
        v["feasibility"] = {"rule": "B >= sum SYSTEM caps (0) + 4 x largest legitimate single charge",
                            "required": need, "B": B, "pass": B >= need}
    if "H-B13" in cases:
        cases["H-B13"]["feasibility"]["applies"] = False
        cases["H-B13"]["delta_informational"] = True
        cases["H-B13"]["note"] = ("Owner ruling 2026-12-16: the feasibility rule is the HB-S8 chunk-pool rule (DESIGN 2.3, "
                                  "R-M5) and does not apply to H-B13; delta(H-B13) is recorded as informational. CA1 stays "
                                  "as designed (x under D1 and BREAKER, 5.2): run and reported, not scored.")
    cases["H-B8"]["note"] = "Check kept as computed (owner ruling 2026-12-16: fine either way)."
    out["cases"] = cases
    out["delta_combined"] = max(v["delta"] for v in cases.values())
    out["delta_combined_note"] = "max over the cases; the H-B13 term is informational (owner ruling 2026-12-16)"

    # combined construction (5.3)
    s = min(0.6 * (XMX - L), 0.95 * B)
    comb = {"s": int(s), "s_MiB": round(s / 2**20, 1), "B_half": B // 2, "partition_separable": s > B / 2,
            "K8": int(s // E8), "e8": E8}
    if e13:
        j13 = 4 * 255     # D1 join charge per entry (B13_JOIN, ContainerLaunch:767-780: 4 x name chars; names 255 chars)
        comb["N13"] = int(s // (e13 + j13))
        comb["e13"] = round(e13, 1)
        comb["j13"] = j13
        comb["N13_formula"] = ("N13 = s / (e13 + j13): s counts both H-B13 D1 charge rows, the listing (e13 per entry) and "
                               "the name join (j13 = 4 x 255 chars per entry) (owner ruling 2026-12-17)")
        comb["N13_first_sizing_superseded"] = {"N13": int(s // e13), "formula": "s / e13",
                                               "note": "first sizing; 2 STOCK runs reached E (stop 2); superseded by the "
                                                       "owner ruling 2026-12-17"}
        comb["join_transient_note"] = ("D1 charges the join as 4 x chars (the final string); the StringBuilder's transient "
                                       "doubling copy during the join is not charged by D1")
    out["combined"] = comb

    # reclaim margin: default 1 MiB (owner ruling R4); reported, not tuned here
    out["reclaim_margin"] = {"value": 1 << 20, "source": "default (owner ruling 2026-12-16); no F2 data argue otherwise yet"}

    # P_ref and windows from STOCK controls, when present
    pref = {}
    # which probe sets P_ref: H-B8 = NM web probe; H-B13 = the victim-AM launch probe (owner 2026-12-16; the NM probe
    # is reported too); combined = both probes together (P_all), each reported
    use = {"H-B8": "probe-nm.log", "H-B13": "probe-victim.log", "combined": "P_all"}
    for case, pat in (("H-B8", "f2-b8-ca-stock-*"), ("H-B13", "f2-b13-ca1-stock-*"), ("combined", "f2-comb-ca-stock-*")):
        runs = sorted(glob.glob(os.path.join(a.dir, pat)))
        vals = {os.path.basename(r): probe_fraction(r) for r in runs}
        per = {}
        for key in ("probe-nm.log", "probe-victim.log", "P_all"):
            xs = []
            for v in vals.values():
                if not v:
                    continue
                x = v.get(key)
                x = x.get("P") if isinstance(x, dict) else x
                if x is not None:
                    xs.append(x)
            per[key] = {"values": xs, "median": statistics.median(xs) if xs else None}
        pr = per[use[case]]["median"]
        pref[case] = {"runs": vals, "by_probe": per, "P_ref_from": use[case], "P_ref": pr, "n_runs": len(runs),
                      "floor_0.90_pass": (pr >= 0.90) if pr is not None else None}
    out["p_ref"] = pref
    out["window"] = {"H-B8": "original: 600 s hold + 300 s post-hold (rule W)",
                     "H-B13": "attack submit -> failure handled + 120 s (case stopping budget)"}
    def endpoint(r):
        if any("OutOfMemoryError" in open(f, errors="replace").read()
               for f in (os.path.join(r, "logs", "nm.log"), os.path.join(r, "nm.out")) if os.path.exists(f)):
            return True
        ep = os.path.join(r, "endpoint.txt")
        t = open(ep, errors="replace").read() if os.path.exists(ep) else ""
        return "victim NM=exited" in t or "java.lang.OutOfMemoryError" in t or bool(glob.glob(os.path.join(r, "*.hprof")))
    def runs(pat):
        return {os.path.basename(r): r for r in sorted(glob.glob(os.path.join(a.dir, pat)))}
    reruns = {}
    for n, r in runs("f2-b13-stock-*").items():
        cj = os.path.join(r, "h13-count.json")
        reruns[n] = {"E": endpoint(r), "entries_at_oom": json.load(open(cj)).get("n_entries") if os.path.exists(cj) else None}
    out["h13_stock_reruns"] = {"runs": reruns, "case_band": 589000, "void_if_outside": 0.25}
    out["off_attack_checks"] = {n: {"E": endpoint(r)} for pat in ("f2-b8-off-attack-*", "f2-b13-off-attack-*")
                                for n, r in runs(pat).items()}
    def run_params(r):
        for line in open(os.path.join(r, "run.log")):
            m = re.search(r"case=combined COMPONENT=(\w+) .*S_BYTES=(\w+) K8=(\d+) N13=(\d+)", line)
            if m:
                return {"component": m.group(1), "K8": int(m.group(3)), "N13": int(m.group(4))}
        return {}
    comps = {}
    for n, r in runs("f2-comp-*-stock-*").items():
        d = dict(run_params(r), E=endpoint(r))
        if d.get("component") == "b13" and comb.get("N13") and d.get("N13") != comb["N13"]:
            d["superseded"] = "first sizing (N13 = s / e13); owner ruling 2026-12-17"
        comps[n] = d
    out["components_alone_stock"] = comps
    b13cur = [v for v in comps.values() if v.get("component") == "b13" and "superseded" not in v]
    if any(v["E"] for v in b13cur):
        out["combined_construction"] = {
            "verdict": "Hadoop combined test not constructible under the rule (DESIGN 5.3; owner ruling 2026-12-17)",
            "reason": "the H-B13 component alone at N13 = s/(e13 + j13) reached the endpoint in STOCK "
                      "(%d of %d runs started, run concurrently on pc82 and pc91; run 2 not started after the stop)" % (sum(v["E"] for v in b13cur), len(b13cur)),
            "not_run": ["H-B8 component alone runs 2-3", "combined STOCK calibration", "combined matched controls x3 (P_ref combined)"]}
    for c in ("b8", "b13"):
        cur = [v for v in comps.values() if v.get("component") == c and "superseded" not in v]
        out.setdefault("components_alone_summary", {})[c] = "E %d/%d" % (sum(v["E"] for v in cur), len(cur))
    steps = {}
    for n, r in runs("f2-comb-stock-s*").items():
        st = n.split("-")[3]
        sb = None
        for line in open(os.path.join(r, "run.log")):
            m = re.search(r"case=combined .*S_BYTES=(\d+) K8=(\d+) N13=(\d+)", line)
            if m:
                sb = [int(x) for x in m.groups()]
                break
        d = steps.setdefault(st, {"s": sb[0] if sb else None, "K8": sb[1] if sb else None, "N13": sb[2] if sb else None,
                                  "runs": {}})
        d["runs"][n] = {"E": endpoint(r)}
    for d in steps.values():
        d["E"] = "%d/%d" % (sum(v["E"] for v in d["runs"].values()), len(d["runs"]))
    out["combined_calibration_stock"] = steps
    if e13:
        margin = out["reclaim_margin"]["value"]
        n_thr = int((B - margin - 16) // (e13 + 4))
        oom = [v["entries_at_oom"] for v in reruns.values() if v["entries_at_oom"]]
        oom_med = statistics.median(oom) if oom else None
        out["observation_h13_threshold"] = {
            "note": "measured, not acted on (owner 2026-12-16): D1 refuses an H-B13 listing (empty ledger) above n_refuse",
            "n_B_over_e13": int(B // e13), "n_refuse_with_array_and_margin": n_thr,
            "stock_entries_at_oom": oom, "stock_entries_at_oom_median": oom_med,
            "ratio_n_refuse_over_stock_oom": round(n_thr / oom_med, 3) if oom_med else None}
    json.dump(out, open(a.out, "w"), indent=1, sort_keys=True)
    print(json.dumps({k: out[k] for k in ("B", "B_MiB", "l_base_nm", "l_base_case", "delta_combined", "combined")},
                     sort_keys=True))
    for c, v in cases.items():
        print(c, "delta", v["delta"], "feasibility", v["feasibility"])
    for c, v in pref.items():
        print("P_ref", c, v["P_ref"], v["floor_0.90_pass"])


if __name__ == "__main__":
    main()

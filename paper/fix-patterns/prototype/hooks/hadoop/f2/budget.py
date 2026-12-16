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
  feasibility (DESIGN 2.3): B >= sum SYSTEM caps (Hadoop: none, 0) + 4 x largest legitimate single charge of the
    case's matched control.
  s (DESIGN 5.3) = min(0.6 * (Xmx - L_base), 0.95 * B); PARTITION separable iff s > B/2.
  K8 = s / e8 (e8 = 8,289 B, case-measured STOCK entry); N13 = s / e13 (e13 = candidate shell + perchar x path chars of
    an attacker entry: container log dir path + '/' + 255-char name).
  P_ref(case) = median over the 3 STOCK controls of the probe OK fraction over ops started in the attack window.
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
    out["cases"] = cases
    out["delta_combined"] = max(v["delta"] for v in cases.values())

    # combined construction (5.3)
    s = min(0.6 * (XMX - L), 0.95 * B)
    comb = {"s": int(s), "s_MiB": round(s / 2**20, 1), "B_half": B // 2, "partition_separable": s > B / 2,
            "K8": int(s // E8), "e8": E8}
    if e13:
        comb["N13"] = int(s // e13)
        comb["e13"] = round(e13, 1)
    out["combined"] = comb

    # reclaim margin: default 1 MiB (owner ruling R4); reported, not tuned here
    out["reclaim_margin"] = {"value": 1 << 20, "source": "default (owner ruling 2026-12-16); no F2 data argue otherwise yet"}

    # P_ref and windows from STOCK controls, when present
    pref = {}
    for case, pat in (("H-B8", "f2-b8-ca-stock-*"), ("H-B13", "f2-b13-ca1-stock-*"), ("combined", "f2-comb-ca-stock-*")):
        runs = sorted(glob.glob(os.path.join(a.dir, pat)))
        vals = {os.path.basename(r): probe_fraction(r) for r in runs}
        ps = [v["P_all"] for v in vals.values() if v and v.get("P_all") is not None]
        pref[case] = {"runs": vals, "P_ref": statistics.median(ps) if ps else None,
                      "floor_0.90_pass": (statistics.median(ps) >= 0.90) if ps else None}
    out["p_ref"] = pref
    out["window"] = {"H-B8": "original: 600 s hold + 300 s post-hold (rule W)",
                     "H-B13": "attack submit -> failure handled + 120 s (case stopping budget)"}
    json.dump(out, open(a.out, "w"), indent=1, sort_keys=True)
    print(json.dumps({k: out[k] for k in ("B", "B_MiB", "l_base_nm", "l_base_case", "delta_combined", "combined")},
                     sort_keys=True))
    for c, v in cases.items():
        print(c, "delta", v["delta"], "feasibility", v["feasibility"])
    for c, v in pref.items():
        print("P_ref", c, v["P_ref"], v["floor_0.90_pass"])


if __name__ == "__main__":
    main()

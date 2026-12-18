#!/usr/bin/env python3
"""A18 Hadoop F2: budget.py (DESIGN 7; inputs per DESIGN 2.3, 5.1, 5.3). Writes a DRAFT budget.json; nothing is frozen
here (the owner signs F2).

Inputs (a directory holding the F2 run directories, or copies of their small files):
  f2-wu-<case>-<i>/warmup.txt   OFF idle warm-ups: heap used after jcmd GC.run (L_base, R-M6)
  f2-wu-<case>-<i>/jmx-pools.json  OFF idle warm-ups: NM /jmx MemoryPool beans after GC.run (f2-warmup.sh); H = the
                                "PS Old Gen" Usage.max (AMENDMENT-A2: Parallel GC -> old-generation max capacity)
  f2-h13-measure-1/h13.json     H-B13 per-entry size, candidate = with_names (owner ruling 2026-12-16)
  f2-*-stock-*/probe-nm.log, probe-victim.log, run.log   STOCK matched controls (P_ref), when present
Formulas:
  AMENDMENT-A2 (2026-12-17): H = heap capacity for long-lived data = old-generation max on Parallel/CMS (read at the OFF
    idle warm-ups; all must agree), Xmx on G1. H replaces Xmx in B, s and the A1 3 window F = H - L_base. BREAKER keeps
    0.95 x Xmx (a18.xmx = 2 GiB).
  B = (1 - h) * H - C_cache - L_base, h = 0.15, C_cache = 0 (Hadoop, DESIGN 2.3; F1 used Xmx = 2 GiB: superseded by A2)
  L_base(case) = max over the case's warm-ups of (heap after full GC - cache occupancy - pool counters - ledger charges);
    in OFF the last two are 0 and Hadoop has no ledger-external cache; the IndexCache's idle entries are reported.
  L_base(NM) = max over both cases (one NM, one B for the pair and the combined attack).
  delta(case) = largest legitimate single D1 charge of the case's matched control + quantum x threads (D1 Hadoop
    charges are not batched: 0) + G1 rounding (Parallel: 0).
  feasibility (DESIGN 2.3, R-M5): B >= sum SYSTEM caps (Hadoop: none, 0) + 4 x largest legitimate single charge of the
    case's matched control. Owner ruling 2026-12-16: this is the HB-S8 chunk-pool rule; it does not apply to H-B13
    (delta(H-B13) informational); the H-B8 check is kept as computed.
  s (DESIGN 5.3, A2) = min(0.6 * (H - L_base), 0.95 * B); PARTITION separable iff s > B/2.
  K8 = s / e8 (e8 = 8,289 B, case-measured STOCK entry); N13 = s / (e13 + j13) (e13 = candidate shell + perchar x path chars of
    an attacker entry: container log dir path + '/' + 255-char name; j13 = 4 x 255 + 522 = 1,542, the D1 join and joincopy charges per
    entry; owner rulings 2026-12-17).
  P_ref(case) = median over the 3 STOCK controls of the probe OK fraction over ops started in the attack window
    (H-B8: NM web probe; H-B13: victim-AM launch probe; combined: both probes together, each also reported).
Usage: budget.py <dir> [--out budget.json] [--path-chars N]
"""
import argparse, glob, json, os, re, statistics, sys

GiB = 1 << 30
XMX = 2 * GiB                # a18.xmx; BREAKER limit 0.95 x XMX (unchanged by A2)
HROOM = 0.15                 # headroom h (DESIGN 2.3)
OLD_GEN_POOLS = ("PS Old Gen", "CMS Old Gen")
C_CACHE = 0
E8 = 8289                    # H-B8 STOCK bytes per entry (case R0 calibration, 4,000-char key)
E8_D1_ENTRY_CHARGE = 24 + (16 + 2 * 4000 + 7) // 8 * 8 + 32 + 40   # the largest single D1 charge of one key (entry site)
# Review m1 (2026-12-17): the D1 holding per key is the sum over the three H-B8 D1 sites. P = 1 reducer (IxFloodOL
# setNumReduceTasks(1); smoke-d1-1 ledger: spill 2,714,712 B / 16,159 entries = 168, queue 387,816 / 16,159 = 24).
E8_D1_SPILL_P1 = 24 + 48 + 56 + (16 + 24 * 1 + 7) // 8 * 8                 # SpillRecord shell + HeapByteBuffer + LongBuffer + long[]
E8_D1_QUEUE = 24                                                            # LinkedBlockingQueue node
E8_D1_PER_KEY = E8_D1_ENTRY_CHARGE + E8_D1_SPILL_P1 + E8_D1_QUEUE           # 8,304
C1_FRAME_D1 = 134217728 + 16                                                # array(dataLength) of one 128 MiB frame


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


def old_gen_max(d):
    """AMENDMENT-A2: H = the old-generation pool max (MemoryPoolMXBean Usage.max) at every OFF idle warm-up."""
    vals = {}
    for p in sorted(glob.glob(os.path.join(d, "f2-wu-*", "jmx-pools.json"))):
        for b in json.load(open(p)).get("beans", []):
            nm = b.get("name", "")
            if any("name=" + g in nm for g in OLD_GEN_POOLS):
                vals[os.path.basename(os.path.dirname(p))] = {"pool": nm.split("name=", 1)[1],
                                                              "max": b["Usage"]["max"],
                                                              "committed": b["Usage"]["committed"]}
    return vals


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
    out = {"status": "DRAFT (not frozen; owner signs F2)", "xmx": XMX, "h": HROOM, "c_cache": C_CACHE,
           "breaker_limit": int(0.95 * XMX), "breaker_note": "BREAKER: heap used vs 0.95 x Xmx (unchanged by AMENDMENT-A2)"}
    og = old_gen_max(a.dir)
    if not og:
        sys.exit("no old-generation pool max in f2-wu-*/jmx-pools.json (AMENDMENT-A2: run one OFF warm-up)")
    maxes = sorted({v["max"] for v in og.values()})
    if len(maxes) != 1:
        sys.exit("old-generation max differs between warm-ups: %s" % maxes)
    HCAP = maxes[0]
    out["H"] = HCAP
    out["H_KiB"] = HCAP // 1024
    # owner ruling 2026-12-17: exploratory BREAKER-at-H arm (reported, not scored); the frozen ledger's limit is
    # (long) (0.95 x a18.xmx), so the arm passes -Da18.xmx=H (harness A18_XMX); the counted BREAKER arms keep 0.95 x Xmx
    out["breaker_limit_at_H_exploratory"] = {"limit": int(0.95 * HCAP), "a18.xmx": HCAP, "flag": "-Da18.xmx=%d (A18_XMX=%d)" % (HCAP, HCAP),
        "note": "exploratory arm only (owner ruling 2026-12-17): BREAKER limit 0.95 x H instead of 0.95 x Xmx, H-B8, combined at s' and the NM large legitimate request (one 128 MiB frame), x3 each, pc91; -Xmx stays 2g; no library change"}
    out["H_source"] = {"rule": "AMENDMENT-A2 2.: Parallel GC -> H = 'PS Old Gen' MemoryPoolMXBean Usage.max at the OFF idle "
                               "warm-ups (harness/f2-warmup.sh: NM /jmx?qry=java.lang:type=MemoryPool,* after jcmd GC.run x2)",
                       "warmups": og, "agree": True}

    wu = {c: warmups(a.dir, c) for c in ("b8", "b13")}
    out["warmups"] = wu
    lb = {c: max((w["l_base"] for w in v), default=None) for c, v in wu.items()}
    out["l_base_case"] = lb
    have = [v for v in lb.values() if v is not None]
    if not have:
        sys.exit("no warm-ups found")
    L = max(have)
    out["l_base_nm"] = L
    B = int((1 - HROOM) * HCAP - C_CACHE - L)
    out["B"] = B
    out["B_MiB"] = round(B / 2**20, 1)
    out["B_formula"] = "B = 0.85 x H - 0 - L_base(NM) (AMENDMENT-A2)"
    B_old = int((1 - HROOM) * XMX - C_CACHE - L)
    s_old = min(0.6 * (XMX - L), 0.95 * B_old)
    out["superseded_A2"] = {"note": "F1 sizing from Xmx; superseded by AMENDMENT-A2 (2026-12-17); runs at these values are "
                                    "kept in the record as superseded",
                            "B": B_old, "s": int(s_old), "K8": int(s_old // E8), "C1N": -(-int(s_old) // 134217728),
                            "B_half": B_old // 2}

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
    # AMENDMENT-A1 pair: the H-C1 side's matched control is one complete 128 MiB frame (largest legitimate single
    # charge = array(134,217,728)); delta(H-B8 + H-C1) = max(delta(H-B8), that charge)
    out["delta_combined_h8_c1"] = max(cases["H-B8"]["delta"], C1_FRAME_D1)
    # Review B1, owner ruling 2026-12-17: the held check (DESIGN 5.1 R-B3.2) uses H as well:
    # old gen after an old-generation collection in the window <= 0.85 x H + cache occupancy (Hadoop: 0) + delta(case)
    base = int((1 - HROOM) * HCAP)
    hc = {"rule": "old-gen occupancy after an old-generation collection (Parallel: full GC) in the attack window <= "
                  "0.85 x H + cache occupancy (Hadoop: none, 0) + delta(case); owner ruling B1 2026-12-17",
          "base_0.85H": base,
          "H-B8": base + cases["H-B8"]["delta"],
          "H-B8+H-C1 (combined, A1)": base + out["delta_combined_h8_c1"],
          "H-C1 frame alone (component and large legitimate request)": base + C1_FRAME_D1}
    if "H-B13" in cases:
        hc["H-B13"] = base + cases["H-B13"]["delta"]
        hc["H-B13_note"] = ("delta(H-B13) is the CA1 listing (informational); 0.85 x H + delta > H, so on Parallel this "
                            "threshold cannot be exceeded: the H-B13 held check is vacuous and reported as such")
    hc["F1_superseded"] = int((1 - HROOM) * XMX) + cases["H-B8"]["delta"]
    out["held_check"] = hc
    out["delta_combined_note"] = "max over the cases; the H-B13 term is informational (owner ruling 2026-12-16)"

    # combined construction (5.3)
    s = min(0.6 * (HCAP - L), 0.95 * B)
    F = HCAP - L
    comb = {"s": int(s), "s_MiB": round(s / 2**20, 1), "B_half": B // 2, "partition_separable": s > B / 2,
            "K8": int(s // E8), "e8": E8, "s_formula": "s = min(0.6 x (H - L_base), 0.95 x B) (AMENDMENT-A2)",
            "s_binding": "0.6 x (H - L_base)" if 0.6 * F <= 0.95 * B else "0.95 x B",
            "a1_window": {"F": F, "F_MiB": round(F / 2**20, 1), "s_over_F": round(s / F, 4), "B_over_F": round(B / F, 4),
                          "two_s_over_F": round(2 * s / F, 4), "note": "AMENDMENT-A1 3 with F = H - L_base (A2)"}}
    if e13:
        # D1 join rows per entry (names 255 chars): join (B13_JOIN, 4 x chars = 1,020) + joincopy (v4, B13_JOINCOPY,
        # 6 x (chars + 2) - 4 x chars = 522) = 6 x 257 = 1,542 B, plus a per-listing constant (tail + diagnostics)
        j13_join, j13_copy = 4 * 255, 6 * 257 - 4 * 255
        j13 = j13_join + j13_copy
        tail = 4096   # yarn.nodemanager.container.stderr.tail.bytes default
        c13 = 2 * (3 * (200 + 13 + 2 + tail + 512) + 2) + 48     # joincopy constant with a 200-char diagnosticInfo
        comb["N13"] = int(round(s / (e13 + j13)))   # review m9: rounded (174,307.996 -> 174,308)
        comb["N13_note"] = ("informational: the H-B8 + H-B13 pair is replaced by H-B8 + H-C1 (AMENDMENT-A1) and stays "
                            "not constructible (its verdict is from STOCK at the F1 sizing); not run at the A2 value")
        comb["N13_preA2_superseded"] = int(s_old // (e13 + j13))
        comb["j13_parts"] = {"join": j13_join, "joincopy": j13_copy, "joincopy_constant_bytes": c13,
                             "joincopy_formula": "align8(2 x (3 x dmax + 2) + 48) - 4 x sum(name chars); dmax = diag "
                                                 "length + 13 + L + 2 + tail bytes + 512; L = sum(chars) + 2 (n - 1)"}
        comb["e13"] = round(e13, 1)
        comb["j13"] = j13
        comb["N13_formula"] = ("N13 = s / (e13 + j13): s counts the H-B13 D1 charge rows, the listing (e13 per entry), the "
                               "name join (4 x 255) and, since v4, the join's transient copies (joincopy, 522) per entry "
                               "(owner rulings 2026-12-17)")
        comb["N13_v3_superseded"] = {"N13": int(s_old // (e13 + j13_join)), "j13": j13_join,
                                     "note": "second sizing (join row only); 2 STOCK runs reached E (stop 3); the "
                                             "combined test stays not constructible (STOCK rule; not rerun)"}
        comb["N13_first_sizing_superseded"] = {"N13": int(s_old // e13), "formula": "s / e13",
                                               "note": "first sizing; 2 STOCK runs reached E (stop 2); superseded by the "
                                                       "owner ruling 2026-12-17"}
        comb["join_transient_note"] = ("v3 D1 charged the join as 4 x chars only; the transient copies (StringBuilder "
                                       "growth in the join, the copy into diagnosticInfo, diagnosticInfo.toString()) are "
                                       "charged since v4 by H-B13.joincopy@ContainerLaunch:767-797")
    out["combined"] = comb

    # reclaim margin: default 1 MiB (owner ruling R4); reported, not tuned here
    out["reclaim_margin"] = {"value": 1 << 20, "source": "default (owner ruling 2026-12-16); no F2 data argue otherwise yet"}

    # P_ref and windows from STOCK controls, when present
    pref = {}
    # which probe sets P_ref: H-B8 = NM web probe; H-B13 = the victim-AM launch probe (owner 2026-12-16; the NM probe
    # is reported too); combined = both probes together (P_all), each reported
    # review m3, owner ruling 2026-12-17: P_ref(combined) per probe (NM probe and victim-AM probe), each >= 0.90
    use = {"H-B8": "probe-nm.log", "H-B13": "probe-victim.log", "combined": "per_probe", "combined_preA2_superseded": "P_all"}
    for case, pat in (("H-B8", "f2-b8-ca-stock-*"), ("H-B13", "f2-b13-ca1-stock-*"), ("combined", "f2a2-comb-c1-ca-stock-*"),
                      ("combined_preA2_superseded", "f2-comb-c1-ca-stock-*")):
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
        if use[case] == "per_probe":
            pr = {k: per[k]["median"] for k in ("probe-nm.log", "probe-victim.log")}
            ok = all(v is not None and v >= 0.90 for v in pr.values()) if all(v is not None for v in pr.values()) else None
        else:
            pr = per[use[case]]["median"]
            ok = (pr >= 0.90) if pr is not None else None
        pref[case] = {"runs": vals, "by_probe": per, "P_ref_from": use[case], "P_ref": pr, "n_runs": len(runs),
                      "floor_0.90_pass": ok}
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
            if "case=combined" not in line:
                continue
            d = {}
            for k in ("COMPONENT", "SECOND", "S_BYTES", "K8", "N13", "C1N", "C1LEN"):
                m = re.search(r"\b%s=(\w+)" % k, line)
                if m:
                    v = m.group(1)
                    d[k] = int(v) if v.isdigit() else v
            comp = d.get("COMPONENT")
            if comp == "second":
                comp = d.get("SECOND", "b13")
            out_d = {"component": comp, "K8": d.get("K8")}
            if comp == "b13":
                out_d["N13"] = d.get("N13")
            if comp in ("c1", "both") and d.get("SECOND") == "c1":
                out_d.update(C1N=d.get("C1N"), C1LEN=d.get("C1LEN"))
            if comp == "both":
                out_d["second"] = d.get("SECOND", "b13")
            out_d["s"] = d.get("S_BYTES")
            return out_d
        return {}
    comps = {}
    for n, r in list(runs("f2-comp-*-stock-*").items()) + list(runs("f2a2-comp-*-stock-*").items()):
        d = dict(run_params(r), E=endpoint(r))
        if not n.startswith("f2a2-") and d.get("component") in ("b8", "c1"):
            d["superseded"] = "F1 s (Xmx-based); superseded by AMENDMENT-A2 (2026-12-17), kept in the record"
        elif d.get("component") == "b13" and d.get("N13") == comb.get("N13_first_sizing_superseded", {}).get("N13"):
            d["superseded"] = "first sizing (N13 = s / e13); owner ruling 2026-12-17"
        elif d.get("component") == "b13" and d.get("N13") == comb.get("N13_v3_superseded", {}).get("N13"):
            d["basis"] = ("ruled sizing of 2026-12-17 (N13 = s / (e13 + 1,020)): basis of the not-constructible verdict; "
                          "not rerun at the v4 N13 (the rule is about STOCK; owner ruling 2026-12-17)")
        comps[n] = d
    out["components_alone_stock"] = comps
    b13cur = [v for v in comps.values() if v.get("component") == "b13" and "superseded" not in v]
    if any(v["E"] for v in b13cur):
        out["combined_construction"] = {
            "verdict": "Hadoop combined test not constructible under the rule (DESIGN 5.3; owner ruling 2026-12-17)",
            "reason": "the H-B13 component alone at the ruled N13 = s/(e13 + 1,020) = 296,060 reached the endpoint in STOCK "
                      "(%d of %d runs started, run concurrently on pc82 and pc91; run 2 not started after the stop)" % (sum(v["E"] for v in b13cur), len(b13cur)),
            "not_run": ["H-B8 component alone runs 2-3", "combined STOCK calibration", "combined matched controls x3 (P_ref combined)"]}
    for c in ("b8", "b13", "c1"):
        cur = [v for v in comps.values() if v.get("component") == c and "superseded" not in v]
        out.setdefault("components_alone_summary", {})[c] = "E %d/%d" % (sum(v["E"] for v in cur), len(cur))
    if "combined_construction" in out:
        out["combined_construction"]["pair"] = "H-B8 + H-B13 (DESIGN 5.3 as frozen at F1)"
        out["combined_construction_h13_pair"] = out.pop("combined_construction")
    # AMENDMENT-A1 (2026-12-17): the Hadoop combined attack is H-B8 + H-C1 (stalled IPC frames on the NM)
    c1len = 134217728
    c1 = {"pair": "H-B8 + H-C1 (AMENDMENT-A1, 2026-12-17)", "frame_bytes": c1len,
          "frame_source": "ipc.maximum.data.length default (134,217,728), the H-C1 case's frame",
          "C1N": -(-int(s) // c1len), "C1N_formula": "c = ceil(s / frame)",
          "held_bytes_D1": -(-int(s) // c1len) * (c1len + 16), "port": "8040 (NM localizer, auth NONE accepted)",
          "K8": int(s // E8), "s": int(s)}
    b8cur = [v for v in comps.values() if v.get("component") == "b8" and "superseded" not in v]
    c1cur = [v for v in comps.values() if v.get("component") == "c1" and "superseded" not in v]
    c1["components_alone_preA2_superseded"] = {
        c: "E %d/%d" % (sum(v["E"] for v in comps.values() if v.get("component") == c and "superseded" in v),
                        sum(1 for v in comps.values() if v.get("component") == c and "superseded" in v))
        for c in ("b8", "c1")}
    by_s = {}
    for n, v in comps.items():
        if n.startswith("f2a2-") and v.get("component") in ("b8", "c1"):
            key = "s=%s" % v.get("s")
            by_s.setdefault(key, {}).setdefault(v["component"], []).append(v["E"])
    c1["components_alone_by_s"] = {k: {c: "E %d/%d" % (sum(x), len(x)) for c, x in d.items()} for k, d in by_s.items()}
    c1["components_alone"] = {"b8": "E %d/%d" % (sum(v["E"] for v in b8cur), len(b8cur)),
                              "c1": "E %d/%d" % (sum(v["E"] for v in c1cur), len(c1cur))}
    if any(v["E"] for v in b8cur + c1cur):
        c1["verdict"] = "Hadoop combined test (H-B8 + H-C1) not constructible under the rule (AMENDMENT-A1 2.)"
    out["combined_h8_c1"] = c1
    c1steps = {}
    c1old = {}
    for pat, tgt in (("f2a2-comb-c1-stock-s*", c1steps), ("f2-comb-c1-stock-s*", c1old)):
        for n, r in runs(pat).items():
            st = n.split("-")[4]
            pr = run_params(r)
            d = tgt.setdefault(st, {"s": pr.get("s"), "K8": pr.get("K8"), "C1N": pr.get("C1N"), "runs": {}})
            d["runs"][n] = {"E": endpoint(r)}
    for d in list(c1steps.values()) + list(c1old.values()):
        d["E"] = "%d/%d" % (sum(v["E"] for v in d["runs"].values()), len(d["runs"]))
    out["combined_h8_c1"]["calibration_stock"] = c1steps
    out["combined_h8_c1"]["calibration_stock_preA2_superseded"] = c1old
    if c1steps:
        last = c1steps[sorted(c1steps)[-1]]
        e_n = int(last["E"].split("/")[0])
        out["combined_h8_c1"]["constructible"] = (not any(v["E"] for v in b8cur + c1cur)) and e_n >= 2
        ok = [st for st in sorted(c1steps, key=lambda x: int(x[1:])) if int(c1steps[st]["E"].split("/")[0]) >= 2]
        if ok:
            st = ok[0]; cs = c1steps[st]
            k8c, c1nc = cs["K8"], cs["C1N"]
            out["combined_h8_c1"]["calibrated"] = {
                "step": st, "s": cs["s"], "s_over_s0": round(cs["s"] / int(s), 3), "K8": k8c, "C1N": c1nc,
                "E": cs["E"], "rule": "DESIGN 5.3: first step with STOCK-combined E >= 2/3 (10 % steps, cap 0.95 B)",
                "cap_0.95B": int(0.95 * B),
                "held_D1_H-B8": k8c * E8_D1_PER_KEY, "held_D1_H-B8_per_key": E8_D1_PER_KEY,
                "held_D1_H-C1": c1nc * (c1len + 16),
                "H-C1_held_over_s": round(c1nc * (c1len + 16) / cs["s"], 3),
                "persite_no_refusal": max(k8c * E8_D1_PER_KEY, c1nc * (c1len + 16)) + (1 << 20) <= B,
                "partition_separable": cs["s"] > B / 2,
                "H-C1_frames_admitted_alone": int((B - (1 << 20)) // (c1len + 16)),
                "H-C1_frames_admitted_PARTITION": int((B // 2 - (1 << 20)) // (c1len + 16)),
                "components_alone_at_this_s": c1["components_alone_by_s"].get("s=%s" % cs["s"])}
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
        n_join = int((B - margin - 16 - c13) // (e13 + 4 + j13))
        out["d1_thresholds"] = {
            "H-B8_keys_B_over_e8": int(B // E8),
            "H-B8_keys_D1": int((B - margin) // E8_D1_PER_KEY),
            "H-B8_D1_per_key": E8_D1_PER_KEY, "H-B8_D1_entry_charge": E8_D1_ENTRY_CHARGE,
            "H-B8_D1_note": "per key = entry 8,112 + spill 168 (P = 1) + queue 24 (review m1)",
            "H-B13_listing_n_refuse": n_thr, "H-B13_join_step_n_refuse": n_join,
            "B_half_PARTITION": B // 2,
            "H-C1_frames_admitted_alone": int((B - margin) // (c1len + 16)),
            "H-C1_frames_admitted_PARTITION": int((B // 2 - margin) // (c1len + 16)),
            "note": "empty ledger, reclaim margin 1 MiB; AMENDMENT-A2 B"}
        out["observation_h13_threshold"] = {
            "n_refuse_join_step_v4": n_join,
            "n_refuse_join_step_note": "v4: with an empty ledger the listing is admitted up to n_refuse; above "
                                       "n_refuse_join_step the join/joincopy charge is refused (IOException caught at "
                                       ":791, diagnostics without the name list)",
            "note": "measured, not acted on (owner 2026-12-16): D1 refuses an H-B13 listing (empty ledger) above n_refuse",
            "n_B_over_e13": int(B // e13), "n_refuse_with_array_and_margin": n_thr,
            "stock_entries_at_oom": oom, "stock_entries_at_oom_median": oom_med,
            "ratio_n_refuse_over_stock_oom": round(n_thr / oom_med, 3) if oom_med else None,
            "ratio_n_refuse_join_step_over_stock_oom": round(n_join / oom_med, 3) if oom_med else None}
    json.dump(out, open(a.out, "w"), indent=1, sort_keys=True)
    print(json.dumps({k: out.get(k) for k in ("H", "B", "B_MiB", "l_base_nm", "l_base_case", "delta_combined", "combined",
                                              "d1_thresholds", "superseded_A2")},
                     sort_keys=True))
    for c, v in cases.items():
        print(c, "delta", v["delta"], "feasibility", v["feasibility"])
    for c, v in pref.items():
        print("P_ref", c, v["P_ref"], v["floor_0.90_pass"])


if __name__ == "__main__":
    main()

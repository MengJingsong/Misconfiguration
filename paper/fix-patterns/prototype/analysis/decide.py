#!/usr/bin/env python3
"""decide.py: per-cell verdicts and the Hadoop inputs to the evaluation checks (DESIGN-v3 5.0, 5.1, 5.2, 5.3, 5.6;
F2-PACKAGE 3, 4, 5.2, 10). Reads the per-run outputs of pipeline.py (RESULTS/<run>/*.json), plan-hadoop.json (cells,
transcribed from F2-PACKAGE) and budget.json (B, held-check thresholds, P_ref, bands). Writes verdicts.md, checks.md
and decide.json into --out. Deterministic: no clock, sorted keys.

Rules as implemented (QUESTIONS.md lists every point where a reading had to be chosen):
  Run counted (5.0 R-M8, owner ruling 2026-12-17 on Q1): endpoint.json measured and load.json counts = true (E false:
    the load fully issued in the window; E true: issued on plan up to the endpoint, see load.py). Q3 ruling: a run
    listed in plan-hadoop.json counted_by_ruling whose only gap is an absent H-B13 MADE line counts, and the report
    prints "counted by owner ruling 2026-12-17 (MADE line absent)" for it. Other runs are listed as not counted.
  Arm runs: <prefix>-1..3; if 1 or 2 of runs 1-3 reach E (mixed), runs 4-5 are required and the arm is scored on all
    five (5.0 "+2 runs"); runs 4-5 of a non-mixed arm are ignored (listed). Cells with fixed run names (STOCK reruns,
    component STOCK from the calibration, exploratory arms, the fingerprint runs) get no +2 runs (F2-PACKAGE 4.2).
  E predictions: 'all' = n/n; 'none' = 0/n, and 1/5 is "partial" (5.0 R-m2), not a hit; 'ge2of3' = fails = E >= 2/3 or
    >= 2/5 (5.1).
  Extras (all must hold; any not measured -> the cell is "not measured"):
    P_ok                P >= 0.9 x P_ref for every probe of the scope (P_ref per probe from budget.json) in every
                        counted run; ops after the endpoint are ERR (probe.py). If P_ref fails the 0.90 floor the extra
                        is exploratory (5.1, O-PROBE) and not scored.
    false_refusals_zero matched control: 0 refusals of any owner (the control client is the "attacker" owner class of
                        a18-summary.py) summed over the counted runs.
    evictions_zero      0 ledger evictions (attacker + collateral) summed over the counted runs.
    evictions_gt0       ledger evictions > 0 in >= 2/3 of the counted runs (the 5.1 over-refusal quantifier).
    refusals_zero_own   0 refusals at the arm's own sites (any owner) summed over the counted runs.
    refusals_gt0_own    refusals at the arm's own sites > 0 in >= 2/3 of the counted runs.
  protects (5.1, per arm on an attack): E 0/3 (0/5) and, in every counted run, H pass or "not measured (no
    old-generation collection)", R(attacker) > 0 (own-site attacker refusals + attacker evictions, ruling M2), drift
    pass (charging arms; n/a for BREAKER/STOCK), offered load fully issued. A part that is not measured makes protects
    "undetermined" (never true). fails = E >= 2/3 (>= 2/5).
  Voiding (5.0 R-M11): a case's ledger cells (voidable) are void if its STOCK arm gives E < 2/3 or a STOCK run's
    measured load parameter leaves the band by > 25 % (H-B13: entries at OOM vs budget.json h13_stock_reruns). If the
    STOCK arm is incomplete or a parameter is missing, the void status is unknown and the cells are not scored. H-B8's
    STOCK is reused (no runs): not re-evaluated.
  Scoring (5.1): f and l cells hit/miss separately; x cells are reported with their outcome and no score; f-b-c cells
    (PERSITE on the combined attack) are reported, not scored (5.6 K1); reused cells have no runs; construction cells
    (component-alone STOCK) are the 5.3 check; fingerprint cells use fingerprint.json's pass rule.
  D1 > X (5.1 E3): X fails and D1 protects; scored only if both cells are f or l.
  Over-refusal of a component alone (5.1): STOCK and D1 E 0/3 on the component, D1 0 refusals and 0 evictions,
    PARTITION refusals or evictions > 0 in >= 2/3 runs.
Usage: decide.py --results RESULTS --budget budget.json [--plan plan-hadoop.json] --out OUTDIR
"""
import argparse, hashlib, json, math, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import a18common as C  # noqa: E402

SCRIPT = "decide.py"
PER_RUN = ("run", "endpoint", "probe", "load", "goodput", "held", "drift", "refusals", "gccost", "fingerprint")
NOT_SCORED_CONF = ("x", "f-b-c", "reused", "construction", "rule")
RULING_TEXT = "counted by owner ruling 2026-12-17 (MADE line absent)"


def sha(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def load_results(rd):
    res = {}
    if not os.path.isdir(rd):
        sys.exit("no results directory %s" % rd)
    for name in sorted(os.listdir(rd)):
        d = os.path.join(rd, name)
        if not os.path.isdir(d):
            continue
        res[name] = {}
        for s in PER_RUN:
            p = os.path.join(d, s + ".json")
            if os.path.exists(p):
                res[name][s] = C.load_json(p)
    return res


def ge_two_thirds(k, n):
    return n > 0 and 3 * k >= 2 * n


class Decider:
    def __init__(self, plan, budget, results):
        self.plan, self.budget, self.res = plan, budget, results
        self.cells = {c["id"]: c for c in plan["cells"]}
        self.B = int(C.get_path(budget, plan["budget_paths"]["B"]))
        self._arm = {}

    # ------------------------------------------------------------------ per run
    def facts(self, name, scope):
        d = self.res.get(name)
        if d is None:
            return None
        f = {"run": name}
        ep = d.get("endpoint", {})
        f["E"] = ep.get("E") if ep.get("status") == "measured" else None
        ld = d.get("load", {})
        f["fully_issued"] = ld.get("fully_issued")
        f["load_parameters"] = ld.get("load_parameters", {})
        f["ruling"] = None
        counts = ld.get("counts") if "counts" in ld else None
        if f["E"] is None:
            f["counted"], f["why_not"] = False, "endpoint not measured: %s" % ep.get("reason", "no endpoint.json")
        elif counts is True:
            f["counted"], f["why_not"] = True, None
        elif counts is None and ld.get("made_line_absent") and name in self.plan.get("counted_by_ruling", {}) \
                and self._only_made_missing(ld):
            # Q3 ruling: the MADE line is absent from the run directory given; the run counts by the owner's ruling
            f["counted"], f["why_not"] = True, None
            f["ruling"] = RULING_TEXT
        else:
            f["counted"] = False
            if counts is False:
                f["why_not"] = "offered load not issued on plan: %s" % ld.get("counts_why", "")
            else:
                f["why_not"] = "offered load not measured: %s" % (ld.get("counts_why") or ld.get("reason") or
                                                                  "no load.json")
        f["mode"] = (d.get("refusals", {}).get("mode") or d.get("drift", {}).get("mode"))
        # probes
        pr = d.get("probe", {})
        f["P"] = {}
        rule = pr.get("post_endpoint_rule", "")
        for p in self.plan["scopes"][scope]["probes"]:
            q = pr.get("probes", {}).get(p, {})
            ok_rule = rule.startswith("applied") or rule.startswith("n/a")
            f["P"][p] = q.get("P") if (q.get("status") == "measured" and ok_rule) else None
        # refusals / evictions
        rf = d.get("refusals", {})
        f["ref_status"] = rf.get("status", "not measured")
        if rf.get("status") == "measured":
            r = rf["refusals"]
            f["ref_total"] = rf["refusals_total"]
            f["ref_own"] = r["attacker_own_sites"]["count"] + r["other_own_sites"]["count"]
            f["ref_att_own"] = r["attacker_own_sites"]["count"]
            f["ev_att"] = rf["evictions"]["attacker"]["count"]
            f["ev_coll"] = rf["evictions"]["collateral"]["count"]
            f["R_gt0"] = rf["R_attacker"]["gt0"]
        elif rf.get("status") == "n/a":
            f.update(ref_total=0, ref_own=0, ref_att_own=0, ev_att=0, ev_coll=0, R_gt0=False)
        else:
            f.update(ref_total=None, ref_own=None, ref_att_own=None, ev_att=None, ev_coll=None, R_gt0=None)
        h = d.get("held", {})
        if h.get("status") == "measured":
            f["held"] = h["result"]          # pass / fail / not measured (no old-gen collection)
        else:
            f["held"] = "missing"
        dr = d.get("drift", {})
        # drift: True/False, or None (not measured); "n/a" (mode does not charge) is kept as the string "n/a"
        f["drift"] = dr.get("drift_pass") if dr.get("status") in ("measured", "n/a") else None
        f["fingerprint"] = d.get("fingerprint")
        return f

    @staticmethod
    def _only_made_missing(ld):
        """True if the only component that is not on plan is an H-B13 container whose MADE line is absent."""
        for c in ld.get("components", []):
            v = c.get("on_plan_to_endpoint", c.get("fully_issued"))
            if v is True:
                continue
            if c.get("made_line_absent"):
                continue
            return False
        return True

    # ------------------------------------------------------------------ arms
    def arm(self, cid):
        if cid in self._arm:
            return self._arm[cid]
        c = self.cells[cid]
        out = {"cell": cid, "notes": []}
        if c.get("reused"):
            out.update(status="reused", runs=[], n=0, e=None)
            self._arm[cid] = out
            return out
        plus2 = "prefix" in c
        names = c["names"] if "names" in c else ["%s-%d" % (c["prefix"], i) for i in range(1, 6)]
        first = names[:3] if plus2 else names
        facts = {n: self.facts(n, c["scope"]) for n in names}
        out["facts"] = {n: v for n, v in facts.items() if v is not None}
        missing = [n for n in first if facts[n] is None]
        notc = [n for n in first if facts[n] is not None and not facts[n]["counted"]]
        out["not_counted"] = {n: facts[n]["why_not"] for n in names if facts[n] is not None and not facts[n]["counted"]}
        out["by_ruling"] = {n: facts[n]["ruling"] for n in names if facts[n] is not None and facts[n].get("ruling")}
        for n in sorted(out["by_ruling"]):
            out["notes"].append("%s %s" % (n, out["by_ruling"][n]))
        if missing or notc:
            out.update(status="incomplete", runs=[n for n in first if facts[n] and facts[n]["counted"]], n=None,
                       e=None, missing=missing)
            out["notes"].append("runs missing: %s; not counted: %s" % (", ".join(missing) or "-", ", ".join(notc) or "-"))
            self._arm[cid] = out
            return out
        used = list(first)
        e = sum(1 for n in used if facts[n]["E"])
        if plus2 and len(used) == 3 and e in (1, 2):
            extra = names[3:5]
            mi = [n for n in extra if facts[n] is None or not facts[n]["counted"]]
            if mi:
                out.update(status="incomplete", runs=used, n=None, e=None, e3=e, missing=mi)
                out["notes"].append("mixed result E %d/3: +2 runs required (DESIGN 5.0); missing or not counted: %s"
                                    % (e, ", ".join(mi)))
                self._arm[cid] = out
                return out
            used += extra
            e = sum(1 for n in used if facts[n]["E"])
            out["notes"].append("mixed result in runs 1-3: scored on 5 runs")
        elif plus2:
            ign = [n for n in names[3:5] if facts[n] is not None]
            if ign:
                out["notes"].append("runs %s present but not needed (not mixed): ignored" % ", ".join(ign))
        mm = ["%s (%s)" % (n, facts[n]["mode"]) for n in used if facts[n]["mode"] not in (None, c["arm"])]
        if mm:
            out["notes"].append("WARNING run mode differs from the arm %s: %s" % (c["arm"], ", ".join(mm)))
        out.update(status="complete", runs=used, n=len(used), e=e)
        self._arm[cid] = out
        return out

    def run_facts(self, a):
        return [a["facts"][n] for n in a.get("runs", []) if n in a.get("facts", {})]

    # ------------------------------------------------------------------ outcomes
    def protects(self, cid):
        c, a = self.cells[cid], self.arm(cid)
        if a["status"] != "complete":
            return None, "arm incomplete"
        if self.plan["scopes"][c["scope"]]["kind"] != "attack":
            return None, "not an attack run"
        if a["e"] > 0:
            return False, "E %d/%d" % (a["e"], a["n"])
        parts, why = [], []
        charging = c["arm"] in C.CHARGING_MODES
        for f in self.run_facts(a):
            hp = {"pass": True, "fail": False, "not measured": True}.get(f["held"])
            parts.append(hp)
            if hp is None:
                why.append("%s held not measured (input missing)" % f["run"])
            elif hp is False:
                why.append("%s held fail" % f["run"])
            parts.append(f["R_gt0"])
            if f["R_gt0"] is not True:
                why.append("%s R(attacker) %s" % (f["run"], "not measured" if f["R_gt0"] is None else "= 0"))
            if charging:
                dv = f["drift"] if f["drift"] in (True, False) else None
                parts.append(dv)
                if dv is not True:
                    why.append("%s drift %s" % (f["run"], "fail" if dv is False else
                                                "n/a for run mode %s (arm %s charges)" % (f["mode"], c["arm"])
                                                if f["drift"] == "n/a" else "not measured"))
        if any(p is False for p in parts):
            return False, "; ".join(why)
        if any(p is None for p in parts):
            return None, "undetermined: " + "; ".join(why)
        return True, "E 0/%d, held ok, R(attacker) > 0, %sload issued" % (a["n"], "drift pass, " if charging else "")

    def fails(self, cid):
        a = self.arm(cid)
        if a["status"] != "complete":
            return None
        return a["e"] >= 2 if a["n"] in (3, 5) else ge_two_thirds(a["e"], a["n"])

    def p_ref(self, scope):
        pr = C.get_path(self.budget, self.plan["scopes"][scope]["p_ref"])
        ref = pr["P_ref"]
        probes = self.plan["scopes"][scope]["probes"]
        if isinstance(ref, dict):
            refs = {p: ref.get(p) for p in probes}
        else:
            refs = {p: ref for p in probes}
        return refs, pr.get("floor_0.90_pass")

    def extra(self, cid, kind):
        c, a = self.cells[cid], self.arm(cid)
        fs = self.run_facts(a)
        n = len(fs)
        if kind == "P_ok":
            refs, floor = self.p_ref(c["scope"])
            vals = []
            for f in fs:
                ok = []
                for p, r in refs.items():
                    v = f["P"].get(p)
                    ok.append(None if (v is None or r is None) else v >= 0.9 * r)
                vals.append(None if any(x is None for x in ok) else all(ok))
            detail = "; ".join("%s P %s" % (f["run"], ",".join("%s=%s" % (p.replace(".log", ""), f["P"].get(p))
                                                                for p in refs)) for f in fs)
            detail += " (P_ref %s)" % ",".join("%s=%s" % (p.replace(".log", ""), r) for p, r in refs.items())
            if floor is not True:
                return "exploratory", detail + "; P_ref floor 0.90 not met: P exploratory"
            if any(v is None for v in vals):
                return None, detail
            return all(vals), detail
        if kind == "false_refusals_zero":
            v = [f["ref_total"] for f in fs]
            if any(x is None for x in v):
                return None, "refusals not measured"
            return sum(v) == 0, "false refusals %s" % v
        if kind == "evictions_zero":
            v = [None if f["ev_att"] is None else f["ev_att"] + f["ev_coll"] for f in fs]
            if any(x is None for x in v):
                return None, "evictions not measured"
            return sum(v) == 0, "evictions %s" % v
        if kind == "evictions_gt0":
            v = [None if f["ev_att"] is None else f["ev_att"] + f["ev_coll"] for f in fs]
            if any(x is None for x in v):
                return None, "evictions not measured"
            k = sum(1 for x in v if x > 0)
            return ge_two_thirds(k, n), "evictions %s (> 0 in %d/%d runs)" % (v, k, n)
        if kind == "refusals_zero_own":
            v = [f["ref_own"] for f in fs]
            if any(x is None for x in v):
                return None, "refusals not measured"
            return sum(v) == 0, "own-site refusals %s" % v
        if kind == "refusals_gt0_own":
            v = [f["ref_own"] for f in fs]
            if any(x is None for x in v):
                return None, "refusals not measured"
            k = sum(1 for x in v if x > 0)
            return ge_two_thirds(k, n), "own-site refusals %s (> 0 in %d/%d runs)" % (v, k, n)
        raise ValueError("unknown extra %s" % kind)

    def e_verdict(self, pred, e, n):
        if pred == "all":
            return "hit" if e == n else "miss"
        if pred == "none":
            if e == 0:
                return "hit"
            return "partial" if (n == 5 and e == 1) else "miss"
        if pred == "ge2of3":
            return "hit" if e >= 2 else "miss"
        raise ValueError(pred)

    # ------------------------------------------------------------------ voiding
    def void_status(self, case):
        vc = self.plan["void_cases"].get(case)
        if vc is None:
            return "not voidable", "no voiding case"
        if vc["stock"] == "reused":
            return "not void", vc["note"]
        a = self.arm(vc["stock_cell"])
        if a["status"] != "complete":
            return "unknown", "STOCK arm %s incomplete" % vc["stock_cell"]
        if not ge_two_thirds(a["e"], a["n"]):
            return "void", "STOCK E %d/%d < 2/3" % (a["e"], a["n"])
        band = C.get_path(self.budget, self.plan["budget_paths"][vc["band_path"]])
        out = C.get_path(self.budget, self.plan["budget_paths"][vc["outside_path"]])
        vals = [f["load_parameters"].get(vc["load_parameter"]) for f in self.run_facts(a)]
        if any(v is None for v in vals):
            return "unknown", "load parameter %s missing in a STOCK run (%s)" % (vc["load_parameter"], vals)
        bad = [v for v in vals if abs(v - band) > out * band]
        if bad:
            return "void", "%s %s outside %s +/- %d %%" % (vc["load_parameter"], bad, band, round(out * 100))
        return "not void", "STOCK E %d/%d; %s %s within %s +/- %d %%" % (a["e"], a["n"], vc["load_parameter"], vals,
                                                                        band, round(out * 100))

    # ------------------------------------------------------------------ cells
    def outcome(self, cid):
        c, a = self.cells[cid], self.arm(cid)
        if a["status"] == "reused":
            return "no runs (reused)"
        parts = []
        if a["status"] != "complete":
            parts.append("incomplete")
        fs = self.run_facts(a) if a["status"] == "complete" else [v for v in a.get("facts", {}).values() if v["counted"]]
        if a["status"] == "complete":
            parts.append("E %d/%d" % (a["e"], a["n"]))
        if fs:
            refs, _ = self.p_ref(c["scope"])
            for p in refs:
                parts.append("P %s %s" % (p.replace("probe-", "").replace(".log", ""),
                                          "/".join("%.4g" % f["P"][p] if f["P"].get(p) is not None else "nm" for f in fs)))
            parts.append("refusals own %s" % "/".join(str(f["ref_own"]) if f["ref_own"] is not None else "nm" for f in fs))
            parts.append("R(att) ref+ev %s" % "/".join("%s+%s" % (f["ref_att_own"], f["ev_att"]) if f["ev_att"] is not None
                                                        else "nm" for f in fs))
            parts.append("collateral ev %s" % "/".join(str(f["ev_coll"]) if f["ev_coll"] is not None else "nm" for f in fs))
            parts.append("held %s" % "/".join({"not measured": "nm(no GC)", "missing": "MISSING"}.get(f["held"], f["held"])
                                               for f in fs))
            if c["arm"] in C.CHARGING_MODES:
                parts.append("drift %s" % "/".join({True: "pass", False: "fail", None: "nm"}.get(f["drift"], str(f["drift"]))
                                                    for f in fs))
        if a["status"] == "complete" and self.plan["scopes"][c["scope"]]["kind"] == "attack":
            p, why = self.protects(cid)
            parts.append("protects %s" % {True: "yes", False: "no", None: "undetermined"}[p])
        return "; ".join(parts)

    def verdict(self, cid):
        c, a = self.cells[cid], self.arm(cid)
        conf = c["confidence"]
        if conf == "reused":
            return "reused", "no new runs; the case's STOCK is reused (DESIGN 5.0)"
        if conf == "rule":
            fp = None
            fs = [v for v in a.get("facts", {}).values()]
            if fs:
                fp = fs[0].get("fingerprint")
            if not fp or fp.get("status") != "measured":
                return "not measured", (fp or {}).get("reason", "no fingerprint.json")
            return fp["result"], "holder %d B vs limit %d (before) / %d (after); size-check rel. error %s" % (
                fp["fingerprint"]["holder_bytes"], fp["limit_before"], fp["limit_after"],
                fp["size_check"]["relative_error"])
        if a["status"] != "complete":
            return ("incomplete" if conf in ("f", "l") else "incomplete (%s: not scored)" % conf), "; ".join(a["notes"])
        if conf == "x":
            return "reported (x)", "; ".join(["no prediction scored"] + a["notes"])
        ev = self.e_verdict(c["E"], a["e"], a["n"])
        det = ["E %d/%d vs %s -> %s" % (a["e"], a["n"], c["E"], ev)] + a["notes"]
        xs = []
        for k in c["extras"]:
            v, d = self.extra(cid, k)
            xs.append(v)
            det.append("%s: %s (%s)" % (k, {True: "yes", False: "no", None: "not measured"}.get(v, v), d))
        scored_x = [v for v in xs if v != "exploratory"]
        if any(v is None for v in scored_x):
            res = "not measured"
        elif ev == "hit" and all(scored_x):
            res = "hit"
        elif ev == "partial" and all(scored_x):
            res = "partial"
        else:
            res = "miss"
        if conf == "construction":
            return ("construction check holds" if res == "hit" else "construction check FAILS" if res == "miss"
                    else "construction check " + res), "; ".join(det)
        if conf == "f-b-c":
            return "reported (f-b-c): %s" % ("consistent" if res == "hit" else "not consistent" if res == "miss" else res), \
                "; ".join(det)
        if c.get("voidable"):
            vs, vwhy = self.void_status(self.plan["scopes"][c["scope"]]["void_case"])
            det.append("voiding: %s (%s)" % (vs, vwhy))
            if vs == "void":
                return "void", "; ".join(det)
            if vs == "unknown":
                return "not scored (void status unknown)", "; ".join(det)
        return res, "; ".join(det)

    # ------------------------------------------------------------------ checks
    def comparisons(self):
        out = []
        for cmp_ in self.plan["comparisons"]:
            d1, x = self.cells[cmp_["d1"]], self.cells[cmp_["x"]]
            scored = d1["confidence"] in ("f", "l") and x["confidence"] in ("f", "l")
            p, why = self.protects(cmp_["d1"])
            fx = self.fails(cmp_["x"])
            if p is None or fx is None:
                res = "undetermined"
            else:
                res = "yes" if (p and fx) else "no"
            out.append({"id": cmp_["id"], "check": cmp_["check"], "scored": scored,
                        "d1_cell": "%s (%s)" % (cmp_["d1"], d1["confidence"]), "x_cell": "%s (%s)" % (cmp_["x"], x["confidence"]),
                        "d1_protects": p, "d1_why": why, "x_fails": fx, "d1_gt_x": res})
        return out

    def over_refusal(self, comp):
        st, d1, pa = comp["stock"], comp["d1"], comp["partition"]
        arms = {k: self.arm(v) for k, v in (("stock", st), ("d1", d1), ("partition", pa))}
        if any(a["status"] != "complete" for a in arms.values()):
            return None, "arm incomplete: %s" % ", ".join(k for k, a in arms.items() if a["status"] != "complete")
        if arms["stock"]["e"] != 0 or arms["d1"]["e"] != 0:
            return False, "STOCK E %d/%d, D1 E %d/%d (both must be 0)" % (
                arms["stock"]["e"], arms["stock"]["n"], arms["d1"]["e"], arms["d1"]["n"])
        f1 = self.run_facts(arms["d1"])
        if any(f["ref_total"] is None or f["ev_att"] is None for f in f1):
            return None, "D1 refusals/evictions not measured"
        r1 = sum(f["ref_total"] + f["ev_att"] + f["ev_coll"] for f in f1)
        fp = self.run_facts(arms["partition"])
        if any(f["ref_total"] is None or f["ev_att"] is None for f in fp):
            return None, "PARTITION refusals/evictions not measured"
        k = sum(1 for f in fp if f["ref_total"] + f["ev_att"] + f["ev_coll"] > 0)
        ok = r1 == 0 and ge_two_thirds(k, len(fp))
        return ok, "D1 refusals+evictions %d; PARTITION refusals or evictions > 0 in %d/%d runs" % (r1, k, len(fp))

    def k1(self):
        k = self.plan["k1"]
        d1p, d1w = self.protects(k["combined_d1"])
        pp, pw = self.protects(k["combined_partition"])
        comps = []
        for comp in k["components"]:
            v, w = self.over_refusal(comp)
            comps.append({"component": comp["name"], "over_refusal": v, "detail": w})
        anyc = [cc["over_refusal"] for cc in comps]
        second = None
        if pp is False or (anyc and all(v is False for v in anyc)):
            second = False
        elif pp is True and any(v is True for v in anyc):
            second = True
        first = d1p
        if first is False or second is False:
            sysv = False
        elif first is True and second is True:
            sysv = True
        else:
            sysv = None
        try:
            constructible = C.get_path(self.budget, self.plan["budget_paths"]["constructible"])
        except KeyError:
            constructible = None
        return {"constructible": constructible, "combined_d1_protects": d1p, "combined_d1_why": d1w,
                "combined_d1_cell": self.cells[k["combined_d1"]]["confidence"],
                "combined_partition_protects": pp, "combined_partition_why": pw, "components": comps,
                "second_half": second, "hadoop_meets_k1": sysv}

    def k6(self):
        prot = []
        for cid, c in self.cells.items():
            if self.plan["scopes"][c["scope"]]["kind"] != "attack" or c.get("reused"):
                continue
            p, _ = self.protects(cid)
            if p:
                a = self.arm(cid)
                dr = [f["drift"] for f in self.run_facts(a)] if c["arm"] in C.CHARGING_MODES else ["n/a"]
                prot.append({"cell": cid, "drift": dr})
        fps = []
        for cid in self.plan["k6_fingerprints"]:
            v, d = self.verdict(cid)
            fps.append({"cell": cid, "result": v, "detail": d})
        ctl = []
        for cid in self.plan["k6_controls"]:
            a = self.arm(cid)
            fs = self.run_facts(a) if a["status"] == "complete" else []
            ctl.append({"cell": cid, "status": a["status"],
                        "false_refusals": [f["ref_total"] for f in fs] if fs else None})
        return {"protecting_arms": prot, "fingerprints": fps, "controls": ctl}


# ---------------------------------------------------------------------------------------------- reports
TABLES = [("single", "Single cases (F2-PACKAGE 3)"), ("control", "Matched controls and the large legitimate request"),
          ("fingerprint", "Diagnostic fingerprint runs (not counted for E)"),
          ("combined", "Combined attack H-B8 + H-C1 at s' (F2-PACKAGE 5.2)"),
          ("component", "Components alone at s' (PARTITION over-refusal test)"),
          ("exploratory", "Exploratory arms (F2-PACKAGE 4; x, no +2 runs)")]


def esc(s):
    return str(s).replace("|", "\\|")


def render(dec, srcs):
    v_lines, tally = [], {}
    cells_out = {}
    for cid, c in dec.cells.items():
        a = dec.arm(cid)
        v, det = dec.verdict(cid)
        out = dec.outcome(cid)
        cells_out[cid] = {"confidence": c["confidence"], "verdict": v, "detail": det, "outcome": out,
                          "runs": a.get("runs"), "not_counted": a.get("not_counted", {}), "status": a["status"],
                          "by_ruling": a.get("by_ruling", {})}
        if c["confidence"] in ("f", "l"):
            tally.setdefault(c["confidence"], {}).setdefault(v, 0)
            tally[c["confidence"]][v] += 1
    v_lines.append("# A18 Hadoop verdicts (decide.py)")
    v_lines.append("")
    v_lines.append("Generated by `analysis/decide.py` from the per-run outputs in `%s`. Plan: `%s` (sha256 %s), "
                   "transcribed from %s. Budget: `%s` (sha256 %s). Rules: DESIGN-v3 5.0/5.1 as listed in decide.py; "
                   "the readings chosen are in QUESTIONS.md." % (srcs["results"], srcs["plan"], srcs["plan_sha"],
                                                                 dec.plan["plan_source"], srcs["budget"], srcs["budget_sha"]))
    v_lines.append("")
    v_lines.append("## Tally of scored cells (f and l)")
    v_lines.append("")
    v_lines.append("| Confidence | Verdicts |")
    v_lines.append("|---|---|")
    for conf in ("f", "l"):
        t = tally.get(conf, {})
        v_lines.append("| %s | %s |" % (conf, ", ".join("%s %d" % (k, t[k]) for k in sorted(t)) or "-"))
    v_lines.append("")
    for tab, title in TABLES:
        ids = [cid for cid, c in dec.cells.items() if c["table"] == tab]
        if not ids:
            continue
        v_lines.append("## " + title)
        v_lines.append("")
        v_lines.append("| Cell | Conf | Runs used | Outcome | Verdict | Detail | Cell text (F2-PACKAGE) |")
        v_lines.append("|---|---|---|---|---|---|---|")
        for cid in ids:
            co = cells_out[cid]
            runs = ", ".join("%s [%s]" % (r, co["by_ruling"][r]) if r in co["by_ruling"] else r
                             for r in (co["runs"] or [])) or "-"
            if co["not_counted"]:
                runs += "; not counted: " + ", ".join("%s (%s)" % (k, w) for k, w in sorted(co["not_counted"].items()))
            v_lines.append("| %s | %s | %s | %s | **%s** | %s | %s |" % (
                esc(cid), co["confidence"], esc(runs), esc(co["outcome"]), esc(co["verdict"]), esc(co["detail"]),
                esc(dec.cells[cid]["text"])))
        v_lines.append("")
    v_lines.append("## Voiding (DESIGN 5.0 R-M11)")
    v_lines.append("")
    for case in sorted(dec.plan["void_cases"]):
        s, w = dec.void_status(case)
        v_lines.append("- %s: **%s** (%s)" % (case, s, w))
    v_lines.append("")

    # checks.md
    k1, k6, cmps = dec.k1(), dec.k6(), dec.comparisons()
    yn = {True: "yes", False: "no", None: "undetermined"}
    k = ["# A18 Hadoop inputs to the evaluation checks K1-K7 (decide.py)", "",
         "DESIGN-v3 5.6; F2-PACKAGE 10. Hadoop is one system: K1 needs two systems, K2-K5 have other inputs; this page "
         "gives what Hadoop contributes. Sources as in verdicts.md.", "",
         "## K1 (C3, two-sided)", "",
         "- Combined test constructible (budget.json): %s" % k1["constructible"],
         "- First half: combined D1 protects: **%s** (cell %s: outcome reported, no prediction scored; %s)" % (
             yn[k1["combined_d1_protects"]], k1["combined_d1_cell"], k1["combined_d1_why"]),
         "- Second half: combined PARTITION protects: **%s** (%s)" % (yn[k1["combined_partition_protects"]],
                                                                       k1["combined_partition_why"])]
    for cc in k1["components"]:
        k.append("  - over-refusal of the component alone, %s: **%s** (%s)" % (cc["component"], yn[cc["over_refusal"]],
                                                                               cc["detail"]))
    k.append("- Second half holds: **%s**; Hadoop meets K1: **%s**" % (yn[k1["second_half"]], yn[k1["hadoop_meets_k1"]]))
    k += ["", "## K2 (placement: C-B19 T2, C-U3, HB-B3)", "", "- No Hadoop input.", "",
          "## K3 (D1 > BREAKER on C-B19 T2, H-B13, HB-B3) and the D1 > X comparisons (DESIGN 5.1 E3)", "",
          "| Comparison | Check | Scored | D1 cell | X cell | D1 protects | X fails | D1 > X |", "|---|---|---|---|---|---|---|---|"]
    for c in cmps:
        k.append("| %s | %s | %s | %s | %s | %s (%s) | %s | %s |" % (
            esc(c["id"]), esc(c["check"]), "yes" if c["scored"] else "no (a cell is not f/l)", esc(c["d1_cell"]),
            esc(c["x_cell"]), yn[c["d1_protects"]], esc(c["d1_why"]), yn[c["x_fails"]], c["d1_gt_x"]))
    k += ["", "H-B13 has no firm D1 cell (S2), so K3 (>= 2 of 3) needs both C-B19 T2 and HB-B3 (F2-PACKAGE 10).", "",
          "## K4 (derivation, held-out daemons)", "",
          "- No input from these scripts (derivation counts: derive_stats.py; held-out daemons: the NN/RM/HMaster "
          "packages).", "", "## K5 (D4 on H-C1)", "", "- No NodeManager input (the NN package).", "",
          "## K6 (rules)", "", "Drift in every run of each arm whose outcome is \"protects\":", ""]
    if k6["protecting_arms"]:
        for p in k6["protecting_arms"]:
            k.append("- %s: drift %s" % (p["cell"], p["drift"]))
    else:
        k.append("- no arm protects (or none is complete)")
    k += ["", "Holder fingerprint and size check (one diagnostic run per site):", ""]
    for f in k6["fingerprints"]:
        k.append("- %s: **%s** (%s)" % (f["cell"], f["result"], f["detail"]))
    k += ["", "False refusals in the matched controls (must be 0, or each explained):", ""]
    for c in k6["controls"]:
        k.append("- %s: %s" % (c["cell"], "arm %s" % c["status"] if c["false_refusals"] is None else
                                "false refusals per run %s" % c["false_refusals"]))
    k += ["", "## K7 (cost)", "", "- Not measured here (overhead.py and the benchmarks come later).", ""]
    js = {"cells": cells_out, "tally_scored": tally, "voiding": {c: dec.void_status(c) for c in sorted(dec.plan["void_cases"])},
          "K1": k1, "K6": k6, "comparisons": cmps, "sources": srcs}
    return "\n".join(v_lines) + "\n", "\n".join(k) + "\n", js


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--results", required=True)
    ap.add_argument("--budget", required=True)
    ap.add_argument("--plan", default=os.path.join(C.SCRIPT_DIR, "plan-hadoop.json"))
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    for p in (a.budget, a.plan):
        if not os.path.exists(p):
            sys.exit("missing input %s" % p)
    dec = Decider(C.load_json(a.plan), C.load_json(a.budget), load_results(a.results))
    srcs = {"results": os.path.basename(os.path.normpath(a.results)), "plan": os.path.basename(a.plan),
            "plan_sha": sha(a.plan), "budget": os.path.basename(a.budget), "budget_sha": sha(a.budget)}
    v, k, js = render(dec, srcs)
    os.makedirs(a.out, exist_ok=True)
    with open(os.path.join(a.out, "verdicts.md"), "w") as f:
        f.write(v)
    with open(os.path.join(a.out, "checks.md"), "w") as f:
        f.write(k)
    C.dump_json(js, os.path.join(a.out, "decide.json"))
    print("wrote %s/verdicts.md, checks.md, decide.json" % a.out)


if __name__ == "__main__":
    main()

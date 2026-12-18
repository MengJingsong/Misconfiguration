#!/usr/bin/env python3
"""drift.py: ledger drift of one run (DESIGN 5.1 "Drift (R-B3.1)"), on the ledger's own charges (Hadoop has no summed
pool counter and no SYSTEM owner, so every charge of the ledger is in scope).

Quiescent points: the harness's recount() calls after the attack phase (run.log "recount:" lines inside the attack
window: end of hold, post-hold; lib.sh). The ledger row of a point = the first ledger.csv row at or after it.
(a) Consistency.
    Sites with a recount hook (the IndexCache sites, "@IndexCache"; IMPL-NOTES 2): every recount row
    (ledger-recount.log "epoch site held recount diff"; else the run.log "recount:" copies) inside the window:
    |held - recount| <= 0.02 x B. Such a site that held bytes but has no recount row: "not measured".
    Sites without a recount hook (H-B13, H-C1; owner ruling 2026-12-17 on Q19): the recount is 0 by rule at the
    quiescent point, so (a) = the site's ledger held at that point <= 0.02 x B, reported as "(a) recount=0 by rule
    (no recount hook)". The point is the first quiescent point at or after the family's release marker (as (b);
    QUESTIONS.md Q19/Q20 notes); no marker or no point after it: "not measured".
(b) Release, per family with a natural release point (DESIGN 5.1 list; Hadoop; owner ruling 2026-12-17 on Q20):
      H-B13 after the container exits: run.log "H-B13 attacker container failure handled";
      H-C1  after the attacker's connections close: run.log "after H-C1 close:";
      H-B8  has no natural release: only (a) applies.
    Evaluated at the post-attack quiescent point, provided it is after the family's release marker: the first
    quiescent point at or after the last marker in the window; its ledger row's family held <= 0.02 x B. A family that
    held bytes but has no marker, or no quiescent point after the marker: "not measured".
Excluded from (a) (owner ruling 2026-12-17 on Q33): the sites in plan-hadoop.json drift_a_excluded_sites, reported
    with the ruling note and result "excluded" (H-B8.thrower@ProcfsBasedProcessTree:486, owner OTHER:ContainersMonitor).
H-B13 (ruling 2026-12-17 on Q32): run-b13.sh calls recount() before "histo end", after the "attacker container failure
    handled" marker; that run.log "recount:" line is the H-B13 quiescent point (recount = 0 by rule for H-B13 sites).
Mode: drift applies to arms that charge (CHARGING_MODES); BREAKER, OFF, STOCK: "n/a" (DESIGN 5.1, E2).
drift_pass = true if (a) passes and (b) passes or is n/a; false if any part fails; null if a part is not measured.

Usage: drift.py RUN_DIR (--B BYTES | --budget budget.json) [--out drift.json]
"""
import argparse, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import a18common as C  # noqa: E402

SCRIPT = "drift.py"
FRACTION = 0.02
RELEASE_MARKERS = {"H-B13": "H-B13 attacker container failure handled", "H-C1": "after H-C1 close:"}
NO_NATURAL_RELEASE = ("H-B8",)
RECOUNT_HOOK = "@IndexCache"     # sites with an independent recount (IMPL-NOTES 2)
RECOUNT_MARK = "recount:"        # run.log line written by lib.sh recount()


def has_hook(site):
    return RECOUNT_HOOK in site


def quiescent_points(rows, t0, t1):
    return [t for t, text in rows if text.startswith(RECOUNT_MARK) and t0 <= t <= t1]


def point_after(points, t):
    later = [p for p in points if p >= t]
    return later[0] if later else None


def row_at(lrows, t):
    nxt = [r for r in lrows if r["epoch"] >= t]
    return nxt[0] if nxt else None


def recount_rows(run, rows):
    p = C.find(run, "ledger-recount.log")
    out = []
    if p:
        lines, src = C.read_lines(p), "ledger-recount.log"
    else:
        lines, src = [], "run.log"
        for t, text in rows:
            if text.startswith("recount:"):
                lines.extend(x.strip() for x in text[len("recount:"):].split(";") if x.strip())
    for l in lines:
        f = l.split()
        if len(f) != 5:
            continue
        try:
            out.append({"t": float(f[0]), "site": f[1], "held": int(f[2]), "recount": int(f[3]), "diff": int(f[4])})
        except ValueError:
            continue
    return out, (src if out else None)


def analyse(run, B, excluded=None):
    """excluded: {site: ruling note} of plan-hadoop.json drift_a_excluded_sites (ruling Q33): left out of (a)."""
    excluded = excluded or {}
    name = os.path.basename(os.path.normpath(run))
    try:
        rows = C.runlog(run)
    except C.Missing as e:
        return C.not_measured(SCRIPT, run, str(e))
    mode = C.mode_of(run, rows)
    base = {"script": SCRIPT, "run": name, "mode": mode, "B": B, "limit_bytes": int(FRACTION * B)}
    if mode not in C.CHARGING_MODES:
        return dict(base, status="n/a", drift_pass="n/a", reason="mode %s does not charge (DESIGN 5.1: drift applies "
                    "only to arms that charge)" % mode)
    t0, t1 = C.window(rows)
    if t0 is None or t1 is None:
        return C.not_measured(SCRIPT, run, "missing input: no attack window in run.log", base)
    lrows, lsrc = C.ledger_rows(run)
    if not lrows:
        return C.not_measured(SCRIPT, run, "missing input: ledger.csv (and no ledger rows in run.log)", base)
    limit = FRACTION * B
    inwin = [r for r in lrows if t0 <= r["epoch"] <= t1]
    charged_sites = sorted({s for r in inwin for s, v in r.get("site_held", {}).items() if isinstance(v, int) and v > 0})
    charged_fams = sorted({f for r in inwin for f, v in r.get("family_held", {}).items() if isinstance(v, int) and v > 0})
    points = quiescent_points(rows, t0, t1)
    rel = {}
    for fam in charged_fams + sorted({C.family_of_site(x) for x in charged_sites}):
        if fam in rel or fam in NO_NATURAL_RELEASE:
            continue
        mk = RELEASE_MARKERS.get(fam)
        marks = [t for t, x in (C.all_markers(rows, mk) if mk else []) if t0 <= t <= t1]
        if not marks:
            rel[fam] = {"marker": mk, "marker_t": None, "point": None, "why": "no release marker in the window"}
            continue
        pt = point_after(points, marks[-1])
        rel[fam] = {"marker": mk, "marker_t": round(marks[-1], 3), "point": round(pt, 3) if pt is not None else None,
                    "why": None if pt is not None else "no quiescent point (run.log 'recount:') after the release marker"}
    # (a)
    rc, rsrc = recount_rows(run, rows)
    rc_win = [x for x in rc if t0 <= x["t"] <= t1]
    a_rows = [dict(x, kind="recount", result="pass" if abs(x["diff"]) <= limit else "fail") for x in rc_win]
    rc_sites = {x["site"] for x in rc_win}
    a_missing = []
    for site in charged_sites:
        if site in excluded:
            a_rows.append({"site": site, "kind": excluded[site], "result": "excluded"})
            continue
        if has_hook(site):
            if site not in rc_sites:
                a_missing.append(site)
            continue
        fam = C.family_of_site(site)
        info = rel.get(fam)
        if info is None or info["point"] is None:
            a_rows.append({"site": site, "kind": "(a) recount=0 by rule (no recount hook)", "result": "not measured",
                           "reason": info["why"] if info else "family without a natural release point",
                           "recount": 0})
            continue
        r = row_at(lrows, info["point"])
        if r is None:
            a_rows.append({"site": site, "kind": "(a) recount=0 by rule (no recount hook)", "result": "not measured",
                           "reason": "no ledger row at or after the quiescent point", "recount": 0})
            continue
        held = r.get("site_held", {}).get(site, 0)
        a_rows.append({"site": site, "kind": "(a) recount=0 by rule (no recount hook)", "t": info["point"],
                       "row_epoch": r["epoch"], "held": held, "recount": 0, "diff": held,
                       "result": "pass" if held <= limit else "fail"})
    eff = [x for x in a_rows if x["result"] != "excluded"]
    eff_charged = [x for x in charged_sites if x not in excluded]
    if any(x["result"] == "fail" for x in eff):
        a_status = "fail"
    elif a_missing or any(x["result"] == "not measured" for x in eff):
        a_status = "not measured"
    elif not eff:
        # with only the sparse run.log copies of ledger rows, "nothing charged" is not established
        a_status = "not measured" if (eff_charged or lsrc != "ledger.csv") else "pass (nothing charged)"
    else:
        a_status = "pass"
    # (b)
    b_rows, b_missing = [], []
    for fam in charged_fams:
        if fam in NO_NATURAL_RELEASE:
            continue
        info = rel[fam]
        if info["marker_t"] is None:
            b_missing.append(fam)
            continue
        if info["point"] is None:
            b_rows.append({"family": fam, "marker_t": info["marker_t"], "result": "not measured", "reason": info["why"]})
            continue
        r = row_at(lrows, info["point"])
        if r is None:
            b_rows.append({"family": fam, "marker_t": info["marker_t"], "point": info["point"], "result": "not measured",
                           "reason": "no ledger row at or after the quiescent point"})
            continue
        held = r.get("family_held", {}).get(fam, 0)
        b_rows.append({"family": fam, "marker_t": info["marker_t"], "point": info["point"], "row_epoch": r["epoch"],
                       "held": held, "result": "pass" if held <= limit else "fail"})
    if any(x["result"] == "fail" for x in b_rows):
        b_status = "fail"
    elif b_missing or any(x["result"] == "not measured" for x in b_rows):
        b_status = "not measured"
    elif b_rows:
        b_status = "pass"
    else:
        b_status = "n/a"
    if "fail" in (a_status, b_status):
        dp = False
    elif a_status.startswith("pass") and b_status in ("pass", "n/a"):
        dp = True
    else:
        dp = None
    return dict(base, status="measured", window=[round(t0, 3), round(t1, 3)], ledger_rows_source=lsrc,
                charged_sites=charged_sites, charged_families=charged_fams,
                quiescent_points=[round(p, 3) for p in points], release=rel,
                a={"status": a_status, "recount_source": rsrc, "rows": a_rows, "sites_without_recount": a_missing},
                b={"status": b_status, "rows": b_rows, "families_without_release_marker": b_missing,
                   "no_natural_release": [f for f in charged_fams if f in NO_NATURAL_RELEASE]},
                drift_pass=dp)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("run")
    ap.add_argument("--B", type=int)
    ap.add_argument("--budget")
    ap.add_argument("--plan", default=os.path.join(C.SCRIPT_DIR, "plan-hadoop.json"),
                    help="plan-hadoop.json (drift_a_excluded_sites, ruling Q33)")
    ap.add_argument("--out")
    a = ap.parse_args()
    if not os.path.isdir(a.run):
        sys.exit("no run directory %s" % a.run)
    if a.B is not None:
        B = a.B
    elif a.budget:
        B = int(C.load_json(a.budget)["B"])
    else:
        sys.exit("drift.py: give --B or --budget")
    ex = C.load_json(a.plan).get("drift_a_excluded_sites", {}) if os.path.exists(a.plan) else {}
    C.dump_json(analyse(a.run, B, ex), a.out)


if __name__ == "__main__":
    main()

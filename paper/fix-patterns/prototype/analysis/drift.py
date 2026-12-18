#!/usr/bin/env python3
"""drift.py: ledger drift of one run (DESIGN 5.1 "Drift (R-B3.1)"), on the ledger's own charges (Hadoop has no summed
pool counter and no SYSTEM owner, so every charge of the ledger is in scope).

(a) Consistency: every recount row (ledger-recount.log "epoch site held recount diff", written when the harness
    touches recount.request; else the run.log "recount:" copies) taken inside the attack window (lib.sh calls
    recount() only after the attack phase: end of hold, post-hold): |held - recount| <= 0.02 x B. A site that holds
    bytes in the window (site_held > 0 in a ledger.csv row) but has no recount row is "not measured" for (a): only
    the IndexCache sites (H-B8) have a recount hook (IMPL-NOTES 2).
(b) Release, per site family with a natural release point (DESIGN 5.1 list; Hadoop):
      H-B13 after the container exits: run.log "H-B13 attacker container failure handled";
      H-C1  after the attacker's connections close: run.log "after H-C1 close:";
      H-B8  has no natural release: only (a) applies.
    For each marker the first ledger.csv row with epoch >= the marker time is read; the family's held bytes
    (family_held) must be <= 0.02 x B. A family that held bytes in the window but has no marker is "not measured".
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


def analyse(run, B):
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
    # (a)
    rc, rsrc = recount_rows(run, rows)
    rc_win = [x for x in rc if t0 <= x["t"] <= t1]
    a_rows = [dict(x, result="pass" if abs(x["diff"]) <= limit else "fail") for x in rc_win]
    rc_sites = {x["site"] for x in rc_win}
    a_missing = [s for s in charged_sites if s not in rc_sites]
    if any(x["result"] == "fail" for x in a_rows):
        a_status = "fail"
    elif a_missing:
        a_status = "not measured"
    elif not a_rows:
        # with only the sparse run.log copies of ledger rows, "nothing charged" is not established
        a_status = "not measured" if (charged_sites or lsrc != "ledger.csv") else "pass (nothing charged)"
    else:
        a_status = "pass"
    # (b)
    b_rows, b_missing = [], []
    for fam in charged_fams:
        if fam in NO_NATURAL_RELEASE:
            continue
        mk = RELEASE_MARKERS.get(fam)
        marks = C.all_markers(rows, mk) if mk else []
        marks = [(t, x) for t, x in marks if t0 <= t <= t1]
        if not marks:
            b_missing.append(fam)
            continue
        for t, _ in marks:
            nxt = [r for r in lrows if r["epoch"] >= t]
            if not nxt:
                b_rows.append({"family": fam, "marker_t": round(t, 3), "result": "not measured",
                               "reason": "no ledger row after the release marker"})
                continue
            r = nxt[0]
            held = r.get("family_held", {}).get(fam, 0)
            b_rows.append({"family": fam, "marker_t": round(t, 3), "row_epoch": r["epoch"], "held": held,
                           "result": "pass" if held <= limit else "fail"})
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
                a={"status": a_status, "recount_source": rsrc, "rows": a_rows, "sites_without_recount": a_missing},
                b={"status": b_status, "rows": b_rows, "families_without_release_marker": b_missing,
                   "no_natural_release": [f for f in charged_fams if f in NO_NATURAL_RELEASE]},
                drift_pass=dp)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("run")
    ap.add_argument("--B", type=int)
    ap.add_argument("--budget")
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
    C.dump_json(analyse(a.run, B), a.out)


if __name__ == "__main__":
    main()

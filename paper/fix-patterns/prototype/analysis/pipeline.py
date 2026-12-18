#!/usr/bin/env python3
"""pipeline.py: runs the per-run scripts on run directories, in the order of README.md, and writes
OUT/<run>/{run,endpoint,probe,load,goodput,held,drift,refusals,gccost[,fingerprint]}.json.

Order per run: endpoint -> probe (needs endpoint.json) -> load (needs endpoint.json) -> goodput -> held -> drift ->
refusals -> gccost [-> fingerprint for the diagnostic runs]. The run's scope (plan-hadoop.json "scopes") is found from its name
(plan-hadoop.json "run_scopes") unless --scope is given; the scope names the held-check key of budget.json and, for the
diagnostic runs, the fingerprint family. A run whose scope is unknown gets held.json "not measured (no threshold for
this run)" rather than a default threshold. A script that fails (for example NotImplementedError from a G1/CMS parser)
leaves a "not measured" JSON with the error. Nothing is written into the run directories.

Usage: pipeline.py RUN_DIR [RUN_DIR ...] --out OUT --budget budget.json [--plan plan-hadoop.json] [--scope SCOPE]
                   [--summary a18-summary.py]
"""
import argparse, os, re, sys, traceback

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import a18common as C  # noqa: E402
import drift, endpoint, fingerprint, gccost, goodput, held, load, probe, refusals  # noqa: E402

SCRIPT = "pipeline.py"


def scope_of(plan, name):
    for pat, sc in plan["run_scopes"]:
        if re.search(pat, name):
            return sc
    return None


def guarded(script, run, fn):
    try:
        return fn()
    except Exception as e:  # a script error is reported, never a pass
        sys.stderr.write("ERROR %s %s: %s\n" % (script, os.path.basename(os.path.normpath(run)), e))
        return {"script": script, "run": os.path.basename(os.path.normpath(run)), "status": "not measured",
                "reason": "%s: %s" % (type(e).__name__, e),
                "traceback_last": traceback.format_exc().strip().splitlines()[-1]}


def run_one(run, out, budget, plan, scope=None, specs=None, summary=None):
    name = os.path.basename(os.path.normpath(run))
    sc = scope or scope_of(plan, name)
    scd = plan["scopes"].get(sc) if sc else None
    od = os.path.join(out, name)
    os.makedirs(od, exist_ok=True)
    C.dump_json({"run": name, "scope": sc, "scope_from": "--scope" if scope else "plan run_scopes" if sc else None,
                 "source_dir": os.path.relpath(os.path.abspath(run), C.SCRIPT_DIR)}, os.path.join(od, "run.json"))
    ep = guarded("endpoint.py", run, lambda: endpoint.analyse(run, os.path.join(C.SCRIPT_DIR, "cases.json")))
    C.dump_json(ep, os.path.join(od, "endpoint.json"))
    C.dump_json(guarded("probe.py", run, lambda: probe.analyse(run, os.path.join(od, "endpoint.json"))),
                os.path.join(od, "probe.json"))
    C.dump_json(guarded("load.py", run, lambda: load.analyse(run, os.path.join(od, "endpoint.json"))),
                os.path.join(od, "load.json"))
    C.dump_json(guarded("goodput.py", run, lambda: goodput.analyse(run)), os.path.join(od, "goodput.json"))
    if scd:
        key = scd["held_key"]
        thr = int(C.get_path(budget, ["held_check", key]))
        h = guarded("held.py", run, lambda: held.analyse(run, thr, "budget.json held_check / %s" % key))
    else:
        h = C.not_measured("held.py", run, "no threshold for this run (scope unknown)")
    C.dump_json(h, os.path.join(od, "held.json"))
    C.dump_json(guarded("drift.py", run, lambda: drift.analyse(run, int(budget["B"]),
                                                                      plan.get("drift_a_excluded_sites", {}))), os.path.join(od, "drift.json"))
    C.dump_json(guarded("refusals.py", run, lambda: refusals.analyse(run, summary)), os.path.join(od, "refusals.json"))
    C.dump_json(guarded("gccost.py", run, lambda: gccost.analyse(run)), os.path.join(od, "gccost.json"))
    if scd and scd.get("fp_family"):
        C.dump_json(guarded("fingerprint.py", run, lambda: fingerprint.analyse(run, scd["fp_family"], budget, specs)),
                    os.path.join(od, "fingerprint.json"))
    return sc


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("runs", nargs="+")
    ap.add_argument("--out", required=True)
    ap.add_argument("--budget", required=True)
    ap.add_argument("--plan", default=os.path.join(C.SCRIPT_DIR, "plan-hadoop.json"))
    ap.add_argument("--specs", default=os.path.join(C.SCRIPT_DIR, "fingerprint-specs.json"))
    ap.add_argument("--scope")
    ap.add_argument("--summary", help="explicit a18-summary.py for refusals.py (default: refusals.py lookup order)")
    a = ap.parse_args()
    budget, plan, specs = C.load_json(a.budget), C.load_json(a.plan), C.load_json(a.specs)
    if a.scope and a.scope not in plan["scopes"]:
        sys.exit("unknown scope %s (plan scopes: %s)" % (a.scope, ", ".join(sorted(plan["scopes"]))))
    for r in sorted(a.runs):
        if not os.path.isdir(r):
            sys.exit("no run directory %s" % r)
    for r in sorted(a.runs):
        sc = run_one(r, a.out, budget, plan, a.scope, specs, a.summary)
        print("%s scope=%s" % (os.path.basename(os.path.normpath(r)), sc))


if __name__ == "__main__":
    main()

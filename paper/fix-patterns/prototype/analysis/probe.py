#!/usr/bin/env python3
"""probe.py: probe results of one run (DESIGN 5.0 probes, 5.1 "P = the probe OK fraction over ops started in the attack
window. Ops after an endpoint count as ERR.").

Probe logs (one line per op, harness/probe-nm.sh and victim-monitor.sh): "epoch seq OK|ERR ms". For probe-nm.log the
last field is the request latency; for probe-victim.log it is the gap between victim launches (reported as gap).
Window: run.log, as harness/a18-summary.py and f2/budget.py: from the first attack marker ("H-B8 fetch keys=",
"submit H-B13", "H-C1 attacker:", "H-C1 control:") to the last "victim NM=" line (cluster_stop). An op counts if it
started inside [t0, t1]. Ops started at or after t_endpoint (endpoint.json) count as ERR.
Per probe: ops, ok, P = ok / ops, p50/p99 of the last field over the counted ops, first ERR time, and the counts
before the endpoint rule. The P-cell decision (P >= 0.9 x P_ref, P_ref per probe from budget.json) is in decide.py.
Not measured: no run.log window; a probe with no log is reported "not measured" for that probe; a probe with 0 ops in
the window has P = null. If E is true and t_endpoint is unknown, P is reported with post_endpoint_rule = "not applied
(endpoint time unknown)" and decide.py treats that P as not measured.

Usage: probe.py RUN_DIR [--endpoint endpoint.json] [--out probe.json]
"""
import argparse, json, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import a18common as C  # noqa: E402

SCRIPT = "probe.py"
PROBES = ("probe-nm.log", "probe-victim.log")


def pct(xs, q):
    if not xs:
        return None
    s = sorted(xs)
    i = min(len(s) - 1, int(len(s) * q))
    return s[i]


def one(path, t0, t1, t_end):
    ops = ok = ok_raw = 0
    lastf, first_err = [], None
    for line in C.read_lines(path):
        f = line.split()
        if len(f) < 4:
            continue
        try:
            t = float(f[0])
            last = int(f[3])
        except ValueError:
            continue
        t = t / 1000.0 if t > 1e11 else t
        if not (t0 <= t <= t1):
            continue
        ops += 1
        good = f[2] == "OK"
        ok_raw += good
        if good and t_end is not None and t >= t_end:
            good = False
        ok += good
        lastf.append(last)
        if not good and first_err is None:
            first_err = round(t, 3)
    return {"ops": ops, "ok": ok, "P": C.frac(ok, ops), "ok_before_endpoint_rule": ok_raw,
            "P_before_endpoint_rule": C.frac(ok_raw, ops), "p50": pct(lastf, 0.50), "p99": pct(lastf, 0.99),
            "first_err": first_err}


def analyse(run, endpoint_json=None):
    try:
        rows = C.runlog(run)
    except C.Missing as e:
        return C.not_measured(SCRIPT, run, str(e))
    t0, t1 = C.window(rows)
    if t0 is None or t1 is None:
        return C.not_measured(SCRIPT, run, "run.log has no attack window (start marker %s, end %s)" % (t0, t1))
    ep = None
    if endpoint_json and os.path.exists(endpoint_json):
        ep = C.load_json(endpoint_json)
    E = ep.get("E") if ep and ep.get("status") == "measured" else None
    t_end = ep.get("t_endpoint") if ep else None
    if ep is None or E is None:
        rule = "not applied (no endpoint.json)"
    elif E and t_end is None:
        rule = "not applied (endpoint time unknown)"
    elif E:
        rule = "applied (t_endpoint %.3f)" % t_end
    else:
        rule = "n/a (E false)"
    out = {"script": SCRIPT, "run": os.path.basename(os.path.normpath(run)), "status": "measured",
           "window": [round(t0, 3), round(t1, 3)], "E": E, "t_endpoint": t_end, "post_endpoint_rule": rule,
           "probes": {}}
    for name in PROBES:
        p = C.find(run, name)
        if p is None:
            out["probes"][name] = {"status": "not measured", "reason": "missing input: %s" % name}
            continue
        r = one(p, t0, t1, t_end if E else None)
        r["status"] = "measured" if r["ops"] else "not measured"
        if not r["ops"]:
            r["reason"] = "0 ops started in the window"
        r["last_field"] = "latency_ms" if name == "probe-nm.log" else "gap_ms"
        out["probes"][name] = r
    if all(v.get("status") != "measured" for v in out["probes"].values()):
        out["status"] = "not measured"
        out["reason"] = "no probe log with ops in the window"
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("run")
    ap.add_argument("--endpoint", help="endpoint.json of the same run (needed for the post-endpoint ERR rule)")
    ap.add_argument("--out")
    a = ap.parse_args()
    if not os.path.isdir(a.run):
        sys.exit("no run directory %s" % a.run)
    C.dump_json(analyse(a.run, a.endpoint), a.out)


if __name__ == "__main__":
    main()

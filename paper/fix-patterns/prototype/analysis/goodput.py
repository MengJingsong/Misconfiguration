#!/usr/bin/env python3
"""goodput.py: client goodput of one run (DESIGN 5.1 "Goodput (careless clients, R-M8)": scored only where a cell states
it (C-U3, HB-S8); "The attacker-only goodput of malicious clients is reported, not scored"). The Hadoop plan has no
goodput cell (F2-PACKAGE 3, 5), so everything here is reported only:
  attacker   H-B8 IxFloodOL: admitted keys k, seconds, k/s (TOTAL line, attacker-b8.log else run.log), and the
             per-second admitted series from the "S" lines when attacker-b8.log is present;
  victims    the H-B8 post-attack victim jobs (victim-job<i>.log "completed successfully" / run.log "victim job i rc="),
             the H-B13 victim AM launches inside the attack window (victim-launches.log);
  reference  optional --reference-rate R (items/s of a matched control): ratio = attacker k/s / R.
Not measured: a part whose input is missing is reported "not measured", never 0.

Usage: goodput.py RUN_DIR [--reference-rate R] [--out goodput.json]
"""
import argparse, glob, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import a18common as C  # noqa: E402
from load import kv  # noqa: E402

SCRIPT = "goodput.py"


def analyse(run, ref_rate=None):
    name = os.path.basename(os.path.normpath(run))
    try:
        rows = C.runlog(run)
    except C.Missing as e:
        return C.not_measured(SCRIPT, run, str(e))
    t0, t1 = C.window(rows)
    out = {"script": SCRIPT, "run": name, "status": "measured", "scored": False, "window": [t0, t1]}
    # attacker
    if C.first_marker(rows, "H-B8 fetch keys=")[0] is not None:
        total, src, series = None, None, []
        ap = C.find(run, "attacker-b8.log")
        if ap:
            prev = None
            for l in C.read_lines(ap):
                if " TOTAL " in l:
                    total, src = l, "attacker-b8.log"
                elif l.startswith("S "):
                    k = kv(l)
                    ok = int(k.get("k", 0))
                    series.append(ok - prev if prev is not None else ok)
                    prev = ok
        if total is None:
            for t, tx in rows:
                if tx.startswith("H-B8 fetch end:") and "TOTAL" in tx:
                    total, src = tx, "run.log"
        if total is None:
            out["attacker"] = {"status": "not measured", "reason": "missing input: IxFloodOL TOTAL line"}
        else:
            k = kv(total)
            adm, sec = int(k.get("k", 0)), float(k.get("seconds", "0") or 0)
            a = {"status": "measured", "source": src, "admitted": adm, "seconds": sec,
                 "admitted_per_s": round(adm / sec, 1) if sec else None, "per_second_admitted": series or None}
            if ref_rate:
                a["ratio_to_reference"] = round(a["admitted_per_s"] / ref_rate, 4) if a["admitted_per_s"] else None
            out["attacker"] = a
    # victim jobs
    jobs = {}
    for p in sorted(glob.glob(os.path.join(run, "victim-job*.log"))):
        txt = " ".join(C.read_lines(p))
        jobs[os.path.basename(p)] = ("ok" if "completed successfully" in txt else
                                     "failed" if re.search(r"Job job_\S+ failed", txt) else "unknown")
    rl = [(t, tx) for t, tx in rows if re.match(r"victim job \d+ rc=", tx)]
    if jobs or rl:
        out["victim_jobs"] = {"logs": jobs, "run_log": [tx[:160] for _, tx in rl],
                              "ok": sum(1 for v in jobs.values() if v == "ok") if jobs else
                              sum(1 for _, tx in rl if "completed successfully" in tx),
                              "count": len(jobs) if jobs else len(rl)}
    vl = C.find(run, "victim-launches.log")
    if vl is not None:
        ts = []
        for l in C.read_lines(vl):
            f = l.split()
            if f and f[0].isdigit():
                ts.append(int(f[0]) / 1000.0)
        n = sum(1 for t in ts if t0 is not None and t1 is not None and t0 <= t <= t1)
        out["victim_launches"] = {"total": len(ts), "in_window": n}
    if len(out) == 5:
        out.update(status="not measured", reason="no client completion log found")
        sys.stderr.write("NOT MEASURED goodput.py %s: no client completion log\n" % name)
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("run")
    ap.add_argument("--reference-rate", type=float)
    ap.add_argument("--out")
    a = ap.parse_args()
    if not os.path.isdir(a.run):
        sys.exit("no run directory %s" % a.run)
    C.dump_json(analyse(a.run, a.reference_rate), a.out)


if __name__ == "__main__":
    main()

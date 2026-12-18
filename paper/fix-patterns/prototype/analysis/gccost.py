#!/usr/bin/env python3
"""gccost.py: ledger GC cost of one run (DESIGN 5.1 "Ledger GC cost = the count and STW time of System.gc()-caused
collections per run (R-M7)"; "Reaper-released bytes per run (R-m12)"; 2.5 step 3 "GC count and STW time with cause
System.gc() are reported per run in every arm").

From nm-gc.log (JDK 8, PrintGCDetails + PrintGCDateStamps): every record whose cause is "System.gc()" ("GC
(System.gc())" young and "Full GC (System.gc())"), with its pause (the record's "N secs]" before "[Times:"); count and
total STW over the whole run and inside the attack window (run.log, as held.py).
From the ledger: GC_ASSIST lines of ledger.log (ms=), and the last ledger.csv row's gc_requests, gc_assists,
assist_stw_ms, reaper_released_bytes, reaper_backlog ("GC-backed release is claimed only if it is observed": the
output says reaper_released_bytes > 0 or not).
Each part is "not measured" when its input is missing (never 0 by default); STOCK and OFF have no ledger part ("n/a").

Usage: gccost.py RUN_DIR [--out gccost.json]
"""
import argparse, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import a18common as C  # noqa: E402
from held import gc_time  # noqa: E402

SCRIPT = "gccost.py"
SYSGC_RE = re.compile(r"\b(Full GC|GC) \(System\.gc\(\)\)")


def pause_s(line):
    head = line.split("[Times:")[0]
    m = re.findall(r"([0-9]+\.[0-9]+) secs\]", head)
    return float(m[-1]) if m else None


def analyse(run):
    name = os.path.basename(os.path.normpath(run))
    try:
        rows = C.runlog(run)
    except C.Missing as e:
        return C.not_measured(SCRIPT, run, str(e))
    mode = C.mode_of(run, rows)
    t0, t1 = C.window(rows)
    out = {"script": SCRIPT, "run": name, "mode": mode, "window": [t0, t1]}
    g = C.find(run, "nm-gc.log")
    if g is None:
        out["gc_log"] = {"status": "not measured", "reason": "missing input: nm-gc.log"}
    else:
        recs = []
        for l in C.read_lines(g):
            m = SYSGC_RE.search(l)
            if not m:
                continue
            t = gc_time(l)
            recs.append({"t": round(t, 3) if t else None, "kind": m.group(1), "pause_s": pause_s(l)})
        inw = [r for r in recs if r["t"] is not None and t0 is not None and t1 is not None and t0 <= r["t"] <= t1]
        out["gc_log"] = {"status": "measured", "system_gc_collections": len(recs),
                         "system_gc_stw_ms": round(sum(r["pause_s"] or 0 for r in recs) * 1000, 1),
                         "in_window": {"collections": len(inw),
                                       "stw_ms": round(sum(r["pause_s"] or 0 for r in inw) * 1000, 1)},
                         "records": recs}
    if mode in ("STOCK", "OFF"):
        out["ledger"] = {"status": "n/a", "reason": "%s: no ledger output" % mode}
    else:
        ev = C.ledger_events(run)
        lrows, lsrc = C.ledger_rows(run)
        if ev is None and not lrows:
            out["ledger"] = {"status": "not measured", "reason": "missing input: ledger.log and ledger.csv"}
        else:
            led = {"status": "measured"}
            if ev is not None:
                ms = []
                for e in ev:
                    if e["action"] == "GC_ASSIST":
                        for a in e["args"]:
                            if a.startswith("ms="):
                                ms.append(int(a[3:]))
                led["gc_assist_lines"] = len(ms)
                led["gc_assist_ms_total"] = sum(ms)
            else:
                led["gc_assist_lines"] = None
            if lrows:
                last = lrows[-1]
                for k in ("gc_requests", "gc_assists", "assist_stw_ms", "reaper_released_bytes", "reaper_backlog"):
                    led[k] = last.get(k)
                led["csv_source"] = lsrc
                led["csv_last_row_truncated"] = last.get("truncated")
                rr = last.get("reaper_released_bytes")
                led["gc_backed_release_exercised"] = (rr > 0) if isinstance(rr, int) else None
            else:
                led["csv_source"] = None
                led["gc_backed_release_exercised"] = None
            out["ledger"] = led
    parts = [out["gc_log"]["status"], out["ledger"]["status"]]
    out["status"] = "measured" if all(p in ("measured", "n/a") for p in parts) else (
        "partial" if "measured" in parts else "not measured")
    if out["status"] != "measured":
        sys.stderr.write("NOT MEASURED (%s) gccost.py %s\n" % (out["status"], name))
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("run")
    ap.add_argument("--out")
    a = ap.parse_args()
    if not os.path.isdir(a.run):
        sys.exit("no run directory %s" % a.run)
    C.dump_json(analyse(a.run), a.out)


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""held.py: the held check H of one run (DESIGN 5.1 "H, the held check", restated by F2-PACKAGE ruling B1: threshold
0.85 x H + cache (Hadoop 0) + delta(case), budget.json held_check).

Measure: the old-generation occupancy after an old-generation collection inside the attack window. Parallel (the NM,
JDK 8): every "Full GC" record of nm-gc.log (-XX:+PrintGCDetails -XX:+PrintGCDateStamps), old gen after = the 'b' of
"[ParOldGen: aK->bK(cK)]"; the line must start with the date stamp. This is the parser and window of
harness/a18-summary.py (window: first attack marker .. last "victim NM=" line of run.log), so the numbers agree with
summary.json; when summary.json is present the two are compared and a mismatch is reported. Every Full GC in the window
counts, whatever its cause (histogram, heap dump, ergonomics); the cause is listed per collection. In the diagnostic run
(DIAG_HPROF) the dumpHeap(live) collection ("Heap Dump Initiated GC") is also reported on its own (E9).
Result: "pass" (max <= threshold), "fail", "not measured" with reason "no old-generation collection in the window"
(the DESIGN meaning), or "not measured" with reason "missing input ..." (no GC log or no window: never a pass;
decide.py keeps the two apart).
Collector: from vmflags.txt / cmdline.txt / the GC log's CommandLine flags. G1 and CMS parsers are stubs that raise
NotImplementedError (Cassandra G1, HBase CMS are later systems).

Usage: held.py RUN_DIR (--threshold BYTES | --budget budget.json --held-key KEY) [--out held.json]
  KEY = a key of budget.json "held_check", e.g. "H-B8", "H-B13", "H-B8+H-C1 (combined, A1)",
        "H-C1 frame alone (component and large legitimate request)".
"""
import argparse, datetime, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import a18common as C  # noqa: E402

SCRIPT = "held.py"
PAR_RE = re.compile(r"\[ParOldGen: (\d+)K->(\d+)K\((\d+)K\)\]")
TS_RE = re.compile(r"(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d+)([+-]\d{4})")
CAUSE_RE = re.compile(r"Full GC \(([^)]*)\)")


def gc_time(line):
    ts = TS_RE.match(line)
    if not ts:
        return None
    return datetime.datetime.strptime(ts.group(1) + ts.group(2), "%Y-%m-%dT%H:%M:%S.%f%z").timestamp()


def collector(run):
    texts = []
    for n in ("vmflags.txt", "cmdline.txt"):
        p = C.find(run, n)
        if p:
            texts.append(" ".join(C.read_lines(p)))
    g = C.find(run, "nm-gc.log")
    if g:
        for l in C.read_lines(g)[:5]:
            if l.startswith("CommandLine flags:"):
                texts.append(l)
    t = " ".join(texts)
    if "+UseG1GC" in t:
        return "G1"
    if "+UseConcMarkSweepGC" in t:
        return "CMS"
    if "+UseParallelGC" in t or "+UseParallelOldGC" in t:
        return "Parallel"
    return None


def parallel_full_gcs(lines):
    out = []
    for l in lines:
        if "Full GC" not in l:
            continue
        m = PAR_RE.search(l)
        t = gc_time(l)
        if not m or t is None:
            continue
        c = CAUSE_RE.search(l)
        out.append({"t": round(t, 3), "before": int(m.group(1)) * 1024, "after": int(m.group(2)) * 1024,
                    "capacity": int(m.group(3)) * 1024, "cause": c.group(1) if c else ""})
    return out


def g1_old_after_major(lines):
    raise NotImplementedError("held.py: the G1 parser (old gen after a mixed collection or remark) is not "
                              "implemented yet (Cassandra, a later system)")


def cms_old_after_major(lines):
    raise NotImplementedError("held.py: the CMS parser (old gen after remark / full) is not implemented yet "
                              "(HBase, a later system)")


PARSERS = {"Parallel": parallel_full_gcs, "G1": g1_old_after_major, "CMS": cms_old_after_major}


def analyse(run, threshold, threshold_src):
    name = os.path.basename(os.path.normpath(run))
    base = {"script": SCRIPT, "run": name, "threshold": threshold, "threshold_source": threshold_src}
    try:
        rows = C.runlog(run)
    except C.Missing as e:
        return C.not_measured(SCRIPT, run, str(e), base)
    t0, t1 = C.window(rows)
    if t0 is None or t1 is None:
        return C.not_measured(SCRIPT, run, "missing input: no attack window in run.log", base)
    g = C.find(run, "nm-gc.log")
    if g is None:
        return C.not_measured(SCRIPT, run, "missing input: nm-gc.log", base)
    col = collector(run)
    lines = C.read_lines(g)
    if col is None:
        col = "Parallel" if any(PAR_RE.search(l) for l in lines) else None
    if col is None:
        return C.not_measured(SCRIPT, run, "missing input: collector unknown (no vmflags/cmdline/ParOldGen)", base)
    gcs = PARSERS[col](lines)
    inwin = [x for x in gcs if t0 <= x["t"] <= t1]
    out = dict(base, status="measured", collector=col, window=[round(t0, 3), round(t1, 3)],
               old_gen_collections_in_log=len(gcs), old_gen_collections_in_window=len(inwin), collections=inwin)
    diag = [x for x in inwin if x["cause"] == "Heap Dump Initiated GC"]
    if diag:
        out["diag_dump_gc"] = dict(diag[0], result="pass" if diag[0]["after"] <= threshold else "fail")
    if not inwin:
        out.update(result="not measured", reason="no old-generation collection in the window")
    else:
        mx = max(inwin, key=lambda x: (x["after"], -x["t"]))
        out.update(max_old_after=mx["after"], at=mx["t"], cause=mx["cause"],
                   result="pass" if mx["after"] <= threshold else "fail")
    sp = C.find(run, "summary.json")
    if sp:
        s = C.load_json(sp).get("held_check", {})
        mine = out.get("max_old_after")
        out["summary_json"] = {"full_gcs_in_window": s.get("full_gcs_in_window"),
                               "max_old_after_full_gc": s.get("max_old_after_full_gc"),
                               "agrees": s.get("full_gcs_in_window") == len(inwin)
                               and s.get("max_old_after_full_gc") == mine}
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("run")
    ap.add_argument("--threshold", type=int)
    ap.add_argument("--budget")
    ap.add_argument("--held-key")
    ap.add_argument("--out")
    a = ap.parse_args()
    if not os.path.isdir(a.run):
        sys.exit("no run directory %s" % a.run)
    if a.threshold is not None:
        thr, src = a.threshold, "--threshold"
    elif a.budget and a.held_key:
        thr = int(C.get_path(C.load_json(a.budget), ["held_check", a.held_key]))
        src = "budget.json held_check / %s" % a.held_key
    else:
        sys.exit("held.py: give --threshold or --budget and --held-key (no default threshold)")
    C.dump_json(analyse(a.run, thr, src), a.out)


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""o110 cluster-tier band check (frozen with case-amended.md, amendment A7).

Usage: check-cluster.py <phase-dir containing R1..R6 run dirs>   (or a single run dir with --one RID)
Per run dir it reads: run.log (parameters line), split-lines.txt (RS log after the restart, filtered),
hist.txt (sampler), wals-prekill.txt, hfiles-prekill.txt.

Definitions
  user WAL      the WAL whose path has no '.meta'
  window        a histogram sample is in the split window iff splitPre >= 1 (user-WAL 'Splitting' line already written
                before the histogram started) and processedPost == 0 (user-WAL 'Processed' line not yet written when it ended)
  maxUsed       max N over 'Used N bytes of buffered edits' lines between the user-WAL Splitting and Processed lines
  H             peak in-window live instance count of org.apache.hadoop.hbase.KeyValue x h
                (h = KeyValue.heapSize of the PE cell: 10,344 B for 10,240-B values, 200 B for 100-B values; Calc.java)
Bands (MiB = 1,048,576 B)
  V  (all runs)      user Processed line present, corrupted=false, cancelled=false; rows <= N - skipped <= rows + 100;
                     skipped <= 100; exactly one non-meta WAL before the kill; 0 HFiles of TestTable before the kill
  C1 (R1,R2,R3,R5)   >= 1 Used line and cap <= maxUsed <= cap + 16,384
  C2 (R1,R2,R3)      >= 1 in-window sample and 0.5*cap <= H <= cap + 4 MiB
  C3 (R4)            0 Used lines and >= 1 in-window sample and 0.95*rows*h <= H <= rows*h + 4 MiB
  recorded only      R5 H, Total; R6 everything except V; in-window Total; sample counts; split ms
Verdict mapping (B3g):
  all V, C1, C2, C3 pass                                   -> row 1 Confirmed - caps
  V fails for any run                                      -> row 8 invalid run (that run)
  R1-R3: maxUsed > cap + 16,384 or H > 1.2*cap             -> row 2 Refuted
  R1-R3: H(R3) < 2*H(R1) (flat)                            -> row 3 Refuted
  R1-R3: H < 0.5*cap with V ok                             -> row 4 Not confirmed (mechanism not as traced)
  R4: Used lines > 0 or H < 0.95*C                         -> row 5 invalid run
  anything else failing                                    -> Not confirmed (band failed)
"""
import os
import re
import sys

MiB = 1048576
RUNS = {  # frozen run table (B3b as amended)
    "R1": dict(cap=33554432, bounded=True, rows=80000, h=10344),
    "R2": dict(cap=134217728, bounded=True, rows=80000, h=10344),
    "R3": dict(cap=536870912, bounded=True, rows=80000, h=10344),
    "R4": dict(cap=2147483648, bounded=True, rows=80000, h=10344),
    "R5": dict(cap=33554432, bounded=True, rows=800000, h=200),
    "R6": dict(cap=536870912, bounded=False, rows=80000, h=10344),
}


def read(path):
    try:
        return open(path, errors="replace").read()
    except OSError:
        return ""


def analyse(d, rid, cfg):
    r = dict(rid=rid)
    params = re.search(r"run-cluster\.sh phase=\S+ run=(\S+) cap=(\d+) bounded=(\S+) rows=(\d+) clients=(\d+) valueSize=(\d+)",
                       read(os.path.join(d, "run.log")))
    if params:
        r["cap_run"] = int(params.group(2))
        r["bounded_run"] = params.group(3) == "true"
        r["rows_run"] = int(params.group(4)) * int(params.group(5))
        r["valueSize"] = int(params.group(6))
    lines = read(os.path.join(d, "split-lines.txt")).splitlines()
    i_split = i_proc = None
    for i, ln in enumerate(lines):
        if ".meta" in ln:
            continue
        if i_split is None and re.search(r"WALSplitter: Splitting \S+, size=", ln):
            i_split = i
        if i_proc is None and re.search(r"WALSplitter: Processed \d+ edits across", ln):
            i_proc = i
    r["proc_line"] = i_proc is not None
    if i_proc is not None:
        m = re.search(r"Processed (\d+) edits across (\d+) Regions in (\d+) ms; skipped=(\d+);.*corrupted=(\w+), cancelled=(\w+)", lines[i_proc])
        if m:
            r.update(N=int(m.group(1)), regions=int(m.group(2)), ms=int(m.group(3)), skipped=int(m.group(4)),
                     corrupted=m.group(5), cancelled=m.group(6))
    used = []
    if i_split is not None:
        hi = i_proc if i_proc is not None else len(lines)
        for ln in lines[i_split + 1:hi]:
            m = re.search(r"EntryBuffers: Used (\d+) bytes of buffered edits", ln)
            if m:
                used.append(int(m.group(1)))
    r["usedLines"] = len(used)
    r["maxUsed"] = max(used) if used else None
    # histogram samples
    samples = []
    cur = None
    for ln in read(os.path.join(d, "hist.txt")).splitlines():
        m = re.match(r"SAMPLE t1=(\S+) t2=(\S+) splitPre=(\d+) processedPost=(\d+)", ln)
        if m:
            cur = dict(t1=float(m.group(1)), pre=int(m.group(3)), post=int(m.group(4)), kv=0, total=None)
            samples.append(cur)
            continue
        if cur is None:
            continue
        m = re.match(r"\s*\d+:\s+(\d+)\s+(\d+)\s+org\.apache\.hadoop\.hbase\.KeyValue$", ln)
        if m:
            cur["kv"] = int(m.group(1))
        m = re.match(r"Total\s+(\d+)\s+(\d+)$", ln)
        if m:
            cur["total"] = int(m.group(2))
    # a sample without a Total line is unreadable (attach failed): excluded and counted
    good = [s for s in samples if s["total"] is not None]
    win = [s for s in good if s["pre"] >= 1 and s["post"] == 0]
    r["samples"] = len(samples)
    r["unreadable"] = len(samples) - len(good)
    r["inWindow"] = len(win)
    r["peakKV"] = max((s["kv"] for s in win), default=None)
    r["H"] = r["peakKV"] * cfg["h"] if r["peakKV"] is not None else None
    r["peakTotalInWindow"] = max((s["total"] for s in win), default=None)
    pre_win = [s for s in good if s["pre"] == 0]
    r["baseTotal"] = pre_win[-1]["total"] if pre_win else None
    r["baseKV"] = pre_win[-1]["kv"] if pre_win else None
    w = read(os.path.join(d, "wals-prekill.txt"))
    r["walsNonMeta"] = len([ln for ln in w.splitlines() if ln.startswith("-") and ".meta" not in ln])
    hf = read(os.path.join(d, "hfiles-prekill.txt"))
    r["hfiles"] = len([ln for ln in hf.splitlines() if ln.strip()]) if os.path.exists(os.path.join(d, "hfiles-prekill.txt")) else None
    return r


def bands(r, cfg):
    out = []
    rows, cap, h = cfg["rows"], cfg["cap"], cfg["h"]
    v = (r.get("proc_line") and r.get("corrupted") == "false" and r.get("cancelled") == "false"
         and r.get("N") is not None and rows <= r["N"] - r["skipped"] <= rows + 100 and r["skipped"] <= 100
         and r.get("walsNonMeta") == 1 and r.get("hfiles") == 0
         and r.get("cap_run") == cap and r.get("bounded_run") == cfg["bounded"] and r.get("rows_run") == rows)
    out.append(("V", bool(v), "N=%s skipped=%s walsNonMeta=%s hfiles=%s cap_run=%s bounded_run=%s rows_run=%s" % (
        r.get("N"), r.get("skipped"), r.get("walsNonMeta"), r.get("hfiles"), r.get("cap_run"), r.get("bounded_run"), r.get("rows_run"))))
    if r["rid"] in ("R1", "R2", "R3", "R5"):
        ok = r["usedLines"] >= 1 and r["maxUsed"] is not None and cap <= r["maxUsed"] <= cap + 16384
        out.append(("C1", ok, "maxUsed=%s range=[%d,%d] usedLines=%d" % (r["maxUsed"], cap, cap + 16384, r["usedLines"])))
    if r["rid"] in ("R1", "R2", "R3"):
        ok = r["inWindow"] >= 1 and r["H"] is not None and 0.5 * cap <= r["H"] <= cap + 4 * MiB
        out.append(("C2", ok, "H=%s (peakKV=%s x %d) range=[%d,%d] inWindow=%d" % (
            r["H"], r["peakKV"], h, cap // 2, cap + 4 * MiB, r["inWindow"])))
    if r["rid"] == "R4":
        C = rows * h
        ok = r["usedLines"] == 0 and r["inWindow"] >= 1 and r["H"] is not None and 0.95 * C <= r["H"] <= C + 4 * MiB
        out.append(("C3", ok, "H=%s (peakKV=%s) range=[%d,%d] usedLines=%d inWindow=%d" % (
            r["H"], r["peakKV"], int(0.95 * C), C + 4 * MiB, r["usedLines"], r["inWindow"])))
    return out


def main(argv):
    base = argv[1]
    only = argv[3] if len(argv) > 3 and argv[2] == "--one" else None
    if only and len(argv) > 7:  # known-answer use on a pre-freeze instcheck dir: --one RID cap rows h bounded
        RUNS[only] = dict(cap=int(argv[4]), rows=int(argv[5]), h=int(argv[6]), bounded=argv[7] == "true")
    results = {}
    allb = []
    for rid, cfg in RUNS.items():
        if only and rid != only:
            continue
        d = os.path.join(base, rid) if not only else base
        if not os.path.isdir(d):
            allb.append((rid, "V", False, "run dir missing"))
            continue
        r = analyse(d, rid, cfg)
        results[rid] = r
        print("READING", rid, {k: r[k] for k in sorted(r) if k != "rid"})
        for b, ok, det in bands(r, cfg):
            allb.append((rid, b, ok, det))
    for rid, b, ok, det in allb:
        print("%s %s %-3s %s" % ("PASS" if ok else "FAIL", rid, b, det))
    if only:
        return 0
    fails = [x for x in allb if not x[2]]
    H = {rid: results.get(rid, {}).get("H") for rid in ("R1", "R2", "R3")}
    if all(H.values()):
        print("RECORDED slope H(R2)/H(R1)=%.3f H(R3)/H(R1)=%.3f (knob ratios 4, 16)" % (H["R2"] / H["R1"], H["R3"] / H["R1"]))
    for rid in ("R5", "R6"):
        r = results.get(rid)
        if r:
            print("RECORDED", rid, "H=%s peakTotalInWindow=%s baseTotal=%s maxUsed=%s usedLines=%s" % (
                r["H"], r["peakTotalInWindow"], r["baseTotal"], r["maxUsed"], r["usedLines"]))
    if not fails:
        v = "B3g row 1: Confirmed - caps"
    else:
        vfail = [x for x in fails if x[1] == "V"]
        over = [x for x in fails if x[0] in ("R1", "R2", "R3") and (
            (x[1] == "C1" and results[x[0]]["maxUsed"] is not None and results[x[0]]["maxUsed"] > RUNS[x[0]]["cap"] + 16384)
            or (x[1] == "C2" and results[x[0]]["H"] is not None and results[x[0]]["H"] > 1.2 * RUNS[x[0]]["cap"]))]
        flat = all(H.values()) and H["R3"] < 2 * H["R1"]
        low = [x for x in fails if x[0] in ("R1", "R2", "R3") and x[1] == "C2" and results[x[0]]["H"] is not None
               and results[x[0]]["H"] < 0.5 * RUNS[x[0]]["cap"]]
        r4 = [x for x in fails if x[0] == "R4" and x[1] == "C3"]
        if vfail:
            v = "B3g row 8: invalid run (%s)" % ", ".join(x[0] for x in vfail)
        elif over:
            v = "B3g row 2: Refuted (above limit: %s)" % ", ".join(x[0] for x in over)
        elif flat:
            v = "B3g row 3: Refuted (flat)"
        elif low:
            v = "B3g row 4: Not confirmed (well below limit: %s)" % ", ".join(x[0] for x in low)
        elif r4:
            v = "B3g row 5: invalid run (R4)"
        else:
            v = "NOT CONFIRMED (band failed: %s)" % "; ".join("%s %s" % (x[0], x[1]) for x in fails)
    print("CLUSTER-VERDICT", v)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))

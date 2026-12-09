#!/usr/bin/env python3
"""Stage-4 o56 cluster-tier analysis (B3f/B3g as amended A4; frozen with the design).

Usage: analyze_cluster.py <out-dir> run|instcheck
<out-dir> holds one directory per session (cluster-run.sh: out/<TAG>/), each with arm directories
w2a/ w2b/ w2c/ w2d/ (base|hold|after.direct.json = measure-lib `direct` readings, warn.txt, sender.out, times.txt,
jmx-*.txt) and w1/ (put-<k>-n<n>.out, warn.txt, jmx-before.txt, jmx-after.txt, times.txt), plus hbase-site.xml and
start.txt.

Memory instrument (A4): NMT 'Internal' committed of the RegionServer (measure-lib `direct`, 1 KiB resolution), as a
per-arm delta: hold (sender start + 20 s) minus base (just before the sender starts); after = sender exit + 10 s.

Frozen bands, M = the session's limit (bytes), 1 MiB = 1048576:
  w2a (L=M, B=M-1, K=1)   : M <= d_hold <= M + 12 MiB ; d_after < 8 MiB
  w2b (L=M+1, B=M, K=1)   : d_hold < 8 MiB ; exactly 1 WARN naming (M+1, M)
  w2c (L=M, B=M-1, K=4)   : 4M <= d_hold <= 4M + 40 MiB
  w2d (key absent, L=F+1, B=F) : F <= d_hold <= F + 12 MiB ; 0 WARN
  w1 (n_under x rep, then n_over x rep, 1 MiB cells): every n_under put 'RESULT ok'; every n_over put 'RESULT fail';
     >= rep WARN lines in the W1 window, each naming max allowed M and a data length in [n_over MiB, 1.01 n_over MiB];
     receivedBytes delta over the window in [rep*n_under MiB, 1.01*rep*n_under MiB + 1 MiB]
Validity (any failure -> Not confirmed): hbase-site.xml carries the session's key (absent for 'default'); start.txt
shows MaxDirectMemorySize=1610612736 and NativeMemoryTracking=summary.
Verdict (A4 mapping): Refuted if any w2b d_hold >= M/2 or any n_over put 'RESULT ok'; otherwise Not confirmed if w2d
d_hold < F/2 (positive control did not move) or any band/validity check fails or a reading is missing (NA);
otherwise Confirmed - caps.
"""
import json
import os
import re
import sys

MIB = 1048576
SPECS = {
    "run": [("M16", 16 * MIB, 12, 20, 3), ("M64", 64 * MIB, 48, 80, 3), ("M128", 128 * MIB, 96, 160, 3),
            ("Mdef", "default", 64 * MIB, None, None)],
    "instcheck": [("IC", 32 * MIB, 24, 40, 1), ("ICD", "default", 48 * MIB, None, None)],
}
WARN = re.compile(r"\bWARN\b.*RPC data length of (\d+) received from \S+ is greater than max allowed (\d+)\.")
RES = re.compile(r"^RESULT (ok|fail) ncells=(\d+) ms=(\d+)(.*)$")
JMXL = re.compile(r"^JMX ms=\d+ receivedBytes=(\S+) requestTooBig=(\S+)")


def internal(path):
    try:
        return int(json.load(open(path))["nmt"]["Internal"]["committed"])
    except Exception:
        return None


def warns(path):
    out = []
    try:
        for ln in open(path, errors="replace"):
            m = WARN.search(ln)
            if m:
                out.append((int(m.group(1)), int(m.group(2))))
    except OSError:
        return None
    return out


def jmx(path):
    try:
        for ln in open(path):
            m = JMXL.match(ln.strip())
            if m:
                return tuple(None if v == "NA" else int(float(v)) for v in m.groups())
    except (OSError, ValueError):
        pass
    return (None, None)


def main(outdir, mode):
    fails, refute, valid = [], [], []

    def chk(name, ok, val):
        print("CHECK %-30s %-70s %s" % (name, val, "PASS" if ok else "FAIL"))
        if not ok:
            fails.append(name)

    def deltas(d):
        b, h, a = (internal(os.path.join(d, x + ".direct.json")) for x in ("base", "hold", "after"))
        dh = None if b is None or h is None else h - b
        da = None if b is None or a is None else a - b
        return dh, da

    def fm(x):
        return "NA" if x is None else "%.3f MiB" % (x / MIB)

    for tag, M, a1, a2, rep in SPECS[mode]:
        S = os.path.join(outdir, tag)
        try:
            site = open(os.path.join(S, "hbase-site.xml")).read()
            start = open(os.path.join(S, "start.txt")).read()
        except OSError as e:
            valid.append("%s missing session files: %s" % (tag, e))
            print("MISSING session %s" % tag)
            continue
        mk = re.search(r"<name>hbase.ipc.max.request.size</name><value>(\d+)</value>", site)
        ok_site = (mk is None) if M == "default" else (mk is not None and int(mk.group(1)) == M)
        ok_start = "MaxDirectMemorySize=1610612736" in start and "NativeMemoryTracking=summary" in start
        print("VALID %s site_key=%s start_flags=%s" % (tag, mk.group(1) if mk else "absent", ok_start))
        if not ok_site:
            valid.append("%s site key" % tag)
        if not ok_start:
            valid.append("%s RS flags" % tag)
        if M == "default":
            F = a1
            d = os.path.join(S, "w2d")
            dh, da = deltas(d)
            w = warns(os.path.join(d, "warn.txt"))
            print("READ %s w2d d_hold=%s d_after=%s warn=%s" % (tag, fm(dh), fm(da), w))
            chk(tag + " w2d d_hold", dh is not None and F <= dh <= F + 12 * MIB, "%s in [%d, %d]" % (dh, F, F + 12 * MIB))
            chk(tag + " w2d WARN", w == [], "%s == []" % (w,))
            if dh is None or dh < F / 2:
                valid.append("%s positive control did not move (d_hold=%s)" % (tag, dh))
            continue
        # w2a
        d = os.path.join(S, "w2a")
        dh, da = deltas(d)
        print("READ %s w2a d_hold=%s d_after=%s warn=%s" % (tag, fm(dh), fm(da), warns(os.path.join(d, "warn.txt"))))
        chk(tag + " w2a d_hold", dh is not None and M <= dh <= M + 12 * MIB, "%s in [%d, %d]" % (dh, M, M + 12 * MIB))
        chk(tag + " w2a d_after", da is not None and da < 8 * MIB, "%s < %d" % (da, 8 * MIB))
        # w2b
        d = os.path.join(S, "w2b")
        dh, da = deltas(d)
        w = warns(os.path.join(d, "warn.txt"))
        print("READ %s w2b d_hold=%s d_after=%s warn=%s" % (tag, fm(dh), fm(da), w))
        chk(tag + " w2b d_hold", dh is not None and dh < 8 * MIB, "%s < %d" % (dh, 8 * MIB))
        chk(tag + " w2b WARN", w == [(M + 1, M)], "%s == [(%d, %d)]" % (w, M + 1, M))
        if dh is not None and dh >= M / 2:
            refute.append("%s w2b over-limit frame buffered (d_hold=%d)" % (tag, dh))
        # w2c
        d = os.path.join(S, "w2c")
        dh, da = deltas(d)
        print("READ %s w2c d_hold=%s d_after=%s" % (tag, fm(dh), fm(da)))
        chk(tag + " w2c d_hold", dh is not None and 4 * M <= dh <= 4 * M + 40 * MIB,
            "%s in [%d, %d]" % (dh, 4 * M, 4 * M + 40 * MIB))
        # w1
        d = os.path.join(S, "w1")
        nu, no = a1, a2
        res = {}
        try:
            files = sorted(f for f in os.listdir(d) if f.startswith("put-") and f.endswith(".out"))
        except OSError:
            files = []
        for f in files:
            mn = re.match(r"put-(\d+)-n(\d+)\.out$", f)
            if not mn:
                continue
            r = [RES.match(l.strip()) for l in open(os.path.join(d, f), errors="replace")]
            r = [x for x in r if x]
            res[int(mn.group(1))] = (int(mn.group(2)), r[-1].group(1) if r else None, r[-1].group(4).strip()[:120] if r else "")
        print("READ %s w1 puts=%s" % (tag, sorted(res.items())))
        under = [v for v in res.values() if v[0] == nu]
        over = [v for v in res.values() if v[0] == no]
        chk(tag + " w1 n_under ok", len(under) == rep and all(v[1] == "ok" for v in under), "%s" % [v[1] for v in under])
        chk(tag + " w1 n_over fail", len(over) == rep and all(v[1] == "fail" for v in over), "%s" % [v[1] for v in over])
        if any(v[1] == "ok" for v in over):
            refute.append("%s w1 put above the limit accepted" % tag)
        w = warns(os.path.join(d, "warn.txt"))
        okw = w is not None and len(w) >= rep and all(mx == M and no * MIB <= dl <= 1.01 * no * MIB for dl, mx in w)
        chk(tag + " w1 WARN", okw, "%s (>= %d, max=%d, len in [%d, %d])" % (w, rep, M, no * MIB, int(1.01 * no * MIB)))
        rb0, t0 = jmx(os.path.join(d, "jmx-before.txt"))
        rb1, t1 = jmx(os.path.join(d, "jmx-after.txt"))
        drb = None if rb0 is None or rb1 is None else rb1 - rb0
        lo, hi = rep * nu * MIB, 1.01 * rep * nu * MIB + MIB
        print("READ %s w1 d_receivedBytes=%s d_requestTooBig=%s" % (tag, drb, None if t0 is None or t1 is None else t1 - t0))
        chk(tag + " w1 d_receivedBytes", drb is not None and lo <= drb <= hi, "%s in [%d, %d]" % (drb, lo, int(hi)))
    print("SUMMARY band_fails=%d validity_fails=%d refuting=%d" % (len(fails), len(valid), len(refute)))
    for v in valid:
        print("VALIDITY-FAIL " + v)
    for r in refute:
        print("REFUTING " + r)
    if refute:
        verdict = "Refuted"
    elif not fails and not valid:
        verdict = "Confirmed - caps"
    else:
        verdict = "Not confirmed"
    print("VERDICT cluster: " + verdict)
    return verdict


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])

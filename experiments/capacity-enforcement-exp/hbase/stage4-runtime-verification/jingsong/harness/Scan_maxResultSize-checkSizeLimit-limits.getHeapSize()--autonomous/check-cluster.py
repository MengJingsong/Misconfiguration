#!/usr/bin/env python3
"""Stage-4 harness, case Scan_maxResultSize-checkSizeLimit-limits.getHeapSize()--autonomous.
Checks the cluster-tier readings against the frozen B3f bands (A6).
usage: python3 -I check-cluster.py <cluster dir> <run-cluster.out>"""
import os
import re
import sys

D, LOG = sys.argv[1], sys.argv[2]
MiB = 1048576
H = 66000          # server heapSize of one cell, upper bound (A3)
HC_LO, HC_HI = 65569, 65800   # client-side retained bytes per cell (KeyValue copy + object), A6
F_LO, F_HI = 4 * HC_LO, 4 * HC_HI   # first response: 4 cells (A3), held by the probe
DELTA = 4 * MiB    # A6: JVM/instrument noise allowance on each total heap delta
ROW_LO, ROW_HI = 2048 * HC_LO, 2048 * HC_HI


def partial_band(m, n):
    # per scanner: first response F + loadCache#2 (1 or 2 RPCs of ~M) + the last RPC's cell block (~M)
    lo = n * (m + F_LO) - DELTA
    hi = n * (3.005 * m + F_HI + 3 * H) + DELTA
    return lo, hi


RUNS = {  # name: (M, N, heap band, RPC_CALLS band per scanner, ScanSize_max band)
    "C1": (1 * MiB, 10), "C2": (4 * MiB, 10), "C3": (16 * MiB, 10), "C4": (64 * MiB, 10),
    "C1r": (1 * MiB, 10), "C2r": (4 * MiB, 10), "C3r": (16 * MiB, 10), "C4r": (64 * MiB, 10),
    "C5": (2 * MiB, 10),
}
BANDS = {}
for k, (m, n) in RUNS.items():
    BANDS[k] = (partial_band(m, n), (2, 3), (m, m + H))
m, n, ls = 64 * MiB, 10, 4 * MiB
BANDS["C6"] = ((n * (m + F_LO) - DELTA, n * (1.005 * (m + 2 * ls) + 2 * H + F_HI) + DELTA), (17, 18), (ls, ls + H))
BANDS["C7"] = ((2 * ROW_LO - DELTA, 2 * (ROW_HI + 4 * HC_HI + MiB + H) + DELTA), (128, 130), (MiB, MiB + H))
BANDS["C8"] = ((ROW_LO - DELTA, 2 * ROW_HI + DELTA), (1, 1), (2048 * HC_LO, 2048 * H))

# run windows from the runner log
win = {}
for ln in open(LOG):
    mm = re.search(r"/ (\d+)\] RUN (\S+) (START|END)", ln)
    if mm:
        win.setdefault(mm.group(2), {})[mm.group(3)] = int(mm.group(1))
jmx = []
for ln in open(os.path.join(D, "jmx.txt")):
    p = ln.split()
    if len(p) >= 3:
        jmx.append((float(p[0]), int(float(p[1])), int(float(p[2]))))
res = []


def check(name, ok, note):
    res.append((name, ok))
    print(("PASS " if ok else "MISS ") + name + ": " + note)


delta = {}
for name in ["C1", "C2", "C3", "C4", "C5", "C6", "C7", "C8", "C1r", "C2r", "C3r", "C4r"]:
    f = os.path.join(D, name + ".probe.out")
    if not os.path.exists(f):
        check(name + " ran", False, "no probe output")
        continue
    txt = open(f).read()
    hb, rpcb, ssb = BANDS[name]
    mm = re.search(r"^H0 (\d+) H0b (\d+) H1 (\d+) DELTA (-?\d+) DELTA_B (-?\d+) PER_SCANNER (-?\d+) N (\d+)", txt, re.M)
    if not mm:
        check(name + " probe readings present", False, "no H0 line")
        continue
    d = int(mm.group(5))
    delta[name] = d
    n = int(mm.group(7))
    print("INFO %s DELTA=%d DELTA_B=%d per-scanner(DELTA_B)=%.3f MiB band [%.2f, %.2f] MiB total" % (
        name, int(mm.group(4)), d, d / n / MiB, hb[0] / MiB, hb[1] / MiB))
    check(name + " client heap delta in band", hb[0] <= d <= hb[1], "%.2f MiB" % (d / MiB))
    rpcs = [int(x) for x in re.findall(r"(?<![A-Z_])RPC_CALLS=(\d+)", txt)]
    bir = [int(x) for x in re.findall(r"(?<![A-Z_])BYTES_IN_RESULTS=(\d+)", txt)]
    check(name + " RPC_CALLS per scanner in %s" % (rpcb,), len(rpcs) == n and all(rpcb[0] <= r <= rpcb[1] for r in rpcs),
          "RPC_CALLS=%s" % sorted(set(rpcs)))
    print("INFO %s BYTES_IN_RESULTS per scanner %s" % (name, sorted(set(bir))))
    sc = re.findall(r"^SCANNER \d+ (.*)$", txt, re.M)
    print("INFO %s scanner[0] %s" % (name, sc[0] if sc else "-"))
    w = win.get(name, {})
    if "START" in w and "END" in w:
        sel = [x for x in jmx if w["START"] <= x[0] <= w["END"] + 20]
        pre = [x for x in jmx if w["START"] - 6 <= x[0] < w["START"]]
        smax = max([x[1] for x in sel] or [-1])
        print("INFO %s JMX polls=%d ScanSize_max=%d pre-run max=%s num_ops %s..%s" % (
            name, len(sel), smax, max([x[1] for x in pre] or [None]), sel[0][2] if sel else "-", sel[-1][2] if sel else "-"))
        check(name + " RS ScanSize_max in [%d, %d)" % ssb if name != "C8" else name + " RS ScanSize_max in [%d, %d]" % ssb,
              ssb[0] <= smax <= ssb[1] if name == "C8" else ssb[0] <= smax < ssb[1], "ScanSize_max=%d" % smax)
    else:
        check(name + " run window", False, str(w))
    for h in ("base", "held"):
        hf = os.path.join(D, "%s.hist-%s.txt" % (name, h))
        if os.path.exists(hf):
            t = re.search(r"^Total\s+(\d+)\s+(\d+)", open(hf).read(), re.M)
            b = re.search(r"^\s*\d+:\s+(\d+)\s+(\d+)\s+\[B\s*$", open(hf).read(), re.M)
            print("INFO %s hist-%s Total=%s [B=%s" % (name, h, t.group(2) if t else "?", b.group(2) if b else "?"))
for base in ("", "r"):
    seq = ["C1" + base, "C2" + base, "C3" + base, "C4" + base]
    if all(s in delta for s in seq):
        ds = [delta[s] for s in seq]
        check("increasing ΔH %s" % seq, ds[0] < ds[1] < ds[2] < ds[3], str(ds))
        check("ΔH(C4)/ΔH(C1) >= 16 %s" % base, ds[0] > 0 and ds[3] / ds[0] >= 16, "%.1f" % (ds[3] / ds[0] if ds[0] > 0 else -1))
print("SUMMARY %d checks, %d miss: %s" % (len(res), sum(1 for _, ok in res if not ok),
                                         [n for n, ok in res if not ok]))

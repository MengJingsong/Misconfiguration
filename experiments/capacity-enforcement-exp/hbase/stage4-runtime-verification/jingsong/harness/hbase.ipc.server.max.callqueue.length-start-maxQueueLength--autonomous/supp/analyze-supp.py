#!/usr/bin/env python3
"""SUPPLEMENTARY analysis (written 2026-12-08 AFTER the frozen readings; recorded only; the frozen analyze.py is kept and
its output stands). Applies the FROZEN band formulas of amendments A3/A5 (analyze.py, imported unchanged) to the
memory that the frames actually occupy: unit = heap Total + Netty direct pool chunk bytes (heldAllB from the
supplementary probe, lines O45S-); cluster = d[B + d(NMT Internal) (the RS's Netty direct buffers), both already
recorded by the frozen cluster run.
Usage: analyze-supp.py unit <unit-supp-dir> | cluster <cluster-out-dir>"""
import os, sys, tempfile, shutil, re
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import analyze as A

def unit(d):
    tmp = tempfile.mkdtemp()
    try:
        for r in (1, 2, 3):
            p = os.path.join(d, "rep%d" % r, "lines.txt")
            if not os.path.exists(p):
                continue
            os.makedirs(os.path.join(tmp, "rep%d" % r))
            out = []
            for line in open(p):
                if not line.startswith("O45S-"):
                    continue
                line = "O45-" + line[5:]
                m = re.search(r" heldAllB=(\S+)", line)
                if line.startswith("O45-HOLD") and m:
                    line = re.sub(r" heldTotalB=\S+", " heldTotalB=" + m.group(1), line)
                out.append(line)
            open(os.path.join(tmp, "rep%d" % r, "lines.txt"), "w").write("".join(out))
        return A.analyze_unit(tmp)
    finally:
        shutil.rmtree(tmp)

def cluster(d):
    tmp = tempfile.mkdtemp()
    try:
        for arm in os.listdir(d):
            src = os.path.join(d, arm)
            if not os.path.isdir(src):
                continue
            dst = os.path.join(tmp, arm)
            shutil.copytree(src, dst)
            mp = os.path.join(dst, "mem.txt")
            if os.path.exists(mp):
                out = []
                for line in open(mp):
                    k = A.kv(line)
                    b, n = A.num(k, "bytesB"), A.num(k, "nmtInternalKB")
                    if line.startswith("MEM ") and b is not None and n is not None:
                        line = re.sub(r" bytesB=\S+", " bytesB=%d" % (b + n * 1024), line)
                    out.append(line)
                open(mp, "w").write("".join(out))
        return A.analyze_cluster(tmp)
    finally:
        shutil.rmtree(tmp)

if __name__ == "__main__":
    R, v = (unit if sys.argv[1] == "unit" else cluster)(sys.argv[2])
    for l in R.lines:
        print(l)
    print(v.replace("VERDICT", "SUPPLEMENTARY VERDICT"))

#!/usr/bin/env python3
"""Self-check for order 41 (run with python3 -I selfcheck.py <run1-dir>).
Re-parses the RAW files (surefire output of both reps; the reducer containers' stderr/syslog; the backup-file
listings; the class-histogram lines), not the driver's summary lines, against the frozen rows B2f/B2g (A4, A5) and
B3f/B3g (A9). Prints PASS/FAIL per check and the derived numbers."""
import glob, os, re, sys

RUN = sys.argv[1] if len(sys.argv) > 1 else "run1"
res = []
def chk(name, ok, detail=""):
    res.append(ok); print(("PASS " if ok else "FAIL ") + name + ("  [" + detail + "]" if detail else ""))

# ---------------- unit ----------------
def bscap(path):
    rows = {}
    for line in open(path, errors="replace"):
        if not line.startswith("BSCAP,") or line.startswith("BSCAP,instr"):
            continue
        parts = line.strip().split(",")
        d = {}
        for p in parts[2:]:
            if "=" in p:
                k, v = p.split("=", 1); d[k] = v
        rows[parts[1]] = d
    return rows

B2F = {  # label: (O3, disk, O1 after reset, O2, O4 .out bytes incl. 6-byte trailer or 0)
    "K1-0-W1": (0, 50000, 0, 0, 50400006),
    "K1-65536-W1": (64, 49936, 64530, 65536, 50335494),
    "K1-1048576-W1": (1040, 48960, 1048338, 1048576, 49351686),
    "K1-4194304-W1": (4160, 45840, 4193352, 4194304, 46206726),
    "K1-8388608-W1": (8321, 41679, 8387730, 8390512, 42012438),
    "K1-16777216-W1": (16643, 33357, 16776450, 16781024, 33623862),
    "K1-67108864-W1": (50000, 0, 50400882, 51380224, 0),
    "K1-8388608-W2": (15, 65, 7340381, 15728402, 34603295),
}
instr_re = re.compile(r"BSCAP,instr,java=([^,]+),maxMemory=(\d+),gc=([^,]*),args=(.*)")
reps = {}
for rep in (1, 2):
    out = glob.glob(os.path.join(RUN, "unit", "rep%d" % rep, "*TestBackupStoreCap-output.txt"))
    txt = glob.glob(os.path.join(RUN, "unit", "rep%d" % rep, "*TestBackupStoreCap.txt"))
    chk("unit rep%d raw output present" % rep, bool(out) and bool(txt))
    if not out:
        continue
    reps[rep] = bscap(out[0])
    t = open(txt[0]).read()
    chk("unit rep%d surefire 12 run, 0 failures, 0 errors" % rep,
        "Tests run: 12, Failures: 0, Errors: 0" in t)
    ins = [m.groups() for m in instr_re.finditer(open(out[0]).read())]
    chk("unit rep%d JVM is JDK 8, -Xmx512m, ParallelGC" % rep,
        all(i[0].startswith("1.8") and "-Xmx512m" in i[3] and "PS MarkSweep" in i[2] for i in ins) and len(ins) == 11,
        "maxMemory=%s, %d instr lines" % (ins[0][1] if ins else "?", len(ins)))
    o5 = re.findall(r"Created a new BackupStore with a memory of (\d+)|(Created file: output/backup_0_0\.out)",
                    open(out[0]).read())
    # pair each store with whether a 'Created file' line follows before the next store
    stores = []
    for mem, cf in o5:
        if mem:
            stores.append([int(mem), False])
        elif stores:
            stores[-1][1] = True
    rows = reps[rep]
    for lab, (o3, disk, o1, o2, o4) in B2F.items():
        d = rows.get(lab)
        if not d:
            chk("unit rep%d %s present" % (rep, lab), False); continue
        ms = int(d["maxSize"])
        ok = (abs(int(d["O3iter"]) - o3) <= 1 and abs(int(d["diskRecs"]) - disk) <= 1
              and abs(int(d["O1reset"]) - o1) <= 1026 and abs(int(d["O4out"]) - o4) <= 1026
              and abs(int(d["O2"]) - o2) <= 1048587)  # A4: equal, or within one block array
        chk("unit rep%d %s matches B2f (A4 slack)" % (rep, lab), ok,
            "O3=%s disk=%s O1=%s O2=%s O4=%s" % (d["O3iter"], d["diskRecs"], d["O1reset"], d["O2"], d["O4out"]))
        chk("unit rep%d %s count=N, value order intact" % (rep, lab),
            d["count"] == d["N"] and d["lenMismatch"] == "0", "count=%s N=%s" % (d["count"], d["N"]))
        if lab.endswith("W1") and 0 < ms < 50400000:
            chk("unit rep%d %s O2 <= maxSize + 4 KB" % (rep, lab), int(d["O2"]) <= ms + 4096,
                "O2-maxSize=%d" % (int(d["O2"]) - ms))
        if 0 <= ms < 50400000 or lab.endswith("W2"):
            spilled = any(s[0] == ms and s[1] for s in stores)
            chk("unit rep%d %s disallow evidence: spill file and 'Created file'" % (rep, lab),
                int(d["O4out"]) > 0 and spilled)
    d = rows.get("K1-67108864-W1", {})
    chk("unit rep%d 64 MiB control: all in memory, no spill" % rep,
        d.get("O4files") == "0" and d.get("O3iter") == "50000" and not any(s[0] == 67108864 and s[1] for s in stores))
    w2 = rows.get("K1-8388608-W2", {})
    r = int(w2.get("O2", 0)) / 8388608
    chk("unit rep%d W2 O2/maxSize in [1.85, 1.90] (path (a))" % rep, 1.85 <= r <= 1.90, "%.5f" % r)
    k = {p: rows.get("K2-%s-W1" % p, {}) for p in ("0.00", "0.01", "0.02")}
    chk("unit rep%d K2 p=0.0: O3=0, O2=0" % rep, k["0.00"].get("O3iter") == "0" and k["0.00"].get("O2") == "0")
    for p, lo, hi in (("0.01", 4563402, 5368709), ("0.02", 9126805, 10737418)):
        d = k[p]; ms = int(d.get("maxSize", -1))
        chk("unit rep%d K2 p=%s maxSize == (int)(maxMemory*p) (float) and in A4 range" % (rep, p),
            ms == int(d.get("expFloat", -2)) and lo <= ms <= hi and any(s[0] == ms for s in stores),
            "maxSize=%d expFloat=%s expDouble=%s" % (ms, d.get("expFloat"), d.get("expDouble")))
        f = ms // 1048576
        chk("unit rep%d K2 p=%s O3 in [1040*floor, 1040*(floor+1)], O2 <= maxSize+4KB" % (rep, p),
            1040 * f <= int(d["O3iter"]) <= 1040 * (f + 1) and int(d["O2"]) <= ms + 4096,
            "O3=%s floor=%d O2-maxSize=%d" % (d["O3iter"], f, int(d["O2"]) - ms))
    r3 = int(k["0.02"]["O3iter"]) / int(k["0.01"]["O3iter"]); r2 = int(k["0.02"]["O2"]) / int(k["0.01"]["O2"])
    chk("unit rep%d K2 0.02/0.01 ratios in [1.9, 2.1]" % rep, 1.9 <= r3 <= 2.1 and 1.9 <= r2 <= 2.1,
        "O3 %.4f, O2 %.4f" % (r3, r2))
    k3 = [l for l in open(out[0]) if l.startswith("BSCAP,K3")]
    chk("unit rep%d K3 IOException for 1.5 and -0.1" % rep, len(k3) == 2 and all("IOException" in l for l in k3))
if 1 in reps and 2 in reps:
    same = all({x: reps[1][l].get(x) for x in ("O1reset", "O2", "O3iter", "diskRecs", "O4out", "maxSize")} ==
               {x: reps[2][l].get(x) for x in ("O1reset", "O2", "O3iter", "diskRecs", "O4out", "maxSize")}
               for l in reps[1])
    chk("unit rep 2 equals rep 1 in O1-O4 and maxSize", same)

# ---------------- cluster ----------------
CL = os.path.join(RUN, "cluster")
def reducer(label):
    for st in glob.glob(os.path.join(CL, label + ".containers", "*", "stderr")):
        t = open(st, errors="replace").read()
        if "MRC RESULT" in t:
            d = os.path.dirname(st)
            sl = open(os.path.join(d, "syslog"), errors="replace").read() if os.path.exists(os.path.join(d, "syslog")) else ""
            return t, sl, d
    return None, None, None

C = {}
for label in ("A000", "A005", "A010", "A020", "B", "N", "A010r", "A020r", "C"):
    t, sl, d = reducer(label)
    if t is None:
        chk("cluster %s reducer stderr with MRC RESULT present" % label, False); continue
    m = re.search(r"MRC RESULT mode=(\w+) n=(\d+) m=(\d+) valueBytes=(\d+) P0=(\d+) P1=(\d+) P2=(\d+)", t)
    P0, P1 = int(m.group(5)), int(m.group(6))
    mx = re.search(r"maxMemory=(\d+)", t)
    Ms = re.findall(r"Created a new BackupStore with a memory of (\d+)", sl)
    created = len(re.findall(r"Created file: output/backup_0_0\.out", sl))
    bk = None
    p = os.path.join(CL, label + ".backup-after.txt")
    if os.path.exists(p):
        for line in open(p):
            f = line.split()
            if len(f) >= 9 and re.search(r"/backup_0_0\.out$", f[-1]):
                bk = int(f[4])
    hb = None
    p = os.path.join(CL, label + ".histo-B.txt")
    if os.path.exists(p) and open(p).read().strip():
        hb = int(open(p).read().split()[2])
    C[label] = dict(mode=m.group(1), n=int(m.group(2)), m=int(m.group(3)), dH=P1 - P0,
                    M=int(Ms[0]) if Ms else None, nM=len(Ms), created=created, bk=bk, hb=hb,
                    maxMemory=int(mx.group(1)) if mx else None)
    print("INFO %-6s %s" % (label, C[label]))

def a_ok(lab):
    c = C.get(lab)
    if not c: return False
    M = c["M"]
    if M is None: return False
    dh_ok = abs(c["dH"] - M) <= 5000000 if M > 0 else abs(c["dH"]) < 5000000
    bk_ok = c["bk"] is not None and (abs(c["bk"] - (404800006 - M)) <= (2097152 if M > 0 else 1012))
    ok = dh_ok and bk_ok and c["created"] >= 1 and c["n"] == c["m"] == 400000
    chk("cluster %s row 1: R1 present, |dH-M|<=5MB, backup within tolerance, 'Created file', m==n" % lab, ok,
        "M=%d dH=%d dH-M=%d backup=%s expected=%d created=%d n=%d m=%d" %
        (M, c["dH"], c["dH"] - M, c["bk"], 404800006 - M, c["created"], c["n"], c["m"]))
    return ok
for lab in ("A000", "A005", "A010", "A020", "A010r", "A020r"):
    a_ok(lab)
for a, b in (("A020", "A010"), ("A020r", "A010r")):
    if a in C and b in C:
        r = C[a]["dH"] / C[b]["dH"]
        chk("cluster dH(%s)/dH(%s) in [1.9, 2.1]" % (a, b), 1.9 <= r <= 2.1, "%.4f" % r)
if "A020" in C and "A005" in C:
    diff = C["A020"]["dH"] - C["A005"]["dH"]
    chk("cluster dH not the same across A (dH(0.20)-dH(0.05) >= 10 MB; refute row excluded)", diff >= 10000000, "%d" % diff)
if "A000" in C and C["A000"]["hb"]:
    for lab in ("A005", "A010", "A020", "B", "A010r", "A020r"):
        if lab in C and C[lab]["hb"] and C[lab]["M"]:
            dd = C[lab]["hb"] - C["A000"]["hb"]
            chk("cluster [B relation %s: histo[B - A000's within M +- 5 MB (supporting)" % lab,
                abs(dd - C[lab]["M"]) <= 5000000, "diff=%d M=%d" % (dd, C[lab]["M"]))
if "N" in C:
    c = C["N"]
    chk("cluster N control: |dH|<5MB, no BackupStore line", abs(c["dH"]) < 5000000 and c["nM"] == 0,
        "dH=%d R1 lines=%d" % (c["dH"], c["nM"]))
if "B" in C:
    c = C["B"]
    chk("cluster B: M == 67,108,864 and |dH - 64 MiB| <= 5 MB",
        c["M"] == 67108864 and abs(c["dH"] - 67108864) <= 5000000, "M=%s dH=%d" % (c["M"], c["dH"]))
if "C" in C:
    c = C["C"]
    r = c["dH"] / c["M"] if c["M"] else 0
    chk("cluster C: 1.8 <= dH/M <= 2.05, n == m == 600", 1.8 <= r <= 2.05 and c["n"] == c["m"] == 600,
        "M=%s dH=%d ratio=%.4f n=%d m=%d backup=%s" % (c["M"], c["dH"], r, c["n"], c["m"], c["bk"]))
print("SUMMARY %d PASS, %d FAIL" % (res.count(True), res.count(False)))

"""Order 44 self-check (written after the freeze): re-parse the raw files of run1/ against the frozen A5/A9 rows.
Usage: python3 -I selfcheck.py <run1 dir>"""
import os, re, sys, glob, gzip
def op(f):
    if not os.path.exists(f) and os.path.exists(f + ".gz"):
        f = f + ".gz"
    return gzip.open(f, "rt", errors="replace") if f.endswith(".gz") else open(f, errors="replace")
D = sys.argv[1]
res = []
def chk(name, ok, note=""):
    res.append(("PASS" if ok else "FAIL", name, note))

# ---- unit: raw surefire output, both reps ----
exp1 = {"1": (1048576, 109, 1046400, 291, 109), "2": (2097152, 218, 2092800, 182, 218),
        "4": (4194304, 400, 3840000, 0, -1), "10u": (10485760, 400, 3840000, 0, -1)}
exp2 = {"1": (1048576, 43690, 1048560), "4": (4194304, 60000, 1440000)}
for rep in (1, 2):
    f = os.path.join(D, "unit", "rep%d" % rep, "org.apache.hadoop.mapred.TestIndexCacheCap-output.txt")
    txt = open(f).read()
    rep_txt = open(os.path.join(D, "unit", "rep%d" % rep, "org.apache.hadoop.mapred.TestIndexCacheCap.txt")).read()
    chk("rep%d surefire 3/0/0" % rep, "Tests run: 3, Failures: 0, Errors: 0" in rep_txt)
    chk("rep%d instr -Xmx2048m ParallelGC" % rep, "-Xmx2048m" in txt and "PS MarkSweep" in txt)
    for line in txt.splitlines():
        if not line.startswith("IXCAP,part"):
            continue
        kv = dict(p.split("=", 1) for p in line.split(",") if "=" in p)
        part = line.split(",")[1]
        if part == "part1":
            a, e, u, ev, fe = exp1[kv["L"]]
            ok = (int(kv["allowed"]) == a and int(kv["entries"]) == e and int(kv["queue"]) == e and int(kv["used"]) == u
                  and int(kv["maxUsed"]) == u and kv["overAfterCall"] == "0" and kv["consistent"] == "true"
                  and kv["queueMismatchCalls"] == "0" and int(kv["histIndexInfo"]) == e and int(kv["histSpillRecord"]) == e
                  and int(kv["evictCalls"]) == ev and int(kv["firstEvictCall"]) == fe and kv["fifoLastEntries"] == "true"
                  and kv["badRecords"] == "0")
            chk("rep%d part1 L=%s" % (rep, kv["L"]), ok, "entries %s used %s evictCalls %s" % (kv["entries"], kv["used"], kv["evictCalls"]))
        elif part == "part2":
            a, e, u = exp2[kv["L"]]
            ok = (int(kv["allowed"]) == a and int(kv["entries"]) == e and int(kv["queue"]) == e and int(kv["used"]) == u
                  and int(kv["maxUsed"]) == u and kv["overAfterCall"] == "0" and kv["consistent"] == "true"
                  and int(kv["histIndexInfo"]) == e and int(kv["histSpillRecord"]) == e and kv["badRecords"] == "0")
            chk("rep%d part2 counts L=%s" % (rep, kv["L"]), ok, "entries %s used %s" % (kv["entries"], kv["used"]))
            hpe = int(kv["heapDelta"]) / int(kv["entries"])
            chk("rep%d part2 heapPerEntry in [324,424] L=%s (secondary)" % (rep, kv["L"]), 324 <= hpe <= 424, "%.1f" % hpe)
        elif part == "part3":
            L = kv["L"]
            if L in ("0", "4096"):
                ok = kv["allowed"] == "0" and kv["entries"] == "0" and line.endswith("OK,recordOk=true")
            else:
                ok = kv["allowed"] == "-2147483648" and ",EXC,java.util.NoSuchElementException," in line
            chk("rep%d part3 L=%s call=%s" % (rep, L, kv["call"]), ok)

# ---- cluster: raw histograms, NM logs, client logs, samples ----
C = os.path.join(D, "cluster")
exp = {"L1": (1048576, 109, "gt", 189), "L2": (2097152, 218, "gt", 298), "L4": (4194304, 400, "eq", 400),
       "L10u": (10485760, 400, "eq", 400), "PJ": (4194304, 400, "eq", 400), "SJ": (None, 436, "eq", 516)}
def hcount(f, cls):
    for l in op(f):
        p = l.split()
        if len(p) >= 4 and p[3] == cls:
            return int(p[1])
    return 0
for lab, (mem, cnt, mode, smax) in exp.items():
    h = os.path.join(C, lab + ".histo-after.txt")
    ii = hcount(h, "org.apache.hadoop.mapred.IndexCache$IndexInformation")
    sr = hcount(h, "org.apache.hadoop.mapred.SpillRecord")
    chk("%s after-job IndexInformation = SpillRecord = %d" % (lab, cnt), ii == cnt and sr == cnt, "%d / %d" % (ii, sr))
    cl = open(os.path.join(C, lab + ".client.log")).read()
    app = re.search(r"application_(\d+_\d+)", cl).group(1)
    ok = ("completed successfully" in cl and re.search(r"Shuffled Maps =160000", cl) is not None
          and re.search(r"Failed Shuffles=0", cl) is not None)
    chk("%s job SUCCEEDED, 160000 shuffled, 0 failed" % lab, ok, app)
    seg = "PJ" if lab == "SJ" else lab
    nmlogs = glob.glob(os.path.join(D, "daemons", "nm-%s.log*" % seg))
    miss = []; created = []
    for nf in nmlogs:
        for l in op(nf):
            if "IndexCache MISS: MapId attempt_%s_m_" % app in l:
                miss.append(l.split()[-3])
            if "IndexCache created with max memory" in l:
                created.append(int(l.split()[-1]))
    if mem is not None:
        chk("%s NM log max memory = %d" % (lab, mem), created == [mem], str(created))
    n, dn = len(miss), len(set(miss))
    chk("%s O-MISS %s 400, distinct 400" % (lab, ">" if mode == "gt" else "="),
        dn == 400 and (n > 400 if mode == "gt" else n == 400), "lines %d distinct %d (from %s)" % (n, dn, [os.path.basename(x) for x in nmlogs]))
    samp = [int(l.split()[1]) for l in open(os.path.join(C, lab + ".samples.txt")) if "IndexInformation" in l]
    chk("%s samples max IndexInformation <= %d" % (lab, smax), (max(samp) if samp else 0) <= smax,
        "n=%d max=%s" % (len(samp), max(samp) if samp else None))
for s, name, note in res:
    print("%s  %s  %s" % (s, name, note))
print("TOTAL PASS %d FAIL %d" % (sum(r[0] == "PASS" for r in res), sum(r[0] == "FAIL" for r in res)))

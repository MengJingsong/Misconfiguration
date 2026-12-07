#!/usr/bin/env python3
"""Self-check for order 40: re-derives every B2f / B3f comparison (amended tolerances) from the copied raw files.
Usage: python3 -I selfcheck.py <run1 dir>   (expects run1/unit/... and run1/cluster/<arm>/...)"""
import sys, os, re, json, gzip, glob

RUN = sys.argv[1]
fails = 0
def chk(name, ok, detail=""):
    global fails
    if not ok: fails += 1
    print(("OK   " if ok else "FAIL ") + name + (" :: " + str(detail) if detail != "" else ""))

# ---------- unit ----------
res = {}
for line in open(os.path.join(RUN, "unit/results.txt")):
    m = re.match(r"RESULT (\S+) (.*)", line.strip())
    if m: res[m.group(1)] = m.group(2)
def kv(s, k):
    m = re.search(k + r"=(\[[^\]]*\]|\S+)", s); return m.group(1) if m else None
def msg(s, k):
    m = re.search(k + r"=(.*)$", s); return m.group(1) if m else ""
exp = {"T1": (40, 40, 40, 41, "file system snapshot limit is 40", [4*(i+1) for i in range(10)] + [40]*10, 2000),
       "T2": (80, 0, 80, -1, None, [4*(i+1) for i in range(20)], 4000),
       "T3": (32, 48, 32, 33, "per directory snapshot limit is 8", [4*(i+1) for i in range(8)] + [32]*12, 1600)}
for t, (ok, fl, mx, ffa, mtxt, pr, fd) in exp.items():
    s = res.get(t, "")
    chk(f"unit {t} present", bool(s))
    if not s: continue
    got = (int(kv(s, "ok")), int(kv(s, "failed")), int(kv(s, "maxNumSnapshots")), int(kv(s, "firstFailAttempt")),
           json.loads(kv(s, "perRound")), int(kv(s, "fileDiffs")))
    chk(f"unit {t} ok/failed/max/firstFail", got[:4] == (ok, fl, mx, ffa), got[:4])
    chk(f"unit {t} perRound", got[4] == pr, got[4])
    chk(f"unit {t} fileDiffs", got[5] == fd, got[5])
    fm = msg(s, "firstMsg")
    chk(f"unit {t} first message", (mtxt in fm) if mtxt else fm == "null", fm)
s = res.get("T4-before", "")
chk("unit T4-before as T1", bool(s) and kv(s, "ok") == "40" and kv(s, "maxNumSnapshots") == "40" and kv(s, "fileDiffs") == "2000", s[:90])
s = res.get("T4-after", "")
chk("unit T4-after numSnapshots=40 (>20)", kv(s, "numSnapshots") == "40", kv(s, "numSnapshots"))
chk("unit T4-after fileDiffs=2000", kv(s, "fileDiffs") == "2000", kv(s, "fileDiffs"))
chk("unit T4-after create refused, limit 20", "there are already 40 snapshot(s) and the file system snapshot limit is 20" in msg(s, "createMsg"), msg(s, "createMsg"))
fs20 = [l for l in open(os.path.join(RUN, "unit/replay-fs20.txt"))]
d5 = [l for l in open(os.path.join(RUN, "unit/replay-dir5.txt"))]
ns = sorted(int(re.search(r"already (\d+) snapshot", l).group(1)) for l in fs20)
chk("unit T4 replay fs-20 lines N=20..39", ns == list(range(20, 40)), ns)
nd = sorted(int(re.search(r"already (\d+) snapshot", l).group(1)) for l in d5)
chk("unit T4 replay dir-5 lines N=5..9 x4", nd == sorted(list(range(5, 10)) * 4), nd)

# ---------- cluster ----------
CL = ["namenode.snapshot.Snapshot", "namenode.snapshot.Snapshot$Root", "namenode.snapshot.FileDiff",
      "namenode.snapshot.DirectoryWithSnapshotFeature$DirectoryDiff", "namenode.INodeFileAttributes$SnapshotCopy"]
def hist(path):
    inst, byt, total = {}, {}, None
    op = gzip.open if path.endswith(".gz") else open
    for line in op(path, "rt"):
        p = line.split()
        if len(p) >= 4 and p[0].endswith(":"):
            for c in CL:
                if p[3] == "org.apache.hadoop.hdfs.server." + c: inst[c] = int(p[1]); byt[c] = int(p[2])
        elif p and p[0] == "Total": total = int(p[2])
    return inst, byt, total
def jmx(path, key):
    d = json.load(open(path))
    return d["beans"][0][key]
def samples(arm):
    d = os.path.join(RUN, "cluster", arm)
    out = {}
    for r in [-1] + list(range(9, 200, 10)) + (["E"] if arm == "A" else []):
        hp = os.path.join(d, "hist", f"r{r}.txt.gz")
        if not os.path.exists(hp): continue
        inst, byt, total = hist(hp)
        out[r] = dict(inst=inst, bsnap=sum(byt.values()), H=total,
                      snaps=jmx(os.path.join(d, "jmx", f"r{r}-fsn.json"), "Snapshots"),
                      lwt=jmx(os.path.join(d, "jmx", f"r{r}-fsn.json"), "LastWrittenTransactionId"),
                      ops=jmx(os.path.join(d, "jmx", f"r{r}-act.json"), "CreateSnapshotOps"))
    return out
def creates(arm):
    rows = []
    for line in open(os.path.join(RUN, "cluster", arm, "creates.tsv")):
        p = line.rstrip("\n").split("\t"); rows.append((int(p[0]), int(p[1]), p[2], p[3] if len(p) > 3 else ""))
    return rows
MiB = 1 << 20
S = {a: samples(a) for a in "ABCD" if os.path.isdir(os.path.join(RUN, "cluster", a))}
cfg = {"A": (1000, 1000, 100, "file system snapshot limit is 1000"), "B": (200, 200, 20, "file system snapshot limit is 200"),
       "C": (2000, 2000, 200, None), "D": (1000, 1000, 100, "per directory snapshot limit is 100")}
for a, (nsnap, n403start, okrounds, m403) in cfg.items():
    if a not in S: chk(f"cluster {a} present", False); continue
    s = S[a]; end = s.get(199)
    chk(f"cluster {a} all 21 samples", all(r in s for r in [-1] + list(range(9, 200, 10))), sorted(k for k in s if k != "E"))
    cr = creates(a)
    chk(f"cluster {a} 2000 create attempts", len(cr) == 2000, len(cr))
    ok_ = [c for c in cr if c[0] < okrounds]; bad = [c for c in cr if c[0] >= okrounds]
    chk(f"cluster {a} rounds 0-{okrounds-1}: all 200", all(c[2] == "200" for c in ok_), sum(c[2] != "200" for c in ok_))
    if m403:
        chk(f"cluster {a} rounds {okrounds}-199: all 403 with '{m403}'", len(bad) == 2000 - 10*okrounds and all(c[2] == "403" and m403 in c[3] for c in bad),
            f"{sum(c[2]=='403' for c in bad)} x 403 of {len(bad)}; with msg {sum(m403 in c[3] for c in bad)}")
    chk(f"cluster {a} Snapshots at end = {nsnap}", end and end["snaps"] == nsnap, end and end["snaps"])
    chk(f"cluster {a} Snapshot/Root instances = {nsnap}", end and end["inst"].get(CL[0]) == nsnap and end["inst"].get(CL[1]) == nsnap,
        end and (end["inst"].get(CL[0]), end["inst"].get(CL[1])))
    fd = end and end["inst"].get(CL[2], 0)
    chk(f"cluster {a} FileDiff = {nsnap*1000} +-1%", end and abs(fd - nsnap*1000) <= 0.01*nsnap*1000, fd)
    chk(f"cluster {a} CreateSnapshotOps = 10(r+1) at every sample", all(v["ops"] == 10*(r+1) for r, v in s.items() if r not in (-1, "E")) and s[-1]["ops"] == 0,
        [(r, v["ops"]) for r, v in s.items() if r != "E" and (r == -1 and v["ops"] != 0 or r != -1 and v["ops"] != 10*(r+1))])
    if a != "C":
        cap = okrounds - 1   # last round with successful creates
        capr = max(r for r in s if r != "E" and r != -1 and r <= cap) if cap >= 9 else None
        later = [r for r in s if r not in ("E", -1) and r > capr]
        chk(f"cluster {a} Snapshots = {nsnap} at every sample from round {capr}", all(s[r]["snaps"] == nsnap for r in [capr] + later))
        if a in "AB" or a == "D":
            lw = [s[r]["lwt"] for r in [capr] + later]
            chk(f"cluster {a} LastWrittenTransactionId rises after the limit", all(y > x for x, y in zip(lw, lw[1:])), lw[:3])
            b0 = s[capr]["bsnap"]; dev = max(abs(s[r]["bsnap"] - b0) / b0 for r in later)
            chk(f"cluster {a} B_snap flat from round {capr} (<=2%)", dev <= 0.02, f"max dev {dev*100:.3f}% (B_snap({capr}) = {b0})")
            same = all(all(s[r]["inst"].get(c) == s[capr]["inst"].get(c) for c in CL[:3]) for r in later)
            chk(f"cluster {a} Snapshot/Root/FileDiff instances equal from round {capr}", same)
            h0 = s[capr]["H"]; hd = max(abs(s[r]["H"] - h0) for r in later)
            chk(f"cluster {a} H flat from round {capr} (<=5 MiB)", hd <= 5*MiB, f"max |dH| {hd/MiB:.2f} MiB (H({capr}) = {h0/MiB:.2f} MiB)")
c = S.get("C", {})
if c:
    seq = [c[r]["bsnap"] for r in range(9, 200, 10)]
    chk("cluster C B_snap rises at every sample", all(y > x for x, y in zip(seq, seq[1:])))
    chk("cluster C B_snap(199)/B_snap(99) in [1.6,2.4]", 1.6 <= c[199]["bsnap"]/c[99]["bsnap"] <= 2.4, f"{c[199]['bsnap']/c[99]['bsnap']:.3f}")
if all(k in S for k in "ABCD"):
    bA = S["A"][199]["bsnap"]
    for k, lo, hi in (("B", 0.16, 0.24), ("C", 1.6, 2.4), ("D", 0.8, 1.2)):
        q = S[k][199]["bsnap"]/bA; chk(f"cluster B_snap({k})/B_snap(A) in [{lo},{hi}]", lo <= q <= hi, f"{q:.4f}")
    fs = {}
    for k in "ABCD":
        p = os.path.join(RUN, "cluster", k, "fsimage.txt")
        if os.path.exists(p): fs[k] = int(open(p).read().split()[-1])
    if len(fs) == 4:
        chk("cluster fsimage size(B) < size(A) < size(C)", fs["B"] < fs["A"] < fs["C"], fs)
        q = (fs["C"] - fs["A"]) / ((fs["A"] - fs["B"]) * 1000 / 800)
        chk("cluster fsimage relation in [0.75,1.25]", 0.75 <= q <= 1.25, f"{q:.4f}")
        q = fs["D"] / fs["A"]; chk("cluster fsimage size(D)/size(A) in [0.8,1.2]", 0.8 <= q <= 1.2, f"{q:.4f}")
    for k in "ABCD":
        print(f"INFO {k}: " + ", ".join(f"r{r}: snaps={v['snaps']} FileDiff={v['inst'].get(CL[2],0)} Bsnap={v['bsnap']/MiB:.2f}MiB H={v['H']/MiB:.2f}MiB"
                                    for r, v in S[k].items() if r in (-1, 9, 19, 99, 109, 199, "E")))
# E
e = S.get("A", {}).get("E")
if e:
    chk("cluster E Snapshots = 1000 after restart", e["snaps"] == 1000, e["snaps"])
    chk("cluster E Snapshot instances = 1000", e["inst"].get(CL[0]) == 1000, e["inst"].get(CL[0]))
    rp = open(os.path.join(RUN, "cluster/A/E-replay.txt")).read()
    chk("cluster E replay ERROR lines 0 and 0", re.findall(r"lines: (\d+)", rp) == ["0", "0"], rp.strip())
    ec = open(os.path.join(RUN, "cluster/A/E-create.tsv")).read().split("\t")
    chk("cluster E create 403 'already 1000 ... limit is 500'", ec[2] == "403" and "there are already 1000 snapshot(s) and the file system snapshot limit is 500" in ec[3], ec[2:4])
else:
    chk("cluster E sample present", False)
print(f"SUMMARY: {fails} FAIL")

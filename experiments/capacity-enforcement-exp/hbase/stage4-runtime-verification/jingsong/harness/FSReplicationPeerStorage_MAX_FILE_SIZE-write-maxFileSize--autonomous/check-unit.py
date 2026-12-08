#!/usr/bin/env python3
"""Stage-4 order 17: apply the frozen unit criteria (A5) to the unit-tier rows.
Usage: check-unit.py <unit-dir>   (reads rows-TestRotateFileCap.txt, rows-TestFSPeerStorageCap.txt, mvn-*.log)
Prints one PASS/MISS/REF line per criterion item, then a SUMMARY and the A5 verdict row."""
import re, sys, os

U = sys.argv[1]
res = []  # (criterion, ok, text)
ref = []


def item(crit, ok, text):
    res.append((crit, ok, text))


O = {1024: 10, 1048576: 11, 16777216: 12}
MiB = 1 << 20

# ---- U0 surefire counts
for cls in ("TestRotateFileCap", "TestFSPeerStorageCap"):
    log = open(os.path.join(U, "mvn-%s.log" % cls), errors="replace").read()
    m = re.findall(r"Tests run: (\d+), Failures: (\d+), Errors: (\d+), Skipped: (\d+)[^\n]*in [^\n]*" + cls, log)
    ok = bool(m) and m[-1][:3] == ("1", "0", "0")
    item("U0", ok, "%s surefire %s" % (cls, m[-1] if m else "no count line"))

rows = [l.rstrip("\n").split("\t") for l in open(os.path.join(U, "rows-TestRotateFileCap.txt"), errors="replace")]
env = [r for r in rows if r[0] == "CAP-ENV"]
item("U0", bool(env) and "tsVarint=6" in env[0] and "allocEnabled=true" in env[0], "CAP-ENV " + " ".join(env[0][1:3] + env[0][4:7]) if env else "no CAP-ENV")
for r in rows:
    if r[0] == "CAP-O":
        item("U0", O[int(r[1])] == int(r[2]), "CAP-O C=%s o=%s" % (r[1], r[2]))

W, RB, RH = {}, {}, {}
for r in rows:
    if r[0] != "ROW":
        continue
    c, l, op = int(r[1]), int(r[2]), r[3]
    {"write5": W, "readback": RB, "readH": RH}[op][(c, l)] = r
item("U0", len(W) == 18 and len(RB) == 18 and len(RH) == 9, "rows write5=%d readback=%d readH=%d" % (len(W), len(RB), len(RH)))


def ival(s):
    return int(s.split("=", 1)[1]) if "=" in s else int(s)


for c, o in O.items():
    Ls = [c // 2, c - o, c - o + 1, c, c + 1, 2 * c]
    for l in Ls:
        w = W.get((c, l)); rb = RB.get((c, l))
        if w is None or rb is None:
            item("U0", False, "missing row C=%d L=%d" % (c, l)); continue
        outcome, written = w[4], ival(w[5])
        files, maxLen, totNo, totAll, proto = int(w[6]), int(w[7]), int(w[8]), int(w[9]), int(w[10])
        # refuting readings
        if maxLen > c + o + 8:
            ref.append("C=%d L=%d file %d > C+o+8=%d" % (c, l, maxLen, c + o + 8))
        if files >= 2:
            ref.append("C=%d L=%d files=%d after writes" % (c, l, files))
        if l > c:
            if files > 0 or totAll > 0:
                ref.append("C=%d L=%d file present for L>C (%s)" % (c, l, w[11] if len(w) > 11 else ""))
            exp = "IOException:Data size %d is greater than max allowed size %d" % (l, c)
            ok = outcome == exp and written == 0 and totAll == 0 and rb[4] == "null"
            item("U1", ok, "C=%d L=%d write=%r written=%d totalWithCrc=%d readback=%s" % (c, l, outcome, written, totAll, rb[4]))
        else:
            ok = outcome == "ok" and written == 5 and files == 1 and maxLen == l + o + 8 and totNo == maxLen and proto == l + o
            item("U2", ok, "C=%d L=%d written=%d files=%d maxLen=%d (pred %d) protoLen=%d (pred %d)" % (c, l, written, files, maxLen, l + o + 8, proto, l + o))
            crc = totAll - totNo
            pc = 8 + 4 * (-(-maxLen // 512))
            item("INFO", crc == pc, "C=%d L=%d crc sidecar %d (formula %d); readback alloc %s" % (c, l, crc, pc, rb[5]))
            if l == c - o:
                item("G", rb[4] == "ok len=%d" % l, "C=%d L=%d (C-o) readback %s" % (c, l, rb[4]))
            elif l > c - o:
                exp = "IOException:Invalid file length %d, either less than 0 or greater then max allowed size %d" % (l + o, c)
                item("G", rb[4] == exp and written == 5, "C=%d L=%d (gap) readback %r" % (c, l, rb[4]))
            else:
                item("INFO", rb[4] == "ok len=%d" % l, "C=%d L=%d (C/2) readback %s" % (c, l, rb[4]))
    for h in (c - o, c + 1, 2 ** 31 - 1):
        r = RH.get((c, h))
        if r is None:
            item("U0", False, "missing readH C=%d H=%d" % (c, h)); continue
        a = ival(r[5])
        if h <= c:
            item("U4", r[4] == "null" and a >= h, "C=%d H=%d outcome=%s alloc=%d (>= H)" % (c, h, r[4], a))
        else:
            bound = MiB if c == 1024 else min(h // 4, MiB)
            exp = "IOException:Invalid file length %d, either less than 0 or greater then max allowed size %d" % (h, c)
            item("U3", r[4] == exp and a < bound, "C=%d H=%d outcome=%r alloc=%d (< %d)" % (c, h, r[4], a, bound))
            if a >= bound or "OutOfMemory" in r[4]:
                ref.append("C=%d H=%d alloc=%d >= bound %d" % (c, h, a, bound))

# ---- PEER rows
prow = [l.rstrip("\n").split("\t") for l in open(os.path.join(U, "rows-TestFSPeerStorageCap.txt"), errors="replace")]
P = {}
for r in prow:
    if r[0] == "PEER" and r[1] == "ROW":
        d = {}
        for f in r[2:]:
            if "=" in f:
                k, v = f.split("=", 1); d[k] = v
        P[int(d["target"])] = d
item("U0", len(P) == 5 and all(int(d["L"]) == t for t, d in P.items()), "PEER rows %d, L==target: %s" % (len(P), [(t, d["L"]) for t, d in sorted(P.items())]))
for t in (8388608, 16777204):
    d = P.get(t, {})
    ok = d.get("add") == "ok" and d.get("rotateFiles") == "1" and d.get("maxRotate") == str(t + 20) and d.get("protoLen") == str(t + 12) and d.get("get") == "ok padLen=%s" % d.get("n")
    item("U5", ok, "PEER %d add=%s rotateFiles=%s maxRotate=%s (pred %d) protoLen=%s get=%s" % (t, d.get("add"), d.get("rotateFiles"), d.get("maxRotate"), t + 20, d.get("protoLen"), d.get("get")))
for t in (16777217, 33554432):
    d = P.get(t, {})
    exp = "Data size %d is greater than max allowed size 16777216" % t
    ok = exp in d.get("add", "") and d.get("rotateFiles") == "0"
    item("U5", ok, "PEER %d add=%s rotateFiles=%s files=%s" % (t, d.get("add", "")[:260], d.get("rotateFiles"), d.get("files")))
    if d.get("add") == "ok" or d.get("rotateFiles") not in ("0", None):
        ref.append("PEER %d written" % t)
d = P.get(16777216, {})
item("G", d.get("add") == "ok" and d.get("maxRotate") == "16777236" and "Invalid file length 16777228" in d.get("get", ""),
     "PEER 16777216 add=%s maxRotate=%s get=%s" % (d.get("add"), d.get("maxRotate"), d.get("get", "")[:300]))

for c, ok, t in res:
    print("%s %s %s" % ("PASS" if ok else ("INFO-MISS" if c == "INFO" else "MISS"), c, t))
for t in ref:
    print("REF", t)
miss = lambda cs: [x for x in res if x[0] in cs and not x[1]]
print("SUMMARY unit criteria: %d checked (U0-U5, G), %d missed; INFO %d, INFO-miss %d; refuting readings %d"
      % (len([x for x in res if x[0] != "INFO"]), len(miss(("U0", "U1", "U2", "U3", "U4", "U5", "G"))),
         len([x for x in res if x[0] == "INFO"]), len(miss(("INFO",))), len(ref)))
if ref:
    v = "Refuted — does not cap"
elif miss(("U0", "U4")):
    v = "Not confirmed"
elif not miss(("U1", "U2", "U3", "U4", "U5")):
    v = "Confirmed — caps"
elif not miss(("U1", "U3")) and not [x for x in miss(("U5",)) if x[2].startswith(("PEER 16777217", "PEER 33554432"))]:
    v = "Partial — caps"
else:
    v = "Not confirmed"
print("VERDICT unit (A5):", v, "| secondary claim G:", "held" if not miss(("G",)) else "refuted/missed")

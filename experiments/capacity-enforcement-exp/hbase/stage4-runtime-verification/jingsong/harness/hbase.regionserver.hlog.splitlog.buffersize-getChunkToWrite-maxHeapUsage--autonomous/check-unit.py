#!/usr/bin/env python3
"""o110 unit-tier band check (frozen with case-amended.md, amendment A2).

Input: readings.txt written by TestBoundedEntryBuffersCap ("O110 test=... k=v ..." lines).
Bands (MiB = 1,048,576 B; e and C read from the same line; all readings exact longs, resolution 1 B):
  U1 bounded mechanism, cap in {1,8,32} MiB, delay in {0,2}:  cap <= maxTB <= cap + e  and  chunksBeforeEnd > 0
  U2 bounded mechanism, cap 256 MiB (> C), delay in {0,2}:    maxTB == C  and  chunksBeforeEnd == 0  and  logBlocks == 0
  U3 realSplit (bounded), cap in {1,8,32} MiB:                cap <= maxTB <= cap + e  and  outputCount == M
  U4 realSplit (bounded), cap 256 MiB:                        maxTB == C  and  logBlocks == 0  and  outputCount == M
  U0 every expected arm present exactly once, e uniform, C == M*e, realSplit corrupt=false finished=true
Plain-EntryBuffers arms and warm-up arms: recorded only (printed, no band).
Verdict mapping: all of U0-U4 PASS -> "B2g row 1 (Confirmed - caps)"; any U1/U3 maxTB > cap+e -> "B2g row 2 (Refuted)";
any U1/U3 maxTB < cap/2 -> "B2g row 3 (Refuted: not the gate)"; U2 chunksBeforeEnd > 0 -> "B2g row 5";
other failures or missing arms -> "NOT CONFIRMED (band failed: ...)".
"""
import re
import sys

MiB = 1048576
CAPS = [1 * MiB, 8 * MiB, 32 * MiB]
BIG = 256 * MiB


def parse(path):
    rows = []
    for line in open(path, errors="replace"):
        line = line.strip()
        if not line.startswith("O110 test="):
            continue
        kv = dict(re.findall(r"(\w+)=(\S+)", line))
        for k, v in list(kv.items()):
            if re.fullmatch(r"-?\d+", v):
                kv[k] = int(v)
        rows.append(kv)
    return rows


def main(path):
    rows = parse(path)
    res = []  # (band, arm, ok, detail)
    mech = [r for r in rows if r.get("test") == "mechanism"]
    # the first mechanism line is the warm-up (bounded, 1 MiB, 0 ms) and is discarded
    warm = mech[:1]
    mech = mech[1:]
    split = [r for r in rows if r.get("test") == "realSplit"]
    for r in warm + [r for r in rows if r.get("test") == "realSplit-WARMUP"]:
        print("RECORDED warm-up", {k: r.get(k) for k in ("test", "bounded", "cap", "delayMs", "maxTB")})

    def one(lst, **cond):
        m = [r for r in lst if all(r.get(k) == v for k, v in cond.items())]
        return m

    e_vals = set()
    for r in mech + split:
        e_vals.add(r.get("e"))
        if r.get("C") != r.get("M", 0) * r.get("e", 0):
            res.append(("U0", r.get("test"), False, "C != M*e: %s" % r.get("C")))
        if r.get("test") == "mechanism" and r.get("uniform") != "true":
            res.append(("U0", "mechanism", False, "e not uniform"))
    res.append(("U0", "e-single-value", len(e_vals) == 1 and None not in e_vals, "e values %s" % sorted(map(str, e_vals))))

    for cap in CAPS + [BIG]:
        for d in (0, 2):
            m = one(mech, bounded="true", cap=cap, delayMs=d)
            arm = "mech bounded cap=%d d=%d" % (cap, d)
            if len(m) != 1:
                res.append(("U0", arm, False, "arm lines=%d" % len(m)))
                continue
            r = m[0]
            if cap < BIG:
                ok = cap <= r["maxTB"] <= cap + r["e"] and r["chunksBeforeEnd"] > 0
                res.append(("U1", arm, ok, "maxTB=%d range=[%d,%d] chunksBeforeEnd=%d logBlocks=%d" % (
                    r["maxTB"], cap, cap + r["e"], r["chunksBeforeEnd"], r["logBlocks"])))
            else:
                ok = r["maxTB"] == r["C"] and r["chunksBeforeEnd"] == 0 and r["logBlocks"] == 0
                res.append(("U2", arm, ok, "maxTB=%d C=%d chunksBeforeEnd=%d logBlocks=%d" % (
                    r["maxTB"], r["C"], r["chunksBeforeEnd"], r["logBlocks"])))
            pm = one(mech, bounded="false", cap=cap, delayMs=d)
            for p in pm:
                print("RECORDED plain cap=%d d=%d maxTB=%d (%.3f x cap; <= cap+e: %s) chunksBeforeEnd=%d logBlocks=%d" % (
                    cap, d, p["maxTB"], p["maxTB"] / cap, p["maxTB"] <= cap + p["e"], p["chunksBeforeEnd"], p["logBlocks"]))
            if len(pm) != 1:
                res.append(("U0", "mech plain cap=%d d=%d" % (cap, d), False, "arm lines=%d" % len(pm)))
    for cap in CAPS + [BIG]:
        m = one(split, cap=cap)
        arm = "realSplit cap=%d" % cap
        if len(m) != 1:
            res.append(("U0", arm, False, "arm lines=%d" % len(m)))
            continue
        r = m[0]
        valid = r.get("corrupt") == "false" and r.get("finished") == "true" and r.get("ebClass") == "BoundedEntryBuffers"
        res.append(("U0", arm + " valid", valid, "corrupt=%s finished=%s ebClass=%s" % (r.get("corrupt"), r.get("finished"), r.get("ebClass"))))
        if cap < BIG:
            ok = cap <= r["maxTB"] <= cap + r["e"] and r["outputCount"] == r["M"]
            res.append(("U3", arm, ok, "maxTB=%d range=[%d,%d] outputCount=%d logBlocks=%d" % (
                r["maxTB"], cap, cap + r["e"], r["outputCount"], r["logBlocks"])))
        else:
            ok = r["maxTB"] == r["C"] and r["logBlocks"] == 0 and r["outputCount"] == r["M"]
            res.append(("U4", arm, ok, "maxTB=%d C=%d logBlocks=%d outputCount=%d" % (
                r["maxTB"], r["C"], r["logBlocks"], r["outputCount"])))

    for b, arm, ok, det in res:
        print("%s %-4s %-40s %s" % ("PASS" if ok else "FAIL", b, arm, det))
    fails = [x for x in res if not x[2]]
    # verdict mapping
    over = [x for x in res if x[0] in ("U1", "U3") and not x[2] and "maxTB=" in x[3]
            and int(re.search(r"maxTB=(\d+)", x[3]).group(1)) > int(re.search(r"range=\[\d+,(\d+)\]", x[3]).group(1))]
    low = [x for x in res if x[0] in ("U1", "U3") and not x[2] and "maxTB=" in x[3]
           and int(re.search(r"maxTB=(\d+)", x[3]).group(1)) < int(re.search(r"range=\[(\d+),", x[3]).group(1)) / 2]
    gate = [x for x in res if x[0] == "U2" and not x[2] and int(re.search(r"chunksBeforeEnd=(\d+)", x[3]).group(1)) > 0]
    if not fails:
        v = "B2g row 1: Confirmed - caps"
    elif over:
        v = "B2g row 2: Refuted (maxTB > cap + e)"
    elif low:
        v = "B2g row 3: Refuted (maxTB well below cap: not the gate)"
    elif gate:
        v = "B2g row 5: target check not reached as traced"
    else:
        v = "NOT CONFIRMED (band failed: %s)" % "; ".join("%s %s" % (x[0], x[1]) for x in fails)
    print("UNIT-VERDICT", v)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))

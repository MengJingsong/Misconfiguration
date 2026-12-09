#!/usr/bin/env python3
"""Stage-4 o51 unit-tier analysis (B2f/B2g as amended A1-A5, 2026-12-08). Part of the frozen design.

Usage: analyze_unit.py <main-dir> <u7-dir>
  each dir holds lines.txt (the O51-... lines of the surefire output) and warn-lines.txt (the
  'Requested soft limit' lines). Either dir may be '-' (then its checks are MISSING).
Prints one line per check: CHECK <id> <PASS|FAIL|MISSING> [<category>] <detail>, then
  UNIT VERDICT: <Confirmed - caps | Refuted - <reason> | Partial - caps | Not confirmed - <reason>>
Categories of a FAIL (B2g): refute (a refuted-if of B2f/B2g), notreached (plateau never reached: Not confirmed),
  other (any other band: the tier is Partial, which does not settle).
Bands: counts exact; queuedBytes == Q*S exactly; heapDelta (histogram Total after - before, live after full GC)
  in [0.95*Q*S - 1 MiB, 1.2*Q*S + 2 MiB] (resolution: histogram is byte-exact; allowance 1 MiB below for baseline
  drift, 2 MiB plus 20 % of the payload above for per-call objects ~150 B and JVM noise).
"""
import os
import re
import sys

MIB = 1 << 20
results = []


def chk(cid, ok, cat, detail):
    if ok is None:
        results.append((cid, "MISSING", cat, detail))
    else:
        results.append((cid, "PASS" if ok else "FAIL", cat, detail))


def kv(line):
    return dict(re.findall(r"(\w[\w.-]*)=(\[[^\]]*\]|\S+)", line))


def load(d):
    if d == "-" or not os.path.isdir(d):
        return None
    lines, warns = [], []
    p = os.path.join(d, "lines.txt")
    if os.path.exists(p):
        lines = [l.rstrip("\n") for l in open(p, errors="replace")]
    p = os.path.join(d, "warn-lines.txt")
    if os.path.exists(p):
        warns = [l.rstrip("\n") for l in open(p, errors="replace")]
    jvm, arms, steps, races = None, {}, {}, {}
    for l in lines:
        l = l.strip()
        if not l.startswith("O51-"):
            continue
        tag = l.split()[0]
        d_ = kv(l)
        if tag == "O51-JVM":
            jvm = d_
        elif tag == "O51-ARM":
            arms[d_.get("arm")] = d_
        elif tag == "O51-STEP":
            steps.setdefault(d_.get("arm"), []).append(d_)
        elif tag == "O51-RACESUM":
            races[d_.get("arm")] = d_
    return {"jvm": jvm, "arms": arms, "steps": steps, "races": races, "warns": warns}


def num(d, k):
    try:
        return int(d[k])
    except (KeyError, ValueError, TypeError):
        return None


# expected step scripts: arm -> (ctorL, [(step, expected accepted or expected softAfter)], final Q, capacity)
MAIN = {
    "U1": (-1, [("f1000", 100)], 100, 250),
    "U2-200": (-1, [("f1000", 100), ("r200", 200), ("f1000", 100)], 200, 250),
    "U2-250": (-1, [("f1000", 100), ("r250", 250), ("f1000", 150), ("r1000", 250), ("f1000", 0)], 250, 250),
    "U2-251": (-1, [("f1000", 100), ("r251", 100), ("f1000", 0)], 100, 250),
    "U2-1000": (-1, [("f1000", 100), ("r1000", 100), ("f1000", 0)], 100, 250),
    "U3": (50, [("f1000", 50), ("r250", 250), ("f1000", 200), ("r251", 250), ("f1000", 0)], 250, 250),
    "U4": (1000, [("f4000", 1000)], 1000, 1000),
    "U5": (-1, [("o1000", 250)], 250, 250),
}
MAIN_WARN = [(1000, 250), (251, 250), (1000, 250), (251, 250)]
U7 = {
    "U7a": (-1, [("f1000", 100), ("r500", 500), ("f1000", 400)], 500, 500),
    "U7b": (-1, [("f1000", 100), ("r501", 100), ("f1000", 0)], 100, 500),
    "U7c": (50, [("f1000", 50), ("r500", 500), ("f1000", 450), ("r501", 500), ("f1000", 0)], 500, 500),
    "U7d": (-1, [("o1000", 500)], 500, 500),
}
U7_WARN = [(501, 500), (501, 500)]


def check_set(prefix, data, H, spec, warn_spec):
    if data is None:
        chk(prefix + ".data", None, "notreached", "no output dir")
        return
    jvm = data["jvm"]
    hj = num(jvm, "H") if jvm else None
    chk(prefix + ".H", None if hj is None else hj == H, "other", "H read by reflection=%s expected %d" % (hj, H))
    S = num(jvm, "S") if jvm else None
    if S is None:
        chk(prefix + ".S", None, "notreached", "no S in O51-JVM line")
        return
    for arm, (ctorL, script, Q, cap) in spec.items():
        a = data["arms"].get(arm)
        st = data["steps"].get(arm, [])
        if a is None:
            chk("%s.%s" % (prefix, arm), None, "notreached", "no O51-ARM line")
            continue
        # capacity == max(ctor soft, H): refuted-if
        c = num(a, "capacity")
        chk("%s.%s.capacity" % (prefix, arm), None if c is None else c == cap, "refute",
            "capacity=%s expected max(soft,H)=%d" % (c, cap))
        # queue length never above the capacity: refuted-if
        ql = num(a, "queueLenAtEnd")
        chk("%s.%s.qlen<=cap" % (prefix, arm), None if (ql is None or c is None) else ql <= c, "refute",
            "queueLen=%s capacity=%s" % (ql, c))
        # step by step
        if len(st) != len(script):
            chk("%s.%s.steps" % (prefix, arm), None, "notreached", "%d STEP lines, expected %d" % (len(st), len(script)))
        for i, (s, exp) in enumerate(script):
            if i >= len(st):
                break
            sd = st[i]
            if sd.get("step") != s:
                chk("%s.%s.step%d" % (prefix, arm, i), None, "notreached", "step=%s expected %s" % (sd.get("step"), s))
                continue
            if s[0] == "r":
                v = int(s[1:])
                soft = num(sd, "soft")
                if v > H:
                    # online value > H must be refused: soft unchanged (refuted-if: it takes effect)
                    chk("%s.%s.%s.refused" % (prefix, arm, s), None if soft is None else soft == exp,
                        "refute" if (soft is not None and soft > H) else "other",
                        "requested %d > H=%d: soft after=%s expected (unchanged) %d" % (v, H, soft, exp))
                else:
                    chk("%s.%s.%s.applied" % (prefix, arm, s), None if soft is None else soft == exp, "other",
                        "requested %d <= H=%d: soft after=%s expected %d" % (v, H, soft, exp))
            else:
                acc = num(sd, "accepted")
                n = int(s[1:])
                if acc is None:
                    chk("%s.%s.%s.accepted" % (prefix, arm, s), None, "other", "no accepted")
                    continue
                cat = "other"
                if acc == n and exp < n:
                    cat = "notreached"
                if acc > exp:
                    # more accepted than predicted: refuted if the queue went above its capacity, or if a refused
                    # (> H) online value preceded this flood (the online value took effect)
                    qlen_s = num(sd, "queueLen")
                    refused_before = any(t[0][0] == "r" and int(t[0][1:]) > H for t in script[:i])
                    if (qlen_s is not None and qlen_s > cap) or refused_before:
                        cat = "refute"
                chk("%s.%s.%s.accepted" % (prefix, arm, s), acc == exp, cat,
                    "accepted=%d of %d expected %d (queueLen=%s)" % (acc, n, exp, sd.get("queueLen")))
        # final plateau
        chk("%s.%s.plateau" % (prefix, arm), None if ql is None else ql == Q,
            "refute" if (ql is not None and ql > cap) else "other",
            "final queueLen=%s expected %d" % (ql, Q))
        # bytes: exact accounting and heap
        qb = num(a, "queuedBytesAtEnd")
        chk("%s.%s.queuedBytes" % (prefix, arm), None if qb is None else qb == Q * S, "other",
            "queuedBytes=%s expected Q*S=%d" % (qb, Q * S))
        hd = num(a, "heapDelta")
        lo, hi = 0.95 * Q * S - MIB, 1.2 * Q * S + 2 * MIB
        chk("%s.%s.heapDelta" % (prefix, arm), None if hd is None else lo <= hd <= hi, "other",
            "heapDelta=%s band [%.0f, %.0f] (%.2f MiB for Q=%d)" % (hd, lo, hi, (hd or 0) / MIB, Q))
    # WARN lines: exactly one per refused online value, naming value and capacity H
    w = data["warns"]
    got = []
    for l in w:
        m = re.search(r"Requested soft limit (\d+) exceeds queue hard limit/capacity (\d+)", l)
        if m:
            got.append((int(m.group(1)), int(m.group(2))))
    chk(prefix + ".warn", got == warn_spec, "other", "WARN (value,capacity)=%s expected %s" % (got, warn_spec))


def check_race(data):
    if data is None:
        return
    r = data["races"].get("U6-250")
    if r is None:
        chk("main.U6-250", None, "notreached", "no RACESUM")
    else:
        mx, mn = num(r, "maxQueueLen"), num(r, "minQueueLen")
        chk("main.U6-250.max", None if mx is None else mx <= 250, "refute", "max queueLen=%s (never > capacity 250)" % mx)
        chk("main.U6-250.exact", None if (mx is None or mn is None) else (mx == 250 and mn == 250), "other",
            "min/max queueLen=%s/%s expected 250/250 every repeat" % (mn, mx))
    r = data["races"].get("U6-100")
    if r is None:
        chk("main.U6-100", None, "notreached", "no RACESUM")
    else:
        mx, mn = num(r, "maxQueueLen"), num(r, "minQueueLen")
        chk("main.U6-100.max<=cap", None if mx is None else mx <= 250, "refute", "max queueLen=%s (never > capacity 250)" % mx)
        chk("main.U6-100.band", None if (mx is None or mn is None) else (100 <= mn and mx <= 116), "other",
            "min/max queueLen=%s/%s band 100 <= q <= 116" % (mn, mx))


def main():
    if len(sys.argv) != 3:
        print(__doc__)
        sys.exit(2)
    m, u = load(sys.argv[1]), load(sys.argv[2])
    check_set("main", m, 250, MAIN, MAIN_WARN)
    check_race(m)
    check_set("u7", u, 500, U7, U7_WARN)
    # U7: the plateau moves with the constant (refuted-if: stays at 250)
    if u is not None:
        a = u["arms"].get("U7d")
        ql = num(a, "queueLenAtEnd") if a else None
        chk("u7.follows", None if ql is None else ql == 500, "refute" if ql == 250 else "other",
            "U7d direct-offer plateau=%s (H=500 build); 250 would mean the plateau did not follow the constant" % ql)
    for cid, st, cat, det in results:
        print("CHECK %s %s %s %s" % (cid, st, cat if st != "PASS" else "-", det))
    fails = [r for r in results if r[1] == "FAIL"]
    miss = [r for r in results if r[1] == "MISSING"]
    npass = sum(1 for r in results if r[1] == "PASS")
    print("SUMMARY pass=%d fail=%d missing=%d" % (npass, len(fails), len(miss)))
    if any(r[2] == "refute" for r in fails):
        v = "Refuted - " + "; ".join(r[0] for r in fails if r[2] == "refute")
    elif miss or any(r[2] == "notreached" for r in fails):
        v = "Not confirmed - " + "; ".join(r[0] for r in (miss + [f for f in fails if f[2] == "notreached"]))
    elif fails:
        v = "Partial - caps (fails: " + "; ".join(r[0] for r in fails) + ")"
    else:
        v = "Confirmed - caps"
    print("UNIT VERDICT: " + v)


if __name__ == "__main__":
    main()

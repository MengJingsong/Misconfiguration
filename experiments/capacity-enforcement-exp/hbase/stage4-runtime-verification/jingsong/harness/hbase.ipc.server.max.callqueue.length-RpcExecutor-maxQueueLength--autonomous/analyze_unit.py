#!/usr/bin/env python3
"""Stage-4 o53 unit-tier analysis (B2f/B2g as amended A2-A4, 2026-12-08). Part of the frozen design.

Usage: analyze_unit.py <dir>
  <dir> holds lines.txt (the O53-... lines of the surefire output) and warn-lines.txt (the 'Requested soft limit'
  lines). Prints one line per check: CHECK <id> <PASS|FAIL|MISSING> <category> <detail>, then
  UNIT VERDICT: <Confirmed - caps | Refuted - <checks> | Partial - caps (fails: ...) | Not confirmed - <checks>>
Bands (B2f as filed, in units of the big payload S read from the O53-JVM line; S = 1 MiB in run 1, so "MiB" in B2f
  = S-units here; the instcheck uses S = 64 KiB):
  sweep L in {-1 (unset), 5, 100, 250, 400}: soft {100,5,100,250,400}, hard {250,250,250,250,400}, queues 1,
     accepted = qsize = soft, bytes = qsize*S exactly; dHeap (histogram Total after - before, live objects after a full
     GC, byte-exact) in unset [90,115], 5 [0,15], 100 [90,115], 250 [225,285], 400 [360,455] S-units; and
     dHeap/(qsize*S) in [0.9, 1.15] for L >= 100 and unset.
  control L = 100000: soft = hard = 100000, accepted = qsize = 300, bytes = 300*S, dHeap in [270,345] S-units, ratio
     in [0.9, 1.15].
  R5 (ctor 5): f50 -> accepted 5, qsize 5; r200 -> soft 200; f400 -> accepted 195, qsize 200; r300 -> refused, soft 200;
     f400 -> accepted 0, qsize 200; hard 250 throughout.
  R400 (ctor 400): r300 -> soft 300, hard 400; f600 -> accepted 300, qsize 300.
  WARN: exactly one line, 'Requested soft limit 300 exceeds queue hard limit/capacity 250'.
  conc (ctor 5, 16 threads x 200): every repeat 5 <= qsize <= 20, hard 250, repeats = 20 (full) or 2 (instcheck).
Categories of a FAIL (B2g rows): refute (qsize > soft single-thread, qsize > hard, hard != max(L,250), the refused
  resize took effect, conc qsize > 250); invalid (dHeap flat while the control moves = harness defect; control dHeap
  ~ 0 = instrument void; both Not confirmed); other (any other band, incl. conc qsize > 20: Partial).
  MISSING (a line or value absent, dHeap NA) -> Not confirmed.
"""
import os
import re
import sys

results = []


def chk(cid, ok, cat, detail):
    if ok is None:
        results.append((cid, "MISSING", "missing", detail))
    else:
        results.append((cid, "PASS" if ok else "FAIL", "-" if ok else cat, detail))


def kv(line):
    return dict(re.findall(r"(\w[\w.-]*)=(\[[^\]]*\]|\S+)", line))


def num(d, k):
    try:
        return int(d[k])
    except (KeyError, ValueError, TypeError):
        return None


SWEEP = {  # tag: (soft, hard, dHeap band in S-units, ratio check)
    "sweep-1": (100, 250, (90, 115), True),
    "sweep5": (5, 250, (0, 15), False),
    "sweep100": (100, 250, (90, 115), True),
    "sweep250": (250, 250, (225, 285), True),
    "sweep400": (400, 400, (360, 455), True),
}
R5 = [("f50", "accepted", 5, "qsize", 5), ("r200", "soft", 200, None, None), ("f400", "accepted", 195, "qsize", 200),
      ("r300", "soft", 200, "qsize", 200), ("f400", "accepted", 0, "qsize", 200)]
R400 = [("r300", "soft", 300, "hard", 400), ("f600", "accepted", 300, "qsize", 300)]
WARN = "Requested soft limit 300 exceeds queue hard limit/capacity 250"


def main():
    if len(sys.argv) != 2:
        print(__doc__)
        sys.exit(2)
    d = sys.argv[1]
    lines, warns = [], []
    try:
        lines = [l.rstrip("\n") for l in open(os.path.join(d, "lines.txt"), errors="replace")]
    except OSError:
        pass
    try:
        warns = [l.rstrip("\n") for l in open(os.path.join(d, "warn-lines.txt"), errors="replace")]
    except OSError:
        pass
    jvm, arms, steps, races, racesum = None, {}, {}, [], None
    for l in lines:
        l = l.strip()
        if not re.match(r"^O53-[A-Z]+ ", l):
            continue
        tag = l.split()[0]
        x = kv(l)
        if tag == "O53-JVM":
            jvm = x
        elif tag == "O53-ARM":
            arms[x.get("arm")] = x
        elif tag == "O53-STEP":
            steps.setdefault(x.get("arm"), []).append(x)
        elif tag == "O53-RACE" and x.get("arm") == "conc":
            races.append(x)
        elif tag == "O53-RACESUM" and x.get("arm") == "conc":
            racesum = x
    S = num(jvm, "SBIG") if jvm else None
    mode = jvm.get("mode") if jvm else None
    chk("jvm", (S is not None and mode in ("full", "instcheck")) if jvm else None, "invalid",
        "O53-JVM line: SBIG=%s mode=%s" % (S, mode))
    if S is None:
        S = 1 << 20
    dheap = {}
    for tag, (soft, hard, band, ratio) in list(SWEEP.items()) + [("control", (100000, 100000, (270, 345), True))]:
        a = arms.get(tag)
        if a is None:
            chk(tag, None, "missing", "no O53-ARM line")
            continue
        qs, acc, sf, hd, nq, by = (num(a, k) for k in ("qsize", "accepted", "soft", "hard", "queues", "bytes"))
        exp_q = 300 if tag == "control" else soft
        chk(tag + ".queues", nq == 1, "other", "queues=%s expected 1" % nq)
        chk(tag + ".hard", hd == hard, "refute", "hard=%s expected %d (= max(L, 250))" % (hd, hard))
        chk(tag + ".soft", sf == soft, "refute" if sf is not None and sf > soft else "other", "soft=%s expected %d" % (sf, soft))
        if qs is None:
            chk(tag + ".qsize", None, "missing", "qsize missing")
        else:
            cat = "refute" if (qs > exp_q or (hd is not None and qs > hd)) else "other"
            chk(tag + ".qsize", qs == exp_q and acc == exp_q, cat, "qsize=%s accepted=%s expected %d" % (qs, acc, exp_q))
        chk(tag + ".bytes", (by == qs * S) if (by is not None and qs is not None) else None, "other",
            "bytes=%s expected qsize*S=%s" % (by, qs * S if qs is not None else "NA"))
        dh = num(a, "dHeap")
        if dh is None:
            chk(tag + ".dHeap", None, "missing", "dHeap=%s" % a.get("dHeap"))
            continue
        dheap[tag] = dh
        lo, hi = band[0] * S, band[1] * S
        chk(tag + ".dHeap", lo <= dh <= hi, "other", "dHeap=%d B = %.3f S-units, band [%d, %d] S-units" % (dh, dh / S, band[0], band[1]))
        if ratio and qs:
            r = dh / (qs * S)
            chk(tag + ".ratio", 0.9 <= r <= 1.15, "other", "dHeap/(qsize*S)=%.4f band [0.9, 1.15]" % r)
    # B2g rows 4 and 5: flat dHeap with a moving control (harness defect) / control flat too (instrument void)
    if "control" in dheap:
        cflat = dheap["control"] < 0.1 * 300 * S
        chk("control.moves", not cflat, "invalid", "control dHeap=%.3f S-units (void if < 30)" % (dheap["control"] / S))
        if "sweep400" in dheap:
            chk("sweep400.notflat", dheap["sweep400"] >= 0.1 * 400 * S, "invalid",
                "sweep400 dHeap=%.3f S-units (harness defect if < 40 while the control moves)" % (dheap["sweep400"] / S))
    else:
        chk("control.moves", None, "missing", "control dHeap missing")
    # resize arms
    for tag, spec, hard in (("R5", R5, 250), ("R400", R400, 400)):
        st = steps.get(tag, [])
        if len(st) != len(spec):
            chk(tag, None, "missing", "%d STEP lines, expected %d" % (len(st), len(spec)))
            continue
        for i, (name, k1, v1, k2, v2) in enumerate(spec):
            x = st[i]
            got1, got2 = num(x, k1), (num(x, k2) if k2 else None)
            ok = x.get("step") == name and got1 == v1 and (k2 is None or got2 == v2) and num(x, "hard") == hard
            cat = "other"
            if name == "r300" and tag == "R5" and (got1 is not None and got1 != 200):
                cat = "refute"   # the refused resize took effect
            if k2 == "qsize" and got2 is not None and got2 > (v2 or 0):
                cat = "refute"
            if num(x, "hard") is not None and num(x, "hard") != hard:
                cat = "refute"
            chk("%s.%d.%s" % (tag, i + 1, name), ok, cat, "%s=%s (exp %s) %s=%s (exp %s) hard=%s (exp %d)" % (
                k1, got1, v1, k2, got2, v2, x.get("hard"), hard))
    # WARN
    wl = [w for w in warns if "Requested soft limit" in w]
    chk("warn", (len(wl) == 1 and WARN in wl[0]) if True else None, "other",
        "%d WARN lines; want exactly one containing '%s': %s" % (len(wl), WARN, (wl[0][-140:] if wl else "none")))
    # concurrency
    want_rep = 2 if mode == "instcheck" else 20
    if racesum is None or not races:
        chk("conc", None, "missing", "no O53-RACE/RACESUM lines")
    else:
        qsz = [num(r, "qsize") for r in races]
        if any(q is None for q in qsz):
            chk("conc", None, "missing", "a qsize missing")
        else:
            mx = max(qsz)
            cat = "refute" if mx > 250 else "other"
            chk("conc.range", all(5 <= q <= 20 for q in qsz), cat, "qsizes %s, band [5, 20] each" % qsz)
            chk("conc.repeats", len(qsz) == want_rep, "other", "%d repeats, expected %d" % (len(qsz), want_rep))
            chk("conc.hard", all(num(r, "hard") == 250 for r in races), "refute", "hard 250 in every repeat")
    for cid, stt, cat, det in results:
        print("CHECK %s %s %s %s" % (cid, stt, cat, det))
    fails = [r for r in results if r[1] == "FAIL"]
    miss = [r for r in results if r[1] == "MISSING"]
    print("SUMMARY pass=%d fail=%d missing=%d" % (sum(1 for r in results if r[1] == "PASS"), len(fails), len(miss)))
    if any(r[2] == "refute" for r in fails):
        v = "Refuted - " + "; ".join(r[0] for r in fails if r[2] == "refute")
    elif miss or any(r[2] == "invalid" for r in fails):
        v = "Not confirmed - " + "; ".join(r[0] for r in miss + [f for f in fails if f[2] == "invalid"])
    elif fails:
        v = "Partial - caps (fails: " + "; ".join(r[0] for r in fails) + ")"
    else:
        v = "Confirmed - caps"
    print("UNIT VERDICT: " + v)


if __name__ == "__main__":
    main()

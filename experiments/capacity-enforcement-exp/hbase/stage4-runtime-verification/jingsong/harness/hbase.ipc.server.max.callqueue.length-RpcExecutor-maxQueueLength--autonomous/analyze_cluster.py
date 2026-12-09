#!/usr/bin/env python3
"""Stage-4 o53 cluster-tier analysis (B3f/B3g as amended A5-A8, 2026-12-08). Part of the frozen design.

Usage: analyze_cluster.py <out-dir> run|instcheck
  <out-dir> holds one sub-directory per boot (run: K0..K4; instcheck: IC) as written by cluster-run.sh:
  marks.txt, samples.txt (1-s JMX), mem.txt, updates.txt, qf-<phase>.out, rs-instantiated.txt, rs-allocator.txt.
Prints CHECK <id> <PASS|FAIL|MISSING> <category> <detail> lines, then CLUSTER VERDICT: ...
Frozen bands (V = 524288 B value; one general queue; 10 handlers held; N = admitted = plateau + 10 running):
  plateau  max numCallsInGeneralQueue over the non-NA 1-s samples in [FLOOD_START+20 s, HOLD_OFF): exact
           (Munset 100, M50 50, O1 50, O2 200, O3 200, M250 250, M1000 1000, C2 290; C1 in [243, 245] = byte cap
           floor(128 MiB / frame) - 10; instcheck ic1 50, ic2 in [115, 117]); >= 10 valid samples; flat: min == max.
  client   QF FINAL: done_ok == plateau + 10; count-check refusals ('too many items queued') == sent - done_ok and
           byte-check refusals 0 (byte-cap phases C1/ic2: byte refusals == sent - done_ok, count refusals 0);
           dropped 0, other 0. C2: refusals 0.
  rising   (phases with a second burst) refusals at the QF HOLD t=40 line - at the QF BURST2_BEFORE line == W.
  active   max numActiveGeneralHandler in the window == 10 (validity).
  memory   dM = (NMT Internal committed + histogram [B bytes) at P (t0+40) - at B0 (before the flood), MiB:
           Munset [50,150], M50 [25,75], O1 [25,75], M250 [125,375], M1000 [500,1500], C1 [120,375], C2 [145,435],
           O2 and O3 [80,300]; instcheck ic1 [25,75], ic2 [47,176] (= [0.8,3] x 117 x V).
           Resolution: NMT 1 KB, histogram byte-exact; JVM noise allowance 8 MiB is inside every band (the nearest
           source-derived expectation, M50 ~65 MiB, is 10 MiB from its edge).
  ratio    dM / (plateau x V) in [0.8, 3] for every phase above.
  scale    dM(M1000) / dM(M250) in [3, 5]; |dM(O3) - dM(O2)| <= 0.2 dM(O2) + 8 MiB.
  flat     dM(M1000) - dM(M50) >= 25 MiB (else, with C2 moving >= 25 MiB: memory claim refuted; with C2 flat too:
           instrument blind, Not confirmed).
  updates  reload line +1 per update_config (validity); O2 (200 <= 250): WARN +0; O3 (400 > 250): WARN +1 with
           'Requested soft limit 400 exceeds queue hard limit/capacity 250' (instcheck: ic2 200 +0, ic3 400 +1).
  boot     Instantiated default.FPBQ.Fifo ... numCallQueues=1, maxQueueLength=<100|50|250|1000>, handlerCount=10,
           and the UnpooledByteBufAllocator line (validity).
Categories: refute (count above the limit in a main/online phase, O3 above 200, memory flat across L with C2 moving),
  control (C1/C2 off their band: Not confirmed), notreached (no refusal in a main phase: Not confirmed),
  invalid (validity: Not confirmed), bytecap (byte refusals in a count phase: Not confirmed), other (Partial),
  missing (Not confirmed). Histogram Total, VmRSS, queueSize, nettyDirectMemoryUsage, JMX callQueueTooBig: recorded only.
"""
import os
import re
import sys

MIB = 1 << 20
V = 524288
# phase: (plateau lo, plateau hi, W, second burst, kind, memory band MiB or None, update value or None)
RUN = {
    "K0": (100, [("Munset", 100, 100, 200, True, "main", (50, 150), None)]),
    "K1": (50, [("M50", 50, 50, 200, True, "main", (25, 75), None), ("O1", 50, 50, 500, True, "main", (25, 75), None),
                ("O2", 200, 200, 500, True, "online", (80, 300), 200), ("O3", 200, 200, 500, True, "online", (80, 300), 400)]),
    "K2": (250, [("M250", 250, 250, 400, True, "main", (125, 375), None)]),
    "K3": (1000, [("M1000", 1000, 1000, 1600, True, "main", (500, 1500), None), ("C2", 290, 290, 300, False, "c2", (145, 435), None)]),
    "K4": (1000, [("C1", 243, 245, 1600, True, "bytecap", (120, 375), None)]),
}
IC = {"IC": (50, [("ic1", 50, 50, 200, True, "main", (25, 75), None), ("ic2", 115, 117, 500, True, "bytecap", (47, 176), 200)])}
IC_UPD = {"ic3": 400}
results = []


def chk(cid, ok, cat, detail):
    results.append((cid, "MISSING" if ok is None else ("PASS" if ok else "FAIL"),
                    "missing" if ok is None else ("-" if ok else cat), detail))


def rd(p):
    try:
        return [l.rstrip("\n") for l in open(p, errors="replace")]
    except OSError:
        return []


def kv(l):
    return dict(re.findall(r"(\w[\w.]*)=(\S+)", l))


def toint(x):
    try:
        return int(float(x))
    except (TypeError, ValueError):
        return None


def check_update(ph, val, upd, warnl):
    u = upd.get(ph)
    if u is None:
        chk(ph + ".update", None, "missing", "no UPDATE line")
        return
    rb, ra = toint(u.get("reloadLinesBefore")), toint(u.get("reloadLinesAfter"))
    chk(ph + ".reload", None if rb is None or ra is None else ra == rb + 1, "invalid", "reload lines %s -> %s (expected +1)" % (rb, ra))
    wb, wa = toint(u.get("warnLinesBefore")), toint(u.get("warnLinesAfter"))
    if val > 250:
        txt = " ".join(warnl.get(ph, []))
        good = (wa == (wb or 0) + 1) and ("Requested soft limit %d exceeds queue hard limit/capacity 250" % val in txt)
        chk(ph + ".warn", None if wb is None or wa is None else good, "other",
            "refused value %d: WARN lines %s -> %s, text %s" % (val, wb, wa, txt[-150:] or "none"))
    else:
        chk(ph + ".nowarn", None if wb is None or wa is None else wa == wb, "other",
            "accepted value %d: WARN lines %s -> %s (expected +0)" % (val, wb, wa))


def main():
    if len(sys.argv) != 3 or sys.argv[2] not in ("run", "instcheck"):
        print(__doc__)
        sys.exit(2)
    base, mode = sys.argv[1], sys.argv[2]
    spec = RUN if mode == "run" else IC
    dm, plat = {}, {}
    for boot, (maxlen, phases) in spec.items():
        d = os.path.join(base, boot)
        if not os.path.isdir(d):
            chk(boot + ".dir", None, "missing", "no directory " + d)
            continue
        inst = " ".join(rd(os.path.join(d, "rs-instantiated.txt")))
        want = "numCallQueues=1, maxQueueLength=%d, handlerCount=10" % maxlen
        chk(boot + ".instantiated", (want in inst) if inst else None, "invalid", "want '%s' in Instantiated line" % want)
        al = " ".join(rd(os.path.join(d, "rs-allocator.txt")))
        chk(boot + ".allocator", ("UnpooledByteBufAllocator" in al) if al else None, "invalid", "allocator line: " + al[-90:])
        marks = {}
        for l in rd(os.path.join(d, "marks.txt")):
            m = re.match(r"MARK (\S+) epoch=([\d.]+)", l)
            if m:
                marks[m.group(1)] = float(m.group(2))
        samples = [kv(l) for l in rd(os.path.join(d, "samples.txt")) if l.startswith("JMX ")]
        mem = {}
        for l in rd(os.path.join(d, "mem.txt")):
            m = re.match(r"MEM (\S+) (.*)", l)
            if m:
                mem[m.group(1)] = kv(m.group(2))
        upd, warnl = {}, {}
        for l in rd(os.path.join(d, "updates.txt")):
            if l.startswith("UPDATE "):
                upd[l.split()[1]] = kv(l)
            elif l.startswith("WARNLINE "):
                warnl.setdefault(l.split()[1], []).append(l)
        if mode == "instcheck":
            for ph, val in IC_UPD.items():
                check_update(ph, val, upd, warnl)
        for ph, plo, phi, W, b2, kind, band, upv in phases:
            if upv is not None:
                check_update(ph, upv, upd, warnl)
            fs, ho = marks.get("FLOOD_START_" + ph), marks.get("HOLD_OFF_" + ph)
            if fs is None or ho is None:
                chk(ph + ".window", None, "missing", "no FLOOD_START/HOLD_OFF mark")
                continue
            win = [s for s in samples if fs + 20 <= float(s.get("epoch", 0)) < ho]
            qv = [x for x in (toint(s.get("numCallsInGeneralQueue")) for s in win) if x is not None]
            av = [x for x in (toint(s.get("numActiveGeneralHandler")) for s in win) if x is not None]
            mx = None
            if len(qv) < 10:
                chk(ph + ".plateau", None, "missing", "%d valid samples in window" % len(qv))
            else:
                mx = max(qv)
                ok = plo <= mx <= phi
                if ok:
                    cat = "-"
                elif kind in ("main", "online") and mx > phi:
                    cat = "refute"
                elif kind in ("bytecap", "c2"):
                    cat = "control"
                else:
                    cat = "other"   # O2 below 200 = not reloaded online; main below L = unexpected
                chk(ph + ".plateau", ok, cat, "max numCallsInGeneralQueue=%d expected [%d, %d] (%d valid samples, min %d)" % (
                    mx, plo, phi, len(qv), min(qv)))
                chk(ph + ".flat", min(qv) == mx, "refute" if kind in ("main", "online") else "other",
                    "min %d == max %d over the window (no growth while refusing)" % (min(qv), mx))
                plat[ph] = mx
            chk(ph + ".active", (max(av) == 10) if av else None, "invalid", "max numActiveGeneralHandler=%s expected 10" % (max(av) if av else "NA"))
            ql = rd(os.path.join(d, "qf-%s.out" % ph))
            fin = [l for l in ql if l.startswith("QF FINAL")]
            if not fin:
                chk(ph + ".client", None, "missing", "no QF FINAL line")
            else:
                f = kv(fin[-1])
                sent, ok_, rj, tb, dr, ot = (toint(f.get(k)) for k in ("sent", "done_ok", "rejected_tooBig", "tooBig_bytes", "dropped", "other"))
                exp_sent = W * (2 if b2 else 1)
                chk(ph + ".client.sent", sent == exp_sent, "invalid", "sent=%s expected %d" % (sent, exp_sent))
                if mx is not None and ok_ is not None:
                    # more admitted than the limit allows WHILE refusing = count not enforced; with no refusal at all
                    # the limit was never reached (hold failed / drained): notreached below, not a refutation
                    cat = "refute" if (kind in ("main", "online") and ok_ > phi + 10 and (rj or 0) > 0) else ("control" if kind in ("bytecap", "c2") else "other")
                    chk(ph + ".client.ok", ok_ == mx + 10, cat, "done_ok=%s expected plateau+10=%d" % (ok_, mx + 10))
                elif ok_ is None:
                    chk(ph + ".client.ok", None, "missing", "done_ok missing")
                cnt = (rj - tb) if (rj is not None and tb is not None) else None
                if None in (sent, ok_, cnt, tb):
                    chk(ph + ".client.refusals", None, "missing", "counts missing")
                elif kind == "bytecap":
                    chk(ph + ".client.refusals", tb == sent - ok_ and cnt == 0, "control",
                        "byte refusals=%d expected %d, count refusals=%d expected 0" % (tb, sent - ok_, cnt))
                elif kind == "c2":
                    chk(ph + ".client.refusals", rj == 0, "control", "refusals=%d expected 0 (offered load below the cap)" % rj)
                else:
                    if cnt == 0 and tb == 0:
                        chk(ph + ".client.refusals", False, "notreached", "no refusal: limit never reached")
                    else:
                        chk(ph + ".client.refusals", cnt == sent - ok_, "other", "count refusals=%d expected sent-ok=%d" % (cnt, sent - ok_))
                        chk(ph + ".client.bytecap", tb == 0, "bytecap", "byte refusals=%d expected 0" % tb)
                chk(ph + ".client.other", (dr == 0 and ot == 0) if dr is not None and ot is not None else None, "other",
                    "dropped=%s other=%s expected 0/0" % (dr, ot))
                if b2:
                    bb = [kv(l) for l in ql if l.startswith("QF BURST2_BEFORE")]
                    h40 = [kv(l) for l in ql if l.startswith("QF HOLD") and " t=40 " in l]
                    if not bb or not h40:
                        chk(ph + ".rising", None, "missing", "no BURST2_BEFORE or HOLD t=40 line")
                    else:
                        r0, r1 = toint(bb[-1].get("rejected_tooBig")), toint(h40[-1].get("rejected_tooBig"))
                        chk(ph + ".rising", (r1 - r0 == W) if r0 is not None and r1 is not None else None,
                            "refute" if kind in ("main", "online") else "control",
                            "refusals %s -> %s across the second burst (expected +%d)" % (r0, r1, W))
            b0, p = mem.get(ph + ".B0", {}), mem.get(ph + ".P", {})
            i0, i1 = toint(b0.get("nmtInternalKB")), toint(p.get("nmtInternalKB"))
            y0, y1 = toint(b0.get("bytesB")), toint(p.get("bytesB"))
            if None in (i0, i1, y0, y1):
                chk(ph + ".memory", None, "missing", "NMT Internal B0=%s P=%s, [B B0=%s P=%s" % (
                    b0.get("nmtInternalKB"), p.get("nmtInternalKB"), b0.get("bytesB"), p.get("bytesB")))
                continue
            dint, dbb = (i1 - i0) * 1024, y1 - y0
            dm[ph] = dint + dbb
            ht0, ht1 = toint(b0.get("histTotal")), toint(p.get("histTotal"))
            chk(ph + ".memory", band[0] * MIB <= dm[ph] <= band[1] * MIB, "other",
                "dM=%.1f MiB (dInt %.1f + d[B %.1f) band [%d, %d] MiB; recorded only: dHistTotal=%s MiB" % (
                    dm[ph] / MIB, dint / MIB, dbb / MIB, band[0], band[1],
                    "%.1f" % ((ht1 - ht0) / MIB) if ht0 is not None and ht1 is not None else "NA"))
            if ph in plat and plat[ph] > 0:
                r = dm[ph] / (plat[ph] * V)
                chk(ph + ".ratio", 0.8 <= r <= 3.0, "other", "dM/(plateau x V)=%.3f band [0.8, 3] (per held call %.3f x V)" % (
                    r, dm[ph] / ((plat[ph] + 10) * V)))
    if mode == "run":
        if "M1000" in dm and "M250" in dm and dm["M250"] > 0:
            r = dm["M1000"] / dm["M250"]
            chk("scale.M1000/M250", 3 <= r <= 5, "other", "dM ratio %.3f band [3, 5]" % r)
        else:
            chk("scale.M1000/M250", None, "missing", "dM missing")
        if "O3" in dm and "O2" in dm:
            chk("rel.O3~O2", abs(dm["O3"] - dm["O2"]) <= 0.2 * dm["O2"] + 8 * MIB, "other",
                "dM %.1f vs %.1f MiB" % (dm["O3"] / MIB, dm["O2"] / MIB))
        else:
            chk("rel.O3~O2", None, "missing", "dM missing")
        if "M1000" in dm and "M50" in dm and "C2" in dm:
            flat = dm["M1000"] - dm["M50"] < 25 * MIB
            c2flat = dm["C2"] < 25 * MIB
            chk("flat.M1000-M50", not flat, "invalid" if c2flat else "refute",
                "dM(M1000)-dM(M50)=%.1f MiB (>= 25 expected); C2 dM=%.1f MiB" % ((dm["M1000"] - dm["M50"]) / MIB, dm["C2"] / MIB))
        else:
            chk("flat.M1000-M50", None, "missing", "dM missing")
    for cid, st, cat, det in results:
        print("CHECK %s %s %s %s" % (cid, st, cat, det))
    fails = [r for r in results if r[1] == "FAIL"]
    miss = [r for r in results if r[1] == "MISSING"]
    print("SUMMARY pass=%d fail=%d missing=%d" % (sum(1 for r in results if r[1] == "PASS"), len(fails), len(miss)))
    if any(r[2] == "refute" for r in fails):
        v = "Refuted - " + "; ".join(r[0] for r in fails if r[2] == "refute")
    elif miss or any(r[2] in ("control", "invalid", "bytecap", "notreached") for r in fails):
        v = "Not confirmed - " + "; ".join(r[0] for r in miss + [f for f in fails if f[2] in ("control", "invalid", "bytecap", "notreached")])
    elif fails:
        v = "Partial - caps (fails: " + "; ".join(r[0] for r in fails) + ")"
    else:
        v = "Confirmed - caps"
    print("CLUSTER VERDICT: " + v)


if __name__ == "__main__":
    main()

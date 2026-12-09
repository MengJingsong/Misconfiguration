#!/usr/bin/env python3
"""Stage-4 o51 cluster-tier analysis (B3f/B3g as amended A6-A9, 2026-12-08). Part of the frozen design.

Usage: analyze_cluster.py <out-dir> run|instcheck
  <out-dir> holds one sub-directory per boot (run: K0 K1 K2 K3; instcheck: IC) as written by cluster-run.sh:
  marks.txt, samples.txt (1-s JMX), mem.txt, updates.txt, qf-<phase>.out, rs-instantiated.txt, rs-allocator.txt.
Prints CHECK <id> <PASS|FAIL|MISSING> <category> <detail> lines, then CLUSTER VERDICT: ...
Frozen bands (VB = 131072 B value; N = E + 30 held calls = queued plateau E + 30 running handlers):
  plateau   max numCallsInGeneralQueue over the non-NA 1-s samples in [FLOOD_START+20 s, HOLD_OFF) == E exactly
            (one connection = one Netty event-loop thread dispatches, so no soft-check race; >= 10 valid samples)
  client    QF FINAL done_ok == N, rejected_tooBig == n - N, tooBig_bytes == 0, dropped == 0, other == 0
  active    max numActiveGeneralHandler in the window == 30 (validity, B3g)
  memory    dInt = NMT Internal committed (P) - (B0), KB resolution: 0.9*N*VB - 8 MiB <= dInt <= 2.4*N*VB + 8 MiB
            (unpooled direct frames: 1x frame to one power-of-two cumulation buffer per held frame; 8 MiB JVM noise)
  relation  refused-online phase vs its reference with the same expected count:
            |dInt(x) - dInt(ref)| <= 0.2*dInt(ref) + 8 MiB   (C2~C1, C2a~C0, C2b~C0, C4c~C4b; instcheck ic2~ic1)
  updates   reload line +1 per update_config (validity); WARN +1 naming the value and capacity 250 for a refused
            value (> 250), +0 for an accepted value
  boot      Instantiated default.FPBQ.Fifo ... numCallQueues=3, maxQueueLength=<expected>, handlerCount=30, and the
            UnpooledByteBufAllocator line (validity)
Categories: refute (B3g refuted rows), control (C3 positive control did not exceed 750: Not confirmed), invalid
  (validity: Not confirmed), bytecap (byte-cap rejections: Not confirmed), other (Partial), missing (Not confirmed).
Histogram Total, [B, VmRSS and queueSize are recorded only.
"""
import os
import re
import sys

MIB = 1 << 20
VB = 131072
RUN = {
    "K0": (100, [("C0", 300, 4000, None), ("C1", 750, 4000, 250), ("C2", 750, 4000, 1000)]),
    "K1": (100, [("C2a", 300, 4000, 251), ("C2b", 300, 4000, 1000)]),
    "K2": (1000, [("C3", 3000, 4000, None)]),
    "K3": (50, [("C4a", 150, 4000, None), ("C4b", 750, 4000, 250), ("C4c", 750, 4000, 251)]),
}
RUN_REL = [("C2", "C1"), ("C2a", "C0"), ("C2b", "C0"), ("C4c", "C4b")]
REFUSED = {"C2", "C2a", "C2b", "C4c", "ic2"}
IC = {"IC": (100, [("ic1", 300, 400, None), ("ic2", 300, 400, 1000)])}
IC_REL = [("ic2", "ic1")]
results = []


def chk(cid, ok, cat, detail):
    results.append((cid, "MISSING" if ok is None else ("PASS" if ok else "FAIL"), cat if ok is None or not ok else "-", detail))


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


def main():
    if len(sys.argv) != 3 or sys.argv[2] not in ("run", "instcheck"):
        print(__doc__)
        sys.exit(2)
    base, mode = sys.argv[1], sys.argv[2]
    spec, rel = (RUN, RUN_REL) if mode == "run" else (IC, IC_REL)
    dint = {}
    for boot, (maxlen, phases) in spec.items():
        d = os.path.join(base, boot)
        if not os.path.isdir(d):
            chk(boot + ".dir", None, "missing", "no directory " + d)
            continue
        inst = " ".join(rd(os.path.join(d, "rs-instantiated.txt")))
        want = "numCallQueues=3, maxQueueLength=%d, handlerCount=30" % maxlen
        chk(boot + ".instantiated", (want in inst) if inst else None, "invalid", "want '%s' in Instantiated line" % want)
        al = " ".join(rd(os.path.join(d, "rs-allocator.txt")))
        chk(boot + ".allocator", ("UnpooledByteBufAllocator" in al) if al else None, "invalid", "allocator line: " + al[-90:])
        marks = {}
        for l in rd(os.path.join(d, "marks.txt")):
            m = re.match(r"MARK (\S+) epoch=([\d.]+)", l)
            if m:
                marks[m.group(1)] = float(m.group(2))
        samples = []
        for l in rd(os.path.join(d, "samples.txt")):
            if l.startswith("JMX "):
                samples.append(kv(l))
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
        for ph, E, n, upv in phases:
            N = E + 30
            # update checks
            if upv is not None:
                u = upd.get(ph)
                if u is None:
                    chk(ph + ".update", None, "missing", "no UPDATE line")
                else:
                    rb, ra = toint(u.get("reloadLinesBefore")), toint(u.get("reloadLinesAfter"))
                    chk(ph + ".reload", None if rb is None or ra is None else ra == rb + 1, "invalid",
                        "reload lines %s -> %s (expected +1)" % (rb, ra))
                    wb, wa = toint(u.get("warnLinesBefore")), toint(u.get("warnLinesAfter"))
                    if upv > 250:
                        txt = " ".join(warnl.get(ph, []))
                        good = (wa == (wb or 0) + 1) and ("Requested soft limit %d exceeds queue hard limit/capacity 250" % upv in txt)
                        chk(ph + ".warn", None if wb is None or wa is None else good, "other",
                            "refused value %d: WARN lines %s -> %s, text %s" % (upv, wb, wa, txt[-160:] or "none"))
                    else:
                        chk(ph + ".nowarn", None if wb is None or wa is None else wa == wb, "other",
                            "accepted value %d: WARN lines %s -> %s (expected +0)" % (upv, wb, wa))
            # window
            fs, ho = marks.get("FLOOD_START_" + ph), marks.get("HOLD_OFF_" + ph)
            if fs is None or ho is None:
                chk(ph + ".window", None, "missing", "no FLOOD_START/HOLD_OFF mark")
                continue
            win = [s for s in samples if fs + 20 <= float(s.get("epoch", 0)) < ho]
            qv = [toint(s.get("numCallsInGeneralQueue")) for s in win]
            qv = [x for x in qv if x is not None]
            av = [toint(s.get("numActiveGeneralHandler")) for s in win]
            av = [x for x in av if x is not None]
            if len(qv) < 10:
                chk(ph + ".plateau", None, "missing", "%d valid samples in window" % len(qv))
            else:
                mx = max(qv)
                if mx == E:
                    cat = "-"
                elif ph in REFUSED and mx > E:
                    cat = "refute"
                elif ph == "C3" and mx <= 750:
                    cat = "control"
                elif ph in ("C1", "C4b") and mx < 750:
                    cat = "refute"
                else:
                    cat = "other"
                chk(ph + ".plateau", mx == E, cat, "max numCallsInGeneralQueue=%d expected %d (%d valid samples, min %d)" % (mx, E, len(qv), min(qv)))
            chk(ph + ".active", (max(av) == 30) if av else None, "invalid", "max numActiveGeneralHandler=%s expected 30" % (max(av) if av else "NA"))
            # client
            fin = [l for l in rd(os.path.join(d, "qf-%s.out" % ph)) if l.startswith("QF FINAL")]
            if not fin:
                chk(ph + ".client", None, "missing", "no QF FINAL line")
            else:
                f = kv(fin[-1])
                ok_, rj, tb, dr, ot = (toint(f.get(k)) for k in ("done_ok", "rejected_tooBig", "tooBig_bytes", "dropped", "other"))
                cat = "refute" if (ph in REFUSED and ok_ is not None and ok_ > N) else "other"
                if ph == "C3" and ok_ is not None and ok_ <= 780:
                    cat = "control"
                chk(ph + ".client.ok", ok_ == N, cat, "done_ok=%s expected %d" % (ok_, N))
                chk(ph + ".client.rejected", rj == n - N, "other", "rejected_tooBig=%s expected %d" % (rj, n - N))
                chk(ph + ".client.bytecap", tb == 0, "bytecap", "tooBig_bytes=%s expected 0" % tb)
                chk(ph + ".client.other", dr == 0 and ot == 0, "other", "dropped=%s other=%s expected 0/0" % (dr, ot))
            # memory
            b0, p = mem.get(ph + ".B0", {}), mem.get(ph + ".P", {})
            i0, i1 = toint(b0.get("nmtInternalKB")), toint(p.get("nmtInternalKB"))
            if i0 is None or i1 is None:
                chk(ph + ".memory", None, "missing", "NMT Internal B0=%s P=%s" % (b0.get("nmtInternalKB"), p.get("nmtInternalKB")))
            else:
                di = (i1 - i0) * 1024
                dint[ph] = di
                lo, hi = 0.9 * N * VB - 8 * MIB, 2.4 * N * VB + 8 * MIB
                ht0, ht1 = toint(b0.get("histTotal")), toint(p.get("histTotal"))
                chk(ph + ".memory", lo <= di <= hi, "other",
                    "dInt=%.1f MiB band [%.1f, %.1f] MiB, per held call %.3f x VB (N=%d); recorded only: dHistTotal=%s MiB" % (
                        di / MIB, lo / MIB, hi / MIB, di / (N * VB), N,
                        "%.1f" % ((ht1 - ht0) / MIB) if ht0 is not None and ht1 is not None else "NA"))
    for x, ref in rel:
        if x in dint and ref in dint:
            a, b = dint[x], dint[ref]
            chk("rel.%s~%s" % (x, ref), abs(a - b) <= 0.2 * b + 8 * MIB, "other",
                "dInt %.1f vs %.1f MiB (allowed |diff| <= %.1f MiB)" % (a / MIB, b / MIB, (0.2 * b + 8 * MIB) / MIB))
        else:
            chk("rel.%s~%s" % (x, ref), None, "missing", "dInt missing")
    for cid, st, cat, det in results:
        print("CHECK %s %s %s %s" % (cid, st, cat, det))
    fails = [r for r in results if r[1] == "FAIL"]
    miss = [r for r in results if r[1] == "MISSING"]
    print("SUMMARY pass=%d fail=%d missing=%d" % (sum(1 for r in results if r[1] == "PASS"), len(fails), len(miss)))
    if any(r[2] == "refute" for r in fails):
        v = "Refuted - " + "; ".join(r[0] for r in fails if r[2] == "refute")
    elif miss or any(r[2] in ("control", "invalid", "bytecap") for r in fails):
        v = "Not confirmed - " + "; ".join(r[0] for r in miss + [f for f in fails if f[2] in ("control", "invalid", "bytecap")])
    elif fails:
        v = "Partial - caps (fails: " + "; ".join(r[0] for r in fails) + ")"
    else:
        v = "Confirmed - caps"
    print("CLUSTER VERDICT: " + v)


if __name__ == "__main__":
    main()

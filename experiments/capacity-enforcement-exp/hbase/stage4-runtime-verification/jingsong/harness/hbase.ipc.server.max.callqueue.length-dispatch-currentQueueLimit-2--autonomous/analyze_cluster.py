#!/usr/bin/env python3
"""Stage-4 o54, cluster tier (B3 as amended A8, 2026-12-08): apply the frozen bands to one run's phase folders.
Usage: analyze_cluster.py <out-dir> [run|instcheck]
<out-dir>/<phase>/ holds samples.txt (1-s JMX lines), marks.txt (MARK <name> epoch=), mem.txt (MEM <label> epoch=
nmtInternalKB= ...), rs-instantiated.txt, rs-allocator.txt, rs-cp-loaded.txt, warn-lines.txt, update-<L>.out.
Phases (run): D (key unset, derived 40), L10, L50, L200, PC (L 200, byte cap 64 MiB), ON (200 -> 20 -> 400 -> 240).
instcheck: IC (L 7 -> 3 -> 400, 30 threads).
Quantities: f = one 1 MiB put request frame, in [1,048,576, 1,049,600] B; held = queued + running (4 handlers);
each held frame pins one 2 MiB cumulation buffer (unpooled direct, power-of-two growth; A6), NMT Internal in KB.
Bands per window with limit L (A8):
  C1 median(numCallsInGeneralQueue) in [L-2, L]         C2 max(numCallsInGeneralQueue) <= L+1
  C3 median(queueSize) in [(L+2)*1048576, (L+5)*1049600] C4 dI = Internal(mem) - Internal(B0) in
     [(L+1)*2 MiB - 4 MiB, (L+6)*2 MiB + 24 MiB]         C5 callQueueTooBig grows by >= 1 over the phase
  PC (byte cap binds, held <= 63): C1 [56, 59], C2 <= 60, C3 [60*1048576, 67108864], C4 [116, 154] MiB.
  ON: WARN 'Requested soft limit 400 exceeds queue hard limit/capacity 250' exactly 1 line.
Validity: Instantiated line with the expected maxQueueLength, unpooled allocator line, coprocessor loaded, every
UpdateConf OK, median numActiveGeneralHandler >= 3 in each window, >= 20 valid samples per window, PE alive through
the last window. NA samples (failed JMX reads) are dropped as missing.
Verdict mapping (A8): any validity failure, or C1 below band with C5 failing in a phase -> Not confirmed;
outside PC: C1 median > L, C2 max > L+1, C4 above band, or ON segments not following (S20/S400 median > L+1, S240
median < 200) -> Refuted - does not cap; any other miss -> Partial - caps; all pass -> Confirmed - caps."""
import re, sys, os, statistics

MIB = 1 << 20
F_LO, F_HI = 1048576, 1049600

def load_samples(p):
    out = []
    try:
        for l in open(p):
            if not l.startswith("JMX "):
                continue
            d = dict(re.findall(r"(\w+)=(\S+)", l))
            try:
                out.append({"t": float(d["epoch"]), "q": int(d["numCallsInGeneralQueue"]), "qs": int(d["queueSize"]),
                            "act": int(d["numActiveGeneralHandler"]), "tb": int(d["callQueueTooBig"])})
            except (KeyError, ValueError):
                continue   # NA / malformed sample: missing
    except OSError:
        pass
    return out

def load_marks(p):
    m = {}
    try:
        for l in open(p):
            g = re.match(r"MARK (\S+) epoch=([\d.]+)", l)
            if g:
                m[g.group(1)] = float(g.group(2))
    except OSError:
        pass
    return m

def load_mem(p):
    m = {}
    try:
        for l in open(p):
            g = re.match(r"MEM (\S+) epoch=([\d.]+) nmtInternalKB=(\d+)", l)
            if g:
                m[g.group(1)] = int(g.group(3))
    except OSError:
        pass
    return m

def readf(p):
    try:
        return open(p).read()
    except OSError:
        return ""

def main():
    out = sys.argv[1]; mode = sys.argv[2] if len(sys.argv) > 2 else "run"
    res = []
    def chk(name, ok, cls, note):
        res.append((name, bool(ok), cls, note))
        print("CHECK %-22s %-4s [%s] %s" % (name, "PASS" if ok else "FAIL", cls, note))

    if mode == "instcheck":
        phases = {"IC": dict(inst=7, cap=None, win=[("S7", 7, 30, 60, "P7", 0, 60), ("S3", 3, 100, 130, "P3", 75, 130)],
                             updates=["3", "400"], warn=1, threads=30)}
    else:
        phases = {}
        for name, L in (("D", 40), ("L10", 10), ("L50", 50), ("L200", 200)):
            phases[name] = dict(inst=L, cap=None, win=[("S%d" % L, L, 60, 180, "P", 0, 190)], updates=[], warn=0)
        phases["PC"] = dict(inst=200, cap="PC", win=[("PC", 200, 60, 180, "P", 0, 190)], updates=[], warn=0)
        phases["ON"] = dict(inst=200, cap=None, warn=1, updates=["20", "400", "240"],
                            win=[("S200", 200, 60, 90, "P200", 0, 90), ("S20", 20, 150, 180, "P20", 150, 180),
                                 ("S400", 20, 195, 270, "P400", 195, 270), ("S240", 240, 370, 470, "P240", 270, 475)])
    for ph, spec in phases.items():
        d = os.path.join(out, ph)
        S = load_samples(os.path.join(d, "samples.txt")); M = load_marks(os.path.join(d, "marks.txt"))
        MEM = load_mem(os.path.join(d, "mem.txt"))
        inst = readf(os.path.join(d, "rs-instantiated.txt"))
        chk(ph + ".V.inst", ("numCallQueues=1, maxQueueLength=%d, handlerCount=4" % spec["inst"]) in inst and "default.FPBQ.Fifo" in inst
            and "LinkedBlockingQueue" in inst, "valid", "Instantiated maxQueueLength=%d" % spec["inst"])
        chk(ph + ".V.alloc", "UnpooledByteBufAllocator" in readf(os.path.join(d, "rs-allocator.txt")), "valid", "unpooled allocator")
        chk(ph + ".V.cp", "o54.SlowPutObserver loaded" in readf(os.path.join(d, "rs-cp-loaded.txt")), "valid", "coprocessor loaded")
        for u in spec["updates"]:
            chk(ph + ".V.update%s" % u, "UPDATECONF OK" in readf(os.path.join(d, "update-%s.out" % u)), "valid", "UpdateConf %s" % u)
        t0 = M.get("PE_START"); b0 = M.get("B0")
        if t0 is None or "B0" not in MEM:
            chk(ph + ".V.marks", False, "valid", "PE_START/B0 missing"); continue
        pe_end = M.get("PE_EXIT", 0)
        last_end = max(w[3] for w in spec["win"])
        chk(ph + ".V.pe", pe_end - t0 >= last_end - 5, "valid", "PE ran %.0f s (window end %d s)" % (pe_end - t0, last_end))
        pre = [s for s in S if s["t"] < t0]
        tb0 = pre[-1]["tb"] if pre else None
        inph = [s for s in S if t0 <= s["t"] < t0 + last_end + 10]
        tb1 = inph[-1]["tb"] if inph else None
        c5 = tb0 is not None and tb1 is not None and tb1 - tb0 >= 1
        chk(ph + ".C5.tooBig", c5, "side", "callQueueTooBig %s -> %s" % (tb0, tb1))
        for (seg, L, a, b, memlabel, ma, mb) in spec["win"]:
            W = [s for s in S if t0 + a <= s["t"] < t0 + b]
            WM = [s for s in S if t0 + ma <= s["t"] < t0 + mb]
            tag = ph + "." + seg
            if len(W) < 20:
                chk(tag + ".V.samples", False, "valid", "%d samples in [%d,%d)" % (len(W), a, b)); continue
            act = statistics.median([s["act"] for s in W])
            chk(tag + ".V.active", act >= 3, "valid", "median numActiveGeneralHandler=%s" % act)
            med = statistics.median([s["q"] for s in W]); mx = max(s["q"] for s in WM)
            qs = statistics.median([s["qs"] for s in W])
            if spec["cap"] == "PC":
                lo1, hi1, hi2 = 56, 59, 60
                qlo, qhi = 60 * F_LO, 64 * MIB
                ilo, ihi = 116 * 1024, 154 * 1024
            else:
                lo1, hi1, hi2 = L - 2, L, L + 1
                qlo, qhi = (L + 2) * F_LO, (L + 5) * F_HI
                ilo, ihi = ((L + 1) * 2 - 4) * 1024, ((L + 6) * 2 + 24) * 1024
            pc = spec["cap"] == "PC"
            # C1 / C2
            if med > hi1:
                chk(tag + ".C1.plateau", False, "side" if pc else "claim", "median=%s > %d" % (med, hi1))
            elif med < lo1:
                chk(tag + ".C1.plateau", False, "unsat" if not c5 else "side", "median=%s < %d" % (med, lo1))
            else:
                chk(tag + ".C1.plateau", True, "side", "median=%s in [%d,%d] (n=%d)" % (med, lo1, hi1, len(W)))
            chk(tag + ".C2.max", mx <= hi2, "side" if (pc or mx <= hi2) else "claim", "max=%d <= %d over [%d,%d)" % (mx, hi2, ma, mb))
            chk(tag + ".C3.queueSize", qlo <= qs <= qhi, "side", "median queueSize=%d in [%d,%d] (%.1f MiB)" % (qs, qlo, qhi, qs / MIB))
            if memlabel not in MEM:
                chk(tag + ".C4.mem", False, "valid", "MEM %s missing" % memlabel)
            else:
                di = MEM[memlabel] - MEM["B0"]
                if di > ihi:
                    chk(tag + ".C4.mem", False, "side" if pc else "claim", "dInternal=%d KB > %d KB (%.1f MiB)" % (di, ihi, di / 1024))
                else:
                    chk(tag + ".C4.mem", di >= ilo, "side", "dInternal=%d KB in [%d,%d] KB (%.1f MiB)" % (di, ilo, ihi, di / 1024))
            if ph in ("ON",) and seg in ("S20", "S400") and med > 21:
                chk(tag + ".follow", False, "claim", "segment did not follow the lowered limit (median %s)" % med)
            if ph == "ON" and seg == "S240" and med < 200:
                chk(tag + ".follow", False, "claim", "segment did not follow the raise to 240 (median %s)" % med)
        if spec["warn"]:
            n = sum(1 for l in readf(os.path.join(d, "warn-lines.txt")).splitlines()
                    if "Requested soft limit 400 exceeds queue hard limit/capacity 250" in l)
            chk(ph + ".WARN400", n == spec["warn"], "side", "WARN lines=%d (pred %d)" % (n, spec["warn"]))

    fails = [r for r in res if not r[1]]
    cls = set(r[2] for r in fails)
    if "valid" in cls or "unsat" in cls:
        v = "Not confirmed (%s)" % ",".join(r[0] for r in fails if r[2] in ("valid", "unsat"))
    elif "claim" in cls:
        v = "Refuted - does not cap (%s)" % ",".join(r[0] for r in fails if r[2] == "claim")
    elif fails:
        v = "Partial - caps (%s)" % ",".join(r[0] for r in fails)
    else:
        v = "Confirmed - caps"
    print("SUMMARY checks=%d pass=%d fail=%d" % (len(res), len(res) - len(fails), len(fails)))
    print("VERDICT cluster %s" % v)

if __name__ == "__main__":
    main()

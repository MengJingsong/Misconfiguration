#!/usr/bin/env python3
"""Stage-4 order 36: evaluate the FROZEN bands of case-amended.md (A3 unit, A8 cluster) on run-1 readings.

usage: analyze.py unit <unit-O36.txt>
       analyze.py cluster <out-dir containing run-<label>/>
Prints one line per band: PASS/MISS, the reading and the band; then the verdict row the bands select.
"""
import os
import re
import statistics
import sys

MIB = 1 << 20
T_CL, P_CL = 3, 53
LAB_ON = {"A16": 16, "A64": 64, "A1024": 1024, "A4096": 4096}
LAB_OFF = {16: "C1-16", 64: "C1-64", 1024: "C1-1024", 4096: "C1-4096"}
WINDOW = ["S%d" % k for k in range(4, 13)]  # scheduled at 60..180 s


class Bands:
    def __init__(self):
        self.rows = []

    def check(self, name, ok, reading, band, core=True):
        self.rows.append((name, bool(ok), reading, band, core))
        print("%-4s %-44s reading=%s band=%s" % ("PASS" if ok else "MISS", name, reading, band))
        return ok

    def all_ok(self):
        return all(r[1] for r in self.rows)


def kv(parts):
    d = {}
    for p in parts:
        if "=" in p:
            k, v = p.split("=", 1)
            d[k] = v
    return d


def unit(path):
    b = Bands()
    lines = [l.rstrip("\n").split("|") for l in open(path) if l.startswith("O36|")]
    H = None
    u0, u1, u2, u3, u4 = [], [], {}, None, {}
    for f in lines:
        tag = f[2]
        d = kv(f[3:])
        if tag == "U0":
            u0.append(d)
        elif tag == "U1" and "H" in d:
            H = int(d["H"])
        elif tag == "U1":
            d["kind"] = f[3]
            u1.append(d)
        elif tag == "U2":
            u2[(int(d["Q"]), d["phase"])] = d
        elif tag == "U3":
            u3 = d
        elif tag == "U4":
            u4[d["arm"]] = d
    print("H (block heapSize) =", H)
    # U0
    for d in u0:
        exp = 64 if d["key"] == "unset" else int(d["key"])
        caps = [int(x) for x in d["remainingCapacity"].split(",")]
        b.check("U0 key=%s queue capacity" % d["key"], d["queues"] == "3" and all(c == exp for c in caps),
                "queues=%s cap=%s" % (d["queues"], caps), "3 queues x %d" % exp)
    # U1
    ram_by_q = {}
    for d in u1:
        t, q, n = int(d["T"]), int(d["Q"]), int(d["N"])
        qs = [int(x) for x in d["queues"].split(",")]
        ram, failed, hs = int(d["ram"]), int(d["failed"]), int(d["heapSize"])
        nm = "U1 %s T=%d Q=%d" % (d["kind"], t, q)
        if d["kind"] == "arm":
            ram_by_q.setdefault(t, {})[q] = ram
            b.check(nm + " queues", all(x == q for x in qs), qs, "each == %d" % q)
            b.check(nm + " ramCache", ram == t * q, ram, "== %d" % (t * q))
            b.check(nm + " failedInserts", failed == n - t * q, failed, "== %d" % (n - t * q))
            b.check(nm + " heapSize", hs == t * q * H, hs, "== %d" % (t * q * H))
        else:
            b.check(nm + " queues", qs == [n], qs, "== [%d]" % n)
            b.check(nm + " ramCache", ram == n, ram, "== %d" % n)
            b.check(nm + " failedInserts", failed == 0, failed, "== 0")
            b.check(nm + " heapSize", hs == n * H, hs, "== %d" % (n * H))
    # U2
    for q in (16, 64, 1024):
        s, p3, g = u2.get((q, "stalled")), u2.get((q, "plus3Q")), u2.get((q, "gateopen"))
        if not (s and p3 and g):
            b.check("U2 Q=%d phases present" % q, False, "missing", "3 phases")
            continue
        b.check("U2 Q=%d stalled entered" % q, s.get("entered") == "true", s.get("entered"), "true")
        b.check("U2 Q=%d stalled (qsum,ram,failed,heap)" % q,
                (int(s["qsum"]), int(s["ram"]), int(s["failed"]), int(s["heapSize"])) == (0, q, 0, q * H),
                (s["qsum"], s["ram"], s["failed"], s["heapSize"]), (0, q, 0, q * H))
        b.check("U2 Q=%d +3Q (qsum,ram,failed,heap)" % q,
                (int(p3["qsum"]), int(p3["ram"]), int(p3["failed"]), int(p3["heapSize"])) == (q, 2 * q, 2 * q, 2 * q * H),
                (p3["qsum"], p3["ram"], p3["failed"], p3["heapSize"]), (q, 2 * q, 2 * q, 2 * q * H))
        b.check("U2 Q=%d gate open (ram,failed,heap,backingMap)" % q,
                (int(g["ram"]), int(g["failed"]), int(g["heapSize"]), int(g["backingMap"])) == (0, 2 * q, 0, 2 * q),
                (g["ram"], g["failed"], g["heapSize"], g["backingMap"]), (0, 2 * q, 0, 2 * q))
    # U3
    if u3:
        mx, fl = int(u3["maxRam"]), int(u3["failed"])
        b.check("U3 max sampled ramCache", 195 <= mx <= 395, mx, "[195, 395]")
        b.check("U3 failedInserts", fl > 0, fl, "> 0")
    else:
        b.check("U3 present", False, "missing", "")
    # U4
    for arm, q in (("Q16", 16), ("Q1024", 1024)):
        d = u4.get(arm)
        if not d:
            b.check("U4 %s present" % arm, False, "missing", "")
            continue
        n = int(d["N"])
        lo, hi = 3 * q * 8208 - 2 * MIB, 3 * q * 10240 + 2 * MIB
        b.check("U4 %s live RAMQueueEntry" % arm, int(d["after_rqe"]) == 3 * q, d["after_rqe"], "== %d" % (3 * q))
        b.check("U4 %s ramCache" % arm, int(d["ram"]) == 3 * q, d["ram"], "== %d" % (3 * q))
        b.check("U4 %s failedInserts" % arm, int(d["failed"]) == n - 3 * q, d["failed"], "== %d" % (n - 3 * q))
        b.check("U4 %s live-heap delta" % arm, lo <= int(d["dTotal"]) <= hi, d["dTotal"], "[%d, %d]" % (lo, hi))
    # verdict (B2g as amended A3)
    refuted = False
    for t, m in ram_by_q.items():
        for q, r in m.items():
            if r > t * (2 * q + 1):
                refuted = True
        if len(m) >= 2 and m.get(16) == m.get(1024):
            refuted = True
    if u3 and int(u3["maxRam"]) > 395:
        refuted = True
    invalid = any(not r[1] for r in b.rows if "entered" in r[0] or "present" in r[0])
    if invalid:
        v = "Invalid (setup did not reach the stall point / part missing)"
    elif refuted:
        v = "Refuted (a count above its bound, or flat across Q)"
    elif b.all_ok():
        v = "Confirmed - caps (every frozen unit band met)"
    else:
        v = "Partial (direction holds, a frozen band missed)"
    print("UNIT VERDICT ROW:", v, "| bands %d, missed %d" % (len(b.rows), sum(1 for r in b.rows if not r[1])))
    return b


def load_samples(d):
    rows = {}
    p = os.path.join(d, "samples.tsv")
    if not os.path.exists(p):
        return None
    with open(p) as fh:
        hdr = fh.readline().rstrip("\n").split("\t")
        for line in fh:
            f = line.rstrip("\n").split("\t")
            r = dict(zip(hdr, f))
            rows[r["tag"]] = r
    return rows


def num(x):
    try:
        return float(x)
    except Exception:
        return None


def cluster(outdir):
    b = Bands()
    med_total_off = {}
    for q, lab in LAB_OFF.items():
        s = load_samples(os.path.join(outdir, "run-" + lab))
        if s is None:
            print("note: control run %s missing" % lab)
            continue
        w = [num(s[t]["total_bytes"]) for t in WINDOW if t in s]
        med_total_off[q] = statistics.median(w)
        cnt = [num(s[t]["rqe"]) for t in WINDOW if t in s]
        print("C1 %s (recorded only): median RAMQueueEntry=%s max=%s median Total=%d failed S12=%s"
              % (lab, statistics.median(cnt), max(num(s[t]["rqe"]) for t in s), med_total_off[q],
                 s.get("S12", {}).get("failed")))
    meds = {}
    for lab, q in LAB_ON.items():
        rd = os.path.join(outdir, "run-" + lab)
        s = load_samples(rd)
        if s is None:
            b.check("%s present" % lab, False, "missing", "")
            continue
        bound = T_CL * (2 * q + 1) + P_CL
        allc = [num(s[t]["rqe"]) for t in sorted(s, key=lambda x: int(x[1:]))]
        b.check("%s every sample RAMQueueEntry <= bound" % lab, max(allc) <= bound, int(max(allc)), "<= %d" % bound)
        w = [num(s[t]["rqe"]) for t in WINDOW if t in s]
        m = statistics.median(w)
        meds[q] = m
        b.check("%s median(60-180 s) RAMQueueEntry" % lab, T_CL * q <= m <= bound, m, "[%d, %d]" % (T_CL * q, bound))
        f1, f12 = num(s["S1"]["failed"]), num(s["S12"]["failed"])
        b.check("%s failed inserts rise in window (S12-S1)" % lab, f12 is not None and f1 is not None and f12 - f1 > 0,
                None if f12 is None or f1 is None else int(f12 - f1), "> 0")
        if q == 64:
            f0, f2 = num(s["S0"]["failed"]), num(s["S2"]["failed"])
            b.check("%s failed inserts rising within 30 s (S2-S0)" % lab, f2 is not None and f0 is not None and f2 - f0 > 0,
                    None if f2 is None else int(f2 - f0), "> 0")
        if q in med_total_off:
            tw = [num(s[t]["total_bytes"]) for t in WINDOW if t in s]
            e = statistics.median(tw) - med_total_off[q]
            lo, hi = m * 64000 - 48 * MIB, m * 72000 + 48 * MIB
            b.check("%s extra live heap vs C1" % lab, lo <= e <= hi, int(e), "[%d, %d]" % (lo, hi))
        else:
            b.check("%s extra live heap vs C1" % lab, False, "C1 missing", "")
        # validity
        txt = lambda n: open(os.path.join(rd, n)).read() if os.path.exists(os.path.join(rd, n)) else ""
        wl = txt("check-writerQLen.txt")
        b.check("%s validity: writerQLen=%d, 3 threads, offheap" % (lab, q),
                ("writerQLen=%d," % q) in wl and "writerThreadNum=3" in wl and "ioengine=offheap" in wl,
                "log line" if "writerQLen" in wl else "absent", "present")
        bm = txt("check-byteman.txt")
        b.check("%s validity: Byteman trigger injected" % lab,
                re.search(r"inserting trigger into org\.apache\.hadoop\.hbase\.io\.hfile\.bucket\.ByteBufferIOEngine\.write", bm) is not None,
                "yes" if "inserting trigger" in bm else "no", "present")
        ce = txt("conf-effective.txt")
        b.check("%s validity: allocator pool off" % lab, "hbase.server.allocator.pool.enabled = false" in ce,
                "false" if "pool.enabled = false" in ce else "not false", "false")
    for q, lab in LAB_OFF.items():
        rd = os.path.join(outdir, "run-" + lab)
        if not os.path.exists(rd):
            continue
        txt = lambda n: open(os.path.join(rd, n)).read() if os.path.exists(os.path.join(rd, n)) else ""
        wl, bm = txt("check-writerQLen.txt"), txt("check-byteman.txt")
        b.check("%s validity: writerQLen=%d" % (lab, q), ("writerQLen=%d," % q) in wl, "log line" if "writerQLen" in wl else "absent", "present")
        b.check("%s validity: no Byteman" % lab, "inserting trigger" not in bm, "none" if "inserting trigger" not in bm else "agent!", "none")
    # verdict (B3g as amended A8)
    over = any(not r[1] for r in b.rows if "every sample" in r[0])
    invalid = any(not r[1] for r in b.rows if "validity" in r[0] or "present" in r[0])
    flat = len(meds) == 4 and meds[4096] <= 2 * meds[64]
    never = all(not r[1] for r in b.rows if "rise in window" in r[0]) and \
        all(meds.get(q, 0) < T_CL * q for q in meds)
    if invalid:
        v = "Invalid (knob, agent or allocator setting not in effect, or a run missing)"
    elif over:
        v = "Refuted (a sample above T(2Q+1)+P: blocks pinned outside the bounded queues)"
    elif flat:
        v = "Refuted (agent-on counts flat across Q: another limit binds)"
    elif never:
        v = "Not confirmed (limit never reached)"
    elif b.all_ok():
        v = "Confirmed - caps (every frozen cluster band met)"
    else:
        v = "Partial (direction holds, a frozen band missed)"
    print("CLUSTER VERDICT ROW:", v, "| bands %d, missed %d" % (len(b.rows), sum(1 for r in b.rows if not r[1])))
    return b


if __name__ == "__main__":
    if sys.argv[1] == "unit":
        unit(sys.argv[2])
    else:
        cluster(sys.argv[2])

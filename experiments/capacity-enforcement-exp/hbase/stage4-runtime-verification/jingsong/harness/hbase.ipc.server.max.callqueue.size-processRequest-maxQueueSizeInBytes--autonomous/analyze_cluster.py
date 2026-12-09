#!/usr/bin/env python3
"""Stage-4 o55 cluster-tier analysis (B3f/B3g as amended A7-A8). Frozen with the design.
Usage: analyze_cluster.py <out-dir-with-arm-subdirs> [ARM=SIZE:LENGTH:C:T ...]
Default arms (B3b): C1=67108864:10000:8:12 C2=134217728:10000:8:12 C3=268435456:10000:8:12 C4=2147483648:10000:8:12
C5=2147483648:8:8:12. Per arm files: marks.txt, samples.txt (JMX every 1 s), mem.txt (MEM B0 / P / DRAIN),
cqload-main.out, cqload-warm.out, rs-conf-keys.txt.
Readings:
  plateau  = last JMX sample with all fields numeric (NA samples are skipped) and epoch in [LOAD_START+30, GATE_OFF);
             at least 5 such samples are required.
  admitted = numCallsInGeneralQueue + numActiveGeneralHandler at the plateau; Q = queueSize at the plateau.
  Qmax     = max queueSize over numeric samples in [GATE_ON, GATE_OFF].
  Qfinal   = queueSize of the last numeric sample with epoch >= DRAIN mark.
  dD       = (nmtInternalKB(P) - nmtInternalKB(B0)) * 1024   (NMT Internal committed; Netty no-cleaner direct memory).
  client   = the CQLOAD line of cqload-main.out (ok, byteCap, countCap, other); K = C*T.
Bands (SLO = 4194304, SHI = 4194816, MiB = 1048576):
  every arm: config keys as set; warm-up CQLOAD ok=8 others 0; Q in admitted*[SLO,SHI]; ok == admitted; other == 0;
             Qfinal == 0; dD in [admitted*8MiB - 8MiB, admitted*8MiB + 64MiB].
  byte-cap arm (LENGTH >= K, K*SLO > SIZE): N = SIZE // SHI; admitted in [N, N+7]; Qmax <= SIZE + 7*SHI;
             byteCap == K - admitted; countCap == 0.
  count-cap arm (LENGTH < K): admitted in [4+LENGTH, 4+LENGTH+7]; byteCap == 0; countCap == K - admitted.
  no-cap arm: admitted == K; byteCap == 0; countCap == 0.
  main series (C1..C4 present): dD C1 < C2 < C3 < C4; dD(C1) < 0.8 dD(C4).
Recorded only: heap (histTotal, [B), VmRSS, nettyDirectMemoryUsage, callQueueTooBig metric delta, plateau stability,
  dD per admitted call as a multiple of S (B3g row 4 note if > 2.5).
Verdict (B3g): Not confirmed (missing reading / invalid config / warm-up failed / other > 0 / C5 count cap not seen /
  C4 <= C3), Refuted (Qmax > L + 7S or no byte-cap rejection in C1-C3; resource flat dD(C1) >= 0.8 dD(C4)),
  Confirmed - caps (all bands PASS), else Partial - caps."""
import os, re, sys

MIB = 1048576
SLO, SHI = 4194304, 4194816
P = 8 * MIB
DEFAULT = "C1=67108864:10000:8:12 C2=134217728:10000:8:12 C3=268435456:10000:8:12 C4=2147483648:10000:8:12 C5=2147483648:8:8:12".split()
FIELDS = ["queueSize", "numCallsInGeneralQueue", "numActiveGeneralHandler", "callQueueTooBig", "nettyDirectMemoryUsage"]


def kv(line):
    return dict(re.findall(r"(\w[\w.]*)=(\S+)", line))


def num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def load_arm(d):
    r = {"err": []}
    p = os.path.join(d, "marks.txt")
    if not os.path.exists(p):
        r["err"].append("no marks.txt")
        return r
    marks = {}
    for l in open(p):
        m = re.match(r"MARK (\S+) epoch=([\d.]+)", l)
        if m:
            marks[m.group(1)] = float(m.group(2))
    r["marks"] = marks
    for k in ("GATE_ON", "LOAD_START", "GATE_OFF", "DRAIN"):
        if k not in marks:
            r["err"].append("mark %s missing" % k)
    samples = []
    p = os.path.join(d, "samples.txt")
    if os.path.exists(p):
        for l in open(p):
            if not l.startswith("JMX "):
                continue
            k = kv(l)
            vals = {f: num(k.get(f)) for f in FIELDS}
            e = num(k.get("epoch"))
            if e is None or any(v is None for v in vals.values()):
                continue  # failed / NA sample (e.g. right after a forced GC): skipped
            vals["epoch"] = e
            vals["vmrssKB"] = num(k.get("vmrssKB"))
            samples.append(vals)
    r["samples"] = samples
    mem = {}
    p = os.path.join(d, "mem.txt")
    if os.path.exists(p):
        for l in open(p):
            m = re.match(r"MEM (\S+) (.*)", l)
            if m:
                mem[m.group(1)] = {a: num(b) for a, b in kv(m.group(2)).items()}
    r["mem"] = mem
    for lab in ("B0", "P"):
        if lab not in mem or mem[lab].get("nmtInternalKB") is None:
            r["err"].append("MEM %s nmtInternalKB missing" % lab)
    cq = None
    p = os.path.join(d, "cqload-main.out")
    if os.path.exists(p):
        for l in open(p):
            if re.match(r"^\d+ CQLOAD ", l):
                cq = {a: int(b) for a, b in re.findall(r"(\w+)=(\d+)", l)}
    if cq is None:
        r["err"].append("no CQLOAD line in cqload-main.out")
    r["cq"] = cq
    r["firstByte"] = os.path.exists(p) and any(l.startswith("FIRST byteCap ") and "max.callqueue.size too small" in l for l in open(p))
    w = None
    p = os.path.join(d, "cqload-warm.out")
    if os.path.exists(p):
        for l in open(p):
            if re.match(r"^\d+ CQLOAD ", l):
                w = {a: int(b) for a, b in re.findall(r"(\w+)=(\d+)", l)}
    r["warm"] = w
    p = os.path.join(d, "rs-conf-keys.txt")
    r["conf"] = open(p).read() if os.path.exists(p) else ""
    return r


def analyze(name, size, length, C, T, r, out, notes):
    fails = []

    def band(label, ok, val):
        out.append("  %-4s %-48s %s  (%s)" % ("PASS" if ok else "FAIL", label, val, name))
        if not ok:
            fails.append(label)

    K = C * T
    if r["err"]:
        for e in r["err"]:
            out.append("  FAIL reading %s: %s" % (name, e))
        notes.append("%s:missing" % name)
        return None
    m = r["marks"]
    ok_conf = ("<name>hbase.ipc.server.max.callqueue.size</name><value>%d</value>" % size in r["conf"] and
               "<name>hbase.ipc.server.max.callqueue.length</name><value>%d</value>" % length in r["conf"])
    band("config keys as set", ok_conf, "size=%d length=%d" % (size, length))
    w = r["warm"]
    wok = w is not None and w.get("ok") == 8 and w.get("byteCap") == 0 and w.get("countCap") == 0 and w.get("other") == 0
    band("warm-up 8 ok", wok, w)
    if not ok_conf or not wok:
        notes.append("%s:invalid" % name)
    win = [s for s in r["samples"] if m["LOAD_START"] + 30 <= s["epoch"] < m["GATE_OFF"]]
    if len(win) < 5:
        out.append("  FAIL reading %s: only %d numeric plateau samples" % (name, len(win)))
        notes.append("%s:missing" % name)
        return None
    pl = win[-1]
    stable = all(s["queueSize"] == pl["queueSize"] and
                 s["numCallsInGeneralQueue"] + s["numActiveGeneralHandler"] == pl["numCallsInGeneralQueue"] + pl["numActiveGeneralHandler"]
                 for s in win)
    adm = int(pl["numCallsInGeneralQueue"] + pl["numActiveGeneralHandler"])
    Q = int(pl["queueSize"])
    hold = [s for s in r["samples"] if m["GATE_ON"] <= s["epoch"] <= m["GATE_OFF"]]
    Qmax = int(max(s["queueSize"] for s in hold)) if hold else -1
    fin = [s for s in r["samples"] if s["epoch"] >= m["DRAIN"]]
    Qfin = int(fin[-1]["queueSize"]) if fin else None
    dD = int((r["mem"]["P"]["nmtInternalKB"] - r["mem"]["B0"]["nmtInternalKB"]) * 1024)
    cq = r["cq"]
    band("Q in admitted*[SLO,SHI]", adm * SLO <= Q <= adm * SHI, "Q=%d admitted=%d" % (Q, adm))
    band("ok == admitted", cq["ok"] == adm, cq["ok"])
    band("other == 0", cq["other"] == 0, cq["other"])
    band("Qfinal == 0 (after drain)", Qfin == 0, Qfin)
    lo, hi = adm * P - 8 * MIB, adm * P + 64 * MIB
    band("dD in [adm*8MiB-8MiB, adm*8MiB+64MiB]", lo <= dD <= hi, "%d [%d,%d]" % (dD, lo, hi))
    if cq["other"] > 0:
        notes.append("%s:other" % name)
    kind = "count" if length < K else ("byte" if K * SLO > size else "none")
    if kind == "byte":
        N = size // SHI
        band("admitted in [N, N+7], N=%d" % N, N <= adm <= N + 7, adm)
        band("Qmax <= L + 7*S", Qmax <= size + 7 * SHI, Qmax)
        band("byteCap == K - admitted", cq["byteCap"] == K - adm, cq["byteCap"])
        band("countCap == 0", cq["countCap"] == 0, cq["countCap"])
        if Qmax > size + 7 * SHI or cq["byteCap"] == 0:
            notes.append("%s:nocap" % name)
    elif kind == "count":
        band("admitted in [4+len, 4+len+7]", 4 + length <= adm <= 4 + length + 7, adm)
        band("byteCap == 0", cq["byteCap"] == 0, cq["byteCap"])
        band("countCap == K - admitted", cq["countCap"] == K - adm, cq["countCap"])
        if not (4 + length <= adm <= 4 + length + 7):
            notes.append("%s:knowncap-not-seen" % name)
    else:
        band("admitted == K", adm == K, adm)
        band("byteCap == 0", cq["byteCap"] == 0, cq["byteCap"])
        band("countCap == 0", cq["countCap"] == 0, cq["countCap"])
    b0, pm = r["mem"]["B0"], r["mem"]["P"]
    cqtb = [s["callQueueTooBig"] for s in r["samples"]]
    factor = dD / adm / SLO if adm else float("nan")
    out.append("  REC  %s: kind=%s admitted=%d Q=%d Qmax=%d stable=%s nPlateauSamples=%d dD=%.1f MiB (%.3f x S per admitted call)"
               " dHeapTotal=%.1f MiB d[B=%.1f MiB dRSS=%.1f MiB dNettyUsed=%.1f MiB cqtbMetricDelta=%s firstByteMsg=%s" % (
                   name, kind, adm, Q, Qmax, stable, len(win), dD / MIB, factor,
                   ((pm.get("histTotal") or 0) - (b0.get("histTotal") or 0)) / MIB,
                   ((pm.get("bytesB") or 0) - (b0.get("bytesB") or 0)) / MIB,
                   ((pm.get("vmrssKB") or 0) - (b0.get("vmrssKB") or 0)) / 1024.0,
                   (pl["nettyDirectMemoryUsage"] - (win[0]["nettyDirectMemoryUsage"] if False else
                    next((s["nettyDirectMemoryUsage"] for s in r["samples"] if s["epoch"] < m["GATE_ON"]), float("nan")))) / MIB,
                   (int(max(cqtb) - min(cqtb)) if cqtb else "NA"), r["firstByte"]))
    if factor > 2.5:
        out.append("  NOTE %s: dD per admitted call %.2f x S > 2.5 (B3g row 4: cap holds loosely)" % (name, factor))
    return {"dD": dD, "adm": adm, "fails": fails}


def main():
    base = sys.argv[1]
    specs = sys.argv[2:] or DEFAULT
    out, notes, res = [], [], {}
    for s in specs:
        name, v = s.split("=")
        size, length, C, T = (int(x) for x in v.split(":"))
        r = load_arm(os.path.join(base, name))
        res[name] = analyze(name, size, length, C, T, r, out, notes)
    fails = []
    for n, x in res.items():
        if x:
            fails += ["%s:%s" % (n, f) for f in x["fails"]]
    flat = nodisc = False
    if all(res.get(a) for a in ("C1", "C2", "C3", "C4")):
        d = [res[a]["dD"] for a in ("C1", "C2", "C3", "C4")]
        mono = d[0] < d[1] < d[2] < d[3]
        out.append("  %-4s dD C1<C2<C3<C4: %s" % ("PASS" if mono else "FAIL", d))
        if not mono:
            fails.append("relation:monotone")
        flat = d[0] >= 0.8 * d[3]
        out.append("  %-4s dD(C1) < 0.8 dD(C4): %d vs %d" % ("FAIL" if flat else "PASS", d[0], int(0.8 * d[3])))
        nodisc = d[3] <= d[2]
        if flat:
            fails.append("relation:flat")
    if any(n.endswith(":missing") for n in notes):
        v = "Not confirmed (missing/failed reading: %s)" % ",".join(n.split(":")[0] for n in notes if n.endswith(":missing"))
    elif any(n.endswith(":invalid") for n in notes):
        v = "Not confirmed (invalid arm: config or warm-up)"
    elif any(n.endswith(":other") for n in notes):
        v = "Not confirmed (interference: other failures)"
    elif any(n.endswith(":knowncap-not-seen") for n in notes):
        v = "Not confirmed (invalid: C5 known count cap not seen)"
    elif any(n.endswith(":nocap") for n in notes):
        v = "Refuted (check does not bind as traced)"
    elif flat:
        v = "Refuted (queueSize capped but direct memory flat)"
    elif nodisc:
        v = "Not confirmed (C4 does not exceed C3: does not discriminate)"
    elif not fails:
        v = "Confirmed - caps"
    else:
        v = "Partial - caps (bands missed: %s)" % ", ".join(fails)
    print("\n".join(out))
    print("CLUSTER VERDICT: %s" % v)


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Apply the frozen checks (A4 unit rows W1-W4, A11 cluster rows V1-V5, bands P1-P8 of A10) to run-1 raw files.
Usage: analyze.py <run1-dir>   (expects unit/run{1,2,3}/wbcap.txt, unit/run*/surefire.txt, cluster/probe-C*.log,
cluster/histo-C*.log, cluster/C*.count.out)"""
import os, re, sys, statistics, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import predict
D = sys.argv[1]
MiB = 1048576
P = predict.unit(); PC = predict.cluster()

def kv(line):
    return {k: int(v) for k, v in re.findall(r'(\w+)=(-?\d+)', line)}

print("== UNIT ==")
unit_ok, unit_fail, unit_nc, unit_inv = True, [], [], []
for i in (1, 2, 3):
    f = f"{D}/unit/run{i}/wbcap.txt"
    if not os.path.exists(f):
        unit_inv.append(f"run{i}: no wbcap.txt"); continue
    sf = open(f"{D}/unit/run{i}/surefire.txt").read() if os.path.exists(f"{D}/unit/run{i}/surefire.txt") else ""
    m = re.search(r'Tests run: (\d+), Failures: (\d+), Errors: (\d+)', sf)
    print(f"run{i} surefire: {m.group(0) if m else 'n/a'}")
    if not m or m.group(1, 2, 3) != ('6', '0', '0'): unit_inv.append(f"run{i}: surefire {m.group(0) if m else 'missing'}")
    rows = {}
    for line in open(f):
        if line.startswith('WBCAP U'):
            lab = line.split()[1]; rows[lab] = kv(line)
    for lab in ("U1", "U2", "U3", "U4", "U5"):
        r = rows.get(lab); e = P[lab]
        if r is None: unit_inv.append(f"run{i} {lab} missing"); continue
        chk = {
          "L": r["L"] == e["L"], "h": r["h"] == P["h"], "maxAfter": r["maxAfter"] == e["maxAfter"],
          "minAfterFill": r["minAfterFill"] == e["minAfterFill"], "flushes": abs(r["flushes"] - e["flushes"]) <= 1,
          "peak<=L+h": r["sampledPeak"] <= r["L"] + r["h"],
          "peak>L-C": True if e["peak_min"] is None else r["sampledPeak"] > e["peak_min"], "rows": r["rows"] == e["rows"]}
        print(f"run{i} {lab} L={r['L']} maxAfter={r['maxAfter']} (exp {e['maxAfter']}) minAfterFill={r['minAfterFill']} (exp {e['minAfterFill']}) "
              f"flushes={r['flushes']} (exp {e['flushes']}±1) sampledPeak={r['sampledPeak']} (<= {r['L']+r['h']}) rows={r['rows']} -> "
              + ("all hold" if all(chk.values()) else "FAIL " + ",".join(k for k, v in chk.items() if not v)))
        if r["maxAfter"] > r["L"] or r["sampledPeak"] > r["L"] + r["h"]: unit_fail.append(f"run{i} {lab} over L")
        if not chk["rows"]: unit_inv.append(f"run{i} {lab} rows")
        if r["flushes"] == 0 or not chk["flushes"] or not chk["minAfterFill"] or not chk["maxAfter"] or not chk["peak>L-C"] or not chk["L"]:
            unit_nc.append(f"run{i} {lab}")
    r = rows.get("U6")
    if r:
        ok6 = r["maxAfter"] <= r["L"] and r["sampledPeak"] >= P["U6"]["peak_min"] and r["rows"] == 4096
        print(f"run{i} U6 maxAfter={r['maxAfter']} sampledPeak={r['sampledPeak']} (>= {P['U6']['peak_min']}, {r['sampledPeak']/r['L']:.1f}x L) rows={r['rows']} -> {'holds' if ok6 else 'FAIL'}")
        if not ok6: unit_nc.append(f"run{i} U6")
    else: unit_inv.append(f"run{i} U6 missing")
uv = ("V Invalid" if unit_inv else "W2 Refuted — does not cap" if unit_fail else "W3 Not confirmed" if unit_nc else "W1 Confirmed — caps")
print("UNIT ROW:", uv, "| invalid:", unit_inv, "| over-L:", unit_fail, "| not-confirmed parts:", unit_nc)

print("\n== CLUSTER ==")
h = PC["h"]; C = PC["C"]; CR = PC["chunk_rows"]
res = {}
for run, d in PC["runs"].items():
    f = f"{D}/cluster/probe-{run}.log"
    if not os.path.exists(f): print(run, "missing"); continue
    L = d["L"]; lines = open(f).read().splitlines()
    st = kv(next(l for l in lines if l.startswith('START'))); base = kv(next(l for l in lines if l.startswith('BASE')))
    cps = [kv(l) for l in lines if l.startswith('CP ')]
    histo = {}
    for l in open(f"{D}/cluster/histo-{run}.log"):
        mm = re.match(r'HISTO k=(\d+)\s+\d+:\s+(\d+)\s+(\d+)\s+(\S+)', l)
        if mm: histo.setdefault(int(mm.group(1)), {})[mm.group(4).rsplit('.', 1)[1]] = (int(mm.group(2)), int(mm.group(3)))
    cnt = re.findall(r'(\d+) row\(s\)', open(f"{D}/cluster/{run}.count.out").read()) if os.path.exists(f"{D}/cluster/{run}.count.out") else []
    end = next((kv(l) for l in lines if l.startswith('END')), {})
    valid = st["L"] == L and base["h"] == h and base["n"] == PC["n"] and base["perCp"] == PC["perCp"] and any(l.startswith('DONE') for l in lines) \
        and len(cps) == PC["K"] and cnt and int(cnt[-1]) == PC["n"] + 100
    print(f"{run} L={st['L']} (exp {L}) b0={base['b0']} h={base['h']} n={base['n']} perCp={base['perCp']} CPs={len(cps)} count={cnt[-1] if cnt else '?'} END={end} valid={valid}")
    exp = {k: b for k, i, b, cb in d["cps"]}
    fk = d["fill_k"]; fails = {p: [] for p in ("P1", "P2", "P3", "P4", "P5", "P6", "exact")}
    for c in cps:
        k = c["k"]; cur = c["cur"]; dl = c["delta"]; put = histo.get(k, {}).get("Put", (None,))[0]; kvc = histo.get(k, {}).get("KeyValue", (None,))[0]
        e = exp[k]
        if cur != e * h: fails["exact"].append(k)
        if cur > L or (fk and k >= fk and not (L - C < cur <= L)): fails["P1"].append(k)
        if run != "C4" and dl > 1.25 * (L + h) + 16 * MiB: fails["P2"].append(k)
        if dl < 0.8 * cur - 24 * MiB: fails["P3"].append(k)
        if run == "C4" and dl > 1.25 * cur + 16 * MiB: fails["P4"].append(k)
        if put is None or not (cur // h <= put <= cur // h + CR): fails["P5"].append(k)
        print(f"  {run} k={k:2d} written={c['written']/MiB:7.1f}MiB cur={cur:>11d} (exp {e*h:>11d}) cur/h={cur//h:5d} delta={dl/MiB:8.2f}MiB Put={put} KeyValue={kvc}")
    post = [c for c in cps if fk and c["k"] >= fk]
    med = statistics.median([c["delta"] for c in post]) if post else None
    if run != "C4" and post:
        rng = max(c["delta"] for c in post) - min(c["delta"] for c in post)
        pmax = max(histo.get(c["k"], {}).get("Put", (0,))[0] for c in post)
        if rng > 1.25 * C + 40 * MiB or pmax > L // h + 1 + CR: fails["P6"].append(f"range={rng/MiB:.2f}MiB putmax={pmax}")
        print(f"  {run} post-fill (k>={fk}) delta median={med/MiB:.2f}MiB range={rng/MiB:.2f}MiB (<=45.0) Put max={pmax} (<= {L//h+1+CR})")
    print(f"  {run} band failures: { {p: v for p, v in fails.items() if v} or 'none' }")
    res[run] = dict(valid=valid, fails=fails, med=med, cps=cps, histo=histo)
if len(res) == 5:
    m = [res[r]["med"] for r in ("C1", "C2", "C3")]
    p7 = m[0] < m[1] < m[2]
    c4 = res["C4"]["cps"]; put16 = res["C4"]["histo"].get(16, {}).get("Put", (0,))[0]
    p8 = (c4[-1]["delta"] - c4[0]["delta"]) >= 0.8 * (c4[-1]["cur"] - c4[0]["cur"]) - 40 * MiB and put16 >= 50672
    print(f"P7 medians C1<C2<C3: {[round(x/MiB,2) for x in m]} -> {p7}")
    print(f"P8 C4 delta16-delta1={(c4[-1]['delta']-c4[0]['delta'])/MiB:.2f}MiB (>= 343.9) Put16={put16} -> {p8}")
    anyinv = [r for r in res if not res[r]["valid"]]
    capped = ("C0", "C1", "C2", "C3")
    v2 = any(c["cur"] > PC["runs"][r]["L"] for r in capped for c in res[r]["cps"]) or \
         any(res[r]["fails"]["P6"] and "putmax" in str(res[r]["fails"]["P6"]) and int(re.search(r'putmax=(\d+)', str(res[r]["fails"]["P6"])).group(1)) > PC["runs"][r]["L"]//h+1+CR for r in capped)
    allpass = all(not any(v for p, v in res[r]["fails"].items() if p != "exact") for r in res) and p7 and p8
    row = "V5 Invalid" if anyinv else "V2 Refuted — does not cap" if v2 else "V1 Confirmed — caps" if allpass else "V3/V4 (read by hand)"
    print("CLUSTER ROW:", row, "| invalid runs:", anyinv)

#!/usr/bin/env python3
"""Order 54 cluster readings (A6/A7): python3 -I analyze.py <logs/cluster dir>. Prints a TSV per arm and the A7 checks."""
import sys, os, re, glob, calendar, time

D = sys.argv[1]
ARMS = ["P-0.30", "P-0.50", "P-0.66", "P-0.90", "F-0.30", "F-0.50", "F-0.66", "F-0.90", "C-0.35", "C-0.70", "B-0.20"]
MIB = 1048576

def epoch_ms(line):
    m = re.match(r'(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d),(\d{3})', line)
    if not m: return None
    return calendar.timegm(time.strptime(m.group(1), '%Y-%m-%d %H:%M:%S')) * 1000 + int(m.group(2))

def arm_reading(a):
    r = {"arm": a}
    conts = []
    for f in glob.glob(os.path.join(D, a, "container_*", "syslog.shuffle")):
        if "MergerManager:" in open(f, errors="replace").read(): conts.append(f)
    r["reduce_attempts"] = len(conts)
    cl = os.path.join(D, a + ".client.log")
    txt = open(cl, errors="replace").read() if os.path.exists(cl) else ""
    r["job_ok"] = "completed successfully" in txt
    r["invalid_cfg"] = sum(open(g, errors="replace").read().count("Invalid configuration: maxSingleShuffleLimit") for g in glob.glob(os.path.join(D, a, "container_*", "syslog")))
    if not conts: return r
    f = sorted(conts)[0]
    S, U, C, waits, merged, ondisk = [], [], [], 0, [], 0
    fm = None
    for line in open(f, errors="replace"):
        m = re.search(r'MergerManager: memoryLimit=(\d+), maxSingleShuffleLimit=(\d+), mergeThreshold=(\d+)', line)
        if m: r["L"], r["M"], r["T"] = map(int, m.groups())
        m = re.search(r'closeInMemoryFile -> map-output of size: (\d+), .*commitMemory -> (\d+), usedMemory ->(\d+)', line)
        if m: S.append(int(m.group(1))); U.append(int(m.group(3)))
        m = re.search(r"Starting inMemoryMerger's merge since commitMemory=(\d+) > mergeThreshold=(\d+)\. Current usedMemory=(\d+)", line)
        if m: C.append(int(m.group(1))); U.append(int(m.group(3)))
        if "returned status WAIT" in line: waits += 1
        m = re.search(r'Merge of the (\d+) files in-memory complete\. Local file is .* of size (\d+)', line)
        if m: merged.append((int(m.group(1)), int(m.group(2))))
        if "Shuffling to disk since" in line: ondisk += 1
        if "finalMerge called" in line and fm is None: fm = epoch_ms(line)
    r.update(n_out=len(S), s_max=max(S) if S else 0, B=sum(S), U_max=max(U) if U else 0, C=C, N_m=len(C),
             waits=waits, merged=merged, ondisk=ondisk, finalMerge_ms=fm)
    # sampler
    sp = os.path.join(D, a + ".sampler.txt")
    H = []
    if os.path.exists(sp):
        for line in open(sp):
            if line.startswith("SAMPLE"):
                parts = line.split("|")
                ts = int(parts[0].split()[1])
                try: hb = int(parts[2].split()[1])
                except Exception: continue
                ou = parts[1].split()
                H.append((ts, hb, float(ou[7]) if len(ou) > 7 else -1))
    r["n_samples"] = len(H)
    if H:
        pre = [h for h in H if fm is None or h[0] <= fm]
        r["H_base"] = H[0][1]
        r["H_peak"] = max(h[1] for h in pre) if pre else None
        r["H_peak_all"] = max(h[1] for h in H)
        r["n_pre"] = len(pre)
        r["OU_max_kB"] = max(h[2] for h in H)
    return r

R = {a: arm_reading(a) for a in ARMS if os.path.isdir(os.path.join(D, a))}
hdr = ["arm", "job_ok", "reduce_attempts", "L", "M", "T", "n_out", "s_max", "B", "N_m", "Cmin", "Cmax", "U_max", "waits",
       "ondisk", "n_samples", "n_pre", "H_base", "H_peak", "H_peak_all", "OU_max_kB", "merged_n", "merged_bytes"]
print("\t".join(hdr))
for a, r in R.items():
    row = [r.get(k, "") for k in hdr[:10]] + [min(r["C"]) if r.get("C") else "", max(r["C"]) if r.get("C") else ""] + \
          [r.get(k, "") for k in hdr[12:21]] + [len(r.get("merged", [])), sum(m[1] for m in r.get("merged", []))]
    print("\t".join(str(x) for x in row))

print("\n# A7 checks")
def ok(b): return "PASS" if b else "FAIL"
for a, r in R.items():
    if "T" not in r or a.startswith("B"): continue
    T, s, L, M, B = r["T"], r["s_max"], r["L"], r["M"], r["B"]
    ci = all(T <= c < T + s for c in r["C"])
    nm = B // (T + s) <= r["N_m"] <= B // T
    print(f"{a}: (i) C in [T,T+s): {ok(ci)}; N_m={r['N_m']} in [{B // (T + s)},{B // T}]: {ok(nm)}; U_max<=L+M: {ok(r['U_max'] <= L + M)}; "
          f"saturated(L-s<U_max): {r['U_max'] > L - s}; U_max-T={r['U_max'] - T} ({(r['U_max'] - T) / s:.2f} s); L-U_max={L - r['U_max']}")
    if r.get("merged"):
        print(f"   merged files: " + ", ".join(f"{n}:{b}" for n, b in r["merged"]) + f"; batches: {r['C']}")
P = [R.get(f"P-{p}") for p in ("0.30", "0.50", "0.66", "0.90")]
F = [R.get(f"F-{p}") for p in ("0.30", "0.50", "0.66", "0.90")]
def sat(r): return r["L"] - r["s_max"] < r["U_max"] <= r["L"] + r["M"]
if all(x and "T" in x for x in P):
    band = all(x["T"] <= x["U_max"] <= min(x["T"] + 4 * x["s_max"], x["L"] + x["M"]) for x in P)
    inc = all(P[i]["U_max"] < P[i + 1]["U_max"] for i in range(3))
    dU = P[3]["U_max"] - P[0]["U_max"]
    dH = (P[3].get("H_peak") or 0) - (P[0].get("H_peak") or 0)
    w = all(x["waits"] == 0 for x in P[:3])
    print(f"P-rise: band {ok(band)}, increasing {ok(inc)}, dH/dU = {dH}/{dU} = {dH / dU if dU else float('nan'):.3f} {ok(dU > 0 and 0.5 <= dH / dU <= 1.5)}, waits0(p<=0.66) {ok(w)}")
    print(f"P-flat (all saturated): {all(sat(x) for x in P)}")
if all(x and "T" in x for x in F):
    sats = [sat(x) for x in F]
    hs = [x.get("H_peak") for x, sflag in zip(F, sats) if sflag]
    flat = sats[2] and sats[3] and all(sats[i] <= sats[i + 1] for i in range(3))
    spread = (max(hs) - min(hs)) if hs else None
    lim = max(x["s_max"] for x in F) + 16 * MIB
    print(f"F saturated: {sats}; F-flat: {ok(flat)}; H_peak spread over saturated {spread} vs {lim}: {ok(spread is not None and spread <= lim)}")
    print(f"F-rise: none saturated {not any(sats)}, increasing {all(F[i]['U_max'] < F[i + 1]['U_max'] for i in range(3))}")
c35, c70 = R.get("C-0.35"), R.get("C-0.70")
if c35 and c70 and "T" in c35 and "T" in c70:
    L70 = c70["L"]
    print(f"Control: L35={c35['L']} L70={L70} ratio {c35['L'] / L70:.4f}; dU={c70['U_max'] - c35['U_max']} >= {0.25 * L70:.0f}: {ok(c70['U_max'] - c35['U_max'] >= 0.25 * L70)}; "
          f"dH={(c70.get('H_peak') or 0) - (c35.get('H_peak') or 0)}: {ok((c70.get('H_peak') or 0) - (c35.get('H_peak') or 0) >= 0.25 * L70)}")
b = R.get("B-0.20")
if b: print(f"Boundary: job_ok={b['job_ok']} reduce attempts with MergerManager line={b['reduce_attempts']} 'Invalid configuration' lines in syslog={b['invalid_cfg']}")

#!/usr/bin/env python3
"""Independent re-parse of the raw files against the frozen A3 (unit) and A7 (cluster) bands.
Usage: selfcheck.py <unit prefetch-readings.txt> <cluster dir with *.probe.out and *.{base,stall1,...}.txt>
Not the test's own checks: recomputes every band from the raw ARM lines and histograms."""
import math, re, sys, glob, os

res = []
def chk(ok, what):
    res.append(ok)
    print(("PASS " if ok else "FAIL ") + what)

def kv(line):
    return dict(re.findall(r'(\w+)=(\S+)', line))

# ---------------- unit
u = sys.argv[1]
arms = {}
for line in open(u):
    if line.startswith("ARM "):
        name = line.split()[1]
        arms[name] = {k: v for k, v in kv(line).items()}
c = 1104
T = 20000 * c
exp = {"PS64K": 64 << 10, "PS256K": 256 << 10, "PS1024K": 1 << 20, "PS4096K": 4 << 20, "DEF": 2 << 20,
       "KEY1M": 1 << 20}
print("== unit")
for n, m in exp.items():
    a = {k: int(v) for k, v in arms[n].items() if re.fullmatch(r'-?\d+', v)}
    bmax = math.ceil(1.05 * m) + c
    hi = 2 * m + bmax
    chk(a["rows"] == 20000 and a["c"] == c and a["cVar"] == 0, f"{n} validity rows={a['rows']} c={a['c']} cVar={a['cVar']}")
    chk(a["recount"] == a["stall"], f"{n} recount {a['recount']} == stall {a['stall']}")
    chk(a["M"] == m and a["maxCacheSize"] == 2 * m, f"{n} effM={a['M']} maxCacheSize={a['maxCacheSize']} (M={m})")
    chk(m <= a["stall"] <= hi, f"{n} stall {a['stall']} in [{m}, {hi}] stall/M={a['stall']/m:.4f}")
    chk(a["ctr1s"] == a["stall"] and a["rpc1s"] == a["rpc3s"] and a["loads1s"] == a["loadsAtStall"],
        f"{n} flat ctr {a['ctr1s']}->{a['stall']} rpc {a['rpc1s']}->{a['rpc3s']} loads {a['loads1s']}->{a['loadsAtStall']}")
    chk(a["peak"] <= hi, f"{n} peak {a['peak']} <= {hi} peak/M={a['peak']/m:.4f}")
s64, s4 = int(arms["PS64K"]["stall"]), int(arms["PS4096K"]["stall"])
p64, p4 = int(arms["PS64K"]["peak"]), int(arms["PS4096K"]["peak"])
chk(s4 / s64 >= 16 and p4 / p64 >= 16, f"scaling stall {s4/s64:.2f} peak {p4/p64:.2f} >= 16")
maxpk = max(int(arms[n]["peak"]) for n in exp)
L = {k: int(v) for k, v in arms["LONGMAX"].items() if re.fullmatch(r'-?\d+', v)}
chk(L["rows"] == 20000 and L["stall"] >= 0.9 * T and L["stall"] > 16777216 and L["stall"] > maxpk,
    f"LONGMAX stall {L['stall']} >= {0.9*T:.0f}, > 16 MiB, > {maxpk}")
chk(int(arms["SYNC1M"]["rows"]) == 20000, f"SYNC1M rows {arms['SYNC1M']['rows']}")
for line in open(u):
    if line.startswith("THREADS"):
        print("  " + line.strip()[:300])

# ---------------- cluster
if len(sys.argv) > 2:
    d = sys.argv[2]
    c = 1128
    arr = c - 32
    def hist(f, cls):
        if not os.path.exists(f):
            return None
        for line in open(f):
            p = line.split()
            if len(p) >= 4 and p[3] == cls:
                return int(p[2]), int(p[1])
        return 0, 0
    def probe(name):
        lines = open(f"{d}/{name}.probe.out").read().splitlines()
        g = lambda pre: next((l for l in lines if l.startswith(pre)), None)
        return lines, g
    print("== cluster")
    runs = {"def-a": 2 << 20, "def-b": 2 << 20, "c4m-a": 4 << 20, "c4m-b": 4 << 20, "c16m-a": 16 << 20,
            "c16m-b": 16 << 20, "c64m-a": 64 << 20, "c64m-b": 64 << 20}
    got = {}
    for name, m in runs.items():
        lines, g = probe(name)
        bmax = math.ceil(1.05 * m) + c
        sc = kv(g("SCANNER"))
        s1 = kv(g("STALL1 "))
        s46 = kv(g("STALL46"))
        done = kv(g("DONE"))
        cpr = g("C_PER_ROW").split()
        key = g("KEY").split()[1]
        X = int(s1["ctr"]); n = int(s1["cached"])
        chk((key == str(m)) or (key == "null" and m == 2 << 20), f"{name} KEY {key}")
        chk(int(done["rows"]) == 400000 and cpr[1] == str(c) and cpr[3] == "0" and not any("Exception" in l for l in lines),
            f"{name} validity rows={done['rows']} C={cpr[1]} CVAR={cpr[3]}")
        chk(int(sc["effM"]) == m and int(sc["maxCacheSize"]) == 2 * m, f"{name} effM={sc['effM']} maxCacheSize={sc['maxCacheSize']}")
        chk(m <= X <= 2 * m + bmax and X == n * c and int(s1["recount"]) == X,
            f"{name} X={X} in [{m}, {2*m+bmax}] X/M={X/m:.4f} n={n} recount={s1['recount']}")
        chk(s1["ctr"] == s46["ctr"] and s1["cached"] == s46["cached"] and s1["rpcs"] == s46["rpcs"],
            f"{name} flat ctr {s1['ctr']}->{s46['ctr']} rpcs {s1['rpcs']}->{s46['rpcs']}")
        bb = hist(f"{d}/{name}.base.txt", "[B")[0]
        dbs = []
        for h in ("stall1", "stall2"):
            b = hist(f"{d}/{name}.{h}.txt", "[B")
            if b is None:
                chk(False, f"{name} {h} missing"); continue
            db = b[0] - bb
            lo = n * arr; up = n * arr + 1.004 * m + c
            tol = 1048576 + 0.02 * up
            chk(lo - tol <= db <= up + tol, f"{name} {h} dB={db} in [{lo-tol:.0f}, {up+tol:.0f}] resid={(db-lo)/m:.4f}M")
            dbs.append(db)
        for h in ("drain1", "drain2", "drain3"):
            b = hist(f"{d}/{name}.{h}.txt", "[B")
            if b is None:
                print(f"  NOTE {name} {h} not taken"); continue
            db = b[0] - bb
            up = (2 * m + bmax) / c * arr + 1.004 * m + c
            tol = 1048576 + 0.02 * up
            chk(db <= up + tol, f"{name} {h} dB={db} <= {up+tol:.0f} ({db/m:.3f}M)")
        be = hist(f"{d}/{name}.end.txt", "[B")[0]
        chk(be - bb >= -2097152, f"{name} drift {be-bb}")
        got[name] = (n, dbs[0] if dbs else None)
    for s in ("a", "b"):
        n4, d4 = got[f"c4m-{s}"]; n64, d64 = got[f"c64m-{s}"]
        chk(4 <= n64 / n4 <= 64 and d64 / d4 >= 4, f"scaling {s}: n ratio {n64/n4:.2f} dB ratio {d64/d4:.2f}")
    lines, g = probe("uncapped")
    s1 = kv(g("STALL1 ")); done = kv(g("DONE"))
    bb = hist(f"{d}/uncapped.base.txt", "[B")[0]
    dbu = hist(f"{d}/uncapped.stall1.txt", "[B")[0] - bb
    maxb = max(v[1] for v in got.values())
    chk(int(s1["cached"]) + 1 == 400000 or int(s1["cached"]) == 400000, f"uncapped cached at stall {s1['cached']} (+1 returned)")
    chk(dbu >= 0.9 * 400000 * arr and dbu > 1.5 * maxb, f"uncapped dB {dbu} >= {0.9*400000*arr:.0f} and > 1.5 x {maxb}")
    for name in ("c16m-a", "c16m-b", "c4m-a", "c4m-b", "def-a", "def-b"):
        chk(got[name][1] < 0.5 * dbu, f"{name} dB {got[name][1]} < 0.5 x uncapped")
    lines, g = probe("sync64m")
    print("  sync64m " + g("SCANNER") + " | " + g("STALL1 ") + " | " + g("DONE"))
print(f"SELFCHECK {len(res)} checks, {res.count(True)} PASS, {res.count(False)} FAIL")

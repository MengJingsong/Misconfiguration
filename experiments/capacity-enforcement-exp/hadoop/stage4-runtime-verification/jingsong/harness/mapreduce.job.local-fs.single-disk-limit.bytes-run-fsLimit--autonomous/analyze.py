# Cluster-tier readings per A6/A8 from the copied logs. Usage: python3 -I analyze.py <cluster-log-dir>
import sys, os, re, glob, gzip
d = sys.argv[1]
def series(n):
    rows = []
    for line in open(os.path.join(d, n + "-du.log")):
        p = line.split()
        if len(p) >= 2: rows.append((float(p[0]), int(p[1]), int(p[2]) if len(p) > 2 else -1))
    return rows
def peak(rows):
    return max(rows, key=lambda r: r[1])
def rate(rows, w=5.0):
    best, at = 0, None; j = 0
    for i in range(len(rows)):
        for j2 in range(i + 1, len(rows)):
            if rows[j2][0] - rows[i][0] > w: break
            inc = rows[j2][1] - rows[i][1]
            if inc > best: best, at = inc, (rows[i][0], rows[j2][0])
    return best / w, at
def grep(n, pat):
    out = []
    for f in glob.glob(os.path.join(d, n + "-nmlogs", "**", "*"), recursive=True):
        if os.path.isfile(f):
            for line in open(f, errors="replace"):
                if pat in line: out.append((f, line.rstrip()))
    return out
L = {"C0": -1, "C1": 1073741824, "C2": 536870912, "C3": 536870912, "C4": 536870912}
res = {}
for n in ["C0", "C1", "C2", "C3", "C4"]:
    if not os.path.exists(os.path.join(d, n + "-du.log")): continue
    rows = series(n); pk = peak(rows)
    first_over = next((r for r in rows if L[n] >= 0 and r[1] > L[n]), None)
    scratch = grep(n, "too much data in local scratch dir")
    chk = [x for x in scratch if "disk limit check thread" in x[1]]
    exc = grep(n, "Task exceeded the limits")
    amx = grep(n, "exited : Task exceeded the limits")
    res[n] = pk[1]
    print(f"{n}: rows={len(rows)} t0={rows[0][0]:.1f} peak={pk[1]} at={pk[0]:.2f} (+{pk[0]-rows[0][0]:.1f}s) "
          f"first>L={'%.2f %d' % (first_over[0], first_over[1]) if first_over else None} "
          f"checkLines={len(chk)} (ERROR {sum('ERROR' in x[1] for x in chk)}, WARN {sum('WARN' in x[1] for x in chk)}) "
          f"exceededLines={len(exc)} AMexited={len(amx)}")
    for f, l in chk[:20]:
        m = re.search(r"^(\S+ \S+).*current size is (\d+) the limit is (-?\d+)", l)
        print("   check:", os.path.relpath(f, d), m.groups() if m else l[:200])
    if n == "C0":
        R, at = rate(rows); res["R"] = R
        print(f"   R = {R:.0f} B/s (max 5-s increase {R*5:.0f} B, window {at})")
if "R" in res:
    R = res["R"]
    for n, T in [("C1", 5), ("C2", 5), ("C4", 14)]:
        if n in res: print(f"{n}: bound L+{T}R = {L[n] + T*R:.0f}; peak-L = {res[n]-L[n]}; within={L[n] < res[n] <= L[n] + T*R}; peak/C0={res[n]/res['C0']:.3f}")
    if "C1" in res and "C2" in res:
        diff = res["C1"] - res["C2"]; print(f"C1-C2 = {diff}; |diff-512MiB| = {abs(diff-536870912)} vs 5R = {5*R:.0f}")
    if "C3" in res: print(f"C3 peak/C0 = {res['C3']/res['C0']:.3f}")

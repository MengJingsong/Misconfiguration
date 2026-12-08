"""S1: worst 60 s STW share among pauses that end before a cutoff (epoch s), and the STW share over the whole attack
window before it. Usage: stwpre.py <run dir> <attack start epoch s> <cutoff epoch s>"""
import re, sys, datetime as dt
R, t0, tc = sys.argv[1], float(sys.argv[2]), float(sys.argv[3])
g = open(R + "/gc.log", errors="replace").read()
iv = []
for m in re.finditer(r"(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{3})([+-]\d{4}): [\d.]+: Total time for which application threads were stopped: ([\d.]+) seconds", g):
    t = dt.datetime.strptime(m[1] + m[2], "%Y-%m-%dT%H:%M:%S.%f%z").timestamp(); d = float(m[3])
    if t <= tc: iv.append((t - d, t))
best = 0.0; bw = None
for (s0, _) in iv:
    if s0 + 60 > tc: continue
    cov = sum(max(0.0, min(e, s0 + 60) - max(s, s0)) for (s, e) in iv if e > s0 and s < s0 + 60)
    if cov > best: best, bw = cov, s0
tot = sum(max(0.0, min(e, tc) - max(s, t0)) for (s, e) in iv if e > t0 and s < tc)
first90 = None
for (s0, _) in iv:
    if s0 < t0 or s0 + 60 > tc: continue
    cov = sum(max(0.0, min(e, s0 + 60) - max(s, s0)) for (s, e) in iv if e > s0 and s < s0 + 60)
    if cov >= 54: first90 = s0; break
print("worst60s_before_cutoff=%.1fs (%.0f%%) at %s; attack-to-cutoff STW %.0f of %.0f s (%.0f%%); first >=90%% window starts %s" % (
    best, best / 60 * 100, dt.datetime.fromtimestamp(bw).strftime("%H:%M:%S") if bw else "-", tot, tc - t0, 100 * tot / (tc - t0),
    ("+%.0f s" % (first90 - t0)) if first90 else "-"))

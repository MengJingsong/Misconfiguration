"""S1 stop-the-world share (fixed from B9's copy, note N5): every 'Total time for which application threads were stopped: X'
line is printed when the pause ends, so the pause is the interval [t - X, t]; the worst 60 s window is the window
(starting at a pause start) with the largest union coverage of pauses, clipped to the window. Also counts full GCs and
prints the last four. Usage: gcstw.py <run dir>..."""
import re, sys, datetime as dt
for R in sys.argv[1:]:
    g = open(R + "/gc.log", errors="replace").read()
    iv = []
    for m in re.finditer(r"(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{3})[+-]\d{4}: [\d.]+: Total time for which application threads were stopped: ([\d.]+) seconds", g):
        t = dt.datetime.strptime(m[1], "%Y-%m-%dT%H:%M:%S.%f").timestamp(); d = float(m[2])
        iv.append((t - d, t))
    iv.sort()
    best, bestw = 0.0, None
    for (s0, _) in iv:
        w0, w1 = s0, s0 + 60
        cov = sum(max(0.0, min(e, w1) - max(s, w0)) for (s, e) in iv if e > w0 and s < w1)
        if cov > best: best, bestw = cov, w0
    fulls = re.findall(r"(\d\d:\d\d:\d\d)\.\d+[+-]\d{4}: [\d.]+: \[Full GC \(([^)]+)\).*?\] (\d+)K->(\d+)K\((\d+)K\)", g)
    when = dt.datetime.fromtimestamp(bestw).strftime("%H:%M:%S") if bestw else "-"
    print(R.split("/")[-1], "maxSTW60s=%.1fs (%.0f%%) from %s" % (best, best / 60 * 100, when), "fullGCs=%d" % len(fulls),
          "last fulls:", [(f[0], f[1][:12], int(f[3]) // 1024) for f in fulls[-4:]])

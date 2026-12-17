import re, sys, datetime as dt
for R in sys.argv[1:]:
    g = open(R + "/gc.log", errors="replace").read()
    ev = []
    for m in re.finditer(r"(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{3})[+-]\d{4}: [\d.]+: Total time for which application threads were stopped: ([\d.]+) seconds", g):
        t = dt.datetime.strptime(m[1], "%Y-%m-%dT%H:%M:%S.%f").timestamp(); ev.append((t, float(m[2])))
    best = (0, None)
    for i, (t, s) in enumerate(ev):
        tot = sum(x for (u, x) in ev[i:] if u < t + 60)
        if tot > best[0]: best = (tot, m and t)
    fulls = re.findall(r"(\d\d:\d\d:\d\d)\.\d+[+-]\d{4}: [\d.]+: \[Full GC \(([^)]+)\).*?\] (\d+)K->(\d+)K\((\d+)K\)", g)
    nf = len(fulls)
    print(R.split("/")[-1], "maxSTW60s=%.1fs (%.0f%%)" % (best[0], best[0] / 60 * 100), "fullGCs=%d" % nf,
          "last fulls:", [(f[0], f[1][:12], int(f[3]) // 1024) for f in fulls[-4:]])

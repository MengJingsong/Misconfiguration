"""U31: stop-the-world share without the instrument's pauses. As gcstw.py (S1 N5 version: each 'Total time for which
application threads were stopped: X' line ends a pause [t - X, t]; worst 60 s window by union coverage), but a pause
whose safepoint ran a 'Heap Inspection Initiated GC' (a jcmd GC.class_histogram of this harness) is counted apart.
Prints the worst 60 s window with and without those pauses. Usage: gcstw2.py <run dir>..."""
import re, sys, glob, os, datetime as dt
TS = r"(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{3})[+-]\d{4}: [\d.]+: "
def worst(iv):
    best, bw = 0.0, None
    for (s0, _) in iv:
        w0, w1 = s0, s0 + 60
        cov = sum(max(0.0, min(e, w1) - max(s, w0)) for (s, e) in iv if e > w0 and s < w1)
        if cov > best: best, bw = cov, w0
    return best, (dt.datetime.fromtimestamp(bw).strftime("%H:%M:%S") if bw else "-")
for R in sys.argv[1:]:
    allp, nat, inspect = [], [], False
    for line in open(R + "/gc.log", errors="replace"):
        if "Heap Inspection Initiated GC" in line: inspect = True
        m = re.match(TS + r"Total time for which application threads were stopped: ([\d.]+) seconds", line)
        if m:
            t = dt.datetime.strptime(m[1], "%Y-%m-%dT%H:%M:%S.%f").timestamp(); d = float(m[2])
            allp.append((t - d, t))
            if not inspect: nat.append((t - d, t))
            inspect = False
    a, aw = worst(allp); n, nw = worst(nat)
    pre = ""
    if os.path.exists(R + "/oom-first.txt"):
        m = re.search(r"epoch_ms (\d+)", open(R + "/oom-first.txt").read()); toom = int(m.group(1)) / 1000 if m else None
        for o in glob.glob(R + "/logs/*namenode*.out"):
            mm = re.search(r"Heap dump file created \[\d+ bytes in ([\d.]+) secs\]", open(o, errors="replace").read())
            if mm and toom: toom -= float(mm.group(1))
        if toom:
            b, bw = worst([(x, min(y, toom)) for (x, y) in nat if x < toom and x >= toom - 600 - 60] or [(0, 0)])
            last60 = sum(max(0.0, min(y, toom) - max(x, toom - 60)) for (x, y) in nat if y > toom - 60 and x < toom)
            pre = "; before the first OOM (%s): worst 60 s %.1fs (%.0f%%) from %s, last 60 s %.1fs (%.0f%%)" % (
                dt.datetime.fromtimestamp(toom).strftime("%H:%M:%S"), b, b / .6, bw, last60, last60 / .6)
    print(R.split("/")[-1], "maxSTW60s all pauses %.1fs (%.0f%%) from %s; without histogram (Heap Inspection) pauses %.1fs (%.0f%%) from %s%s" % (a, a / .6, aw, n, n / .6, nw, pre))

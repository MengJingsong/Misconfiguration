#!/usr/bin/env python3
# B13: worst 60-s share of stop-the-world time in an NM GC log (-XX:+PrintGCApplicationStoppedTime), the service-loss
# criterion of the protocol (>= 0.90 over >= 60 s). Usage: stw.py <run>/gc-nm.log ...
import re, sys, datetime
for p in sys.argv[1:]:
    ev = []
    for l in open(p, errors="replace"):
        m = re.match(r"(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d+).*Total time for which application threads were stopped: ([\d.]+) seconds", l)
        if m: ev.append((datetime.datetime.strptime(m.group(1)[:23], "%Y-%m-%dT%H:%M:%S.%f").timestamp(), float(m.group(2))))
    best = max((sum(d for u, d in ev if t - 60 <= u <= t) / 60 for t, _ in ev), default=0)
    print(p, "worst60s_STW=%.2f" % min(best, 1.0), "stops", len(ev))

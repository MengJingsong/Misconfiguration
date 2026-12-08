# B13 stage 2: failure handlings in flight at once, from a run's NM log.
# A handling starts at "Container launch failed" (WARN) and ends at RUNNING -> RELAUNCHING / EXITED_WITH_FAILURE.
# The WARN line carries no container id, so in-flight = WARNs so far - transitions so far.
# Usage (on the node): python3 -I inflight.py <run> ...   (reads /mydata/jingsong-oom/B13/runs/<run>/logs/nm.log)
import re
import sys

for run in sys.argv[1:]:
    ev = []
    for line in open(f"/mydata/jingsong-oom/B13/runs/{run}/logs/nm.log", errors="replace"):
        if "Container launch failed" in line:
            ev.append((line[:23], +1))
        elif re.search(r"transitioned from RUNNING to (RELAUNCHING|EXITED_WITH_FAILURE)", line):
            ev.append((line[:23], -1))
    ev.sort()
    n = handled = peak = 0
    episodes = []
    for t, d in ev:
        n += d
        if d < 0:
            handled += 1
        peak = max(peak, n)
        if n >= 2:
            episodes.append(f"{t[11:19]} {n} in flight after {handled} handled")
    print(run, "max_in_flight", peak, episodes)

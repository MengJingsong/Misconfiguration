#!/usr/bin/env python3
"""Stage-4 harness, case Scan_maxResultSize-checkSizeLimit-limits.getHeapSize()--autonomous.
Checks the unit-tier readings (target/mrs-readings.txt) against the frozen B2f bands (A3).
usage: python3 -I check-unit.py <mrs-readings.txt> [<surefire report .txt>]"""
import re
import sys

H = 66000  # A3: upper bound of one cell's server heapSize (65,569-byte KeyValue + <= 431 B object overhead)
ARMS = {  # name: (L, k cells per full call, expected calls with cells>0)
    "U1": (262144, 4, 128),
    "U2": (1048576, 16, 33),
    "U3": (4194304, 64, 9),
    "U4": (524288, 8, 65),
    "U5": (524288, 8, 65),
}
U6 = (262144, 16, 32)

lines = open(sys.argv[1]).read().splitlines()
kv = lambda s: dict(re.findall(r"(\w+)=(\S+)", s))
runs, calls = {}, {}
for ln in lines:
    if ln.startswith("RUN "):
        d = kv(ln)
        runs[d["run"]] = d
    elif ln.startswith("CALL "):
        d = kv(ln)
        calls.setdefault(d["run"], []).append({k: int(v) for k, v in d.items() if k != "run"})
res = []


def check(name, ok, note):
    res.append((name, ok))
    print(("PASS " if ok else "MISS ") + name + ": " + note)


for ln in lines:
    if ln.startswith(("ENV", "CONF", "LOADED", "U5 ", "CELLCLASSES", "PROBLEMS")):
        print("INFO " + ln)
maxheap = {}
for arm, (L, k, ncalls) in list(ARMS.items()) + [("U6", U6)]:
    cs = calls.get(arm, [])
    r = runs.get(arm, {})
    maxheap[arm] = max([c["heap"] for c in cs] or [0])
    check(arm + " cells=512", r.get("cells") == "512", "cells=%s" % r.get("cells"))
    check(arm + " data<=heap every call", all(c["data"] <= c["heap"] for c in cs), "")
    if cs:
        print("INFO %s first call cells=%d heap=%d; last call cells=%d heap=%d; calls=%d; maxHeap=%d; "
              "per-cell heap range %d..%d" % (arm, cs[0]["cells"], cs[0]["heap"], cs[-1]["cells"], cs[-1]["heap"],
                                                len(cs), maxheap[arm], min(c["heap"] // c["cells"] for c in cs),
                                                max(c["maxCellHeap"] for c in cs)))
    s = sum(c["heap"] for c in cs)
    b = int(r.get("bytesInResults", 0))
    print("INFO %s sumHeap=%d client bytesInResults=%d ratio=%.4f rpcCalls=%s clientM=%s" % (
        arm, s, b, (b / s if s else 0), r.get("rpcCalls"), r.get("clientM")))
    check(arm + " observer vs client bytes within 2%", s > 0 and abs(b - s) <= 0.02 * s, "")
    if arm == "U6":
        check("U6 every call one whole row (16 cells)", all(c["cells"] == 16 for c in cs), "")
        check("U6 every call heap >= L + h (row-granular overshoot)", all(c["heap"] >= L + H for c in cs), "")
        check("U6 calls == 32 +-1", abs(len(cs) - ncalls) <= 1, "calls=%d" % len(cs))
        continue
    check(arm + " cap: every call heap < L + h", all(c["heap"] < L + H for c in cs),
          "L=%d max=%d" % (L, maxheap[arm]))
    mid = cs[1:-1]
    check(arm + " follows L: every call but first/last in [L, L+h) with k=%d cells" % k,
          len(mid) > 0 and all(L <= c["heap"] < L + H and c["cells"] == k for c in mid),
          "violations=%s" % [(i + 1, c["cells"], c["heap"]) for i, c in enumerate(mid)
                              if not (L <= c["heap"] < L + H and c["cells"] == k)][:5])
    check(arm + " calls == %d +-1" % ncalls, abs(len(cs) - ncalls) <= 1, "calls=%d" % len(cs))
check("order maxHeap U1 < U4 < U2 < U3", maxheap["U1"] < maxheap["U4"] < maxheap["U2"] < maxheap["U3"],
      str(maxheap))
check("U4 client default derivation clientM=524288", runs.get("U4", {}).get("clientM") == "524288",
      "clientM=%s" % runs.get("U4", {}).get("clientM"))
u5 = [ln for ln in lines if ln.startswith("U5 serverCeiling")]
check("U5 ceiling applied (during=524288) and restored (after=104857600)",
      any("during=524288" in x for x in u5) and any("after=104857600" in x for x in u5), str(u5))
if len(sys.argv) > 2:
    rep = open(sys.argv[2]).read()
    m = re.search(r"Tests run: (\d+), Failures: (\d+), Errors: (\d+), Skipped: (\d+)", rep)
    check("surefire 1 test, 0 failures, 0 errors", bool(m) and m.groups()[:3] == ("1", "0", "0"),
          m.group(0) if m else "no counts")
print("SUMMARY %d checks, %d miss: %s" % (len(res), sum(1 for _, ok in res if not ok),
                                         [n for n, ok in res if not ok]))

#!/usr/bin/env python3
"""Per-phase maxima from the 1-s trace (amendment A9, added 2026-11-25 for cluster attempt 2).

usage: tracemax.py <trace.csv> <phase-marks.csv>
trace.csv rows: epoch, dn_pid, VmLck_kB, CacheUsed, NumBlocksCached, CacheCapacity, NumBlocksFailedToCache
phase-marks.csv rows: epoch, mark  (marks "<X>-start" or "A-<X>-start", "<X>-sampler", "<X>-end")
For each phase X with an end mark: the window is [start mark, end mark]; prints one TRACEMAX line with the number of
trace rows, max VmLck_kB, max CacheUsed, max NumBlocksCached, and the last NumBlocksFailedToCache in the window.
"""
import csv, sys

marks = {}
for r in csv.reader(open(sys.argv[2])):
    if len(r) == 2:
        marks[r[1]] = float(r[0])
rows = []
for r in csv.reader(open(sys.argv[1])):
    if len(r) != 7:
        continue
    try:
        rows.append((float(r[0]), r[1], int(r[2]), int(r[3]), int(r[4]), int(r[5]), int(r[6])))
    except ValueError:
        continue  # DN down or JMX not answering (NA)
for name, tend in sorted(marks.items(), key=lambda kv: kv[1]):
    if not name.endswith("-end"):
        continue
    ph = name[:-4]
    t0 = marks.get(ph + "-start", marks.get("A-" + ph + "-start"))
    if t0 is None:
        print(f"TRACEMAX,{ph},no start mark")
        continue
    w = [r for r in rows if t0 <= r[0] <= tend]
    if not w:
        print(f"TRACEMAX,{ph},window={tend - t0:.1f}s,rows=0")
        continue
    print(f"TRACEMAX,{ph},window={tend - t0:.1f}s,rows={len(w)},maxVmLck_kB={max(r[2] for r in w)},"
          f"maxCacheUsed={max(r[3] for r in w)},maxNumBlocksCached={max(r[4] for r in w)},"
          f"NumBlocksFailedToCache_last={w[-1][6]}")

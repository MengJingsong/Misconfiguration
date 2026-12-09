#!/usr/bin/env python3
"""hbase:S8 post-hoc flush classifier (harness fix 2026-12-09: RS flush lines name the encoded region, not the table, so
run.sh's 'trickle=' counts are always 0). Maps encoded names to tables from 'AssignRegionHandler: Open <table>,…,<ts>.<enc>.'
lines, then counts, before the RS's 'STOPPED' line (i.e. not the flush-on-close at shutdown) and after it:
'Flushing <enc>' per table, and the pressure lines. Usage: flushes.py <rs .log>"""
import collections, re, sys

enc2t = {"1588230740": "hbase:meta"}
pre, post = collections.Counter(), collections.Counter()
pressure = collections.Counter()
stopped = False
first_trickle = None
for line in open(sys.argv[1], errors="replace"):
    m = re.search(r"AssignRegionHandler: Open ([^,]+),.*\.([0-9a-f]{32})\.", line)
    if m:
        enc2t[m.group(2)] = m.group(1)
    if "STOPPED:" in line:
        stopped = True
    m = re.search(r"regionserver\.HRegion: Flushing ([0-9a-f]+) ", line)
    if m:
        t = enc2t.get(m.group(1), "?")
        (post if stopped else pre)[t] += 1
        if t == "trickle" and not stopped and first_trickle is None:
            first_trickle = line[:23]
    for pat in ("due to global heap pressure", "Blocking updates", "Too many WALs", "above high water mark",
                "above low water mark", "requesting flush", "Memstore is above", "RegionTooBusyException"):
        if pat in line and not stopped:
            pressure[pat] += 1
print("flushes before STOPPED by table:", dict(pre), "| first trickle flush:", first_trickle)
print("flushes at shutdown (close) by table:", dict(post))
print("pressure lines before STOPPED:", dict(pressure))

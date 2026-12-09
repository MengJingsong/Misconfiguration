#!/usr/bin/env python3
"""Adds amendment A6 (2026-12-08, AFTER the freeze: a runbook defect found by the cluster tier's first attempt) to
case-amended.md in place. amend.py still reproduces the frozen A1-A5 version (run1/case-amended.FROZEN.md).
Usage: amend-a6.py <case-amended.md>"""
import sys

p = sys.argv[1]
s = open(p).read()
D = "2026-12-08"


def sub(old, new):
    global s
    assert s.count(old) == 1, old
    s = s.replace(old, new)


sub("before any reading of the run values; the file was frozen after them, sha256 in the results file). They change "
    "runbook steps, instruments and band edges for reasons traced in the source; B1's claim is unchanged. |",
    "before any reading of the run values; the file was frozen after them, sha256 in the results file). They change "
    "runbook steps, instruments and band edges for reasons traced in the source; B1's claim is unchanged. "
    "A6, %s, after the freeze: a runbook defect found by the cluster tier's first attempt (RegionServer heap); no "
    "band, prediction or verdict mapping changes; the cluster tier restarted from its first session. |" % D)

A6 = ("> **A6 (%s, after the freeze; runbook defect found by the cluster tier's first attempt).** The RegionServer "
      "line is `export HBASE_REGIONSERVER_OPTS=\"-Xms8g -Xmx8g -XX:MaxDirectMemorySize=1536m "
      "-XX:NativeMemoryTracking=summary\"` (heap 8 GiB instead of 2 GiB; the rest unchanged). **Why:** in attempt 1, "
      "session M = 128 MiB, the first accepted W1 put (n_under = 96 cells of 1 MiB) ended the RegionServer through the "
      "stock `-XX:OnOutOfMemoryError=kill -9 %%p` (`.out`: `Killed`), so W1 could not finish. A recorded-only diagnostic "
      "on a fresh cluster with the same 2 GiB heap (`harness/cluster/diag-heap.sh`) accepted two 96-cell puts and died on "
      "the third, with about 1.1 GiB of `char[]` on the heap in the second before the kill (non-live class histograms, "
      "1 s apart). B4's memory sum counted the direct buffer of the frame but not the heap copies and renderings the "
      "server makes of an *accepted* request, which the limit does not bound. **Unchanged:** every banded cluster reading "
      "is NMT `Internal` (direct buffers, outside the Java heap) or a put outcome already predicted (`RESULT ok` for "
      "n_under, `RESULT fail` for n_over); `MaxDirectMemorySize` is set explicitly, so the validity check on 1536m is the "
      "same; no band, prediction or verdict mapping changes. The cluster tier restarts from its first session on fresh "
      "data dirs; attempt 1's readings are reported as recorded only. Memory (B4): the peak becomes about 12 GiB on a "
      "126 GiB node.\n\n" % D)

sub("  `bin/hbase` puts `$HBASE_OPTS` (which includes the RegionServer opts, `bin/hbase:642`) after the heap settings "
    "(`bin/hbase:894`), so these flags win.\n",
    "  `bin/hbase` puts `$HBASE_OPTS` (which includes the RegionServer opts, `bin/hbase:642`) after the heap settings "
    "(`bin/hbase:894`), so these flags win.\n\n" + A6)

open(p, "w").write(s)
print("A6 added to", p)

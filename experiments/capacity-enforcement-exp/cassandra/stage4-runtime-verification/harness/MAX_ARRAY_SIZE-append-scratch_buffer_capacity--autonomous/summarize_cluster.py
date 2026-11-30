#!/usr/bin/env python3
# Stage-4 harness, order 169: summarize one cluster run's 20 ms direct-pool trace (B3d amendment).
# Usage: summarize_cluster.py <run log dir>
import re, statistics, sys

d = sys.argv[1]
rows = []
for line in open(d + '/direct.csv'):
    p = line.strip().split(',')
    if len(p) == 3 and p[0].isdigit():
        rows.append((int(p[0]), int(p[1]), int(p[2])))
cl = open(d + '/commands.log').read()
cs = int(re.search(r' (\d{13})\] COMPACT_START', cl).group(1))
ce = int(re.search(r' (\d{13})\] COMPACT_END', cl).group(1))
base = [r[1] for r in rows if cs - 4000 <= r[0] < cs]
b = int(statistics.median(base))
print('samples=%d span_s=%.1f median_interval_ms=%.1f' % (len(rows), (rows[-1][0] - rows[0][0]) / 1000,
      statistics.median([rows[i + 1][0] - rows[i][0] for i in range(len(rows) - 1)])))
print('compact_start=%d compact_end=%d duration_s=%.2f' % (cs, ce, (ce - cs) / 1000))
print('baseline_direct(median 4 s before start)=%d (min %d max %d)' % (b, min(base), max(base)))
pk = max(rows, key=lambda r: r[1])
print('peak_direct=%d above_baseline=%d at t=%+.2f s from start' % (pk[1], pk[1] - b, (pk[0] - cs) / 1000))
post = [r[1] for r in rows if r[0] > ce + 2000]
if post:
    print('after(median, >2 s after compact end)=%d above_baseline=%d n=%d' % (int(statistics.median(post)), int(statistics.median(post)) - b, len(post)))
# plateaus: runs of >= 3 consecutive samples within 1 MiB, more than 16 MiB above baseline
pl = []
i = 0
while i < len(rows):
    j = i
    while j + 1 < len(rows) and abs(rows[j + 1][1] - rows[i][1]) <= (1 << 20):
        j += 1
    if j - i + 1 >= 3 and rows[i][1] - b > (16 << 20):
        pl.append((rows[i][0], rows[j][0], rows[i][1] - b))
    i = j + 1
for s, e, v in pl:
    print('plateau above_baseline=%d (%.4fe9) from %+.2f s to %+.2f s (%.2f s)' % (v, v / 1e9, (s - cs) / 1000, (e - cs) / 1000, (e - s) / 1000))
hp = max(rows, key=lambda r: r[2])
print('peak_heap_used=%d at t=%+.2f s' % (hp[2], (hp[0] - cs) / 1000))

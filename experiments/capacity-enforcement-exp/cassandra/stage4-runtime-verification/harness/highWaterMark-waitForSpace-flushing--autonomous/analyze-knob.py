#!/usr/bin/env python3
# Summarise one knob run: max peakInFlight from S4 lines; UsedSize baseline (median of samples in the 3 s
# before rebuild start, 1 s apart) and max rise during the stall window [stop, cont].
import sys, re, statistics
d = sys.argv[1]
mk = {}
for l in open(d + '/markers.txt'):
    p = l.split(); mk[p[1]] = int(p[2])
rows = []
for l in open(d + '/sampler.txt'):
    p = l.split()
    if p[0].isdigit(): rows.append(tuple(int(x) for x in p))
pre = [r for r in rows if mk['rebuild-start'] - 3500 <= r[0] < mk['rebuild-start']]
base_samples = [pre[i][1] for i in range(len(pre) - 1, -1, -2)][:3]
base = statistics.median(base_samples)
stall = [r for r in rows if mk['stop'] <= r[0] <= mk['cont']]
mx = max(stall, key=lambda r: r[1])
peaks = [(int(re.search(r'peakInFlight=(\d+)', l).group(1)), int(re.search(r'poolUsedAtPeak=(-?\d+)', l).group(1)), re.search(r'low=(\d+) high=(\d+)', l).groups()) for l in open(d + '/s4-lines.txt')]
pk = max(peaks) if peaks else None
M = 1024 * 1024
print(f"{d.split('/')[-1]}: s4_lines={len(peaks)} marks={set(p[2] for p in peaks)} max_peakInFlight={pk[0] if pk else None} ({pk[0]/1024 if pk else 0:.1f} KiB) poolUsedAtPeak={pk[1] if pk else None}")
print(f"  baseline UsedSize median={base} ({base/M:.2f} MiB) from {base_samples}")
print(f"  stall samples={len(stall)} max UsedSize={mx[1]} ({mx[1]/M:.2f} MiB) rise={(mx[1]-base)/M:.2f} MiB; max OverflowSize={max(r[2] for r in stall)}; direct MemoryUsed max={max(r[3] for r in stall)/M:.2f} MiB (pre-stall {pre[-1][3]/M:.2f} MiB)")
print("  peakInFlight distribution (KiB):", sorted(set(round(p[0]/1024,1) for p in peaks))[-8:])

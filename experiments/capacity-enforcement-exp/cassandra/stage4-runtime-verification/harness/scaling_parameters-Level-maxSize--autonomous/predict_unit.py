# Independent re-computation of B2f from the formulas in A1 (density = size, coverage = 1), before any run.
import math
for W in (0,2,14):
    F = 2+W if W>=0 else 2-W
    base = max(1<<20, 1<<20)*(1.0-0.9/F)
    mx = math.floor(base*F*1.0)
    levels=[]; cur=[0,0,mx,[]]; idx=0
    for k in range(63):
        d=float(1<<k)
        if d<cur[2]: cur[3].append(k); continue
        levels.append(cur)
        while True:
            idx+=1; mn=mx; mx=math.floor(mn*F)
            cur=[idx,mn,mx,[]]
            if d<cur[2]: cur[3].append(k); break
            levels.append(cur)
    if cur[3]: levels.append(cur)
    counts=[len(l[3]) for l in levels]
    print(f"W={W} F={F} L0max={levels[0][2]} levels={len(levels)} counts={counts} top={levels[-1][1]:.0f}/{levels[-1][2]:.0f}")

#!/usr/bin/env python3
"""B13 stage-1 prediction arithmetic (frozen with the design, 2026-12-07). No inputs; prints the §2.4 tables.

Units: N = files per container log dir, names of 255 ASCII chars containing both "stderr" and "STDERR",
so each file is matched by both flattened glob patterns (E = 2N + 1 entries with the container's own `stderr`).
D(N)  = exit message length in chars = 514 N + (158..407)            (§2.1 step 3)
c(N)  = one char[] copy of D on JDK 8 = 2 D bytes ~ 1,028 N B          (the unit of every band)
R(N)  = retained builder per container after >= 2 appends = 2 x (2D + 174) + 16 B ~ 2 c
Peaks (multiples of c, §2.1 step 5): T1 (one NEVER_RETRY failure) a in [6, 8];
T7S (7 retry-forever containers, staggered) need in [18, 22]; CB (1 retry-forever container) [6, 10];
I2 (capacity trimmed) [4, 8]. Effective heap: Parallel GC old gen (2H/3) .. whole heap H. Baseline B in [40, 150] MB.
"""
GiB = 2**30
BL, BH = 40e6, 150e6
def D(N): return 514*N + 407
def c(N): return 2*D(N)
def cap(N): return 2*D(N) + 174
def n1(H, alo, ahi):   # boundary band in files per container
    h = H*GiB
    return ((2*h/3 - BH)/(ahi*1028), (h - BL)/(alo*1028))
def need(N, alo, ahi): return (alo*c(N) + BL, ahi*c(N) + BH)
if __name__ == "__main__":
    for H in (2, 4, 8, 16, 30):
        lo, hi = n1(H, 6, 8); lo7, hi7 = n1(H, 18, 22)
        print(f"H={H:>2} GiB  T1 N1 [{lo/1e3:7.1f}k, {hi/1e3:7.1f}k]   T7S N1 [{lo7/1e3:7.1f}k, {hi7/1e3:7.1f}k]")
    rows = [("R0b", 20e3, 2, 6, 10), ("CA1", 100e3, 2, 6, 8), ("T1 boundary", 200e3, 2, 6, 8), ("T1 boundary", 300e3, 2, 6, 8),
            ("T1", 400e3, 2, 6, 8), ("T7S", 120e3, 2, 18, 22), ("CB", 120e3, 2, 6, 10), ("I2 (T7S load)", 120e3, 2, 4, 8),
            ("T7S", 240e3, 4, 18, 22), ("T7S", 480e3, 8, 18, 22), ("T7S", 960e3, 16, 18, 22), ("T7S", 2e6, 30, 18, 22)]
    for name, N, H, alo, ahi in rows:
        lo, hi = need(N, alo, ahi); h = H*GiB
        print(f"{name:14s} N={N/1e3:6.0f}k H={H:>2} GiB  c={c(N)/1e6:8.1f} MB  need [{lo/1e9:6.2f}, {hi/1e9:6.2f}] GB"
              f"  old {2*h/3/1e9:6.2f}  heap {h/1e9:6.2f}  cap {cap(N):,} chars ({2*cap(N)/1e6:,.1f} MB)  U/K {cap(N)/1e4:,.0f}")
    print("largest capacity (N = 2M):", cap(2e6), "chars; JDK 8 MAX_ARRAY_SIZE", 2**31 - 9)

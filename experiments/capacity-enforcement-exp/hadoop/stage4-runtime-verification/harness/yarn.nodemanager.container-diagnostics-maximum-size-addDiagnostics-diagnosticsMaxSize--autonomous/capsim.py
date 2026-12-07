#!/usr/bin/env python3
# Simulates JDK 8 AbstractStringBuilder growth for ContainerImpl.diagnostics under addDiagnostics
# (append, then delete(0, len-M) if len > M). Usage: capsim.py M N chunk1 [chunk2 ...]
# Each attempt appends chunk1, trims, appends chunk2, trims, ... (one addDiagnostics call per chunk).
import sys
def run(M, N, chunks):
    cap, L, hist = 16, 0, []
    for n in range(1, N + 1):
        for c in chunks:
            need = L + c
            if need > cap:
                nc = cap * 2 + 2
                if nc < need: nc = need
                cap = nc
            L = need
            if L > M: L = M
        hist.append((n, L, cap))
    return hist
if __name__ == '__main__':
    M, N = int(sys.argv[1]), int(sys.argv[2]); ch = [int(x) for x in sys.argv[3:]]
    h = run(M, N, ch)
    first = next((n for n, L, c in h if L == M), None)
    lastgrow = max(n for i, (n, L, c) in enumerate(h) if i == 0 or c != h[i-1][2])
    print(f"M={M} N={N} chunks={ch} final L={h[-1][1]} cap={h[-1][2]} firstAtM={first} lastCapGrowthAttempt={lastgrow} charBytes={16+2*h[-1][2]}")

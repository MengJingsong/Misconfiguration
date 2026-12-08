#!/usr/bin/env python3
"""Frozen predictions (amendments A4, A5, A10) for perRegionServerBufferQueueSize--autonomous.
b_u, b_c: per-entry heap of one buffered entry (Put + cells + PutStatus + queue node), from the
instrument check calib-run.log (2026-12-08, before the freeze): 8,584 B (8 KiB value), 10,632 B (10 KiB)."""
MiB = 1 << 20
b_u, h_u = 8584, 8544      # unit: per entry, Put.heapSize()
b_c, h_c = 10632, 10592    # cluster
def eps(model): return 8 * MiB + 0.02 * model
print("U1 (N=20,000, one server unless noted; heapDelta = h1 - h0)")
N = 20000
for lab, C, two in [("cap1", 1, 0), ("cap100", 100, 0), ("cap10000", 10000, 0), ("control", 2**31 - 1, 0), ("cap100two", 100, 1)]:
    nA, nB = ((N + 1) // 2, N // 2) if two else (N, 0)
    aA, aB = min(nA, C), min(nB, C); acc = aA + aB; m = acc * b_u; e = eps(m)
    print(f"  {lab:10s} C={C:<10d} acceptedA={aA} acceptedB={aB} accepted={acc} rejected={N-acc} "
          f"sumHeapSize={acc*h_u} heapDelta model={m} band=[{m-e:.0f}, {m+e:.0f}] refuteIf>{m + 0.5*(N-acc)*b_u:.0f}")
print("U2: accepted = buffered = k + C, queue = C, 1 <= k <= C, rows = accepted, failed = 0 (C = 1000, 5000)")
print("Cluster Phase A (N=100,000, flush 600 s; dEnd = heap at MEASURE - heap after clearing the queue)")
N = 100000
for C in (1000, 10000, 50000, 1000000):
    acc = min(N, C); m = acc * b_c; e = eps(m)
    print(f"  C={C:<8d} accepted={acc} rejected={N-acc} queue=buffered={acc} k=0 dPutStatus={acc} dPut in [{acc},{acc+1}] "
          f"sumHeapSize={acc*h_c} dEnd model={m} band=[{m-e:.0f}, {m+e:.0f}]")
print("Cluster Phase B (RS stopped; d0 = heap at MEASURE - BASELINE; k measured)")
for C in (1000, 10000, 1000000):
    W = min(C, 10000)
    if C < N:
        print(f"  C={C:<8d} W={W} accepted = buffered = k + C, queue = C, 1 <= k <= {W}; dPutStatus = accepted; dPut in [acc, acc+1]; "
              f"d0 in [acc*{b_c} - {24*MiB}, acc*{b_c} + k*{h_c+1024} + {16*MiB}]; rows = acc + 1; failed = 0")
    else:
        print(f"  C={C:<8d} W={W} accepted = buffered = {N}, queue = {N} - k, 1 <= k <= {W}; dPutStatus = {N}; dPut in [{N},{N+1}]; "
              f"d0 in [{N*b_c} - {24*MiB}, {N*b_c} + k*{h_c+1024} + {16*MiB}]")

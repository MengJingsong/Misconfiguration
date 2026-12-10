#!/usr/bin/env python3
"""Order 68: predicted data-pool maxCount values with Java float semantics (ChunkCreator.java:95-97, 436, 482;
HeapMemoryManager.java:400; MemorySizeUtil.java:259-267). Usage: caps.py [heapMax] [chunk]"""
import struct, sys
def f(x): return struct.unpack('f', struct.pack('f', float(x)))[0]
def mc(glob, share, chunk): return int(f(f(f(glob) * share) / f(chunk)))
def caps(heapmax, P, chunk=2097152, start=0.25, up=0.45, idx=0.1):
    share = f(f(1 - f(idx)) * f(P))
    g0 = int(f(f(heapmax) * f(start)))
    g1 = int(f(f(heapmax) * f(up)))
    return g0, g1, mc(g0, share, chunk), mc(g1, share, chunk)
if __name__ == '__main__':
    hm = int(sys.argv[1]) if len(sys.argv) > 1 else 4116185088
    for P in (0.1, 0.25, 0.5, 1.0):
        print(P, caps(hm, P))
    # unit: 64 MiB global, 256 KiB chunk, idx 0, tuned 128/32 MiB
    for P in (0.25, 0.5, 1.0):
        s = f(f(1 - 0.0) * f(P))
        print('unit', P, mc(64 << 20, s, 262144), mc(128 << 20, s, 262144), mc(32 << 20, s, 262144))

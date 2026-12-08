#!/usr/bin/env python3
"""Scans an HPROF heap dump (JDK 8 HotSpot, `jcmd <pid> GC.heap_dump <file>` = live objects only) for byte[] arrays.
Usage: HprofScan.py <file.hprof> <exact_length> <big_threshold>
Prints: BYTE_ARRAYS=<count> BYTE_ARRAY_ELEM_BYTES=<sum of lengths>, EXACT_COUNT=<number of byte[] of exactly exact_length>,
BIG=<length:count,...> for every byte[] with length >= big_threshold (sorted), RECORDS/INSTANCES/OBJ_ARRAYS/CLASSES counts.
Stage-4 harness, order 21 (A7)."""
import sys, struct, mmap
from collections import Counter

def scan(path, exact, thresh):
    f = open(path, 'rb')
    mm = mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ)
    z = mm.find(b'\0')
    fmt = mm[:z].decode()
    pos = z + 1
    idsz = struct.unpack_from('>I', mm, pos)[0]
    pos += 12
    sizes = {2: idsz, 4: 1, 5: 2, 6: 4, 7: 8, 8: 1, 9: 2, 10: 4, 11: 8}
    u4 = struct.Struct('>I').unpack_from
    u2 = struct.Struct('>H').unpack_from
    N = len(mm)
    big = Counter(); nba = 0; sba = 0; ex = 0; ninst = 0; noarr = 0; ncls = 0; nrec = 0
    while pos < N:
        tag = mm[pos]
        ln = u4(mm, pos + 5)[0]
        body = pos + 9
        pos = body + ln
        nrec += 1
        if tag not in (0x0C, 0x1C):
            continue
        p = body; e = body + ln
        while p < e:
            st = mm[p]; p += 1
            if st == 0x21:
                p += idsz + 4 + idsz
                n = u4(mm, p)[0]; p += 4 + n; ninst += 1
            elif st == 0x23:
                p += idsz + 4
                n = u4(mm, p)[0]; t = mm[p + 4]; p += 5
                if t == 8:
                    nba += 1; sba += n
                    if n == exact: ex += 1
                    if n >= thresh: big[n] += 1
                p += n * sizes[t]
            elif st == 0x22:
                p += idsz + 4
                n = u4(mm, p)[0]; p += 4 + idsz + n * idsz; noarr += 1
            elif st == 0x20:
                ncls += 1
                p += idsz + 4 + 6 * idsz + 4
                cp = u2(mm, p)[0]; p += 2
                for _ in range(cp):
                    p += 2; t = mm[p]; p += 1 + sizes[t]
                sc = u2(mm, p)[0]; p += 2
                for _ in range(sc):
                    p += idsz; t = mm[p]; p += 1 + sizes[t]
                ic = u2(mm, p)[0]; p += 2 + ic * (idsz + 1)
            elif st == 0xFF or st == 0x05 or st == 0x07:
                p += idsz
            elif st == 0x01:
                p += 2 * idsz
            elif st in (0x02, 0x03, 0x08):
                p += idsz + 8
            elif st in (0x04, 0x06):
                p += idsz + 4
            else:
                raise SystemExit('unknown sub-record 0x%02x at %d' % (st, p - 1))
    print('FORMAT=%s IDSIZE=%d FILE_BYTES=%d' % (fmt, idsz, N))
    print('RECORDS=%d CLASSES=%d INSTANCES=%d OBJ_ARRAYS=%d' % (nrec, ncls, ninst, noarr))
    print('BYTE_ARRAYS=%d BYTE_ARRAY_ELEM_BYTES=%d' % (nba, sba))
    print('EXACT_LENGTH=%d' % exact)
    print('EXACT_COUNT=%d' % ex)
    print('BIG_THRESHOLD=%d' % thresh)
    print('BIG=%s' % (','.join('%d:%d' % (k, big[k]) for k in sorted(big)) or 'none'))

if __name__ == '__main__':
    scan(sys.argv[1], int(sys.argv[2]), int(sys.argv[3]))

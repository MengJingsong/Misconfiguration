#!/usr/bin/env python3
"""Order 77 cluster-tier analysis (frozen with case-amended.md, A8/A9 of 2026-12-10).

Usage: analyze_cluster.py <phase dir> <arm> [<arm> ...]
Each arm dir holds spec.txt ('ARM F ROWS'), region.txt, m2-lines.txt, m1-poll.tsv, m3-*.json, pe.out written by
cluster-run.sh. Prints 'BAND <arm> <name> PASS|FAIL|NA <detail>', 'VALID <arm> ...', 'REC <arm> ...' (recorded only) and
'CLUSTER-VERDICT <verdict> | <reasons>'.
Constants (A9, source-derived before any reading): PE cell 1,052 B serialized, heap per cell h_c in [1100, 1200] B;
B = 2.25 MiB per in-flight RPC, 2 in flight; U = 4F + 2B; chunk 2 MiB holds floor((2097152-4)/1052) = 1993 cells;
allowances: flushed heap +-4 KiB (segment overhead), M1 +1 MiB (hbase:meta/namespace memstores), M3 +8 MiB (one partial
chunk each for the active and snapshot segments and for hbase:meta/namespace), C1 chunk count +5.
"""
import glob
import json
import os
import re
import sys

MIB = 1048576
HC_MIN, HC_MAX = 1100, 1200
B = 2359296
DEFAULT_F = 134217728
CELLS_PER_CHUNK = (2 * MIB - 4) // 1052
KIB4 = 4096


def band(out, arm, name, ok, detail):
    st = 'NA' if ok is None else ('PASS' if ok else 'FAIL')
    out.append((arm, name, st))
    print('BAND %s %s %s %s' % (arm, name, st, detail))


def read(path):
    try:
        return open(path, errors='replace').read()
    except OSError:
        return ''


def m1_max(path):
    """Max of memStoreHeapSize+memStoreOffHeapSize over valid samples; (max, n_valid, n_na)."""
    txt = read(path).splitlines()
    if not txt:
        return None, 0, 0
    hdr = txt[0].split('\t')
    try:
        ih = [i for i, h in enumerate(hdr) if h.endswith('#memStoreHeapSize')][0]
        io = [i for i, h in enumerate(hdr) if h.endswith('#memStoreOffHeapSize')][0]
    except IndexError:
        return None, 0, len(txt) - 1
    best, nv, nna = None, 0, 0
    for line in txt[1:]:
        f = line.split('\t')
        try:
            v = int(f[ih]) + int(f[io])
        except (ValueError, IndexError):
            nna += 1
            continue
        nv += 1
        best = v if best is None else max(best, v)
    return best, nv, nna


def m3_max(armdir):
    best, nv, nna = None, 0, 0
    for p in sorted(glob.glob(os.path.join(armdir, 'm3-*.json'))):
        try:
            d = json.loads(read(p))
            n = d['classes']['org.apache.hadoop.hbase.regionserver.OnheapChunk']['instances']
            n = int(n)
        except (ValueError, KeyError, TypeError):
            nna += 1
            continue
        nv += 1
        best = n if best is None else max(best, n)
    return best, nv, nna


def arm_check(pdir, arm, out, flags):
    a = os.path.join(pdir, arm)
    spec = read(os.path.join(a, 'spec.txt')).split()
    if len(spec) < 3:
        print('VALID %s no missing spec' % arm)
        flags.append('INVALID: %s missing' % arm)
        return
    F = DEFAULT_F if spec[1] == 'default' else int(spec[1])
    N = int(spec[2])
    enc = read(os.path.join(a, 'region.txt')).split()[-1] if read(os.path.join(a, 'region.txt')).split() else 'NONE'
    m2 = read(os.path.join(a, 'm2-lines.txt')).splitlines()
    pe = read(os.path.join(a, 'pe.out'))
    pe_ok = re.search(r'Finished class \S*SequentialWriteTest in \d+ms at offset 0 for %d rows' % N, pe) is not None
    recreated = 'Table will be recreated' in pe
    other = [l for l in m2 if re.search(r'global heap pressure|above high water mark|Blocking updates|Too many WALs|'
                                        r'too many store files', l)]
    flushed = []
    for l in m2:
        m = re.search(r'Finished flush of dataSize ~\S+ ?\S*/(\d+), heapSize ~\S+ ?\S*/(\d+), currentSize=.* for (\S+) in', l)
        if m and m.group(3) == enc:
            flushed.append(int(m.group(2)))
    m1, m1v, m1na = m1_max(os.path.join(a, 'm1-poll.tsv'))
    m3, m3v, m3na = m3_max(a)
    valid = pe_ok and not recreated and not other and m1v > 0 and m3v > 0 and re.match(r'^[0-9a-f]{32}$', enc)
    print('VALID %s %s F=%d rows=%d enc=%s peFinished=%s recreated=%s otherFlushCauseLines=%d m1Valid=%d m1NA=%d '
          'm3Valid=%d m3NA=%d' % (arm, 'yes' if valid else 'no', F, N, enc, pe_ok, recreated, len(other), m1v, m1na,
                                  m3v, m3na))
    for l in other[:3]:
        print('REC %s other-cause %s' % (arm, l[:200]))
    if not valid:
        flags.append('INVALID: %s' % arm)
        return
    Hmin, Hmax = N * HC_MIN, N * HC_MAX
    print('REC %s flushes=%d flushedHeap=%s M1max=%s M3maxChunks=%s tooBusyLines=%d' % (
        arm, len(flushed), ','.join(str(x) for x in flushed), m1, m3, sum('too busy' in l for l in m2)))
    if F >= Hmax:  # control C1
        band(out, arm, 'flushes==0', len(flushed) == 0, 'n=%d' % len(flushed))
        band(out, arm, 'M1max_in_[Hmin,Hmax+1MiB]', Hmin <= m1 <= Hmax + MIB, 'M1max=%d band=[%d,%d]' % (m1, Hmin, Hmax + MIB))
        c = -(-N // CELLS_PER_CHUNK)
        band(out, arm, 'M3maxChunks_in_[c,c+5]', c <= m3 <= c + 5, 'M3max=%d band=[%d,%d]' % (m3, c, c + 5))
        if flushed:
            flags.append('INVALID-control: %s shows flushes' % arm)
        return
    U = 4 * F + 2 * B
    lo = max(1, (Hmin - U) // U)
    hi = Hmax // F
    band(out, arm, 'flushes_in_band', lo <= len(flushed) <= hi, 'n=%d band=[%d,%d]' % (len(flushed), lo, hi))
    below = [x for x in flushed if x <= F - KIB4]
    above = [x for x in flushed if x > U + KIB4]
    band(out, arm, 'every_flushed_heap_in_(F-4K,U+4K]', len(flushed) > 0 and not below and not above,
         'n=%d min=%s max=%s band=(%d,%d] below=%d above=%d' % (len(flushed), min(flushed) if flushed else None,
                                                                max(flushed) if flushed else None, F - KIB4, U + KIB4,
                                                                len(below), len(above)))
    band(out, arm, 'M1max_<=_U+1MiB', m1 <= U + MIB, 'M1max=%d bound=%d' % (m1, U + MIB))
    band(out, arm, 'M3max*2MiB_<=_U+8MiB', m3 * 2 * MIB <= U + 8 * MIB,
         'M3max=%d chunks (%d B) bound=%d' % (m3, m3 * 2 * MIB, U + 8 * MIB))
    if above or m1 > U + MIB:
        flags.append('REFUTED-peak: %s memstore above 4F+2B' % arm)
    if below:
        flags.append('REFUTED-flush-below-F: %s' % arm)


def main():
    pdir = sys.argv[1]
    arms = sys.argv[2:]
    out, flags = [], []
    for arm in arms:
        arm_check(pdir, arm, out, flags)
    fails = [b for b in out if b[2] != 'PASS']
    ref = [f for f in flags if f.startswith('REFUTED')]
    inv = [f for f in flags if f.startswith('INVALID')]
    if ref:
        v, why = 'Refuted', ref
    elif inv:
        v, why = 'Not confirmed', inv
    elif fails:
        v, why = 'Partial', ['%s %s %s' % b for b in fails]
    else:
        v, why = 'Confirmed — caps', ['all %d bands pass in %d arms' % (len(out), len(arms))]
    print('CLUSTER-VERDICT %s | %s' % (v, '; '.join(why)))


if __name__ == '__main__':
    main()

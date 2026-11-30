#!/usr/bin/env python3
"""Source-only model of BackupStore memory cache (rel/release-3.4.2, BackupStore.java:304-314, 380-516, 585-629)
for order 43 (line 611). Written in the stage-4 audit BEFORE any reading; never fed with readings.
Usage: sim611.py <maxSize> <r> <n> [<stop_at_records_for_pauseB>]
Prints the state after all n records are written (pause B, before reset) and after reset()."""
import sys
EOF_MARKER = 18
MIB = 1 << 20

def vint(i):
    # WritableUtils.getVIntSize
    if -112 <= i <= 127:
        return 1
    if i < 0:
        i = ~i
    bits = i.bit_length()
    return (bits + 7) // 8 + 1

def rec_len(klen, vlen):
    return klen + vlen + vint(klen) + vint(vlen)

def simulate(maxSize, recs):
    avail = maxSize
    dbs = min(MIB, maxSize)                       # defaultBlockSize, :387-393
    ev = {'reserving': 0, 'nospace': [], 'unreserving': 0}
    arrays = []                                   # byte[] lengths held by closed in-memory segments
    seg_used = []                                 # usedSize (incl. EOF 18) of each in-memory segment
    seg_recs = []
    st = {'blockSize': 0, 'used': 0, 'recs': 0, 'dataOut': False}
    file_active = False
    def reserve(req, mn):                         # :610-618, :600-608
        nonlocal avail
        if avail < mn:                            # line 611
            ev['nospace'].append((avail, mn))
            return 0
        if avail == 0:                            # line 601
            return 0
        r = min(req, avail)
        avail -= r
        ev['reserving'] += 1
        return r
    def unreserve(n):
        nonlocal avail
        avail += n
        ev['unreserving'] += 1
    def new_block(req, mn):                       # :415-426
        a = reserve(req, mn)
        st['used'] = 0; st['recs'] = 0
        if a == 0:
            st['dataOut'] = False; st['blockSize'] = 0
        else:
            st['dataOut'] = True; st['blockSize'] = a
        return a
    def close_block():                            # createInMemorySegment :488-516
        if st['used'] == 0:
            unreserve(st['blockSize'])
            return
        st['used'] += EOF_MARKER
        unreserve(st['blockSize'] - st['used'])
        arrays.append(st['blockSize']); seg_used.append(st['used']); seg_recs.append(st['recs'])
    new_block(dbs, dbs)                           # reinitialize :405-413
    disk_recs = 0; disk_bytes = 0; first_refusal = None
    for i, r in enumerate(recs):
        if file_active:
            disk_recs += 1; disk_bytes += r; continue
        if st['blockSize'] - st['used'] >= r + EOF_MARKER:   # line 437
            st['used'] += r; st['recs'] += 1; continue
        close_block()
        a = new_block(max(r + EOF_MARKER, dbs), r + EOF_MARKER)
        if a == 0:
            file_active = True; first_refusal = (i, avail, r + EOF_MARKER)
            disk_recs += 1; disk_bytes += r
        else:
            st['used'] += r; st['recs'] += 1
    pauseB_arrays = list(arrays) + ([st['blockSize']] if st['dataOut'] else [])
    pauseB_accounted = maxSize - avail
    # reset(): file cache active -> createInDiskSegment; else createInMemorySegment
    if not file_active:
        close_block()
    return {
        'maxSize': maxSize, 'n': len(recs),
        'inmem_recs': sum(seg_recs), 'memSegs': len(arrays), 'retained': sum(arrays),
        'accounted': maxSize - avail, 'memSegLen': sum(seg_used),
        'disk_recs': disk_recs, 'disk_bytes_out': (disk_bytes + 6) if file_active else 0,
        'first_refusal_index': None if first_refusal is None else first_refusal[0],
        'refusal_avail': None if first_refusal is None else first_refusal[1],
        'refusal_minSize': None if first_refusal is None else first_refusal[2],
        'n_nospace_611': len(ev['nospace']), 'n_reserving': ev['reserving'], 'n_unreserving': ev['unreserving'],
        'pauseB_retained': sum(pauseB_arrays), 'pauseB_accounted': pauseB_accounted,
        'arrays_head_tail': (arrays[:2], arrays[-2:]),
    }

SHAPES = {'small': (4, 1019), 'half': (4, 524291), 'large': (4, 2000000)}   # raw key/value lengths (B2b)
NS = {'small': 131072, 'half': 300, 'large': 80}

if __name__ == '__main__':
    if len(sys.argv) >= 4:
        maxSize, r, n = int(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3])
        print(simulate(maxSize, [r] * n)); sys.exit(0)
    print('shape r:', {s: rec_len(*SHAPES[s]) for s in SHAPES})
    for size in (0, 4 * MIB, 16 * MIB, 64 * MIB):
        for s in ('small', 'half', 'large'):
            r = rec_len(*SHAPES[s]); res = simulate(size, [r] * NS[s])
            ratio = res['retained'] / size if size else 0
            print(f"B2 size={size} {s}: inmem={res['inmem_recs']} retained={res['retained']} accounted={res['accounted']} "
                  f"ratio={ratio:.3f} disk_recs={res['disk_recs']} disk={res['disk_bytes_out']} "
                  f"refusal(avail={res['refusal_avail']},min={res['refusal_minSize']},idx={res['first_refusal_index']}) "
                  f"n611={res['n_nospace_611']} reserving={res['n_reserving']} unreserving={res['n_unreserving']}")
    # cluster runs (B3b): vlen raw = BytesWritable length + 4
    for label, size, vlen, n in (('C0', 0, 1015, 131072), ('C1', 64 * MIB, 1015, 131072), ('C2', 64 * MIB, 524287, 300),
                                 ('C3', 16 * MIB, 524287, 300), ('C5', 64 * MIB, 1015, 30000)):
        r = rec_len(4, vlen + 4); res = simulate(size, [r] * n)
        print(f"B3 {label}: r={r} inmem={res['inmem_recs']} pauseB_retained={res['pauseB_retained']} "
              f"retained_after_reset={res['retained']} disk={res['disk_bytes_out']} refusal(avail={res['refusal_avail']},"
              f"min={res['refusal_minSize']}) n611={res['n_nospace_611']}")

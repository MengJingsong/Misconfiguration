#!/usr/bin/env python3
"""Source-only model of BackupStore's memory cache (rel/release-3.4.2, BackupStore.java:380-628),
written for the order-42 stage-4 audit. Replays reserveSpace/createInMemorySegment/createNewMemoryBlock/
BackupRamManager.reserve exactly, counts line-601 reaches/true, and reports the B2f/B3f observables."""
import sys

EOF_ = 18
MIB = 1 << 20

def vint(i):
    if -112 <= i <= 127:
        return 1
    if i < 0:
        i = ~i
    return (i.bit_length() + 7) // 8 + 1

def sim(maxSize, recs):
    """recs: list of record lengths (k+v+vint(k)+vint(v)). Returns dict after writes, after reset()."""
    st = dict(avail=maxSize, l601_reach=0, l601_true=0)
    dbs = min(MIB, maxSize)
    arrays = []          # capacities of closed in-memory segments' arrays
    cur = dict(block=0, used=0, arr=None)   # arr = capacity of dataOut or None
    nseg_records = []
    cur_recs = [0]

    def reserve(req):
        st['l601_reach'] += 1
        if st['avail'] == 0:
            st['l601_true'] += 1
            return 0
        r = min(req, st['avail'])
        st['avail'] -= r
        return r

    def reserve2(req, mn):
        if st['avail'] < mn:
            return 0
        return reserve(req)

    def new_block(req, mn):
        a = reserve2(req, mn)
        cur['used'] = 0
        if a == 0:
            cur['arr'] = None; cur['block'] = 0
        else:
            cur['arr'] = a; cur['block'] = a
        cur_recs[0] = 0
        return a

    def close_seg():
        if cur['used'] == 0:
            st['avail'] += cur['block']
            return
        cur['used'] += EOF_
        st['avail'] += cur['block'] - cur['used']
        arrays.append(cur['arr'])
        nseg_records.append(cur_recs[0])

    # reinitialize(true)
    st['avail'] = maxSize
    new_block(dbs, dbs)
    inmem = 0
    spilled = False
    disk = []
    for L in recs:
        if spilled:
            disk.append(L); continue
        if cur['block'] - cur['used'] >= L + EOF_:
            cur['used'] += L; cur_recs[0] += 1; inmem += 1; continue
        close_seg()
        a = new_block(max(L + EOF_, dbs), L + EOF_)
        if a == 0:
            spilled = True; disk.append(L); continue
        cur['used'] += L; cur_recs[0] += 1; inmem += 1
    # H1 view (before reset): closed arrays + open dataOut
    h1 = sum(arrays) + (cur['arr'] or 0)
    acc_write = maxSize - st['avail']
    # reset(): if file cache inactive, close the current block
    open_arr_after = cur['arr']
    if not spilled:
        close_seg()
    R = sum(arrays)
    # dataOut still references the last array; dedupe: counted once if it was closed into a segment
    if open_arr_after is not None and (spilled or cur['used'] == 0):
        R += open_arr_after
    out = dict(maxSize=maxSize, inmem=inmem, disk=len(disk), diskBytes=sum(disk) + (6 if disk else 0),
               accounted_write=acc_write, accounted=maxSize - st['avail'], R=R, H1=h1, blocks=len(arrays),
               l601_reach=st['l601_reach'], l601_true=st['l601_true'], arrays=arrays)
    # final reinitialize(): clearSegmentList + ramManager.reinitialize + new block
    st['avail'] = maxSize
    new_block(dbs, dbs)
    out['l601_reach_final'] = st['l601_reach']; out['l601_true_final'] = st['l601_true']
    out['avail_after_reinit'] = st['avail']
    return out

def rle(a):
    r = []; i = 0
    while i < len(a):
        j = i
        while j < len(a) and a[j] == a[i]: j += 1
        r.append(f"{a[i]}x{j-i}"); i = j
    return "|".join(r)

def show(label, o):
    print(label, {k: v for k, v in o.items() if k != 'arrays'}, "arrays=" + rle(o['arrays']))

if __name__ == '__main__':
    U = [8 + 90 + 1 + 1] * 335544                     # B2c uniform: key 8, value 90
    tiny, huge = 1 + 1 + 1 + 1, 1 + 1048550 + 1 + vint(1048550)
    UA = [tiny, huge] * 40                            # B2c adversarial
    for lab, ms in [('U0', 0), ('U1', MIB), ('U4', 4 * MIB), ('U16', 16 * MIB)]:
        show(lab, sim(ms, U))
    for lab, ms in [('UA4', 4 * MIB), ('UA16', 16 * MIB)]:
        show(lab, sim(ms, UA))
    for mm in [int(a) for a in sys.argv[1:]]:
        for p in (0.01,):
            import struct
            f32 = struct.unpack('f', struct.pack('f', p))[0]
            ms = int(min(float(struct.unpack('f', struct.pack('f', mm * f32))[0]), 2**31 - 1))
            show(f'UP maxMemory={mm} maxSize={ms}', sim(ms, U))
    # cluster B3c
    D = [8 + 90 + 1 + 1] * 2684354
    CA = [8 + 4 + 1 + 1, 8 + (4 + 1048539) + 1 + vint(4 + 1048539)] * 200
    show('C0', sim(0, D)); show('CS', sim(32 * MIB, D)); show('CA', sim(64 * MIB, CA))
    for mm in [int(a) for a in sys.argv[1:]]:
        for p in (0.05, 0.10, 0.25):
            import struct
            f32 = struct.unpack('f', struct.pack('f', p))[0]
            ms = int(min(float(struct.unpack('f', struct.pack('f', mm * f32))[0]), 2**31 - 1))
            show(f'C{int(p*100)} maxMemory={mm} maxSize={ms}', sim(ms, D))

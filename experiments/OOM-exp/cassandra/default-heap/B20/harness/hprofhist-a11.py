#!/usr/bin/env python3
# Minimal HPROF class histogram (instances + shallow bytes per class), B6 run 4.
# C2 addition: byte[] size buckets (BB lines) to separate 64 KiB cell values from page-sized buffers.
# U4 addition: U4 lines: byte[] >= 128 MiB (replica DataOutputBuffer pages) and byte[] of 49,152 +- 64 B
# (ResultSet value copies / cell values; count / 5,000 = pages held), plus byte[] >= 8 MiB (humongous).
# U9 addition: U9 line: every byte[] >= 64 MiB with its length (the BIG row-index DataOutputBuffer).
# B20 addition: B20 line: byte[] of length exactly 1,048,576 (the wide partition's cell values): count, total;
# plus counts of BTreeRow and HeapByteBuffer in the class list below.
# A11 B20 addition (2026-12-18): A11 line: byte[] of length exactly A11_R (env, default 7,340,032 = the scaled wide rows'
# 7 MiB values): count, total. Nothing else changed.
#   hprofhist.py <file.hprof> [top=25]
# Reads LOAD_CLASS/STRING records for names and counts INSTANCE_DUMP / OBJ_ARRAY / PRIM_ARRAY
# sub-records of HEAP_DUMP(_SEGMENT). Shallow size = payload + 16 B header (approximation, compressed
# oops); arrays: payload + 16 B. Also lists thread names with an OutOfMemoryError in their stack trace
# (none expected: HotSpot does not record the throwing frame in the dump).
import struct, sys, collections
f = open(sys.argv[1], 'rb'); top = int(sys.argv[2]) if len(sys.argv) > 2 else 25
hdr = b''
while True:
    c = f.read(1)
    if c == b'\0': break
    hdr += c
idsz = struct.unpack('>I', f.read(4))[0]; f.read(8)
rid = (lambda b: int.from_bytes(b, 'big'))
strings = {}; cname = {}; inst_size = {}
cnt = collections.Counter(); byt = collections.Counter(); bbn = collections.Counter(); bbb = collections.Counter()
u4n = collections.Counter(); u4b = collections.Counter(); big = []; u9 = []; b20 = [0, 0]; a11 = [0, 0]
import os; A11R = int(os.environ.get('A11_R', '7340032'))
BK = [(1024, '<1KiB'), (65535, '1KiB-64KiB'), (65537, '=64KiB'), (1 << 20, '64KiB-1MiB'), (4 << 20, '1-4MiB'), (8 << 20, '4-8MiB'), (1 << 40, '>=8MiB')]
PSZ = {2: idsz, 4: 1, 5: 2, 6: 4, 7: 8, 8: 1, 9: 2, 10: 4, 11: 8}
PNAME = {4: 'boolean[]', 5: 'char[]', 6: 'float[]', 7: 'double[]', 8: 'byte[]', 9: 'short[]', 10: 'int[]', 11: 'long[]'}
def heap(buf):
    i = 0; n = len(buf)
    def id_(j): return rid(buf[j:j + idsz])
    while i < n:
        t = buf[i]; i += 1
        if t == 0xFF: i += idsz
        elif t in (0x01,): i += 2 * idsz
        elif t in (0x02, 0x03): i += idsz + 8
        elif t == 0x04: i += idsz + 4
        elif t in (0x05, 0x07): i += idsz
        elif t == 0x06: i += idsz + 4
        elif t == 0x08: i += idsz + 8
        elif t == 0x20:
            cid = id_(i); i += idsz + 4  # class id, stack serial
            i += 6 * idsz  # super, loader, signers, protection domain, reserved1, reserved2
            isz = struct.unpack('>I', buf[i:i + 4])[0]; i += 4; inst_size[cid] = isz
            cp = struct.unpack('>H', buf[i:i + 2])[0]; i += 2
            for _ in range(cp):
                i += 2; ty = buf[i]; i += 1; i += PSZ[ty]
            sf = struct.unpack('>H', buf[i:i + 2])[0]; i += 2
            for _ in range(sf):
                i += idsz; ty = buf[i]; i += 1; i += PSZ[ty]
            nf = struct.unpack('>H', buf[i:i + 2])[0]; i += 2
            i += nf * (idsz + 1)
        elif t == 0x21:
            i += idsz + 4; cid = id_(i); i += idsz
            ln = struct.unpack('>I', buf[i:i + 4])[0]; i += 4 + ln
            cnt[cid] += 1; byt[cid] += ln + 16
        elif t == 0x22:
            i += idsz + 4; ln = struct.unpack('>I', buf[i:i + 4])[0]; i += 4
            cid = id_(i); i += idsz + ln * idsz
            cnt[('A', cid)] += 1; byt[('A', cid)] += ln * 4 + 16
        elif t == 0x23:
            i += idsz + 4; ln = struct.unpack('>I', buf[i:i + 4])[0]; i += 4
            ty = buf[i]; i += 1; i += ln * PSZ[ty]
            cnt[('P', ty)] += 1; byt[('P', ty)] += ln * PSZ[ty] + 16
            if ty == 8:
                lab = next(l for lim, l in BK if ln < lim); bbn[lab] += 1; bbb[lab] += ln
                if ln >= (128 << 20): u4n['>=128MiB'] += 1; u4b['>=128MiB'] += ln; big.append(ln)
                if ln >= (8 << 20): u4n['>=8MiB'] += 1; u4b['>=8MiB'] += ln
                if ln >= (64 << 20): u9.append(ln)
                if ln == 1048576: b20[0] += 1; b20[1] += ln
                if ln == A11R: a11[0] += 1; a11[1] += ln
                if abs(ln - 49152) <= 64: u4n['49152+-64B'] += 1; u4b['49152+-64B'] += ln
        else:
            raise SystemExit(f'unknown subtag {t:#x} at {i}')
while True:
    h = f.read(9)
    if len(h) < 9: break
    tag = h[0]; ln = struct.unpack('>I', h[5:9])[0]
    if tag == 0x01:
        b = f.read(ln); strings[rid(b[:idsz])] = b[idsz:].decode('utf-8', 'replace')
    elif tag == 0x02:
        b = f.read(ln); cname[rid(b[4:4 + idsz])] = rid(b[8 + idsz:8 + 2 * idsz])
    elif tag in (0x0C, 0x1C):
        heap(f.read(ln))
    else:
        f.seek(ln, 1)
def name(k):
    if isinstance(k, tuple):
        if k[0] == 'P': return PNAME[k[1]]
        return strings.get(cname.get(k[1]), '?').replace('/', '.') + '[]'
    return strings.get(cname.get(k), '?').replace('/', '.')
tot = sum(byt.values())
print(f'total shallow {tot/2**20:.0f} MiB, objects {sum(cnt.values())}')
for k, b in byt.most_common(top):
    print(f'{b/2**20:10.1f} MiB {cnt[k]:>11} {name(k)}')
for lim, lab in BK:
    print(f'BB byte[] {lab:>11}: {bbn[lab]:>8} arrays {bbb[lab]/2**20:9.1f} MiB')
for k in ('>=128MiB', '>=8MiB', '49152+-64B'):
    print(f'U4 byte[] {k:>11}: {u4n[k]:>8} arrays {u4b[k]/2**20:9.1f} MiB' + (f'  (= {u4n[k]/5000:.2f} pages of 5,000)' if k.startswith('49152') else ''))
print('U4 byte[] >=128MiB sizes (MiB):', sorted(round(x / 2**20) for x in big))
print(f'U9 byte[] >=64MiB: {len(u9)} arrays, {sum(u9)/2**20:.1f} MiB, lengths (B):', sorted(u9, reverse=True))
print(f'B20 byte[1048576]: {b20[0]} arrays, {b20[1]/2**20:.1f} MiB = {b20[1]/1e9:.3f} GB')
print(f'A11 byte[{A11R}]: {a11[0]} arrays, {a11[1]/2**20:.1f} MiB = {a11[1]/1e9:.3f} GB')
for want in ('org.apache.cassandra.db.rows.BTreeRow', 'java.nio.HeapByteBuffer', 'org.apache.cassandra.db.partitions.ImmutableBTreePartition',
             'org.apache.cassandra.db.Mutation', 'org.apache.cassandra.db.rows.BufferCell', 'org.apache.cassandra.db.rows.ArrayCell',
             'org.apache.cassandra.net.Message', 'org.apache.cassandra.net.RequestCallbacks$CallbackInfo',
             'org.apache.cassandra.service.WriteResponseHandler', 'org.apache.cassandra.db.partitions.PartitionUpdate', 'org.apache.cassandra.cql3.ResultSet',
             'org.apache.cassandra.io.util.DataOutputBuffer', 'org.apache.cassandra.db.ReadResponse$LocalDataResponse'):
    ks = [k for k in cnt if not isinstance(k, tuple) and name(k) == want]
    print(f'{want}: {sum(cnt[k] for k in ks)}')

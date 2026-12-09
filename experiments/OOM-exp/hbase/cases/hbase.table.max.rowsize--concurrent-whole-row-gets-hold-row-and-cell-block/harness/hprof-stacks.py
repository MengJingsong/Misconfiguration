#!/usr/bin/env python3
# C7 (copied from hbase:B6 harness, default pattern changed to the Get read and cell-block build paths): print the thread stack traces stored in a HotSpot heap dump (HPROF STACK TRACE/FRAME records, plus the
# ROOT_THREAD_OBJ subrecords for the thread object ids). The OOM dump has no "which thread threw" marker; the handler
# whose stack is inside the cell-block build is the one that hit the OOM. Full stacks are printed for traces that
# match a pattern (default: cell-block build / CallRunner), the top frame for the rest.
# Usage: hprof-stacks.py <dump.hprof> [regex]
import re, struct, sys

path = sys.argv[1]; pat = re.compile(sys.argv[2] if len(sys.argv) > 2 else r'ByteBuffAllocator|ByteBufferListOutputStream|CellBlockBuilder|CallRunner|HFileReaderImpl|StoreScanner|RSRpcServices')
f = open(path, 'rb')
hdr = b''
while True:
    c = f.read(1)
    if c == b'\0': break
    hdr += c
IDS = struct.unpack('>I', f.read(4))[0]; f.read(8)
rid = lambda b, o=0: int.from_bytes(b[o:o + IDS], 'big')
strings, classes, frames, traces, threads = {}, {}, {}, {}, {}
TS = {2: IDS, 4: 1, 5: 2, 6: 4, 7: 8, 8: 1, 9: 2, 10: 4, 11: 8}


def parse_heap(buf):
    """Walk subrecords; collect ROOT_THREAD_OBJ (HotSpot writes them after the objects of the segment)."""
    o = 0; n = len(buf)
    while o < n:
        t = buf[o]; o += 1
        if t == 0xFF or t == 0x05 or t == 0x07: o += IDS
        elif t == 0x01: o += 2 * IDS
        elif t in (0x02, 0x03, 0x08):
            if t == 0x08:
                tid = rid(buf, o); ser, st = struct.unpack('>II', buf[o + IDS:o + IDS + 8]); threads[ser] = (tid, st)
            o += IDS + 8
        elif t in (0x04, 0x06): o += IDS + 4
        elif t == 0x20:
            o += IDS + 4 + 6 * IDS + 4
            cp = struct.unpack('>H', buf[o:o + 2])[0]; o += 2
            for _ in range(cp): ty = buf[o + 2]; o += 3 + TS[ty]
            sc = struct.unpack('>H', buf[o:o + 2])[0]; o += 2
            for _ in range(sc): ty = buf[o + IDS]; o += IDS + 1 + TS[ty]
            fc = struct.unpack('>H', buf[o:o + 2])[0]; o += 2 + fc * (IDS + 1)
        elif t == 0x21:
            ln2 = struct.unpack('>I', buf[o + 2 * IDS + 4:o + 2 * IDS + 8])[0]; o += 2 * IDS + 8 + ln2
        elif t == 0x22:
            n2 = struct.unpack('>I', buf[o + IDS + 4:o + IDS + 8])[0]; o += 2 * IDS + 8 + n2 * IDS
        elif t == 0x23:
            n2 = struct.unpack('>I', buf[o + IDS + 4:o + IDS + 8])[0]; ty = buf[o + IDS + 8]; o += IDS + 9 + n2 * TS[ty]
        else:
            raise ValueError('unknown subrecord 0x%x at %d' % (t, o))
    return False  # keep walking later segments


done_roots = False
while True:
    h = f.read(9)
    if len(h) < 9: break
    tag, _, ln = struct.unpack('>BII', h)
    if tag in (0x0C, 0x1C):
        if done_roots: f.seek(ln, 1); continue
        buf = f.read(ln)
        try:
            done_roots = parse_heap(buf)
        except (IndexError, KeyError, struct.error, ValueError) as e:
            print('note: heap segment walk stopped:', repr(e), file=sys.stderr)
            done_roots = True
        continue
    b = f.read(ln)
    if tag == 0x01: strings[rid(b)] = b[IDS:].decode('utf-8', 'replace')
    elif tag == 0x02: classes[struct.unpack('>I', b[:4])[0]] = rid(b, 4 + IDS + 4)
    elif tag == 0x04:
        fid, mn, ms, sf = (rid(b, i * IDS) for i in range(4)); cs, line = struct.unpack('>Ii', b[4 * IDS:4 * IDS + 8])
        frames[fid] = (cs, strings.get(mn, '?'), strings.get(sf, '?'), line)
    elif tag == 0x05:
        ser, tser, nf = struct.unpack('>III', b[:12]); traces[ser] = (tser, [rid(b, 12 + i * IDS) for i in range(nf)])

def fmt(fid):
    cs, mn, sf, line = frames.get(fid, (0, '?', '?', 0))
    return '%s.%s(%s:%s)' % (strings.get(classes.get(cs), '?').replace('/', '.'), mn, sf, line)

tobj = {ser: tid for ser, (tid, st) in threads.items()}
print('dump', path, 'threads', len(threads), 'traces', len(traces))
for ser, (tser, fl) in sorted(traces.items()):
    if tser == 0: continue
    lines = [fmt(x) for x in fl]
    full = any(pat.search(l) for l in lines)
    print('trace %d thread-serial %d thread-obj 0x%x frames %d%s' % (ser, tser, tobj.get(tser, 0), len(lines), ' MATCH' if full else ''))
    for l in (lines if full else lines[:1]): print('    at', l)

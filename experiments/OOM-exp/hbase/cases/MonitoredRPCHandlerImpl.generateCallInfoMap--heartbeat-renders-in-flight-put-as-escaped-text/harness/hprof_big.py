#!/usr/bin/env python3
"""(copied unchanged from the hbase:B2 harness; B11 passes its own --threads) hbase:B2 hprof scanner (design §2.6, D-hprof runs).

Lists every primitive array >= MIN bytes (default 1 MiB) with type, length and bytes, and for each one the chain of
referrers up to DEPTH hops (class names) and any GC root reached (Java frame root with its thread name and frame, thread
object, other roots). Then prints the stack of every thread whose stack has a frame matching THREAD_RE (default: HBase
MasterRpcServices / log4j layout / StringCoding / StringBuilder), with frame numbers.

HotSpot's dump at OutOfMemoryError contains unreachable objects too; an array with no root within DEPTH hops is
reported as such (garbage or held deeper).

Usage: hprof_big.py <file.hprof> [--min BYTES] [--depth N] [--threads REGEX]
"""
import argparse
import collections
import mmap
import re
import struct
import sys

ap = argparse.ArgumentParser()
ap.add_argument('hprof')
ap.add_argument('--min', type=int, default=1 << 20)
ap.add_argument('--depth', type=int, default=3)
ap.add_argument('--threads', default=r'MasterRpcServices|StringCoding|AbstractStringBuilder|'
                r'MemoryBoundedLogMessageBuffer|PatternLayout|KnownAnswer')
args = ap.parse_args()

f = open(args.hprof, 'rb')
m = mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ)
hdr_end = m.find(b'\0') + 1
IDS = struct.unpack_from('>I', m, hdr_end)[0]
IDF = '>Q' if IDS == 8 else '>I'
TSIZE = {2: IDS, 4: 1, 5: 2, 6: 4, 7: 8, 8: 1, 9: 2, 10: 4, 11: 8}
TNAME = {4: 'boolean', 5: 'char', 6: 'float', 7: 'double', 8: 'byte', 9: 'short', 10: 'int', 11: 'long'}


def rid(o):
    return struct.unpack_from(IDF, m, o)[0]


strings, cls_name_sid, frames, traces = {}, {}, {}, {}
thread_obj = {}            # thread serial -> (thread obj id, trace serial)
frame_roots = collections.defaultdict(list)   # obj id -> [(thread serial, frame no)]
other_roots = collections.defaultdict(list)   # obj id -> [root kind]
classes = {}               # class id -> (super id, [(name sid, type)])
big = {}                   # array id -> (type, length, offset of data)
segments = []              # (start, end) of heap dump bodies


def records():
    p = hdr_end + 4 + 8
    n = len(m)
    while p < n:
        tag = m[p]
        ln = struct.unpack_from('>I', m, p + 5)[0]
        yield tag, p + 9, p + 9 + ln
        p += 9 + ln


ROOTS_SIMPLE = {0xFF: ('unknown', 0), 0x05: ('sticky-class', 0), 0x07: ('monitor-used', 0)}


def walk_heap(s, e, on_instance=None, on_objarray=None, first=False):
    p = s
    while p < e:
        t = m[p]
        p += 1
        if t == 0x21:  # instance
            oid = rid(p); cid = rid(p + IDS + 4); nb = struct.unpack_from('>I', m, p + 2 * IDS + 4)[0]
            d = p + 2 * IDS + 8
            if on_instance:
                on_instance(oid, cid, d, nb)
            p = d + nb
        elif t == 0x22:  # object array
            oid = rid(p); n = struct.unpack_from('>I', m, p + IDS + 4)[0]
            d = p + 2 * IDS + 8
            if on_objarray:
                on_objarray(oid, rid(p + IDS + 8), d, n)
            p = d + n * IDS
        elif t == 0x23:  # primitive array
            oid = rid(p); n = struct.unpack_from('>I', m, p + IDS + 4)[0]; ty = m[p + IDS + 8]
            d = p + IDS + 9
            if first and n * TSIZE[ty] >= args.min:
                big[oid] = (ty, n, d)
            p = d + n * TSIZE[ty]
        elif t == 0x20:  # class dump
            cid = rid(p); sup = rid(p + IDS + 4)
            q = p + 7 * IDS + 4 + 4
            ncp = struct.unpack_from('>H', m, q)[0]; q += 2
            for _ in range(ncp):
                ty = m[q + 2]; q += 3 + TSIZE[ty]
            nst = struct.unpack_from('>H', m, q)[0]; q += 2
            for _ in range(nst):
                sid = rid(q); ty = m[q + IDS]
                if first and ty == 2:
                    other_roots[rid(q + IDS + 1)].append('static field of class %x' % cid)
                q += IDS + 1 + TSIZE[ty]
            nif = struct.unpack_from('>H', m, q)[0]; q += 2
            flds = []
            for _ in range(nif):
                flds.append((rid(q), m[q + IDS])); q += IDS + 1
            if first:
                classes[cid] = (sup, flds)
            p = q
        elif t == 0x03:  # java frame root
            if first:
                frame_roots[rid(p)].append((struct.unpack_from('>I', m, p + IDS)[0],
                                            struct.unpack_from('>i', m, p + IDS + 4)[0]))
            p += IDS + 8
        elif t == 0x08:  # thread object root
            if first:
                thread_obj[struct.unpack_from('>I', m, p + IDS)[0]] = (rid(p), struct.unpack_from('>I', m, p + IDS + 4)[0])
                other_roots[rid(p)].append('thread-object')
            p += IDS + 8
        elif t == 0x01:
            if first:
                other_roots[rid(p)].append('jni-global')
            p += 2 * IDS
        elif t == 0x02:
            if first:
                other_roots[rid(p)].append('jni-local')
            p += IDS + 8
        elif t == 0x04:
            if first:
                other_roots[rid(p)].append('native-stack')
            p += IDS + 4
        elif t == 0x06:
            if first:
                other_roots[rid(p)].append('thread-block')
            p += IDS + 4
        elif t in ROOTS_SIMPLE:
            if first:
                other_roots[rid(p)].append(ROOTS_SIMPLE[t][0])
            p += IDS
        else:
            raise SystemExit('unknown heap sub-record 0x%x at %d' % (t, p - 1))


# pass 0: top-level records, roots, classes, big arrays
for tag, s, e in records():
    if tag == 0x01:
        strings[rid(s)] = m[s + IDS:e].decode('utf-8', 'replace')
    elif tag == 0x02:
        cls_name_sid[rid(s + 4)] = rid(s + 8 + IDS)
    elif tag == 0x04:
        frames[rid(s)] = (rid(s + IDS), rid(s + 2 * IDS), rid(s + 3 * IDS), struct.unpack_from('>I', m, s + 4 * IDS)[0],
                          struct.unpack_from('>i', m, s + 4 * IDS + 4)[0])
    elif tag == 0x05:
        ser, tser, nfr = struct.unpack_from('>III', m, s)
        traces[ser] = (tser, [rid(s + 12 + i * IDS) for i in range(nfr)])
    elif tag in (0x0C, 0x1C):
        segments.append((s, e))
        walk_heap(s, e, first=True)

cname = {cid: strings.get(sid, '?').replace('/', '.') for cid, sid in cls_name_sid.items()}
class_serial_name = {}
for tag, s, e in records():
    if tag == 0x02:
        class_serial_name[struct.unpack_from('>I', m, s)[0]] = cname.get(rid(s + 4), '?')

# flattened ref offsets per class: [(offset, field name)]
layout = {}


def ref_offsets(cid):
    if cid in layout:
        return layout[cid]
    out, off, c = [], 0, cid
    while c and c in classes:
        sup, flds = classes[c]
        for sid, ty in flds:
            if ty == 2:
                out.append((off, strings.get(sid, '?')))
            off += TSIZE[ty]
        c = sup
    layout[cid] = out
    return out


# thread names (JDK 8: Thread.name is char[])
thread_name_arr = {}   # thread obj id -> name array id
tobj_ids = {v[0]: k for k, v in thread_obj.items()}


def scan_refs(targets, want_names=False, name_arrays=None):
    refs = collections.defaultdict(list)   # target -> [(referrer id, referrer class, field)]
    found_names = {}

    def on_inst(oid, cid, d, nb):
        for off, fname in ref_offsets(cid):
            v = rid(d + off)
            if v in targets:
                refs[v].append((oid, cname.get(cid, '?'), fname))
            if want_names and fname == 'name' and oid in tobj_ids:
                thread_name_arr[oid] = v

    def on_oarr(oid, acid, d, n):
        for i in range(n):
            v = rid(d + i * IDS)
            if v in targets:
                refs[v].append((oid, cname.get(acid, '?'), '[%d]' % i))
    for s, e in segments:
        walk_heap(s, e, on_inst, on_oarr)
    return refs


level_refs = []
targets = set(big)
for lvl in range(args.depth):
    r = scan_refs(targets, want_names=(lvl == 0))
    level_refs.append(r)
    targets = set(x[0] for lst in r.values() for x in lst)
    if not targets:
        break

# thread names: Thread.name is a String (8u) or a char[]; read String.value, then the char[]s


def collect(ids):
    """one pass: char[] contents for ids that are char arrays; value-field ids for ids that are String instances"""
    chars, strval = {}, {}
    if not ids:
        return chars, strval
    scid = [c for c, n in cname.items() if n == 'java.lang.String']
    voff = [o for o, fn in ref_offsets(scid[0]) if fn == 'value'][0] if scid else None

    def on_inst(oid, cid, d, nb):
        if oid in ids and voff is not None and cid == scid[0]:
            strval[oid] = rid(d + voff)
    for s_, e_ in segments:
        walk_heap(s_, e_, on_inst, None)
    # char arrays: walk again with a primitive-array hook
    for s_, e_ in segments:
        p = s_
        while p < e_:
            t = m[p]; p += 1
            if t == 0x23:
                oid = rid(p); n = struct.unpack_from('>I', m, p + IDS + 4)[0]; ty = m[p + IDS + 8]; d = p + IDS + 9
                if oid in ids and ty == 5:
                    chars[oid] = m[d:d + 2 * n].decode('utf-16-be', 'replace')
                p = d + n * TSIZE[ty]
            elif t == 0x21:
                nb = struct.unpack_from('>I', m, p + 2 * IDS + 4)[0]; p += 2 * IDS + 8 + nb
            elif t == 0x22:
                n = struct.unpack_from('>I', m, p + IDS + 4)[0]; p += 2 * IDS + 8 + n * IDS
            elif t == 0x20:
                q = p + 7 * IDS + 8
                ncp = struct.unpack_from('>H', m, q)[0]; q += 2
                for _ in range(ncp):
                    ty = m[q + 2]; q += 3 + TSIZE[ty]
                nst = struct.unpack_from('>H', m, q)[0]; q += 2
                for _ in range(nst):
                    ty = m[q + IDS]; q += IDS + 1 + TSIZE[ty]
                nif = struct.unpack_from('>H', m, q)[0]; q += 2 + nif * (IDS + 1)
                p = q
            elif t in (0x03, 0x08, 0x02):
                p += IDS + 8
            elif t == 0x01:
                p += 2 * IDS
            elif t in (0x04, 0x06):
                p += IDS + 4
            else:
                p += IDS
    return chars, strval


need = set(thread_name_arr.values())
chars1, strval = collect(need)
chars2, _ = collect(set(strval.values()))
names_by_arr = dict(chars1)
for sid_, vid in strval.items():
    if vid in chars2:
        names_by_arr[sid_] = chars2[vid]
tname = {}
for tser, (toid, trser) in thread_obj.items():
    tname[tser] = names_by_arr.get(thread_name_arr.get(toid), '?')


def frame_str(fid):
    mn, sig, src, cser, line = frames[fid]
    return '%s.%s(%s:%s)' % (class_serial_name.get(cser, '?'), strings.get(mn, '?'), strings.get(src, '?'), line)


def thread_frame(tser, fno):
    tr = thread_obj.get(tser, (None, None))[1]
    fr = traces.get(tr, (None, []))[1]
    fs = frame_str(fr[fno]) if 0 <= fno < len(fr) else '?'
    return '"%s" frame %d %s' % (tname.get(tser, '?'), fno, fs)


def roots_of(oid):
    out = []
    for tser, fno in frame_roots.get(oid, []):
        out.append('JAVA-FRAME ' + thread_frame(tser, fno))
    for k in other_roots.get(oid, []):
        out.append(k.upper())
    return out


print('hprof %s  id size %d  segments %d  threads %d  big arrays (>= %d B): %d' % (
    args.hprof, IDS, len(segments), len(thread_obj), args.min, len(big)))
tot = 0
for aid, (ty, n, d) in sorted(big.items(), key=lambda kv: -kv[1][1] * TSIZE[kv[1][0]]):
    nbytes = n * TSIZE[ty]
    tot += nbytes
    head = bytes(m[d:d + min(16, nbytes)])
    if ty == 5:
        head = m[d:d + 32].decode('utf-16-be', 'replace')
    print('\nARRAY %x %s[%d] = %d B  head=%r' % (aid, TNAME[ty], n, nbytes, head))
    for r in roots_of(aid):
        print('    root: ' + r)
    # chains
    frontier = [(aid, '')]
    for lvl, refs in enumerate(level_refs):
        nxt = []
        for oid, path in frontier:
            for (ref, rc, fld) in refs.get(oid, [])[:8]:
                p2 = path + ' <- %s.%s' % (rc, fld)
                rr = roots_of(ref)
                print('  L%d%s [%x]%s' % (lvl + 1, p2, ref, ('  ROOTS: ' + '; '.join(rr)) if rr else ''))
                nxt.append((ref, p2))
        frontier = nxt
        if not frontier:
            break
print('\nTOTAL big arrays: %d B (%.3f GiB)' % (tot, tot / 2 ** 30))

tre = re.compile(args.threads)
print('\n=== threads with matching frames ===')
for tser, (toid, trser) in sorted(thread_obj.items()):
    fr = traces.get(trser, (None, []))[1]
    fs = [frame_str(x) for x in fr]
    if any(tre.search(x) for x in fs):
        print('\nTHREAD serial %d "%s"' % (tser, tname.get(tser, '?')))
        for i, x in enumerate(fs[:40]):
            print('   %2d %s' % (i, x))

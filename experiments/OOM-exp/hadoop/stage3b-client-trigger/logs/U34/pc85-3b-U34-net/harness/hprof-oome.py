"""S1 amendment A3: find the thread that threw the OutOfMemoryError in a HotSpot -XX:+HeapDumpOnOutOfMemoryError dump.
HotSpot's dumper writes the UTF8, LOAD CLASS, FRAME and TRACE records before the heap-dump segments, and on an OOM dump it
puts a fake frame `java.lang.OutOfMemoryError.<init>` on top of the throwing thread's stack trace. This reads the records up
to the first heap-dump segment only (a few MB of the file) and prints, for that thread's trace, its frames; with --all it
prints the top frames of every thread trace. Usage: hprof-oome.py <dump> [--all]"""
import struct, sys
path = sys.argv[1]; show_all = "--all" in sys.argv
f = open(path, "rb")
hdr = b""
while True:
    c = f.read(1)
    if c == b"\0": break
    hdr += c
idsz = struct.unpack(">I", f.read(4))[0]; f.read(8)
rid = (lambda b: int.from_bytes(b, "big"))
strings, cls_name, frames, traces = {}, {}, {}, []
nbytes = 0
while True:
    h = f.read(9)
    if len(h) < 9: break
    tag, _, ln = struct.unpack(">BII", h)
    if tag in (0x0C, 0x1C): break
    body = f.read(ln); nbytes += 9 + ln
    if tag == 0x01:
        strings[rid(body[:idsz])] = body[idsz:].decode("utf-8", "replace")
    elif tag == 0x02:
        serial = struct.unpack(">I", body[:4])[0]
        cls_name[serial] = rid(body[8 + idsz:8 + 2 * idsz])
    elif tag == 0x04:
        fid = rid(body[:idsz]); m = rid(body[idsz:2 * idsz]); src = rid(body[3 * idsz:4 * idsz])
        cserial, line = struct.unpack(">Ii", body[4 * idsz:4 * idsz + 8])
        frames[fid] = (cserial, m, src, line)
    elif tag == 0x05:
        serial, tserial, n = struct.unpack(">III", body[:12])
        ids = [rid(body[12 + i * idsz:12 + (i + 1) * idsz]) for i in range(n)]
        traces.append((serial, tserial, ids))
def fr(fid):
    c, m, src, line = frames.get(fid, (0, 0, 0, 0))
    return "%s.%s(%s:%s)" % (strings.get(cls_name.get(c, 0), "?").replace("/", "."), strings.get(m, "?"), strings.get(src, "?"), line)
print("hprof %s id size %d; header records %d bytes; %d strings, %d classes, %d frames, %d thread traces" % (
    hdr.decode(), idsz, nbytes, len(strings), len(cls_name), len(frames), len(traces)))
found = 0
for serial, tserial, ids in traces:
    top = [fr(i) for i in ids]
    is_oome = bool(top) and top[0].startswith("java.lang.OutOfMemoryError.<init>")
    if is_oome:
        found += 1
        print("OOME thread (trace %d, thread serial %d), %d frames:" % (serial, tserial, len(top)))
        for x in top[:60]: print("   at", x)
    elif show_all and top:
        print("thread serial %d: %s | %s" % (tserial, top[0], top[-1]))
if not found: print("no trace starts with OutOfMemoryError.<init>")

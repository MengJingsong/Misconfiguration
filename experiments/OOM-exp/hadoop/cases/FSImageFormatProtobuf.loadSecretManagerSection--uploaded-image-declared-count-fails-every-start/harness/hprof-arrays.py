"""U34 (design §2.3 heap dumps, V3/V5): walk a HotSpot hprof and report the live bytes in the dump (instances + arrays,
shallow, as recorded) and the 8 largest arrays with their element counts and class. Small dumps only (a starting NameNode).
Usage: hprof-arrays.py <dump>"""
import struct, sys, heapq
f = open(sys.argv[1], "rb"); data = f.read()
i = data.index(b"\0") + 1
idsz = struct.unpack(">I", data[i:i + 4])[0]; i += 12
rid = lambda b: int.from_bytes(b, "big")
TS = {2: idsz, 4: 1, 5: 2, 6: 4, 7: 8, 8: 1, 9: 2, 10: 4, 11: 8}
PN = {4: "boolean", 5: "char", 6: "float", 7: "double", 8: "byte", 9: "short", 10: "int", 11: "long"}
strings, cname = {}, {}
inst_bytes = arr_bytes = n_inst = n_arr = 0; top = []; inst_by_class = {}
hdr = 16 if idsz == 8 else 12  # rough object header estimate (compressed class pointers on 64-bit)
def push(sz, desc):
    if len(top) < 8: heapq.heappush(top, (sz, desc))
    elif sz > top[0][0]: heapq.heapreplace(top, (sz, desc))
while i < len(data):
    tag, _, ln = struct.unpack(">BII", data[i:i + 9]); i += 9; end = i + ln
    if tag == 0x01: strings[rid(data[i:i + idsz])] = data[i + idsz:end].decode("utf-8", "replace")
    elif tag == 0x02: cname[rid(data[i + 4:i + 4 + idsz])] = rid(data[i + 8 + idsz:i + 8 + 2 * idsz])
    elif tag in (0x0C, 0x1C):
        j = i
        while j < end:
            st = data[j]; j += 1
            if st == 0xFF or st == 0x05 or st == 0x07: j += idsz
            elif st == 0x01: j += 2 * idsz
            elif st in (0x02, 0x03, 0x08): j += idsz + 8
            elif st in (0x04, 0x06): j += idsz + 4
            elif st == 0x20:
                j += idsz + 4 + 6 * idsz + 4
                n = struct.unpack(">H", data[j:j + 2])[0]; j += 2
                for _ in range(n): t = data[j + 2]; j += 3 + TS[t]
                n = struct.unpack(">H", data[j:j + 2])[0]; j += 2
                for _ in range(n): t = data[j + idsz]; j += idsz + 1 + TS[t]
                n = struct.unpack(">H", data[j:j + 2])[0]; j += 2 + n * (idsz + 1)
            elif st == 0x21:
                cid = rid(data[j + idsz + 4:j + 2 * idsz + 4]); n = struct.unpack(">I", data[j + 2 * idsz + 4:j + 2 * idsz + 8])[0]
                j += 2 * idsz + 8 + n; inst_bytes += n + hdr; n_inst += 1
                inst_by_class[cid] = inst_by_class.get(cid, 0) + n + hdr
            elif st == 0x22:
                n = struct.unpack(">I", data[j + idsz + 4:j + idsz + 8])[0]; cid = rid(data[j + idsz + 8:j + 2 * idsz + 8])
                j += 2 * idsz + 8 + n * idsz; sz = 16 + 4 * n; arr_bytes += sz; n_arr += 1
                push(sz, "%s[%d]" % (strings.get(cname.get(cid, 0), "Object[]?"), n))
            elif st == 0x23:
                n = struct.unpack(">I", data[j + idsz + 4:j + idsz + 8])[0]; t = data[j + idsz + 8]
                j += idsz + 9 + n * TS[t]; sz = 16 + n * TS[t]; arr_bytes += sz; n_arr += 1
                push(sz, "%s[%d]" % (PN[t], n))
            else: raise SystemExit("unknown subrecord 0x%02x at %d" % (st, j))
    i = end
print("dump %s: %d instances %.1f MB, %d arrays %.1f MB, total live (shallow est.) %.1f MB" % (
    sys.argv[1].split("/")[-1], n_inst, inst_bytes / 1e6, n_arr, arr_bytes / 1e6, (inst_bytes + arr_bytes) / 1e6))
print("largest arrays (est. bytes, compressed oops):")
for sz, d in sorted(top, reverse=True): print("  %10d  %s" % (sz, d))

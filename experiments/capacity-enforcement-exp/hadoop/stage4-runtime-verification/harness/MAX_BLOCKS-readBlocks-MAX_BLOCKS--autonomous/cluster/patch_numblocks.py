#!/usr/bin/env python3
import struct, sys, zlib
f, path, n = sys.argv[1], sys.argv[2].encode(), int(sys.argv[3])
b = bytearray(open(f, 'rb').read())
pos, hit = 8, None
while pos + 5 <= len(b):
    opc = b[pos]
    if opc == 0xFF:
        break
    length = struct.unpack('>i', bytes(b[pos+1:pos+5]))[0]
    body = pos + 13
    if opc == 9:
        plen = struct.unpack('>H', bytes(b[body+8:body+10]))[0]
        if bytes(b[body+10:body+10+plen]) == path:
            hit = pos
            break
    pos += 1 + length + 4
if hit is None:
    sys.exit("OP_CLOSE for %s not found" % path)
nb = hit + 13 + 8 + 2 + len(path) + 2 + 8 + 8 + 8
old = struct.unpack('>i', bytes(b[nb:nb+4]))[0]
b[nb:nb+4] = struct.pack('>i', n)
length = struct.unpack('>i', bytes(b[hit+1:hit+5]))[0]
end = hit + 1 + length
b[end:end+4] = struct.pack('>I', zlib.crc32(bytes(b[hit:end])) & 0xffffffff)
open(f, 'wb').write(b)
print("patched OP_CLOSE at offset %d: numBlocks %d -> %d" % (hit, old, n))

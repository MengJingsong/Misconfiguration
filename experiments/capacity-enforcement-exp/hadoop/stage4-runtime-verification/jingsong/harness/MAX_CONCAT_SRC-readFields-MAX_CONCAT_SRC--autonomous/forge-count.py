# B3c forge-count.py (case file, A5: also prints the offsets of the count and CRC fields).
# Usage: python3 -I forge-count.py <seg.orig> <seg> <N>
import struct, sys, zlib
src, dst, n = sys.argv[1], sys.argv[2], int(sys.argv[3])
b = bytearray(open(src, 'rb').read())
pos, done = 8, False                    # header: layout version (4) + layout flags count (4)
while pos + 13 <= len(b) and b[pos] != 0xFF:  # 0xFF = OP_INVALID / preallocation fill
    L = struct.unpack('>i', b[pos+1:pos+5])[0]   # = 4 + 8 + len(fields)
    if b[pos] == 16 and not done:       # OP_CONCAT_DELETE
        t = pos + 13                    # opcode(1) + length(4) + txid(8)
        cnt = t + 2 + struct.unpack('>H', b[t:t+2])[0]   # after target path (UTF8)
        old = struct.unpack('>i', b[cnt:cnt+4])[0]
        b[cnt:cnt+4] = struct.pack('>i', n)
        b[pos+1+L:pos+5+L] = struct.pack('>I', zlib.crc32(bytes(b[pos:pos+1+L])) & 0xffffffff)
        print('txid', struct.unpack('>q', b[pos+5:pos+13])[0], 'count', old, '->', n)
        print('FIELDS count_offset=%d crc_offset=%d op_offset=%d op_len=%d' % (cnt, pos+1+L, pos, L))
        done = True
    pos += 1 + L + 4                    # opcode + L bytes + CRC
open(dst, 'wb').write(b); assert done

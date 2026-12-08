#!/usr/bin/env python3
"""U34/OC-268 fsimage builder (stage-1 design, byte level, no dependencies). Writes one fsimage file.
  forged:  mkimage.py forged OUT --txid T --lv -67 --keys K [--tokens 0] [--site sm|cm] [--no-inode] [--ns-from REAL]
  rebase:  mkimage.py rebase OUT --txid T --src REAL   (copy a real uncompressed image; new NS_INFO with transactionId=T)
"""
import argparse, struct, sys

def varint(n):
    n &= (1 << 64) - 1                      # negative int32/int64 -> 64-bit two's complement (protobuf rule)
    out = bytearray()
    while True:
        b = n & 0x7F; n >>= 7
        out.append(b | (0x80 if n else 0))
        if not n: return bytes(out)
def fv(field, n):  return varint(field << 3) + varint(n)                 # wire type 0
def fb(field, b):  return varint((field << 3) | 2) + varint(len(b)) + b  # wire type 2
def delim(msg):    return varint(len(msg)) + msg                        # writeDelimitedTo

def rd_varint(b, i):
    s = 0; n = 0
    while True:
        c = b[i]; i += 1; n |= (c & 0x7F) << s; s += 7
        if not c & 0x80: return n, i
def parse(msg):                             # -> list of (field, wiretype, value)
    i = 0; out = []
    while i < len(msg):
        k, i = rd_varint(msg, i); f, w = k >> 3, k & 7
        if w == 0: v, i = rd_varint(msg, i)
        elif w == 2:
            l, i = rd_varint(msg, i); v = msg[i:i + l]; i += l
        else: raise ValueError("wire type %d" % w)
        out.append((f, w, v))
    return out

def read_summary(data):
    (slen,) = struct.unpack(">i", data[-4:])
    sb = data[-4 - slen:-4]
    l, i = rd_varint(sb, 0)
    fields = parse(sb[i:i + l])
    secs = []
    for f, w, v in fields:
        if f == 4:
            d = {g: x for g, _, x in parse(v)}
            secs.append((d.get(1, b"").decode(), d.get(2, 0), d.get(3, 0)))
    hdr = [(f, w, v) for f, w, v in fields if f != 4]
    return hdr, secs, len(data) - 4 - slen

def summary(lv, secs, codec=None):
    m = fv(1, 1) + fv(2, lv & 0xFFFFFFFF)   # ondiskVersion = FILE_VERSION 1; layoutVersion is uint32 (5-byte varint, as the Saver)
    if codec: m += fb(3, codec.encode())
    for name, length, off in secs:
        m += fb(4, fb(1, name.encode()) + fv(2, length) + fv(3, off))
    d = delim(m)
    return d + struct.pack(">i", len(d))    # saveFileSummary: delimited summary + 4-byte length of it

def ns_info(txid, src=None):
    keep = b""
    if src is not None:                     # copy every NS_INFO field of the real image except transactionId (6)
        data = open(src, "rb").read(); _, secs, _ = read_summary(data)
        name, length, off = [s for s in secs if s[0] == "NS_INFO"][0]
        raw = data[off:off + length]; l, i = rd_varint(raw, 0)
        for f, w, v in parse(raw[i:i + l]):
            if f != 6: keep += fv(f, v) if w == 0 else fb(f, v)
    return delim(keep + fv(6, txid))

def forged(a):
    body = bytearray(b"HDFSIMG1"); secs = []
    def add(name, payload):
        secs.append((name, len(payload), len(body))); body.extend(payload)
    add("NS_INFO", ns_info(a.txid, a.ns_from))
    if not a.no_inode:                                 # lastInodeId = ROOT_INODE_ID, numInodes = 0; needed: SECRET_MANAGER ends the INODE step
        add("INODE", delim(fv(1, 16385) + fv(2, 0)))
    if a.site == "sm":
        add("SECRET_MANAGER", delim(fv(1, 0) + fv(2, 0) + fv(3, a.keys) + fv(4, a.tokens)))
    else:                                              # CACHE_MANAGER: nextDirectiveId, numPools, numDirectives (all required)
        add("CACHE_MANAGER", delim(fv(1, 1) + fv(2, a.keys) + fv(3, 0)))
    body.extend(summary(a.lv, secs))
    return bytes(body)

def rebase(a):
    data = open(a.src, "rb").read()
    hdr, secs, end = read_summary(data)
    if any(s[0].endswith("_SUB") for s in secs): sys.exit("source has sub-sections: refuse")
    codec = [v for f, w, v in hdr if f == 3]
    if codec and codec[0]: sys.exit("source image is compressed: refuse")
    lv = [v for f, w, v in hdr if f == 2][0]
    body = bytearray(data[:end])                        # magic + every original section, unchanged
    ns = ns_info(a.txid, a.src)
    new = [(n, l, o) for n, l, o in secs if n != "NS_INFO"] + [("NS_INFO", len(ns), len(body))]
    body.extend(ns)                                     # the new NS_INFO is appended; the old bytes stay as dead space
    body.extend(summary(lv, new))
    return bytes(body)

p = argparse.ArgumentParser()
p.add_argument("mode", choices=["forged", "rebase"]); p.add_argument("out")
p.add_argument("--txid", type=int, required=True); p.add_argument("--lv", type=int, default=-67)
p.add_argument("--keys", type=int, default=2147483647); p.add_argument("--tokens", type=int, default=0)
p.add_argument("--site", choices=["sm", "cm"], default="sm")
p.add_argument("--no-inode", action="store_true")   # arm A-NPE only
p.add_argument("--ns-from"); p.add_argument("--src")
a = p.parse_args()
img = forged(a) if a.mode == "forged" else rebase(a)
open(a.out, "wb").write(img)
print("%s %d bytes" % (a.out, len(img)))

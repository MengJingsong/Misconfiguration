#!/usr/bin/env python3
"""U18 forged internode peer (stage 2, 2026-12-07; design §2.5 A-G). Python 3 stdlib only; run with python3 -I.

  u18peer.py --selftest                                   S0: reproduce the design's test vectors (F) byte for byte
  u18peer.py --host 10.10.1.2 --port 7000 --from 192.0.2.86:7000 --pre-w 3 --kind {none,W,VM,HEAP,C768,C64}
             [--post-w M --post-delay-s 3] [--hold-s 60] [--conns k] [--go-file F] [--hex]

Per connection: connect -> Initiate -> read/check Accept (12 B, 10 s) -> 0.2 s -> N W frames 100 ms apart -> PRE_W_DONE
-> wait until --go-file exists (content 'go' sends the payload, 'abort' stops) -> one payload frame of --kind (W = 3 more W
frames) -> optional M W frames after --post-delay-s -> read until EOF/RST or --hold-s. Every line carries epoch ms (t=).
"""
import argparse, ipaddress, os, socket, struct, sys, time, zlib

SEED = b'\xfa\x2d\x55\xca'
def crc32s(b): return zlib.crc32(SEED + b) & 0xffffffff
def crc24(v, n=3):
    crc = 0x875060
    for _ in range(n):
        crc ^= (v & 0xff) << 16; v >>= 8
        for _ in range(8):
            crc <<= 1
            if crc & 0x1000000: crc ^= 0x1974F0B
    return crc & 0xffffff
def uvint(v):
    if v < 0x80: return bytes([v])
    for s in range(2, 9):
        if v < (1 << (7 * s)): break
    else: return b'\xff' + v.to_bytes(8, 'big')
    return bytes([((0xff << (9 - s)) & 0xff) | (v >> (8 * (s - 1)))]) + (v & ((1 << (8 * (s - 1))) - 1)).to_bytes(s - 1, 'big')
def initiate(ip='192.0.2.86', port=7000, vmin=12, vmax=12, ctype=2, framing=2):
    flags = ctype | ((framing & 1) << 2) | ((framing & 2) << 3) | (vmin << 8) | (vmin << 16) | (vmax << 24)
    a = ipaddress.ip_address(ip).packed
    b = struct.pack('>II', 0xCA552DFA, flags) + bytes([len(a) + 2]) + a + struct.pack('>H', port)
    return b + struct.pack('>I', crc32s(b))
def message(mid, created_ms, payload, verb=63, expires_ms=10000):
    return (uvint(mid) + struct.pack('>I', created_ms & 0xffffffff) + uvint(expires_ms) + uvint(verb)
            + uvint(0) + uvint(0) + uvint(len(payload)) + payload)
def frame(payload):
    h3 = len(payload) | (1 << 17)
    return h3.to_bytes(3, 'little') + crc24(h3).to_bytes(3, 'little') + payload + struct.pack('<I', crc32s(payload))

L = {'VM': 2147483647, 'HEAP': 2040109465, 'C768': 805306368, 'C64': 67108864}
W_PAYLOAD = uvint(16) + bytes(range(16))
def payload_of(kind): return W_PAYLOAD if kind == 'W' else uvint(L[kind])

VECTORS = {
    'initiate': 'ca552dfa0c0c0c1206c00002561b587d9f070f',
    'accept': '0000000c0000000c26f5673a',
    'W': '1c00027b5a440112345678a7103f00001110000102030405060708090a0b0c0d0e0f43970fab',
    'VM': '100002c60b1f0112345678a7103f000005f07fffffff06e7ca16',
    'HEAP': '100002c60b1f0112345678a7103f000005f07999999904078de8',
    'C768': '100002c60b1f0112345678a7103f000005f0300000007f8903d5',
    'C64': '0f0002ffc7270112345678a7103f000004e4000000ece7d2aa',
}
def accept_bytes(mx, use):
    b = struct.pack('>II', mx, use)
    return b + struct.pack('>I', crc32s(b))

def selftest():
    got = {'initiate': initiate().hex(), 'accept': accept_bytes(12, 12).hex()}
    for k in ('W', 'VM', 'HEAP', 'C768', 'C64'):
        got[k] = frame(message(1, 0x12345678, payload_of(k))).hex()
    ok = True
    for k, v in VECTORS.items():
        m = got[k] == v; ok &= m
        print('S0 %-8s %s %s' % (k, 'OK  ' if m else 'FAIL', got[k]))
    ex = {10000: 'a710', 16: '10', 67108864: 'e4000000', 805306368: 'f030000000', 2040109465: 'f079999999', 2147483647: 'f07fffffff'}
    for v, h in ex.items():
        m = uvint(v).hex() == h; ok &= m
        print('S0 vint %d %s %s' % (v, 'OK' if m else 'FAIL', uvint(v).hex()))
    print('S0 %s' % ('PASS' if ok else 'FAIL'))
    return 0 if ok else 1

def now(): return int(time.time() * 1000)
def out(s):
    sys.stdout.write(s + ' t=%d\n' % now()); sys.stdout.flush()

def recv_exact(s, n, timeout):
    s.settimeout(timeout); b = b''
    while len(b) < n:
        c = s.recv(n - len(b))
        if not c: raise EOFError('closed after %d bytes' % len(b))
        b += c
    return b

class Conn:
    def __init__(self, a, idx):
        self.a = a; self.idx = idx; self.mid = 0; self.sent = 0
        ip, port = a.from_.rsplit(':', 1)
        self.s = socket.create_connection((a.host, a.port), timeout=10)
        self.s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        ini = initiate(ip, int(port))
        self.s.sendall(ini); self.sent += len(ini)
        acc = recv_exact(self.s, 12, 10)
        mx, use, crc = struct.unpack('>III', acc)
        if crc != crc32s(acc[:8]): out('HANDSHAKE_BADCRC conn=%d hex=%s' % (idx, acc.hex())); raise SystemExit(3)
        out('HANDSHAKE_OK conn=%d use=%d max=%d' % (idx, use, mx))
        if use != 12: out('INVALID use=%d' % use); raise SystemExit(3)
        time.sleep(0.2)
    def send(self, kind):
        self.mid += 1
        f = frame(message(self.mid, now(), payload_of(kind)))
        self.s.sendall(f); self.sent += len(f)
        lv = 16 if kind == 'W' else L[kind]
        out('SENT conn=%d kind=%s id=%d L=%d bytes=%d total=%d' % (self.idx, kind, self.mid, lv, len(f), self.sent))
        if self.a.hex: out('HEX %s' % f.hex())

def main():
    p = argparse.ArgumentParser()
    p.add_argument('--selftest', action='store_true')
    p.add_argument('--host', default='10.10.1.2'); p.add_argument('--port', type=int, default=7000)
    p.add_argument('--from', dest='from_', default='192.0.2.86:7000')
    p.add_argument('--pre-w', type=int, default=3)
    p.add_argument('--kind', default='none', choices=['none', 'W', 'VM', 'HEAP', 'C768', 'C64'])
    p.add_argument('--post-w', type=int, default=0); p.add_argument('--post-delay-s', type=float, default=3)
    p.add_argument('--hold-s', type=float, default=60); p.add_argument('--conns', type=int, default=1)
    p.add_argument('--go-file'); p.add_argument('--go-timeout-s', type=float, default=120)
    p.add_argument('--hex', action='store_true')
    a = p.parse_args()
    if a.selftest: return selftest()
    conns = []
    for i in range(a.conns):
        c = Conn(a, i)
        for _ in range(a.pre_w):
            c.send('W'); time.sleep(0.1)
        conns.append(c)
    out('PRE_W_DONE conns=%d' % len(conns))
    if a.go_file:
        t0 = time.time(); g = ''
        while time.time() - t0 < a.go_timeout_s:
            if os.path.exists(a.go_file):
                g = open(a.go_file).read().strip()
                if g: break
            time.sleep(0.02)
        out('GO %s' % (g or 'timeout'))
        if g != 'go': out('FINAL aborted'); return 2
    if a.kind != 'none':
        for c in conns:
            if a.kind == 'W':
                for _ in range(3): c.send('W'); time.sleep(0.1)
            else:
                c.send(a.kind)
    tpay = time.time(); posted = a.post_w == 0
    for c in conns: c.s.setblocking(False)
    open_ = set(range(len(conns)))
    while open_ and time.time() - tpay < a.hold_s:
        if not posted and time.time() - tpay >= a.post_delay_s:
            for i in list(open_):
                try:
                    for _ in range(a.post_w): conns[i].send('W'); time.sleep(0.1)
                except OSError as e:
                    out('PEER_CLOSED conn=%d reason=send:%s' % (i, e.__class__.__name__)); open_.discard(i)
            posted = True
        for i in list(open_):
            try:
                d = conns[i].s.recv(65536)
                if not d: out('PEER_CLOSED conn=%d reason=EOF' % i); open_.discard(i)
                else: out('RECV conn=%d bytes=%d' % (i, len(d)))
            except BlockingIOError: pass
            except OSError as e: out('PEER_CLOSED conn=%d reason=%s' % (i, e.__class__.__name__)); open_.discard(i)
        time.sleep(0.02)
    for c in conns:
        try: c.s.close()
        except OSError: pass
    out('FINAL open_at_end=%d' % len(open_))
    return 0

if __name__ == '__main__':
    sys.exit(main())

#!/usr/bin/env python3
"""U19 forged internode peer (stage 2, 2026-12-08; A17 B30 2026-12-10: + kind FH30 (n = 2^30, the D-C control), nothing else changed; design §2.5 D'-G'). Copied from U18's verified u18peer.py (handshake,
CRC frame, vint unchanged); message() gains header params as in the design's reference code. Python 3 stdlib only; python3 -I.

  u19peer.py --selftest            S0: reproduce every vector of design §2.5 F' (and U18's Initiate/W) byte for byte
  u19peer.py --host 10.10.1.2 --port 7000 --from 192.0.2.19:7000 --pre-w 3
             --kind {none,W,WF,FVM,FHEAP,FC,FMAX,FVME,CMVM,CMMAP,SRVM,GSVM,GW}
             [--post-w M --post-delay-s 3 --post-wait-close-s S] [--hold-s 60] [--conns k] [--go-file F] [--hex]

Per connection: connect -> Initiate -> read/check Accept (12 B, 10 s) -> 0.2 s -> N W frames 100 ms apart -> PRE_W_DONE
-> wait for --go-file ('go' sends, 'abort' stops) -> the payload (WF, GW and W: 3 frames of that kind; others: one frame)
-> post-W: at --post-delay-s after the payload; if the connection was closed by the node (header failure, §2.1.6) the client
opens a NEW connection under the same from (RECONNECT_OK) and sends the M post-W there (at >= 1.5 s after the close, so the
driver can read the counters first); with --post-wait-close-s S > 0 an open connection is given up to S more seconds to
close before the post-W go on it (amendment A1) -> read until --hold-s. Every line carries epoch ms (t=).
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
def initiate(ip='192.0.2.19', port=7000, vmin=12, vmax=12, ctype=2, framing=2):
    flags = ctype | ((framing & 1) << 2) | ((framing & 2) << 3) | (vmin << 8) | (vmin << 16) | (vmax << 24)
    a = ipaddress.ip_address(ip).packed
    b = struct.pack('>II', 0xCA552DFA, flags) + bytes([len(a) + 2]) + a + struct.pack('>H', port)
    return b + struct.pack('>I', crc32s(b))
def frame(payload):
    h3 = len(payload) | (1 << 17)
    return h3.to_bytes(3, 'little') + crc24(h3).to_bytes(3, 'little') + payload + struct.pack('<I', crc32s(payload))

# design §2.5 F' reference functions
def utf(s): b = s.encode(); return struct.pack('>H', len(b)) + b
def addr(ip, port): a = ipaddress.ip_address(ip).packed; return bytes([len(a) + 2]) + a + struct.pack('>H', port)
def message(mid, created_ms, verb, params=(), payload=None, expires_ms=10000):   # payload None: message ends after params
    b = uvint(mid) + struct.pack('>I', created_ms & 0xffffffff) + uvint(expires_ms) + uvint(verb) + uvint(0) + uvint(len(params))
    for ptype, value in params:
        b += uvint(ptype) + uvint(len(value)) + value
    if payload is not None:
        b += uvint(len(payload)) + payload
    return b
FWD, CUSTOM, RANGES = 0, 14, 15; READ_RSP, ECHO_REQ, SYN = 63, 31, 14
W_PAYLOAD = uvint(16) + bytes(range(16))
N = {'FVM': 2147483647, 'FHEAP': 268435456, 'FC': 67108864, 'FMAX': 2147483645, 'FH30': 1073741824}
def kind_msg(k, mid, t):
    if k == 'W':     return message(mid, t, READ_RSP, (), W_PAYLOAD)
    if k == 'WF':    return message(mid, t, READ_RSP, [(FWD, uvint(1) + addr('192.0.2.20', 7000) + uvint(1))], W_PAYLOAD)
    if k in N:       return message(mid, t, READ_RSP, [(FWD, uvint(N[k]))])
    if k == 'FVME':  return message(mid, t, ECHO_REQ, [(FWD, uvint(2147483647))])
    if k == 'CMVM':  return message(mid, t, READ_RSP, [(CUSTOM, uvint(1) + utf('k') + uvint(2147483647))])
    if k == 'CMMAP': return message(mid, t, READ_RSP, [(CUSTOM, uvint(2147483647) + utf('k') + uvint(0))])
    if k == 'SRVM':  return message(mid, t, READ_RSP, [(RANGES, struct.pack('>i', 2147483647))])
    if k == 'GSVM':  return message(mid, t, SYN, (), utf('a') + utf('b') + struct.pack('>i', 2147483647))
    if k == 'GW':    return message(mid, t, SYN, (), utf('u19-not-this-cluster') + utf('b') + struct.pack('>i', 0))
    raise ValueError(k)
DECLARED = {'W': 0, 'WF': 1, 'FVM': N['FVM'], 'FHEAP': N['FHEAP'], 'FC': N['FC'], 'FMAX': N['FMAX'], 'FH30': N['FH30'], 'FVME': 2147483647,
            'CMVM': 2147483647, 'CMMAP': 2147483647, 'SRVM': 2147483647, 'GSVM': 2147483647, 'GW': 0}
KINDS = ['none'] + list(DECLARED)
MULTI = ('W', 'WF', 'GW')   # sent as 3 frames

VECTORS = {
    'initiate': 'ca552dfa0c0c0c1206c00002131b580bce4824',
    'accept': '0000000c0000000c26f5673a',
    'W': '1c00027b5a440112345678a7103f00001110000102030405060708090a0b0c0d0e0f43970fab',
    'WF': '2700027a6d6b0112345678a7103f000100090106c00002141b58011110000102030405060708090a0b0c0d0e0f68058050',
    'FVM': '110002de6b770112345678a7103f00010005f07fffffff39595713',
    'FHEAP': '110002de6b770112345678a7103f00010005f0100000007e98ac70',
    'FC': '100002c60b1f0112345678a7103f00010004e40000002bcb3b37',
    'FMAX': '110002de6b770112345678a7103f00010005f07ffffffd153859fd',
    'FVME': '110002de6b770112345678a7101f00010005f07fffffffe95a0a5c',
    'CMVM': '150002b5a4410112345678a7103f00010e090100016bf07ffffffff07cfd01',
    'CMMAP': '150002b5a4410112345678a7103f00010e09f07fffffff00016b0096e4cf71',
    'SRVM': '100002c60b1f0112345678a7103f00010f047fffffff493992ac',
    'GSVM': '150002b5a4410112345678a7100e00000a0001610001627fffffffc83ed258',
    'GW': '280002ef9c880112345678a7100e00001d00147531392d6e6f742d746869732d636c757374657200016200000000b6b82cd1',
    'FH30': '110002de6b770112345678a7103f00010005f040000000dc97a1bb',   # A17 B30 D-C; read back by ka_test.py's independent decoder
    'u18-initiate': 'ca552dfa0c0c0c1206c00002561b587d9f070f',
}
def accept_bytes(mx, use):
    b = struct.pack('>II', mx, use)
    return b + struct.pack('>I', crc32s(b))

def selftest():
    got = {'initiate': initiate().hex(), 'accept': accept_bytes(12, 12).hex(), 'u18-initiate': initiate('192.0.2.86').hex()}
    for k in DECLARED:
        got[k] = frame(kind_msg(k, 1, 0x12345678)).hex()
    ok = True
    for k, v in VECTORS.items():
        m = got[k] == v; ok &= m
        print('S0 %-12s %s %s' % (k, 'OK  ' if m else 'FAIL', got[k]))
    ex = {10000: 'a710', 16: '10', 67108864: 'e4000000', 268435456: 'f010000000', 2147483645: 'f07ffffffd', 2147483647: 'f07fffffff'}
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
        f = frame(kind_msg(kind, self.mid, now()))
        self.s.sendall(f); self.sent += len(f)
        out('SENT conn=%d kind=%s id=%d n=%d bytes=%d total=%d' % (self.idx, kind, self.mid, DECLARED[kind], len(f), self.sent))
        if self.a.hex: out('HEX %s' % f.hex())

def main():
    p = argparse.ArgumentParser()
    p.add_argument('--selftest', action='store_true')
    p.add_argument('--host', default='10.10.1.2'); p.add_argument('--port', type=int, default=7000)
    p.add_argument('--from', dest='from_', default='192.0.2.19:7000')
    p.add_argument('--pre-w', type=int, default=3)
    p.add_argument('--kind', default='none', choices=KINDS)
    p.add_argument('--post-w', type=int, default=0); p.add_argument('--post-delay-s', type=float, default=3)
    p.add_argument('--post-wait-close-s', type=float, default=0)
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
            if a.kind in MULTI:
                for _ in range(3): c.send(a.kind); time.sleep(0.1)
            else:
                c.send(a.kind)
    tpay = time.time()
    for c in conns: c.s.setblocking(False)
    open_ = set(range(len(conns))); closed_at = {}
    posted = set() if a.post_w > 0 else set(range(len(conns)))
    while time.time() - tpay < a.hold_s and (open_ or len(posted) < len(conns)):
        el = time.time() - tpay
        for i in range(len(conns)):
            if i in posted or el < a.post_delay_s: continue
            if i in closed_at:
                if time.time() - closed_at[i] < 1.5: continue
                try:
                    c = Conn(a, i); c.s.setblocking(False); conns[i] = c; open_.add(i)
                    out('RECONNECT_OK conn=%d' % i)
                except (OSError, EOFError, SystemExit) as e:
                    out('RECONNECT_FAIL conn=%d reason=%s' % (i, e.__class__.__name__)); posted.add(i); continue
            elif el < a.post_delay_s + a.post_wait_close_s:
                continue
            try:
                conns[i].s.setblocking(True)
                for _ in range(a.post_w): conns[i].send('W'); time.sleep(0.1)
                conns[i].s.setblocking(False)
                out('POST_W_DONE conn=%d' % i)
            except OSError as e:
                out('PEER_CLOSED conn=%d reason=send:%s' % (i, e.__class__.__name__)); open_.discard(i)
            posted.add(i)
        for i in list(open_):
            try:
                d = conns[i].s.recv(65536)
                if not d: out('PEER_CLOSED conn=%d reason=EOF' % i); open_.discard(i); closed_at.setdefault(i, time.time())
                else: out('RECV conn=%d bytes=%d' % (i, len(d)))
            except BlockingIOError: pass
            except OSError as e:
                out('PEER_CLOSED conn=%d reason=%s' % (i, e.__class__.__name__)); open_.discard(i); closed_at.setdefault(i, time.time())
        time.sleep(0.02)
    while time.time() - tpay < a.hold_s and open_:   # keep holding the (re)opened connections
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

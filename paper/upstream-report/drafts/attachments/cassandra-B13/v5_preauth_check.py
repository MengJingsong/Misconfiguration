#!/usr/bin/env python3
"""Single-connection check on protocol v5 with authentication enabled. One connection: STARTUP (v5) -> AUTHENTICATE,
never answered; then N QUERY messages (each its own v5 segment) on the unauthenticated connection; read every reply and
print opcode, error code, message and wire size; after 2 s send one more and read it (is the connection still open?).
  v5_preauth_check.py [--host 127.0.0.1] [--port 9042] [--n 3] [--query TEXT]
Needs CASSANDRA_HOME pointing to a Cassandra distribution (see driver_path.py)."""
import argparse, io, os, socket, struct, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import driver_path
driver_path.load()
from cassandra.protocol import StartupMessage, QueryMessage, _ProtocolHandler
from cassandra.segment import SegmentCodec

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument('--host', default='127.0.0.1')
ap.add_argument('--port', type=int, default=9042)
ap.add_argument('--n', type=int, default=3)
ap.add_argument('--query', default='SELECT v FROM ks1.t WHERE pk = 0')
args = ap.parse_args()
host = args.host; port = args.port; N = args.n
Q = args.query
codec = SegmentCodec()
hl = codec.header_length_with_crc
hl = hl() if callable(hl) else hl


def rx(s, n):
    b = b''
    while len(b) < n:
        c = s.recv(n - len(b))
        if not c:
            raise EOFError('closed by server')
        b += c
    return b


def seg_envelopes(s):
    hdr = rx(s, hl); h = codec.decode_header(io.BytesIO(hdr))
    p = codec.decode(io.BytesIO(rx(s, h.payload_length + 4)), h).payload
    out = []; i = 0
    while i + 9 <= len(p):
        _, _, st, op, ln = struct.unpack('>BBhBi', p[i:i + 9]); body = p[i + 9:i + 9 + ln]; i += 9 + ln
        out.append((st, op, body))
    return hl + h.payload_length + 4, out


def show(tag, wire, envs):
    for st, op, body in envs:
        if op == 0:
            code = struct.unpack('>i', body[:4])[0]; ml = struct.unpack('>H', body[4:6])[0]
            print(f'{tag}: stream {st} ERROR code {code:#06x} "{body[6:6 + ml].decode(errors="replace")}" envelope {9 + len(body)} B; segment {wire} B for {len(envs)} envelope(s)')
        else:
            print(f'{tag}: stream {st} opcode {op:#04x} body {len(body)} B; segment {wire} B')


s = socket.create_connection((host, port), timeout=5)
s.sendall(_ProtocolHandler.encode_message(StartupMessage('3.0.0', {}), 0, 5, None, False))
v, f, st, op, ln = struct.unpack('>BBhBi', rx(s, 9)); body = rx(s, ln)
print(f'STARTUP (v5) -> opcode {op:#04x} {"AUTHENTICATE " + body[2:].decode(errors="replace") if op == 3 else ""}')
enc = lambda i: (lambda b: (codec.encode(b, _ProtocolHandler.encode_message(QueryMessage(Q, 1), i, 5, None, False)), b.getvalue())[1])(io.BytesIO())
reqs = [enc(i + 1) for i in range(N)]
print(f'sending {N} QUERY "{Q}" unauthenticated, {len(reqs[0])} B each')
s.sendall(b''.join(reqs))
got = 0
while got < N:
    wire, envs = seg_envelopes(s); show('reply', wire, envs); got += len(envs)
time.sleep(2)
try:
    s.sendall(enc(N + 1)); wire, envs = seg_envelopes(s); show('after 2 s, one more', wire, envs)
    print('connection still open: yes')
except Exception as e:
    print(f'connection still open: no ({type(e).__name__} {e})')
s.close()

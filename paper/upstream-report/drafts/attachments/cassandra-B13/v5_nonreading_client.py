#!/usr/bin/env python3
"""Native protocol v5 client that sends requests but never reads the replies.

Opens --conns raw TCP connections to <host>:<port>, sets SO_RCVBUF 65,536 before connect, sends STARTUP at protocol
v5, then sends paced waves: every --period s, --per-wave QUERY messages on every connection (each its own
self-contained CRC segment, encoded with the Python driver bundled in the Cassandra distribution), stream ids 1..
per connection, until --per-conn requests per connection are sent. Optional single burst: after --burst-after waves,
send --burst requests per connection at once.

  --mode stall : never read from the sockets after the handshake.
  --mode drain : one reader thread per socket that reads and discards (prints the bytes read per socket at close).

Authentication (when the server answers STARTUP with AUTHENTICATE):
  --preauth              never answer AUTHENTICATE; the QUERY messages are sent on the unauthenticated connection.
  --user U --password P  answer with SASL PLAIN (AUTH_RESPONSE inside a v5 segment) and require AUTH_SUCCESS.
--same-request: encode one request per connection and repeat it (stream id 1), cheap for very large --per-conn.
--query: the query text; '{pk}' is replaced by a partition number 0..63. No paging options.

Stop: create the --stop-file (the sockets are then closed with SO_LINGER 0), or press Ctrl-C.
Prints LOAD_START <epoch_ms>, WAVE <epoch_ms> <sent_total>, SENT_ALL <epoch_ms> <sent_total>, CLOSED <epoch_ms>.
Needs CASSANDRA_HOME pointing to a Cassandra distribution (see driver_path.py)."""
import argparse, io, os, socket, struct, sys, time, threading
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import driver_path
driver_path.load()
from cassandra.protocol import StartupMessage, QueryMessage, AuthResponseMessage, _ProtocolHandler
from cassandra.segment import SegmentCodec

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument('--host', default='127.0.0.1')
ap.add_argument('--port', type=int, default=9042)
ap.add_argument('--conns', type=int, default=16, help='number of connections (default 16)')
ap.add_argument('--per-conn', type=int, default=2400000, help='requests per connection in total (default 2,400,000)')
ap.add_argument('--per-wave', type=int, default=6000, help='requests per connection per wave (default 6,000)')
ap.add_argument('--period', type=float, default=1.0, help='seconds between waves (default 1)')
ap.add_argument('--mode', choices=['stall', 'drain'], default='stall')
ap.add_argument('--stop-file', default='stop.flag', help='create this file to stop (default ./stop.flag)')
ap.add_argument('--burst-after', type=int, default=-1)
ap.add_argument('--burst', type=int, default=0)
ap.add_argument('--user'); ap.add_argument('--password')
ap.add_argument('--preauth', action='store_true')
ap.add_argument('--same-request', action='store_true')
ap.add_argument('--query', default='SELECT v FROM ks1.t WHERE pk = {pk}')
ap.add_argument('--dry-run', action='store_true', help='encode one request, print its size and bytes, connect to nothing')
args = ap.parse_args()

host, port, C, R, w, period, mode, stop = (args.host, args.port, args.conns, args.per_conn, args.per_wave, args.period,
                                           args.mode, args.stop_file)
burst_after = args.burst_after
burst = args.burst
USER, PASS = args.user, args.password
PREAUTH = args.preauth
QTXT = args.query
ms = lambda: int(time.time() * 1000)
codec = SegmentCodec()
HL = codec.header_length_with_crc
HL = HL() if callable(HL) else HL


def recv_exact(s, n):
    b = b''
    while len(b) < n:
        c = s.recv(n - len(b))
        if not c:
            raise SystemExit('connection closed during the handshake')
        b += c
    return b


def read_segment_envelope(s):
    """Read one self-contained uncompressed v5 segment; return (opcode, body) of its first envelope."""
    hdr = recv_exact(s, HL)
    h = codec.decode_header(io.BytesIO(hdr))
    seg = codec.decode(io.BytesIO(recv_exact(s, h.payload_length + 4)), h)
    p = seg.payload
    _, _, _, op, ln = struct.unpack('>BBhBi', p[:9])
    return op, p[9:9 + ln]


def seg(msg_bytes):
    b = io.BytesIO(); codec.encode(b, msg_bytes); return b.getvalue()


def enc(k, i):
    msg = _ProtocolHandler.encode_message(QueryMessage(QTXT.format(pk=(k * 4 + i) % 64), 1), (i % 32767) + 1, 5, None, False)
    return seg(msg)


if args.dry_run:
    st = _ProtocolHandler.encode_message(StartupMessage('3.0.0', {}), 0, 5, None, False)
    r = enc(0, 0)
    print(f'DRY_RUN STARTUP {len(st)} B {st.hex()}')
    print(f'DRY_RUN REQ_BYTES {len(r)} (one request incl. segment framing) {r.hex()}')
    sys.exit(0)

socks = []
t_login0 = time.time()
for k in range(C):
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 65536)
    s.connect((host, port))
    s.sendall(_ProtocolHandler.encode_message(StartupMessage('3.0.0', {}), 0, 5, None, False))
    ver, flags, stream, opcode, length = struct.unpack('>BBhBi', recv_exact(s, 9))
    body = recv_exact(s, length)
    if opcode == 0x03:  # AUTHENTICATE
        if PREAUTH:
            pass  # never answered
        elif USER is not None:
            tok = b'\0' + USER.encode() + b'\0' + PASS.encode()
            s.sendall(seg(_ProtocolHandler.encode_message(AuthResponseMessage(tok), 0, 5, None, False)))
            op, b2 = read_segment_envelope(s)
            if op != 0x10:
                raise SystemExit(f'expected AUTH_SUCCESS (0x10), got opcode {op:#x} {b2[:160]!r}')
        else:
            raise SystemExit('server asked for authentication; use --user/--password or --preauth')
    elif opcode != 0x02:
        raise SystemExit(f'expected READY (0x02), got opcode {opcode:#x}')
    elif PREAUTH or USER is not None:
        raise SystemExit('server sent READY: authentication is not on')
    socks.append(s)
print(f'READY {C} sockets; SO_RCVBUF {socks[0].getsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF)}; mode {mode}; '
      f'auth {"PREAUTH (AUTHENTICATE unanswered)" if PREAUTH else (USER or "none")}; handshakes {time.time() - t_login0:.1f} s; '
      f'query {QTXT!r}', flush=True)


if args.same_request:   # one encoded request repeated (stream id 1, pk k*4 % 64): cheap for very large R
    reqs = [[enc(k, 0)] * R for k in range(C)]
else:
    reqs = [[enc(k, i) for i in range(R)] for k in range(C)]
print(f'REQ_BYTES {len(reqs[0][0])} (one request incl. segment framing)', flush=True)
drained = [0] * C
if mode == 'drain':
    def reader(k):
        s = socks[k]
        try:
            while True:
                c = s.recv(1 << 20)
                if not c:
                    break
                drained[k] += len(c)
        except OSError:
            pass
    for k in range(C):
        threading.Thread(target=reader, args=(k,), daemon=True).start()
sent = [0] * C
t0 = time.time()
print(f'LOAD_START {ms()}', flush=True)
wave = 0
while min(sent) < R and not os.path.exists(stop):
    n = burst if wave == burst_after else w
    for k in range(C):
        m = min(n, R - sent[k])
        if m > 0:
            socks[k].sendall(b''.join(reqs[k][sent[k]:sent[k] + m]))
            sent[k] += m
    wave += 1
    print(f'WAVE {ms()} {sum(sent)}', flush=True)
    nxt = t0 + wave * period
    while time.time() < nxt and not os.path.exists(stop):
        time.sleep(min(0.05, max(0.0, nxt - time.time())))
print(f'SENT_ALL {ms()} {sum(sent)}', flush=True)
while not os.path.exists(stop):
    time.sleep(0.2)
for s in socks:
    try:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack('ii', 1, 0)); s.close()
    except OSError:
        pass
print(f'CLOSED {ms()} drained_bytes {sum(drained)} per_socket {drained}', flush=True)

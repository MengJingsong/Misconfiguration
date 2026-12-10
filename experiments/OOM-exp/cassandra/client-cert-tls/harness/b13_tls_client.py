#!/usr/bin/env python3
"""B13 pre-auth non-reading client over TLS. From paper/upstream-report/drafts/attachments/cassandra-B13/
v5_nonreading_client.py (= stage-3b stall5.py) with these changes only: every socket is wrapped in TLS (client context
from tlscql.make_ctx: server verified against --ca; client certificate --cert/--key, or none with --nocert); the per-wave
bytes are pre-joined once per connection (the original kept an R-long list of references); a send that blocks for
--send-timeout s ends the client (node unresponsive); --duration caps the run. Frames are byte-identical to the
original pre-auth arm: STARTUP v5, AUTHENTICATE never answered, then the same encoded v5 QUERY segment (stream id 1,
--same-request) repeated, --per-wave per connection every --period s, never reading.

Modes
  default (CERT-NOROLE): open --conns TLS connections (SO_RCVBUF 65,536 before connect), STARTUP v5, require
           AUTHENTICATE, then paced waves until --per-conn per connection, --duration, or the stop file.
  --nocert-loop (NOCERT): --conns worker threads; each, once per --period s, makes a fresh attempt with NO client
           certificate: connect + handshake, STARTUP v5, then one wave of the same QUERY bytes, then waits <= 5 s for
           any reply byte. Every attempt is logged (ATTEMPT <ms> <worker> <stage> <reply_bytes> <error>). Ends after
           --duration or on the stop file. Prints a TOTALS line.
Prints LOAD_START <ms>, WAVE <ms> <sent_total> (every 10th wave), SENT_ALL/STOPPED <ms> <sent_total>, CLOSED <ms>."""
import argparse, os, socket, ssl, struct, sys, time, threading
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tlscql as T
from tlscql import StartupMessage, QueryMessage, _ProtocolHandler

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument('--host', default='127.0.0.1'); ap.add_argument('--port', type=int, default=9042)
ap.add_argument('--ca', required=True); ap.add_argument('--cert'); ap.add_argument('--key')
ap.add_argument('--nocert-loop', action='store_true')
ap.add_argument('--conns', type=int, default=16); ap.add_argument('--per-conn', type=int, default=2400000)
ap.add_argument('--per-wave', type=int, default=6000); ap.add_argument('--period', type=float, default=1.0)
ap.add_argument('--duration', type=float, default=1e9); ap.add_argument('--send-timeout', type=float, default=60)
ap.add_argument('--stop-file', default='stop.flag')
ap.add_argument('--query', default='SELECT v FROM b13.t WHERE pk = {pk}')
args = ap.parse_args()
C, R, w, period, stop = args.conns, args.per_conn, args.per_wave, args.period, args.stop_file
ms = T.ms
STARTUP = _ProtocolHandler.encode_message(StartupMessage('3.0.0', {}), 0, 5, None, False)


def enc(k):  # the original's --same-request encoding: enc(k, 0) -> stream id 1, pk (k*4) % 64
    return T.seg(_ProtocolHandler.encode_message(QueryMessage(args.query.format(pk=(k * 4) % 64), 1), 1, 5, None, False))


def stopped():
    return os.path.exists(stop)


t_start = time.time()
if args.nocert_loop:
    ctx = T.make_ctx(args.ca)  # no client certificate
    lock = threading.Lock(); tot = {'attempts': 0, 'handshake_err': 0, 'post_handshake_err': 0, 'reply_bytes': 0,
                                    'replies': 0, 'bytes_sent': 0, 'connect_err': 0}
    print(f'NOCERT_LOOP conns {C} period {period} per_wave {w} REQ_BYTES {len(enc(0))}', flush=True)
    print(f'LOAD_START {ms()}', flush=True)

    def worker(k):
        wave_bytes = enc(k) * w; i = 0
        while not stopped() and time.time() - t_start < args.duration:
            st = time.time(); stage = 'connect'; rb = 0; err = ''; sent = 0
            raw = socket.socket(socket.AF_INET, socket.SOCK_STREAM); raw.settimeout(10)
            s = raw
            try:
                raw.connect((args.host, args.port)); stage = 'handshake'
                s = ctx.wrap_socket(raw, server_hostname=None)
                stage = 'send'
                s.sendall(STARTUP); sent += len(STARTUP)
                s.sendall(wave_bytes); sent += len(wave_bytes)
                stage = 'read'; s.settimeout(5)
                d = s.recv(65536)
                rb = len(d)
                err = 'EOF' if rb == 0 else 'GOT_REPLY ' + T.printable(d, 60)
            except Exception as e:
                err = repr(e).replace('\n', ' ')[:160]
            finally:
                try:
                    s.close()
                except Exception:
                    pass
            with lock:
                tot['attempts'] += 1; tot['bytes_sent'] += sent; tot['reply_bytes'] += rb
                tot['replies'] += 1 if rb else 0
                if stage == 'connect': tot['connect_err'] += 1
                elif stage == 'handshake': tot['handshake_err'] += 1
                else: tot['post_handshake_err'] += 1
            print(f'ATTEMPT {int(st*1000)} {k} {stage} {rb} {err}', flush=True)
            i += 1
            nxt = t_start + i * period
            while time.time() < nxt and not stopped():
                time.sleep(min(0.05, max(0.0, nxt - time.time())))
    th = [threading.Thread(target=worker, args=(k,), daemon=True) for k in range(C)]
    for t in th: t.start()
    for t in th: t.join()
    print(f'STOPPED {ms()} TOTALS ' + ' '.join(f'{a}={b}' for a, b in tot.items()), flush=True)
    sys.exit(0)

ctx = T.make_ctx(args.ca, args.cert, args.key)
socks = []; t_login0 = time.time()
for k in range(C):
    s = T.tls_connect(args.host, args.port, ctx, timeout=30, rcvbuf=65536)
    s.sendall(STARTUP)
    op, body = T.read_envelope(s)
    if op != 0x03:
        raise SystemExit(f'expected AUTHENTICATE (0x03), got {op:#x} {body[:160]!r}')
    socks.append(s)  # AUTHENTICATE is never answered
s0 = socks[0]
print(f'READY {C} TLS sockets; {s0.version()} {s0.cipher()[0]}; SO_RCVBUF {s0.getsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF)}; '
      f'cert {args.cert}; auth PREAUTH (AUTHENTICATE unanswered); handshakes {time.time() - t_login0:.1f} s; '
      f'query {args.query!r}', flush=True)
waves = [enc(k) * w for k in range(C)]
print(f'REQ_BYTES {len(enc(0))} (one request incl. segment framing); WAVE_BYTES {len(waves[0])}', flush=True)
for s in socks:
    s.settimeout(args.send_timeout)
sent = [0] * C; t0 = time.time(); wave = 0; why = 'SENT_ALL'
print(f'LOAD_START {ms()}', flush=True)
try:
    while min(sent) < R and not stopped():
        if time.time() - t0 >= args.duration:
            why = 'DURATION'; break
        for k in range(C):
            m = min(w, R - sent[k])
            if m > 0:
                socks[k].sendall(waves[k] if m == w else enc(k) * m)
                sent[k] += m
        wave += 1
        if wave % 10 == 0:
            print(f'WAVE {ms()} {sum(sent)}', flush=True)
        nxt = t0 + wave * period
        while time.time() < nxt and not stopped():
            time.sleep(min(0.05, max(0.0, nxt - time.time())))
except Exception as e:
    why = 'SEND_ERROR ' + repr(e)[:160]
print(f'{why} {ms()} {sum(sent)}', flush=True)
while not stopped():
    time.sleep(0.2)
for s in socks:
    try:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack('ii', 1, 0)); s.close()
    except OSError:
        pass
print(f'CLOSED {ms()} sent {sum(sent)}', flush=True)

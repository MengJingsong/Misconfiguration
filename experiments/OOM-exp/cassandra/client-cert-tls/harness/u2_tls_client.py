#!/usr/bin/env python3
"""U2 stalled pre-STARTUP frames over TLS. From paper/upstream-report/drafts/attachments/cassandra-B9-U2/
prelogin_stall_client.py (= stage-3b U2 stall_client.py), 'partial' mode, with these changes only: each connection is
wrapped in TLS (server verified against <ca>; client certificate <cert>/<key>, or none if <cert> is '-'); the
"node gone" early stop counts only TCP connect failures (a TLS refusal is logged per connection, not counted as node
gone); a per-connection line also records the TLS stage that failed and the bytes sent. Bytes on the wire inside TLS
are the original's: a 9-byte v4 header (OPTIONS, stream 1, body length L), then L-1 zero bytes, no STARTUP.
usage: u2_tls_client.py <ca> <cert|-> <key|-> [host] [port] [k_max] [L] [rate_per_s] [hold_s]
       defaults:                            127.0.0.1 9042 1120 16777207 10 60
One line per connection: "conn i t_ms ok sent=<bytes>" or "conn i t_ms err stage=<connect|handshake|send> sent=<bytes> <repr>".
Then "holding <n_ok> of <attempted> after <s> s", sleep hold_s, liveness check ("alive a closed c unexpected u"), "done <ms>"."""
import os, select, socket, ssl, struct, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tlscql as T

_a = sys.argv[1:]
ca, cert, key = _a[0], _a[1], _a[2]
_d = ['127.0.0.1', '9042', '1120', '16777207', '10', '60']
_r = _a[3:] + _d[len(_a[3:]):]
host, port, K, L, rate, hold = _r[0], int(_r[1]), int(_r[2]), int(_r[3]), float(_r[4]), int(_r[5])
ctx = T.make_ctx(ca, None if cert == '-' else cert, None if key == '-' else key)
ms = T.ms
chunk = b'\0' * 65536
socks = []; t0 = time.time(); consec = 0; attempted = 0
print('START %d cert %s k_max %d L %d rate %s hold %d' % (ms(), cert, K, L, rate, hold), flush=True)
for i in range(K):
    due = t0 + i / rate
    now = time.time()
    if due > now:
        time.sleep(due - now)
    attempted += 1
    raw = socket.socket(socket.AF_INET, socket.SOCK_STREAM); raw.settimeout(10)
    s = raw; stage = 'connect'; sent = 0
    try:
        raw.connect((host, port))
    except Exception as e:
        print('conn %d %d err stage=connect sent=0 %r' % (i, ms(), e), flush=True)
        raw.close(); consec += 1
        if consec >= 20:
            print('stop: node gone at %d' % i, flush=True)
            break
        continue
    consec = 0
    try:
        stage = 'handshake'
        s = ctx.wrap_socket(raw, server_hostname=None)
        stage = 'send'
        s.settimeout(60)
        s.sendall(struct.pack('>BBhBI', 0x04, 0, 1, 0x05, L)); sent += 9
        while sent - 9 < L - 1:
            n = min(65536, L - 1 - (sent - 9)); s.sendall(chunk[:n]); sent += n
        s.settimeout(None)
        socks.append(s)
        if len(socks) == 1:
            print('tls %s %s' % (s.version(), s.cipher()[0]), flush=True)
        print('conn %d %d ok sent=%d' % (i, ms(), sent), flush=True)
    except Exception as e:
        print('conn %d %d err stage=%s sent=%d %r' % (i, ms(), stage, sent, e), flush=True)
        try:
            s.close()
        except Exception:
            pass
print('holding %d of %d after %.1f s' % (len(socks), attempted, time.time() - t0), flush=True)
time.sleep(hold)
alive = closed = unexpected = 0
try:
    r, _, _ = select.select(socks, [], [], 0) if socks else ([], [], [])
except Exception:
    r = []
rs = set(r)
for s in socks:
    if s in rs or s.pending():
        try:
            s.settimeout(0.5); d = s.recv(1)
        except (socket.timeout, ssl.SSLWantReadError):
            d = None  # only TLS records without application data (e.g. session tickets): still open
        except Exception:
            d = b''
        if d is None:
            alive += 1; continue
        if d == b'':
            closed += 1
        else:
            unexpected += 1; alive += 1
    else:
        alive += 1
print('alive %d closed %d unexpected %d' % (alive, closed, unexpected), flush=True)
for s in socks:
    try:
        s.close()
    except Exception:
        pass
print('done %d' % ms(), flush=True)

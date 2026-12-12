#!/usr/bin/env python3
"""Victim probe (old-branches). One NEW plaintext v4 connection per attempt with the shipped default superuser
(cassandra/cassandra, the only role on a fresh node): TCP -> STARTUP v4 -> AUTHENTICATE -> AUTH_RESPONSE (PLAIN) ->
AUTH_SUCCESS -> QUERY 'SELECT release_version FROM system.local' (CL ONE) -> RESULT -> close.
One attempt per period (next tick after the previous attempt ends); ok only if RESULT arrives within the deadline.
  probe.py <host> <port> <stop_file> <period_s> <deadline_s>
CSV on stdout: epoch_ms,ok,latency_ms,detail"""
import os, socket, struct, sys, time
host, port, stopf, period, dl = sys.argv[1], int(sys.argv[2]), sys.argv[3], float(sys.argv[4]), float(sys.argv[5])

def frame(op, body, stream=1):
    return struct.pack('>BBhBI', 4, 0, stream, op, len(body)) + body

def recvn(s, n, end):
    b = b''
    while len(b) < n:
        s.settimeout(max(0.01, end - time.time()))
        c = s.recv(n - len(b))
        if not c:
            raise EOFError('closed')
        b += c
    return b

def rd(s, end):
    v, f, st, op, n = struct.unpack('>BBhBI', recvn(s, 9, end))
    return op, (recvn(s, n, end) if n else b'')

STARTUP = frame(1, struct.pack('>H', 1) + struct.pack('>H', 11) + b'CQL_VERSION' + struct.pack('>H', 5) + b'3.0.0')
TOK = b'\0cassandra\0cassandra'
AUTH = frame(0x0F, struct.pack('>i', len(TOK)) + TOK, 2)
Q = b'SELECT release_version FROM system.local'
QUERY = frame(7, struct.pack('>i', len(Q)) + Q + struct.pack('>HB', 1, 0), 3)

def attempt():
    t0 = time.time(); end = t0 + dl; s = None
    try:
        s = socket.socket(); s.settimeout(dl); s.connect((host, port))
        s.sendall(STARTUP); op, _ = rd(s, end)
        if op != 3: return 0, 'startup->op%d' % op
        s.sendall(AUTH); op, _ = rd(s, end)
        if op != 0x10: return 0, 'auth->op%d' % op
        s.sendall(QUERY); op, _ = rd(s, end)
        if op != 8: return 0, 'query->op%d' % op
        return 1, 'ok'
    except Exception as e:
        return 0, type(e).__name__
    finally:
        if s is not None:
            try: s.close()
            except Exception: pass

print('epoch_ms,ok,latency_ms,detail', flush=True)
nxt = time.time()
while not os.path.exists(stopf):
    t0 = time.time(); ok, d = attempt(); t1 = time.time()
    print('%d,%d,%d,%s' % (t0 * 1000, ok, (t1 - t0) * 1000, d), flush=True)
    nxt += period
    while nxt < t1: nxt += period
    time.sleep(max(0, nxt - time.time()))

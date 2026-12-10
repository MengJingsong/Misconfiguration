#!/usr/bin/env python3
"""Legitimate-client probe: a NEW connection per attempt, with a valid client certificate AND a role.
Each attempt: TCP connect -> TLS handshake (cert probe.pem) -> STARTUP v4 -> SASL PLAIN as <user> -> AUTH_SUCCESS ->
QUERY 'SELECT release_version FROM system.local' (CL ONE) -> RESULT -> close. One attempt starts every <period> s (the
next one starts at the next tick after the previous ended); an attempt that has not finished after <deadline> s fails.
Output CSV: start_ms,result(ok|fail),stage_reached,latency_ms,error
  probe.py <host> <port> <ca> <cert> <key> <user> <password> <stop-file> [period=1] [deadline=5]"""
import os, sys, time, socket
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tlscql as T

host, port, ca, cert, key, user, pw, stop = sys.argv[1:9]
port = int(port)
period = float(sys.argv[9]) if len(sys.argv) > 9 else 1.0
deadline = float(sys.argv[10]) if len(sys.argv) > 10 else 5.0
ctx = T.make_ctx(ca, cert, key)
print('start_ms,result,stage,latency_ms,error', flush=True)
t0 = time.time(); k = 0
while not os.path.exists(stop):
    st = time.time(); stage = 'tcp+tls'; s = None
    try:
        s = T.tls_connect(host, port, ctx, timeout=deadline)
        stage = 'startup+auth'
        rem = deadline - (time.time() - st)
        if rem <= 0:
            raise socket.timeout('deadline')
        s.settimeout(rem)
        T.login_v4(s, user, pw)
        stage = 'query'
        rem = deadline - (time.time() - st)
        if rem <= 0:
            raise socket.timeout('deadline')
        s.settimeout(rem)
        op, body = T.query_v4(s, 'SELECT release_version FROM system.local')
        if op != 0x08:
            raise RuntimeError('query reply %s %s' % (T.OPN.get(op, hex(op)), T.printable(body, 120)))
        lat = (time.time() - st) * 1000
        if lat > deadline * 1000:
            raise socket.timeout('deadline')
        print('%d,ok,done,%.1f,' % (int(st * 1000), lat), flush=True)
    except Exception as e:
        err = repr(e).replace(',', ';').replace('\n', ' ')[:200]
        print('%d,fail,%s,%.1f,%s' % (int(st * 1000), stage, (time.time() - st) * 1000, err), flush=True)
    finally:
        if s is not None:
            try:
                s.close()
            except Exception:
                pass
    k = int((time.time() - t0) / period) + 1   # next tick after this attempt ended
    while time.time() < t0 + k * period and not os.path.exists(stop):
        time.sleep(min(0.05, max(0.0, t0 + k * period - time.time())))

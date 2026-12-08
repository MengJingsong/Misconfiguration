#!/usr/bin/env python3
"""U18 victim probe ("other users", design §2.5): native protocol v4 to 127.0.0.1:9042, STARTUP then every 500 ms
QUERY 'SELECT release_version FROM system.local' (ONE). Reconnects every 1 s on failure. Stops when --stop-file exists.
Output CSV: epoch_ms,latency_ms,outcome   (outcome: ok | err:<what>)."""
import argparse, os, socket, struct, sys, time

def now(): return int(time.time() * 1000)
def frame(stream, op, body): return struct.pack('>BBhBi', 0x04, 0, stream, op, len(body)) + body
def sstr(s): b = s.encode(); return struct.pack('>H', len(b)) + b
def lstr(s): b = s.encode(); return struct.pack('>i', len(b)) + b
def recv_exact(s, n):
    b = b''
    while len(b) < n:
        c = s.recv(n - len(b))
        if not c: raise EOFError('closed')
        b += c
    return b
def rpc(s, stream, op, body):
    s.sendall(frame(stream, op, body))
    h = recv_exact(s, 9)
    ver, fl, st, rop, ln = struct.unpack('>BBhBi', h)
    recv_exact(s, ln)
    return rop

def main():
    p = argparse.ArgumentParser()
    p.add_argument('--host', default='127.0.0.1'); p.add_argument('--port', type=int, default=9042)
    p.add_argument('--stop-file', required=True); p.add_argument('--interval-ms', type=int, default=500)
    a = p.parse_args()
    s = None; stream = 0
    print('epoch_ms,latency_ms,outcome'); sys.stdout.flush()
    while not os.path.exists(a.stop_file):
        t0 = now()
        try:
            if s is None:
                s = socket.create_connection((a.host, a.port), timeout=2)
                s.settimeout(2)
                op = rpc(s, 0, 0x01, struct.pack('>H', 1) + sstr('CQL_VERSION') + sstr('3.0.0'))
                if op != 0x02: raise RuntimeError('startup op %d' % op)
            stream = (stream % 30000) + 1
            op = rpc(s, stream, 0x07, lstr('SELECT release_version FROM system.local') + struct.pack('>HB', 1, 0))
            if op != 0x08: raise RuntimeError('op%d' % op)
            print('%d,%d,ok' % (t0, now() - t0))
        except Exception as e:
            print('%d,%d,err:%s' % (t0, now() - t0, e.__class__.__name__))
            try:
                if s: s.close()
            except OSError: pass
            s = None
            sys.stdout.flush(); time.sleep(1); continue
        sys.stdout.flush()
        time.sleep(max(0, a.interval_ms - (now() - t0)) / 1000.0)

if __name__ == '__main__':
    main()

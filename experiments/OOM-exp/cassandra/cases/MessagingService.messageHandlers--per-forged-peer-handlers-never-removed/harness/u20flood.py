#!/usr/bin/env python3
"""U20 multi-handshake driver (design §2.5 E). A thin wrapper around U18's u18peer.py, copied unchanged next to this file;
only its initiate(), crc32s() and recv_exact() are used. Python 3 stdlib; run with python3 -I (the script's directory is
put on sys.path explicitly because -I leaves it out).

  u20flood.py --selftest
  u20flood.py --host 10.10.1.3 --port 7000 --mode {mixed,port,fixed} --start 0 --count N --workers 8 --rate R
              [--close {fin,rst,keep}] [--timeout-s 10] [--stop-file F] [--max-refused 50]

Handshake i (start <= i < start+count) claims from_of(mode, i); worker w takes i = start+w, start+w+W, ... at rate R/W per
second (R = 0: unpaced). Per handshake: connect, Initiate (19 B), read the 12-B Accept, check it is Accept(12, 12) with a
valid CRC, close (fin: normal close; rst: SO_LINGER 0; keep: leave open). No message frame is ever sent.
"""
import argparse, multiprocessing as mp, os, socket, struct, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from u18peer import initiate, crc32s, recv_exact

HOSTS = (['192.0.2.%d' % h for h in range(1, 255)] + ['198.51.100.%d' % h for h in range(1, 255)]
         + ['203.0.113.%d' % h for h in range(1, 255)])                 # 762 TEST-NET hosts (RFC 5737)
def from_of(mode, i):
    if mode == 'mixed': return HOSTS[i % 762], 1024 + i // 762          # address x port, 49,158,144 keys
    if mode == 'port':  return '198.51.100.20', 1024 + i                # port only, i < 64,512
    return '192.0.2.21', 7000                                           # fixed: one claimed peer
ACC = struct.pack('>II', 12, 12)
KEPT = []

def now(): return int(time.time() * 1000)
def one(a, ip, port):
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        s.settimeout(a.timeout_s)
        if a.close == 'rst': s.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack('ii', 1, 0))
        s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        s.connect((a.host, a.port))
        s.sendall(initiate(ip, port))
        acc = recv_exact(s, 12, a.timeout_s)
        if acc[:8] != ACC or struct.unpack('>I', acc[8:])[0] != crc32s(acc[:8]): return 'badaccept'
        if a.close == 'keep': KEPT.append(s); s = None
        return 'ok'
    except ConnectionRefusedError: return 'refused'
    except socket.timeout: return 'timeout'
    except (EOFError, OSError): return 'error'
    finally:
        if s is not None: s.close()

def worker(a, w):
    c = dict(ok=0, refused=0, timeout=0, error=0, badaccept=0); n = 0; run_refused = 0
    idx = range(a.start + w, a.start + a.count, a.workers)
    gap = a.workers / a.rate if a.rate > 0 else 0.0; t0 = time.time()
    for k, i in enumerate(idx):
        if gap: 
            d = t0 + k * gap - time.time()
            if d > 0: time.sleep(d)
        ip, port = from_of(a.mode, i)
        r = one(a, ip, port); c[r] += 1; n += 1
        run_refused = run_refused + 1 if r == 'refused' else 0
        if n % a.log_every == 0 or n == len(idx) or run_refused >= a.max_refused:
            print('PROG w=%d done=%d last=%s:%d %s t=%d' % (w, n, ip, port, ' '.join('%s=%d' % kv for kv in c.items()), now()), flush=True)
        if run_refused >= a.max_refused:
            print('WSTOP w=%d reason=refused t=%d' % (w, now()), flush=True); break
        if a.stop_file and k % 100 == 0 and os.path.exists(a.stop_file):
            print('WSTOP w=%d reason=stopfile t=%d' % (w, now()), flush=True); break
    if a.close == 'keep' and KEPT:
        print('KEEP w=%d open=%d t=%d' % (w, len(KEPT), now()), flush=True); time.sleep(a.keep_s)

def selftest():
    ok = initiate('192.0.2.86', 7000).hex() == 'ca552dfa0c0c0c1206c00002561b587d9f070f'
    print('S0 u18 initiate vector %s' % ('OK' if ok else 'FAIL'))
    for mode, i in (('mixed', 0), ('mixed', 761), ('mixed', 762), ('mixed', 99999), ('port', 0), ('port', 999), ('fixed', 5)):
        ip, port = from_of(mode, i); print('S0 %s %d -> %s:%d %s' % (mode, i, ip, port, initiate(ip, port).hex()))
    keys = {from_of('mixed', i) for i in range(200000)}; ok &= len(keys) == 200000
    print('S0 mixed 0..199999 distinct=%d' % len(keys)); print('S0 %s' % ('PASS' if ok else 'FAIL')); return 0 if ok else 1

def main():
    p = argparse.ArgumentParser()
    p.add_argument('--selftest', action='store_true')
    p.add_argument('--host', default='10.10.1.3'); p.add_argument('--port', type=int, default=7000)
    p.add_argument('--mode', choices=['mixed', 'port', 'fixed'], default='mixed')
    p.add_argument('--start', type=int, default=0); p.add_argument('--count', type=int, default=1000)
    p.add_argument('--workers', type=int, default=8); p.add_argument('--rate', type=float, default=0)
    p.add_argument('--close', choices=['fin', 'rst', 'keep'], default='fin'); p.add_argument('--keep-s', type=float, default=60)
    p.add_argument('--timeout-s', type=float, default=10); p.add_argument('--stop-file')
    p.add_argument('--max-refused', type=int, default=50); p.add_argument('--log-every', type=int, default=1000)
    a = p.parse_args()
    if a.selftest: return selftest()
    if a.mode == 'port' and a.start + a.count > 64512: p.error('port mode: start+count <= 64512')
    print('START mode=%s start=%d count=%d workers=%d rate=%g close=%s first=%s:%d t=%d' % ((a.mode, a.start, a.count, a.workers, a.rate, a.close) + from_of(a.mode, a.start) + (now(),)), flush=True)
    ps = [mp.Process(target=worker, args=(a, w)) for w in range(a.workers)]
    for x in ps: x.start()
    for x in ps: x.join()
    print('FINAL t=%d' % now(), flush=True); return 0

if __name__ == '__main__':
    sys.exit(main())

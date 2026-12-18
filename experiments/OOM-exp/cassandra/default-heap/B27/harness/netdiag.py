#!/usr/bin/env python3
"""A11 B27 environment diagnostic (not a reading, no Cassandra): does plain TCP ingress at 10 GbE line rate keep pc72 up?
  netdiag.py sink <port> <seconds>                  (victim) accept, read and discard; print rx MB/s per second
  netdiag.py send <host> <port> <conns> <MB each>   (client) send zeros on <conns> connections
"""
import socket, sys, threading, time
if sys.argv[1] == 'sink':
    port, secs = int(sys.argv[2]), float(sys.argv[3])
    s = socket.socket(); s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1); s.bind(('0.0.0.0', port)); s.listen(4096)
    s.settimeout(1.0)
    tot = [0]
    def rd(c):
        while True:
            b = c.recv(1 << 20)
            if not b:
                break
            tot[0] += len(b)
        c.close()
    end = time.time() + secs; last, lt = 0, time.time()
    while time.time() < end:
        try:
            c, _ = s.accept(); threading.Thread(target=rd, args=(c,), daemon=True).start()
        except socket.timeout:
            pass
        if time.time() - lt >= 1:
            print(f'{int(time.time())} rx_MBps={(tot[0] - last) / 1e6 / (time.time() - lt):.0f} total_MB={tot[0] / 1e6:.0f}', flush=True)
            last, lt = tot[0], time.time()
    print('sink done', tot[0], flush=True)
else:
    host, port, n, mb = sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), int(sys.argv[5])
    buf = b'\0' * (1 << 20)
    def snd():
        c = socket.create_connection((host, port))
        for _ in range(mb):
            c.sendall(buf)
        c.close()
    ts = [threading.Thread(target=snd) for _ in range(n)]
    t0 = time.time(); [t.start() for t in ts]; [t.join() for t in ts]
    print(f'sent {n * mb} MB in {time.time() - t0:.1f} s', flush=True)

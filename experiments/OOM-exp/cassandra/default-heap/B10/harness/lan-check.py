#!/usr/bin/env python3
"""B10-r2 LAN check (pre-design): one-way TCP throughput with P parallel streams.
  lan-check.py recv <port> <P>          (victim pc89: accept P connections, count bytes, print MB/s)
  lan-check.py send <host> <port> <P> <seconds>   (client pc85)"""
import socket, sys, threading, time
if sys.argv[1] == 'recv':
    port, P = int(sys.argv[2]), int(sys.argv[3])
    s = socket.socket(); s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1); s.bind(('0.0.0.0', port)); s.listen(P)
    tot = [0] * P; t = []
    def rd(i, c):
        while True:
            b = c.recv(1 << 20)
            if not b: break
            tot[i] += len(b)
    s.settimeout(60)
    cs = [s.accept()[0] for _ in range(P)]
    t0 = time.time()
    th = [threading.Thread(target=rd, args=(i, c)) for i, c in enumerate(cs)]
    [x.start() for x in th]; [x.join() for x in th]
    dt = time.time() - t0
    print(f'recv bytes={sum(tot)} secs={dt:.2f} GB/s={sum(tot)/dt/1e9:.3f} streams={P}')
else:
    host, port, P, secs = sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), float(sys.argv[5])
    buf = b'\0' * (1 << 20); sent = [0] * P
    def wr(i):
        c = socket.create_connection((host, port)); end = time.time() + secs
        while time.time() < end:
            c.sendall(buf); sent[i] += len(buf)
        c.close()
    t0 = time.time(); th = [threading.Thread(target=wr, args=(i,)) for i in range(P)]
    [x.start() for x in th]; [x.join() for x in th]
    print(f'send bytes={sum(sent)} secs={time.time()-t0:.2f} GB/s={sum(sent)/(time.time()-t0)/1e9:.3f}')

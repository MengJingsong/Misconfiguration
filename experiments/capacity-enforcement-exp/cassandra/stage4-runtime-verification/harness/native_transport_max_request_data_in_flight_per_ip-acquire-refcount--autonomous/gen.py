import socket, struct, sys, threading, time, os
host, port, gen = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]); N = int(sys.argv[4]) if len(sys.argv) > 4 else 80
s = socket.create_connection((host, port)); s.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack('ii', 1, 0))
def frame(stream, op, body): return struct.pack('>BBhBi', 4, 0, stream, op, len(body)) + body
def string(x): b = x.encode(); return struct.pack('>H', len(b)) + b
def lstring(x): b = x.encode(); return struct.pack('>i', len(b)) + b
def recv_frame():
    h = b''
    while len(h) < 9: h += s.recv(9 - len(h))
    _, _, st, op, ln = struct.unpack('>BBhBi', h); body = b''
    while len(body) < ln: body += s.recv(ln - len(body))
    return st, op, body
s.sendall(frame(0, 0x01, struct.pack('>H', 2) + string('CQL_VERSION') + string('3.0.0') + string('THROW_ON_OVERLOAD') + string('1')))
assert recv_frame()[1] == 0x02, 'expected READY'
blob = os.urandom(1048576); q = lstring('INSERT INTO s4.blobs (k, v) VALUES (?, ?)')
def body(k): return q + struct.pack('>HB', 1, 0x01) + struct.pack('>H', 2) + struct.pack('>i', 4) + struct.pack('>i', gen * 100000 + k) + struct.pack('>i', len(blob)) + blob
cnt = {0x08: 0, 0x00: 0}
def reader():
    while True:
        st, op, b = recv_frame(); cnt[op] = cnt.get(op, 0) + 1
        print(f'gen{gen} t={time.time():.1f} op={op:#x} ok={cnt[0x08]} err={cnt[0x00]}', flush=True)
threading.Thread(target=reader, daemon=True).start()
for k in range(1, N + 1): s.sendall(frame(k, 0x07, body(k)))
print(f'gen{gen} sent {N}', flush=True); time.sleep(3600)

#!/usr/bin/env python3
"""HBase Kerberos kit: raw-socket pre-auth probe (smoke test only; no large frames).
Connects without any credentials, sends the 6-byte preamble b'HBas' + [0, AUTH] and, if --token-len > 0, one
well-formed SASL frame: a 4-byte big-endian length L (<= 4096 here) and L junk bytes. Reads the reply for up to
--wait s and prints it (hex + printable strings) and whether the server closed the connection.
AUTH: 80 SIMPLE, 81 KERBEROS (GSSAPI), 82 DIGEST (token).
Usage: raw_sasl_probe.py --host H [--port 16020] --auth 81 [--token-len 16] [--wait 5]
"""
import argparse, re, socket, sys, time

p = argparse.ArgumentParser()
p.add_argument('--host', required=True)
p.add_argument('--port', type=int, default=16020)
p.add_argument('--auth', type=int, required=True)
p.add_argument('--token-len', type=int, default=16)
p.add_argument('--wait', type=float, default=5)
a = p.parse_args()
if a.token_len > 4096:
    sys.exit('smoke probe: token length capped at 4096')
s = socket.create_connection((a.host, a.port), timeout=a.wait)
t0 = time.time()
msg = b'HBas' + bytes([0, a.auth])
if a.token_len > 0:
    msg += a.token_len.to_bytes(4, 'big') + bytes((i * 37 + 11) & 0xFF for i in range(a.token_len))
s.sendall(msg)
buf, closed = b'', False
try:
    while time.time() - t0 < a.wait:
        d = s.recv(65536)
        if not d:
            closed = True
            break
        buf += d
except socket.timeout:
    pass
except ConnectionResetError:
    closed = True
dt = int((time.time() - t0) * 1000)
strs = [x.decode() for x in re.findall(rb'[ -~]{6,}', buf)]
print(f'AUTH={a.auth} sent={len(msg)}B token_len={a.token_len} reply={len(buf)}B closed_by_server={closed} after={dt}ms')
print('  first-int(status)=' + (str(int.from_bytes(buf[:4], 'big')) if len(buf) >= 4 else 'n/a'))
print('  hex=' + buf[:96].hex())
for x in strs[:6]:
    print('  str: ' + x[:300])

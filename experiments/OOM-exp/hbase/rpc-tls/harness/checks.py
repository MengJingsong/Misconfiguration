#!/usr/bin/env python3
"""U12 RPC-TLS: per-lifetime TLS/auth checks P0-P4 (small frames only: <= 16-byte SASL token). Python stdlib only.
Usage: checks.py --mode STRICT|SHIPPED --host FQDN --pki DIR [--port 16020]
Each probe: TCP connect, optional TLS (server verified against the test CA and FQDN), the 6-byte preamble
b'HBas' 0 AUTH and, for AUTH 81, one SASL frame of 16 junk bytes; read the reply for <= 4 s.
  P0 plaintext, auth 81 + 16-B token     STRICT: no SASL reply (not TLS -> refused)   SHIPPED: SASL error (GSS initiate failed)
  P1 TLS, no client cert, auth 81        both: no SASL reply (handshake refused, client auth NEED)
  P2 TLS, rogue-CA cert, auth 81         both: no SASL reply (untrusted CA)
  P3 TLS, attacker cert, auth 81         both: SASL error (GSS initiate failed): the pre-auth SASL decoder is reached
  P4 auth 80 (STRICT: TLS + attacker cert; SHIPPED: plaintext)   both: 'Authentication is required'
Last line: CHECKS-OK mode=... or CHECKS-MISMATCH mode=... [probes]
"""
import argparse, os, re, socket, ssl, sys, time

p = argparse.ArgumentParser()
p.add_argument('--mode', choices=['STRICT', 'SHIPPED'], required=True)
p.add_argument('--host', required=True)
p.add_argument('--port', type=int, default=16020)
p.add_argument('--pki', required=True)
a = p.parse_args()
K = lambda n: os.path.join(a.pki, n)


def probe(tls, auth, token=16):
    r = {'tls': tls, 'auth': auth, 'hs': 'n/a', 'reply': 0, 'closed': False, 'strs': [], 'err': ''}
    try:
        s = socket.create_connection((a.host, a.port), timeout=10)
    except OSError as e:
        r['err'] = 'connect ' + repr(e)[:100]
        return r
    if tls:
        c = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        c.load_verify_locations(K('u12-test-ca.pem'))
        if tls != 'nocert':
            c.load_cert_chain(K(tls + '.pem'), K(tls + '.key'))
        try:
            s = c.wrap_socket(s, server_hostname=a.host)
            r['hs'] = f'ok {s.version()} {s.cipher()[0]}'
        except (OSError, ssl.SSLError) as e:
            r['hs'] = 'FAILED ' + repr(e)[:160]
            s.close()
            return r
    msg = b'HBas' + bytes([0, auth])
    if auth != 80 and token:
        msg += token.to_bytes(4, 'big') + bytes((i * 37 + 11) & 0xFF for i in range(token))
    buf = b''
    try:
        s.sendall(msg)
        s.settimeout(1.0)
        t0 = time.time()
        while time.time() - t0 < 4:
            try:
                d = s.recv(65536)
            except socket.timeout:
                continue
            if not d:
                r['closed'] = True
                break
            buf += d
    except (OSError, ssl.SSLError) as e:
        r['closed'] = True
        r['err'] = repr(e)[:160]
    r['reply'] = len(buf)
    r['strs'] = [x.decode()[:120] for x in re.findall(rb'[ -~]{6,}', buf)][:4]
    try:
        s.close()
    except OSError:
        pass
    return r


def has(r, pat):
    return any(pat in x for x in r['strs'])


GSS, AUTHREQ = 'GSS initiate failed', 'Authentication is required'
P = {}
P['P0'] = (probe(None, 81), 'nosasl' if a.mode == 'STRICT' else GSS)
P['P1'] = (probe('nocert', 81), 'nosasl')
P['P2'] = (probe('rogue', 81), 'nosasl')
P['P3'] = (probe('attacker', 81), GSS)
P['P4'] = (probe('attacker' if a.mode == 'STRICT' else None, 80), AUTHREQ)
bad = []
for k, (r, exp) in P.items():
    ok = (not has(r, 'Sasl') and not has(r, GSS) and not has(r, AUTHREQ)) if exp == 'nosasl' else has(r, exp)
    if not ok:
        bad.append(k)
    print(f"{k} tls={r['tls'] or 'plain'} auth={r['auth']} handshake={r['hs']} reply={r['reply']}B closed={r['closed']} "
          f"err={r['err']} strs={r['strs']} expect={exp} -> {'ok' if ok else 'MISMATCH'}")
print(('CHECKS-OK' if not bad else 'CHECKS-MISMATCH') + f' mode={a.mode} ' + ' '.join(bad))

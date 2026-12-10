#!/usr/bin/env python3
"""TLS / auth checks against the running node; one line per check (CHECK <id> <result> <detail>).
  checks.py <pki-dir> [host] [port] [admin-setup]
  P0 plaintext (no TLS) STARTUP v4                -> expected: no CQL reply (connection closed / TLS alert bytes)
  P1 TLS, no client certificate, STARTUP v4       -> expected: refused (alert / reset), no CQL reply
  P2 TLS, client cert from an untrusted CA        -> expected: refused, no CQL reply
  P3 TLS, attacker cert, OPTIONS before STARTUP   -> SUPPORTED (pre-STARTUP handler reachable with a cert)
  P4 TLS, attacker cert, STARTUP v4 -> AUTHENTICATE; QUERY without credentials -> ERROR 0x000a (pre-auth refusal)
  P5 TLS, attacker cert, STARTUP v5 -> AUTHENTICATE; a v5 QUERY segment -> ERROR "expecting SASL_RESPONSE"
  P6 TLS, attacker cert, wrong password for 'cassandra' -> auth error
  P7 TLS, probe cert + role probe                 -> AUTH_SUCCESS, system.local RESULT
  P8 TLS, attacker cert, try to log in as 'attacker' with any password -> auth error (no such role)
  admin-setup: TLS admin cert, log in as cassandra/cassandra; CREATE ROLE probe; LIST ROLES (template lifetime only)."""
import os, socket, ssl, struct, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tlscql as T
from tlscql import StartupMessage, QueryMessage, OptionsMessage, AuthResponseMessage, _ProtocolHandler

pki = sys.argv[1]
host = sys.argv[2] if len(sys.argv) > 2 else '127.0.0.1'
port = int(sys.argv[3]) if len(sys.argv) > 3 else 9042
admin = len(sys.argv) > 4 and sys.argv[4] == 'admin-setup'
P = lambda n: os.path.join(pki, n)
PROBE_PW = open(P('probe-password')).read().strip()
ca = P('ca.pem')


def out(i, res, det):
    print('CHECK %s %s %s' % (i, res, str(det).replace(PROBE_PW, '<redacted>')), flush=True)


def tryit(i, fn):
    try:
        res, det = fn()
    except Exception as e:
        res, det = 'EXC', repr(e)[:300]
    out(i, res, det)


def plaintext():
    s = socket.create_connection((host, port), timeout=5)
    s.sendall(T.v4_msg(StartupMessage('3.0.0', {})))
    try:
        d = s.recv(65536)
    except Exception as e:
        return 'NO_CQL_REPLY', 'recv error %r' % e
    if not d:
        return 'NO_CQL_REPLY', 'closed by server, 0 bytes'
    if d[0] in (0x84, 0x85):
        return 'CQL_REPLY(!)', T.printable(d, 120)
    return 'NO_CQL_REPLY', 'non-CQL bytes %d: %s' % (len(d), d[:16].hex())


def tls_startup(cert, key, label):
    ctx = T.make_ctx(ca, cert, key)
    try:
        s = T.tls_connect(host, port, ctx, timeout=5)
    except Exception as e:
        return 'REFUSED', 'handshake: %r' % e
    v = s.version()
    try:
        s.sendall(T.v4_msg(StartupMessage('3.0.0', {})))
        op, body = T.read_envelope(s)
        return 'CQL_REPLY', '%s %s %s' % (v, T.OPN.get(op, hex(op)), T.printable(body, 80))
    except Exception as e:
        return 'REFUSED', '%s handshake ok on client side, then: %r' % (v, e)
    finally:
        s.close()


def options_first():
    s = T.tls_connect(host, port, T.make_ctx(ca, P('attacker.pem'), P('attacker.key')), timeout=5)
    s.sendall(T.v4_msg(OptionsMessage()))
    op, body = T.read_envelope(s)
    r = (T.OPN.get(op, hex(op)), s.version(), s.cipher()[0]); s.close()
    return r[0], 'tls %s %s' % (r[1], r[2])


def preauth_v4():
    s = T.tls_connect(host, port, T.make_ctx(ca, P('attacker.pem'), P('attacker.key')), timeout=5)
    tr = T.login_v4(s, None, None)
    op, body = T.query_v4(s, 'SELECT v FROM b13.t WHERE pk = 0')
    s.close()
    return T.OPN.get(op, hex(op)), '%s; QUERY -> %s' % (tr, T.printable(body, 120))


def preauth_v5():
    s = T.tls_connect(host, port, T.make_ctx(ca, P('attacker.pem'), P('attacker.key')), timeout=5)
    s.sendall(_ProtocolHandler.encode_message(StartupMessage('3.0.0', {}), 0, 5, None, False))
    op, body = T.read_envelope(s)
    first = T.OPN.get(op, hex(op))
    q = T.seg(_ProtocolHandler.encode_message(QueryMessage('SELECT v FROM b13.t WHERE pk = 0', 1), 1, 5, None, False))
    s.sendall(q)
    op2, b2 = T.read_segment_envelope(s)
    time.sleep(2)
    s.sendall(q)
    op3, b3 = T.read_segment_envelope(s)
    s.close()
    return T.OPN.get(op2, hex(op2)), 'STARTUP v5 -> %s; QUERY (%d B) -> %s; again after 2 s -> %s %s' % (
        first, len(q), T.printable(b2, 100), T.OPN.get(op3, hex(op3)), T.printable(b3, 60))


def login(cert, user, pw, q=None):
    s = T.tls_connect(host, port, T.make_ctx(ca, P(cert + '.pem'), P(cert + '.key')), timeout=10)
    try:
        tr = T.login_v4(s, user, pw)
    except Exception as e:
        s.close(); return 'AUTH_FAIL', repr(e)[:200]
    res = []
    for qq in (q or []):
        op, body = T.query_v4(s, qq)
        res.append('%s -> %s %s' % (qq, T.OPN.get(op, hex(op)), T.printable(body, 300)))
    s.close()
    return 'AUTH_OK', tr + ('; ' + ' | '.join(res) if res else '')


if admin:
    for attempt in range(60):
        r, d = login('admin', 'cassandra', 'cassandra')
        if r == 'AUTH_OK':
            break
        time.sleep(2)
    out('A0', r, 'default superuser login after %d tries: %s' % (attempt + 1, d))
    tryit('A1', lambda: login('admin', 'cassandra', 'cassandra', [
        "CREATE ROLE IF NOT EXISTS probe WITH PASSWORD = '%s' AND LOGIN = true AND SUPERUSER = false" % PROBE_PW,
        'LIST ROLES', 'LIST ALL PERMISSIONS']))
tryit('P0', plaintext)
tryit('P1', lambda: tls_startup(None, None, 'nocert'))
tryit('P2', lambda: tls_startup(P('rogue.pem'), P('rogue.key'), 'rogue'))
tryit('P3', options_first)
tryit('P4', preauth_v4)
tryit('P5', preauth_v5)
tryit('P6', lambda: login('attacker', 'cassandra', 'wrong-password'))
tryit('P7', lambda: login('probe', 'probe', PROBE_PW, ['SELECT release_version FROM system.local']))
tryit('P8', lambda: login('attacker', 'attacker', 'anything'))

"""Shared helpers for the client-cert-TLS arms: TLS contexts (with or without a client certificate) and minimal CQL
framing (v4 envelopes; v5 segments via the Python driver bundled in the Cassandra distribution, see driver_path.py).
Standard library + the bundled driver only."""
import io, os, socket, ssl, struct, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import driver_path
driver_path.load()
from cassandra.protocol import (StartupMessage, QueryMessage, AuthResponseMessage, OptionsMessage,  # noqa: F401
                                _ProtocolHandler)
from cassandra.segment import SegmentCodec

ms = lambda: int(time.time() * 1000)
codec = SegmentCodec()
HL = codec.header_length_with_crc
HL = HL() if callable(HL) else HL
OPN = {0x00: 'ERROR', 0x02: 'READY', 0x03: 'AUTHENTICATE', 0x06: 'SUPPORTED', 0x08: 'RESULT', 0x10: 'AUTH_SUCCESS',
       0x0E: 'AUTH_CHALLENGE'}


def make_ctx(ca, cert=None, key=None):
    """Client context: verifies the server against <ca>; presents <cert>/<key> if given, else no certificate."""
    c = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    c.check_hostname = False
    c.verify_mode = ssl.CERT_REQUIRED
    c.load_verify_locations(ca)
    if cert:
        c.load_cert_chain(cert, key)
    return c


def tls_connect(host, port, ctx, timeout=10.0, rcvbuf=None):
    """TCP connect + TLS handshake. Returns the SSLSocket (blocking, with <timeout>)."""
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    if rcvbuf:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, rcvbuf)
    s.settimeout(timeout)
    try:
        s.connect((host, port))
        t = ctx.wrap_socket(s, server_hostname=None, do_handshake_on_connect=True)
    except BaseException:
        s.close()
        raise
    return t


def recv_exact(s, n):
    b = bytearray()
    while len(b) < n:
        c = s.recv(n - len(b))
        if not c:
            raise EOFError('closed after %d of %d bytes' % (len(b), n))
        b += c
    return bytes(b)


def v4_msg(msg, stream=0, version=4):
    return _ProtocolHandler.encode_message(msg, stream, version, None, False)


def read_envelope(s):
    """One pre-v5-style envelope (also used for the first reply on a v5 connection). -> (opcode, body)."""
    ver, flags, stream, opcode, length = struct.unpack('>BBhBi', recv_exact(s, 9))
    return opcode, recv_exact(s, length)


def seg(msg_bytes):
    b = io.BytesIO(); codec.encode(b, msg_bytes); return b.getvalue()


def read_segment_envelope(s):
    hdr = recv_exact(s, HL)
    h = codec.decode_header(io.BytesIO(hdr))
    sg = codec.decode(io.BytesIO(recv_exact(s, h.payload_length + 4)), h)
    p = sg.payload
    _, _, _, op, ln = struct.unpack('>BBhBi', p[:9])
    return op, p[9:9 + ln]


def plain_token(user, pw):
    return b'\0' + user.encode() + b'\0' + pw.encode()


def login_v4(s, user, pw):
    """STARTUP v4 (+ SASL PLAIN if asked). Returns a short trace string; raises on failure."""
    s.sendall(v4_msg(StartupMessage('3.0.0', {})))
    op, body = read_envelope(s)
    tr = [OPN.get(op, hex(op))]
    if op == 0x03:
        if user is None:
            return 'AUTHENTICATE(unanswered)'
        s.sendall(v4_msg(AuthResponseMessage(plain_token(user, pw))))
        op, body = read_envelope(s)
        tr.append(OPN.get(op, hex(op)))
        if op != 0x10:
            raise RuntimeError('auth failed: %s %r' % (OPN.get(op, hex(op)), body[:200]))
    elif op != 0x02:
        raise RuntimeError('unexpected reply to STARTUP: %s %r' % (OPN.get(op, hex(op)), body[:200]))
    return '>'.join(tr)


def query_v4(s, q, stream=1):
    s.sendall(v4_msg(QueryMessage(q, 1), stream))
    return read_envelope(s)


def printable(b, n=400):
    return ''.join(chr(c) if 32 <= c < 127 else '.' for c in b[:n])

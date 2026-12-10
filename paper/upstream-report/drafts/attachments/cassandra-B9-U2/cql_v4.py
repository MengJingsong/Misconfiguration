#!/usr/bin/env python3
"""Minimal raw CQL native protocol v4 helpers (unframed envelopes), standard library only.
Used by v4_frames_client.py. Request envelope: version 0x04, flags 0, stream int16, opcode, body length int32."""
import socket, struct

OP = dict(ERROR=0x00, STARTUP=0x01, READY=0x02, AUTHENTICATE=0x03, OPTIONS=0x05, SUPPORTED=0x06, QUERY=0x07,
          RESULT=0x08, PREPARE=0x09, EXECUTE=0x0A, AUTH_RESPONSE=0x0F, AUTH_SUCCESS=0x10)
OPNAME = {v: k for k, v in OP.items()}
HOST = '127.0.0.1'; PORT = 9042   # set by v4_frames_client.py from --host / --port


def recvn(s, n):
    b = bytearray()
    while len(b) < n:
        r = s.recv(min(n - len(b), 1 << 20))
        if not r:
            raise ConnectionError('closed')
        b += r
    return bytes(b)


def frame(op, body, stream=0, ver=0x04):
    return struct.pack('>BBhBi', ver, 0, stream, op, len(body)) + body


def rd(s):
    h = recvn(s, 9)
    ver, fl, st, op, ln = struct.unpack('>BBhBi', h)
    b = recvn(s, ln) if ln else b''
    if fl & 0x08:  # warnings
        n = struct.unpack_from('>H', b)[0]; p = 2
        for _ in range(n):
            l = struct.unpack_from('>H', b, p)[0]; p += 2 + l
        b = b[p:]
    return st, op, b


def err(b):
    try:
        c = struct.unpack_from('>i', b)[0]; l = struct.unpack_from('>H', b, 4)[0]
        return 'ERR:0x%04x:%s' % (c, b[6:6 + l].decode('utf-8', 'replace')[:160])
    except Exception:
        return 'ERR:unparsable'


def describe(op, b):
    if op == OP['ERROR']:
        return err(b)
    return OPNAME.get(op, 'op%d' % op)


def startup_body():
    return struct.pack('>H', 1) + struct.pack('>H', 11) + b'CQL_VERSION' + struct.pack('>H', 5) + b'3.0.0'


def sock(src=None, host=None, timeout=10):
    s = socket.socket(); s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
    if src:
        s.bind((src, 0))
    s.settimeout(timeout); s.connect((host or HOST, PORT))
    return s


def query_body(q, cl=0x0001):
    qb = q.encode()
    return struct.pack('>i', len(qb)) + qb + struct.pack('>HB', cl, 0)


def execute_body(stmt_id, values, cl=0x0001):
    b = struct.pack('>H', len(stmt_id)) + stmt_id + struct.pack('>HB', cl, 0x01) + struct.pack('>H', len(values))
    parts = [b]
    for v in values:
        parts.append(struct.pack('>i', len(v))); parts.append(v)
    return b''.join(parts)

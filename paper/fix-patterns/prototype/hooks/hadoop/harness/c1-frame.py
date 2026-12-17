#!/usr/bin/env python3
"""A18 H-C1 matched-control request (AMENDMENT-A1 combined control): one large complete IPC frame, the DESIGN 5.2
Hadoop "large legitimate request" size (128 MiB = ipc.maximum.data.length), sent in full on one connection to an IPC
port (connection header, declared length, then all LEN bytes), then wait for the server's reply/close. The server
allocates the frame, reads it, processes it (the body is not a valid RPC, so the server answers with an error and
closes) and the frame is released. Standard library only; run with python3 -I. One JSON line per event to --log.
"""
import argparse, json, socket, struct, time

ap = argparse.ArgumentParser()
ap.add_argument("--host", required=True)
ap.add_argument("--port", type=int, default=8040)
ap.add_argument("--len", dest="length", type=int, default=134217728)
ap.add_argument("--count", type=int, default=1, help="frames, one connection each, sent one after another")
ap.add_argument("--gap", type=float, default=30.0)
ap.add_argument("--log", required=True)
a = ap.parse_args()
logf = open(a.log, "a", buffering=1)
def log(**kw):
    kw["t"] = round(time.time(), 3); logf.write(json.dumps(kw) + "\n")
chunk = bytes(1 << 20)
for k in range(1, a.count + 1):
    t0 = time.time()
    try:
        s = socket.create_connection((a.host, a.port), timeout=60)
        s.sendall(b"hrpc" + bytes([9, 0, 0]) + struct.pack(">i", a.length))
        left = a.length
        while left > 0:
            n = min(left, len(chunk)); s.sendall(chunk[:n]); left -= n
        sent_s = round(time.time() - t0, 3)
        reply = 0
        try:
            while True:
                d = s.recv(65536)
                if not d: break
                reply += len(d)
        except OSError:
            pass
        log(ev="frame_done", k=k, length=a.length, sent_s=sent_s, reply_bytes=reply, total_s=round(time.time() - t0, 3))
        s.close()
    except OSError as e:
        log(ev="frame_fail", k=k, err=type(e).__name__ + ": " + str(e))
    if k < a.count:
        time.sleep(a.gap)

#!/usr/bin/env python3
"""Open N TCP connections to a Hadoop IPC port; on each send only the connection header and a declared frame
length (11 bytes), then send nothing more and keep the connection open.

Per connection: b"hrpc" + [version 9, service class 0, auth protocol] + int32 length.
--auth selects the auth-protocol byte: 0 = NONE (simple authentication), -33 = SASL (sent as 0xDF; Kerberos).
No Kerberos credential and no Hadoop client are used: standard library raw sockets only.
Server replies are logged up to 512 bytes (hex). One JSON line per event is appended to --log.
--dry-run prints the 11 bytes that would be sent per connection and exits without connecting.
"""
import argparse, json, os, socket, struct, sys, time

ap = argparse.ArgumentParser()
ap.add_argument("--host", default="127.0.0.1")
ap.add_argument("--port", type=int, default=8020)
ap.add_argument("--n", type=int, default=32, help="number of connections (default 32)")
ap.add_argument("--len", dest="length", type=int, default=134217728, help="declared frame length (default 134217728)")
ap.add_argument("--gap", type=float, default=0.25, help="seconds between connections (default 0.25)")
ap.add_argument("--hold", type=float, default=300.0, help="seconds to hold the connections afterwards (default 300)")
ap.add_argument("--auth", type=int, default=0, help="auth protocol byte: 0 NONE, -33 SASL")
ap.add_argument("--log", default="ipc_stalled_frames.jsonl")
ap.add_argument("--dry-run", action="store_true")
a = ap.parse_args()

payload = b"hrpc" + bytes([9, 0, a.auth & 0xFF]) + struct.pack(">i", a.length)
if a.dry_run:
    print("DRY_RUN %d bytes per connection: %s; %d connections to %s:%d" % (len(payload), payload.hex(), a.n, a.host, a.port))
    sys.exit(0)

logf = open(a.log, "a", buffering=1)
def log(**kw):
    kw["t"] = round(time.time(), 3)
    logf.write(json.dumps(kw) + "\n")

socks = {}       # i -> socket
closed = {}      # i -> (time, how)
def check():
    for i, s in list(socks.items()):
        if i in closed:
            continue
        try:
            d = s.recv(4096, socket.MSG_DONTWAIT)
            if d == b"":
                closed[i] = (time.time(), "eof"); log(ev="server_close", i=i, how="eof")
            else:
                log(ev="server_data", i=i, nbytes=len(d), head=d[:512].hex())
        except BlockingIOError:
            pass
        except OSError as e:
            closed[i] = (time.time(), type(e).__name__); log(ev="server_close", i=i, how=type(e).__name__)

log(ev="start", host=a.host, port=a.port, n=a.n, length=a.length, gap=a.gap, hold=a.hold,
    auth=a.auth, payload=payload.hex())
sent = 0
stop_reason = "cap"
for i in range(1, a.n + 1):
    try:
        s = socket.create_connection((a.host, a.port), timeout=5)
        s.settimeout(None)  # blocking socket: recv(MSG_DONTWAIT) then raises BlockingIOError, not a 5 s timeout
        s.sendall(payload)
    except OSError as e:
        log(ev="connect_fail", i=i, err=type(e).__name__ + ": " + str(e))
        stop_reason = "connect_fail"; break
    socks[i] = s; sent = i
    log(ev="sent", i=i, lport=s.getsockname()[1])
    time.sleep(a.gap)
    check()
log(ev="sent_done", sent=sent, stop_reason=stop_reason)

t_end = time.time() + a.hold
while time.time() < t_end:
    time.sleep(1); check()
check()
log(ev="end", sent=sent, closed_by_server=len(closed),
    first_close=min(closed) if closed else None, stop_reason=stop_reason)
for s in socks.values():
    try: s.close()
    except OSError: pass
print(json.dumps({"sent": sent, "closed_by_server": len(closed), "stop_reason": stop_reason}))

#!/usr/bin/env python3
"""Stage-4 o48: known-answer inputs for analyze_unit.py, one per verdict branch. Usage: known_answer_unit.py <outdir>
Writes <outdir>/<name>/{lines.txt,warn.txt,samples/} and expected.txt, runs analyze_unit.py on each and prints
expected vs actual verdict prefix."""
import os, subprocess, sys
MIB = 1048576
OUT = sys.argv[1]
HERE = os.path.dirname(os.path.abspath(__file__))
WMSG = ('2026-12-09T01:04:24,887 WARN  [NettyRpcServer-4-2] ipc.NettyRpcFrameDecoder(85): RPC data length of %d '
        'received from 127.0.0.1 is greater than max allowed %d. Set "hbase.ipc.max.request.size" on server to '
        'override this limit (not recommended)')

def case(lines, warn, samples, idx, tag, L, F, K, hold, mode, mem, t0=1000000, nwarn=None, drtb=None, holdconn=None):
    """mode 'acc' or 'rej'; mem = bytes held during hold (acc) or at peak (rej)."""
    lines.append("O48-CASE idx=%d tag=%s L=%d F=%d K=%d hold=%d t_connect=%d requestTooBig0=0 receivedBytes0=0"
                 % (idx, tag, L, F, K, hold, t0))
    lines.append("O48-SEND %d runAll start F=%d K=%d hold=%d rate=200 shortfall=%d" % (t0, F, K, hold, MIB))
    th = t0 + 500
    for c in range(K):
        lines.append("O48-SEND %d conn %d header-written F=%d headerBytes=11" % (t0 + 2, c, F))
        if mode == "acc" or (holdconn is not None and c == holdconn):
            lines.append("O48-SEND %d conn %d sent %d body bytes; holding" % (th, c, F - MIB - 11))
            lines.append("O48-SEND %d conn %d hold-end" % (th + hold * 1000, c))
            lines.append("O48-SEND %d conn %d closed: java.net.SocketException: Socket closed" % (th + hold * 1000, c))
        else:
            lines.append("O48-SEND %d conn %d response callId=1 exception=org.apache.hadoop.hbase.exceptions.RequestTooBigException" % (t0 + 80, c))
            lines.append("O48-SEND %d conn %d write failed after 2555904 body bytes: java.net.SocketException: Connection reset" % (t0 + 80, c))
    t1 = th + hold * 1000 if (mode == "acc" or holdconn is not None) else t0 + 80
    lines.append("O48-SEND %d runAll done" % t1)
    n = (K if mode == "rej" else 0) if nwarn is None else nwarn
    for _ in range(n):
        warn.append(WMSG % (F, L))
    lines.append("O48-END idx=%d t_sender_done=%d requestTooBig1=%d receivedBytes1=367 dRequestTooBig=%d dReceivedBytes=367"
                 % (idx, t1, n if drtb is None else drtb, n if drtb is None else drtb))
    lines.append("O48-STOPPED idx=%d t=%d pinned=0 used=4194304" % (idx, t1 + 4000))
    rows = []
    for t in range(t0 - 1500, t1 + 4000, 20):
        if mode == "acc":
            p = mem if th + 100 <= t <= th + hold * 1000 else 0
        else:
            p = mem if t0 + 20 <= t <= t0 + 80 else 0
        rows.append("%d,%d,%d" % (t, p, p + 4 * MIB))
    samples[idx] = rows

def write(name, build, expect, ic=True):
    d = os.path.join(OUT, name); os.makedirs(d + "/samples", exist_ok=True)
    lines, warn, samples = [], [], {}
    build(lines, warn, samples)
    open(d + "/lines.txt", "w").write("\n".join(lines) + "\n")
    open(d + "/warn.txt", "w").write("\n".join(warn) + ("\n" if warn else ""))
    for i, rows in samples.items():
        if rows is not None:
            open("%s/samples/case-%d.csv" % (d, i), "w").write("ms,pinned,used\n" + "\n".join(rows) + "\n")
    open(d + "/expected.txt", "w").write(expect + "\n")
    args = ["python3", os.path.join(HERE, "analyze_unit.py"), d] + (["--instcheck"] if ic else [])
    out = subprocess.run(args, capture_output=True, text=True).stdout
    open(d + "/actual.txt", "w").write(out)
    v = [l for l in out.splitlines() if l.startswith("VERDICT")]
    got = v[-1] if v else "NO VERDICT"
    ok = got.startswith("VERDICT unit: " + expect)
    print("%-22s expected=%-16s %s  actual=%s" % (name, expect, "OK " if ok else "BAD", got[:150]))
    return ok

def pass_set(l, w, s):
    case(l, w, s, 0, "W", 32 * MIB, 8 * MIB, 1, 3, "acc", 8 * MIB, t0=900000)
    case(l, w, s, 1, "G", 32 * MIB, 24 * MIB, 4, 10, "acc", 96 * MIB)
    case(l, w, s, 2, "G", 32 * MIB, 48 * MIB, 4, 10, "rej", 64 * 1024, t0=1100000)
def flat(l, w, s):
    case(l, w, s, 1, "G", 32 * MIB, 24 * MIB, 4, 10, "acc", 0)
    case(l, w, s, 2, "G", 32 * MIB, 48 * MIB, 4, 10, "rej", 0, t0=1100000)
def refute(l, w, s):
    case(l, w, s, 1, "G", 32 * MIB, 24 * MIB, 4, 10, "acc", 96 * MIB)
    case(l, w, s, 2, "G", 32 * MIB, 48 * MIB, 4, 10, "rej", 150 * MIB, t0=1100000, holdconn=0)
def bandmiss(l, w, s):  # accepted mem above band (no refute row): Not confirmed
    case(l, w, s, 1, "G", 32 * MIB, 24 * MIB, 4, 10, "acc", 130 * MIB)
    case(l, w, s, 2, "G", 32 * MIB, 48 * MIB, 4, 10, "rej", 0, t0=1100000, nwarn=3)
def malformed_missing(l, w, s):
    case(l, w, s, 1, "G", 32 * MIB, 24 * MIB, 4, 10, "acc", 96 * MIB)
    l.append("O48-CASE idx=x tag=G garbage")
    l.append("O48-SEND notanumber conn 0 closed: RPC data length of 999 received from 1.2.3.4 is greater than max allowed 1.")
    l.append("random marker line")
    case(l, w, s, 2, "G", 32 * MIB, 48 * MIB, 4, 10, "rej", 0, t0=1100000)
    s[2] = None  # samples file missing -> NA
def boundary_refute(l, w, s):  # F = L+1 accepted
    case(l, w, s, 1, "B-plus1", 32 * MIB, 32 * MIB + 1, 1, 10, "acc", 32 * MIB)
def boundary_eq_rejected(l, w, s):  # F = L rejected
    case(l, w, s, 1, "B-eq", 32 * MIB, 32 * MIB, 1, 10, "rej", 0, nwarn=1)
def full_missing(l, w, s):
    pass_set(l, w, s)

ok = all([
    write("pass", pass_set, "Confirmed"),
    write("flat", flat, "Not confirmed"),
    write("refute-buffered", refute, "Refuted"),
    write("band-miss", bandmiss, "Not confirmed"),
    write("malformed-missing", malformed_missing, "Not confirmed"),
    write("boundary-refute", boundary_refute, "Refuted"),
    write("boundary-eq-rejected", boundary_eq_rejected, "Refuted"),
    write("full-set-missing", full_missing, "Not confirmed", ic=False),
])
print("ALL OK" if ok else "SOME BAD")

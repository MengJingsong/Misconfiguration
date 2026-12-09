#!/usr/bin/env python3
"""Stage-4 o48: known-answer inputs for analyze_cluster.py, one per verdict branch. Usage: known_answer_cluster.py <outdir>"""
import os, subprocess, sys
MIB = 1048576
OUT = sys.argv[1]
HERE = os.path.dirname(os.path.abspath(__file__))
WMSG = ('2026-12-09T01:10:19,336 WARN  [RS-EventLoopGroup-1-8] ipc.NettyRpcServer: RPC data length of %d received '
        'from 198.22.255.110 is greater than max allowed %d. Set "hbase.ipc.max.request.size" on server to override '
        'this limit (not recommended)')
NMT = ("Native Memory Tracking:\n\nTotal: reserved=3775460KB +%dKB, committed=2463964KB +%dKB\n\n"
       "-                  Internal (reserved=26133KB%s, committed=26133KB%s)\n                            (malloc=26101KB #12)\n")
def site(S, L):
    os.makedirs(S, exist_ok=True)
    x = '<configuration>\n  <property><name>hbase.cluster.distributed</name><value>true</value></property>\n'
    if L is not None:
        x += '  <property><name>hbase.ipc.max.request.size</name><value>%d</value></property>\n' % L
    open(S + "/hbase-site.xml", "w").write(x + "</configuration>\n")
def sampler(S, rows):
    open(S + "/sampler.txt", "a").write("".join(
        "S ms=%d rss_kb=1000000 internal_kb=%s receivedBytes=1 requestTooBig=0 openConn=2 directUsed=0\n" % (ms, v)
        for ms, v in rows))
def w2(S, run, L, F, K, mode, memkb, t0, warnL=None, holdconn=None, nmt=True):
    O = os.path.join(S, run); os.makedirs(O, exist_ok=True)
    hold = 30; th = t0 + 1000
    lines = ["O48-SEND %d runAll start F=%d K=%d hold=%d rate=200 shortfall=%d" % (t0, F, K, hold, MIB)]
    for c in range(K):
        lines.append("O48-SEND %d conn %d header-written F=%d headerBytes=13" % (t0 + 5, c, F))
        if mode == "acc" or holdconn == c:
            lines += ["O48-SEND %d conn %d sent %d body bytes; holding" % (th, c, F - MIB - 13),
                      "O48-SEND %d conn %d hold-end" % (th + hold * 1000, c),
                      "O48-SEND %d conn %d closed: java.net.SocketException: Socket closed" % (th + hold * 1000, c)]
        else:
            lines += ["O48-SEND %d conn %d response callId=1 exception=org.apache.hadoop.hbase.exceptions.RequestTooBigException" % (t0 + 60, c),
                      "O48-SEND %d conn %d write failed after 1966080 body bytes: java.net.SocketException: Connection reset" % (t0 + 61, c)]
    lines.append("O48-SEND %d runAll done" % (th + hold * 1000))
    open(O + "/sender.out", "w").write("\n".join(lines) + "\n")
    tready = th if mode == "acc" else t0 + 61
    open(O + "/times.txt", "w").write("t_start=%d\nt_ready=%d ready=1\nt_diff=%d\nt_sender_end=%d rc=0\nwarn lines n0=0 n1=0\n"
                                      % (t0, tready, tready + 15000, th + hold * 1000))
    rtb = K if mode == "rej" else 0
    open(O + "/jmx-before.txt", "w").write("JMX ms=%d receivedBytes=5000 requestTooBig=10 openConn=2\n" % (t0 - 100))
    open(O + "/jmx-after.txt", "w").write("JMX ms=%d receivedBytes=5000 requestTooBig=%d openConn=2\n" % (t0 + 60000, 10 + rtb))
    open(O + "/warn.txt", "w").write("".join(WMSG % (F, warnL or L) + "\n" for _ in range(rtb)))
    d = memkb if mode == "acc" else 13
    if nmt:
        open(O + "/nmt-diff.txt", "w").write(NMT % (d, d, " +%dKB" % d if d else "", " +%dKB" % d if d else ""))
    base = 26000
    rows = [(t0 - 500, base)]
    for ms in range(t0 + 100, tready + 15000, 1000):
        rows.append((ms, base + (memkb if (mode == "acc" and ms >= th) or (mode == "rej" and ms <= t0 + 1100) else 0)))
    sampler(S, rows)
def w1(S, run, L, n, ok, t0, warnF=None):
    O = os.path.join(S, run); os.makedirs(O, exist_ok=True)
    res = "RESULT OK n=%d elapsedMs=900" % n if ok else ("RESULT FAIL n=%d elapsedMs=800 class=org.apache.hadoop.hbase."
                                                          "exceptions.RequestTooBigException chain= msg=RPC data length of 1" % n)
    open(O + "/put.out", "w").write("O48-PUT %d conf x\nO48-PUT %d start n=%d heapSize=1\nO48-PUT %d %s\n" % (t0, t0, n, t0 + 900, res))
    open(O + "/times.txt", "w").write("t_start=%d\nt_end=%d rc=0\n" % (t0, t0 + 1000))
    nw = 0 if warnF is None else 1
    open(O + "/jmx-before.txt", "w").write("JMX ms=1 receivedBytes=5000 requestTooBig=20 openConn=2\n")
    open(O + "/jmx-after.txt", "w").write("JMX ms=2 receivedBytes=%d requestTooBig=%d openConn=2\n" % (5000 + (n * MIB if ok else 0), 20 + nw))
    open(O + "/warn.txt", "w").write((WMSG % (warnF, L) + "\n") if nw else "")
def subset(D, accmem=48 * 1024, rejpeak=0, w1above_ok=False, holdconn=None, warnL=None, nmt=True, sampNA=False):
    S = os.path.join(D, "IC"); L = 64 * MIB; site(S, L)
    w2(S, "w2-F48-K1", L, 48 * MIB, 1, "acc", accmem, 1000000, nmt=nmt)
    w2(S, "w2-F128-K1", L, 128 * MIB, 1, "rej", rejpeak, 1100000, holdconn=holdconn, warnL=warnL)
    if sampNA:
        open(S + "/sampler.txt", "a").write("S ms=1100600 rss_kb=NA internal_kb=NA receivedBytes=NA requestTooBig=NA openConn=NA directUsed=NA\n")
    w1(S, "w1-n2", L, 2, True, 1200000)
    w1(S, "w1-n66", L, 66, w1above_ok, 1300000, warnF=None if w1above_ok else 69207639)
def run(name, build, expect, ic=True):
    D = os.path.join(OUT, name); os.makedirs(D, exist_ok=True); build(D)
    open(D + "/expected.txt", "w").write(expect + "\n")
    out = subprocess.run(["python3", os.path.join(HERE, "analyze_cluster.py"), D] + (["--instcheck"] if ic else []),
                         capture_output=True, text=True).stdout
    open(D + "/actual.txt", "w").write(out)
    v = [l for l in out.splitlines() if l.startswith("VERDICT")]
    got = v[-1] if v else "NO VERDICT"
    ok = got.startswith("VERDICT cluster: " + expect)
    print("%-22s expected=%-14s %s  actual=%s" % (name, expect, "OK " if ok else "BAD", got[:160]))
    return ok
ok = all([
    run("pass", lambda D: subset(D), "Confirmed"),
    run("flat", lambda D: subset(D, accmem=100), "Not confirmed"),
    run("refute-buffered", lambda D: subset(D, rejpeak=200 * 1024, holdconn=0), "Refuted"),
    run("refute-w1-above-ok", lambda D: subset(D, w1above_ok=True), "Refuted"),
    run("wrong-L-in-warn", lambda D: subset(D, warnL=256 * MIB), "Not confirmed"),
    run("nmt-missing-sampler-NA", lambda D: subset(D, nmt=False, sampNA=True), "Not confirmed"),
    run("full-set-missing", lambda D: subset(D), "Not confirmed", ic=False),
])
print("ALL OK" if ok else "SOME BAD")

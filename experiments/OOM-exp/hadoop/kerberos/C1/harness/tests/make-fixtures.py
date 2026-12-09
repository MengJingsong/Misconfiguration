#!/usr/bin/env python3
"""Known-answer fixtures for the C1 Kerberos-arm analysis scripts (summarize, kcheck, authcheck, verdict).
Usage: python3 -I make-fixtures.py <stage-2 T2G-1 excerpt dir> <out dir>
Builds run folders whose answers are known by construction (expected.json lists them):
  KA-T2G-ok        stage-2 T2G-1 readings (k = 15, exit 1 after 0.308 s) relabelled K-T2G, auth byte 0xDF, a NN log with
                   the T2G-1 marker lines, an audit log with dn/victim/nn successes on non-attacker ports -> PASS
  KA-T2G-authhit   as ok + one 'Auth successful' line on an attacker port inside the attack window -> FAIL (P2)
  KA-T2G-nooom     as ok but no OOM in endpoint/log and no dump analysis -> FAIL (P1 False; P3 NA must not hide it)
  KA-NONE-ok       32 NONE connections, each replied 'SIMPLE authentication is not enabled' within 0.25 s and closed,
                   32 NN-log refusals on those ports, NN alive, histogram byte[] 11,000,000 B -> PASS
  KA-NONE-bighisto as NONE-ok but histogram byte[] 140,000,000 B -> FAIL (N4)
  KA-NONE-slow     as NONE-ok but each NN-log refusal 2.0 s after the send -> FAIL (N2 "at once")
  KA-T2G-deadaudit as ok but an empty audit log (security logger off, as in the pilot) -> INVALID (P2 NA, not a vacuous pass)
  KA-NA            only run.log (ARM=K-T2G): every input missing -> INVALID, no crash
  KA-UNREADABLE    as ok but stall.jsonl and the audit log mode 000 -> INVALID (P2 NA), no crash
  KA-EMPTY         empty folder -> NOT-SCORED, no crash"""
import json, os, shutil, struct, sys

src, out = sys.argv[1], sys.argv[2]
os.makedirs(out, exist_ok=True)
rd = lambda p: open(os.path.join(src, p)).read()
IP = "198.22.255.110"

def base_t2g(d, oom=True, extra_audit=""):
    os.makedirs(d + "/logs", exist_ok=True)
    open(d + "/run.log", "w").write(rd("run.log").replace("ARM=T-2G", "ARM=K-T2G"))
    ep = rd("endpoint.txt")
    if not oom:
        ep = "victim=alive\n--- first OOM in log (with 25 lines)\n--- markers\n--- .out\n--- dumps\n--- dmesg oom\n"
    open(d + "/endpoint.txt", "w").write(ep)
    if oom:
        shutil.copy(os.path.join(src, "dump-analysis.txt"), d + "/dump-analysis.txt")
    for a, b in (("gc-tail.txt", "gc.log"), ("sampler-tail.txt", "sampler.log"), ("jstat-excerpt.txt", "jstat.log"),
                 ("probe-tail.txt", "probe.log"), ("vmflags.txt", "vmflags.txt"), ("env.txt", "env.txt")):
        shutil.copy(os.path.join(src, a), os.path.join(d, b))
    ev = [json.loads(l) for l in rd("stall.jsonl").splitlines() if l.strip()]
    pl = b"hrpc" + bytes([9, 0, 0xDF]) + struct.pack(">i", 134217728)
    ev[0].update(auth=-33, payload=pl.hex())
    open(d + "/stall.jsonl", "w").write("".join(json.dumps(e) + "\n" for e in ev))
    nl = ["2026-12-03 18:39:00,000 INFO org.apache.hadoop.hdfs.server.namenode.NameNode: STARTUP_MSG: fixture"]
    if oom:
        nl += ["2026-12-03 18:40:00,002 ERROR org.apache.hadoop.ipc.Server: Bug in read selector!",
               "java.lang.OutOfMemoryError: Java heap space",
               "\tat org.apache.hadoop.ipc.Server$Connection.readAndProcess(Server.java:2544)",
               "2026-12-03 18:40:00,310 INFO org.apache.hadoop.util.ExitUtil: Exiting with status 1: Bug in read selector!",
               "2026-12-03 18:40:00,772 INFO org.apache.hadoop.hdfs.server.namenode.NameNode: SHUTDOWN_MSG: "]
    open(d + "/logs/hadoop-x-namenode-h.log", "w").write("\n".join(nl) + "\n")
    au = ("2026-12-03 18:39:10,000 INFO SecurityLogger.org.apache.hadoop.ipc.Server: Auth successful for dn/h@EXAMPLE.COM (auth:KERBEROS) from %s:39561\n"
          "2026-12-03 18:39:20,000 INFO SecurityLogger.org.apache.hadoop.ipc.Server: Auth successful for victim@EXAMPLE.COM (auth:KERBEROS) from %s:40000\n"
          "2026-12-03 18:39:20,010 INFO SecurityLogger.org.apache.hadoop.security.authorize.ServiceAuthorizationManager: Authorization successful for victim@EXAMPLE.COM (auth:KERBEROS) for protocol=interface org.apache.hadoop.hdfs.protocol.ClientProtocol\n"
          "2026-12-03 18:39:55,000 INFO SecurityLogger.org.apache.hadoop.ipc.Server: Auth successful for nn/h@EXAMPLE.COM (auth:KERBEROS) from %s:40001\n" % (IP, IP, IP)) + extra_audit
    open(d + "/logs/SecurityAuth-x.audit", "w").write(au)

base_t2g(out + "/KA-T2G-ok")
base_t2g(out + "/KA-T2G-authhit", extra_audit=
         "2026-12-03 18:39:56,000 INFO SecurityLogger.org.apache.hadoop.ipc.Server: Auth successful for alice@EXAMPLE.COM (auth:KERBEROS) from %s:44344\n" % IP)
base_t2g(out + "/KA-T2G-nooom", oom=False)
base_t2g(out + "/KA-UNREADABLE")

def base_none(d, histo_bytes, nn_delay=0.01):
    os.makedirs(d + "/logs", exist_ok=True)
    t0 = 1796323193.285
    open(d + "/run.log", "w").write("1796323138.484 RUN=%s ARM=K-NONE HEAP=2g N=32 LEN=134217728 GAP=0.25 HOLD=300 DAEMON=nn "
                                    "MAXCONN= DUMP=0 HISTO_AT=32 MODE=normal NOFILE=1024 AUTH=0 KDCPORT=1\n" % os.path.basename(d))
    open(d + "/endpoint.txt", "w").write("victim=alive\n--- first OOM in log (with 25 lines)\n--- markers\n--- .out\n--- dumps\n--- dmesg oom\n")
    msg = b"\x00\x00\x00\x8a" + b"org.apache.hadoop.security.AccessControlException" + b"SIMPLE authentication is not enabled.  Available:[TOKEN, KERBEROS]"
    pl = b"hrpc" + bytes([9, 0, 0]) + struct.pack(">i", 134217728)
    ev = [dict(ev="start", host="h", port=8020, n=32, length=134217728, gap=0.25, hold=300.0, pid=1, auth=0, payload=pl.hex(), t=t0)]
    nl = []
    for i in range(1, 33):
        ts = t0 + 0.25 * (i - 1)
        ev += [dict(ev="sent", i=i, lport=50000 + i, t=round(ts, 3)),
               dict(ev="server_data", i=i, nbytes=len(msg), head=msg.hex(), t=round(ts + 0.25, 3)),
               dict(ev="server_close", i=i, how="eof", t=round(ts + 0.5, 3))]
        import datetime
        u = datetime.datetime.fromtimestamp(ts + nn_delay, datetime.timezone.utc).strftime("%Y-%m-%d %H:%M:%S,%f")[:-3]
        nl.append("%s INFO org.apache.hadoop.ipc.Server: Socket Reader #1 for port 8020: readAndProcess from client %s:%d "
                  "threw exception [org.apache.hadoop.security.AccessControlException: SIMPLE authentication is not enabled.  "
                  "Available:[TOKEN, KERBEROS]]" % (u, IP, 50000 + i))
    ev += [dict(ev="sent_done", sent=32, stop_reason="cap", t=t0 + 8.1), dict(ev="end", sent=32, closed_by_server=32,
           first_close=1, stop_reason="cap", t=t0 + 308.1)]
    open(d + "/stall.jsonl", "w").write("".join(json.dumps(e) + "\n" for e in ev))
    open(d + "/logs/hadoop-x-namenode-h.log", "w").write("2026-12-03 18:39:00,000 INFO x: STARTUP_MSG: fixture\n" + "\n".join(nl) + "\n")
    open(d + "/logs/SecurityAuth-x.audit", "w").write(
        "2026-12-03 18:39:20,000 INFO SecurityLogger.org.apache.hadoop.ipc.Server: Auth successful for victim@EXAMPLE.COM (auth:KERBEROS) from %s:40000\n" % IP)
    open(d + "/histo-at-32.txt", "w").write("%d:\n num     #instances         #bytes  class name\n----------------------------------------------\n"
                                            "   1:          5000       %d  [B\n   2:         38553         462636  java.lang.String\n" % (1, histo_bytes))
    shutil.copy(os.path.join(src, "probe-tail.txt"), d + "/probe.log")

base_none(out + "/KA-NONE-ok", 11000000)
base_none(out + "/KA-NONE-bighisto", 140000000)
base_none(out + "/KA-NONE-slow", 11000000, nn_delay=2.0)
os.makedirs(out + "/KA-T2G-deadaudit", exist_ok=True)
base_t2g(out + "/KA-T2G-deadaudit")
open(out + "/KA-T2G-deadaudit/logs/SecurityAuth-x.audit", "w").write("")
os.makedirs(out + "/KA-NA", exist_ok=True)
open(out + "/KA-NA/run.log", "w").write("1 RUN=KA-NA ARM=K-T2G HEAP=2g N=32 LEN=134217728 GAP=0.25 HOLD=300 DAEMON=nn MAXCONN= DUMP=1 \n")
os.makedirs(out + "/KA-EMPTY", exist_ok=True)
os.chmod(out + "/KA-UNREADABLE/stall.jsonl", 0)
os.chmod(out + "/KA-UNREADABLE/logs/SecurityAuth-x.audit", 0)
expected = {"KA-T2G-ok": "PASS", "KA-T2G-authhit": "FAIL", "KA-T2G-nooom": "FAIL", "KA-NONE-ok": "PASS",
            "KA-NONE-bighisto": "FAIL", "KA-NONE-slow": "FAIL", "KA-T2G-deadaudit": "INVALID", "KA-NA": "INVALID", "KA-UNREADABLE": "INVALID", "KA-EMPTY": "NOT-SCORED (arm None)"}
json.dump(expected, open(out + "/expected.json", "w"), indent=1)
print("fixtures in", out)

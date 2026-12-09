#!/usr/bin/env python3
"""Known-answer fixtures for the B32 Kerberos-arm analysis scripts (authcheck.py, verdict.py; summarize.py/stw.py run too).
Usage: python3 -I make-fixtures.py <B32-sec ENC-1 run dir (repo copy)> <out dir>
K-SASL1 fixtures start from the real B32-sec ENC-1 run (no KDC; k = 15; SASL step-1 OOM via getEncryptedStreams), with
its stack rewritten to the Kerberos path (getSaslStreams:309 <- receive:136), a dn Kerberos login line, a Kerberos getconf,
a clean attacker environ/classpath and a synthetic dump analysis (475,000 byte[4096] in 15 backing arrays):
  KA-SASL-ok          -> PASS (k = 15)
  KA-SASL-encstack    stack left as getEncryptedStreams (encryption path, not the protection path) -> FAIL (S1)
  KA-SASL-opstack     stack of a READ_BLOCK op-header parse (Receiver.opReadBlock), not SASL step 1 -> FAIL (S1)
  KA-SASL-nooom       every OutOfMemoryError removed from the DN log -> FAIL (S1)
  KA-SASL-srvbytes    a bytes_from_server event on connection 3 before the OOM -> FAIL (S2c)
  KA-SASL-dirtyenv    attacker environ holds KRB5CCNAME -> FAIL (S2b)
  KA-SASL-hadoopcp    attacker classpath dir holds a Hadoop jar -> FAIL (S2b)
  KA-SASL-tokenfail   a 'Block token verification failed' line before the OOM -> FAIL (S2d)
  KA-SASL-simple      getconf hadoop.security.authentication=simple -> FAIL (S2e)
  KA-SASL-nodump      no dump-analysis.txt -> INVALID (S3 NA)
  KA-SASL-smalldump   dump with 100,000 byte[4096] -> FAIL (S3)
K-PLAIN fixtures are synthetic (32 connections of the stage-2 preamble, each reset by the server):
  KA-PLAIN-ok         32 DN refusals 3 ms after connect, histogram byte[] 9,000,000 B, probe all OK -> PASS
  KA-PLAIN-slow       each refusal 2.0 s after connect -> FAIL (N2)
  KA-PLAIN-missing    one refusal line missing -> FAIL (N2)
  KA-PLAIN-held       histogram byte[] 140,000,000 B -> FAIL (N4)
  KA-PLAIN-oom        an OutOfMemoryError in the DN log -> FAIL (N3)
  KA-PLAIN-nohisto    no histogram -> INVALID (N4 NA)
Generic: KA-NA (only run.log, K-SASL1) -> INVALID; KA-UNREADABLE (SASL-ok with att.jsonl, att-environ.txt and the DN log
mode 000) -> INVALID; KA-EMPTY (empty folder) -> NOT-SCORED; no script may crash on any of them."""
import datetime, json, os, shutil, sys

src, out = sys.argv[1], sys.argv[2]
os.makedirs(out, exist_ok=True)
rd = lambda p: open(os.path.join(src, p), errors="replace").read()
DNL = [f for f in os.listdir(src + "/logs") if "-datanode-" in f and f.endswith(".log")][0]
DNO = DNL[:-4] + ".out"
exp = {}

def w(d, name, text):
    os.makedirs(os.path.dirname(os.path.join(d, name)) or d, exist_ok=True)
    open(os.path.join(d, name), "w").write(text)

def ts(t):  # epoch -> DN-log UTC stamp
    return datetime.datetime.fromtimestamp(t, datetime.timezone.utc).strftime("%Y-%m-%d %H:%M:%S,%f")[:23]

GETCONF = ("dfs.block.access.token.enable=true\ndfs.encrypt.data.transfer=false\ndfs.data.transfer.protection=authentication\n"
           "hadoop.security.authentication=kerberos\ndfs.datanode.address=0.0.0.0:9866\n")
CLS = ("total 24\n-rw-r--r-- 1 u g   522 Dec  9 01:00 HeaderStall$Conn.class\n-rw-r--r-- 1 u g 16704 Dec  9 01:00 HeaderStall.class\n"
       "abc  /mydata/jingsong-oom/kerberos/B32/harness/atk/HeaderStall$Conn.class\n")
CMD = "/usr/lib/jvm/java-8-openjdk-amd64/bin/java -Xmx1g -Xss512k -cp /mydata/jingsong-oom/kerberos/B32/harness/atk HeaderStall --host h --port 9866 --mode enc "
LOGIN = "2026-12-08 18:51:30,000 INFO org.apache.hadoop.security.UserGroupInformation: Login successful for user dn/pc26.cloudlab.umass.edu@EXAMPLE.COM using keytab file all.keytab. Keytab auto renewal enabled : false\n"

def sasl(name, expect, dnlog=None, att=None, env="PATH=/usr/bin:/bin\n", cls=CLS, getconf=GETCONF, dump=True, b4=475000):
    d = os.path.join(out, name); os.makedirs(d + "/logs", exist_ok=True)
    w(d, "run.log", rd("run.log").replace("RUN=ENC-1 ARM=ENC", "RUN=%s ARM=K-SASL1" % name))
    w(d, "att.jsonl", att if att is not None else rd("att.jsonl"))
    w(d, "att-environ.txt", env); w(d, "att-cmdline.txt", CMD); w(d, "atk-classes.txt", cls)
    log = dnlog if dnlog is not None else rd("logs/" + DNL).replace(
        "getEncryptedStreams(SaslDataTransferServer.java:189)", "getSaslStreams(SaslDataTransferServer.java:309)").replace(
        "receive(SaslDataTransferServer.java:121)", "receive(SaslDataTransferServer.java:136)")
    w(d, "logs/" + DNL, LOGIN + log); shutil.copy(src + "/logs/" + DNO, d + "/logs/" + DNO)
    w(d, "getconf.txt", getconf); shutil.copy(src + "/probe.log", d + "/probe.log"); shutil.copy(src + "/gc.log", d + "/gc.log")
    w(d, "endpoint.txt", "victim=alive\n")
    if dump: w(d, "dump-analysis.txt", "dump x size 1 sha256 0\nbyte[4096] %d\n--- Object[] ...\ncount 15 sum-non-null %d\n" % (b4, b4))
    w(d, "logs/SecurityAuth-u.audit", "2026-12-08 18:51:31,000 INFO SecurityLogger.org.apache.hadoop.ipc.Server: Auth successful for victim@EXAMPLE.COM (auth:KERBEROS) from 1.2.3.4:5\n")
    exp[name] = expect
    return d

base_log = rd("logs/" + DNL)
kl = base_log.replace("getEncryptedStreams(SaslDataTransferServer.java:189)", "getSaslStreams(SaslDataTransferServer.java:309)").replace(
    "receive(SaslDataTransferServer.java:121)", "receive(SaslDataTransferServer.java:136)")
sasl("KA-SASL-ok", "PASS")
sasl("KA-SASL-encstack", "FAIL", dnlog=base_log)
OPSTACK = ("\tat org.apache.hadoop.hdfs.protocol.proto.DataTransferProtos$OpReadBlockProto.parseFrom(DataTransferProtos.java:6211)\n"
           "\tat org.apache.hadoop.hdfs.protocol.datatransfer.Receiver.opReadBlock(Receiver.java:151)\n"
           "\tat org.apache.hadoop.hdfs.protocol.datatransfer.Receiver.processOp(Receiver.java:107)\n"
           "\tat org.apache.hadoop.hdfs.server.datanode.DataXceiver.run(DataXceiver.java:299)\n")
op = []
for l in kl.splitlines(True):
    if "DataTransferSaslUtil" in l or "SaslDataTransferServer" in l or "DataXceiver.run(DataXceiver.java:236)" in l: continue
    op.append(l)
    if "DataTransferEncryptorMessageProto.parseFrom" in l: op.append(OPSTACK)
sasl("KA-SASL-opstack", "FAIL", dnlog="".join(op))
sasl("KA-SASL-nooom", "FAIL", dnlog="".join(l for l in kl.splitlines(True) if "OutOfMemoryError" not in l))
ev = [json.loads(l) for l in rd("att.jsonl").splitlines() if l.strip()]
t3 = next(e["t"] for e in ev if e.get("ev") == "open" and e["i"] == 3)
ev2 = ev[:]; ev2.insert(5, {"ev": "bytes_from_server", "t": t3 + 0.5, "i": 3, "n": 6, "head": "08 00 12 00 1A 00"})
sasl("KA-SASL-srvbytes", "FAIL", att="".join(json.dumps(e) + "\n" for e in ev2))
sasl("KA-SASL-dirtyenv", "FAIL", env="PATH=/usr/bin:/bin\nKRB5CCNAME=/mydata/jingsong-oom/kerberos/ccache/victim\n")
sasl("KA-SASL-hadoopcp", "FAIL", cls=CLS + "-rw-r--r-- 1 u g 6000000 Dec  9 01:00 hadoop-hdfs-client-3.4.2.jar\n")
t1 = next(e["t"] for e in ev if e.get("ev") == "open" and e["i"] == 1)
sasl("KA-SASL-tokenfail", "FAIL", dnlog=ts(t1 + 1) + " WARN org.apache.hadoop.hdfs.server.datanode.DataNode: Block token verification failed: op=READ_BLOCK, remoteAddress=/1.2.3.4:5, message=x\n" + kl)
sasl("KA-SASL-simple", "FAIL", getconf=GETCONF.replace("=kerberos", "=simple"))
sasl("KA-SASL-nodump", "INVALID", dump=False)
sasl("KA-SASL-smalldump", "FAIL", b4=100000)

# ---- K-PLAIN (synthetic)
PRE = "00 1C 51 FF FF FF FF 07 0A 80 E0 FF FF 07 12 80 C0 FF FF 07"
def plain(name, expect, delay=0.003, drop=None, histo=9000000, oom=False, histo_file=True):
    d = os.path.join(out, name); os.makedirs(d + "/logs", exist_ok=True)
    T = 1796800000.0
    w(d, "run.log", "1796800000.000 RUN=%s ARM=K-PLAIN HEAP=2g MODE=stall CAP=32 X=134217728 GAP=0.25 TRICKLE=20 POST=0 HOLD=60\n1796800100.000 victim alive at end\n" % name)
    ev = [{"ev": "start", "t": T, "mode": "stall", "cap": 32, "x": 134217728, "preamble": PRE}]
    dn = [LOGIN]
    t = T
    for i in range(1, 33):
        c = t + 0.002; port = 40000 + i
        ev.append({"ev": "server_close", "t": c + 0.004, "i": i, "phase": "A", "held": False, "sent": 2621440, "secs_after_fill": None,
                   "port": port, "how": "write:SocketException:Connection reset by peer"})
        ev.append({"ev": "fill_error", "t": c + 0.005, "i": i, "phase": "A", "sent": 2621440, "err": "java.net.SocketException: Connection reset"})
        if i != drop:
            dn.append(ts(c + delay) + " INFO org.apache.hadoop.hdfs.server.datanode.DataNode: Failed to read expected SASL data transfer protection handshake from client at /198.22.255.36:%d. Perhaps the client is running an older version of Hadoop which does not support SASL data transfer protection\n" % port)
            dn.append("org.apache.hadoop.hdfs.protocol.datatransfer.sasl.InvalidMagicNumberException: Received 1c51ff instead of deadbeef from client.\n")
        t = c + 0.005 + 0.25
    ev.append({"ev": "phaseA_end", "t": t + 1, "opened": 32, "stop": "cap", "held_open": 0, "server_closes": 32,
               "first_closed": 1, "first_closed_sent": 2621440, "bytes_total": 83886080})
    ev.append({"ev": "hold_end", "t": t + 61, "held_open": 0, "server_closes": 32, "bytes_total": 83886080})
    if oom:
        dn.append(ts(t + 5) + " ERROR org.apache.hadoop.hdfs.server.datanode.DataNode: x:9866:DataXceiver error processing unknown operation  src: /198.22.255.36:50000 dst: /198.22.255.36:9866\n")
        dn.append("java.lang.OutOfMemoryError: Java heap space\n\tat java.util.Arrays.copyOf(Arrays.java:3236)\n")
    w(d, "att.jsonl", "".join(json.dumps(e) + "\n" for e in ev))
    w(d, "att-environ.txt", "PATH=/usr/bin:/bin\n"); w(d, "att-cmdline.txt", CMD.replace("enc", "stall")); w(d, "atk-classes.txt", CLS)
    w(d, "logs/hadoop-u-datanode-h.log", "".join(dn)); w(d, "logs/hadoop-u-datanode-h.out", "")
    w(d, "getconf.txt", GETCONF); w(d, "endpoint.txt", "victim=alive\n")
    w(d, "probe.log", "".join("%d %d OK 40 5 10 10 10 5\n" % (int((T - 30 + 2 * s) * 1000), s) for s in range(60)))
    if histo_file:
        w(d, "histo-A-end.txt", "%d:\n num     #instances         #bytes  class name\n----------------------------------------------\n   1:         30000       %d  [B\n" % (os.getpid(), histo))
    exp[name] = expect

plain("KA-PLAIN-ok", "PASS")
plain("KA-PLAIN-slow", "FAIL", delay=2.0)
plain("KA-PLAIN-missing", "FAIL", drop=17)
plain("KA-PLAIN-held", "FAIL", histo=140000000)
plain("KA-PLAIN-oom", "FAIL", oom=True)
plain("KA-PLAIN-nohisto", "INVALID", histo_file=False)

d = os.path.join(out, "KA-NA"); os.makedirs(d, exist_ok=True)
w(d, "run.log", "1796800000.000 RUN=KA-NA ARM=K-SASL1 HEAP=2g MODE=enc CAP=32 X=134217728 GAP=0.25\n"); exp["KA-NA"] = "INVALID"
d = sasl("KA-UNREADABLE", "INVALID")
for f in ("att.jsonl", "att-environ.txt", "logs/" + DNL): os.chmod(os.path.join(d, f), 0)
os.makedirs(os.path.join(out, "KA-EMPTY"), exist_ok=True); exp["KA-EMPTY"] = "NOT-SCORED (arm None)"
json.dump(exp, open(os.path.join(out, "expected.json"), "w"), indent=1)
print("fixtures:", len(exp))

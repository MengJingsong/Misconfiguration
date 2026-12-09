#!/usr/bin/env python3
"""Known-answer fixtures for the C5 Kerberos-arm analysis scripts (authcheck.py, verdict.py; stage 2's summarize.py runs too).
Usage: python3 -I make-fixtures.py <PILOT-KANY run dir> <PILOT-NOCRED run dir> <out dir>
Both bases are the real pilot runs on pc26 (DESIGN.md §8): PILOT-KANY (DN 512 MiB, k = 24, PASS by hand) and PILOT-NOCRED.
Copies the small files only (no .hprof). Each fixture changes one thing; expected verdict in <out>/expected.json:
K-ANY:  KA-ANY-ok PASS; -nooom FAIL(K1); -otherstack FAIL(K1); -nostackall INVALID(K1 NA); -nostackfirst PASS (K1 read from
        the next attacker OOM with frames); -superuser FAIL(K2a); -dirtyenv FAIL(K2b); -keytabcmd FAIL(K2b);
        -auditother FAIL(K2c); -emptyaudit INVALID(K2c NA); -noports INVALID(K2c NA); -superop FAIL(K2d); -outsidehome FAIL(K2d);
        -badtoken FAIL(K2e); -saslskipped FAIL(K2e); -tokenfail FAIL(K2e); -simple FAIL(K2f); -nodump INVALID(K3 NA);
        -smalldump FAIL(K3)
K-NOCRED: KA-NC-ok PASS; -dirtyenv FAIL(N1); -slowplain FAIL(N2); -missingrefusal FAIL(N2); -saslok FAIL(N3, reached);
        -clientside FAIL(N3); -heldbuffer FAIL(N4, reached); -nodump INVALID(N4 NA); -oom FAIL(N4); -probe FAIL(N5)
Generic: KA-NA (only run.log, K-ANY) INVALID; KA-UNREADABLE (K-ANY ok with stall.jsonl, DN log and audit mode 000) INVALID;
        KA-EMPTY (empty folder) NOT-SCORED."""
import glob, json, os, re, shutil, sys

ka, nc, out = sys.argv[1], sys.argv[2], sys.argv[3]
os.makedirs(out, exist_ok=True)
exp = {}

def copy_base(src, name, expect):
    d = os.path.join(out, name)
    shutil.copytree(src, d, ignore=shutil.ignore_patterns("*.hprof", "conf", "old-*", "data", "name", "tmp", "*.jhat.log"))
    rl = open(d + "/run.log").read()
    open(d + "/run.log", "w").write(re.sub(r"RUN=\S+", "RUN=" + name, rl, count=1))
    exp[name] = expect
    return d

def f(d, pat):
    return glob.glob(os.path.join(d, pat))[0]

def edit(path, fn):
    s = open(path).read(); t = fn(s)
    assert t != s, ("fixture edit changed nothing", path)
    open(path, "w").write(t)

def att_ports(d):
    ps = set()
    for l in open(d + "/stall.jsonl"):
        try: e = json.loads(l)
        except ValueError: continue
        if e.get("ev") == "open": ps.add(e["port"])
    return ps

def strip_att_stacks(s, ports, which):  # which: "all" or "first"
    lines = s.splitlines(True); o = []; k = 0; skip = False
    for n, l in enumerate(lines):
        if skip and l.lstrip().startswith("at "): continue
        skip = False; o.append(l)
        m = re.search(r"DataXceiver error processing \S+ operation\s+src: /[0-9.]+:(\d+)", lines[n - 1] if n else "")
        if l.startswith("java.lang.OutOfMemoryError") and m and int(m[1]) in ports and any(x.lstrip().startswith("at ") for x in lines[n + 1:n + 2]):
            k += 1
            if which == "all" or k == 1: skip = True
    return "".join(o)

# ---------------- K-ANY
copy_base(ka, "KA-ANY-ok", "PASS")
d = copy_base(ka, "KA-ANY-nooom", "FAIL")
def nooom(s):
    o = []; skip = False
    for l in s.splitlines(True):
        if l.startswith("java.lang.OutOfMemoryError"): skip = True; continue
        if skip and l.lstrip().startswith("at "): continue
        skip = False; o.append(l)
    return "".join(o)
edit(f(d, "logs/hadoop-*-datanode-*.log"), nooom)
d = copy_base(ka, "KA-ANY-otherstack", "FAIL")
edit(f(d, "logs/hadoop-*-datanode-*.log"), lambda s: s.replace("PacketReceiver.reallocPacketBuf", "DataTransferSaslUtil.readSaslMessage"))
d = copy_base(ka, "KA-ANY-nostackall", "INVALID")
p = att_ports(d); edit(f(d, "logs/hadoop-*-datanode-*.log"), lambda s: strip_att_stacks(s, p, "all"))
d = copy_base(ka, "KA-ANY-nostackfirst", "PASS")
p = att_ports(d); edit(f(d, "logs/hadoop-*-datanode-*.log"), lambda s: strip_att_stacks(s, p, "first"))
d = copy_base(ka, "KA-ANY-superuser", "FAIL")
edit(d + "/stall.jsonl", lambda s: s.replace('"ugi_user":"alice@EXAMPLE.COM"', '"ugi_user":"nn/pc26.cloudlab.umass.edu@EXAMPLE.COM"', 1))
d = copy_base(ka, "KA-ANY-dirtyenv", "FAIL")
edit(d + "/att-environ.txt", lambda s: s + "KRB5_KTNAME=/mydata/jingsong-oom/kerberos/keytabs/all.keytab\n")
d = copy_base(ka, "KA-ANY-keytabcmd", "FAIL")
edit(d + "/att-cmdline.txt", lambda s: s.replace(" KStall ", " -Dx.keytab=/mydata/jingsong-oom/kerberos/keytabs/all.keytab KStall ", 1))
d = copy_base(ka, "KA-ANY-auditother", "FAIL")
port = open(d + "/att-nnports.log").read().split()[1]
def addaud(s):
    l = [x for x in s.splitlines(True) if "Auth successful for alice@" in x][0]
    return s + l.replace("alice@EXAMPLE.COM", "nn/pc26.cloudlab.umass.edu@EXAMPLE.COM")
edit(f(d, "logs/SecurityAuth-*.audit"), addaud)
d = copy_base(ka, "KA-ANY-emptyaudit", "INVALID")
open(f(d, "logs/SecurityAuth-*.audit"), "w").write("")
d = copy_base(ka, "KA-ANY-noports", "INVALID")
open(d + "/att-nnports.log", "w").write("")
d = copy_base(ka, "KA-ANY-superop", "FAIL")
def superop(s):
    l = [x for x in s.splitlines(True) if "ugi=alice@" in x][3]
    return s + l.replace("ugi=alice@EXAMPLE.COM", "ugi=nn/pc26.cloudlab.umass.edu@EXAMPLE.COM").replace("cmd=create", "cmd=setOwner")
edit(d + "/logs/hdfs-audit.log", superop)
d = copy_base(ka, "KA-ANY-outsidehome", "FAIL")
edit(d + "/logs/hdfs-audit.log", lambda s: s.replace("src=/user/alice/c5/f1\t", "src=/tmp/c5/f1\t", 1))
d = copy_base(ka, "KA-ANY-badtoken", "FAIL")
edit(d + "/stall.jsonl", lambda s: s.replace('"tok_user":"alice"', '"tok_user":"victim"', 1))
d = copy_base(ka, "KA-ANY-saslskipped", "FAIL")
edit(d + "/stall.jsonl", lambda s: s.replace('"sasl":"handshake"', '"sasl":"skipped"', 1))
d = copy_base(ka, "KA-ANY-tokenfail", "FAIL")
def tokfail(s):
    l = s.splitlines(True); i = next(n for n, x in enumerate(l) if "Receiving BP-" in x)
    l.insert(i + 1, l[i][:23] + " WARN org.apache.hadoop.hdfs.server.datanode.DataNode: Block token verification failed: op=WRITE_BLOCK, remoteAddress=/1.2.3.4:5, message=x\n")
    return "".join(l)
edit(f(d, "logs/hadoop-*-datanode-*.log"), tokfail)
d = copy_base(ka, "KA-ANY-simple", "FAIL")
edit(d + "/getconf.txt", lambda s: s.replace("hadoop.security.authentication=kerberos", "hadoop.security.authentication=simple"))
d = copy_base(ka, "KA-ANY-nodump", "INVALID")
for x in glob.glob(d + "/dump-analysis-java_pid*.txt"): os.remove(x)
d = copy_base(ka, "KA-ANY-smalldump", "FAIL")
edit(f(d, "dump-analysis-java_pid*.txt"), lambda s: re.sub(r"(\s)\d+ 16777218\n", r"\g<1>5 16777218\n", s))

# ---------------- K-NOCRED
copy_base(nc, "KA-NC-ok", "PASS")
d = copy_base(nc, "KA-NC-dirtyenv", "FAIL")
edit(d + "/att-environ.txt", lambda s: s + "KRB5CCNAME=/mydata/jingsong-oom/kerberos/ccache/alice\n")
d = copy_base(nc, "KA-NC-slowplain", "FAIL")
edit(d + "/nocred.jsonl", lambda s: re.sub(r'("ev":"server_close"[^\n]*"after_s":)[0-9.]+', r"\g<1>2.500", s, count=1))
d = copy_base(nc, "KA-NC-missingrefusal", "FAIL")
def dropref(s):
    l = s.splitlines(True); i = next(n for n, x in enumerate(l) if "Failed to read expected SASL data transfer protection handshake" in x)
    del l[i]; return "".join(l)
edit(f(d, "logs/hadoop-*-datanode-*.log"), dropref)
d = copy_base(nc, "KA-NC-saslok", "FAIL")
def saslok(s):
    l = s.splitlines(True); i = max(n for n, x in enumerate(l) if '"ev":"sasl_fail"' in x and '"kind":"forged"' in x)
    e = json.loads(l[i])
    l[i] = json.dumps({"ev": "sasl_ok", "t": e["t"], "i": e["i"], "kind": "forged", "port": e["port"]}) + "\n"
    l.insert(i + 1, json.dumps({"ev": "ack", "t": e["t"], "i": e["i"], "status": "SUCCESS"}) + "\n")
    l.insert(i + 2, json.dumps({"ev": "prefix_sent", "t": e["t"], "i": e["i"]}) + "\n")
    return "".join(l)
edit(d + "/nocred.jsonl", saslok)
d = copy_base(nc, "KA-NC-clientside", "FAIL")
edit(d + "/nocred.jsonl", lambda s: s.replace("org.apache.hadoop.hdfs.security.token.block.InvalidBlockTokenException", "java.lang.IllegalArgumentException"))
d = copy_base(nc, "KA-NC-heldbuffer", "FAIL")
edit(d + "/dump-analysis-nocred-live.txt", lambda s: s.replace("(count by length)\n", "(count by length)\n      1 16777218\n", 1))
d = copy_base(nc, "KA-NC-nodump", "INVALID")
os.remove(d + "/dump-analysis-nocred-live.txt")
d = copy_base(nc, "KA-NC-oom", "FAIL")
def ncoom(s):
    l = s.splitlines(True); i = len(l) // 2
    l.insert(i, l[i][:23] + " ERROR org.apache.hadoop.hdfs.server.datanode.DataNode: pc26:9866:DataXceiver error processing WRITE_BLOCK operation  src: /1.2.3.4:40000 dst: /1.2.3.4:9866\njava.lang.OutOfMemoryError: Java heap space\n")
    return "".join(l)
edit(f(d, "logs/hadoop-*-datanode-*.log"), ncoom)
d = copy_base(nc, "KA-NC-probe", "FAIL")
edit(d + "/probe.log", lambda s: re.sub(r" OK ", " ERR ", s))

# ---------------- generic
d = os.path.join(out, "KA-NA"); os.makedirs(d)
shutil.copy(ka + "/run.log", d + "/run.log"); exp["KA-NA"] = "INVALID"
d = copy_base(ka, "KA-UNREADABLE", "INVALID")
for x in [d + "/stall.jsonl", f(d, "logs/hadoop-*-datanode-*.log"), f(d, "logs/SecurityAuth-*.audit")]: os.chmod(x, 0)
os.makedirs(os.path.join(out, "KA-EMPTY")); exp["KA-EMPTY"] = "NOT-SCORED (arm None)"
json.dump(exp, open(os.path.join(out, "expected.json"), "w"), indent=1)
print(len(exp), "fixtures")

#!/usr/bin/env python3
"""C5 Kerberos arm (A7, 2026-12-09): per-run evidence for the frozen rule (DESIGN.md §6), one JSON line per run.
Usage: python3 -I authcheck.py <runs-dir> run...
Reads from <runs-dir>/<run>/ (missing or unreadable inputs give None and are named in "error"):
  run.log; stall.jsonl (K-ANY attacker) or nocred.jsonl (K-NOCRED attacker); att-environ.txt, att-cmdline.txt, atk-classes.txt;
  atk-conf/*.xml (K-ANY client conf); att-nnports.log (K-ANY: epoch_ms local_port of the attacker's NameNode sockets);
  kinit-alice.log; logs/hadoop-*-datanode-*.log and .out (DataNode, UTC); logs/SecurityAuth-*.audit and logs/hdfs-audit.log
  (NameNode, UTC); getconf.txt; probe.log; endpoint.txt; dump-analysis-java_pid*.txt (OOM dump) and
  dump-analysis-nocred-live.txt (K-NOCRED live dump), both from stage 2's dump-analyze.sh.
An OutOfMemoryError printed without frames (HotSpot's preallocated OOMs used up) has frames = [] and never counts as
"another stack": stack-based fields read the first attacker OOM that HAS frames, and are None if none has (B32 lesson)."""
import collections, datetime, glob, json, os, re, sys

ALLOWED_ENV_KANY = {"PATH", "KRB5CCNAME"}
ATK_CONF_KEYS = {"fs.defaultFS", "hadoop.security.authentication", "hadoop.rpc.protection", "dfs.namenode.kerberos.principal",
                 "dfs.data.transfer.protection"}
TS = re.compile(r"^\d{4}-\d\d-\d\d \d\d:\d\d:\d\d,\d{3} ")

def rd(p):
    try: return open(p, errors="replace").read()
    except OSError: return None

def utc(s):
    return datetime.datetime.strptime(s, "%Y-%m-%d %H:%M:%S,%f").replace(tzinfo=datetime.timezone.utc).timestamp()

def jl(text):
    ev = []
    for l in (text or "").splitlines():
        try: ev.append(json.loads(l))
        except ValueError: pass
    return ev

def dn_ooms(lines):
    """OOMs logged by DataXceiver (with the header line before them) and bare ones; frames as Class.method(File:line)."""
    out = []
    for n, l in enumerate(lines):
        if not l.startswith("java.lang.OutOfMemoryError"): continue
        prev = lines[n - 1] if n else ""
        mm = re.search(r"DataXceiver error processing (\S+) operation\s+src: /[0-9.]+:(\d+)", prev)
        fr = []
        for k in range(n + 1, min(n + 60, len(lines))):
            fm = re.match(r"at (\S+?)(\(.*\))?$", lines[k].strip())
            if not fm: break
            fr.append(".".join(fm[1].split(".")[-2:]) + (fm[2] or ""))
        out.append({"t": utc(prev[:23]) if TS.match(prev) else None, "ts": prev[:23] if TS.match(prev) else None,
                    "type": l.split(": ", 1)[-1].strip(), "op": mm[1] if mm else None, "port": int(mm[2]) if mm else None, "frames": fr})
    return out

def dump_info(txt):
    if txt is None: return None
    d = {}
    sec = txt.split("--- byte[] length >= 1 MiB (count by length)")[-1].split("---")[0] if "byte[] length >= 1 MiB" in txt else None
    big = {int(ln): int(c) for c, ln in re.findall(r"(\d+) (\d+)\s*\n", sec)} if sec is not None else None
    d["big_arrays"] = big
    d["n_16777218"] = None if big is None else big.get(16777218, 0)
    d["n_ge_16000000"] = None if big is None else sum(c for ln, c in big.items() if ln >= 16000000)
    def refs(head, cls):
        if head not in txt: return None
        s = txt.split("--- " + head)[-1].split("---")[0]
        return sum(int(c) for c, k in re.findall(r"(\d+) ([\w.$]+),?\s*\n", s) if k == cls)
    d["hbb_ref_packetreceiver"] = refs("referrer classes of HeapByteBuffers", "org.apache.hadoop.hdfs.protocol.datatransfer.PacketReceiver")
    d["pr_ref_blockreceiver"] = refs("referrer classes of PacketReceivers", "org.apache.hadoop.hdfs.server.datanode.BlockReceiver")
    mm = re.search(r"size (\d+) sha256 (\w+)", txt)
    if mm: d["bytes"], d["sha256"] = int(mm[1]), mm[2]
    return d

def probe_windows(pr, t0, t1):
    if pr is None or t0 is None: return None
    rows = []
    for l in pr.splitlines():
        f = l.split()
        if len(f) >= 4 and f[0].isdigit(): rows.append((int(f[0]) / 1000, f[2]))
    b = [r for r in rows if r[0] < t0]; a = [r for r in rows if t0 <= r[0] < (t1 or 1e18)]
    return {"base_n": len(b), "base_ok": sum(r[1] == "OK" for r in b), "att_n": len(a), "att_ok": sum(r[1] == "OK" for r in a)}

def cp_check(cmd, cls, atkname, extra_ok):
    """attacker -cp: first entry = a dir whose listing holds only <atkname>*.class; then optional extra_ok entries; the rest
    must be under the distribution's share/hadoop (jars; no configuration dir)."""
    if cmd is None or cls is None or not cmd.strip(): return None, None
    cp = (re.search(r"-cp (\S+)", cmd) or [None, None])[1]
    if not cp: return None, False
    ent = cp.split(":")
    files = [f for f in re.findall(r"\s(\S+\.\w+)\s*$", cls, re.M) if not f.startswith("/")]
    ok_dir = bool(files) and all(re.fullmatch(atkname + r"(\$\w+)?\.class", f) for f in files)
    rest = [e for e in ent[1:] if e not in extra_ok]
    ok_rest = all(re.search(r"/hadoop-3\.4\.2/share/hadoop/", e) for e in rest)
    return cp, ok_dir and ok_rest

def one(R, run):
    o = {"run": run, "error": []}
    rl = rd(R + "/run.log") or ""
    m = re.search(r"RUN=\S+ ARM=(\S+) HEAP=(\S+) .*MODE=(\S+)", rl)
    o["arm"], o["heap"], o["mode"] = (m[1], m[2], m[3]) if m else (None, None, None)
    # ---- DataNode log (common)
    Ls = glob.glob(R + "/logs/hadoop-*-datanode-*.log")
    log = rd(Ls[0]) if Ls else None
    if log is None: o["error"].append("no DN log")
    lines = (log or "").splitlines()
    Os = glob.glob(R + "/logs/hadoop-*-datanode-*.out")
    out = rd(Os[0]) if Os else None
    ooms = dn_ooms(lines)
    o["dn_kerberos_login"] = None if log is None else any(re.search(r"Login successful for user dn/\S+@EXAMPLE\.COM", l) for l in lines)
    gc = rd(R + "/getconf.txt")
    if gc is None: o["error"].append("no getconf.txt"); o["conf_secure"] = None
    else:
        kv = dict(l.split("=", 1) for l in gc.splitlines() if "=" in l)
        o["conf"] = {k: kv.get(k) for k in ("hadoop.security.authentication", "dfs.data.transfer.protection", "dfs.encrypt.data.transfer",
                                            "dfs.block.access.token.enable", "dfs.datanode.address", "dfs.data.transfer.max.packet.size",
                                            "dfs.datanode.max.transfer.threads", "dfs.client.socket-timeout")}
        o["conf_secure"] = (kv.get("hadoop.security.authentication") == "kerberos" and kv.get("dfs.data.transfer.protection") == "authentication"
                            and kv.get("dfs.encrypt.data.transfer") == "false" and kv.get("dfs.block.access.token.enable") == "true")
    ep = rd(R + "/endpoint.txt")
    o["victim"] = (re.search(r"^victim=(\w+)", ep, re.M) or [None, None])[1] if ep else None
    o["block_pool_lost"] = sum("Ending block pool service" in l for l in lines)
    o["dn_exited"] = sum("Exiting Datanode" in l for l in lines)
    o["accept_loop_oom"] = sum("DataNode is out of memory" in l for l in lines)
    # ---- NN security audit and hdfs audit (common)
    As = glob.glob(R + "/logs/SecurityAuth-*.audit")
    aud = rd(As[0]) if As else None
    auth = []
    if aud is not None:
        for l in aud.splitlines():
            mm = re.match(r"(\S+ \S+) INFO \S+: Auth (successful|failed) for (\S+?)(?: \(auth:(\w+)\))? from [0-9.]+:(\d+)", l)
            if mm: auth.append({"t": utc(mm[1]), "ok": mm[2] == "successful", "who": mm[3], "how": mm[4], "port": int(mm[5])})
    ha = rd(R + "/logs/hdfs-audit.log")
    hau = []
    if ha is not None:
        for l in ha.splitlines():
            f = dict(x.split("=", 1) for x in l.split("\t")[1:] if "=" in x)
            mm = re.match(r"(\S+ \S+) INFO \S+: allowed=(\w+)", l)
            if mm and "ugi" in f: hau.append({"t": utc(mm[1]), "allowed": mm[2] == "true", "ugi": f["ugi"].split(" ")[0], "cmd": f.get("cmd"), "src": f.get("src")})
    pr = rd(R + "/probe.log")
    if pr is None: o["error"].append("no probe.log")
    if o["mode"] == "kany": kany(R, o, rl, lines, out, ooms, auth, aud, hau, ha, pr)
    elif o["mode"] == "nocred": nocred(R, o, lines, out, ooms, pr)
    if not o["error"]: del o["error"]
    return o

def kany(R, o, rl, lines, out, ooms, auth, aud, hau, ha, pr):
    st = rd(R + "/stall.jsonl")
    if st is None: o["error"].append("no stall.jsonl")
    ev = jl(st)
    start = next((e for e in ev if e.get("ev") == "start"), None)
    a_end = next((e for e in ev if e.get("ev") == "phaseA_end"), None)
    end = next((e for e in ev if e.get("ev") == "end"), None)
    p_end = next((e for e in ev if e.get("ev") == "phaseP_end"), None)
    t0 = start["t"] if start else None; t1 = end["t"] if end else (p_end["t"] if p_end else None)
    o["t_attack"] = t0
    o["ugi_user"] = start.get("ugi_user") if start else None
    o["ugi_auth"] = start.get("ugi_auth") if start else None
    o["ugi_kerberos_creds"] = start.get("kerberos_creds") if start else None
    o["att_dir"] = start.get("dir") if start else None
    opens = [e for e in ev if e.get("ev") == "open"]
    ports = {e["port"]: e["i"] for e in opens if e.get("port", -1) > 0}
    o["streams_opened"] = len(opens) if st is not None else None
    o["streams_opened_A"] = sum(e.get("phase") == "A" for e in opens) if st is not None else None
    o["att_sent_A"] = a_end.get("sent") if a_end else None
    tok_ok = [e.get("sasl") == "handshake" and e.get("tok_user") == "alice" and e.get("tok_blk") == e.get("blk")
              and "WRITE" in str(e.get("tok_modes")) and e.get("tok_kind") == "HDFS_BLOCK_TOKEN" for e in opens]
    o["streams_own_write_token_sasl"] = sum(tok_ok) if st is not None else None
    o["streams_bad_token_or_no_sasl"] = (len(tok_ok) - sum(tok_ok)) if st is not None else None
    fails = [e for e in ev if e.get("ev") in ("sasl_fail", "ack_fail", "ack_status", "open_fail")]
    o["refusals"] = collections.Counter(e["ev"] for e in fails) if st is not None else None
    # ---- OOMs by attacker port
    att = [x for x in ooms if x["port"] in ports]
    oth = [x for x in ooms if x["port"] not in ports]
    ex = re.findall(r'Exception in thread "([^"]*)" java\.lang\.OutOfMemoryError', out or "")
    dnlog = bool(lines)
    o["att_oom_n"] = len(att) if dnlog else None
    o["att_oom_nostack_n"] = sum(not x["frames"] for x in att) if dnlog else None
    o["other_oom_n"] = (len(oth) + len(ex)) if dnlog else None
    o["other_oom_where"] = ([(x["op"] or "?") + ":" + str(x["port"]) for x in oth][:10] + ex[:10]) if dnlog else None
    o["endpoint"] = None if not dnlog else ("none" if not att else ("O2" if o["other_oom_n"] else "O1"))
    t_oom = att[0]["t"] if att else None
    o["t_first_att_oom_utc"] = att[0]["ts"] if att else None
    o["k"] = ports.get(att[0]["port"]) if att else None
    o["oom_after_start_s"] = round(t_oom - t0, 2) if (t_oom and t0) else None
    ws = [x for x in att if x["frames"]]
    if ws:
        f = ws[0]; frs = " ".join(f["frames"])
        o["first_att_oom_with_stack"] = {"conn": ports.get(f["port"]), "type": f["type"], "op": f["op"], "frames": f["frames"][:12],
            "packet_buffer": (f["op"] == "WRITE_BLOCK" and "PacketReceiver.reallocPacketBuf" in frs and "BlockReceiver.receivePacket" in frs
                              and "DataXceiver.writeBlock" in frs)}
    else: o["first_att_oom_with_stack"] = None
    o["first_att_oom_type"] = att[0]["type"] if att else None
    btf = [utc(l[:23]) for l in lines if "Block token verification failed" in l and TS.match(l)]
    o["block_token_fail_before_oom"] = sum(1 for t in btf if t_oom is None or t < t_oom) if dnlog else None
    ref = [int(mm[1]) for l in lines for mm in [re.search(r"Failed to read expected SASL data transfer protection handshake from client at /[0-9.]+:(\d+)", l)] if mm]
    o["sasl_refusals_att"] = sum(p in ports for p in ref) if dnlog else None
    o["sasl_fail_before_oom"] = sum(1 for e in fails if e["ev"] == "sasl_fail" and (t_oom is None or e["t"] < t_oom)) if st is not None else None
    cl = [e for e in ev if e.get("ev") == "server_close" and e.get("after_prefix")]
    o["server_closes_before_oom"] = sum(1 for e in cl if t_oom and e["t"] < t_oom - 0.5) if st is not None else None
    # ---- attacker process: environment, command line, classpath, client conf, ticket cache
    env = rd(R + "/att-environ.txt")
    if env is None: o["error"].append("no att-environ.txt"); o["att_env"] = None; o["att_env_ok"] = None
    else:
        kv = dict(l.split("=", 1) for l in env.splitlines() if "=" in l)
        o["att_env"] = sorted(kv)
        o["att_env_ok"] = bool(kv) and set(kv) <= ALLOWED_ENV_KANY and "PATH" in kv and kv.get("KRB5CCNAME", "").endswith("/ccache/alice")
    cmd = rd(R + "/att-cmdline.txt"); cls = rd(R + "/atk-classes.txt")
    if cmd is None or cls is None: o["error"].append("no att-cmdline/atk-classes")
    conf_dir = None
    if cmd:
        cpm = re.search(r"-cp (\S+)", cmd)
        if cpm and len(cpm[1].split(":")) > 1: conf_dir = cpm[1].split(":")[1]
    o["att_cp"], o["att_cp_ok"] = cp_check(cmd, cls, "KStall", [conf_dir] if conf_dir and conf_dir.endswith("/atk-conf") else [])
    o["att_cmd_no_keytab"] = None if not cmd else ("keytab" not in cmd.lower() and "principal" not in cmd.lower())
    xs = [rd(p) for p in sorted(glob.glob(R + "/atk-conf/*.xml"))]
    if not xs or any(x is None for x in xs): o["att_conf_keys"] = None; o["att_conf_ok"] = None
    else:
        keys = [k for x in xs for k in re.findall(r"<name>([^<]+)</name>", x)]
        vals = " ".join(re.findall(r"<value>([^<]*)</value>", " ".join(xs)))
        o["att_conf_keys"] = sorted(keys)
        o["att_conf_ok"] = set(keys) <= ATK_CONF_KEYS and "keytab" not in vals.lower()
    kl = rd(R + "/kinit-alice.log")
    o["ccache_principal"] = (re.search(r"TGT for (\S+)", kl or "") or [None, None])[1] if kl is not None else None
    # ---- NN audit: who authenticated on the attacker's own NameNode sockets; nobody else in the attack window
    npl = rd(R + "/att-nnports.log")
    nnports = {int(l.split()[1]) for l in (npl or "").splitlines() if len(l.split()) == 2 and l.split()[1].isdigit()}
    o["att_nn_ports"] = sorted(nnports) if npl is not None else None
    if aud is None or npl is None:
        o["audit_att_principals"] = None; o["audit_att_failed"] = None; o["audit_live"] = None
    else:
        o["audit_live"] = any(x["ok"] and x["who"].startswith("victim@") for x in auth)
        o["audit_att_principals"] = dict(collections.Counter(x["who"] + "/" + str(x["how"]) for x in auth if x["ok"] and x["port"] in nnports))
        o["audit_att_failed"] = sum(1 for x in auth if not x["ok"] and x["port"] in nnports)
        win = [x for x in auth if t0 and x["t"] >= t0 - 1 and (t1 is None or x["t"] <= t1 + 1)]
        o["audit_window_principals"] = dict(collections.Counter(x["who"] for x in win if x["ok"]))
        o["audit_window_superuser"] = sum(1 for x in win if x["ok"] and x["who"].startswith("nn/")) if t0 else None
    # ---- NN hdfs-audit: what alice did, and nobody with superuser rights acted during the attack
    if ha is None or t0 is None: o["hdfs_audit_alice"] = None; o["hdfs_audit_alice_ok"] = None; o["hdfs_audit_superuser_in_window"] = None
    else:
        al = [x for x in hau if x["ugi"].startswith("alice@")]
        o["hdfs_audit_alice"] = {"%s:%s" % (c, a): n for (c, a), n in collections.Counter((x["cmd"], x["allowed"]) for x in al).items()}
        o["hdfs_audit_alice_ok"] = (bool(al) and all(x["allowed"] and x["cmd"] in ("create", "mkdirs", "getfileinfo")
                                                     and (x["src"] or "").startswith("/user/alice/") for x in al))
        o["hdfs_audit_alice_creates"] = sum(1 for x in al if x["cmd"] == "create")
        o["hdfs_audit_superuser_in_window"] = sum(1 for x in hau if x["t"] >= t0 - 1 and (t1 is None or x["t"] <= t1 + 1)
                                                  and not x["ugi"].startswith(("alice@", "victim@")))
    # ---- dump (holder)
    das = sorted(glob.glob(R + "/dump-analysis-java_pid*.txt"))
    o["dump"] = dump_info(rd(das[0])) if das else None
    # ---- probe
    pw = probe_windows(pr, t0, t1)
    o["probe"] = pw
    o["probe_base_ok"] = pw["base_ok"] if pw else None

def nocred(R, o, lines, out, ooms, pr):
    st = rd(R + "/nocred.jsonl")
    if st is None: o["error"].append("no nocred.jsonl")
    ev = jl(st)
    start = next((e for e in ev if e.get("ev") == "start"), None)
    hend = next((e for e in ev if e.get("ev") == "hold_end"), None)
    t0 = start["t"] if start else None
    o["t_attack"] = t0
    o["att_self_env"] = start.get("env_names") if start else None
    o["att_self_krb5_prop"] = start.get("krb5_conf_prop") if start else None
    o["bpid_given"] = start.get("bpid") if start else None
    opens = [e for e in ev if e.get("ev") == "open"]
    kinds = collections.Counter(e.get("kind") for e in opens)
    o["attempts"] = dict(kinds) if st is not None else None
    o["na"] = start.get("na") if start else None; o["nb"] = start.get("nb") if start else None
    byi = {e["i"]: e for e in opens}
    ports = {e["port"]: e["i"] for e in opens if e.get("port", -1) > 0}
    cl = {e["i"]: e for e in ev if e.get("ev") == "server_close"}
    sf = {e["i"]: e for e in ev if e.get("ev") == "sasl_fail"}
    er = {e["i"]: e for e in ev if e.get("ev") == "attempt_error"}
    o["sasl_ok_n"] = sum(e.get("ev") == "sasl_ok" for e in ev) if st is not None else None
    o["prefix_sent_after_sasl_n"] = sum(e.get("ev") == "prefix_sent" for e in ev) if st is not None else None
    o["bytes_from_server_n"] = sum(e.get("ev") == "bytes_from_server" for e in ev) if st is not None else None
    plain = [i for i, e in byi.items() if e.get("kind") == "plain"]
    pd = [float(cl[i]["after_s"]) if i in cl else None for i in plain]
    o["plain_closed_by_server"] = sum(d is not None for d in pd) if st is not None else None
    o["plain_close_max_s"] = max(d for d in pd if d is not None) if any(d is not None for d in pd) else None
    o["plain_errors"] = [er[i]["err"][:80] for i in plain if i in er][:4]
    ref = {}
    for l in lines:
        mm = re.search(r"Failed to read expected SASL data transfer protection handshake from client at /[0-9.]+:(\d+)", l)
        if mm: ref[int(mm[1])] = True
    o["plain_dn_refusal_lines"] = sum(1 for e in opens if e.get("kind") == "plain" and ref.get(e.get("port"))) if lines else None
    for kind in ("empty", "forged"):
        ids = [i for i, e in byi.items() if e.get("kind") == kind]
        refused = [i for i in ids if i in sf or (i in er and er[i].get("stage") == "sasl")]
        dl = [float((sf.get(i) or er.get(i))["after_s"]) for i in refused]
        o[kind + "_refused"] = len(refused) if st is not None else None
        o[kind + "_refuse_max_s"] = max(dl) if dl else None
        o[kind + "_errors"] = sorted({(sf.get(i) or er.get(i))["err"][:120] for i in refused})[:3]
        # refused by the DataNode itself: the client's exception carries the DataNode's invalid-token SASL error
        o[kind + "_server_token_refusal"] = sum(1 for i in refused if "InvalidBlockTokenException" in (sf.get(i) or er.get(i))["err"]) if st is not None else None
        # DataNode-side trace of the refused handshakes (scored): any log line naming the attempt's port
        o[kind + "_dn_lines"] = sum(1 for i in ids for l in lines if (":%d " % byi[i]["port"]) in l or l.endswith(":%d" % byi[i]["port"])) if lines else None
    nn = next((e for e in ev if e.get("ev") == "nn"), None)
    o["nn_result"] = nn.get("result")[:200] if nn else None
    o["nn_refused_simple"] = None if not nn else ("SIMPLE authentication is not enabled" in nn.get("result", ""))
    # attacker process
    env = rd(R + "/att-environ.txt")
    if env is None: o["error"].append("no att-environ.txt"); o["att_env"] = None; o["att_env_ok"] = None
    else:
        names = sorted({l.split("=", 1)[0] for l in env.splitlines() if "=" in l})
        o["att_env"] = names; o["att_env_ok"] = names == ["PATH"]
    cmd = rd(R + "/att-cmdline.txt"); cls = rd(R + "/atk-classes.txt")
    if cmd is None or cls is None: o["error"].append("no att-cmdline/atk-classes")
    o["att_cp"], o["att_cp_ok"] = cp_check(cmd, cls, "NoCred", [])
    o["att_cmd_clean"] = None if not cmd else not re.search(r"krb5|keytab|KRB5|principal|ccache", cmd)
    dnlog = bool(lines)
    o["oom_n"] = (len(ooms) + len(re.findall(r"OutOfMemoryError", out or ""))) if dnlog else None
    dd = rd(R + "/dump-analysis-nocred-live.txt")
    o["live_dump"] = dump_info(dd)
    pw = probe_windows(pr, t0, hend["t"] if hend else None)
    o["probe"] = pw

for run in sys.argv[2:]:
    try: print(json.dumps(one(os.path.join(sys.argv[1], run), run)))
    except Exception as e: print(json.dumps({"run": run, "crash": repr(e)}))

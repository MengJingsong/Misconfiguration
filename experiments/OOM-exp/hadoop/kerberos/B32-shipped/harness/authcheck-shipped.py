#!/usr/bin/env python3
"""B32-shipped (2026-12-12): copy of the 2 GiB arm's CORRECTED authcheck-v2.py (owner call 1 of ../../B32/RESULTS.md, used
from the start here), plus one field: histo_A_byte_arrays_n (byte[] INSTANCES in the class histogram at phaseA_end), read by
verdict-shipped.py's S3. Nothing else changed. Header of the v2 copy follows.
B32 Kerberos arm (A7, 2026-12-09) -- v2, CORRECTED COPY run beside the frozen authcheck.py (RESULTS.md owner call 1):
the JVM may log an OutOfMemoryError with no stack trace (its preallocated OOMs with backtraces are used up when several
threads fail in the same instant: KSASL1-2). v2 adds first_att_oom_with_stack (the first attacker OOM that has frames) and
att_oom_nostack_n; everything else is unchanged.
Original description: per-run evidence for the frozen rule (DESIGN.md §6), one JSON line per run.
Usage: python3 -I authcheck.py <runs-dir> run...
Reads from <runs-dir>/<run>/: run.log, att.jsonl (attacker), att-environ.txt, att-cmdline.txt, atk-classes.txt,
logs/hadoop-*-datanode-*.log and .out (DataNode; stamps UTC), logs/SecurityAuth-*.audit (NameNode; UTC), getconf.txt,
probe.log, endpoint.txt, dump-analysis.txt, histo-A-end.txt, jstack-A-end.txt.
Fields (None = input missing or unreadable; such inputs are also named in "error"):
  arm, mode, preamble, att_conns, att_ports_n          attacker: arm/mode from run.log, the preamble it logged, connections
  att_env_names, att_env_clean                          variable names in the attacker's /proc environ; clean = only PATH
  att_cp, att_cp_clean                                  -cp of the attacker JVM; clean = only HeaderStall*.class files there
  server_bytes_conns, server_bytes_conns_before_oom     attacker connections that received any byte from the DataNode
  t_first_att_oom_utc, first_att_oom                    first DataNode-log OOM in an attacker xceiver: type, port, conn,
                                                        frames (method names), in_sasl_step1 (readSaslMessage +
                                                        doSaslHandshake + getSaslStreams on the stack, no Receiver frame)
  att_oom_n, other_oom_n, other_oom_threads             OOMs in attacker xceivers / elsewhere (DN log + .out threads)
  endpoint                                              'O2' (attacker OOM + an OOM elsewhere), 'O1' (attacker OOMs only),
                                                        'none'; block_pool_lost, dn_exited, accept_loop_oom markers
  sasl_refusals_att                                     'Failed to read expected SASL ... handshake from client at /ip:port'
                                                        lines on attacker ports; sasl_refusal_delay_max_s = max of
                                                        (log time - earliest possible connect time of that connection)
  sasl_refusals_att_before_oom, block_token_fail_total, block_token_fail_before_oom
  socket_timeout_lines                                  'SocketTimeoutException' / 'Likely the client has stopped reading'
  conf_secure                                           getconf: kerberos, protection=authentication, encrypt=false, tokens on
  dn_kerberos_login                                     'Login successful for user dn/...' in the DN log
  probe_base_n, probe_base_ok, probe_att_n, probe_att_ok  victim probe before the attacker / from attacker start to hold end
  nn_audit_principals                                   NN 'Auth successful for <p>' counts; nn_audit_failed
  dump_byte4096, dump_backing_arrays                    from dump-analysis.txt (stage-2 dump-analyze.sh)
  histo_A_byte_arrays_B                                 live byte[] bytes in the class histogram at phaseA_end
  jstack_sasl_threads, jstack_sasl_chunk_threads        jstack at phaseA_end: threads in doSaslHandshake / and in the chunk loop"""
import collections, datetime, glob, json, os, re, sys

def rd(p):
    try: return open(p, errors="replace").read()
    except OSError: return None

def utc(s):  # '2026-12-09 05:14:44,777' (daemon logs are UTC)
    return datetime.datetime.strptime(s, "%Y-%m-%d %H:%M:%S,%f").replace(tzinfo=datetime.timezone.utc).timestamp()

TS = re.compile(r"^\d{4}-\d\d-\d\d \d\d:\d\d:\d\d,\d{3} ")

def one(R, run):
    o = {"run": run, "error": []}
    rl = rd(R + "/run.log") or ""
    m = re.search(r"RUN=\S+ ARM=(\S+) HEAP=(\S+) MODE=(\S+)", rl)
    o["arm"], o["mode"] = (m[1], m[3]) if m else (None, None)
    gap = float((re.search(r" GAP=([0-9.]+)", rl) or [0, "0.25"])[1])
    # ---- attacker
    st = rd(R + "/att.jsonl")
    ev = []
    if st is None: o["error"].append("no att.jsonl")
    else:
        for l in st.splitlines():
            try: ev.append(json.loads(l))
            except ValueError: pass
    start = next((e for e in ev if e.get("ev") == "start"), None)
    o["preamble"] = start.get("preamble") if start else None
    byi = collections.defaultdict(list)
    ports = {}
    for e in ev:
        if "i" in e and e.get("ev") in ("open", "server_close", "fill_error", "bytes_from_server"): byi[e["i"]].append(e)
        if e.get("ev") in ("open", "server_close") and e.get("port", -1) > 0: ports[e["port"]] = e["i"]
    o["att_conns"] = len(byi) if st is not None else None
    o["att_ports_n"] = len(ports) if st is not None else None
    # earliest possible connect time per connection: its 'open' t (logged before connect), else the last event of the
    # previous connection + gap (connections are opened one after another), else the start event
    tlb = {}
    for i in sorted(byi):
        op = [e["t"] for e in byi[i] if e.get("ev") == "open"]
        if op: tlb[i] = op[0]
        elif i - 1 in byi: tlb[i] = max(e["t"] for e in byi[i - 1]) + gap
        elif start: tlb[i] = start["t"]
    env = rd(R + "/att-environ.txt")
    if env is None: o["error"].append("no att-environ.txt"); o["att_env_names"] = None; o["att_env_clean"] = None
    else:
        names = sorted({l.split("=", 1)[0] for l in env.splitlines() if "=" in l})
        o["att_env_names"] = names
        o["att_env_clean"] = bool(names) and names == ["PATH"]
    cmd = rd(R + "/att-cmdline.txt"); cls = rd(R + "/atk-classes.txt")
    if cmd is None or cls is None or not cmd.strip():
        o["error"].append("no att-cmdline/atk-classes"); o["att_cp"] = None; o["att_cp_clean"] = None
    else:
        cp = (re.search(r"-cp (\S+)", cmd) or [None, None])[1]
        o["att_cp"] = cp
        files = re.findall(r"\s(\S+\.\w+)\s*$", cls, re.M)
        files = [f for f in files if not f.startswith("/")]
        o["att_cp_clean"] = bool(cp) and ":" not in cp and bool(files) and all(re.fullmatch(r"HeaderStall(\$\w+)?\.class", f) for f in files)
    # ---- DataNode log
    Ls = glob.glob(R + "/logs/hadoop-*-datanode-*.log")
    log = rd(Ls[0]) if Ls else None
    if log is None: o["error"].append("no DN log")
    lines = (log or "").splitlines()
    ooms = []
    for n, l in enumerate(lines):
        if l.startswith("java.lang.OutOfMemoryError"):
            prev = lines[n - 1] if n else ""
            t = utc(prev[:23]) if TS.match(prev) else None
            mm = re.search(r"DataXceiver error processing (\S+) operation\s+src: /[0-9.]+:(\d+)", prev)
            port = int(mm[2]) if mm else None
            fr = []
            for k in range(n + 1, min(n + 60, len(lines))):
                s = lines[k].strip()
                fm = re.match(r"at (\S+?)(\(.*\))?$", s)
                if not fm: break
                fr.append(".".join(fm[1].split(".")[-2:]) + (fm[2] or ""))   # e.g. SaslDataTransferServer.doSaslHandshake(SaslDataTransferServer.java:379)
            ooms.append({"t": t, "ts": prev[:23], "type": l.split(": ", 1)[-1], "op": mm[1] if mm else None, "port": port,
                         "att": port in ports, "conn": ports.get(port), "frames": fr})
    att = [x for x in ooms if x["att"]]
    oth = [x for x in ooms if not x["att"]]
    Os = glob.glob(R + "/logs/hadoop-*-datanode-*.out")
    out = rd(Os[0]) if Os else ""
    ex = re.findall(r'Exception in thread "([^"]*)" java\.lang\.OutOfMemoryError', out or "")
    ex_oth = [t for t in ex if not any(re.search(r":%d\b" % p, t) for p in ports)]
    o["att_oom_n"] = len(att) if log is not None else None
    o["other_oom_n"] = len(oth) + len(ex_oth) if log is not None else None
    o["other_oom_threads"] = ([("log:" + (x["op"] or "?") + ":" + str(x["port"])) if x["port"] else ("log:" + x["ts"]) for x in oth][:10]
                              + ex_oth[:10]) if log is not None else None
    if att:
        f = att[0]; frs = " ".join(f["frames"])
        o["t_first_att_oom_utc"] = f["ts"]
        o["first_att_oom"] = {"type": f["type"], "port": f["port"], "conn": f["conn"], "frames": f["frames"][:20],
                              "in_sasl_step1": ("readSaslMessage" in frs and "doSaslHandshake" in frs and "getSaslStreams" in frs
                                                and "CodedInputStream" in frs and "Receiver." not in frs)}
    else:
        o["t_first_att_oom_utc"] = None; o["first_att_oom"] = None
    ws = [x for x in att if x["frames"]]
    o["att_oom_nostack_n"] = len(att) - len(ws) if log is not None else None
    if ws:
        f = ws[0]; frs = " ".join(f["frames"])
        o["first_att_oom_with_stack"] = {"ts": f["ts"], "type": f["type"], "port": f["port"], "conn": f["conn"], "frames": f["frames"][:20],
            "in_sasl_step1": ("readSaslMessage" in frs and "doSaslHandshake" in frs and "getSaslStreams" in frs
                              and "CodedInputStream" in frs and "Receiver." not in frs)}
    else:
        o["first_att_oom_with_stack"] = None
    t_oom = att[0]["t"] if att else None
    o["endpoint"] = None if log is None else ("none" if not att else ("O2" if o["other_oom_n"] else "O1"))
    o["block_pool_lost"] = sum("Ending block pool service" in l for l in lines)
    o["dn_exited"] = sum("Exiting Datanode" in l for l in lines)
    o["accept_loop_oom"] = sum("DataNode is out of memory" in l for l in lines)
    o["dn_kerberos_login"] = None if log is None else any(re.search(r"Login successful for user dn/\S+@EXAMPLE\.COM", l) for l in lines)
    ref = []
    for l in lines:
        mm = re.match(r"(\S+ \S+) INFO \S+: Failed to read expected SASL data transfer protection handshake from client at /[0-9.]+:(\d+)", l)
        if mm and int(mm[2]) in ports: ref.append((utc(mm[1]), int(mm[2])))
    o["sasl_refusals_att"] = len(ref) if log is not None else None
    o["sasl_refusals_att_ports"] = len({p for _, p in ref}) if log is not None else None
    dl = [t - tlb[ports[p]] for t, p in ref if ports.get(p) in tlb]
    o["sasl_refusal_delay_max_s"] = round(max(dl), 3) if dl else None
    o["sasl_refusals_att_before_oom"] = sum(1 for t, _ in ref if t_oom is None or t < t_oom) if log is not None else None
    btf = [utc(l[:23]) for l in lines if "Block token verification failed" in l and TS.match(l)]
    o["block_token_fail_total"] = len(btf) if log is not None else None
    o["block_token_fail_before_oom"] = sum(1 for t in btf if t_oom is None or t < t_oom) if log is not None else None
    o["socket_timeout_lines"] = sum(("SocketTimeoutException" in l or "Likely the client has stopped reading" in l) for l in lines) if log is not None else None
    # ---- attacker view of the server
    sb = [e for e in ev if e.get("ev") == "bytes_from_server"]
    o["server_bytes_conns"] = len({e["i"] for e in sb}) if st is not None else None
    o["server_bytes_conns_before_oom"] = len({e["i"] for e in sb if t_oom is None or e["t"] < t_oom}) if st is not None else None
    cl = [e for e in ev if e.get("ev") == "server_close"]
    o["att_closed_by_server"] = len({e["i"] for e in cl}) if st is not None else None
    o["att_held_closed_before_oom"] = sum(1 for e in cl if e.get("held") and (t_oom is None or e["t"] < t_oom)) if st is not None else None
    # ---- configuration
    gc = rd(R + "/getconf.txt")
    if gc is None: o["error"].append("no getconf.txt"); o["conf_secure"] = None
    else:
        kv = dict(l.split("=", 1) for l in gc.splitlines() if "=" in l)
        o["conf"] = {k: kv.get(k) for k in ("hadoop.security.authentication", "dfs.data.transfer.protection",
                                            "dfs.encrypt.data.transfer", "dfs.block.access.token.enable", "dfs.datanode.address")}
        o["conf_secure"] = (kv.get("hadoop.security.authentication") == "kerberos" and kv.get("dfs.data.transfer.protection") == "authentication"
                            and kv.get("dfs.encrypt.data.transfer") == "false" and kv.get("dfs.block.access.token.enable") == "true")
    # ---- victim probe
    pr = rd(R + "/probe.log")
    if pr is None or start is None:
        if pr is None: o["error"].append("no probe.log")
        o["probe_base_n"] = o["probe_base_ok"] = o["probe_att_n"] = o["probe_att_ok"] = None
    else:
        rows = []
        for l in pr.splitlines():
            f = l.split()
            if len(f) >= 4 and f[0].isdigit(): rows.append((int(f[0]) / 1000, f[2]))
        hend = next((e["t"] for e in ev if e.get("ev") in ("hold_end", "phaseP_end")), None)
        b = [r for r in rows if r[0] < start["t"]]
        a = [r for r in rows if start["t"] <= r[0] < (hend or 1e18)]
        o["probe_base_n"], o["probe_base_ok"] = len(b), sum(r[1] == "OK" for r in b)
        o["probe_att_n"], o["probe_att_ok"] = len(a), sum(r[1] == "OK" for r in a)
    # ---- NN audit (supporting)
    As = glob.glob(R + "/logs/SecurityAuth-*.audit")
    aud = rd(As[0]) if As else None
    if aud is None: o["nn_audit_principals"] = None; o["nn_audit_failed"] = None
    else:
        o["nn_audit_principals"] = dict(collections.Counter(re.findall(r"Auth successful for (\S+) \(auth:\w+\)", aud)))
        o["nn_audit_failed"] = len(re.findall(r"Auth failed for", aud))
    ep = rd(R + "/endpoint.txt")
    o["victim"] = (re.search(r"^victim=(\w+)", ep, re.M) or [None, None])[1] if ep else None
    # ---- dump, histogram, jstack
    da = rd(R + "/dump-analysis.txt")
    if da is None: o["dump_byte4096"] = o["dump_backing_arrays"] = None
    else:
        b4 = re.search(r"^byte\[4096\] (\d+)", da, re.M); ba = re.search(r"^count (\d+) sum-non-null (\d+)", da, re.M)
        o["dump_byte4096"] = int(b4[1]) if b4 else None
        o["dump_backing_arrays"] = int(ba[1]) if ba else None
    hi = rd(R + "/histo-A-end.txt")
    hb = re.search(r"^\s*\d+:\s+\d+\s+(\d+)\s+\[B\s*$", hi or "", re.M)
    o["histo_A_byte_arrays_B"] = int(hb[1]) if hb else None
    hn = re.search(r"^\s*\d+:\s+(\d+)\s+\d+\s+\[B\s*$", hi or "", re.M)
    o["histo_A_byte_arrays_n"] = int(hn[1]) if hn else None
    js = rd(R + "/jstack-A-end.txt")
    if js is None: o["jstack_sasl_threads"] = o["jstack_sasl_chunk_threads"] = None
    else:
        th = js.split("\n\n")
        o["jstack_sasl_threads"] = sum("SaslDataTransferServer.doSaslHandshake" in t for t in th)
        o["jstack_sasl_chunk_threads"] = sum("SaslDataTransferServer.doSaslHandshake" in t and "readRawBytesSlowPathRemainingChunks" in t for t in th)
    if not o["error"]: del o["error"]
    return o

for run in sys.argv[2:]:
    try: print(json.dumps(one(os.path.join(sys.argv[1], run), run)))
    except Exception as e: print(json.dumps({"run": run, "crash": repr(e)}))

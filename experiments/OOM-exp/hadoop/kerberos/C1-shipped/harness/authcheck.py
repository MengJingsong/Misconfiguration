#!/usr/bin/env python3
"""C1 Kerberos arm (2026-12-08): authentication evidence per run, one JSON line per run.
Usage: python3 -I authcheck.py <runs-dir> run...
Reads <run>/stall.jsonl (attacker), <run>/logs/hadoop-*-namenode-*.log and <run>/logs/SecurityAuth-*.audit (NN, UTC).
Fields:
  auth, payload_hex, sent                 attacker auth byte (-33 SASL / 0 NONE), the 11 bytes sent per connection, count
  t_oom_utc                               'Bug in read selector' time (None if absent)
  conns_with_server_data                  attacker connections that received any byte from the NN
  server_data_conns_before_oom            ... of which the first byte arrived before t_oom (all of them if no OOM)
  conns_reply_simple_refused              connections whose reply bytes contain 'SIMPLE authentication is not enabled'
  reply_delay_max_s                       max over connections of (first reply time - send time)
  closed_by_server, closed_before_oom     attacker connections the NN closed (EOF/reset), and of those before t_oom
  nn_log_exc_on_attacker_ports            NN-log 'readAndProcess from client <ip>:<port> threw exception' lines whose
                                          port is an attacker port (time >= attack start - 1 s)
  nn_log_simple_refusals_on_attacker_ports  ... of which the exception is 'SIMPLE authentication is not enabled'
  nn_refusal_delay_max_s                  max over those refusals of (NN-log time - attacker send time), server-side
  audit_success_by_user                   'Auth successful for <user> (auth:<m>)' counts over the whole run
  audit_success_attack_window_by_user     ... with time >= attack start - 1 s
  audit_failed_total                      'Auth failed for' lines
  audit_lines_on_attacker_ports           audit success/failure lines whose ip:port is an attacker connection
                                          (time >= attack start - 1 s); expected [] for every arm
  victim_kerberos_auth                    an 'Auth successful for victim@...(auth:KERBEROS)' line exists (the probe's
                                          login: shows the audit log is live, so an empty attacker-port list means something)
A missing or unreadable input gives None / 0 for the fields that depend on it and an "error" list naming it."""
import collections, datetime, glob, json, os, re, sys

def rd(p):
    try: return open(p, errors="replace").read()
    except OSError: return None

def utc(s):  # '2026-12-09 04:14:44,777' (daemon and audit logs are UTC)
    return datetime.datetime.strptime(s, "%Y-%m-%d %H:%M:%S,%f").replace(tzinfo=datetime.timezone.utc).timestamp()

def one(R, run):
    o = {"run": run, "error": []}
    st = rd(R + "/stall.jsonl")
    ev = []
    if st is None: o["error"].append("no stall.jsonl")
    else:
        for l in st.splitlines():
            try: ev.append(json.loads(l))
            except ValueError: o["error"].append("bad stall line")
    start = next((e for e in ev if e.get("ev") == "start"), {})
    o["auth"] = start.get("auth"); o["payload_hex"] = start.get("payload")
    t0 = start.get("t")
    sent = {e["i"]: (e["t"], e["lport"]) for e in ev if e.get("ev") == "sent"}
    o["sent"] = len(sent)
    ports = {p for _, p in sent.values()}
    Ls = glob.glob(R + "/logs/hadoop-*-namenode-*.log")
    log = rd(Ls[0]) if Ls else None
    if log is None: o["error"].append("no NN log"); log = ""
    m = re.search(r"\n(\S+ \S+) ERROR org.apache.hadoop.ipc.Server: Bug in read selector", log)
    t_oom = utc(m[1]) if m else None
    o["t_oom_utc"] = m[1] if m else None
    sd = [e for e in ev if e.get("ev") == "server_data"]
    first = {}
    text = collections.defaultdict(bytes)
    for e in sd:
        first.setdefault(e["i"], e["t"])
        try: text[e["i"]] += bytes.fromhex(e.get("head", ""))
        except ValueError: pass
    o["conns_with_server_data"] = len(first)
    o["server_data_conns_before_oom"] = sum(1 for t in first.values() if t_oom is None or t < t_oom)
    o["conns_reply_simple_refused"] = sum(1 for b in text.values() if b"SIMPLE authentication is not enabled" in b)
    d = [first[i] - sent[i][0] for i in first if i in sent]
    o["reply_delay_max_s"] = round(max(d), 3) if d else None
    cl = [e for e in ev if e.get("ev") == "server_close"]
    o["closed_by_server"] = len(cl)
    o["closed_before_oom"] = sum(1 for e in cl if t_oom is None or e["t"] < t_oom)
    tmin = (t0 - 1) if t0 else None
    exc = re.findall(r"\n(\S+ \S+) INFO org.apache.hadoop.ipc.Server: Socket Reader #\d+ for port \d+: "
                     r"readAndProcess from client ([\d.]+):(\d+) threw exception \[([^\n]*)\]", log)
    att = [x for x in exc if int(x[2]) in ports and (tmin is None or utc(x[0]) >= tmin)]
    o["nn_log_exc_on_attacker_ports"] = len(att)
    o["nn_log_simple_refusals_on_attacker_ports"] = sum(1 for x in att if "SIMPLE authentication is not enabled" in x[3])
    bport = {p: t for t, p in sent.values()}
    dl = [utc(x[0]) - bport[int(x[2])] for x in att if "SIMPLE authentication is not enabled" in x[3]]
    o["nn_refusal_delay_max_s"] = round(max(dl), 3) if dl else None
    As = glob.glob(R + "/logs/SecurityAuth-*.audit")
    aud = rd(As[0]) if As else None
    if aud is None: o["error"].append("no audit log"); aud = ""
    succ = re.findall(r"^(\S+ \S+) INFO SecurityLogger\.org\.apache\.hadoop\.ipc\.Server: Auth successful for (\S+) "
                      r"\(auth:(\w+)\) from ([\d.]+):(\d+)", aud, re.M)
    fail = re.findall(r"^(\S+ \S+) WARN SecurityLogger\.org\.apache\.hadoop\.ipc\.Server: Auth failed for ([\d.]+):(\d+):", aud, re.M)
    o["audit_success_by_user"] = dict(collections.Counter("%s(%s)" % (u, m_) for _, u, m_, _, _ in succ))
    o["audit_success_attack_window_by_user"] = dict(collections.Counter(
        "%s(%s)" % (u, m_) for t, u, m_, _, _ in succ if tmin is not None and utc(t) >= tmin))
    o["audit_failed_total"] = len(fail)
    hits = [["success", u, int(p)] for t, u, _, _, p in succ if int(p) in ports and (tmin is None or utc(t) >= tmin)]
    hits += [["failed", None, int(p)] for t, _, p in fail if int(p) in ports and (tmin is None or utc(t) >= tmin)]
    o["audit_lines_on_attacker_ports"] = hits
    o["victim_kerberos_auth"] = any(u.startswith("victim@") and m_ == "KERBEROS" for _, u, m_, _, _ in succ)
    if not o["error"]: del o["error"]
    return o

for run in sys.argv[2:]:
    print(json.dumps(one(os.path.join(sys.argv[1], run), run)))

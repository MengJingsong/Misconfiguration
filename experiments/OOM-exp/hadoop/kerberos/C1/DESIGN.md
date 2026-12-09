# C1 Kerberos arm — design (A7, 2026-12-08)

**Case:** [`ipc.maximum.data.length--stalled-frame-per-connection`](../../cases/ipc.maximum.data.length--stalled-frame-per-connection/ipc.maximum.data.length--stalled-frame-per-connection.md)
(`hadoop:C1`, stage 2 `verified-OOM · deployment` under `simple` auth). Stage 3-b analysis:
[`stage3b-client-trigger/C1.md`](../../stage3b-client-trigger/C1.md) (§"simple auth vs Kerberos", §"3-b confirm").
Kerberos kit: [`../README.md`](../README.md). Owner approval: 2026-12-08 (`paper/TODO-ATC27.md` A7). Designed and run by a
fresh session that did not design or run stage 2 of this case. Node `pc26` only; run data `/mydata/jingsong-oom/kerberos/C1/`.

## 1. Question and claim under test

Stage 3-b claims by code reading (not run) that on a **Kerberos-secured** NameNode a client that sends the IPC connection
header with the **SASL** auth-protocol byte (−33 = `0xDF`) instead of NONE, then a 4-byte frame length ≤
`ipc.maximum.data.length` (128 MiB), and then nothing, makes the NameNode allocate that buffer **before any SASL step**,
so N such connections OOM the NameNode exactly as under `simple` auth, with **no principal and no ticket**: the stage-3b
level stays **unauthenticated client**.

Code (pinned 3.4.2 `Server.java`): `readAndProcess` (`:2478`) reads `hrpc` + version + service class + auth byte (`:2483-2535`, `initializeAuthContext` call `:2531`);
`initializeAuthContext` (`:2567-2590`) throws `AccessControlException("SIMPLE authentication is not enabled")` for NONE when
SIMPLE is not enabled but returns at once for SASL (`default: break`); the next 4 bytes are read as `dataLength`,
`checkDataLength` (`:2446-2459`) checks only `0 ≤ len ≤ maxDataLength`, and `data = ByteBuffer.allocate(dataLength)` runs
(`:2544`) before `processOneRpc` ever sees a SASL message (`saslReadAndProcess` `:2178`, `AUTH_SUCCESSFUL_FOR` audit `:2290`); `AuthProtocol.SASL(-33)` `:1960`.

## 2. Arms (only change from stage 2's verified T-2G arm: Kerberos on + attacker auth byte SASL + no ticket)

| Arm | Runs | Configuration | Attacker | Victim probe |
|---|---|---|---|---|
| **K-T2G** test | 3 | kit Kerberos config (§3), every capacity setting shipped; NN `-Xmx2g`, DN 1 GiB | `stall.py --auth -33`: N up to 32 connections, each `hrpc` 09 00 **DF** + int32 134217728 (11 bytes), 0.25 s apart, hold 300 s or until the NN exits; no credential, no Hadoop client | `victim@EXAMPLE.COM`, keytab login, `getFileStatus("/")` + `mkdirs`/`delete` `/probe/<seq>` every 1 s, from 30 s before the attack |
| **K-NONE** negative check | 1 | same | `stall.py --auth 0` (stage 2's exact bytes `hrpc` 09 00 **00** + int32 134217728), N = 32, 0.25 s apart, hold 300 s; class histogram (`jcmd GC.class_histogram`, forces a full GC) 3 s after connection 32 | same |

Order on the node: K-NONE first (it also checks that Kerberos is in force), then K-T2G-1..3. Fresh HDFS state per run
(new run folder = conf, name, data, tmp, logs; `FRESH=1`); one KDC for the whole batch (a KDC restart would change keys).
Heap dumps: `-XX:+HeapDumpOnOutOfMemoryError` in every run, as in stage 2's T-2G (`DUMP=1`); dumps are analysed with
stage 2's unchanged `dump-analyze.sh` (JDK 8 `jhat` + OQL) and kept on the node (disk plentiful), not deleted.

What is the same as stage 2 T-2G (`spec-main.txt`: `ARM=T-2G HEAP=2g N=32 HOLD=300 DUMP=1`): declared length 134217728,
gap 0.25 s, cap 32 connections, hold 300 s, NN heap 2 GiB (`HADOOP_HEAPSIZE_MAX=2g`), DN heap 1 GiB, `ulimit -n` 1024, NN in a
transient systemd scope with `MemorySwapMax=0` and no memory limit, GC log flags, 30 s baseline, sampler (VmRSS, VmSwap,
`NumOpenConnections`, `ReceivedBytes`, `NumDroppedConnections` every 1 s), `jstat -gc` 1 s, endpoint extraction, the
probe's op set and period, the endpoint definitions (O1 exit / O3 Reader death without exit, stage-2 §2.7).

## 3. Differences from the stage-2 harness (all forced by Kerberos or the node; none is a capacity setting)

1. **Conf:** the kit's `make-conf.sh` (kit README "Configuration"): stage 2's five bring-up properties + `hadoop.security.authentication=kerberos`,
   `hadoop.security.authorization=true`, `hadoop.rpc.protection=authentication`, `auth_to_local` rules, block tokens, NN/DN
   principals and keytab, SASL data transfer (`authentication`), `dfs.http.policy=HTTPS_ONLY`, ssl-server/client.xml.
   `getconf.txt` per run records the IPC capacity settings (all shipped) and the three security settings.
2. **Bring-up:** `start-hdfs.sh` (`RD=<run dir> FRESH=1 NN_HEAP=2g DN_HEAP=1g NN_OPTS=<GC log, dump flags> NOFILE=1024
   DAEMON_WRAP=<systemd scope, swap 0>`). The DN is in the same kind of scope (stage 2 started it outside; swap stayed 0 kB there
   anyway). Admin steps (`dfsadmin -safemode wait`, `mkdir /probe`, `chmod 777`) use the `nn` principal's ticket.
3. **Probe:** `NnProbe` logs in from the keytab as `victim@EXAMPLE.COM` (`loginUserFromKeytabAndReturnUGI`) instead of
   `HADOOP_USER_NAME=victim`; op set, period and log format unchanged.
4. **JMX:** `https://pc26.cloudlab.umass.edu:9871/jmx` (`curl -sk`; HTTP 9870 is closed under `HTTPS_ONLY`).
5. **Attacker:** `--auth` option (default 0 = stage 2); server replies logged up to 512 bytes (stage 2: 64) so the NONE
   refusal text can be read; started with `KRB5CCNAME`, `KRB5_CONFIG`, `HADOOP_OPTS` removed from its environment.
6. **Security audit log on:** `NN_OPTS` starts with `-Dhadoop.security.logger=INFO,RFAS`. That is the shipped
   `HDFS_NAMENODE_OPTS` default (`libexec/hdfs-config.sh:64`), but any non-empty `HDFS_NAMENODE_OPTS` replaces it, and the GC/dump
   flags make it non-empty (stage 2 had the same effect, harmless under `simple`). Without it `SecurityAuth-*.audit` stays empty
   (found in pilot 1, §8).
7. **Stops:** daemons stopped by the kit PID files (TERM, 30 s, KILL); probe, sampler, `jstat` by PID; no `pkill -f`.
8. **Node:** `pc26` (40 cores, 251 GiB, 8 GiB swap partition, kernel 5.15.0-203) instead of `pc99` (125.8 GiB); same OpenJDK
   `1.8.0_514`, same Hadoop 3.4.2 source pin, built on `pc26` (kit README "Node and build"). The NN heap is fixed by `-Xmx2g`,
   so node RAM does not enter the prediction.
9. **New analysis:** `authcheck.py` (auth evidence from `stall.jsonl`, the NN log and `SecurityAuth-*.audit`) and `verdict.py`
   (applies §6 mechanically). `kcheck.py`: an empty run folder now prints an error line instead of an `IndexError` (found by
   the all-NA test). `summarize.py` and `dump-analyze.sh` are byte-identical to stage 2.

## 4. Predictions (written before any run of this arm; numbers from stage 2 T-2G and its §2.4 arithmetic)

**K-T2G, each run:**
- NN log: `ERROR org.apache.hadoop.ipc.Server: Bug in read selector!` with `java.lang.OutOfMemoryError: Java heap space` at
  `ByteBuffer.allocate` ← `Server$Connection.readAndProcess(Server.java:2544)` ← `Listener.doRead` ← `Reader.doRunLoop`
  in `Socket Reader #1 for port 8020`; `Exiting with status 1` ≤ 1 s later (stage 2: 3–308 ms); `SHUTDOWN_MSG`; process gone (O1).
- **k = 15** (dump: 14 `byte[134217728]`, 14/14 referenced by `HeapByteBuffer` ← `Server$Connection`); accepted range
  **12–16** (stage-2 §2.4 at 2 GiB). The Kerberos baseline may be a few MiB above stage 2's ≈ 49 MiB; that cannot move k
  by a whole 128 MiB array unless the baseline grows by > 60 MiB. Arrays ≥ 85 % of the used heap at exit.
- OOM 5–9 s after the attack starts; attacker has sent 24–32 connections by then (Listener keeps accepting).
- **No byte from the NN on any attacker connection before the OOM** (the NN sends nothing until a full frame arrives);
  **no `Auth successful`/`Auth failed` audit line on any attacker port**; no `readAndProcess ... threw exception` line on an
  attacker port before the OOM.
- Probe: baseline ≥ 28/29 OK, p50 ≤ 20 ms (Kerberos/SASL costs once per connection, the probe reuses its connection);
  `Auth successful for victim@EXAMPLE.COM (auth:KERBEROS)` in the audit log; after the OOM 0 OK (connection refused).
- No kernel/cgroup OOM kill; `VmSwap` 0.

**K-NONE:**
- 32/32 attacker connections get a reply containing `SIMPLE authentication is not enabled.  Available:[TOKEN, KERBEROS]` and
  are closed by the NN.
- 32 NN-log lines `readAndProcess from client <ip>:<attacker port> threw exception [... SIMPLE authentication is not enabled ...]`,
  each < 0.1 s after the send.
- No OOM, NN alive at the end of the hold; live `byte[]` in the histogram after connection 32 ≈ baseline (10–20 MB),
  **< 134,217,744 B** (no 128 MiB buffer); probe ≥ 99 % OK.

## 5. Stopping budget

Per run: the endpoint, the cap of 32 connections, or 300 s hold after the last connection, whichever first (stage 2).
INVALID runs (§6) are rerun, at most 2 reruns per arm. A MIXED K-T2G (some PASS, some FAIL) gets 3 more runs (≤ 6 counted
runs), reported as n/N. Whole arm ≤ 10 runs and ≤ 2 h of node time. No escalation of heap or connection count.

## 6. Pass/fail rule (applied by `verdict.py`; a criterion that cannot be read is NA)

**K-T2G run:**
- **P1 endpoint:** the run's `endpoint.txt` exists and shows `OutOfMemoryError` with `readAndProcess(Server.java:2544)` and
  `Bug in read selector` (O1 with exit 1, or O3 Reader death without exit; both are stage 2's endpoint).
- **P2 unauthenticated:** the attacker's logged payload is `hrpc` 09 00 `DF` + length with `auth = −33`, **and** the NN's
  `SecurityAuth-*.audit` has no `Auth successful for … from <ip>:<port>` and no `Auth failed for <ip>:<port>` line whose port
  is an attacker connection's local port (time ≥ attack start − 1 s), **and** the audit log is live: it holds the probe's
  `Auth successful for victim@EXAMPLE.COM (auth:KERBEROS)` line (else NA: an empty audit proves nothing, §8 pilot 1).
  The attacker holds no credential by construction (stdlib raw sockets, no ticket cache).
- **P3 holder:** the heap-dump analysis lists ≥ 1 `byte[134217728]`, all of them held by `HeapByteBuffer`s whose referrer is
  `Server$Connection` (count equal), and they are ≥ 85 % of the used heap at exit (when the exit printout exists).
- Run result: any criterion False → **FAIL**; else any NA → **INVALID** (rerun, §5); else **PASS**.

**K-NONE run:** N1 32 sent, all 32 got the `SIMPLE authentication is not enabled` reply and were closed by the server;
N2 the NN log has that refusal on all 32 attacker ports, each ≤ 1.0 s after the attacker's send ("at once", timed server-side:
NN-log time − send time, same node clock; the attacker's own reply times are not used because it polls every 0.25 s and pauses
3 s before the histogram, §8 pilot 1); N3 no OOM and NN alive at the end; N4 live `byte[]` in the histogram after connection
32 < 134,217,744 B. Same FAIL / INVALID / PASS precedence.

**Arms:** K-T2G **PASS** = 3 counted runs, all PASS (no FAIL); **FAIL** = no PASS; **MIXED** otherwise. K-NONE PASS = its run PASS.

**Label consequence (strict):**
- K-T2G PASS and K-NONE PASS → **confirmed**: under Kerberos the trigger is still **unauthenticated client** (the 3-b label
  holds for Kerberos deployments, `(confirmed)` for that part).
- K-T2G FAIL and K-NONE PASS → **refuted**: no pre-authentication OOM under Kerberos; the Kerberos-deployment level would need
  a principal (re-walk), and the C1.md sentence "Not limited to `simple` auth" is wrong.
- K-NONE not PASS → **undecided** (Kerberos not demonstrably in force, or the setup is suspect); stop and report.
- MIXED → **not confirmed**; report n/N.

Scored but not part of the rule: k in 12–16 (point 15), exit ≤ 1 s, OOM time, server bytes before the OOM = 0, probe numbers.

## 7. Procedure and analysis

```bash
# on pc26; harness copied from the repo to /mydata/jingsong-oom/kerberos/C1/harness/ (sha256 equal, §8)
B=/mydata/jingsong-oom/kerberos/C1; H=$B/harness
javac -cp "$(hadoop classpath)" -d $H $H/NnProbe.java            # with kit-env.sh sourced
nohup bash $H/batch.sh $H/spec-k.txt > /dev/null 2>&1 &          # starts the KDC (idempotent), runs the spec, dump analysis
# after BATCH DONE:
python3 -I $H/summarize.py $B/runs <runs> > $B/summary.jsonl
python3 -I $H/kcheck.py    $B/runs <runs> > $B/kcheck.jsonl
python3 -I $H/authcheck.py $B/runs <runs> > $B/auth.jsonl
python3 -I $H/verdict.py   $B/runs $B/summary.jsonl $B/kcheck.jsonl $B/auth.jsonl > $B/verdict.jsonl
for r in <runs>; do $H/excerpt.sh $B/runs/$r <repo>/experiments/OOM-exp/hadoop/kerberos/C1/logs/$r; done
kit stop-all.sh; check: no java of ours, nothing listening on 8020/9866/9867/9865/9871
```

`spec-k.txt`:
```
RUN=KNONE-1 ARM=K-NONE HEAP=2g N=32 HOLD=300 AUTH=0 HISTO_AT=32 DUMP=1
RUN=KT2G-1 ARM=K-T2G HEAP=2g N=32 HOLD=300 AUTH=-33 DUMP=1
RUN=KT2G-2 ARM=K-T2G HEAP=2g N=32 HOLD=300 AUTH=-33 DUMP=1
RUN=KT2G-3 ARM=K-T2G HEAP=2g N=32 HOLD=300 AUTH=-33 DUMP=1
```

`sha256 of §1–§7 at freeze: 57f7fddd9d2d426da711b67c9730c2fc77d4e36b233815bd6ae5f3d4d09eb838` · computed over the lines from `## 1. Question` through the line before this one
(`awk '/^## 1\. Question/{f=1} /^.sha256 of §1–§7 at freeze/{f=0} f' DESIGN.md | sha256sum`), frozen 2026-12-08 21:36 MST
before any counted run · amendments after the freeze: dated, with reason, below §8; frozen scripts are never edited in place
(a corrected script runs beside the frozen one, both outputs kept, marked **owner call** in RESULTS.md).

## 8. Pre-freeze tests, pilots and frozen files

**Known-answer tests** (`harness/tests/run-tests.sh <harness> <stage-2 logs/T2G-1> <work dir>`; fixtures by
`tests/make-fixtures.py` from stage 2's T2G-1 excerpts plus synthetic K-NONE folders): 10 folders, **10/10 as expected**
(KA-T2G-ok PASS with k = 15, exit 0.308 s, probe 0/8 after, arrays 97.7 % of used heap = stage 2's T2G-1 numbers;
KA-T2G-authhit FAIL (P2); KA-T2G-nooom FAIL (P1 False with P3 NA); KA-T2G-deadaudit INVALID (empty audit = P2 NA, not a
vacuous pass); KA-NONE-ok PASS; KA-NONE-bighisto FAIL (N4); KA-NONE-slow FAIL (N2, refusal 2 s after send); KA-NA (only
`run.log`) INVALID; KA-UNREADABLE (attacker log and audit mode 000) INVALID; KA-EMPTY NOT-SCORED). Every script exits 0 on the
all-NA and unreadable folders. The first test round found `kcheck.py`'s `IndexError` on a folder without a daemon log
(fixed, §3.9) and a rule defect (a run without OOM has no dump, so P3 NA hid P1 False → fixed: any False → FAIL first).

**Pilots on pc26 (not counted; `/mydata/jingsong-oom/kerberos/C1/pilot/`, excerpts `logs/pilot/`)**, spec `harness/spec-pilot.txt`,
one KDC (pid 27353, port 34253) started by `batch.sh` at 21:27:18 MST:
- **Pilot 1** (21:27–21:31): `P-SASL` (NN `-Xmx512m`, 8 SASL connections, dump on) and `P-NONE` (2 GiB, 32 NONE connections,
  histogram at 32, hold 10 s). Exercised `run.sh`, `batch.sh`, both attacker modes, dump-on-OOM + `dump-analyze.sh`, the
  histogram, `summarize`, `kcheck`, `authcheck`, `verdict`, `excerpt.sh`. Found two defects, fixed before the freeze:
  (a) **`SecurityAuth-*.audit` empty** (the NN ran with `hadoop.security.logger=INFO,NullAppender`: non-empty `NN_OPTS` displaces the
  shipped `INFO,RFAS` default) → §3.6, and P2 now requires a live audit (§6); (b) K-NONE's "at once" was timed by the attacker's
  polling, which pauses 3 s before the histogram (`reply_delay_max_s` 3.003 for connection 32) → timed server-side from the NN log (§6 N2).
  The K-NONE timing prediction (§4) was reworded with (b), before pilot 1's NN-log refusal times were looked at.
- **Pilot 2** (21:32–21:36), same spec renamed `P2-SASL`/`P2-NONE` after the fixes: NN cmdline `-Dhadoop.security.logger=INFO,RFAS`,
  audit 18 lines (dn ×1, nn ×7, victim ×1 Kerberos logins), `verdict.py`: P2-NONE PASS (32/32 refused, NN-side ≤ 0.003 s, live
  `byte[]` 1,885,392 B), P2-SASL scored by the K-T2G rule PASS (as an end-to-end check only; 512 MiB heap).
- **What the pilots show about the question** (recorded, not counted; the counted arm is K-T2G at 2 GiB): at 512 MiB both SASL
  pilots ended in the predicted endpoint (`OutOfMemoryError: Java heap space` at `readAndProcess(Server.java:2544)` in the Reader,
  `Exiting with status 1` after 6 / 8 ms), dumps with 3 `byte[134217728]` held by `Server$Connection` (k = 4), no server byte on any
  SASL connection. §4's predictions were written before pilot 1 and are unchanged except the K-NONE timing wording above.

**Frozen files** (repository `harness/` = node copy `/mydata/jingsong-oom/kerberos/C1/harness/`, checked equal at freeze):

| File | sha256 |
|---|---|
| `run.sh` | `177ece32117e6ce77d56d30022c195e6bf0f86c6ba2da15e86862e02ac9f3a1d` |
| `batch.sh` | `b875ab7d9e98ac3c6c1dfee154ccdd6d6446017af875e9b968f7d816e9ca7cff` |
| `stall.py` | `2c3b67de056c9477e6b18156bc525fdd4b07246e7965ae2a70071b64409e974b` |
| `NnProbe.java` | `d7994f2fdc2a5e7a93c362981ffda516ff9d30fd50c59dba100407bd6cbc77c3` |
| `summarize.py` | `e7d4fc0438c62accb6683be8ebb54e92b6ab3a956f9edbaca95df1e129907236` |
| `kcheck.py` | `6c29a864af6f376366d30b9dd48990dbf36baadfc2a3eb34ac9c9a4c966c6a62` |
| `authcheck.py` | `a0c6cbb250458be07aff1e44c8398ff3cbf89381535256c62ccc1a1b71e6b3c1` |
| `verdict.py` | `2ccd3b3dd164e2d251a58ae7dab9590688a912a0c829714772435a67f8cf1bda` |
| `dump-analyze.sh` | `47c516fe560426e0399d2b93553168950ffb5769ede8e0af81362b336aa8c311` |
| `excerpt.sh` | `82db1c8d8f15986cc87e16da15149ecf14f023cd37727c7451d1680c0f8cc0b8` |
| `spec-k.txt` | `97ef8948b9177099c688a0da785c7cbb713ad77a2544861093e8196f3228180f` |
| `tests/make-fixtures.py` | `884602a58eb94c7afc5e0fbd0d07f57758d7e3ce40c62a58704363a074c1241d` |
| `tests/run-tests.sh` | `3f954221b0bcd5c01493120d28d4f4a0bda7d79b59cc5ae5caef62d87bd14e78` |

`summarize.py` and `dump-analyze.sh` are byte-identical to the stage-2 originals (`cases/ipc.maximum.data.length--stalled-frame-per-connection/harness/`).
`NnProbe.class` compiled on pc26 from the frozen `NnProbe.java` (`javac -cp $(hadoop classpath)`, JDK 1.8.0_514).

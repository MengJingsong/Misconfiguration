# B32 Kerberos arm — design (A7, 2026-12-09)

**Case:** [`DataTransfer.vintPrefixed--unbounded-op-header-held-per-xceiver`](../../cases/DataTransfer.vintPrefixed--unbounded-op-header-held-per-xceiver/DataTransfer.vintPrefixed--unbounded-op-header-held-per-xceiver.md)
(`hadoop:B32`, stage 2 `verified-OOM · deployment` under `simple` auth: DataNode 2 GiB, k = 15, 3/3). Stage 3-b:
[`stage3b-client-trigger/B32.md`](../../stage3b-client-trigger/B32.md) (§"`simple` auth vs Kerberos", §"Confirm run 2026-12-08"
B32-sec ENC arm and its control). Kerberos kit: [`../README.md`](../README.md). Owner approval: 2026-12-08
(`paper/TODO-ATC27.md` A7). Designed and run by a fresh session that did not design or run earlier stages of this case.
Node `pc26` only; run data `/mydata/jingsong-oom/kerberos/B32/`. Worked example followed: [`../C1/`](../C1/).

## 1. Question and claim under test

Stage 3-b labels B32 `unauthenticated client` and claims by code reading that this holds under **real Kerberos** with
`dfs.data.transfer.protection` (the documented no-root secure DataNode): every connection to port 9866 must first run the
SASL handshake (`SaslDataTransferServer.receive` → `getSaslStreams` (`:136`) → `doSaslHandshake` (`:309`)), whose step 1
reads the 4-byte magic `DE AD BE EF` (`:372-376`) and then `readSaslMessageWithHandshakeSecret` (`:379`) →
`DataTransferEncryptorMessageProto.parseFrom(vintPrefixed(in))` (`DataTransferSaslUtil.java:212`, `:287`). The SASL
participant, the DIGEST-MD5 exchange and the block-token password lookup all come **after** that parse
(`sasl.evaluateChallengeOrResponse`, `:394`). An unfinished `bytes payload = 2` field is read in 4 KiB chunks into a list
(`CodedInputStream.java:2941-2959`), so a peer with **no principal, no ticket and no block token** pins up to ≈ 2 GiB per
connection; and since the xceiver's 60 s read timeout is set only after `receive` returns (`DataXceiver.java:266-272`) and
the peer's stream has timeout 0 (`NioInetPeer.java:52`), the stall needs **no trickle**. The no-KDC B32-sec ENC run
(`dfs.encrypt.data.transfer=true`, path `getEncryptedStreams`) showed this for the encryption path (k = 15 at 2 GiB). This
arm tests the Kerberos protection path itself. Code line numbers: pinned 3.4.2 tree on `pc26`
(`/mydata/jingsong-s4/hadoop-base`).

## 2. Arms (only change from B32-sec ENC: the kit's Kerberos config instead of `simple` + `dfs.encrypt.data.transfer`)

| Arm | Runs | Configuration | Attacker | Victim probe |
|---|---|---|---|---|
| **K-SASL1** test | 3 | kit Kerberos config (§3.1): `hadoop.security.authentication=kerberos`, block tokens on, `dfs.data.transfer.protection=authentication`, `dfs.encrypt.data.transfer=false` (shipped), HTTPS only, DN ports 9866/9867/9865 non-privileged; every capacity setting shipped. DN heap 2 GiB, NN 4 GiB | `HeaderStall --mode enc` (B32-sec, byte-identical): per connection `DE AD BE EF` + `vintPrefixed` 2³¹ − 1 + field 2 `payload` declared 2,147,475,456 B, then X = 128 MiB of `a`; cap 32, gap 0.25 s, **trickle 0**; phase A ends at the first server-side close; then P 300 s (one new 1 MiB step-1 stall every 2 s, untrickled) and R (close all, observe 60 s). Run under `env -i PATH=/usr/bin:/bin` with a classpath holding only `HeaderStall.class` + `HeaderStall$Conn.class`: no Hadoop jar, no krb5 config, no ticket cache, no keytab, no NameNode call, no block-pool id | `victim@EXAMPLE.COM` (keytab login), stage-2 `DnProbe` op set: every 2 s create `/user/victim/p<seq>`, write 64 KiB, hflush, close, read back, delete; 30 s timeout; from 30 s before the attack to the end of R |
| **K-PLAIN** negative/control | 1 | same | `HeaderStall --mode stall` (stage 2's exact 20-byte `READ_BLOCK` preamble `00 1C 51 …`, no SASL magic), X = 128 MiB, cap 32, gap 0.25 s, trickle 20 s, **continue on close** (all 32 are opened), hold 60 s, R; class histogram (`jcmd GC.class_histogram`, full GC) when the attacker logs `phaseA_end` | same |

Order on the node: K-PLAIN first (it also shows the SASL gate is in force on 9866), then K-SASL1-1..3. Fresh HDFS state per
run (new run folder = conf, name, data, tmp, logs; `FRESH=1`), one KDC for the batch (a KDC restart changes keys; C1 did the
same). Heap dumps: `-XX:+HeapDumpOnOutOfMemoryError` and an end-of-R live dump in K-SASL1 (stage 2's T-2G policy, `DUMP=1`;
B32-sec ran `DUMP=0`); the OOM dump is analysed by stage 2's unchanged `dump-analyze.sh` and kept on the node (disk plentiful).

Same as stage 2 T-2G / B32-sec ENC: X = 134,217,728 B, gap 0.25 s, cap 32, phase-A time cap 600 s, P 300 s with 1 MiB every
2 s, R 60 s, abort after 15 min without progress, DN heap 2 GiB (`HADOOP_HEAPSIZE_MAX=2g`), NN heap 4 GiB, DN `ulimit -n`
16,384, DN in a transient systemd scope with `MemorySwapMax=0` and no memory limit, GC log flags, 30 s baseline, `jstat -gc`
1 s, the endpoint definitions (stage-2 §2.7: **O1** OOM in the filling attacker xceiver, caught, DN up; **O2** O1 plus an OOM
or `GC overhead limit exceeded` in another thread — accept loop, block-pool actor → `Exiting Datanode`, IPC, HTTP, victim
xceivers), the probe's op set and period. ENC's trickle 0 is kept for K-SASL1 (no trickle is part of the claim).

## 3. Differences from the B32-sec harness (all forced by Kerberos or the node, or instrument-only; none is a capacity setting)

1. **Conf:** the kit's `make-conf.sh` (kit README "Configuration"): stage 2's five bring-up properties + Kerberos,
   authorization, `hadoop.rpc.protection=authentication`, `auth_to_local`, block tokens, NN/DN principals and keytab,
   `dfs.data.transfer.protection=authentication`, `dfs.http.policy=HTTPS_ONLY`, ssl-server/client.xml. No
   `dfs.encrypt.data.transfer` (shipped `false`). `getconf.txt` per run records the transfer capacity settings and the
   security settings.
2. **Bring-up:** `start-hdfs.sh` with `RD=<run dir> FRESH=1 NN_HEAP=4g DN_HEAP=2g NOFILE=16384 DAEMON_WRAP=<swap-0 systemd
   scope>`; the NN is in the same kind of scope (stage 2 started it outside; harmless, no limit). Admin steps use the `nn`
   principal's ticket (`start-hdfs.sh`).
3. **Security loggers restored:** `NN_OPTS=-Dhadoop.security.logger=INFO,RFAS` and `DN_OPTS` starting with
   `-Dhadoop.security.logger=ERROR,RFAS` — the shipped `hdfs-config.sh:64,66` defaults, which any non-empty `*_OPTS`
   replaces (C1's finding). The NN audit then records every Kerberos login (supporting evidence only: the attacker never
   talks to the NN). The DataNode logs no per-connection SASL success at INFO, so the attacker-side evidence (§6 S2) is
   what shows "unauthenticated".
4. **Probe:** `DnProbe` logs in from the keytab as `victim@EXAMPLE.COM` instead of `HADOOP_USER_NAME=victim`; op set,
   period, timeout and log format unchanged.
5. **Attacker:** started by `run.sh` (not the 3-b coordinator handoff), local on `pc26` as in stage 2 and B32-sec, under
   `env -i PATH=/usr/bin:/bin`, `-cp <dir with the two HeaderStall classes>`; its `/proc` environ and cmdline and the class
   dir listing + sha256 are recorded per run (`att-environ.txt`, `att-cmdline.txt`, `atk-classes.txt`). No `--bpid`. No
   control connections inside a run (B32-sec's `CTL` = K-PLAIN here, as its own arm).
6. **Sampler without DataNode JMX:** stage 2's sampler polled the DataNode's `/jmx` twice a second. Under `HTTPS_ONLY`
   that pins DataNode heap: pilot 1 (§8) showed the live heap after full GC rising to ≈ 336 MB with no attacker byte held
   (195 `GET /jmx`; the pilot-2 dump has 18 `byte[4194304]`, netty's pooled-heap-arena chunks, which TLS forces onto the
   heap). That would cut k by ≈ 2 and push K-PLAIN's histogram over its bound for a reason unrelated to the question. The
   sampler now records only `VmRSS` and threads (`/proc`), with the six JMX columns as `-`; one DataNode JMX read is taken
   at the end of the run (`jmx-dn-end.json`). The NN's JMX (`nnlive.log`, every 5 s) is still read (it is not the victim).
7. **jstack at `phaseA_end`** in K-SASL1 (`JSTACK_A=1`): counts threads waiting inside `doSaslHandshake` in the chunk loop
   (scored, not ruled; a jstack under full-GC pressure may be slow, timeout 120 s). **Histogram at `phaseA_end`** in K-PLAIN
   (`HISTO_A=1`), taken by `run.sh` (not by the attacker JVM).
8. **Stops:** probe, sampler, `jstat`, attacker by recorded PID; daemons by the kit PID files (TERM, 30 s, KILL); an `EXIT`
   trap does the same if `run.sh` dies early; no `pkill -f`. The KDC stays up across runs (`stop-all.sh` at the end).
9. **Node:** `pc26` (40 cores, 251 GiB, Ubuntu 22.04, kernel 5.15.0-203) instead of `pc91`; same OpenJDK `1.8.0_514`, same
   Hadoop 3.4.2 pin built on `pc26` (kit README). The DN heap is fixed by `-Xmx2g`, so node RAM does not enter k.
10. **Analysis:** `summarize.py`, `stw.py`, `dump-analyze.sh` byte-identical to stage 2 (informational; `summarize.py`'s `k`
    and probe-by-phase are reported). New: `authcheck.py` (evidence per run) and `verdict.py` (§6, mechanical).

## 4. Predictions (written before any counted run; numbers from stage 2 T-2G and B32-sec ENC-1)

**K-SASL1, each run:**
- First OOM in an **attacker** xceiver: `java.lang.OutOfMemoryError: Java heap space` logged as `DataXceiver error processing
  unknown operation src: /<ip>:<attacker port>`, stack `CodedInputStream$StreamDecoder.readRawBytesSlowPathRemainingChunks
  (CodedInputStream.java:2945)` ← … ← `DataTransferEncryptorMessageProto.parseFrom` ← `DataTransferSaslUtil.readSaslMessage(:212)`
  ← `readSaslMessageWithHandshakeSecret(:287)` ← `SaslDataTransferServer.doSaslHandshake(:379)` ← `getSaslStreams(:309)` ←
  `receive(:136)` ← `DataXceiver.run(:236)`; no `Receiver` frame.
- **k = 15** (stage 2 T-2G 15/15/15, ENC-1 15); scored range **13–16** (the Kerberos DataNode's baseline might be some MB
  larger; it cannot move k by more than one 128 MiB connection unless it grows by > 100 MB). Phase-A bytes ≈ 1.95 GB.
  First OOM ≤ 20 s after the attack starts.
- **No byte from the DataNode on any attacker connection before the OOM** (the server answers step 1 only after the parse);
  0 `Block token verification failed`, 0 SASL-refusal lines on attacker ports before the OOM; 0 held attacker connections
  closed before the OOM; **0 `SocketTimeoutException`/"Likely the client has stopped reading" lines** while connections sit
  untrickled through P (≥ 300 s).
- Endpoint **O1 or O2** (ENC-1: O2-type effects — accept-loop OOM, IPC/HTTP threads); DataNode process up at the end
  (ENC-1: up, block pool kept; stage 2 T-2G over loopback lost the block pool 3/3 — either is possible, recorded).
- Dump: `byte[4096]` ≈ 14 × 32,768 + the partial of connection 15 ≈ 0.46–0.49 M, in k backing arrays (≥ 90 % of
  (k − 1) × 32,768 required by S3). jstack at `phaseA_end`: ≈ k − 1 threads in `doSaslHandshake` in the chunk loop.
- Probe: baseline ≥ 14/15 OK (a credentialed Kerberos client negotiates SASL normally); degraded after the endpoint in
  ≥ 1 of 3 runs (ENC-1: P 55/64, R 0/5) — uncertain, recorded either way.
- No kernel/cgroup OOM kill.

**K-PLAIN:**
- 32/32 attacker connections closed by the server within ms (EOF/reset; each writes only ≈ 2 MiB of socket buffer).
- 32 DataNode log lines `Failed to read expected SASL data transfer protection handshake from client at /<ip>:<attacker port>`
  (`InvalidMagicNumberException: Received 1c51ff instead of deadbeef`), each < 0.1 s after the connection's earliest possible
  connect time.
- No OOM; DataNode alive; histogram at `phaseA_end`: live `byte[]` ≈ baseline (≈ 10–40 MB), **< 134,217,728 B**; probe 100 % OK.

## 5. Stopping budget

Per run: phase A ends at the first server-side close, the cap of 32 connections or 600 s; P 300 s; R 60 s (K-PLAIN: hold
60 s, R 60 s). INVALID runs (§6) are rerun, at most 2 reruns per arm. A MIXED K-SASL1 (some PASS, some FAIL) gets 3 more
runs (≤ 6 counted), reported as n/N. Whole arm ≤ 10 runs and ≤ 2 h of node time. No escalation of heap, X or cap.

## 6. Pass/fail rule (applied by `verdict.py` to `authcheck.py` output; a criterion that cannot be read is NA)

**K-SASL1 run:**
- **S1 endpoint in SASL step 1:** the DataNode log has an `OutOfMemoryError` logged for an attacker connection's port, and
  the first such OOM's stack contains `DataTransferSaslUtil.readSaslMessage`, `SaslDataTransferServer.doSaslHandshake`,
  `SaslDataTransferServer.getSaslStreams` and `CodedInputStream`, and no `Receiver.` frame. (DN log unreadable → NA; readable
  but no attacker OOM or another stack → False.) Endpoint class O1/O2 is recorded, not ruled.
- **S2 unauthenticated** (all of):
  a. the attacker's logged preamble is `DE AD BE EF FF FF FF FF 07 12 80 C0 FF FF 07` in mode `enc`;
  b. the attacker held nothing: its `/proc` environ names only `PATH`, and its `-cp` is one directory holding only
     `HeaderStall*.class` files;
  c. no attacker connection received any byte from the DataNode before the first attacker OOM (no SASL step-1 answer, so no
     challenge was ever issued, let alone answered);
  d. no `Block token verification failed` line and no SASL-refusal line on an attacker port before that OOM;
  e. security in force: `getconf` shows `kerberos`, `dfs.data.transfer.protection=authentication`,
     `dfs.encrypt.data.transfer=false`, block tokens `true`; the DN log has `Login successful for user dn/…@EXAMPLE.COM`; and
     the Kerberos victim probe had ≥ 1 OK before the attack (the secure data path works for a credentialed user).
- **S3 holder:** the OOM heap-dump analysis has `byte[4096]` ≥ 0.9 × (k − 1) × 32,768 and ≥ k − 1 chunk-list backing arrays
  (k = the attacker connection of the first attacker OOM).
- Run result: any criterion False → **FAIL**; else any NA → **INVALID** (rerun, §5); else **PASS**.

**K-PLAIN run:** N1 preamble = stage 2's, 32 connections, 32 distinct ports, all 32 closed by the server; N2 the DN log has the
SASL-refusal line for all 32 attacker ports, each ≤ 1.0 s after the connection's earliest possible connect time (its `open`
event time, else the previous connection's last event + 0.25 s; DN log UTC vs attacker epoch, same node clock); N3 no
`OutOfMemoryError` in the DN log or `.out`, DataNode alive at the end; N4 live `byte[]` in the `phaseA_end` histogram
< 134,217,728 B (less than one held connection's X); N5 probe from attack start to hold end: ≥ 10 calls and ≥ 95 % OK.
Same FAIL / INVALID / PASS precedence.

**Arms:** K-SASL1 **PASS** = 3 counted runs, all PASS; **FAIL** = no PASS; **MIXED** otherwise. K-PLAIN PASS = its run PASS.

**Label consequence (strict):**
- K-PLAIN PASS and K-SASL1 PASS → **confirmed**: under Kerberos with SASL data-transfer protection the trigger is still
  **unauthenticated client** (the "still unauthenticated under Kerberos" clause becomes run-verified for this configuration).
- K-PLAIN PASS and K-SASL1 FAIL → **refuted** for this configuration: the clause is wrong for SASL-protected Kerberos
  DataNodes; the Kerberos level needs a re-walk (as C5: a principal that can get a block token).
- K-PLAIN not PASS → **undecided** (the SASL gate not shown in force, or the setup suspect); stop and report.
- MIXED → **not confirmed**; report n/N.

Scored but not part of the rule: k in 13–16 (point 15), endpoint O1/O2, DataNode process outcome, time to OOM, held closes
before the OOM = 0, `SocketTimeoutException` lines = 0, jstack threads in `doSaslHandshake`, probe numbers, NN audit principals.
The privileged-port Kerberos variant (jsvc, `SecureDataNodeStarter`) is **not** run (needs root); B32-sec TOK covers its
DataNode-side gate (parse before the token check), code reading the rest.

## 7. Procedure and analysis

```bash
# on pc26; harness copied from the repo to /mydata/jingsong-oom/kerberos/B32/harness/ (sha256 equal, §8)
B=/mydata/jingsong-oom/kerberos/B32; H=$B/harness; . <kit>/kit-env.sh
javac -d $H/classes -cp "$(hadoop classpath)" $H/HeaderStall.java $H/Complete.java $H/Selftest.java $H/DnProbe.java
cp $H/classes/HeaderStall.class $H/classes/HeaderStall\$Conn.class $H/atk/      # the attacker's whole classpath
java -cp $H/classes:$(hadoop classpath) HeaderStall --mode selftest             # SELFTEST OK
nohup bash $H/batch.sh $H/spec-k.txt > /dev/null 2>&1 &                         # KDC (idempotent), runs, dump analysis
# after BATCH DONE:
cd $B/runs && python3 -I $H/summarize.py <runs> > $B/summary.jsonl && python3 -I $H/stw.py <K-SASL1 runs> > $B/stw.jsonl
python3 -I $H/authcheck.py $B/runs <runs> > $B/auth.jsonl
python3 -I $H/verdict.py $B/auth.jsonl > $B/verdict.jsonl
for r in <runs>; do $H/excerpt.sh $B/runs/$r <repo>/experiments/OOM-exp/hadoop/kerberos/B32/logs/$r; done
kit stop-all.sh; check: no java of ours, nothing listening on 8020/9866/9867/9865/9871 or the KDC port
```

`spec-k.txt`:
```
RUN=KPLAIN-1 ARM=K-PLAIN HEAP=2g MODE=stall CAP=32 X=134217728 TRICKLE=20 CONTINUE=1 POST=0 HOLD=60 HISTO_A=1
RUN=KSASL1-1 ARM=K-SASL1 HEAP=2g MODE=enc CAP=32 X=134217728 TRICKLE=0 POST=300 DUMP=1 JSTACK_A=1
RUN=KSASL1-2 ARM=K-SASL1 HEAP=2g MODE=enc CAP=32 X=134217728 TRICKLE=0 POST=300 DUMP=1 JSTACK_A=1
RUN=KSASL1-3 ARM=K-SASL1 HEAP=2g MODE=enc CAP=32 X=134217728 TRICKLE=0 POST=300 DUMP=1 JSTACK_A=1
```

`sha256 of §1–§7 at freeze: 0453ba179db81191a2152da40dd369a50caa4c9ab83db28793898b19e9b91b0b` · computed over the lines from `## 1. Question` through the line before this one
(`awk '/^## 1\. Question/{f=1} /^.sha256 of §1–§7 at freeze/{f=0} f' DESIGN.md | sha256sum`), frozen 2026-12-08 22:09 MST
(2026-12-09 05:09 UTC; the counted batch started 22:09:54) before any counted run · amendments after the freeze: dated, with reason, below §8; frozen scripts are
never edited in place (a corrected script runs beside the frozen one, both outputs kept, marked **owner call** in RESULTS.md).

## 8. Pre-freeze tests, pilots and frozen files

**Known-answer tests** (`harness/tests/run-tests.sh <harness> <B32-sec ENC-1 run dir> <work dir>`; fixtures by
`tests/make-fixtures.py`: K-SASL1 ones from the real B32-sec ENC-1 run with its stack rewritten to the Kerberos path, K-PLAIN
ones synthetic): **20/20 as expected**, run on this machine and again on `pc26` (22:09 MST). KA-SASL-ok PASS (k = 15, O2);
KA-SASL-encstack FAIL (S1: the encryption path `getEncryptedStreams` is not this arm's path); KA-SASL-opstack FAIL (S1: an
op-header `Receiver` stack); KA-SASL-nooom FAIL (S1; S3 NA does not hide it); KA-SASL-srvbytes, -dirtyenv, -hadoopcp,
-tokenfail, -simple FAIL (S2c, S2b, S2b, S2d, S2e); KA-SASL-nodump INVALID (S3 NA); KA-SASL-smalldump FAIL (S3);
KA-PLAIN-ok PASS; KA-PLAIN-slow, -missing, -held, -oom FAIL (N2, N2, N4, N3); KA-PLAIN-nohisto INVALID; KA-NA (only
`run.log`) INVALID; KA-UNREADABLE (attacker log, environ and DN log mode 000) INVALID; KA-EMPTY NOT-SCORED. `authcheck.py`,
`verdict.py`, `stw.py` and `summarize.py` exit 0 on every fixture (`summarize.py`, unchanged from stage 2, writes an
`error` object for the empty and the unreadable folder). One fixture defect was fixed in the test round (the synthetic
`phaseA_end` lacked `first_closed`, which the stage-2 `summarize.py` reads); no analysis-script defect was found.

**Pilots on pc26 (not counted; `/mydata/jingsong-oom/kerberos/B32/pilot/`, excerpts `logs/pilot/`)**, one KDC (pid 64389,
`localhost:36285`, started by `batch.sh` at 22:00:14 MST; kept for the counted runs):
- **Pilot 1** (22:00–22:05, `spec-pilot.txt`, the first `run.sh` with the stage-2 sampler that polled the DataNode's `/jmx`):
  - `PILOT-PLAIN` (2 GiB, 4 plain stall connections, hold 10 s, histogram at `phaseA_end`): all 4 refused at once
    (`Failed to read expected SASL data transfer protection handshake …`, ≤ 0.07 s), no OOM. But the histogram held
    **255 MB of live `byte[]`** (R end: 318 MB), and the GC log showed the live heap after full GC at 270 MB (59 s) and
    336 MB (129 s) with no attacker byte held. 195 `GET /jmx` hit the DataNode over HTTPS.
  - `PILOT-SASL1` (**512 MiB** DN, step-1 stall, P 20 s, dump on, jstack at `phaseA_end`): first OOM in attacker connection 3
    at `doSaslHandshake(:379)` ← `getSaslStreams(:309)` ← `receive(:136)` ← `DataXceiver.run(:236)` (the predicted Kerberos
    stack); 0 server bytes; no token/SASL refusal; dump 77,943 `byte[4096]` in 3 backing arrays **and 18 `byte[4194304]`**;
    jstack: 3 threads in `doSaslHandshake` in the chunk loop; scored by the K-SASL1 rule PASS (end-to-end check only, k = 3).
  - Reading: the 4 MiB arrays are netty's pooled heap-arena chunks (TLS keeps the DataNode's web server buffers on the heap;
    up to 2 × 40 cores = 80 arenas, bounded by heap/24 → ≈ 320 MiB at 2 GiB): an instrument effect of the 1 s HTTPS JMX
    sampler. Fixed before the freeze (§3.6).
- **Pilot 2** (22:05–22:08, `spec-pilot2.txt`, the frozen `run.sh`): `PILOT3-PLAIN` = K-PLAIN at full shape (32 connections)
  except hold 10 s: 1 `GET /jmx` (the end read); live heap after full GC 22.9 MB at `phaseA_end`; histogram `byte[]`
  10,187,000 B; 32/32 refused, DN-side ≤ 0.068 s; no OOM; the K-PLAIN rule gave N1–N4 true and N5 False (only 5 probe calls
  in a 10 s hold — the frozen arm holds 60 s). This confirms §3.6 and the K-PLAIN scripts end-to-end.
- §4's predictions were written after pilot 1's stack reading (the `:309`/`:136` line numbers come from the source and match
  it); the k prediction (15) is from stage 2 / ENC-1, not from a 2 GiB pilot (none was run).

**Frozen files** (repository `harness/` = node copy `/mydata/jingsong-oom/kerberos/B32/harness/`, checked equal at freeze;
`atk/` holds the attacker's two class files compiled on pc26 from the frozen `HeaderStall.java`, JDK 1.8.0_514):

| File | sha256 |
|---|---|
| `run.sh` | `3bae47e30fe10e27bc02027ab5c7e1190eaa0b81d2c54f3c6188d411f31d1c19` |
| `batch.sh` | `100454e3f558e91235f051ae449d6ebd185fb12a0f54924132718835938b6427` |
| `excerpt.sh` | `3df8cefa68b9904b603446052706cd53fbb080188e15d17d9ddca28b05f6f7d3` |
| `HeaderStall.java` | `f398ca6fe6961f91c2f51f63e1311e4b29b310375d54d1afa429c595624fcf1d` |
| `Complete.java` | `9e834995bbcb16b565d4d55868e170e7b3c4e945a4e26097151eea873c9e20ff` |
| `Selftest.java` | `9e7441715fa27aff1ed8e4b03cb50594ce1fbd24946310da00eddb005d4ff2a6` |
| `DnProbe.java` | `7ff8c49ebef50566f54a76d6480952d36e0f9bc9390224e37a66b355f1b0507d` |
| `summarize.py` | `ac82e7f90a6ea2bda7f79c42de1c12c33f0511b1b5355a8c68573a598bce3379` |
| `stw.py` | `2a77646e1fb9a4720f05d573abec9db6c8f268a29a4dbb2bf973b4c3f3aca195` |
| `dump-analyze.sh` | `bf4d3078d2e35e632afda3bde68ada01cc93407dda71baaf3927497ad9b3722b` |
| `authcheck.py` | `1356d1f4f9d5138444c04223c3d9c0f21bd9b3c728a61e98d388724da2b0927a` |
| `verdict.py` | `9b1c1bb69d1498925907ee59678e978aa5548864120ab9f9c7736eb5782bb0e9` |
| `spec-k.txt` | `1398eada1168b7c83c7b3205aeb1ae01655d3f7d6c1572cfdca54e07e6c8be0a` |
| `spec-pilot.txt` | `2f295d38a02b0227b5c75a946ebccb5a3a3ae7338b8e59aae6c6a269efab5300` |
| `spec-pilot2.txt` | `22940b6a14061f47f4053d2b5d327eeb539dd76e296a29fd25c2a27fdf0ac5e3` |
| `tests/make-fixtures.py` | `a490a444600f439c39b8f2eac14b7bc31a0b2ef8d1cb0fbcbb29de7b89a07a57` |
| `tests/run-tests.sh` | `f82358141345877d07b81a5ecb6440e72bafaada78c68d56da9de8c059b29f61` |
| `atk/HeaderStall$Conn.class` | `3432177282042770f287307a88abd7cb6d3e8eafbc0ea95b9d5adf7a27a553e2` |
| `atk/HeaderStall.class` | `13747a1f09f30860b203c4ac3a990ecbc83d1b68136ecc225d9ec4014b666b26` |

`HeaderStall.java`, `summarize.py` and `stw.py` are byte-identical to the B32-sec copies; `summarize.py`, `stw.py`,
`dump-analyze.sh`, `Complete.java`, `Selftest.java` are byte-identical to stage 2's (`cases/DataTransfer.vintPrefixed--…/harness/`).
`HeaderStall --mode selftest` on pc26: `SELFTEST OK`.

## Amendments after the freeze

- **A1 (2026-12-08 22:39 MST) — three more K-SASL1 runs, as pre-declared in §5.** The frozen verdict of KSASL1-1..3 was MIXED
  (KSASL1-2 FAIL on S1). `harness/spec-k2.txt` (sha256 `9195aab23d30e40eb01ef6750d5b7b86c4082f1b8fdd62710ae1460417c340f2`) holds
  the K-SASL1 line of `spec-k.txt` three times with the names KSASL1-4..6; run by the frozen `batch.sh`/`run.sh`. No script
  changed.
- **A2 (2026-12-08 ≈ 22:45 MST) — corrected analysis beside the frozen one (RESULTS.md owner call 1).** KSASL1-2's first attacker
  OOM was logged without frames; frozen S1 read that as False. `harness/authcheck-v2.py` (sha256
  `3ed4ccc1e5762f6338e5fb6af85246f9f7e5b840eb168e685380853694993564`) and `harness/verdict-v2.py`
  (`9d17e87411539e53d2e47e24d243ed60d97650c7deb0b1ee388fb46492680429`) read S1 from the first attacker OOM that has frames
  (NA if none); tested by `harness/tests/run-tests-v2.sh` (`e75b09419b7317a3a4377b82fbfb1ea40f9b0817ed5712d287e316e7b0d5b23e`;
  22 fixtures, all as expected). The frozen scripts and their outputs are unchanged and reported as the strict count.

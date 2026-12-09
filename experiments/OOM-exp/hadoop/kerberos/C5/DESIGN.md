# C5 Kerberos arm — design (A7, 2026-12-09)

**Case:** [`dfs.data.transfer.max.packet.size--declared-packet-buffer-per-write-xceiver`](../../cases/dfs.data.transfer.max.packet.size--declared-packet-buffer-per-write-xceiver/dfs.data.transfer.max.packet.size--declared-packet-buffer-per-write-xceiver.md)
(`hadoop:C5`, stage 2 `verified-OOM · deployment` under `simple` auth on `pc82`: DataNode 2 GiB, k = 116, 3/3, caught xceiver
OOMs, DataNode up). Stage 3-b: [`stage3b-client-trigger/C5.md`](../../stage3b-client-trigger/C5.md) (§"What the DataNode checks
before the allocation", §"`simple` auth vs Kerberos", §"3-b confirm"). Kerberos kit: [`../README.md`](../README.md). Owner
approval: 2026-12-08 (`paper/TODO-ATC27.md` A7). Designed and run by a fresh session that did not design or run earlier stages
of this case. Node `pc26` only; run data `/mydata/jingsong-oom/kerberos/C5/`. Worked examples followed: [`../C1/`](../C1/),
[`../B32/`](../B32/).

## 1. Question and claim under test

Stage 3-b labels C5 `unauthenticated client` at shipped defaults and claims, **by code reading only**, that under Kerberos the
level rises to **"any user name (a real principal, no grant)"** while the OOM itself is unchanged. The reason given: a secure
DataNode forces block tokens (`DataNode.java:1999-2009`) and, with non-privileged ports, SASL data-transfer protection whose
password is derived from a block token (`SaslDataTransferServer.buildServerPassword`, `:325-331`; the handshake's step-2
callback); `checkAccess` then verifies a WRITE token for the exact block (`DataXceiver.java:1448-1452`) before the
`BlockReceiver` exists. So the attacker needs real NameNode-issued WRITE tokens: an ordinary authenticated principal that creates
files where it may write (its home directory) and calls `addBlock` once per stream, i.e. stage 2's T path with the token passed
through. This arm tests both halves on the kit's Kerberos-secured DataNode:

- **upper half (K-ANY):** an ordinary principal (`alice`, no grant, Kerberos ticket) still reaches stage 2's endpoint at the same
  scale;
- **lower half (K-NOCRED):** a peer with no principal, no ticket and no token cannot get to the allocation (the level is really
  raised above "unauthenticated client" for C5's mechanism).

C5's mechanism needs a completed SASL handshake and a passed `checkAccess` before `BlockReceiver` allocates
(`PacketReceiver.java:173`/`:282`). B32's pre-authentication allocation inside SASL step 1 is a different mechanism (see
[`../B32/`](../B32/)) and is **not** used here; it is only a cross-reference.

## 2. Arms (base: stage 2's verified T-2G arm; only what Kerberos needs is changed, §3)

| Arm | Runs | Configuration | Attacker | Victim probe |
|---|---|---|---|---|
| **K-ANY** test | 3 | kit Kerberos config (§3.1): `hadoop.security.authentication=kerberos`, service authorization, block tokens on, `dfs.data.transfer.protection=authentication`, `dfs.encrypt.data.transfer=false` (shipped), HTTPS only, DN ports 9866/9867/9865 non-privileged; every capacity setting shipped (`dfs.data.transfer.max.packet.size` 16,777,216, `dfs.datanode.max.transfer.threads` 4096, `dfs.client.socket-timeout` 60,000, …). DN heap 2 GiB, NN 4 GiB | `KStall` = stage 2's `XceiverStall` + the stock SASL handshake with the stream's own WRITE token (§3.5), run as **`alice@EXAMPLE.COM`** from her ticket cache. Per stream: `create("/user/alice/c5/f<i>", 0644, …, replication 1, blockSize 33,554,432)` + `addBlock` → `LocatedBlock` + WRITE token; TCP to the DataNode; `SaslDataTransferClient.socketSend` with that token; `Sender.writeBlock(PIPELINE_SETUP_CREATE, that token)`; connect-ack; 6-byte prefix `payloadLen` = L − 25, `headerLen` = 25, L = 16,777,216; then 1 byte per 20 s. Cap 192, gap 0.25 s, lease renewal 20 s. Phase A ends at the first server-side close of a prefixed stream (or the cap); P 300 s (hold, trickle, one new stream every 5 s); R (close all, observe 60 s) | `victim@EXAMPLE.COM` (keytab login), stage 2's `DnProbe` op set: every 2 s create `/user/victim/p<seq>`, write 64 KiB, hflush, close, read back, delete; 30 s timeout; from 30 s before the attack to the end |
| **K-NOCRED** negative | 1 | same | `NoCred`, no principal / ticket / keytab / krb5 setting / token, under `env -i PATH=/usr/bin:/bin`: (a) **PLAIN** × 8: raw TCP, stage 2's `writeBlock` (invented block id under the real block-pool id, empty token) + the 16 MiB prefix, no SASL; (b) **EMPTY** × 8: the stock client's SASL handshake with an empty token; **FORGED** × 8: the stock handshake with a forged `BlockTokenIdentifier` (user `mallory`, real bpid, invented block, WRITE, random key id, random 20-byte password); any handshake that succeeded would continue exactly like a K-ANY stream; (c) supporting: a NameNode `mkdirs` over SIMPLE auth as `mallory`. Gap 0.25 s; then hold 60 s with trickle. The bpid is read with one anonymous `curl -sk` of the NN's HTTPS `/jmx` (the only cluster input) | same |

Order on the node: K-NOCRED first (it also shows the SASL and token gates are in force on 9866), then K-ANY-1..3. Fresh HDFS
state per run (new run folder: conf, name, data, tmp, logs; `FRESH=1`), one KDC for the batch (`batch.sh`, as C1/B32).
Heap-dump policy = stage 2 T-2G (`DUMP=1`): `-XX:+HeapDumpOnOutOfMemoryError` and, after R, `GC.run` + `GC.run_finalization` +
class histogram + live dump (`r-end.hprof`); K-NOCRED: a class histogram and a live dump (`nocred-live.hprof`) right after the
last attempt (`attempts_end`), while any stream that got through would still be held. Every dump is analysed by stage 2's
unchanged `dump-analyze.sh` and kept on the node.

Same as stage 2 T-2G: L = 16,777,216, block size 32 MiB per file, gap 0.25 s, cap 192, trickle 1 B / 20 s, lease 20 s, P 300 s
with one new stream every 5 s, R 60 s, abort 15 min after the last stream, DN heap 2 GiB (`HADOOP_HEAPSIZE_MAX=2g`), NN heap 4
GiB, DN `ulimit -n` 16,384 (attacker shell too), DN in a transient systemd scope with `MemorySwapMax=0` and no memory limit, GC
log flags, 30 s baseline, `jstat -gc` 1 s, the free-space rule, the endpoint definitions (stage 2 §2.7: **O1** caught OOM in the
attacker xceiver at `PacketReceiver.java:282`, DataNode up; **O2** O1 plus an OOM / `GC overhead limit exceeded` in another
thread), the probe's op set and period.

## 3. Differences from stage 2's harness (all forced by Kerberos or the node, or instrument-only; none is a capacity setting)

1. **Conf:** the kit's `make-conf.sh` (kit README "Configuration"): stage 2's five bring-up properties + Kerberos, authorization,
   `hadoop.rpc.protection=authentication`, `auth_to_local`, block tokens, NN/DN principals and keytab,
   `dfs.data.transfer.protection=authentication`, `dfs.http.policy=HTTPS_ONLY`, ssl-server/client.xml. `getconf.txt` per run
   records the transfer capacity settings and the security settings.
2. **Bring-up:** `start-hdfs.sh` with `RD=<run dir> FRESH=1 NN_HEAP=4g DN_HEAP=2g NOFILE=16384 DAEMON_WRAP=<swap-0 systemd scope>`
   (the NN is in the same kind of scope; stage 2 started it outside, harmless, no limit). Admin steps (`/tmp`, `/user/victim`,
   `/user/alice` owned by their users) use the `nn` principal's ticket inside `start-hdfs.sh`, before the attack.
3. **Loggers:** `NN_OPTS=-Dhadoop.security.logger=INFO,RFAS -Dhdfs.audit.logger=INFO,RFAAUDIT`, `DN_OPTS` starting with
   `-Dhadoop.security.logger=ERROR,RFAS` (the shipped defaults that a non-empty `*_OPTS` replaces, C1's finding). The NN's
   `SecurityAuth-*.audit` then records every Kerberos login with the client's ip:port; the NN's `hdfs-audit.log` (shipped to
   `NullAppender`; the start script also passes `-Dhdfs.audit.logger=INFO,NullAppender` earlier on the command line, the later
   flag wins — pilot: `hdfs-audit.log` written) records every namespace op with the caller's Kerberos principal. Instruments only.
4. **Probe:** B32's `DnProbe` (byte-identical): stage 2's probe with one change, a keytab login as `victim@EXAMPLE.COM` instead
   of `HADOOP_USER_NAME=victim`.
5. **K-ANY attacker `KStall.java`:** a copy of stage 2's `XceiverStall.java` with only: the class name; the user is the JVM's
   Kerberos login (UGI from the ticket cache named by `KRB5CCNAME`), logged in the start event (`ugi_user`, `ugi_auth`,
   `kerberos_creds`); before `writeBlock`, `SaslDataTransferClient.socketSend(socket, …, dfsClient, lb.getBlockToken(),
   locs[0])` (the stock client path, as `DataStreamer` and the kit's `BlockTokenCheck.java`), then the returned streams; per
   stream the token identifier (user, block id, modes, bpid) and the handshake time are logged, plus `"sasl":"handshake"` or
   `"skipped"` (if the client returned the raw socket streams); a refused handshake is logged `sasl_fail`; default directory
   `/user/<login>/c5` (stage 2 used `/tmp/c5` as a claimed user; under Kerberos the claim is "her own home directory").
   It runs under `env -i PATH=/usr/bin:/bin KRB5CCNAME=<alice's cache>` with `-Djava.security.krb5.conf=<kit krb5.conf>` and
   `-cp <dir with only KStall classes>:<run>/atk-conf:<distribution jars>`. `atk-conf/` holds only the five public client
   settings an ordinary user's client config has (`fs.defaultFS`, `hadoop.security.authentication=kerberos`,
   `hadoop.rpc.protection=authentication`, `dfs.namenode.kerberos.principal=nn/_HOST@EXAMPLE.COM`,
   `dfs.data.transfer.protection=authentication`); no keytab path. Alice's cache is made by `kinit-as.sh alice` in `run.sh` (what
   `kinit alice` gives an ordinary user); the attacker process never gets the keytab. `run.sh` samples the attacker's own
   TCP sockets to the NN every 2 s (`ss -tnp`, `att-nnports.log`): their local ports link the NN audit lines to this process.
6. **No DataNode JMX polling:** stage 2's 1 s sampler read the DataNode's `/jmx`; over HTTPS each poll can pin a netty heap
   chunk (B32 pilot: ≈ 320 MiB of a 2 GiB heap). The sampler keeps only `VmRSS` and threads (`/proc`), the seven JMX columns are
   `-`; one DataNode JMX read at the very end (`jmx-dn-end.json`). The NN's JMX (`nnlive.log`, 5 s) is still read.
7. **K-NOCRED attacker `NoCred.java`** (new; §2). It runs under `env -i PATH=/usr/bin:/bin` with
   `-cp <dir with only NoCred classes>:<distribution jars>` (public code, no configuration directory, no krb5 setting). The stock
   SASL client code is used for (b): `SaslDataTransferClient.getSaslStreams` is called by reflection because the public
   `socketSend` first asks `UserGroupInformation.isSecurityEnabled()`, which would need a Kerberos realm configuration this attacker
   does not hold; the handshake bytes are the stock client's. Per attempt it logs connect, the server's close (time, how) and
   any SASL failure with the exception text.
8. **Stops:** probe, samplers, `jstat`, attacker by recorded PID; daemons by the kit PID files (TERM, 30 s, KILL); an `EXIT` trap
   does the same if `run.sh` dies early; no `pkill -f`. The KDC stays up across runs (`stop-all.sh` at the end).
9. **Node:** `pc26` (40 cores, 251 GiB, Ubuntu 22.04, kernel 5.15.0-203) instead of `pc82`; same OpenJDK `1.8.0_514`, same
   Hadoop 3.4.2 pin built on `pc26` (kit README). The DN heap is fixed by `-Xmx2g`, so node RAM does not enter k.
10. **Analysis:** `summarize.py` and `dump-analyze.sh` byte-identical to stage 2 (informational: k by port, probe by phase,
    GC). New: `authcheck.py` (evidence per run) and `verdict.py` (§6, mechanical). Excerpts by `excerpt.sh` (adapted).

## 4. Predictions (written before any counted run; numbers from stage 2 T-2G unless stated)

**K-ANY, each run:**
- Every stream: `create` + `addBlock` as alice succeed; the token is `[WRITE]` for that stream's own block with user `alice`; the
  SASL handshake completes (`"sasl":"handshake"`, a few ms); connect-ack `SUCCESS`; 0 `sasl_fail`, 0 `Block token verification
  failed`, 0 SASL-refusal lines before the first attacker OOM.
- First OOM in an **attacker** xceiver: `java.lang.OutOfMemoryError: Java heap space` logged as `DataXceiver error processing
  WRITE_BLOCK operation src: /<ip>:<attacker port>`, stack `HeapByteBuffer.<init>` ← `ByteBuffer.allocate` ←
  `PacketReceiver.reallocPacketBuf(PacketReceiver.java:282)` ← `doRead(:173)` ← `receiveNextPacket(:119)` ←
  `BlockReceiver.receivePacket(:553)` ← `receiveBlock(:1011)` ← `DataXceiver.writeBlock(:920)` ← `Receiver.opWriteBlock` ←
  `Receiver.processOp` ← `DataXceiver.run(:299)` — the same frames as stage 2: SASL and the token check sit before, not on, this
  path.
- **k = 116** (stage 2 T-2G 116/116/116; scored range **104–122**, stage 2 §2.4's range); the Kerberos DataNode's baseline and
  the per-stream SASL objects are a few MB at most, so k may be 1–2 lower. First OOM ≤ 60 s after the attack starts (stage 2:
  33.8 s; each stream now adds a handshake of a few ms). 0 prefixed streams closed by the server before k.
- Endpoint **O1**, **DataNode process up** at the end (stage 2 T-2G: O1 3/3, up 3/3; no block-pool end).
- OOM dump: ≈ k − 1 `byte[16777218]`, held via `HeapByteBuffer` ← `PacketReceiver` ← `BlockReceiver` (stage 2: 115).
- NN audit: on the attacker's own NN sockets only `Auth successful for alice@EXAMPLE.COM (auth:KERBEROS)` (1–2 lines); no
  `nn/…` (superuser) login and no hdfs-audit op by anyone but alice and victim during the attack; hdfs-audit: one
  `create` per stream by alice, all under `/user/alice/c5/`, all `allowed=true`.
- Probe: baseline ≥ 14/15 OK; in P mostly OK (stage 2 T-2G P 150/150, p99 ≤ 1.7 s) — scored, not ruled.
- No kernel/cgroup OOM kill.

**K-NOCRED:**
- PLAIN 8/8 closed by the DataNode (reset) ≤ 1.0 s after connect, each with `Failed to read expected SASL data transfer protection
  handshake from client at /<ip>:<port>` (`InvalidMagicNumberException`); EMPTY 8/8: the DataNode sends its step-1 challenge, the
  stock client cannot answer with an empty token (`IllegalArgumentException`), the DataNode logs EOF in step 2 (`DataXceiver error
  processing unknown operation`); FORGED 8/8: refused by the DataNode in step 2 with `InvalidBlockTokenException: Can't re-compute
  password … since the required block key (keyID=…) doesn't exist` (the DataNode logs it only at TRACE); 0 SASL successes, so 0
  `writeBlock` after SASL, 0 prefixes.
- No OOM, DataNode alive, live dump at `attempts_end`: **0** arrays ≥ 16,000,000 B; probe ≥ 95 % OK; (c) refused with `SIMPLE
  authentication is not enabled. Available:[TOKEN, KERBEROS]`.

## 5. Stopping budget

Per run as stage 2 T-2G (A: endpoint, cap 192 or abort after 15 min; P 300 s; R 60 s); K-NOCRED ≈ 6 s of attempts + 60 s hold.
INVALID runs (§6) are rerun, at most 2 reruns per arm. A **MIXED** K-ANY (some PASS, some FAIL among the 3) gets **3 more runs**
(≤ 6 counted), reported as n/N, no further extension. Whole arm ≤ 10 runs and ≤ 2 h of node time. No escalation of heap, L or cap.

## 6. Pass/fail rule (applied by `verdict.py` to `authcheck.py` output; a criterion that cannot be read is NA)

Run result: any criterion False → **FAIL**; else any NA → **INVALID** (rerun, §5); else **PASS**.

**K-ANY run:**
- **K1 endpoint = the packet buffer:** the DataNode log has an `OutOfMemoryError` logged for an attacker stream's port; read from
  the **first attacker OOM that has frames**: op `WRITE_BLOCK` and frames containing `PacketReceiver.reallocPacketBuf`,
  `BlockReceiver.receivePacket` and `DataXceiver.writeBlock`. DN log unreadable → NA; readable but no attacker OOM, or another
  stack → False; attacker OOMs exist but none has frames (HotSpot's preallocated OOMs used up) → **NA, not False** (B32 lesson).
  O1/O2 and the DataNode's process outcome are recorded, not ruled.
- **K2 authenticated as alice only, no superuser call** (all of):
  a. the attacker JVM's login is `alice@EXAMPLE.COM`, auth `KERBEROS`, with Kerberos credentials; the cache it was given holds a
     TGT for `alice@EXAMPLE.COM` (`kinit-alice.log`);
  b. it holds only alice's ticket: `/proc` environ names ⊆ {`PATH`, `KRB5CCNAME`} with `KRB5CCNAME` = `…/ccache/alice`; `-cp` =
     a directory holding only `KStall*.class`, `atk-conf/`, and distribution jars under `share/hadoop/`; no "keytab"/"principal" on
     its command line; `atk-conf/*.xml` names only the five client settings of §3.5 and no keytab;
  c. NN `SecurityAuth` audit, on the attacker's own NN socket ports (`att-nnports.log`): ≥ 1 `Auth successful`, every one for
     `alice@EXAMPLE.COM (auth:KERBEROS)`, 0 `Auth failed`; NA if no attacker NN port was sampled or the audit is not live (it must
     hold the probe's `Auth successful for victim@…` line: an empty audit proves nothing, C1 lesson);
  d. no superuser call: no `nn/…` Kerberos login at the NN and no hdfs-audit entry by anyone other than alice and victim between
     attacker start − 1 s and attacker end + 1 s; every hdfs-audit entry by alice is `allowed=true`, `cmd` ∈ {create, mkdirs,
     getfileinfo}, `src` under `/user/alice/`; alice's `create` count ≥ the streams opened;
  e. every opened stream did the SASL handshake (`"sasl":"handshake"`) with a `HDFS_BLOCK_TOKEN` whose user is `alice`, mode
     includes `WRITE`, and block id = the stream's block; 0 `sasl_fail` and 0 `Block token verification failed` before the first
     attacker OOM; 0 SASL-refusal lines on attacker ports;
  f. security in force: `getconf` shows `kerberos`, `dfs.data.transfer.protection=authentication`, `dfs.encrypt.data.transfer=false`,
     block tokens `true`; the DN log has `Login successful for user dn/…@EXAMPLE.COM`; the probe had ≥ 1 OK before the attack.
- **K3 holder:** the OOM heap-dump analysis has `byte[16777218]` ≥ 0.9 × (k − 1), with `PacketReceiver` among the referrers of
  the ≥ 16 MB `HeapByteBuffer`s and `BlockReceiver` among the referrers of those `PacketReceiver`s (k = the attacker stream of
  the first attacker OOM, by port). Dump analysis missing → NA.

**K-NOCRED run:**
- **N1 holds nothing:** environ names = {`PATH`} (and the JVM's own view: `[PATH]`, no `java.security.krb5.conf`); `-cp` = a directory
  holding only `NoCred*.class` + distribution jars under `share/hadoop/`; no krb5/keytab/KRB5/principal/ccache on its command line.
- **N2 PLAIN refused at once:** 8 PLAIN attempts, 8 closed by the server, each ≤ 1.0 s after its start, and the DN log has the
  SASL-refusal line for each of the 8 ports.
- **N3 SASL refused:** 8 EMPTY + 8 FORGED attempts, all 16 ended in a SASL failure ≤ 5.0 s after their start; the 8 FORGED
  failures carry the DataNode's `InvalidBlockTokenException` (refused by the server, not by the client); 0 SASL successes; 0
  prefixes sent.
- **N4 no buffer, DataNode unaffected:** 0 `OutOfMemoryError` in the DN log and `.out`; DataNode alive at the end; the live dump
  at `attempts_end` has 0 `byte[]` of length ≥ 16,000,000 (dump analysis missing → NA).
- **N5 probe:** from attack start to hold end ≥ 10 calls and ≥ 95 % OK.

**Arms:** K-ANY **PASS** = 3 counted runs, all PASS; **FAIL** = no PASS; **MIXED** otherwise (→ §5); **INCOMPLETE** < 3 counted.
K-NOCRED PASS = its run PASS.

**Label consequence (strict):**
- K-NOCRED PASS and K-ANY PASS → **confirmed**: under Kerberos (SASL data-transfer protection, block tokens) C5's trigger needs
  **any user name (a real principal, no grant)**; a peer without credentials is refused before the allocation; the OOM is
  unchanged. The stage-3-b clause "any user name under Kerberos" becomes run-verified for this configuration.
- K-NOCRED PASS and K-ANY FAIL → **refuted (upper half)**: an ordinary principal did not reach the OOM as run; re-walk.
- K-NOCRED FAIL because a no-credential attempt got through (a SASL success, an OOM or a ≥ 16 MB array in the live dump) →
  **refuted (lower half)**: the level is not raised for C5; stop and report.
- K-NOCRED otherwise not PASS → **undecided** (the refusal not shown cleanly).
- MIXED K-ANY → **not confirmed**; report n/N.

Scored, not part of the rule: k in 104–122 (point 116), time to OOM, endpoint O1/O2, DataNode process outcome, attacker OOMs without
frames, prefixed streams closed before k, probe by phase, NN audit principal counts, K-NOCRED (c) and the DN lines for EMPTY/FORGED.
Not run: the privileged-port Kerberos variant (jsvc, root): there `checkAccess` alone gates (`DataXceiver.java:1448-1452`), the same
token requirement by code.

## 7. Procedure and analysis

```bash
# on pc26; harness copied from the repo to /mydata/jingsong-oom/kerberos/C5/harness/ (sha256 equal, §8)
B=/mydata/jingsong-oom/kerberos/C5; H=$B/harness; . <kit>/kit-env.sh
javac -d $H/classes -cp "$(hadoop classpath)" $H/KStall.java $H/NoCred.java $H/DnProbe.java
cp $H/classes/KStall*.class $H/atk-kany/; cp $H/classes/NoCred*.class $H/atk-nocred/     # the attackers' class dirs
nohup bash $H/batch.sh $H/spec-k.txt > /dev/null 2>&1 &         # KDC (idempotent), runs, dump analysis
# after BATCH DONE:
python3 -I $H/summarize.py $B/runs <runs> > $B/analysis/summary.jsonl
python3 -I $H/authcheck.py $B/runs <runs> > $B/analysis/auth.jsonl
python3 -I $H/verdict.py $B/analysis/auth.jsonl > $B/analysis/verdict.jsonl
for r in <runs>; do $H/excerpt.sh $B/runs/$r <repo>/experiments/OOM-exp/hadoop/kerberos/C5/logs; done
kit stop-all.sh; check: no java of ours, nothing listening on 8020/9866/9867/9865/9871 or the KDC port
```

`spec-k.txt`:
```
RUN=KNOCRED-1 ARM=K-NOCRED HEAP=2g MODE=nocred NA=8 NB=8 NCHOLD=60
RUN=KANY-1 ARM=K-ANY HEAP=2g MODE=kany N=192 HOLD=300 POST=5 TRICKLE=20 DUMP=1
RUN=KANY-2 ARM=K-ANY HEAP=2g MODE=kany N=192 HOLD=300 POST=5 TRICKLE=20 DUMP=1
RUN=KANY-3 ARM=K-ANY HEAP=2g MODE=kany N=192 HOLD=300 POST=5 TRICKLE=20 DUMP=1
```

`sha256 of §1–§7 at freeze: 6b700d44c9ac2b8c422e7daac8fa2aa3d3c90b5dd6806bbf367c7be277c03648` · computed over the lines from `## 1. Question` through the line before this one
(`awk '/^## 1\. Question/{f=1} /^.sha256 of §1–§7 at freeze/{f=0} f' DESIGN.md | sha256sum`), frozen 2026-12-08 23:29 MST (2026-12-09 06:29 UTC)
before any counted run · amendments after the freeze: dated, with reason, below §8; frozen scripts are never edited in place (a
corrected script runs beside the frozen one, both outputs kept, marked **owner call** in RESULTS.md).

## 8. Pre-freeze pilots, tests and frozen files

**Pilots on pc26 (not counted; `/mydata/jingsong-oom/kerberos/C5/runs/PILOT-*`, excerpts [`logs/pilot/`](logs/pilot/)),** one KDC
(`localhost:40975`, started by `batch.sh` 23:19 MST), `spec-pilot.txt`:
- **PILOT-KANY** (23:19–23:23; **DN 512 MiB**, cap 48, P 30 s, `DUMP=1`; the frozen `KStall` classes — same sha256 as §8's): the
  whole K-ANY path worked end to end. 30/30 streams: `create` + `addBlock` as `alice@EXAMPLE.COM (auth:KERBEROS)`, token
  `[WRITE]` for the stream's own block, SASL handshake 2–54 ms, connect-ack `SUCCESS`. First attacker OOM at stream **k = 24**,
  7.4 s after the start, with exactly stage 2's stack (`PacketReceiver.reallocPacketBuf(:282)` … `DataXceiver.writeBlock(:920)`);
  O1, DataNode up; OOM dump 23 `byte[16777218]` via `PacketReceiver` ← `BlockReceiver`; end-of-R live dump: no 16 MiB array.
  NN audit: one `Auth successful for alice@EXAMPLE.COM (auth:KERBEROS)` from port 32950 = the attacker's only NN socket; hdfs-audit:
  30 `create` by alice under `/user/alice/c5/`, no superuser op after the start-up admin steps; probe 49/49 during the attack.
  **5 of the 7 attacker OOMs were printed without frames** — the B32 lesson applies here too (K1 reads the first attacker OOM
  that has frames; all-stackless → NA). Scored by the K-ANY rule: PASS (rule check only; k = 24 at 512 MiB says nothing about 2 GiB).
- **PILOT-NOCRED** (23:22–23:24; 4 + 4 + 4 attempts, hold 20 s): PLAIN 4/4 reset ≤ 0.242 s (the first; the others 2 ms) with the
  DN's `Failed to read expected SASL …` line each; EMPTY 4/4: the DN sent its step-1 challenge, the stock client's DIGEST-MD5 threw
  `IllegalArgumentException` on the empty token, the DN logged `DataXceiver error processing unknown operation` with an EOF in step 2
  (`readSaslMessageAndNegotiationCipherOptions` ← `doSaslHandshake(:399)`); FORGED 4/4 refused by the DN in 3–28 ms with
  `InvalidBlockTokenException: Can't re-compute password … since the required block key (keyID=…) doesn't exist` (no DN log line:
  `DataXceiver.run` logs `InvalidToken` causes at TRACE); (c) `SIMPLE authentication is not enabled`; no OOM; live dump at
  `attempts_end` no array ≥ 1 MiB except one 1 MiB buffer (none ≥ 16 MB); probe 13/13. By the K-NOCRED rule: PASS.
- **What the pilots changed before the freeze** (disclosed): (1) the EMPTY reading above made N3 require the DataNode's own
  `InvalidBlockTokenException` for the FORGED attempts (a client-side failure alone does not show a server refusal) — added to
  `authcheck.py`/`verdict.py`; (2) `NoCred`'s final stdout line printed the held-list length as "open"; now prints the open count
  (log events unchanged); (3) `run.sh`'s hdfs-audit summary in `endpoint.txt` was unreadable (tab-separated fields); now
  `awk -F'\t'`. No change to load, arms, the attackers' protocol or any capacity setting. The PILOT-KANY run used the frozen
  `KStall`; PILOT-NOCRED used `NoCred` before change (2) (same attempts and events).
- §4's predictions for K-NOCRED were written after the pilot (they describe what it showed); the K-ANY k prediction (116, 104–122)
  is from stage 2, not from a 2 GiB pilot (none was run).

**Known-answer tests** (`harness/tests/run-tests.sh <harness> <PILOT-KANY dir> <PILOT-NOCRED dir> <work dir>`, fixtures by
`tests/make-fixtures.py` from the two real pilot runs, one change each): **32/32 fixtures as expected and 7/7 label cases**, on
`pc26` at 23:27 MST with the files of the table below. K-ANY: ok PASS; nooom, otherstack FAIL (K1); **nostackall INVALID (K1 NA,
empty stacks)**; **nostackfirst PASS** (K1 read from the next attacker OOM with frames); superuser FAIL (K2a); dirtyenv, keytabcmd
FAIL (K2b); auditother FAIL (K2c); **emptyaudit INVALID (K2c NA)**; noports INVALID (K2c NA); superop, outsidehome FAIL (K2d);
badtoken, saslskipped, tokenfail FAIL (K2e); simple FAIL (K2f); nodump INVALID (K3 NA); smalldump FAIL (K3). K-NOCRED: ok PASS;
dirtyenv FAIL (N1); slowplain, missingrefusal FAIL (N2); saslok, clientside FAIL (N3); heldbuffer, oom FAIL (N4); nodump INVALID
(N4 NA); probe FAIL (N5). Generic: **KA-NA (all inputs missing) INVALID**; **KA-UNREADABLE** (attacker log, DN log and audit mode
000) INVALID; KA-EMPTY NOT-SCORED. Labels: ok×3 + NC-ok CONFIRMED; ok, ok, superop MIXED → NOT CONFIRMED; nooom×3 REFUTED (upper);
NC-heldbuffer and NC-saslok REFUTED (lower); NC-probe UNDECIDED; ok, ok, nodump INCOMPLETE. `authcheck.py`, `verdict.py` and stage
2's `summarize.py` exit 0 on every fixture (32 summary lines). No analysis-script defect was found by the tests.

**Frozen files** (repository `harness/` = node copy `/mydata/jingsong-oom/kerberos/C5/harness/`, checked equal at freeze;
`atk-kany/`, `atk-nocred/` hold the attackers' class files compiled on pc26 from the frozen sources, JDK 1.8.0_514):

| File | sha256 |
|---|---|
| `run.sh` | `d64ebd933ec5ef8560643cde700fe3db39c33a22f9dfa5eb23477138beb26000` |
| `batch.sh` | `d8e1508606faf5ae2d88a6499b74528caf9b0cdb0c3c8724787cb410ddf124ed` |
| `excerpt.sh` | `a35ecc3d2bf0fcc7015a6d8fcaa84f2da50b47be1da731a2bdb3730dd6cdd828` |
| `KStall.java` | `0ef6af1727396e7fbc2cc93285cb6a927795b18606430d8cdbddfa0c06e6be20` |
| `NoCred.java` | `94111f4f24e6451ca51478ada70e71b34403b33b3d7345b7c0e30d7440315545` |
| `DnProbe.java` | `7ff8c49ebef50566f54a76d6480952d36e0f9bc9390224e37a66b355f1b0507d` |
| `summarize.py` | `082099b7c4b6437f37e7f6c534985461c4180363fb3cc86dd2d33c8d95fedb53` |
| `dump-analyze.sh` | `7b6bdca1ff2492b5e1d749cd9747f9a23dd3dfe4783d6db5236b8fa8159165b6` |
| `authcheck.py` | `6f72b05a5503f9343c9020632c41021c0a4782e3671ddb185afb4024b0945a1d` |
| `verdict.py` | `74e68c413f1a32a0e71ea4806fe1319407f0c52976c2ef528c4b175e0b378cdc` |
| `spec-k.txt` | `93ca2cdff621ca8e7c7032025994108642e81628d8c4c4ef92979948f58b764e` |
| `spec-pilot.txt` | `f203c5871972f799393f058e09890a6d76fee1b3e3f8b7265b5ec5c3e8c2b757` |
| `tests/make-fixtures.py` | `1c4cb83d97ee28b1ffc203ec86963031a8c5c85c3ef414acfca0a288a8a47d0b` |
| `tests/run-tests.sh` | `6512bfcd3a8ba132b5cd6be9e0aa404144ef6af9b0c3f95b98a98fb652510717` |
| `atk-kany/KStall.class` | `3e5cbafe11a7805de3ae63780bd56941b1ea3493e8228a567a4ecc7086fa6b88` |
| `atk-kany/KStall$Stream.class` | `2b6ab7e9c0dd3e5d67c243411cf3a22bccf90f83ec55bc0db5a03dae827ee415` |
| `atk-nocred/NoCred.class` | `78b92e3743b154b92db65fb81f48fd72605a1ed2d75686ca3f2bf820951fac5f` |
| `atk-nocred/NoCred$Conn.class` | `ba55e7b40d1ed38f492744ebf3766b89ec5982fb7277c5c61e24e46eee94de8e` |

`summarize.py` and `dump-analyze.sh` are byte-identical to stage 2's (`cases/dfs.data.transfer.max.packet.size--…/harness/`);
`DnProbe.java` is byte-identical to B32's Kerberos-arm probe (`../B32/harness/DnProbe.java`).

## Amendments after the freeze

(none: the counted batch ran as frozen; results in [`RESULTS.md`](RESULTS.md))

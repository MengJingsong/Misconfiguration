# B32 Kerberos arm — results (A7, 2026-12-09)

Design: [`DESIGN.md`](DESIGN.md) (frozen 2026-12-08 22:09 MST, sha256 of §1–§7 `0453ba17…b91b0b`; frozen files §8). Kit:
[`../README.md`](../README.md) (unchanged by this arm). Case: [stage 2](../../cases/DataTransfer.vintPrefixed--unbounded-op-header-held-per-xceiver/DataTransfer.vintPrefixed--unbounded-op-header-held-per-xceiver.md),
[stage 3-b](../../stage3b-client-trigger/B32.md). Node `pc26`; full run data `/mydata/jingsong-oom/kerberos/B32/runs/<run>/`
(six OOM heap dumps kept there); excerpts in [`logs/<run>/`](logs/), analysis outputs in [`logs/analysis/`](logs/analysis/)
(`summary.jsonl`, `stw.jsonl`, `auth.jsonl`, `verdict.jsonl` = frozen; `auth-v2.jsonl`, `verdict-v2.jsonl` = owner call 1),
driver log [`logs/batch.log`](logs/batch.log), pilots [`logs/pilot/`](logs/pilot/). Times: node clock MST; Hadoop log stamps UTC (+7 h).

## Verdict

| Arm | Runs | Frozen rule (`verdict.py`) | Owner call 1 (`verdict-v2.py`, corrected S1) |
|---|---|---|---|
| **K-SASL1** (SASL step-1 stall, no credential, DN 2 GiB) | KSASL1-1 … -6 (3 + 3 more after MIXED, DESIGN §5) | **MIXED: 5 PASS / 1 FAIL** (KSASL1-2: S1 False) | **PASS: 5 PASS / 0 FAIL / 1 INVALID** (KSASL1-2: S1 NA) |
| **K-PLAIN** (plain op-header stall, control) | KPLAIN-1 | **PASS 1/1** | PASS 1/1 |
| **Label consequence** | | **`NOT CONFIRMED (mixed K-SASL1): 5/6`** | **`CONFIRMED: unauthenticated client under Kerberos (SASL data-transfer protection)`** |

**Strict reading (frozen rule).** In 5 of 6 runs a peer with **no principal, no ticket, no block token, no Hadoop class and no
NameNode call** OOMed a Kerberos-secured DataNode (`hadoop.security.authentication=kerberos`, block tokens on,
`dfs.data.transfer.protection=authentication`) from inside **SASL handshake step 1**, k = 15 each time, and every S2
"unauthenticated" and S3 "holder" criterion held in all 6 runs. KSASL1-2 FAILed criterion S1 only: its first attacker OOM
(connection 15, the predicted k) was logged by the JVM **with no stack trace**, so the frozen check "the first attacker OOM's
stack is the SASL step-1 parse" read an empty stack as "another stack" (False). By §6 the arm is MIXED, so the strict label
consequence is **not confirmed, 5/6**.

**Owner call 1 (lenient).** That False is an analysis defect found after the reading (§"Owner calls"): an OOM logged without
frames says nothing about the code path, which the design's own rule ("a criterion that cannot be read is NA") meant to cover.
The corrected scripts (`authcheck-v2.py`, `verdict-v2.py`, run beside the frozen ones; the frozen outputs are kept) read S1
from the first attacker OOM that has a stack and make S1 NA if none has one. KSASL1-2 is then INVALID (rerun), and the
three extra runs give 5 counted PASS / 0 FAIL → **confirmed**. The paper reports both counts.

## Environment (recorded per run)

`pc26` (`pc26.cloudlab.umass.edu`, Ubuntu 22.04, kernel 5.15.0-203, 40 cores, 251 GiB), OpenJDK `1.8.0_514`, Hadoop 3.4.2
(`/mydata/jingsong-s4/hadoop-base/hadoop-dist/target/hadoop-3.4.2`). MiniKdc realm `EXAMPLE.COM`, **one KDC** for pilots and
all counted runs (pid 64389, `localhost:36285`, started 22:00:14 MST, stopped 23:05:31). Per run (`getconf.txt`): 
`hadoop.security.authentication=kerberos`, `hadoop.security.authorization=true`, `hadoop.rpc.protection=authentication`,
`dfs.block.access.token.enable=true`, `dfs.data.transfer.protection=authentication`, `dfs.encrypt.data.transfer=false`,
`dfs.http.policy=HTTPS_ONLY`, `dfs.datanode.address=0.0.0.0:9866`, `dfs.datanode.max.transfer.threads=4096`,
`dfs.datanode.socket.write.timeout=480000`, `dfs.client.socket-timeout=60000` (all transfer capacity settings shipped). DN
`MaxHeapSize` 2,147,483,648 B, `+UseParallelGC`, in a transient scope with `memory.swap.max = 0`, `ulimit -n` 16,384; DN log
`Login successful for user dn/pc26.cloudlab.umass.edu@EXAMPLE.COM using keytab file all.keytab` in every run; NN audit per run:
`Auth successful` for `dn/…` ×1, `nn/…` ×5 (admin steps), `victim@EXAMPLE.COM` ×1, nothing else, 0 `Auth failed`. Probe:
`login victim@EXAMPLE.COM (auth:KERBEROS) security=true kerberos=true`. **Attacker** (`att-environ.txt`, `att-cmdline.txt`,
`atk-classes.txt`, every run): environ = `PATH=/usr/bin:/bin` only; `java -Xmx1g -Xss512k -cp …/harness/atk HeaderStall …`,
the directory holding only `HeaderStall.class` and `HeaderStall$Conn.class` (sha256 `13747a1f…`, `34321772…`); no `--bpid`.
Fresh run folder and format per run (`FRESH=1`). No kernel or cgroup OOM kill in any run.

## Per-run results

k = attacker connection whose xceiver threw first (all 6: the one still filling; 14 held before it). "OOM after start" =
DN-log time of that OOM − attacker start. Probe = OK / calls by phase (base = 30 s before the attack; A = fill; P = squeeze
300 s; R = after the attacker closed). Auth evidence common to every K-SASL1 run: preamble `DE AD BE EF FF FF FF FF 07 12 80 C0
FF FF 07`, **0 bytes from the DataNode on any attacker connection before the OOM**, **0** `Block token verification failed`,
**0** SASL-refusal lines on attacker ports, **0** held attacker connections closed before the OOM, **0**
`SocketTimeoutException` / "Likely the client has stopped reading" lines (connections held untrickled 124–247 s, until the
DataNode exited; > 60 s read timeout).

| Run | Window (MST) | Attack (phase A) | DataNode endpoint | k / OOM after start | Holder (dump; jstack at `phaseA_end`) | Victim probe base / A / P / R | Frozen | v2 |
|---|---|---|---|---|---|---|---|---|
| **KPLAIN-1** | 22:09:54–22:13:15 | stage-2 preamble `00 1C 51 …`, 32 connections, continue on close; each wrote ≈ 2 MiB of socket buffer before the reset (38.8 MB in all) | **none**: 32/32 `Failed to read expected SASL data transfer protection handshake from client at /198.22.255.36:<attacker port>` (`InvalidMagicNumberException: Received 1c51ff instead of deadbeef`), each **≤ 0.066 s** after the earliest possible connect; 32/32 closed by the server; no OOM; DN alive | — | histogram at `phaseA_end`: live `byte[]` **10,198,448 B**; max live after full GC 24.2 MiB | 15/15 / 4/4 / 30/30 (hold) / 32/32 | **PASS** (N1–N5) | PASS |
| **KSASL1-1** | 22:13:15–22:20:33 | 15 opened, 1,952,448,737 B; then 150 × 1 MiB in P | **O2**: `Java heap space` at `CodedInputStream.java:2945` ← `readSaslMessage(:212)` ← `readSaslMessageWithHandshakeSecret(:287)` ← `doSaslHandshake(:379)` ← `getSaslStreams(:309)` ← `receive(:136)` ← `DataXceiver.run(:236)`; then `GC overhead limit exceeded` in the block-pool actor → "Unexpected exception in block pool" / "Ending block pool service" (05:16:30) → **"Exiting Datanode"** (05:16:33, +124 s), process gone | **15** / 10.25 s | 474,483 `byte[4096]` in 15 backing arrays (≥ 412,877 needed); 15 threads in `doSaslHandshake` chunk loop | 15/15 / 5/5 / 54/144 / 0/30 | **PASS** | PASS |
| **KSASL1-2** | 22:21:51–22:29:11 | 15 opened, 1,951,400,161 B | **O2**: at 05:23:07,255, in one millisecond: (i) the **victim probe's own xceiver** (port 41542) `Java heap space` inside **its legitimate SASL handshake step 2** (`CodedInputStream.<init>` ← `readSaslMessage(:212)` ← `readSaslMessageAndNegotiationCipherOptions(:250)` ← `doSaslHandshake(:399)`); (ii) the DN's "Command processor encountered fatal exception and exit" (`GC overhead limit exceeded`); (iii) attacker connection 15 `Java heap space` **logged with no stack trace**. Block pool removed → "Exiting Datanode" (05:23:09, +2 s) | **15** / 11.98 s | 474,481 / 15; 14 threads in the step-1 chunk loop (connection 15 had already thrown) | 15/15 / 3/5 / 0/143 / 0/30 | **FAIL** (S1 only: empty stack) | **INVALID** (S1 NA) |
| **KSASL1-3** | 22:30:29–22:37:48 | 15, 1,952,448,737 B | **O2**: first attacker OOM as KSASL1-1; then OOMs in a victim `READ_BLOCK` xceiver, IPC handlers (9867), the "SSL Certificates Store Monitor", the block-pool heartbeat thread → "Exiting Datanode" (05:35:14, +211 s) | **15** / 10.47 s | 474,484 / 15; 15 | 15/15 / 5/5 / 97/141 / 0/30 | **PASS** | PASS |
| **KSASL1-4** | 22:39:21–22:46:42 | 15, 1,951,400,161 B | **O2**: first attacker OOM `GC overhead limit exceeded` at `:2945` with the same SASL step-1 stack; later a victim `WRITE_BLOCK` xceiver, IPC handlers, heartbeat thread → "Exiting Datanode" (05:42:46, +128 s) | **15** / 12.97 s | 474,480 / 15; 15 | 15/15 / 5/5 / 56/145 / 0/30 | **PASS** | PASS |
| **KSASL1-5** | 22:47:56–22:55:15 | 15, 1,951,400,161 B | **O2**: as KSASL1-1; then seven non-attacker (victim) xceivers (3 in the SASL handshake, 1 `READ_BLOCK`, 3 `WRITE_BLOCK`), IPC handlers, `JvmPauseMonitor`, "Unexpected exception in block pool" (05:51:21) → "Exiting Datanode" (05:53:18, +247 s) | **15** / 11.50 s | 474,486 / 15; 15 | 15/15 / 4/5 / 56/100 / 0/30 | **PASS** | PASS |
| **KSASL1-6** | 22:56:33–23:03:54 | 15, 1,952,448,737 B | **O2**: as KSASL1-1 (in the same instant, just before it in the log, a non-attacker xceiver — the victim's, port 43902 — threw `Java heap space` inside its own SASL parse); then a victim `READ_BLOCK` xceiver, a `PacketResponder`, `JvmPauseMonitor` → "Ending block pool service" (05:59:55) → "Exiting Datanode" (05:59:59, +130 s) | **15** / 11.98 s | 474,486 / 15; 15 | 15/15 / 4/5 / 57/145 / 0/30 | **PASS** | PASS |

Heap dumps (kept on `pc26`, `runs/<run>/java_pid*.hprof`, ≈ 1.99 GB each; sha256 prefixes in each `dump-analysis.txt`). Max live
heap after full GC 1878.0 MiB in all six (stage 2 T-2G: ≈ the same budget). STW fraction over A 0.46–0.57 (`stw.jsonl`).
Probe failures were `could only be written to 0 of the 1 minReplication nodes. There are 1 datanode(s) running and 1 node(s)
are excluded` (as stage 2); after the DataNode exited every call failed (R 0/30 in all six). The NameNode still listed the
DataNode live at the end of each run (`nnlive.log`; its 630 s expiry was not reached).

## Predictions (DESIGN.md §4) vs readings

| Prediction | Reading | |
|---|---|---|
| first attacker OOM at `:2945` ← … ← `doSaslHandshake(:379)` ← `getSaslStreams(:309)` ← `receive(:136)` ← `DataXceiver.run(:236)`, no `Receiver` | 5/6 exactly (1 `GC overhead limit exceeded`, 4 `Java heap space`); KSASL1-2 logged without frames | hit (5/6; 1 unreadable) |
| k = 15 (13–16) | 15 in all six | hit |
| phase-A ≈ 1.95 GB; OOM ≤ 20 s after start | 1.951–1.952 GB; 10.3–13.0 s | hit |
| 0 server bytes, 0 token/SASL refusals, 0 held closes before the OOM, 0 read timeouts | 0 in all six | hit |
| endpoint O1 or O2; DN process up (either possible) | **O2 6/6, and the DataNode process exited 6/6** (block pool lost; +2 to +247 s after k) | O2 hit; stronger than ENC-1 (pc91: DN up) and stage 2 T-2G (exit 1/3) |
| dump ≈ 0.46–0.49 M `byte[4096]` in k arrays; jstack ≈ k − 1 threads in step 1 | 474,480–474,486 in 15; jstack 15 (14 in KSASL1-2) | hit |
| probe baseline ≥ 14/15; degraded after the endpoint in ≥ 1 of 3 | 15/15 ×6; degraded 6/6 (P 0–69 % OK, R 0 %) | hit |
| K-PLAIN: 32/32 closed, 32 refusals < 0.1 s, no OOM, `byte[]` < 128 MiB, probe 100 % | 32/32; ≤ 0.066 s; none; 10.2 MB; 81/81 | hit |
| no kernel/cgroup OOM kill | none | hit |

## Owner calls

1. **KSASL1-2's S1 (strict FAIL vs lenient INVALID).** Defect in the frozen `authcheck.py`/`verdict.py`, found after reading
   KSASL1-2: the first attacker OOM (connection 15) was printed as a bare `java.lang.OutOfMemoryError: Java heap space` line with
   no frames — in the same millisecond the victim's xceiver and the DataNode's command processor also threw, and HotSpot gives
   later OOMs no backtrace once its few preallocated ones are used (in B32-sec ENC-1 too, 10 of 11 attacker OOMs carry no stack).
   The frozen S1 turned "no frames" into False instead of NA. **Not fixed in place**: `verdict.jsonl` (frozen) keeps FAIL;
   `authcheck-v2.py` + `verdict-v2.py` (S1 from the first attacker OOM that has frames, NA if none) ran beside it
   (`verdict-v2.jsonl`), tested beforehand on 22 fixtures (`tests/run-tests-v2.sh`, all as expected, incl. an all-stripped and
   a first-stripped fixture). The rest of KSASL1-2 matches the other runs (k = 15, the dump's 15 chunk lists, 14 jstack
   threads in step 1, all S2 criteria True). Strict: **MIXED 5/6 → not confirmed**; lenient: **PASS 5/5 counted (1 INVALID)
   → confirmed**. The three extra runs (KSASL1-4..6) were run under the frozen §5 MIXED rule, before the lenient scoring.
   **Owner ruling (2026-12-09): accepted.** Lenient: confirmed (5/5 counted); strict: not confirmed (5/6); both are reported.
2. **Instrument change before the freeze** (DESIGN §3.6, disclosed, not an owner call by itself): the stage-2 1 s DataNode JMX
   sampler was dropped because over HTTPS it pins ≈ 320 MiB of the 2 GiB heap (netty heap-arena chunks). With it, k would
   have been ≈ 12–13; the owner may want this noted for any HTTPS-era rerun of other DataNode cases.

## Deviations and notes

1. **Pilots before the freeze** (DESIGN §8, not counted): pilot 1 found the sampler effect above; `PILOT-SASL1` (512 MiB DN)
   already reached the predicted Kerberos step-1 stack (k = 3). Pilot 2 (`PILOT3-PLAIN`) checked the frozen `run.sh` and K-PLAIN
   scripts end to end.
2. **Extra runs:** KSASL1-4..6 (`harness/spec-k2.txt`, sha256 `9195aab2…40f2`, identical lines to `spec-k.txt` but the run
   names) were started at 22:39:21 because the frozen verdict of KSASL1-1..3 was MIXED (§5). Order otherwise as frozen
   (K-PLAIN first). No INVALID run under the frozen rule, no STOP.
3. **`summarize.py` `k`** is `null` for KSASL1-2 and -6 because the first OOM line in the log belongs to a victim xceiver (its
   `k_filling` is 15); `authcheck.py` attributes OOMs by attacker port and gives k = 15 for both.
4. **Held untrickled ≥ 300 s** (§4) could not be observed: every DataNode exited 124–247 s after k (2 s in KSASL1-2), taking the
   held connections with it; until then 0 read timeouts (> 60 s untrickled).
5. Kit: used as documented (`start-kdc.sh` via `batch.sh`, `start-hdfs.sh` with `RD`, `FRESH=1`, `NN_HEAP`, `DN_HEAP`, `NN_OPTS`,
   `DN_OPTS`, `NOFILE`, `DAEMON_WRAP`; `stop-all.sh` at the end); **no kit script modified**. Notes for later kit users are in the
   stage-3b section of `B32.md` (HTTPS JMX polling).

## Cleanup (2026-12-08 23:05 MST)

`stop-all.sh`: `DataNode not running`, `NameNode not running` (each `run.sh` had stopped its daemons by PID; every `run.log` ends
`done; leftover: 0`), `KDC pid 64389 stopped`, `nothing of the kit left … listening on 8020/9866/9867/9865/9871: 0`. Independent
check at 23:05:31: `pgrep -u jason92 java` → 0 processes; 0 listeners on 8020/9866/9867/9865/9871 and the KDC port 36285; 0
`HeaderStall`, `DnProbe`, `batch.sh`, `run.sh`, `jstat` or `jhat` processes; kit `pids/` empty; `driver.pid` removed by `batch.sh`.
Processes started by this arm (all ended): drivers 64376 (pilot 1), 80907 (pilot 2), 85561 (spec-k), 110630 (spec-k2); KDC
64389; per run the NN/DN, sampler, `jstat`, probe and attacker PIDs are in each `run.log`. The coordinator's
`/mydata/s4/NODE-LOCK` was left in place. Left on `pc26`: `/mydata/jingsong-oom/kerberos/B32/` (12 GB: harness copy, `pilot/`,
`runs/` with six ≈ 1.99 GB OOM dumps and one 0.44 GB + one 0.12 GB pilot dump, analysis JSONL, `batch.log`, test work dirs).

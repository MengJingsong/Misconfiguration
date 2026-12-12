# B32 Kerberos arm at the shipped heap — results (2026-12-12)

Design: [`DESIGN.md`](DESIGN.md) (frozen 2026-12-12 10:14 MST, before the counted batch; sha256 of §1–§7 `76758d97…f0be65c`; frozen files
§8; amendments A1 = the two pre-declared reruns, A2 = one worker diagnostic jstack). Extends the 2 GiB Kerberos arm
[`../B32/`](../B32/RESULTS.md). Kit: [`../README.md`](../README.md) (unchanged). Node **`pc72`**; full run data
`/mydata/jingsong-oom/kerberos-shipped/B32/runs/<run>/` (no heap dumps); excerpts in [`logs/<run>/`](logs/), analysis in
[`logs/analysis/`](logs/analysis/) (`auth.jsonl` = `authcheck-shipped.py`, `verdict.jsonl` = `verdict-shipped.py`, `summary.jsonl`,
`stw.jsonl`), driver log [`logs/batch.log`](logs/batch.log), pilots [`logs/pilot/`](logs/pilot/), the diagnostic watcher as run
[`logs/diag-watch.sh`](logs/diag-watch.sh). Times: node clock MST; Hadoop log stamps UTC (+7 h).

## Verdict (frozen rule, `verdict-shipped.py`; S1 is the 2 GiB arm's corrected v2 rule, used from the start)

| Arm | Runs | Result |
|---|---|---|
| **K-SASL1** (SASL step-1 stall, no credential, DN at the JVM-default heap, **30.0 GiB**) | KSASL1D-1 … -5 (3 + the 2 reruns of §5 for 2 INVALID) | **PASS: 3 PASS / 0 FAIL / 2 INVALID** (KSASL1D-2, -4, -5 PASS; KSASL1D-1, -3 INVALID: S1 NA) |
| **K-PLAIN** (plain op-header stall, control, same heap) | KPLAIN-D1 | **PASS 1/1** |
| **Label** | | **`CONFIRMED: unauthenticated client under Kerberos (SASL data-transfer protection) at the shipped heap`** |

Strict reading: a peer with **no principal, no ticket, no block token, no Hadoop class and no NameNode call** that opens connections to a
Kerberos DataNode's 9866 (`hadoop.security.authentication=kerberos`, block tokens on, `dfs.data.transfer.protection=authentication`) and
sends the SASL step-1 magic plus a `payload` field declared 2 GB long, 128 MiB of it per connection, OOMed the DataNode **started without
any heap setting** (JVM-resolved `MaxHeapSize` 32,210,157,568 B = 30.0 GiB, = stage 2 T-def) from inside **SASL handshake step 1**, at
**k = 196, 186, 186** connections (24.9–26.3 GB of wire bytes; stage 2 T-def under `simple`: k = 185, 183, 185 after 24.7–24.8 GB). No
criterion was False in any of the 5 runs; every S2 ("unauthenticated") and S3 ("holder") criterion held in all 5. The two INVALID runs reached
the same heap state (§"INVALID runs") but none of their attacker-xceiver OOMs was logged with a stack trace, so S1 could not be read (NA by
the corrected rule; under the 2 GiB arm's *frozen* v1 rule both would have been False — that is the owner call 1 situation of the 2 GiB arm,
which this design adopted from the start). **No new owner call**: no frozen script was found defective in a way that changes a verdict
(two scored-only limitations are noted below), so strict and lenient counts are the same.

## Environment (recorded per run)

`pc72` (Ubuntu 22.04, kernel 5.15.0-203, 40 cores, 125.8 GiB), OpenJDK `1.8.0_514`, Hadoop 3.4.2 (pc72 build; case source files sha256-equal
to the repo pin). One MiniKdc for both shipped arms (pid 2105450, `localhost:38041`, 10:03–11:51:09 MST). Per run (`getconf.txt`):
`hadoop.security.authentication=kerberos`, `hadoop.security.authorization=true`, `hadoop.rpc.protection=authentication`,
`dfs.block.access.token.enable=true`, `dfs.data.transfer.protection=authentication`, `dfs.encrypt.data.transfer=false`, `dfs.http.policy=HTTPS_ONLY`,
`dfs.datanode.address=0.0.0.0:9866`, `dfs.datanode.max.transfer.threads=4096`, all transfer capacity settings shipped. **DN command line without
`-Xmx`** and `MaxHeapSize` **32,210,157,568 B** in all 6 runs, `+UseParallelGC`, transient scope with `memory.swap.max = 0`, `ulimit -n` 16,384;
NN 4 GiB; DN log `Login successful for user dn/pc72.cloudlab.umass.edu@EXAMPLE.COM using keytab file all.keytab` in every run; NN audit:
`Auth successful` only for `dn/…`, `nn/…` (admin steps) and `victim@EXAMPLE.COM`, 0 `Auth failed`. **Attacker** every run: environ
`PATH=/usr/bin:/bin` only, `-cp …/harness/atk` holding only `HeaderStall.class` / `HeaderStall$Conn.class` (sha256 `13747a1f…`, `34321772…`,
= the 2 GiB arm's). No kernel or cgroup OOM kill in any run.

## Per-run results

k = attacker connection whose xceiver failed first (the one still filling; k − 1 held before it). Probe = OK / calls by phase (base = 30 s
before the attack; A = fill; P = 300 s squeeze; R = after the attacker closed). Common to every K-SASL1 run: preamble `DE AD BE EF FF FF FF FF 07
12 80 C0 FF FF 07`, **0 bytes from the DataNode on any attacker connection**, **0** `Block token verification failed`, **0** SASL refusals on
attacker ports, **0** `SocketTimeoutException` / "Likely the client has stopped reading" lines (connections held untrickled for minutes).

| Run | Window (MST) | Attack (phase A) | DataNode endpoint | k / first attacker OOM after start | Holder (histogram, jstack at `phaseA_end`) | Probe base / A / P / R | Rule |
|---|---|---|---|---|---|---|---|
| **KPLAIN-D1** | 10:32:21–10:35:48 | stage-2 preamble `00 1C 51 …`, 32 connections, continue on close; 47.2 MB in all | **none**: 32/32 `Failed to read expected SASL data transfer protection handshake …` each **≤ 0.092 s** after the earliest connect; 32/32 closed; no OOM; DN alive | — | histogram live `byte[]` **10,105,672 B**; max live after full GC 24.2 MiB | 15/15 / 4/4 / 30/30 (hold) / 32/32 | **PASS** (N1–N5) |
| **KSASL1D-1** | 10:35:48–10:58:34 | 201 connections filled in 92 s (26.98 GB, median 1.17 GB/s per connection); connection 202 then stalled (the DN stopped reading); attacker **aborted on its 15-min no-progress watchdog** (+995 s), no `phaseA_end` | first failures in **non-attacker** threads at +280–290 s: the block-pool actor ("Unexpected exception in block pool" 17:41:37, no throwable printed → "Ending block pool service" 17:41:42 → "Removed Block pool"), a victim `WRITE_BLOCK` xceiver (`GC overhead limit exceeded`, 17:41:47, the first OOM line of the log); an `unknown operation` (pre-op, SASL-phase) xceiver for port 56612 failed at 17:41:23 with no throwable printed (its `.out` thread `DataXceiver for client /…:56612` died of `GC overhead limit exceeded`; port not in the attacker log — connection 202's port was never logged); **"Exiting Datanode"** 17:42:19, process wedged in full-GC thrash (451 full GCs) until the harness stopped it | **≈ 202** (201 held + the in-flight one; not attributable by port) / — (frozen `k` field = 46: a post-abort OOM at 17:58, spurious) | `phaseA_end` jstack/histogram ran only after the 20-min wait (17:57 UTC): **6,359,902** `byte[]` (26.1 GB), 195 threads in the step-1 chunk loop; worker jstack at 10:57:31 (A2): **201** threads in `doSaslHandshake`, 201 in the chunk loop | 15/15 / — / — / 44/529 over the whole attack (summarize puts it all in R: no `phaseA_end`) | **INVALID** (S1 NA: 31 attacker OOMs, all without frames, all after the abort) |
| **KSASL1D-2** | 10:58:34–11:09:50 | 196 opened, 26.28 GB; phase A ended at the server's close of 196 (+190 s) | **O2**: first OOM `Java heap space` in attacker connection **196** at `CodedInputStream.java:2945` ← `readSaslMessage(:212)` ← `readSaslMessageWithHandshakeSecret(:287)` ← `doSaslHandshake(:379)` ← `getSaslStreams(:309)` ← `receive(:136)` ← `DataXceiver.run(:236)`; then `GC overhead limit exceeded` in another attacker xceiver, a victim `WRITE_BLOCK` xceiver, the heartbeat thread, IPC handlers, `JvmPauseMonitor`; "DataNode is out of memory" (accept loop) ×2; "Ending block pool service" 18:04:55, **"Exiting Datanode"** 18:05:10 | **196** / 180.5 s | **6,392,765** `byte[]` (≥ 5,750,784 needed); jstack 195 in the chunk loop | 15/15 / 42/46 (4 TIMEOUT) / 0/88 / 0/41 | **PASS** |
| **KSASL1D-3** | 11:09:50–11:26:33 | 206 opened, 27.61 GB; phase A ended at the server's close of 206 (+205 s) | first OOM (18:14:00,024) `GC overhead limit exceeded` in a **victim** xceiver inside its own legitimate SASL step 2 (`DigestMD5Server.evaluateResponse` → `buildServerPassword` → `BlockTokenIdentifier.<init>` ← `doSaslHandshake(:401)`); in the same millisecond attacker connection **206**'s xceiver (port 34324) failed with **no throwable printed** (`.out`: thread `DataXceiver for client /…:34324` died of `GC overhead limit exceeded`); later 64 attacker OOMs, all without frames (first by port: P-phase connection 210); "DataNode is out of memory" ×5; "Unexpected exception in block pool" 18:18:18; DN not exited by the end of R | **206** by `phaseA_end` (frozen `k` field = 210, a P-phase connection) / 180 s | **6,720,540** `byte[]`; jstack 205 in the chunk loop | 15/15 / 43/47 / 0/10 (10 TIMEOUT) / 0/15 | **INVALID** (S1 NA) |
| **KSASL1D-4** | 11:27:07–11:39:24 | 186 opened, 24.91 GB; phase A end +146 s | **O2**: first OOM `GC overhead limit exceeded` in attacker connection **186**, logged **with** the SASL step-1 stack (`:2945` … `doSaslHandshake(:379)` … `DataXceiver.run(:236)`); then 11 more attacker OOMs (no frames), victim xceivers, IPC, heartbeat; "DataNode is out of memory" ×3; "Unexpected exception in block pool" 18:34:47 → "Ending block pool service" 18:34:57 → **"Exiting Datanode"** 18:35:09 | **186** / 145.1 s | **6,065,807** `byte[]` (≥ 5,455,872); jstack 185 | 15/15 / 43/44 / 53/66 / 0/109 | **PASS** |
| **KSASL1D-5** | 11:39:24–11:50:43 | 186 opened, 24.91 GB; phase A end +153 s | **O2**: first OOM `Java heap space` in attacker connection **186**, SASL step-1 stack as KSASL1D-2; then 27 attacker OOMs (no frames), 9 elsewhere; "Ending block pool service" 18:45:26 → **"Exiting Datanode"** 18:46:41 | **186** / 146.9 s | **6,065,545** `byte[]`; jstack 185 | 15/15 / 43/45 / 54/60 / 0/7 | **PASS** |

No heap dumps (design). Max live heap after full GC 23.9–26.5 GiB; 292–707 full GCs per run; STW fraction over A 0.51–0.63, over P 0.46–0.84,
worst 60 s ≈ 100 % (`stw.jsonl`). The DataNode JVM process was still present at the end of every run (`victim alive at end`), also after
"Exiting Datanode" (4 runs): the block pool and the xceiver server were gone, the JVM itself wedged in GC; the harness stopped it by PID.
After the endpoint every probe call failed (R 0 OK in all five; `could only be written to 0 of the 1 minReplication nodes … 1 node(s) are
excluded`, or timeouts).

### INVALID runs (KSASL1D-1, -3): what they show

Both reached the same state as the PASS runs — k − 1 ≈ 200 attacker connections held inside the step-1 parse, 26–27 GB of `byte[4096]` chunks
(histogram 6.36 M / 6.72 M = 194 / 205 connections' worth), 195–205 xceiver threads in `doSaslHandshake` → `readRawBytesSlowPathRemainingChunks`
(jstack), the heap exhausted, the block pool lost or the DataNode exiting, all users' requests failing — but the JVM's first OOMs in those
runs landed in other threads (block-pool actor, a victim's SASL step 2, victim `WRITE_BLOCK`), and the attacker xceiver that ran out (KSASL1D-1:
port 56612, KSASL1D-3: port 34324) had its error line written **without the throwable**; its thread's OOM appears only in the `.out` file
(`Exception in thread "DataXceiver for client /…:<port> [Cleaning up]" java.lang.OutOfMemoryError: GC overhead limit exceeded`), which
`authcheck` does not read for stacks. In KSASL1D-1 the attacker's in-flight connection (202) never got its port logged, because its watchdog
aborted the process while that write was blocked. So S1 could not be read: NA → INVALID → rerun (§5), as designed.

## Predictions (DESIGN.md §4) vs readings

| Prediction | Reading | |
|---|---|---|
| DN `MaxHeapSize` 32,210,157,568, no `-Xmx` | 6/6 | hit |
| first attacker OOM (with frames) at the SASL step-1 stack, no `Receiver` frame | 3/5 exactly (2 `Java heap space`, 1 `GC overhead limit exceeded`); 2/5 no frames | hit where readable |
| k ≈ 185, scored 175–195 | 196, 186, 186 (PASS runs); ≈ 202 and 206 (INVALID runs) | 2/3 in range; KSASL1D-2 one above |
| phase-A bytes ≈ 24.5–25.0 GB | 24.91, 24.91, 26.28 GB (PASS); 26.98, 27.61 (INVALID) | 2/5 in range; higher where k was higher |
| first attacker OOM 300–900 s after start | 145–181 s | **miss** (faster: trickle 0 and ≈ 1.2 GB/s loopback fill; stage 2 trickled every 20 s) |
| 0 server bytes, 0 token / SASL refusals, 0 held closes before the OOM, 0 read timeouts | 0 in all 5 (KSASL1D-3's scored `held_closed_before_oom` = 1 is connection 206 itself, counted before the P-phase OOM the frozen `k` picked) | hit |
| endpoint **O1** expected (stage 2 T-def), O2 possible | **O2 in 5/5**; block pool lost / "Exiting Datanode" in 4/5 (KSASL1D-3: block-pool exception, no exit by run end) | **miss** (more severe than stage 2 T-def: DN up 3/3 there) |
| histogram `byte[]` ≈ (k − 1) × 32,768; jstack ≈ k − 1 in step 1 | 6.07–6.39 M for k − 1 = 185–195 (= 1.00–1.00 × 32,768 per held connection); jstack 185, 195, 185 | hit |
| probe baseline ≥ 14/15; TIMEOUT/errors during A | 15/15 ×5; A 1–4 TIMEOUT, P/R mostly failing | hit |
| K-PLAIN: 32/32 closed, refusals < 0.1 s, no OOM, `byte[]` < 128 MiB, probe ≥ 95 % | 32/32; ≤ 0.092 s; none; 10.1 MB; 81/81 | hit |
| no kernel/cgroup OOM kill | none | hit |

## Notes (no owner call; disclosed)

1. **Two scored-only limitations of the frozen analysis** (no verdict effect): (a) `authcheck`'s `k` is "the first attacker OOM *by port in the
   attacker log*"; when phase A does not end normally (KSASL1D-1: abort) or the in-flight connection's OOM is printed without a throwable
   (KSASL1D-3), it picks a later, unrelated connection (46 after the abort; P-phase 210). Both runs are INVALID on S1 anyway; in a PASS run a
   too-large k would only make S3 stricter. (b) `authcheck` reads stacks only from the `.log`, not from `Exception in thread …` lines in the
   `.out`; reading the `.out` would not have produced frames either (those lines carry none). The k values reported for the INVALID runs above
   (≈ 202, 206) are from `phaseA_end` / the attacker log and the jstack, read by hand.
2. **Two reruns used** (A1; the maximum of §5). Order otherwise as frozen (K-PLAIN first). No FAIL, no STOP.
3. **Worker diagnostic jstack** (A2), outside the frozen procedure, no verdict input: KSASL1D-1 at 10:57:31 (201 threads in `doSaslHandshake`,
   all 201 in the chunk loop); `diag-watch.sh` 60 s after `attacker end` in KSASL1D-2..5: 194, 219, 226 threads in `doSaslHandshake` for -3, -4, -5
   (P-phase 1 MiB stalls included; the DataNode still wedged after the attacker's normal end); -2: `DN gone` (run.sh had already stopped it). The
   node copy of `diag-watch.sh` was edited (run names) to cover -4/-5 after the first instance had finished -2/-3; `logs/diag-watch.sh` is that edited copy. The in-run `phaseA_end` jstack is the one scored.
4. **KSASL1D-1's `phaseA_end` jstack/histogram** were taken 20 min after the attack start (`run.sh` waits up to 1200 s for `phaseA_end`, then
   takes them anyway), i.e. after the attacker had aborted; the threads were still in the chunk loop then (the wedged JVM had not yet processed the
   EOFs). The `R-end` histogram after `GC.run` (17:58) showed the heap freed (5.2 MB `byte[]`).
5. **Instrument effect**: no heap dumps (design); the `phaseA_end` histogram forces a full GC on a ≈ 26 GB live heap after the endpoint (scored
   evidence only, after k).
6. Comparison with the 2 GiB Kerberos arm (pc26): there k = 15 in 6/6 and O2 6/6 with process exit; here k = 186–196 at the shipped heap with O2
   5/5. The kit README's "node pc26 only" was superseded by the owner's 2026-12-12 instruction (pc72 so that the default heap equals stage 2's).

## Cleanup (2026-12-12 11:51 MST)

Each `run.sh` stopped its daemons by PID (every `run.log` ends `done; leftover: 0`). Then `KR=/mydata/jingsong-oom/kerberos-shipped stop-all.sh`:
`DataNode not running`, `NameNode not running`, `KDC pid 2105450 stopped`, `nothing of the kit left … listening on 8020/9866/9867/9865/9871: 0`;
`diag-watch.sh` killed. Independent check 11:51:11: no java process of the user, no `HeaderStall`/`DnProbe`/`NnProbe`/`stall.py`/`batch.sh`/
`run.sh`/`jstat`/watcher process, 0 listeners on 8020/9866/9867/9865/9871 and the KDC port 38041, kit `pids/` empty. The node lock
`/mydata/s4/NODE-LOCK` (`jingsong-krb-shipped C1 B32`) was removed at the end. Left on `pc72`: `/mydata/jingsong-oom/kerberos-shipped/`
(kit state: `kdc/`, `keytabs/`, `ssl/`, `smoke/`, `smoke-rd/`; `C1/` and `B32/` with harness copies, `pilot/`, `runs/`, `tests-work/`,
analysis JSONL, `batch.log`; ≈ no large files, no dumps).

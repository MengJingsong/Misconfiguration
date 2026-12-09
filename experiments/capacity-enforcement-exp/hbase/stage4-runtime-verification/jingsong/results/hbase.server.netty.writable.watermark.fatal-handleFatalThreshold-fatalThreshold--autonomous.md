# hbase.server.netty.writable.watermark.fatal-handleFatalThreshold-fatalThreshold--autonomous — stage-4 results  <!-- file: results/hbase.server.netty.writable.watermark.fatal-handleFatalThreshold-fatalThreshold--autonomous.md -->

> **Case:** [`hbase.server.netty.writable.watermark.fatal-handleFatalThreshold-fatalThreshold--autonomous`](../../../stage3-ai-deep-read/jingsong/cases/hbase.server.netty.writable.watermark.fatal-handleFatalThreshold-fatalThreshold--autonomous.md)
>
> **Status:** verdict filed (unit and cluster, run 1 + self-check, 2026-12-08)
>
> **Outcome class:** true positive — estimate `positive`, both tiers Confirmed — caps: per-connection pending outbound bytes peaked at the first multiple of R at or above F (unit 16R/64R at 1/4 MiB; cluster 32R/128R at 32/128 MiB), the close fired (WARN + counter) and the held responses were released, while F = 0, F ≤ high and F = 512 MiB held everything ([definition](../../../../stage4-runtime-verification/README.md#outcome-class))
>
> **Agent:** autonomous. "§9a" below means B2f/B2g (unit) and B3f/B3g (cluster); "§9b–§9e" means B2a–B2e / B3a–B3e; the
> feedback section is the case file's section D. Protocol: [`../../../../stage4-runtime-verification/README.md`](../../../../stage4-runtime-verification/README.md).

Stage-4 session: Claude (fresh worker for queue order 49, coordinator = the Jingsong session on pc63), 2026-12-08. Node
`pc75` (Ubuntu 22.04.2, kernel 5.15.0-203-generic, OpenJDK 1.8.0_514, Maven 3.6.3). Repository `HEAD` `30de2bb38`.
As-filed sha256 `f17cb5f1b2296051805f0aaf92f9741a0c9f043345785cbba1fdfe20fc560d04`; frozen (A1–A10) sha256
`a59996a27f0a266b9b1f7de826c4c2dacd335cb7c15afd9676cdc02426895a11`. Full raw logs:
`pc75:/mydata/jingsong-s4-hbase/hbase.server.netty.writable.watermark.fatal-handleFatalThreshold-fatalThreshold-run1/`.
Raw excerpts: [`hbase.server.netty.writable.watermark.fatal-handleFatalThreshold-fatalThreshold--autonomous/run1/`](hbase.server.netty.writable.watermark.fatal-handleFatalThreshold-fatalThreshold--autonomous/run1/). Harness: [`../harness/hbase.server.netty.writable.watermark.fatal-handleFatalThreshold-fatalThreshold--autonomous/`](../harness/hbase.server.netty.writable.watermark.fatal-handleFatalThreshold-fatalThreshold--autonomous/).

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | As filed: repository `HEAD` `30de2bb38`, sha256 `f17cb5f1b2296051805f0aaf92f9741a0c9f043345785cbba1fdfe20fc560d04`. After the audit's amendments A1–A10 (2026-12-08): **sha256 `a59996a27f0a266b9b1f7de826c4c2dacd335cb7c15afd9676cdc02426895a11`**, frozen 2026-12-08 20:50:36 EST (18:50:36 MST on the node, epoch 1796781036), before any run-1 reading. Frozen copy: [`run1/case-amended.FROZEN.md`](hbase.server.netty.writable.watermark.fatal-handleFatalThreshold-fatalThreshold--autonomous/run1/case-amended.FROZEN.md). |
| **Harness** | [`../harness/hbase.server.netty.writable.watermark.fatal-handleFatalThreshold-fatalThreshold--autonomous/`](../harness/hbase.server.netty.writable.watermark.fatal-handleFatalThreshold-fatalThreshold--autonomous/): `TestNettyFatalThresholdCap.java` (unit probe), `unit-run.sh`, `cluster-run.sh`, `SlowReaderGets.java` (B3c client, as filed), `jmxpoll.py`, `analyze_unit.py`, `analyze_cluster.py`, `known-answer.py` + `known-answer/`, `amend.py` (builds the amended case file). Not committed by this session (the coordinator files them). |
| **Tiers and values** | Unit (B2): six arms `off` (F = 0), `f1m` (1 MiB), `f4m` (4 MiB), `ignored` (1 MiB with high 2 MiB → reset to 0), `valid-bp` (1 MiB with high 512 KiB), `online` (0 → 1 MiB live), N = 128 responses of R = 65,646 B (operand bytes). Cluster (B3): F ∈ {0, 32 MiB, 128 MiB, 512 MiB} applied online on one pseudo-distributed RegionServer, K = 256 in-flight 1 MiB Gets, client SIGSTOPped for 60 s; plus a discarded warm-up arm. |
| **Audit bottom line** | **Ready after amendments** (A1–A10), 2026-12-08. |

### 1.1 Design audit

| Group | Check | Rating | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes | Met | A2/B1: pending outbound bytes of one RPC channel (`ChannelOutboundBuffer.totalPendingWriteBytes()`), backed by response buffers (pooled direct or heap). |
| A. Core question | knob varied, ≥ 3 values incl. default | Met | B2b six arms incl. default 0; B3b four values incl. 0. |
| A. Core question | real resource measured, not only the counter (gap named) | Partly → Met after A6/A7 | B2d measures only the operand and names the gap; A6 adds `done()` of every held response (release). B3d's `ByteBuffAllocatorUsedBufferCount` cannot show release (monotone; A7a); A7 replaces it with a live histogram (held `NettyServerCall` count, `[B` Δ). |
| A. Core question | usage driven to the limit and past it | Met (unit after A2/A3) | B2c N·R ≈ 8.4 MB > 4 MiB; but FifoRpcScheduler's default queue (10) would reject 118 of 128 calls (A2), and back-pressure could stop reads before F (A3). B3: K·R ≈ 256 MiB > 128 MiB. |
| B. Logic | each step says what it establishes | Met | B2e/B3e with B2h/B3h. |
| B. Logic | prediction stated in numbers or a clear relation | Partly → Met | B2f had R = 65,550 without Netty's 96 B entry overhead and "samples from 16 on are 0" (no write follows a close, CallRunner skips queued calls); B3f had counter Δ = 1 and pool count ≈ 0 (both wrong from source). A6b/A8/A9 give exact bands with allowances. |
| B. Logic | every plausible outcome has a conclusions row | Met | B2g/B3g rows incl. overshoot, flat control, ignored capped, close without release; A6c/A9 add the invalid-arm and Partial mapping. |
| B. Logic | confirmation needs ceiling-follows-knob and direct disallow evidence | Met | Peak in [F, F+R) at two F values per tier, plus the close WARN line and counter. |
| B. Logic | alternative explanations and their controls | Partly → Met | B2h "distinct names keep counters separate" is false (A5, shared `IPC` source); fixed with deltas. Positive controls `off`/F = 0 and the above-workload F = 512 MiB present. |
| C. Specific | a human can follow it from the intro and §9a | Met | B1 + B2f/B3f. |
| C. Specific | an AI can run B2a–B2e / B3a–B3e without re-deriving | Partly → Met | B2d's sampling with `.get()` inside `doRespond` deadlocks on the call's monitor (A4); B3a's build and `start-hbase.sh` do not fit the nodes (A1). |
| C. Specific | knob, values, workload, commands, observables, sampling, stop exact | Met after A7–A10 | JMX sampling 1 s (gauges refresh ~10 s), readings at STOP + 45 s, warm-up arm, `/conf` check for F = 0. |
| D. Runnable | harness and environment prerequisites exist or are listed | Met | Node pc75 build present; probe and client written in step 1. |
| D. Runnable | workload arithmetic reaches the limit | Met | Unit 128 × 65,646 B; cluster 256 × ~1 MiB, RS heap 2 GiB, direct 1 GiB, node 125 GiB. |
| D. Runnable | load-bearing citations spot-checked | Met | `NettyRpcServer.java:212-262` (fatal read, line-254 reset, line-262 store), `NettyRpcServerChannelWritabilityHandler.java:64-74,88-106` (check, close, release), `NettyUnsafeUtils.java:44-60`, `NettyRpcServerResponseEncoder.java:44-55`, `ByteBuffAllocator.java:306-399`, `CallRunner.java:91-96`, `FifoRpcScheduler.java:47-51,97-103`, `MetricsHBaseServerSourceFactory.java:48-55` — all match the pinned 2.6.7 copy. |

| # | Recommendation | Applied? | Why |
|---|---|---|---|
| 1 | Use the node's per-case source copy and built distribution; no `mvn install`; daemons via `hbase-daemon.sh` | A1, 2026-12-08 | environment rules; ssh to localhost fails |
| 2 | Raise the unit call-queue length to 1000 | A2 | default 10 rejects most calls |
| 3 | Gate the handler's writes until all requests of a phase are dispatched | A3 | back-pressure race in `valid-bp`/`ignored` |
| 4 | Take the BufferChain in the handler thread; count `done()` | A4 | B2d's blocking sample deadlocks (found in the instrument check, before any reading) |
| 5 | Band the counter as a delta | A5 | IPC metrics source is shared |
| 6 | Add effective-F getter, `done()` count, online probe; exact unit bands (R = 65,646 incl. Netty's 96 B entry overhead; no write after the close) | A6, A6b, A6c | precision; the 96 B overhead was missed by the first band and is a source fact |
| 7 | Replace `ByteBuffAllocatorUsedBufferCount` and jstat by a live histogram; JMX every 1 s | A7 | monotone metric; pool hides the first ~120 responses from heap readings; TLAB noise |
| 8 | Counter Δ ≥ 1 = WARN count; warm-up arm | A8 | slow-reader closes can happen before STOP, and repeat after reconnects |
| 9 | Frozen cluster bands with derivations and allowances | A9 | B3f's pool column and "±20 MiB" did not test release |
| 10 | Procedure as run, pre-freeze instcheck on its own cluster | A10 | — |
| 11 | Stage 3: B1's "With F = 0 … pending bytes grow without bound" — bounded by the in-flight calls of the client (N·R, K·R); say "grow with the workload" | left for stage 3 | wording only |
| 12 | Stage 3: name Netty's per-entry overhead (96 B) in A2's operand definition | left for stage 3 | operand ≠ response bytes |

**Analysis scripts at freeze** (sha256 at the freeze; known-answer inputs in the harness folder `known-answer/`, end-to-end
runs on the real pre-freeze instrument checks; [`run1/known-answer-check.txt`](hbase.server.netty.writable.watermark.fatal-handleFatalThreshold-fatalThreshold--autonomous/run1/known-answer-check.txt)):

| File | sha256 | Known-answer inputs (harness/known-answer/) | Expected | Actual |
|---|---|---|---|---|
| analyze_unit.py | aa43862a251150711ce66a568b249ca02ca0c7590eff9cb7ca0b02bfdb340052 | unit-pass-instcheck.txt, unit-pass-run.txt | Confirmed — caps (B2g row 1) | same |
| | | unit-overshoot.txt (a write passes above F) | Refuted (B2g row 2) | same |
| | | unit-ignored-capped.txt | Refuted (B2g row 2 / row 4: ignored arm capped) | same |
| | | unit-probe-closed.txt (online probe sees a closed channel) | Partial (a non-core band missed) | same |
| | | unit-malformed.txt (garbled O49S line) | Not confirmed (row 3) | same |
| | | unit-missing-arm.txt (online arm absent) | Not confirmed (row 3) | same |
| | | real pre-freeze instcheck (run1/instcheck-unit/lines.txt, N=24) | every band PASS (66) | 66 PASS, Confirmed — caps; WARN X checked by hand = 4R / 8R |
| analyze_cluster.py | 5aede237545faac29011c33a704cb6ab07184af17bcf79c97729ce1d7d9cbc5a | cl-pass | Confirmed — caps (B3g row 1) | same |
| | | cl-x-over (WARN X = F + 2 MiB) | Refuted (row 2) | same |
| | | cl-pending-over (one JMX sample > F + R_MAX) | Refuted (row 2) | same |
| | | cl-not-released (240 calls held at 128 MiB) | Refuted (row 4) | same |
| | | cl-counter-mismatch | Partial (cnt) | same |
| | | cl-jmx-na (JMX read returns an error record) | Not confirmed (row 3) | same |
| | | real pre-freeze instcheck (run1/instcheck-cluster/, F=0 and 16 MiB, K=48) | every band PASS (19) | 19 PASS; X from the RS log, counter from JMX, calls/[B from the live histogram checked by hand |
| known-answer.py | 3fa2fe3989ea4d7ded42e2b5b1a8cd756ec4baeefa27c67dff5dd514a5665197 | builds all of the above and compares verdicts | KNOWN-ANSWER: ALL OK | ALL OK (run1/known-answer-check.txt) |
| jmxpoll.py | d54ba0c41bd17aca0f6ddd6973bd1becdd460a5502f7180e3d8463677520df6e | instrument (no verdict); checked in the cluster instcheck (47 polls per arm, error records kept) | — | — |

Pre-freeze instrument checks (not run-1 readings): unit `instcheck` (N = 24, scaled F, every arm) — 66/66 bands PASS after
the R band was corrected for Netty's entry overhead ([`run1/instcheck-unit/`](hbase.server.netty.writable.watermark.fatal-handleFatalThreshold-fatalThreshold--autonomous/run1/instcheck-unit/));
the first unit instcheck deadlocked (A4) and was discarded. Cluster `instcheck` (F = 0 and 16 MiB, K = 48) on its own
cluster, stopped and wiped before run 1 — 19/19 PASS, 14 closes with X = 16R ≈ F + 2.3 KB
([`run1/instcheck-cluster/`](hbase.server.netty.writable.watermark.fatal-handleFatalThreshold-fatalThreshold--autonomous/run1/instcheck-cluster/)).

## 2. Environment

| Field | Run 1 | Run 2 |
|---|---|---|
| Date | 2026-12-08 (EST 20:32–21:25; node clock MST) | not done |
| Node (CloudLab name and type) | `pc75` (`node3` of `jason92-326665`), 40 cores, 125 GiB RAM; session node `pc63` | |
| OS and kernel | Ubuntu 22.04.2 LTS, `5.15.0-203-generic` | |
| JDK | OpenJDK `1.8.0_514` (`/usr/lib/jvm/java-8-openjdk-amd64`) | |
| Build tool (instead of Ant) | Apache Maven 3.6.3, online, `-Dhadoop.profile=3.0` | |
| Local source copy | `systems/hbase/source/` (rel/2.6.7) copied with `copy-source.sh` to `<run>/src` at repository `HEAD` `30de2bb38`; distribution copied from the node build `/mydata/jingsong-s4-hbase/hbase-2.6.7` | |
| Case-file commit / harness commit | case file at `30de2bb38` (as filed); amended + frozen copy in this folder; harness not committed by this session | |
| Storage for node data | node-local `/mydata` | |
| Full logs (path, outside the repo) | `pc75:/mydata/jingsong-s4-hbase/hbase.server.netty.writable.watermark.fatal-handleFatalThreshold-fatalThreshold-run1/` (21 MB after trimming: `unit/`, `cluster/`, `logs/`, `conf/`, `harness/`, `aborted-cluster-attempt1/`, instcheck folders, `*.out`) | |

Timestamps: run scripts print epoch and node local time (MST); HBase logs print UTC (`2026-12-09T01:…`); this session's
clock is EST. The freeze (epoch 1796781036) precedes the first run-1 reading (unit run start, epoch 1796781044).

## 3. Runbook defects

| # | Run | Step | Problem | Fix | Decision (date) | Case-file version with the fix |
|---|---|---|---|---|---|---|
| D1 | pre-freeze instrument check (unit) | B2d (1) | Sampling with `eventLoop().submit(…).get()` inside `doRespond` deadlocks: the handler holds the call's monitor (`NettyServerCall.sendResponseIfReady` is `synchronized`) and the encoder calls the `synchronized` `getResponse()` on the event loop. | The probe takes the `BufferChain` in the handler thread and writes a delegate `RpcResponse` (A4). Predictions unchanged. | before the freeze, 2026-12-08 | A4 in the frozen file |
| D2 | run 1, cluster | B3e step 1 / harness `start` | The pre-freeze cluster instcheck's last online change (F = 16 MiB) stayed in `<run>/conf/hbase-site.xml` (the wipe removed data only). The first cluster attempt's warm-up and F = 0 arms therefore ran with F = 16 MiB (50 and 64 closes). The frozen validity band "F confirmed" caught it (`/conf` read 16777216, `config_confirmed=0`; [`run1/aborted-cluster-attempt1/`](hbase.server.netty.writable.watermark.fatal-handleFatalThreshold-fatalThreshold--autonomous/run1/aborted-cluster-attempt1/)). | Harness only: `cluster-run.sh start` resets F to B3a's 0 before starting the daemons. The attempt was stopped during the F = 32 MiB arm, the cluster stopped and wiped, and the **cluster tier restarted from its beginning** on a fresh cluster. Case text, predictions and conclusions unchanged; no reading of the aborted attempt is used. | 2026-12-08 | none needed (harness defect) |

## 4. Run 1

**Scope:** unit tier, all six arms (N = 128), plus upstream `TestNettyChannelWritability` as a regression check; cluster tier,
warm-up + F = 0, 32 MiB, 128 MiB, 512 MiB (second attempt, after D2). **Command logs:**
[`run1/unit/unit-run-run.log`](hbase.server.netty.writable.watermark.fatal-handleFatalThreshold-fatalThreshold--autonomous/run1/unit/unit-run-run.log),
[`run1/cluster/cluster-run-run.log`](hbase.server.netty.writable.watermark.fatal-handleFatalThreshold-fatalThreshold--autonomous/run1/cluster/cluster-run-run.log),
[`run1/run1c.out`](hbase.server.netty.writable.watermark.fatal-handleFatalThreshold-fatalThreshold--autonomous/run1/run1c.out).

### 4.1 Readings

**Unit tier** (R = `samples[0]` = **65,646 B** in every arm; surefire `Tests run: 6, Failures: 0, Errors: 0`;
[`run1/unit/lines.txt`](hbase.server.netty.writable.watermark.fatal-handleFatalThreshold-fatalThreshold--autonomous/run1/unit/lines.txt),
[`run1/unit/analyze-unit.txt`](hbase.server.netty.writable.watermark.fatal-handleFatalThreshold-fatalThreshold--autonomous/run1/unit/analyze-unit.txt): 66/66 bands PASS)

| Arm | eff. F | samples | peak pending (predicted) | close WARN X / counter Δ | doneCount | open conns after | Evidence |
|---|---|---|---|---|---|---|---|
| `off` | 0 | 128, +R each, no 0 | 8,402,688 = 128R (8,402,688) | none / 0 | 0 | 1 | lines.txt `O49U label=off` |
| `f1m` | 1,048,576 | 17; [15] = 1,050,336, [16] = 0 closed | 1,050,336 = 16R ∈ [F, F+R) | 1,050,336 / 1 | 17 | 0 | `O49U label=f1m`, WARN 01:51:41,056 |
| `f4m` | 4,194,304 | 65; [63] = 4,201,344, [64] = 0 | 4,201,344 = 64R ∈ [F, F+R) | 4,201,344 / 1 | 65 | 0 | `O49U label=f4m`, WARN 01:51:41,537 |
| `ignored` | 0 (WARN "…ignoring" logged) | 128, no 0 | 8,402,688 | none / 0 | 0 | 1 | `O49U label=ignored`, WARN 01:51:41,849 |
| `valid-bp` | 1,048,576 | 17; [16] = 0 | 1,050,336 | 1,050,336 / 1 | 17 | 0 | `O49U label=valid-bp`, WARN 01:52:12,289 |
| `online` | 0 → 1,048,576 ("Updated … fatal=1048576") | 33; [31] = 2,100,672, [32] = 0; probe after the change: 2,100,672, open | 2,100,672 = 32R | 2,100,672 / 1 | 33 | 0 | `O49P`, `O49U label=online`, INFO 01:52:12,682, WARN 01:52:12,718 |
| regression `TestNettyChannelWritability` | | | | | | | Tests run: 2, Failures: 0 ([`run1/unit/…TestNettyChannelWritability.txt`](hbase.server.netty.writable.watermark.fatal-handleFatalThreshold-fatalThreshold--autonomous/run1/unit/org.apache.hadoop.hbase.ipc.TestNettyChannelWritability.txt)) |

Every arm: gate not timed out, 128 dispatched, no rejection. Recorded only: client `ok=0` in every arm (no response is
ever flushed); `latchDone=false` in `off`/`ignored` (A3b).

**Cluster tier** (RS heap 2 GiB, direct 1 GiB, CMS; K = 256; readings at STOP + 45 s;
[`run1/cluster/analyze-cluster.txt`](hbase.server.netty.writable.watermark.fatal-handleFatalThreshold-fatalThreshold--autonomous/run1/cluster/analyze-cluster.txt): 38/38 bands PASS)

| Capacity value | Run | Observable | Reading | Evidence (file under `run1/cluster/<arm>/`) |
|---|---|---|---|---|
| F = 0 | control | F on the RS | `/conf` value 0 | `conf-check.txt`, `meta.txt` |
| F = 0 | control | close WARN / counter Δ | none / 0 | `rs-log-slice.txt`, `jmx-base.jsonl`, `jmx-after.jsonl` |
| F = 0 | control | `nettyMaxPendingOutboundBytes` at read (max of 1 s polls) | 257,985,120 = 246.0 MiB (259,033,840 = 247 × 1,048,720) | `jmx-read.jsonl`, `jmx.jsonl` |
| F = 0 | control | live `NettyServerCall` / `[B` Δ at read | 247 / **+131.8 MiB** (8.2 → 146.5 MB) | `hist-base.txt`, `hist-read.txt` |
| F = 0 | control | Send-Q of the client socket at read (recorded) | 3,914,132 B | `ss-read.txt` |
| F = 32 MiB | A | F applied online | "Updated … fatal=33554432" after 1 s | `confirm.txt` |
| F = 32 MiB | A | close WARN X / counter Δ | **55 closes**, X ∈ [33,559,008, 33,559,480] (= 32 × ~1,048,720; F + 4,576 to 5,048 B), threshold 33,554,432 / Δ = 55 | `rs-log-slice.txt`, JMX |
| F = 32 MiB | A | JMX pending, every 1 s sample and read | 0 (no snapshot caught a non-zero value) | `jmx.jsonl`, `jmx-read.jsonl` |
| F = 32 MiB | A | live `NettyServerCall` / `[B` Δ at read | **0** / +0.8 MiB | `hist-*.txt` |
| F = 32 MiB | A | client (recorded) | ok 2,725 before STOP (F = 0: 5,588), err 0; 598 `AsyncRpcRetryingCaller` retry WARNs | `client.out`, `client-retry-sample.txt` |
| F = 128 MiB | B | F applied online | "Updated … fatal=134217728" | `confirm.txt` |
| F = 128 MiB | B | close WARN X / counter Δ | **8 closes**, X ∈ [134,236,035, 134,238,200] (F + 18–20 KB), threshold 134,217,728 / Δ = 8 | `rs-log-slice.txt`, JMX |
| F = 128 MiB | B | JMX pending max over the arm | 54,533,440 = 52.0 MiB (< F + R_MAX) | `jmx.jsonl`, `jmx-read.jsonl` |
| F = 128 MiB | B | live `NettyServerCall` / `[B` Δ at read | **52** (the open connection, below F) / +0.1 MiB | `hist-*.txt` |
| F = 512 MiB | C (above the workload) | close WARN / counter Δ | none / 0 | `rs-log-slice.txt`, JMX |
| F = 512 MiB | C | pending at read | 246.0 MiB | `jmx-read.jsonl` |
| F = 512 MiB | C | live `NettyServerCall` / `[B` Δ at read | 246 / **+132.8 MiB** | `hist-*.txt` |
| all | — | `ByteBuffAllocatorUsedBufferCount` (recorded) | 1860 from the warm-up on (pool full; "Pool already reached its max capacity : 1860") | `jmx-*.jsonl`, `warmup/rs-log-slice.txt` |

### 4.2 Conclusion and logic

1. **Validity.** Unit: every arm dispatched all 128 calls with no rejection and no gate timeout; R = 65,646 B as
   predicted [observed: `run1/unit/lines.txt`]; the `off` control grew to 128R. Cluster (second attempt): every arm's F was
   confirmed on the RS (`/conf` for F = 0, the "Updated" line for the others), the client was stopped (state `Tl`) after
   ≥ 2,725 completed Gets, JMX was polled 88–89 times per arm, and both histograms are complete
   [observed: `run1/cluster/*/meta.txt`, `confirm.txt`, `analyze-cluster.txt`]. RS heap 2 GiB / direct 1 GiB / CMS
   [observed: `run1/cluster/cluster-run-start.log`]. The limit was reached and passed in every capped arm. Valid.
2. **Readings.** Nothing contradicts another reading. Notable: at F = 32 MiB the channel closed 55 times in 70 s, mostly
   before STOP — the steady state of a K = 256 slow reader already crosses 32 MiB (predicted possible by A8); at
   F = 128 MiB the connection open at STOP held 52 responses (< F), so no close happened after STOP and 52 calls stayed
   held — within the cap band (≤ 136). The JMX gauge never caught a non-zero value at F = 32 MiB (connections close
   within the 10 s snapshot period); the WARN X values carry the peak. The pool holds 1860 buffers, not the 1920 the case
   and A7 state (2 MiB / 66,560 B = 31 buffers per handler, integer division) [observed: `warmup/rs-log-slice.txt`].
3. **Matched row.** Unit B2g row 1: "peak in [F, F+R) for both F, counter 1, `off` reaches N·R" — f1m peak 1,050,336 ∈
   [1,048,576, 1,114,222), f4m 4,201,344 ∈ [4,194,304, 4,259,950), counter Δ = 1 each, `off` = 128R
   [observed: `run1/unit/analyze-unit.txt`]. Cluster B3g row 1: "F = 0 and 512 MiB reach ≥ 200 MiB pending with heap/pool
   up; 32/128 MiB close with X in [F, F+R) and memory back to baseline" — 246.0 / 246.0 MiB with +131.8 / +132.8 MiB `[B`;
   every X ∈ [F, F + 5,048 B] at 32 MiB and [F, F + 21 KB) at 128 MiB; held calls 0 and 52 with `[B` Δ +0.8 / +0.1 MiB
   [observed: `run1/cluster/analyze-cluster.txt`].
4. **Excluded rows.** Unit row 2 (peak ≥ F+R or counter 0): no peak above F + R, counters 1. Row 3 (`off` short): 128
   samples. Row 4 (`ignored` capped): 128 samples, effective F 0, line-254 WARN logged. Row 5 (`online` closes before a
   write): the probe after the change read 2,100,672 with the channel open; the close came at the 33rd write. Cluster row 2
   (pending > F + R, X ≥ F + R, no close): max X − F = 5,048 B (32 MiB) and 20,472 B (128 MiB) ≪ R; JMX max at 128 MiB was
   52.0 MiB; 55 and 8 closes. Row 3 (F = 0 below 128 MiB): 246 MiB. Row 4 (close without release): 0 and 52 held calls,
   `[B` back to baseline ±1 MiB. [observed: same files]
5. **Observed vs. inferred.** Inferred: (a) that the held `[B` in the uncapped arms are the response cell blocks
   allocated on the heap once the pool is exhausted — supported by the arithmetic (247 − 1860/16 = 130.75 responses ×
   1,064,960 B = 132.8 MiB vs +131.8 MiB observed) [inferred: ByteBuffAllocator source + readings]; (b) that the 52 calls
   held at 128 MiB belong to the client connection that stayed below F — supported by JMX pending 52.0 MiB = 52 × R at the
   same read [observed + inferred]; (c) that the closes in the cluster are the traced check and not another close path —
   the WARN text is unique to `NettyRpcServerChannelWritabilityHandler.java:101-103` and the counter moved by exactly the
   WARN count [observed].
6. **Deviations and gaps.** Amendments A1–A10 before the freeze; D2 (harness) restarted the cluster tier. The unit tier
   does not measure heap (the cluster does); the cluster's pooled direct memory is not observable per connection (A7b) —
   the held-call count stands in for it. JMX at 32 MiB never saw a non-zero gauge (sampling resolution), so C3 there rests
   on the WARN X values. The cluster channel is not flushed by the test harness; it is a real slow reader, so the closes
   happen during steady state as well as after STOP.
7. **Core question.** Usage follows the constraint: per-connection pending bytes peaked at exactly the first multiple of R
   at or above F (unit: 16R, 64R for 1 MiB and 4 MiB; cluster: 32R and 128R for 32 and 128 MiB) while the uncapped arms
   (F = 0, F ≤ high, F = 512 MiB) held every response (8.4 MB unit; 246 MiB with +132 MiB heap in the cluster) (parts 3–4).
   The disallow branch fired each time (WARN + counter), and the held memory was released (`done()` for every held
   response; 0 held calls and baseline heap after the close) (parts 3, 5). The constraint caps per-connection pending
   response memory at F + < 1 response.

**Conclusion (one line):** unit B2g row 1 and cluster B3g row 1 — **confirmed** (caps).

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

| Part | Holds? | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | Re-read `run1/unit/lines.txt` O49U lines (dispatched=128, gateTimedOut=false, no O49R/O49E) and `run1/cluster/*/meta.txt` (config_confirmed=1, client_state=Tl) and `F0/conf-check.txt` (value 0). The aborted attempt's `config_confirmed=0` is why D2 restarted the tier. |
| 2. Readings | yes | Pool size 1860 re-read in `warmup/rs-log-slice.txt` ("max capacity : 1860"). The A7/A9 derivation used 1920 (≈ 120 pooled responses); with 1860 (≈ 116) the uncapped `[B` floor rises by ~4 MiB and the capped 128 MiB ceiling (≤ 12 heap-held) stays inside +40 MiB: no band's outcome depends on the difference. |
| 3. Matched row | yes | Re-read `analyze-unit.txt` (66 PASS) and `analyze-cluster.txt` (38 PASS); spot-checked raw: `F32m/rs-log-slice.txt` first WARN "size of 33559008 exceeds fatal threshold of 33554432"; `F0/hist-read.txt` `[B` 146,454,632 vs `hist-base.txt` 8,228,624 (+138.2 MB = 131.8 MiB); `F0/jmx-read.jsonl` 257,985,120. |
| 4. Excluded rows | yes | Each refuting row checked against the same files; the `online` probe line `O49P … probePending=2100672 probeOpen=1` re-read. |
| 5. Observed vs. inferred | yes | (a) arithmetic re-done with 1860 buffers: (247 − 116.25) × 1,064,960 B = 132.8 MiB vs +131.8 MiB; (b) 54,533,440 / 52 = 1,048,720 = the per-response operand size seen in X/32; (c) WARN text grep'd in source: only `NettyRpcServerChannelWritabilityHandler.java:101-103` logs it. |
| 6. Deviations and gaps | yes | D2 restart recorded; aborted readings not used anywhere above. |
| 7. Core question | yes | Ceiling follows the knob in both tiers (two F values each), the disallow branch fired, memory released; uncapped controls moved. |

### 5.2 Run 2?

**No** — 2026-12-08. Every part of §5.1 holds from run 1's raw files, the conclusion rests on observed values (the one
inferred attribution of heap bytes is backed by exact arithmetic), and the result confirms the estimate without a bypass.

## 6. Run 2 — fresh AI session (optional)

Not done.

## 8. Verdict — AI

**Stage-3 estimate:** positive. **Outcome class:** **true positive** (positive, caps; both tiers Confirmed).

**Claim tested** (B1): with `hbase.server.netty.writable.watermark.fatal = F > 0` (and back-pressure off, or F > high), the
pending outbound bytes of any single RPC connection never exceed F + R; the first write that finds pending ≥ F closes the
connection and the memory of its pending responses is released; with F = 0, or F ≤ high while watermarks are on, the same
workload's pending bytes grow with the workload.

| Tier | Verdict | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | **Confirmed — caps** (B2g row 1) | caps | run 1 + self-check | 2026-12-08 |
| Cluster | **Confirmed — caps** (B3g row 1) | caps | run 1 (second attempt after D2) + self-check | 2026-12-08 |

Recorded with the cap (not a bypass of this claim, all named in the case's A3 step 5 and confirmed here): the cap is per
connection and off by default (0); at F ≤ high with watermarks on it is silently reset to 0 (`ignored` arm); it is
enforced only on a write (online probe); and below F a connection can hold up to F indefinitely (52 MiB held at 128 MiB
after STOP).

**Feedback filed:** section D of the amended case file (`case-amended.md`, to be filed by the coordinator); amendments
A1–A10 are in that file next to the text they change. No refutation, so no other section is amended.

**Retry list:** not listed (redesign-playbook §1): the class is strong (true positive), and no verdict hinged on a design
defect — D2 was a harness defect caught by a frozen validity band, and the cluster tier was rerun from its beginning
before any of its readings were used.

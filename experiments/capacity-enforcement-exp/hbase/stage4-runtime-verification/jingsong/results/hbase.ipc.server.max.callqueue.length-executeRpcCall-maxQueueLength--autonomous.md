# hbase.ipc.server.max.callqueue.length-executeRpcCall-maxQueueLength--autonomous — stage-4 results  <!-- file: results/hbase.ipc.server.max.callqueue.length-executeRpcCall-maxQueueLength--autonomous.md -->

> **Case:** [`hbase.ipc.server.max.callqueue.length-executeRpcCall-maxQueueLength--autonomous`](../../../stage3-ai-deep-read/jingsong/cases/hbase.ipc.server.max.callqueue.length-executeRpcCall-maxQueueLength--autonomous.md)
>
> **Status:** **Filed 2026-12-08** — unit **Confirmed — caps**; cluster **Confirmed — caps** (attempt 2, run under freeze 2 with amendment A8; **owner call**: A8 changed the cluster memory reading after attempt 1's readings). Run 2 not done (§5.2).
>
> **Outcome class:** **true positive** (owner call on A8). Estimate positive; unit: exactly L calls accepted at L = 1/10/20/50/200 (400 offered), held heap 1.0001 MiB per accepted 1 MiB call (R² 1.000000); cluster: held calls = L exactly at L = 16/40/48/96 (128 − L rejected with `CallQueueTooBigException`, server counter equal), live `[B` +80/180/208/400 MiB against +532 MiB uncapped, 4.018 MiB per held 4 MiB call. If the owner rejects A8, the cluster tier stands Partial (attempt 1) / Not confirmed (attempt 2) under the frozen reading and the class is **weak true positive**.
>
> **Agent:** autonomous (the suffix of the case-file stem). In this file, "§9a" means each tier's predictions and conclusions
> table: B2f and B2g for the unit tier, B3f and B3g for the cluster tier, with the frozen bands of amendments A3 (unit) and
> A6 (cluster). "§9b–§9e" means B2a–B2e or B3a–B3e, and the case file's feedback section is its section D, not §10.
> One results file per case file.

**Layout.** HBase, Jingsong's share. This file is in `hbase/stage4-runtime-verification/jingsong/results/`, and the case file
is in `hbase/stage3-ai-deep-read/jingsong/cases/`. Other locations:
- Harness: [`../harness/hbase.ipc.server.max.callqueue.length-executeRpcCall-maxQueueLength--autonomous/`](../harness/hbase.ipc.server.max.callqueue.length-executeRpcCall-maxQueueLength--autonomous/).
- Raw excerpts: `hbase.ipc.server.max.callqueue.length-executeRpcCall-maxQueueLength--autonomous/run1/` (`unit/`, `cluster/` (attempt 2), `cluster-attempt1/`, `prefreeze/`, `FREEZE.txt`, `case-amended.FROZEN.md` (freeze 2), `case-amended.FROZEN-1.md` (freeze 1), `known-answer-results.txt`, `known-answer-a8-results.txt`, `copy-source.log`).
- Protocol: [`../../../../stage4-runtime-verification/README.md`](../../../../stage4-runtime-verification/README.md#the-run-protocol).
- Full raw logs: on `pc72` in `/mydata/jingsong-s4-hbase/hbase.ipc.server.max.callqueue.length-executeRpcCall-maxQueueLength-run1/` (`unit/`, `cluster/out/<arm>/`, `cluster/cluster-run-arm-<arm>.log`, `cluster/cluster-run-arms.log`; attempt 1 in `cluster/attempt1/`), trimmed after the run (§2).

**Clocks.** Session node `pc63` EST; node `pc72` MST = EST − 2 h; HBase, surefire and Maven logs UTC = EST + 5 h; every
reading carries Unix epoch seconds.

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | Autonomous file as filed at repository HEAD `30de2bb38` (last changed in `6a530f087`, 2026-12-07); sha256 as filed `855d5cd42088b0a675a41aef6a9c3a5d181daba177b844d071df50ef03df4c46` (`case-as-filed.md`). **Freeze 1** after the audit's amendments A1–A7: sha256 `7ef678dfe77267cc7134185f05eae197d6d59d55e5243fd8d073acc56a55542d`, 2026-12-08 18:16:18 EST (epoch 1796771778), before any reading (`run1/case-amended.FROZEN-1.md`); the unit tier ran under it. **Freeze 2** after cluster attempt 1, adding amendment A8 (runbook defect D1, §3): sha256 **`fb3705a44a35eea63ffdb65ec4a75de168cf60d6084397e92be73c20b9e8b674`**, epoch 1796773002 (18:36:41–42 EST; `FREEZE.txt` is the record; the A8 header says 18:37 because it was written in that minute), before any reading of attempt 2 (arms started at epoch 1796773002.465) (`run1/case-amended.FROZEN.md`; harness md5 on both machines in `run1/FREEZE.txt`). Before the freeze only these ran: `copy-source.sh` (`run1/copy-source.log`), the unit test-compile (`run1/prefreeze/unit-run-precheck.log`), `cluster-run.sh precheck`, `setup` (table creation) and one instrument check with 3 gated 4 MiB puts, below every L (`run1/prefreeze/`), and `analyze.py` on synthetic known-answer inputs (`run1/known-answer-results.txt`, ALL OK). Section D was added after the verdict, so the final case file's hash differs (sections A–C identical to the frozen copy). |
| **Harness** | [`../harness/hbase.ipc.server.max.callqueue.length-executeRpcCall-maxQueueLength--autonomous/`](../harness/hbase.ipc.server.max.callqueue.length-executeRpcCall-maxQueueLength--autonomous/): `TestFifoQueueLengthHeap.java` (unit probe, `hbase-server`, package `org.apache.hadoop.hbase.ipc`, one ordered `@Test`), `unit-run.sh`, `cluster-run.sh` (precheck / setup / instcheck / arm / arms), `qtest/GateBypassObserver.java` (gate + bypass coprocessor), `qtest/QFill.java` (async burst client, adapted from order 41; `--selftest` classifier), `jmxread.py`, `analyze.py` (the frozen bands), `known-answer.py` (+ `known-answer/` inputs), `amend.py` (reproduces freeze 1 from the file as filed); after attempt 1: `analyze-a8.py`, `known-answer-a8.py` (+ `known-answer-a8/`), `amend-a8.py` (adds A8 → freeze 2), `fetch.sh` (copies readings to pc63). Uncommitted at run time (md5 in `run1/FREEZE.txt`); the coordinator files it. |
| **Tiers and values** | Unit (B2): `FifoRpcScheduler(conf, 2)` with both handlers blocked, 400 dispatch attempts of 1 MiB tasks at L ∈ {1, 10, default (= 2 × 10 = 20), 50, 200}, control L = 1000; 16-thread concurrent arm UC at L = 50; L = 0 recorded only. Cluster (B3): pseudo-distributed HBase 2.6.7, one RegionServer (`FifoRpcSchedulerFactory`, 4 handlers, `SimpleRpcServer`, allocator pool off, `-Xms3g -Xmx3g` Parallel GC), handlers held by a gate coprocessor; 128 × 4 MiB async puts per arm at L = 16 (A), default 4 × 10 = 40 (D), 48 (B), 96 (C); controls C1 (L = 1000, cap not binding) and C2 (L = 1000, byte cap 128 MiB). |
| **Audit bottom line** | **Ready after amendments** (A1–A7), 2026-12-08; A8 added after cluster attempt 1 (owner call, §3) |

### 1.1 Design audit

| Group | Check | Rating (Met / Partly / Not met) | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes | Met | A2 / B1: a count of dispatched calls (queued + running), each pinning its request frame; RegionServer heap with the pool off. The Estimate line says it is a count cap whose bytes scale with request size. |
| A. Core question | knob varied, ≥ 3 values incl. default — or another approach, with the reason | Met | B2b: L ∈ {1, 10, 20 (default), 50, 200} + control 1000; B3b: 16, 40 (default), 48, 96 + control 1000. |
| A. Core question | real resource measured, not only the counter (gap named) | Partly → Met | Unit filed `MemoryMXBean…getUsed()` after `System.gc()` (TLAB/eden-granular, orders 16/26) → **A2** (in-JVM `jcmd GC.class_histogram` Total). Cluster filed the `[B` line only → **A5** (histogram `Total`, `[B`/NMT/RSS recorded). |
| A. Core question | usage driven to the limit and past it | Met | 400 attempts > every capped L (B2c); 128 > every capped L (B3c). |
| B. Logic | each step says what it establishes | Met | B2g/B3g rows and B2h/B3h controls (control L = 1000, release, default, byte-cap positive control C2, bypass, SimpleRpcServer with the pool off). |
| B. Logic | prediction stated in numbers or a clear relation | Partly → Met | Counts exact; but the heap bands rest on a TLAB-granular reading (unit), the cluster held count is not exact under a 500 ms sleep with retrying writers, and the cluster band counts one buffer per call where a running call holds two (value copied by `ProtobufUtil.toPut`, found in the pre-freeze instrument check). **Amended** A3, A4, A6. |
| B. Logic | every plausible outcome has a conclusions row with its evidence | Partly → Met | Rows exist for overshoot, flat memory, larger slope, no release, limit not reached, control failure, config not applied; no verdict mapping (which miss gives Refuted / Partial / Not confirmed). **Amended** A3, A6. |
| B. Logic | confirmation needs ceiling-follows-knob and direct disallow evidence | Met | Count plateau = L across the values; disallow branch: `dispatch` false → `CallQueueTooBigException` counted by the client and by `exceptions.callQueueTooBig` (`ServerRpcConnection.java:656-666`); unit: `dispatch` return value. |
| B. Logic | alternative explanations and their controls | Met | C1 (cap not binding), C2 (byte cap binds), release readings, bypass (memstore flat), SimpleRpcServer + pool off (exact heap frames), default-derivation arm. A2 adds a discarded warm-up arm and a concurrency arm; A4 a sequential warm-up per arm and master chores pushed out of the arm. |
| C. Specific | a human can follow it from the intro and §9a | Met | Estimate line, A3 mechanism, B1. |
| C. Specific | an AI can run §9b–§9e without re-deriving the code path | Partly → Met | `mvn … install` (overwrites the shared `~/.m2`), `start-hbase.sh` (ssh to localhost fails on these nodes), `bin/hbase classpath` is the shaded client classpath, `HBASE_OPTS` unset (CMS vs Parallel on JDK 8), `jps`. **Amended** A1, A4, A7. |
| C. Specific | knob, values, workload, commands, observables, sampling, stop conditions exact | Partly → Met | The cluster held count and timing were steady-state estimates ("samples taken in steady state"); reading times, the window and the client classification were not pinned. **Amended** A4 (gate), A5 (timeline). |
| D. Runnable | harness and environment prerequisites exist or are listed | Met | JDK 8u514, Maven 3.6.3, the node's built 2.6.7 distribution and `~/.m2`, ports free, 125 GiB RAM. |
| D. Runnable | workload arithmetic reaches the limit (data, time, disk, memory) | Met | Unit ≤ 400 MiB in a 2200m fork; cluster largest hold 128 × 4 MiB + 4 copies ≈ 0.53 GiB in a 3 GiB RS heap; client 128 × 4 MiB in 4 GiB; ≈ 3.5 min per arm; < 2 GB disk. |
| D. Runnable | load-bearing citations spot-checked against the pinned source | Met | `FifoRpcScheduler.java:47-67, 95-118, 121-143`; `RpcScheduler.java:32-33`; `RpcServer.java:114, 152-153, 279-286, 857-867`; `FifoRpcSchedulerFactory.java:36-40`; `RSRpcServices.java:298-299, 1339-1342, 3087`; `MasterRpcServices.java:428-435`; `ServerRpcConnection.java:400-413, 536-673`; `SimpleServerRpcConnection.java:286-380, 393-412`; `ByteBuffAllocator.java:162-199, 295-312`; `CallRunner.java:63-71, 89-200`; `RpcServerFactory.java:38, 56-68`; `ProtobufUtil.java:656-722`; `RawAsyncTableImpl.java:288-294`; `RequestConverter.java:313-320`; `MetricsHBaseServerSource.java:57-85`; `TestFifoRpcScheduler.java`. All as cited, except that the case's A2/A4 assume the cells travel in a cell block; for a single `put` they travel inside the protobuf (A6). |

**Retained copies and noise counted before the freeze (A3, A6).** Unit: the payload once per accepted task, ≈ 100 B of
objects per task, 2 handler threads and statuses per arm; band a × 1,048,592 B − 2 MiB / + 4 MiB (+256 B per task);
release ±3 MiB. Cluster: one heap frame (4 MiB + ε, ε ∈ [64, 512] B) per held call, queued or running; **one extra
`byte[4194304]` per running call** (each of the 4 handlers waiting in `prePut` has passed `ProtobufUtil.toPut`, which
copies the value out of the aliased protobuf, `ProtobufUtil.java:710/722`); ≤ 4 KiB of objects per call; allowance
−8 / +16 MiB. C2's held count 31 follows from the byte-cap arithmetic. JMX `queueSize` bytes, `[B`, NMT, RSS,
`numOpenConnections`, `memStoreSize`, the transient `queueSize` maximum of UC and L = 0 are recorded only.

| # | Recommendation | Applied? (amendment date and commit, or "left for stage 3") | Why |
|---|---|---|---|
| R1 (A1) | Unit runbook: `copy-source.sh` copy; no `mvn install`; online `mvn -Dhadoop.profile=3.0 -pl hbase-server test -Dtest=…` against the node's `~/.m2`; surefire counts; `TestFifoRpcScheduler` as a regression check | Applied 2026-12-08, uncommitted (frozen) | The filed `mvn install` overwrites the shared `~/.m2` |
| R2 (A2) | Unit instruments: in-JVM `jcmd GC.class_histogram`; discarded warm-up arm W; concurrency arm UC; L = 0 recorded only; `O44-` result lines; bands applied by `analyze.py` | Applied 2026-12-08 (frozen) | TLAB-granular `getUsed()`; first-baseline noise (order 7); claim "never exceeds L" under concurrency |
| R3 (A3) | Unit bands from the counted retained copies; verdict mapping | Applied 2026-12-08 (frozen) | No allowance basis or verdict mapping as filed |
| R4 (A4) | Cluster runbook: distribution copy; two conf dirs; `hbase-daemon.sh`; `--internal-classpath`; `HBASE_OPTS=-XX:+UseParallelGC`; master chores pushed out; gate instead of a 500 ms sleep; async burst client with retries 0; sequential warm-up | Applied 2026-12-08 (frozen) | `start-hbase.sh` cannot run here; held count not exact under the sleep design |
| R5 (A5) | Timeline B0 / P (t0+40) / P2 (t0+70) / gate off (t0+90) / DRAIN; histogram `Total`; 1-s JMX sampler and window | Applied 2026-12-08 (frozen) | Readings and windows not pinned; JMX caching |
| R6 (A6) | Cluster bands with the value copy per running call; C2 = 31; verdict mapping | Applied 2026-12-08 (frozen) | Filed band counts one buffer per call |
| R7 (A7) | Validity checks per arm; cleanup | Applied 2026-12-08 (frozen) | A run must show its settings took effect |
| R9 (A8) | Cluster memory reading = live-histogram `[B` bytes, `Total` recorded only; cluster tier restarts (attempt 2) | Applied 2026-12-08 18:37 EST after cluster attempt 1 (freeze 2); **owner call** | `Total` carries a ~30 MiB-per-running-handler `char[]` transient from the RegionServer report (D1, §3) |
| R8 | Section A2/A4 wording "cellScanner over the request buffer" for puts; B2a/B3a build commands; B3d sampling plan; the optional NettyRpcServer run | Left for stage 3 (recorded in A1–A7 and section D) | Wording of the stage-3 design; the run uses A1–A7 |

**Analysis scripts at freeze** (tested on hand-made known-answer inputs, `harness/known-answer/`, output `run1/known-answer-results.txt`):

| File | sha256 | Known-answer inputs | Expected → actual |
|---|---|---|---|
| `analyze.py` | `d47594a7d7be971c4e2730635e0fcc0f4884c97200425e2c98b0ddc18dddcfe1` | `unit-pass.txt` (incl. an echoed `+ echo O44-U …` line and a W line) | Confirmed — caps → Confirmed — caps |
| | | `unit-overshoot.txt` (L = 10 accepted 11) | Refuted (the cap overshoots) → same |
| | | `unit-memflat.txt` (held ≈ 400 MiB at every L) | Refuted for memory → same |
| | | `unit-release-miss.txt` (L = 50 release +5 MiB) | Partial — caps → same |
| | | `unit-control-miss.txt` (control held 100 MiB) | Not confirmed (instrument …) → same |
| | | `unit-malformed.txt` (`heldB=abc`) | Not confirmed (invalid setup) → same |
| | | `cluster-pass/` (6 arms; `QFILL HOLD_END`, `MARK B0x epoch=notanumber` and an `NA` JMX line as marker/malformed lines) | Confirmed — caps → same |
| | | `cluster-overshoot/` (A: one sample of 17 held) | Refuted (the cap overshoots) → same |
| | | `cluster-control-miss/` (C1 ΔM 300 MiB) | Not confirmed (instrument …) → same |
| | | `cluster-release-miss/` (D DRAIN +40 MiB) | Partial — caps → same |
| | | `cluster-malformed/` (B without a DRAIN reading) | Not confirmed (invalid setup) → same |
| `known-answer.py` | `246e63f985f62e17d7c16322af2989d5ac5489fe113d633435345c138bf810f1` | generates the inputs above and checks the verdict prefix | KA ALL OK |
| `jmxread.py` | `78e6ca22ee6c852efd4c0af252827fd9bc345e5b429a80ee93f97d924ca3cc1c` | live check in the pre-freeze instrument check (`run1/prefreeze/instcheck/samples.txt`: 3 held, `numActiveHandler=3`, `queueSize=12583347`) | readings parse; NA lines skipped by `analyze.py` |
| `analyze-a8.py` (freeze 2; written after attempt 1) | `c97318ff78df69e209d8e2def1aadfb97a139854c727ac5f28f96054ffec5358` | the 11 inputs above re-made with `[B` lines (`harness/known-answer-a8/`) plus `cluster-transient-total/` (+120 MiB non-`[B` transient at P in every capped arm) | all 12 as expected; `cluster-transient-total` → Confirmed — caps (`run1/known-answer-a8-results.txt`, KA ALL OK) |
| `known-answer-a8.py` | `d77103b9c30624c5458fc9f73531d6d17fb2dfa81ea15667b020739d5c80ba7a` | generates the A8 inputs | KA ALL OK |
| `QFill.java` (`--selftest`, the client's classifier) | md5 `cb83d8bbdc2701cbfd84355fe252443a` | 6 synthetic exceptions (tooBig ×3, dropped, other ×2) | SELFTEST ALL OK (`run1/prefreeze/cluster-run-precheck.log`) |

**Agreement criteria:** not filled (no run 2, §5.2).

## 2. Environment

| Field | Run 1 | Run 2 (fresh AI session, if done) |
|---|---|---|
| Date | 2026-12-08: unit 18:16:23–18:17:40 EST; cluster attempt 1 18:17:55–18:36:05 EST; cluster attempt 2 18:36:42–18:54:52 EST (epoch 1796773002.465–1796774092.722) | not done |
| Node (CloudLab name and type) | `pc72` (hostname `node2`), 40 cores, 125 GiB RAM; session on `pc63` | |
| OS and kernel (`uname -r`) | Ubuntu 22.04.2 LTS, 5.15.0-203-generic | |
| JDK (`java -version`) | OpenJDK 1.8.0_514 (`/usr/lib/jvm/java-8-openjdk-amd64`); surefire fork `-Xmx2200m -Xms1000m`, Parallel GC (PS Scavenge / PS MarkSweep, `O44-JVM` line); RegionServer `-Xms3g -Xmx3g -XX:+UseParallelGC` (`run1/cluster/<arm>/rs-cmdline.txt`) | |
| Maven (`mvn -version`) | Apache Maven 3.6.3, online, `-Dhadoop.profile=3.0`, node `~/.m2` | |
| Local source copy | `copy-source.sh` from the node's HBase 2.6.7 source into `…-run1/src` (`run1/copy-source.log`); only the probe test added (`git status`: one untracked file); distribution copied from `/mydata/jingsong-s4-hbase/hbase-2.6.7` into `…-run1/cluster/hbase` (originals untouched) | |
| Case-file commit / harness commit | Case `6a530f087` at repository HEAD `30de2bb38`; harness uncommitted (md5 on both machines in `run1/FREEZE.txt`) | |
| Storage for node data | `/mydata/jingsong-s4-hbase/hbase.ipc.server.max.callqueue.length-executeRpcCall-maxQueueLength-run1/` (local disk) | |
| Full logs (path, outside the repo) | `pc72:/mydata/jingsong-s4-hbase/hbase.ipc.server.max.callqueue.length-executeRpcCall-maxQueueLength-run1/` — `unit/` (Maven logs, surefire reports), `cluster/out/<arm>/` (attempt 2: full histograms, JMX samples, RS/master logs, GC log), `cluster/attempt1/` (attempt 1). Trimmed after the run (source copy, distribution copy, data dirs, coprocessor jars removed): **16 MB**. Nothing left running. | |

## 3. Runbook defects

| # | Run | Step (§9b–§9e) | Problem | Fix | Decision (date) | Case-file commit with the fix |
|---|---|---|---|---|---|---|
| D1 | 1, cluster attempt 1 | B3d / A5 / A6 (memory reading ΔM = live-histogram `Total`) | The `Total` reading at P carried a transient that has nothing to do with the cap: every RegionServer report (`hbase.regionserver.msginterval` 3 s, `HRegionServer.java:649, 1580`) clones every RPC handler status (`TaskMonitor.java:224-229`); the clone renders each running call's request with `param.toString()` (`MonitoredRPCHandlerImpl.java:55-60, 230-255`), a protobuf text dump of the 4 MiB `MutateRequest` — about 30 MiB of `char[]` per running handler. Attempt 1, arm A: `[C` 5.7 → 127.7 MB at P, 5.8 MB at P2; dTotal(P) A 200.57, D 276.39, B 304.61 MiB against bands 72–96 / 168–192 / 200–224 MiB, while `[B` sat in every band. The frozen `analyze.py` gives **Partial — caps** (fails: A, D, B M1 at P; M3 slope 2.76). Missed by the audit. | **A8**: ΔM is the live-histogram `[B` bytes (the instrument the case filed in B3d); `Total` recorded only. Bands, held counts, slope band and verdict mapping unchanged. `analyze-a8.py` + known-answer set written before attempt 2; frozen `analyze.py` kept and run beside it on both attempts. Cluster tier restarted from its beginning (attempt 2, all six arms) under freeze 2. | 2026-12-08 18:37 EST, by this run; **owner call** (an instrument change after a reading) | uncommitted (freeze 2, `run1/case-amended.FROZEN.md`); the coordinator files it |

## 4. Run 1

**Scope:** unit tier (W, U at L ∈ {1, 10, 20 = default, 50, 200} + control 1000, UC, U0) under freeze 1; cluster tier
arms A (L = 16), D (default 40), B (48), C (96), C1 (1000), C2 (1000 + byte cap 128 MiB), attempt 1 under freeze 1 and
attempt 2 under freeze 2. **Command log:** `hbase.ipc.server.max.callqueue.length-executeRpcCall-maxQueueLength--autonomous/run1/`
(`unit/unit-run-run.log`, `cluster/cluster-run-arms.log`, `cluster-attempt1/cluster-run-arms.log`).

### 4.1 Readings

**Unit tier** (`FifoRpcScheduler(conf, 2)`, both handlers blocked, 400 dispatches of 1 MiB tasks; held = live-histogram
`Total` after the burst minus before; release = after release minus before; `run1/unit/lines-TestFifoQueueLengthHeap.txt`,
`run1/unit/analyze-unit.txt`)

| Test or assertion | Result | Evidence (file) |
|---|---|---|
| Surefire `TestFifoQueueLengthHeap` | Tests run 1, Failures 0, Errors 0 (22.35 s) | `run1/unit/org.apache.hadoop.hbase.ipc.TestFifoQueueLengthHeap.txt` |
| Surefire `TestFifoRpcScheduler` (regression check) | Tests run 1, Failures 0, Errors 0 (4.5 s) | `run1/unit/org.apache.hadoop.hbase.ipc.TestFifoRpcScheduler.txt` |
| L = 1: accepted / rejected / queueSize / execQueue / active; held; release | 1 / 399 / 1 / 0 / 1; 1.002 MiB; 0.002 MiB | `lines-…txt` `O44-U L=1` |
| L = 10 | 10 / 390 / 10 / 8 / 2; 10.010 MiB (band 8.00–14.00); 0.009 MiB | `analyze-unit.txt` |
| L = default (maxQueueLength = 20 = 2 × 10) | 20 / 380 / 20 / 18 / 2; 20.004 MiB (18.00–24.01); 0.002 MiB | `analyze-unit.txt` |
| L = 50 | 50 / 350 / 50 / 48 / 2; 50.007 MiB (48.00–54.01); 0.002 MiB | `analyze-unit.txt` |
| L = 200 | 200 / 200 / 200 / 198 / 2; 200.025 MiB (198.00–204.05); 0.007 MiB | `analyze-unit.txt` |
| Control L = 1000 (not binding) | 400 / 0 / 400 / 398 / 2; 400.039 MiB (398.01–404.10); 0.002 MiB | `analyze-unit.txt` |
| Slope held vs accepted | 1.0001 MiB per call, intercept 0.00, R² 1.000000 (band 0.95–1.05) | `analyze-unit.txt` |
| UC (L = 50, 16 threads × 25) | 50 / 350 / 50 / 48 / 2; transient `queueSize` maximum 51 (recorded only) | `analyze-unit.txt` |
| U0 (L = 0, recorded only) | `start()` threw `IllegalArgumentException` (`ArrayBlockingQueue(0)`) | `analyze-unit.txt` |
| W (discarded warm-up, L = 10) | 10 / 390; release 0.259 MiB (first-arm noise, not banded) | `analyze-unit.txt` |
| Verdict (frozen `analyze.py`) | **Confirmed — caps** (fails: none) | `analyze-unit.txt` |

**Cluster tier** — attempt 2 (freeze 2, used for the verdict). Readings at P (t0+40 s) and P2 (t0+70 s) with 128 × 4 MiB
async puts, retries 0, 4 handlers held by the gate; d`[B` = live-histogram `[B` bytes minus B0; dTotal recorded only.
Files: `run1/cluster/<arm>/` and `run1/cluster/analyze-a8-cluster.txt`.

| Capacity value | Run | Observable (§9d) | Reading | Evidence (file) |
|---|---|---|---|---|
| L = 16 | A | held calls (JMX max over 72 window samples) / client tooBig / pending / final ok / server `callQueueTooBig` Δ | 16 / 112 / 16 / 16 / 112 | `A/samples.txt`, `A/qfill-main.out`, `A/jmx-points.txt` |
| L = 16 | A | d`[B` P / P2 (band 72.00–96.07 MiB); release at DRAIN | 80.01 / 80.01 MiB; +0.04 MiB | `A/mem.txt`, `A/mem-*/histogram-excerpt.txt` |
| L = 40 (default 4 × 10) | D | held / tooBig / pending / ok / server Δ | 40 / 88 / 40 / 40 / 88 | `D/…` |
| L = 40 | D | d`[B` P / P2 (168.00–192.18); release | 180.01 / 176.01 MiB; +0.02 MiB | `D/mem.txt` |
| L = 48 | B | held / tooBig / pending / ok / server Δ | 48 / 80 / 48 / 48 / 80 | `B/…` |
| L = 48 | B | d`[B` P / P2 (200.00–224.21); release | 208.02 / 208.02 MiB; +0.04 MiB | `B/mem.txt` |
| L = 96 | C | held / tooBig / pending / ok / server Δ | 96 / 32 / 96 / 96 / 32 | `C/…` |
| L = 96 | C | d`[B` P / P2 (392.01–416.42); release | 400.02 / 400.02 MiB; +0.02 MiB | `C/mem.txt` |
| L = 1000 | control C1 (cap not binding) | held / tooBig / pending / ok / server Δ | 128 / 0 / 128 / 128 / 0 | `C1/…` |
| L = 1000 | control C1 | d`[B` P / P2 (520.01–544.56); release | 532.03 / 528.03 MiB; +0.04 MiB | `C1/mem.txt` |
| L = 1000, `max.callqueue.size` 128 MiB | control C2 (byte cap binds) | held / tooBig / pending / ok / server Δ; message | 31 / 97 / 31 / 31 / 97; `CallQueueTooBigException` "…max.callqueue.size too small" | `C2/qfill-main.out` |
| L = 1000, byte cap | control C2 | d`[B` P / P2 (132.00–156.14); release | 140.01 / 140.01 MiB; +0.02 MiB | `C2/mem.txt` |
| all arms | validity | RS log `Using FifoRpcScheduler as user call queue; handlerCount=4; maxQueueLength=<L>`, `SimpleRpcServer`, pool off, `-Xmx3g` Parallel GC; `numActiveHandler` = 4 in all 72 samples; `ByteBuffAllocatorPoolAllocationBytes` 0; warm-ups exit 0 | all PASS | `<arm>/rs-scheduler.txt`, `rs-rpcserver.txt`, `rs-cmdline.txt`, `rs-conf-keys.txt` |
| A, D, B, C, C1 | M3 | slope d`[B`(P) vs held calls (band 3.80–4.20 MiB) | 4.0180 MiB per call, intercept 16.44 MiB (≈ the 4 running-call value copies), R² 0.999875 | `analyze-a8-cluster.txt` |
| all arms | dTotal at P (recorded only; D1) | dTotal − d`[B` at P | A 0.3, D 48.3, B 77.6, C 0.2, C1 69.9, C2 0.3 MiB; all ≤ 0.4 MiB at P2 | `analyze-a8-cluster.txt` |

**Attempt 1** (freeze 1; not used for the verdict, `run1/cluster-attempt1/`): every count identical to attempt 2 (A
112/16, D 88/40, B 80/48, C 32/96, C1 0/128, C2 97/31; server deltas equal); d`[B` P / P2: A 84.01 / 80.01, D 176.01 /
176.01, B 212.02 / 208.02, C 400.02 / 400.02, C1 528.03 / 528.03, C2 140.01 / 140.01 MiB; releases ≤ 0.04 MiB;
dTotal at P: A 200.57, D 276.39, B 304.61 MiB.

**Both analysis scripts on both attempts:**

| Attempt | Frozen `analyze.py` (reading `Total`) | `analyze-a8.py` (reading `[B`) |
|---|---|---|
| 1 (freeze 1) | **Partial — caps** (fails: A, D, B M1 at P; M3 slope 2.7606, R² 0.9838) — `cluster-attempt1/analyze-cluster-attempt1.txt` | Confirmed — caps, slope 3.9676, intercept 19.75, R² 0.99992 — `cluster-attempt1/analyze-a8-cluster-attempt1.txt` (script written after these readings) |
| 2 (freeze 2) | **Not confirmed (instrument)** (fails: D, B, C1 M1 at P; M3 slope 4.2303, R² 0.9644) — `cluster/analyze-cluster-frozen-script.txt` | **Confirmed — caps** (fails: none) — `cluster/analyze-a8-cluster.txt` (script frozen before these readings) |

### 4.2 Conclusion and logic

1. **Validity** — valid. Unit: `maxQueueLength` read back equal to L in every arm; 400 dispatches exceed every capped L;
   two handlers blocked (`active` 1–2) [observed: `run1/unit/analyze-unit.txt`]. Cluster: each arm's RS log shows
   `FifoRpcScheduler … maxQueueLength=<L>` and `SimpleRpcServer`; pool off and `ByteBuffAllocatorPoolAllocationBytes`
   0; `-Xmx3g` Parallel GC; 4 handlers held in all 72 window samples; 128 offered > every capped L; warm-ups exited 0
   [observed: `run1/cluster/<arm>/rs-*.txt`, `analyze-a8-cluster.txt` validity rows].
2. **Readings** — Unit: nothing unusual; W's release of 0.259 MiB is the discarded first-arm noise [observed:
   `analyze-unit.txt`]. UC's `queueSize` reached 51 transiently at L = 50 while `accepted` stayed 50 [observed: same] —
   the counter is incremented before the check and decremented on rejection, so it overshoots by the number of racing
   dispatchers, not the accepted count [inferred: `FifoRpcScheduler.java:102-106`]. Cluster: the `Total` reading at P
   is 48–78 MiB high in D, B and C1 and back within 0.4 MiB at P2 (D1) [observed: `analyze-a8-cluster.txt`]; `[B` at
   P in D and C1 is 4 MiB above P2 (one transient `byte[4194304]` from the same text dump, inside the +16 MiB
   allowance) [observed: `D/mem.txt`, `C1/mem.txt`; inferred: A8 mechanism]. C2's held count is 31, as computed from the
   byte cap before the freeze [observed: `C2/qfill-main.out`].
3. **Matched row** — B2g "held calls = min(L, offered); rejected = offered − L; held heap ≈ accepted × S with release
   to baseline; control not capped" (A3 bands): accepted = L exactly at every capped L, held 1.0001 MiB per accepted
   1 MiB call, release ≤ 0.009 MiB, control 400 [observed: `analyze-unit.txt`]. B3g "held calls plateau at L;
   128 − L rejected with `CallQueueTooBigException`; ΔM ≈ L × frame + 4 value copies; release; C1 above every capped
   arm; C2 at 31" (A6 bands, A8 reading): all counts exact, every d`[B` at P and P2 in band, slope 4.018 MiB per call,
   releases ≤ 0.04 MiB [observed: `analyze-a8-cluster.txt`].
4. **Excluded rows** — *Refuted (overshoot)*: no arm held more than L (JMX max = L, client pending = L) [observed].
   *Refuted for memory (flat memory)*: d`[B` 80 → 180 → 208 → 400 MiB tracks L; capped arms below C1 (M4) [observed].
   *Larger slope than one frame per call*: 4.018 MiB per 4 MiB call [observed]. *No release*: ≤ 0.04 MiB [observed].
   *Limit not reached*: 128 > L in every capped arm, rejections counted [observed]. *Control failure*: C1 128 held, 0
   rejected; C2 31 held with the byte-cap message [observed]. *Config not applied*: validity lines [observed].
   *Partial / Not confirmed*: arise only from the `Total` reading (D1); under the `[B` reading no band fails in either
   attempt [observed: both script outputs].
5. **Observed vs. inferred** — the conclusion depends on: (a) D1's mechanism (that the `Total` excess is the report's
   text dump of running Mutate requests, not call-queue memory) [inferred from source; consistent with the excess
   appearing only in `[C`/non-`[B` classes, only at some readings, and gone at P2 with the same held count]; (b) the
   extra 4 MiB per running call is the `ProtobufUtil.toPut` value copy [inferred from source; observed as the 16.44 MiB
   intercept and in the pre-freeze instrument check, 3 held calls → d`[B` 24.0 MiB].
6. **Deviations and gaps** — The cluster verdict rests on A8, a reading change made after attempt 1's readings (owner
   call). The optional NettyRpcServer run (B3h) was not done. JMX `queueSize` bytes, NMT, RSS were recorded only.
7. **Core question** — Usage follows the constraint: the count of dispatched calls (queued + running) never exceeds
   `hbase.ipc.server.max.callqueue.length`, in the scheduler alone (parts 1, 3) and in a RegionServer under a 128-call
   burst (parts 1, 3); every call beyond it is rejected before its frame is queued (part 4). Memory follows the count:
   one request frame per held call plus one value copy per running handler (parts 3, 5), released when the calls
   finish (part 3). So the key caps RPC-queue memory at about L × request size + handlers × value size.

**Conclusion (one line):** B2g / B3g "held calls plateau at L, memory ≈ L × request frame (+ running copies), released" —
**confirmed** at both tiers (cluster under A8, owner call).

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

| Part | Holds? (yes / no) | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | Re-read `run1/unit/analyze-unit.txt` (maxQueueLength per arm), `run1/cluster/D/rs-scheduler.txt`, `rs-cmdline.txt`, `analyze-a8-cluster.txt` validity rows for all six arms. |
| 2. Readings | yes | Re-read `D/mem.txt` (B0 Total 26.6 MB / `[B` 3.8 MB; P 266.1 / 192.6; P2 211.5 / 188.4; DRAIN 27.0 / 3.9) — the `Total` excess at P is not `[B`. |
| 3. Matched row | yes | Per-arm counts and d`[B` re-read in `analyze-a8-cluster.txt` and `A/qfill-main.out`, `C2/qfill-main.out`. |
| 4. Excluded rows | yes | M4 row and C1/C2 rows re-read; both script outputs re-read for both attempts. |
| 5. Observed vs. inferred | yes | D1 mechanism re-traced in `TaskMonitor.java:224-229`, `MonitoredRPCHandlerImpl.java:230-255`; value copy in `ProtobufUtil.java:710/722`, `RSRpcServices.java:3087`; pre-freeze `run1/prefreeze/instcheck/mem.txt` (`[B` 3,778,152 → 28,953,312 B with 3 held). |
| 6. Deviations and gaps | yes | A8 recorded as owner call; Netty run not done. |
| 7. Core question | yes | Follows B1 logic: count plateau at L (unit and cluster), disallow branch observed (client + server counters), memory follows count, release. |

### 5.2 Run 2?

**No** (2026-12-08). Both tiers Confirmed with exact counts and every `[B` band met in two cluster attempts; the only
open point (A8) is a reading choice the owner rules on, which a second run would not settle.

## 6. Run 2 — fresh AI session (optional)

Not done.

## 8. Verdict — AI

Jingsong may overrule any verdict at any time; record an override here with its date and reason.

**Stage-3 estimate:** positive. **Outcome class:** **true positive** (owner call on A8; weak true positive if A8 is
rejected).

**Claim tested:** `hbase.ipc.server.max.callqueue.length` (L) caps the number of RPC calls dispatched to a
`FifoRpcScheduler` (queued + running) at L; calls beyond it are rejected with `CallQueueTooBigException`, so the
request buffers they pin are bounded by about L × request size.

| Tier | Verdict (B2g / B3g row) | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | **Confirmed — caps** (B2g) | caps | run 1 + self-check | 2026-12-08 |
| Cluster | **Confirmed — caps** (B3g; attempt 2 under freeze 2 with A8 — owner call. Frozen `Total` reading: Partial (attempt 1) / Not confirmed (attempt 2)) | caps | run 1 (attempt 2) + self-check | 2026-12-08 |

**Positive control:** not required (positive-estimate file); C1 (cap not binding: 128 held, +532 MiB) and C2 (byte cap
binds: 31 held, +140 MiB) both behaved as predicted.

**Notes for stage 3 and findings.**
- The bound is L × request frame **plus one value copy per running handler** (`ProtobufUtil.toPut` copies a put's value
  out of the aliased protobuf); the case counted one buffer per call (A6).
- The RegionServer report stringifies every running RPC's parameters every 3 s (≈ 30 MiB `char[]` per 4 MiB running
  Mutate) — a heap transient unrelated to this key, relevant to any heap reading with large in-flight requests (D1).
- `queueSize` transiently exceeds L under concurrent dispatch (51 at L = 50); the accepted count never does.
- L = 0 does not mean "unbounded": `start()` throws `IllegalArgumentException`.
- A2/A4 wording "cellScanner over the request buffer" does not apply to single puts (cells travel in the protobuf);
  with FIFO, meta and admin RPCs share the same queue.

**Feedback filed:** section D of `case-amended.md` filled 2026-12-08 (results path, verdicts, class, notes); amendments
A1–A8 in the case file (uncommitted; the coordinator commits).

## Owner ruling (2026-12-08, Jingsong)

A8 accepted (memory reading switched to live [B after attempt 1, every cluster arm re-run); class true positive; retry row 8 closed. Strict reading (frozen Total reading): cluster Not confirmed → weak true positive. Rule for the paper (owner, 2026-12-08, review item 9): report both the strict (literal frozen result) and the lenient (accepted correction) counts.

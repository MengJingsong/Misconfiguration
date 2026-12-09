# hbase.ipc.server.max.callqueue.length-start-maxQueueLength-2--autonomous — stage-4 results  <!-- file: results/hbase.ipc.server.max.callqueue.length-start-maxQueueLength-2--autonomous.md -->

> **Case:** [`hbase.ipc.server.max.callqueue.length-start-maxQueueLength-2--autonomous`](../../../stage3-ai-deep-read/jingsong/cases/hbase.ipc.server.max.callqueue.length-start-maxQueueLength-2--autonomous.md)
>
> **Status:** **Filed 2026-12-08** — unit **Confirmed — caps**; cluster **Confirmed — caps** (attempt 3, run under freeze 3 with amendments A9 and A10; **owner call**: A9 and A10 are runbook fixes made after cluster attempts 1 and 2 had readings). Run 2 not done (§5.2).
>
> **Outcome class:** **true positive** (owner call on A9/A10). Estimate positive; unit: exactly min(100, L) calls accepted at L = 10 (default)/1/5/20/60 and all 100 at L = 200, held heap 1.0001 MiB per accepted 1 MiB call (R² 1.000000), released to ≤ 0.008 MiB; cluster: held calls = L exactly at L = 5/10 (default)/20/60 (80 − L rejected with `CallQueueTooBigException`, server counter equal), live `[B` +56/116/236/716 MiB against +956 MiB uncapped (12.000 MiB per held 8 MiB call, R² 1.000000), released to 0.01 MiB. If the owner rejects A9/A10, the cluster tier stands Partial (attempt 1) and the class is **weak true positive**.
>
> **Agent:** autonomous (the suffix of the case-file stem). In this file, "§9a" means each tier's predictions and conclusions
> table: B2f and B2g for the unit tier, B3f and B3g for the cluster tier, with the frozen bands of amendments A3 (unit) and
> A7 (cluster). "§9b–§9e" means B2a–B2e or B3a–B3e, and the case file's feedback section is its section D, not §10.
> One results file per case file.

**Layout.** HBase, Jingsong's share. This file is in `hbase/stage4-runtime-verification/jingsong/results/`, and the case file
is in `hbase/stage3-ai-deep-read/jingsong/cases/`. Other locations:
- Harness: [`../harness/hbase.ipc.server.max.callqueue.length-start-maxQueueLength-2--autonomous/`](../harness/hbase.ipc.server.max.callqueue.length-start-maxQueueLength-2--autonomous/).
- Raw excerpts: `hbase.ipc.server.max.callqueue.length-start-maxQueueLength-2--autonomous/run1/` (`unit/`, `cluster/` (attempt 3), `cluster-attempt1/`, `cluster-attempt2/`, `diag/`, `prefreeze/`, `FREEZE.txt` / `FREEZE-1.txt` / `FREEZE-2.txt`, `case-amended.FROZEN.md` / `-1.md` / `-2.md`, `known-answer-results.txt`, `copy-source.log`).
- Protocol: [`../../../../stage4-runtime-verification/README.md`](../../../../stage4-runtime-verification/README.md#the-run-protocol).
- Full raw logs: on `pc72` in `/mydata/jingsong-s4-hbase/hbase.ipc.server.max.callqueue.length-start-maxQueueLength-2-run1/` (`unit/`, `cluster/out/<arm>/`, `cluster/cluster-run-arm-<arm>.log`, `cluster/cluster-run-arms.log`), trimmed after the run (§2).

**Clocks.** Session node `pc63` EST; node `pc72` MST = EST − 2 h; HBase, surefire and Maven logs UTC = EST + 5 h; every
reading carries Unix epoch seconds.

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | As filed: sha256 `6e70e05dd62db19fbf0eae3f1df6de2eaa857e6ab5ea1ff551561561014c4ea1` (repo HEAD `30de2bb38`; case last changed in `6a530f087`, 2026-12-07). **Freeze 1** (A1–A8, 2026-12-08 19:21:13 EST, epoch 1796775673): `99a22459660155d2d37a56f1e1bab335ddaad7ca874fc3cebb880b62f21abdb1` — unit tier and cluster attempt 1. **Freeze 2** (+ A9, 19:44:55 EST, epoch 1796777095): `20325b0b73e74a20a0904ab9e5de452a03b0d98bd0460d907e32145558e0f661` — cluster attempt 2. **Freeze 3** (+ A10, 20:15:21 EST, epoch 1796778921): `0b1c790970bb295e04325e9564f22c500ee59615f416d5d1178b50a16fcc2202` — cluster attempt 3 (`run1/case-amended.FROZEN.md`; earlier freezes `case-amended.FROZEN-1.md`, `-2.md`; `FREEZE.txt`, `FREEZE-1.txt`, `FREEZE-2.txt`). `harness/amend.py` + `amend-a9.py` + `amend-a10.py` reproduce freeze 3 byte for byte from the file as filed. |
| **Harness** | [`../harness/hbase.ipc.server.max.callqueue.length-start-maxQueueLength-2--autonomous/`](../harness/hbase.ipc.server.max.callqueue.length-start-maxQueueLength-2--autonomous/): `TestMasterFifoQueueCap.java` (U1, U2, L = 0; `hbase-server`, package `org.apache.hadoop.hbase.ipc`, SmallTests, one ordered `@Test`), `TestMasterFifoQueueCapMini.java` (U3, two mini clusters, MediumTests), `unit-run.sh`, `cluster-run.sh` (precheck / instcheck / arm / arms), `qtest/HoldCreateObserver.java` (master coprocessor, holds `preCreateTable` of `qfill_*` while the release file is absent, then refuses), `qtest/QueueFill.java` (async-admin burst client; `--selftest` classifier), `jmxread.py` (master IPC bean), `analyze.py` (the frozen bands), `known-answer.py` (+ `known-answer/` inputs), `amend.py` (reproduces the amended case file from the file as filed), `fetch.sh` (copies readings to pc63; not an instrument). Uncommitted at run time (md5 in `run1/FREEZE.txt`); the coordinator files it. |
| **Tiers and values** | Unit (B2): U1 `MasterFifoRpcScheduler(conf, 1, 1)`, the general handler blocked, 100 dispatches of 1 MiB "Other" tasks at L ∈ {default (= 1 × 10 = 10), 1, 5, 20, 60} + not-binding control 200, after a discarded warm-up arm; U2 the RegionServerReport path (`Sched(conf, 4, 1)`, key unset and L = 5); U3 a MiniHBaseCluster master (`MasterFifoRpcSchedulerFactory`, 1 general handler, heap allocator, hold coprocessor) with 40 async `createTable` calls of 4 MiB at L ∈ {5, 20}; L = 0 recorded only. Cluster (B3): pseudo-distributed HBase 2.6.7, master on `MasterFifoRpcSchedulerFactory` (handler.count 2, report handler 1 → 1 general handler), Netty heap allocator, `-Xms3g -Xmx3g` G1, hold coprocessor; 80 × 8 MiB async `createTable` per arm at L = 5 (A), key unset → 10 (D), 20 (B), 60 (C), 200 (C1, cap not binding) and 200 + `max.callqueue.size` 200 MiB (C2, byte cap binds). |
| **Audit bottom line** | **Ready after amendments** (A1–A8), 2026-12-08; A9 and A10 added after cluster attempts 1 and 2 (runbook defects D1–D3, owner call, §3) |

### 1.1 Design audit

| Group | Check | Rating (Met / Partly / Not met) | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes | Met | A2 / B1: a count of admitted master calls (queued + running), each pinning its request frame; master heap with the Netty heap allocator. The Estimate line says it caps memory only through count × request size. |
| A. Core question | knob varied, ≥ 3 values incl. default — or another approach, with the reason | Met | B2b: U1 L ∈ {unset → 10, 1, 5, 20, 60, 200}; U3 {5, 20}; B3b: {unset → 10, 5, 20, 60, 200} + byte-cap control. |
| A. Core question | real resource measured, not only the counter (gap named) | Partly → Met | U1 filed `MemoryMXBean…getUsed()` after `System.gc()` (TLAB/eden-granular, orders 16/26) → **A2** (in-JVM live histogram `Total`). U3 measures only the byte operand (named in B2d; the cluster tier measures heap). B3 live-histogram `[B` as filed. |
| A. Core question | usage driven to the limit and past it | Met | U1 100 dispatches > every capped L; U3 40 > 5, 20; B3 80 > 5, 10, 20, 60. |
| B. Logic | each step says what it establishes | Met | B2g/B3g rows and B2h/B3h controls (L = 200 not binding, byte-cap control, release readings, single handler, master-only configuration). |
| B. Logic | prediction stated in numbers or a clear relation | Partly → Met | Counts exact; heap bands approximate ("≈ 10 MiB (8–14)", "k ∈ [1.0, 2.0]") with no stated allowance or instrument resolution, the running call's `toTableDescriptor` copy counted but pool chunks and noise not; U3 bytes and cluster counts depend on retries (up to 2× the counter). **Amended** A3, A7 (counted copies, allowances, exact counts under a one-attempt client). |
| B. Logic | every plausible outcome has a conclusions row with its evidence | Partly → Met | Rows exist for overshoot, flat memory, no release, limit not reached, control failure, setup wrong; no verdict mapping (which miss gives Refuted / Partial / Not confirmed). **Amended** A3, A7. |
| B. Logic | confirmation needs ceiling-follows-knob and direct disallow evidence | Met | Count plateau = L across values; disallow branch: `dispatch` false (U1), `CallQueueTooBigException` "too many items queued" at the client and `exceptions.callQueueTooBig` at the server (`ServerRpcConnection.java:655-664`). |
| B. Logic | alternative explanations and their controls | Met | L = 200 not binding (U1, C1); byte cap binds at 24 (C2); release readings; single general handler; report calls on the other executor (U2). A2/A6 add a discarded warm-up arm per tier/arm. |
| C. Specific | a human can follow it from the intro and §9a | Met | Estimate line, A3 mechanism, B1. |
| C. Specific | an AI can run §9b–§9e without re-deriving the code path | Partly → Met | `mvn … install` (overwrites the shared `~/.m2`), one Small/Medium class for two mini clusters (class timeout), Mockito mocks (retention), synchronous admin client (its `isMasterRunning` checks enter the measured queue), `start`/`restart` via scripts that need ssh, `hbase classpath` is the shaded client classpath, `HBASE_OPTS` unset (CMS conflicts with G1 on JDK 8), `harness.` package. **Amended** A1, A2, A4, A5. |
| C. Specific | knob, values, workload, commands, observables, sampling, stop conditions exact | Partly → Met | Cluster sampling "three readings 10 s apart once stable" and the plateau rule were not pinned to times; JMX caching not handled. **Amended** A6 (fixed timeline, 1-s sampler, window maxima). |
| D. Runnable | harness and environment prerequisites exist or are listed | Met | JDK 8u514, Maven 3.6.3, the node's built 2.6.7 distribution and `~/.m2`, ports free, 125 GiB RAM. |
| D. Runnable | workload arithmetic reaches the limit (data, time, disk, memory) | Met | U1 ≤ 100 MiB in a 2200m fork; U3 ≤ 20 × 4 MiB; cluster largest hold 80 × 8 MiB × k (≤ 2) + 8 MiB ≤ 1.3 GiB in a 3 GiB master heap; client 80 × 8 MiB in 4 GiB; ≈ 3 min per arm; < 2 GB disk. |
| D. Runnable | load-bearing citations spot-checked against the pinned source | Met | `MasterFifoRpcScheduler.java:58-83, 92-109`; `FifoRpcScheduler.java:47-67, 99-118, 249-253`; `MasterFifoRpcSchedulerFactory.java:36-42`; `RpcScheduler.java:32-33`; `RpcServer.java:114, 152-153, 196`; `ServerRpcConnection.java:400-412, 581-591, 655-664`; `CallRunner.java:63-71`; `NettyRpcServer.java:289-318`; `HeapByteBufAllocator.java:34-56` (a *pooled* heap allocator); `NettyRpcFrameDecoder.java:78-103`; `MasterRpcServices.java:704-717`; `HMaster.java:2420-2459, 602-621, 713-721`; `TaskMonitor.java:49-72, 140-155`; `ConnectionImplementation.java:1489-1497`; `RawAsyncHBaseAdmin.java:628-660`; `AsyncConnectionImpl.java:286-317`; `ConnectionRegistryFactory.java:37-40` (ZK registry by default: no registry RPCs to the master). All as cited; the class Javadoc error (factory vs scheduler class name, A1) confirmed. |

**Retained copies and noise counted before the freeze (A3, A7).** Unit U1: one `byte[1 MiB]` (1,048,592 B) plus ≤ 256 B of
objects per accepted task, allowance −2 / +4 MiB, release ±3 MiB. Cluster: one pinned cumulation buffer per admitted call
(capacity frame … 2 × frame; the parameter aliases it, so no second copy while queued); one `byte[S]` copy on the running
call (`ProtobufUtil.toTableDescriptor`); nothing for a rejected call; no periodic text dump of running RPCs on the master
(it never enters the RegionServer report loop; `hbase.taskmonitor.rpc.warn.time` = 0); allowance −8 / +16 MiB per reading
(Netty pool chunks of 4 MiB, histogram noise); frame overhead ε ≤ 4 KiB. C2's admitted count 24 follows from the byte-cap
arithmetic (24 × S′ ≤ 200 MiB < 25 × S′). Histogram `Total`, NMT, VmRSS, `jstat` OU, `numActiveGeneralHandler` and L = 0 are
recorded only. The pre-freeze instrument check (3 held calls, below the limit) read `[B` +32.0 MiB = 3 frames at k ≈ 1.0
plus the running call's copy; the filed k ∈ [1.0, 2.0] was kept.

| # | Recommendation | Applied? (amendment date and commit, or "left for stage 3") | Why |
|---|---|---|---|
| R1 (A1) | Unit runbook: `copy-source.sh` copy; no `mvn install`; two probe classes (Small: U1/U2/L = 0; Medium: U3); online `mvn -Dhadoop.profile=3.0 -pl hbase-server test -Dtest=…`, no `-DargLine`; surefire counts; `TestFifoRpcScheduler` regression check | Applied 2026-12-08, uncommitted (frozen) | `mvn install` overwrites the shared `~/.m2`; two mini clusters exceed a Small class's 3-min timeout |
| R2 (A2) | Unit instruments: `CallRunner` subclasses instead of Mockito mocks; in-JVM live histogram `Total`; discarded warm-up arm W; U3 client = async admin, one attempt per call | Applied 2026-12-08 (frozen) | Mock retention; TLAB-granular `getUsed()`; first-baseline noise (order 7); the synchronous client's `isMasterRunning` checks enter the measured queue |
| R3 (A3) | Unit bands from the counted retained copies; exact U3 outcomes; L = 0 recorded only; verdict mapping | Applied 2026-12-08 (frozen) | No allowance basis or verdict mapping as filed |
| R4 (A4) | Cluster runbook: distribution copy; `HBASE_OPTS=-XX:+UseG1GC`; master chores pushed out; `--internal-classpath`; `qtest` package; `hbase-daemon.sh` start/stop; full restart per arm; ready rule | Applied 2026-12-08 (frozen) | `mvn install`; CMS/G1 conflict; `start-hbase.sh` cannot run here |
| R5 (A5) | Cluster client: async admin, one attempt per call, `tooBigLen`/`tooBigSize` classes, per-call outcome lines | Applied 2026-12-08 (frozen) | As R2; makes the server counter equal the client count |
| R6 (A6) | Fixed timeline (warm-up, B0, t0, P = t0 + 40, P2 = t0 + 70, release t0 + 90, DRAIN), 1-s JMX sampler and window maxima, `[B` reading, recorded-only list; step 10 not run | Applied 2026-12-08 (frozen) | Readings and windows not pinned; JMX caching |
| R7 (A7) | Cluster bands from the counted copies; exact counts; slope/ratio relations; refute and control mapping | Applied 2026-12-08 (frozen) | Filed bands had no allowance and no verdict mapping |
| R8 (A8) | Validity per arm; cleanup | Applied 2026-12-08 (frozen) | A run must show its settings took effect |
| R9 | Class Javadoc of `MasterFifoRpcScheduler` names the scheduler class where the factory class is needed (A1 of the case); the `rsReportExecutor` admission compares against the *general* `maxQueueLength` (A3 step 9) | Left for stage 3 / upstream (recorded in section D) | Not part of the run |
| R10 (A9) | RegionServer `BootstrapNodeManager` poll of the master pushed to 3600 s (`hbase.server.bootstrap.request_master_min_interval.secs`, `…request_master_interval.secs`); validity reads the key from the RegionServer `/conf`; cluster tier restarts (attempt 2) | Applied 2026-12-08 19:45 EST after cluster attempt 1 (freeze 2); **owner call** | D1 (§3): its `getLiveRegionServers` RPC entered the measured general queue |
| R11 (A10) | RegionServer `CompactedHFilesCleaner` pushed to 3600 s (`hbase.hfile.compaction.discharger.interval`); RegionServer `/conf` saved to a file before the validity grep; cluster tier restarts (attempt 3) | Applied 2026-12-08 20:15 EST after cluster attempt 2 (freeze 3); **owner call** | D2 (its `ReportFileArchival` RPC entered the queue) and D3 (the A9 validity check misfired under `pipefail`), §3 |

**Analysis scripts at freeze** (tested on hand-made known-answer inputs, `harness/known-answer/`, output `run1/known-answer-results.txt`):

| File | sha256 | Known-answer inputs | Expected → actual |
|---|---|---|---|
| `analyze.py` | `90900fc688cac644a0b7adad048a1ba803d824ca2c2a410a3e1f6d28c6a7bc83` | `unit-pass/` (incl. an echoed `+ echo O46-U1 …` marker line and a W line) | Confirmed — caps → Confirmed — caps |
| | | `unit-overshoot/` (L = 20 accepted 21) | Refuted (the cap overshoots) → same |
| | | `unit-memflat/` (held ≈ 100 MiB at every capped L) | Refuted for memory → same |
| | | `unit-release-miss/` (L = 20 release +5 MiB) | Partial — caps → same |
| | | `unit-control-miss/` (control L = 200 held 40 MiB) | Not confirmed (instrument …) → same |
| | | `unit-malformed/` (`heldB=abc`) | Not confirmed (invalid setup) → same |
| | | `unit-missing-u3-sample/` (U3 L = 20 with 2 of 3 samples) | Not confirmed (invalid setup) → same |
| | | `unit-u2-miss/` (U2 default returned 30) | Partial — caps → same |
| | | `cluster-pass/` (6 arms; every 17th JMX sample `NA`, `QFILL HOLD_END`, `OUTCOME` and `QFILLRUN` marker lines) | Confirmed — caps → same |
| | | `cluster-overshoot/` (B admits 21) | Refuted (the cap overshoots) → same |
| | | `cluster-memflat/` (C and C1 hold as much as A) | Refuted for memory → same |
| | | `cluster-control-miss/` (C1 Δ`[B` above its band) | Not confirmed (instrument …) → same |
| | | `cluster-release-miss/` (B DRAIN +40 MiB) | Partial — caps → same |
| | | `cluster-malformed/` (B `MEM P bytesB=notanumber`) | Not confirmed (invalid setup) → same |
| | | `cluster-all-na-jmx/` (every JMX sample `NA`, as after a failed read) | Not confirmed (invalid setup) → same |
| `known-answer.py` | `8d20c81c2231a1a988ab07b264b4d66c6a83a2601692ddd99c73bb3aff68247d` | generates the inputs above and checks the verdict prefix | KA ALL OK |
| `jmxread.py` | `6da74080cd2aefa1daa48370460efd3ffa799e183e2a1fc430d54f0edb4f7042` | live check in the pre-freeze instrument check (`run1/prefreeze/instcheck/samples.txt`: `numCallsInGeneralQueue=2`, `numActiveGeneralHandler=1`, `queueSize=25166978` with 3 held) | readings parse; NA lines are skipped by `analyze.py` |
| `QueueFill.java` (`--selftest`, the client's classifier) | md5 `001d1d12641dd6246ee226741f75ac8f` | 6 synthetic exceptions (tooBigLen ×2, tooBigSize, held, other ×2) | SELFTEST ALL OK (`run1/prefreeze/cluster-run-precheck.log`) |

`analyze.py` is unchanged through freezes 2 and 3 (same sha256; `run1/FREEZE.txt`); it gave every verdict below. The changes after the first reading are in the run script `cluster-run.sh` only (frozen copies `harness/cluster-run.FREEZE1.sh`, `cluster-run.FREEZE2.sh`, and `cluster-run.attempt2-diag.sh` = freeze-2 script + D3 fix + the `diag` mode).

**Agreement criteria:** not filled (no run 2, §5.2).

## 2. Environment

| Field | Run 1 | Run 2 (fresh AI session, if done) |
|---|---|---|
| Date | 2026-12-08 (EST): audit and freeze 1 19:00–19:21; unit tier 19:21–19:24; cluster attempt 1 19:24–19:44; attempt 2 19:45–20:05; diagnostic arm 20:07–20:11; attempt 3 20:15–20:35 | not done |
| Node (CloudLab name and type) | `pc72` (hostname `node2`; 40 cores, 125 GiB RAM), node lock owner `jingsong-hbase-s4 o46` (checked by every script; not touched) | |
| OS and kernel (`uname -r`) | Ubuntu 22.04.2 LTS, 5.15.0-203-generic | |
| JDK (`java -version`) | OpenJDK 1.8.0_514 (`JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64` in every script; the node default is 11.0.33) | |
| Ant (`ant -version`) — here Maven | Apache Maven 3.6.3 (online, shared `~/.m2` read only; no `install`) | |
| Local source copy | HBase `rel/2.6.7` copied with `copy-source.sh` to `…-run1/src` (`run1/copy-source.log`); repository HEAD `30de2bb38` | |
| Case-file commit / harness commit | case as filed at `6a530f087` (sha256 `6e70e05d…`); frozen versions uncommitted (§1, `run1/FREEZE.txt`); harness uncommitted (md5 in `run1/FREEZE.txt`, pc63 = pc72) | |
| Storage for node data | `/mydata` (753 GiB, 2 % used) under `/mydata/jingsong-s4-hbase/` only; cluster tier on the built 2.6.7 distribution copied to `…-run1/cluster/hbase` (`hbase-base` / `hbase-2.6.7` untouched) | |
| Full logs (path, outside the repo) | `pc72:/mydata/jingsong-s4-hbase/hbase.ipc.server.max.callqueue.length-start-maxQueueLength-2-run1/` — `unit/`, `cluster/out/<arm>/` (attempt 3), `cluster/attempt1/`, `cluster/attempt2/`, `cluster/diag/`, `cluster/cluster-run-*.log`; trimmed after the run to 21 MB (source copy, distribution copy, data dirs and full histograms removed); nothing left running | |

## 3. Runbook defects

| # | Run | Step (§9b–§9e) | Problem | Fix | Decision (date) | Case-file commit with the fix |
|---|---|---|---|---|---|---|
| D1 | 1, cluster attempt 1 | B3d / A5 / A7 (server Δ `exceptions.callQueueTooBig` = 80 − a) | A background caller used the measured queue: on a cluster with fewer than 10 RegionServers the RegionServer's `BootstrapNodeManager` calls the master's `getLiveRegionServers` every 30–36 s and retries with back-off (`BootstrapNodeManager.java:64-75, 113-157`). With a full queue it was rejected (server Δ A 77, D 72, B 63, C 22 against the client's 75 / 70 / 60 / 20; RegionServer WARN "failed to get live region servers from master … `CallQueueTooBigException`", 2 per arm); with a non-full queue it was admitted and timed out after 60 s (C1 JMX max `numCallsInGeneralQueue` 81 against [79, 80]; WARN "`CallTimeoutException` … `GetLiveRegionServers`"). Every client count, JMX band and memory band held. The frozen `analyze.py` gives **Partial — caps** (`run1/cluster-attempt1/analyze-cluster-attempt1.txt`). Missed by the audit. | **A9**: `conf-rs` sets both bootstrap intervals to 3600 s; validity requires the key in the RegionServer `/conf`. Bands, counts, timeline, verdict mapping and `analyze.py` unchanged. Cluster tier restarted from its beginning (attempt 2, all six arms) under freeze 2. | 2026-12-08 19:45 EST, by this run; **owner call** (fix after a reading) | uncommitted (freeze 2, `run1/case-amended.FROZEN-2.md`); the coordinator files it |
| D2 | 1, cluster attempt 2 | B3d / A7 (same band) | A second background caller: arms restart on the same data dir, so on every third start the RegionServer compacts `hbase:meta`; its `CompactedHFilesCleaner` chore (120 s, `HRegionServer.java:2212`) archives the compacted files about 120 s after start — inside the hold window — and reports them with the master RPC `ReportFileArchival` (`HStore.java:2423-2447`, `HRegionServer.java:4078-4092`), which is rejected silently when the queue is full. Attempt 2: server Δ A 76, B 61 (client 75, 60) in exactly the arms with a meta compaction at start; D, C exact; no bootstrap warning in any arm. A diagnostic arm with the master's `RpcServer` at TRACE (`cluster-run.sh diag`, not a measured arm; `run1/diag/diag-request-headers.txt`) listed every request header: in the hold window only `CreateTable` and one `ReportFileArchival` at 120 s after RegionServer start (server Δ 76 there too). The attempt-1 B excess of 3 = 2 bootstrap rejections + this one (B had a meta compaction). | **A10 (a)**: `conf-rs` sets `hbase.hfile.compaction.discharger.interval` = 3600000; validity requires it. Bands etc. unchanged. Cluster tier restarted (attempt 3, all six arms) under freeze 3. | 2026-12-08 20:15 EST, by this run; **owner call** | uncommitted (freeze 3, `run1/case-amended.FROZEN.md`) |
| D3 | 1, cluster attempt 2 | A8 validity (A9 addition) | The A9 check ran `curl … | grep -q` under `set -o pipefail`; on a match `grep` exits first, `curl` gets SIGPIPE and returns 23, so every attempt-2 arm wrote `INVALID` although the RegionServer `/conf` held 3600 (re-run by hand: rc = 23) and no bootstrap warning appeared. The frozen `analyze.py` gives **Not confirmed (invalid setup)** for attempt 2 (`run1/cluster-attempt2/analyze-cluster-attempt2.txt`). A harness bug introduced with A9. | **A10 (b)**: the RegionServer `/conf` is saved to `rs-conf.xml` and the file is grepped (`run1/cluster/<arm>/rs-conf-keys.txt` keeps the three keys). | 2026-12-08 20:15 EST, by this run; **owner call** | uncommitted (freeze 3) |

## 4. Run 1

**Scope:** unit tier U1 (L = default 10, 1, 5, 20, 60, control 200, after warm-up W), U2 (report path, default and L = 5), U3
(MiniHBaseCluster, L = 5, 20), L = 0 recorded only — under freeze 1. Cluster tier: arms A (L = 5), D (unset → 10), B (20), C (60), C1
(200, not binding), C2 (200 + byte cap 200 MiB), each a full restart, 80 × 8 MiB async `createTable` — attempts 1 (freeze 1), 2 (freeze 2)
and 3 (freeze 3); the readings below are attempt 3 unless marked. Not run: B3 step 10 (direct-allocator arm, A6). **Command log:**
`hbase.ipc.server.max.callqueue.length-start-maxQueueLength-2--autonomous/run1/` (`unit/unit-run-run.log`, `cluster/cluster-arms.out`,
`cluster/cluster-run-arm-<arm>.log`, `cluster-attempt1/`, `cluster-attempt2/`, `diag/`, `prefreeze/`).

### 4.1 Readings

**Unit tier** (`run1/unit/analyze-unit.txt` = frozen `analyze.py unit` on `lines-unit.txt`; surefire: `TestMasterFifoQueueCap` 1 test 0
failures 23.84 s, `TestMasterFifoQueueCapMini` 1 / 0 / 61.17 s, regression `TestFifoRpcScheduler` 1 / 0 / 4.64 s, `mvn-summary-*.txt`)

| Test or assertion | Result | Evidence (file) |
|---|---|---|
| U1 L unset (→ 10): accepted / rejected / queued / held heap / release | 10 / 90 / 10 (9 in executor + 1 running) / 10.002 MiB / 0.002 MiB — PASS | `unit/lines-unit.txt` `O46-U1`, `unit/analyze-unit.txt` |
| U1 L = 1 | 1 / 99 / 1 / 1.008 MiB / 0.008 MiB — PASS | same |
| U1 L = 5 | 5 / 95 / 5 / 5.002 MiB / 0.001 MiB — PASS | same |
| U1 L = 20 | 20 / 80 / 20 / 20.003 MiB / 0.001 MiB — PASS | same |
| U1 L = 60 | 60 / 40 / 60 / 60.007 MiB / 0.001 MiB — PASS | same |
| U1 control L = 200 (> N = 100) | 100 / 0 / 100 / 100.010 MiB / 0.001 MiB — PASS (control and instrument band) | same |
| U1 slope held vs accepted | 1.0001 MiB per accepted 1 MiB call, intercept 0.003 MiB, R² 1.000000 (band 0.8–1.2, ≥ 0.99) — PASS | same |
| U1 warm-up W (discarded) | L = 10: 10 / 90, held 10.26 MiB, release 0.26 MiB (first-baseline noise, as expected) | `unit/lines-unit.txt` `O46-W` |
| U2 report path, key unset (general L = 40, report queue 10) | 11 dispatches returned, the 12th blocked: dispatcher `WAITING` with `CallerRunsPolicy` in its stack, `rsReportQueueSize` 12, report queue 10; after release 30 accepted / 0 rejected — PASS (as B2g "dispatcher blocks at #12") | `unit/lines-unit.txt` `O46-U2` |
| U2 L = 5 (report queue 5) | 5 accepted / 25 rejected, dispatcher never blocked (`TERMINATED`) — PASS | same |
| L = 0 (recorded only) | `MasterFifoRpcScheduler.start()` throws `IllegalArgumentException` (`ArrayBlockingQueue(0)`) | `unit/lines-unit.txt` `O46-U0` |
| U3 L = 5 (MiniHBaseCluster, 40 × 4 MiB) | 3 samples: `numCallsInGeneralQueue` 5, `queueSize` 20,973,441 B (band 20,971,520–21,057,536), pending 5; outcomes held 5 / `tooBig` 35 / other 0; after release 0 / 0 B — PASS | `unit/lines-unit.txt` `O46-U3*`, `unit/lines-u3-config.txt` |
| U3 L = 20 | 20 / 83,893,786 B (band 83,886,080–84,033,536) / 20; held 20 / `tooBig` 20 / 0; after release 0 / 0 B — PASS | same |
| Verdict (frozen `analyze.py`) | **Confirmed — caps** (fails: none) | `unit/analyze-unit.txt` |

**Cluster tier** — attempt 3 (freeze 3). a = admitted calls predicted (min(80, L); C2 24 by the byte cap); S = 8 MiB. Every arm
`VALID` (scheduler line `handlerCount=1; maxQueueLength=L`, `HeapByteBufAllocator`, `-Xmx3g` G1, RegionServer keys at 3600 / 3600000),
warm-up OK, no bootstrap warning, no archival report; evidence `run1/cluster/<arm>/` (`validity.txt`, `master-scheduler.txt`,
`qfill-main.out`, `samples.txt`, `jmx-points.txt`, `mem.txt`, `rs-conf-keys.txt`, `rs-compaction-archival.txt`) and `run1/cluster/analyze-cluster.txt`.

| Capacity value | Run | Observable (§9d) | Reading | Evidence (file) |
|---|---|---|---|---|
| L = 5 | A | client held / `tooBig` (len) / other; pending at t = 40 and 70 | 5 / 75 / 0; 5 and 5 | `A/qfill-main.out` |
| L = 5 | A | JMX max `numCallsInGeneralQueue`; max `queueSize` | 4 (band [4, 5]); 41,944,959 B (band 41,943,040–42,029,056) | `A/samples.txt` |
| L = 5 | A | server Δ `exceptions.callQueueTooBig` | 75 (= 80 − 5) | `A/jmx-points.txt` |
| L = 5 | A | Δ live `[B` at P / P2 / DRAIN | +56.01 / +56.01 / +0.01 MiB (band 40.00–104.04; DRAIN −8…+16) | `A/mem.txt` |
| unset (→ 10) | D | client; JMX queue; `queueSize`; server Δ; Δ`[B` P / DRAIN | 10 / 70 / 0; 9; 83,889,915 B; 70; +116.01 / +0.01 MiB (band 80.00–184.08) | `D/…` |
| L = 20 | B | same | 20 / 60 / 0; 19; 167,779,853 B; 60; +236.01 / +0.01 MiB (band 160.00–344.16) | `B/…` |
| L = 60 | C | same | 60 / 20 / 0; 59; 503,339,488 B; 20; +716.01 / +0.01 MiB (band 480.00–984.47) | `C/…` |
| L = 200 (control, not binding) | C1 | same | 80 / 0 / 0; 79; 671,119,392 B; 0; +956.01 / +0.01 MiB (band 640.00–1304.63) | `C1/…` |
| L = 200 + byte cap 200 MiB (control) | C2 | same (rejections by size) | 24 / 56 (`tooBigSize`) / 0; 23; 201,335,821 B; 56; +284.01 / +0.01 MiB (band 192.00–408.19) | `C2/…` |
| all | A, D, B, C, C1 | Δ`[B`(P) against held calls; ratio C / A; memory follows L | slope 12.0000 MiB per call, intercept −3.99 MiB, R² 1.000000 (band 7.60–16.41, ≥ 0.98); 12.784 (band 8–13); A 56 < C 716 < C1 956 MiB | `analyze-cluster.txt` |
| all | — | recorded only: histogram `Total` Δ(P) | A 56.4, D 116.4, B 236.4, C 716.5, C1 956.6, C2 284.4 MiB (tracks `[B`) | `analyze-cluster.txt` INFO lines |
| Verdict (frozen `analyze.py`) | — | — | **Confirmed — caps** (fails: none) | `cluster/analyze-cluster.txt` |

**Earlier cluster attempts (frozen `analyze.py`, same script):**

| Attempt (freeze) | Verdict | Failing checks | Every other check | Evidence |
|---|---|---|---|---|
| 1 (freeze 1) | Partial — caps (does not settle) | server Δ `callQueueTooBig` A 77 / D 72 / B 63 / C 22 (exp. 75 / 70 / 60 / 20); C1 JMX max queue 81 (band [79, 80]) — D1 (+ D2 in B) | client counts exact in all six arms; Δ`[B` at P A 56.01, D 128.01, B 248.01, C 716.01, C1 956.01, C2 284.01 MiB, all in band; slope 11.89 MiB per call, R² 0.999806; releases 0.01 MiB | `run1/cluster-attempt1/analyze-cluster-attempt1.txt` |
| 2 (freeze 2) | Not confirmed (invalid setup) | `validity.txt` INVALID in all six arms (D3); server Δ A 76 / B 61 (D2) | client counts exact; D, C, C1, C2 server Δ exact; Δ`[B` in band (A 56.01 … C1 956.01, C2 296.01 MiB); slope 11.96 MiB per call, R² 0.999829 | `run1/cluster-attempt2/analyze-cluster-attempt2.txt` |

### 4.2 Conclusion and logic

1. **Validity** — Valid. Unit: each U1/U2 arm printed the `maxQueueLength` it was built with and U3's mini cluster logged
   `Using MasterFifoRpcScheduler … handlerCount=1; maxQueueLength=L` with `NettyRpcServer` [observed: `unit/analyze-unit.txt`,
   `unit/lines-u3-config.txt`]. Cluster attempt 3: every arm `VALID` — scheduler line with the arm's L (unset → 10), heap allocator
   line, `HoldCreateObserver` loaded, `-Xms3g -Xmx3g -XX:+UseG1GC`, byte cap only in C2, RegionServer keys at 3600 / 3600 / 3600000
   [observed: `cluster/<arm>/validity.txt`, `master-scheduler.txt`, `master-rpcserver.txt`, `master-cmdline.txt`, `rs-conf-keys.txt`].
   The limit was reached in every capped arm (`tooBig` > 0 with pending = L) [observed: `qfill-main.out`].
2. **Readings** — Nothing unusual in attempt 3. Δ`[B` = 12·a − 4 MiB in every arm (56, 116, 236, 716, 956, 284), i.e. k = 1.5 per
   8 MiB call [observed: `analyze-cluster.txt`]; the pre-freeze instrument check (3 calls, sequential arrival) read k ≈ 1.0, and attempt
   1 D read 128 MiB (12·a + 8) — both inside the frozen k ∈ [1, 2]. JMX `numCallsInGeneralQueue` reads a − 1 (the running call is not in
   the executor queue), inside its [a − 1, a] band.
3. **Matched row** — Unit B2g row 1: "accepted = min(N, L) for every L, the heap Δ is linear in accepted (≈ S per call), and it returns to
   baseline after release" — accepted 10/1/5/20/60/100, 1.0001 MiB per call, R² 1.000000, releases ≤ 0.008 MiB [observed:
   `unit/analyze-unit.txt`]; with rows "unset → 10 accepted" (10), "U2: dispatcher blocks at #12" (11 returned, the 12th in
   `CallerRunsPolicy`) and "U3: `callQueueSizeInBytes` ≈ L × S and outcomes split L / N − L" (5/35, 20/20) [observed: same]. Cluster B3g
   row 1: "admitted = min(80, L), `/jmx queueSize` ≈ admitted × S′, the [B Δ scales with admitted at a constant k, and it falls back after
   release" — admitted 5/10/20/60/80, `queueSize` = a × (S + ≈ 0.4 KiB), slope 12.000 MiB per call (k 1.50, R² 1.000000), DRAIN +0.01 MiB
   [observed: `analyze-cluster.txt`]; with "unset run admits 10" (D: 10) and the control row "Control admits about 24 and holds about 200 MB
   while L = 200 alone holds about 670 MB" (C2: 24 admitted, `queueSize` 201.3 MB; C1: 671.1 MB) [observed: `C1/`, `C2/samples.txt`].
4. **Excluded rows** — Refuted rows: "accepted grows with N past L, or rejections = 0 with N > L" (unit) and "admitted > L or `tooBig` = 0
   with L < 80" (cluster) — accepted never exceeded L and every capped arm rejected N − L [observed: both analyze files]; U3 "bytes ≫ L × S" —
   bytes within 0.01 % of L × S [observed]. Flat memory rows — unit held 1 → 60 MiB across L, cluster Δ`[B` 56 → 716 MiB, C/A 12.8
   [observed]. "Heap Δ after release ≫ 0" — ≤ 0.008 MiB / 0.01 MiB [observed]. "U2: all 30 dispatched without blocking" — blocked at #12
   [observed]. "Fewer than L admitted / timeouts", "`other` outcomes dominate" — other = 0 everywhere [observed]. "Log line shows
   `SimpleRpcScheduler`" — not seen [observed: `master-scheduler.txt`]. "Control does not cut admission" — C2 cut at 24 [observed]. "Master
   OOM or GC thrash" — the only Full GCs are the instrument's own (`System.gc()` and `Heap Inspection Initiated GC`, 12 per arm), the largest heap 1.0 GB of 3 GB at C1 P [observed: `<arm>/gc-master-excerpt.txt`, `C1/mem.txt`].
5. **Observed vs. inferred** — The conclusion rests on observed readings. Inferred: (i) that the 12 MiB per call is the Netty
   cumulation buffer each queued frame pins (8 MiB frame + one 4 MiB growth step) and that the running call holds its 8 MiB
   `toTableDescriptor` copy instead [inferred: arithmetic 12·(a − 1) + 8 = 12·a − 4 fits all six arms; source `NettyRpcFrameDecoder`,
   `MasterRpcServices.java:706`] — the verdict needs only the frozen k band; (ii) that no other RPC reached the general queue in attempt 3
   [inferred from: server Δ = client count exactly in all six arms, the diagnostic arm's TRACE header list, and no bootstrap warning or
   archival line in any arm].
6. **Deviations and gaps** — The cluster verdict comes from attempt 3, after two runbook fixes made once attempts 1 and 2 had readings
   (A9, A10; owner call). Predictions, bands, timeline and `analyze.py` are unchanged across the three freezes; attempts 1 and 2 failed
   only on the server-counter and validity checks, never on a count, JMX byte or memory band. B3 step 10 (direct-allocator arm) not run
   (A6). The diagnostic arm is not a measured arm and is not analyzed.
7. **Core question** — Usage follows the constraint: the master admits exactly min(N, L) non-report calls (unit U1/U3 and cluster arms
   at L = 1…60 and the default 10), rejects the rest with `CallQueueTooBigException` (parts 3, 4), and the bytes it holds for them —
   `callQueueSizeInBytes` and the live `[B` heap — grow linearly with the admitted count and fall back on release (part 3: 1.0001 MiB per
   1 MiB unit call; 12 MiB per 8 MiB cluster call). The constraint caps memory only through count × request size: the controls show the
   same workload holds 956 MiB uncapped and that the byte cap, not L, binds when it is lower (C2). The RegionServerReport path is bounded by
   its own executor queue plus caller-runs, not by the gate, when the report queue is shorter than the general L (U2).

**Conclusion (one line):** unit B2g row 1 — **confirmed**; cluster B3g row 1 — **confirmed** (attempt 3 under A9/A10, owner call).

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

| Part | Holds? (yes / no) | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | Re-read `cluster/<arm>/validity.txt` (6 × VALID with the arm's L and size), `A/master-rpcserver.txt` (heap allocator, `HoldCreateObserver`), `A/master-cmdline.txt` (`-Xms3g -Xmx3g -XX:+UseG1GC`), `A/rs-conf-keys.txt` (3600, 3600, 3600000), `C/rs-compaction-archival.txt` (cleaner period 3600000 while a meta compaction ran); `unit/lines-u3-config.txt`. |
| 2. Readings | yes | Re-read every arm's `mem.txt` `MEM B0/P/DRAIN` `bytesB` (e.g. A 7,572,952 → 66,302,896 → 7,581,624) and `jmx-points.txt` B0 / DRAIN `callQueueTooBig` (0 → 75, 70, 60, 20, 0, 56); matches the analyze output. |
| 3. Matched row | yes | Re-read `qfill-main.out` SUMMARY lines (held 5/10/20/60/80/24, `tooBig` 75/70/60/20/0/56, other 0) and `unit/lines-unit.txt` `O46-U1`/`O46-U2`/`O46-U3` lines. |
| 4. Excluded rows | yes | As part 3; `gc-master-excerpt.txt` (only instrument-triggered Full GCs: `System.gc()` / heap inspection); `master-scheduler.txt` (MasterFifoRpcScheduler in every arm). |
| 5. Observed vs. inferred | yes | Inference (ii) re-checked against `run1/diag/diag-request-headers.txt` (93 `CreateTable`, 59 `RegionServerReport`, one `ReportFileArchival` at 01:09:44 UTC inside the hold window 01:08:28–01:09:58) and the attempt-1/2 RegionServer logs on the node (warnings and compactions per arm account for every excess, §3). Inference (i) is not needed by the verdict. |
| 6. Deviations and gaps | yes | A9/A10 recorded as owner calls; `analyze.py` sha256 re-computed = freeze value. |
| 7. Core question — the steps from reading to answer follow the audited logic | yes | B1 logic: plateau = L across values (parts 3), direct disallow evidence (client `CallQueueTooBigException` "too many items queued" and server counter), memory linear in admitted with release and controls. |

### 5.2 Run 2?

**No** — decided 2026-12-08. Both tiers settle on observed readings with no failing check; the open point (A9/A10, fixes made after
readings) is a ruling for the owner, which a second run would not settle. The result neither refutes the case nor confirms a bypass.

## 6. Run 2 — fresh AI session (optional)

Not done (§5.2).

## 8. Verdict — AI

**Stage-3 estimate:** positive. **Outcome class:** **true positive** (owner call on A9/A10; **weak true positive** if the owner
rejects them, the cluster tier then standing Partial under attempt 1).

**Claim tested:** B1 — "the number of admitted calls (`queueSize`) equals `min(N, L)` … The master memory those calls pin,
`callQueueSizeInBytes` and the retained `byte[]` heap, grows linearly with `min(N, L)`. Calls beyond L are rejected with
`CallQueueTooBigException` and leave no retained memory."

| Tier | Verdict (for an autonomous file, the B2g / B3g row) | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | **Confirmed — caps** (B2g row 1, with the default, U2 and U3 rows) | caps | run 1 + self-check | 2026-12-08 |
| Cluster | **Confirmed — caps** (B3g row 1, with the default and control rows; attempt 3 under freeze 3 with A9/A10 — owner call. Frozen script on attempt 1: Partial; attempt 2: Not confirmed (invalid setup, D3)) | caps | run 1 (attempt 3) + self-check | 2026-12-08 |

**Findings beyond the claim** (for section D):
- Two RegionServer background RPCs land in the master's *general* executor and count against L: `BootstrapNodeManager`
  `getLiveRegionServers` every 30–36 s on clusters with < 10 RegionServers, and `ReportFileArchival` from the
  `CompactedHFilesCleaner` 120 s after a compaction. Under a full queue they are rejected silently (archival) or with a WARN
  (bootstrap); under a busy handler they time out after 60 s.
- With the Netty heap allocator, each admitted 8 MiB `CreateTable` pins about 12 MiB of heap (k ≈ 1.5) under a burst; about 8 MiB
  (k ≈ 1.0) when calls arrive one by one (pre-freeze check).
- The RegionServerReport executor's admission compares against the general `maxQueueLength` while its queue holds only
  `rsRsreportMaxQueueLength`; with the default (40 vs 10) the 12th report runs on the dispatching thread (`CallerRunsPolicy`) and blocks it.
- `hbase.ipc.server.max.callqueue.length` = 0 makes `MasterFifoRpcScheduler.start()` throw `IllegalArgumentException`.
- The `MasterFifoRpcScheduler` class Javadoc names the scheduler class where the factory class must be configured.

**Feedback filed:** the case file's section D "Stage-4 feedback" filled (2026-12-08, uncommitted; the coordinator files it); sections
B2/B3 amended by A1–A10 (frozen copies in `run1/`).

## Owner ruling (2026-12-08, Jingsong)

A9/A10 accepted (runbook fixes silencing RegionServer background RPCs to the master, made after readings; every cluster arm re-run, frozen analyze.py unchanged); class true positive; retry row 11 closed. Strict reading (attempt-1 frozen result): cluster Partial → weak true positive. Rule for the paper (owner, 2026-12-08, review item 9): report both the strict (literal frozen result) and the lenient (accepted correction) counts.

# hbase.client.max.submit.heapsize-canTakeRow-maxHeapSizeSubmit--autonomous — stage-4 results  <!-- file: results/hbase.client.max.submit.heapsize-canTakeRow-maxHeapSizeSubmit--autonomous.md -->

> **Case:** [`hbase.client.max.submit.heapsize-canTakeRow-maxHeapSizeSubmit--autonomous`](../../../stage3-ai-deep-read/jingsong/cases/hbase.client.max.submit.heapsize-canTakeRow-maxHeapSizeSubmit--autonomous.md)
>
> **Status:** verdict filed (2026-12-08): audited and frozen 01:37:27 EST; unit tier 01:37:35–01:38:02 EST; cluster tier run of record
> 01:42:54–01:52:07 EST (after attempt 1, 01:38:16–01:42:16 EST, was set aside for one harness defect, §3); self-checked; no run 2.
> Clocks: session node `pc63` EST; node `pc99` MST = EST − 2 h; HBase logs UTC = EST + 5 h.
>
> **Outcome class:** **true positive**: estimate `positive`; unit Confirmed — caps and cluster Confirmed — caps only on some paths
> (bypass). Every `BufferedMutator` submit stopped at exactly ceil(C/h) rows (one `END` each) and its request followed C ×4 per step
> (1.03 / 4.08 / 16.3 / 65.3 MB at C = 1 / 4 / 16 / 64 MiB, client and RegionServer alike), while `Table.put(List)` sent 20.1 MB in one
> call at C = 1 MiB.
>
> **Agent:** autonomous (the suffix of the case-file stem). "§9a" below means each tier's predictions and conclusions table: B2f and B2g
> (unit), B3f and B3g (cluster), as amended A3 and A6; "§9b–§9e" means B2a–B2e or B3a–B3e; and the case file's feedback section is its
> section D, not §10. One results file per case file.

**Layout.** HBase, Jingsong's share: this file is in `hbase/stage4-runtime-verification/jingsong/results/`; the case file is in
`hbase/stage3-ai-deep-read/jingsong/cases/`; the harness is in
[`../harness/hbase.client.max.submit.heapsize-canTakeRow-maxHeapSizeSubmit--autonomous/`](../harness/hbase.client.max.submit.heapsize-canTakeRow-maxHeapSizeSubmit--autonomous/);
raw excerpts are in `hbase.client.max.submit.heapsize-canTakeRow-maxHeapSizeSubmit--autonomous/run1/`; the protocol is
[`../../../../stage4-runtime-verification/README.md`](../../../../stage4-runtime-verification/README.md#the-run-protocol); the node is described in
[`../environment.md`](../environment.md).

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | Autonomous file, committed in `c470c27c5`; repository HEAD `01a9ec90d` at session start and `94111fb6e` at the freeze (the case file is unchanged between them). sha256 as filed: `63de84e40881ef1ac07741eef6d8a1bbeb91531137acae3a4ee4a277b93add61`. After the audit's amendments A1–A6, frozen **2026-12-08 01:37:27 EST** (06:37:27 UTC; 23:37:27 MST on the node), before any harness run or reading, the whole-file sha256 is **`8996a5f1f02bdc74489dff3d1eef89aad04a16ef45106f45940c3e5d9d0eb072`** (read-only copy `run1/case-amended.FROZEN.md`, `run1/FREEZE.txt`). Before the freeze only `HCalc` (the workload input h = `Put.heapSize()`, `run1/hcalc.txt`) and a `test-compile` parse check of the unit test (`run1/precheck-test-compile.txt`) ran. A7 (a dated runbook fix after cluster attempt 1, predictions unchanged) and section D were added after the freeze, so the final file's hash differs. |
| **Harness** | [`../harness/hbase.client.max.submit.heapsize-canTakeRow-maxHeapSizeSubmit--autonomous/`](../harness/hbase.client.max.submit.heapsize-canTakeRow-maxHeapSizeSubmit--autonomous/): `TestSubmitHeapSizeCap.java` (the filed test skeleton plus `CountingController`, `CONF`/`ENV`/`DONE` lines and the A3 assertions), `unit-run.sh`; `SubmitCapProbe.java` (the filed probe plus `CONF`/`MUTATOR`/`REQVALUES`/`ACTVALUES` lines), `CapAdmin.java` (table set-up, A5), `cluster-run.sh`, `defect1-jmx-cache.diff`; `analyze.py` (the frozen bands); `HCalc.java` (pre-freeze h). md5 sums at the freeze: `run1/harness-md5.txt`; after the defect-1 fix: `run1/harness-md5-final.txt` (only `cluster-run.sh` changed, plus the new diff). Uncommitted at run time; the coordinator files them. |
| **Tiers and values** | Unit (B2): C ∈ {1, 4, 16, 64 MiB} with the other caps lifted (U1–U4), U0 the switch itself, U5 one oversize Put, U6/U7 4 servers with the per-request defaults at C = 8 / 64 MiB, U8 all defaults, U9a/b write-buffer control W = 2 / 8 MiB. Cluster (B3): HBase 2.6.7 pseudo-distributed on local FS; K1–K4 C ∈ {1, 4, 16, 64 MiB}, K5 C = 64 MiB with per-request defaults, K6a/b write-buffer control, K7 `Table.put(List)` bypass, K8a/b/c two RegionServers at C = default (4 MiB) / 64 MiB / 1 MiB. |
| **Audit bottom line** | **Ready after amendments**, 2026-12-08 |

### 1.1 Design audit

| Group | Check | Rating (Met / Partly / Not met) | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes | Met | A2/B1: the summed `Mutation.heapSize()` of one submit, and the multi-RPC request bytes the client builds and the RegionServer buffers per call. |
| A. Core question | knob varied, ≥ 3 values incl. default — or another approach, with the reason | Met | B2b/B3b: 1, 4 (default), 16, 64 MiB in both tiers; the default also in U8/K8a. |
| A. Core question | real resource measured, not only the counter (gap named) | Met | Unit reads the operand (named in B2d). Cluster reads the bytes actually written per call (client) and the RegionServer's `RequestSize`/`receivedBytes`, i.e. the per-call request buffer; buffer lifetimes are named as not observable (B3d.3). |
| A. Core question | usage driven to the limit and past it | Met | 268 MB of Puts per run, ≥ 4·C at 64 MiB; all sending inside `flush()` with W = 512 MiB / 1 GiB. |
| B. Logic | each step says what it establishes | Met | B2g/B3g rows and B2h/B3h controls. |
| B. Logic | prediction stated in numbers or a clear relation | Partly → Met | B2f/B3f used h ≈ 10,290 and "≈" values; with the real h = 10,336 the filed submit counts 64/16/4 are wrong (65/17/5), and B3f's bands relied on a w measured in K1. **Amended** (A2, A3, A6): exact values from the printed h and a source bound on bytes per action. |
| B. Logic | every plausible outcome has a conclusions row with its evidence | Partly → Met | B2g/B3g had no verdict words and no Invalid/Not-confirmed rows. **Amended** (A3, A6). |
| B. Logic | confirmation needs ceiling-follows-knob and direct disallow evidence | Partly → Met | The filed recorder saw only the rows a submit took, not the `END` arm. **Amended** (A1): a delegating `CountingController` counts the `ReturnCode`s per submit. |
| B. Logic | alternative explanations and their controls | Met | U9/K6 write-buffer control, U7/U8/K5/K8b per-request masking, Δ`receivedBytes` conservation, idle baseline, `CONF` lines. |
| C. Specific | a human can follow it from the intro and §9a | Met | Estimate line, A3, B1. |
| C. Specific | an AI can run §9b–§9e without re-deriving the code path | Partly → Met | `$HOME` paths, `mvn install`, a full cluster build, `start-hbase.sh` (needs ssh to localhost) and a probe that cannot compile against `hbase classpath` (shaded `com.codahale.metrics`). **Amended** (A1, A4, A5). |
| C. Specific | knob, values, workload, commands, observables, sampling, stop conditions exact | Partly → Met | U5's "1 MB" value size, the K8 region move (balancer, truncate re-assignment), retry handling. **Amended** (A2, A5). |
| D. Runnable | harness and environment prerequisites exist or are listed | Met | JDK 8 `1.8.0_514`, Maven 3.6.3, `~/.m2` 2.6.7 artifacts and the built distribution on `pc99` (environment.md). |
| D. Runnable | workload arithmetic reaches the limit (data, time, disk, memory) | Met | 268 MB per run; 2 GiB surefire heap; daemons 2 GiB; ≤ 1.9 GB of HFiles over the tier (truncated between runs). |
| D. Runnable | load-bearing citations spot-checked against the pinned source | Met | `SimpleRequestController.java:80-85,137-138,166-193,215-221,317-345,413-447,470-518`, `AsyncProcess.java:194,228-326`, `BufferedMutatorImpl.java:99-150,189-207,263,288-313,435-477`, `AsyncRequestFutureImpl.java:245-246`, `NettyRpcDuplexHandler.java:84-106`, `AbstractRpcClient.java:417-424`, `MetricsConnection.java:203-224,552,812-817`, `RequestControllerFactory.java:37-40`, `bin/hbase:233-320`, `bin/local-regionservers.sh`, root `pom.xml:728-743`. All as cited, except that `hbase classpath` is shaded (A4). |

**Retained copies counted before the freeze (A3, A6).** The unit tier reads the checker's own operand, so no copy enters it. In the cluster
tier the quantity is per-call request bytes: the client's cell block (r × 10,031 B, a Netty buffer) and the RegionServer's request buffer
(the call size). The Puts themselves stay in the write buffer (W = 512 MiB, outside this cap by design) and the memstore copies are outside
it too; no heap total is banded. **Source-traced nondeterminism:** the per-region task counter is decremented after `waitUntilDone()`
returns (`AsyncRequestFutureImpl.java:245-246`), so a back-to-back submit can SKIP a still-busy region's first rows; A6 allows +2/+4
calls and per-server imbalance in K8 (the per-submit total is unchanged). **Noise allowance:** none for counts; ±1% framing on bytes.

| # | Recommendation | Applied? (amendment date and commit, or "left for stage 3") | Why |
|---|---|---|---|
| R1 (A1, A4) | Node paths, per-case source copy, no `install`, distribution copy, `hbase-daemon.sh` instead of `start-hbase.sh`, probe compiled against `hbase --internal-classpath classpath`, surefire counts | Applied 2026-12-08, uncommitted (frozen sha256 above) | The filed paths/builds do not fit the node or break the shared `~/.m2`; ssh to localhost fails; the shaded client relocates `com.codahale.metrics` |
| R2 (A1) | `stubOnly` mocks; `CountingController` for direct `END` evidence; `CONF`/`ENV` lines | Applied 2026-12-08 | Mockito recording retains ~1 M invocations in U7/U8; disallow evidence; confirm the JVM and the configured limits from inside |
| R3 (A2) | Exact h = 10,336 (pre-freeze `HCalc`); U5 value = 1,048,576 B | Applied 2026-12-08 | The filed counts were off by one; the U5 value was ambiguous |
| R4 (A3, A6) | Exact predictions and verdict rows; U7/U8/K5/K8b/K7 as trace checks (they test A3.7 or the bypass, not B1) | Applied 2026-12-08 | Bands only on quantities the claim needs (order-3 lesson) |
| R5 (A5) | Table set-up via the Admin API, balancer off, placement re-checked after every truncate; one repeat on pushback/retries | Applied 2026-12-08 | Shell parsing is fragile; create/truncate assign the regions freely (all three placed them on the opposite servers, §4.1) |
| R6 (A6) | Count the task-counter race; drop "w measured in K1" | Applied 2026-12-08 | Source shows the window; predictions must not depend on a reading |
| R7 | A1's "Default" should note that the default C equals the per-request default, so on one RegionServer the key never ends a submit (A3.7 says so; the estimate line says so) | Left for stage 3 (confirmed as a finding, §8) | Wording |

**Agreement criteria:** not filled (no run 2, §5.2).

## 2. Environment

| Field | Run 1 |
|---|---|
| Date | 2026-12-08 (EST on the session node `pc63`; node clock MST = EST − 2 h; HBase logs UTC) |
| Node (CloudLab name and type) | `pc99` (`node4.jason92-326665`), 32 cores, 125 GiB RAM, `/mydata` 753 GB local disk |
| OS and kernel (`uname -r`) | Ubuntu 22.04.2 LTS, `5.15.0-203-generic` |
| JDK (`java -version`) | OpenJDK `1.8.0_514` (`/usr/lib/jvm/java-8-openjdk-amd64`) for surefire, the daemons, the client and `javac` |
| Maven (`mvn -v`) | Apache Maven 3.6.3, online, `-Dhadoop.profile=3.0` |
| Local source copy | `copy-source.sh pc99:<R>/src` from `systems/hbase/source/` (`rel/2.6.7`) at repository `01a9ec90d`. Distribution: copy of `/mydata/jingsong-s4-hbase/hbase-2.6.7` (built 2026-12-07, Hadoop 3.4.3 client jars); the probe runs on the unshaded `lib/*.jar` (`bin/hbase <class>`). |
| Case-file commit / harness commit | `c470c27c5` (as filed) plus amendments A1–A7 (uncommitted; frozen sha256 in §1) / harness uncommitted |
| JVMs | Surefire: `maxHeap=2051014656`, PS Scavenge / PS MarkSweep (`run1/unit/unit-lines.txt`, ENV). Daemons (ZooKeeper, HMaster, RegionServer, second RegionServer): `-Xmx2g -XX:+UseConcMarkSweepGC` (`run1/cluster/cluster-run.log`). Client: `-Xmx2g`, Parallel GC. |
| Storage for node data | `/mydata` local disk; ports 2181/16000/16010/16020/16021/16030/16031 (free at start, `cluster-run.log`) |
| Full logs (path, outside the repo) | `pc99:/mydata/jingsong-s4-hbase/hbase.client.max.submit.heapsize-canTakeRow-maxHeapSizeSubmit-run1/` (trimmed to 2.1 MB: `unit/` with the surefire reports, `cluster/{out,logs,conf,pids}`, `cluster-attempt1/`, `harness/`, `hcalc/`). The small files are copied to `run1/` here. |

## 3. Runbook defects

| # | Run | Step (§9b–§9e) | Problem | Fix | Decision (date) | Case-file commit with the fix |
|---|---|---|---|---|---|---|
| 1 | cluster attempt 1 (01:38:16–01:42:16 EST) | B3d.2 / A5, RegionServer JMX snapshots | `/jmx` values are refreshed only about every 10 s (metrics-source cache). The `AFTER` snapshot, 2 s after a 5–9 s client run, still showed pre-run values in K1 and K8b (Δ`receivedBytes` = 0) and partial values elsewhere; K8c's `BEFORE` read came back empty. The conservation C row therefore failed in 8 runs (`run1/cluster-attempt1/readings-attempt1.txt`). Every client-side reading (all 26 V rows and 10 T rows) was in band. | Wait 15 s before `BEFORE`, keep the poller 15 s past the client's exit before `AFTER`, retry an empty `/jmx` answer (`harness/defect1-jmx-cache.diff`); case file A7 (dated). | 2026-12-08 01:44 EST; predictions and conclusions unchanged; the tier restarted | none (harness and A7 only) |

The verdict uses the **run of record (attempt 2, 01:42:54–01:52:07 EST)**, `run1/cluster/`. Attempt 1 ran the same frozen design and gave
the same client values in every run except K8c's per-call spread (§4.2 part 2); it is supporting, not a substitute. No prediction or band
was changed after any reading.

## 4. Run 1

**Scope:** the unit tier (11 tests: U0–U9b) and the cluster tier K1–K8c as amended. **Command logs:**
`hbase.client.max.submit.heapsize-canTakeRow-maxHeapSizeSubmit--autonomous/run1/unit/unit-run.log`,
`hbase.client.max.submit.heapsize-canTakeRow-maxHeapSizeSubmit--autonomous/run1/cluster/cluster-run.log`. Readings checked by
`harness/analyze.py` against the frozen bands: `run1/unit/readings-unit.txt`, `run1/cluster/readings-cluster.txt`.

### 4.1 Readings

**Unit tier.** h = 10,336 B, N = 26,000. Surefire: `Tests run: 11, Failures: 0, Errors: 0, Skipped: 0` (`run1/unit/mvn-test.log`). Values from
`run1/unit/unit-lines.txt`; "pred" is A3's exact value. Band checks: V 33/33, C 17/17, T 10/10 (`run1/unit/readings-unit.txt`).

| Test or assertion | Result | Evidence (file) |
|---|---|---|
| ENV | java 1.8.0_514, maxHeap 2,051,014,656, PS Scavenge / PS MarkSweep | `run1/unit/unit-lines.txt` |
| U0 (C = 1 MiB, the switch at `:173` directly) | `INCLUDEx102 ENDx98` (pred `INCLUDE`×102, `END`×98); first `END` at call 102 | same |
| U1 (C = 1,048,576) | 255 submits (pred 255); every full submit 102 rows, heap 1,054,272 ∈ [C, C+h), `end=1`; last 92 rows, `end=0` | same |
| U2 (4,194,304) | 65 (pred 65); full 406 rows, heap 4,196,416, `end=1`; last 16 | same |
| U3 (16,777,216) | 17 (pred 17); full 1,624 rows, heap 16,785,664, `end=1`; last 16 | same |
| U4 (67,108,864) | 5 (pred 5); full 6,493 rows, heap 67,111,648, `end=1`; last 28 | same |
| U1–U4 scaling | max heap 1,054,272 / 4,196,416 / 16,785,664 / 67,111,648; ratios 3.98, 4.00, 4.00 | `run1/unit/readings-unit.txt` |
| U5 (big Put first, C = 1 MiB) | submits (1 row, heap 8,389,528 = the big Put, `end=1`), (102, `end=1`), (98, `end=0`) | `run1/unit/unit-lines.txt` |
| U6 (C = 8 MiB, 4 servers, per-request defaults) | 33 (pred 33); full 812 rows, heap 8,392,832, 4 servers, maxServerHeap 2,098,208 (= 203·h, ≤ 4 MiB), `end=1`; last 16 | same |
| U7 (C = 64 MiB, 4 servers; T) | 17; full 1,620 rows, heap 16,744,320 < C, maxServerHeap 4,186,080, `end=0`, `skip` 24,380 in the first submit | same |
| U8 (all defaults, 1 server; T) | 65; full 405 rows, heap 4,186,080 < 4 MiB, `end=0` in every submit; `CONF` shows 4 MiB / 4 MiB / 2048 | same |
| U9a / U9b (W = 2 / 8 MiB; control) | 41 / 11 submits; full 203 / 812 rows, heap 2,098,208 / 8,392,832 ∈ (W, W+h]; last 40 / 40 | same |
| `CONF` lines | every run's live controller holds the configured `maxHeapSizeSubmit`, per-request heap and rows | same |

**Cluster tier** (run of record). h = 10,336 printed by every probe. Files under `run1/cluster/`. Band checks: V 26/26, C 42/42, T 10/10
(`readings-cluster.txt`). Idle 60 s: Δ`RequestSize_num_ops` 0, Δ`receivedBytes` 0 (`idle-16030.txt`).

| Capacity value | Run | Observable (§9d) | Reading | Evidence (file) |
|---|---|---|---|---|
| C = 1 MiB | K1 | multiCalls / actionsMax / calls with 102 actions / reqMax | 255 / 102 / 254 (the other: 92) / 1,026,215 B (0.979 C) | `k1.out` |
| C = 1 MiB | K1 | RegionServer Δ`receivedBytes`, Δops, polled `RequestSize_max` | 261,585,662 / 256 / 1,026,215 | `k1.jmx`, `k1.poll` |
| C = 4 MiB | K2 | multiCalls / actionsMax / calls of 406 / reqMax | 65 / 406 / 64 (other: 16) / 4,084,733 (0.974 C) | `k2.out` |
| C = 4 MiB | K2 | RS Δbytes / Δops / polled max | 261,584,815 / 67 / 4,084,733 | `k2.jmx`, `k2.poll` |
| C = 16 MiB | K3 | multiCalls / actionsMax / calls of 1,624 / reqMax | 17 / 1,624 / 16 (other: 16) / 16,339,033 (0.974 C) | `k3.out` |
| C = 16 MiB | K3 | RS Δbytes / Δops / polled max | 261,586,239 / 19 / 16,339,033 | `k3.jmx`, `k3.poll` |
| C = 64 MiB | K4 | multiCalls / actionsMax / calls of 6,493 / reqMax | 5 / 6,493 / 4 (other: 28) / 65,326,042 (0.973 C) | `k4.out` |
| C = 64 MiB | K4 | RS Δbytes / Δops / polled max | 261,586,551 / 7 / 65,326,042 | `k4.jmx`, `k4.poll` |
| K1–K4 | — | reqMax ratios | 3.98, 4.00, 4.00; bytes per action at the largest call 10,060.9–10,061.0 (cell block 10,031) | `readings-cluster.txt` |
| C = 64 MiB, per-request defaults | K5 (T) | multiCalls / actionsMax / reqMax | 65 / 405 / 4,074,672 (the per-request cap, not C) | `k5.out` |
| W = 4 MiB / 16 MiB (C = 1 GiB) | K6a / K6b (control) | multiCalls / actionsMax / reqMax | 21 / 406 / 4,084,733 and 6 / 1,624 / 16,339,033 | `k6a.out`, `k6b.out` |
| C = 1 MiB, `Table.put(List)` | K7 (T, bypass) | multiCalls / actionsMax / reqMax; RS polled max | 1 / 2,000 / 20,121,969 B (19.2 × C); RS 20,121,969 | `k7.out`, `k7.poll` |
| C = 4 MiB (default), 2 RS | K8a | multiCalls / per-call actions / reqMax; RS shares | 130 / 128 calls of 203 + 2 of 8 / 2,042,415; Δbytes 130,796,042 + 130,795,739 (50/50) | `k8a.out`, `k8a.jmx` |
| C = 64 MiB, 2 RS | K8b (T) | multiCalls / actionsMax, median / reqMax | 66 / 405, 405 / 4,074,737 (per-request cap per server) | `k8b.out` |
| C = 1 MiB, 2 RS | K8c | multiCalls / per-call actions / reqMax | 510 / 508 calls of 51 + 2 of 46 / 513,156; RS 50/50 | `k8c.out`, `k8c.jmx` |
| all | all | validity | every client exit 0, `MUTATOR …BufferedMutatorImpl`, 0 retry/exception lines, every call sampled and Σ actions = n; 0 RegionServer pushback lines and 0 `ERROR` in both RegionServer logs; region placement `''` → 16020, `b` → 16021 before each K8 run (the create and both truncates had put the two regions on the opposite servers; `CapAdmin` moved them back each time) | `k*.out`, `cluster-run.log`, `admin-*.out` |
| all | teardown | node state | `java left: []`, `ports left: []` | `cluster-run.log` |

### 4.2 Conclusion and logic

**Unit tier**

1. **Validity:** valid. 11 of 11 tests ran and passed [observed: `run1/unit/mvn-test.log`]. The surefire JVM is JDK 8, Parallel GC, 2 GB
   [observed: ENV line]. Every run's live controller holds the configured limits, so the caps lifted in U1–U5/U9 really were lifted and
   U8 ran on the defaults [observed: `CONF` lines]. h = 10,336 as frozen [observed: `CONF`, `U0`].
2. **Readings:** nothing unusual. All 33 V, 17 C and 10 T checks equal the frozen exact values [observed: `readings-unit.txt`].
3. **Matched row (A3):** "Confirmed — caps". U0 is `INCLUDE`×102 then `END`×98. U1–U4 full submits take exactly ceil(C/h) rows with heap in
   [C, C+h) and one `END` each, the counts are 255/65/17/5, and the max heap rises ×4 per step. U5 sends the oversize Put alone (8.39 MB at
   C = 1 MiB, the one-mutation overshoot) and then 102 + 98. U6 ends each submit at 8 MiB across 4 servers (2.10 MB per server). U9
   follows W [observed: `unit-lines.txt`].
4. **Excluded rows:** *Refuted*: no full submit reached C + h, rows follow ceil(C/h) (not flat), every full U1–U4 submit has `end=1`.
   *Not confirmed*: no full U1–U4 submit below C. *Invalid*: the `CONF` lines match and U9 follows W [observed: same].
5. **Observed vs. inferred:** nothing the verdict needs is inferred: the `END` arm is counted directly (`end=`), and the submitted heap is
   the recorder's sum over the rows it received.
6. **Deviations and gaps:** `CountingController` wraps the real checker (A1); it only counts. No RPC is sent (named in B2d). U7/U8 are
   trace checks; both held (the per-request cap binds first, `end=0` everywhere).
7. **Core question:** the summed heap of every submit stops at the first row after it reaches C (ceil(C/h) rows, overshoot < h), follows C
   ×4 per step, and only the `END` arm at `:173` ends it; with C lifted the same recorder follows W. **The constraint caps the submitted
   heap.**

**Conclusion (one line):** A3 row "Confirmed — caps", confirmed.

**Cluster tier**

1. **Validity:** valid. ZooKeeper, HMaster and one RegionServer came up (`-Xmx2g`, CMS); the second RegionServer joined for K8
   [observed: `cluster-run.log`]. The daemon `hbase-site.xml` has only `hbase.cluster.distributed`, `hbase.tmp.dir`,
   `hbase.unsafe.stream.capability.enforce`, `hbase.rootdir` and `hbase.zookeeper.property.dataDir` [observed: `run1/cluster/hbase-site.xml`;
   the script's "hbase.client.max keys in daemon conf: 3" counted the run-folder name inside three path values]. Every probe printed
   the keys it set, `BufferedMutatorImpl` (bm runs), h = 10,336 and exited 0 with no retry or exception line; no RegionServer pushback
   [observed: `k*.out`, `cluster-run.log`]. All data arrived: Δ`receivedBytes` 261.58–261.61 MB for every 26,000-Put run whatever C,
   82.1 MB for 8,160, 20.1 MB for 2,000 [observed: `k*.jmx`, `readings-cluster.txt`].
2. **Readings:** every V, C and T band holds (26/42/10) [observed: `readings-cluster.txt`]. The client's per-call request sizes and the
   RegionServer's polled `RequestSize_max` are equal to the byte (K1–K4, K8a–c) [observed: `k*.out`, `k*.poll`]. Attempt 1 gave the same
   client values in every run, except that its K8c had two submits split 41/61 and two 48/54 between the servers instead of 51/51 (sum
   102 each, `cluster-attempt1/k8c.out`): the task-counter race A6 counted; the run of record had none.
3. **Matched row (A6):** "Confirmed — caps". K1–K4 actionsMax = 102 / 406 / 1,624 / 6,493 = ceil(C/h), with all but the last call at
   exactly that count; multiCalls 255 / 65 / 17 / 5 (no race split); reqMax 1.03 / 4.08 / 16.34 / 65.33 MB, inside [0.95 C, 1.01 (C+h)],
   ×4 per step; the RegionServer's largest request equals reqMax and never exceeds 1.01 (C+h). With two RegionServers under the defaults
   each submit is split 203 + 203 rows (2.04 MB per call, K8a), and at C = 1 MiB 51 + 51 (0.51 MB, K8c), so the submit cap binds across
   servers. K6 follows W (406 / 1,624 rows) [observed: `k*.out`, `k*.poll`].
4. **Excluded rows:** *Refuted*: reqMax rises with C and stays ≤ 1.01 (C+h) at the client and the RegionServer; K8c per call follows
   C/2. *Not confirmed*: counts, medians and lower byte bounds are all in band. *Invalid*: K6 follows W, `CONF`/`MUTATOR` match, data
   arrived, placement held [observed: `readings-cluster.txt`].
5. **Observed vs. inferred:** (a) [inferred] each call of K1–K4 is one submit: one RegionServer, so a submit is one call
   (`AsyncProcess.submitMultiActions` groups by server); it rests on Σ actions = 26,000 over multiCalls = ceil(N/r) calls. (b) [inferred]
   each stop at ceil(C/h) rows is the `END` arm: with per-request caps at 1 GiB / 10 M rows and one region the other checkers cannot stop
   a submit at r, and the unit tier observed the `END` count directly for the same code.
6. **Deviations and gaps:** the tier restarted once (§3, defect 1); no band changed. Buffer lifetimes (client Netty buffer, RegionServer
   request buffer) are not observed; the request byte counts stand in for them (B3d.3). The polled `RequestSize_max` is formally a lower
   bound, but it matched the client's maxima exactly.
7. **Core question:** usage follows C: the request bytes per submit are 0.973–0.979 × C at 1, 4, 16 and 64 MiB on the client and the
   RegionServer, never above C + one Put, while the same client with C lifted follows W. The `END` arm fires at every crossing. **The
   constraint caps the per-submit request bytes of a `BufferedMutator`.** `Table.put(List)` bypasses it: 2,000 Puts went as one 20.1 MB
   request at C = 1 MiB (K7, the bypass A3.6 traced). Under the defaults on one RegionServer the per-request cap binds first (K5: 405 rows,
   4.07 MB at C = 64 MiB; U8 `end=0`), but with two RegionServers the default C halves each request (K8a vs K8b).

**Conclusion (one line):** A6 row "Confirmed — caps", confirmed, with the bypass recorded (effect `caps only on some paths (bypass)`).

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

| Part | Holds? (yes / no) | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | Re-read `run1/unit/mvn-test.log` (Tests run 11, F 0, E 0), the ENV and CONF lines, `run1/cluster/cluster-run.log` (daemons up, `-Xmx2g`, 0 pushback, 0 ERROR, java/ports left empty), `run1/cluster/hbase-site.xml` (five properties, no `hbase.client.max.*` property), the 11 `k*.out` (CONF, MUTATOR, h; no `Exception`/`attempt=` line) and the `admin-*.out` placements. |
| 2. Readings | yes | `analyze.py` re-parses every raw file and recomputes each band from the printed h with the frozen formulas; no number in §4.1 is typed by hand. Attempt 1's readings (`cluster-attempt1/readings-attempt1.txt`) agree on every client value. |
| 3. Matched row | yes | Each conjunct of A3's and A6's Confirmed rows checked against a cited file; the T rows (U7, U8, K5, K8b, K7) also held. |
| 4. Excluded rows | yes | Every Refuted, Not confirmed and Invalid row of A3/A6 has a reading that excludes it (§4.2 part 4). |
| 5. Observed vs. inferred | yes | (a) Σ ACTVALUES = 26,000 over 255/65/17/5 calls (`k1–k4.out`); (b) the K1–K4 `CONF` lines show per-request 1 GiB / 10 M rows, and the unit tier's `end=1` per full submit is direct. |
| 6. Deviations and gaps | yes | The restart is in §3 with its files; the frozen copy `run1/case-amended.FROZEN.md` holds the same A3/A6 text that `analyze.py` implements; A7 changed only the JMX timing. |
| 7. Core question — the steps from reading to answer follow the audited logic | yes | Ceiling follows the knob (exact rows, bytes ×4), disallow evidence (`end` counts; stops at r with rows left), real resource (bytes the RegionServer received per call), positive control (K6/U9 follow W), bypass recorded (K7). |

### 5.2 Run 2?

**No** (2026-12-08). Every conclusion rests on readings equal to exact predictions, the two inferred statements are backed by equalities
in the raw files and by the unit tier's direct `END` counts, and the result confirms the case. The bypass is the one A3.6 traced and the
case file already states; attempt 1 reproduced every client value.

## 6. Run 2 — fresh AI session (optional)

Not done (§5.2).

## 8. Verdict — AI

Jingsong may overrule any verdict at any time; record an override here with its date and reason.

**Stage-3 estimate:** positive. **Outcome class:** **true positive** (positive, caps): both tiers are Confirmed; the cluster tier's effect
carries the runtime-confirmed `Table.put(List)` bypass, which counts as `caps` for the class (README, "Outcome class").

**Claim tested (B1):** for mutations sent through a blocking-client `BufferedMutator`, every `AsyncProcess.submit` carries mutations whose
summed `Mutation.heapSize()` is below `hbase.client.max.submit.heapsize` + (heap of the last mutation taken), and when the buffer holds
enough and no other checker binds first, the submitted heap is at least the limit, so the multi-RPC request bytes per submit
(client-built and RegionServer-received) scale with the limit.
"Confirmed" below always means this claim held.

| Tier | Verdict (B2g / B3g row as amended A3 / A6) | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | **Confirmed — caps** (all values exact; one `END` per full submit; U9 follows W) | caps | run 1 + self-check | 2026-12-08 |
| Cluster | **Confirmed — caps only on some paths (bypass)** (per-call request bytes 0.97–0.98 × C at 1–64 MiB, client and RegionServer; C/2 per call across two RegionServers; `Table.put(List)` sends 20.1 MB in one call at C = 1 MiB) | caps only on some paths (bypass) | run 1 (run of record, attempt 2) + self-check | 2026-12-08 |

**Findings beyond the verdict.**
- **Default masking on one RegionServer, binding on two.** The default C (4 MiB) equals the per-request default, so on a single
  RegionServer the per-request checker SKIPs row 406 before the submit sum reaches C: no `END` ever fires (U8, `end=0` in 65 submits;
  K5 405 rows / 4.07 MB per call at C = 64 MiB). With two RegionServers under all defaults the submit cap does bind: 203 + 203 rows per
  submit, 2.04 MB per call (K8a), against 405 rows / 4.07 MB per call when C is raised to 64 MiB (K8b).
- **Bypass confirmed at runtime.** `Table.put(List)` (`SubmittedRows.ALL`) ignores C: 2,000 Puts in one 20.1 MB request at C = 1 MiB (K7).
- **Overshoot is one mutation.** An 8.39 MB Put is sent alone at C = 1 MiB (U5); with equal Puts the submit overshoots C by < h
  (0.5% at 1 MiB).
- **Heap vs wire.** C is in heap units; a 10,336-byte-heap Put is 10,061 bytes on the wire, so each capped request is 0.973–0.979 × C.
- **Task-counter race.** A back-to-back submit can find the previous call's region counter not yet decremented
  (`AsyncRequestFutureImpl.java:245-246`) and SKIP that region's first rows; in attempt 1 two K8c submits were split 41/61 and two 48/54
  between the servers (sum 102). The per-submit total is unaffected, so the cap is not; per-server request sizes can be uneven.

**Feedback filed:** the case file's section D "Stage-4 feedback" is written in `case-amended.md` (for the coordinator to file with the
amendments A1–A7). No section of the claim is refuted; R7 is left for stage 3.

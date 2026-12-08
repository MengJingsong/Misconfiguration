# hfile.block.cache.size-setMaxSize-acceptableSize-2--autonomous — stage-4 results  <!-- file: results/hfile.block.cache.size-setMaxSize-acceptableSize-2--autonomous.md -->

> **Case:** [`hfile.block.cache.size-setMaxSize-acceptableSize-2--autonomous`](../../../stage3-ai-deep-read/jingsong/cases/hfile.block.cache.size-setMaxSize-acceptableSize-2--autonomous.md)
>
> **Status:** verdict filed (2026-12-08): audited and frozen 07:47:20 EST; unit tier 12:47:25–12:49:08 UTC (07:47–07:49 EST);
> cluster tier 05:49:23–06:09:35 MST (07:49–08:09 EST; main run, then the positive control); self-checked; no run 2. Clocks:
> session node `pc63` EST; node `pc75` MST = EST − 2 h; HBase, surefire and Maven logs UTC = EST + 5 h; readings carry Unix
> epoch seconds.
>
> **Outcome class:** **weak true positive**. The estimate was `positive`; the unit tier is **Confirmed — caps** (every shrink
> that left the accounted size above `0.99 × M'` ran exactly one eviction inside `setMaxSize` and left `min − b < S1 ≤ min`,
> the heap freed was 1.0001 × the accounted bytes, the threaded check woke the eviction thread in 10 ms against 1.5–9.5 s for
> the 10-s wake-up); the cluster tier is **Partial — caps**: every cap band held (three online shrinks evicted 0–1 ms after
> the tuner's resize line, plateaus ≤ `min(M(f))`, `[B` fell 0.993 × the evicted bytes, 488 load samples ≤ `acc + 44,920 B`,
> static-0.1 positive control matched), but two frozen side bands missed: 50 hard-limit refusals, all 2–20 ms after a
> Phase-B resize line while that resize's eviction ran, and 289 eviction-start totals that A3 read at a 5,243-B resolution
> where the log prints GB with two decimals (5.4 MB). Partial does not settle the tier (tier rule 2026-12-07), so the class
> comes from the unit tier alone. Owner call in §8.
>
> **Agent:** autonomous (the suffix of the case-file stem). In this file, "§9a" means each tier's predictions and conclusions
> table: B2f and B2g for the unit tier, B3f and B3g for the cluster tier, as amended by A2/A4 (unit) and A5/A6 (cluster);
> "§9b–§9e" means B2a–B2e or B3a–B3e, and the case file's feedback section is its section D, not §10. One results file per
> case file.

**Layout.** HBase, Jingsong's share. This file is in `hbase/stage4-runtime-verification/jingsong/results/`, the case file in
`hbase/stage3-ai-deep-read/jingsong/cases/`. Other locations:
- Harness: [`../harness/hfile.block.cache.size-setMaxSize-acceptableSize-2--autonomous/`](../harness/hfile.block.cache.size-setMaxSize-acceptableSize-2--autonomous/).
- Raw excerpts: `hfile.block.cache.size-setMaxSize-acceptableSize-2--autonomous/run1/` (`unit/`, `cluster/`, `known-answer-results.txt`, `FREEZE.txt`, `case-amended.FROZEN.md`, `copy-source.log`).
- Protocol: [`../../../../stage4-runtime-verification/README.md`](../../../../stage4-runtime-verification/README.md#the-run-protocol).
- Node: [`../environment.md`](../environment.md).

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | Autonomous file as filed in the repository at HEAD `425a1a51f` (last commit touching it `92ee0b04e`); sha256 as filed `d9228684e595c8318020906b08cf078c4d94f0b8ba1653383fc4c2c4843d4854`. After the audit's amendments A1–A6 the whole-file sha256 is **`bae3d4fa1b14d55f0c3ddd1ca7fe829c4505d2bb01f0a6533bda252915941376`**, frozen **2026-12-08 07:47:20 EST** (epoch 1796734040) before any reading (read-only copy `run1/case-amended.FROZEN.md`; hashes and harness md5 in `run1/FREEZE.txt`). Before the freeze only these ran: `copy-source.sh` (`run1/copy-source.log`), the `hbase-server` test-compile of the probe (`unit-run.sh precheck`, BUILD SUCCESS), `cluster-run.sh precheck` (distribution copy, conf, tuner jar; no daemon), and `analyze.py` on synthetic known-answer inputs (`run1/known-answer-results.txt`: pass → Confirmed, refute → Refuted, invalid → Invalid, slow async → Partial; cluster pass → Confirmed, refute → Refuted, no resize → Not confirmed). No amendment after the freeze; section D was added after the verdict, so the final file's hash differs. |
| **Harness** | [`../harness/hfile.block.cache.size-setMaxSize-acceptableSize-2--autonomous/`](../harness/hfile.block.cache.size-setMaxSize-acceptableSize-2--autonomous/): `TestLruSetMaxSizeCap.java` (unit probe, `hbase-server`, package `org.apache.hadoop.hbase.io.hfile`), `unit-run.sh`, `verify/FileHeapMemoryTuner.java` (B3a's tuner, as filed), `jmxread.py` (RS JMX reading / 1-s sampler, copied from the order-25 harness), `cluster-run.sh` (precheck / main / pc / all), `analyze.py` (the frozen bands of A4 and A6), `amend.py` (writes A1–A6 into the case copy), `known-answer/make.py`. Uncommitted at run time (md5 in `run1/FREEZE.txt`); the coordinator files it. |
| **Tiers and values** | Unit (B2): `LruBlockCache(M = 100 MiB, 64 KiB)` built with the filed 14-argument constructor, thread off: full fills (`S0` = 103,796,600) shrunk to `r` = 1.00, 0.98, 0.75, 0.50, 0.25, 0.10; 70 % fills (`S0` = 73,430,264) shrunk to 0.71 and 0.705; heap reading and a 3,200-insert post-shrink load at 0.50; thread on: 5 treatment (`M/2`) and 5 control (`floor(S0/0.97)`) trials at fixed phases; insert-only positive control at `M/2`. Cluster (B3): pseudo-distributed HBase 2.6.7, RegionServer `-Xms4g -Xmx4g` Parallel GC, default `LRU` policy, the filed file-driven tuner moving `hfile.block.cache.size` online: idle Phase A 0.40 (control) → 0.30 → 0.20 → 0.10, Phase B under a scan loop 0.40 → 0.30 → 0.20 → 0.10 (120 s each), on a 3.17 GB table; positive control static 0.10 at start-up. |
| **Audit bottom line** | **Ready after amendments**, 2026-12-08 |

### 1.1 Design audit

| Group | Check | Rating (Met / Partly / Not met) | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes | Met | A2: the accounted heap of the on-heap L1 `LruBlockCache` (`size`); B2d/B3d add the real heap (unit heap, cluster `[B` histogram). |
| A. Core question | knob varied, ≥ 3 values incl. default — or another approach, with the reason | Met | Unit: six full-cache ratios incl. 1.00 and two boundary ratios (B2b). Cluster: 0.40 (default and initial), 0.30, 0.20, 0.10, idle and under load, plus static 0.10 (B3b). |
| A. Core question | real resource measured, not only the counter (gap named) | Partly → Met | B2d's heap reading was "optional, only indicative"; B3d named `[B` and `HFileBlock` counts. **Amended** (A2.3, A4: TLAB-free unit heap reading with a band); A3 names the accounted-vs-real gap and counts the copies. |
| A. Core question | usage driven to the limit and past it | Met | Every shrink starts above the new acceptable size (B2c table; cluster `S` ≈ 0.95 × `M0` before 0.30); the post-shrink and Phase-B loads insert 2 × and about 8 × the new maximum. |
| B. Logic | each step says what it establishes | Met | B2g/B3g rows and B2h/B3h controls. |
| B. Logic | prediction stated in numbers or a clear relation | Partly → Met | B2f in decimal MB; "a few blocks" and "64 KB × (scan handlers)" not exact; the float products of `acceptableSize()`/`minSize()` and of `M(f)` not stated; B3f's "before shrink ∈ [0.95, 0.99]·M0" misses the 10-s trim to `≤ min`. **Amended** (A3, A4, A5.6, A6). |
| B. Logic | every plausible outcome has a conclusions row with its evidence | Partly → Met | B2g/B3g cover over-limit, no eviction, partial eviction, delayed (10-s) eviction, accounting-only, tuner idle and a broken control; no verdict words. **Amended** (A4, A6: verdict words and the Partial rule). |
| B. Logic | confirmation needs ceiling-follows-knob and direct disallow evidence | Met | Unit: exactly one `evict()` run between two readings with the thread off (only `:352` can start it); cluster: TRACE `eviction started` right after the resize line. |
| B. Logic | alternative explanations and their controls | Partly → Met | The async case had no control separating the check's `notifyAll` from the 10-s wake-up, and its filed 0.99 fill would be trimmed by that wake-up. **Amended** (A2.6: 0.94 fill, fixed phases, control arm `floor(S0/0.97)`). |
| C. Specific | a human can follow it from the intro and §9a | Met | Estimate line, A3, B1. |
| C. Specific | an AI can run §9b–§9e without re-deriving the code path | Partly → Met | Filed build used `mvn install` and a full source build (overwrites the shared `~/.m2`), `start-hbase.sh` (ssh to localhost fails), `jps`, `hbase classpath`, `-XX:+UseParallelGC` without `HBASE_OPTS` (CMS conflict on JDK 8), and an unspecified ZooKeeper/client heap (30 GiB default). **Amended** (A1). |
| C. Specific | knob, values, workload, commands, observables, sampling, stop conditions exact | Partly → Met | Major compaction with no completion check, no split pin, 2-s JMX sampling against the 10-s JMX cache, `shutdown()` NPE for thread-less caches. **Amended** (A2, A5). |
| D. Runnable | harness and environment prerequisites exist or are listed | Met | JDK 8, Maven 3.6.3, `~/.m2` 2.6.7, the node's built distribution with `hbase-mapreduce-2.6.7-tests.jar` (`run1/cluster/cluster-run-precheck.log`). |
| D. Runnable | workload arithmetic reaches the limit (data, time, disk, memory) | Met | 3,171,683,210 B of HFiles (28 files) vs a 1.65 GB cache; RS 4 GiB + master and ZK 1 GiB each on 92 GiB free; 691 GB disk free. |
| D. Runnable | load-bearing citations spot-checked against the pinned source | Met | `LruBlockCache.java:101-108,133-141,296-336,349-355,372-382,410-427,445-447,488-505,599-652,665-781,822-837,903-905,953-984,1048-1060,1156-1170,1177-1199`; `LruCachedBlock.java:35-37,62-63`; `HeapMemoryManager.java:89-99,123-196,276-420`; `MemorySizeUtil.java:304-329`; `BlockCacheFactory.java:51,139-156`; `HFileBlock.java:719-727,2214-2218`; `MetricsRegionServerWrapperImpl.java:242-274`; `bin/hbase:158-170`. All as cited except: the float products (A3), `shutdown()` NPE (`:1198`, A2.7). |

**Retained copies and noise counted before the freeze (A3).** Unit: one 64 KiB `byte[]` per `Blk`, no second copy; victims held
only inside `evict()`; real ≈ accounted per block within 0.5 %; ± 15 % for GC noise after a discarded warm-up arm, TLAB-free
reading. Cluster: one heap block buffer per cached block (deep clone or retained exclusive block), no victim cache, clients
stopped in Phase A; `[B` freed ≈ 0.99 × accounted (per-block `fileContext` and object overheads counted in the accounting
only); ± 10 % (filed). `BC` = 70,000 B per block, `FEW` = 16 `BC` under load, `+ 64 KB` on idle plateaus, JMX readings 25 s
after a resize and `Mcur = size + free` of the same sample.

| # | Recommendation | Applied? (amendment date and commit, or "left for stage 3") | Why |
|---|---|---|---|
| R1 (A1) | Node paths; `copy-source.sh` copy; no `mvn install`/full build (unit: `mvn -pl hbase-server test` online; cluster: copy of the built distribution); `hbase-daemon.sh` start/stop with pid waits; `HBASE_OPTS=-XX:+UseParallelGC`; `HBASE_HEAPSIZE=1g`; tuner compiled against `lib/*` and loaded by `HBASE_CLASSPATH` | Applied 2026-12-08, uncommitted (frozen sha256 above) | Shared `~/.m2`; ssh to localhost fails; CMS + Parallel conflict; 30-GiB default heap |
| R2 (A2) | Probe printing readings; measured `b`; warm-up arm W1; TLAB-free banded heap reading; post-shrink load; async fill 0.94 × M with fixed phases and a control arm; `shutdown()` NPE handled; `insertControl` as a test | Applied 2026-12-08 | Lessons of orders 7, 16, 26; a control for the trigger; B1's second sentence had no unit test |
| R3 (A3) | Float arithmetic; exact eviction relation; counter semantics; eviction-thread cadence and TRACE semantics; copy count; allowances | Applied 2026-12-08 | Last-batch lesson: count every copy, state every allowance |
| R4 (A4, A6) | Frozen bands and verdict words for both tiers | Applied 2026-12-08 | Order-3 lesson; tier rule |
| R5 (A5) | Compactions and splits off instead of `major_compact`; `wal.provider=filesystem`; 1-s sampler; before-shrink band `[min(M0) − BC, acc(M0)]`; `H` read, not assumed | Applied 2026-12-08 | No HFile change during the steps; the 10-s trim; JMX cache |
| R6 | The case file's header comment names `…acceptableSize--autonomous.md` (without `-2`); B2f/B3f decimal maxima | Left for stage 3 (recorded in section D) | Wording only |

**Agreement criteria:** not filled (no run 2, §5.2).

## 2. Environment

| Field | Run 1 |
|---|---|
| Date | 2026-12-08. Session node `pc63` EST; node clock MST = EST − 2 h; HBase, surefire and Maven logs UTC (the analyzer's log-clock offset against the epoch marks: 0 s, `run1/cluster/analyze-cluster.txt`). |
| Node (CloudLab name and type) | `pc75` (`node3.jason92-326665.misconfiguration-pg0.cloudlab.umass.edu`), 40 cores, 125 GiB RAM. Node lock `/mydata/s4/NODE-LOCK` held by the coordinator for o30 throughout (`jingsong-hbase-s4 o30 …`, checked by every script run). |
| OS and kernel (`uname -r`) | Ubuntu 22.04.2 LTS, `5.15.0-203-generic` |
| JDK (`java -version`) | OpenJDK `1.8.0_514` (`/usr/lib/jvm/java-8-openjdk-amd64`) for the test, daemons and PE clients; `hadoop` not on `PATH`, `HADOOP_HOME` unset |
| Maven (`mvn -v`) | 3.6.3, online; `-Dhadoop.profile=3.0` |
| Local source copy | `copy-source.sh pc75:$R/src` from the repository's `systems/hbase/source/` (`rel/2.6.7`) at repository commit `425a1a51f` (`run1/copy-source.log`); only the probe class added |
| Distribution | copy of `/mydata/jingsong-s4-hbase/hbase-2.6.7` (built 2026-12-07) at `$R/cluster/hbase`; `HBase 2.6.7`, 272 `lib/` entries, `hbase-mapreduce-2.6.7-tests.jar` present (`run1/cluster/cluster-run-precheck.log`) |
| Case-file commit / harness commit | case file as at `425a1a51f`; harness uncommitted at run time (md5 in `run1/FREEZE.txt`) |
| JVMs | Unit: surefire fork `-Xmx2200m -Xms1000m`, Parallel GC (`PS Scavenge`, `PS MarkSweep`), max heap 2,051,014,656 B; `ClassSize` ARRAY 16, OBJECT 12, REFERENCE 4; `PER_BLOCK_OVERHEAD` 152, `BlockCacheKey.FIXED_OVERHEAD` 40, `b` = 65,728 (`ENV` line, `run1/unit/lines-TestLruSetMaxSizeCap.txt`). Cluster: RegionServer `-Xmx1g -XX:+UseParallelGC -Xms4g -Xmx4g -XX:+UseParallelGC` + GC log (the later `-Xmx4g` wins: start reading `heapMax` 4,116,185,088, `Allocating BlockCache size=1.53 GB`); master `-Xms1g -Xmx1g`, ZooKeeper and PE clients `-Xmx1g`, all Parallel GC (`run1/cluster/cluster-run-all.log`) |
| Storage for node data | `/mydata` (local LVM, 753 GB, 691 GB free); `hbase.rootdir=file://$R/cluster/data/hbase` |
| Full logs (path, outside the repo) | `pc75:/mydata/jingsong-s4-hbase/hfile.block.cache.size-setMaxSize-acceptableSize-2-run1/` (`unit/`: surefire output and reports; `cluster/out/{main,pc}/`: daemon logs, RS GC logs, samples, readings, full class histograms, PE outputs incl. `pe-loop.out`), trimmed after the run to 5.0 MB (§8) |

`$R` = `/mydata/jingsong-s4-hbase/hfile.block.cache.size-setMaxSize-acceptableSize-2-run1`.

## 3. Runbook defects

None: every step ran as amended (A1, A2, A5 were applied before the freeze). Two band definitions of A3/A6 turned out wrong
after the readings; they change no step of the runbook and are not amended (protocol: predictions are not tuned to data). They
are recorded here, decide the cluster verdict (§4.2, §8) and are the subject of the owner call and the retry entry:

| # | Run | Step (§9b–§9e) | Problem | Fix | Decision (date) | Case-file commit with the fix |
|---|---|---|---|---|---|---|
| B1 | run 1, cluster | A6 C-B3 (refusals = 0) | When the maximum shrinks under load, `size` (still at the old level) is above the new hard limit `1.2 × acc(M')` until the resize's own eviction completes (16–25 ms), so `cacheBlock` refuses inserts in that window (`:413-427`). A6's transition rule exempted JMX samples in that window but not refusals. | none (after readings); a retry must band refusals outside the resize window only | Partial kept, 2026-12-08 | none |
| B2 | run 1, cluster | A3/A6 C-B2 (eviction-start totals) | A3 took the TRACE `total=` resolution as 5,243 B (two decimals of MB); `StringUtils.byteDesc` prints sizes ≥ 1 GiB in GB with two decimals (resolution 0.005 GiB = 5,368,709 B). | none (after readings); a retry must use the unit's resolution or exact JMX bytes | Partial kept, 2026-12-08 | none |

## 4. Run 1

**Scope:** both tiers as amended. Unit: all four test methods (W1 discarded). Cluster: main run (load, warm scan, idle, Phase A
control and three steps with heap readings, Phase B under a scan loop), then the positive control on the same table.
**Command logs:** `run1/unit/unit-run-run.log`, `run1/cluster/cluster-run-all.log`. The freeze, 07:47:20 EST (epoch
1796734040), precedes every reading: surefire ran 12:47:25–12:49:08 UTC (epoch 1796734045–1796734148); the cluster
05:49:23–06:09:35 MST (epoch 1796734163–1796735375).

### 4.1 Readings

**Unit tier** (`run1/unit/lines-TestLruSetMaxSizeCap.txt`; bands by `analyze.py`, `run1/unit/analyze-unit.txt`: 0 failed;
surefire `Tests run: 4, Failures: 0, Errors: 0, Skipped: 0`, `run1/unit/org.apache.hadoop.hbase.io.hfile.TestLruSetMaxSizeCap.txt`).
`b` = 65,728; overhead `ov` = 77,816; full fills `S0` = 103,796,600 (1,578 blocks, `acc0` 103,809,024); 70 % fills `S0` =
73,430,264; no eviction and no failed insert during any fill.

| Test or assertion | Result | Evidence (file) |
|---|---|---|
| `r = 1.00` (gate) | 0 eviction runs, 0 evicted, `S1 = S0` = 103,796,600 | `ROW F1.00` |
| `r = 0.98` (acc 101,732,848, min 97,622,424) | 1 run, 94 evicted (pred. 94), `S1` 97,618,168 in (97,556,696, 97,622,424] | `ROW F0.98` |
| `r = 0.75` (acc 77,856,768, min 74,711,040) | 1 run, 443 evicted (pred. 443), `S1` 74,679,096 | `ROW F0.75` |
| `r = 0.50` (acc 51,904,512, min 49,807,360) | 1 run, 822 evicted (pred. 822), `S1` 49,768,184; call 61 ms in W1 | `ROW F0.50` |
| `r = 0.25` (acc 25,952,256, min 24,903,680) | 1 run, 1,201 evicted (pred. 1,201), `S1` 24,857,272 | `ROW F0.25` |
| `r = 0.10` (acc 10,380,902, min 9,961,472) | 1 run, 1,428 evicted (pred. 1,428), `S1` 9,937,016 | `ROW F0.10` |
| `r = 0.71` (acc 73,704,407 > `S0`) | check false, 0 runs, `S1 = S0`, unchanged 1 s later (0 runs) | `ROW B0.71` |
| `r = 0.705` (acc 73,185,360 < `S0`, min 70,228,376) | 1 run, `S1` 70,209,592 ≤ min | `ROW B0.705` |
| Heap at `r = 0.50` (TLAB-free) | drop 54,034,944 = 1.0001 × freed 54,028,416 (band 0.85–1.15); W1 1.0000 | `ROW F0.50`, `ROW W1` |
| Post-shrink load at 0.50 (3,200 inserts) | max size after any insert 51,871,480 ≤ acc 51,904,512; 96 inserts ran an eviction, each leaving 49,768,184 ≤ min; 0 failed inserts (hard limit 62,285,416) | `POST F0.50` |
| Async treatment (`M/2`, check true) | 5/5 reached `≤ min` at the first 10-ms poll: 10.1–10.2 ms, phases 500–8,500 ms | `TB T1–T5` |
| Async control (`floor(S0/0.97)`, check false) | 9,506, 7,506, 5,505, 3,505, 1,505 ms = the next 10-s wake-up (5/5 > 1 s) | `TB C1–C5` |
| Positive control (`M/2`, 2,000 inserts) | max 51,898,808, final 51,241,528 ≤ acc 51,904,512; 37 runs, 1,221 evicted, 0 failed | `PCTRL` |
| `shutdown()` with no eviction thread (recorded) | `NullPointerException` in all 13 thread-less caches | `SHUTDOWN_NPE` lines |

**Cluster tier** (readings: `run1/cluster/out/main/reading-*.txt`, `samples.txt`, `marks.txt`, `A-*/{reading-before,reading-after,rslog,histogram-excerpt,heap_info,jstat}.txt`,
`rslog-cache-lines.txt`, `refusal-count.txt`, `store-files.txt`; `run1/cluster/out/pc/`; bands by `analyze.py`,
`run1/cluster/analyze-cluster.txt`: 2 failed (C-B2, C-B3); breakdowns `run1/cluster/cb2-breakdown.txt`,
`run1/cluster/refusals-breakdown.txt`. `H` = 4,116,185,088; load 3,000,000 rows in 76 s → 28 HFiles, 3,171,683,210 B;
warm scan 3,000,000 rows in 44 s.)

| Capacity value | Run | Observable (§9d) | Reading | Evidence (file) |
|---|---|---|---|---|
| 0.40 (start) | main | allocation / tuner | `Allocating BlockCache size=1.53 GB`, `Starting, tuneOn=true`, `LruBlockCache` (TRACE lines from `hfile.LruBlockCache`); start `heapMax` 4,116,185,088 | `cluster-run-all.log`, `reading-start.txt` |
| 0.40 | after warm scan + 30 s | size / max | 1,564,138,592 in [min(M0) − BC 1,564,080,400, acc 1,630,009,344]; size + free 1,646,474,112 = `M0`; 23,320 blocks; 24,346 evicted | `reading-pre.txt` |
| 0.40 | Phase A control | resize / evictions / size | resize line to 1,646,474,112 (`M0`); evicted 24,346 → 24,346, size unchanged, no positive eviction start | `A-0.40/*` |
| 0.30 | Phase A | resize → eviction | `Setting block cache heap size to 1234855552` at 12:53:28,954; eviction start 0 ms later, `Attempting to free 372.91 MB of total=1.46 GB`; previous start 5.88 s earlier (unambiguous) | `A-0.30/rslog.txt` |
| 0.30 | Phase A | plateau / heap / blocks | 1,173,077,352 ≤ min + 64 K 1,173,178,240 (min 1,173,112,704); size + free = 1,234,855,552; evicted +5,838; `[B` drop 388,165,616 = 0.9926 × D 391,061,240; `HFileBlock` 17,594 / count 17,482 = 1.006 (`LruCachedBlock` 17,482) | `A-0.30/*` |
| 0.20 | Phase A | resize → eviction | resize to 823,237,056; eviction start 1 ms later (previous start 9.84 s earlier: ambiguous by A6) | `A-0.20/rslog.txt` |
| 0.20 | Phase A | plateau / heap / blocks | 782,037,040 ≤ 782,140,736; size + free = 823,237,056; `[B` 0.9926 × D 391,040,312; 11,762 / 11,650 = 1.010 | `A-0.20/*` |
| 0.10 | Phase A | resize → eviction | resize to 411,618,528; eviction start 0 ms later (previous start 9.81 s earlier: ambiguous) | `A-0.10/rslog.txt` |
| 0.10 | Phase A | plateau / heap / blocks | 391,028,152 ≤ 391,103,136; size + free = 411,618,528; `[B` 0.9925 × D 391,008,888; 5,925 / 5,813 = 1.019 | `A-0.10/*` |
| 0.40 → 0.10 | Phase B (scan loop, 11 scans, 120 s per step) | JMX samples | 488 samples; max `size − acc(Mcur)` = 44,920 B (band `FEW` 1,120,000); none above `1.2 × acc`; no transition sample | `samples.txt`, `analyze-cluster.txt` C-B1 |
| 0.40 → 0.10 | Phase B | eviction-start totals | MB-formatted (M = 0.20, 0.10): 783 lines, max `total − acc` 95,396 B; GB-formatted (M = 0.40, 0.30): 289 lines over the frozen `acc + FEW + 5,243 B`, all within the 0.005-GiB print resolution (max 2,078,228 B) | `cb2-breakdown.txt` (C-B2 **FAIL**) |
| 0.30, 0.20, 0.10 | Phase B | hard-limit refusals | 50 = 19 / 15 / 16, at 2–20 / 4–15 / 2–13 ms after the three resize lines, while that resize's eviction ran (completed 25 / 19 / 16 ms after the line); 0 elsewhere | `refusals-breakdown.txt`, `refusal-count.txt` (C-B3 **FAIL**) |
| 0.10 | after Phase B + 15 s | size | 391,037,184, size + free 411,618,528 | `reading-B-after.txt` |
| 0.10 static | positive control | start / samples / plateau | size + free 411,618,528, no resize line, `tuneOn=false`; 299 samples, max 404,315,520 ≤ acc 407,502,336 and ≥ min − BC; final 391,005,832 ≤ 391,103,136 (main run's 0.10 plateau 391,028,152: 22,320 B apart) | `pc/reading-*.txt`, `pc/samples.txt` |
| 0.10 static | positive control | heap (recorded) | `[B` 396,121,512; `LruCachedBlock` 5,831 (main 0.10 step: 657,477,800 / 5,813; different JVM, the main RS also holds the load's memstore chunk pool) | `pc/PC/histogram-excerpt.txt` |
| all | main | heap occupancy alarm (recorded) | `aboveLWM=0` in every reading | `reading-*.txt` |

### 4.2 Conclusion and logic

1. **Validity.** Unit: surefire 4/0/0, all four `DONE` lines, every fill in its band with no eviction, positive control held
   **[observed: `unit/analyze-unit.txt`, U-V0–U-V4, U-PC]**. Cluster: `H` = 4,116,185,088 on Parallel GC, the `LruBlockCache` at
   1.53 GB, tuner on, the cache filled to `min(M0)` before the shrinks, and each step has exactly one resize line with the
   expected `M(f)` **[observed: `cluster/analyze-cluster.txt` C-V1, C-V2, C-A0]**. Hold-fixed: memstore fraction 0.4 in every
   resize line (`memstore heap size to 1646474112`), no split or compaction during the steps (28 store files,
   `store-files.txt`), clients stopped in Phase A (`marks.txt`) **[observed]**. Valid.
2. **Readings.** Nothing contradicts another. Two cluster bands failed, both outside the cap quantity: C-B3 (50 refusals, all
   inside the 16–25 ms of a Phase-B resize's own eviction) and C-B2 (289 GB-formatted eviction-start totals over a threshold
   that assumed MB resolution) **[observed: `refusals-breakdown.txt`, `cb2-breakdown.txt`]**. The exact JMX samples in the same
   phase stayed within 44,920 B of the acceptable size **[observed: C-B1]**. The JMX `heapMax` of the RegionServer changed
   after start (4,116,185,088 → 3,817,865,216, Parallel GC's adaptive survivor sizing) while the tuner kept its start-time
   value; the bands use the start value, as every logged `M(f)` confirms **[observed: `reading-start.txt`, `reading-pre.txt`,
   `A-*/rslog.txt`]**.
3. **Matched rows.** Unit, B2g row 1 "full-cache shrinks: `runsDelta = 1` and `S1 ≤ 0.95·r·M`" and row 2 "`r = 1.00` and
   `r = 0.71`: no eviction, S unchanged", with the async treatment < 1 s (10 ms) and the positive control ≤ 51.90 MB
   **[observed: `ROW`, `TB`, `PCTRL`]**; all A4 bands met → **Confirmed — caps**. Cluster, B3g row 1 "size drops to ≤ 0.95·M(f)
   right after each logged resize; heap `[B` drops by about the evicted bytes" **[observed: `A-*/`]** and the positive-control
   row held **[observed: `pc/`]**; by A6's verdict words two missed side bands make it **Partial — caps**.
4. **Excluded rows.** Unit: row 3 (no run or `S1 > acc`) — every shrink one run and `S1 ≤ min`; row 4 (`min < S1 ≤ acc`) —
   none; row 5 (async ≈ 10 s) — 10 ms, while the control took 1.5–9.5 s; row 6 (positive control > 51.90 MB) — 51.90 MB max
   ≤ acc **[observed]**. Cluster: row 2 (drop only ≈ 10 s after the line) — eviction start 0–1 ms after each resize; row 3
   (accounting drops, `[B` does not) — 0.9925–0.9926; row 4 (above `0.99·M(f)` idle > 20 s, or above `1.188·M(f)` under
   load) — plateaus ≤ min, load samples ≤ acc + 44,920 B, refusals show the hard limit binding; row 5 (no resize line) — all
   present; row 6 (positive control) — held **[observed]**.
5. **Observed vs. inferred.** The verdicts rest on observed values. Inferred and not load-bearing: that the unit eviction came
   from `:352` (with the thread off and no insert it is the only caller of `evict()` between the two readings: source, A3);
   that the cluster evictions were the check's `notifyAll` (0–1 ms after the resize line; one step unambiguous by A6's gap
   rule); that the 50 refusals are the resize transition (their times against the resize and eviction-completion lines,
   `refusals-breakdown.txt`; source `:413-427`).
6. **Deviations and gaps.** None from the amended runbook. The two failed cluster side bands are band-definition defects (§3
   B1, B2), not run deviations; they are not re-scored. The JMX samples are cached ≤ 10 s; Phase B also uses the live TRACE
   totals (whose GB resolution caused B2).
7. **Core question.** Usage followed the constraint: lowering the cache maximum (the runtime form of `hfile.block.cache.size`)
   made the check under test start an eviction at once (unit: inside the call; threaded 10 ms; cluster 0–1 ms after the
   tuner's resize) that left the accounted size at `≤ 0.95 × M'` (parts 1, 3); the real heap fell by 1.000 (unit) and 0.993
   (cluster) of the evicted bytes (part 3); later inserts stayed at or below the new acceptable size (unit, exact) or within
   44,920 B of it (cluster samples) (parts 3, 4); shrinks that left the size under `0.99 × M'` and an unchanged target
   evicted nothing (part 4). The constraint caps usage. The cluster tier is filed Partial only by its frozen side bands.

**Conclusion (one line):** unit B2g rows 1, 2, the async row and the positive control — **confirmed**; cluster B3g row 1 and
the positive-control row with two frozen side bands missed — **Partial — caps** (not confirmed by the tier rule).

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

| Part | Holds? (yes / no) | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | Re-read `unit/org.apache.hadoop.hbase.io.hfile.TestLruSetMaxSizeCap.txt` (4/0/0/0), the `ENV` line (Parallel GC, 2,051,014,656), `cluster/cluster-run-all.log` (RS cmdline, `Allocating BlockCache size=1.53 GB`, `tuneOn=true`), `reading-start.txt` (`heapMax=4116185088`), `store-files.txt` (TOTAL 28 3171683210). |
| 2. Readings | yes | `refusals-breakdown.txt` and the RS log lines re-read: every refusal line prints `current size 1.50 GB` / `1.11 GB` … against a hard limit 1.37 GB / 932.70 MB, between the resize line and `eviction completed`; `cb2-breakdown.txt`: all 289 over-lines are `GB` lines; `samples.txt` max over acc 44,920 B. |
| 3. Matched row | yes | `ROW F0.98–F0.10`, `B0.705` (runsDelta=1, S1 ≤ min), `TB T1–T5` (10.1–10.2 ms); `A-0.30/rslog.txt` lines 12:53:28,954 (resize) and the eviction start at the same millisecond; `A-*/reading-after.txt`; `A-*/histogram-excerpt.txt` `[B` 1,821,880,024 → 1,433,714,408 → 1,045,566,792 → 657,477,800. |
| 4. Excluded rows | yes | `ROW F1.00`, `B0.71` (runsDelta=0, S1later = S0); `TB C1–C5` (1.5–9.5 s); `A-0.40/reading-*` (evicted 24346 → 24346); `pc/reading-PC.txt` 391,005,832. |
| 5. Observed vs. inferred | yes | The attribution of the cluster evictions agrees with the cadence (0.30 step: previous start 5.88 s before, so not the 10-s wake-up). |
| 6. Deviations and gaps | yes | The two cluster misses are kept as filed by A6 (Partial); no band was changed after the readings. |
| 7. Core question — the steps from reading to answer follow the audited logic | yes | Ceiling follows the knob at six unit and three cluster values plus static 0.10; direct disallow evidence (one `evict()` run between two readings; TRACE eviction start 0–1 ms after each resize). |

### 5.2 Run 2?

**No** — 2026-12-08. The readings are observed with wide margins on every cap band; the cluster's Partial comes from two band
definitions, which a run 2 of the same frozen design would reproduce (same refusal window, same log format). The open point is
an owner call or a redesigned attempt (§8), not a repeat.

## 6. Run 2 — fresh AI session (optional)

Not done (§5.2).

## 8. Verdict — AI

**Stage-3 estimate:** positive. **Outcome class:** **weak true positive** (unit Confirmed — caps; the cluster tier is Partial —
caps and does not settle, tier rule 2026-12-07; counted separately from the strong classes).

**Claim tested** (B1): when the L1 `LruBlockCache`'s maximum is lowered from `M` to `r·M` while it holds `S > floor(0.99·r·M)`,
its accounted size drops to at most `0.95·r·M` plus one block without any further insert; afterwards, while blocks keep being
cached, it stays at or below `0.99·r·M` plus a few blocks and never above `1.188·r·M`; if `S ≤ floor(0.99·r·M)` the resize
evicts nothing. In the cluster tier, the RegionServer's live heap held by cached blocks falls by about `S − 0.95·r·M`.
"Confirmed" below means this claim held.

| Tier | Verdict (§9a row; for an autonomous file, the B2g / B3g row) | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | **Confirmed — caps** (B2g rows 1 and 2, the async row's "< 1 s", the positive control; all A4 bands) | caps | run 1 + self-check | 2026-12-08 |
| Cluster | **Partial — caps** (B3g row 1 and the positive-control row held; A6 side bands C-B2 and C-B3 missed, §3 B1/B2) | caps | run 1 + self-check | 2026-12-08 |

**Positive control:** not required (positive estimate); both tiers ran one and it held (unit `PCTRL`; cluster static 0.10:
plateau 391,005,832 vs the shrunk-to-0.10 plateau 391,028,152).

**Owner call.** The cluster tier misses only two frozen side bands, and both are band-definition defects of this stage-4
audit, not cap failures: (a) C-B3 "refusals = 0": all 50 refusals fall 2–20 ms after the three Phase-B resize lines, while
that resize's own eviction runs (completed 16–25 ms after the line), i.e. the hard limit `1.2 × acc(M')` doing its job in the
same transition window that A6 exempted for JMX samples; 0 refusals elsewhere. (b) C-B2: 289 eviction-start totals printed
in GB (two decimals, 5.4 MB resolution) were compared against a 5,243-B resolution; all lie within the print resolution, the
783 MB-formatted totals are ≤ acc + 95,396 B and the exact JMX samples ≤ acc + 44,920 B. Read with the transition window and the
print resolution, the cluster tier is **Confirmed — caps** and the class **true positive**; read strictly by A6, it is
Partial and the class **weak true positive** (as filed).

**Retry (redesign-playbook entry rule):** the class is weak and the verdict hinged on frozen bands set wrong, so the case
qualifies for a retry row unless the owner call above is accepted. Attempt 2 must band hard-limit refusals and eviction-start
totals only outside the resize transition (from the resize line to its `eviction completed` line), and take sizes from exact
JMX bytes or with the log's GB/MB print resolution.

**Findings beyond the verdict** (for the owner):
- During an online shrink under load, `LruBlockCache` refuses every insert for the 16–25 ms that the resize's eviction runs,
  because `size` is still above the new hard limit (`cacheBlock`, `:413-427`); 15–19 refused blocks per step, logged at TRACE
  only. Benign (the blocks are just not cached), but it is a second, silent enforcement path at every shrink.
- `LruBlockCache.shutdown()` (`:1198`) calls `evictionThread.shutdown()` with no null check: `shutdown()` of a cache built
  with `evictionThread=false` throws `NullPointerException` (13 of 13 here; the same as order 25 found for
  `LruAdaptiveBlockCache`). Test-path only.
- With Parallel GC the RegionServer's JMX `HeapMemoryUsage.max` changes after start (4,116,185,088 → 3,817,865,216–3,834,642,432)
  while `HeapMemoryManager` keeps the start-time `maxHeapSize`: tuned block-cache sizes are fractions of the start-time
  maximum, not of the current one.
- The resize evicts exactly `ceil((S − minSize)/b)` blocks with the thread off (the exact relation of A3 held at all six
  shrinks), and the real heap freed matched the accounted bytes (unit 1.0001, cluster 0.9925–0.9926 for `[B` alone).

**Node state after the run:** no java process, no listener on 2181/16000/16010/16020/16030, no helper process; run folder
trimmed (source copy, distribution copy, data dirs and tuner classes deleted) to 5.0 MB:
`pc75:/mydata/jingsong-s4-hbase/hfile.block.cache.size-setMaxSize-acceptableSize-2-run1/`.

**Feedback filed:** the case file's section D "Stage-4 feedback" (in `case-amended.md`, with A1–A6 as dated amendments; the
coordinator files it). No section of the claim needed a correction; R6 is left for stage 3.

# hfile.block.cache.size-cacheBlock-currentAcceptableSize--autonomous — stage-4 results  <!-- file: results/hfile.block.cache.size-cacheBlock-currentAcceptableSize--autonomous.md -->

> **Case:** [`hfile.block.cache.size-cacheBlock-currentAcceptableSize--autonomous`](../../../stage3-ai-deep-read/jingsong/cases/hfile.block.cache.size-cacheBlock-currentAcceptableSize--autonomous.md)
>
> **Status:** verdict filed (2026-12-08): audited and frozen 07:10:17 EST (A1–A5); unit tier attempt 1 07:10:20–07:11:18 EST
> (set aside: an analyzer check outside the frozen text, §3 D1), unit tier 07:11:45–07:12:44 EST; cluster attempt 1
> 07:12:51–07:40:18 EST (set aside: runbook defect, §3 D2); re-frozen 07:40:52 EST (A6, cluster only); cluster tier
> 07:40:53–08:08:22 EST; self-checked; no run 2. Clocks: session node `pc63` EST; node `pc99` MST = EST − 2 h; HBase,
> surefire and Maven logs UTC = EST + 5 h; the RegionServer GC log MST; readings carry Unix epoch seconds.
>
> **Outcome class:** **true positive**. The estimate was `positive` and both tiers are Confirmed — caps: every crossing of
> `currentAcceptableSize` at `:550` started an eviction down to `minSize`, so the cache settled at 0.95 × `hfile.block.cache.size` × heap
> and scaled 1 : 2 : 4 with the key (cluster 0.10/0.20/0.40: 204.0 / 408.0 / 816.0 MB at rest, peaks 0.990 M, retained heap 0.999–1.003 ×
> the accounted size; unit 0.05/0.10/0.20 and acceptable factor 0.80: never above acc in synchronous mode, ≤ the 1.188 m hard limit with
> the eviction thread, real heap 0.989–0.997 ×).
>
> **Agent:** autonomous (the suffix of the case-file stem). In this file, "§9a" means each tier's predictions and conclusions
> table: B2f and B2g for the unit tier, B3f and B3g for the cluster tier, as amended by A3/A4 (both tiers) and A6 (cluster).
> "§9b–§9e" means B2a–B2e or B3a–B3e, and the case file's feedback section is its section D, not §10. One results file per case file.

**Layout.** HBase, Jingsong's share. This file is in `hbase/stage4-runtime-verification/jingsong/results/`, and the case file
is in `hbase/stage3-ai-deep-read/jingsong/cases/`. Other locations:
- Harness: [`../harness/hfile.block.cache.size-cacheBlock-currentAcceptableSize--autonomous/`](../harness/hfile.block.cache.size-cacheBlock-currentAcceptableSize--autonomous/).
- Raw excerpts: `hfile.block.cache.size-cacheBlock-currentAcceptableSize--autonomous/run1/` (`unit/`, `unit-attempt1/`, `cluster/`,
  `cluster-attempt1/`, `known-answer-results.txt`, `known-answer-results-A6.txt`, `FREEZE.txt`, `FREEZE-A6.txt`,
  `case-amended.FROZEN.md` (A1–A5), `case-amended.FROZEN-A6.md` (A1–A6), `copy-source.log`).
- Protocol: [`../../../../stage4-runtime-verification/README.md`](../../../../stage4-runtime-verification/README.md#the-run-protocol).
- Node: [`../environment.md`](../environment.md).

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | Autonomous file as filed in the repository at HEAD `425a1a51f` (last changed in `92ee0b04e`); sha256 as filed `c9706e5e55f4d8c1c71753a89cae6029b1617d4d078bc23ecac51d5483c0c62c`. After the audit's amendments A1–A5 the whole-file sha256 is **`2976b0e5f3639fd5ec17508789edce21339e64ee2bd275b95d35a799063d3b09`**, frozen **2026-12-08 07:10:17 EST** (epoch 1796731817) before any reading (`run1/case-amended.FROZEN.md`, `run1/FREEZE.txt`); the unit tier's basis. A6 (a runbook defect found in cluster attempt 1, §3 D2; no prediction or conclusion row changed) gives **`b07cd0e76b65f23ee199d66d38e2aab18a42c39cbc5f190590e8c40af616c229`**, re-frozen **07:40:52 EST** (epoch 1796733652) before the restarted cluster tier (`run1/case-amended.FROZEN-A6.md`, `run1/FREEZE-A6.txt`); the cluster tier's basis and the hash for `_INDEX.md`. Before the first freeze only these ran: `copy-source.sh` (`run1/copy-source.log`), the `hbase-server` test-compile of the probe (`run1/unit/unit-run-precheck.log`, BUILD SUCCESS), `cluster-run.sh precheck` (distribution copy and conf; no daemon), and `analyze.py` on synthetic known-answer inputs (`run1/known-answer-results.txt`; repeated after A6, `run1/known-answer-results-A6.txt`: pass → Confirmed, refute → Refuted, failed control → Not confirmed, invalid → Invalid, both tiers). Section D was added after the verdict, so the final file's hash differs (`4cab24320493489703e55443bb18ddd25e8615572b5499a1acba65dae5c657a0`). |
| **Harness** | [`../harness/hfile.block.cache.size-cacheBlock-currentAcceptableSize--autonomous/`](../harness/hfile.block.cache.size-cacheBlock-currentAcceptableSize--autonomous/): `TestAdaptiveLruAcceptableCap.java` (the filed B2e class as one ordered `@Test` with a warm-up arm, package `org.apache.hadoop.hbase.io.hfile`, module `hbase-server`), `unit-run.sh`, `cluster-run.sh` (precheck / load / arms / all), `jmxread.py` (RegionServer JMX reading and 1-s sampler), `analyze.py` (the frozen bands of A3/A4, both tiers), `amend.py` (writes A1–A5 into the case copy; A6 is the one dated paragraph after B3g's A4), `known-answer/make.py`. Uncommitted at run time (md5 on both machines in `run1/FREEZE.txt`, `run1/FREEZE-A6.txt`); the coordinator files it. |
| **Tiers and values** | Unit (B2): surefire fork `-Xmx1g` (Parallel GC); `hfile.block.cache.size` 0.05 / 0.10 / 0.20 in mode S (synchronous eviction), A (eviction thread) and R (0.10/0.20, real `HFileBlock`s, retained heap), acceptable/min factors 0.80/0.70 at 0.10 (mode S), ctrl (half-full cache); `n = 3m/65536` inserts per arm; discarded warm-up first. Cluster (B3): pseudo-distributed HBase 2.6.7, RegionServer `-Xms2g -Xmx2g` G1, `hfile.block.cache.policy=AdaptiveLRU`; `hfile.block.cache.size` 0.10, 0.20, 0.40 (the default) with two full scans of 2,000,000 rows × 1000 B (4 regions, 4 HFiles, 2,113,831,480 B); controls C1 (0.40, `cacheBlocks=false`) and C2 (0.40, 300,000 rows). |
| **Audit bottom line** | **Ready after amendments**, 2026-12-08 |

### 1.1 Design audit

| Group | Check | Rating (Met / Partly / Not met) | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes | Met | A2: RegionServer heap held by the on-heap L1 `LruAdaptiveBlockCache` (`size` / `blockCacheSize`), with the post-GC retained heap as the real resource (B1, B2d, B3d). |
| A. Core question | knob varied, ≥ 3 values incl. default — or another approach, with the reason | Met | Unit f ∈ {0.05, 0.10, 0.20} plus the acceptable factor 0.80 (B2b); cluster 0.10, 0.20, 0.40 = default (B3b). |
| A. Core question | real resource measured, not only the counter (gap named) | Partly → Met | Unit mode R heap delta and cluster `jstat` after `GC.run` (B2d, B3d); but `jstat` after a 2-s sleep reads Eden refill, and the unit's first heap baseline had no warm-up (orders 2/7/14). **Amended** A2 (warm-up arm, finalization), A3 (cluster heap = class-histogram `Total` at the forced full GC). |
| A. Core question | usage driven to the limit and past it | Met | Unit `n·s` ≈ 3.0 m per arm; cluster ≈ 2.1 GB of blocks per pass against M ≤ 819 MiB (B2c, B3c). |
| B. Logic | each step says what it establishes | Met | B2g/B3g rows and B2h/B3h controls. |
| B. Logic | prediction stated in numbers or a clear relation | Partly → Met | B2f/B3f bands exist, but: mode S end band `[min, acc]` and B3f's rest band `[0.95 M, 0.99 M]` miss the low side by up to one block (eviction frees whole blocks past `min`); "≈ 48–50" evictions from 3.0 m instead of `n·s`; no tolerance on the 1:2:4 and "≈ 2" ratios; C2's "330–360 MiB" not derived; decimal arithmetic where the code uses float. **Amended** A3 (exact bands, allowances), A4 (verdict words). |
| B. Logic | every plausible outcome has a conclusions row with its evidence | Met | B2g/B3g: over the limit, end above acc, heap ≫ accounted, no scaling, control failures; A4 maps every band to a verdict word. |
| B. Logic | confirmation needs ceiling-follows-knob and direct disallow evidence | Partly → Met | Eviction counts only. **Amended** A2 (mode S counts each crossing of `currentAcceptableSize` and the size drop it causes inside `cacheBlock`), A1/A5 (TRACE "eviction started … total=" line of every `evict()` run on the RegionServer). |
| B. Logic | alternative explanations and their controls | Met | ctrl, mode S vs A, fake vs real blocks (B2h); C1 `cacheBlocks=false`, C2 below the cap, restart per value (B3h). |
| C. Specific | a human can follow it from the intro and §9a | Met | Estimate line, A3 mechanism, B1. |
| C. Specific | an AI can run §9b–§9e without re-deriving the code path | Partly → Met | `mvn install` and a full build (would overwrite the shared `~/.m2`), `start-hbase.sh`/`stop-hbase.sh` and `jps` (ssh to localhost fails), no `HBASE_OPTS` (CMS + G1 conflict on JDK 8), separate `@Test` methods (unordered in JUnit 5), `shutdown()` NPE in every mode-S test. **Amended** A1, A2, A5. |
| C. Specific | knob, values, workload, commands, observables, sampling, stop conditions exact | Partly → Met | 15-s rest waits against a 10-s JMX cache, region splits of a single 2.1 GB region not pinned, C1/C2 pass count unstated. **Amended** A3, A5. |
| D. Runnable | harness and environment prerequisites exist or are listed | Met | JDK 8, Maven 3.6.3, `~/.m2` 2.6.7, the node's built distribution with `hbase-mapreduce-2.6.7-tests.jar` (`run1/unit/unit-run-precheck.log`, `run1/cluster/cluster-run-all.log`). |
| D. Runnable | workload arithmetic reaches the limit (data, time, disk, memory) | Met | 2.11 GB of HFiles vs ≤ 819 MiB caches; RS 2 GiB + master/ZK 1 GiB each on 89 GiB free; 687 GB free on `/mydata`; unit ≤ 240 MB live in a 1 GiB fork. |
| D. Runnable | load-bearing citations spot-checked against the pinned source | Met | `LruAdaptiveBlockCache.java:183,241,330-348,388-410,441-446,467-477,491-552,593-604,617-624,691-718,723-729,744-865,904-921,1005-1038,1124-1128,1201-1206,1301-1307,1343`; `BlockCacheFactory.java:50-51,139-158`; `MemorySizeUtil.java:95-121,304-329`; `HFileBlock.java:328-346,719-735,2199-2218`; `LruCachedBlock.java:35-37,62-63`; `HFileBlockIndex.java:309`; `HRegionServer.java:691-696`; `MetricsRegionServerWrapperImpl.java:265-274`; `pom.xml:725-743`; `PerformanceEvaluation.java:758-764,2110-2150`. All as cited, except that `shutdown()` dereferences a null eviction thread (`:1343`, A2), the products are float (A3), and a base-class `HFileBlock` is `isSharedMem()` = true, so mode R deep-clones every block (A3). |

**Retained copies and noise counted before the freeze (A3).** Unit mode R: `realBlock()` is a base-class `HFileBlock` whose
`isSharedMem()` is `true`, so `asReferencedHeapBlock` deep-clones it: exactly one retained 65,536-B array per cached block plus
the clone's objects, the per-block `HFileContext`, key, `LruCachedBlock` and map node; the original 65,569-B array and evicted
clones are garbage; real ≈ accounted within ≈ 1 %; ±15 % for GC noise after the discarded warm-up arm. Cluster: one heap copy per
cached block (deep clone of the pooled buffer, or the retained exclusive heap block) plus its objects; index blocks cached even with
`cacheBlocks=false`; per-block `HFileContext` charged though shared (≈ 0.3 % over-count); no RPC holds a block at reading time;
BC = 70,000 B per block; ±15 % heap for fresh-JVM drift (≤ 18 MB seen before) and idle churn; rest readings 25 s after a scan
(10-s JMX cache + the 10-s eviction wake that takes any size above `min` down to ≤ `min`).

| # | Recommendation | Applied? (amendment date and commit, or "left for stage 3") | Why |
|---|---|---|---|
| R1 (A1) | Node paths; `copy-source.sh` copy; no `mvn install` / full build (unit: `mvn -B -pl hbase-server test … -Dsurefire.Xmx=1g` online; cluster: copy of the built distribution); `hbase-daemon.sh` start/stop with pid waits; `HBASE_OPTS=-XX:+UseG1GC`; `ps` not `jps` | Applied 2026-12-08, uncommitted (frozen sha256 above) | The filed build overwrites the shared `~/.m2`; ssh to localhost fails; CMS + G1 conflict |
| R2 (A2) | One ordered `@Test` with a discarded warm-up arm; `runFinalization` before GC; `shutdown()` NPE caught; per-insert crossing/drop counts in mode S; `min`, `s`, `O`, `pct` printed | Applied 2026-12-08 | JUnit 5 method order; lessons of orders 2/3/7; direct disallow evidence; the filed class errors in 5 tests |
| R3 (A3) | Float arithmetic; exact low edges `min − s` / `min − BC`; eviction count by step simulation; A-mode bound `hard − 1 + s`; copies and allowances; ratio tolerances; C2 band from store-file bytes; cluster heap from the class histogram | Applied 2026-12-08 | Last-batch lesson: count every copy and state every allowance before the freeze; lesson of order 14 |
| R4 (A4) | Verdict words for both tiers; controls that miss are Not confirmed, never Refuted | Applied 2026-12-08 | Order-3 lesson: band only what the claim needs |
| R5 (A5) | `--presplit=4` + `DisabledRegionSplitPolicy`, major compaction to one HFile per region, compactions off in the read arms, `wal.provider=filesystem`; TRACE logger for `LruAdaptiveBlockCache`; 25-s rest; C1/C2 two passes | Applied 2026-12-08 | Same HFiles in every arm; eviction-start lines as direct evidence; JMX cache |
| R6 (A6) | Validity "regions ≠ 4" → "regionCount ≠ 6" (4 `TestTable` + `hbase:meta` + `hbase:namespace`) | Applied 2026-12-08 07:23 EST, after cluster attempt 1's first arm; cluster tier restarted (§3 D2) | JMX `regionCount` counts the system regions |
| R7 | B2a/B3a's build and start/stop commands; B2f/B3f "≈" values, decimal arithmetic and low edges; C2's underived band | Left for stage 3 (recorded in A1, A3 and section D) | Wording of the stage-3 design; the run uses A1–A6 |

**Agreement criteria:** not filled (no run 2, §5.2).

## 2. Environment

| Field | Run 1 |
|---|---|
| Date | 2026-12-08. Session node `pc63` EST; node clock MST = EST − 2 h; HBase, surefire and Maven logs UTC; RS GC log MST. |
| Node (CloudLab name and type) | `pc99` (`node4.jason92-326665.misconfiguration-pg0.cloudlab.umass.edu`), 32 cores, 125 GiB RAM. Node lock `/mydata/s4/NODE-LOCK` held by the coordinator for o28 throughout (`jingsong-hbase-s4 o28 …`, checked by every script run). |
| OS and kernel (`uname -r`) | Ubuntu 22.04.2 LTS, `5.15.0-203-generic` |
| JDK (`java -version`) | OpenJDK `1.8.0_514` (`/usr/lib/jvm/java-8-openjdk-amd64`) for the test, daemons and PE clients; `hadoop` not on `PATH`, `HADOOP_HOME` unset |
| Maven (`mvn -v`) | 3.6.3, online; `-Dhadoop.profile=3.0` |
| Local source copy | `copy-source.sh pc99:$R/src` from the repository's `systems/hbase/source/` (`rel/2.6.7`) at repository commit `425a1a51f` (`run1/copy-source.log`); only the probe class added |
| Distribution | copy of `/mydata/jingsong-s4-hbase/hbase-2.6.7` (built 2026-12-07) at `$R/cluster/hbase`; `HBase 2.6.7`, 272 `lib/` entries, `hbase-mapreduce-2.6.7-tests.jar` present |
| Case-file commit / harness commit | case file as at `425a1a51f`; harness uncommitted at run time (md5 in `run1/FREEZE.txt`, `run1/FREEZE-A6.txt`) |
| JVMs | Unit: surefire fork `-Xmx1g -Xms1000m`, Parallel GC (`PS Scavenge`, `PS MarkSweep`); `MemoryMXBean` heap max 1,005,060,096–1,013,448,704 B (954,728,448 B in the R 0.20 arm: PS adaptive sizing moves it); `ClassSize` ARRAY 16, OBJECT 12, REFERENCE 4, `PER_BLOCK_OVERHEAD` 152, key heap 40, `HFileBlock.FIXED_OVERHEAD` 64 (`ENV` line). Cluster: RegionServer `-Xmx1G -XX:+UseG1GC -Xms2g -Xmx2g -XX:+UseG1GC` + GC log (the later `-Xmx2g` wins: JMX heap max 2,147,483,648 in every arm, `rs-cmdline.txt`); master, ZooKeeper and PE clients `-Xmx1G` G1 |
| Storage for node data | `/mydata` (local LVM, 753 GB, 687 GB free); `hbase.rootdir=file://$R/cluster/data/root` |
| Full logs (path, outside the repo) | `pc99:$R/` with `$R` = `/mydata/jingsong-s4-hbase/hfile.block.cache.size-cacheBlock-currentAcceptableSize-run1`: `unit/`, `unit-attempt1/` (surefire output and reports, Maven logs), `cluster/out/<arm>/` and `cluster-attempt1/out/<arm>/` (daemon logs with the TRACE lines, RS GC log, samples, readings, class histograms (gzipped), PE outputs), `cluster-run-all.console`; trimmed after the run (§8) |

## 3. Runbook defects

| # | Run | Step (§9b–§9e) | Problem | Fix | Decision (date) | Case-file commit with the fix |
|---|---|---|---|---|---|---|
| D1 | run 1, unit attempt 1 (07:10:20–07:11:18 EST) | B2e step 3 (`analyze.py unit`) | The analyzer's validity check also required the JVM's reported heap max to be equal in every arm. That is not in the frozen A4 text (which requires `m`/`acc`/`min`/`hard` to follow the code arithmetic from each arm's own heap max), and Parallel GC's adaptive sizing moves `MemoryMXBean.getMax()` (954,728,448 B in the R 0.20 arm vs 1,013,448,704 B elsewhere), so the analyzer printed "Invalid" while every band of A3 was met (`run1/unit-attempt1/analyze-unit-frozen-analyzer.txt` vs `analyze-unit-fixed.txt`). | Analyzer aligned with the frozen text (07:11:38 EST); the case file is unchanged (hash 2976b0e5… stays); the unit tier restarted from its beginning (07:11:45 EST), and that run is the verdict's basis. | 2026-12-08 — the fix was made after a reading existed: **owner call** (§8). | none (analyzer only) |
| D2 | run 1, cluster attempt 1 (07:12:51–07:40:18 EST) | B3g / A4 validity "regions ≠ 4" | The RegionServer's JMX `regionCount` is 6: the 4 `TestTable` regions plus `hbase:meta` and `hbase:namespace` (the master carries no regions). Every arm would have been "Invalid" although each band was met (`run1/cluster-attempt1/analyze-cluster-A6.txt`: Confirmed under A6). | A6 (07:23 EST, dated in the case file): "regionCount ≠ 6"; no prediction or conclusion row changed. Attempt 1 ran to its end (kept as `cluster-attempt1/`), the file was re-frozen (07:40:52 EST) and the cluster tier restarted from the load. | 2026-12-08 — amended after a reading existed: **owner call** (§8). | A6 in `case-amended.md` (uncommitted; frozen sha256 b07cd0e7…) |

## 4. Run 1

**Scope:** both tiers as amended. Unit: warm-up W, S 0.05/0.10/0.20, S 0.10 acc 0.80/min 0.70, A 0.05/0.10/0.20, R 0.10/0.20,
ctrl (attempt 2 of the tier, §3 D1). Cluster: load, then F010, F020, F040, C1, C2, each a full restart with two scans and three
heap readings (attempt 2 of the tier, §3 D2). **Command logs:** `run1/unit/unit-run-run.log`, `run1/cluster/cluster-run-all.log`.
The first freeze (07:10:17 EST, epoch 1796731817) is before every reading; the unit tier's surefire ran 12:11:45–12:12:44 UTC
(epoch 1796731905–1796731964); the re-freeze (07:40:52 EST, epoch 1796733652) is before the cluster tier, which ran
05:40:53–06:08:22 MST (epoch 1796733653–1796735302).

### 4.1 Readings

**Unit tier** (`run1/unit/lines-TestAdaptiveLruAcceptableCap.txt`; bands by `analyze.py`, `run1/unit/analyze-unit.txt`: 67 checks,
0 failed; surefire `Tests run: 1, Failures: 0, Errors: 0, Skipped: 0`, `run1/unit/org.apache.hadoop.hbase.io.hfile.TestAdaptiveLruAcceptableCap.txt`;
`WARMUP done` before the first arm). Fake blocks account `s` = 65,728 B (key 40 + 65,536 + 152); real blocks 65,976 B.
`getCacheDataBlockPercent()` = 100 in every arm.

| Test or assertion | Result | Evidence (file) |
|---|---|---|
| S f = 0.05 (m 50,672,436; acc 50,165,712; min 48,138,812) | maxSeen 50,122,872 ≤ acc; end 49,399,864 ∈ (min − s, acc]; 49 crossings = 49 `evict()` runs = 49 size drops, every drop to 48,085,304 ∈ (min − s, min]; simulation 49, end and block count identical to it; 0 failed; 0 returns above acc | `READING,f0.05,S`, `SYNC,f0.05` |
| S f = 0.10 (m 101,344,872; acc 100,331,424) | maxSeen 100,310,456; end 97,944,248; 50 = 50 = 50; drops to 96,235,320; simulation exact | `READING,f0.10,S`, `SYNC,f0.10` |
| S f = 0.20 (m 202,689,744; acc 200,662,848) | maxSeen 200,619,896; end 194,310,008; 51 = 51 = 51; drops to 192,535,352; simulation exact | `READING,f0.20,S`, `SYNC,f0.20` |
| S f = 0.10, acc 0.80 / min 0.70 (acc 81,075,896; min 70,941,408) | maxSeen 81,052,152 ≤ 0.80 m (default acc would be 100,331,424); end 80,854,968; 22 = 22 = 22; drops to 70,930,040 | `READING,f0.10-acc0.80,S`, `SYNC,…` |
| Scaling (S) | m 1 : 2.0000 : 4.0000; end 1 : 1.9827 : 3.9334; maxSeen 1 : 2.0013 : 4.0026 | `analyze-unit.txt` U-S9, U-S10 |
| A f = 0.05 / 0.10 / 0.20 (eviction thread) | maxSeen 60,244,984 / 120,094,584 / 240,845,432 = 1.189 / 1.185 / 1.188 m, ≤ hard − 1 + s each; end 48,085,304 / 96,235,320 / 192,535,352 ≤ min after the wait; eviction runs 3 / 33 / 8; failed inserts 1,364 / 0 / 2,717 (only where maxSeen ≥ hard) | `READING,f0.0x,A` |
| R f = 0.10 / 0.20 (real `HFileBlock`s, eviction thread) | maxSeen 101,216,464 (0.9987 m) / 191,339,344 (1.0021 m); end 98,379,496 / 182,630,512 ≤ acc; 50 / 51 eviction runs; 0 failed | `READING,f0.10,R`, `READING,f0.20,R` |
| R retained heap | heapDelta 97,311,264 = 0.9891 × end (0.10); 182,121,296 = 0.9972 × end (0.20); ratio 1.8715 (m ratio in this arm pair 1.884: heap max 954,728,448 in the 0.20 arm); dropping the cache freed 98,227,584 / 182,361,368 B, cache collected | `READING,f0.x0,R`, `RELEASE` lines |
| ctrl (S, f = 0.20, n = 1,456 = m/2/65,536) | size 95,840,864 = O + n·s exactly; 0 evictions; 1,456 blocks | `READING,ctrl,S` |
| `shutdown()` with no eviction thread (recorded) | `NullPointerException` in all 5 thread-less caches (caught) | `SHUTDOWN_NPE` lines |
| Attempt 1 (set aside, §3 D1) | same values to the byte in every S arm and ctrl; A/R within thread-timing noise; all 67 bands met under the aligned analyzer | `run1/unit-attempt1/analyze-unit-fixed.txt` |

**Cluster tier** (readings `run1/cluster/out/<arm>/reading-B{0,1,2}.txt`, `heap.txt`, `heap-H{0,1,2}/histogram-excerpt.txt`, `samples.txt`,
`rs-s{1,2}-counts.txt`, `rs-s{1,2}-evict-started.txt`, `allocating.txt`, `pe-s{1,2}.out`; bands by `analyze.py`,
`run1/cluster/analyze-cluster.txt`: 29 checks, 0 failed. Load: 2,000,000 rows in 49 s, `major_compact` to 4 HFiles of 2,113,831,480 B
(`load/store-files.txt`), unchanged before and after every arm. Every pass read 2,000,000 rows (300,000 in C2) in 92–106 s
(16–17 s), ≈ 31,780 block misses per 2,000,000-row pass. Heap max 2,147,483,648; `regionCount` 6 in every arm.)

| Capacity value | Run | Observable (§9d) | Reading | Evidence (file) |
|---|---|---|---|---|
| f = 0.10 (M 214,748,368; acc 212,600,880; min 204,010,944; hard 255,121,072) | F010 | class / M | `Allocating BlockCache size=204.80 MB`; `hfile.LruAdaptiveBlockCache` eviction-thread lines; size + free = M | `F010/allocating.txt`, `rs-cache-class-lines.txt`, `reading-B0.txt` |
| 0.10 | F010 passes 1, 2 | peak | max of 242 samples and 473 TRACE eviction-start totals 212,672,184 = 0.9903 M (acc + 71 KB); far below hard | `samples.txt`, `rs-s{1,2}-evict-started.txt` |
| 0.10 | F010 | at rest B1 = B2 | 203,989,744 = 0.9499 M = min − 21,200 (3,034 blocks) | `reading-B1.txt`, `reading-B2.txt` |
| 0.10 | F010 | disallow | evicted blocks 0 → 28,751 → 60,511; eviction runs 226 + 247, of which 217 + 235 started from a total above acc ("Attempting to free 8.25 MB of total=202.81 MB"); failed insertions 0, 0 reject lines | `reading-B*.txt`, `rs-s{1,2}-counts.txt`, `rs-s1-evict-started-sample.txt` |
| 0.10 | F010 | heap | H0 24,275,272 → H1 228,519,320 → H2 228,797,960; H1 − H0 = 1.0021 × (B1 − B0), H2 − H0 = 1.0034 ×; live `LruCachedBlock` 3,034 = count | `heap.txt`, `heap-H1/histogram-excerpt.txt` |
| f = 0.20 (M 429,496,736; acc 425,201,760) | F020 | peak / rest / disallow / heap | peak 425,333,882 (0.9903 M); B1 = B2 = 407,975,224 (0.9499 M, 6,077 blocks); evicted 25,709 → 57,469; 99 + 120 of 104 + 125 runs above acc; 0 failed; H − H0 = 1.0000 / 1.0006 × (B − B0); live 6,077 = count | `F020/*` |
| f = 0.40 (M 858,993,472; acc 850,403,520) | F040 | peak / rest / disallow / heap | peak 850,468,536 (0.9901 M); B1 = B2 = 815,978,760 (0.9499 M, 12,160 blocks); evicted 19,627 → 51,387; 38 + 61 of 45 + 63 runs above acc; 0 failed; H − H0 = 0.9990 / 0.9993 × (B − B0); live 12,160 = count | `F040/*` |
| 0.10 : 0.20 : 0.40 | — | scaling | B1 and B2 1 : 2.0000 : 4.0001 | `analyze-cluster.txt` C-5 |
| 0.40, `cacheBlocks=false` | C1 | control | B1 − B0 = B2 − B0 = 1,720,800 (16 index blocks); H1 − H0 2,527,432, H2 − H0 2,793,056; 0 evicted; 63,560 misses | `C1/*` |
| 0.40, 300,000 rows | C2 | control | B1 − B0 = 319,417,744 = 1.007 × 0.15 × S_disk (4,766 blocks); B2 = B1 = 320,082,944 < acc; 0 evicted; H1 − H0 = 319,536,912 (recorded) | `C2/*` |
| all | attempt 1 (set aside, §3 D2) | all | identical B0/B1/B2 sizes, counts and evictions to the byte; heap ratios 0.999–1.003; Confirmed under A6 | `run1/cluster-attempt1/analyze-cluster-A6.txt` |

### 4.2 Conclusion and logic

1. **Validity.** Unit: surefire 1/0/0, `ENV`, `WARMUP done`, `DONE`; in every arm `m`, `acc`, `min`, `hard` equal the code's float
   arithmetic from that arm's heap max, `n = 3m/65,536`, `pct` = 100 **[observed: `unit/analyze-unit.txt` U-V0–U-V3]**. Cluster:
   every arm has heap max 2 GiB, M = the code arithmetic for f, the `LruAdaptiveBlockCache` eviction-thread lines, 2,000,000 /
   300,000 rows per pass, `regionCount` 6, the same 4 HFiles (2,113,831,480 B) before and after **[observed: `cluster/analyze-cluster.txt`
   C-V0, C-V1]**. Each pass put ≈ 2.1 GB of blocks through caches of 205–819 MiB (≈ 31,780 misses per pass) **[observed:
   `reading-B*.txt`]**. Hold-fixed settings: no L2 cache, heap tuner off (no range keys), splits and compactions off in the read arms,
   PE client exited and 25 s idle before each heap reading (`marks.txt`, `hbase-site.xml` per arm) **[observed]**. Valid.
2. **Readings.** Nothing contradicts another. In mode A the eviction thread fell behind the single fake-block inserter and the
   size ran up to the hard limit (1.185–1.189 m) with 1,364 / 2,717 refused inserts at 0.05 / 0.20 and only 3 / 8 eviction runs
   **[observed: `READING,…,A`]**; with real blocks (R) and on the RegionServer the thread kept up (peaks 1.002 m and 0.990 M)
   **[observed]**. The cluster eviction runs counted as "not above acc" (F010: 9 + 12 of 473) are of two kinds: the 10-s
   self-wakes (totals 164.67 KB … 199.08 / 194.54 MB, exactly 10 s apart) and `:550`-triggered runs whose TRACE total prints as
   "202.75 MB", the 0.01-MB rounding of a value just above acc = 212,600,880 B = 202.7515 MiB **[observed: RS log timestamps,
   re-read in the self-check; inferred: the rounding]**; the analyzer's "above acc" count is therefore a lower bound.
3. **Matched rows.** Unit B2g "S: maxSeen ≤ acc for every f; eviction count about 49; A: maxSeen ≤ 1.188 m + s, end ≤ acc" and
   "maxSeen and end scale 1:2:4 with f; the acc-0.80 variant settles in [0.70 m, 0.80 m]", with the R arms' heap within ±15 % of
   `end` **[observed: `READING`/`SYNC` lines, `analyze-unit.txt`]**. Cluster B3g "Plateau in [0.95 M, 0.99 M] at rest, ≤ 1.188 M
   sampled, scaling 1:2:4 with f; H1 − H0 tracks B1 − B0" (as amended: [min − BC, acc]; every rest reading 0.9499 M, peaks
   0.990 M, ratios 2.0000 / 4.0001, heap 0.999–1.003 ×) **[observed: `F010/`, `F020/`, `F040/`]**, with C1 and C2 as predicted.
4. **Excluded rows.** Unit: "S: maxSeen > acc" — 21–43 KB below acc in every S arm, 0 returns above; "A: maxSeen > 1.188 m + a
   few blocks" — ≤ hard − 1 + s; "end > acc after 15 s" — all ≤ min; "R: heapDelta ≫ end" — 0.989 / 0.997; "ctrl: evictions > 0 or
   size ≪ 0.5 m" — exact O + n·s, 0 evictions. Cluster: "sampled > 1.188 M + a few MiB, or > 0.99 M at rest" — peak 0.990 M, rest
   0.9499 M; "bounded but H1 − H0 ≫ B1 − B0 or growing pass over pass" — 0.999–1.003 ×, H2 − H1 ≤ 0.3 MB; "plateau does not change
   with f" — 1 : 2 : 4; "C2 plateau ≈ 0.99 M or evictions > 0" — 0.373 M, 0 evicted; "C1 grows like the main runs" — +1.7 MB
   **[observed]**.
5. **Observed vs. inferred.** The conclusion rests on observed values. Inferred and not load-bearing: the rounding reading of the
   "202.75 MB" eviction runs (part 2); that the mode-A lag is the thread's start latency against a sub-millisecond insert loop (the
   bound it then hits is the hard limit of `:524`, the companion check the claim names).
6. **Deviations and gaps.** Two runbook defects reset a tier each (§3 D1, D2); both attempts of each tier give the same readings
   and meet every band. The instantaneous peak between samples is covered by the TRACE totals of every eviction run, not by a
   per-insert reading (the RegionServer has no such instrument). `jstat` was recorded, not banded (A3).
7. **Core question.** Usage followed the constraint: the accounted cache size and the post-GC heap it retains settled at
   0.95 × `hfile.block.cache.size` × heap and scaled 1 : 2 : 4 with the key (cluster 0.10/0.20/0.40; unit 0.05/0.10/0.20), and with
   the acceptable factor (unit 0.80) (parts 1, 3). Direct disallow evidence: every crossing of `currentAcceptableSize` at `:550`
   started exactly one eviction down to ≤ `min` (unit: crossings = runs = drops; cluster: 452 / 219 / 99 eviction runs starting just
   above acc, blocks evicted growing each pass), and the real heap followed the accounted size within 1 % (parts 3, 4). The
   constraint caps usage; transient overshoot is bounded by the hard limit (≤ 1.189 m when the eviction thread lags).

**Conclusion (one line):** unit B2g rows "S: maxSeen ≤ acc …; A: maxSeen ≤ 1.188 m + s, end ≤ acc" and "maxSeen and end scale
1:2:4 with f; the acc-0.80 variant settles in [0.70 m, 0.80 m]"; cluster B3g row "Plateau … at rest, ≤ 1.188 M sampled, scaling
1:2:4 with f; H1 − H0 tracks B1 − B0" — **confirmed**.

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

| Part | Holds? (yes / no) | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | Re-read `unit/org.apache.hadoop.hbase.io.hfile.TestAdaptiveLruAcceptableCap.txt` (1/0/0/0), the `ENV` line, `cluster/cluster-run-all.log` (RS cmdline `-Xms2g -Xmx2g -XX:+UseG1GC`; six `ready (12–13 s)` lines; `java after stop:` and `ports after stop:` empty after the load and each arm; `after-stop TOTAL 4 2113831480` each arm), each arm's `allocating.txt` and `pe-s{1,2}.out` (`Finished class …ScanTest … for 2000000 rows`). |
| 2. Readings | yes | Full RS logs on the node re-counted before the trim: reject lines 0 in every arm; `Trying to cache too large` 0; no ERROR line; every `BlockCache evicted (MB)` line shows "current caching DataBlock (%): 100" and heavy eviction counter 0 (the adaptive skip never engaged, `:497-502`); RS GC log full-GC after-values (e.g. F010 `1216M->218M`) agree with the histogram totals. |
| 3. Matched row | yes | `SYNC,f0.05` crossings=49 drops=49 postEvictMax=48085304; `READING,f0.20,A` maxSeen=240845432 hard=240795424 s=65728; `F010/reading-B1.txt` size=203989744; `F010/heap.txt` H0 24275272, H1 228519320; `F010/heap-H1/histogram-excerpt.txt` 3,034 `LruCachedBlock`; `F040/rs-s2-evict-started.txt` totals; `C2/reading-B2.txt` evictedBlocks=0. |
| 4. Excluded rows | yes | `analyze-unit.txt` U-S1 margins (−42,840 / −20,968 / −42,952 / −23,744 B); `F0x0/samples.txt` maxima ≤ the TRACE maxima; `C1/reading-B2.txt` size 2,379,816. |
| 5. Observed vs. inferred | yes, after a correction | My first reading of part 2 called every "not above acc" eviction run a 10-s self-wake. The F010 RS log (node, before the trim) shows two kinds: self-wakes 10 s apart (164.67 KB, 150.63 MB, 199.08 MB, 194.54 MB, at the `BlockCache evicted (MB)` timestamps) and runs printing "202.75 MB" at irregular times during the scans, i.e. `:550` runs whose total rounds to just below acc. Part 2 was corrected; the "≥ 1 run above acc per pass" band holds either way (217 / 235 runs). Not load-bearing. |
| 6. Deviations and gaps | yes | D1/D2 recorded; attempt 1 of each tier re-analyzed (`unit-attempt1/analyze-unit-fixed.txt`, `cluster-attempt1/analyze-cluster-A6.txt`): same rows, so neither restart changed a conclusion. |
| 7. Core question — the steps from reading to answer follow the audited logic | yes | Ceiling follows the knob (1 : 2 : 4 in both tiers and the acceptable-factor arm), direct disallow evidence (per-crossing eviction in mode S; eviction-start totals above acc on the RegionServer), real heap follows (0.989–1.003), controls as predicted. |

### 5.2 Run 2?

**No** — 2026-12-08. Every band is met with wide margins in both tiers, and each tier was in effect run twice (attempt 1 and the
restart) with identical deterministic readings; nothing in §5.1 is unsettled, and the result neither refutes the case nor confirms
a bypass.

## 6. Run 2 — fresh AI session (optional)

Not done (§5.2).

## 8. Verdict — AI

Jingsong may overrule any verdict at any time; record an override here with its date and reason.

**Stage-3 estimate:** positive. **Outcome class:** **true positive** (positive, caps).

**Claim tested** (B1): with `hfile.block.cache.policy=AdaptiveLRU`, the block cache's accounted size (`size` / `blockCacheSize`)
never exceeds 1.188 × maxSize (+ one block per concurrent inserter), and after inserts stop and the eviction thread has run it is at
most 0.99 × maxSize, maxSize = `hfile.block.cache.size` × heap max; the RegionServer heap retained by the cache follows the accounted
size within ±15 % and scales linearly with the key. "Confirmed" below means this claim held.

| Tier | Verdict (§9a row; for an autonomous file, the B2g / B3g row) | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | **Confirmed — caps** (B2g "S: maxSeen ≤ acc …; A: maxSeen ≤ 1.188 m + s, end ≤ acc"; "maxSeen and end scale 1:2:4 with f; the acc-0.80 variant settles in [0.70 m, 0.80 m]") | caps | run 1 + self-check | 2026-12-08 |
| Cluster | **Confirmed — caps** (B3g "Plateau in [0.95 M, 0.99 M] at rest, ≤ 1.188 M sampled, scaling 1:2:4 with f; H1 − H0 tracks B1 − B0") | caps | run 1 + self-check | 2026-12-08 |

**Positive control:** not required (positive estimate); ctrl (unit) kept every block below acc, and C2 (cluster) kept all
300,000 rows' blocks (319 MB, 0 evicted) under the same key, so the main plateaus are the cap, not lost inserts.

**Retry:** none (strong class; no verdict hinged on a design defect; playbook §1 entry rule — the two defects were in
instruments/validity wording and each tier was restarted with identical readings).

**Owner calls:**
- **D1 (unit):** after unit attempt 1's reading, the analyzer's validity check (heap max equal in all arms, not in the frozen text)
  was removed and the unit tier restarted. Readings: attempt 1 "Invalid" by the unaligned analyzer, all 67 bands met under the
  frozen text; attempt 2 (the basis) Confirmed, 67/67.
- **D2 (cluster):** A6 ("regionCount ≠ 6" instead of "≠ 4") was amended after cluster attempt 1's first arm and the tier restarted
  under a re-frozen file. Readings: attempt 1 Invalid under A4 as frozen (regionCount 6 in all arms), Confirmed under A6 with the
  same values to the byte as attempt 2.

**Findings beyond the verdict** (for the owner; upstream / doc candidates, check JIRA first):
- **A fast inserter outruns the eviction thread to the hard limit.** In mode A (fake blocks, no allocation) the cache ran to
  1.185–1.189 × maxSize with 1,364 / 2,717 refused inserts and only 3–33 eviction runs for 2,319–9,278 inserts: the `:550`
  notification does not keep the size near `acceptableSize` when inserts are much faster than an eviction run; the hard limit
  (`:524`) is what bounds it. With real blocks and on the RegionServer the thread kept up (peaks 1.002 m / 0.990 M).
- **At rest the cache sits at `minSize`, not `acceptableSize`.** The 10-s self-wake `evict()` frees down to 0.95 × maxSize even when
  the size is below the acceptable level (every rest reading 0.9499 M); the eviction "trigger" therefore only decides when, not
  where the cache settles.
- **The filed C2 band was too high:** 300,000 rows put 319.4 MB (304.6 MiB) in the cache, below the filed "≈ 330–360 MiB"
  (stage-3 design defect, amended in A3 before the freeze).
- `LruAdaptiveBlockCache.shutdown()` throws `NullPointerException` for a cache built without an eviction thread (`:1343`; 5 of 5
  here; already reported by orders 24, 25, 27); the filed unit class would have errored in five tests.
- Parallel GC's adaptive sizing changes `MemoryMXBean.getMax()` within one JVM (954.7 vs 1,013.4 MB), so `hfile.block.cache.size`
  maps to a different maxSize depending on when the cache is created (unit R 0.20 arm: m 190.9 MB instead of 202.7 MB).

**Node state after the run:** no java process, no listener on 2181/16000/16010/16020/16030, no helper process; run folder
trimmed (source copy, distribution copy, data and pid dirs deleted; files > 1 MB gzipped) to 8.6 MB:
`pc99:/mydata/jingsong-s4-hbase/hfile.block.cache.size-cacheBlock-currentAcceptableSize-run1/`. Node lock left to the coordinator.

**Feedback filed:** the case file's section D "Stage-4 feedback" (in `case-amended.md`, with A1–A6 as dated amendments; the
coordinator files it). No section of the claim needed a correction; R7 is left for stage 3.

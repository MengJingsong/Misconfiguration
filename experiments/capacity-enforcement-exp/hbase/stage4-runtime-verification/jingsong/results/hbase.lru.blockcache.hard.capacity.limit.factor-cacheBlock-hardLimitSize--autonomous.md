# hbase.lru.blockcache.hard.capacity.limit.factor-cacheBlock-hardLimitSize--autonomous — stage-4 results  <!-- file: results/hbase.lru.blockcache.hard.capacity.limit.factor-cacheBlock-hardLimitSize--autonomous.md -->

> **Case:** [`hbase.lru.blockcache.hard.capacity.limit.factor-cacheBlock-hardLimitSize--autonomous`](../../../stage3-ai-deep-read/jingsong/cases/hbase.lru.blockcache.hard.capacity.limit.factor-cacheBlock-hardLimitSize--autonomous.md)
>
> **Status:** verdict filed (2026-12-08): audited and frozen 06:27:59 EST; unit tier 06:28:02–06:28:31 EST; cluster tier
> 06:28:36–06:52:49 EST (load, then arms F03, F06, F12u, F12s, PC200, BASE); self-checked; no run 2. Clocks: session node
> `pc63` EST; node `pc99` MST = EST − 2 h; HBase, surefire and Maven logs UTC = EST + 5 h; readings carry Unix epoch seconds.
>
> **Outcome class:** **true positive**. The estimate was `positive` and both tiers are Confirmed — caps: with the factor below
> ≈ 0.96 (or eviction stalled) the cache stopped growing at the first insert that reached `hardLimitSize = f × acceptableSize`
> and refused every later block (unit: exactly O + k·B at f = 0.5/1.0/1.2/2.0, retained heap 1.000 × accounted; cluster: 124.6 MB
> at f = 0.3 and 249.2 MB at 0.6, one block over H, 21,990 / 20,130 refusals per scan, the heap freed by `clear_block_cache`
> 1.004 / 0.997 × the accounted size); at the default 1.2 eviction binds first and the hard limit is never reached.
>
> **Agent:** autonomous (the suffix of the case-file stem). In this file, "§9a" means each tier's predictions and conclusions
> table: B2f and B2g for the unit tier, B3f and B3g for the cluster tier, with the bands of A3/A4 (unit) and A3/A4 (cluster).
> "§9b–§9e" means B2a–B2e or B3a–B3e, and the case file's feedback section is its section D, not §10. One results file per case file.

**Layout.** HBase, Jingsong's share. This file is in `hbase/stage4-runtime-verification/jingsong/results/`, and the case file
is in `hbase/stage3-ai-deep-read/jingsong/cases/`. Other locations:
- Harness: [`../harness/hbase.lru.blockcache.hard.capacity.limit.factor-cacheBlock-hardLimitSize--autonomous/`](../harness/hbase.lru.blockcache.hard.capacity.limit.factor-cacheBlock-hardLimitSize--autonomous/).
- Raw excerpts: `hbase.lru.blockcache.hard.capacity.limit.factor-cacheBlock-hardLimitSize--autonomous/run1/` (`unit/`, `cluster/`, `known-answer-results.txt`, `FREEZE.txt`, `case-amended.FROZEN.md`, `copy-source.log`).
- Protocol: [`../../../../stage4-runtime-verification/README.md`](../../../../stage4-runtime-verification/README.md#the-run-protocol).
- Node: [`../environment.md`](../environment.md).

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | Autonomous file as filed in the repository at HEAD `425a1a51f` (last changed in `92ee0b04e`); sha256 as filed `5d3b6a591dcc58c6553bbc7b028c57d833203d394bc9d7ffa22886e53df291cd`. After the audit's amendments A1–A5 the whole-file sha256 is **`d84398a9aa28b8b742e9106e73abfbb8e7ec5070ef84375fa86d3cb706e3a9c2`**, frozen **2026-12-08 06:27:59 EST** (epoch 1796729279) before any reading (read-only copy `run1/case-amended.FROZEN.md`; hashes and harness md5 on both machines in `run1/FREEZE.txt`). Before the freeze only these ran: `copy-source.sh` (`run1/copy-source.log`), the `hbase-server` test-compile of the probe (`run1/unit/unit-run-precheck.log`, BUILD SUCCESS), `cluster-run.sh precheck` (distribution copy and conf; no daemon), and `analyze.py` on synthetic known-answer inputs (`run1/known-answer-results.txt`: pass → Confirmed, refute → Refuted, missing line / wrong cache size → Not confirmed / Invalid, failed control → Not confirmed). No amendment after the freeze; section D was added after the verdict, so the final file's hash differs (`740321586fe105fbf408b794e9e8ddebb9a81fd4068d0a3ad78b483a587a1999`). |
| **Harness** | [`../harness/hbase.lru.blockcache.hard.capacity.limit.factor-cacheBlock-hardLimitSize--autonomous/`](../harness/hbase.lru.blockcache.hard.capacity.limit.factor-cacheBlock-hardLimitSize--autonomous/): `TestLruAdaptiveHardLimit.java` (unit probe, `hbase-server`, package `org.apache.hadoop.hbase.io.hfile`), `unit-run.sh`, `cluster-run.sh` (precheck / load / arms / all), `jmxread.py` (RegionServer JMX reading and 1-s sampler), `analyze.py` (the frozen bands of A4, both tiers), `amend.py` (writes A1–A5 into the case copy), `known-answer/make.py`. Uncommitted at run time (md5 in `run1/FREEZE.txt`); the coordinator files it. |
| **Tiers and values** | Unit (B2): `LruAdaptiveBlockCache(10 MiB, 64 KiB)`, 400 items of 64 KiB with a real payload; mode S (stalled eviction) f = 0.5, 1.0, 1.2, 2.0; mode N (synchronous eviction) f = 0.5, 1.2, 2.0; mode C (16 threads, stalled) f = 1.2 × 10; discarded warm-up first. Cluster (B3): pseudo-distributed HBase 2.6.7, RegionServer `-Xms2g -Xmx2g` G1, `hfile.block.cache.policy=AdaptiveLRU`, `hfile.block.cache.memory.size` = 400 MiB; f = 0.3, 0.6, 1.2 (key absent), 1.2 (set); positive control 200 MiB at f = 1.2; baseline `cacheBlocks=false`; 1,500,000 rows × 1000 B, 16 HFiles, 1,584,746,452 B. The optional f = 1.0 was not run (A5). |
| **Audit bottom line** | **Ready after amendments**, 2026-12-08 |

### 1.1 Design audit

| Group | Check | Rating (Met / Partly / Not met) | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes | Met | A2: the accounted heap of the on-heap L1 `LruAdaptiveBlockCache` (`size`, `blockCacheSize`), which estimates RegionServer heap retained by cached blocks. |
| A. Core question | knob varied, ≥ 3 values incl. default — or another approach, with the reason | Met | Unit f ∈ {0.5, 1.0, 1.2 (default), 2.0} in mode S, {0.5, 1.2, 2.0} in mode N (B2b); cluster 0.3, 0.6, 1.2 set and 1.2 by default (key absent) (B3b). |
| A. Core question | real resource measured, not only the counter (gap named) | Partly → Met | Cluster: `jmap -histo:live` and the `LruCachedBlock` count (B3d), but the banded heap was a cross-JVM "live − L0 ± 10 %", and order 25 saw hundreds of MB between RegionServer JVMs; unit: B2d named the gap (items without payload). **Amended** A2 (real 64 KiB payload, retained heap after GC per arm) and A3 (same-JVM heap drop on `clear_block_cache`). |
| A. Core question | usage driven to the limit and past it | Met | Unit 400 items ≈ 26.3 MB accounted vs H ≤ 20.8 MB (B2c); cluster ≈ 1.6 GB of blocks vs H ≤ 475 MiB (B3c). |
| B. Logic | each step says what it establishes | Met | B2g/B3g rows and B2h/B3h controls. |
| B. Logic | prediction stated in numbers or a clear relation | Partly → Met | B2f/B3f use "≈" counts and decimal arithmetic; the code computes `acceptableSize()` and `hardLimitSize` in float. **Amended** A3 (exact k = ⌈(H − O)/B⌉, final = O + k·B, float constants) and A4 (bands). |
| B. Logic | every plausible outcome has a conclusions row with its evidence | Met | B2g/B3g cover growth past H, no scaling, overshoot, heap not following, f = 1.2 exceeding H, control and baseline failures; A4 adds the verdict words. |
| B. Logic | confirmation needs ceiling-follows-knob and direct disallow evidence | Partly → Met | Failed-insert counts were the only disallow evidence. **Amended** A2 (first refused item; refused keys absent from the cache) and A1/A3/A4 (the TRACE reject line of `:526-531` with the hard-limit value it prints; failed = misses − inserted). |
| B. Logic | alternative explanations and their controls | Met | Mode N at 1.2 vs 2.0 (factor inert while eviction keeps up), N at 0.5 (no stall), `getCacheDataBlockPercent()` = 100, 200 MiB control, `cacheBlocks=false` baseline, key set vs absent (B2h, B3h). |
| C. Specific | a human can follow it from the intro and §9a | Met | Estimate line, A3 mechanism, B1. |
| C. Specific | an AI can run §9b–§9e without re-deriving the code path | Partly → Met | B2a/B3a use `mvn install` and a full build (overwrites the shared `~/.m2`), `start-hbase.sh`/`stop-hbase.sh` and `jps` (ssh to localhost fails), no `HBASE_OPTS` (CMS + G1 conflict on JDK 8), and `hbase-daemon.sh restart regionserver` on a one-RegionServer cluster. **Amended** A1, A5. |
| C. Specific | knob, values, workload, commands, observables, sampling, stop conditions exact | Partly → Met | JMX sampling at 5 s against a 10-s JMX cache, splits/compactions not pinned, no warm-up before heap readings, `shutdown()` NPE of thread-less caches not handled. **Amended** A2, A5. |
| D. Runnable | harness and environment prerequisites exist or are listed | Met | JDK 8, Maven 3.6.3, `~/.m2` 2.6.7, the node's built distribution with `hbase-mapreduce-2.6.7-tests.jar` (`run1/unit/unit-run-precheck.log`, `run1/cluster/cluster-run-all.log`). |
| D. Runnable | workload arithmetic reaches the limit (data, time, disk, memory) | Met | 1.6 GB of HFiles vs a 400 MiB cache; RS 2 GiB + master/ZK 1 GiB each on 89 GiB free; 687 GB free on `/mydata`. |
| D. Runnable | load-bearing citations spot-checked against the pinned source | Met | `LruAdaptiveBlockCache.java:158-159,190,322-347,388-410,441-446,467-477,491-552,593-603,723-729,744-865,922-933,1005-1038,1112,1201-1206,1301-1307,1322-1343`; `LruCachedBlock.java:35-37,62-63`; `BlockCacheFactory.java:138-158`; `MemorySizeUtil.java:270-326`; `MetricsRegionServerWrapperImpl.java:242-337`; `MetricsRegionServerSource.java:336-357`; `CacheStats.java:276-294,411-415,473`. All as cited, except that `shutdown()` dereferences a null eviction thread (`:1343`, A2) and the products are float (A3). |

**Retained copies and noise counted before the freeze (A3).** Unit: one 65,536-B payload per admitted item, no clone (`Item`
is not an `HFileBlock`; `retain()` returns the same object), plus item, key, `LruCachedBlock` and map node; a refused item returns
at `:535` and is garbage; ±15 % + 1 MiB heap allowance after a discarded warm-up arm. Cluster: one block buffer per cached block
(retained or deep-cloned, one copy either way) plus wrapper, key, `LruCachedBlock` and map node; refused blocks are not retained
after the RPC; clients stopped before heap readings; BC = 70,000 B per block; plateau [H, H + 2·BC) for one sequential scanner;
idle readings 25 s after each scan (10-s JMX cache); at f = 1.2 the 10-s eviction wake brings an idle cache to ≤ min; heap banded
as the same-JVM drop on `clear_block_cache` (0.85–1.15 × the accounted drop), cross-JVM L(f) − L0 recorded only.

| # | Recommendation | Applied? (amendment date and commit, or "left for stage 3") | Why |
|---|---|---|---|
| R1 (A1, A5) | Node paths; `copy-source.sh` copy; no `mvn install` / full build (unit: `mvn -pl hbase-server test` online; cluster: copy of the built distribution); `hbase-daemon.sh` start/stop with pid waits; `HBASE_OPTS=-XX:+UseG1GC`; full restart per value | Applied 2026-12-08, uncommitted (frozen sha256 above) | The filed build overwrites the shared `~/.m2`; ssh to localhost fails; CMS + G1 conflict; region reassignment on a one-RS restart |
| R2 (A2) | Real 64 KiB payload, one ordered `@Test` with warm-up W, heap after finalization + GC per arm, `shutdown()` NPE handled, first refusal and cached-key checks, `evict()` call counter | Applied 2026-12-08 | Heap is the claimed resource; order-7/14 lessons; direct disallow evidence |
| R3 (A3) | Float arithmetic of A and H; exact k, final and failed; overshoot bound; copy count; `BC`, JMX staleness and idle-eviction allowances; same-JVM heap differential | Applied 2026-12-08 | Last-batch lesson: count every copy, state every allowance before the freeze |
| R4 (A4) | Frozen bands and verdict words for both tiers; controls that miss are Not confirmed, never Refuted | Applied 2026-12-08 | Order-3 lesson: band only what the claim needs |
| R5 (A5) | `DisabledRegionSplitPolicy`, compactions off, blockingStoreFiles 200, `wal.provider=filesystem`, `--presplit=4`; TRACE logger for `LruAdaptiveBlockCache`; `clear_block_cache` step | Applied 2026-12-08 | No HFile change between arms; reject line as direct evidence; heap differential |
| R6 | B2f/B3f "≈" values and decimal arithmetic; B3a's build and start/stop commands | Left for stage 3 (recorded in A1, A3 and section D) | Wording of the stage-3 design; the run uses A1–A5 |

**Agreement criteria:** not filled (no run 2, §5.2).

## 2. Environment

| Field | Run 1 |
|---|---|
| Date | 2026-12-08. Session node `pc63` EST; node clock MST = EST − 2 h; HBase, surefire and Maven logs UTC; RS GC log MST. |
| Node (CloudLab name and type) | `pc99` (`node4.jason92-326665.misconfiguration-pg0.cloudlab.umass.edu`), 32 cores, 125 GiB RAM. Node lock `/mydata/s4/NODE-LOCK` held by the coordinator for o27 throughout (`jingsong-hbase-s4 o27 …`, checked by every script run). |
| OS and kernel (`uname -r`) | Ubuntu 22.04.2 LTS, `5.15.0-203-generic` |
| JDK (`java -version`) | OpenJDK `1.8.0_514` (`/usr/lib/jvm/java-8-openjdk-amd64`) for the test, daemons and PE clients; `hadoop` not on `PATH`, `HADOOP_HOME` unset |
| Maven (`mvn -v`) | 3.6.3, online; `-Dhadoop.profile=3.0` |
| Local source copy | `copy-source.sh pc99:$R/src` from the repository's `systems/hbase/source/` (`rel/2.6.7`) at repository commit `425a1a51f` (`run1/copy-source.log`); only the probe class added |
| Distribution | copy of `/mydata/jingsong-s4-hbase/hbase-2.6.7` (built 2026-12-07) at `$R/cluster/hbase`; `HBase 2.6.7`, 272 `lib/` entries, `hbase-mapreduce-2.6.7-tests.jar` present |
| Case-file commit / harness commit | case file as at `425a1a51f`; harness uncommitted at run time (md5 in `run1/FREEZE.txt`) |
| JVMs | Unit: surefire fork, Parallel GC (`PS Scavenge`, `PS MarkSweep`), max heap 2,051,014,656 B; `ClassSize` ARRAY 16, OBJECT 12, REFERENCE 4, `PER_BLOCK_OVERHEAD` 152, key heap 40 (`ENV` line, `run1/unit/lines-TestLruAdaptiveHardLimit.txt`). Cluster: RegionServer `-Xmx1g -XX:+UseG1GC -Xms2g -Xmx2g -XX:+UseG1GC` + GC log (the later `-Xmx2g` wins: JMX heap max 2,147,483,648 in every arm); master, ZooKeeper, PE and shell clients `-Xmx1g` G1 (`run1/cluster/cluster-run-all.log`) |
| Storage for node data | `/mydata` (local LVM, 753 GB, 687 GB free); `hbase.rootdir=file://$R/cluster/data/hbase` |
| Full logs (path, outside the repo) | `pc99:/mydata/jingsong-s4-hbase/hbase.lru.blockcache.hard.capacity.limit.factor-cacheBlock-hardLimitSize-run1/` (`unit/`: surefire output and reports, Maven logs; `cluster/out/<arm>/`: daemon logs (RegionServer logs > 1 MB gzipped), RS GC log, samples, readings, class histograms (gzipped), PE outputs; `cluster-run-all.console`), trimmed after the run to 5.1 MB (§8) |

`$R` = `/mydata/jingsong-s4-hbase/hbase.lru.blockcache.hard.capacity.limit.factor-cacheBlock-hardLimitSize-run1`.

## 3. Runbook defects

None during run 1. The defects found in the audit (filed build and start/stop commands, `restart regionserver`, CMS + G1) were
amended before the freeze (A1, A5).

| # | Run | Step (§9b–§9e) | Problem | Fix | Decision (date) | Case-file commit with the fix |
|---|---|---|---|---|---|---|
| — | — | — | none | — | — | — |

## 4. Run 1

**Scope:** both tiers as amended. Unit: warm-up W, S0.5, S1.0, S1.2, S2.0, N0.5, N1.2, N2.0, C1.2 × 10. Cluster: load, then F03,
F06, F12u, F12s, PC200, BASE (each a full restart, two scans, heap readings, `clear_block_cache`, heap readings, stop).
**Command logs:** `run1/unit/unit-run-run.log`, `run1/cluster/cluster-run-all.log`. The freeze (06:27:59 EST, epoch 1796729279)
is before every reading: surefire ran 11:28:02–11:28:31 UTC (epoch 1796729282–1796729311); the cluster 04:28:36–04:52:49 MST
(epoch 1796729316–1796730769).

### 4.1 Readings

**Unit tier** (`run1/unit/lines-TestLruAdaptiveHardLimit.txt`; bands by `analyze.py`, `run1/unit/analyze-unit.txt`: 0 failed;
surefire `Tests run: 1, Failures: 0, Errors: 0, Skipped: 0`, `run1/unit/org.apache.hadoop.hbase.io.hfile.TestLruAdaptiveHardLimit.txt`;
`WARMUP done` before S0.5). Every arm: O = `getOverhead()` = 8,696, B = 65,728 = `align(key 40) + 65,536 + 152`, A = 10,380,902,
`getCacheDataBlockPercent()` = 100.

| Test or assertion | Result | Evidence (file) |
|---|---|---|
| S0.5 (H 5,190,451) | count 79 = k, final 5,201,208 = O + 79·B ∈ [H, H + B); failed 321 = 400 − k; evicted 0; first refusal item 79 at size 5,201,208 ≥ H; cached keys = items 0–78 | `ROW S0.5` |
| S1.0 (H 10,380,902) | count 158, final 10,393,720, failed 242, evicted 0, cached keys = first 158 | `ROW S1.0` |
| S1.2 (H 12,457,083) | count 190, final 12,497,016, failed 210, evicted 0, cached keys = first 190 | `ROW S1.2` |
| S2.0 (H 20,761,804) | count 316, final 20,778,744, failed 84, evicted 0, cached keys = first 316 | `ROW S2.0` |
| Every admitted insert, S arms | raised `size` by exactly B (exactSteps = okInserts = k) | `ROW S*` |
| Linearity | final(2.0)/final(0.5) = 3.9950 (band \|r − 4\| ≤ 0.0507) | `analyze-unit.txt` U2 |
| Retained heap after GC | S0.5 5,205,528 (1.0008 × final), S1.0 1.0002, S1.2 1.0001, S2.0 0.9998, N0.5 1.0008, N1.2 1.0012, N2.0 1.0002; cache collected in every arm; retained(2.0) − retained(0.5) = 15,569,952 = 0.9995 × 15,577,536 | `ROW *` (`retained`, `collected`) |
| N0.5 (eviction running) | identical to S0.5: final 5,201,208, count 79, failed 321, evicted 0; 321 eviction runs that freed nothing | `ROW N0.5` |
| N1.2 and N2.0 | identical: failed 0, final 10,196,536 ≤ A, max 10,327,992 ≤ A + B, count 155, evicted 245 | `ROW N1.2`, `ROW N2.0` |
| C1.2 × 10 (16 threads) | final 12,497,016–12,825,656 ∈ [H, H + 16·B = 13,508,731); count + failed = 400; evicted 0; overshoot 39,933–368,573 B = 0.6–5.6 B, > B in 9 of 10 repetitions | `CREP 1–10`, `analyze-unit.txt` U6 |
| Warm-up W (discarded) | same as S1.0; retained 10,394,392 | `ROW W` |
| `shutdown()` with no eviction thread (recorded) | `NullPointerException` in all 18 thread-less caches (caught) | `SHUTDOWN_NPE` lines |

**Cluster tier** (readings: `run1/cluster/out/<arm>/reading-*.txt`, `samples.txt`, `rs-s{1,2}-*.txt`, `P/` and `CLR/`
`{heap_info,histogram-excerpt}.txt`, `allocating.txt`, `pe-s{1,2}.out`; bands by `analyze.py`, `run1/cluster/analyze-cluster.txt`:
0 failed. Load: 1,500,000 rows in 36 s → 16 HFiles, 1,584,746,452 B, `run1/cluster/out/load/store-files.txt`; every scan read
1,500,000 rows in 39–42 s with 23,834–23,850 block-cache misses (the data blocks).)

| Capacity value | Run | Observable (§9d) | Reading | Evidence (file) |
|---|---|---|---|---|
| f = 0.3 (H 124,570,832) | F03 | cache class / size | `Allocating BlockCache size=400 MB`; `hfile.LruAdaptiveBlockCache: BlockCache evicted (MB): 0 …` every 10 s; empty size 318,504 | `F03/allocating.txt`, `rs-cache-lines-head.txt`, `reading-start.txt` |
| 0.3 | F03 scan 1 | plateau / count / evicted | 124,631,424 = H + 60,592 (0.87 BC); 1,861 blocks; 0 evicted | `F03/reading-S1.txt` |
| 0.3 | F03 scan 1 | disallow | failed 21,990 = misses 23,846 − inserted 1,856; 21,990 TRACE lines "… current size 118.86 MB has exceeded acceptable size 396 MB. The hard limit size is 118.80 MB, failed to put cacheKey …" | `F03/rs-s1-counts.txt`, `rs-s1-hardlimit-values.txt`, `rs-s1-reject-sample.txt` |
| 0.3 | F03 scan 2 | plateau / disallow | size and count unchanged; failed +21,990 = misses +21,990; hits 1,868 (only the frozen blocks) | `F03/reading-S2.txt`, `rs-s2-counts.txt` |
| 0.3 | F03 | heap | live `Total` 154,677,720 → 29,820,576 after `clear_block_cache` (1,856 blocks evicted): drop 124,857,144 = 1.0044 × accounted drop 124,312,920; live `LruCachedBlock` 1,861 = count | `F03/P/histogram-excerpt.txt`, `CLR/histogram-excerpt.txt`, `reading-CLR.txt`, `clear.out` |
| f = 0.6 (H 249,141,664) | F06 | plateau / disallow | 249,197,648 = H + 55,984 (0.80 BC); 3,722 blocks; 0 evicted; failed 20,130 = 23,846 − 3,716; scan 2 unchanged, failed +20,130 = misses; 20,130 TRACE lines printing 237.60 MB | `F06/reading-S{1,2}.txt`, `rs-s1-*.txt` |
| 0.6 | F06 | heap | drop on clear 248,110,728 = 0.9969 × 248,872,960; live `LruCachedBlock` 3,722 = count | `F06/P/`, `F06/CLR/` |
| 0.3 vs 0.6 | — | scaling | plateau ratio 1.9995; D(0.6) − D(0.3) = 123,253,584 = 0.9895 × (size difference 124,566,224) | `analyze-cluster.txt` C1x |
| 1.2, key absent | F12u | plateau / eviction | S1 = S2 = 398,442,472 ∈ (min − BC, A + BC] (≤ min 398,458,880); evicted 17,890 / 41,708 blocks; failed 0; 0 TRACE reject lines; max sampled 414,676,024 and max eviction `total=` 415,288,524 < H(1.2) 498,283,328 | `F12u/reading-S{1,2}.txt`, `samples.txt`, `rs-s{1,2}-max-evict-total.txt`, `rs-s{1,2}-counts.txt` |
| 1.2, key absent | F12u | heap | drop on clear 397,050,496 = 0.9973 × 398,111,600; live 5,951 = count | `F12u/P/`, `F12u/CLR/` |
| 1.2, key set | F12s | plateau / eviction / heap | 398,448,656; evicted 17,890 / 41,708; failed 0; max `total=` 415,299,010 < H; drop 0.9973 ×; live 5,952 = count | `F12s/*` |
| 200 MiB, f = 1.2 | PC200 (positive control) | plateau / eviction / heap | `Allocating BlockCache size=200 MB`; 199,207,992 ∈ (min 199,229,440 − BC, A + BC]; evicted 20,863 / 44,681; failed 0; max `total=` 207,680,962 < H 249,141,664; drop 0.9967 ×; size(F12u) − size(PC200) = 199,234,480 = 1.0000 × (min400 − min200) | `PC200/*` |
| 1.2, `cacheBlocks=false` | BASE (baseline) | size / L0 | size 349,424 = start size (10 meta/namespace blocks), failed 0, misses 23,850 per scan; live `Total` L0 = 29,655,384 | `BASE/reading-*.txt`, `BASE/P/histogram-excerpt.txt` |
| all | — | L(f) − L0 (recorded) | 125,022,336 (F03), 248,347,520 (F06), 397,257,944 (F12u), 397,302,800 (F12s), 198,610,896 (PC200): 0.998–1.006 × the accounted size − overhead | `analyze-cluster.txt` (REC) |

### 4.2 Conclusion and logic

1. **Validity.** Unit: surefire 1/0/0, `ENV`, `WARMUP done`, `DONE`; every arm's A, H, B, O equal to A3's arithmetic and
   `getCacheDataBlockPercent()` = 100 **[observed: `unit/analyze-unit.txt` U-V0–U-V3]**. Cluster: every arm shows the
   `Allocating BlockCache size=400 MB` (PC200: 200 MB) line and `hfile.LruAdaptiveBlockCache` eviction-thread lines (the
   AdaptiveLRU class, not `LruBlockCache`), heap max 2 GiB, both scans at 1,500,000 rows, six regions as after the load, ≤ 10
   blocks at start and ≥ 23,834 misses per scan, i.e. ≈ 1.57 GB of blocks against H ≤ 475 MiB **[observed:
   `cluster/analyze-cluster.txt` C-V0–C-V2]**. Hold-fixed settings: 16 HFiles before and after the load JVM stopped
   (`load/store-files.txt`), splits and compactions off (`hbase-site.xml` in each arm), no L2 cache, heap tuner off (no range keys),
   clients stopped before every heap reading (`marks.txt`) **[observed]**. Valid.
2. **Readings.** Nothing contradicts another. In F03/F06 each refusal also started a no-op eviction run (43,991 / 40,275
   `eviction started; Attempting to free −… MB` TRACE lines vs 43,980 / 40,260 refusals in the full RS logs) **[observed: node
   RS logs, counted in the self-check]**; this is `runEviction()` at `:532-534` and frees nothing because `size` < min
   **[inferred: source `:756-765`]**. The F03/F06 scan-2 hits (1,868 / 3,732) are the blocks frozen in the cache by scan 1
   **[inferred: count unchanged, misses = refusals]**.
3. **Matched rows.** Unit, B2g "Mode S plateaus in [H, H+B) for every f, failedInserts = N − blockCount" (all four f, exact k),
   "Mode N, 0.5 plateaus at H with no evictions", "Mode N, 1.2 and 2.0 identical and ≤ acceptable + B, failedInserts 0" and
   "Mode C overshoot in (B, 16·B)" (9 of 10 repetitions; the tenth 0.6 B) **[observed: `ROW S*`, `ROW N*`, `CREP`]**. Cluster,
   B3g "f=0.3 and 0.6 plateau at H(f) (±2 blocks), failed inserts grow, evicted = 0; heap tracks the plateau" (+0.87 / +0.80 BC,
   failed = misses − inserted exactly, heap drop 1.004 / 0.997 ×, D difference 0.99 ×) and "f=1.2 run sits at 380–396 MiB with
   failed ≈ 0" (both F12 arms at 379.98 MiB, 0 refusals) **[observed: `F03/`, `F06/`, `F12u/`, `F12s/`]**.
4. **Excluded rows.** Unit: "Mode S grows to ≈ 26.3 MB" — max 20,778,744 at f = 2.0 and exactly O + k·B everywhere; "plateau does
   not scale with f" — 5.20 / 10.39 / 12.50 / 20.78 MB; "Mode C overshoot > 16·B" — max 5.6 B; "failedInserts > 0 in mode N with
   f ≥ 1.0" — 0 **[observed]**. Cluster: "f=0.3 plateau ≈ f=0.6 plateau, or above H + 30·B" — ratio 1.9995, ≤ 0.87 BC over;
   "`blockCacheSize` matches H but live heap does not move with f" — D(0.6) − D(0.3) = 0.99 × the accounted difference; "f=1.2 run
   exceeds 475.2 MiB" — max 415.3 MB (396.06 MiB); "Control does not move the plateau" — moved by exactly min400 − min200;
   "Baseline shows large cache size" — 0 B above the start size **[observed]**.
5. **Observed vs. inferred.** The conclusion rests on observed values only. Inferred and not load-bearing: that the eviction
   runs in F03/F06 and N0.5 come from the reject branch's `runEviction()` and free nothing because `size` < min (part 2); that
   the scan-2 hits are the frozen blocks (part 2); that the C-mode overshoot is the check-then-act race of A3(a) (the only way an
   insert can add after `size` ≥ H, source `:521-540`).
6. **Deviations and gaps.** The optional f = 1.0 cluster value, `jstat` and `VmRSS` were not taken (A5). Per-request overshoot is
   observable only as `size − H` (≤ 0.87 BC, one sequential scanner). The JMX values are cached ≤ 10 s; every banded cluster
   reading was taken ≥ 25 s after the workload, and the f = 1.2 maxima also use the live TRACE `total=` values.
7. **Core question.** Usage followed the constraint: with the factor below ≈ 0.96 (cluster 0.3, 0.6; unit 0.5) or with eviction
   stalled (unit 0.5–2.0), the accounted cache size and the heap it retains stopped at the first insert that reached
   `f × acceptableSize` and scaled linearly with f (parts 1, 3), and the check refused every later block, each refusal counted,
   logged by the reject branch with the computed hard limit, and absent from the cache (parts 3, 4). At the default 1.2 (set or
   absent) the eviction thread holds the cache below the hard limit, so the knob never fires — the expected backstop behaviour
   (part 3). The constraint caps usage.

**Conclusion (one line):** unit B2g rows "Mode S plateaus in [H, H+B)", "Mode N, 0.5 plateaus at H", "Mode N, 1.2 and 2.0
identical" and "Mode C overshoot in (B, 16·B)"; cluster B3g rows "f=0.3 and 0.6 plateau at H(f) … heap tracks the plateau" and
"f=1.2 run sits at 380–396 MiB with failed ≈ 0" — **confirmed**.

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

| Part | Holds? (yes / no) | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | Re-read `unit/org.apache.hadoop.hbase.io.hfile.TestLruAdaptiveHardLimit.txt` (1/0/0/0), the `ENV` line, `cluster/cluster-run-all.log` (RS cmdline `-Xms2g -Xmx2g -XX:+UseG1GC`; seven `ready (12–13 s)` lines (load + six arms); `java after stop:` and `ports after stop:` empty after every arm), each arm's `allocating.txt` and `pe-s{1,2}.out` (`Finished class …ScanTest … for 1500000 rows`). |
| 2. Readings | yes | Full RS logs on the node re-counted before the trim: reject lines F03 43,980, F06 40,260, F12u/F12s/PC200/BASE 0; `eviction started` 43,991 / 40,275 / 179 / 178 / 366 / 21; no `Trying to cache too large` and no ERROR line in any arm. |
| 3. Matched row | yes | `ROW S0.5` … `ROW S2.0` (count, final, failed, firstFail, cachedKeys); `F03/reading-S1.txt` size 124631424, failed 21990, miss 23851 vs start 5; `F03/rs-s1-reject-sample.txt` (the hard limit 118.80 MB); `F03/P/histogram-excerpt.txt` Total 154677720, `LruCachedBlock` 1861; `F03/CLR/histogram-excerpt.txt` Total 29820576; `F06/*` likewise; `F12u/reading-S2.txt` 398442472, failed 0. |
| 4. Excluded rows | yes | `CREP` overshoots (max 368,573 < 16·B 1,051,648); `F12u/rs-s1-max-evict-total.txt` 415288524; `PC200/reading-S2.txt` 199207992; `BASE/reading-S2.txt` size = start size 349424. |
| 5. Observed vs. inferred | yes | The inferred no-op eviction runs agree with the observed TRACE lines (`Attempting to free -379.70 MB of total=311.04 KB` style, negative amounts) and with N0.5's `evictionRuns=321` = 321 refusals. |
| 6. Deviations and gaps | yes | A5 lists the skipped optional items; none is needed by a band. |
| 7. Core question — the steps from reading to answer follow the audited logic | yes | Ceiling follows the knob at four unit and two cluster values (linear, exact to one block), direct disallow evidence (failed = refused items/misses exactly, reject TRACE lines with H, refused keys absent), heap follows the accounted size in both tiers (0.997–1.004), and the controls (N at 1.2 vs 2.0, key set vs absent, 200 MiB, baseline) behave as predicted. |

### 5.2 Run 2?

**No** — 2026-12-08. The conclusion rests on observed readings that meet every frozen band with wide margins (the plateaus are
exact to one block); nothing in §5.1 is unsettled, and the result neither refutes the case nor confirms a bypass.

## 6. Run 2 — fresh AI session (optional)

Not done (§5.2).

## 8. Verdict — AI

Jingsong may overrule any verdict at any time; record an override here with its date and reason.

**Stage-3 estimate:** positive. **Outcome class:** **true positive** (positive, caps).

**Claim tested** (B1): with `hfile.block.cache.policy=AdaptiveLRU`, the L1 block cache's accounted size (`size` / `blockCacheSize`),
and so the heap it retains, never exceeds `hardLimitSize = f × floor(0.99 × maxSize)` by more than one block per concurrent
inserter; the plateau scales linearly with f whenever eviction cannot hold the cache lower (eviction stalled or lagging, or
f < 0.9596); once the plateau is reached further inserts are rejected (`failInsert` grows). "Confirmed" below means this claim held.

| Tier | Verdict (§9a row; for an autonomous file, the B2g / B3g row) | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | **Confirmed — caps** (B2g "Mode S plateaus in [H, H+B) for every f, failedInserts = N − blockCount"; "Mode N, 0.5 plateaus at H with no evictions"; "Mode N, 1.2 and 2.0 identical … failedInserts 0"; "Mode C overshoot in (B, 16·B)") | caps | run 1 + self-check | 2026-12-08 |
| Cluster | **Confirmed — caps** (B3g "f=0.3 and 0.6 plateau at H(f) (±2 blocks), failed inserts grow, evicted = 0; heap tracks the plateau"; "f=1.2 run sits at 380–396 MiB with failed ≈ 0") | caps | run 1 + self-check | 2026-12-08 |

**Positive control:** not required (positive estimate); B3's 200 MiB control moved the plateau by exactly min400 − min200
(199,234,480 B), and the unit tier's mode N at 0.5 reproduced the stalled plateau without the `evict()` override.

**Retry:** none (strong class; no verdict hinged on a design defect; playbook §1 entry rule).

**Findings beyond the verdict** (for the owner; upstream / doc candidates, check JIRA first):
- **A factor below `minFactor/acceptableFactor` (≈ 0.96) freezes the cache.** `evict()` frees only down to `minSize` (0.95 ×
  max), so with `hardLimitSize` < `minSize` nothing is ever evicted: the first H bytes of blocks stay for the life of the
  RegionServer and every later block is refused and re-read from disk on each access (F03: scan 2 had 1,868 hits and 21,990
  refusals; the cached set never changed). The key has no bounds check (`:339`, `:410`) and no `hbase-default.xml` entry.
- **Each refusal wakes the eviction thread for a no-op run** (`:532-534`): 43,991 `eviction started; Attempting to free −379.70 MB`
  TRACE lines for 43,980 refusals in F03; in the unit tier `CacheStats.getEvictionCount()` counted 321 eviction runs that freed
  nothing (N0.5), because `stats.evict()` is in the `finally` of `evict()` even on the early return.
- **The reject-branch TRACE message is misleading** (`:526-531`): "current size 118.86 MB has exceeded acceptable size 396 MB.
  The hard limit size is 118.80 MB" — the size had reached the (lower) hard limit, not the acceptable size.
- The check-then-act race of A3(a) is real: 16 concurrent inserters overshot H by up to 5.6 blocks (9 of 10 repetitions > 1 block),
  within the T·B bound.
- `LruAdaptiveBlockCache.shutdown()` throws `NullPointerException` for a cache built without an eviction thread (`:1343`; 18 of 18
  here; already reported by orders 24 and 25).

**Node state after the run:** no java process, no listener on 2181/16000/16010/16020/16030, no helper process; run folder
trimmed (source copy, distribution copy, data and pid dirs deleted; RegionServer logs > 1 MB and full histograms gzipped) to
5.1 MB: `pc99:/mydata/jingsong-s4-hbase/hbase.lru.blockcache.hard.capacity.limit.factor-cacheBlock-hardLimitSize-run1/`. Node
lock left to the coordinator.

**Feedback filed:** the case file's section D "Stage-4 feedback" (in `case-amended.md`, with A1–A5 as dated amendments; the
coordinator files it). No section of the claim needed a correction; R6 is left for stage 3.

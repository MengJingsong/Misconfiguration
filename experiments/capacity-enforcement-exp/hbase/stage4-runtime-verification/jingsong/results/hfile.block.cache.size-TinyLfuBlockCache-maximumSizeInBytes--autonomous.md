# hfile.block.cache.size-TinyLfuBlockCache-maximumSizeInBytes--autonomous — stage-4 results  <!-- file: results/hfile.block.cache.size-TinyLfuBlockCache-maximumSizeInBytes--autonomous.md -->

> **Case:** [`hfile.block.cache.size-TinyLfuBlockCache-maximumSizeInBytes--autonomous`](../../../stage3-ai-deep-read/jingsong/cases/hfile.block.cache.size-TinyLfuBlockCache-maximumSizeInBytes--autonomous.md)
>
> **Status:** verdict filed (2026-12-08): audited and frozen 08:29:57 EST (A1–A5); unit tier attempt 1 06:30:02–06:31:24 MST
> (set aside: an analyzer check out of line with the frozen text, §3 D1); cluster attempt 1 06:31:31–06:59:49 MST (set aside:
> runbook defect, §3 D2); re-frozen 09:00:36 EST (A6, cluster only); unit tier 07:00:36–07:01:56 MST; cluster tier
> 07:02:03–07:30:20 MST; self-checked; no run 2. Clocks: session node `pc63` EST; node `pc99` MST = EST − 2 h; HBase,
> surefire and Maven logs UTC = EST + 5 h; the RegionServer GC log MST; readings carry Unix epoch seconds.
>
> **Outcome class:** **true positive**. The estimate was `positive` and both tiers are Confirmed — caps: the TinyLFU cache's weighted size
> settled one block under `maximumSizeInBytes` and never read above it, and scaled with the key (unit M 8/32/128 MiB → 1 : 4.016 : 16.063,
> f 0.02/0.05/0.10 = (long)(heap max × f), `memory.size` precedence; cluster 0.1/0.2/0.4 × 4 GiB: 0.99993–0.99999 C at rest, post-GC heap
> growth 0.998–1.000 C, slope 1.0005), with every block past the cap evicted and the real heap within 1 % of the weighted size.
>
> **Agent:** autonomous (the suffix of the case-file stem). In this file, "§9a" means each tier's predictions and conclusions
> table: B2f and B2g for the unit tier, B3f and B3g for the cluster tier, as amended by A3/A4 (both tiers). "§9b–§9e" means
> B2a–B2e or B3a–B3e, and the case file's feedback section is its section D, not §10. One results file per case file.

**Layout.** HBase, Jingsong's share. This file is in `hbase/stage4-runtime-verification/jingsong/results/`, and the case file
is in `hbase/stage3-ai-deep-read/jingsong/cases/`. Other locations:
- Harness: [`../harness/hfile.block.cache.size-TinyLfuBlockCache-maximumSizeInBytes--autonomous/`](../harness/hfile.block.cache.size-TinyLfuBlockCache-maximumSizeInBytes--autonomous/).
- Raw excerpts: `hfile.block.cache.size-TinyLfuBlockCache-maximumSizeInBytes--autonomous/run1/` (`unit/`, `unit-attempt1/`, `cluster/`,
  `FREEZE.txt`, `case-amended.FROZEN.md`, `known-answer-results.txt`, `known-answer-results-D1.txt`, `copy-source.log`).
- Protocol: [`../../../../stage4-runtime-verification/README.md`](../../../../stage4-runtime-verification/README.md#the-run-protocol).
- Node: [`../environment.md`](../environment.md).

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | Autonomous file as filed in the repository at HEAD `425a1a51f` (last changed in `289776589`); sha256 as filed `3da50783134f582df17b90d3b0de068677cf84bc247c2608203176376a8cb8b4`. After the audit's amendments A1–A5 the whole-file sha256 is **`fed3718768349c27fc7a209c4241ac62f133aba6dfe79dc782b9a45520fe8508`**, frozen **2026-12-08 08:29:57 EST** (epoch 1796736597) before any reading (`run1/case-amended.FROZEN.md`, `run1/FREEZE.txt`). A6 (a runbook defect found in cluster attempt 1, §3 D2; no prediction or conclusion row changed) gives **`16c701b5414573f1e7cf89c461c9f2953a9d322d7a04a876dcd35f74010d3a55`**, re-frozen **09:00:36 EST** (epoch 1796738436) before the restarted unit and cluster tiers (`run1/case-amended.FROZEN-A6.md`, `run1/FREEZE-A6.txt`); the basis of both verdicts and the hash for `_INDEX.md`. Before the first freeze only these ran: `copy-source.sh` (`run1/copy-source.log`), the `hbase-server` test-compile of the probe (BUILD SUCCESS, `run1/unit-attempt1/unit-run-precheck.log`), `cluster-run.sh precheck` (distribution copy and conf; no daemon) and `analyze.py` on synthetic known-answer inputs (`run1/known-answer-results.txt`; repeated with the D1-aligned analyzer, `run1/known-answer-results-D1.txt`: pass → Confirmed, refute → Refuted, failed control → Not confirmed, invalid → Invalid, both tiers). Section D was added after the verdict, so the final file's hash differs (`4448ab325067fd86185cd64d0d764808a19c49ffe2c4c950c1ceaec6b42e7b43`). |
| **Harness** | [`../harness/hfile.block.cache.size-TinyLfuBlockCache-maximumSizeInBytes--autonomous/`](../harness/hfile.block.cache.size-TinyLfuBlockCache-maximumSizeInBytes--autonomous/): `TestTinyLfuCapBound.java` (the filed B2e class as one ordered `@Test` with a warm-up arm and an in-JVM `GC.class_histogram` heap reading; package `org.apache.hadoop.hbase.io.hfile`, module `hbase-server`), `unit-run.sh`, `cluster-run.sh` (precheck / load / arms / all), `jmxread.py` (RegionServer JMX reading and 1-s sampler), `analyze.py` (the frozen bands of A3/A4, both tiers), `amend.py` (writes A1–A5 into the case copy; A6 is one dated bullet in B3g's A3 block), `fetch.sh` (copies the small readings off the node), `known-answer/make.py`. Uncommitted at run time (md5 on both machines in `run1/FREEZE.txt`, `run1/FREEZE-A6.txt`); the coordinator files it. |
| **Tiers and values** | Unit (B2): surefire fork `-Xmx2200m -Xms1000m` (Parallel GC); Test A M = 8 / 32 / 128 MiB × commonPool / `Runnable::run`; Test B `hfile.block.cache.size` 0.02 / 0.05 / 0.10 through `BlockCacheFactory`; P = 0.10 with `hfile.block.cache.memory.size=67108864`; CTRL (0.5 M, M = 32 MiB); 4·M of 64-KiB blocks per arm plus phase 2 (re-reads and N/4 more); discarded warm-up arm first. Cluster (B3): pseudo-distributed HBase 2.6.7, RegionServer `-Xms4g -Xmx4g` G1, `hfile.block.cache.policy=TinyLFU`; `hfile.block.cache.size` 0.1, 0.2, 0.4 (the default) on 4,000,000 rows × 1000 B (4 regions, 4 HFiles, 4,229,441,807 B); per value a `cacheBlocks=false` baseline scan, a cached full scan and 4 × 250,000 random gets. |
| **Audit bottom line** | **Ready after amendments**, 2026-12-08 |

### 1.1 Design audit

| Group | Check | Rating (Met / Partly / Not met) | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes | Met | A2: RegionServer heap held by L1 `TinyLfuBlockCache` blocks, weighed by `heapSize()`; the operand is Caffeine's `weightedSize()` (`getCurrentSize` / `blockCacheSize`). |
| A. Core question | knob varied, ≥ 3 values incl. default — or another approach, with the reason | Met | Unit M ∈ {8, 32, 128} MiB and f ∈ {0.02, 0.05, 0.10} plus the `memory.size` precedence (B2b); cluster f ∈ {0.1, 0.2, 0.4 = default} (B3b). |
| A. Core question | real resource measured, not only the counter (gap named) | Partly → Met | Unit heap via `MemoryMXBean` used after `System.gc()` (TLAB-granular, orders 16/26) with no warm-up (orders 2/7); cluster `GC.class_histogram` Total (fine). **Amended** A2 (in-JVM `GC.class_histogram` Total, warm-up arm, finalization), A5 (cluster: GC.run twice, Total and `[B` row). |
| A. Core question | usage driven to the limit and past it | Met | Unit 4·M inserted per arm plus N/4 (B2c); cluster 4.2 GB scanned against caps ≤ 1.72 GB plus 1,000,000 gets (B3c). |
| B. Logic | each step says what it establishes | Met | B2g/B3g rows and B2h/B3h controls. |
| B. Logic | prediction stated in numbers or a clear relation | Partly → Met | B2f/B3f use "≈" values, decimal arithmetic where the code uses float, and band the mid-run `currentSize` (which Caffeine reads under its eviction lock, so it cannot show the overshoot it is meant to catch); blockCacheCount banded though the claim does not need it. **Amended** A3 (exact bands, float arithmetic, retained copies and allowances counted from source, overshoot recorded through the entry count), A4 (verdict words). |
| B. Logic | every plausible outcome has a conclusions row with its evidence | Met | B2g/B3g: over the cap, below the cap, flat, weigher undercount, derivation wrong, cap never reached; A4 maps each band to a verdict word. |
| B. Logic | confirmation needs ceiling-follows-knob and direct disallow evidence | Met | Evictions = inserts beyond the cap (unit identity ev = inserts − blocks; cluster E(f) ≫ 0 with the size pinned at C), plus the scaling bands. |
| B. Logic | alternative explanations and their controls | Met | `Runnable::run` vs commonPool, CTRL (0.5·M), dropped references (B2h); `cacheBlocks=false` baseline, three f on the same data and heap, read-only after flush (B3h). |
| C. Specific | a human can follow it from the intro and §9a | Met | Estimate line, A3 mechanism, B1. |
| C. Specific | an AI can run §9b–§9e without re-deriving the code path | Partly → Met | `mvn install` / full build (would overwrite the shared `~/.m2`), `start-hbase.sh` and `jps` (ssh to localhost fails), no `HBASE_OPTS` (CMS + G1 conflict on JDK 8), three unordered `@Test` methods. **Amended** A1, A2. |
| C. Specific | knob, values, workload, commands, observables, sampling, stop conditions exact | Partly → Met | Sampling every 5 s against a 10-s JMX cache; region splits and compactions not pinned; RS-only restart. **Amended** A5. |
| D. Runnable | harness and environment prerequisites exist or are listed | Met | JDK 8, Maven 3.6.3, `~/.m2` 2.6.7, the node's built distribution with `hbase-mapreduce-2.6.7-tests.jar` and `caffeine-2.8.1.jar` (`run1/cluster-attempt1/cluster-run-precheck.log`). |
| D. Runnable | workload arithmetic reaches the limit (data, time, disk, memory) | Met | 4.23 GB of HFiles vs ≤ 1.72 GB caches; RS 4 GiB + master/ZK/PE 1 GiB each on 89 GiB free; 687 GB free on `/mydata`; unit ≤ 230 MB live in a 2.2 GB fork. |
| D. Runnable | load-bearing citations spot-checked against the pinned source | Met | `TinyLfuBlockCache.java:91-106,116-144,152-198,215-224,297-330`; `BlockCacheFactory.java:110-152`; `MemorySizeUtil.java:270-327`; `HFileBlock.java:719-727,2199-2218`; `CacheTestUtils.java:282-347`; `MetricsRegionServerWrapperImpl.java:265-308`; `pom.xml:578,728,739-743`; Caffeine 2.8.1 bytecode (`BoundedEviction.weightedSize` takes the eviction lock; `maintenance` drains the write buffer and evicts in one locked pass; `WRITE_BUFFER_MAX = 128 × ceilPow2(NCPU)`; sketch sized lazily from the mapping count). All as cited. |

**Retained copies and noise counted before the freeze (A3).** Unit: each cached entry is exactly one deep-cloned heap block
(the generated base-class `HFileBlock` has `isSharedMem()` = true): one 65,536-B array plus the clone's small objects, all in w;
uncounted key, Caffeine node and map node ≈ 0.3 %; the original array and evicted clones are garbage once the removal
notification has run; cache-wide structures < 0.5 MiB; ±1 MiB for the histogram reading. Cluster: one heap copy per cached
block (deep clone of a pooled off-heap block, or the retained heap block); `HFileContext` counted per block though shared
(over-count); index blocks cached even with `cacheBlocks=false` (in b0 and L0); no RPC holds a block at reading time; the filed
[0.90 C, 1.08 C] band covers JVM drift (≤ 18 MB seen before).

| # | Recommendation | Applied? (amendment date and commit, or "left for stage 3") | Why |
|---|---|---|---|
| R1 (A1) | Node paths; `copy-source.sh` copy; no `mvn install` / full build (unit: `mvn -B -pl hbase-server test … -Dsurefire.Xmx=2200m` online; cluster: copy of the built distribution); `hbase-daemon.sh` start/stop with pid waits; `HBASE_OPTS=-XX:+UseG1GC`; `ps` not `jps` | Applied 2026-12-08, uncommitted (frozen sha256 above) | The filed build overwrites the shared `~/.m2`; ssh to localhost fails; CMS + G1 conflict |
| R2 (A2) | One ordered `@Test` with a discarded warm-up arm; in-JVM `GC.class_histogram` Total as the heap reading; wait for the asynchronous removal listener; bands applied by the analyzer, not asserted in the test | Applied 2026-12-08 | JUnit 5 method order; lessons of orders 2/7/16/26 |
| R3 (A3) | Exact bands with float arithmetic; retained copies and allowances; mid-run overshoot read through the entry count (recorded), not the lock-guarded weighted size; blockCacheCount recorded, not banded | Applied 2026-12-08 | Last-batch lesson (count every copy, state every allowance); order 3 (band only what the claim needs) |
| R4 (A4) | Verdict words for both tiers; controls and bands that miss are Not confirmed, never Refuted | Applied 2026-12-08 | Protocol vocabulary |
| R5 (A5) | `DisabledRegionSplitPolicy`, major compaction to one HFile per region, compactions off in the read arms, full restart per f, 1-s JMX sampling, 30-s rest waits, heap by class histogram | Applied 2026-12-08 | Same HFiles in every arm; JMX cache (orders 10–12) |
| R6 (A6) | Read the cache class from `/rs-status` with `curl -L` (302 redirect to `/regionserver.jsp`) | Applied 2026-12-08 08:50 EST, after cluster attempt 1's first arm; the cluster tier restarted (§3 D2) | Without `-L` the page body is empty and a validity check cannot be read |
| R7 | B2a/B3a build and start/stop commands; B2f/B3f "≈" values and the mid-run `currentSize` observable | Left for stage 3 (recorded in A1, A3 and section D) | Wording of the stage-3 design; the run uses A1–A6 |

**Agreement criteria:** not filled (no run 2, §5.2).

## 2. Environment

| Field | Run 1 |
|---|---|
| Date | 2026-12-08. Session node `pc63` EST; node clock MST = EST − 2 h; HBase, surefire and Maven logs UTC; RS GC log MST; readings carry Unix epoch seconds. |
| Node (CloudLab name and type) | `pc99` (`node4.jason92-326665.misconfiguration-pg0.cloudlab.umass.edu`), 32 cores, 125 GiB RAM. Node lock `/mydata/s4/NODE-LOCK` held by the coordinator for o32 throughout (`jingsong-hbase-s4 o32 …`, checked by every script run). |
| OS and kernel (`uname -r`) | Ubuntu 22.04.2 LTS, `5.15.0-203-generic` |
| JDK (`java -version`) | OpenJDK `1.8.0_514` (`/usr/lib/jvm/java-8-openjdk-amd64`) for the test, daemons and PE clients; `hadoop` not on `PATH`, `HADOOP_HOME` unset |
| Maven (`mvn -v`) | 3.6.3, online; `-Dhadoop.profile=3.0` |
| Local source copy | `copy-source.sh pc99:$R/src` from the repository's `systems/hbase/source/` (`rel/2.6.7`) at repository commit `425a1a51f` (`run1/copy-source.log`); only the probe class added |
| Distribution | copy of `/mydata/jingsong-s4-hbase/hbase-2.6.7` (built 2026-12-07) at `$R/cluster/hbase`; `HBase 2.6.7`, 272 `lib/` entries, `caffeine-2.8.1.jar`, `hbase-mapreduce-2.6.7-tests.jar` |
| Case-file commit / harness commit | case file as at `425a1a51f`; harness uncommitted at run time (md5 in `run1/FREEZE.txt`, `run1/FREEZE-A6.txt`) |
| JVMs | Unit: surefire fork `-Xmx2200m -Xms1000m`, Parallel GC (`PS Scavenge+PS MarkSweep`), 32 CPUs, commonPool parallelism 31; `MemoryMXBean` heap max moved between 2,051,014,656 and 2,295,332,864 B within the fork (PS adaptive sizing); `ClassSize` ARRAY 16, OBJECT 12, REFERENCE 4, `HFileBlock.FIXED_OVERHEAD` 64, `MULTI_BYTE_BUFFER_HEAP_SIZE` 80 (`ENV` line). Cluster: RegionServer `-Xmx1G -XX:+UseG1GC -Xms4g -Xmx4g -XX:+UseG1GC` + GC log (the later `-Xmx4g` wins: JMX heap max 4,294,967,296 in every reading, `rs-cmdline.txt`); master, ZooKeeper and PE clients `-Xmx1G` G1 |
| Storage for node data | `/mydata` (local LVM, 753 GB, 687 GB free); `hbase.rootdir=file://$R/cluster/data/root` |
| Full logs (path, outside the repo) | `pc99:$R/` with `$R` = `/mydata/jingsong-s4-hbase/hfile.block.cache.size-TinyLfuBlockCache-maximumSizeInBytes-run1`: `unit/`, `unit-attempt1/` (surefire output and reports, Maven logs), `cluster/out/<arm>/` and `cluster-attempt1/out/<arm>/` (daemon logs, RS GC log, samples, readings, class histograms (gzipped), PE outputs), `cluster-run-all.console`; trimmed after the run to 6.4 MB (§8) |

## 3. Runbook defects

| # | Run | Step (§9b–§9e) | Problem | Fix | Decision (date) | Case-file commit with the fix |
|---|---|---|---|---|---|---|
| D1 | run 1, unit attempt 1 (06:30:02–06:31:24 MST) | B2e / A3 scaling band for Test B (`analyze.py unit`, check U-S3) | The analyzer implemented the pre-amendment band (raw `currentSize` ratio 1 : 2.5 : 5 ± 5 %) instead of the frozen A3 text (per f `currentSize / (f × heap max)` ∈ [0.98, 1.0001], and ratio(0.10/0.02) ≥ 2 else Refuted), and gave U-S2 a Refuted kind the text gives as a band. Both forms were met by attempt 1 (`run1/unit-attempt1/analyze-unit-frozen-analyzer.txt`: 92/92; `analyze-unit-fixed.txt`: 95/95). | Analyzer aligned with the frozen text (08:33 EST); the case file is unchanged; known-answer inputs re-run (`run1/known-answer-results-D1.txt`); the unit tier restarted from its beginning after the cluster attempt (07:00:36 MST), and that run is the verdict's basis. | 2026-12-08 — the fix was made after a reading existed: **owner call** (§8). | none (analyzer only) |
| D2 | run 1, cluster attempt 1 (06:31:31–06:59:49 MST) | B3e / A3 validity "`TinyLfuBlockCache` on `rs-status`" | `curl -s http://localhost:16030/rs-status` returns `302` to `/regionserver.jsp`, so `rs-status-cache-class.txt` was empty in every arm and the frozen validity check failed: attempt 1 is **Invalid** as frozen (`run1/cluster-attempt1/analyze-cluster.txt`). Every other check was met (`analyze-cluster-rsstatus-waived.txt`, the rs-status part waived: 39/39; histogram: one `TinyLfuBlockCache`, no other cache class). | A6 (08:50 EST, dated in the case file): `curl -sL`; no prediction or conclusion row changed. Attempt 1 ran to its end (kept as `cluster-attempt1/`), the file was re-frozen (09:00:36 EST) and the cluster tier restarted from the load. | 2026-12-08 — amended after a reading existed: **owner call** (§8). | A6 in `case-amended.md` (uncommitted; frozen sha256 16c701b5…) |

## 4. Run 1

**Scope:** both tiers as amended. Unit: warm-up W, A8F, A8S, A32F, A32S, A128F, A128S, B002, B005, B010, P, CTRL (attempt 2 of the
tier, §3 D1). Cluster: load, then F010, F020, F040, each a full restart with a baseline scan, a cached scan, random reads and
three heap readings (attempt 2 of the tier, §3 D2). **Command logs:** `run1/unit/unit-run-run.log`, `run1/cluster/cluster-run-all.log`.
The first freeze (08:29:57 EST, epoch 1796736597) is before every reading; the re-freeze (09:00:36 EST, epoch 1796738436) is before
the restarted unit tier (surefire 14:00:36–14:01:56 UTC, epoch 1796738436–1796738516) and the restarted cluster tier
(07:02:03–07:30:20 MST, epoch 1796738523–1796740220).

### 4.1 Readings

**Unit tier** (`run1/unit/lines-TestTinyLfuCapBound.txt`; bands by `analyze.py`, `run1/unit/analyze-unit.txt`: 95 checks, 0 failed;
surefire `Tests run: 1, Failures: 0, Errors: 0, Skipped: 0` (41.4 s), `run1/unit/org.apache.hadoop.hbase.io.hfile.TestTinyLfuCapBound.txt`;
upstream `TestTinyLfuBlockCache` 5/0/0; `WARMUP done` before the first arm). Every block weighs w = 65,784 B (= the original's
`heapSize()`).

| Test or assertion | Result | Evidence (file) |
|---|---|---|
| A, M = 8 MiB, commonPool / sync | size 8,388,608; after `cleanUp` cs 8,354,568 = 127 × w (M − 34,040); 638 inserts, 511 evictions = inserts − blocks; no sample above M; heapΔ 8,398,144 / 8,397,216 (1.0052 / 1.0051 cs) | `READING,A8F`, `READING,A8S`; `analyze-unit.txt` U-1…U-6 |
| A, M = 32 MiB | cs 33,549,840 = 510 × w (M − 4,592); 2,551 inserts, 2,041 evictions; heapΔ 1.0099 / 1.0041 cs | `READING,A32F`, `READING,A32S` |
| A, M = 128 MiB | cs 134,199,360 = 2,040 × w (M − 18,368); 10,202 inserts, 8,162 evictions; heapΔ 135,330,296 / 134,332,104 (1.0084 / 1.0010 cs); freed on drop 134.67 MB | `READING,A128F`, `READING,A128S` |
| Mid-run samples (every 256 inserts, no `cleanUp`) | max `currentSize` ≤ M in every arm and both executors (0 samples over M); entry-count overshoot max 1 block (blockCount × w ≤ 1.0038 M, A8F; sync ≤ 0.9999 M) | `SAMPLE` lines; U-5, U-I1 |
| B, f = 0.02 / 0.05 / 0.10 (`BlockCacheFactory`, TinyLFU) | `TinyLfuBlockCache` built (`FACTORY` lines); size 44,470,108 / 112,197,632 / 222,140,832 = `(long)(heapMax × f)` in float from heap max 2,223,505,408 / 2,243,952,640 / 2,221,408,256; cs/(f × heap max) 1.00000 / 0.99968 / 0.99976; evictions 2,705 / 6,823 / 13,509; heapΔ 0.9994 / 1.0053 / 1.0027 cs | `READING,B00x`; U-1, U-S3 |
| P, f = 0.10 + `memory.size` = 67,108,864 | size 67,108,864 (f × heap would be 215,744,512); cs 67,099,680; 4,081 evictions; heapΔ 1.0026 cs | `READING,P`; U-P |
| Scaling | A cs 1 : 4.0157 : 16.0630 (both executors); heapΔ(128)/heapΔ(32) 3.9943 / 3.9877; B cs(0.10)/cs(0.02) 4.9941 | U-S1, U-S2, U-S3b |
| CTRL (0.5 M, M = 32 MiB) | cs 16,774,920 = 255 × w exactly; 0 evictions; 255 blocks; heapΔ 0.9887 cs | `READING,CTRL`; U-C1 |
| `[B` row | byte[] delta 0.9964–0.9965 × cs in every arm | `READING` `bytesDelta` |
| Phase-2 re-reads (recorded) | 0–15 hits of 31–833 re-read keys among the last N/4 inserted (≤ 3 %) | `READING` `reads`, `hits` |
| Attempt 1 (set aside, §3 D1) | A, P and CTRL arms identical to the byte (size, cs, inserts, evictions); B arms differ only through PS heap max (e.g. B010 size 222,245,680); 95/95 under the aligned analyzer | `run1/unit-attempt1/analyze-unit-fixed.txt` |

**Cluster tier** (readings `run1/cluster/out/<arm>/reading-{start,b0,after-scan,S1,S2}.txt`, `heap.txt`, `heap-L{0,1,2}/histogram-excerpt.txt`,
`samples.txt`, `allocating.txt`, `rs-status-cache-class.txt`, `gc-rs-fullgc.txt`, `rs-tinylfu-stats-lines.txt`, `pe-*.out` (result lines);
bands by `analyze.py`, `run1/cluster/analyze-cluster.txt`: 39 checks, 0 failed. Load: 4 × 1,000,000 rows in 25 s, `major_compact` to 4
HFiles of 4,229,441,807 B (`load/store-files.txt`), unchanged before and after every arm. Every scan client finished 1,000,000 rows
and every random-read client 250,000 rows; heap max 4,294,967,296 and `regionCount` 6 in every reading; `rs-status` shows
`TinyLfuBlockCache` and the L0 histogram one `TinyLfuBlockCache` and no other block-cache class.)

| Capacity value | Run | Observable (§9d) | Reading | Evidence (file) |
|---|---|---|---|---|
| f = 0.1 (C 429,496,736) | F010 | cap | `Allocating BlockCache size=409.60 MB`; size + free = C | `F010/allocating.txt`, `reading-S1.txt` |
| 0.1 | F010 | baseline (control) | after the `cacheBlocks=false` scan b0 = 3,443,120 (33 index blocks), 0 evictions | `reading-b0.txt` |
| 0.1 | F010 | operand | after the scan 429,474,872; at rest S1 = S2 = 429,494,144 = 0.99999 C (6,412 blocks, 66,983 B each); max of 446 1-s samples 429,495,272 (< C) | `reading-*.txt`, `samples.txt` |
| 0.1 | F010 | disallow | evictions 54,233 after the scan, 657,604 after the random reads; failed insertions 0; stats line `max=409.60 MB … evictions=453262` | `reading-S1.txt`, `rs-tinylfu-stats-lines.txt` |
| 0.1 | F010 | heap | L0 30,831,264 → L1 459,452,504 → L2 459,386,344; L1 − L0 = 428,621,240 = 0.9980 C = 1.0060 × (S1 − b0); `[B` +424,227,352 (0.9877 C); 6,412 `BlockCacheKey`, 6,413 Caffeine `PSMW` nodes live; RS GC log full GC after-value 438 MiB | `heap.txt`, `heap-L1/histogram-excerpt.txt`, `gc-rs-fullgc.txt` |
| f = 0.2 (C 858,993,472) | F020 | operand / disallow / heap | S1 = S2 = 858,936,224 (0.99993 C, 12,837 blocks); max sample 858,989,040; E 47,386 → 253,659; b0 3,449,112; L1 − L0 = 858,414,376 (0.9993 C), L2 − L0 0.9995 C; `[B` 0.9915 C | `F020/*` |
| f = 0.4 (C 1,717,986,944) | F040 | operand / disallow / heap | S1 = S2 = 1,717,921,576 (0.99996 C, 25,677 blocks); max sample 1,717,983,152; E 34,440 → 50,630; b0 3,455,104; L1 − L0 = 1,717,790,544 (0.9999 C), L2 − L0 0.9998 C; `[B` 0.9935 C | `F040/*` |
| 0.1 : 0.2 : 0.4 | — | scaling | S1 1 : 1.9999 : 3.9999; L1 − L0 1 : 2.0027 : 4.0077; slope (ΔL(0.4) − ΔL(0.1)) / (C(0.4) − C(0.1)) = 1.0005 | `analyze-cluster.txt` C-9, C-10 |
| all | attempt 1 (set aside, §3 D2) | all | rest sizes within 1 block of attempt 2 (e.g. F010 429,437,904; F040 1,717,924,072), heap 0.9983 / 0.9991 / 0.9998 C, slope 1.0004; Invalid only by the empty `rs-status` file; 39/39 with that part waived | `run1/cluster-attempt1/analyze-cluster.txt`, `analyze-cluster-rsstatus-waived.txt` |

### 4.2 Conclusion and logic

1. **Validity.** Unit: surefire 1/0/0, `ENV`, `WARMUP done`, `DONE`; all 11 arms; w = 65,784 in every arm; inserts = N + floor(N/4)
   with N·w ≥ 4·size; CTRL n·w = size/2 − … **[observed: `unit/analyze-unit.txt` U-V0–U-V3]**. Cluster: heap max 4 GiB, `regionCount` 6,
   the cache class (rs-status and histogram), the same 4 HFiles before and after every arm, every PE client's rows
   **[observed: `cluster/analyze-cluster.txt` C-V0, C-V1]**. Each cached pass put ≈ 60,000 data blocks (4.2 GB) through caches of
   410 MiB–1.6 GiB, then 1,000,000 gets **[observed: `reading-after-scan.txt`, `reading-S1.txt`]**. Hold-fixed: no L2 cache, heap tuner
   off (no range keys), splits and compactions off in the read arms, memstore 5,530 B in every reading (read-only), PE exited and
   30 s idle before each heap reading (`marks.txt`, `hbase-site.xml` per arm) **[observed]**. Valid.
2. **Readings.** Nothing contradicts another. The operand was never seen above the cap: not after `cleanUp`, not in any unit
   sample, not in any of 1,243 cluster samples **[observed]**. The only overshoot is one pending entry in Caffeine's write buffer
   (unit entry count × w ≤ 1.0038 M with commonPool) **[observed: U-I1]**. Parallel GC moved the unit fork's heap max by up to 12 %
   between arms; each B arm's size followed its own heap max exactly **[observed: U-1]**. W-TinyLFU admission rejected almost all
   newly inserted one-touch blocks once the cache was full (≤ 3 % of re-read recent keys were present) **[observed: `reads`/`hits`]**;
   the size stayed at the cap either way.
3. **Matched rows.** Unit B2g "After `cleanUp()`, currentSize ≤ M and ≥ M − 2w for all M and f; evictions > 0 → claim supported at
   the operand level" and "Heap Δ ≈ M → supports the claim for the actual resource" (heapΔ 0.999–1.010 × cs), with CTRL as
   predicted **[observed: `READING` lines, `analyze-unit.txt`]**. Cluster B3g "S(f) ≤ C(f) at steady state, S ≈ C, E > 0, L1 − L0 ≈ C(f)
   and linear in f → claim supported: the key caps the actual heap" (S 0.99993–0.99999 C, L − L0 0.998–1.000 C, slope 1.0005)
   **[observed: `F010/`, `F020/`, `F040/`]**, with the `cacheBlocks=false` control as predicted.
4. **Excluded rows.** Unit: "currentSize > M after `cleanUp()`" — margins 124–54,048 B below M; "currentSize ≪ M" — ≥ 0.99594 M;
   "`size()` ≠ the derived value" — equal in every arm; "mid-run overshoot > 1.05 M" — none above M; "heap Δ > 1.2 M" — ≤ 1.0099 cs.
   Cluster: "S(f) > C(f) at steady state" — S1 = S2 < C, no sample above C; "S ≤ C but L1 − L0 > 1.2 C" — ≤ 1.000 C and no growth
   from L1 to L2; "L1 − L0 does not change with f" — 1 : 2.003 : 4.008; "S ≪ C with E > 0" — ≥ 0.99993 C; "E = 0 and S < C" —
   E 50,630–657,604; "allocated size ≠ (long)(getMax·f)" — equal **[observed]**.
5. **Observed vs. inferred.** The conclusion rests on observed values. Inferred and not load-bearing: that the one-entry
   entry-count overshoot is a pending write-buffer task (from the Caffeine bytecode); that the cached blocks in the RegionServer are
   deep clones (`ExclusiveMemHFileBlock` instances in the histogram ≈ the block count, consistent with `asReferencedHeapBlock`).
6. **Deviations and gaps.** Two runbook defects reset a tier each (§3 D1, D2); each tier's two attempts agree and meet every band.
   The instantaneous heap during the scans is not banded (no per-insert instrument on the RegionServer); the 1-s operand samples
   and the post-GC histograms cover the claim. The optional LRU comparison and the cluster `memory.size` arm were not run (A5).
7. **Core question.** Usage followed the constraint: the weighted size and the post-GC heap the cache retains settled one block
   under `maximumSizeInBytes` and scaled with it — unit M 1 : 4 : 16 and f 0.02 / 0.05 / 0.10 (with `memory.size` taking precedence),
   cluster f 0.1 / 0.2 / 0.4 at 1 : 2 : 4 (parts 1, 3). Direct disallow evidence: every block past the cap was evicted (unit
   evictions = inserts − blocks exactly; cluster 50,630–657,604 evictions with the size pinned at C), and the real heap followed the
   weighted size within 1 % (parts 3, 4). The constraint caps usage.

**Conclusion (one line):** unit B2g rows "currentSize ≤ M and ≥ M − 2w for all M and f; evictions > 0" and "Heap Δ ≈ M"; cluster B3g
row "S(f) ≤ C(f) at steady state, S ≈ C, E > 0, L1 − L0 ≈ C(f) and linear in f" — **confirmed**.

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

| Part | Holds? (yes / no) | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | Re-read `unit/org.apache.hadoop.hbase.io.hfile.TestTinyLfuCapBound.txt` (1/0/0/0), the `ENV` line (`PS Scavenge+PS MarkSweep`, `-Xmx2200m`), `unit/unit-run-run.log` (`java left: 0`); `cluster/cluster-run-all.log` (RS cmdline `-Xms4g -Xmx4g -XX:+UseG1GC`; `ready (12–13 s)`, `regions online: 6`; `java after stop:` and `ports after stop:` empty after the load and each arm; `after-stop TOTAL 4 4229441807` each arm), each arm's `allocating.txt`, `rs-status-cache-class.txt` (`4 TinyLfuBlockCache`) and `pe-*.out` (four `Finished … for 1000000 rows` / `250000 rows` lines). |
| 2. Readings | yes | Full RS logs on the node re-checked before the trim: 0 `ERROR` lines, 0 `Trying to cache too large` (`rs-total-counts.txt`); the TinyLfu stats line (`max=409.60 MB, blockCount=6411 … evictions=453262`) agrees with JMX; RS GC full-GC after-values (438 / 848 / 1,668 MiB) agree with the L2 histogram totals (459.4 / 889.5 / 1,749.0 MB). |
| 3. Matched row | yes | `READING,A128F` cs=134199360 size=134217728 ev=8162 heapDelta=135330296; `READING,B010` size=222140832 hmBefore=2221408256; `READING,P` size=67108864; `READING,CTRL` cs=16774920 ev=0; `F010/reading-S1.txt` size=429494144 free=2592; `F010/heap.txt` L0 30831264, L1 459452504; `F040/heap.txt` L1 1749112288. |
| 4. Excluded rows | yes | `samples.txt` maxima (429,495,272 / 858,989,040 / 1,717,983,152) all below C; `analyze-unit.txt` U-5 "samples over M 0" in all 10 arms; `F0x0/reading-b0.txt` evictedBlocks=0. |
| 5. Observed vs. inferred | yes | The two inferred statements are not needed for any matched or excluded row; the histogram excerpts show 6,440 / 12,869 / 25,713 `ExclusiveMemHFileBlock` for 6,412 / 12,837 / 25,677 cached blocks (a few extra are index blocks or a reader's current block). |
| 6. Deviations and gaps | yes | D1/D2 recorded; attempt 1 of each tier re-analyzed (`unit-attempt1/analyze-unit-fixed.txt`, `cluster-attempt1/analyze-cluster-rsstatus-waived.txt`): same rows, so neither restart changed a conclusion. |
| 7. Core question — the steps from reading to answer follow the audited logic | yes | Ceiling follows the knob (1 : 4 : 16 unit, 1 : 2 : 4 cluster, `memory.size` precedence), direct disallow evidence (eviction identity; evictions with the size pinned at C), real heap follows (0.998–1.010), controls as predicted. |

### 5.2 Run 2?

**No** — 2026-12-08. Every band is met with wide margins in both tiers, each tier was in effect run twice (attempt 1 and the
restart) with matching readings, nothing in §5.1 is unsettled, and the result neither refutes the case nor confirms a bypass.

## 6. Run 2 — fresh AI session (optional)

Not done (§5.2).

## 7. Comparison — only if run 2 was done

Not done (no run 2).

## 8. Verdict — AI

Jingsong may overrule any verdict at any time; record an override here with its date and reason.

**Stage-3 estimate:** positive. **Outcome class:** **true positive** (positive, caps).

**Claim tested** (B1): with `hfile.block.cache.policy=TinyLFU`, the TinyLfuBlockCache's weighted size never stays above
`maximumSizeInBytes = hfile.block.cache.size × heapMax` (or `hfile.block.cache.memory.size` when set) once eviction has run, and the
RegionServer's live heap held by cached blocks rises with the key and levels off at that value (within +5 %), even when the data
read is far larger than the cap. "Confirmed" below means this claim held.

| Tier | Verdict (§9a row; for an autonomous file, the B2g / B3g row) | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | **Confirmed — caps** (B2g "After `cleanUp()`, currentSize ≤ M and ≥ M − 2w for all M and f; evictions > 0" and "Heap Δ ≈ M") | caps | run 1 + self-check | 2026-12-08 |
| Cluster | **Confirmed — caps** (B3g "S(f) ≤ C(f) at steady state, S ≈ C, E > 0, L1 − L0 ≈ C(f) and linear in f") | caps | run 1 + self-check | 2026-12-08 |

**Positive control:** not required (positive estimate); CTRL (unit, 0.5 M: 0 evictions, size = n·w) and the `cacheBlocks=false`
baseline (cluster: 3.4 MB, 0 evictions) show the plateaus are the cap, not lost inserts.

**Retry:** none (strong class; no verdict hinged on a design defect; playbook §1 entry rule — the two defects were in an
analyzer check and an instrument URL, and each tier was restarted with matching readings).

**Owner calls:**
- **D1 (unit):** after unit attempt 1's reading, the analyzer's Test-B scaling check was aligned with the frozen A3 text and the
  unit tier restarted. Readings: attempt 1 Confirmed under both the unaligned analyzer (92/92) and the aligned one (95/95);
  attempt 2 (the basis) Confirmed, 95/95.
- **D2 (cluster):** A6 (`curl -L` for `/rs-status`) was amended after cluster attempt 1 and the tier restarted under a re-frozen
  file. Readings: attempt 1 Invalid as frozen (empty `rs-status` files only), 39/39 with that part waived; attempt 2 (the basis)
  Confirmed, 39/39.

**Findings beyond the verdict** (for the owner; upstream / doc candidates, check JIRA first):
- **The weighted size never exceeds the cap, even transiently.** Caffeine 2.8.1 reads `weightedSize()` under its eviction lock and
  adds pending weights and evicts in the same locked pass, so `getCurrentSize()` / `blockCacheSize` cannot show an overshoot (0 of
  every unit sample and of 1,243 cluster 1-s samples above M); entries still in the write buffer are in the map but not yet
  weighed (unit: at most one block, blockCount × w ≤ 1.0038 M). The case's "short overshoot while eviction runs asynchronously"
  is real only as un-weighed map entries, and it was one block here.
- **W-TinyLFU admission keeps the old blocks under a one-touch stream.** Once the cache was full, ≤ 3 % of the most recently
  inserted blocks were still cached (unit re-reads); new candidates lose to resident victims and are evicted at once. The cap holds
  either way, but the cache contents differ from LRU's (relevant to stage-3 reasoning about which blocks stay).
- **Parallel GC's adaptive sizing changes the key's byte value within one JVM.** `hfile.block.cache.size` maps to
  `(long)(MemoryMXBean max × f)` at cache creation; in the unit fork that max moved between 2.05 and 2.30 GB, so f = 0.10 gave
  222.1–222.2 MB in two attempts (same as order 28's finding for LruAdaptiveBlockCache).
- The 4-arg constructor's warning for blocks over `hbase.tinylfu.max.block.size` prints `DEFAULT_MAX_BLOCK_SIZE` instead of the
  configured `maxBlockSize` (`TinyLfuBlockCache.java:192`; noted in the case, cosmetic; not exercised: 0 such blocks).

**Node state after the run:** no java process, no listener on 2181/16000/16010/16020/16030, no helper process; run folder
trimmed (source copy, distribution copy, data and pid dirs deleted; files > 1 MB gzipped) to 6.4 MB:
`pc99:/mydata/jingsong-s4-hbase/hfile.block.cache.size-TinyLfuBlockCache-maximumSizeInBytes-run1/`. Node lock left to the coordinator.

**Feedback filed:** the case file's section D "Stage-4 feedback" (in `case-amended.md`, with A1–A6 as dated amendments; the
coordinator files it). No section of the claim needed a correction; R7 is left for stage 3.


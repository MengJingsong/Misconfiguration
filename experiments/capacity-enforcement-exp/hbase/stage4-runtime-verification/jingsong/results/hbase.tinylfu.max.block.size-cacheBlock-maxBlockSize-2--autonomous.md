# hbase.tinylfu.max.block.size-cacheBlock-maxBlockSize-2--autonomous — stage-4 results  <!-- file: results/hbase.tinylfu.max.block.size-cacheBlock-maxBlockSize-2--autonomous.md -->

> **Case:** [`hbase.tinylfu.max.block.size-cacheBlock-maxBlockSize-2--autonomous`](../../../stage3-ai-deep-read/jingsong/cases/hbase.tinylfu.max.block.size-cacheBlock-maxBlockSize-2--autonomous.md)
>
> **Status:** verdict filed (2026-12-08): audited and frozen 09:53:37 EST (A1–A5); unit tier 07:53:39–07:54:36 MST; cluster
> tier 07:54:42–08:22:11 MST; self-checked; no run 2. Clocks: session node `pc63` EST; node `pc75` MST = EST − 2 h; HBase,
> surefire and Maven logs UTC = EST + 5 h; the RegionServer GC log MST; readings carry Unix epoch seconds (freeze epoch
> 1796741617 < unit start 1796741619).
>
> **Outcome class:** **true positive**. The estimate was `positive` and both tiers are Confirmed — caps: blocks whose
> `heapSize()` exceeds `hbase.tinylfu.max.block.size` were never retained (unit: 0 of 18 real 1.10-MB blocks at L = 512 KiB /
> 1 MiB, all 18 at 4 MiB / default; cluster: 0.11 MB cached and +0.4 MB post-GC heap at 512 KiB / 1 MiB against 1.001 GB cached
> and +1.001 GB heap at 4 MiB / default, with 910 failed insertions per scan), and the default 16 MiB rejected every full block of a
> 16-MiB-BLOCKSIZE family.
>
> **Agent:** autonomous (the suffix of the case-file stem). In this file, "§9a" means each tier's predictions and conclusions
> table: B2f and B2g for the unit tier, B3f and B3g for the cluster tier, as amended by A3 (unit) and A4 (cluster). "§9b–§9e"
> means B2a–B2e or B3a–B3e, and the case file's feedback section is its section D, not §10. One results file per case file.

**Layout.** HBase, Jingsong's share. This file is in `hbase/stage4-runtime-verification/jingsong/results/`, and the case file
is in `hbase/stage3-ai-deep-read/jingsong/cases/`. Other locations:
- Harness: [`../harness/hbase.tinylfu.max.block.size-cacheBlock-maxBlockSize-2--autonomous/`](../harness/hbase.tinylfu.max.block.size-cacheBlock-maxBlockSize-2--autonomous/).
- Raw excerpts: `hbase.tinylfu.max.block.size-cacheBlock-maxBlockSize-2--autonomous/run1/` (`unit/`, `cluster/`, `FREEZE.txt`,
  `case-amended.FROZEN.md`, `known-answer-results.txt`, `copy-source.log`).
- Protocol: [`../../../../stage4-runtime-verification/README.md`](../../../../stage4-runtime-verification/README.md#the-run-protocol).
- Node: [`../environment.md`](../environment.md).

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | Autonomous file as filed in the repository at HEAD `425a1a51f` (last changed in `289776589`); sha256 as filed `3799fbc5bd15938a4e4320bb2928a32bee07a77ccc4cd9e0b57d8deb66ac7ea2`. After the audit's amendments A1–A5 the whole-file sha256 is **`ce85bf2e3f051cb0e7792f17e877a9a37d349f5faa1222fb1fa4d0b1ff0a3e87`**, frozen **2026-12-08 09:53:37 EST** (epoch 1796741617) before any reading (`run1/case-amended.FROZEN.md`, `run1/FREEZE.txt`); this is the hash for `_INDEX.md`. Before the freeze only these ran: `copy-source.sh` (`run1/copy-source.log`), the `hbase-server` test-compile of the probe (BUILD SUCCESS, `run1/unit/unit-run-precheck.log`), `cluster-run.sh precheck` (distribution copy and conf) and `cluster-run.sh instcheck` (an empty instance with knob 524288, no table: `/conf` regex, `/rs-status` class, JMX, two histograms; `run1/cluster/cluster-run-instcheck.log`), and `analyze.py` on synthetic known-answer inputs (`run1/known-answer-results.txt`: pass → Confirmed, refute → Refuted, failed control → Not confirmed, invalid → Invalid, both tiers). Section D was added after the verdict, so the final file's hash differs (`a2dc1f809b7ca8309c8f21edb0b591703ed540beaa5caf3e7a1a1821d56ca9a5`). |
| **Harness** | [`../harness/hbase.tinylfu.max.block.size-cacheBlock-maxBlockSize-2--autonomous/`](../harness/hbase.tinylfu.max.block.size-cacheBlock-maxBlockSize-2--autonomous/): `TestTinyLfuMaxBlockSizeProbe.java` (the filed B2 class as one ordered `@Test` with a warm-up arm and an in-JVM `jcmd GC.class_histogram` heap reading; package `org.apache.hadoop.hbase.io.hfile`, module `hbase-server`), `unit-run.sh`, `cluster-run.sh` (precheck / instcheck / load / arms / all), `jmxread.py` (RegionServer JMX reading and 1-s sampler), `analyze.py` (the frozen bands of A3/A4), `known-answer.py`, `amend.py` (writes A1–A5 into the case copy), `fetch.sh` (copies small readings off the node; written after the freeze, no instrument). Uncommitted at run time (md5 on both machines in `run1/FREEZE.txt`); the coordinator files it. |
| **Tiers and values** | Unit (B2): surefire fork `-Xmx2200m -Xms1000m` (Parallel GC); `hbase.tinylfu.max.block.size` L = 524,288 / 1,048,576 / 4,194,304 / unset (16,777,216); Part 1: 64 MiB cache, 32 synthetic 1-MiB items + boundary items L and L + 8; positive control 8 MiB cache, L 4 MiB; Part 2: one HFile of 19 real data blocks (18 × 1,100,992 B heap + tail 200,480 B), two read passes per L, discarded warm-up arm first. Cluster (B3): pseudo-distributed HBase 2.6.7, RegionServer `-Xms4g -Xmx4g` G1, `hfile.block.cache.policy=TinyLFU`, `hfile.block.cache.size=0.4` (1.60 GB L1), no L2; tables TLFU (BLOCKSIZE 1 MiB, 910 blocks), TLFU16 (16 MiB, 60 blocks), TLFU64 (64 KiB), 10,000 rows × 100,000 B each (≈ 1.0 GB, one HFile); arms A 524288, B 1048576, C 4194304, D unset (TLFU), E unset (TLFU16), SB 524288 (TLFU64, control). |
| **Audit bottom line** | **Ready after amendments**, 2026-12-08 |

### 1.1 Design audit

| Group | Check | Rating (Met / Partly / Not met) | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes | Met | A2: RegionServer heap held per L1 entry; operand `value.heapSize()` against `maxBlockSize` (`TinyLfuBlockCache.java:187`). |
| A. Core question | knob varied, ≥ 3 values incl. default — or another approach, with the reason | Met | B2b/B3b: 512 KiB, 1 MiB, 4 MiB, default; plus E (default with 16-MiB blocks). |
| A. Core question | real resource measured, not only the counter (gap named) | Partly → Met | Unit observed the operand only ("not observable here: actual JVM heap"); cluster `GC.heap_info` / `jmap -histo:live \| head -15`. **Amended** A2 (unit: in-JVM `GC.class_histogram` Total around the first read pass, warm-up arm), A5 (cluster: GC.run twice + histogram Total, two at S1). |
| A. Core question | usage driven to the limit and past it | Met | Blocks of 1.10 MB against limits of 0.52–16.8 MB on both sides; E's 16.81-MB blocks against the default. |
| B. Logic | each step says what it establishes | Met | B2g/B3g rows and B2h/B3h controls. |
| B. Logic | prediction stated in numbers or a clear relation | Partly → Met | "≈ 0.2 MB", "≈ 910 (≥ 900)", "≈ 62" etc.; run E's arithmetic missed the tail block. **Amended** A3, A4 (exact bands from source arithmetic, N and N16 from the trailers, verdict words). |
| B. Logic | every plausible outcome has a conclusions row with its evidence | Partly → Met | Unit had no "counter flat but heap grows" row (no heap observable). **Amended** A3 (added B2g row). Cluster rows complete. |
| B. Logic | confirmation needs ceiling-follows-knob and direct disallow evidence | Met | Cache size / heap follow the knob across the block heap size; `failedInserts` / `blockCacheFailedInsertionCount` count the disallow branch (`stats.failInsert()`, `:189`). |
| B. Logic | alternative explanations and their controls | Met | Total-cap positive control (unit), `cacheBlocks=false` control, 64-KiB-block control, restart per value, same HFile (B2h, B3h). |
| C. Specific | a human can follow it from the intro and §9a | Met | Estimate line, A3 mechanism, B1. |
| C. Specific | an AI can run §9b–§9e without re-deriving the code path | Partly → Met | `mvn install` / full build (would overwrite the shared `~/.m2`), `start-hbase.sh` / `jps` (ssh to localhost fails), `HBASE_OPTS` unset (CMS + G1 conflict on JDK 8), two unordered `@Test` methods. **Amended** A1, A2. |
| C. Specific | knob, values, workload, commands, observables, sampling, stop conditions exact | Partly → Met | Region split at 256 MiB under the default policy not pinned; compactions during reads; 15-s JMX waits against a 10-s cache. **Amended** A5. |
| D. Runnable | harness and environment prerequisites exist or are listed | Met | JDK 8, Maven 3.6.3, `~/.m2` 2.6.7, the node's built distribution with `hbase-mapreduce-2.6.7-tests.jar` and `caffeine-2.8.1.jar` (`cluster/cluster-run-precheck.log`). |
| D. Runnable | workload arithmetic reaches the limit (data, time, disk, memory) | Met | 3 GB of HFiles on 691 GB free; RS 4 GiB + master/ZK/PE 1 GiB each on 123 GiB available; 1.0 GB < 1.60 GB L1, so the total cap cannot interfere. |
| D. Runnable | load-bearing citations spot-checked against the pinned source | Met | `TinyLfuBlockCache.java:58-59,78-98,185-198,215-224`; `HFileReaderImpl.java:1312-1327,1413-1460`; `BlockCacheUtil.java:276-293`; `CacheConfig.java:279-295`; `HFileBlock.java:633-639,719-727,2214-2218`; `HFileWriterImpl.java:362-377`; `TableDescriptorChecker.java:176`; `BlockCacheFactory.java:138-158`; `MetricsRegionServerWrapperImpl.java:335`; `pom.xml:728`; PE options (`blockSize`, `splitPolicy`, `cacheBlocks`). All as cited. |

**Retained copies and noise counted before the freeze (A3, A4).** Without a combined cache a block to be cached is read into
one heap buffer and the cached block wraps that same buffer (`shouldUseHeap`, `getBlockForCaching` with `shared = false`,
`asReferencedHeapBlock` → `retain()`, no deep clone): one byte array per cached block, counted by `heapSize()`; uncounted key +
Caffeine node ≈ 150 B per entry; rejected blocks are garbage once released. Unit allowance ±1 MiB on the histogram delta; cluster
bands as filed (A/B/E < 100 MB, C/D [0.9, 1.2] GB) cover JVM drift (≤ 18 MB seen before).

| # | Recommendation | Applied? (amendment date and commit, or "left for stage 3") | Why |
|---|---|---|---|
| R1 (A1) | Node paths; `copy-source.sh` copy; no `mvn install` / full build (unit `mvn -B -pl hbase-server test …` online; cluster: copy of the built distribution); `hbase-daemon.sh` start/stop with pid waits; `HBASE_OPTS=-XX:+UseG1GC`; `ps` not `jps` | Applied 2026-12-08, uncommitted (frozen sha256 above) | The filed build overwrites the shared `~/.m2`; ssh to localhost fails; CMS + G1 conflict |
| R2 (A2) | One ordered `@Test` with a discarded warm-up arm; in-JVM `GC.class_histogram` Total around the first read pass; bands applied by the analyzer | Applied 2026-12-08 | JUnit 5 method order; group A real-resource requirement; lessons of orders 2/7/16/26 |
| R3 (A3) | Exact unit bands (filed Part-1 table, 18/0 rejections, Σ admitted heapSize, heap delta), added B2g row "counter flat but heap grows", recorded-only items, verdict words | Applied 2026-12-08 | Group B; lessons of orders 3, 26–30 (band only what the claim needs) |
| R4 (A4) | Exact cluster bands with N/N16 from the trailers; run E arithmetic (60 blocks, tail block admitted); hit ratio and WARN counts recorded only; retained copies and allowances | Applied 2026-12-08 | The filed "≈ 62" missed the tail block; side bands make tiers Partial |
| R5 (A5) | Three tables loaded once with `DisabledRegionSplitPolicy` and major-compacted to one HFile; compactions off in the read arms; full restart per arm; per-arm `cacheBlocks=false` control/warm-up scan; 30-s JMX waits; histogram heap readings; validity from `/conf`, `/rs-status` (`curl -sL`), trailers | Applied 2026-12-08 | Same HFiles in every arm; JMX cache (orders 10–12); order 32 D2 (`curl -L`) |
| R6 | B2a/B3a build and start/stop commands and the "≈" values of B2f/B3f | Left for stage 3 (recorded in A1, A3, A4 and section D) | Wording of the stage-3 design; the run uses A1–A5 |

**Agreement criteria:** not filled (no run 2, §5.2).

## 2. Environment

| Field | Run 1 |
|---|---|
| Date | 2026-12-08. Session node `pc63` EST; node clock MST = EST − 2 h; HBase, surefire and Maven logs UTC; RS GC log MST. |
| Node (CloudLab name and type) | `pc75` (`node3.jason92-326665.misconfiguration-pg0.cloudlab.umass.edu`), 40 cores, 125 GiB RAM. Node lock `/mydata/s4/NODE-LOCK` held by the coordinator for o34 throughout (`jingsong-hbase-s4 o34 …`, checked by every script run). |
| OS and kernel (`uname -r`) | Ubuntu 22.04.2 LTS, `5.15.0-203-generic` |
| JDK (`java -version`) | OpenJDK `1.8.0_514` (`/usr/lib/jvm/java-8-openjdk-amd64`) for the test, daemons and PE clients; `hadoop` not on `PATH`, `HADOOP_HOME` unset |
| Maven (`mvn -v`) | 3.6.3, online; `-Dhadoop.profile=3.0` |
| Local source copy | `copy-source.sh pc75:$R/src` from the repository's `systems/hbase/source/` (`rel/2.6.7`) at repository commit `425a1a51f` (`run1/copy-source.log`); only the probe class added (`git status` in `unit/unit-run-precheck.log`) |
| Distribution | copy of `/mydata/jingsong-s4-hbase/hbase-2.6.7` (built 2026-12-07) at `$R/cluster/hbase`; `HBase 2.6.7`, 272 `lib/` entries, `caffeine-2.8.1.jar`, `hbase-mapreduce-2.6.7-tests.jar` |
| Case-file commit / harness commit | case file as at `425a1a51f`; harness uncommitted at run time (md5 in `run1/FREEZE.txt`) |
| JVMs | Unit: surefire fork `-Xmx2200m -Xms1000m`, Parallel GC (`PS Scavenge;PS MarkSweep`), heap max 2,051,014,656 (`O34-ENV`). Cluster: RegionServer `-Xmx1G -XX:+UseG1GC -Xms4g -Xmx4g -XX:+UseG1GC` + GC log (the later `-Xmx4g` wins: JMX heap max 4,294,967,296 in every reading, `out/<arm>/rs-cmdline.txt`); master, ZooKeeper and PE clients `-Xmx1G` G1 |
| Storage for node data | `/mydata` (local LVM, 753 GB, 691 GB free); `hbase.rootdir=file://$R/cluster/data/root` |
| Full logs (path, outside the repo) | `pc75:$R/` with `$R` = `/mydata/jingsong-s4-hbase/hbase.tinylfu.max.block.size-cacheBlock-maxBlockSize-2-run1`: `unit/` (surefire output and reports, Maven logs), `cluster/out/<load\|instcheck\|A\|B\|C\|D\|E\|SB>/` (daemon logs, RS GC log, samples, readings, class histograms (gzipped), PE outputs), `cluster/cluster-run-*.log`, `*.console`; trimmed after the run to 5.0 MB (§8) |

## 3. Runbook defects

None. Every step of A1–A5 ran as written; no amendment after the freeze.

## 4. Run 1

**Scope:** both tiers as amended. Unit: Part 1 (four L), positive control, Part 2 (warm-up, four L), then upstream
`TestTinyLfuBlockCache`. Cluster: load (TLFU, TLFU16, TLFU64), then arms A, B, C, D, E, SB, each a full restart with a
`cacheBlocks=false` control scan, two cached scans and three heap readings. **Command logs:** `run1/unit/unit-run-run.log`,
`run1/cluster/cluster-run-all.log`.

### 4.1 Readings

**Unit tier** (`run1/unit/lines-TestTinyLfuMaxBlockSizeProbe.txt`; bands by `analyze.py`, `run1/unit/analyze-unit.txt`: 55 checks,
0 failed; surefire `Tests run: 1, Failures: 0, Errors: 0, Skipped: 0` (6.4 s), `run1/unit/org.apache.hadoop.hbase.io.hfile.TestTinyLfuMaxBlockSizeProbe.txt`;
upstream `TestTinyLfuBlockCache` 5/0/0/0).

| Test or assertion | Result | Evidence (file) |
|---|---|---|
| Part 1, L = 524,288 | 0 of 32 1-MiB items admitted, currentSize 0, failedInserts 32; item 524,288 admitted, 524,296 rejected | `O34-P1 L=524288` |
| Part 1, L = 1,048,576 / 4,194,304 / unset | 32 of 32 admitted, currentSize 33,554,432, failedInserts 0; item = L admitted (1,048,576 / 4,194,304 / 16,777,216), L + 8 rejected (failedEnd 1) | `O34-P1` lines |
| Positive control (8 MiB cache, L 4 MiB, 32 × 1 MiB) | currentSize 8,388,608, blockCount 8, 24 evicted | `O34-PC` |
| Part 2 file | 20,017,120 B; 19 DATA blocks, every full block `heapSize` 1,100,992 (on-disk 1,100,657 with header), tail 200,480 | `O34-FILE`, `O34-BLOCKS`, `O34-P2` |
| Part 2, L = 524,288 | full blocks cached 0, tail cached; currentSize 200,480 = Σ admitted; failed 18 (36 after pass 2); hits on pass 2: 1; live heap H0 9,661,208 → H1 9,863,288, dLive 202,080 | `O34-P2 arm=L524288`, `O34-HIST L524288-*` |
| Part 2, L = 1,048,576 | identical: 0 full cached, currentSize 200,480, failed 18, dLive 202,360 | `O34-P2 arm=L1048576` |
| Part 2, L = 4,194,304 | 18 full + tail cached; currentSize 20,018,336 = Σ admitted; failed 0; hits on pass 2: 19; dLive 20,021,576 (1.0002 × cs); `[B` +20,013,016 | `O34-P2 arm=L4194304` |
| Part 2, unset | identical: 18 + tail cached, currentSize 20,018,336, failed 0, dLive 20,021,336 | `O34-P2 arm=Lunset` |
| Warm-up arm (discarded, L 4 MiB) | currentSize 20,018,336, dLive 20,086,408 (64 KB of first-use state above the later arms) | `O34-P2 arm=warmup` |

**Cluster tier** (readings `run1/cluster/out/<arm>/reading-{start,S0,S1,S2}.txt`, `heap.txt`, `heap-L*/histogram-excerpt.txt`,
`samples.txt`, `allocating.txt`, `rs-status-cache-class.txt`, `rs-conf-knob.txt`, `rs-toolarge-lines.txt`, `rs-total-counts.txt`,
`store-files.txt`, `pe-*.out`; bands by `analyze.py`, `run1/cluster/analyze-cluster.txt`: 38 checks, 0 failed. Load: three tables
of 10,000 rows, one HFile each (TLFU 1,000,887,678 B, N = 910 data blocks; TLFU16 1,000,813,368 B, N16 = 60; TLFU64
1,001,713,576 B, two-level index), unchanged before and after every arm (`load/trailers.txt`, `load/store-files.txt`). In every arm:
`Allocating BlockCache size=1.60 GB`, `/rs-status` shows `TinyLfuBlockCache` only, the knob in `/conf` as set (absent for D, E), heap
max 4 GiB, 5 regions, every PE scan "for 10000 rows", ERROR lines 0.)

| Capacity value | Run | Observable (§9d) | Reading | Evidence (file) |
|---|---|---|---|---|
| 524,288 | A | cache size / count | S0 6,936 / 5 (meta blocks) → S1 107,408 / 6 (+ the 100,472-B tail block); S2 unchanged | `A/reading-S0.txt`, `reading-S1.txt` |
| 524,288 | A | disallow | failed insertions +910 after scan 1, +1,820 after scan 2; 36 WARN lines (one per 50), e.g. "… @ 52,842,624 is 1,101,248 which is larger than 16,777,216" | `A/reading-S*.txt`, `rs-toolarge-lines.txt` |
| 524,288 | A | heap (histogram Total) | L0 28,313,360 → L1 28,710,176 (+396,816) → L2 28,949,376 | `A/heap.txt` |
| 524,288 | A | control (`cacheBlocks=false`) | size 6,936 → 6,936, failed 0 → 0 | `A/reading-start.txt`, `reading-S0.txt` |
| 1,048,576 | B | size / disallow / heap | S1 111,432 / 7 (S1 − S0 100,472); failed +910 / +1,820; 36 WARN; L1 − L0 +405,208 | `B/*` |
| 4,194,304 | C | size / count | S1 1,001,158,872 / 917; S2 unchanged; evictions 0 | `C/reading-S1.txt` |
| 4,194,304 | C | disallow | failed +0 / +0; 0 WARN | `C/reading-S*.txt`, `rs-total-counts.txt` |
| 4,194,304 | C | heap | L0 28,325,528 → L1 1,029,780,344 (+1,001,454,816 = 1.0003 × (S1 − S0)); `[B` 1,003,999,928; RS GC log full GC 997M → 982.3M | `C/heap.txt`, `heap-L1-2/histogram-excerpt.txt` |
| unset (16 MiB) | D | size / disallow / heap | S1 1,001,162,896 / 918; failed +0 / +0; L1 − L0 +1,001,545,952 | `D/*` |
| unset, BLOCKSIZE 16 MiB | E | size / disallow / heap | S1 8,830,416 / 10 (S1 − S0 8,807,384 = the 88-cell tail block); failed +60 / +120 (59 blocks of 16,813,736 B + one re-read); 2 WARN ("is 16,813,736 which is larger than 16,777,216"); L1 − L0 +9,190,216 | `E/*` |
| 524,288, BLOCKSIZE 64 KiB | SB (control) | size / disallow | S1 1,005,288,080 / 10,015; failed +0; L1 − L0 +1,005,523,608; control scan cached 541,024 B of index blocks | `SB/*` |
| all | — | recorded | second-scan hit ratio A 0.007, B 0.008, C 1.000, D 1.000, E 0.189, SB 1.000; misses on scan 2: 910 (A, B), 0 (C, D), 60 (E) | `analyze-cluster.txt` INFO lines |

### 4.2 Conclusion and logic

1. **Validity.** Unit: surefire 1/0/0, `O34-ENV`, `O34-DONE`; four P1 arms, control and five P2 arms; 19 DATA blocks with full
   blocks at 1,100,992 B in every arm **[observed: `unit/analyze-unit.txt` U-V0–U-V3]**. Cluster: heap max 4 GiB, policy TinyLFU
   (Allocating line, `/rs-status`), the knob as set in `/conf`, the same single HFile per table before and after each arm, every scan
   over 10,000 rows, N = 910 and N16 = 60 as derived in A4 **[observed: `cluster/analyze-cluster.txt` C-V0, C-V-*]**. The limit was
   crossed on both sides: 1.10-MB blocks against 0.52/1.05 MB and 4.19/16.78 MB; 16.81-MB blocks against 16.78 MB. Hold-fixed: no
   L2, compactions off in the read arms (store files unchanged), memstore 3,574 B in every reading, restart per arm **[observed]**. Valid.
2. **Readings.** Nothing contradicts another. Failed insertions were 910 per TLFU scan, one more than the 909 oversized blocks, and
   60 per TLFU16 scan, one more than 59; misses agree (911 per scan at A: 910 failed + 1 cached tail) **[observed: `A/reading-S*.txt`]**;
   **[inferred: the extra read is the block re-read when the scanner switches from pread to stream; inside the frozen +9 / +4
   allowance]**. In C/D the post-GC heap grew by 1.0003 × the cache's weighted size **[observed]**.
3. **Matched rows.** Unit B2g "As in B2f: size/count flat and failedInserts = number of oversized blocks below the block size,
   ≈ 20 MB above → mechanism works as traced; claim supported at the unit level" (200,480 B and 18 failed at 512 KiB / 1 MiB;
   20,018,336 B and 0 failed at 4 MiB / default; dLive following) **[observed: `O34-P2` lines]**. Cluster B3g "A, B flat (cache < 20 MB,
   heap Δ < 100 MB, failed ≈ blocks read); C, D ≈ 1 GB in cache and in heap → claim supported: the knob decides whether blocks are
   retained, and live heap follows", with "E flat while D fills → confirms A3 item 5" **[observed: `A/`–`E/`]**.
4. **Excluded rows.** Unit "oversized blocks present at L < heapSize" — 0 cached full blocks, currentSize 200,480; "nothing cached for
   any L" — 19 cached at 4 MiB; "item exactly L rejected" — admitted at all four L; "L-independent results" — 512 KiB / 1 MiB differ
   from 4 MiB / unset; A3 row "counter flat but heap grows" — dLive 0.20 MB. Cluster "A or B grows ≈ 1 GB" — 0.11 MB; "JMX flat but heap
   grows" — +0.40 MB; "C, D also flat" — 1.001 GB; "C fills then stays ≈ 1.6 GB with evictions" — 0 evictions, 1.00 GB < 1.60 GB.
   Controls: positive control capped at 8 MiB; `cacheBlocks=false` left size and failures unchanged; 64-KiB blocks at knob 512 KiB
   filled 1.005 GB **[observed]**.
5. **Observed vs. inferred.** The conclusion rests on observed values. Inferred and not load-bearing: the cause of the one extra
   failed insertion per scan (pread→stream re-read); that the cached block shares the read buffer (no deep clone), which the
   heap delta (1.0002 × in the unit, 1.0003 × in the cluster) is consistent with.
6. **Deviations and gaps.** None from the frozen runbook. The 1-s samples are recorded, not banded. Second-scan hit ratios and
   WARN counts are recorded only (A4); they agree with the filed expectations (≈ 0 % at A/B, 100 % at C/D; floor(F/50) WARN lines).
7. **Core question.** Usage followed the constraint: with the limit below the block heap size the cache retained none of the
   oversized blocks and the real heap did not grow (unit dLive 0.20 MB, cluster +0.4 MB for 1 GB read), while with the limit above it
   the same reads left the whole data in the cache and in post-GC heap (20.0 MB unit, 1.001 GB cluster) (parts 1, 3). Direct disallow
   evidence: one failed insertion per oversized block read, in both tiers, and the default 16 MiB rejected every full 16-MiB block (part 3).
   The constraint caps the per-entry heap of the L1 cache.

**Conclusion (one line):** unit B2g row "As in B2f … claim supported at the unit level"; cluster B3g row "A, B flat …; C, D ≈ 1 GB
in cache and in heap" with "E flat while D fills" — **confirmed**.

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

| Part | Holds? (yes / no) | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | Re-read `unit/org.apache.hadoop.hbase.io.hfile.TestTinyLfuMaxBlockSizeProbe.txt` (1/0/0/0), `TestTinyLfuBlockCache.txt` (5/0/0/0), `unit/unit-run-run.log` (`java left: 0`); `cluster/cluster-run-all.log` (`ready (12–13 s)`, `regions online: 5`, empty `java after stop:` / `ports after stop:` after every arm); `C/store-files.txt` (`TOTAL 1 1000887678` before and after); `E/rs-cmdline.txt` (`-Xms4g -Xmx4g -XX:+UseG1GC`); `A/pe-scan1.out` ("for 10000 rows"); `load/trailers.txt` (`dataIndexCount=910`, `=60`, `numDataIndexLevels=1`). |
| 2. Readings | yes | `A/reading-S0.txt`/`S1.txt`: miss 916 → 1,827 (+911), failed 0 → 910, count 5 → 6; `E/reading-S1.txt` failed 60; the RS GC log full-GC after-value in C (982.3 MiB) agrees with the L1 histogram Total (1,029,780,344 B). |
| 3. Matched row | yes | `O34-P2 arm=L524288 … cachedFull=0 … currentSize=200480 … failed1=18 … dLive=202080`; `arm=L4194304 … cachedFull=18 … currentSize=20018336 … dLive=20021576`; `C/reading-S1.txt size=1001158872 count=917 failed=0`; `C/heap.txt` L0 28325528 / L1 1029780344; `A/heap.txt` L1 28710176. |
| 4. Excluded rows | yes | `O34-P1 L=*` `admittedL=true admittedL8=false`; `O34-PC currentSize=8388608 blockCount=8`; `SB/reading-S1.txt size=1005288080 failed=0`; evictedBlocks=0 in every arm. |
| 5. Observed vs. inferred | yes | The two inferred statements are not needed by any matched or excluded row (the extra read is inside the frozen allowance; the heap bands hold either way). |
| 6. Deviations and gaps | yes | No defect, no post-freeze change to any instrument or band (md5 in `FREEZE.txt` = harness filed; `fetch.sh` only copies). |
| 7. Core question | yes | The steps go reading → B2g/B3g row → effect `caps` as the audited logic requires: ceiling follows the knob across the block size, and the disallow branch fired once per oversized block. |

### 5.2 Run 2?

**No** — 2026-12-08. The conclusion rests on observed values only, every part of §5.1 settled from run 1's files, and the result
confirms the case (no refutation, no bypass).

## 6. Run 2 — fresh AI session (optional)

Not done (§5.2).

## 8. Verdict — AI

Jingsong may overrule any verdict at any time; record an override here with its date and reason.

**Stage-3 estimate:** positive. **Outcome class:** **true positive** (positive, caps).

**Claim tested** (B1): with `hfile.block.cache.policy=TinyLFU`, a block whose `heapSize()` exceeds `hbase.tinylfu.max.block.size` is
not retained by the L1 cache: with the limit below the data block heap size, reading the whole table leaves the cache size, block
count and RegionServer live heap at baseline (one failed insertion per data block read), while with the limit above the block heap
size the same reads leave about the data volume resident in the cache and in live heap. "Confirmed" below means this claim held.

| Tier | Verdict (§9a row; for an autonomous file, the B2g / B3g row) | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | **Confirmed — caps** (B2g "As in B2f: size/count flat and failedInserts = number of oversized blocks below the block size, ≈ 20 MB above") | caps | run 1 + self-check | 2026-12-08 |
| Cluster | **Confirmed — caps** (B3g "A, B flat …; C, D ≈ 1 GB in cache and in heap", and "E flat while D fills") | caps | run 1 + self-check | 2026-12-08 |

**Positive control:** not required (positive estimate). The unit total-cap control (8 MiB cache capped 32 MiB of items at
8,388,608 B), the cluster 64-KiB-block arm at knob 512 KiB (1.005 GB cached) and the C/D arms show the instruments and workload
move usage when nothing rejects.

**Retry:** none (strong class; no verdict hinged on a design defect; playbook §1 entry rule).

**Owner calls:** none.

**Findings beyond the verdict** (for the owner; upstream / doc candidates, check JIRA first):
- **The rejection WARN reports the default, not the configured limit** (`TinyLfuBlockCache.java:192` prints
  `DEFAULT_MAX_BLOCK_SIZE`): at knob 524,288 the RegionServer logged "… is 1,101,248 which is larger than 16,777,216" 36 times
  (`A/rs-toolarge-lines.txt`), a message that contradicts itself and hides the knob in effect. Seen at runtime here (order 32 did
  not exercise it).
- **The default 16 MiB rejects every full block of a family with the largest legal BLOCKSIZE (16 MB)**: 59 of 60 blocks
  (16,813,736 B heap) rejected on every scan, hit ratio 0.19 (only the 8.8-MB tail block cached); such a family never benefits from
  the TinyLFU L1 unless the knob is raised. `TableDescriptorChecker` accepts BLOCKSIZE = 16 MiB without a warning.
- A `cacheBlocks=false` scan still caches index blocks in TinyLFU (541,024 B of leaf-index blocks for the 64-KiB table), as in the
  source; the knob applies to them too.

**Node state after the run:** no java process, no listener on 2181/16000/16010/16020/16030, no helper process (the session's
`tail -F` monitor was stopped and checked); run folder trimmed (source copy, distribution copy, data and pid dirs deleted; files
> 1 MB gzipped) to 5.0 MB: `pc75:/mydata/jingsong-s4-hbase/hbase.tinylfu.max.block.size-cacheBlock-maxBlockSize-2-run1/`. Node lock
left to the coordinator.

**Feedback filed:** the case file's section D "Stage-4 feedback" (in `case-amended.md`, with A1–A5 as dated amendments; the
coordinator files it). No section of the claim needed a correction; R6 is left for stage 3.

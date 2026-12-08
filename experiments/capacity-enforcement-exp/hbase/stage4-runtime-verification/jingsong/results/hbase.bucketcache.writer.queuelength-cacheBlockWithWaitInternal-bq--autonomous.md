# hbase.bucketcache.writer.queuelength-cacheBlockWithWaitInternal-bq--autonomous — stage-4 results  <!-- file: results/hbase.bucketcache.writer.queuelength-cacheBlockWithWaitInternal-bq--autonomous.md -->

> **Case:** [`hbase.bucketcache.writer.queuelength-cacheBlockWithWaitInternal-bq--autonomous`](../../../stage3-ai-deep-read/jingsong/cases/hbase.bucketcache.writer.queuelength-cacheBlockWithWaitInternal-bq--autonomous.md)
>
> **Status:** verdict filed (2026-12-08): audited and frozen 10:41:33 EST (A1–A5); unit tier 08:41:31–08:43:20 MST; cluster
> tier 08:43:31–09:00:58 MST; self-checked; no run 2. Clocks: session node `pc63` EST; node `pc75` MST = EST − 2 h; HBase,
> surefire and Maven logs UTC = EST + 5 h; readings carry Unix epoch seconds (freeze epoch 1796744493 < unit start
> 1796744498 (surefire build id 15:41:38 UTC) < cluster start 1796744611).
>
> **Outcome class:** **true positive**. The estimate was `positive` and both tiers are Confirmed — caps: with the writers held,
> the staged blocks were exactly Σ min(Q, n_i) = T·Q per Q in the unit tier (48 / 192 / 3,072 / 12,288 at Q = 16 / 64 / 1024 /
> 4096, every further block rejected, retained heap 66.0–66.3 KB per staged block), and in the cluster the live
> `RAMQueueEntry` count was 195 / 3,075 / 12,293 at Q = 64 / 1024 / 4096 (= T·Q + the writers' held batches, ≤ T·(2Q + 1)),
> with 36,633–74,588 failed insertions per read and a heap rise of 14.5 MB / 207 MB / 823 MB that the drain released.
>
> **Agent:** autonomous (the suffix of the case-file stem). In this file, "§9a" means each tier's predictions and conclusions
> table: B2f and B2g for the unit tier, B3f and B3g for the cluster tier, as amended by A3 (unit) and A4 (cluster). "§9b–§9e"
> means B2a–B2e or B3a–B3e, and the case file's feedback section is its section D, not §10. One results file per case file.

**Layout.** HBase, Jingsong's share. This file is in `hbase/stage4-runtime-verification/jingsong/results/`, and the case file
is in `hbase/stage3-ai-deep-read/jingsong/cases/`. Other locations:
- Harness: [`../harness/hbase.bucketcache.writer.queuelength-cacheBlockWithWaitInternal-bq--autonomous/`](../harness/hbase.bucketcache.writer.queuelength-cacheBlockWithWaitInternal-bq--autonomous/).
- Raw excerpts: `hbase.bucketcache.writer.queuelength-cacheBlockWithWaitInternal-bq--autonomous/run1/` (`unit/`, `cluster/`,
  `FREEZE.txt`, `case-amended.FROZEN.md`, `known-answer-results.txt`, `copy-source.log`).
- Protocol: [`../../../../stage4-runtime-verification/README.md`](../../../../stage4-runtime-verification/README.md#the-run-protocol).
- Node: [`../environment.md`](../environment.md).

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | Autonomous file as filed in the repository at HEAD `83b1e202d` (last changed in `289776589`); sha256 as filed `dfea1cd0480475a5a0a4f94608dfed82f6a301f16c5b4eb46e00f92180f1193d`. After the audit's amendments A1–A5 the whole-file sha256 is **`9f6aca64e5525f66a6604c42bf4aa397d95f3f019e7de25bc1559375e5a37eb9`**, frozen **2026-12-08 10:41:33 EST** (epoch 1796744493) before any reading (`run1/case-amended.FROZEN.md`, `run1/FREEZE.txt`); this is the hash for `_INDEX.md`. Before the freeze only these ran: `copy-source.sh` (`run1/copy-source.log`), the `hbase-server` test-compile of the probe (BUILD SUCCESS, `run1/unit/unit-run-precheck.log`), `cluster-run.sh precheck` (distribution copy, Hold jar, Byteman jar, rule, conf; `run1/cluster/cluster-run-precheck.log`) and `cluster-run.sh instcheck` (an empty instance at Q = 64 with a one-row table `T0`: rule active, flag → `HOLD begin`, histogram `RAMQueueEntry` 1, flag removed → `HOLD end`, `l2CacheSize` 0 → 5,120; `run1/cluster/cluster-run-instcheck.log`, `run1/cluster/out/instcheck/`), and `analyze.py` on synthetic known-answer inputs (`run1/known-answer-results.txt`: pass → Confirmed, refute → Refuted, heap-band miss → Partial, invalid → Invalid, limit not reached → Not confirmed). Section D was added after the verdict, so the final file's hash differs (see §8). |
| **Harness** | [`../harness/hbase.bucketcache.writer.queuelength-cacheBlockWithWaitInternal-bq--autonomous/`](../harness/hbase.bucketcache.writer.queuelength-cacheBlockWithWaitInternal-bq--autonomous/): `TestBucketCacheWriterQueueCap.java` (the filed B2 class as one ordered `@Test`, warm-up arm, exact per-queue prediction, in-JVM `jcmd GC.class_histogram` reading; package `org.apache.hadoop.hbase.io.hfile.bucket`, module `hbase-server`), `unit-run.sh`, `Hold.java` + `stall.btm.in` (the flag-controlled writer stall, A4), `cluster-run.sh` (precheck / instcheck / load / arms / all), `jmxread.py` (RegionServer JMX reading and 1-s sampler), `analyze.py` (the frozen bands of A3/A4), `known-answer.py`, `amend.py` (writes A1–A5 into the case copy), `fetch.sh` (copies small readings off the node; written after the freeze, no instrument). Uncommitted at run time (md5 on both machines in `run1/FREEZE.txt`); the coordinator files it. |
| **Tiers and values** | Unit (B2): surefire fork `-enableassertions -Xmx3g -Xms1000m` (Parallel GC); `BucketCache("offheap", 256 MiB, 64 KiB, null, T = 3, Q, …)` with writers held; test 1 Q = 16, 64 (default), 1024, 4096 with N = 4·T·Q + 64 64-KiB blocks, discarded warm-up arm (Q = 64) first; test 2 Q = 256 (in-flight batch); test 3 Q = 16, wait 100 ms, N = 78; test 4 Q = 1024, N = 768. Cluster (B3): pseudo-distributed HBase 2.6.7, RegionServer `-Xms4g -Xmx4g` G1, `MaxDirectMemorySize=5g`, Byteman 4.0.20 agent with `stall.btm`; `hbase.bucketcache.ioengine=offheap`, size 4096 MB, writer threads 3, `hbase.server.allocator.pool.enabled=false`, `hfile.block.cache.size=0.1`; table `TestTable` (PE, 6 pre-split regions, 2,097,152 rows × 1 KB, 6 HFiles of 369 MB = 2.22 GB); arms Q64, Q1024, Q4096 stalled, CTL4096 without stall; read `pe --size=2 --rows=10000 randomRead 8` (80,000 Gets). |
| **Audit bottom line** | **Ready after amendments**, 2026-12-08 |

### 1.1 Design audit

| Group | Check | Rating (Met / Partly / Not met) | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes | Met | A2/B1: a count of staged blocks (`RAMQueueEntry` in `ramCache` + writer queues) with a derivable byte size (one block buffer each), on the RegionServer heap with the pool disabled. |
| A. Core question | knob varied, ≥ 3 values incl. default — or another approach, with the reason | Met | B2b Q ∈ {16, 64, 1024, 4096}; B3b Q ∈ {64, 1024, 4096}; default 64 in both. |
| A. Core question | real resource measured, not only the counter (gap named) | Partly → Met | Unit filed `MemoryMXBean…getUsed()` (TLAB-granular); cluster filed `jmap -histo:live` + `GC.heap_info`. **Amended** A2 (unit: in-JVM `GC.class_histogram` Total, `[B`, live `RAMQueueEntry`), A5 (cluster: `GC.run` twice + `GC.class_histogram`, two at the end). |
| A. Core question | usage driven to the limit and past it | Met | Unit N = 4·T·Q + 64 (each queue ≈ 4Q offers); cluster ≈ 75 k distinct block reads against at most T·(2Q + 1) = 24,579. |
| B. Logic | each step says what it establishes | Met | B2g/B3g rows, B2h/B3h controls (below-limit, in-flight, wait path, post-drain, no-stall). |
| B. Logic | prediction stated in numbers or a clear relation | Partly → Met | "≈ 3 MiB (in noise)", "typically ≈ 195", "uneven hashing … rerun". **Amended** A3 (exact per-queue min(Q, n_i), exact heapSize, heap band with allowance), A4 (cluster bands C1–C7 with per-block byte band and allowance). |
| B. Logic | every plausible outcome has a conclusions row with its evidence | Partly → Met | Unit had no "counter capped but heap grows" row; neither table had a Partial row. **Amended** A3, A4. |
| B. Logic | confirmation needs ceiling-follows-knob and direct disallow evidence | Met | Staged count follows Q; `failedInserts` / `blockCacheFailedInsertionCount` count the `!successfulAddition` branch (`BucketCache.java:625-628`). |
| B. Logic | alternative explanations and their controls | Met | Below-limit (test 4), in-flight (test 2), wait path (test 3), unique keys, post-drain, no-stall control; A5 adds the discarded warm-up. |
| C. Specific | a human can follow it from the intro and §9a | Met | Estimate line, A3 mechanism, B1. |
| C. Specific | an AI can run §9b–§9e without re-deriving the code path | Partly → Met | `mvn install` / full build (would overwrite the shared `~/.m2`), `start-hbase.sh`/`stop-hbase.sh`/`jps` (ssh to localhost fails), `HBASE_OPTS` unset (CMS + G1 conflict on JDK 8), unordered JUnit 5 methods. **Amended** A1, A2. |
| C. Specific | knob, values, workload, commands, observables, sampling, stop conditions exact | Partly → Met | Fixed 300-s Byteman sleep tied to the first drain; region split at 256 MiB during the load not pinned; compactions during the arms; JMX cached 10 s. **Amended** A1, A4, A5. |
| D. Runnable | harness and environment prerequisites exist or are listed | Met | JDK 8, Maven 3.6.3, `~/.m2` 2.6.7, the node's built distribution with `hbase-mapreduce-2.6.7-tests.jar`, Byteman 4.0.20 in `~/.m2` (`run1/cluster/cluster-run-precheck.log`). |
| D. Runnable | workload arithmetic reaches the limit (data, time, disk, memory) | Met | 2.2 GB of HFiles on 691 GB free; RS 4 GiB heap + 4 GiB off-heap engine, master/ZK/PE 1 GiB each on 123 GiB available; the largest staged bound 24,579 × 67 KB = 1.65 GB < 4 GiB. |
| D. Runnable | load-bearing citations spot-checked against the pinned source | Met | `BucketCache.java:217-218, 363-365, 389-392, 465-469, 543-631, 960-961, 967-975, 1323-1361, 1441-1556, 1565-1573, 1846-1877, 2113-2127, 2360-2400`; `BlockCacheFactory.java:214-259`; `CombinedBlockCache.java:66-78`; `HFileReaderImpl.java:1312-1330, 1408-1460`; `BlockCacheUtil.java:276-293`; `HFileBlock.java:633-639, 719-727`; `BlockCacheKey.java:125-127`; `MetricsRegionServerWrapperImpl.java:335, 355-365`; `CacheTestUtils.java:282-345`; `pom.xml:728-743`; PE `calculateRowsAndSize` (`PerformanceEvaluation.java:2984-3000`). All as cited. |

**Retained copies and noise counted before the freeze (A3, A4).** Unit: a staged block is the offered `HFileBlock` itself
(`RAMQueueEntry` holds it, no copy), one `byte[65536]` (65,552 B) plus ≈ 0.4–0.8 KB of objects (key, name `String`,
`HFileContext`, buffer wrappers, map node); the writer queues are preallocated before H0; rejected blocks are garbage.
Band 65,552–67,000 B per staged block, allowance −1 MiB / +2 MiB. Cluster: with the pool disabled the read buffer is one heap
array of the on-disk block + next header; `unpack` (no compression) and `getBlockForCaching` (`shared = false`) wrap the same
array, so one array per staged block (≈ 65.6–66.8 KB) plus ≈ 0.4–0.8 KB of objects; band 65,000–68,000 B per staged block,
allowance −24 MiB / +40 MiB for L1 index/bloom loads (absorbed by the warm-up), RPC buffers and JVM drift.

| # | Recommendation | Applied? (amendment date and commit, or "left for stage 3") | Why |
|---|---|---|---|
| R1 (A1) | Node paths; `copy-source.sh` copy; no `mvn install` / full build (unit `mvn -B -pl hbase-server test …` online; cluster: copy of the built distribution); `hbase-daemon.sh` start/stop with pid waits; `HBASE_OPTS=-XX:+UseG1GC`; `ps` not `jps`; Byteman 4.0.20 from `~/.m2`; `DisabledRegionSplitPolicy`; compactions off in the read arms | Applied 2026-12-08, uncommitted (frozen sha256 above) | The filed build overwrites the shared `~/.m2`; ssh to localhost fails; CMS + G1 conflict; same HFiles in every arm |
| R2 (A2) | One ordered `@Test` with a discarded warm-up arm; exact per-queue prediction from the source's queue rule; in-JVM `GC.class_histogram` (Total, `[B`, live `RAMQueueEntry`); bands applied by the analyzer | Applied 2026-12-08 | JUnit 5 method order; group A real-resource requirement; lessons of orders 2/7/16/26 |
| R3 (A3) | Exact unit bands U1–U4, validity U-V, Partial and "counter capped, heap grows" rows, recorded-only items | Applied 2026-12-08 | Group B; lessons of orders 3, 26–30 (band only what the claim needs) |
| R4 (A4) | Flag-controlled stall helper instead of a fixed 300-s sleep; cluster bands C1–C7 with per-block byte band and allowance; recorded-only items | Applied 2026-12-08 | The filed sleep ends mid-read if a read runs long and delays the drain observation; "typically ≈" is not a band |
| R5 (A5) | Load to six HFiles (flush, major compaction, wait for `NONE` and 6 files); per arm: full restart, discarded warm-up read, 20-s waits for the 10-s JMX cache, histograms every 15 s during the read and twice at the end, 60-s drain wait | Applied 2026-12-08 | JMX cache (orders 10–12); fresh-JVM baseline (orders 2/7) |
| R6 | B2a/B3a build commands and the "≈" values of B2f/B3f; the missing `hbase-default.xml` entry for the key (A1 of the case) | Left for stage 3 (recorded in A1–A5 and section D) | Wording of the stage-3 design; the run uses A1–A5 |

**Agreement criteria:** not filled (no run 2, §5.2).

## 2. Environment

| Field | Run 1 |
|---|---|
| Date | 2026-12-08. Session node `pc63` EST; node clock MST = EST − 2 h; HBase, surefire and Maven logs UTC; RS GC log MST. |
| Node (CloudLab name and type) | `pc75` (`node3.jason92-326665.misconfiguration-pg0.cloudlab.umass.edu`), 40 cores, 125 GiB RAM. Node lock `/mydata/s4/NODE-LOCK` held by the coordinator for o37 throughout (`jingsong-hbase-s4 o37 …`, checked by every script run). |
| OS and kernel (`uname -r`) | Ubuntu 22.04.2 LTS, `5.15.0-203-generic` |
| JDK (`java -version`) | OpenJDK `1.8.0_514` (`/usr/lib/jvm/java-8-openjdk-amd64`) for the test, daemons and PE clients; `hadoop` not on `PATH`, `HADOOP_HOME` unset |
| Maven (`mvn -v`) | 3.6.3, online; `-Dhadoop.profile=3.0` |
| Local source copy | `copy-source.sh pc75:$R/src` from the repository's `systems/hbase/source/` (`rel/2.6.7`) at repository commit `83b1e202d` (`run1/copy-source.log`); only the probe class added (`git status` in `unit/unit-run-precheck.log`) |
| Distribution | copy of `/mydata/jingsong-s4-hbase/hbase-2.6.7` (built 2026-12-07) at `$R/cluster/hbase`; `HBase 2.6.7`, 272 `lib/` entries, `hbase-mapreduce-2.6.7-tests.jar`; Byteman `byteman-4.0.20.jar` (md5 `516888ec…`), `o37-hold.jar` built from `Hold.java` with the JDK 8 `javac` |
| Case-file commit / harness commit | case file as at `83b1e202d`; harness uncommitted at run time (md5 in `run1/FREEZE.txt`) |
| JVMs | Unit: surefire fork `-enableassertions -Xmx3g -Xms1000m`, Parallel GC (`PS Scavenge;PS MarkSweep`), max heap 2,863,661,056 (`O37-ENV`). Cluster: RegionServer `-Xmx1G -XX:+UseG1GC -Xms4g -Xmx4g -XX:MaxDirectMemorySize=5g -XX:+UseG1GC -javaagent:…byteman.jar=script:…stall.btm` + GC log (the later `-Xmx4g` wins: JMX heap max 4,294,967,296 in every reading; `out/<arm>/rs-cmdline.txt`); master, ZooKeeper and PE clients `-Xmx1G` G1 |
| Storage for node data | `/mydata` (local LVM, 753 GB, 691 GB free); `hbase.rootdir=file://$R/cluster/data/root`, WAL `file://$R/cluster/data/wal` |
| Full logs (path, outside the repo) | `pc75:$R/` with `$R` = `/mydata/jingsong-s4-hbase/hbase.bucketcache.writer.queuelength-cacheBlockWithWaitInternal-bq-run1`: `unit/` (surefire summaries, Maven logs, lines), `cluster/out/<load\|instcheck\|Q64\|Q1024\|Q4096\|CTL4096>/` (daemon logs and `.out` files with the `O37 HOLD` lines, RS GC log, samples, readings, class histograms (gzipped), PE outputs), `cluster/cluster-run-*.log`, `*.console`; trimmed after the run to 4.7 MB (§8). The 80.8-MB surefire `-output.txt` (BucketCache DEBUG lines) was deleted in the trim; its counts are in `run1/unit/output-excerpt.txt`. |

## 3. Runbook defects

None. Every step of A1–A5 ran as written; no amendment after the freeze.

## 4. Run 1

**Scope:** both tiers as amended. Unit: one surefire run of the probe (warm-up, test 1 at four Q, tests 2–4), then upstream
`TestBucketWriterThread`. Cluster: load (six HFiles), then arms Q64, Q1024, Q4096 (stalled) and CTL4096 (no stall), each a full
restart with a discarded warm-up read, a baseline, the 80,000-Get read, two end histograms and (stalled arms) a drain reading.
**Command logs:** `run1/unit/unit-run-run.log`, `run1/cluster/cluster-run-all.log`.

### 4.1 Readings

**Unit tier** (`run1/unit/lines-TestBucketCacheWriterQueueCap.txt`; bands by `analyze.py`, `run1/unit/analyze-unit.txt`: 32 checks,
0 failed; surefire `Tests run: 1, Failures: 0, Errors: 0, Skipped: 0` (50.5 s),
`run1/unit/org.apache.hadoop.hbase.io.hfile.bucket.TestBucketCacheWriterQueueCap.txt`; upstream `TestBucketWriterThread` 4/0/0/0).

| Test or assertion | Result | Evidence (file) |
|---|---|---|
| Test 1, Q = 16 (N = 256) | offers per queue [87, 82, 87]; queues [16, 16, 16] = min(Q, n_i); staged = queued = blockCount = 48; failed 208 = N − 48; heapSize 3,157,632 = expected; live `RAMQueueEntry` 0 → 48; histogram Total +3,113,528 (band [2,097,920, 5,313,152]) | `O37-U1 arm=Q16`, `O37-HIST Q16-*` |
| Test 1, Q = 64 (N = 832) | [269, 286, 277] → [64, 64, 64]; staged 192; failed 640; heapSize 12,630,528 = expected; live 0 → 192; Total +12,719,664 (band [11,537,408, 14,961,152]) | `O37-U1 arm=Q64` |
| Test 1, Q = 1024 (N = 12,352) | [4084, 4184, 4084] → [1024 ×3]; staged 3,072; failed 9,280; heapSize 202,088,448 = expected; live 0 → 3,072; Total +203,795,664 (66,340 B per staged block; band [200,327,168, 207,921,152]) | `O37-U1 arm=Q1024` |
| Test 1, Q = 4096 (N = 49,216) | [16464, 16349, 16403] → [4096 ×3]; staged 12,288; failed 36,928; heapSize 808,353,792 = expected; live 0 → 12,288; Total +811,100,704 (66,008 B per staged block; band [804,454,400, 825,393,152]); `[B` +805,502,976 | `O37-U1 arm=Q4096` |
| Warm-up arm (discarded, Q = 64) | staged 192, failed 640, Total +13,760,608 (1.04 MB above the banded Q = 64 arm: first-use state) | `O37-U1 arm=warmup` |
| Test 2, Q = 256 (in-flight) | staged 768 after the first fill; queues 0 after the writers' take; staged while gated 1,536 = exp1 + exp2 = 2·T·Q (≤ T·(2Q + 1) = 1,539); queued while gated 768; 4,608 rejected; `ramCache` empty 151 ms after the gate opened; `realCacheSize` 100,683,264 | `O37-U2` |
| Test 3, Q = 16, wait 100 ms (N = 78) | [22, 30, 26] → [16, 16, 16]; staged 48; failed 30; elapsed 3,066 ms (band [2,950, 8,000]) | `O37-U3` |
| Test 4, Q = 1024, N = 768 | staged 768, queued 768, failed 0, heapSize 50,522,112 = expected | `O37-U4` |
| Disallow branch, log | DEBUG `Failed to insert block … into the cache writers queue` (`BucketCache.java:626`) printed 52,334 times = 640 + 208 + 640 + 9,280 + 36,928 + 4,608 + 30, the sum of every arm's `failedInserts` | `run1/unit/output-excerpt.txt` |

**Cluster tier** (readings `run1/cluster/out/<arm>/reading-{start,B0,S_end,S_end2,S_drain}.txt`, `heap.txt`,
`hist-*/histogram-excerpt.txt`, `samples.txt`, `marks.txt`, `rs-cmdline.txt`, `rs-bucketcache-lines.txt`, `rs-conf-knob.txt`,
`rs-hold-lines.txt`, `rs-total-counts.txt`, `store-files.txt`, `pe-*.out`; bands by `analyze.py`, `run1/cluster/analyze-cluster.txt`:
21 checks, 0 failed. Load: `TestTable` 6 HFiles, 2,215,451,586 B, 349,525–349,527 entries each, unchanged before and after
every arm (`out/load/trailers.txt`, `store-files.txt`). In every arm: `writerThreadNum=3, writerQLen=<Q>`, the knob in `/conf`,
heap max 4 GiB, 8 regions, `l2CacheEvictionCount` 0 in every 1-s sample, ERROR lines 0, PE read exit 0 with 8 × "Finished class
… for 10000 rows"; each read took 15.0 s wall, 8.3–9.0 s per client in Q4096's `pe-read.out`.)

| Capacity value | Run | Observable (§9d) | Reading | Evidence (file) |
|---|---|---|---|---|
| 64 | stalled | staged (`RAMQueueEntry` live) | H0 0 → Hend1 195, Hend2 195 (cap T·(2Q + 1) = 387, band [195, 387]); Hdrain 0 | `Q64/heap.txt` |
| 64 | stalled | held batches | 3 `HOLD begin entries=1` (writers 0, 1, 2) 3.6 s after the flag; `HOLD end` 42.7 s later, 0.04 s after the flag was removed; 195 = T·Q + 3 | `Q64/rs-hold-lines.txt`, `marks.txt` |
| 64 | stalled | admission / disallow (JMX) | `l2CacheCount` 1,950 → 2,145 (+195); `blockCacheFailedInsertionCount` 0 → 74,588; `l2CacheMissCount` +149,566; `l2CacheSize` 129,550,336 unchanged while held, +12,979,200 after the drain | `Q64/reading-B0.txt`, `reading-S_end.txt`, `reading-S_drain.txt` |
| 64 | stalled | heap (histogram Total) | H0 33,514,464 → Hend1 48,007,664 (+14,493,200; band [−12,490,824, 55,203,040]); `[B` +13,044,880; Hdrain 35,075,336 | `Q64/heap.txt` |
| 1024 | stalled | staged / held | Hend 3,075 / 3,075 (cap 6,147, band [3,075, 6,147]); held batches 1, 1, 1; Hdrain 0 | `Q1024/heap.txt`, `rs-hold-lines.txt` |
| 1024 | stalled | admission / disallow | `l2CacheCount` +3,075; failed +65,095; misses +136,340; `l2CacheSize` unchanged while held, +204,672,000 after the drain | `Q1024/reading-*.txt` |
| 1024 | stalled | heap | +207,013,008 (67,321 B per staged block; band [174,709,176, 251,043,040]); `[B` +204,492,440; Hdrain − H0 3,023,976 | `Q1024/heap.txt` |
| 4096 | stalled | staged / held | Hend 12,293 / 12,293 (cap 24,579, band [12,291, 24,579]); held batches 2, 1, 2 → 12,288 + 5; Hdrain 0 | `Q4096/heap.txt`, `rs-hold-lines.txt` |
| 4096 | stalled | admission / disallow | `l2CacheCount` +12,293; failed +36,633; misses +97,853; `l2CacheSize` unchanged while held, +818,222,080 after the drain | `Q4096/reading-*.txt` |
| 4096 | stalled | heap | +822,993,160 (66,948 B per staged block; band [773,879,176, 877,867,040]); `[B` +817,281,136 (66,483 B per staged block); Hdrain − H0 7,501,880 | `Q4096/heap.txt`, `hist-Hend1/histogram-excerpt.txt` |
| 4096 | control, no stall | staged / disallow | Hend 0 / 0 (limit 1,229); failed +0; `l2CacheCount` +28,558 (every miss admitted and written); `l2CacheSize` 127,980,544 → 2,028,739,584; no `HOLD begin` | `CTL4096/heap.txt`, `reading-*.txt`, `rs-hold-lines.txt` |
| 4096 | control | heap (recorded) | +15,556,632 with no staged block and `[B` +74,280: the `backingMap` entries of the 28,558 newly cached blocks (≈ 545 B each, A4 "other consumers") | `CTL4096/heap.txt` |

### 4.2 Conclusion and logic

1. **Validity.** Unit: surefire 1/0/0; every test-1 queue got n_i > Q offers at every Q (from 82 at Q = 16 to 16,349 at
   Q = 4096), so each queue was driven past its limit [observed: `run1/unit/analyze-unit.txt` U-V]. Cluster: each arm ran
   with the intended Q (`writerQLen=<Q>` log line, `/conf`), the stall was active exactly while the flag existed (3 `HOLD begin`
   lines after `flag-touched`, `l2CacheSize` unchanged between B0 and S_end, `HOLD end` within 0.04 s of `flag-removed`), the
   control had no hold, all 80,000 Gets completed, the same six HFiles were read in every arm, and no eviction happened
   [observed: `run1/cluster/analyze-cluster.txt` C-V lines, `out/<arm>/rs-hold-lines.txt`, `marks.txt`,
   `run1/cluster/samples-summary.txt`]. The limit was reached in every stalled arm (failed insertions 36,633–74,588 against
   195–12,293 admitted) [observed: same]. Valid.
2. **Readings.** Nothing contradicts another reading. Two notes: (a) no `mid` histogram was taken in any arm because each
   read finished in 15.0 s, before the first 15-s sample; the cap clause C1 rests on Hend1/Hend2 [observed: `marks.txt`,
   `heap.txt`]; (b) the warm-up arm of the unit tier retained 1.04 MB more than the identical Q = 64 arm, as the warm-up was
   built to absorb [observed: `lines-…txt`].
3. **Matched row.** Unit: "U-V holds and U1–U4 all hold … **Confirmed — caps**": staged = Σ min(Q, n_i) = T·Q at each Q
   (48 / 192 / 3,072 / 12,288), failed = N − staged, heapSize exact, live `RAMQueueEntry` = staged, retained heap 64.9–66.3 KB
   per staged block within every band; test 2 staged 1,536 = 2·T·Q ≤ 1,539 and drained in 151 ms; test 3 staged 48 with 30
   rejections after 3,066 ms; test 4 768 / 0 [observed: `analyze-unit.txt`]. Cluster: "C-V holds and C1–C7 hold at every
   arm … **Confirmed — caps**": staged 195 / 3,075 / 12,293 ∈ [T·Q + T, T·(2Q + 1)], failed insertions rise, heap rise 14.5 /
   207 / 823 MB within the per-block bands, 0 after the drain, 0 staged and 0 failed without a stall [observed:
   `analyze-cluster.txt`].
4. **Excluded rows.** Unit — *staged > Σ min(Q, n_i) or > T·(2Q + 1)* (Refuted): never, every count equal [observed:
   U1a, U2, U3]; *staged the same for all Q* (Refuted): 48 ≠ 192 ≠ 3,072 ≠ 12,288 [observed]; *heap > 2 × band* (Refuted):
   the largest heap reading is inside its band [observed: U1e]; *Partial*: no band missed; *Not confirmed / Invalid*: U-V
   holds. Cluster — *rqe > T·(2Q + 1)* (Refuted): maximum 12,293 against 24,579 [observed: C1]; *Q = 4096 within 10 % of
   Q = 64* (Refuted): 12,293 vs 195 (63×) [observed]; *heap rise > 2 × C4 upper* (Refuted): every rise inside C4 [observed];
   *limit not reached* (Not confirmed): C2 and C3 hold; *Partial*: no band missed; *Invalid*: C-V holds.
5. **Observed vs. inferred.** The conclusion depends on these inferred statements: (i) the end histograms are the maximum
   of the staged count during each stalled read, because while the writers are held entries leave `ramCache` only by eviction
   (`removeFromRamCache`, `:967-975`) and `l2CacheEvictionCount` stayed 0 in every sample [inferred from source; the 1-s
   samples confirm `l2CacheCount` peaked at S_end: `samples-summary.txt`]; (ii) the heap rise between H0 and Hend is the staged
   blocks, because `[B` alone rose by 66.5 KB × rqe and the rise disappeared after the drain [inferred from the
   `[B`/Total deltas and Hdrain]; (iii) in the unit tier the source's queue rule (`:612`) is what the harness used to predict
   per-queue admissions, and the per-queue sizes read back from the queues matched it exactly [observed: U1a].
6. **Deviations and gaps.** No deviation from A1–A5. Gaps: no mid-read histogram (read shorter than the 15-s period); the
   control's evidence is its end readings, its zero failed insertions over 28,558 admissions, and its `HOLD`-free log, not a
   mid-read count. The cluster never showed the doubled bound T·(2Q + 1) because each writer was holding a batch of only
   1–2 blocks when the stall began (`HOLD begin entries=1/2`); the doubling itself was shown by unit test 2 (1,536 = 2·T·Q).
   The `l2CacheMissCount` rises are ≈ 2 per block read (see §8 findings), so misses were not used for any band.
7. **Core question.** Usage followed the constraint: with the writers stalled, the staged block count was T·Q plus the
   writers' held batches at every Q, in both tiers, and the memory held by staged blocks followed it (unit 66 KB per block,
   0.8 GB at Q = 4096 vs 12.7 MB at the default; cluster 14.5 MB at 64 vs 823 MB at 4096) (parts 1, 3). The constraint caps
   it: every further block was rejected through the `!successfulAddition` branch (`failedInserts`, the DEBUG count, the JMX
   failed-insertion counter) and the count never exceeded T·(2Q + 1) (parts 3, 4); without the stall, staging stayed at 0 and
   nothing was rejected (control).

**Conclusion (one line):** unit B2g (A3) "U1–U4 all hold" — **Confirmed — caps**; cluster B3g (A4) "C1–C7 hold at every arm" —
**Confirmed — caps**.

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

| Part | Holds? (yes / no) | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | Re-read `run1/unit/analyze-unit.txt` (U-V lines, offers per queue > Q at every Q), the surefire summary (1/0/0), `run1/cluster/analyze-cluster.txt` C-V lines, `out/Q4096/rs-hold-lines.txt` (3 begin, 3 end), `out/*/marks.txt` (flag times bracket the read), `out/*/rs-bucketcache-lines.txt` (`writerQLen=64/1024/4096`), `out/load/store-files.txt` and every arm's `store-files.txt` (6 files, 2,215,451,586 B). |
| 2. Readings | yes | `heap.txt` of each arm has no `mid` line; `marks.txt` shows reads of 15.0 s. The warm-up line in `lines-…txt` shows dTotal 13,760,608 vs 12,719,664. |
| 3. Matched row | yes | Each number in part 3 re-read from `lines-TestBucketCacheWriterQueueCap.txt` and `out/<arm>/heap.txt`, `reading-B0.txt`, `reading-S_end.txt`; the analyzer verdict lines "VERDICT unit: Confirmed — caps", "VERDICT cluster: Confirmed — caps", 0 failed checks. The analyzer itself passed the known-answer check before the freeze (`run1/known-answer-results.txt`). |
| 4. Excluded rows | yes | Q = 4096 / Q = 64 staged ratio 12,293 / 195 = 63; maximum heap rise 822,993,160 < 877,867,040 upper; no FAIL line in either analyzer file. |
| 5. Observed vs. inferred | yes | (i) `samples-summary.txt`: eviction count 0 in every sample, maximum `l2CacheCount` = S_end in every stalled arm (2,145 / 5,023 / 14,235); `BucketCache.java:967-975` re-read. (ii) `hist-Hend1/histogram-excerpt.txt` `[B` rows and `hist-Hdrain` (rqe 0, Total back to H0 + 1.6 / 3.0 / 7.5 MB, the `backingMap` entries). (iii) `O37-U1` `queuePerQueue` = `expPerQueue` at each Q. |
| 6. Deviations and gaps | yes | The missing mid histograms do not weaken C1 by (i); the doubled bound is a unit-tier observation and the cluster band only needs ≤ T·(2Q + 1). |
| 7. Core question — the steps from reading to answer follow the audited logic | yes | B1's claim (staged ≤ T·(2Q + 1), further blocks rejected, staged count/memory scale with Q) is met clause by clause in both tiers; the refutation clauses (count above the cap, no change with Q) did not occur. |

### 5.2 Run 2?

**No** — 2026-12-08. The conclusion rests on exact counts that the harness checks against source-derived predictions (unit) and
on live-object counts from full-GC histograms (cluster); the only inferred statements were checked against the 1-s samples and
the histograms (§5.1 part 5); the result neither refutes the case nor confirms a bypass.

## 6. Run 2 — fresh AI session (optional)

Not done (§5.2).

## 8. Verdict — AI

Jingsong may overrule any verdict at any time; record an override here with its date and reason.

**Stage-3 estimate:** positive. **Outcome class:** **true positive** (positive, caps): both tiers settle (Confirmed) and agree.

**Claim tested:** (B1) "With BucketCache enabled and its writers unable to keep up, the number of data blocks staged in memory
awaiting write (and the memory they hold) stays at or below `T·(2Q+1)` blocks for `Q = hbase.bucketcache.writer.queuelength`,
`T = hbase.bucketcache.writer.threads`. Further blocks are rejected (`failedInserts` grows), and the staged count/memory scales
with Q." "Confirmed" below means this claim held.

| Tier | Verdict (§9a row; for an autonomous file, the B2g / B3g row) | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | **Confirmed — caps** (A3: U-V and U1–U4 all hold; staged = Σ min(Q, n_i) = T·Q = 48 / 192 / 3,072 / 12,288, rest rejected, retained heap 66 KB per staged block; in-flight 1,536 = 2·T·Q ≤ T·(2Q + 1); wait path capped at 48) | caps | run 1 + self-check | 2026-12-08 |
| Cluster | **Confirmed — caps** (A4: C-V and C1–C7 hold; staged 195 / 3,075 / 12,293 at Q = 64 / 1024 / 4096, failed insertions +74,588 / +65,095 / +36,633, heap rise 14.5 / 207 / 823 MB released by the drain; no-stall control 0 staged, 0 failed) | caps | run 1 + self-check | 2026-12-08 |

**Positive control:** not required (positive-estimate file). The no-stall control (CTL4096) and the post-drain readings show the
staging is the stall's effect, not the workload's.

**Findings beyond the verdict.**
- The staged count is exactly T·Q + the writers' held batches (195 = 192 + 3, 3,075 = 3,072 + 3, 12,293 = 12,288 + 5), and with
  the pool disabled each staged 64-KiB block holds ≈ 66.5 KB of heap (`[B` alone); so at the largest Q tried (4096) a stalled
  IO engine pins 0.82 GB of RegionServer heap in staged blocks, and the bound T·(2Q + 1) ≈ 1.6 GB, with no byte limit — the
  queue length is a count cap whose bytes scale with BLOCKSIZE. Not dynamic (needs a restart) and absent from
  `hbase-default.xml` (stage 3's A1): a doc candidate.
- Rejections during a stall are silent apart from a DEBUG line and the `blockCacheFailedInsertionCount` metric: 74,588 of
  74,783 block reads at Q = 64 were not cached while every Get succeeded.
- `l2CacheMissCount` rises by ≈ 2 per block read (warm-up: 3,900 misses for 1,950 admitted blocks with 0 failures; Q64:
  149,566 misses for 195 + 74,588 block reads), consistent with the double cache lookup of `HFileReaderImpl.readBlock`
  (`:1408-1411`, the retry with the lock on a miss). A metric-semantics candidate (check JIRA).
- In the no-stall control the RegionServer heap still rose 15.6 MB for 28,558 newly cached blocks (`backingMap` index, ≈ 545 B
  per block): the index cost scales with the bucket cache's block count, not with Q (stage 3's A4).

**Feedback filed:** section D of the case copy (`case-amended.md`) filled 2026-12-08 (results path, verdicts, outcome class,
amendments A1–A5, frozen sha256); final file sha256 after section D `1c2a11d7197d4247bd01030140daa50ac508ea10a3eefd64e00a4aafde56226f` (the frozen hash above is the one for `_INDEX.md`). The coordinator files it.

**Node state after the run:** no java process, no HBase port, no helper process of this user on `pc75`; run folder
`/mydata/jingsong-s4-hbase/hbase.bucketcache.writer.queuelength-cacheBlockWithWaitInternal-bq-run1` trimmed to 4.7 MB (source
copy, distribution copy, data, Hold classes and the 80-MB surefire output removed). Node lock untouched (released by the
coordinator).

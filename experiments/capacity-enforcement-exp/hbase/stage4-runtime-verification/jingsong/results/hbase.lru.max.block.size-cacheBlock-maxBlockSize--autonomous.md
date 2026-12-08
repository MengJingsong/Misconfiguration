# hbase.lru.max.block.size-cacheBlock-maxBlockSize--autonomous — stage-4 results  <!-- file: results/hbase.lru.max.block.size-cacheBlock-maxBlockSize--autonomous.md -->

> **Case:** [`hbase.lru.max.block.size-cacheBlock-maxBlockSize--autonomous`](../../../stage3-ai-deep-read/jingsong/cases/hbase.lru.max.block.size-cacheBlock-maxBlockSize--autonomous.md)
>
> **Status:** verdict filed (2026-12-08): audited and frozen 05:52:19 EST; unit tier 05:52:27–05:52:55 EST; cluster tier
> (load and runs A, B, C) 05:53:07–06:07:08 EST; self-checked; no run 2. Clocks: session node `pc63` EST; node `pc75` MST =
> EST − 2 h; HBase and surefire log lines UTC = EST + 5 h; script lines carry Unix epoch seconds.
>
> **Outcome class:** **true positive**. The estimate was `positive` and both tiers are Confirmed — caps. In the unit tier a
> 4 MiB block (heapSize h = 4,194,592) was cached at knobs h, 8 MiB and the 16 MiB default (50 of 50, +200.06 MiB live heap)
> and refused at h − 1 and 1 MiB (0 of 50, 50 failed inserts, one `Trying to cache too large a block … larger than <knob>`
> WARN, −0.02 MiB); in a pseudo-distributed RegionServer (AdaptiveLRU) a scan of 98 data blocks of ≈ 4.2 MB added 98 blocks,
> 390.90 MiB accounted and +390.19 MiB of live `byte[]` at 16 MiB and 8 MiB, and 0 blocks, 0 B and −0.28 MiB at 1 MiB, with
> 99 failed inserts and 3 WARN lines.
>
> **Agent:** autonomous (the suffix of the case-file stem). In this file, "§9a" means each tier's predictions and conclusions
> table: B2f and B2g for the unit tier, B3f and B3g for the cluster tier, as amended by A4 and A8. "§9b–§9e" means B2a–B2e or
> B3a–B3e, and the case file's feedback section is its section D, not §10. There is one results file per case file.

**Layout.** This is HBase, Jingsong's share. This file is in `hbase/stage4-runtime-verification/jingsong/results/`, and the
case file is in `hbase/stage3-ai-deep-read/jingsong/cases/`. Other locations:
- Harness: [`../harness/hbase.lru.max.block.size-cacheBlock-maxBlockSize--autonomous/`](../harness/hbase.lru.max.block.size-cacheBlock-maxBlockSize--autonomous/).
- Raw excerpts: `hbase.lru.max.block.size-cacheBlock-maxBlockSize--autonomous/run1/` (`unit/`, `cluster/`, `cluster/run{A,B,C}/`, `cluster/load/`).
- Protocol: [`../../../../stage4-runtime-verification/README.md`](../../../../stage4-runtime-verification/README.md#the-run-protocol).
- Node: [`../environment.md`](../environment.md).

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | Autonomous file, committed in `92ee0b04e`; repository HEAD `425a1a51f` at the freeze. sha256 as filed: `8cd8f4beb0f231cd45329f07fbe886af727f8ca15416e7585ea25e47532c984e`. After the audit's amendments A1–A8 the whole-file sha256 is **`f301cb51886e9d2bbfa87829f223cf802c924ca53ae122268b246f1d50d57056`**, frozen **2026-12-08 05:52:19 EST** (10:52:19 UTC, epoch 1796727139) before any reading (read-only copy `run1/case-amended.FROZEN.md`, `run1/FREEZE.txt`). Before the freeze only these ran: the unit precheck (test class copied, `hbase-server` `test-compile`, BUILD SUCCESS; `run1/unit/unit-run-precheck.log`), the cluster precheck (distribution copy and conf, no daemon; `run1/cluster/cluster-run-precheck.log`), an instrument check on an empty cluster with no table of this case (`run1/cluster/instcheck.txt`, first try `run1/cluster/cluster-run-instcheck-try1.log`), and `analyze.py` on fake known-answer inputs (`run1/analyze-selftest.txt`). No amendment after the freeze; section D was added after the verdict, so the final file's hash differs. |
| **Harness** | [`../harness/hbase.lru.max.block.size-cacheBlock-maxBlockSize--autonomous/`](../harness/hbase.lru.max.block.size-cacheBlock-maxBlockSize--autonomous/): `TestLruAdaptiveMaxBlockSizeCap.java` (the case's B2e class as amended A2–A4), `unit-run.sh` (precheck / run), `cluster-run.sh` (precheck / instcheck / load / run A\|B\|C / stopall), `analyze.py` (the frozen bands of A4 and A8), `analyze-selftest.sh` (known-answer check), `amend.py` (writes A1–A8 into the case copy). md5 sums at the freeze in `run1/FREEZE.txt` (session and node copies identical). Uncommitted at run time; the coordinator files it. |
| **Tiers and values** | Unit (B2): `LruAdaptiveBlockCache(512 MiB, 64 KiB, evictionThread=false, conf)` with 50 DATA blocks of 4 MiB payload (h = 4,194,592) and 40 of 64 KiB, at knob = unset (16 MiB), h, h − 1, 1 MiB, 8 MiB; two discarded warm-up arms first. Cluster (B3): HBase 2.6.7 pseudo-distributed (ZooKeeper, HMaster, RegionServer, `-Xmx2g` each), `hfile.block.cache.policy=AdaptiveLRU`, `hfile.block.cache.size=0.4` (791.9 MB cache); `t_big` (4000 × 100 KiB cells, BLOCKSIZE 4 MiB → 98 data blocks) and `t_small` (10000 × 10 KiB, BLOCKSIZE 64 KiB → 1429 data blocks), loaded once; runs A (knob absent → 16 MiB), B (8388608), C (1048576), each after a full restart. |
| **Audit bottom line** | **Ready after amendments**, 2026-12-08 |

### 1.1 Design audit

| Group | Check | Rating (Met / Partly / Not met) | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes | Met | A2/B1: RegionServer heap held by the L1 block cache, per entry (`buf.heapSize()` against `maxBlockSize`, `LruAdaptiveBlockCache.java:505`). |
| A. Core question | knob varied, ≥ 3 values incl. default — or another approach, with the reason | Met | B2b: five values incl. the default and the boundary pair h / h − 1; B3b: default, 8 MiB, 1 MiB. |
| A. Core question | real resource measured, not only the counter (gap named) | Partly → Met | Unit: `MemoryMXBean` after GC (named ±20 MiB noise). Cluster: `jstat` OU after `GC.run`, which under CMS can leave live objects in the young generation. **Amended** (A3: exact retained-copy count, frozen ±; A7: live `[B` from `GC.class_histogram`). |
| A. Core question | usage driven to the limit and past it | Met | Unit h vs h − 1 and 1 MiB (4× below); cluster ≈ 4.2 MB blocks against 1 MiB and 8 MiB. |
| B. Logic | each step says what it establishes | Met | B2g/B3g rows, B2h/B3h controls. |
| B. Logic | prediction stated in numbers or a clear relation | Partly → Met | "≈ 160 (±20)", "≈ 98", "≈ 390–400 MiB", no stated instrument resolution; the cluster block arithmetic was approximate. **Amended** (A4: exact accounted size 50·e, heap band [50·e − 2, +6] MiB; A8: recomputed 98 / 1429 blocks and 390.9 MiB, bands with stated allowances). |
| B. Logic | every plausible outcome has a conclusions row with its evidence | Partly → Met | B2g/B3g had no verdict words, no row for "direction holds but a band missed", and did not say which readings are secondary (miss count, WARN count, per-file view). **Amended** (A4, A8). |
| B. Logic | confirmation needs ceiling-follows-knob and direct disallow evidence | Partly → Met | Unit: with N = 40 the line-509 WARN (logged at every 50th failed insert) could never fire; only the shared failed-insert counter. **Amended** (A2: N = 50, one WARN per rejecting arm naming h and the knob). Cluster: WARN lines and failed inserts. |
| B. Logic | alternative explanations and their controls | Met | Small-block control in every arm/run; admitting arms/runs as positive controls; hard limit and eviction excluded by size (validity bands added in A7: capacity and eviction count). |
| C. Specific | a human can follow it from the intro and §9a | Met | Estimate line, A3, B1. |
| C. Specific | an AI can run §9b–§9e without re-deriving the code path | Partly → Met | Filed runbook: `mvn install` (would overwrite the shared `~/.m2`), full cluster build, `/mydata/o24-s4`, `start-hbase.sh`/`stop-hbase.sh` (ssh to localhost fails on the nodes), `jps`; `c.shutdown()` throws NPE for `evictionThread=false` (A3 step 5). **Amended** (A1, A3, A5). |
| C. Specific | knob, values, workload, commands, observables, sampling, stop conditions exact | Partly → Met | 15 s wait shorter than the 10 s JMX cache plus 5 s wrapper period; policy-check grep counts stack frames (4 in the instrument check); per-file URL redirects and drops its query; `t_big` (410 MB) would split at 256 MiB. **Amended** (A6, A7). |
| D. Runnable | harness and environment prerequisites exist or are listed | Met | JDK 8 `1.8.0_514`, Maven 3.6.3, `~/.m2` 2.6.7 artifacts and the built distribution on `pc75`. |
| D. Runnable | workload arithmetic reaches the limit (data, time, disk, memory) | Met | Unit 200 MiB cached in a 2.2 GB fork; cluster 512 MB of data, ≈ 490 MiB cached in a 792 MiB cache, 2 GiB heap; ≈ 15 min. |
| D. Runnable | load-bearing citations spot-checked against the pinned source | Met | `LruAdaptiveBlockCache.java:196-197,227,330-348,380,409,467-477,491-553` (only `map.put` at `:541`), `:1322-1343` (shutdown NPE); `HFileBlock.java:328-345,719-735,2214-2218`; `BlockCacheUtil.java:62-63,95-101,128-141,276-293`; `HFileReaderImpl.java:1312-1330,1418-1458`; `HFileWriterImpl.java:362-371`; `CacheStats.java:294-296`; `LruCachedBlock.java:35,63`; `MetricsRegionServerSource.java:321-357`; `MetricsRegionServerWrapperImpl.java:242-275,335`; `regionserver.jsp:34-66`; `RSStatusServlet` (redirect). All as cited except the additions noted in A3/A7/A8. |

**Retained copies and noise counted before the freeze (A3, A8).** Unit: a test block is a plain `HFileBlock` (`isSharedMem()`
true), so an admitted block is deep-cloned into one `byte[4,194,337]` and the offered block becomes garbage; the cache keeps one
array plus a few hundred bytes of objects per entry; the map table (64 KiB) appears only in admitting arms; the filed loop
variable could keep the last 4 MiB block alive (moved into `offer()`). Cluster: with only L1 the reader allocates the block on heap,
`getBlockForCaching` wraps a duplicate of the same array (`hasArray()` → exclusive, no clone), so one array per cached block; a
rejected block's array is released with the RPC. Allowances: unit −2/+6 MiB (map table, a WARN event, one stray array); cluster
`[B` ±12 MiB in run C (≤ 2 meta blocks, one still-referenced 4.2 MB block, MSLAB chunks) and [375, 410] MiB around 390.9 MiB in
A/B. Warm-up arms in the unit test; cluster readings start after a 20 s settle with the regions open.

| # | Recommendation | Applied? (amendment date and commit, or "left for stage 3") | Why |
|---|---|---|---|
| R1 (A1, A5) | Node paths, `copy-source.sh` copy, no `mvn install`, no cluster build; surefire counts; `HBASE_HEAPSIZE=2g`; `hbase-daemon.sh` start/stop with pid waits | Applied 2026-12-08, uncommitted (frozen sha256 above) | Shared `~/.m2`; ssh to localhost fails; 30 GiB shipped heap |
| R2 (A2) | N = 50 big blocks so that line 509's WARN fires once per rejecting arm | Applied 2026-12-08 | Direct disallow evidence naming both operands |
| R3 (A3) | Count the clone, move block creation into `offer()`, warm-up arms, finalization + GC, exact `e`; catch the `shutdown()` NPE | Applied 2026-12-08 | Last-batch and order-7/14 lessons; the filed `c.shutdown()` throws |
| R4 (A4, A8) | Exact bands with stated allowances; claim vs secondary rows; verdict words; Partial row | Applied 2026-12-08 | Order-3/16 lessons (band only what the claim needs; state the instrument resolution) |
| R5 (A6) | `DisabledRegionSplitPolicy`; wait for one HFile per table and `NONE` | Applied 2026-12-08 | `t_big` 410 MB > 256 MiB first split size (orders 5–6) |
| R6 (A7) | `GC.class_histogram` `[B` as the heap instrument; 35 s metric wait; thread-header grep; `/conf` servlet; per-file view recorded only | Applied 2026-12-08 | CMS `GC.run` + OU is not a live-heap reading; JMX caching (orders 10–12); instrument check |
| R7 | B1 says "about 0 when the knob is below the block size"; the rejected blocks are still allocated per read (A4 of the file says so) — state the claim as retained cache heap | Left for stage 3 | Wording only; the bands test retained heap |
| R8 | The file's estimate covers only the AdaptiveLRU class; the default `LRU` policy has its own copy of the key (`LruBlockCache.java:147-148,396`) — a sibling case | Left for stage 3 | Scope, not needed for this verdict |

**Agreement criteria:** not filled (no run 2, §5.2).

## 2. Environment

| Field | Run 1 |
|---|---|
| Date | 2026-12-08. Session node `pc63` EST; node clock MST = EST − 2 h; HBase/surefire logs UTC = EST + 5 h. |
| Node (CloudLab name and type) | `pc75` (`node3.jason92-326665.misconfiguration-pg0.cloudlab.umass.edu`), 40 cores, 125 GiB RAM. Node lock `/mydata/s4/NODE-LOCK` held by the coordinator for o24 throughout (`jingsong-hbase-s4 o24 …`, checked by every script run). |
| OS and kernel (`uname -r`) | Ubuntu 22.04.2 LTS, `5.15.0-203-generic` |
| JDK (`java -version`) | OpenJDK `1.8.0_514` (`/usr/lib/jvm/java-8-openjdk-amd64`) for tests, daemons and `jcmd`/`jstat`; `hadoop` not on `PATH`, `HADOOP_HOME` unset |
| Maven (`mvn -v`) | 3.6.3, online; `-Dhadoop.profile=3.0` (HBase 2.6.7 against Hadoop 3.4.3) |
| Local source copy | `copy-source.sh pc75:$B/src` from the repository's `systems/hbase/source/` (`rel/2.6.7`) at commit `425a1a51f`; only the test class added (`git status`: one untracked path, `run1/unit/unit-run-precheck.log`) |
| Distribution | copy of `/mydata/jingsong-s4-hbase/hbase-2.6.7` (built 2026-12-07) at `$B/cluster/hbase`; `HBase 2.6.7`, 272 `lib/` entries (`run1/cluster/cluster-run-precheck.log`) |
| Case-file commit / harness commit | case file `92ee0b04e`; harness uncommitted at run time (md5 in `run1/FREEZE.txt`) |
| JVMs | Unit: one surefire fork, `-Xmx2200m -Xms1000m`, Parallel GC (`PS Scavenge;PS MarkSweep`), max heap 2,051,014,656 B, `allocEnabled=true` (`O24-ENV`, `run1/unit/surefire-output.txt`). Cluster: every daemon `-Xmx2g`, RegionServer `MaxHeapSize=2147483648`, `UseConcMarkSweepGC` (`run1/cluster/run*/threads-vmflags-counts.txt`); `Allocating BlockCache size=791.90 MB, blockSize=64 KB` (`run1/cluster/run*/blockcache-log.txt`); master initialised in 10–14 s per start |
| Storage for node data | `/mydata` (local LVM, 753 GB, 691 GB free); `hbase.rootdir=file://$B/cluster/data/hbase`, WAL `file://$B/cluster/data/wal`; data loaded once and kept across the three restarts |
| Full logs (path, outside the repo) | `pc75:/mydata/jingsong-s4-hbase/hbase.lru.max.block.size-cacheBlock-maxBlockSize-run1/` (`unit/`: surefire reports and logs; `cluster/out/run{A,B,C}/`: daemon logs, GC log, full histograms, thread dumps, `/conf` and `/jmx` raw output; `cluster/cluster-run-*.log`), trimmed after the run to 8.8 MB (§8). |

`$B` = `/mydata/jingsong-s4-hbase/hbase.lru.max.block.size-cacheBlock-maxBlockSize-run1`.

## 3. Runbook defects

None during run 1. Every step of B2a–B2e and B3a–B3e as amended (A1–A8) ran as written on the first attempt. The defects found
by the audit and the instrument check before the freeze (the `shutdown()` NPE, the policy grep, the per-file URL and its `{}`
output, ssh-dependent start/stop, the split threshold) were amended before any reading (A3, A5–A7).

## 4. Run 1

**Scope:** both tiers as amended. Unit: one test method, two warm-up arms then the five knob arms. Cluster: load once, then runs
A, B, C. **Command logs:** `run1/unit/unit-run-run.log`, `run1/cluster/cluster-run-load.log`, `run1/cluster/cluster-run-run-{A,B,C}.log`.

### 4.1 Readings

**Unit tier** (`run1/unit/unit-O24.txt`, `unit-warn.txt`; bands by `analyze.py`, `run1/unit/analyze-unit.txt`; surefire `Tests run: 1,
Failures: 0, Errors: 0, Skipped: 0`, `run1/unit/unit-counts.txt`). h = 4,194,592; e (accounted entry) = 4,194,784; 50·e = 209,739,200.

| Test or assertion | Result | Evidence (file) |
|---|---|---|
| Warm-up arms (discarded) | accept: 4/4 cached, dHeap 5.64 MiB; reject (1 MiB): 0/4, failed 4, dHeap −6.52 MiB (first-JVM noise absorbed as intended) | `unit-O24.txt` |
| `default` (unset → 16 MiB) | blocks 50, data 50, failed 0, hits 50, dSize 209,739,200 (= 50·e exactly); dHeap 209,780,560 B (200.06 MiB; band [207,642,048, 216,030,656]) | `unit-O24.txt`, `analyze-unit.txt` |
| `eq` (knob = h = 4,194,592) | same as default: 50 cached, dSize = 50·e, dHeap 209,780,560 B | same |
| `8MiB` | same: 50 cached, dSize = 50·e, dHeap 209,780,496 B | same |
| `eqMinus1` (knob = 4,194,591) | blocks 0, data 0, dSize 0, hits 0, failed 50; dHeap −20,760 B (band [−2, +6] MiB); 1 WARN `… is 4194592 which is larger than 4194591` | `unit-O24.txt`, `unit-warn.txt` |
| `1MiB` | blocks 0, dSize 0, hits 0, failed 50; dHeap −20,288 B; 1 WARN `… larger than 1048576` | same |
| Small-block control, every arm | 40 cached, failed +0, hits 40, dSizeSmall 2,640,640 = 40·eSmall exactly | `unit-O24.txt` |
| Heap follows the knob | min(admitting) − max(rejecting) = 200.1 MiB (≥ 150) | `analyze-unit.txt` |
| Secondary | `allocBigB` 419,536,352 B admitting (two arrays per block: offered + clone), 209,746,720 / 209,746,344 B rejecting (one); 2 WARN lines in total; `O24-SHUTDOWN … NPE (evictionThread=null)` in every arm | `unit-O24.txt`, `surefire-output.txt` |

**Cluster tier** (per run `run1/cluster/run{A,B,C}/M{0..3}.json`, `M{0..3}-hist-excerpt.txt`, `warn-lines.txt`,
`threads-vmflags-counts.txt`, `conf-effective.txt`; bands by `analyze.py`, `run1/cluster/analyze-cluster.txt`). Load: `t_big` one
HFile 409,839,140 B, `dataIndexCount=98`, `entryCount=4000`; `t_small` one HFile 102,845,657 B, `dataIndexCount=1429`
(`run1/cluster/load/load-hfile-meta.txt`, `load-files.txt`); 4 regions.

| Capacity value | Run | Observable (§9d) | Reading | Evidence (file) |
|---|---|---|---|---|
| all | A, B, C | policy | 1 `"main.LruAdaptiveBlockCache.EvictionThread"`, 1 `LruAdaptiveBlockCacheStatsExecutor`, 0 `LruBlockCache.EvictionThread`; `/conf`: `AdaptiveLRU`, 0.4, knob `(absent)` / `8388608` / `1048576` from `hbase-site.xml` | `run*/threads-vmflags-counts.txt`, `run*/conf-effective.txt` |
| all | A, B, C | capacity, evictions | maxSize 830,367,360 B (791.9 MiB); evictions M0→M3 = 0 | `run*/M0.json`, `M3.json` |
| all | A, B, C | counts | 10000 / 4000 / 4000 rows | `run*/threads-vmflags-counts.txt` |
| 16 MiB / 8 MiB / 1 MiB | A / B / C | `t_small` M1 − M0 | Δdata 1429 / 1429 / 1429; Δsize 103,576,968 B (98.78 MiB) each; Δfailed 0 | `run*/M0.json`, `M1.json` |
| 16 MiB (default) | A | `t_big` M2 − M1 | Δdata **98**; Δsize **409,884,768 B (390.90 MiB)**; Δfailed 0; 0 WARN | `runA/M1.json`, `M2.json`, `warn-lines.txt` |
| 16 MiB | A | live `[B` M2 − M1 | 106,661,592 → 515,807,984: **+409,146,392 B (390.19 MiB)** | `runA/M1-hist-excerpt.txt`, `M2-hist-excerpt.txt` |
| 8 MiB | B | `t_big` M2 − M1 | Δdata **98**; Δsize **409,884,768 B**; Δfailed 0; 0 WARN | `runB/M1.json`, `M2.json` |
| 8 MiB | B | live `[B` M2 − M1 | **+409,143,576 B (390.19 MiB)** | `runB/M*-hist-excerpt.txt` |
| 1 MiB | C | `t_big` M2 − M1 | Δdata **0**; Δsize **0**; Δfailed **99**; WARN lines **3** after both scans (`… 874b9024… @ 201636728 is 4201128 which is larger than 1048576`, `@ 0 is 4201048 …`, `@ 205837501 is 4201128 …`) | `runC/M1.json`, `M2.json`, `M3.json`, `warn-lines.txt` |
| 1 MiB | C | live `[B` M2 − M1 | 106,635,984 → 106,341,176: **−294,808 B (−0.28 MiB)** | `runC/M*-hist-excerpt.txt` |
| — | A, B vs C | heap follows knob | min(A, B) − C = 390.47 MiB (≥ 350) | `analyze-cluster.txt` |
| secondary | A / B / C | M3 − M2 | failed 0 / 0 / 99; misses 0 / 0 / 99; hits 100 / 101 / 1; data and size unchanged | `run*/M2.json`, `M3.json` |
| secondary | A / B / C | histogram `Total` M2 − M1 | +390.37 / +390.36 / +0.03 MiB | `run*/M*-hist-excerpt.txt` |
| secondary | all | per-file view | `[{},{},{},{}]` (empty objects, A7) | `run*/M2-perfile.json` |

### 4.2 Conclusion and logic

1. **Validity.** Unit: one surefire fork with the stated heap and GC [observed: `run1/unit/surefire-output.txt` `O24-ENV`], 0
   failures [observed: `unit-counts.txt`], warm-up arms first [observed: `unit-O24.txt`], h in range and the eq/eqMinus1 knobs =
   h / h − 1 [observed: `analyze-unit.txt` VALID lines]; the cache could not reach its hard limit (max 50·e = 200 MiB < 506.9 MiB
   acceptable) [observed: `unit-O24.txt` `acceptable=531502208`]. Cluster: AdaptiveLRU in effect with the intended knob in each run
   [observed: `threads-vmflags-counts.txt`, `conf-effective.txt`]; the data was one HFile per table with 98 / 1429 data blocks
   [observed: `load/load-hfile-meta.txt`]; the cache (791.9 MiB) never evicted [observed: `M0.json`, `M3.json`]; every count read
   all rows [observed: `threads-vmflags-counts.txt`]; each run started from a full restart (empty cache: M0 `blockCacheCount`
   5–6, system tables only) [observed: `run*/M0.json`, `cluster-run-run-*.log`]. Valid.
2. **Readings.** No gaps. Two points: run C offered 99 blocks per scan for 98 data blocks (one block read twice per scan, before
   block 48 by the WARN offsets) [observed: `runC/M2.json`, `M3.json`, `warn-lines.txt`; inferred: the pread-to-stream switch
   re-reads the current block (order 9 lesson); secondary, no row uses it]. Run A/B hits on the second scan were 100/101, the same
   re-read served from the cache [observed: `runA/M3.json`, `runB/M3.json`].
3. **Matched row.** Unit B2g row 1 "Table B2f matches — Confirmed: line 505 decides admission at `heapSize() > knob`, and retained
   heap follows the knob" [observed: `analyze-unit.txt`, every CLAIM/VALID `PASS`]: the boundary is strict (h cached, h − 1
   refused), the knob is read from the `Configuration` (1 MiB and h − 1 refuse what the 16 MiB default and 8 MiB admit), refused
   blocks add 0 accounted bytes and −0.02 MiB live heap while admitted ones add exactly 50·e and +200.06 MiB, and the disallow
   branch fired with its own WARN naming both operands. Cluster B3g row 1 "B3f matches — Confirmed: the cap governs which blocks
   the real RegionServer's cache retains, and the cache's heap follows the knob" [observed: `analyze-cluster.txt`, every CLAIM/VALID
   `PASS`].
4. **Excluded rows.** Unit row 2 (Refuted: a rejecting arm caches) — blocks 0, dSize 0 in both rejecting arms [observed:
   `unit-O24.txt`]. Row 3 (Refuted: heap follows although counters do not) — rejecting dHeap −0.02 MiB [observed]. Row 4 (boundary
   off) — eq cached 50, eqMinus1 0 [observed]. Row 5 (default/8 MiB reject) — 50 cached each [observed]. Row 6 (Invalid) — small
   control 40/40 everywhere [observed]. Row 7 (Partial) — no band missed [observed]. Cluster row 2 (Refuted: run C caches `t_big`)
   — Δdata 0, Δsize 0 [observed: `runC/M2.json`]. Row 3 (Refuted: memory) — run C `[B` −0.28 MiB vs +390.19 MiB in A [observed:
   hist excerpts]. Row 4 (A/B do not cache) — 98 blocks, 390.90 MiB each [observed]. Row 5 (Invalid) — `t_small` 1429 blocks in
   all runs [observed]. Row 6 (C failed stays 0) — 99 [observed]. Row 7 (Partial) — no band missed [observed].
5. **Observed vs. inferred.** The conclusion depends on two inferred statements: (a) the failed inserts in run C come from line
   505, not the hard-limit path — inferred from the cache size (104 MB used of 792 MiB, hard limit 1.2 × 0.99 × 792 MiB) and
   confirmed by the 3 line-509 WARN lines, which only line 505's branch logs [observed: `runC/M2.json`, `warn-lines.txt`]; (b) the
   `[B` delta in A/B is the cached blocks — inferred from its size (390.19 MiB vs 390.90 MiB accounted for 98 blocks, the
   difference being the non-array part of each entry) and from run C's −0.28 MiB with the same scan [observed: hist excerpts,
   `M2.json`].
6. **Deviations and gaps.** None from the amended runbook. The per-file view gives `{}` per file and is unused (A7). The heap of
   the transient, refused block copies during a read is not measured (the claim is about retained heap; the unit tier records
   the allocation, 1 array per refused block). Only the AdaptiveLRU class is tested, as the file specifies.
7. **Core question.** Usage followed the constraint at both tiers: with the knob above the block's `heapSize()` every block was
   kept (unit 200.06 MiB, cluster 390.19 MiB of live `byte[]`), with it below none was kept (−0.02 / −0.28 MiB), with the strict
   boundary at exactly h (parts 3, 4); the disallow branch fired with its WARN and failed-insert count each time (parts 1, 3, 5).
   `hbase.lru.max.block.size` therefore caps the heap any one block holds in the AdaptiveLRU L1 cache.

**Conclusion (one line):** unit B2g row 1 and cluster B3g row 1 — confirmed (caps).

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

| Part | Holds? (yes / no) | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | Re-read `run1/unit/surefire-output.txt` (`O24-ENV maxHeap=2051014656 gc=PS Scavenge;PS MarkSweep;`), `unit-counts.txt`, `runC/threads-vmflags-counts.txt` (one header line each for the eviction thread and stats executor, `MaxHeapSize=2147483648`, counts 10000/4000/4000), `runC/blockcache-log.txt` (`Allocating BlockCache size=791.90 MB`), `load/load-hfile-meta.txt` (98, 1429), `run*/M0.json`/`M3.json` (evictions 0). The freeze (epoch 1796727139) precedes the unit start (1796727147) (`FREEZE.txt`, `unit-run-run.log`). |
| 2. Readings | yes | `runC/M1.json` → `M2.json` → `M3.json`: failed 0 → 99 → 198, misses 1437 → 1536 → 1635, size and data count unchanged at 104,195,664 / 1432; `runC/warn-lines.txt` has 3 lines with offsets 201636728, 0, 205837501. |
| 3. Matched row | yes | `unit-O24.txt` re-read arm by arm against A4's table; `analyze-unit.txt` and `analyze-cluster.txt` end with the row-1 VERDICT lines; spot-checked `runA/M1.json`/`M2.json` (1432 → 1530 data blocks, 104,192,912 → 514,077,680 B) and `runA/M1-hist-excerpt.txt`/`M2` (`[B` 106,661,592 → 515,807,984). |
| 4. Excluded rows | yes | Each row checked against the same files; the analyzer applied exactly the frozen bands (selftest `run1/analyze-selftest.txt` shows it fails a rejecting arm that caches one block and a run C that caches `t_big`). |
| 5. Observed vs. inferred | yes | (a) `runC/M2.json` `blockCacheSize` 104,195,664 B, far below 0.99 × 830,367,360; the WARN text is only in line 505's branch (`LruAdaptiveBlockCache.java:505-514`). (b) 98 × e ≈ 409.9 MB accounted vs 409.1 MB of `[B` — consistent with arrays plus per-entry objects. |
| 6. Deviations and gaps | yes | `run*/M2-perfile.json` = `[{},{},{},{}]`; nothing else deviated (`cluster-run-run-*.log` show each step once, rc 0). |
| 7. Core question — the steps from reading to answer follow the audited logic | yes | B1's three statements map to the claim bands: no block > knob kept (rejecting arms / run C), blocks ≤ knob kept (admitting arms / A, B, small controls), retained heap follows the knob (heap bands). |

### 5.2 Run 2?

**No** — 2026-12-08. Both tiers match row 1 of their tables on observed readings with exact counters and a strict boundary
pair; the two inferred statements are checked in §5.1; the result neither refutes the case nor confirms a bypass.

## 6. Run 2 — fresh AI session (optional)

Not done (§5.2).

## 8. Verdict — AI

Jingsong may overrule any verdict at any time; record an override here with its date and reason.

**Stage-3 estimate:** positive. **Outcome class:** **true positive** (positive, caps) — both tiers Confirmed — caps.

**Claim tested:** with `hfile.block.cache.policy=AdaptiveLRU`, no block whose `heapSize()` exceeds `hbase.lru.max.block.size`
is kept in the L1 cache (offering one leaves the accounted size and retained heap unchanged and increments failed inserts);
blocks at or below the limit are cached; so the heap a workload of large blocks puts in the block cache follows the knob
(B1). "Confirmed" below always means this claim held.

| Tier | Verdict (§9a row; for an autonomous file, the B2g / B3g row) | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | **Confirmed — caps** (B2g row 1: h and above cache 50/50 = 50·e exactly and +200.06 MiB; h − 1 and 1 MiB cache 0/50, 50 failed inserts, 1 WARN each, −0.02 MiB) | caps | run 1 + self-check | 2026-12-08 |
| Cluster | **Confirmed — caps** (B3g row 1: 16 MiB / 8 MiB cache all 98 `t_big` blocks, 390.90 MiB accounted, +390.19 MiB live `[B`; 1 MiB caches 0, 99 failed inserts per scan, 3 WARN, −0.28 MiB) | caps | run 1 + self-check | 2026-12-08 |

**Positive control:** not required (positive-estimate file); the admitting arms/runs and the small-block controls moved usage as predicted.

**Feedback filed:** the case file's section D, in `case-amended.md` (filed by the coordinator with A1–A8); no other section amended.

**Retry:** none (strong class, no verdict hinged on a design defect; playbook §1 entry rule).

**Findings beyond the verdict** (upstream / doc candidates; check JIRA first):
- `LruAdaptiveBlockCache.shutdown()` dereferences `evictionThread` unconditionally (`:1343`), so a cache built with
  `evictionThread=false` (the test constructor) throws `NullPointerException` on shutdown (every arm, `unit-O24.txt`).
- The RegionServer block-cache per-file JSON view (`/regionserver.jsp?format=json&bcn=L1&bcv=file`) prints `{}` for every file:
  `BlockCacheUtil`'s Gson excludes private fields and all fields of `CachedBlockCountsPerFile` are private (`BlockCacheUtil.java:62-63,95-101`);
  `/rs-status?…` redirects to `regionserver.jsp` without the query.
- A refused block is still read in full for every access, so with the knob below the block size each scan re-reads every large
  block from disk (99 misses per scan in run C) and the RegionServer logs a WARN every 50 refusals; the eviction thread also
  logs an INFO line every 10 s (`runC/blockcache-log.txt`).

**Left on the node:** `pc75:/mydata/jingsong-s4-hbase/hbase.lru.max.block.size-cacheBlock-maxBlockSize-run1/` trimmed to 8.8 MB
(logs, conf, harness, readings; source copy, distribution copy, data, ZooKeeper and tmp dirs removed). No java process and no
listener on 2181/16000–16030/22181/26000–26030 after the run (checked after the trim, 2026-12-08 ≈ 04:10 MST). Node lock left to the coordinator.

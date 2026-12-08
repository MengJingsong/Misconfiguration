# hbase.tinylfu.max.block.size-cacheBlock-maxBlockSize--autonomous — stage-4 results  <!-- file: results/hbase.tinylfu.max.block.size-cacheBlock-maxBlockSize--autonomous.md -->

> **Case:** [`hbase.tinylfu.max.block.size-cacheBlock-maxBlockSize--autonomous`](../../../stage3-ai-deep-read/jingsong/cases/hbase.tinylfu.max.block.size-cacheBlock-maxBlockSize--autonomous.md)
>
> **Status:** verdict filed (2026-12-08): audited and frozen 09:48:40 EST; unit tier 07:48:43–07:49:12 MST (+ sanity test
> 07:50:35–07:50:55 MST); cluster load 07:50:59–07:53:55 MST, runs C1, C2, C3, C4, C1b 07:54:04–08:12:28 MST; self-checked;
> no run 2. Clocks: session node `pc63` EST; node `pc99` MST = EST − 2 h; HBase and surefire log lines UTC = EST + 5 h;
> script lines carry Unix epoch seconds (freeze epoch 1796741320, unit start 1796741323).
>
> **Outcome class:** **weak true positive** — estimate `positive`; the unit tier is Confirmed — caps (a real 1 MiB-cell HFile
> block, heapSize H = 1,049,232, is cached at knob H and refused at H − 8: 40 → 0 blocks, +40.47 → +0.44 MiB live heap,
> 80 failed inserts), and the cluster tier is **Partial**: every size, count and heap band held in all five runs (C2/C4 kept
> 1 small block and −4.3 MiB, C1/C3/C1b kept 301 blocks, 314.8 MB and +295.6 MiB), but one clause of the frozen
> failed-insert band compared 1,198 failed inserts with `blockCacheDataMissCount` (600), a metric that does not count the
> gets' untyped next-block lookups; Partial does not settle (tier rule 2026-12-07), so the class rests on the unit tier.
>
> **Agent:** autonomous (the suffix of the case-file stem). In this file, "§9a" means each tier's predictions and conclusions
> table: B2f and B2g for the unit tier, B3f and B3g for the cluster tier, as amended by A4 and A8. "§9b–§9e" means B2a–B2e or
> B3a–B3e, and the case file's feedback section is its section D, not §10. There is one results file per case file.

**Layout.** HBase, Jingsong's share. This file belongs in `hbase/stage4-runtime-verification/jingsong/results/`; the case
file is in `hbase/stage3-ai-deep-read/jingsong/cases/`. Other locations:
- Harness: [`../harness/hbase.tinylfu.max.block.size-cacheBlock-maxBlockSize--autonomous/`](../harness/hbase.tinylfu.max.block.size-cacheBlock-maxBlockSize--autonomous/).
- Raw excerpts: `hbase.tinylfu.max.block.size-cacheBlock-maxBlockSize--autonomous/run1/` (`unit/`, `cluster/`, `cluster/run{C1,C2,C3,C4,C1b}/`, `cluster/load/`, `cluster/instcheck/`).
- Protocol: [`../../../../stage4-runtime-verification/README.md`](../../../../stage4-runtime-verification/README.md#the-run-protocol).
- Node: [`../environment.md`](../environment.md).

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | Autonomous file, committed in `289776589`; repository HEAD `425a1a51f` at the freeze. sha256 as filed: `931a6c618af48d89e0f06e96f69cb0d95f2d794b600e6767a8112ba3a19425f5`. After the audit's amendments A1–A8 the whole-file sha256 is **`60d0fcff703719f4b7021ea2984f69fe6f1b199a74097d88edcc87283c5b3137`**, frozen **2026-12-08 09:48:40 EST** (14:48:40 UTC, epoch 1796741320) before any reading (read-only copy `run1/case-amended.FROZEN.md`, `run1/FREEZE.txt`). Before the freeze only these ran: the unit precheck (test class copied, `hbase-server` `test-compile`, BUILD SUCCESS; `run1/unit/unit-run-precheck.log`), the cluster precheck (distribution copy and conf, no daemon; `run1/cluster/cluster-run-precheck.log`), an instrument check on a cluster with no table of this case (throw-away table `ic`, knob 2,097,152; `run1/cluster/cluster-run-instcheck.log`, `run1/cluster/instcheck/`), and `analyze.py` on fabricated known-answer inputs (`run1/analyze-selftest.txt`). No amendment after the freeze; section D was added after the verdict, so the final file's hash differs. |
| **Harness** | [`../harness/hbase.tinylfu.max.block.size-cacheBlock-maxBlockSize--autonomous/`](../harness/hbase.tinylfu.max.block.size-cacheBlock-maxBlockSize--autonomous/): `TestTinyLfuMaxBlockSizeCap.java` (the case's B2e class as amended A1–A3), `unit-run.sh` (precheck / run), `cluster-run.sh` (precheck / instcheck / load / run C1\|C2\|C3\|C4\|C1b / stopall), `wl.rb` (the filed B3c script plus a `wrote_rows=` line), `analyze.py` (the frozen bands of A4 and A8), `analyze-selftest.sh` (known-answer check), `amend.py` (writes A1–A8 into the case copy). md5 sums at the freeze in `run1/FREEZE.txt` (session and node copies identical). Uncommitted at run time; the coordinator files it. |
| **Tiers and values** | Unit (B2): U1 synthetic `CachedItem`s at K ∈ {524,288; 1,048,576; 2,097,152} (20 × K, 20 × K+8, 20 × 64 KiB in a 64 MiB `TinyLfuBlockCache`); U2 real HFile blocks — file A (40 one-cell 1 MiB blocks) and file B (400 × 1 KiB cells, 7 blocks), two pread scans each, `TinyLfuBlockCache(256 MiB, 64 KiB, Runnable::run, conf)` per knob: unset (16 MiB), K_reject = H_min − 8, K_admit = H_max, K_low = 524,288; two discarded warm-up arms first. Cluster (B3): HBase 2.6.7 pseudo-distributed (ZooKeeper, HMaster 1 GiB; RegionServer `-Xms2g -Xmx2g`, CMS), `hfile.block.cache.policy=TinyLFU`, `hfile.block.cache.size=0.4` (791.90 MB), no L2; `capt` (300 × 1 MiB cells → 300 one-cell blocks) and `capt_small` (3000 × 16 KiB → 750 blocks), loaded once; runs C1 (knob absent → 16 MiB), C2 (1,048,576), C3 (1,114,112), C4 (524,288), C1b (absent), each after a full restart. |
| **Audit bottom line** | **Ready after amendments**, 2026-12-08 |

### 1.1 Design audit

| Group | Check | Rating (Met / Partly / Not met) | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes | Met | A2/B1: RegionServer heap retained per block by the TinyLFU L1 cache; operand `value.heapSize()` at `TinyLfuBlockCache.java:187`. |
| A. Core question | knob varied, ≥ 3 values incl. default — or another approach, with the reason | Met | B2b: default, H − 8, H, 524,288 (+ three U1 values); B3b: default, 1 MiB, 1 MiB + 64 KiB, 512 KiB, default again. |
| A. Core question | real resource measured, not only the counter (gap named) | Partly → Met | Unit: `getHeapMemoryUsage().getUsed()` after `System.gc()` counts TLAB/eden (order 26). Cluster: `GC.run` + JMX `HeapMemoryUsage.used` (same problem under CMS). **Amended** (A3, A7: `gcClassHistogram` / `GC.class_histogram` `Total`). The transient copy of a refused block is named as not capped (A3.4 of the file). |
| A. Core question | usage driven to the limit and past it | Met | Unit H − 8 vs H (8 B apart) and 524,288 (2× below); cluster 1,048,576 just below a ≈ 1,049,2xx B block and 1,114,112 just above. |
| B. Logic | each step says what it establishes | Met | B2g/B3g rows, B2h/B3h controls. |
| B. Logic | prediction stated in numbers or a clear relation | Partly → Met | U1 exact; U2 heap "± 10 MB" without instrument; cluster failed-insert count "+600 (300 per pass)" counted one block read per get. **Amended** (A4; A8: 599 offers per pass traced from `StoreScanner`, bands with stated resolution). |
| B. Logic | every plausible outcome has a conclusions row with its evidence | Partly → Met | B2g/B3g had no verdict words and no row for "direction holds but a band missed". **Amended** (A4, A8: verdict words, Invalid and Partial rows). |
| B. Logic | confirmation needs ceiling-follows-knob and direct disallow evidence | Met | Failed inserts (`failInsert()` is called only at `:189`); the WARN at every 50th failure recorded. |
| B. Logic | alternative explanations and their controls | Met | File B / `capt_small` cached under every knob; admitting arms/runs as positive controls; capacity eviction excluded by size (256 MiB / 792 MiB vs ≤ 365 MB) and checked (evictions = 0). |
| C. Specific | a human can follow it from the intro and §9a | Met | Estimate line, A3, B1. |
| C. Specific | an AI can run §9b–§9e without re-deriving the code path | Partly → Met | Filed runbook: `mvn install` (would overwrite the shared `~/.m2`), full cluster build, MediumTests tag, `jps`, RS-only restart. **Amended** (A1, A2, A5). |
| C. Specific | knob, values, workload, commands, observables, sampling, stop conditions exact | Partly → Met | 15 s JMX wait shorter than the 10 s servlet cache + 5 s wrapper period; `capt` (≈ 315 MB) would split at 256 MiB. **Amended** (A6, A7). |
| D. Runnable | harness and environment prerequisites exist or are listed | Met | JDK 8 `1.8.0_514`, Maven 3.6.3, `~/.m2` 2.6.7 artifacts and the built distribution on `pc99`. |
| D. Runnable | workload arithmetic reaches the limit (data, time, disk, memory) | Met | Unit ≤ 42.4 MB cached of 256 MiB in a 2.2 GB fork; cluster 365 MB of data, ≤ 364 MB cached of 792 MiB, 2 GiB RS heap; ≈ 25 min. |
| D. Runnable | load-bearing citations spot-checked against the pinned source | Met | `TinyLfuBlockCache.java:58-59,78-98,181-198,215-224,267-273,365`; `HFileBlock.java:633-639,719-727,2214-2218`; `HFileReaderImpl.java:1312-1330,1418-1468`; `BlockCacheUtil.java:276-292`; `BlockCacheFactory.java:143-152`; `HRegionServer.java:691-696`; `CacheStats.java:183-189,294-295`; `ScanWildcardColumnTracker.java:135-146`; `StoreScanner.java:711-733`; `TestTinyLfuBlockCache.java:39,165-189,261-294`. All as cited; the additions are in A3/A8. |

**Retained copies and noise counted before the freeze (A3, A8).** With only L1 the reader allocates the block on heap
(`HFileReaderImpl.java:1312-1327`), `unpack` returns the same block for `NONE` (`HFileBlock.java:633-639`),
`getBlockForCaching` wraps a duplicate of the same array as an exclusive block (`BlockCacheUtil.java:276-292`) and
`asReferencedHeapBlock` only retains it (`:215-224`): one `byte[]` per cached block, and `CachedBlock.getSize()` = the
line-187 operand = the Caffeine weight. Unit: the scanner's `prevBlocks` are released at `close()`; file B's 7 blocks are
cached in every arm; band ±10 MB (as filed) around the cache's accounted size, histogram exact; two warm-up arms. Cluster:
a get reads its own block and the next one (`StoreScanner.java:711-716`), so 599 offers per pass; ±40 MB (as filed) on
the histogram `Total`; 30 s settle and full restarts.

| # | Recommendation | Applied? (amendment date and commit, or "left for stage 3") | Why |
|---|---|---|---|
| R1 (A1, A5) | Node paths, `copy-source.sh` copy, no `mvn install`, no cluster build; SmallTests tag; surefire counts; explicit heaps; `hbase-daemon.sh` start/stop with pid waits; full restart per knob | Applied 2026-12-08, uncommitted (frozen sha256 above) | Shared `~/.m2`; ssh to localhost fails; 30 GiB shipped heap |
| R2 (A2, A3) | Warm-up arms, cache built before the baseline, TLAB-free histogram readings, retained-copy count | Applied 2026-12-08 | Lessons of orders 7, 14, 16, 26 |
| R3 (A4, A8) | Exact bands with stated resolution, verdict words, Invalid/Partial rows; 599 offers per pass from source | Applied 2026-12-08 | Last-batch lesson (count every copy/read from source); orders 3, 16, 26–30 |
| R4 (A6) | `DisabledRegionSplitPolicy`; wait for one HFile per table and `NONE` | Applied 2026-12-08 | `capt` ≈ 315 MB > 256 MiB first split size |
| R5 (A7) | 35 s JMX wait; policy/knob check by threads and `/conf`; instrument check on a throw-away table | Applied 2026-12-08 | JMX caching (orders 10–12) |
| R6 | B1 says lowering the key "stops those blocks from adding to … retained RegionServer heap"; a refused block is still allocated per read (the read-path copy, A3.4 of the file) — state the claim as retained cache heap | Left for stage 3 | Wording only; the bands test retained heap |
| R7 | The WARN at `:190-192` prints `DEFAULT_MAX_BLOCK_SIZE`, not the configured limit (already noted in the file) — an upstream bug candidate | Left for stage 3 / findings | Not needed for the verdict |

**Agreement criteria:** not filled (no run 2, §5.2).

## 2. Environment

| Field | Run 1 |
|---|---|
| Date | 2026-12-08. Session node `pc63` EST; node clock MST = EST − 2 h; HBase/surefire logs UTC = EST + 5 h. |
| Node (CloudLab name and type) | `pc99` (`node4.jason92-326665.misconfiguration-pg0.cloudlab.umass.edu`), 32 cores, 125 GiB RAM. Node lock `/mydata/s4/NODE-LOCK` held by the coordinator for o33 throughout (`jingsong-hbase-s4 o33 …`, checked by every script run). |
| OS and kernel (`uname -r`) | Ubuntu 22.04.2 LTS, `5.15.0-203-generic` |
| JDK (`java -version`) | OpenJDK `1.8.0_514` (`/usr/lib/jvm/java-8-openjdk-amd64`) for tests, daemons and `jcmd`/`jstat`; `hadoop` not on `PATH`, `HADOOP_HOME` unset |
| Maven (`mvn -v`) | 3.6.3, online; `-Dhadoop.profile=3.0` (HBase 2.6.7 against Hadoop 3.4.3) |
| Local source copy | `copy-source.sh pc99:$B/src` from the repository's `systems/hbase/source/` (`rel/2.6.7`) at commit `425a1a51f`; only the test class added (`git status`: one untracked path, `run1/unit/unit-run-precheck.log`) |
| Distribution | copy of `/mydata/jingsong-s4-hbase/hbase-2.6.7` (built 2026-12-07) at `$B/cluster/hbase`; `HBase 2.6.7`, 272 `lib/` entries (`run1/cluster/cluster-run-precheck.log`) |
| Case-file commit / harness commit | case file `289776589`; harness uncommitted at run time (md5 in `run1/FREEZE.txt`) |
| JVMs | Unit: one surefire fork, `-Xmx2200m -Xms1000m`, Parallel GC (`PS Scavenge;PS MarkSweep`), max heap 2,051,014,656 B (`O33-ENV`, `run1/unit/surefire-output-excerpt.txt`). Cluster: RegionServer `InitialHeapSize=MaxHeapSize=2147483648`, `UseConcMarkSweepGC` (`run1/cluster/run*/threads-vmflags.txt`); `Allocating BlockCache size=791.90 MB, blockSize=64 KB` (`run*/blockcache-log.txt`); master initialised in 11–12 s per start. |
| Storage for node data | `/mydata` (local LVM, 753 GB, 687 GB free); `hbase.rootdir=file://$B/cluster/data/root`, WAL `file://$B/cluster/data/wal`; data loaded once and kept across the five restarts |
| Full logs (path, outside the repo) | `pc99:/mydata/jingsong-s4-hbase/hbase.tinylfu.max.block.size-cacheBlock-maxBlockSize-run1/` (`unit/`: surefire reports and Maven logs; `cluster/out/run{C1,C2,C3,C4,C1b}/`: daemon logs, RS GC log, gzipped full histograms, thread dumps, `/conf` and `/jmx` raw output; `cluster/cluster-run-*.log`), trimmed after the run to 4.6 MB (§8). |

`$B` = `/mydata/jingsong-s4-hbase/hbase.tinylfu.max.block.size-cacheBlock-maxBlockSize-run1`.

## 3. Runbook defects

None during run 1: every step of B2a–B2e and B3a–B3e as amended (A1–A8) ran as written on the first attempt. B2e step 4
(the existing `TestTinyLfuBlockCache` as a sanity check) is not in `unit-run.sh`; it was run right after the unit run with
the same Maven command form and logged (`run1/unit/sanity-TestTinyLfuBlockCache.txt`: `Tests run: 5, Failures: 0`).

**A frozen-band defect found by the first cluster reading (not a runbook defect, not amended).** A8's failed-insert band
for C2/C4 has two clauses: Δfailed ∈ [598, 1,200] and Δfailed ∈ [Δ`blockCacheDataMissCount` − 5, Δ`blockCacheDataMissCount`].
The second clause assumed every data-block lookup counts as a data miss. C1's S1 reading (07:55:49 MST: `blockCacheMissCount`
+301 but `blockCacheDataMissCount` +1) showed it does not: the next-block read of `HFileScannerImpl.readNextDataBlock` passes
a null expected block type (`HFileReaderImpl.java:776-780`), the cache key then has no type, and `CacheStats.miss` returns
before `dataMissCount` (`CacheStats.java:183-189`). Since this was found from a reading, the band was left as frozen
(protocol: predictions are not tuned to data); C2 and C4 then missed that clause (§4). It is an owner call (§8).

## 4. Run 1

**Scope:** both tiers as amended. Unit: `u1Boundary()` and `u2RealBlocks()` (two warm-up arms, then K_default, K_reject,
K_admit, K_low). Cluster: load once, then C1, C2, C3, C4, C1b. **Command logs:** `run1/unit/unit-run-run.log`,
`run1/cluster/cluster-run-load.log`, `run1/cluster/cluster-run-run-{C1,C2,C3,C4,C1b}.log`.

### 4.1 Readings

**Unit tier** (`run1/unit/unit-O33.txt`, `unit-seq.txt`, `unit-warn.txt`; bands by `analyze.py`, `run1/unit/analyze-unit.txt`;
surefire `Tests run: 2, Failures: 0, Errors: 0, Skipped: 0`, `run1/unit/unit-counts.txt`). File A 41,961,651 B (40 cells),
file B 426,270 B (400 cells). H (every file-A block, `CachedBlock.getSize()`) = **1,049,232**; K_reject = 1,049,224,
K_admit = 1,049,232.

| Test or assertion | Result | Evidence (file) |
|---|---|---|
| U1, K = 524,288 / 1,048,576 / 2,097,152 | blockCount 40, failedInserts 20, currentSize 11,796,480 / 22,282,240 / 43,253,760 (= 20·K + 20·65,536 exactly), maxEntry = K, presentK 20, presentK8 0, presentSmall 20, evictions 0 | `unit-O33.txt`, `analyze-unit.txt` |
| Warm-up arms (discarded) | default: 40 file-A blocks, dHeap +42,882,008; low: 0, failed 80, dHeap +462,560 | `unit-O33.txt` |
| K_default (unset → 16 MiB) | file-A DATA 40 (aMin = aMax = 1,049,232, aSum 41,969,280 = 40·H), file-B 7 (423,904), currentSize 42,393,184 = Σ getSize, failed 0; **dHeap +42,432,232 B (40.47 MiB)**, band [32,393,184, 52,393,184] | `unit-O33.txt`, `analyze-unit.txt` |
| K_reject (1,049,224 = H − 8) | file-A 0, file-B 7, currentSize 423,904, **failed 80** (80 after file A); **dHeap +460,816 B (0.44 MiB)**, band [−9,576,096, 10,423,904]; 1 WARN `… fileA @ 9,440,082 is 1,049,232 which is larger than 16,777,216` | `unit-O33.txt`, `unit-seq.txt` |
| K_admit (1,049,232 = H) | as K_default: file-A 40, aMax 1,049,232 ≤ knob, failed 0, dHeap +42,422,584 B (40.46 MiB) | same |
| K_low (524,288) | as K_reject: file-A 0, failed 80, dHeap +459,912 B (0.44 MiB); 1 WARN (`… larger than 16,777,216`) | same |
| Controls / validity | cells 40,40 and 400,400 in every arm; otherBlocks 0 in every arm; evictions 0 | `unit-O33.txt` |
| Secondary | `allocScans` 89.6 MB admitting (file A read once, second scan from cache) vs 177.2 MB rejecting (read twice); `dBytesB` +42.38 / +0.42 MB | `unit-O33.txt` |
| Sanity: existing `TestTinyLfuBlockCache` | `Tests run: 5, Failures: 0, Errors: 0` | `sanity-TestTinyLfuBlockCache.txt` |

**Cluster tier** (per run `run1/cluster/run<X>/S{0..3}.json`, `S{0..3}-hist-excerpt.txt`, `R-read_bytes.txt`, `warn-lines.txt`,
`threads-vmflags.txt`, `conf-effective.txt`; bands by `analyze.py`, `run1/cluster/analyze-cluster.txt`). Load: `capt` one HFile
314,684,386 B, `dataIndexCount=300`, `entryCount=300`; `capt_small` one HFile 49,316,453 B, `dataIndexCount=750`,
`entryCount=3000`; both `BLOOM_FILTER_TYPE = ROW` (`run1/cluster/load/load-hfile-meta.txt`, `load-files.txt`); 4 regions.
Cluster block heap size H = **1,049,256** (WARN lines; 300·H + one 904 B bloom chunk = 314,777,704 exactly).

| Capacity value | Run | Observable (§9d) | Reading | Evidence (file) |
|---|---|---|---|---|
| all | C1–C1b | validity | `read_bytes` 314,572,800 / 314,572,800 / 49,152,000 every run; evictions 0; `regionCount` 4 at S0–S3; one `TinyLfuBlockCacheStatsExecutor`, no LRU/Adaptive/Bucket threads, `MaxHeapSize=2147483648`, CMS; `/conf`: `TinyLFU`, 0.4, knob absent / 1048576 / 1114112 / 524288 / absent from `hbase-site.xml`, no ioengine | `run*/R-read_bytes.txt`, `S*.json`, `threads-vmflags.txt`, `conf-effective.txt` |
| 16 MiB | C1 | `capt` S0→S1 | Δcount **301**, Δsize **314,777,704**, Δfailed S0→S2 **0** | `runC1/S0.json`, `S1.json`, `S2.json` |
| 16 MiB | C1 | heap `Total` S0→S2 | 30,897,192 → 340,911,008: **+310,013,816 B (295.65 MiB)**; `[B` +309,754,256 | `runC1/S0-hist-excerpt.txt`, `S2-hist-excerpt.txt` |
| 1 MiB | C2 | `capt` S0→S1 | Δcount **1** (bloom chunk), Δsize **904** | `runC2/S0.json`, `S1.json` |
| 1 MiB | C2 | failed S0→S1→S2 | 0 → 599 → **1,198** (traced value 1,198); `blockCacheDataMissCount` 4 → 304 → 604 (Δ **600**); `blockCacheMissCount` 6 → 606 → 1,205 (Δ 1,199) — **FAIL** of the clause [ΔdataMiss − 5, ΔdataMiss]; [598, 1,200] holds | `runC2/S*.json`, `analyze-cluster.txt` |
| 1 MiB | C2 | heap `Total` S0→S2 | 31,248,488 → 26,703,640: **−4,544,848 B (−4.33 MiB)** | `runC2/S*-hist-excerpt.txt` |
| 1 MiB + 64 KiB | C3 | `capt` S0→S1 / failed / heap | Δcount **301**, Δsize **314,777,704**, Δfailed **0**, heap **+310,143,072 B (295.78 MiB)** | `runC3/*` |
| 512 KiB | C4 | `capt` S0→S1 / failed / heap | Δcount **1**, Δsize **904**, Δfailed **1,198** (ΔdataMiss 600, Δmiss 1,199) — same clause **FAIL**; heap **−4,410,712 B (−4.21 MiB)** | `runC4/*` |
| 16 MiB | C1b | `capt` S0→S1 / failed / heap | Δcount **301**, Δsize **314,777,704**, Δfailed **0**, heap **+309,883,336 B (295.53 MiB)** | `runC1b/*` |
| all | C1–C1b | `capt_small` S2→S3 (control) | Δcount **751**, Δsize **49,557,984** in every run | `run*/S2.json`, `S3.json` |
| — | C1/C3/C1b vs C2/C4 | heap follows knob | admitting +295.5 to +295.8 MiB vs refusing −4.3 / −4.2 MiB | `analyze-cluster.txt` |
| recorded only | C2 / C4 | WARN lines | 23 each (= ⌊1,198/50⌋), every one `… is 1,049,256 which is larger than 16,777,216` (the knob was 1,048,576 / 524,288); 0 in C1, C3, C1b | `runC2/warn-lines.txt`, `runC4/warn-lines.txt` |
| recorded only | all | R2 hits | C1/C3/C1b +900 (every block read served from cache); C2/C4 +302 (bloom/index only) | `run*/S1.json`, `S2.json` |

### 4.2 Conclusion and logic

1. **Validity.** Unit: one surefire fork with the stated heap and GC [observed: `run1/unit/surefire-output-excerpt.txt` `O33-ENV`],
   0 failures [observed: `unit-counts.txt`], warm-up arms first [observed: `unit-O33.txt`], file A = 40 one-cell blocks with
   1,048,576 < H < 1,052,672 and the K_reject/K_admit knobs = H − 8 / H [observed: `analyze-unit.txt` VALID lines], no
   eviction (≤ 42.4 MB in 256 MiB) [observed: `unit-O33.txt`]. Cluster: TinyLFU with no L2, the intended knob each run, 2 GiB
   CMS RegionServer [observed: `threads-vmflags.txt`, `conf-effective.txt`]; one HFile per table with 300 / 750 data blocks
   [observed: `load/load-hfile-meta.txt`]; every read pass read every byte [observed: `R-read_bytes.txt`]; no eviction in a
   791.90 MB cache [observed: `S3.json`]; each run started from a full restart (S0 `blockCacheCount` 5–6, system/bloom blocks
   only) [observed: `run*/S0.json`]. Valid.
2. **Readings.** Two points. (a) In the cluster, a get reads two data blocks (its own via the index, the next via
   `readNextDataBlock`): C2/C4 refused 599 blocks per pass, exactly the source-traced count of A8 [observed: `runC2/S1.json`
   599, `S2.json` 1,198]; under C1 only one typed data miss occurred while 300 blocks were cached [observed: `runC1/S1.json`
   `blockCacheDataMissCount` 3 → 4, `blockCacheMissCount` 5 → 306] [inferred: next-block lookups carry no block type,
   `HFileReaderImpl.java:776-780`, `CacheStats.java:183-189`]. This makes the frozen clause Δfailed ≈ Δ`blockCacheDataMissCount`
   miss in C2 and C4 (1,198 vs 600). (b) C2/C4 heap S0→S1 fell 4.7 MB [observed: hist excerpts]: the first baseline of a fresh
   RS carries a few MB freed later (orders 7/26 lesson); inside the ±40 MB band.
3. **Matched row.** Unit: B2g row 1 "Every band above holds → **Confirmed — caps**" [observed: `analyze-unit.txt`, every
   CLAIM/VALID `PASS`, VERDICT row 1]: the boundary is strict (H cached, H − 8 refused), the key is read from the
   `Configuration` (K_low and K_reject refuse what the 16 MiB default admits), refused blocks add 0 accounted bytes and
   +0.44 MiB of live heap (file B's 0.42 MB) while admitted ones add exactly 40·H and +40.47 MiB, and every refused offer is
   one failed insert (80 = 2 scans × 40). Cluster: B3g row 7 "Direction holds (C2/C4 cache no `capt` block and fail inserts,
   C1/C3/C1b cache ≈ 300) but another claim band misses → **Partial**" [observed: `analyze-cluster.txt`: 48 bands PASS, the
   two FAIL lines are the C2/C4 failed-insert clause].
4. **Excluded rows.** Unit row 2 (Refuted: a refused-arm file-A block cached, or an entry > K) — file-A 0 in K_reject/K_low,
   U1 maxEntry = K, presentK8 0 [observed]. Row 3 (Refuted at resource level) — refusing dHeap +0.44 MiB [observed]. Row 4
   (boundary/setup off) — K_admit cached 40, U1 presentK 20 [observed]. Row 5 (Invalid) — every VALID band passed [observed].
   Row 6 (Partial) — no unit band missed [observed]. Cluster row 1 (Confirmed) — excluded by the two FAIL lines [observed:
   `analyze-cluster.txt`]. Row 2 (Refuted: C2/C4 retain `capt`) — Δsize 904 B, Δcount 1 [observed: `runC2/S1.json`,
   `runC4/S1.json`]. Row 3 (Refuted: heap retained elsewhere) — C2/C4 heap −4.3 / −4.2 MiB [observed]. Row 4 (no disallow) —
   Δfailed 1,198 [observed]. Row 5 (positive control failed) — C1/C3/C1b Δcount 301 [observed]. Row 6 (Invalid) — every VALID
   band passed [observed].
5. **Observed vs. inferred.** The conclusion depends on: (a) the failed inserts in C2/C4 come from line 187's branch —
   inferred from `failInsert()` being called only at `:189`, and confirmed by 23 WARN lines per run that only that branch logs
   [observed: `warn-lines.txt`]; (b) the heap delta in C1/C3/C1b is the cached blocks — inferred from its size (+295.6 MiB vs
   300 × 1,049,256 = 300.2 MiB accounted; the `[B` delta +309.75 MB vs 300 × ≈ 1,048,9xx B arrays) and from C2/C4's −4.3 MiB
   with the same reads [observed: hist excerpts]; (c) the missed clause is an instrument-semantics defect, not a cap failure —
   inferred from source (`HFileReaderImpl.java:776-780`, `CacheStats.java:183-189`) and from the readings: Δ`blockCacheMissCount`
   1,199 = Δfailed + 1 bloom-chunk miss [observed: `runC2/S0.json`, `S2.json`].
6. **Deviations and gaps.** None from the amended runbook except that the B2e step-4 sanity test was run outside
   `unit-run.sh` (logged). The transient heap of refused blocks during a read is not measured (the claim is about retained
   heap; the unit tier records the allocation, 177 MB vs 90 MB per arm). Gets are the only cluster read path tested, as filed.
7. **Core question.** Usage followed the constraint at both tiers: with the knob at or above the block's `heapSize()` every
   large block was kept (unit +40.47 MiB, cluster +295.6 MiB of live heap), with it below none was kept (+0.44 MiB, which is
   file B; −4.3 MiB), with the strict boundary at exactly H (parts 3, 4); every refused offer counted one failed insert and the
   branch logged its WARN (parts 1, 3, 5). `hbase.tinylfu.max.block.size` therefore caps the heap any one block holds in the
   TinyLFU L1 cache. The cluster tier shows the same, but a frozen side clause on the miss metric missed, so by the protocol
   it is Partial.

**Conclusion (one line):** unit B2g row 1 — confirmed (caps); cluster B3g row 7 — Partial (all size, count and heap bands
held; the failed-insert-vs-`blockCacheDataMissCount` clause missed in C2/C4).

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

| Part | Holds? (yes / no) | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | Re-read `run1/unit/surefire-output-excerpt.txt` (`O33-ENV maxHeap=2051014656 gc=PS Scavenge;PS MarkSweep;`), `unit-counts.txt`, `runC2/threads-vmflags.txt` (`TinyLfuBlockCacheStatsExecutor threads: 1`, `MaxHeapSize=2147483648 UseConcMarkSweepGC`), `runC2/conf-effective.txt` (knob 1048576 from `hbase-site.xml`), `runC1/blockcache-log.txt` (`791.90 MB`), `load/load-hfile-meta.txt` (300 / 750), `run*/S3.json` (evictions 0). Freeze epoch 1796741320 precedes the unit start 1796741323 and the load 1796741459 (`FREEZE.txt`, `unit-run-run.log`, `cluster-run-load.log`). |
| 2. Readings | yes | `runC1/S0.json`→`S1.json`: `blockCacheMissCount` 5 → 306, `blockCacheDataMissCount` 3 → 4; `runC2/S1.json`/`S2.json`: failed 599 / 1,198, dataMiss 304 / 604, miss 606 / 1,205; `runC2/S0-hist-excerpt.txt` 31,248,488 and `S1` 26,581,896. |
| 3. Matched row | yes | `analyze-unit.txt` ends `VERDICT unit: B2g row 1 Confirmed`; `unit-O33.txt` re-read arm by arm against A4's table. `analyze-cluster.txt`: FAIL only on `C2.dFailed_S0S2` and `C4.dFailed_S0S2`, both on the second clause (1,198 ∈ [598, 1,200]); row 7's direction conditions hold (C2/C4 Δcount 1, Δfailed 1,198; C1/C3/C1b Δcount 301). |
| 4. Excluded rows | yes | Each row checked against the same files; the analyzer applied exactly the frozen bands (selftest `run1/analyze-selftest.txt` shows it fails a refusing arm that caches one block and a C2 that caches `capt`). |
| 5. Observed vs. inferred | yes | (a) `TinyLfuBlockCache.java:187-193` is the only `failInsert()` call; 23 = ⌊1,198/50⌋ WARN lines in `runC2/warn-lines.txt`. (b) 300 × 1,049,256 = 314,776,800 B accounted vs +310.0 MB heap `Total` and +309.75 MB `[B`. (c) Source lines re-read: `HFileReaderImpl.java:776-780` passes `null` as expected block type; `CacheStats.java:187-189` returns before `dataMissCount`. |
| 6. Deviations and gaps | yes | `run1/unit/sanity-TestTinyLfuBlockCache.txt` (5 tests, 0 failures); nothing else deviated (`cluster-run-run-*.log` show each step once, rc 0). |
| 7. Core question — the steps from reading to answer follow the audited logic | yes | B1's three statements map to the claim bands: no block > knob kept (refusing arms / C2, C4), blocks ≤ knob kept (admitting arms / C1, C3, C1b; file B / `capt_small`), retained heap follows the knob (heap bands). The cluster's Partial follows the frozen row 7, not a judgement. |

### 5.2 Run 2?

**No** — 2026-12-08. The unit conclusion rests on exact observed counters and a strict 8-byte boundary pair; the cluster
Partial comes from a frozen clause whose miss is explained from source and from the same run's readings, and a run 2 with
the same frozen bands would miss it again. A redesign of that clause is a retry (§8), not a run 2.

## 6. Run 2 — fresh AI session (optional)

Not done (§5.2).

## 8. Verdict — AI

Jingsong may overrule any verdict at any time; record an override here with its date and reason.

**Stage-3 estimate:** positive. **Outcome class:** **weak true positive** (positive, caps from the unit tier alone) — the
unit tier is Confirmed — caps; the cluster tier is Partial, which does not settle (tier rule 2026-12-07).

**Claim tested:** with `hfile.block.cache.policy=TinyLFU`, a block whose `heapSize()` is greater than
`hbase.tinylfu.max.block.size` is never retained in the L1 cache and a block at or below it is retained; lowering the key
below the heap size of a table's data blocks stops those blocks from adding to the cache's size, block count and retained
RegionServer heap; each refused offer adds one failed insertion; raising the key above that size restores the caching (B1).
"Confirmed" below always means this claim held.

| Tier | Verdict (§9a row; for an autonomous file, the B2g / B3g row) | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | **Confirmed — caps** (B2g row 1: H = 1,049,232 cached at H and the 16 MiB default — 40/40, 40·H exactly, +40.47 MiB; refused at H − 8 and 524,288 — 0/40, 80 failed inserts, +0.44 MiB; U1 exact at three K) | caps | run 1 + self-check | 2026-12-08 |
| Cluster | **Partial** (B3g row 7: C1/C3/C1b cached 301 blocks, 314,777,704 B, +295.5–295.8 MiB live heap; C2/C4 cached 1 bloom chunk, 904 B, −4.3/−4.2 MiB, 1,198 failed inserts, 23 WARN; the frozen clause Δfailed ∈ [Δ`blockCacheDataMissCount` − 5, Δ`blockCacheDataMissCount`] missed: 1,198 vs 600) | caps (direction; does not settle) | run 1 + self-check | 2026-12-08 |

**Positive control:** not required (positive-estimate file); the admitting arms/runs and the small-block controls moved usage as predicted.

**Owner call.** The C2/C4 miss is in a clause that tied failed inserts to `blockCacheDataMissCount`. That metric counts only
lookups whose cache key carries a block type; a get's second, next-block lookup (`HFileReaderImpl.java:776-780`) has none,
so it counts in `blockCacheMissCount` only (`CacheStats.java:183-189`). Readings: Δfailed S0→S2 = **1,198** (C2 and C4; the
source-traced 599 per pass), Δ`blockCacheDataMissCount` = **600**, Δ`blockCacheMissCount` = **1,199** (= 1,198 + one bloom-chunk
miss). If the owner rules the clause a band defect, every other cluster band held and the cluster tier reads as B3g row 1
(Confirmed — caps), giving a **true positive**.

**Feedback filed:** the case file's section D, in `case-amended.md` (filed by the coordinator with A1–A8); no other section amended.

**Retry:** yes (playbook §1 entry rule: weak class, and the cluster verdict hinged on a frozen band set on the wrong
instrument). Attempt 2 keeps the design and ties the refusal count to Δ`blockCacheMissCount` minus bloom/meta misses (or to
599 offers per pass directly).

**Findings beyond the verdict** (upstream / doc candidates; check JIRA first):
- The WARN at `TinyLfuBlockCache.java:190-192` prints `DEFAULT_MAX_BLOCK_SIZE` instead of the configured limit: every line
  read `… larger than 16,777,216` with the knob at 1,049,224, 524,288 or 1,048,576 (`run1/unit/unit-warn.txt`,
  `run1/cluster/runC2/warn-lines.txt`). (The case file already predicted this from source.)
- `hbase.tinylfu.max.block.size` is not in `hbase-default.xml` (as the case notes).
- A single-row Get on a table with one cell per block reads two data blocks: its own and the next one
  (`StoreScanner.java:711-716`), so with the knob below the block size every get re-reads two ≈ 1 MiB blocks from disk (599
  refused reads per 300 gets) and the RegionServer logs a WARN every 50 refusals. The next-block lookup has no block type, so
  it is invisible in `blockCacheDataMissCount` (C1: 300 blocks cached on one typed data miss).

**Left on the node:** `pc99:/mydata/jingsong-s4-hbase/hbase.tinylfu.max.block.size-cacheBlock-maxBlockSize-run1/` trimmed to 4.6 MB
(logs, conf, harness, readings; source copy, distribution copy, data, ZooKeeper, tmp and target dirs removed). No java process
and no listener on 2181/16000–16030/22181/26000–26030 after the run (checked after the trim, 2026-12-08 ≈ 08:15 MST). Node
lock left to the coordinator.

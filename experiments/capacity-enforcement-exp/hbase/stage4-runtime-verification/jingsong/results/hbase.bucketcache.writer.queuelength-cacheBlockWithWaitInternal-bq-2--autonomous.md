# hbase.bucketcache.writer.queuelength-cacheBlockWithWaitInternal-bq-2--autonomous — stage-4 results  <!-- file: results/hbase.bucketcache.writer.queuelength-cacheBlockWithWaitInternal-bq-2--autonomous.md -->

> **Case:** [`hbase.bucketcache.writer.queuelength-cacheBlockWithWaitInternal-bq-2--autonomous`](../../../stage3-ai-deep-read/jingsong/cases/hbase.bucketcache.writer.queuelength-cacheBlockWithWaitInternal-bq-2--autonomous.md)
>
> **Status:** verdict filed (2026-12-08): audited and frozen 11:18:11 EST (A1–A6); unit tier 09:18:16–09:19:33 MST; cluster
> tier 09:19:33–09:43:59 MST (load, then arms Q16, Q64, Q1024, Q4096 stalled and CTL4096); self-checked; no run 2. Clocks:
> session node `pc63` EST; node `pc75` MST = EST − 2 h; HBase, surefire and Maven logs UTC = EST + 5 h; readings carry Unix
> epoch seconds (freeze epoch 1796746691 < unit start 1796746696 (surefire build id 16:18:18 UTC) < cluster start 1796746773).
>
> **Outcome class:** **true positive**. The estimate was `positive` and both tiers are Confirmed — caps: with the writers not
> draining, exactly T·Q blocks were staged at every (T, Q) in the unit tier (3 / 48 / 192 / 768 at T = 3, Q = 1 / 16 / 64 / 256;
> 64 at T = 1, Q = 64), every further offer was rejected, retained heap 64.9–66.4 KB per staged block (arms with ≥ 48 staged); and in the cluster the live
> `RAMQueueEntry` count was 51 / 195 / 3,075 / 12,291 at Q = 16 / 64 / 1024 / 4096 (= T·Q + the 3 writers' held batches,
> ≤ T·(2Q + 1)), with 0.81–1.59 M failed insertions per read and a heap rise of 9.1 / 19.0 / 211 / 827 MB that the drain released.
>
> **Agent:** autonomous (the suffix of the case-file stem). In this file, "§9a" means each tier's predictions and conclusions
> table: B2f and B2g for the unit tier, B3f and B3g for the cluster tier, as amended by A3 (unit) and A6 (cluster). "§9b–§9e"
> means B2a–B2e or B3a–B3e, and the case file's feedback section is its section D, not §10. One results file per case file.
> The stage-4 amendments are A1–A6; the case file's own constraint-trace subsections are called "section A1"–"section A5" here.

**Layout.** HBase, Jingsong's share. This file is in `hbase/stage4-runtime-verification/jingsong/results/`, and the case file
is in `hbase/stage3-ai-deep-read/jingsong/cases/`. Other locations:
- Harness: [`../harness/hbase.bucketcache.writer.queuelength-cacheBlockWithWaitInternal-bq-2--autonomous/`](../harness/hbase.bucketcache.writer.queuelength-cacheBlockWithWaitInternal-bq-2--autonomous/).
- Raw excerpts: `hbase.bucketcache.writer.queuelength-cacheBlockWithWaitInternal-bq-2--autonomous/run1/` (`unit/`, `cluster/`,
  `FREEZE.txt`, `case-amended.FROZEN.md`, `known-answer-results.txt`, `copy-source.log`).
- Protocol: [`../../../../stage4-runtime-verification/README.md`](../../../../stage4-runtime-verification/README.md#the-run-protocol).
- Node: [`../environment.md`](../environment.md).
- The sibling file on the same key (order 37, the timed offer at `:617`) was not used for this file's conclusion (each file is
  its own run); only its writer-stall helper and the structure of its scripts were reused as instruments (A4).

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | Autonomous file as filed in the repository at HEAD `83b1e202d` (last changed in `289776589`); sha256 as filed `960835e3697f9f451d54fab78c00b0bf52f84b3607521128279f4c6514a41e11` (= the `_INDEX.md` entry). After the audit's amendments A1–A6 the whole-file sha256 is **`e2e30a56d4a30d145c8b6007d75fcfd75fa4883c65df6d5a1a9d947d6ab3cff4`**, frozen **2026-12-08 11:18:11 EST** (epoch 1796746691) before any reading (`run1/case-amended.FROZEN.md`, `run1/FREEZE.txt`); this is the hash for `_INDEX.md`. Before the freeze only these ran: `copy-source.sh` (`run1/copy-source.log`), the `hbase-server` test-compile of the probe (BUILD SUCCESS, `run1/unit/unit-run-precheck.log`), `cluster-run.sh precheck` (distribution copy, Hold jar, Byteman jar, rule, conf; `run1/cluster/cluster-run-precheck.log`), `cluster-run.sh instcheck` (empty instance at Q = 64, file engine, one-row table `T0`: rule active, flag → `HOLD begin`, histogram `RAMQueueEntry` 0 → 1, flag removed → `HOLD end`, `l2CacheSize` 0 → 5,120; `run1/cluster/cluster-run-instcheck.log`, `run1/cluster/out/instcheck/`), and `analyze.py` on synthetic known-answer inputs (`run1/known-answer-results.txt`: pass → Confirmed, refute → Refuted, heap-band miss → Partial, invalid → Invalid, limit not reached → Not confirmed, flat heap → Refuted; ALL OK). `harness/amend.py` applied to the as-filed copy reproduces the frozen file byte for byte. Section D was added after the verdict, so the final file's hash differs (§8). |
| **Harness** | [`../harness/hbase.bucketcache.writer.queuelength-cacheBlockWithWaitInternal-bq-2--autonomous/`](../harness/hbase.bucketcache.writer.queuelength-cacheBlockWithWaitInternal-bq-2--autonomous/): `TestWriterQueueCap.java` (the filed B2 class as one ordered `@Test` with a discarded warm-up arm, per-key admission prediction and in-JVM `jcmd GC.class_histogram` readings; package `org.apache.hadoop.hbase.io.hfile.bucket`, module `hbase-server`), `unit-run.sh`, `Hold.java` + `stall.btm.in` (flag-controlled writer hold at `doDrain` entry, from order 37, renamed), `cluster-run.sh` (precheck / instcheck / load / arms), `jmxread.py` (JMX reading and 1-s sampler), `analyze.py` (the frozen bands of A3/A6), `known-answer.py`, `amend.py` (writes A1–A6 into the case copy), `fetch.sh` (copies small readings off the node; written after the freeze, no instrument). Uncommitted at run time (md5 on both machines in `run1/FREEZE.txt`); the coordinator files it. |
| **Tiers and values** | Unit (B2): surefire fork `-enableassertions -Xmx2200m -Xms1000m` (Parallel GC, the module default as filed); `NoWriterBucketCache` = `BucketCache("offheap", 64 MiB, 64 KiB, null, T, Q, null, 60000, conf)` with `startWriterThreads()` overridden; discarded warm-up (3, 64), then U1 at (T, Q) = (3, 1), (3, 16), (3, 64) default, (3, 256), (1, 64), each filled until every queue is full plus 1,000; U2 (1, 64) batch in flight. Cluster (B3): pseudo-distributed HBase 2.6.7, RegionServer `-Xms4g -Xmx4g` G1 + Byteman 4.0.20 agent; `hbase.bucketcache.ioengine=file:` (4096 MB, run folder), writer threads 3, `hbase.server.allocator.pool.enabled=false`, `hfile.block.cache.size=0.2`; table `TestTable` (PE `--rows=500000 --presplit=6 --valueSize=1000 sequentialWrite 4`: 2,000,000 rows, 6 HFiles, 2,112,740,024 B); arms Q = 16, 64 (default), 1024, 4096 stalled and CTL4096 without stall; read `pe --rows=100000 randomRead 16` (1.6 M Gets). |
| **Audit bottom line** | **Ready after amendments**, 2026-12-08 |

### 1.1 Design audit

| Group | Check | Rating (Met / Partly / Not met) | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes | Met | Section A2 / B1: a count of staged blocks (`RAMQueueEntry` in `ramCache` + writer queues) with a derivable byte size (one block buffer each), heap with the pool disabled; the scope note says it is a count cap. |
| A. Core question | knob varied, ≥ 3 values incl. default — or another approach, with the reason | Met | B2b Q ∈ {1, 16, 64, 256} (+ T = 1); B3b Q ∈ {16, 64, 1024, 4096}; default 64 in both. |
| A. Core question | real resource measured, not only the counter (gap named) | Partly → Met | Unit filed `MemoryMXBean…getUsed()` after `System.gc()` (TLAB-granular, orders 16/26). **Amended** A2 (in-JVM `GC.class_histogram`: Total, `[B`, live `RAMQueueEntry`). Cluster filed a histogram (good) plus `GC.heap_info`/`jstat` (not banded, A5). |
| A. Core question | usage driven to the limit and past it | Met | Unit: fill until every queue is full, then 1,000 more; cluster: ≈ 25,000 distinct blocks read against at most T·(2Q + 1) = 24,579 staged, with ≥ 0.8 M re-offers. |
| B. Logic | each step says what it establishes | Met | B2g/B3g rows, B2h/B3h controls (T = 1 vs 3, `heapSize()` cross-check, after-drain, resume, no-suspend). |
| B. Logic | prediction stated in numbers or a clear relation | Partly → Met | Unit counts exact, but heap "≈ 0.2 MiB (below GC noise)", "≈ 48 MiB (±5)"; cluster count "= 3Q" (wrong once a writer holds a batch, A4) and heap "≈ … (within noise)". **Amended** A3 (exact counts, per-block heap band with allowance), A6 (C1–C6). |
| B. Logic | every plausible outcome has a conclusions row with its evidence | Partly → Met | No "counter capped but heap grows" row in either table, no Partial row, no verdict mapping. **Amended** A3, A6. |
| B. Logic | confirmation needs ceiling-follows-knob and direct disallow evidence | Met | Staged count follows Q; `failedInserts` / `blockCacheFailedInsertionCount` count the `!successfulAddition` branch (`BucketCache.java:625-628`). |
| B. Logic | alternative explanations and their controls | Met | Unit: no references kept by the test, T = 1 vs 3, after-drain; cluster: resume, no-stall control, same table and heap per arm. A2 adds the warm-up arm and fixes U2's own retention of the drained batch. |
| C. Specific | a human can follow it from the intro and §9a | Met | Estimate line, scope note, section A3 mechanism, B1. |
| C. Specific | an AI can run §9b–§9e without re-deriving the code path | Partly → Met | `mvn … install` / full build (overwrites the shared `~/.m2`), `start-hbase.sh` / `jps` (ssh to localhost fails), `HBASE_OPTS` unset (CMS + G1 conflict on JDK 8), unordered JUnit 5 methods. **Amended** A1, A2, A4. |
| C. Specific | knob, values, workload, commands, observables, sampling, stop conditions exact | Partly → Met | The jdb suspension would hang the RegionServer's handlers (A4, below); region split / compactions not pinned; JMX cached 10 s; no warm-up before baselines. **Amended** A4, A5. |
| D. Runnable | harness and environment prerequisites exist or are listed | Met | JDK 8, Maven 3.6.3, `~/.m2` 2.6.7, the node's built distribution with `hbase-mapreduce-2.6.7-tests.jar`, Byteman 4.0.20 in `~/.m2` (`run1/cluster/cluster-run-precheck.log`). |
| D. Runnable | workload arithmetic reaches the limit (data, time, disk, memory) | Met | 2.2 GB of HFiles on 691 GB free; reads over rows [0, 1.6 M) ≈ 27,000 distinct blocks ≈ 9,000 per queue > 4,097; RS 4 GiB heap vs the largest bound 24,579 × 67 KB = 1.65 GB; 125 GiB RAM. |
| D. Runnable | load-bearing citations spot-checked against the pinned source | Met | `BlockCacheFactory.java:53-66, 211-259`; `BucketCache.java:296-297, 314-392, 452-469, 533-632, 1335-1361, 1441-1556, 1565-1573, 1933-1943, 2113-2135, 2360-2420, 2631-2645`; `CombinedBlockCache.java:66-79`; `HFileReaderImpl.java:1312-1330, 1405-1465`; `BlockCacheUtil.java:266-293`; `HFileBlock.java:246, 719-727`; `FileIOEngine.java:205-220`; `CacheTestUtils.java:282-345`; `pom.xml:728-743`; PE `calculateRowsAndSize` and option handlers. All as cited. |

**The jdb defect (A4), found from source before any reading.** B3e suspends the three writers with jdb while they are parked
in `ArrayBlockingQueue.take` (`notEmpty.await()`). The first `offer` to a queue signals `notEmpty` (`enqueue` signals on every
insert), which moves the suspended writer onto that queue's `ReentrantLock` wait queue; it is unparked but cannot run, and any
RPC handler that later misses the non-fair CAS on that lock (`offer` takes the lock even when the queue is full) parks behind
it and is never woken until the writer runs. With 16 readers making ~10^6 offers on 3 locks the RegionServer would lose its
handlers one by one. A4 replaces the suspension with the flag-controlled hold at `doDrain` entry used by order 37 (consumer
side only, outside any lock); its consequence for the prediction — staged = T·Q + held batches, not exactly 3Q — went into A6
before the freeze.

**Retained copies and noise counted before the freeze (A3, A6).** Unit: a staged block is the offered `HFileBlock` itself
(`RAMQueueEntry` holds it; `RAMCache.putIfAbsent` only retains), one `byte[65536]` (65,552 B) plus ≈ 0.4–0.8 KB of objects;
queue arrays preallocated before H0; rejected blocks are garbage; U2's drained blocks leave the heap only if the test drops its
batch list (A2 e). Band 65,552–67,000 B per staged block, allowance −1 MiB / +2 MiB. Cluster: with the pool disabled the read
buffer is one heap array (on-disk block + checksums + next header); `unpack` (no compression) and `getBlockForCaching`
(`shared = false`) wrap the same array, so one array per staged block (≈ 65.6–66.9 KB) plus ≈ 0.4–0.8 KB of objects; no
`backingMap` entry while held; band 65,000–68,000 B per staged block, allowance −24 MiB / +40 MiB (L1 index/bloom loads after the
warm-up, RPC/metrics objects, JVM drift).

| # | Recommendation | Applied? (amendment date and commit, or "left for stage 3") | Why |
|---|---|---|---|
| R1 (A1) | Unit: `copy-source.sh` copy on the node, no `mvn install`, online `mvn -B -pl hbase-server test -Dtest=…`, surefire counts as the outcome | Applied 2026-12-08, uncommitted (frozen sha256 above) | The filed install overwrites the shared `~/.m2`; Maven's exit code is not the test outcome |
| R2 (A2) | One ordered `@Test` with a discarded warm-up arm; no assertions (analyzer applies bands); TLAB-free histogram readings; per-key admission prediction; U2 clears its batch list before the after-drain reading | Applied 2026-12-08 | JUnit 5 method order; lessons of orders 2/7/16/26; the filed U2 kept the drained blocks alive itself |
| R3 (A3) | Exact unit bands U1a–U1e, U2a–U2d, validity U-V, Partial and "counter capped, heap grows" rows, recorded-only items | Applied 2026-12-08 | Group B; band only what the claim needs (orders 26–30) |
| R4 (A4) | Run-folder paths, distribution copy, `hbase-daemon.sh` with pid waits, `HBASE_OPTS=-XX:+UseG1GC`, `HBASE_HEAPSIZE=1G`, `DisabledRegionSplitPolicy`, compactions off in the arms; jdb suspension replaced by the Byteman flag hold | Applied 2026-12-08 | ssh to localhost fails; CMS + G1 conflict; same HFiles per arm; the jdb hang |
| R5 (A5) | Load to six HFiles; per arm full restart, discarded warm-up read, 20-s waits for the JMX cache, histograms every 30 s (filed) and twice at the end, 60-s drain, 1-s JMX sampler | Applied 2026-12-08 | JMX cache (orders 10–12); fresh-JVM baseline (orders 2/7) |
| R6 (A6) | Cluster bands C1–C6 (count in [T·Q + T, T·(2Q + 1)], disallow, per-block heap, drain, control), rows | Applied 2026-12-08 | "= 3Q" no longer holds with a held batch; "≈ … (within noise)" is not a band |
| R7 | B2a/B3a build commands, the "≈" values of B2f/B3f, the jdb design itself, and the key's missing `hbase-default.xml` entry (section A1) | Left for stage 3 (recorded in A1–A6 and section D) | Wording of the stage-3 design; the run uses A1–A6 |

**Agreement criteria:** not filled (no run 2, §5.2).

## 2. Environment

| Field | Run 1 |
|---|---|
| Date | 2026-12-08. Session node `pc63` EST; node clock MST = EST − 2 h; HBase, surefire and Maven logs UTC; RS GC log MST. |
| Node (CloudLab name and type) | `pc75` (`node3.jason92-326665.misconfiguration-pg0.cloudlab.umass.edu`), 40 cores, 125 GiB RAM, `/mydata` on a rotational disk (PERC H710P, LVM). Node lock `/mydata/s4/NODE-LOCK` held by the coordinator for o38 throughout (`jingsong-hbase-s4 o38 …`, checked by every script run; not touched). |
| OS and kernel (`uname -r`) | Ubuntu 22.04.2 LTS, `5.15.0-203-generic` |
| JDK (`java -version`) | OpenJDK `1.8.0_514` (`/usr/lib/jvm/java-8-openjdk-amd64`) for the test, daemons and PE clients; `hadoop` not on `PATH`, `HADOOP_HOME` unset |
| Maven (`mvn -v`) | 3.6.3, online; `-Dhadoop.profile=3.0` |
| Local source copy | `copy-source.sh pc75:$R/src` from the repository's `systems/hbase/source/` (`rel/2.6.7`) at repository commit `83b1e202d` (`run1/copy-source.log`); only the probe class added (`git status` in `run1/unit/unit-run-precheck.log`) |
| Distribution | copy of `/mydata/jingsong-s4-hbase/hbase-2.6.7` (built 2026-12-07) at `$R/cluster/hbase`; Byteman `byteman-4.0.20.jar` from `~/.m2`, `o38-hold.jar` built from `Hold.java` with the JDK 8 `javac` |
| Case-file commit / harness commit | case file as at `83b1e202d`; harness uncommitted at run time (md5 in `run1/FREEZE.txt`) |
| JVMs | Unit: surefire fork `-enableassertions -Xmx2200m -Xms1000m`, Parallel GC (`PS_Scavenge;PS_MarkSweep`), max heap 2,051,014,656 (`O38-ENV`). Cluster: RegionServer `-Xmx1G -XX:+UseG1GC -Xms4g -Xmx4g -XX:+UseG1GC -javaagent:…byteman.jar=script:…stall.btm` + GC log (the later `-Xmx4g` wins: JMX heap max 4,294,967,296 in every reading; `out/<arm>/rs-cmdline.txt`); master, ZooKeeper and PE clients `-Xmx1G` G1 |
| Storage for node data | `/mydata` (local LVM, 753 GB, 691 GB free); `hbase.rootdir=file://$R/cluster/data/root`, WAL `file://$R/cluster/data/wal`, bucket-cache file `$R/cluster/data/bc/bucketcache.data` (new per arm) |
| Full logs (path, outside the repo) | `pc75:$R/` with `$R` = `/mydata/jingsong-s4-hbase/hbase.bucketcache.writer.queuelength-cacheBlockWithWaitInternal-bq-2-run1`: `unit/` (surefire summaries, Maven logs, `O38-` lines), `cluster/out/<instcheck\|load\|Q16\|Q64\|Q1024\|Q4096\|CTL4096>/` (daemon logs and `.out` files with the `O38 HOLD` lines, RS GC log, samples, readings, class histograms (gzipped), PE outputs), `cluster/cluster-run-*.log`, `*.console`; trimmed after the run to 5.9 MB (§8). The 10.9-MB surefire `-output.txt` (BucketCache DEBUG lines) and the XML reports were deleted in the trim; their counts are in `run1/unit/output-excerpt.txt`. |

## 3. Runbook defects

None during the run. Every step of A1–A6 ran as written; no amendment after the freeze. (The jdb defect was found and fixed in
the audit, before the freeze: A4.)

## 4. Run 1

**Scope:** both tiers as amended. Unit: one surefire run of the probe (warm-up, U1 at five (T, Q), U2), then upstream
`TestBucketWriterThread`. Cluster: load (six HFiles), then arms Q16, Q64, Q1024, Q4096 (stalled) and CTL4096 (no stall), each
a full restart with a discarded warm-up read, a baseline, the 1.6 M-Get read with a histogram after 30 s, two end histograms and
(stalled arms) a drain reading. **Command logs:** `run1/unit/unit-run-run.log`, `run1/cluster/cluster-run-load.log`,
`run1/cluster/cluster-run-arms.log`.

### 4.1 Readings

**Unit tier** (`run1/unit/lines-TestWriterQueueCap.txt`; bands by `analyze.py`, `run1/unit/analyze-unit.txt`: 38 checks, 0 failed;
surefire `Tests run: 1, Failures: 0, Errors: 0, Skipped: 0` (24.3 s),
`run1/unit/org.apache.hadoop.hbase.io.hfile.bucket.TestWriterQueueCap.txt`; upstream `TestBucketWriterThread` 4/0/0/0).

| Test or assertion | Result | Evidence (file) |
|---|---|---|
| U1 (3, 1) | offers per queue [314, 340, 349]; queues [1, 1, 1]; queued = staged = blockCount = 3; failed 1,000 = attempts 1,003 − 3; heapSize 197,352 = predicted; live `RAMQueueEntry` 0 → 3; Total +185,336 (band [−851,920, 2,298,152]) | `O38-U1 arm=T3Q1` |
| U1 (3, 16) | [355, 365, 331] → [16 ×3]; staged 48; failed 1,003 = 1,051 − 48; heapSize 3,157,632 = predicted; live 0 → 48; Total +3,185,264 (66,360 B per staged block; band [2,097,920, 5,313,152]) | `O38-U1 arm=T3Q16` |
| U1 (3, 64), default | [388, 410, 400] → [64 ×3]; staged 192; failed 1,006 = 1,198 − 192; heapSize 12,630,528 = predicted; live 0 → 192; Total +12,684,472 (66,065 B; band [11,537,408, 14,961,152]) | `O38-U1 arm=T3Q64` |
| U1 (3, 256) | [626, 591, 590] → [256 ×3]; staged 768; failed 1,039 = 1,807 − 768; heapSize 50,522,112 = predicted; live 0 → 768; Total +50,762,024 (66,096 B; band [49,295,360, 53,553,152]); `[B` +50,343,936 | `O38-U1 arm=T3Q256` |
| U1 (1, 64) | [1064] → [64]; staged 64; failed 1,000 = 1,064 − 64; heapSize 4,210,176 = predicted; live 0 → 64; Total +4,151,808 (64,872 B; band [3,146,752, 6,385,152]) | `O38-U1 arm=T1Q64` |
| Warm-up arm (discarded, (3, 64)) | staged 192, failed 1,016, Total +13,796,896 (1.11 MB above the banded (3, 64) arm: first-use state) | `O38-U1 arm=warmup` |
| U2 (1, 64), batch in flight | staged after fill 64; batch 64; `ramCache` after the take 64, queue 0; after the refill `ramCache` 128 = 2Q (≤ 129), queue 64; after `doDrain` `ramCache` 64, queue 64, `backingMap` 64; live `RAMQueueEntry` +128 → +64; Total +8,548,896 at the peak (band [7,342,080, 10,673,152]), +4,388,632 after the drain (band [3,146,752, 6,385,152]); `heapSize()` 8,420,352 → 4,210,176 | `O38-U2` |
| Disallow branch, log | DEBUG `Failed to insert block … into the cache writers queue` (`BucketCache.java:626`) printed 8,064 times = 1,016 + 1,000 + 1,003 + 1,006 + 1,039 + 1,000 + 2,000, the sum of every arm's `failedInserts` | `run1/unit/output-excerpt.txt` |

**Cluster tier** (readings `run1/cluster/out/<arm>/reading-{start,B0,S_end,S_end2,S_drain}.txt`, `heap.txt`,
`hist-*/histogram-excerpt.txt`, `samples.txt`, `marks.txt`, `rs-cmdline.txt`, `rs-bucketcache-lines.txt`, `rs-conf-knob.txt`,
`rs-hold-lines.txt`, `rs-total-counts.txt`, `store-files.txt`, `pe-*.out`; bands by `analyze.py`, `run1/cluster/analyze-cluster.txt`:
26 checks, 0 failed; `run1/cluster/samples-summary.txt`. Load: `TestTable` 6 HFiles, 2,112,740,024 B, 333,333–333,335 entries
each, two-level index, unchanged before and after every arm (`out/load/trailers.txt`, `out/<arm>/store-files.txt`). In every arm:
`ioengine=file:…, writerThreadNum=3, writerQLen=<Q>`, the knob in `/conf`, heap max 4 GiB, 8 regions, `l2CacheEvictionCount` 0
in every 1-s sample, ERROR lines 0, PE read exit 0 with 16 × "Finished class … for 100000 rows" (`readRequestCount` +1,600,082);
each read took 63.2–63.8 s.)

| Capacity value | Run | Observable (§9d) | Reading | Evidence (file) |
|---|---|---|---|---|
| 16 | stalled | staged (`RAMQueueEntry` live) | H0 0 → mid1 51 → Hend1 51, Hend2 51 (band [51, 99]); Hdrain 0 | `Q16/heap.txt` |
| 16 | stalled | held batches | 3 `HOLD begin entries=1` (writers 0, 1, 2) 3.8 s after the flag; `HOLD end` 90.8 s later, 0.03 s after the flag was removed; 51 = T·Q + 3 | `Q16/rs-hold-lines.txt`, `marks.txt` |
| 16 | stalled | admission / disallow (JMX) | `l2CacheCount` 36 → 87 (+51); `blockCacheFailedInsertionCount` 0 → 1,594,652; `l2CacheMissCount` +3,189,406; `l2CacheSize` 2,154,496 unchanged while held, +3,394,560 after the drain | `Q16/reading-B0.txt`, `reading-S_end.txt`, `reading-S_drain.txt` |
| 16 | stalled | heap (histogram Total) | H0 28,389,528 → Hend1 37,525,744 (+9,136,216; band [−21,850,824, 45,411,040]); `[B` +6,673,400; Hdrain − H0 5,755,976 | `Q16/heap.txt` |
| 64 | stalled | staged / held | mid1 195; Hend 195 / 195 (band [195, 387]); held batches 1, 1, 1; Hdrain 0 | `Q64/heap.txt`, `rs-hold-lines.txt` |
| 64 | stalled | admission / disallow | `l2CacheCount` +195; failed +1,585,580; misses +3,171,550; `l2CacheSize` unchanged while held, +12,979,200 after the drain | `Q64/reading-*.txt` |
| 64 | stalled | heap | +18,961,768 (band [−12,490,824, 55,203,040]); `[B` +16,254,248; Hdrain − H0 6,027,152 | `Q64/heap.txt` |
| 1024 | stalled | staged / held | mid1 3,075; Hend 3,075 / 3,075 (band [3,075, 6,147]); held 1, 1, 1; Hdrain 0 | `Q1024/heap.txt`, `rs-hold-lines.txt` |
| 1024 | stalled | admission / disallow | `l2CacheCount` +3,075; failed +1,401,983; misses +2,810,116; `l2CacheSize` unchanged while held, +204,672,000 after the drain | `Q1024/reading-*.txt` |
| 1024 | stalled | heap | +211,432,784 (68,759 B per staged block; band [174,709,176, 251,043,040]); `[B` +207,691,504; Hdrain − H0 7,437,736 | `Q1024/heap.txt` |
| 4096 | stalled | staged / held | mid1 12,291; Hend 12,291 / 12,291 (band [12,291, 24,579]); held 1, 1, 1; Hdrain 0 | `Q4096/heap.txt`, `rs-hold-lines.txt` |
| 4096 | stalled | admission / disallow | `l2CacheCount` +12,291; failed +814,469; misses +1,653,521; `l2CacheSize` unchanged while held, +818,088,960 after the drain | `Q4096/reading-*.txt` |
| 4096 | stalled | heap | +827,316,464 (67,311 B per staged block; band [773,749,176, 877,731,040]); `[B` +820,330,368 (66,742 B per staged block); Hdrain − H0 11,970,512 | `Q4096/heap.txt`, `hist-Hend1/histogram-excerpt.txt` |
| 4096 | control, no stall | staged | mid1 0, Hend 0 / 0 (limits 24,579 and 3); no `HOLD begin` | `CTL4096/heap.txt`, `rs-hold-lines.txt` |
| 4096 | control | recorded (C7) | failed +0; `l2CacheCount` +25,365 (every distinct block admitted and written); misses +50,735; `l2CacheSize` 2,191,360 → 1,690,485,760; heap +18,232,720 with 0 staged (the `backingMap` entries of 25,365 cached blocks and the L1 growth) | `CTL4096/reading-*.txt`, `heap.txt` |

### 4.2 Conclusion and logic

1. **Validity.** Unit: surefire 1/0/0; every arm `init=true`, `allFull=true`, and every queue got more than Q offers (from 314
   at (3, 1) to 1,064 at (1, 64)), so each queue was driven to its limit and past it [observed: `run1/unit/analyze-unit.txt`
   U-V lines]. Cluster: each arm ran with the intended Q and the file engine (`writerQLen=<Q>` line, `/conf`), the hold was
   active exactly while the flag existed (3 `HOLD begin` after `flag-touched`, `l2CacheSize` unchanged between B0 and S_end,
   `HOLD end` within 0.03 s of `flag-removed`), the control had no hold, all 1.6 M Gets completed, the same six HFiles were read
   in every arm, and nothing was evicted [observed: `run1/cluster/analyze-cluster.txt` C-V lines, `out/<arm>/rs-hold-lines.txt`,
   `marks.txt`, `run1/cluster/samples-summary.txt`]. The limit was reached in every stalled arm (0.81–1.59 M failed insertions
   against 51–12,291 admitted) [observed: same]. Valid.
2. **Readings.** Nothing contradicts another reading. Notes: (a) the C4 band is wide at Q = 16 and 64 (its lower bound is
   negative), so the memory clause rests on Q = 1024 and 4096, where the rise is 68.8 and 67.3 KB per staged block
   [observed: `analyze-cluster.txt`]; (b) the warm-up read `--rows=2000 randomRead 1` reads rows [0, 2,000) only (PE draws rows
   from [0, rows × clients)), 36 blocks of one region, so L1 index/bloom blocks of the other files were loaded during the
   measured read: `l1CacheSize` 894,736 → 4,053,120 in every arm, the same +3.16 MB, inside the C4 allowance [observed:
   `samples-summary.txt`, `reading-B0.txt`, `reading-S_end.txt`]; (c) the unit warm-up arm retained 1.11 MB more than the
   identical (3, 64) arm, as it was built to absorb [observed: `lines-TestWriterQueueCap.txt`].
3. **Matched row.** Unit: A3 "U-V, U1a–U1e (all five arms), U2a–U2d hold → **Confirmed — caps**": staged = queued = blockCount =
   T·Q exactly at each (T, Q) (3 / 48 / 192 / 768 / 64), failed = attempts − T·Q, `heapSize()` exact, live `RAMQueueEntry` = T·Q,
   retained heap 64.9–66.4 KB per staged block (arms with ≥ 48 staged) inside every band; U2 peak 128 = 2Q, 64 after the drain [observed:
   `analyze-unit.txt`]. Cluster: A6 "C-V and C1–C6 hold at every arm → **Confirmed — caps**": staged 51 / 195 / 3,075 / 12,291 ∈
   [T·Q + T, T·(2Q + 1)], failed insertions ≥ 814,469 per arm, heap rise inside the per-block bands, 0 staged after the drain,
   0 staged without the stall [observed: `analyze-cluster.txt`].
4. **Excluded rows.** Unit — *staged or queued > T·Q, or U2 > T·(2Q + 1)* (Refuted): never, every count equal [observed: U1a,
   U2a]; *staged equal across Q* (Refuted): 3 ≠ 48 ≠ 192 ≠ 768 [observed]; *heap > 2 × band* (Refuted): every heap reading
   inside its band [observed: U1e, U2c]; *heap flat across Q* (Refuted): 50.8 MB at (3, 256) vs 3.2 MB at (3, 16) [observed];
   *Partial*: no heap band missed; *Not confirmed / Invalid*: U-V holds. Cluster — *rqe > T·(2Q + 1)* (Refuted): maximum
   12,291 against 24,579, control maximum 0 [observed: C1, C6]; *Q = 4096 within 10 % of Q = 16* (Refuted): 12,291 vs 51
   (241×) [observed]; *heap rise > 2 × C4 upper* (Refuted): every rise inside C4 [observed]; *limit not reached* (Not
   confirmed): C2 and C3 hold; *Partial*: C4–C6 hold; *Invalid*: C-V holds.
5. **Observed vs. inferred.** The conclusion depends on these inferred statements: (i) the end histograms show the maximum of
   the staged count during each stalled read, because while the writers are held entries leave `ramCache` only by eviction
   (`BucketCache.java:967-975`) and `l2CacheEvictionCount` stayed 0 [inferred from source; the 1-s samples confirm
   `l2CacheCount` peaked at its S_end value in every arm, and the mid-read histogram 33 s in already showed the end count:
   `samples-summary.txt`, `heap.txt`]; (ii) the cluster heap rise between H0 and Hend is the staged blocks plus the L1 growth,
   because `[B` alone rose by 66.7 KB × rqe at Q = 4096, the L1 growth was the same 3.16 MB in every arm including the control,
   and the rise disappeared after the drain [inferred from the `[B`/Total deltas, `l1CacheSize`, Hdrain]; (iii) in the unit tier
   the source's queue rule (`:612`) predicted every per-queue admission and the per-queue sizes read back matched it exactly
   [observed: U1a].
6. **Deviations and gaps.** No deviation from A1–A6. Gaps: the warm-up read did not preload L1 for the other five files (part
   2b; inside the allowance, same in every arm); the cluster never showed the doubled bound T·(2Q + 1) because each writer held
   a batch of 1 block when the hold began; the doubling was shown by unit U2 (128 = 2Q); the control's evidence is its readings
   (0 staged during and after the read, 0 failed), and the natural-lag variant of B3b was not run (A4) — the writers kept up
   with the file engine on this disk, so no natural lag occurred. `l2CacheMissCount` rises by ≈ 2 per block read (§8
   findings), so misses were not used for any band.
7. **Core question.** Usage followed the constraint: with the writers not draining, the staged block count was T·Q (plus the
   writers' one-block batches in the cluster) at every Q, in both tiers, and the memory held by staged blocks followed it (unit
   66 KB per block, 50.8 MB at Q = 256 vs 3.2 MB at Q = 16; cluster 9.1 MB at 16, 19.0 MB at 64, 211 MB at 1024, 827 MB at 4096)
   (parts 1, 3). The constraint caps it: every further block was rejected through the `!successfulAddition` branch
   (`failedInserts`, the DEBUG count, the JMX failed-insertion counter) and the count never exceeded T·(2Q + 1) (parts 3, 4);
   without the stall, staging stayed at 0 and nothing was rejected (control).

**Conclusion (one line):** unit B2g (A3) "U-V, U1a–U1e, U2a–U2d hold" — **Confirmed — caps**; cluster B3g (A6) "C-V and C1–C6
hold at every arm" — **Confirmed — caps**.

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

| Part | Holds? (yes / no) | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | Re-read `run1/unit/analyze-unit.txt` (U-V lines: offers per queue > Q in every arm), the surefire summary (1/0/0), `run1/cluster/analyze-cluster.txt` C-V lines, `out/Q4096/rs-hold-lines.txt` (3 begin, 3 end, entries=1), `out/*/marks.txt` (flag times bracket the read), `out/*/rs-bucketcache-lines.txt` (`ioengine=file:`, `writerQLen=16/64/1024/4096`), `out/load/store-files.txt` and every arm's `store-files.txt` (6 files, 2,112,740,024 B before and after). |
| 2. Readings | yes | `samples-summary.txt`: `l1CacheSize` 894,736 → 4,053,120 in all five arms; `out/Q16/pe-warmup.out` reads rows from offset 0 for 2,000 rows; `reading-B0.txt` `l2CacheCount` 36–40 after the warm-up. |
| 3. Matched row | yes | Each number in part 3 re-read from `lines-TestWriterQueueCap.txt` and `out/<arm>/heap.txt`, `reading-B0.txt`, `reading-S_end.txt`; the analyzer lines "VERDICT unit: Confirmed — caps" (38 checks, 0 failed), "VERDICT cluster: Confirmed — caps" (26 checks, 0 failed). The analyzer passed the known-answer check before the freeze (`run1/known-answer-results.txt`). |
| 4. Excluded rows | yes | Q = 4096 / Q = 16 staged ratio 12,291 / 51 = 241; maximum heap rise 827,316,464 < 877,731,040 upper; no FAIL line in either analyzer file. |
| 5. Observed vs. inferred | yes | (i) `samples-summary.txt`: eviction 0 in every sample, maximum `l2CacheCount` = S_end in every stalled arm (87 / 232 / 3,113 / 12,330); `heap.txt` mid1 = Hend in every arm; `BucketCache.java:967-975` re-read. (ii) `hist-Hend1/histogram-excerpt.txt` `[B` rows; control `heap.txt` (+18.2 MB with 0 staged); Hdrain rqe 0 and Total back to H0 + 5.8 / 6.0 / 7.4 / 12.0 MB (L1 growth plus `backingMap` entries of the drained blocks). (iii) `O38-U1` `queuePerQueue` = `expPerQueue` in every arm. |
| 6. Deviations and gaps | yes | The warm-up gap is identical across arms and inside C4's allowance; the doubled bound is a unit observation and the cluster bands need only ≤ T·(2Q + 1). |
| 7. Core question — the steps from reading to answer follow the audited logic | yes | B1's claim (pinned count stops at T·Q with no batch in flight, ≤ T·(2Q + 1) with batches, further inserts fail, count and memory scale with Q) is met clause by clause in both tiers; the refutation clauses (count above the bound, no scaling with Q) did not occur. |

### 5.2 Run 2?

**No** — 2026-12-08. The conclusion rests on exact counts checked against source-derived predictions (unit) and on live-object
counts from full-GC histograms (cluster); the inferred statements were checked against the 1-s samples, the mid-read histograms
and the drain readings (§5.1 part 5); the result neither refutes the case nor confirms a bypass.

## 6. Run 2 — fresh AI session (optional)

Not done (§5.2).

## 8. Verdict — AI

Jingsong may overrule any verdict at any time; record an override here with its date and reason.

**Stage-3 estimate:** positive. **Outcome class:** **true positive** (positive, caps): both tiers settle (Confirmed) and agree.

**Claim tested:** (B1) "With the BucketCache writers unable to keep up, the number of blocks (and therefore the memory) pinned
by the BucketCache RAM staging area stops growing at `T × Q` blocks when no batch is in flight (≤ `T × (2Q+1)` with batches in
flight), where Q = `hbase.bucketcache.writer.queuelength`; further inserts fail (`failedInsertions` grows) instead of pinning
more memory. The claim is wrong if pinned blocks exceed that bound, or if they do not scale with Q." "Confirmed" below means
this claim held.

| Tier | Verdict (§9a row; for an autonomous file, the B2g / B3g row) | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | **Confirmed — caps** (A3: U-V, U1a–U1e, U2a–U2d hold; staged = T·Q = 3 / 48 / 192 / 768 at T = 3 and 64 at T = 1, rest rejected, retained heap 64.9–66.4 KB per staged block (≥ 48 staged); batch in flight 128 = 2Q ≤ T·(2Q + 1), 64 after the drain) | caps | run 1 + self-check | 2026-12-08 |
| Cluster | **Confirmed — caps** (A6: C-V and C1–C6 hold; staged 51 / 195 / 3,075 / 12,291 at Q = 16 / 64 / 1024 / 4096, failed insertions +1,594,652 / +1,585,580 / +1,401,983 / +814,469, heap rise 9.1 / 19.0 / 211 / 827 MB released by the drain; no-stall control 0 staged, 0 failed) | caps | run 1 + self-check | 2026-12-08 |

**Positive control:** not required (positive-estimate file). The no-stall control (CTL4096) and the post-drain readings show the
staging is the stall's effect, not the workload's.

**Findings beyond the verdict.**
- The staged count is exactly T·Q plus the writers' held batches (51 = 48 + 3, 195 = 192 + 3, 3,075 = 3,072 + 3, 12,291 = 12,288 + 3),
  and with the allocator pool disabled each staged 64-KiB block holds ≈ 66.7 KB of heap (`[B` alone); so at Q = 4096 a stalled
  IO engine pins 0.83 GB of RegionServer heap, and the bound T·(2Q + 1) ≈ 1.6 GB, with no byte limit — the queue length is a
  count cap whose bytes scale with BLOCKSIZE. The key is not dynamic (restart needed) and absent from `hbase-default.xml`
  (section A1 of the case): a doc candidate (same as order 37).
- Rejections during a stall are silent apart from a DEBUG line and `blockCacheFailedInsertionCount`: at Q = 16, 1,594,652 of the
  ≈ 1.6 M block reads were not cached while every Get succeeded.
- `l2CacheMissCount` rises by ≈ 2 per block read (stalled Q = 16: 3,189,406 misses for ≈ 1.6 M block reads; control: 50,735 misses
  for 25,365 admitted blocks with 0 failures), consistent with the double cache lookup of `HFileReaderImpl.readBlock` (the retry
  with the lock on a miss, `:1408-1411`); a metric-semantics candidate (same as order 37).
- With the `file:` engine on this node's rotational disk (fsync per batch) the three writers kept up with 25,000 Gets/s:
  25,365 blocks (1.69 GB) cached with 0 failed insertions and no staged block left 20 s after the read, so the cap did not bind
  without an artificial stall at Q = 4096.
- In the control the heap still rose 18.2 MB with no staged block: the L1 index/bloom growth (+3.16 MB, every arm) and the
  `backingMap` entries of 25,365 cached blocks (≈ 0.6 KB each) — index cost that scales with the cached block count, not with Q.

**Feedback filed:** section D of the case copy (`case-amended.md`) filled 2026-12-08 (results path, verdicts, outcome class,
amendments A1–A6, frozen sha256); final file sha256 after section D `d905943e817a3fd3c88eed00ffbc1bbf0701def555cc8ba5cc44c64c1784e511` (the frozen hash above is the one for
`_INDEX.md`). The coordinator files it.

**Node state after the run:** no java process, no HBase port (2181/16000/16010/16020/16030), no helper process of this user on
`pc75`; run folder `/mydata/jingsong-s4-hbase/hbase.bucketcache.writer.queuelength-cacheBlockWithWaitInternal-bq-2-run1` trimmed
to 5.9 MB (source copy, distribution copy, data and bucket-cache file (7.5 GB), Byteman/Hold copies, the 10.9-MB surefire output
and the XML reports removed). Node lock untouched (released by the coordinator).

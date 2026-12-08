#!/usr/bin/env python3
"""Writes the stage-4 audit amendments A1-A8 (2026-12-08) into a copy of the case file.
Usage: amend.py case-as-filed.md case-amended.md
Each amendment is inserted right after the line (anchor) whose text it changes; the filed text stays."""
import sys

src, dst = sys.argv[1], sys.argv[2]
lines = open(src).read().split('\n')

AM = {}

AM['**B2a. Environment and build.**'] = """
> **A1 (2026-12-08, stage-4 audit; runbook only, B2f/B2g unchanged by it).** Environment and build on the stage-4 node:
> - Node `pc99`, JDK 8 `1.8.0_514` (`JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64`), Maven 3.6.3 online, `-Dhadoop.profile=3.0`.
> - Source copy: `copy-source.sh pc99:$B/src` (`$B=/mydata/jingsong-s4-hbase/hbase.tinylfu.max.block.size-cacheBlock-maxBlockSize-run1`),
>   not `rsync ~/hbase-2.6.7`. **No `mvn install`** (it would overwrite the shared `~/.m2` 2.6.7 artifacts, which the
>   node already holds from its full build): the test class is copied into the copy and run with
>   `mvn -B -pl hbase-server test -Dtest=TestTinyLfuMaxBlockSizeCap -Dhadoop.profile=3.0 -DfailIfNoTests=false -Dsurefire.failIfNoSpecifiedTests=false`
>   (harness `unit-run.sh precheck|run`). Pass/fail is read from the surefire counts, not Maven's exit code.
> - The class is tagged `@Tag(SmallTests.TAG)` (as the existing `TestTinyLfuBlockCache`, `:39`), not `MediumTests`: a
>   MediumTests class runs only in surefire's second execution. Surefire fork: `-Xmx2200m -Xms1000m`
>   (`hbase-surefire.argLine`, `pom.xml:728,739`), no GC flag (Parallel GC on JDK 8); the test prints its JVM arguments.
"""

AM['**B2c. Workload.**'] = """
> **A2 (2026-12-08, stage-4 audit; runbook only).** Procedure details the filed text leaves open:
> - Each file is handled by one call: open the reader, scan fully twice (a new `getScanner(conf, true, true)` per pass,
>   `seekTo()` then `next()` until false, `close()` the scanner), then `reader.close(false)`. File A first, then file B.
>   `cache.cache.cleanUp()` after both files. Cells counted per pass (40 and 400 expected).
> - Cells use timestamp 1 (`new KeyValue(row, f, q, 1L, value)`), value bytes from `new Random(42)`.
> - The cache (`TinyLfuBlockCache(256 MiB, 65536, Runnable::run, conf)`) and `CacheConfig(conf, cache)` are built
>   **before** the arm's first heap reading, so the Caffeine map and stats objects are in the baseline.
> - **Two discarded warm-up arms** run first with the identical workload: `warmup-default` (key unset) and
>   `warmup-low` (524,288). No reading of theirs is used (lessons of orders 7 and 26: the first baseline of a fresh JVM
>   carries several MB that a later GC frees).
> - `u1Boundary()` and `u2RealBlocks()` stay separate methods; only U2 has heap readings and it carries its own warm-up.
"""

AM['**B2d. Observables and instruments.**'] = """
> **A3 (2026-12-08, stage-4 audit; instrument and retained-copy audit, before any reading).**
> - Output lines start with `O33` (not `READING`): `O33 part=U1 K=…` and `O33 part=U2 arm=… knob=…`, each with every
>   observable as `name=value`; `analyze.py` applies the bands of A4 to them. The test asserts nothing.
> - **Retained heap instrument (replaces "`System.gc()` three times, then `getHeapMemoryUsage().getUsed()`").** That
>   reading counts TLABs/eden handed to the reading thread (order 26 read 13 MiB high). Use instead the JVM's own
>   `DiagnosticCommand gcClassHistogram` (a full, stop-the-world GC; `Total` bytes of live objects; exact to the byte),
>   after `System.runFinalization()` + `System.gc()` twice. Reading 1 (`heap0`): after the cache is built, before the
>   scans. Reading 2 (`heap1`): after both files' `close(false)` and `cleanUp()`, with `cache` still referenced.
>   `dHeap = heap1 − heap0`. The `[B` row is recorded too (secondary).
> - **Retained copies, counted from source.** The reader's block is allocated on heap, because the cache is not a
>   `CombinedBlockCache` (`HFileReaderImpl.java:1312-1327`, `shouldUseHeap` → `cacheBlock`); with `NONE` compression
>   `unpack` returns the same block (`HFileBlock.java:633-639`); `BlockCacheUtil.getBlockForCaching` wraps a duplicate of
>   the **same** buffer and marks it exclusive because the buffer has an array (`BlockCacheUtil.java:276-292`,
>   `withShared(!buff.hasArray())`); `asReferencedHeapBlock` then only `retain()`s it (`TinyLfuBlockCache.java:215-224`,
>   no deep clone). So a cached block holds **one** `byte[]` shared with the read, the stored object is the offered
>   object, and `CachedBlock.getSize()` = the line-187 operand = the Caffeine weight (`:96`). The scanner keeps every
>   block it read in `prevBlocks` until `close()` (transient; released before reading 2). A rejected block keeps no
>   reference after its scanner closes. Retained after an arm therefore = the cache's entries: file-A blocks (if
>   admitted), the 7 file-B blocks (every arm), and Caffeine node objects; the map table is allocated lazily at the
>   first `put` (every arm puts file-B blocks).
> - Recorded only (no band): `allocScans` (thread-allocated bytes of the scans, `ThreadMXBean`), the WARN lines
>   (`Trying to cache too large a block …`, logged at every 50th failure, so 1 per rejecting arm; its printed limit is
>   `DEFAULT_MAX_BLOCK_SIZE`, `:190-192`), `[B` deltas, `evictions`.
"""

AM['**B2f. Predictions.**'] = """
> **A4 (2026-12-08, stage-4 audit; bands made exact, each with its instrument resolution, before any reading).**
> The filed tables below stay; the frozen bands applied by `analyze.py` are:
>
> | Part | Band (claim unless marked validity) | Resolution / allowance |
> |---|---|---|
> | U1, each K | `blockCount` = 40, `failedInserts` = 20, `currentSize` = 20·K + 20·65,536 exactly, `maxEntry` = K, `presentK` = 20, `presentK8` = 0, `presentSmall` = 20 | exact counters (`Runnable::run`, `cleanUp()`) |
> | U2 validity | every measured arm: `cellsA` = 40,40 and `cellsB` = 400,400; `evictions` = 0; K_default: 40 file-A DATA blocks with 1,048,576 < `aMin` ≤ `aMax` < 1,052,672 | exact |
> | U2 K_default, K_admit | file-A DATA blocks cached = 40; `failed` = 0; `aMax` ≤ knob (K_admit) | exact |
> | U2 K_reject (H_min − 8), K_low (524,288) | file-A blocks cached = 0 (no group `A/…` of DATA type); `failed` = 80 (40 per scan × 2) | exact |
> | U2 every measured arm | file-B blocks cached = 7 (control); `currentSize` = sum of the cached entries' `getSize()` (all groups) exactly; non-file-A, non-file-B entries (`otherBlocks`) the same number in every measured arm | exact |
> | U2 every measured arm | `dHeap` ∈ [`currentSize` − 10,000,000, `currentSize` + 10,000,000] B — i.e. ≈ +42 MB (40·H + file B) under K_default/K_admit and ≈ 0.5 MB (file B only) under K_reject/K_low | histogram exact; ±10 MB (the filed allowance) for Caffeine nodes/table, reader and FileSystem objects, class loading |
>
> **B2g verdict rows (A4).** (1) Every band above holds → **Confirmed — caps**. (2) A file-A block is cached under
> K_reject or K_low, or an entry's `getSize()` exceeds its arm's knob (U1 `maxEntry` > K, `presentK8` > 0) → **Refuted**
> (bypass or overshoot). (3) Counters as predicted but `dHeap` of K_reject/K_low above its band by ≳ 30 MB (heap retained
> elsewhere) → **Refuted** at the resource level. (4) File-A blocks absent under K_default or K_admit (U1 `presentK` < 20)
> → the boundary or setup is off: **Not confirmed** (fix the setup). (5) Validity band missed (layout not 40 one-cell
> blocks, cells not read, evictions) → **Invalid run**. (6) Direction holds (rejecting arms cache 0 file-A blocks with
> failures, admitting arms cache 40) but another claim band misses → **Partial** (does not settle; tier rule 2026-12-07).
"""

AM['**B3a. Environment and build.**'] = """
> **A5 (2026-12-08, stage-4 audit; runbook only, B3f/B3g unchanged by it).**
> - No build: copy the node's built distribution `/mydata/jingsong-s4-hbase/hbase-2.6.7` to `$B/cluster/hbase`
>   (environment.md §4). `$RUN` = `$B/cluster`; data under `$B/cluster/data` (`hbase.rootdir=file://$B/cluster/data/root`,
>   `hbase.wal.dir=file://$B/cluster/data/wal`), ZooKeeper data `$B/cluster/zk`, `hbase.tmp.dir=$B/cluster/tmp`, logs per run.
> - `conf/hbase-env.sh` (shipped, all comments) gets `HBASE_HEAPSIZE=1g` and `HBASE_MANAGES_ZK=true`;
>   `HBASE_REGIONSERVER_OPTS="-Xms2g -Xmx2g -Xloggc:<logdir>/rs-gc.log -XX:+PrintGCDetails -XX:+PrintGCDateStamps"` is
>   exported by the harness. `HBASE_OPTS` unset, so `bin/hbase` selects CMS on JDK 8. The harness checks
>   `MaxHeapSize=2147483648` and the GC in `VM.flags`.
> - All other `hbase-site.xml` settings as filed (ports 22181/26000/26010/26020/26030, TinyLFU, 0.4, prefetch and
>   cache-on-write false, no `hbase.bucketcache.ioengine`).
> - Start: `hbase-daemon.sh start zookeeper|master|regionserver` (ssh to localhost fails on these nodes; no `jps`, the
>   harness uses pid files and `ps`). Ready = `Master has completed initialization` in the master log, then the RS `/jmx`
>   `regionCount` equal to the count recorded after the load.
> - **Each knob value gets a full restart of all three daemons** (`hbase master stop --shutDownCluster`, wait for the RS and
>   master pids to exit, `hbase-daemon.sh stop zookeeper`), not an RS-only restart: the master carries no tables and builds
>   no block cache (`HRegionServer.java:691-696`), and a full restart avoids an RS-only restart's region reassignment
>   path. The cache starts empty either way. Then 30 s settle before S0.
> - Workload script `wl.rb` as filed, plus one `wrote_rows=<n>` line after a write. Harness: `cluster-run.sh
>   precheck|instcheck|load|run <C1|C2|C3|C4|C1b>`.
"""

AM['**B3c. Workload.**'] = """
> **A6 (2026-12-08, stage-4 audit; runbook only).** Both tables are created with
> `{SPLIT_POLICY=>'org.apache.hadoop.hbase.regionserver.DisabledRegionSplitPolicy'}`: `capt` holds ≈ 315 MB, above the
> 256 MiB first split size of the default SteppingSplitPolicy (orders 5–6), and a split would leave two regions and two
> HFiles. The load waits until each table has exactly one HFile and `compaction_state` is `NONE` for both (max 900 s), then
> records `hbase hfile -m` (expected `entryCount` 300 / 3000, `dataIndexCount` 300 / 750). The filed `create` commands set
> no `BLOOMFILTER`, so the column-family default `ROW` applies; its bloom chunk is read and cached by the gets (part of
> "index/bloom blocks").
"""

AM['**B3d. Observables and instruments.**'] = """
> **A7 (2026-12-08, stage-4 audit; instruments, before any reading).**
> - Wait **35 s** (not 15 s) after each read pass before the JMX read: the JMX servlet caches bean values for 10 s and
>   the wrapper refreshes failed inserts every 5 s (lessons of orders 10–12). `blockCacheDataMissCount` and
>   `blockCacheHitCount` are read with the filed attributes.
> - **Retained heap** = `jcmd <RSPID> GC.class_histogram` `Total` bytes (the histogram forces a full GC; TLAB-free, exact
>   to the byte), taken right after each JMX read (S0–S3). This replaces `GC.run` + `HeapMemoryUsage.used`, which under
>   CMS counts eden/TLAB space. The `[B` row and `jstat -gc` are recorded (secondary).
> - Policy and knob check per run: one `TinyLfuBlockCacheStatsExecutor` thread and no `LruBlockCache`/`LruAdaptiveBlockCache`
>   eviction thread or `BucketCacheWriter` thread in `jcmd Thread.print`; `/conf` servlet shows
>   `hfile.block.cache.policy=TinyLFU`, `hfile.block.cache.size=0.4`, the run's knob (or absent) from `hbase-site.xml`, and
>   no `hbase.bucketcache.ioengine`; the RS log's `Allocating BlockCache size=…` line.
> - The WARN count and its printed limit are **recorded only** (expected `floor(F/50)` lines for F failed inserts since the
>   RS start, each ending `larger than 16,777,216`). R2 hits recorded only.
> - Instrument check before the freeze: a cluster with knob 2,097,152 and a throw-away table `ic` (3 rows × 1000 B through
>   `wl.rb`), no table of this case (`cluster-run.sh instcheck`).
"""

AM['**B3f. Predictions.**'] = """
> **A8 (2026-12-08, stage-4 audit; source count of offers per get, retained copies, exact bands, before any reading).**
> - **Offers per get.** A single-row `Get` with no column list uses the wildcard tracker, which returns `INCLUDE` for the
>   first version (`ScanWildcardColumnTracker.java:135-146`); `StoreScanner` then calls `heap.next()`
>   (`StoreScanner.java:711-716`), which positions the store file scanner on the next cell. With one cell per block that
>   cell is in the **next** block, so `readNextDataBlock` reads it and offers it to the cache (cacheBlocks = true); the
>   next loop sees a new row and returns `DONE` for the Get (`:725-733`). So a pass of 300 gets reads 300 + 299 = 599 data
>   blocks of `capt`. Under C1/C3 each block misses once (the next get hits the block the previous get cached); under
>   C2/C4 every read misses and is refused: **599 failed inserts per pass, 1,198 over R1+R2**, not the filed 600. The band
>   below allows 1 to 2 offers per get.
> - **Retained copies.** As in the unit tier (A3): with only L1 the read block is on heap, `getBlockForCaching` shares its
>   array and the cache retains it, so a cached block is one `byte[]` (≈ H) plus a few hundred bytes of objects; a refused
>   block's array is garbage once the RPC completes. Memstore is empty after the load (no writes during runs).
>
> | Observable (bands applied by `analyze.py`) | C1, C3, C1b (admit) | C2, C4 (reject) | Resolution / allowance |
> |---|---|---|---|
> | Δ`blockCacheCount` S0→S1 | [300, 310] | [0, 10] | exact; ≤ 10 index/bloom/meta blocks |
> | Δ`blockCacheSize` S0→S1 | [314,572,800, 316,000,000] (filed) | < 1,000,000 (filed) | exact accounting |
> | Δ`blockCacheFailedInsertionCount` S0→S2 | 0 | [598, 1,200], and ∈ [Δ`blockCacheDataMissCount` − 5, Δ`blockCacheDataMissCount`] | exact counters; ≤ 5 small data-block misses of `hbase:meta` |
> | Δ heap (histogram `Total`) S0→S2 | [275,000,000, 355,000,000] (≈ +315 MB ± 40 MB, filed) | [−40,000,000, +40,000,000] (filed) | histogram exact; ±40 MB (filed) for RPC/metrics/client-connection objects |
> | Δ`blockCacheCount` S2→S3 (`capt_small`, control) | [750, 760] | [750, 760] | exact; ≤ 10 bloom/index blocks |
> | Δ`blockCacheSize` S2→S3 (control) | [45,000,000, 55,000,000] (≈ 750 · 66 KB) | same | H_s ≈ 66 KB from source arithmetic (4 cells of 16,415 B per block) |
> | validity, every run | `read_bytes` = 314,572,800 (R1, R2) and 49,152,000 (R3); `blockCacheEvictionCount` S3 = 0; policy/knob check of A7; regions = the post-load count | same | exact |
>
> **B3g verdict rows (A8).** (1) Every band holds in all five runs → **Confirmed — caps**. (2) Under C2 or C4,
> Δ`blockCacheSize` S0→S1 ≥ 100 MB, or Δ`blockCacheCount` S0→S1 ≥ 100 → **Refuted** (blocks above the cap retained).
> (3) C2/C4 cache size flat but Δ heap S0→S2 ≥ +250 MB → **Refuted** at the resource level (heap retained elsewhere).
> (4) C2/C4 Δfailed S0→S2 = 0 → **Refuted** (no disallow). (5) C1, C3 or C1b do not cache `capt` (Δcount S0→S1 < 100) →
> positive control failed: **Not confirmed**. (6) A validity band missed → **Invalid run**. (7) Direction holds (C2/C4
> cache no `capt` block and fail inserts, C1/C3/C1b cache ≈ 300) but another claim band misses → **Partial** (does not
> settle; tier rule 2026-12-07).
"""

out = []
used = set()
for l in lines:
    out.append(l)
    s = l.strip()
    for k, v in AM.items():
        if s.startswith(k) and k not in used:
            out.append(v.rstrip('\n'))
            used.add(k)
missing = set(AM) - used
if missing:
    sys.exit('anchors not found: %s' % missing)
open(dst, 'w').write('\n'.join(out))
print('amendments inserted:', len(used))

#!/usr/bin/env python3
"""Writes the stage-4 audit amendments A1-A8 (2026-12-08) into case-amended.md, each before the anchor of the
section that follows the text it changes. Usage: amend.py <case-amended.md>"""
import sys

B = '/mydata/jingsong-s4-hbase/hbase.lru.max.block.size-cacheBlock-maxBlockSize-run1'
A = {}

A['**B2b. Knobs.**'] = f"""> **Amendment A1 (stage-4 audit, 2026-12-08) — replaces the B2a build and run commands.** Node `pc75`. Source copy
> `copy-source.sh pc75:{B}/src` (the repository's `systems/hbase/source/`, `rel/2.6.7`); **no `mvn install`** (it would
> overwrite the shared `~/.m2`; the node's `~/.m2` already holds every `2.6.7` module). The test class is copied into the
> copy's `hbase-server/src/test/java/org/apache/hadoop/hbase/io/hfile/` and run online with
> `mvn -B -pl hbase-server test -Dtest=TestLruAdaptiveMaxBlockSizeCap -Dhadoop.profile=3.0 -DfailIfNoTests=false
> -Dsurefire.failIfNoSpecifiedTests=false` (harness `unit-run.sh precheck|run`). JVM: surefire's `hbase-surefire.argLine`
> (`-Xmx2200m -Xms1000m`, no GC flag → Parallel GC on JDK 8 `1.8.0_514`); the test prints max heap and GC names
> (`O24-ENV`). Pass/fail is read from the surefire counts (`Tests run: 1, Failures: 0, Errors: 0`), not Maven's exit code.
> Cleanup is the run-folder trim of the stage-4 worker rules, not `rm -rf $WORK/src` alone.

"""

A['**B2d. Observables and instruments.**'] = """> **Amendment A2 (stage-4 audit, 2026-12-08) — B2c workload.** N = **50** big blocks per arm (was 40), so that a
> rejecting arm reaches `stats.failInsert() % 50 == 0` once and logs the line-509 WARN `Trying to cache too large a block
> … is <h> which is larger than <knob>`: direct evidence of the disallow branch naming both operands. 50 × 4 MiB =
> 200 MiB < `acceptableSize()` = 0.99 × 512 MiB = 506.9 MiB, so the hard limit (`:521-536`) and eviction still cannot run.
> The small-block control stays at 40 blocks. Two discarded warm-up arms (default and 1 MiB, 4 big blocks each) run first
> in the same JVM (A3).

"""

A['**B2e. Procedure.**'] = """> **Amendment A3 (stage-4 audit, 2026-12-08) — retained copies counted from source, and instruments.**
> 1. *Copies on the measured path.* A test block is a plain `HFileBlock`, whose `isSharedMem()` is `true` by default
>    (`HFileBlock.java:733-735`; only `ExclusiveMemHFileBlock` returns false). So an **admitted** block is deep-cloned by
>    `asReferencedHeapBlock` (`:467-477`) into a new `byte[limit()]` (`HFileBlock.java:2214-2218`) = `byte[4,194,337]`
>    (33-byte header + 4 MiB), wrapped as an `ExclusiveMemHFileBlock` that shares the offered block's `HFileContext`; the
>    cache keeps the clone, the offered block becomes garbage. Retained per admitted block: one array of
>    4,194,360 B (with the 16-byte array header, 8-byte aligned) plus a few hundred bytes of objects (block, `SingleByteBuff`,
>    `ByteBuffer`, `RefCnt`, `HFileContext`, `LruCachedBlock`, `BlockCacheKey`, map node), i.e. ≈ `e` as defined in B2f.
>    The map's table (16,384 slots for `ceil(1.2 × 512 MiB / 64 KiB)` = 9,831 initial entries, 64 KiB) is allocated at the
>    first `put`, so only in admitting arms. A **rejected** block allocates its one array (offered block) and keeps nothing:
>    line 505 returns before any reference is stored; the counter increment allocates nothing.
>    Transient allocation (recorded, not banded): ≈ 2 block arrays per admitted block, 1 per rejected block
>    (`ThreadMXBean` thread-allocated bytes over the big phase, `allocBigB`).
> 2. *No stray reference in the test frame.* Each block is built and offered inside a separate method (`offer`), so no
>    big block stays reachable from `run()`'s frame after the loop (in the filed code the loop variable `b` could keep
>    the last block, 4 MiB, alive in an interpreted frame).
> 3. *Heap reading.* `System.runFinalization()` then three `System.gc()` (full collections under Parallel GC), then
>    `MemoryMXBean.getHeapMemoryUsage().getUsed()` immediately, with the test thread the only one working. Baselines are
>    taken after the two warm-up arms (A2) and inside each arm after its cache is built.
> 4. *Exact accounting.* The test prints `eBig` = `align(key.heapSize()) + align(h) + LruCachedBlock.PER_BLOCK_OVERHEAD`
>    (the `LruCachedBlock.heapSize()` formula, `LruCachedBlock.java:63`) and the same for the small blocks, so B2f's
>    `dSizeBig = N·e` is checked exactly. The `O24` line also gives data-block counts, the small-block failed-insert
>    delta and the small-block hits.
> 5. *Cache close.* `LruAdaptiveBlockCache.shutdown()` ends with `this.evictionThread.shutdown()` (`:1343`), which throws a
>    `NullPointerException` for a cache built with `evictionThread=false`; the test calls `clearCache()` and then
>    `shutdown()` inside a catch and records which happened (`O24-SHUTDOWN`). The stats thread pool is shut down before
>    that line, so each arm's cache becomes unreachable.
> The test class actually run is `harness/TestLruAdaptiveMaxBlockSizeCap.java` (the B2e class with these changes).

"""

A['**B2h. Controls.**'] = """> **Amendment A4 (stage-4 audit, 2026-12-08) — frozen unit bands and verdict words (B2f/B2g).** N = 50 (A2). Arms:
> `default` (unset), `eq` (= h), `8MiB` admit; `eqMinus1` (= h − 1), `1MiB` reject. Bands applied by `analyze.py unit`
> (known-answer checked before the freeze):
>
> | Kind | Band |
> |---|---|
> | valid | surefire `Tests run: 1, Failures: 0, Errors: 0`; all five arms printed; 4,194,304 < h < 4,195,328; `eq`/`eqMinus1` knobs = h / h − 1 |
> | claim | admitting arms: blocksBig = dataBlocksBig = 50, failed = 0, hitsBig = 50, dSizeBig = 50·eBig **exactly** |
> | claim | rejecting arms: blocksBig = dataBlocksBig = 0, dSizeBig = 0, hitsBig = 0, failed = 50, and exactly one WARN line naming `larger than <knob>` |
> | claim | retained heap: admitting arms dHeapB ∈ [50·eBig − 2 MiB, 50·eBig + 6 MiB]; rejecting arms dHeapB ∈ [−2 MiB, +6 MiB]; min(admitting) − max(rejecting) ≥ 150 MiB |
> | claim | control in every arm: 40 small blocks admitted (blocks = data = 40, failed +0, hits 40, dSizeSmall = 40·eSmall exactly) |
> | secondary | `allocBigB` (recorded); total WARN lines = 2 (one per rejecting arm); `O24-SHUTDOWN` outcome |
>
> Heap allowance: +6 MiB covers the 64 KiB map table, a WARN log event, and one stray block-sized array (4.0 MiB; none
> expected after A3 step 2); −2 MiB / +2 MiB covers small objects (JIT, class loading after the warm-up, the `O24` string
> formatting) at object granularity (the reading is taken right after a full GC, so it has no TLAB granularity).
>
> Verdict words for B2g: row 1 (all claim and valid bands met) → **Confirmed — caps**. Row 2 (a rejecting arm caches a
> big block) → **Refuted** (effect `does not cap`, or `caps only on some paths (bypass)` if only some are cached). Row 3
> (rejecting arm counters 0 but dHeapB ≥ 150 MiB) → **Refuted — does not cap** (heap). Row 4 (boundary: `eq` rejects or
> `eqMinus1` admits, while `1MiB` rejects and `default`/`8MiB` admit) → **Not confirmed** (trace to amend; effect caps).
> Row 5 (`default`/`8MiB` reject) → **Not confirmed**. Row 6 (small control fails) → **Invalid**. Added row 7: all
> counters exact and the order relation holds, but a heap band is missed → **Partial — caps** (does not settle the tier).

"""

A['**B3b. Knobs.**'] = f"""> **Amendment A5 (stage-4 audit, 2026-12-08) — replaces the B3a environment, build and start/stop.** Node `pc75`;
> `C={B}/cluster`. **No build:** the distribution is a copy of the node's `/mydata/jingsong-s4-hbase/hbase-2.6.7`
> (built 2026-12-07, Hadoop 3.4.3 profile) at `$C/hbase`, its conf copied to `$C/conf` (`HBASE_CONF_DIR`), with
> `export HBASE_HEAPSIZE=2g` appended to the copied `hbase-env.sh` (every HBase JVM, the shell included, gets `-Xmx2g`;
> the shipped default on this node is 30 GiB); GC is `bin/hbase`'s default CMS on JDK 8; the RegionServer also gets
> `-Xloggc` (via `HBASE_REGIONSERVER_OPTS`). `hbase-site.xml` holds exactly the B3a keys with absolute paths under `$C`
> (`hbase.rootdir=file://$C/data/hbase`, `hbase.wal.dir=file://$C/data/wal`, `hbase.tmp.dir=$C/tmp`, ZK data `$C/zk`,
> ports 22181/26000/26010/26020/26030) plus the knob. SSH to localhost fails on the nodes, so `start-hbase.sh` and
> `stop-hbase.sh` are replaced by `hbase-daemon.sh start zookeeper|master|regionserver` and
> `hbase master stop --shutDownCluster` + `hbase-daemon.sh stop zookeeper`, waiting for each JVM pid to exit (TERM/KILL
> after 180 s). `jps` is replaced by `ps -eo user,pid,comm` and the pid files in `$C/pids`. Harness: `cluster-run.sh`
> (`precheck`, `instcheck`, `load`, `run A|B|C`), every step logged.

"""

A['**B3d. Observables and instruments.**'] = """> **Amendment A6 (stage-4 audit, 2026-12-08) — B3c tables and load.** Both tables are created with
> `{SPLIT_POLICY => 'org.apache.hadoop.hbase.regionserver.DisabledRegionSplitPolicy'}`: with one region on one server
> the default `SteppingSplitPolicy` splits at 2 × 128 MiB = 256 MiB, and `t_big` holds ≈ 410 MB, so it would split during
> the load (lesson of orders 5–6). The load (B3c step 2, `load.rb`) is followed by waiting until each table has **one**
> HFile and `compaction_state` is `NONE` for both; the layout is recorded (`du -sb`, `ls`, `hbase hfile -m` trailer:
> `entryCount`, `dataIndexCount`), and the RegionServer's `regionCount` after the load is the count every run waits for
> before its baseline.

"""

A['**B3e. Procedure.**'] = """> **Amendment A7 (stage-4 audit, 2026-12-08) — B3d instruments (checked on an empty cluster before the freeze,
> `run1/cluster/instcheck.txt`).**
> - *Retained heap:* `jcmd <rs> GC.class_histogram` (JDK 8 `jcmd`) at M0, M1, M2, M3: a forced full GC, then live objects
>   only; the `[B` bytes are the banded quantity (cached blocks are `byte[]`), `Total` and `jstat -gc` OU are recorded.
>   (OU alone after `GC.run` under CMS can leave live objects in the young generation.)
> - *Metrics timing:* the RegionServer wrapper refreshes every 5 s and `/jmx` values are cached for 10 s, so each M is read
>   **35 s** after the `count` returns (was 15 s). Fields add `blockCacheHitCount`, `blockCacheEvictionCount`,
>   `regionCount`, `memStoreSize`.
> - *Policy check:* count thread-dump **header** lines `"….LruAdaptiveBlockCache.EvictionThread"` (must be 1); the filed
>   `grep -c 'LruAdaptiveBlockCache.EvictionThread'` also counts stack frames (`$` matches `.`) and read 4 in the
>   instrument check. The effective knob, policy and cache size are read from the RegionServer's `/conf` servlet.
> - *Cache capacity:* `blockCacheSize + blockCacheFreeSize` at M0 = `maxSize`; validity requires
>   0.99 × maxSize > 520 MiB and `blockCacheEvictionCount` unchanged M0→M3 (neither eviction nor the hard limit ran).
> - *Per-file view:* `/rs-status?…` redirects to `/regionserver.jsp` and drops the query; the working URL is
>   `/regionserver.jsp?format=json&bcn=L1&bcv=file`, but in 2.6.7 it prints `{}` per file (BlockCacheUtil's Gson excludes
>   private fields, and every field of `CachedBlockCountsPerFile` is private). It is recorded only and no row uses it.
> - *Readings per run* (B3e step 3): restart, wait for `regionCount` = the post-load count + 20 s, policy check, M0, count
>   `t_small`, M1, count `t_big`, M2, count `t_big`, M3, WARN grep, stop. Each `count` output must show 10000 / 4000 rows.

"""

A['**B3h. Controls.**'] = """> **Amendment A8 (stage-4 audit, 2026-12-08) — retained copies, block arithmetic, frozen cluster bands, verdict words
> (B3f/B3g).**
> - *Copies on the read path.* With only an L1 cache, `shouldUseHeap` is true when the block is to be cached
>   (`HFileReaderImpl.java:1312-1330`), so a data block is read into one heap `byte[onDiskSizeWithHeader + 33]` (the
>   extra 33 bytes are the next block's header). `getBlockForCaching` (`BlockCacheUtil.java:276-293`) wraps a
>   `duplicate()` of that same buffer; a heap buffer `hasArray()`, so the cached block is an `ExclusiveMemHFileBlock` and
>   `asReferencedHeapBlock` only `retain()`s it (no clone). Retained per cached block: that one array plus a few hundred
>   bytes; a rejected block's array is released with the RPC.
> - *Arithmetic (recomputed).* A `t_big` cell is a KeyValue of 4 + 4 + 21 (key: row `r000000`, `f`, `q`, ts, type) +
>   102,400 = 102,429 B, + 2 (tags length, HFile v3) + 1 (mvcc vlong) ≈ 102,432 B. 40 cells = 4,097,280 < 4,194,304 ≤
>   41 cells = 4,199,712, so 41 cells per block (robust for any cell size in 102,301–104,857 B): 97 blocks of 41 + 1 of 23
>   = **98 data blocks**, heapSize ≈ 4.2 MB (≈ 4.0 MiB; 2.36 MB for the last) — all > 1 MiB and < 8 MiB; total ≈ 409.9 MB
>   = **390.9 MiB** with headers and checksums. `t_small`: 10,272 B per cell, 7 per block, **1429 data blocks**,
>   ≈ 98.8 MiB accounted. Cache: ≈ 0.4 × max heap ≈ 790 MiB (`acceptable` ≈ 783 MiB > 391 + 99 MiB).
> - *Noise allowances.* Up to 2 `hbase:meta`/namespace data blocks may be cached during a window (client lookups); one
>   uncached `t_big` block (≤ 4.2 MB) may still be referenced at a reading; MSLAB chunks (2 MiB each) for system-table
>   writes; small RPC/metrics objects.
>
> | Kind | Run | Band |
> |---|---|---|
> | valid | A, B, C | 1 `LruAdaptiveBlockCache.EvictionThread`; `/conf`: policy `AdaptiveLRU`, knob absent / 8388608 / 1048576; counts 10000 / 4000 / 4000 rows; 0.99 × maxSize > 520 MiB; evictions M0→M3 = 0 |
> | claim | A, B, C | `t_small` (M1 − M0): Δ`blockCacheDataBlockCount` ∈ [1420, 1440], Δ`blockCacheSize` ∈ [94, 104] MiB, Δfailed = 0 |
> | claim | A, B | `t_big` (M2 − M1): Δdata blocks ∈ [96, 102], Δ`blockCacheSize` ∈ [380, 400] MiB, Δfailed = 0, 0 WARN lines |
> | claim | C | `t_big` (M2 − M1): Δdata blocks ∈ [0, 2], Δ`blockCacheSize` < 1 MiB, Δ`blockCacheFailedInsertionCount` ≥ 96, ≥ 1 WARN line |
> | claim | A, B | Δ`[B` live bytes (histogram M2 − M1) ∈ [375, 410] MiB |
> | claim | C | Δ`[B` live bytes (M2 − M1) ∈ [−12, +12] MiB; and min(A, B) − C ≥ 350 MiB |
> | secondary | all | M3 − M2 failed / miss / hit deltas, exact WARN count (≈ 3 in C: failed inserts 50, 100, 150), histogram `Total`, jstat OU, per-file view, `hbase hfile -m` block count |
>
> Verdict words for B3g: row 1 (all claim and valid bands met) → **Confirmed — caps**. Row 2 (run C caches `t_big`) →
> **Refuted — does not cap**. Row 3 (run C counters 0 but Δ`[B` within 100 MiB of run A) → **Refuted — does not cap**
> (memory). Row 4 (A/B do not cache `t_big`) → **Not confirmed**. Row 5 (`t_small` not cached) → **Invalid**. Row 6
> (C failed stays 0 and nothing cached) → **Not confirmed**. Added row 7: the direction holds (C rejects, A/B admit,
> heap difference ≥ 350 MiB) but a claim band is missed → **Partial — caps** (does not settle the tier).

"""

p = sys.argv[1]
s = open(p).read()
for anchor, text in A.items():
    assert s.count(anchor) == 1, anchor
    s = s.replace(anchor, text + anchor)
open(p, 'w').write(s)
print("amended", len(A), "anchors")

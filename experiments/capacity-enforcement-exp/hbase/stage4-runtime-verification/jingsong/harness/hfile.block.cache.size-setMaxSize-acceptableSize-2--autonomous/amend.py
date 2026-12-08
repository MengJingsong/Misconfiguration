#!/usr/bin/env python3
"""Writes the stage-4 audit amendments A1-A6 (2026-12-08, before any reading) into the case copy.
usage: amend.py <case-amended.md>   (run once on an unamended copy of the case file as filed)"""
import sys

P = sys.argv[1]
s = open(P).read()

A3 = """> **Amendment A3 (stage-4 audit, 2026-12-08, before any reading): float arithmetic, retained copies, eviction-thread
> semantics and the instrument allowances that every frozen band below uses.**
> - *Float arithmetic.* `acceptableSize()` and `minSize()` are `(long) Math.floor(maxSize * factor)` with `maxSize` a
>   `long` and `factor` a `float`, so the product is computed in `float` (`LruBlockCache.java:1156-1162`). Bands use the
>   probe's own `acceptableSize()` and `(long) Math.floor(max * 0.95f)`, not decimal products. In the cluster tier
>   `M(f) = (long)(maxHeapSize * f)` is also a float product (`HeapMemoryManager.java:396`); bands use that value (it is
>   the logged `newBlockCacheSize`).
> - *Exact eviction relation (unit, thread off).* All blocks are SINGLE; the multi and memory buckets are empty, have
>   negative overflow and are polled first from the priority queue (`:750-764`), so the single bucket is freed last with
>   `min(overflow, bytesToFree) = bytesToFree` (its overflow exceeds `bytesToFree` by `0.7125 * M' - ov > 0`,
>   `:686-768`). `BlockBucket.free` stops at the first block that makes `freed >= toFree` (`:822-837`). Hence
>   `evicted = ceil((S0 - min)/b)` and `min - b < S1 <= min`, with `b` the accounted heap of one block. `overhead` stays
>   inside `size` and outside every bucket.
> - *Counters.* `stats.evict()` runs in `evict()`'s `finally` (`:777-781`), so `getEvictionCount()` counts every
>   `evict()` call, including no-op ones; with the thread off only `runEviction()` (from `:352` or `cacheBlock`) calls it.
>   `getEvictedCount()` counts evicted blocks; the RegionServer JMX `blockCacheEvictionCount` is that block count.
> - *Eviction thread.* `EvictionThread.run` waits 10 s (or until notified) and then calls `evict()` unconditionally
>   (`:953-971`); `evict()` prints the TRACE line `Block cache LRU eviction started; Attempting to free X of total=Y` on
>   every call, with a negative `X` when nothing is to be freed (`:672-684`). The periodic cadence is therefore 10 s plus
>   the eviction time, and a notify (`:975-979`) restarts the 10-s wait. `X` and `Y` are `StringUtils.byteDesc` values
>   (binary MB, two decimals: resolution 5,243 B).
> - *Retained copies (lesson of the last Hadoop batch: count every copy).* Unit: one `byte[65536]` per `Blk`; the test
>   keeps no reference after `cacheBlock`; the cache holds the `Blk`, its `BlockCacheKey`, an `LruCachedBlock` and a
>   map node; `evict()` holds victims only in its local `LruCachedBlockQueue` (garbage after the call). Real heap per
>   block = `byte[]` (65,552 B) + `Blk` + key + `LruCachedBlock` + node, within 0.5 % of the accounted `b`. Cluster: one
>   on-heap block buffer per cached block, either the deep clone of a pooled read (`HFileBlock.java:2214-2218`, a
>   `byte[]` of the block's limit) or the retained exclusive heap block (`LruBlockCache.java:372-382`); no victim cache
>   (no BucketCache); in Phase A all clients are stopped, so no RPC holds a block. The accounted size per block adds
>   `HFileBlock.FIXED_OVERHEAD`, the per-block `fileContext.heapSize()` (a shared object counted per block,
>   `HFileBlock.java:719-727`), the key and `PER_BLOCK_OVERHEAD`, so the `[B` bytes freed are about 0.99 of the accounted
>   bytes freed. The MemStore chunk pool and other idle-RegionServer arrays are unchanged across an idle step.
> - *Allowances.* `BC` = 70,000 B: upper accounted heap of one cluster data block (64 KiB + one 1-KB cell + header and
>   object overheads). `FEW` = 16 × `BC` = 1,120,000 B: "a few blocks" above the acceptable size under load (one PE scan
>   client inserts while the asynchronous eviction scans the map). Idle plateau: `+ 64 KB` (65,536 B), as filed. JMX
>   values are cached up to 10 s: idle readings are taken 25 s after the resize line, and in samples the maximum in
>   force is taken from the same snapshot (`size + free`, `getFreeSize = max - current`, `:903-905`). Heap: unit ± 15 %
>   (GC noise after a discarded warm-up arm, readings TLAB-free); cluster `[B` ± 10 % (as filed; idle-RegionServer churn
>   between two full GCs is a few MB against drops of about 0.4 GB).
"""

A1u = """> **Amendment A1 (stage-4 audit, 2026-12-08): environment and build for the unit tier.** Node `pc75`
> (`environment.md`). The copy is made with `copy-source.sh pc75:$R/src` (`$R` =
> `/mydata/jingsong-s4-hbase/hfile.block.cache.size-setMaxSize-acceptableSize-2-run1`). **No `mvn install`** (it would
> overwrite the shared `~/.m2` 2.6.7 artifacts): the node's `~/.m2` already holds every 2.6.7 module, so the run is
> `mvn -B -pl hbase-server test -Dtest=TestLruSetMaxSizeCap -Dhadoop.profile=3.0 -DfailIfNoTests=false
> -Dsurefire.failIfNoSpecifiedTests=false`, online, from the copy (`harness/unit-run.sh`). Surefire's fork uses
> `hbase-surefire.argLine` (`-Xmx2200m -Xms1000m`, Parallel GC on JDK 8); the probe prints the JVM arguments and GC
> names (`ENV` line). Surefire counts are read, not Maven's exit code.
"""

A2 = """> **Amendment A2 (stage-4 audit, 2026-12-08, before any reading): the unit procedure as run** (`harness/TestLruSetMaxSizeCap.java`,
> tags `IOTests`, `SmallTests` as filed). The probe prints readings (`ENV`, `ROW`, `POST`, `TB`, `PCTRL`, `DONE`); the
> bands of A4 are applied by `harness/analyze.py`, not by assertions.
> 1. `b` (the filed `nextBlockHeap`) is measured as the size delta of one insert into a probe cache (exact, the same
>    for every block: same key name, same payload).
> 2. `fullCacheShrink()`: first a **discarded warm-up arm `W1`** (the `r = 0.50` procedure, heap readings and load
>    included), then `r` = 1.00, 0.98, 0.75, 0.50, 0.25, 0.10 on fresh caches (thread off), each filled per B2c and
>    read before/after `setMaxSize((long)(r·M))`: `S0`, `S1`, `acceptableSize()`, `getMaxSize()`, eviction runs and
>    evicted blocks, `getBlockCount()`, `isEvictionInProgress()` before the call.
> 3. **Heap (moved from "optional" to banded):** for `r = 0.50` the live heap is read right before and right after
>    `setMaxSize` as the sum over heap pools of `MemoryPoolMXBean.getCollectionUsage()` after
>    `System.runFinalization()` + `System.gc()` three times (200-ms sleeps). This reading is TLAB-free (order-26
>    lesson); `getHeapMemoryUsage().getUsed()` is printed for reference only.
> 4. **Post-shrink load (new, tests B1's second sentence in the unit tier):** after the `r = 0.50` readings, 3,200 fresh
>    blocks (2 × M) are inserted into the same thread-off cache, reading `getCurrentSize()` after each insert.
> 5. `boundary()`: 70 % caches, `r = 0.71` (plus the 1-s re-read) and `r = 0.705`, as filed.
> 6. `asyncThread()`: eviction thread on; the cache is filled to **0.94 × M** (not to 0.99 × M: the thread's own 10-s
>    wake-up would otherwise evict a 0.99 fill to 0.95 × M before the resize and break the control below). Five
>    **treatment** trials `M' = M/2` (check true) and five **control** trials `M' = floor(S0/0.97)` (check false, but
>    `S0 > minSize(M')`, so only the 10-s wake-up can evict) at fixed phases 500, 2,500, 4,500, 6,500, 8,500 ms after the
>    thread enters `run()`; `getCurrentSize()` is polled every 10 ms for up to 15 s until `S ≤ minSize(M')`.
> 7. `insertControl()` (B2e step 4) is its own `@Test` method. Every cache is closed with `clearCache()` + `shutdown()`;
>    `shutdown()` of a thread-less cache throws `NullPointerException` (`evictionThread` is null, `:1198`), which is
>    caught and logged as `SHUTDOWN_NPE`.
"""

A4 = """> **Amendment A4 (stage-4 audit, 2026-12-08, before any reading): frozen unit bands and verdict words** (`analyze.py unit`;
> checked on synthetic known-answer inputs before the freeze). `acc`, `min` = the probe's `acceptableSize()` and
> `floor(M' × 0.95f)` after the call; `b` from A2.1.
> - **Validity (U-V):** every method printed `DONE`; every fill has 0 eviction runs, 0 evicted, 0 failed inserts; full
>   fills `acc0 - b < S0 ≤ acc0`; 70 % fills `floor(0.70·M) ≤ S0 < floor(0.70·M) + b`; threaded fills evicted 0.
> - **Positive control (U-PC):** `insertControl` final `S ≤ acc(M/2)` and the maximum after any insert `≤ acc(M/2)`.
> - **Gate (U-G):** `r = 1.00`: 0 runs, 0 evicted, `S1 = S0`. `r = 0.71`: check false, 0 runs, `S1 = S0`, unchanged 1 s later.
> - **Shrinks (U-S):** `r` = 0.98, 0.75, 0.50, 0.25, 0.10 and 0.705: exactly 1 run and `min - b < S1 ≤ min`; full-cache
>   evicted blocks = `ceil((S0 - min)/b) ± 1`.
> - **Heap (U-H1):** `r = 0.50`: heap drop / (`S0 - S1`) in [0.85, 1.15].
> - **Post-shrink load (U-P1):** maximum size after any insert `≤ acc`, every insert that ran an eviction left `S ≤ min`,
>   at least one such insert, 0 failed inserts.
> - **Async (U-A):** treatment: check true and `S ≤ minSize(M')` within 1,000 ms in 5 of 5 trials; control: check false
>   and the drop later than 1,000 ms in 5 of 5 trials (the 10-s wake-up).
>
> **Verdict words (unit):** validity or the positive control fails → **Invalid** (discard; B2g last row). Any
> full-cache or `0.705` shrink with 0 runs or `S1 > acc` → **Refuted** (B2g row 3). Heap ratio < 0.5 → **Not confirmed**
> (accounting capped, real heap not freed). Otherwise any band missed (gate, `min < S1 ≤ acc`, evicted count, heap
> ratio, post-shrink above `acc` but within `1.2 × acc` — above `1.2 × acc` is Refuted —, a slow treatment = B2g row 5,
> a fast control) → **Partial — caps** (does not settle the tier, tier rule 2026-12-07). All bands met →
> **Confirmed — caps** (B2g rows 1 and 2, the async row's "< 1 s" and the positive control).
"""

A1c = """> **Amendment A1 (stage-4 audit, 2026-12-08): environment for the cluster tier.** No source build and no `mvn install`:
> the run uses a copy of the node's built distribution `/mydata/jingsong-s4-hbase/hbase-2.6.7` (built 2026-12-07 with
> `-Dhadoop.profile=3.0`, `environment.md` §3) at `$R/cluster/hbase`; `HB` below means that copy. The tuner is compiled
> with `javac -cp "$HB/lib/*"` (`hbase classpath` is not needed) and put on the classpath with
> `HBASE_CLASSPATH=$R/cluster/tuner/verify-tuner.jar` instead of being copied into `lib/`. SSH to localhost fails on
> these nodes, so `start-hbase.sh`/`stop-hbase.sh` are replaced by `hbase-daemon.sh start zookeeper|master|regionserver`
> and `hbase master stop --shutDownCluster` + `hbase-daemon.sh stop zookeeper`, waiting for each JVM pid to exit; `jps`
> is replaced by `ps -eo user,pid,comm | awk '$3=="java"'`. `bin/hbase` adds `-XX:+UseConcMarkSweepGC` on JDK 8 when
> `HBASE_OPTS` is unset (`bin/hbase:158-170`), which conflicts with `-XX:+UseParallelGC`, so `HBASE_OPTS=-XX:+UseParallelGC`
> is set explicitly; `HBASE_HEAPSIZE=1g` gives ZooKeeper and the PE clients a 1-GiB heap (the shipped default is 30 GiB
> per JVM); the master and RegionServer options are as filed (`-Xms1g -Xmx1g`; `-Xms4g -Xmx4g -XX:+UseParallelGC`, plus
> a GC log). Directories: `$R/cluster/data/{hbase,wal,tmp,zk}`, logs and pids under `$R/cluster/{out,pids}`.
"""

A5 = """> **Amendment A5 (stage-4 audit, 2026-12-08, before any reading): the cluster procedure as run** (`harness/cluster-run.sh`).
> 1. Site file as B3a plus: `hbase.wal.provider=filesystem`, `hbase.regionserver.region.split.policy=DisabledRegionSplitPolicy`,
>    `hbase.regionserver.compaction.enabled=false`, `hbase.hstore.blockingStoreFiles=200`. **No major compaction**
>    (replaces B3c's `major_compact`): with compactions and splits off no HFile or region changes during the steps, so
>    no block of a closed file is invalidated between readings. Logging: `LruBlockCache` TRACE (eviction start/completion
>    lines), `HeapMemoryManager` DEBUG. Default `hfile.block.cache.policy` (`LRU` → `LruBlockCache`).
> 2. Start (step 2), load 3,000,000 rows (`--valueSize=1000 --presplit=4 sequentialWrite 1`), `flush 'TestTable'`, then
>    one warm scan (`scan 1 --rows=3000000 --caching=500`). The JMX sampler runs **every 1 s** (not 2 s) from before the
>    load to the end of Phase B.
> 3. Idle 30 s, a JMX reading and heap readings (`pre`). **Phase A**: for `f` = 0.40 (control), 0.30, 0.20, 0.10: a JMX
>    reading, write `f`, wait for the `Setting block cache heap size` line, wait 25 s, a JMX reading, heap readings
>    (`jcmd GC.run` twice, `GC.heap_info`, `jstat -gc`, `GC.class_histogram` with its `Total` line), and the RS-log
>    slice since the write. The heap readings after the `0.40` control are the baseline of the `0.30` step.
> 4. Write 0.40 (`B-0.40`), start the scan loop, and **Phase B**: 0.40, 0.30, 0.20, 0.10 for 120 s each; then the loop
>    is stopped (stop file, the PE JVM killed), one more reading 15 s later, and the daemons are stopped.
> 5. **Positive control**: restart on the same table with `hfile.block.cache.size=0.10` and no range or tuner keys, one
>    warm scan, JMX samples until 300 s after the scan start, heap readings, stop.
> 6. B3f's "before shrink: `blockCacheSize ∈ [0.95, 0.99]·M0`" is corrected: after more than 10 s idle the eviction
>    thread's wake-up trims the cache to `≤ minSize(M0)` (A3), so the band is `[minSize(M0) - BC, acc(M0)]`.
> 7. B3c's "`H ≈ 3.8 GB`, `M0 ≈ 1.5 GB`" is replaced by the read values: `H` = JMX `HeapMemoryUsage.max` of the
>    RegionServer, `M0 = (long)(H × 0.4f)`.
"""

A6 = """> **Amendment A6 (stage-4 audit, 2026-12-08, before any reading): frozen cluster bands and verdict words** (`analyze.py
> cluster`; checked on synthetic known-answer inputs before the freeze). `acc(X) = floor(X × 0.99f)`,
> `min(X) = floor(X × 0.95f)`; `M(f) = (long)(H × f)`.
> - **Validity (C-V):** start reading has `H`; `Allocating BlockCache` (not AdaptiveLRU) and `Starting, tuneOn=true`
>   logged; before the shrink `size + free` within 0.1 % of `(long)(H × 0.4f)` (then `M0 := size + free`, since the JMX
>   `H` may differ slightly from the RegionServer's own `maxHeapSize`) and `size ∈ [min(M0) - BC, acc(M0)]`. Each step
>   `f` has exactly one resize line, within 0.1 % of `(long)(H × f)`; its logged value is `M(f)` for every band (C-A0);
>   a missing resize line is B3g row 5 (setup, **Not confirmed**).
> - **Control 0.40 (C-N1):** `blockCacheEvictionCount` and `blockCacheSize` unchanged; no eviction-start line with a
>   positive amount; any resize line names `M0`.
> - **Steps 0.30, 0.20, 0.10:** (C-A1) the first eviction-start line with a positive amount after the resize line is at
>   most 1.0 s after it; a step whose previous eviction-start line is 9.8–10.3 s earlier is *ambiguous* (could be the
>   10-s wake-up); at least one unambiguous step must meet the 1.0 s. (C-A2) 25 s later `size ≤ min(M(f)) + 65,536` and
>   `size + free = M(f)`. (C-A3) `blockCacheEvictionCount` rose. (C-H1) the histogram `[B` bytes fall by
>   `[0.90, 1.10] × D`, `D` = `size` before − `size` after (JMX). (C-H2) live `HFileBlock`-family instances /
>   `blockCacheCount` in [0.95, 1.10] (`LruCachedBlock` recorded).
> - **Phase B (C-B):** every 1-s sample between the `B-start` and `B-end` marks, with `Mcur = size + free` of the same
>   sample: `size ≤ acc(Mcur) + FEW` and `size ≤ 1.2 × acc(Mcur)` (the hard limit, = 1.188 × Mcur). Transition rule: a
>   sample that violates this but equals (within 15,483 B) the `total` of an eviction-start line ≤ 1 s after a resize
>   line is a snapshot taken inside the resize's own eviction and is recorded, not banded. Every eviction-start `total`
>   in Phase B (except those ≤ 1 s after a resize) `≤ acc(M in force) + FEW + 5,243 B`. Hard-limit refusals (TRACE
>   `has exceeded acceptable size`) = 0.
> - **Positive control (C-PC):** `size + free` within 0.1 % of `(long)(H × 0.1f)`, no resize line, tuner off; every sample `≤ acc + FEW`
>   and `≤ 1.2 × acc`; the maximum sample `≥ min - BC` (the cap was reached); the final idle reading `≤ min + 65,536`.
>
> **Verdict words (cluster):** validity fails → **Not confirmed** (B3g row 5). Positive control fails → **Invalid**
> (B3g row 6, discard). A step's plateau above `acc(M(f))` 25 s after the resize while idle, or a non-transition Phase-B
> sample above `1.2 × acc(Mcur)` → **Refuted** (B3g row 4). A step's `[B` ratio < 0.5 → **Not confirmed** (B3g row 3:
> accounting drops, heap does not). Any other band missed (eviction start > 1 s after every resize = B3g row 2, all
> steps ambiguous, plateau between `min + 64 KB` and `acc`, a `[B` or count ratio out of band, a Phase-B allowance,
> a refusal, the control evicting) → **Partial — caps** (does not settle the tier). All bands met → **Confirmed — caps**
> (B3g row 1 and the positive-control row).
"""

def ins(before, block):
    global s
    assert s.count(before) == 1, before
    s = s.replace(before, block + "\n" + before, 1)

ins("**A4. Other consumers.**", A3)
ins("**B2b. Knobs.**", A1u)
ins("**B2f. Predictions.**", A2)
ins("**B2h. Controls.**", A4)
ins("**B3b. Knobs.**", A1c)
ins("**B3f. Predictions**", A5)
ins("**B3h. Controls.**", A6)
open(P, 'w').write(s)
print("amended", P)

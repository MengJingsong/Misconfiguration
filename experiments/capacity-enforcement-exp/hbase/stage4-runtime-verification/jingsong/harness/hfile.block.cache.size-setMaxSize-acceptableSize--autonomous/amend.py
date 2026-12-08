#!/usr/bin/env python3
"""Writes the dated audit amendments A1-A6 (2026-12-08) into ../case-amended.md (a copy of case-as-filed.md)."""
import os, sys
P = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'case-amended.md')
s = open(os.path.join(os.path.dirname(P), 'case-as-filed.md')).read()

def after(anchor, text):
    global s
    i = s.index(anchor)
    assert s.count(anchor) == 1, anchor
    j = i + len(anchor)
    s = s[:j] + '\n' + text.strip('\n') + '\n' + s[j:]

A1 = r"""
> **A1 (2026-12-08, stage 4; runbook only, B2f/B3f unchanged). Node, copies and build.** Run on node `pc99`
> under the node lock (`/mydata/s4/NODE-LOCK`, owner `jingsong-hbase-s4 o25`); everything under
> `R=/mydata/jingsong-s4-hbase/hfile.block.cache.size-setMaxSize-acceptableSize-run1/`. JDK 8 (`/usr/lib/jvm/java-8-openjdk-amd64`,
> exported in every shell), Maven 3.6.3 online, `hadoop` off `PATH`. **No `mvn install` and no full build** (the filed
> commands would overwrite the shared `~/.m2` and the node's build): the source copy is made with
> `experiments/capacity-enforcement-exp/hbase/stage4-runtime-verification/jingsong/copy-source.sh pc99:$R/src`, the probe is copied to
> `$R/src/hbase-server/src/test/java/org/apache/hadoop/hbase/io/hfile/TestAdaptiveLruSetMaxSizeCap.java`, and it runs with
> `mvn -B -pl hbase-server test -Dtest=TestAdaptiveLruSetMaxSizeCap -Dhadoop.profile=3.0 -DfailIfNoTests=false -Dsurefire.failIfNoSpecifiedTests=false`
> (the other modules resolve as 2.6.7 from `~/.m2`). Script: `harness/unit-run.sh precheck|run`. The surefire fork is
> `-Xmx2200m -Xms1000m`, Parallel GC on JDK 8 (no GC flag in `hbase-surefire.argLine`); the probe prints the JVM
> arguments and collector names (`ENV` line). Surefire counts (Tests run / Failures / Errors) are read, not Maven's exit code.
> The cluster tier uses a copy of the node's built distribution (`cp -a /mydata/jingsong-s4-hbase/hbase-2.6.7 $R/cluster/hbase`,
> which has `lib/hbase-mapreduce-2.6.7-tests.jar`, so `hbase pe` is available); `/mydata/s4u` and `/mydata/s4c` are replaced by
> `$R/src` and `$R/cluster` (see A5).
"""

A2 = r"""
> **A2 (2026-12-08, stage 4; runbook only, B2f unchanged). The probe as run** (`harness/TestAdaptiveLruSetMaxSizeCap.java`).
> - One class, `@Tag(IOTests) @Tag(MediumTests)`, two ordered tests: `caseA` (Test A) then `caseB` (Test B).
> - **Warm-up arm.** Before K0, `caseA` runs the whole K4 procedure once (tag `W1`: fill, heap reading, `setMaxSize(M0/4)`,
>   heap reading, post-shrink load); its readings are printed and **not banded**. Every heap reading is
>   `System.runFinalization(); System.gc(); sleep 200 ms` three times, then `MemoryMXBean` heap used.
> - **Readings, not assertions.** Each case prints one line (`ROW <K>`, `POST <K>`, `TB <arm><i>`) with every B2d accessor;
>   the frozen bands of A4 are applied by `harness/analyze.py unit` (checked on known-answer inputs before the freeze). The
>   test fails only on an unexpected exception.
> - **Shutdown.** `LruAdaptiveBlockCache.shutdown()` calls `this.evictionThread.shutdown()` without a null check
>   (`LruAdaptiveBlockCache.java:1343`), so it throws `NullPointerException` for a cache built with `evictionThread=false`
>   (all of Test A). The probe calls `clearCache()` and then `shutdown()` inside `try/catch (NullPointerException)` and
>   prints `SHUTDOWN_NPE` (the scheduled statistics pool is shut down before the NPE, so the cache becomes unreachable).
> - `M'` values: K1 `ceil(F/0.99) + 2b`, K2 `floor(F/0.99) - 2b`, K3 `M0/2`, K4 `M0/4`, K5 `(long)(0.05 x M0)` = 3,355,443,
>   K6 `2 x M0`, with `b = (F - getOverhead()) / n`.
> - **Test B phases are fixed, not random:** the sleep between the end of the fill and `setMaxSize` is 0.5, 2.5, 4.5, 6.5,
>   8.5 s in trials 1-5 of each arm (treatment `M0/2`, control `floor(F/0.97)`), so the control's expected delays
>   (about 9.5, 7.5, 5.5, 3.5, 1.5 s minus the fill time) cover the 10-s loop deterministically. Each trial prints its phase
>   since the eviction thread entered `run()`. Each cache is cleared and shut down after its trial.
"""

A3 = r"""
> **A3 (2026-12-08, stage 4; audit, before any reading). Every retained copy, the exact relations, float arithmetic and the
> noise allowances.** Nothing here changes the claim or a filed band; it states what the bands rest on.
> - **Float arithmetic.** `maxSize * acceptableFactor`, `maxSize * minFactor`, `(long)(maxHeapSize * blockCacheSize)`
>   (`HeapMemoryManager.java:396`) and `(long)(heapMax * cachePercentage)` (`MemorySizeUtil.java:327`) are `long x float`
>   products evaluated in float. With `H = 2^31` the cache maxima are therefore `M(0.4) = 858,993,472`, `M(0.3) = 644,245,120`,
>   `M(0.2) = 429,496,736`, `M(0.1) = 214,748,368` (not 858,993,459 / 644,245,094 / 429,496,729 / 214,748,364 as in B3f), and
>   `minS(t) = floor(M(t) x 0.95f)` = 816,043,776 / 612,032,832 / 408,021,888 / 204,010,944. B3f's "Each resize line must
>   report `t x H` exactly (floor)" means these float values. The bands use the same Java expressions (`analyze.py`).
> - **Unit, copies per cached block:** the `byte[65536]` (65,552 B), the `HeapItem`, the `BlockCacheKey`, the `LruCachedBlock`
>   and its `ConcurrentHashMap` node. `asReferencedHeapBlock` returns the same object (`buf.retain()`) for a non-`HFileBlock`
>   (`LruAdaptiveBlockCache.java:467-477`), so there is no second payload copy. `evict()` holds its victims in a local
>   `LruCachedBlockQueue` only while it runs. The test holds no item reference. So the real heap per evicted block equals the
>   accounted `b` within about 0.2 %; the filed ±15 % (about ±7 MB at K4) is the allowance for GC/JVM noise after the forced
>   GCs, taken after the warm-up arm (A2).
> - **Unit, exact source relations (recorded, not banded):** a single eviction frees whole blocks from the single-access bucket
>   until `freed >= bytesToFree = F - minSize'` (`:755-756`, `:839-848`, `:904-912`), so `evicted = ceil((F - minP)/b)` and
>   `sizeAfter = F - evicted x b`, which lies in `(minP - b, minP]`, inside the filed band. `getEvictionCount()` counts every
>   `evict()` call, including one that frees nothing (`stats.evict()` in `finally`, `:860`).
> - **Cluster, copies per cached block:** the on-heap deep clone made at insert (`HFileBlock.deepCloneOnHeap`, `:2214-2218`:
>   one `byte[]` of the block's limit plus `HFileBlock`, `SingleByteBuff`, `HeapByteBuffer`; the `HFileContext` is shared but
>   counted per block in `heapSize()`, `:719-727`), the `LruCachedBlock`, the `BlockCacheKey` and the map node. The pooled
>   direct buffer the block was read into goes back to the pool and is not kept by the cache. Index and bloom blocks are
>   cached the same way and are counted in `blockCacheCount`. With the clients stopped no RPC holds a block, so evicted blocks
>   are garbage at the next full GC. Root index and file info held by open readers are outside the cache and do not change
>   between steps. Allowance for RegionServer idle churn after two forced full GCs: the filed ±15 % of the predicted drop
>   (at least ±30 MB).
> - **Cluster, the 10-s loop.** The eviction thread logs the TRACE `eviction started` line at **every** wake, also with
>   nothing to free (negative `Attempting to free`), because the log comes before the `bytesToFree <= 0` return
>   (`:759-765`). The INFO `BlockCache evicted (MB)` line is printed only at a wake at least 10 s after the previous printed
>   one (`:1055`, `:1111`); a wake by `notifyAll` (line 443) prints none and restarts the 10-s wait. So the eviction started by
>   a resize is the first `eviction started` line after the `Setting block cache heap size` line with a **positive** amount,
>   and one that falls 9.9-10.5 s after the previous `eviction started` line cannot be told from the periodic wake
>   (ambiguous step).
> - **Cluster, JMX staleness.** Hadoop metrics JMX values are cached up to 10 s, so a plateau is read 25 s after the resize
>   line (A5); the TRACE `eviction completed; ... total=` line is the live value (2-decimal MiB, ±5.3 KB) and is recorded.
> - **Cluster, overhead and block allowances.** `OV` = 1 MiB for the cache's fixed `overhead` (about 0.6-0.7 MiB at
>   `M(0.4)`: 15,729 map entries plus fixed parts, `:1201-1206`); one cached data block `BC` = 70,000 B (64 KiB plus one
>   1.05 KB cell, header and object overhead).
"""

A4 = r"""
> **A4 (2026-12-08, stage 4; before any reading). Frozen unit bands and verdict words** (`analyze.py unit`; `b`, `ov`, `F`,
> `minP = floor(M' x 0.95f)`, `accP = floor(M' x 0.99f)` from each `ROW`). Claim-needed bands:
> - **Validity (else Not confirmed):** surefire `Tests run: 2, Failures: 0, Errors: 0`; both `DONE` lines; for every K:
>   no eviction, eviction run or failed insert during the fill, `F` in `[floor(0.94 M0), floor(0.94 M0) + b)`, `F - ov = n x b`.
> - **U-B1 (K0, K1, K6):** `F <= accP`, `evRuns = 0`, `evicted = 0`, `sizeAfter = F`, `getMaxSize() = M'`.
> - **U-B2 (K2-K5):** `F > accP`, `evRuns = 1`, `sizeAfter` in `[minP - b, minP + ov + b]`, `getMaxSize() = M'` (B2f's band
>   for each of K2-K5; K3's "31.88 MB" and K4/K5's "same band" are `minP`). The exact count of A3 is recorded.
> - **U-B4 (K4 heap):** heap drop in `[0.85, 1.15] x (F - sizeAfter)` and `>= 0.6 x (F - sizeAfter)` ("about 47 MB (±15 %)"
>   is `F - sizeAfter`).
> - **U-B5 (K4 post-shrink load):** max size after any insert `<= accP + b`; every reading after an insert that ran an
>   eviction `<= minP + ov + b`; `failIns = 0`; at least one eviction (the load went past the limit).
> - **U-B6 (Test B):** treatment: all 5 fire and reach the target in `< 1000 ms`; control: none fires, all 5 reach the
>   target within 10,500 ms (one 10-s wait plus allowance), and at least 3 of 5 take `> 1000 ms`.
> - **Verdict words.** All bands met → **Confirmed — caps** (B2g rows 1, 2 and the Test B treatment/control row). A B2g
>   refuting row → **Refuted**: K2-K5 with no eviction run or `sizeAfter > accP + b` (does not cap); K1 evicts (boundary);
>   K4 heap drop `< 0.6 x` freed (real heap); post-load max `> 1.2 x accP` (later inserts); at least 3 of 5 treatment delays
>   `> 1 s` (the "immediate" part; effect `caps` if that is the only refuting row, else `does not cap`). Any other band
>   missed → **Partial** (does not settle, tier rule). Setup invalid → **Not confirmed**.
"""

A5 = r"""
> **A5 (2026-12-08, stage 4; runbook only, B3f claim unchanged). Cluster runbook as run** (`harness/cluster-run.sh all`).
> - **Paths:** `$R/cluster/{hbase,conf,data,out,tuner,pids}`, target file `$R/cluster/bc-target`; data
>   (`hbase.rootdir`, `hbase.wal.dir`, `hbase.tmp.dir`, ZooKeeper data dir) under `$R/cluster/data`; logs under
>   `$R/cluster/out/{main,pc}`.
> - **Daemons:** `hbase-daemon.sh start zookeeper|master|regionserver` (ssh to localhost fails, so no `start-hbase.sh`); stop
>   with `hbase master stop --shutDownCluster` and `hbase-daemon.sh stop zookeeper`, waiting for each JVM pid; no `jps`
>   (process checks with `ps -eo user,pid,comm | awk '$3=="java"'`); `jcmd` from JDK 8.
> - **hbase-env.sh** as B3a plus `HBASE_OPTS="-XX:+UseG1GC"`: with `HBASE_OPTS` unset, `bin/hbase:158-170` adds
>   `-XX:+UseConcMarkSweepGC` on JDK 8, which conflicts with the RegionServer's `-XX:+UseG1GC`. The RegionServer also gets a
>   GC log (`-Xloggc`, `-XX:+PrintGCDetails`). `HBASE_CLASSPATH` is the tuner jar.
> - **Tuner jar:** `javac -cp "$H/lib/*"` (B3a's `hbase classpath` returns only the shaded client, which lacks
>   `HeapMemoryTuner`).
> - **hbase-site.xml** as B3a plus: `hbase.wal.provider=filesystem` (local FS); `hbase.regionserver.region.split.policy=
>   org.apache.hadoop.hbase.regionserver.DisabledRegionSplitPolicy`, `hbase.regionserver.compaction.enabled=false` and
>   `hbase.hstore.blockingStoreFiles=200`, so no split or compaction changes the HFiles or the cache during the steps.
>   Default ports (free on `pc99`).
> - **log4j2:** B3a's TRACE logger for `LruAdaptiveBlockCache`, plus DEBUG for `HeapMemoryManager` (its `No changes made by
>   HeapMemoryTuner` line is the negative control's tuner evidence).
> - **Sampler:** `harness/jmxread.py --loop 1` (sub=Server `blockCacheSize/FreeSize/Count/EvictionCount`, sub=Memory
>   `tunerDoNothingCounter`, `aboveHeapOccupancyLowWaterMarkCounter`, `java.lang:type=Memory` heap max/used), one line per s.
> - **Sequence:** start; load (`pe --nomapred --rows=1500000 --valueSize=1000 --presplit=4 sequentialWrite 1`), flush; fill
>   (`pe --nomapred --rows=1500000 scan 1`); idle 30 s; negative control 15 s (target 0.4); P0.4 readings; for t in 0.3,
>   0.2, 0.1: `jcmd GC.run`, write t, wait for the resize line, **25 s** (JMX cache, A3), JMX reading, RS log lines since the
>   write, then `GC.run` twice, `GC.heap_info`, `GC.class_histogram` (full file kept; excerpt keeps the `Total` line); at
>   0.1 the same scan, idle 25 s, reading; growth to 0.4, 25 s, reading (the optional growth scan is not run); stop.
> - **Positive control (step 10):** the cluster is restarted on the **same loaded table** (no data wipe, no reload) with
>   `hfile.block.cache.size=0.1` and target 0.1; scan; idle 30 s; readings; stop. Same HFiles, same workload, cap set at
>   construction.
"""

A6 = r"""
> **A6 (2026-12-08, stage 4; before any reading). Frozen cluster bands and verdict words** (`analyze.py cluster`; `M(t)`,
> `minS(t)`, `acc(t) = floor(M(t) x 0.99f)` as in A3 from the RegionServer's `HeapMemoryUsage.max = H`; `OV`, `BC` as in A3).
> - **Validity (else Not confirmed):** `H = 2,147,483,648`; `Allocating BlockCache size=819.20 MB`, `Starting, tuneOn=true`,
>   size + free = `M(0.4)`; the fill reached the limit (a sample `>= minS(0.4)` during the fill and blocks evicted by P0.4);
>   every step has a `Setting block cache heap size` line (else the B3g "tuner did not act" row).
> - **Negative control (else controls fail → Not confirmed):** in the 15-s window no resize line, no positive eviction
>   start, at least 2 `No changes made` lines; P0.4 size in `[minS(0.4) - BC, minS(0.4) + OV]`, size + free = `M(0.4)`.
> - **Each step t = 0.3, 0.2, 0.1:** resize line value `= M(t)`; the first positive eviction start `<= 1000 ms` after the
>   resize line; plateau (JMX, 25 s) `<= minS(t) + OV` and size + free `= M(t)`; heap after GC: `B0 - B(t)` within
>   ±15 % of `0.95 x (M(0.4) - M(t))`; live `LruCachedBlock` count: `(L(t)/L(0.4)) / (minS(t)/minS(0.4))` in `[0.95, 1.05]`
>   and within `max(10, 1 %)` of JMX `blockCacheCount`. Timing over the steps: at least 2 unambiguous (A3) steps, all of
>   them `<= 1 s`.
> - **Post-shrink scan at 0.1:** the maximum of the 1-s samples in the scan window and of every `eviction started ...
>   total=` value `<= 1.2 x acc(0.1)` (B1's hard bound), with at least one positive eviction (load past the limit); after
>   25 s idle the size `<= minS(0.1) + OV`. Recorded: the maximum against `acc(0.1) + 16 BC` ("a few blocks"), refusals.
> - **Growth (else controls fail):** one resize line `= M(0.4)`, no positive eviction, size unchanged within `BC`.
> - **Positive control (else controls fail):** `Allocating BlockCache size=204.80 MB`, no resize line, a positive eviction
>   during the scan, plateau `<= minS(0.1) + OV` and within `OV + BC` of the main run's 0.1 plateau after its scan.
>   Recorded only: the positive control's heap after GC against `B0 - 612 MB` (different JVM).
> - **Verdict words.** All met → **Confirmed — caps**. A refuting B3g row → **Refuted**: a plateau above `acc(t) + 16 BC`
>   25 s after a resize (does not cap); an unambiguous step whose eviction starts `> 1 s` after the resize, or no positive
>   eviction after a resize line (the "immediate" part; effect `caps` if that is the only refuting row); heap drop `< 0.6 x`
>   predicted (real heap; does not cap); a scan sample `> 1.2 x acc(0.1)` (hard limit; does not cap). Validity or
>   controls failing → **Not confirmed**. Any other band missed → **Partial**.
"""

after("- JVM: the surefire default `-Xmx2200m -enableassertions` (`pom.xml:728`, `:739`). The test calls `System.gc()`, so do not add `-XX:+DisableExplicitGC`.\n", A1)
after("and grep `CASE`.\n", A2)
after("plus fixed parts come to about 60 KB.\n", A3)
after("| Fill evicts (`evRuns > 0` before resize) | Setup wrong (fill exceeded 0.99 x M0): not confirmed, redo with a lower fill |\n", A4)
after("    - set `hfile.block.cache.size=0.1` and `bc-target` = 0.1;\n    - repeat steps 1–4 and 9; record the plateau after the scan.\n", A5)
after("| Positive control plateau ≈ the 0.1 step plateau | Same workload binds a cap set at construction to the same level: confirms that the resize level equals the static level |\n", A6)
open(P, 'w').write(s)
print('written', P)

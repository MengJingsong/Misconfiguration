# hbase.regionserver.global.memstore.size.lower.limit — verification solution  <!-- file: cases/hbase.regionserver.global.memstore.size.lower.limit-isAboveLowWaterMark-globalMemStoreLimitLowMark--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | [`RegionServerAccounting.java:98`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RegionServerAccounting.java#L98) (inside `setGlobalMemStoreLimits`, on-heap branch `if (this.memType == MemoryType.HEAP)` at line 96). Line 98 is not itself a comparison: it re-derives the low water mark `globalMemStoreLimitLowMark = globalMemStoreLimit * globalMemStoreLimitLowMarkPercent` when the heap-memory tuner moves the global limit. The check that consumes that value, used here as the main enforcement point (and for the file name), is [`RegionServerAccounting.java:195`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RegionServerAccounting.java#L195) in `isAboveLowWaterMark`: `if (getGlobalMemStoreHeapSize() >= globalMemStoreLimitLowMark)`. |
| Pinned source | `rel/2.6.7` |
| Session / date | autonomous agent, 2026-12-07 |
| Estimate | `positive`: the low mark (global memstore limit × `hbase.regionserver.global.memstore.size.lower.limit`, recomputed at line 98 whenever the tuner changes the limit) is the threshold at which the MemStoreFlusher starts flushing the largest region, again and again, until the RegionServer's accounted memstore heap size is back under it. Memstore heap usage therefore tops out at about the low mark plus whatever is written while a flush runs. The hard ceiling stays at the high mark (`hbase.regionserver.global.memstore.size`), where writes are blocked. |
| Ground | — |

## A. Constraint trace

**A1. The constraint.**
- Name: `hbase.regionserver.global.memstore.size.lower.limit` (configuration key). It is declared as
  [`MemorySizeUtil.java:44-45`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/io/util/MemorySizeUtil.java#L44-L45)
  `MEMSTORE_SIZE_LOWER_LIMIT_KEY`. Its `hbase-default.xml` entry is
  [`hbase-default.xml:322-332`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-common/src/main/resources/hbase-default.xml#L322-L332), with an empty value on purpose.
- Kind and unit: a float fraction of the global memstore limit, not of the heap.
- Default: the Java constant `DEFAULT_MEMSTORE_SIZE_LOWER_LIMIT = 0.95f` (`MemorySizeUtil.java:55`).
  The XML value is empty, so `conf.get(...)` returns null and the code takes this path (`MemorySizeUtil.java:200-229`):
  - If the key is set: `Float.parseFloat`. A value above 1.0 is clamped to 1.0 with an ERROR log (lines 203-210).
    Values ≤ 0 are not rejected. They give a low mark ≤ 0, so the RegionServer is always "above the low mark".
  - If the key is not set and the memstore is on-heap (`honorOldConfig = true`, `RegionServerAccounting.java:60`):
    the deprecated `hbase.regionserver.global.memstore.lowerLimit` (`MemorySizeUtil.java:46-47`) is read as a
    fraction of the heap and divided by the upper fraction (lines 213-226).
  - Otherwise 0.95.
- The low mark has two other inputs:
  - `globalMemStoreLimit`. At startup it comes from `MemorySizeUtil.getGlobalMemStoreSize` (`MemorySizeUtil.java:232-252`), that is:
    - `hbase.regionserver.global.memstore.memory.size` (absolute bytes, used when the resulting fraction is in (0, 0.8]), else
    - `hbase.regionserver.global.memstore.size` (fraction of max heap, default 0.4, `MemorySizeUtil.java:160-194`), or
    - `hbase.regionserver.offheap.global.memstore.size` (MB) for an off-heap memstore.
  - At runtime the HeapMemoryManager tuner overwrites `globalMemStoreLimit` through line 97
    (`HeapMemoryManager.java:400,408` → `MemStoreFlusher.java:835-837` → `RegionServerAccounting.java:95-99`),
    and the tuner is bounded by `hbase.regionserver.global.memstore.size.min.range` / `.max.range`
    (`HeapMemoryManager.java:55-58,137-164`).
- How it is set: in `hbase-site.xml` on the RegionServer. It is read once, in the `RegionServerAccounting`
  constructor (`RegionServerAccounting.java:59-60`), which `HRegionServer` builds at `HRegionServer.java:689`.
  `globalMemStoreLimitLowMarkPercent` is `final` (line 44), and neither `RegionServerAccounting` nor
  `HRegionServer.onConfigurationChange` (`HRegionServer.java:4028-`) reloads it. A change therefore needs a
  RegionServer restart; `update_config` has no effect on it.
- Reader: the HRegionServer process. It is also read by `DefaultHeapMemoryTuner` (`DefaultHeapMemoryTuner.java:417-418`) for its tuning decisions.

**A2. What it caps.** RegionServer JVM heap held by memstores: the cells of all regions (with MSLAB, which
is on by default, in 2 MB chunks) plus their index and object overhead. The code compares
`globalMemStoreHeapSize` (`RegionServerAccounting.java:37-39,125-127`) against `globalMemStoreLimitLowMark`.
`globalMemStoreHeapSize` is a `LongAdder` that every region updates on each write, through `HRegion.incMemStoreSize`
(`HRegion.java:1343-1350`). It is decremented only when a flush commits, through `HRegion.decrMemStoreSize` at
`HRegion.java:3019-3020`, so snapshots being flushed still count.
For an off-heap memstore, the same percent caps the off-heap data size (line 199) and the on-heap
overhead (line 203). This solution tests the default on-heap case, the branch that line 98 is in.

**A3. Mechanism.**
1. Startup: `RegionServerAccounting(conf)` sets `globalMemStoreLimitLowMark = (long)(globalMemStoreLimit * pct)`
   (`RegionServerAccounting.java:56-74`). `MemStoreFlusher`'s constructor logs
   `globalMemStoreLimit=…, globalMemStoreLimitLowMark=…, Offheap=…` (`MemStoreFlusher.java:130-136`).
2. Tuner: when `HeapMemoryManager` tuning is on (memstore and block-cache min/max ranges differ,
   `HeapMemoryManager.java:131-199`), each tune that passes the free-heap check calls
   `memStoreFlusher.setGlobalMemStoreLimit(newMemstoreSize)` (`HeapMemoryManager.java:400-408`). That call runs
   `setGlobalMemStoreLimits` (line 95), which sets the new high mark (line 97) and **recomputes the low
   mark at line 98** with the same percent. It then calls `reclaimMemStoreMemory()` (`MemStoreFlusher.java:837`).
   If the low mark were not recomputed, a shrunken limit would leave the old, larger low mark in place.
3. The check, [`RegionServerAccounting.java:195`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RegionServerAccounting.java#L195):
   `if (getGlobalMemStoreHeapSize() >= globalMemStoreLimitLowMark) return ABOVE_ONHEAP_LOWER_MARK;` else `NORMAL` (line 209).
   It is called from three places:
   - Every write RPC on a non-meta region calls `MemStoreFlusher.reclaimMemStoreMemory()` before applying the mutation
     (`RSRpcServices.java:672,1069,1235,3018`). When below the high mark, that method calls `isAboveLowWaterMark()` and,
     if the result is not NORMAL, calls `wakeupFlushThread()`, which queues `WAKEUPFLUSH_INSTANCE`
     (`MemStoreFlusher.java:779-783,383-387`). The writer is **not** blocked.
   - The `FlushHandler` threads (`hbase.hstore.flusher.count`, default 2) wake on that token or every
     `hbase.server.thread.wakefrequency` (10 s). If `isAboveLowWaterMark()` is not NORMAL, they call
     `flushOneForGlobalPressure(type)` (`MemStoreFlusher.java:322-345`). That method picks the region with the largest
     memstore heap size, preferring one without too many store files unless another is over twice as large
     (`MemStoreFlusher.java:150-291`). It logs `Flush of region … due to global heap pressure. Flush type=ABOVE_ONHEAP_LOWER_MARK,
     Total Memstore Heap size=…` (line 272) and flushes that region synchronously. Afterwards the handler queues another
     wake-up token (line 344), so it loops, one region at a time, until the size is below the low mark.
   - `notifyFlushRequest` uses it to tell the HeapMemoryManager listener which kind of flush occurred (`MemStoreFlusher.java:662-673`).
     `getFlushPressure` divides by it (line 219); that value is used only by the optional
     `PressureAwareFlushThroughputController`. The default flush controller is `NoLimitThroughputController`
     (`FlushThroughputControllerFactory.java:36-38`).
4. When the limit is reached, the outcome is background flushing only. Writes continue, so usage overshoots the low
   mark by the bytes written while a flush is in flight: a snapshot is not subtracted until the commit at
   `HRegion.java:3020`. If writes outpace flushing, usage climbs to the high mark (`isAboveHighWaterMark`, line 163).
   There `reclaimMemStoreMemory` blocks write RPCs (`MemStoreFlusher.java:713-778`, log line `Blocking updates: global
   memstore heapsize … is >= blocking …`) until usage is below the high mark again.
5. Bypass and overshoot:
   - meta-region writes skip reclaim (`RSRpcServices.java:671`);
   - an overshoot of one write RPC between crossing and the next check;
   - writes during a flush;
   - when no region is flushable (all flushing), the handler sleeps 1 s (lines 334-342);
   - a value ≤ 0 makes the check always true, which means continuous flushing, and a value > 1 is clamped to 1.0.

**A4. Other consumers.** Other things use RegionServer heap outside this check:
- The block cache (`hfile.block.cache.size`).
- RPC call queues and buffers.
- Scanner results.
- The MSLAB chunk pool. `hbase.hregion.memstore.chunkpool.maxsize`, default 1.0 (`MemStoreLAB.java:62-65`), sizes the pool
  to 0.9 × the global limit for data chunks (`ChunkCreator.java:92-104`). Chunks freed by a flush go back to the pool
  and stay live on heap (`ChunkCreator.java:390-399`), so after a flush the actual heap does not drop the way the
  accounted operand does. The pool keeps the *peak* number of chunks in use.

Other memstore flush triggers act on the same memory and must be neutralised in the tests:
- the per-region flush size `hbase.hregion.memstore.flush.size` (`HRegion.java:5225-5227`) and blocking at flush size ×
  `hbase.hregion.memstore.block.multiplier` (`HRegion.java:942,5106-5129`);
- the periodic flush (`hbase.regionserver.optionalcacheflushinterval`, disabled at ≤ 0, `HRegion.java:2640`);
- WAL-count-forced flushes (`hbase.regionserver.maxlogs`, `AbstractFSWAL.java:149,496`);
- the high mark.

**A5. Evidence beyond the source.**
- `hbase-default.xml:301-332`: the descriptions of `global.memstore.size` and `.lower.limit` ("before flushes are forced", default 95%).
- Existing unit tests: `hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/TestRegionServerAccounting.java`
  covers only the startup low mark. `TestHeapMemoryManager.java` uses a stub `FlushRequester`, so it does not check
  that the accounting low mark follows a tune (line 98).
- No external docs or JIRA were relied on.

## B. Verification solution

**B1. Claim under test.** With an on-heap memstore, a background flush for global pressure starts when the
RegionServer's accounted memstore heap size reaches `globalMemStoreLimitLowMark = L × p`, where
`p = hbase.regionserver.global.memstore.size.lower.limit` and `L` is the current global limit (including an `L`
set later by the heap-memory tuner via line 98). Flushes repeat until the size is below that value, so the
peak memstore heap (accounted, and the actual live heap it holds) rises and falls with `p`. Writes are
blocked only at `L`. The claim is wrong if:
- triggers occur at a size that does not track `L × p`;
- the peak does not change with `p`;
- after a tune, the low mark stays at the old `L × p`.

### B2. Unit tier

**B2a. Environment and build.** Use JDK 8 and Maven ≥ 3.5, building from a copy of the source tree on local disk
(`rsync -a <source>/ $WORK/hbase-2.6.7/`; never build in the shared tree).
```
cd $WORK/hbase-2.6.7
mvn -pl hbase-server -am install -DskipTests -Dhadoop.profile=3.0
```
Add one test class, `hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/TestLowWaterMarkProbe.java`, with
`@Tag(RegionServerTests.TAG) @Tag(MediumTests.TAG)` (JUnit 5, as in `TestMemStoreFlusher.java`).
It uses `HBaseTestingUtility` (`hbase-server/src/test/java/org/apache/hadoop/hbase/HBaseTestingUtility.java`), which
starts a mini HDFS, ZooKeeper and HBase inside the test JVM. Run with the default surefire heap, `-Xmx2200m`
(`pom.xml:728`). The test data goes to `hbase-server/target/test-data` on local disk.

**B2b. Knobs.**
- Part 1, pure accounting. No cluster: `new RegionServerAccounting(conf)`, with
  `hbase.regionserver.global.memstore.memory.size = 268435456` (256 MiB, so `L` = 256 MiB independent of heap) and
  `p ∈ {0.25, 0.5, 0.95, 1.5}`. The value 1.5 checks the clamp to 1.0.
- Part 2, mini-cluster with a static `p`. One mini-cluster per value, `p ∈ {0.25, 0.5, 0.95}`, restarted between values
  because `p` is read only at RegionServer construction. Set in the test `Configuration` before `startMiniCluster(1)`:
  - `hbase.regionserver.global.memstore.memory.size=268435456`
  - `hbase.regionserver.global.memstore.size.lower.limit=<p>`
  - `hbase.regionserver.maxlogs=1000` (no WAL-forced flushes)
  - `hbase.regionserver.optionalcacheflushinterval=0` (no periodic flush)
  - Table `probe`, family `f`, created with `TableDescriptorBuilder.setMemStoreFlushSize(4L<<30)` and
    `setRegionSplitPolicyClassName(DisabledRegionSplitPolicy.class.getName())`. With no per-region flush below 4 GiB
    and no split, only global pressure flushes it.
- Part 3, the tuner path that runs line 98. `p = 0.5`, the Part 2 settings, plus:
  - `hbase.regionserver.global.memstore.size.min.range=0.05` and `…max.range=0.15`. The start fraction is 256 MiB / max heap ≈ 0.116.
  - `hfile.block.cache.size.min.range=0.30` and `hfile.block.cache.size.max.range=0.45`.
  - `hbase.regionserver.heapmemory.tuner.period=2000`.
  - `hbase.heap.occupancy.low_water_mark=1.1`, so the chore never enters "alarming" and skips tuning.
  - `hbase.regionserver.heapmemory.tuner.class=org.apache.hadoop.hbase.regionserver.TestLowWaterMarkProbe$FixedTuner`.
    `FixedTuner` is a public static nested class implementing `HeapMemoryTuner`, with `setConf`/`getConf`. On its first
    `tune()` call it returns `TunerResult(true)` with `setMemStoreSize(0.06f)` and `setBlockCacheSize(0.40f)`. After that
    it returns `TunerResult(false)`.
  - The free-heap check passes: 6 + 40 + 20 ≤ 100 (`HeapMemoryManager.java:238-242`).
  - Expected new limit: `L2 = (long)(maxHeap × 0.06)` ≈ 132 MiB, giving a new low mark ≈ 66 MiB.

**B2c. Workload.** In-test writer thread: `Table.put(List<Put>)` with batches of 1,000 Puts. Each Put has a 16-byte row key, column `f:q`,
and a 1,000-byte random value, which is about 1.1 MiB of heap per batch. The writer is rate-limited to 20 MiB/s of values by
sleeping to a schedule. Total volume:
- Part 2: 768 MiB of values per run (≈ 790,000 rows, ≈ 40 s). That is about 3× the largest low mark
  (0.95 × 256 = 243 MiB), giving ≥ 3 global flushes at p = 0.95 and ≥ 10 at p = 0.25.
- Part 3: write 200 MiB, wait for the tune log line, then write 300 MiB more.

The arithmetic: at 20 MiB/s and a flush of ≤ 250 MiB on local disk that takes ~1-3 s, the expected overshoot
is ≤ 60 MiB. That stays below L = 256 MiB for p ≤ 0.5. At p = 0.95 a run may reach L and log blocking.

**B2d. Observables and instruments.**
- The operand: a sampler thread reads
  `UTIL.getMiniHBaseCluster().getRegionServer(0).getRegionServerAccounting().getGlobalMemStoreHeapSize()`
  and `getGlobalMemStoreLimitLowMark()` every 2 ms (`LockSupport.parkNanos`). It writes `t_ms,heapSize,lowMark` to
  `target/probe-<p>.csv` and keeps the running maximum `M`.
- Trigger values `T_i`: the `Total Memstore Heap size=` value in each `due to global heap pressure` line of
  `target/surefire-reports/…TestLowWaterMarkProbe-output.txt` (log line at `MemStoreFlusher.java:272`). Also take the
  startup line `globalMemStoreLimitLowMark=` (line 130) and the tuner line `Setting block cache heap size to X and memstore
  heap size to Y` (`HeapMemoryManager.java:401`).
- Count of `Blocking updates` lines (`MemStoreFlusher.java:790`).
- Not observable directly: the moment the flush handler evaluates line 195. The logged `T_i` is the operand at that
  moment, to within one log statement.

**B2e. Procedure.**
1. Copy the tree and build as in B2a.
2. Write `TestLowWaterMarkProbe` with these methods:
   - `accountingPart1()`: for each `p`:
     - assert `getGlobalMemStoreLimitLowMark() == (long)(L * min(p,1.0))`;
     - `incGlobalMemStoreSize(lowMark-1, lowMark-1, 0)` → assert `isAboveLowWaterMark()==NORMAL`;
     - add 1 → assert `ABOVE_ONHEAP_LOWER_MARK`;
     - call `setGlobalMemStoreLimits(L/2)` → assert the low mark equals `(long)(L/2 * min(p,1))` and `isAboveLowWaterMark()` stays `ABOVE_ONHEAP_LOWER_MARK`
       (now well above the low mark), as does `isAboveHighWaterMark()` when the size is ≥ L/2.
   - `cluster025()`, `cluster050()`, `cluster095()`: start the mini cluster, create the table, start the sampler, run the
     writer, stop the sampler, write the CSV, then `shutdownMiniCluster()`.
   - `tunerPath()`: the Part 3 run. It asserts that within 30 s of the tune log line, `getGlobalMemStoreLimit()` equals
     the logged `Y` and `getGlobalMemStoreLimitLowMark() == (long)(Y * 0.5)`.
3. `mvn -pl hbase-server test -Dtest=TestLowWaterMarkProbe -Dhadoop.profile=3.0 -PrunMediumTests`
4. Extract `T_i` with `grep -o 'due to global heap pressure.*Total Memstore Heap size=[^,]*' <output.txt>`. Compute
   `M` and the number of drops in the CSV (a decrease of > 20 MiB between consecutive samples).
5. `rm -rf hbase-server/target/test-data`.

**B2f. Predictions** (L = 256 MiB):

| p | low mark logged / asserted | each T_i | M (max sampled) | global flushes | blocking lines |
|---|---|---|---|---|---|
| 0.25 | 64.0 MiB | 64 ≤ T_i ≤ 72 MiB | 64 ≤ M ≤ 130 MiB | ≥ 8 | 0 |
| 0.5 | 128.0 MiB | 128 ≤ T_i ≤ 136 MiB | 128 ≤ M ≤ 195 MiB | ≥ 4 | 0 |
| 0.95 | 243.2 MiB | 243 ≤ T_i ≤ 251 MiB | 243 ≤ M ≤ 257 MiB (L plus one batch) | ≥ 2 | may be > 0 |
| 1.5 (Part 1 only) | = L (clamped) | — | — | — | — |
| tuner, p = 0.5 | before: 128 MiB; after: Y/2 ≈ 66 MiB | after the tune, T_i within [Y/2, Y/2 + 8 MiB] | after the tune, M ≤ Y | ≥ 3 after the tune | — |

Relations: `M(0.25) < M(0.5) < M(0.95)`; the median `T_i` minus the low mark is < 8 MiB in every run.

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| T_i cluster just above L×p for every p; M orders with p; Part 1 asserts pass | Claim holds at the operand level |
| T_i or M the same for all p (e.g. all ≈ 243 MiB) | Claim wrong: p is not what triggers the flush |
| Global flushes happen with sampled size well below L×p | Another trigger is acting (check the controls); not evidence for p |
| After the tune, the low mark is still 128 MiB, or T_i stay ≈ 128 MiB | Line 98 is ineffective: claim wrong for the tuner path |
| No tune log line in Part 3 | Not confirmed: the tuner did not run (check tunerOn in the `Starting, tuneOn=` log, `HeapMemoryManager.java:202`) |
| M stays far below L×p and no flush happens | Not confirmed: workload too small |

**B2h. Controls.**
- With per-region flush, splits, periodic and WAL-forced flushes disabled, every flush in the log must be a "global
  heap pressure" flush. Check that no `Flushing … memstore` lines appear without that prefix during the writer phase.
- Run p = 0.95 with the writer rate halved (10 MiB/s). M − L×p should shrink, showing the overshoot comes from writes during a flush, not from p.
- Positive control: p = 1.5, which is clamped to 1.0, so the low mark equals L. Flushes now start only at L, and
  `Blocking updates` lines appear. This shows the workload can reach the hard cap.

### B3. Cluster tier

**B3a. Environment and build.**
- One Linux host with ≥ 8 GiB free RAM, ≥ 4 cores and ≥ 20 GiB free local disk under `$RUN`. `$RUN` is on a local
  filesystem, not NFS or shared storage.
- JDK 8 (or 11) and Maven ≥ 3.5.
- Build from the copy:
```
cd $WORK/hbase-2.6.7
mvn clean install -DskipTests -Dhadoop.profile=3.0
mvn package assembly:single -DskipTests -Dhadoop.profile=3.0
mkdir -p $RUN && tar xzf hbase-assembly/target/hbase-2.6.7-bin.tar.gz -C $RUN
export HBASE_HOME=$RUN/hbase-2.6.7
```
- Pseudo-distributed on the local filesystem: HMaster, one RegionServer, and HBase-managed ZooKeeper as separate JVMs.
- `$HBASE_HOME/conf/hbase-env.sh`:
```
export HBASE_HEAPSIZE=1G
export HBASE_MANAGES_ZK=true
export HBASE_LOG_DIR=$RUN/logs
export HBASE_PID_DIR=$RUN/pids
export HBASE_REGIONSERVER_OPTS="-Xms4g -Xmx4g -XX:+UseG1GC"
```
  The later `-Xmx4g` overrides the 1G for the RegionServer only.
- `$HBASE_HOME/conf/hbase-site.xml`:

| key | value |
|---|---|
| hbase.cluster.distributed | true |
| hbase.rootdir | file://$RUN/data/hbase |
| hbase.wal.dir | file://$RUN/data/wal |
| hbase.tmp.dir | $RUN/tmp |
| hbase.zookeeper.property.dataDir | $RUN/zk |
| hbase.unsafe.stream.capability.enforce | false |
| hbase.regionserver.global.memstore.memory.size | 1073741824 (L = 1 GiB = 0.25 of the 4 GiB heap; 25 + 40 + 20 ≤ 100 passes `MemorySizeUtil.java:95-122`) |
| hbase.regionserver.global.memstore.size.lower.limit | the knob |
| hbase.regionserver.maxlogs | 1000 |
| hbase.regionserver.optionalcacheflushinterval | 0 |
| hbase.regionserver.metrics.period | 1000 |

  Write the literal path in place of `$RUN`.

**B3b. Knobs.** `hbase.regionserver.global.memstore.size.lower.limit ∈ {0.25, 0.5, 0.75, 0.95}`, giving low marks of 256,
512, 768 and 972.8 MiB. Each value gets a fresh cluster: stop, wipe `$RUN/data $RUN/zk $RUN/tmp`, edit `hbase-site.xml`,
start. A restart is required (A1). Optional run D (tuner path): put the hbase-server tests jar
(`hbase-server/target/hbase-server-2.6.7-tests.jar`, which contains `FixedTuner` from B2) on `HBASE_CLASSPATH` and set
these, with p = 0.5:
- `hbase.regionserver.global.memstore.size.min.range=0.10` and `max.range=0.30`;
- `hfile.block.cache.size.min.range=0.30` and `max.range=0.45`;
- `hbase.regionserver.heapmemory.tuner.period=5000`;
- `hbase.regionserver.heapmemory.tuner.class=…TestLowWaterMarkProbe$FixedTuner`, edited to return memstore 0.125.

The expected new L is ≈ 512 MiB and the new low mark ≈ 256 MiB.

**B3c. Workload.** Create the table in the shell first, so that only global pressure flushes it:
```
$HBASE_HOME/bin/hbase shell -n <<'EOF'
create 'TestTable', {NAME => 'info0'}, {MEMSTORE_FLUSHSIZE => '4294967296', SPLIT_ENABLED => false}
EOF
$HBASE_HOME/bin/hbase pe --nomapred --oneCon=true --valueSize=1000 --rows=3000000 --table=TestTable sequentialWrite 1
```
PE reuses an existing table whose region count, split policy, replicas and family count match
(`PerformanceEvaluation.java:354-441`).
- Volume: 3,000,000 × ~1.05 KB ≈ 3.1 GB of data, about 3.4 GiB of accounted heap. That is ≥ 3 global flushes even at
  972.8 MiB and ≈ 13 at 256 MiB.
- Per-region blocking is at 4 GiB × 4, so it is never reached.
- Expected duration: 1-3 min per run.
- Disk per run: about 3.1 GB of HFiles, up to ×2 transiently during compaction, plus about 3.3 GB of WAL before
  archive cleanup. Budget 12 GiB, wiped between runs.

**B3d. Observables and instruments.**
- (a) The operand: RegionServer log `$RUN/logs/hbase-*-regionserver-*.log`:
  - the startup `globalMemStoreLimit=1.0g, globalMemStoreLimitLowMark=…`;
  - every `due to global heap pressure … Total Memstore Heap size=` (the T_i);
  - `Blocking updates` lines.
- (b) The accounted size over time:
  `curl -s 'http://localhost:16030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=Server'`, sampled every 1 s and
  reading `memStoreHeapSize` and `updatesBlockedTime`. This is a per-store sum, refreshed every 1 s.
- (c) The actual resource: live heap of the RegionServer pid (`jps | grep HRegionServer`). Every 10 s, sample
  `jmap -histo:live <pid> | tail -1` (total live bytes; forces a full GC). Also record
  `grep VmRSS /proc/<pid>/status`.
  - Baseline B = median live heap of 3 samples after table creation, before PE.
  - Plateau P = live heap after PE ends and the memstore has flushed below the low mark.
  - Because the chunk pool retains freed MSLAB chunks (A4), `P − B` measures the peak number of chunks held, that is,
    the peak memstore data, which can't be seen by sampling the sawtooth.
- Not observable directly: the accounted operand between /jmx refreshes. The log `T_i` covers the trigger moments.

**B3e. Procedure** (one run per knob value):
1. `rm -rf $RUN/data $RUN/zk $RUN/tmp $RUN/logs; mkdir -p $RUN/logs`. Set `lower.limit` in `hbase-site.xml`.
2. `$HBASE_HOME/bin/start-hbase.sh`, wait until `status` in `hbase shell` shows 1 live server, and `jps` shows HMaster, HRegionServer and HQuorumPeer.
3. `grep globalMemStoreLimitLowMark $RUN/logs/*regionserver*.log`. Record it.
4. Create the table (B3c). Start the samplers (b) and (c) into `$RUN/samples-<p>.csv`, and record B.
5. Run PE (B3c). Wait 30 s after it exits, then take three more live-heap samples (P).
6. Stop the samplers. Copy the logs and CSVs out of `$RUN` to the results location.
7. `$HBASE_HOME/bin/stop-hbase.sh`. Check `jps` shows no HMaster, HRegionServer or HQuorumPeer. `kill` any that are left.
8. Repeat for the next p. After the last run: `rm -rf $RUN`.

**B3f. Predictions** (L = 1 GiB):

| p | logged low mark | T_i | peak `memStoreHeapSize` (/jmx) | P − B (live heap) | Blocking lines |
|---|---|---|---|---|---|
| 0.25 | 256.0m | 256-272 MiB | 256 MiB ≤ peak ≤ 256 + O MiB | ≈ 0.75-1.15 × peak | 0 |
| 0.5 | 512.0m | 512-528 MiB | 512 ≤ peak ≤ 512 + O | same ratio | 0 |
| 0.75 | 768.0m | 768-784 MiB | 768 ≤ peak ≤ min(1024, 768 + O) | same ratio | 0 if O < 256 MiB |
| 0.95 | 972.8m | 973-989 MiB | ≤ 1024 MiB (+ one 2 MiB batch) | same ratio | likely > 0 |

`O` is the overshoot, which is the same for all p at the same write rate (expected ≤ 200 MiB). Relations:
- the peak and `P − B` increase with p, step by step, by about 256 MiB ± 64 MiB between neighbouring values;
- `median(T_i) − lowMark < 16 MiB` in every run.

Optional run D: after the tuner log line, `T_i` ≈ 256-272 MiB.

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| T_i just above L×p; peak and P−B step up with p | Claim confirmed: the lower limit governs memstore heap |
| Peak and P−B the same across p (e.g. all pinned near 1 GiB with Blocking lines) | Claim wrong in practice: only the high mark governs (or the write rate exceeds flush throughput; before concluding, repeat with a rate-limited writer, e.g. the B2 writer run as a standalone client at 20 MiB/s) |
| T_i not near L×p | Claim wrong: another threshold triggers global flushes |
| P−B far below the peak memstore size (< 0.5×) | Chunk pool not retaining (check `chunkpool.maxsize`); live-heap instrument invalid, fall back to the /jmx peak |
| P−B far above the peak (> 1.5×) | Other heap consumers (block cache, RPC) dominate; check the block cache size in /jmx and repeat |
| Positive control (p = 0.95) shows Blocking lines and a peak ≈ 1 GiB | The workload reaches the hard cap, so the smaller peaks at lower p are due to p |

**B3h. Controls.**
- Only global-pressure flushes should appear: per-region flush, split, periodic and WAL-forced flushes are disabled.
  Check the RS log for flushes without the "global heap pressure" prefix.
- The same PE command and row count in every run. One RegionServer, fresh data each run.
- Repeat one value (p = 0.5) twice to see run-to-run variance in the peak and in P − B.
- Positive control for the hard cap: run p = 0.95 or 1.5 (clamped to 1.0). Writes block at L = 1 GiB
  (`Blocking updates … is >= blocking 1.0g`), so the workload can reach the high mark, and lower peaks at small p are not a workload limit.
- Block cache: PE `sequentialWrite` does not read, and cache-on-write is off by default. Check that `blockCacheSize` in /jmx stays near 0.

**B4. Risks and cleanup.**
- Unit tier: about 3 GB under `hbase-server/target/test-data` in the local copy. Delete it after the run. The mini cluster
  uses random ports.
- Cluster tier:
  - Default ports 16000/16010/16020/16030 and 2181 must be free; check `ss -ltn` first, and if another user's HBase
    holds them, move the ports in `hbase-site.xml`.
  - Up to 12 GiB per run under `$RUN`, wiped between runs.
  - The RegionServer uses 4 GiB of heap, plus master and ZooKeeper at 1 GiB each.
  - `jmap -histo:live` pauses the RegionServer for a full GC every 10 s. This is acceptable, but note it.
- At the end: `stop-hbase.sh`; `jps` must show no HMaster, HRegionServer, HQuorumPeer or PerformanceEvaluation; kill any
  that remain (`kill <pid>`, then `kill -9` after 30 s); `rm -rf $RUN`.

## C. Sources read

- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RegionServerAccounting.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/util/MemorySizeUtil.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MemStoreFlusher.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HeapMemoryManager.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/DefaultHeapMemoryTuner.java (lines 405-425)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegionServer.java (689, 1804-1848, 2359-2364, 4000-4045)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegion.java (942, 1336-1370, 2640, 3005-3025, 5106-5130, 5225-5227)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RSRpcServices.java (660-675, 1060-1072)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/ChunkCreator.java (88-127, 390-399, 468-480, 594-606)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MemStoreLAB.java (50-65)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/CompactingMemStore.java (50-57)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/throttle/FlushThroughputControllerFactory.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/wal/AbstractFSWAL.java (149, 383, 495-496)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MetricsRegionServerWrapperImpl.java (104-105, 515-523, 962-963)
- hbase-server/src/main/java/org/apache/hadoop/hbase/util/TableDescriptorChecker.java (118)
- hbase-hadoop-compat/src/main/java/org/apache/hadoop/hbase/regionserver/MetricsRegionServerSource.java (metric names)
- hbase-common/src/main/java/org/apache/hadoop/hbase/HConstants.java (1095, 1300-1301, 1559-1561)
- hbase-common/src/main/resources/hbase-default.xml (global.memstore.*, flush.size, block.multiplier, mslab, offheap memstore, flusher.count, wakefrequency, optionalcacheflushinterval)
- hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/TestRegionServerAccounting.java
- hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/TestHeapMemoryManager.java (grep)
- hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/TestMemStoreFlusher.java (header)
- hbase-mapreduce/src/test/java/org/apache/hadoop/hbase/PerformanceEvaluation.java (142-143, 354-450, 733-760, 2829-2877)
- hbase-shell/src/main/ruby/hbase/admin.rb (1526, 1537)
- bin/hbase (pe command), conf/hbase-site.xml, conf/hbase-env.sh, pom.xml (surefire settings and test profiles)

## D. Stage-4 feedback

none yet

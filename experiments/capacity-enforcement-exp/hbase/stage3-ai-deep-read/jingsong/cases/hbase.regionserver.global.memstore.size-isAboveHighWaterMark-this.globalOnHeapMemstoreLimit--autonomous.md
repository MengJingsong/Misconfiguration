# hbase.regionserver.global.memstore.size — verification solution  <!-- file: cases/hbase.regionserver.global.memstore.size-isAboveHighWaterMark-this.globalOnHeapMemstoreLimit--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | [`RegionServerAccounting.java:101`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RegionServerAccounting.java#L101) (`this.globalOnHeapMemstoreLimit = newGlobalMemstoreLimit;`, the off-heap branch of the `if (this.memType == MemoryType.HEAP)` at [`RegionServerAccounting.java:96`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RegionServerAccounting.java#L96) in `setGlobalMemStoreLimits`). The given line is an assignment, not a limit check, so the main enforcement point is used for the name: the if statement [`RegionServerAccounting.java:178`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RegionServerAccounting.java#L178) in `isAboveHighWaterMark`, which compares against the field written at line 101 |
| Pinned source | `rel/2.6.7` |
| Session / date | autonomous agent, 2026-12-07 |
| Estimate | `positive`. When memstores are off-heap, the value written at line 101 (set by the heap-memory tuner, starting from `hbase.regionserver.global.memstore.size` × max heap) becomes the threshold at line 178. Reaching it blocks every non-meta write RPC in `MemStoreFlusher.reclaimMemStoreMemory` and forces flushes until the counted on-heap memstore size is back under it. The counted quantity is only the per-cell index overhead. The on-heap cell objects are not in it, so the real heap footprint is bounded in proportion to the limit (roughly 1.8× it), not 1:1. |
| Ground | — |

## A. Constraint trace

**A1. The constraint.**
- **Name:** `hbase.regionserver.global.memstore.size`. It is a configuration key (a float fraction of max heap), declared at [`MemorySizeUtil.java:39`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/io/util/MemorySizeUtil.java#L39) (`MEMSTORE_SIZE_KEY`).
- **Where it applies:** this case is about its role as the **on-heap memstore limit when memstores are off-heap**. It reaches the code by two paths. At startup it initialises the field `globalOnHeapMemstoreLimit` (`RegionServerAccounting.java:72`). At runtime the heap-memory tuner overwrites that field at line 101.
- **`hbase-default.xml` entry:** `hbase-common/src/main/resources/hbase-default.xml:301-310`. The value is empty on purpose, so the deprecated key `hbase.regionserver.global.memstore.upperLimit` is still honoured. The description says "Defaults to 40% of heap (0.4)".
- **Default and how it is derived:** `DEFAULT_MEMSTORE_SIZE = 0.4f` (`MemorySizeUtil.java:53`). It is read in `getGlobalMemStoreHeapPercent` (`MemorySizeUtil.java:160-194`), in this order:
  1. `hbase.regionserver.global.memstore.memory.size` (absolute bytes, `MemorySizeUtil.java:40`) wins if it is > 0 and ≤ 0.8 of max heap (`:163-172`).
  2. Otherwise `hbase.regionserver.global.memstore.size`, then `…upperLimit`, then 0.4 (`:183-184`).
  3. A value outside (0, 0.8] falls back to 0.4 (`:185-192`).
  
  The XML value is empty, so the Java constant is what applies at runtime.
- **Bytes:** `getOnheapGlobalMemStoreSize` returns `MemoryMXBean.getHeapMemoryUsage().getMax() × fraction` (`MemorySizeUtil.java:259-267`).
- **Tuned value written at line 101:** `newGlobalMemstoreLimit = maxHeapSize × memstoreSize` (`HeapMemoryManager.java:398`). `memstoreSize` is the tuner's result, clamped to the following keys (`HeapMemoryManager.java:360-368`):
  - `hbase.regionserver.global.memstore.size.min.range` (`HeapMemoryManager.java:57`)
  - `hbase.regionserver.global.memstore.size.max.range` (`HeapMemoryManager.java:55`)
  
  Both default to the current `hbase.regionserver.global.memstore.size` fraction (`:137-140`).
- **Other sources:**
  - `hbase.regionserver.offheap.global.memstore.size` (MB, `MemorySizeUtil.java:50`; `hbase-default.xml:785`, default 0) together with `hbase.hregion.memstore.mslab.enabled` (default true). These select the off-heap mode, so they decide whether line 101 is reachable (`MemorySizeUtil.java:232-251`).
  - `hbase.regionserver.global.memstore.size.lower.limit` (default 0.95, honoured as a percent of the limit): sets the low mark (`RegionServerAccounting.java:59-60,102-103`).
  - `hfile.block.cache.size.min.range` / `.max.range`. The tuner is on only if both ranges are non-degenerate (`HeapMemoryManager.java:159-163,186-191`).
  - `hbase.regionserver.heapmemory.tuner.period` (default 60000 ms, `:59-61`).
  - `hbase.regionserver.heapmemory.tuner.class` (default `DefaultHeapMemoryTuner`, `:62-63,264-266`).
- **How it is set and when a change applies:**
  - All the keys go in `hbase-site.xml` and need a RegionServer restart. `RegionServerAccounting` and `HeapMemoryManager` read them only in their constructors (`HRegionServer.java:689,1827-1832`), and `MemStoreFlusher.onConfigurationChange` does not touch them.
  - The tuner then changes the field online, every tuner period, without a restart. This is the path that writes line 101.
- **Reader:** the RegionServer process.

**A2. What it caps.**
- **Resource:** RegionServer JVM heap, specifically the on-heap part of the memstores when the memstore data itself lives in off-heap (DirectByteBuffer) MSLAB chunks.
- **Compared quantity:** `getGlobalMemStoreHeapSize()`, the sum of the `globalMemStoreHeapSize` LongAdder (`RegionServerAccounting.java:39,125-127`).
- **What the counted heap size contains in off-heap mode:** per added cell, `Segment.heapSizeChange` (`Segment.java:346-360`) counts only `indexEntryOnHeapSize`, which is `ClassSize.CONCURRENT_SKIPLISTMAP_ENTRY` (`MutableSegment.java:126-127`, `ClassSize.java:301-302`). With compressed oops that is about 40 B. `cell.heapSize()` is not added, because `memStoreLAB.isOnHeap()` is false. Segment fixed overheads (`MutableSegment.java:40-49`) are added on top.
- **What is counted on the other side:** the on-heap cell object (`NoTagByteBufferChunkKeyValue`, `ByteBufferKeyValue.FIXED_OVERHEAD`, about 32 B) is counted as off-heap, together with the serialized cell (`Segment.java:363-376`).

**A3. Mechanism.**
1. **Startup:**
   - `RegionServerAccounting(conf)` (`RegionServerAccounting.java:55-76`). When `offheap.global.memstore.size > 0` and MSLAB is on, `globalMemStoreLimit` = off-heap MB × 2^20 and `memType = NON_HEAP` (`MemorySizeUtil.java:233-242`). `globalOnHeapMemstoreLimit` = max heap × fraction (`RegionServerAccounting.java:72`), and the low mark = limit × lower-limit percent (`:73-74`).
   - In on-heap mode the same fraction goes into `globalMemStoreLimit` instead, and the field from line 72 is not consulted by the checks.
2. **Tuner** (`HeapMemoryManager`, created and started in `HRegionServer.startHeapMemoryManager`, `HRegionServer.java:1827-1832,2357`, only if a block cache exists):
   - `doInit` decides `tunerOn` (`HeapMemoryManager.java:131-198`).
   - Each period, `HeapMemoryTunerChore.chore()` samples heap occupancy (used/committed). It skips tuning while occupancy ≥ `hbase.heap.occupancy.low_water_mark` (default 0.95) (`:274-316`).
   - Otherwise `tune()` (`:319-415`) asks the tuner. It clamps the result to [min.range, max.range] (`:360-368`) and skips the change if memstore + block cache + min-free > 100 % (`:382-389`).
   - It then calls `memStoreFlusher.setGlobalMemStoreLimit(maxHeapSize × fraction)` (`:398,408`).
3. `MemStoreFlusher.setGlobalMemStoreLimit` (`MemStoreFlusher.java:835-838`) calls `RegionServerAccounting.setGlobalMemStoreLimits`, then `reclaimMemStoreMemory()`, on the tuner chore thread.
4. **The write that is the entry pointer:** with `memType != HEAP` the else branch runs (`RegionServerAccounting.java:100-104`). Line 101 sets `globalOnHeapMemstoreLimit` and line 102 resets its low mark. The off-heap limit `globalMemStoreLimit` is left unchanged.
5. **Enforcement, the if statement** [`RegionServerAccounting.java:178`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RegionServerAccounting.java#L178): `else if (getGlobalMemStoreHeapSize() >= this.globalOnHeapMemstoreLimit)` returns `ABOVE_ONHEAP_HIGHER_MARK`. It is evaluated only when the off-heap check at `:174` did not fire.
   - **Write blocking:** `MemStoreFlusher.reclaimMemStoreMemory` (`MemStoreFlusher.java:709-785`) is called before every non-meta write RPC:
     - `RSRpcServices.mutate` (`RSRpcServices.java:3017-3019`)
     - `checkAndMutate` (`:671-673`)
     - `doBatchOp`, used by `multi` (`:1068-1070`)
     - `doReplayBatchOp` (`:1234-1236`)
     
     While the check is not NORMAL, the handler thread blocks on `blockSignal.wait(5000)`, wakes the flush thread, re-checks, and logs `Blocking updates: global memstore heapsize X is >= blocking <onHeapLimit>` (`:738-742,789-793`). Writers resume only when the check returns NORMAL. The time is recorded in `updatesBlockedMsHighWater` (`:771-777`).
   - **Flushing:** a `FlushHandler` (`MemStoreFlusher.java:317-344`) sees `isAboveLowWaterMark()`. In the off-heap case that compares against `globalOnHeapMemstoreLimitLowMark` (`RegionServerAccounting.java:203`). It flushes the region with the largest on-heap memstore (`flushOneForGlobalPressure`, `MemStoreFlusher.java:153-161`) and repeats until below the low mark. A completed flush decrements the global counters (`decGlobalMemStoreSize`, `RegionServerAccounting.java:149-153`).
   - **NORMAL:** no action.
6. **Bypasses and overshoot:**
   - Meta-region writes skip `reclaimMemStoreMemory`.
   - The check runs once per RPC before the batch is applied, so a batch admitted just under the limit lands in full. Overshoot is at most (handlers × batch cells × ~40 B).
   - The tuner thread itself blocks inside `reclaimMemStoreMemory` until the size is under a lowered limit, so it applies no further tuning meanwhile.
   - If heap occupancy is ≥ 0.95, tuning is suspended and the limit keeps its previous value.
   - The off-heap check at `:174` is evaluated first and may fire earlier, so the on-heap limit binds only when (cells × ~40 B) reaches it before (cells × (32 B + serialized size)) reaches the off-heap limit.
   - Per-region limits act independently: the flush at `hbase.hregion.memstore.flush.size` (`HRegion.java:5225-5227`) and `RegionTooBusyException` at `flush.size × block.multiplier` (`HRegion.java:5106-5130`).

**A4. Other consumers.** These use RegionServer heap outside this limit:
- The on-heap cell objects of off-heap memstores (about 32 B per cell). They are counted against the off-heap limit, not this one.
- The block cache, resized by the same tuner (`HeapMemoryManager.java:404`).
- RPC request buffers and call queues.
- Scanner results.
- WAL ring buffer and writer buffers.
- Region and store metadata, compaction readers and writers, and the snapshot being flushed only until its flush completes.

Off-heap MSLAB chunks are bounded by the off-heap limit and pooled: `hbase.hregion.memstore.chunkpool.initialsize` default 0, and the pool keeps up to the full off-heap size (`HRegionServer.java:1804-1825`). Direct memory therefore stays at its high-water mark after flushes. The tuner's chunk-pool observer does nothing in off-heap mode (`ChunkCreator.java:430-435`).

**A5. Evidence beyond the source.**
- `hbase-default.xml` descriptions of `hbase.regionserver.global.memstore.size`, `…memory.size`, `…offheap.global.memstore.size` (lines 301-320, 785-793).
- HBase reference guide, chapter "RegionServer Offheap Read/Write Path", section "Offheap write-path" (https://hbase.apache.org/book.html#regionserver.offheap.writepath). Only its presence in the table of contents was confirmed; the body was not read.
- Existing tests:
  - `TestRegionServerAccounting` (`hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/TestRegionServerAccounting.java:75-112`) covers the off-heap `ABOVE_ONHEAP_*` checks with the startup limit only. It never calls `setGlobalMemStoreLimits`.
  - `TestHeapMemoryManager` (`…/TestHeapMemoryManager.java:332-365`, `:770-775`) stubs both `MemStoreFlusher.setGlobalMemStoreLimit` and the accounting. No existing test drives line 101 into the real check.

## B. Verification solution

**B1. Claim under test.** With an off-heap memstore, when the heap-memory tuner sets a new on-heap memstore fraction f, the RegionServer's counted global memstore heap size stops growing at about f × maxHeap (within [0.95, 1.02] × that value at saturation) under a sustained write load. Lowering or raising f online moves that plateau to the new value.

The claim is wrong if any of these is seen:
- The plateau stays at the startup value (`hbase.regionserver.global.memstore.size` × maxHeap) after a tune.
- The plateau overshoots the tuned value by more than 2 %.
- The blocking threshold logged differs from the tuned value.

### B2. Unit tier

**B2a. Environment and build.**
- JDK 8, Maven ≥ 3.5, local copy of the tag outside the shared tree: `rsync -a <source>/ $W/hbase-2.6.7/`, where `$W` is a local disk with ≥ 15 GB free.
- Build: `cd $W/hbase-2.6.7 && mvn -pl hbase-server -am install -DskipTests -Dhadoop.profile=3.0`.
- New test file (in the copy only): `hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/TestOffheapTunedOnHeapLimit.java`. Use the tree's JUnit 5 style: `@Tag(RegionServerTests.TAG) @Tag(MediumTests.TAG)`.
- Run: `mvn -pl hbase-server test -Dtest=TestOffheapTunedOnHeapLimit -Dhadoop.profile=3.0 -Dsurefire.Xmx=2g -Dsurefire.Xms=2g`.
  - On JDK 8 `MaxDirectMemorySize` then defaults to the heap max (2 GiB), which is enough for 512 MiB of off-heap memstore.
  - Set `-Dtest.build.data.basedirectory=$W/testdata` so mini-cluster data stays on local disk.

**B2b. Knobs.** The test JVM's max heap `H` is read at runtime from `MemorySizeUtil.safeGetHeapMemoryUsage().getMax()`. The knob is the on-heap fraction f that the tuner returns. Its values and the base configuration:

| Setting | Value | Why |
|---|---|---|
| f, phase A | 0.04 | same as startup; control |
| f, phase B | 0.02 | half of startup |
| f, phase C | 0.06 | 1.5× startup |
| `hbase.regionserver.offheap.global.memstore.size` | 512 | off-heap mode |
| `hbase.regionserver.global.memstore.size` | 0.04 | startup on-heap fraction |
| `hbase.regionserver.global.memstore.size.min.range` / `.max.range` | 0.02 / 0.08 | tuner on, range covers all phases |
| `hfile.block.cache.size` | 0.2 | |
| `hfile.block.cache.size.min.range` / `.max.range` | 0.15 / 0.25 | tuner on |
| `hbase.regionserver.heapmemory.tuner.period` | 1000 | one tune per second |
| `hbase.regionserver.heapmemory.tuner.class` | `TestOffheapTunedOnHeapLimit$ScriptedTuner` | deterministic tuner |
| `hbase.heap.occupancy.low_water_mark` | 0.99 | avoid tuning suspension |
| `hbase.hregion.memstore.flush.size` | 4294967296 | per-region limits must not bind |
| `hbase.hregion.memstore.block.multiplier` | 4 (default) | per-region blocking at 16 GiB, never reached |

All are set on `HBaseTestingUtility.getConfiguration()` before `startMiniCluster(1)`.

`ScriptedTuner implements HeapMemoryTuner` holds `static volatile float target`. Its `tune(ctx)` returns `TunerResult(true)` with `memstoreSize = target` and `blockCacheSize = ctx.getCurBlockCacheSize()`.

Base-check arithmetic: memstore + block cache + min free stays under 100 % at every combination: 0.08 + 0.15 + 0.2 = 0.43 and 0.02 + 0.25 + 0.2 = 0.47.

**B2c. Workload.**
- One table `t`, family `f`, pre-split into 4 regions. Four writer threads, each issuing `Table.put(List<Put>)` batches of 1000 puts.
- Rows are `String.format("%016d", i)`, qualifier `q`, value 1 byte, `Durability.SKIP_WAL`. Each put is one cell, with a serialized KeyValue of about 4+4+2+16+1+1+1+8+1+1 = 39 B.
- Counted on-heap ≈ `ClassSize.CONCURRENT_SKIPLISTMAP_ENTRY` per cell (print it; about 40 B with compressed oops). Counted off-heap ≈ 32 + 39 → about 72 B per cell.
- With H ≈ 2048 MiB, limits and cells needed to reach each one:

  | Phase | f | On-heap limit L | Cells to reach L (÷ 40 B) | Off-heap count at L |
  |---|---|---|---|---|
  | A | 0.04 | 81.9 MiB | ≈ 2.15 M | ≈ 148 MiB |
  | B | 0.02 | 41 MiB | ≈ 1.07 M | lower |
  | C | 0.06 | 122.9 MiB | ≈ 3.2 M | ≈ 221 MiB |

  The off-heap low mark is 0.95 × 512 = 486 MiB and the off-heap check sits at 512 MiB, so the on-heap check binds first in every phase.
- Each phase writes 2 × the cells needed (A: 4.3 M, B: 2.2 M, C: 6.4 M), each phase continuing the row counter.

**B2d. Observables and instruments.**
- A sampler thread every 50 ms reads from `HRegionServer rs = util.getMiniHBaseCluster().getRegionServer(0)`:
  - `rs.getRegionServerAccounting().getGlobalMemStoreHeapSize()` (the check's operand)
  - `getGlobalMemStoreOffHeapSize()`
  - `getGlobalOnHeapMemStoreLimit()` (package-private; the test is in the same package)
  - `isAboveHighWaterMark()`
- Per phase it records the max heap size, the max off-heap size, and the observed limit.
- Before and after each phase it reads `rs.getMemStoreFlusher().getUpdatesBlockedMsHighWater()` (a `LongAdder`, `MemStoreFlusher.java:91`) to see whether blocking happened.
- Writer-side put latency gives per-batch blocking time.
- The RS log is captured to grep for `Blocking updates: global memstore heapsize` and the tuner's `Setting block cache heap size to … and memstore heap size to …`.
- Not observable directly: the real heap bytes of index nodes. The unit tier measures only the counted operand.

**B2e. Procedure.**
1. Static sub-test (no cluster). For each X in {L0/2, L0, 1.5·L0}, where L0 = 0.04·H:
   - Build `new RegionServerAccounting(conf)` with the off-heap conf. Assert `isOffheap()` and `getGlobalMemStoreLimit() == 512·2^20`.
   - Call `setGlobalMemStoreLimits(X)`. Assert `getGlobalOnHeapMemStoreLimit() == X` and that the off-heap limit is unchanged.
   - `incGlobalMemStoreSize(0, X-1, 0)` → `isAboveHighWaterMark()==NORMAL`.
   - `incGlobalMemStoreSize(0, 1, 0)` → `ABOVE_ONHEAP_HIGHER_MARK`.
   - `isAboveLowWaterMark()` flips at `(long)(X·0.95)`.
2. Repeat 1 with `offheap.global.memstore.size=0` (heap mode) and assert that `setGlobalMemStoreLimits` changes `getGlobalMemStoreLimit()` instead. This is the contrast branch at lines 96-99.
3. Mini-cluster sub-test:
   - Set `ScriptedTuner.target=0.04`, then `startMiniCluster(1)`.
   - Create the table.
   - Wait (`Waiter.waitFor`, 30 s) until the log or `HeapMemoryManager.isTunerOn()` shows the tuner on.
4. Phase A: write 4.3 M cells while sampling. Record the stats.
5. Phase B:
   - Set `target=0.02`.
   - Wait until `getGlobalOnHeapMemStoreLimit() == (long)(H·0.02)` (≤ 10 s).
   - Record how long until the heap size is ≤ that value.
   - Write 2.2 M cells and record.
6. Phase C: set `target=0.06`, wait for the limit, write 6.4 M cells, record.
7. Phase D (negative control): new cluster with `min.range = max.range = 0.04`, so the tuner is off. Set `target=0.02` and repeat phase B's writes. Expect the limit to stay at 0.04·H.
8. `shutdownMiniCluster()`, then `jps` to check no forked JVM is left.

**B2f. Predictions.** Let L_f = floor(H × f).

- **Step 1:** flips exactly at X and at floor(0.95·X). Step 2: heap-mode branch as stated.
- **Phase A:**
  - Observed limit = L_0.04 throughout.
  - Max sampled heap size in [0.95, 1.02]·L_0.04.
  - `updatesBlockedMsHighWater` increases.
  - Max off-heap size ≈ 1.8× max heap size and < 486 MiB.
  - No `RegionTooBusyException`.
- **Phase B:**
  - Within ≤ 1 tuner period + 1 flush (≤ 10 s) the limit reads L_0.02 ≈ L_0.04/2 and the heap size falls to ≤ L_0.02.
  - Max during the phase in [0.95, 1.02]·L_0.02.
  - The log shows `Blocking updates … is >= blocking ≈41 M`.
- **Phase C:** max in [0.95, 1.02]·L_0.06, about 1.5× phase A.
- **Phase D:** the limit stays L_0.04, and the max stays in [0.95, 1.02]·L_0.04 despite target=0.02.
- **Ratios:** max_B : max_A : max_C ≈ 0.5 : 1 : 1.5 (±5 %).

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| Static flips at X; phase maxima track L_f with ratios 0.5:1:1.5; logged blocking threshold = L_f | Claim holds at the operand level |
| Phase B/C limit reads L_f but the plateau stays near L_0.04 | Line 101 is written but not enforced: **claim wrong** |
| Limit never changes from L_0.04 in B/C (tuner logs show results) | Tuned value not applied: **claim wrong** for the tuned path |
| Max exceeds L_f by > 2 % repeatedly | The cap overshoots: claim wrong as stated (quantify overshoot) |
| Phase D also moves to L_0.02 | The change has a cause other than the tuner path; investigate |
| Heap size never reaches L_f (no blocking) | Not confirmed: workload too small or another limit bound first |
| `ABOVE_OFFHEAP_*` flushes dominate, or off-heap size reaches 486 MiB | Not confirmed: off-heap limit bound first; lower f or raise the off-heap size |
| `heapOccupancyPercent … above heap occupancy alarm watermark` logged | Tuning suspended in that window; rerun that phase |

**B2h. Controls.**
- Phase A (f equal to the startup value) is the positive baseline for a known-binding cap.
- Phase D (tuner off) separates the tuner path from the startup path.
- Step 2 shows the heap-mode branch is distinct.
- Per-region limits are kept out of play: flush.size is 4 GiB, and there is no `RegionTooBusyException`.
- SKIP_WAL rules out WAL-count forced flushes.
- Logging the flush type confirms which check fired.

### B3. Cluster tier

**B3a. Environment and build.**
- **Host:** one Linux host with ≥ 8 GB RAM and ≥ 20 GB free on local disk `$RUN` (for example `/mydata/<user>-s4/o91`). JDK 8.
- **Distribution:** built from a local copy of the tag:
  1. `cd $W/hbase-2.6.7 && mvn clean install -DskipTests -Dhadoop.profile=3.0`
  2. `mvn package assembly:single -DskipTests -Dhadoop.profile=3.0`
  3. `tar xzf hbase-assembly/target/hbase-2.6.7-bin.tar.gz -C $RUN`, giving `HBASE_HOME=$RUN/hbase-2.6.7`.
- **Layout:** pseudo-distributed on the local filesystem. One HMaster, one RegionServer, HBase-managed ZooKeeper, each a separate JVM.
- **`hbase-site.xml`:**
  - `hbase.cluster.distributed=true`
  - `hbase.rootdir=file://$RUN/root`
  - `hbase.wal.dir=file://$RUN/wal`
  - `hbase.tmp.dir=$RUN/tmp`
  - `hbase.zookeeper.property.dataDir=$RUN/zk`
  - `hbase.unsafe.stream.capability.enforce=false`
  - plus the B3b keys.
- **`hbase-env.sh`:**
  - `HBASE_LOG_DIR=$RUN/logs`, `HBASE_PID_DIR=$RUN/pids`, `HBASE_MANAGES_ZK=true`
  - `HBASE_HEAPSIZE=1G` (master and ZK)
  - `HBASE_REGIONSERVER_OPTS="-Xms2g -Xmx2g -XX:MaxDirectMemorySize=2g -XX:+UseG1GC -XX:NativeMemoryTracking=summary -Xloggc:$RUN/logs/rs-gc.log -XX:+PrintGCDetails -XX:+PrintGCDateStamps"`. The later `-Xmx2g` overrides the 1G.
- **Scripted tuner:** one class `o91.ScriptedTuner implements org.apache.hadoop.hbase.regionserver.HeapMemoryTuner`.
  - `tune()` reads a float from the file named by `o91.tuner.file` (from `getConf()`; `setConf` stores the conf). It returns `TunerResult(true)` with that memstore fraction and `blockCacheSize = ctx.getCurBlockCacheSize()`. If the file is missing or unparseable it returns `TunerResult(false)`.
  - Compile it outside the source tree: `javac -cp "$($HBASE_HOME/bin/hbase classpath)" -d $RUN/tuner ScriptedTuner.java && jar cf $HBASE_HOME/lib/o91-tuner.jar -C $RUN/tuner .`

**B3b. Knobs.** max heap H = 2 GiB (`getMax()` with G1 and `-Xmx2g`, ≈ 2048 MiB; read the exact value from the `/jmx` bean `java.lang:type=Memory` HeapMemoryUsage.max).

In `hbase-site.xml` (restart needed):

| Key | Value | Purpose |
|---|---|---|
| `hbase.regionserver.offheap.global.memstore.size` | 1536 | off-heap mode |
| `hbase.regionserver.global.memstore.size` | 0.10 | startup on-heap limit ≈ 204.8 MiB |
| `hbase.regionserver.global.memstore.size.min.range` / `.max.range` | 0.05 / 0.20 | tuner range |
| `hfile.block.cache.size` | 0.20 | |
| `hfile.block.cache.size.min.range` / `.max.range` | 0.15 / 0.25 | tuner on |
| `hbase.regionserver.heapmemory.tuner.class` | `o91.ScriptedTuner` | deterministic tuner |
| `o91.tuner.file` | `$RUN/tuner-target` | file the tuner reads |
| `hbase.regionserver.heapmemory.tuner.period` | 5000 | one tune every 5 s |
| `hbase.heap.occupancy.low_water_mark` | 0.99 | avoid tuning suspension |
| `hbase.hregion.memstore.flush.size` | 4294967296 | per-region limits out of play |

The knob is the content of `$RUN/tuner-target`, changed online with no restart:

| Phase | f | On-heap limit |
|---|---|---|
| A | 0.10 | ≈ 204.8 MiB (startup value) |
| B | 0.05 | ≈ 102.4 MiB |
| C | 0.15 | ≈ 307.2 MiB |

Base-check arithmetic: 0.20 + 0.15 + 0.2 ≤ 1 and 0.05 + 0.25 + 0.2 ≤ 1.

**B3c. Workload.**
- Command: `$HBASE_HOME/bin/hbase pe --nomapred --presplit=8 --valueSize=1 --writeToWAL=false --multiPut=100 --autoFlush=false --rows=2000000 sequentialWrite 8`. That is 16 M single-cell rows per phase.
- Row key 26 B, family `info0`, qualifier `0`, value 1 B → serialized cell ≈ 4+4+2+26+1+5+1+8+1+1 = 53 B.
- Counted on-heap ≈ 40 B per cell; counted off-heap ≈ 32 + 53 → 88 B per cell (aligned).
- Cells to reach the on-heap limit:

  | Phase | Cells to reach limit | Off-heap count at that point |
  |---|---|---|
  | B | 2.7 M | — |
  | A | 5.4 M | — |
  | C | 8.05 M | ≈ 676 MiB |

  The off-heap low mark is 0.95 × 1536 = 1459 MiB, so the on-heap check binds first.
- 16 M rows is about 2× the largest target. Duration is a few minutes per phase. PE uses the normal client path (`BufferedMutator` / `Table.put`), which goes through `RSRpcServices.multi` → `reclaimMemStoreMemory`.

**B3d. Observables and instruments.**
- **Operand:** RS `/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=Server`, fields `memStoreHeapSize`, `memStoreOffHeapSize`, `updatesBlockedTime`. Sample every 1 s with `curl -s http://localhost:16030/jmx?qry=…`.
- **Applied limit:**
  - RS web UI `http://localhost:16030/rs-status`, Memory tab, "Memstore On-Heap Size / Limit" (`serverMetricsMemoryStats.jsp:67-68`, from `getGlobalOnHeapMemStoreLimit`).
  - RS log lines `Setting block cache heap size to … and memstore heap size to <N>` (`HeapMemoryManager.java:401`) and `Blocking updates: global memstore heapsize … is >= blocking <N>` (`MemStoreFlusher.java:789-793`).
- **Actual heap:**
  - Every 30 s, `jcmd <rs-pid> GC.class_histogram`. This triggers a full GC, so it counts live objects only. Record the instance count and bytes of `org.apache.hadoop.hbase.regionserver.NoTagByteBufferChunkKeyValue`, `java.util.concurrent.ConcurrentSkipListMap$Node` and `$Index`.
  - `jstat -gc <pid> 1000` for old-gen occupancy after each full GC.
- **Direct memory:** `/jmx?qry=java.nio:type=BufferPool,name=direct` (MemoryUsed) and `jcmd <pid> VM.native_memory summary`.
- **Not directly observable:** the exact per-cell bytes of CSLM nodes as the JIT lays them out. The histogram gives instance bytes, which are close to it.

**B3e. Procedure.**
1. Check the ports are free: `ss -ltn | grep -E ':(2181|16000|16010|16020|16030)\b'` must show nothing. Then `echo 0.10 > $RUN/tuner-target` and `$HBASE_HOME/bin/start-hbase.sh`.
2. Wait until `hbase shell` `status` shows 1 live server. Check the RS log has `Starting, tuneOn=true` and `globalMemStoreLimit=1.5 G, … Offheap=true`.
3. Start the samplers (JMX curl loop to `$RUN/jmx.tsv`, histogram loop, jstat).
4. Phase A: run PE (B3c). Note the max `memStoreHeapSize`, the blocking log threshold, and the histogram counts at the max sample.
5. Phase B: `echo 0.05 > $RUN/tuner-target`. Within 10 s, check the `Setting … memstore heap size to ≈107374182` log and that the UI limit is ≈ 102.4 M. Watch `memStoreHeapSize` drop below the limit. Rerun PE.
6. Phase C: `echo 0.15 > $RUN/tuner-target`. Check the log and UI ≈ 307.2 M. Rerun PE.
7. Negative-control run:
   - `stop-hbase.sh`.
   - Set `min.range = max.range = 0.10` (tuner off) and wipe `$RUN/root` `$RUN/wal` `$RUN/zk`.
   - Start, `echo 0.05 > tuner-target`, run PE once.
8. Positive-control run (heap mode):
   - Stop and wipe.
   - Set `offheap.global.memstore.size=0` and the tuner off, with `global.memstore.size=0.10`.
   - Start and run PE once. `memStoreHeapSize` should plateau at ≈ 204.8 MiB, now counting full cell heap sizes.
9. `stop-hbase.sh`. Then `jps` must show no `HMaster`, `HRegionServer`, `HQuorumPeer`; kill any leftover pid from `$RUN/pids`.

**B3f. Predictions.**
- **Phase A:**
  - Max `memStoreHeapSize` in [0.95, 1.02] × 204.8 MiB.
  - `updatesBlockedTime` > 0.
  - The blocking log threshold reads ≈ 204.8 M.
  - Histogram: live `NoTagByteBufferChunkKeyValue` instances ≤ about 1.02 × L/40 B ≈ 5.5 M at the peak sample. Their bytes plus CSLM `Node`/`Index` bytes are ≤ about 1.9 × L (≈ 390 MiB).
- **Phase B:**
  - The limit reads ≈ 102.4 MiB within one tuner period (5 s) of the file change.
  - `memStoreHeapSize` falls to ≤ 102.4 MiB within about 30 s and stays in [0.95, 1.02] × 102.4 MiB under load.
  - Histogram cell instances ≈ half of phase A.
- **Phase C:** plateau in [0.95, 1.02] × 307.2 MiB, about 1.5× phase A. Cell instances about 1.5× phase A.
- **Every phase:** `memStoreOffHeapSize` ≈ 2.2 × `memStoreHeapSize`, well under 1459 MiB. Direct `MemoryUsed` ≤ 1536 MiB + small.
- **Negative control:** plateau stays at ≈ 204.8 MiB despite tuner-target 0.05.
- **Positive control:** plateau ≈ 204.8 MiB.

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| Plateaus track 0.5 : 1 : 1.5 × 204.8 MiB; log and UI thresholds equal tuned values; live cell objects scale the same way | Claim confirmed: the tuned on-heap limit caps the on-heap memstore footprint |
| UI/log show the new limit but the plateau stays at the old value | **Claim wrong**: line 101 not enforced |
| Tuner logs a new size but UI/log thresholds unchanged | **Claim wrong**: line 101 path not reached |
| Plateau exceeds tuned limit by > 2 %, or live cell objects keep growing past about 1.02·L/40 B | Cap overshoots or is bypassed: claim wrong as stated |
| Counted plateau holds but live heap (histogram) grows without bound | Counter does not reflect real heap: claim wrong for actual heap |
| Negative control moves to 0.05 | Change not caused by the tuner path; investigate |
| No blocking, or off-heap flush types dominate | Not confirmed: workload too small or off-heap limit bound first |
| Positive control plateau not at ≈ 204.8 MiB | Setup or measurement broken; discard run |
| Heap occupancy alarm logged during a phase | Tuning suspended; rerun that phase |

**B3h. Controls.**
- Phase A and the heap-mode run are known-binding baselines.
- The tuner-off run ties the change to the tuner → line 101 path.
- Flush type and log thresholds identify which check fired.
- Per-region limits are disabled by flush.size 4 GiB, and SKIP_WAL rules out WAL-count flushes.
- No reads, so the block cache stays empty and does not compete for heap.
- `jcmd` histograms count live objects, so garbage from completed flushes does not inflate the reading.

**B4. Risks and cleanup.**
- **Disk:** about 1-3 GB of HFiles per phase plus compactions, all under `$RUN`. Delete `$RUN/root $RUN/wal $RUN/zk $RUN/tmp` after the run; keep `$RUN/logs` and the samples.
- **Memory:** RS 2 GiB heap + 1.5 GiB direct, plus master 1 GiB and ZK. Under 6 GB in total; check `free -g` first.
- **Ports:** 2181 and 16000/16010/16020/16030. If they are taken on a shared host, set `hbase.zookeeper.property.clientPort`, `hbase.master.port`, `hbase.master.info.port`, `hbase.regionserver.port`, `hbase.regionserver.info.port` to free ports.
- **Placement:** never write into the shared source tree or shared storage. The tuner jar goes only into the extracted distribution's `lib/`.
- **Unit tier:** the mini-cluster uses test data under `$W/testdata`. Delete it afterwards.
- **Leftovers:** check `jps` after both tiers and kill any surefire fork or HBase daemon left.
- **Off-heap pooled chunks:** direct memory does not shrink after flushes (pooled chunks). That is expected, not a leak.

## C. Sources read

- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RegionServerAccounting.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/util/MemorySizeUtil.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MemStoreFlusher.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HeapMemoryManager.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/DefaultHeapMemoryTuner.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HeapMemoryTuner.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegionServer.java (lines 680-695, 1800-1840, 2345-2370)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/ChunkCreator.java (lines 420-500)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/Segment.java (lines 300-395)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MutableSegment.java (grep)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegion.java (checkResources, isFlushSize)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RSRpcServices.java (reclaimMemStoreMemory call sites)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MetricsRegionServerWrapperImpl.java (lines 245-275)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MemStoreLAB.java, MemStoreLABImpl.java (grep)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/ByteBufferChunkKeyValue.java
- hbase-server/src/main/resources/hbase-webapps/regionserver/serverMetricsMemoryStats.jsp (grep)
- hbase-common/src/main/java/org/apache/hadoop/hbase/ByteBufferKeyValue.java (FIXED_OVERHEAD)
- hbase-common/src/main/java/org/apache/hadoop/hbase/util/ClassSize.java (grep)
- hbase-common/src/main/java/org/apache/hadoop/hbase/HConstants.java (grep)
- hbase-common/src/main/resources/hbase-default.xml
- hbase-hadoop-compat/src/main/java/org/apache/hadoop/hbase/regionserver/MetricsRegionServerSource.java, MetricsHeapMemoryManagerSource.java (grep)
- hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/TestRegionServerAccounting.java
- hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/TestHeapMemoryManager.java (parts)
- hbase-mapreduce/src/test/java/org/apache/hadoop/hbase/PerformanceEvaluation.java (usage text)
- conf/hbase-env.sh, bin/hbase (grep), pom.xml (surefire argLine)
- https://hbase.apache.org/book.html (first part only; TOC entry "Offheap write-path")

## D. Stage-4 feedback

none yet

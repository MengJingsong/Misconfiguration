# hbase.regionserver.offheap.global.memstore.size — verification solution  <!-- file: cases/hbase.regionserver.offheap.global.memstore.size-isAboveHighWaterMark-globalMemStoreLimit--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | [`RegionServerAccounting.java:174`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RegionServerAccounting.java#L174), `if (getGlobalMemStoreOffHeapSize() >= globalMemStoreLimit)` in `RegionServerAccounting.isAboveHighWaterMark()` (off-heap memstore branch) |
| Pinned source | `rel/2.6.7` |
| Session / date | autonomous agent, 2026-12-07 |
| Estimate | `positive`. When MSLAB is on and the key is > 0, the check blocks every client write RPC while the accounted off-heap memstore size is ≥ the key (in MB), until flushes bring it back down. The same value sets the size of the off-heap chunk pool, which can never allocate more than ⌊0.9·L/2 MiB⌋ direct chunks. Memstore data past that point goes into on-heap chunks. So the off-heap memory the memstore really holds follows the key (≈0.9·L), and the accounted total stays at ≈L plus the in-flight batches. |
| Ground | — |

## A. Constraint trace

**A1. The constraint.**
- **Name:** `hbase.regionserver.offheap.global.memstore.size`. **Kind:** configuration key.
- **Declaration:** `MemorySizeUtil.OFFHEAP_MEMSTORE_SIZE_KEY` at [`MemorySizeUtil.java:50-51`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/io/util/MemorySizeUtil.java#L50-L51).
- **Default entry:** `hbase-common/src/main/resources/hbase-default.xml:785-793`. The value is `0`, described as "The amount of off-heap memory all MemStores in a RegionServer may use … Unit: megabytes".
- **Unit:** megabytes. It is read with `conf.getLong(OFFHEAP_MEMSTORE_SIZE_KEY, 0)` (`MemorySizeUtil.java:233`), so it must be a plain integer. A suffix such as `512m` makes `getLong` throw `NumberFormatException`.
- **Default:** the Java fallback (`0`) and `hbase-default.xml` (`0`) agree, so off-heap memstore is off by default.
- **How the limit is derived:** `MemorySizeUtil.getGlobalMemStoreSize` (`MemorySizeUtil.java:232-252`).
  - If the value is > 0 and `hbase.hregion.memstore.mslab.enabled` is true (default `true`, `MemStoreLAB.java:49-50`, `hbase-default.xml:770-771`), the limit is `value*1024*1024` bytes with `MemoryType.NON_HEAP` (`:239-242`).
  - If the value is > 0 but MSLAB is off, it only logs a warning and falls back to the on-heap limit (`:246-251`).
- **Constructor:** `RegionServerAccounting(Configuration)` stores the limit in `globalMemStoreLimit` (`RegionServerAccounting.java:56-58`). It derives the low mark from `hbase.regionserver.global.memstore.size.lower.limit` (default 0.95, `MemorySizeUtil.java:55, 200-229`; `RegionServerAccounting.java:59-71`).
- **Other sources of the same decision:**
  - `hbase.hregion.memstore.mslab.enabled`, which gates the branch.
  - `hbase.regionserver.global.memstore.size` (default 0.4 of `-Xmx`), which in off-heap mode becomes the separate on-heap limit `globalOnHeapMemstoreLimit` (`RegionServerAccounting.java:72-74`, used at `:178`).
  - `hbase.hregion.memstore.mslab.chunksize` (default 2 MiB, `MemStoreLAB.java:53-54`) and `hbase.hregion.memstore.mslab.indexchunksize.percent` (default 0.1, `:55-56`), which size the chunk pool built from the same value.
- **Where it is set:** `hbase-site.xml` of the RegionServer. It is read once at RegionServer construction (`RegionServerAccounting` constructor, `HRegionServer.initializeMemStoreChunkCreator`, `HRegionServer.java:1804-1825`).
- **Restart:** a change needs a RegionServer restart. Nothing re-reads it on `update_config`, and the HeapMemoryManager tuner path (`setGlobalMemStoreLimits`, `RegionServerAccounting.java:95-105`) changes only the on-heap limit when `memType` is `NON_HEAP`.
- **Who reads it:** the RegionServer process. The `HMaster` (a subclass of `HRegionServer` in 2.x) reads it too, but by default it hosts no user regions.

**A2. What it caps.**
- **Operand:** RegionServer off-heap (direct `ByteBuffer`) memory used by MemStore data, that is, MSLAB chunks. The check compares `globalMemStoreOffHeapSize` (a `LongAdder`, `RegionServerAccounting.java:41, 130-132`) against `globalMemStoreLimit`.
- **What the operand sums:** the per-cell `offHeapSizeChange` of every cell in every memstore (active plus snapshot) of every region. Per cell that is `ClassSize.align(cell.heapSize())` when the MSLAB is off-heap (`Segment.java:363-375`).
- **Per-cell size:** for a cell in a direct buffer, `heapSize()` is `align(FIXED_OVERHEAD) + serializedLength`, where `FIXED_OVERHEAD` = 16+4+8+8 = 36 → 40 (`hbase-common/.../ByteBufferKeyValue.java:40-41, 263-268`). So the operand is the cell bytes plus about 40 B per cell.
- **Physical off-heap use:** that is the `OffheapChunk` direct buffers handed out by the `ChunkCreator` pool (`OffheapChunk.java:41-46` uses `ByteBuffer.allocateDirect`). The same key bounds them through the pool size (A3, step 5).

**A3. Mechanism.**
1. **Accounting.** Every memstore add goes through `Segment.updateMetaInfo`, which adds `offHeapSizeChange` (`Segment.java:307-325`). It reaches the global counter via `HRegion.incMemStoreSize` → `rsAccounting.incGlobalMemStoreSize` (`HRegion.java:1346`; `RegionServerAccounting.java:143-147`). After a flush commits, the size is decremented (`HRegion.java:1361` → `RegionServerAccounting.java:149-153`). Snapshot cells stay counted until their flush finishes.
2. **The check.** [`RegionServerAccounting.java:174`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RegionServerAccounting.java#L174): `if (getGlobalMemStoreOffHeapSize() >= globalMemStoreLimit)` returns `FlushType.ABOVE_OFFHEAP_HIGHER_MARK`. Otherwise the on-heap overhead is checked against `globalOnHeapMemstoreLimit` (`:178`). The low-mark twin is at `:199` (≥ 0.95·L).
3. **Blocking writers.** `MemStoreFlusher.reclaimMemStoreMemory()` (`MemStoreFlusher.java:709-791`) calls `isAboveHighWaterMark()` (`:713`, `:441`).
   - If the result is not `NORMAL`, it logs `Blocking updates: the global offheap memstore datasize X is >= blocking L` (`:733-737`, `logMsg` at `:793-797`).
   - It wakes the flush threads, then loops on `blockSignal.wait(5000)` and re-checks (`:722-765`) until the result is `NORMAL`.
   - The time spent blocked is added to `updatesBlockedMsHighWater` (`:771-775`), exported as the `updatesBlockedTime` metric.
   - Callers, all in `RSRpcServices`, all before the batch is applied and all skipped for `hbase:meta`: `checkAndMutate` (`:672`), `doBatchOp` (multi/put batches, `:1069`), `doReplayBatchOp` (`:1235`), `mutate` (`:3018`).
4. **Relieving pressure.** Flush handlers poll. When `isAboveLowWaterMark()` is not `NORMAL` (`MemStoreFlusher.java:324`), `flushOneForGlobalPressure` flushes the region with the biggest memstore (`:200-287`) and repeats. Writes unblock once the off-heap size is back under L.
5. **Physical cap: the chunk pool.**
   - `HRegionServer.initializeMemStoreChunkCreator` (`HRegionServer.java:1804-1825`) passes the same `globalMemStoreSize` with `poolSizePercentage = 1.0` when off-heap (`:1812-1815`).
   - The data pool gets `maxCount = (int)(L * 0.9 / chunkSize)` (`ChunkCreator.java:95-97, 481`). The index pool gets 0.1·L, in chunks of 0.1·chunkSize, but it is used only by CompactingMemStore's CellChunkMap. The default `hbase.hregion.compacting.memstore.type` is `NONE` (`CompactingMemStore.java:56-57`).
   - The pool creates `OffheapChunk`s lazily up to `maxCount` (`ChunkCreator.java:360-380, 241-243`). Once `maxCount` is reached, `getChunk` falls back to `createChunk(false, …)`, which builds an `OnheapChunk` (`ChunkCreator.java:192-203, 244-245`; `OnheapChunk.java:39-44`).
   - Pooled chunks go back to the pool after flush (`MemStoreLABImpl.recycleChunks` → `putbackChunks`, `ChunkCreator.java:390-398`). They stay referenced in `chunkIdMap`, so their direct memory is never released. It plateaus at `maxCount × chunkSize`.
   - With the default `hbase.hregion.memstore.chunkpool.initialsize` = 0 (`MemStoreLAB.java:63,65`), nothing is preallocated at startup.
6. **Outcomes at the limit.** At ≥ L, all non-meta client mutations block in their RPC handler (the client sees latency, then retries after `hbase.rpc.timeout` if blocking lasts too long). Below L, writes proceed.
7. **Bypasses and overshoot.**
   - **(a) Check before apply.** The check happens before the batch is applied, so each concurrent handler that passed it can add one batch. Overshoot ≤ Σ in-flight batch sizes (≤ `hbase.regionserver.handler.count` (30) × batch size; ≈ number of writer clients × client buffer of 2 MB).
   - **(b) Writes that skip the check.** Writes to `hbase:meta`, WAL replay of recovered edits at region open, and writes made inside the RegionServer that do not go through these RPC methods, such as coprocessor-internal `Region.put`.
   - **(c) Accounting vs. memory.** Accounted off-heap ≠ physical off-heap. Cells in overflow `OnheapChunk`s, and cells larger than `hbase.hregion.memstore.mslab.max.allocation` (256 KiB, `MemStoreLABImpl.java:152, 187` return `null`, so the cell stays an on-heap KeyValue), are still counted as off-heap: `offHeapSizeChange` only asks whether the MSLAB is off-heap (`Segment.java:367-372`, `MemStoreLABImpl.java:392-394`). The 40 B/cell overhead is counted too, and chunk tail fragmentation is not.
   - So the accounted limit L and the physical pool limit 0.9·L are separate caps, both derived from the key.

**A4. Other consumers.**
- **On-heap side:** heap objects of the memstore (CSLM index entries, `ByteBufferChunkKeyValue` objects) and overflow `OnheapChunk`s. These are capped separately, by `globalOnHeapMemstoreLimit` (0.4·Xmx) at `:178`.
- **Other direct memory in the RegionServer:**
  - The RPC `ByteBuffAllocator` reservoir: `hbase.server.allocator.pool.enabled` default true, up to `handlers × 32 × 2` buffers of 65 KiB, ≈118 MiB at 30 handlers (`ByteBuffAllocator.java:162-193`).
  - Netty (RPC server, async WAL).
  - An off-heap BucketCache if configured.
  - HDFS client buffers.
- **Region-level blocking:** `HRegion.checkResources` blocks a region at `heap+offheap > flush.size × block.multiplier` (`HRegion.java:937-942, 5106-5113`).
- **Local disk:** WAL and HFiles grow on disk under `hbase.rootdir` / `hbase.wal.dir`. This key does not govern them.

**A5. Evidence beyond the source.**
- `hbase-default.xml:785-793` (description quoted in A1).
- Existing unit test `hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/TestRegionServerAccounting.java:62-112`: sets the key to 1024 and asserts `ABOVE_OFFHEAP_HIGHER_MARK` / `ABOVE_OFFHEAP_LOWER_MARK` from injected sizes. This is a pure arithmetic test with no memory measured.
- HBase reference guide, section "Offheap write-path" (`https://hbase.apache.org/book.html#regionserver.offheap.writepath`): the table of contents was reachable but the section text was not retrieved (page truncated). The legacy book is labelled 4.0.0-alpha-1-SNAPSHOT, so this design does not rely on it.

## B. Verification solution

**B1. Claim under test.** With MSLAB on and `hbase.regionserver.offheap.global.memstore.size = L` MB:
- **(i)** The RegionServer's accounted off-heap memstore size never exceeds L by more than the in-flight write batches. Writes block once it reaches L.
- **(ii)** The direct memory the memstore really holds plateaus at `⌊0.9·L·2^20 / 2^21⌋ × 2 MiB` (≈0.9·L) whatever the amount written, and scales with L.

The claim is wrong if usage keeps growing with the amount written, or does not change with L.

### B2. Unit tier

**B2a. Environment and build.**
- JDK 8 and Maven ≥ 3.5.
- Copy the tree to local disk first, for example `rsync -a ~/hbase-2.6.7/ $WORK/hbase-src/`, where `$WORK` is a local-disk directory with ≥ 20 GB free. Work only in the copy.
- Build:
  `cd $WORK/hbase-src && mvn -pl hbase-server -am install -DskipTests -Dhadoop.profile=3.0`
- Add the new test file `hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/TestOffheapGlobalMemstoreLimit.java` to the copy:
  - Package `org.apache.hadoop.hbase.regionserver`, so it can reach package-private `ChunkCreator.getInstance().getMaxCount()` / `numberOfMappedChunks()`.
  - JUnit 5 with `@Tag(LargeTests.TAG)`, like `TestRegionServerAccounting`.
- JVM: the surefire default `-Xmx2200m` (`pom.xml:728, 739`), so `MaxDirectMemorySize` defaults to ≈2200m on JDK 8. `reuseForks=false` (`pom.xml:1697`) gives every run a fresh JVM. This matters because `ChunkCreator` is a JVM singleton (`ChunkCreator.java:120-129`).
- The test reads L from the environment variable `OFFHEAP_MB` (surefire forks inherit the environment).
- Set `-Dtest.build.data.basedirectory=$WORK/testdata/` so mini-cluster data goes to local disk.

**B2b. Knobs.**

`OFFHEAP_MB` = 64, 128, 256 (≥ 32 chunks each, well under the 2.2 GB direct limit), plus one control run with `OFFHEAP_MB=0`. All are set in the test's `TEST_UTIL.getConfiguration()` before `startMiniCluster`. Fixed for all runs:

| key | value | why |
|---|---|---|
| `hbase.regionserver.offheap.global.memstore.size` | `$OFFHEAP_MB` | the knob |
| `hbase.hregion.memstore.mslab.enabled` | `true` | needed for the off-heap branch |
| `hbase.hregion.memstore.flush.size` | `2147483648` | no per-region size flush; region blocking at 8 GiB never binds |
| `hbase.regionserver.optionalcacheflushinterval` | `0` | no periodic flush |
| `hbase.regionserver.maxlogs` | `1000` | no WAL-count-forced flushes |
| `hbase.regionserver.flush.throughput.controller` | `org.apache.hadoop.hbase.regionserver.throttle.PressureAwareFlushThroughputController` | makes flushes slower than writes so the global limit is reached |
| `hbase.hstore.flush.throughput.lower.bound` / `.upper.bound` | `4194304` / `4194304` | 4 MiB/s total flush rate |
| `hbase.hstore.flush.throughput.tune.period` | `3600000` | the tuner never lifts the throttle during the run (`PressureAwareFlushThroughputController.java:70-97`) |
| `hbase.hstore.flush.throughput.control.check.interval` | `1048576` | smooth throttling |
| `hbase.server.allocator.pool.enabled` | `false` | removes the RPC direct reservoir from the direct-memory reading |

Control run (`OFFHEAP_MB=0`): also set `hbase.regionserver.global.memstore.size=0.1` (≈220 MB on-heap limit), so a known on-heap cap binds under the same workload.

**B2c. Workload.**
- **Table:** in-JVM client, table `T`, family `f`, pre-split into 8 regions at keys `"1".."7"` (10^8 key space split evenly on the first digit is fine), with `DisabledRegionSplitPolicy` (`TableDescriptorBuilder.setRegionSplitPolicyClassName`).
- **Writers:** 4 threads, each with its own `BufferedMutator` (`writeBufferSize` 2 MiB). Thread *t* writes rows for r = t, t+4, t+8, …, each keyed `String.format("%d%07d", r % 8, r / 8)` (8-byte keys, round-robin over the 8 regions). Each row has qualifier `q` and a 1000-byte random value, WAL on.
- **Cell size:** key = 2 (row length) + 8 (row) + 1 (family length) + 1 (`f`) + 1 (`q`) + 8 (timestamp) + 1 (type) = 22 B, plus 8 B of length fields and 1000 value bytes → 1030 B. Accounted per cell = align(40 + 1030) = 1072 B.
- **Total written:** 3 × L. For example, for L=128 MiB: 3·134,217,728/1072 ≈ 375,600 rows, i.e. 93,900 per thread. Writing 3·L into a store that can only hold ≈L before blocking forces the check to bind.
- **Speed:** flushing is throttled to 4 MiB/s, while writing runs at tens of MB/s in-JVM, so the accounted size reaches 0.95·L within seconds and L soon after.
- **Duration:** ≈ (3L − L)/4 MiB/s: 32 s / 64 s / 128 s.

**B2d. Observables and instruments.** A sampler thread runs every 20 ms for the whole run and writes CSV to `target/offheap-$OFFHEAP_MB.csv`. Each row has:
- `t`
- `off = rs.getRegionServerAccounting().getGlobalMemStoreOffHeapSize()` (the check's operand)
- `heap = …getGlobalMemStoreHeapSize()`
- `blockedMs = rs.getMemStoreFlusher().getUpdatesBlockedMsHighWater().sum()`
- `direct = ManagementFactory.getPlatformMXBeans(BufferPoolMXBean.class)` entry `"direct"` `.getMemoryUsed()`
- `mapped = ChunkCreator.getInstance().numberOfMappedChunks()` (pooled plus on-demand chunks)
- `maxCount = ChunkCreator.getInstance().getMaxCount()`

At the end, the test also counts chunk instances by type with `jmap -histo <testpid> | grep -E 'OffheapChunk|OnheapChunk'`, run from a second shell while the test sleeps 10 s before teardown. It records `D0` = `direct` after the table is created and before any write, and logs `L`, `maxCount`, `max(off)`, `max(direct)-D0`, `blockedMs`.

Not directly observable: which handler passed the check just before L was crossed. The overshoot is only seen as `max(off) - L`.

**B2e. Procedure.**
1. Write the test (B2b config, B2c workload, B2d sampler). Use `StartMiniClusterOption.builder().numMasters(1).numRegionServers(1).numDataNodes(1).build()`. Do not call `createLocalHRegion` first: it would initialize `ChunkCreator` on-heap with no pool (`HBaseTestingUtility.java:2108`).
2. `cd $WORK/hbase-src && mvn -pl hbase-server -am install -DskipTests -Dhadoop.profile=3.0` (once, after adding the test).
3. For each `M` in `0 64 128 256`:
   `OFFHEAP_MB=$M mvn -pl hbase-server test -Dtest=TestOffheapGlobalMemstoreLimit -Dhadoop.profile=3.0 -Dtest.build.data.basedirectory=$WORK/testdata/ 2>&1 | tee $WORK/u-$M.log`
   During each run's final 10 s pause, run `jmap -histo $(jps | awk '/surefire/{print $1}')` and save the output.
4. Collect `hbase-server/target/offheap-$M.csv` and grep the surefire output for `Allocating data MemStoreChunkPool` (the max count) and `Blocking updates: the global offheap memstore datasize`.
5. `rm -rf $WORK/testdata`; check `jps` shows no surefire fork left.

**B2f. Predictions** (with L_b = M·2^20 and maxCount = ⌊0.9·L_b/2^21⌋):

| M | maxCount (log) | max(off) | blockedMs | max(direct)−D0 | OffheapChunk instances | OnheapChunk at peak |
|---|---|---|---|---|---|---|
| 64 | 28 | in [0.95·L_b, L_b + 10 MiB] | > 0 | ≤ 28·2 MiB + 2 MiB ≈ 58 MiB, and ≥ 50 MiB | = 28 | > 0 |
| 128 | 57 | same relation | > 0 | ≈ 114 MiB (≤ 116) | = 57 | > 0 |
| 256 | 115 | same relation | > 0 | ≈ 230 MiB (≤ 232) | = 115 | > 0 |
| 0 (control) | on-heap pool | off ≡ 0 | > 0 (heap limit binds; `heap` plateaus ≈ 0.1·Xmx) | ≈ 0 (< 5 MiB) | 0 | n/a |

Why there is an on-heap overflow at the peak: chunk bytes per accounted byte ≈ 1030/1072 ≈ 0.96, so at off ≈ L about 0.96·L of chunk space is needed, while the pool holds only 0.9·L. `mapped` therefore exceeds `maxCount` near the peak.

**B2g. Readings.**

| observation | meaning |
|---|---|
| max(off) ∈ [0.95L, L+10 MiB], blockedMs > 0, `Blocking updates … offheap` logged | check binds as traced (claim (i) holds) |
| max(off) > L + 10 MiB for more than one sample period, or off grows toward 3·L | check bypassed or not evaluated: **claim (i) wrong** |
| off never reaches 0.95·L and blockedMs = 0 | limit not reached: test not conclusive (throttle not effective); lower the throttle and rerun |
| max(direct)−D0 ≈ maxCount·2 MiB and scales 1:2:4 across 64/128/256 | physical cap follows the key (claim (ii) holds) |
| max(direct)−D0 > maxCount·2 MiB + 8 MiB, or OffheapChunk count > maxCount | direct allocations escape the pool: **claim (ii) wrong** |
| direct delta does not change with M | usage does not follow the key: **claim (ii) wrong** |
| control: direct flat, heap plateaus, blocked > 0 | workload and instruments move usage where a known cap binds |

**B2h. Controls.**
- The `OFFHEAP_MB=0` run uses the same workload and instruments: direct memory stays flat while on-heap memstore grows to its own limit. This shows that the direct growth in the other runs comes from the off-heap memstore.
- `D0` is taken after mini-cluster start, which removes MiniDFS and Netty baseline direct use.
- The RPC reservoir is disabled.
- Per-region flushes, periodic flushes and log-count flushes are disabled, so only global pressure triggers flushes.
- Fresh JVM per value, because of the `ChunkCreator` singleton.

### B3. Cluster tier

**B3a. Environment and build.**
- **Host:** one Linux host with ≥ 8 GB free RAM, ≥ 40 GB free local disk at `$RUN` (for example `/mydata/$USER/hbase-s4`; never NFS), JDK 8.
- **Build** in the local copy:
  `mvn clean install -DskipTests -Dhadoop.profile=3.0 && mvn package assembly:single -DskipTests -Dhadoop.profile=3.0`
  then `tar xzf hbase-assembly/target/hbase-2.6.7-bin.tar.gz -C $RUN` → `$HB=$RUN/hbase-2.6.7`.
- **Mode:** pseudo-distributed on the local filesystem. One HMaster, one RegionServer and HBase-managed ZooKeeper, started by `start-hbase.sh`. No HDFS.
- **`$HB/conf/hbase-env.sh`:**
  ```
  export JAVA_HOME=<jdk8>
  export HBASE_HEAPSIZE=1g
  export HBASE_LOG_DIR=$RUN/logs
  export HBASE_PID_DIR=$RUN/pids
  export HBASE_MANAGES_ZK=true
  export HBASE_REGIONSERVER_OPTS="-Xms4g -Xmx4g -XX:MaxDirectMemorySize=2g -XX:NativeMemoryTracking=summary"
  ```
  The RegionServer options come after `-Xmx1g` on the command line (`bin/hbase:642, 870, 894-897`), so they win. Do not set `HBASE_OFFHEAPSIZE`.
- **`$HB/conf/hbase-site.xml`:**
  - `hbase.cluster.distributed=true`
  - `hbase.rootdir=file://$RUN/root`
  - `hbase.wal.dir=file://$RUN/wal`
  - `hbase.tmp.dir=$RUN/tmp`
  - `hbase.zookeeper.property.dataDir=$RUN/zk`
  - `hbase.unsafe.stream.capability.enforce=false`
  - `hbase.wal.provider=filesystem`
  - all fixed keys of the B2b table (flush.size, optionalcacheflushinterval, maxlogs, flush throttle with lower = upper = `8388608`, tune.period 3600000, check.interval 1048576, allocator pool disabled)
  - plus the knob

**B3b. Knobs.** `hbase.regionserver.offheap.global.memstore.size` = `256`, `512`, `1024`, plus control `0`. It is set in `hbase-site.xml` and needs a restart (`stop-hbase.sh`; wipe `$RUN/root $RUN/wal $RUN/zk`; `start-hbase.sh`). Why these values: 1024 → 920 MiB of chunks fits under `MaxDirectMemorySize=2g` with room for Netty. They span 4×.

**B3c. Workload.**
- **Command:**
  `$HB/bin/hbase pe --nomapred --presplit=8 --splitPolicy=org.apache.hadoop.hbase.regionserver.DisabledRegionSplitPolicy --valueSize=1000 --rows=500000 --autoFlush=false sequentialWrite 4`
- **Volume:** 4 clients × 500,000 rows. PE keys are 26 B (`PerformanceEvaluation.java:147`), family `info0`, qualifier `0` → cell ≈ 1052 B, accounted ≈ 1096 B. Total written ≈ 2,000,000 × 1052 ≈ 2.0 GiB, accounted ≈ 2.04 GiB. That is ≥ 2·L for all knob values, so L is reached.
- **Duration:** flush throttle 8 MiB/s → roughly (2.04 GiB − L)/8 MiB/s ≈ 230 s (L=256) … 130 s (L=1024), plus startup.
- **Disk:** ≈ 2 GiB WAL + 2 GiB HFiles per run.

**B3d. Observables and instruments.** Sample every 1 s in a background loop for the whole run, with `RS=$(jps | awk '/HRegionServer/{print $1}')`:
- `curl -s 'http://localhost:16030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=Server'` → `memStoreOffHeapSize`, `memStoreHeapSize`, `memStoreSize`, `blockedRequestCount`, `updatesBlockedTime`, `flushQueueLength`. These are per-store sums refreshed every metrics period (5 s), so they lag the operand.
- `curl -s 'http://localhost:16030/jmx?qry=java.nio:type=BufferPool,name=direct'` → `MemoryUsed`, `Count`.
- `grep VmRSS /proc/$RS/status`.

Every 30 s and at the end:
- `jcmd $RS VM.native_memory summary` → "Internal" (JDK 8) / "Other" (JDK 11) committed.
- `jmap -histo $RS | grep -E 'regionserver\.(Offheap|Onheap)Chunk '` (non-`:live`, so no forced GC; pooled chunks are strongly referenced).

From the RS log `$RUN/logs/hbase-*-regionserver-*.log`, grep:
- `Allocating data MemStoreChunkPool with chunk size 2 MB, max count`
- `Blocking updates: the global offheap memstore datasize`
- `Flush of region .* due to global heap pressure. Flush type=ABOVE_OFFHEAP`

Not observable on a real daemon: the exact operand at each check. Only the lagging metric and the log message give it.

**B3e. Procedure.**
1. Build, unpack, write the configuration (B3a). Check that ports 2181, 16000, 16010, 16020 and 16030 are free (`ss -ltn`).
2. For each value in `0 256 512 1024`:
   1. `rm -rf $RUN/root $RUN/wal $RUN/zk $RUN/tmp`.
   2. Set the knob.
   3. `$HB/bin/start-hbase.sh`, then wait until `echo status | $HB/bin/hbase shell -n` reports 1 live server.
   4. Record the baseline `D0` (direct `MemoryUsed`) and the NMT baseline.
   5. Start the sampler, then run PE (B3c) to completion.
   6. Take the end-of-load histogram and NMT.
   7. `echo "flush 'TestTable'" | $HB/bin/hbase shell -n`, wait 60 s, sample again (post-flush).
   8. Stop the sampler.
   9. `$HB/bin/stop-hbase.sh`; check that `jps` shows no `HMaster`, `HRegionServer` or `HQuorumPeer`.
   10. Save `$RUN/logs` and the CSVs to `$RUN/results/$VALUE/`, then `rm -rf $RUN/root $RUN/wal`.
3. At the end, `rm -rf $RUN/root $RUN/wal $RUN/zk $RUN/tmp` and keep only `$RUN/results`.

**B3f. Predictions** (maxCount = ⌊0.9·L·2^20/2^21⌋):

| L (MB) | log max count | max memStoreOffHeapSize | blocked | plateau of direct MemoryUsed − D0 | OffheapChunk instances | after `flush`: direct − D0 |
|---|---|---|---|---|---|---|
| 256 | 115 | between 0.9·L and L + 10 MiB (lagging metric) | `blockedRequestCount` > 0, `updatesBlockedTime` > 0, log line present | 230 MiB ± 4 MiB | 115 | still ≈ 230 MiB (pool retains) |
| 512 | 230 | same relation | same | 460 MiB ± 4 MiB | 230 | ≈ 460 MiB |
| 1024 | 460 | same relation | same | 920 MiB ± 4 MiB | 460 | ≈ 920 MiB |
| 0 (control) | (on-heap pool, max count based on 0.4·4 GiB) | 0 | blocking from the on-heap limit only if heap memstore reaches 1.6 GiB (expected, since writes ≈ 2 GiB and flush is throttled) | ≈ 0 (< 10 MiB) | 0 | ≈ 0 |

Further predictions:
- At the plateau, `OnheapChunk` instances > 0 for each L > 0 (spill past 0.9·L; A3 step 5).
- RSS rises by ≈ (heap actually touched) + the direct plateau, without growing past it while the remaining writes stream through.
- The ratio of direct plateaus across 256/512/1024 is 1:2:4.

**B3g. Readings.**

| observation | meaning |
|---|---|
| direct plateau ≈ maxCount·2 MiB, ratio 1:2:4, flat while ~1–1.8 GiB more data streams through | off-heap memstore memory follows the key: **claim holds** |
| memStoreOffHeapSize stays ≤ L + 10 MiB (allowing for lag), blocked counters > 0, `Blocking updates … offheap` logged | the high-water check at :174 binds as traced |
| direct − D0 keeps rising past maxCount·2 MiB toward the amount written, or `OffheapChunk` count > maxCount | **claim wrong** (direct memory escapes the pool) |
| memStoreOffHeapSize grows well above L (e.g. > 1.1·L) with no blocking | **claim wrong** (check not enforced on this write path) |
| direct plateau the same for all L | **claim wrong** (key does not govern usage) |
| memStoreOffHeapSize never reaches 0.95·L, no blocking | limit not reached, not conclusive: lower the flush throttle (e.g. 2 MiB/s) or raise `--rows` |
| control L=0: direct flat, memStoreHeapSize grows to ≈1.6 GiB and blocks | workload and instruments move usage where a known cap binds (positive control) |
| RegionServer dies with `OutOfMemoryError: Direct buffer memory` | `MaxDirectMemorySize` too small for L plus other direct users: setup error, not a refutation; raise it and rerun |

**B3h. Controls.**
- The L=0 run is the positive control: same workload, a known cap binds, and the instruments work.
- `D0` is taken after startup.
- The RPC reservoir is disabled, so the direct reading is the memstore plus Netty.
- Splits, periodic flushes, size-triggered flushes and log-count flushes are disabled, so only the global check drives flushing.
- `jmap` chunk counts attribute direct bytes to `OffheapChunk` specifically.
- The post-flush sample tells pool retention apart from live memstore data.
- `hbase:meta` writes are negligible.

**B4. Risks and cleanup.**
- **Disk:** unit tier ≈ 1–2 GB under `$WORK/testdata`; cluster tier ≈ 5 GB per run under `$RUN`. Keep both on local disk, never on shared storage, and wipe between runs.
- **Memory:** the RegionServer needs 4 GiB heap + ≤ 2 GiB direct; Master and ZooKeeper ≈ 1 GiB each. The surefire JVM needs ≈ 2.5 GB.
- **Ports:** 2181 and 16000–16030. Make sure no other HBase instance on the host uses them; otherwise set `hbase.master.port`, `hbase.regionserver.port`, `hbase.master.info.port`, `hbase.regionserver.info.port` and `hbase.zookeeper.property.clientPort` to free values.
- **Leftover processes:** after each run, `stop-hbase.sh`, then `jps` must show no `HMaster`, `HRegionServer`, `HQuorumPeer`, `PerformanceEvaluation` or surefire fork. Kill stragglers by PID only.
- **Where builds happen:** build only in the local copy, never in a shared source tree.

## C. Sources read

hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RegionServerAccounting.java
hbase-server/src/main/java/org/apache/hadoop/hbase/io/util/MemorySizeUtil.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MemStoreFlusher.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RSRpcServices.java (lines 655-690, 1060-1072, method boundaries of 1069/1235/3018)
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/Segment.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/ChunkCreator.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MemStoreLAB.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MemStoreLABImpl.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/OffheapChunk.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/OnheapChunk.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegionServer.java (1800-1826, 2350-2360, 1848, 4000)
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegion.java (937-942, 1346, 1361, 5106-5113)
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MutableSegment.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/CSLMImmutableSegment.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/CompactingMemStore.java (54-57)
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MetricsRegionServerWrapperImpl.java (grep)
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/throttle/FlushThroughputControllerFactory.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/throttle/PressureAwareFlushThroughputController.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/throttle/PressureAwareThroughputController.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/StoreFlusher.java (grep)
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/wal/AbstractFSWAL.java (383-389, 496)
hbase-common/src/main/java/org/apache/hadoop/hbase/ByteBufferKeyValue.java
hbase-common/src/main/java/org/apache/hadoop/hbase/util/ClassSize.java (301-302)
hbase-common/src/main/java/org/apache/hadoop/hbase/io/ByteBuffAllocator.java (160-200)
hbase-common/src/main/resources/hbase-default.xml
hbase-hadoop-compat/src/main/java/org/apache/hadoop/hbase/regionserver/MetricsRegionServerSource.java (grep)
hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/TestRegionServerAccounting.java
hbase-server/src/test/resources/hbase-site.xml (grep)
hbase-mapreduce/src/test/java/org/apache/hadoop/hbase/PerformanceEvaluation.java (grep)
pom.xml (surefire settings)
conf/hbase-env.sh, bin/hbase
https://hbase.apache.org/book.html (table of contents only; section text not retrieved)

## D. Stage-4 feedback

none yet

# hbase.memstore.inmemoryflush.threshold.factor — verification solution  <!-- file: cases/hbase.memstore.inmemoryflush.threshold.factor-checkAndAddToActiveSize-inmemoryFlushSize--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | [`CompactingMemStore.java:444`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/CompactingMemStore.java#L444) `if (!inWalReplay && currActive.getDataSize() > inmemoryFlushSize)` in `checkAndAddToActiveSize` (its twin gate is line 430 in the same method) |
| Pinned source | `rel/2.6.7` |
| Session / date | autonomous stage-3 agent, 2026-12-07 |
| Estimate | `negative`: the in-memory flush threshold bounds only the *active (mutable) segment* of one store; crossing it moves that segment, with all its bytes, into the in-memory compaction pipeline of the same memstore and frees nothing, so the memory held by the memstore (store, region, RegionServer) keeps growing until the disk flush governed by `hbase.hregion.memstore.flush.size` and the blocking/global memstore limits. |
| Ground | The check is a segmentation trigger, not a cap: `tryFlushInMemoryAndCompactingAsync` → `pushActiveToPipeline` → `CompactionPipeline.pushHead` (CompactingMemStore.java:458-468, 548-551; CompactionPipeline.java:76-90) re-labels the segment as immutable and keeps it in memory; total memstore size is `active + pipeline` (CompactingMemStore.java:159-165) and the only paths that shrink it are the disk flush (`snapshot()`, CompactingMemStore.java:197) and, for EAGER/ADAPTIVE, de-duplication of overwritten cells. The memory-significant quantity (memstore data/heap) does not follow this threshold. |

## A. Constraint trace

**A1. The constraint.**

- **Name:** `hbase.memstore.inmemoryflush.threshold.factor` (configuration key). Declared as
  `IN_MEMORY_FLUSH_THRESHOLD_FACTOR_KEY` at
  [`CompactingMemStore.java:59-60`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/CompactingMemStore.java#L59-L60).
  It is **not** in `hbase-default.xml` (grep finds no entry); the Java default is the literal `0.0`
  passed at CompactingMemStore.java:141.
- **Derived limit:** the operand at the check is the per-store field `inmemoryFlushSize`
  (CompactingMemStore.java:72), set once in the constructor (`initInmemoryFlushSize(conf)`,
  CompactingMemStore.java:120, method 133-150) from several sources:
  - factor ≠ 0: `inmemoryFlushSize = (long)(factor * memstoreFlushSize) / numStores`
    (CompactingMemStore.java:142-144), where `memstoreFlushSize` is the region's flush size
    (`RegionServicesForStores.getMemStoreFlushSize()` → `HRegion.getMemStoreFlushSize()`,
    RegionServicesForStores.java:109-111; HRegion.java:933-939: table `MEMSTORE_FLUSHSIZE`, else
    `hbase.hregion.memstore.flush.size`, default 134217728 = 128 MiB, TableDescriptorBuilder.java:229,
    hbase-default.xml:723) and `numStores` is the table's column-family count
    (RegionServicesForStores.java:113-115; clamped to ≥ 1, CompactingMemStore.java:137-139).
  - factor = 0 (the default): `inmemoryFlushSize = 1 * hbase.hregion.memstore.mslab.chunksize - 4`
    (CompactingMemStore.java:145-148; `IN_MEMORY_FLUSH_MULTIPLIER = 1` at line 61;
    `CHUNK_SIZE_KEY` declared at
    [`MemStoreLAB.java:53`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MemStoreLAB.java#L53),
    Java default `2048*1024` at MemStoreLAB.java:54, hbase-default.xml:780-783 also 2097152 — they
    agree; `ChunkCreator.SIZEOF_CHUNK_HEADER = Bytes.SIZEOF_INT` = 4, ChunkCreator.java:55).
    **Default threshold = 2,097,148 bytes per store**, independent of flush size and of the
    number of families.
  - The release note of HBASE-19282 (RELEASENOTES.md:3815) says the default is "10% of region flush
    size"; that is superseded in 2.6.7: the code default factor is 0.0, so the chunk-size branch wins.
  - The constraint is named after the factor because it is the key dedicated to this threshold;
    secondary sources: `hbase.hregion.memstore.mslab.chunksize`, `hbase.hregion.memstore.flush.size`
    (or table `MEMSTORE_FLUSHSIZE`), and the family count.
- **Unit:** factor is dimensionless; `inmemoryFlushSize` is bytes of serialized cell data.
- **Applies only** when the store uses `CompactingMemStore`, i.e. in-memory compaction policy ≠ NONE:
  family attribute `IN_MEMORY_COMPACTION` (BASIC/EAGER/ADAPTIVE), else site key
  `hbase.hregion.compacting.memstore.type` (default `NONE`, CompactingMemStore.java:54-57), for system
  tables `hbase.systemtables.compacting.memstore.type` (HStore.java:362-391). With NONE the store uses
  `DefaultMemStore` and this check never runs.
- **How set:** `hbase-site.xml` on the RegionServer (restart), or per table / per family via the
  descriptor `CONFIGURATION` map (store conf is a `CompoundConfiguration` of site + table + family
  values, StoreUtils.java:173-179, used at HStore.java:262). Read once per memstore construction
  (HStore.java:288), so a change takes effect only when the region is (re)opened: `alter` of the
  table (reopens regions online), table re-create, or RS restart. `update_config` does not
  recompute an existing memstore's threshold.
- **Read by:** the RegionServer (each `CompactingMemStore` instance, one per store).

**A2. What it caps.** The quantity compared is `currActive.getDataSize()`: the sum of
`cell.getSerializedSize()` (Segment.java:174-175) of the cells in the store's **active (mutable,
ConcurrentSkipListMap-indexed) segment** — serialized key+value bytes, not heap size (heap
overhead of CSLM entries and Cell objects is tracked separately, Segment.java:346-360). It
therefore bounds the active segment's data size of one store (heap or off-heap MSLAB bytes, per
`hbase.regionserver.offheap.global.memstore.size`). It does **not** bound the store's memstore
(`active + pipeline`, CompactingMemStore.java:159-165), the region memstore, the RS memstore, or
any disk.

**A3. Mechanism.**

1. Every write (`add`/`upsert`) loops in `AbstractMemStore.doAddOrUpsert`
   (AbstractMemStore.java:138-153): take `getActive()`, call `preUpdate`; retry until it succeeds.
2. `CompactingMemStore.preUpdate` (CompactingMemStore.java:309-317) takes the segment's shared
   lock (`tryLock`, Segment.java:240-242) and calls `checkAndAddToActiveSize` (line 424).
3. Gate (line 430): if not replaying the WAL and `segmentDataSize > inmemoryFlushSize`, refuse
   (return false; the writer spins in step 1 until a new active segment exists). Otherwise
   CAS `dataSize += cellSize` (line 435, Segment.java:255-256) — the size is reserved before the cell
   is inserted (`sizeAddedPreOperation()` true, so `updateMetaInfo` does not add it again,
   Segment.java:308-325).
4. **The entry check**
   [`CompactingMemStore.java:444`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/CompactingMemStore.java#L444):
   after the add, if not replaying and `currActive.getDataSize() > inmemoryFlushSize`, call
   `tryFlushInMemoryAndCompactingAsync` (lines 458-470): one thread wins
   `setInMemoryFlushed()` (MutableSegment.java:113-115), and synchronously runs
   `flushInMemory` → `pushActiveToPipeline(currActive, false)` → `pipeline.pushHead(segment)` and
   `resetActive()` (lines 484-492, 548-553). `pushHead` wraps the segment as an
   `ImmutableSegment` (adding its heap overhead to the region size, CompactionPipeline.java:76-90)
   and keeps it in the pipeline. Then, if no in-memory compaction is running, an
   `InMemoryCompactionRunnable` is submitted to the `RS_IN_MEMORY_COMPACTION` pool
   (`hbase.regionserver.inmemory.compaction.pool.size`, default 10;
   RegionServicesForStores.java:49-53, 97-107). The compactor (MemStoreCompactor.java:87, 140-230)
   flattens the head segment to CellChunkMap/CellArrayMap (BASIC), merges when the pipeline exceeds
   `hbase.hregion.compacting.pipeline.segments.limit` (default 2,
   MemStoreCompactionStrategy.java:38-40, 89-100), or compacts removing obsolete versions (EAGER).
5. Outcome "below": the cell lands in the active segment. Outcome "above": the active segment is
   replaced by an empty one; the old segment's bytes remain in memory in the pipeline. **No memory
   is released and no write is refused or delayed** (other than the brief spin in step 1).
   Memory leaves the memstore only by the disk flush (`snapshot()` pushes active+pipeline to the
   snapshot, CompactingMemStore.java:197-224), which HRegion requests when region
   heap+off-heap size > flush size (HRegion.java:5225-5226, 8613-8617) and enforces by blocking
   writes at `flush size × hbase.hregion.memstore.block.multiplier` (default 4;
   HRegion.java:940-942, 5106-5128).
6. Bounds and bypasses of the operand itself: (a) CAS serialization means every successful add
   starts from a size ≤ threshold, so `activeDataSize ≤ inmemoryFlushSize + largest cell`; one cell
   bigger than the threshold is always admitted into a segment at or below it. (b) WAL replay
   (`inWalReplay`, set by `HStore.startReplayingFromWAL` at region open, HRegion.java:1035-1045)
   skips both 430 and 444: the active segment grows without limit until replay ends. (c) If the
   factor makes the threshold exceed what the region reaches before its disk flush (e.g. factor ≳
   0.9 with one family), the check never fires and the store behaves like a default memstore.

**A4. Other consumers.** In the same memstore: the pipeline segments and the snapshot being
flushed (not counted by line 444); transient extra index memory while a MERGE/COMPACT builds the
substitute segment; MSLAB chunks and the chunk pool (`hbase.hregion.memstore.chunkpool.maxsize`).
Elsewhere in the RS heap: other stores/regions, block cache, RPC buffers and call queues, scanner
results. The caps that actually bound memstore memory are `hbase.hregion.memstore.flush.size`
(per region, via flush request), `hbase.hregion.memstore.block.multiplier` (blocking), and
`hbase.regionserver.global.memstore.size` / `.lower.limit` (RS-wide).

**A5. Evidence beyond the source.**
- HBASE-19282 release note (in-tree `RELEASENOTES.md:3813-3815`,
  https://issues.apache.org/jira/browse/HBASE-19282): CellChunkMap for flushed segments; factor key
  named; its "10%" default is outdated for 2.6.7.
- HBASE-17943 (https://issues.apache.org/jira/browse/HBASE-17943): in-memory flush size per store
  divided by family count (CHANGES.md:4267).
- HBASE-17662 (https://issues.apache.org/jira/browse/HBASE-17662): in-memory flush disabled during
  WAL replay (CHANGES.md:6029).
- HBase reference guide chapter "In-memory Compaction"
  (https://hbase.apache.org/book.html#inmemory_compaction): located but its text could not be
  retrieved, so nothing is relied on from it.
- Existing tests that set the factor: `TestCompactingMemStore.java:786`,
  `TestWalAndCompactingMemStoreFlush.java:128,364,753` (setup pattern reused in B2).

## B. Verification solution

**B1. Claim under test.** For a store with in-memory compaction enabled, varying
`hbase.memstore.inmemoryflush.threshold.factor` (threshold from ~0.67 MB to ≥ the flush size)
changes how often the active segment is pushed to the pipeline (the active segment's data size
follows the threshold), but does **not** change the memory held by the memstore: the region's
memstore data/heap size at a given amount written, and its peak before a disk flush, stay governed
by `hbase.hregion.memstore.flush.size`, not by the threshold.

### B2. Unit tier

**B2a. Environment and build.** JDK 8, Maven ≥ 3.5. Copy the tree to local disk
(`rsync -a <shared source>/ /local/o73/hbase-2.6.7/`) and work only there. New test file
`hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/TestO73InMemoryFlushThreshold.java`
(package `org.apache.hadoop.hbase.regionserver`, so it can use the package-private
`AbstractMemStore.getActive()`, `CompactingMemStore.getInmemoryFlushSize()`,
`isMemStoreFlushingInMemory()`, `Segment.getCellLength()` and the protected `HStore.memstore`).
Build: `mvn -pl hbase-server -am install -DskipTests -Dhadoop.profile=3.0`; run:
`mvn -pl hbase-server test -Dtest=TestO73InMemoryFlushThreshold -Dhadoop.profile=3.0
-Dsurefire.firstPartForkCount=1 -DargLine="-Xmx2g"`. Test data dir is the module's
`target/test-data` on local disk.

Skeleton (per run `r(factor, flushSize, families, replay)`):

```java
@Category({ RegionServerTests.class, MediumTests.class })
public class TestO73InMemoryFlushThreshold {
  @ClassRule public static final HBaseClassTestRule CLASS_RULE =
    HBaseClassTestRule.forClass(TestO73InMemoryFlushThreshold.class);
  @BeforeClass public static void chunks() {        // as TestCompactingMemStore.createChunkCreator
    long global = (long) (Runtime.getRuntime().maxMemory() * 0.4);
    ChunkCreator.initialize(MemStoreLAB.CHUNK_SIZE_DEFAULT, false, global, 0.2f,
      MemStoreLAB.POOL_INITIAL_SIZE_DEFAULT, null, MemStoreLAB.INDEX_CHUNK_SIZE_PERCENTAGE_DEFAULT);
  }
  Result r(Double factor, long flushSize, int fams, boolean replay) throws Exception {
    Configuration conf = HBaseConfiguration.create();
    conf.setLong(HConstants.HREGION_MEMSTORE_FLUSH_SIZE, flushSize);
    if (factor != null) conf.setDouble(CompactingMemStore.IN_MEMORY_FLUSH_THRESHOLD_FACTOR_KEY, factor);
    HBaseTestingUtility htu = new HBaseTestingUtility(conf);
    TableDescriptorBuilder tdb = TableDescriptorBuilder.newBuilder(TableName.valueOf("o73_" + System.nanoTime()));
    for (int i = 0; i < fams; i++) tdb.setColumnFamily(ColumnFamilyDescriptorBuilder
      .newBuilder(Bytes.toBytes("f" + i)).setInMemoryCompaction(MemoryCompactionPolicy.BASIC).build());
    TableDescriptor td = tdb.build();
    RegionInfo ri = RegionInfoBuilder.newBuilder(td.getTableName()).build();
    WAL wal = htu.createWal(conf, htu.getDataTestDir(), ri);
    HRegion region = HRegion.createHRegion(ri, htu.getDataTestDir(), conf, td, wal, true); // rsServices == null
    CompactingMemStore ms = (CompactingMemStore) region.getStore(Bytes.toBytes("f0")).memstore;
    // workload loop: see B2c; record per push the outgoing segment's getDataSize()
  }
}
```

**B2b. Knobs.** Region flush size 64 MiB (67108864; blocking = 256 MiB heap, never reached by the
workload). Family count 1 unless noted. Policy BASIC. Factor values and resulting threshold `T`
(printed from `ms.getInmemoryFlushSize()` and checked against these):

| Run | factor | fams | T (bytes) | why |
|---|---|---|---|---|
| U0 | unset (0.0) | 1 | 2,097,148 | default, chunk-size branch |
| U1 | 0.01 | 1 | 671,088 | threshold 3× below default |
| U2 | 0.1 | 1 | 6,710,886 | threshold 3× above default |
| U3 | 0.5 | 1 | 33,554,432 | threshold near workload size |
| U4 | 1.0 | 1 | 67,108,864 | threshold above total workload: never crossed |
| U5 | 0.1 | 2 | 3,355,443 per store | division by family count |
| U6 | unset + WAL replay | 1 | 2,097,148 | bypass (A3.6b) |
| PC | unset, flush size 8 MiB (8388608) | 1 | 2,097,148 | positive control: blocking cap 32 MiB heap |

All set in the test's `Configuration` (equivalent to `hbase-site.xml`); a new region per run.

**B2c. Workload.** Single thread, N = 40,000 `Put`s to `region.put(p)`, row `String.format("r%015d", i)`
(16 B), family `f0` (and `f1` in U5, both in the same Put), qualifier `q`, value 1000 random bytes,
no tags. Serialized cell size `c = 4+4+(2+16+1+2+1+8+1)+1000 = 1038` B (the test asserts
`Segment.getCellLength(cell) == 1038` on the first cell from `ms.getActive()`; if different, the
predictions scale with the measured `c`). Per store data written: 40,000 × 1038 = 41,520,000 B
(≈ 39.6 MiB), above T for U0-U3 and U5 and below T for U4. Heap per store ≈ 45-50 MB, below the
256 MiB blocking level, and with `rsServices == null` HRegion never flushes to disk
(HRegion.java:8619-8622), so everything written stays in the memstore.
U6: call `ms.startReplayingFromWAL()`, then `ms.add(cell, null)` for 5,000 cells (5,190,000 B),
then `ms.stopReplayingFromWAL()` and add one more cell.
PC: same put loop, catching `RegionTooBusyException`; stop at the first one.

**B2d. Observables and instruments.** In-test, after every put: `MutableSegment a = ms.getActive()`;
if `a != prev`, record `prev.getDataSize()` (the operand value at line 444 when the push happened)
and increment `pushes`; `prev = a`. At the end (after polling `ms.isMemStoreFlushingInMemory()`
until false, ≤ 30 s): `maxPushed` = max recorded, `finalActive = ms.getActive().getDataSize()`,
`storeData = ms.size().getDataSize()`, `storeHeap = ms.size().getHeapSize()`,
`regionData = region.getMemStoreDataSize()`, `regionHeap = region.getMemStoreHeapSize()`,
`pipelineSegs = ms.getImmutableSegments().getNumOfSegments()`. PC: `region.getMemStoreHeapSize()`
at the exception and the number of successful puts. Print one line per run. Not observable here:
actual JVM heap occupied (only HBase's accounting) — the cluster tier covers that.

**B2e. Procedure.**
1. Copy the tree, add the test file, build (B2a).
2. Run the test; it executes U0-U6 and PC in order, each with a fresh region, closing the region
   (`HBaseTestingUtility.closeRegionAndWAL(region)`) after each.
3. Collect the printed lines from `hbase-server/target/surefire-reports/*-output.txt`.
4. `rm -rf hbase-server/target/test-data`.

**B2f. Predictions** (c = 1038 B, single writer, so the bound in A3.6a is exact):

| Run | pushes | maxPushed (B) | storeData (B) | regionHeap |
|---|---|---|---|---|
| U0 | 19 | 2,097,798 (= 2021 cells) | 41,520,000 | H0 (reference) |
| U1 | 61 | 671,586 (647 cells) | 41,520,000 | ≤ H0 (more cells flattened) |
| U2 | 6 | 6,711,708 (6466 cells) | 41,520,000 | ≥ H0, ≤ H4 |
| U3 | 1 | 33,555,426 (32327 cells) | 41,520,000 | between H0 and H4 |
| U4 | 0 | — (finalActive = 41,520,000) | 41,520,000 | H4 (all in CSLM) |
| U5 | 12 per store | 3,355,854 per store | 41,520,000 per store, region 83,040,000 | — |
| U6 | 0 during replay | — (active = 5,190,000 > T) | 5,190,000 then push on next add | — |
| PC | — | — | — | first `RegionTooBusyException` when regionHeap > 33,554,432; regionHeap ≤ 33,554,432 + one cell's heap |

In every run `T < maxPushed ≤ T + 1038` and `storeData` is identical (41,520,000) regardless of T:
the threshold controls segment size, not memstore size. Heap differs between runs only by index
overhead (a few MB out of ~45 MB), and in the direction of *less* heap for *smaller* T, never a
bound proportional to T.

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| `storeData`/`regionData` decrease with T (e.g. U1 holds ≈ T, not 41.5 MB) | memstore usage follows the knob: **claim refuted** (positive estimate correct) |
| `storeData` = 41,520,000 for U0-U4, `maxPushed` tracks T as tabled, PC blocks near 32 MiB heap | usage flat while the operand and the positive control move: **claim confirmed** |
| `maxPushed > T + 1038` in single-thread runs | mechanism differs from A3 (overshoot path not traced): re-trace before concluding |
| `pushes = 0` in U0-U3 | threshold never reached / IMC not active (check store uses `CompactingMemStore`): **not confirmed** |
| PC never throws `RegionTooBusyException` | control did not move; workload cannot show a binding cap: **not confirmed** |
| U6 active stays ≤ T during replay | replay bypass absent; correct A3.6b |

**B2h. Controls.** U4 is the in-run baseline (threshold out of reach) for heap/data; U5 isolates
the family-count division; `ms.getInmemoryFlushSize()` is printed to rule out a misapplied knob;
PC uses the same workload against a cap known to bind (blocking multiplier × flush size);
no disk flush can happen (no RS services), so equal `storeData` cannot be explained by flushes.

### B3. Cluster tier

**B3a. Environment and build.** One Linux host, ≥ 8 GB RAM, ≥ 20 GB free local disk at
`$R=/local/o73` (local, not NFS). Build in the local copy:
`mvn clean install -DskipTests -Dhadoop.profile=3.0` then
`mvn package assembly:single -DskipTests -Dhadoop.profile=3.0`; unpack
`hbase-assembly/target/hbase-2.6.7-bin.tar.gz` to `$R/hbase` (`HBASE_HOME`). (`hbase pe` needs the
`hbase-mapreduce` test jar, which the bin tarball includes under `lib/`; if `hbase pe` reports
ClassNotFound, add `hbase-mapreduce/target/hbase-mapreduce-2.6.7-tests.jar` to `HBASE_CLASSPATH`.)
Pseudo-distributed on the local filesystem, three processes started individually (no ssh):
HQuorumPeer (ZooKeeper), HMaster, HRegionServer.

`$R/hbase/conf/hbase-env.sh`:
```
export JAVA_HOME=<jdk8>
export HBASE_HEAPSIZE=4g
export HBASE_MANAGES_ZK=true
export HBASE_LOG_DIR=/local/o73/logs
export HBASE_PID_DIR=/local/o73/pids
```
`$R/hbase/conf/hbase-site.xml`:
```
hbase.cluster.distributed                   true
hbase.rootdir                               file:///local/o73/root
hbase.wal.dir                               file:///local/o73/wal
hbase.tmp.dir                               /local/o73/tmp
hbase.zookeeper.property.dataDir            /local/o73/zk
hbase.zookeeper.quorum                      localhost
hbase.zookeeper.property.clientPort         22181
hbase.master.port / hbase.master.info.port  26000 / 26010
hbase.regionserver.port / .info.port        26020 / 26030
hbase.unsafe.stream.capability.enforce      false
hbase.regionserver.region.split.policy      org.apache.hadoop.hbase.regionserver.DisabledRegionSplitPolicy
```
(Split disabled so the workload stays in one region; the table descriptor carries no split policy,
so `hbase pe` will not re-create the table.) Logging: append to `conf/log4j2.properties`
```
logger.o73cms.name = org.apache.hadoop.hbase.regionserver.CompactingMemStore
logger.o73cms.level = TRACE
logger.o73flush.name = org.apache.hadoop.hbase.regionserver.HRegion
logger.o73flush.level = DEBUG
```
(TRACE prints "IN-MEMORY FLUSH: Pushing active segment into compaction pipeline", CompactingMemStore.java:485; INFO prints the per-store threshold at line 121-124.)

**B3b. Knobs.** Table `TestTable`, one family `info0`, `IN_MEMORY_COMPACTION => 'BASIC'`, region
flush size default 128 MiB. Factor set as a table `CONFIGURATION` value; for each value the table
is dropped and re-created (no restart). With one family:

| Run | factor | T (bytes) |
|---|---|---|
| C0 | unset | 2,097,148 |
| C1 | 0.005 | 671,088 |
| C2 | 0.1 | 13,421,772 |
| C3 | 0.5 | 67,108,864 |
| C4 | 0.9 | 120,795,955 (near/above what the region reaches before disk flush) |
| PC | unset, `MEMSTORE_FLUSHSIZE => '33554432'` | 2,097,148 (positive control: flush size 32 MiB) |

**B3c. Workload.** `hbase pe --nomapred --table=TestTable --families=1 --valueSize=1000
--rows=400000 --autoFlush=false sequentialWrite 1`: 400,000 rows × cell 1052 B (26-B row,
family `info0`, qualifier `0`: 8 + 44 + 1000) ≈ 420.8 MB through the normal client and WAL path;
≈ 3-4 disk flushes at 128 MiB heap, ≈ 12-14 in PC. Runtime ~1-3 min per run.

**B3d. Observables and instruments.**
- Region memstore data size: `curl -s 'http://localhost:26030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=Regions'`,
  attribute `Namespace_default_table_TestTable_region_<enc>_metric_memStoreSize`, and RS-wide
  `memStoreSize`, `memStoreHeapSize`, `memStoreOffHeapSize`, `flushedMemstoreBytes` from
  `...name=RegionServer,sub=Server`; sampled every 1 s during the PE run into a CSV
  (timestamp, region memStoreSize, memStoreHeapSize). Peak = max sample.
- Threshold actually applied: RS log line "Store=info0, in-memory flush size threshold=…" after
  each create.
- In-memory flush count: `grep -c 'IN-MEMORY FLUSH: Pushing active segment' $HBASE_LOG_DIR/*regionserver*.log`
  (delta per run); disk flush count and flushed sizes: `grep 'Finished flush of'` (HRegion DEBUG/INFO).
- Flushed HFile sizes: `du -b /local/o73/root/data/default/TestTable/*/info0/*` right after the run
  (before compactions merge them; also visible in the "Finished flush" lines).
- Process heap context (secondary): `jstat -gcutil <RS pid> 1000`.
- Not observable directly: the active segment's size (no metric); inferred from the in-memory
  flush count ≈ data per disk flush / T.

**B3e. Procedure.**
1. `mkdir -p /local/o73/{root,wal,tmp,zk,logs,pids}`; check ports 22181, 26000-26030 free
   (`ss -ltn`).
2. `bin/hbase-daemon.sh start zookeeper; bin/hbase-daemon.sh start master; bin/hbase-daemon.sh start regionserver`;
   wait for `status` in `hbase shell` to show 1 live server.
3. For each run C0…C4, PC:
   a. `hbase shell`: `disable 'TestTable'; drop 'TestTable'` (if present), then e.g.
      `create 'TestTable', {NAME => 'info0', IN_MEMORY_COMPACTION => 'BASIC'}, CONFIGURATION => {'hbase.memstore.inmemoryflush.threshold.factor' => '0.1'}`
      (omit `CONFIGURATION` for C0; for PC use `create 'TestTable', {NAME => 'info0', IN_MEMORY_COMPACTION => 'BASIC'}, MEMSTORE_FLUSHSIZE => '33554432'`).
   b. Confirm the threshold log line shows the tabled T.
   c. Start the 1-s JMX sampler, record the log line counts, run PE (B3c), wait 30 s, stop the sampler.
   d. Record: peak region memStoreSize, peak memStoreHeapSize, number of disk flushes and their
      sizes, in-memory flush count, HFile sizes.
4. Stop: `bin/hbase-daemon.sh stop regionserver; bin/hbase-daemon.sh stop master; bin/hbase-daemon.sh stop zookeeper`;
   `jps` shows none of HRegionServer, HMaster, HQuorumPeer.

**B3f. Predictions.**
- Peak region memStoreSize (data) for C0-C4: each within ~90-150 MB (flush requested when
  heap > 134,217,728; data is somewhat below heap; overshoot by in-flight writes during the flush),
  max/min across C0-C4 ≤ 1.3 while T varies 180×. C1 (T = 0.67 MB) does **not** keep the region
  near 0.67 MB; C0 not near 2 MB.
- Disk flush count 3-4 per run for C0-C4; flushed sizes ≈ equal (if anything slightly larger
  data per flush for small T, since flattened segments carry less index heap).
- In-memory flush count per disk flush ≈ (data per flush)/T: C1 ≈ 150-180, C0 ≈ 50-60,
  C2 ≈ 8-9, C3 ≈ 1, C4 0 or 1.
- PC: peak region memStoreSize ≈ 25-40 MB, ≈ 12-14 disk flushes: usage follows the flush size.
- The claim is wrong if peak memstore size scales with T (e.g. C1 peak ≪ C3 peak by about the T
  ratio) or the disk flush count changes with T as it does with the flush size in PC.

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| Peak region memStoreSize proportional to T across C0-C4 | usage follows the knob: **claim refuted** |
| Peaks equal within ±30 % across C0-C4, in-memory flush counts scale ~1/T, PC peak ≈ ¼ of C0 | usage flat while operand and positive control move: **claim confirmed** |
| In-memory flush count 0 in C0-C2 | IMC not active (family policy not applied) or threshold not reached: **not confirmed** |
| PC peak not lower than C0 | control did not move (flush size not applied): **not confirmed** |
| Logged T differs from table | knob not applied as designed; fix setup before reading |

**B3h. Controls.** Same table shape, workload and host for all runs; C4 is the effectively-off
baseline; PC changes only the known binding cap with T fixed at the default (factor unset, so T
does not depend on flush size); threshold verified from the RS log each run; splits disabled so
one region carries all data; table re-created per run so no carried-over memstore.

**B4. Risks and cleanup.** Unit: test data under `hbase-server/target/test-data` (≈ 100 MB WAL),
delete after; ~2 GB test heap. Cluster: ≈ 420 MB HFiles + WAL per run, ≤ 4 GB total with archive;
RS heap 4 GB (keep host RAM ≥ 8 GB); non-default ports to avoid colliding with other users;
everything under `/local/o73` on local disk. Cleanup: stop daemons (B3e step 4), verify with
`jps` that no HMaster/HRegionServer/HQuorumPeer/PE process remains, `rm -rf /local/o73`. Never build
in the shared source tree.

## C. Sources read

hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/CompactingMemStore.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/AbstractMemStore.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/Segment.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MutableSegment.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/CompactionPipeline.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RegionServicesForStores.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MemStoreLAB.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/ChunkCreator.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MemStoreCompactor.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MemStoreCompactionStrategy.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/AdaptiveMemStoreCompactionStrategy.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HStore.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegion.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/StoreUtils.java
hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/TestCompactingMemStore.java
hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/TestWalAndCompactingMemStoreFlush.java
hbase-mapreduce/src/test/java/org/apache/hadoop/hbase/PerformanceEvaluation.java
hbase-hadoop-compat/src/main/java/org/apache/hadoop/hbase/regionserver/MetricsRegionServerSource.java
hbase-common/src/main/java/org/apache/hadoop/hbase/HConstants.java
hbase-client/src/main/java/org/apache/hadoop/hbase/client/TableDescriptorBuilder.java
hbase-common/src/main/resources/hbase-default.xml
conf/hbase-env.sh, conf/log4j2.properties
RELEASENOTES.md, CHANGES.md
https://hbase.apache.org/book.html (table of contents only; chapter text not retrievable)
https://issues.apache.org/jira/browse/HBASE-19282, HBASE-17943, HBASE-17662 (cited via in-tree release notes/changes)

## D. Stage-4 feedback

none yet

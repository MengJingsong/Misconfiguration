# hbase.memstore.inmemoryflush.threshold.factor — verification solution  <!-- file: cases/hbase.memstore.inmemoryflush.threshold.factor-checkAndAddToActiveSize-inmemoryFlushSize--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | [`CompactingMemStore.java:430`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/CompactingMemStore.java#L430) — `if (!inWalReplay && segmentDataSize > inmemoryFlushSize)` in `CompactingMemStore.checkAndAddToActiveSize` (not a helper unit) |
| Pinned source | `rel/2.6.7` |
| Session / date | agent, 2026-12-07 |
| Estimate | `positive` — the threshold `inmemoryFlushSize` (set by `hbase.memstore.inmemoryflush.threshold.factor`, else by the MSLAB chunk size) caps the data bytes held in each compacting store's **active (mutable, skip-list-indexed) segment** at `T + one cell`: a CAS admits a cell only while the segment is at or below `T`, and the segment is pushed to the read-only pipeline as soon as it passes `T`. The cap applies to that segment only, not to the store's or region's total memstore, and it is switched off during WAL replay. |
| Ground | — |

## A. Constraint trace

**A1. The constraint.**

- **Name:** `hbase.memstore.inmemoryflush.threshold.factor` (exact key, no placeholder). It is one of several sources of the
  runtime limit `CompactingMemStore.inmemoryFlushSize` (field, `CompactingMemStore.java:72`), which is the operand at the check.
- **Kind:** configuration key (double, a fraction).
- **Declared:** [`CompactingMemStore.java:59`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/CompactingMemStore.java#L59-L60)
  (`IN_MEMORY_FLUSH_THRESHOLD_FACTOR_KEY = "hbase.memstore.inmemoryflush.threshold.factor"`). It has **no entry in
  `hbase-common/src/main/resources/hbase-default.xml`** (grep finds no match), so the Java default applies.
- **Unit:** the factor has no unit; the result `inmemoryFlushSize` is in **bytes of cell data**: the sum of `Cell.getSerializedSize()`
  (`Segment.java:174`) over the cells in the active segment.
- **How the limit is derived** (`initInmemoryFlushSize`, `CompactingMemStore.java:133-149`, called once from the constructor at
  `CompactingMemStore.java:120`):
  - `factor = conf.getDouble(KEY, 0.0)` (`:141`). If `factor != 0.0`:
    `inmemoryFlushSize = (long)(factor * memstoreFlushSize) / numStores` (`:144`), where `memstoreFlushSize` is the region's
    disk-flush size (`RegionServicesForStores.getMemStoreFlushSize` → `HRegion.getMemStoreFlushSize`, `RegionServicesForStores.java:109-111`;
    set at `HRegion.java:929-939` from the table attribute `MEMSTORE_FLUSHSIZE`, or else `hbase.hregion.memstore.flush.size`, default
    134217728 in `hbase-default.xml:723-724`). `numStores` is the table's column-family count (`RegionServicesForStores.java:113-115`),
    with a floor of 1 (`:137-139`).
  - If the factor is unset or 0.0 (**the default**): `inmemoryFlushSize = 1 * hbase.hregion.memstore.mslab.chunksize − 4`
    (`:146-148`; `IN_MEMORY_FLUSH_MULTIPLIER = 1` at `:61`; `MemStoreLAB.CHUNK_SIZE_KEY`/`CHUNK_SIZE_DEFAULT = 2048*1024` at
    `MemStoreLAB.java:53-54`, same value 2097152 in `hbase-default.xml:780-781`; `ChunkCreator.SIZEOF_CHUNK_HEADER = 4` at
    `ChunkCreator.java:55`). **Default threshold = 2,097,148 bytes** per compacting store.
  - Other sources named here because they set the limit: `hbase.hregion.memstore.mslab.chunksize` (when the factor is 0),
    `hbase.hregion.memstore.flush.size` / table `MEMSTORE_FLUSHSIZE` and the number of column families (when the factor is non-zero).
    The factor was chosen for the file name because it is the key meant for tuning this threshold. The older release note
    (HBASE-19282, `RELEASENOTES.md:3815`) says the default is "10% of region flush size"; in 2.6.7 the code (`:141-148`) uses the chunk-size
    default instead, and the code is what runs.
- **Where it is read:** the RegionServer (or the in-process region in a test), once per store when the store's memstore is
  built. `conf` here is the store configuration `CompoundConfiguration(site conf + table values + CF configuration + CF values)`
  (`HStore.java:262`, `StoreUtils.java:173-179`), so it can be set in **`hbase-site.xml`** (all compacting stores, RS restart),
  as a **table attribute** (`TableDescriptorBuilder.setValue`, as `AcidGuaranteesTestBase.java:84` does) or as a **column-family
  `CONFIGURATION`** entry (`alter ... {NAME=>'cf', CONFIGURATION=>{...}}`, `hbase-shell/src/main/ruby/hbase/admin.rb:1183,1379-1385`).
  Because the value is read only in the `CompactingMemStore` constructor, a change takes effect only when the region (store) is
  reopened: a table/CF `alter` reopens the regions; a site change needs an RS restart. `update_config` does not reach it
  (`HStore.onConfigurationChange`, `HStore.java:2195-2201`, does not rebuild the memstore).
- **Precondition:** the check exists only in `CompactingMemStore`, which is used only when the CF's in-memory compaction policy is
  not `NONE` (`HStore.java:362-392`): CF attribute `IN_MEMORY_COMPACTION` (BASIC/EAGER/ADAPTIVE), else
  `hbase.hregion.compacting.memstore.type` (Java default `NONE`, `CompactingMemStore.java:54-57`; not in `hbase-default.xml`). With
  the default `NONE`, `DefaultMemStore` is used and this constraint does nothing.

**A2. What it caps.** RegionServer **heap** (or off-heap, if MSLAB chunks are off-heap) held by the **active segment** of one
compacting store: the mutable `MutableSegment` whose cells are indexed by a `ConcurrentSkipListMap` (`MutableSegment.java:40-42`,
per-cell index cost `ClassSize.CONCURRENT_SKIPLISTMAP_ENTRY`, `MutableSegment.java:126-128`, `ClassSize.java:301-302`). The quantity
compared is `currActive.getDataSize()`, the segment's running sum of cell serialized sizes, kept with a CAS
(`Segment.java:216-217, 255-256`). It does **not** cap the store's or region's total memstore: cells leave the active segment for
the compaction pipeline (still in memory) and leave memory only at the disk flush, which other limits govern
(`hbase.hregion.memstore.flush.size`, global memstore limits).

**A3. Mechanism.**

1. Every add or upsert into a store goes through `AbstractMemStore.doAddOrUpsert` (`AbstractMemStore.java:138-154`), which loops:
   `preUpdate(currentActive, cell, …)`; when it succeeds the cell is inserted (`doAdd`/`doUpsert`), otherwise it retries with
   `getActive()`, which may now be a new segment.
2. `CompactingMemStore.preUpdate` (`CompactingMemStore.java:309-318`) takes the segment's shared lock and calls
   `checkAndAddToActiveSize` (`:423-448`).
3. **The check** [`CompactingMemStore.java:430`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/CompactingMemStore.java#L430):
   `if (!inWalReplay && segmentDataSize > inmemoryFlushSize) break;`, inside a CAS loop (`:428-442`):
   - **Size at or below `T`**: the cell's size is reserved with `compareAndSetDataSize(size, size + cellSize)` (`:435`) and added to
     the region accounting (`:436-438`); `successAdd = true`. `Segment.updateMetaInfo` then adds 0 to the data size, because the size
     was already added before the operation (`Segment.java:307-327`, `sizeAddedPreOperation()` returns true at `CompactingMemStore.java:326-328`).
   - **Size above `T`**: no reservation; `successAdd = false`, so `preUpdate` releases the lock and returns false, and the caller retries.
4. The second check at `:444` (`currActive.getDataSize() > inmemoryFlushSize`) calls `tryFlushInMemoryAndCompactingAsync` (`:458-472`):
   one thread wins `setInMemoryFlushed()` (`MutableSegment.java:113-115`) and calls `flushInMemory(currActive)` →
   `pushActiveToPipeline` (`:484-492, 548-553`), which makes the segment an immutable pipeline head (`CompactionPipeline.java:76-90`) and
   calls `resetActive()` (new empty active, `AbstractMemStore.java:89-100`). It then dispatches `InMemoryCompactionRunnable` to the RS
   in-memory-compaction pool (`:461-469`). The cell that was refused in step 3 goes into the new active segment on retry.
5. **Background effect:** `MemStoreCompactor.doCompaction` (`MemStoreCompactor.java:140-160`) asks the strategy for an action. With BASIC,
   it is FLATTEN, or MERGE once there are more than `hbase.hregion.compacting.pipeline.segments.limit` (default 2) segments
   (`MemStoreCompactionStrategy.java:35-37, 89-101`, `BasicMemStoreCompactionStrategy.java`). Flattening (`CompactionPipeline.java:212-245`)
   replaces the skip-list index with a `CellChunkMap` (MSLAB on, the default, `CompactingMemStore.java:111-117`; `SegmentFactory.java:105-112`).
   Each cell's index cost changes from `CONCURRENT_SKIPLISTMAP_ENTRY` + the cell object to `CELL_CHUNK_MAP_ENTRY` (`CellChunkImmutableSegment.java:93-102, 124-126`).
6. **Bound:** every successful CAS starts from a size `≤ T`, so the active segment's data size never exceeds `T + (largest single cell)`,
   even with concurrent writers (the CAS orders them). With equal cell sizes `c`, a pushed segment always holds exactly
   `n = floor(T/c) + 1` cells, i.e. `s = n·c` bytes.
7. **Bypasses / overshoot:**
   - **WAL replay:** `inWalReplay` (`:76, 288-298`) turns off both checks (`:430, :444`) while `HRegion.initialize` replays recovered
     edits (`HRegion.java:1035-1045`). The active segment then grows without this cap, bounded only by the region flush during replay
     (`HRegion.java:5570-5571`).
   - **One cell larger than `T`:** it is admitted into an empty segment (size 0 ≤ T) and then flushed; the segment exceeds `T` by that
     cell (HBASE-26210 test `TestHStore.java:2122-2140`).
   - **Policy `NONE`:** no check at all (A1 precondition).
   - **`T` at or above the region's flush size** (for example factor ≥ 1 with one CF): in practice the store is flushed to disk before any
     in-memory flush happens, so the region flush size bounds the active segment.

**A4. Other consumers.** Outside this cap, in the same memstore: pipeline segments (flattened or merged, still in memory until the
disk flush), the snapshot during a flush, other stores and regions, and `DefaultMemStore` stores (system tables use `NONE` by default,
`hbase-default.xml:334-335`). MSLAB chunks: each segment has its own MSLAB (new segment per `resetActive`), and its 2 MiB chunks stay
referenced by the flattened segment. So actual heap for cell data is about `segments × chunks per segment × chunk size`, which can be more
than the data size (with the default `T = chunk − 4` the cell that crosses `T` does not fit in the first chunk and opens a second one).
Freed chunks return to the chunk pool (`hbase.hregion.memstore.chunkpool.maxsize` default 1.0, `MemStoreLAB.java:62-64`), so they stay
on the heap. Block cache, RPC buffers and call queues, WAL ring buffer.

**A5. Evidence beyond the source.**

- `CHANGES.md:6278` HBASE-14920 "Compacting Memstore" (https://issues.apache.org/jira/browse/HBASE-14920): the feature's origin.
- `CHANGES.md:6029` HBASE-17662 "Disable in-memory flush when replaying from WAL" (https://issues.apache.org/jira/browse/HBASE-17662): the `inWalReplay` bypass.
- `CHANGES.md:4267` HBASE-17943 "The in-memory flush size is different for each CompactingMemStore located in the same region": the `/ numStores`.
- `CHANGES.md:2154` HBASE-20542 "Better heap utilization for IMC with MSLABs" (https://issues.apache.org/jira/browse/HBASE-20542): matches the chunk-size default in the code.
- `RELEASENOTES.md:3815` HBASE-19282: names the key; its "10% of region flush size" default is out of date for 2.6.7 (see A1).
- `CHANGES.md:6250` HBASE-16153: corrected the key's spelling.
- Tests that set the key and read back `getInmemoryFlushSize()`: `TestHStore.java:2071-2078`, `TestWalAndCompactingMemStoreFlush.java:119-128`.
- JIRA pages were not opened; only their titles in the local `CHANGES.md` were read.

## B. Verification solution

**B1. Claim under test.** For a store with a compacting memstore (`IN_MEMORY_COMPACTION=BASIC`), the active segment's data size never
exceeds `T + one cell`, where `T = (long)(factor × flushSize)/numCFs` (or `chunksize − 4` when the factor is unset). When the active
segment passes `T` it is pushed into the pipeline: about `W/(T+c)` times for `W` bytes written, and the skip-list-indexed cells left in the
RegionServer heap afterwards are the remainder (≈ `W mod s`), not `W`. The total memstore data size is `W` whatever the factor. The claim is
wrong if the active segment grows past `T + c` outside WAL replay.

### B2. Unit tier

**B2a. Environment and build.** Linux, JDK 8, Maven ≥ 3.5. Copy the tree to local disk, never building in the shared copy:
`WORK=/mydata/$USER-s4/o72 && mkdir -p $WORK && rsync -a ~/hbase-2.6.7/ $WORK/hbase-src/`. Build:
`cd $WORK/hbase-src && mvn -pl hbase-server -am install -DskipTests -Dhadoop.profile=3.0`. Add the test below as
`$WORK/hbase-src/hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/TestInMemoryFlushThresholdBound.java` (it must be
in package `org.apache.hadoop.hbase.regionserver` because it uses package-private `getActive()`, `getInmemoryFlushSize()`,
`isMemStoreFlushingInMemory()` and the `HStore.memstore` field). hbase-server tests in 2.6.7 use JUnit 5 (`org.junit.jupiter`, as in
`TestCompactingMemStore.java:57-68`). Run it with
`mvn -pl hbase-server test -Dtest=TestInMemoryFlushThresholdBound -Dhadoop.profile=3.0 -Dsurefire.failIfNoSpecifiedTests=false`.
The surefire fork's default heap is enough (W ≈ 63 MB per case; the region is closed after each case); if needed add `-DargLine=-Xmx2g`.

> **A1 (stage 4, 2026-12-10; runbook, before any reading).** Replaces the copy and build commands above. The tier runs on
> node `pc72` from a per-case copy made with `experiments/capacity-enforcement-exp/hbase/stage4-runtime-verification/jingsong/copy-source.sh`
> into `/mydata/jingsong-s4-hbase/<stem>-run1/src` (never `mvn install`: every `org.apache.hbase:*:2.6.7` module is already in
> `~/.m2` from the node's build, environment.md §3, and an install from a case copy would overwrite it). The test file is the
> harness copy `harness/TestInMemoryFlushThresholdBound.java` (A2), copied into the place named above. Command (Maven online):
> `mvn -B -pl hbase-server test -Dtest=TestInMemoryFlushThresholdBound -Dhadoop.profile=3.0 -DfailIfNoTests=false
> -Dsurefire.failIfNoSpecifiedTests=false -Dsurefire.firstPartForkCount=1 -Dsurefire.secondPartForkCount=1 -Dimf.out=<readings.txt>`,
> run by `harness/unit-run.sh run`. No `-DargLine` (it would replace `${hbase-surefire.argLine}`; the module default
> `-Xmx2200m -Xms1000m` holds W). Readings are read from `readings.txt` and the surefire counts (Tests run / Failures / Errors),
> not from Maven's exit code.

```java
package org.apache.hadoop.hbase.regionserver;

import java.io.IOException;
import java.util.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicLong;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.*;
import org.apache.hadoop.hbase.client.*;
import org.apache.hadoop.hbase.testclassification.MediumTests;
import org.apache.hadoop.hbase.testclassification.RegionServerTests;
import org.apache.hadoop.hbase.util.Bytes;
import org.apache.hadoop.hbase.wal.WAL;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

@Tag(RegionServerTests.TAG) @Tag(MediumTests.TAG)
public class TestInMemoryFlushThresholdBound {
  static final byte[] F0 = Bytes.toBytes("info0"), F1 = Bytes.toBytes("info1"), Q = Bytes.toBytes("0");
  static final int N = 60000, VLEN = 1000;          // cell = 8 + 44 + 1000 = 1052 bytes
  static final long FLUSH = 268435456L;              // region flush size 256 MiB > W

  public static class RecordingCMS extends CompactingMemStore {
    final AtomicLong maxActive = new AtomicLong();
    final List<Long> flushed = Collections.synchronizedList(new ArrayList<>());
    public RecordingCMS(Configuration c, CellComparator cmp, HStore s, RegionServicesForStores r,
        MemoryCompactionPolicy p) throws IOException { super(c, cmp, s, r, p); }
    @Override protected boolean checkAndAddToActiveSize(MutableSegment a, Cell cell, MemStoreSizing ms) {
      boolean ok = super.checkAndAddToActiveSize(a, cell, ms);
      maxActive.accumulateAndGet(a.getDataSize(), Math::max);   // operand of line 430, after this add
      return ok;
    }
    @Override protected void flushInMemory(MutableSegment a) {
      flushed.add(a.getDataSize()); super.flushInMemory(a);
    }
  }

  static byte[] row(long i) { return Bytes.toBytes(String.format("%026d", i)); }  // 26 bytes, like PE

  void runCase(String label, Double factor, Integer chunk, int cfs, int threads, boolean replay)
      throws Exception {
    Configuration conf = HBaseConfiguration.create();
    conf.set(HStore.MEMSTORE_CLASS_NAME, RecordingCMS.class.getName());
    conf.setLong(HConstants.HREGION_MEMSTORE_FLUSH_SIZE, FLUSH);
    if (factor != null) conf.setDouble(CompactingMemStore.IN_MEMORY_FLUSH_THRESHOLD_FACTOR_KEY, factor);
    if (chunk != null) conf.setInt(MemStoreLAB.CHUNK_SIZE_KEY, chunk);
    HBaseTestingUtility htu = HBaseTestingUtility.createLocalHTU(conf);
    TableDescriptorBuilder tdb = TableDescriptorBuilder.newBuilder(TableName.valueOf("IMF_" + label));
    for (byte[] f : (cfs == 2 ? new byte[][] { F0, F1 } : new byte[][] { F0 })) {
      tdb.setColumnFamily(ColumnFamilyDescriptorBuilder.newBuilder(f)
        .setInMemoryCompaction(MemoryCompactionPolicy.BASIC).build());
    }
    TableDescriptor td = tdb.build();
    RegionInfo ri = RegionInfoBuilder.newBuilder(td.getTableName()).build();
    WAL wal = HBaseTestingUtility.createWal(conf, htu.getDataTestDir(), ri);
    HRegion region = htu.createLocalHRegion(ri, conf, td, wal);
    HStore store = region.getStore(F0);
    RecordingCMS cms = (RecordingCMS) store.memstore;
    long T = cms.getInmemoryFlushSize();
    byte[] value = new byte[VLEN];
    if (replay) store.startReplayingFromWAL();
    ExecutorService ex = Executors.newFixedThreadPool(threads);
    List<Future<?>> fs = new ArrayList<>();
    for (int t = 0; t < threads; t++) {
      final int tt = t;
      fs.add(ex.submit(() -> { for (int i = tt; i < N; i += threads) {
        Put p = new Put(row(i)); p.addColumn(F0, Q, value); p.setDurability(Durability.SKIP_WAL);
        region.put(p); } return null; }));
    }
    for (Future<?> f : fs) f.get();
    ex.shutdown();
    long activeAfterLoad = cms.getActive().getDataSize();
    if (replay) {                         // leave replay, then one more put
      store.stopReplayingFromWAL();
      Put p = new Put(row(N)); p.addColumn(F0, Q, value); p.setDurability(Durability.SKIP_WAL); region.put(p);
    }
    while (cms.isMemStoreFlushingInMemory()) Thread.sleep(50);   // let in-memory compaction finish
    System.out.println("IMF-RESULT " + label + " T=" + T + " cell=" + MutableSegment.getCellLength(
        new KeyValue(row(0), F0, Q, 1L, value)) + " flushes=" + cms.flushed.size()
      + " flushedSizes(distinct)=" + new TreeSet<>(cms.flushed) + " maxActive=" + cms.maxActive.get()
      + " activeAfterLoad=" + activeAfterLoad + " activeEnd=" + cms.getActive().getDataSize()
      + " regionDataSize=" + region.getMemStoreDataSize() + " storeHeap=" + cms.heapSize()
      + " regionHeap=" + region.getMemStoreHeapSize());
    HBaseTestingUtility.closeRegionAndWAL(region);
    htu.cleanupTestDir();
  }

  @Test public void u1Default()      throws Exception { runCase("u1", null,  null,    1, 1, false); }
  @Test public void u2Chunk1M()      throws Exception { runCase("u2", null,  1048576, 1, 1, false); }
  @Test public void u3F0005()        throws Exception { runCase("u3", 0.005, null,    1, 1, false); }
  @Test public void u4F002()         throws Exception { runCase("u4", 0.02,  null,    1, 1, false); }
  @Test public void u5F01()          throws Exception { runCase("u5", 0.1,   null,    1, 1, false); }
  @Test public void u6F05Control()   throws Exception { runCase("u6", 0.5,   null,    1, 1, false); }
  @Test public void u7F002TwoCF()    throws Exception { runCase("u7", 0.02,  null,    2, 1, false); }
  @Test public void u8F002Threads8() throws Exception { runCase("u8", 0.02,  null,    1, 8, false); }
  @Test public void u9F002Replay()   throws Exception { runCase("u9", 0.02,  null,    1, 1, true); }
}
```

(`createLocalHRegion(RegionInfo, Configuration, TableDescriptor, WAL)` initializes the `ChunkCreator` singleton,
`HBaseTestingUtility.java:2106-2109`. The constructor is found by assignable parameter types, `ReflectionUtils.java:102-117`, so
`CellComparator` in the subclass signature matches. With no RegionServerServices the region does not flush to disk on its own and
uses the test in-memory-compaction pool, `RegionServicesForStores.java:88-106`.)

> **A2 (stage 4, 2026-12-10; harness and observables, before any reading).** The class actually run is
> `harness/TestInMemoryFlushThresholdBound.java`: the class above (same `RecordingCMS`, same `runCase` workload and the same
> nine cases with the same knobs), with four changes. (1) **One `@Test` method** runs a **discarded warm-up case `w0`**
> (factor 0.02, 6,000 puts, not judged) and then u1 … u9 in this order (JUnit 5 does not run test methods in declaration
> order; one region per case, closed after it, as above). (2) After the quiesce it prints the **memstore composition** from
> `getSegments()` (class : cells : dataSize of the active segment, each pipeline segment and the snapshot), `skipListCells` (cells
> held by `MutableSegment` and `CSLMImmutableSegment` segments) and `cslmSegs` (non-empty `CSLMImmutableSegment` pipeline segments).
> (3) **Real heap objects:** an in-process live class histogram (`DiagnosticCommand` gcRun, gcRunFinalization, gcRun,
> gcClassHistogram; TLAB-free, exact instance counts) after the region opens and before the load, and again after the
> quiesce: instances of `org.apache.hadoop.hbase.regionserver.NoTagByteBufferChunkKeyValue` (one per MSLAB-copied cell held by a
> skip-list segment, `MemStoreLABImpl.java:253`), `CSLMImmutableSegment` and `ConcurrentSkipListMap$Node`. (4) Quiesce = wait
> until `isMemStoreFlushingInMemory()` is false, 200 ms, and again. All readings of a case are on one `IMF-RESULT <case>` line
> in `readings.txt` (`-Dimf.out`), with `IMF-ERROR` for a case that throws.
>
> *Every retained copy on the measured path (traced before the freeze):* a put's cell is copied into the active segment's MSLAB
> chunk and indexed by one cell object plus one skip-list node (`MutableSegment.add` → `Segment.maybeCloneWithAllocator`,
> `MemStoreLABImpl.java:253`); the client `KeyValue` of the test's `Put` is garbage after `put` (`SKIP_WAL`, no WAL entry). An
> in-memory flush wraps the segment as a `CSLMImmutableSegment` holding the same cell objects (`SegmentFactory.java:73-75`);
> flattening or merging (`CompactionPipeline.java:212-245`, `MemStoreCompactor.java:140-160`, `SegmentFactory.java:100-133`) re-indexes
> the cells in a `CellChunkMap` that keeps no cell objects (`CellChunkImmutableSegment`). A segment pushed while an in-memory
> compaction is already running is not dispatched (`CompactingMemStore.java:458-469`) and stays a `CSLMImmutableSegment` until the
> next dispatch, so at the end **j ≥ 0 full skip-list segments of n cells each** can remain next to the active segment's r cells
> (the as-filed text allowed at most one). Each store also holds one empty `CSLMImmutableSegment` snapshot (`AbstractMemStore.java:85`),
> which the before/after difference removes. Instrument noise: the histogram counts live instances after full GCs exactly; allowance
> ±2 cell objects.
>
> *u2 scope:* `HBaseTestingUtility.createLocalHRegion` initializes the `ChunkCreator` singleton with the 2 MiB default
> (`HBaseTestingUtility.java:2108`) and `ChunkCreator.initialize` keeps the first instance (`ChunkCreator.java:123-125`), so u2's
> physical chunks stay 2 MiB: u2 tests that the threshold follows the chunk-size key (`CompactingMemStore.java:146-148`), as B2b says,
> not a 1 MiB chunk.

**B2b. Knobs.** All with `hbase.hregion.memstore.flush.size = 268435456`, BASIC, MSLAB on (default). They are set in the test `Configuration`, which
is read when the region opens (a new region per case).

| Case | Factor | Other | Expected `T` (bytes) | Why |
|---|---|---|---|---|
| u1 | unset | chunk 2 MiB (default) | 2,097,148 | default path `chunksize − 4` |
| u2 | unset | `hbase.hregion.memstore.mslab.chunksize=1048576` | 1,048,572 | shows the default path follows the chunk-size key |
| u3 | 0.005 | — | 1,342,177 | small factor |
| u4 | 0.02 | — | 5,368,709 | medium |
| u5 | 0.1 | — | 26,843,545 | large, only 2 flushes |
| u6 | 0.5 | — | 134,217,728 (> W) | control: threshold never reached |
| u7 | 0.02 | 2 CFs, write only `info0` | 2,684,354 | the `/ numStores` term |
| u8 | 0.02 | 8 writer threads | 5,368,709 | the bound under concurrency |
| u9 | 0.02 | `startReplayingFromWAL()` during the load | 5,368,709 | the replay bypass |

**B2c. Workload.** `N = 60,000` puts, one cell each: row 26 bytes, family `info0` (5), qualifier `0` (1), value 1000 bytes. The serialized
size is `c = 8 + (2+26+1+5+1+8+1) + 1000 = 1052` bytes (the test prints the measured `cell=`). `W = N·c = 63,120,000` bytes. That is `W/T` ≈ 30
(u1), 60 (u2), 47 (u3), 11.8 (u4), 2.35 (u5), 0.47 (u6) thresholds, so every case except u6 crosses `T` at least twice. `W` stays under the region's
heap-based flush size of 256 MiB (`HRegion.java:5225-5226`) and the blocking size of 4 × 256 MiB (`HRegion.java:940-942, 5113`), so no disk
flush and no blocking. `SKIP_WAL` only saves disk; the memstore path is the same.

**B2d. Observables and instruments.** All are read inside the JVM and printed on one `IMF-RESULT` line per case
(`hbase-server/target/surefire-reports/org.apache.hadoop.hbase.regionserver.TestInMemoryFlushThresholdBound-output.txt`):
`T` from `getInmemoryFlushSize()`; `maxActive`, the largest active-segment data size seen after any add (the line-430 operand); `flushes`
and the set of distinct sizes of the segments pushed by `flushInMemory`; `activeAfterLoad`/`activeEnd`, the active segment at the end;
`regionDataSize` (`HRegion.getMemStoreDataSize`), the total that this constraint does not cap; `storeHeap`/`regionHeap`, the accounted heap.
These are HBase's accounted sizes, not measured JVM bytes (the cluster tier measures objects on the heap).

**B2e. Procedure.**
1. Build as in B2a and add the test file.
2. Run the `mvn ... test` command from B2a (all nine cases, about 1–3 minutes).
3. `grep IMF-RESULT hbase-server/target/surefire-reports/*TestInMemoryFlushThresholdBound-output.txt` and fill the readings table.
4. `rm -rf $WORK/hbase-src/hbase-server/target/test-data` (the test also calls `cleanupTestDir`).

**B2f. Predictions.** Single-threaded, with `n = floor(T/c)+1`, `s = n·c`, `k = floor(N/n)`, `r = N − k·n`:

| Case | T | flushes k | every pushed segment | maxActive | activeEnd | regionDataSize |
|---|---|---|---|---|---|---|
| u1 | 2,097,148 | 30 | 2,097,688 (1994 cells) | 2,097,688 | 189,360 (180 cells) | 63,120,000 |
| u2 | 1,048,572 | 60 | 1,048,844 (997) | 1,048,844 | 189,360 (180) | 63,120,000 |
| u3 | 1,342,177 | 47 | 1,342,352 (1276) | 1,342,352 | 29,456 (28) | 63,120,000 |
| u4 | 5,368,709 | 11 | 5,369,408 (5104) | 5,369,408 | 4,056,512 (3856) | 63,120,000 |
| u5 | 26,843,545 | 2 | 26,843,884 (25517) | 26,843,884 | 9,432,232 (8966) | 63,120,000 |
| u6 (control) | 134,217,728 | 0 | — | 63,120,000 | 63,120,000 | 63,120,000 |
| u7 | 2,684,354 | 23 | 2,684,704 (2552) | 2,684,704 | 1,371,808 (1304) | 63,120,000 |
| u8 (8 threads) | 5,368,709 | 11 | 5,369,408 | ≤ T + c = 5,369,761 (expected 5,369,408) | 4,056,512 | 63,120,000 |
| u9 (replay) | 5,368,709 | 0 during load, then 1 | 63,120,000 (the whole load) | 63,120,000 after load | activeAfterLoad 63,120,000; activeEnd 1,052 | 63,121,052 |

For all cases, `maxActive ≤ T + c`, and `regionDataSize` is the same `W` whatever the factor. `storeHeap` at the end is smaller for u1–u5 than
for u6, by about `(N − r) × (CSLM entry − CellChunkMap entry + cell object)` per flattened cell (`CellChunkImmutableSegment.java:93-94`); this
is a relation, not an exact number. In u8 every pushed segment still holds exactly 5104 cells, because each admission needs the size to be
`≤ T` beforehand and all cells are the same size.

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| `T` printed = the B2f value for each case | the derivation (factor × flush / CFs, or chunk − 4) is as traced |
| `maxActive ≤ T + c` and pushed sizes = `s` in u1–u5, u7, u8; flush counts = `k` | **claim confirmed**: the active segment is capped by the threshold and follows the knob |
| u6: `flushes = 0`, `maxActive = W` | control: the same workload, with `T > W`, grows the active segment without limit, so the instrument does see growth when the cap does not bind |
| `regionDataSize = W` in all cases | expected: the constraint does not cap the total memstore (scope of the claim, not a failure) |
| u9: no flush during load, `activeAfterLoad = W`, one flush of `W` right after `stopReplayingFromWAL` | the replay bypass works as traced |
| **`maxActive > T + c`** in any non-replay case, or pushed sizes that vary / exceed `T + c` | **claim wrong**: the check does not bound the segment |
| `flushes = 0` in u1–u5 / `activeEnd ≈ W` | claim wrong (no in-memory flush happens), or the store is not a `CompactingMemStore` (check the class cast) |
| `T` differs from B2f | derivation misread; recompute predictions with the printed `T` before judging |

> **A3 (stage 4, 2026-12-10; frozen unit bands and verdict mapping, before any reading).** The B2f values are kept; they
> become exact bands, checked by `harness/analyze_unit.py readings.txt 60000` (formulas in its header: `n = T//c + 1`,
> `s = n·c`, `k = N//n`, `r = N − k·n`, `W = N·c`, `c = 1052`). Per case:
>
> | Band | Quantity | Cap cases u1–u5, u7, u8 | Control u6 | Replay u9 | Resolution |
> |---|---|---|---|---|---|
> | U1 (validity) | `T`, `cell`, store class | `T` = B2f value, `cell` = 1052, `cms=RecordingCMS` | same | same | exact (longs) |
> | U2 | `flushes` | = k (30, 60, 47, 11, 2, 23, 11) | 0 | 1 | exact |
> | U3 | distinct pushed sizes | exactly {s} | {} | {W} | exact |
> | U4 | `maxActive` | = s and ≤ T + c | = W | = W | exact |
> | U5 | `activeEnd` (u9 also `activeAfterLoad`) | = r·c | = W | `activeAfterLoad` = W, `activeEnd` = c | exact |
> | U6 | `regionDataSize` | = W | = W | = W + c | exact |
> | U7 (heap objects) | `skipListCells` and live `NoTagByteBufferChunkKeyValue` Δ (after − before) | `skipListCells` = r + j·n with j = `cslmSegs`, every non-empty `CSLMImmutableSegment` = n cells, the one `MutableSegment` = r cells; live Δ = `skipListCells` ± 2 | live Δ = N ± 2 and `skipListCells` = N | recorded only | histogram exact; ±2 allowance |
>
> Recorded only (no band): `storeHeap`, `regionHeap`, `loadMs`, `ConcurrentSkipListMap$Node` and live-bytes deltas, j itself.
> The B2f `storeHeap` relation stays a description, not a band.
>
> **Verdict mapping (unit tier, in this order):** (1) a case line missing or malformed, or any `IMF-ERROR` line → **Not
> confirmed**; (2) U1 fails in any case (derivation not as traced; B2g row "T differs") → **Not confirmed**; (3) with U1
> holding, in a cap case `maxActive > T + c`, or a pushed size above `T + c` or more than one distinct pushed size, or
> `flushes = 0` where k ≥ 1 (B2g "claim wrong" rows), and the u6 control passing → **Refuted — does not cap**; (4) any other
> band miss in u1–u8 (cap or control) → **Not confirmed**; (5) only u9's bands miss (the replay bypass not as traced) →
> **Partial**; (6) every band holds → **Confirmed — caps** (B2g rows "claim confirmed", "control", "regionDataSize = W" and
> "replay bypass works as traced"). The effect is **caps**: B1 scopes WAL replay out of the claim, and u9 records the bypass.

**B2h. Controls.** u6 (same workload, cap not binding) shows that the recorder sees unbounded growth when nothing caps it. u2 vs u1 change only
the chunk-size key and u7 vs u4 change only the CF count, so the threshold, not something else, sets the segment size. u8 shows that thread
interleaving does not break the bound. The class cast to `RecordingCMS` fails if `MEMSTORE_CLASS_NAME` or the BASIC policy were not applied.
The override calls `super` and only reads sizes, so it does not change the logic it measures.

### B3. Cluster tier

**B3a. Environment and build.** One Linux host with at least 8 GB RAM and 10 GB free local disk. JDK 8 (or 11) and Maven 3.5+.
- Build from the local copy: `cd $WORK/hbase-src && mvn clean install -DskipTests -Dhadoop.profile=3.0 && mvn package assembly:single -DskipTests -Dhadoop.profile=3.0`,
  then `mkdir -p $WORK/dist && tar xzf hbase-assembly/target/hbase-2.6.7-bin.tar.gz -C $WORK/dist`; `HB=$WORK/dist/hbase-2.6.7`.
- Mode: **standalone** (`hbase.cluster.distributed=false`): one `HMaster` JVM holding the master, one RegionServer and ZooKeeper, on the local filesystem.
- `$HB/conf/hbase-env.sh`: `export HBASE_HEAPSIZE=2g`, `export HBASE_LOG_DIR=$WORK/logs`, `export HBASE_PID_DIR=$WORK/pids`
  (write the literal path, not `$WORK`). The PE client JVM also gets 2 g, so about 4 GB in total.
- `$HB/conf/hbase-site.xml` (replace the file's properties):
  `hbase.cluster.distributed=false`; `hbase.rootdir=file://$WORK/rootdir`; `hbase.wal.dir=file://$WORK/waldir`;
  `hbase.tmp.dir=$WORK/tmp`; `hbase.zookeeper.property.dataDir=$WORK/zk`; `hbase.unsafe.stream.capability.enforce=false`;
  `hbase.hregion.memstore.flush.size=268435456`. If the default ports are taken on a shared host, also set `hbase.zookeeper.property.clientPort=21810`,
  `hbase.master.info.port=16710` and `hbase.regionserver.port=16720`, and use the same ports below.
- `$HB/conf/log4j2.properties`, appended:
  `logger.cms.name = org.apache.hadoop.hbase.regionserver.CompactingMemStore` / `logger.cms.level = TRACE`
  (this turns on the TRACE line "IN-MEMORY FLUSH: Pushing active segment into compaction pipeline", `CompactingMemStore.java:485`).

> **A4 (stage 4, 2026-12-10; runbook, before any reading).** No source build: the node's built 2.6.7 distribution
> (`/mydata/jingsong-s4-hbase/hbase-2.6.7`, environment.md §3, the same `mvn install … assembly:single` with `-Dhadoop.profile=3.0`)
> is copied to `<run>/hbase` (`$HB`). `$WORK` is the phase folder `<run>/cluster/<phase>/`. The script `harness/cluster-run.sh`
> writes `conf/` there (the shipped files plus the `hbase-site.xml` properties listed above, shipped ports, and the log4j2
> lines above) and exports `HBASE_CONF_DIR`, `HBASE_LOG_DIR`, `HBASE_PID_DIR` to that folder and `HBASE_HEAPSIZE=2g` instead of
> editing `hbase-env.sh` (same effect, `bin/hbase:184-186`). `HBASE_OPTS` stays unset, so the JVM runs the shipped CMS collector
> (`bin/hbase:158-170`). The master log is `logs/hbase-<user>-master-<host>.log` in the phase folder.

**B3b. Knobs.** The table `IMF`, one CF `info0`, one region, set per run in the shell when the table is created (read at region open, so no
restart; between runs the table is dropped and created again). The flush size of 256 MiB comes from the site file (above).

| Run | CF attributes | Expected `T` | Log line at store open (`CompactingMemStore.java:121-125`) |
|---|---|---|---|
| C0 (control) | `IN_MEMORY_COMPACTION => 'NONE'` | — (DefaultMemStore) | none for `info0` |
| C1 | `'BASIC'`, factor unset | 2,097,148 | `in-memory flush size threshold=2.00 MB` |
| C2 | `'BASIC'`, `CONFIGURATION => {'hbase.memstore.inmemoryflush.threshold.factor' => '0.005'}` | 1,342,177 | `1.28 MB` |
| C3 | `'BASIC'`, factor `0.02` | 5,368,709 | `5.12 MB` |
| C4 | `'BASIC'`, factor `0.1` | 26,843,545 | `25.60 MB` |
| C5 (control) | `'BASIC'`, factor `0.5` | 134,217,728 | `128 MB` |

Create command (C3 shown):
`create 'IMF', {NAME => 'info0', IN_MEMORY_COMPACTION => 'BASIC', CONFIGURATION => {'hbase.memstore.inmemoryflush.threshold.factor' => '0.02'}}`.

**B3c. Workload.** PerformanceEvaluation through the normal client path, one client, no MapReduce:
`$HB/bin/hbase pe --nomapred --table=IMF --rows=60000 --valueSize=1000 sequentialWrite 1`.
PE writes row `format(i)` (26 bytes), family `info0`, qualifier `0` and a 1000-byte value per row
(`PerformanceEvaluation.java:143-147, 2398-2420`; tags off by default, `:736`). So `c = 1052` and `W = 63,120,000` bytes, the same as the unit tier.
The table exists and has the one family PE expects (`--families` default 1). It takes seconds to a minute; `W` is under the 256 MiB flush size, so no disk flush happens during the run.

**B3d. Observables and instruments.** `PID=$(jps | awk '/HMaster/{print $1}')`.
1. **Objects on the heap, the actual resource:** `jcmd $PID GC.class_histogram` (forces a full GC, live objects only). Take two counts:
   `org.apache.hadoop.hbase.regionserver.NoTagByteBufferChunkKeyValue` (one per MSLAB-copied cell held in a skip-list segment,
   `MemStoreLABImpl.java:253`; flattened `CellChunkMap` segments keep no cell objects, `CellChunkImmutableSegment.java:202-256`) and
   `java.util.concurrent.ConcurrentSkipListMap$Node` (one per skip-list entry). Record instances and bytes. Subtract a baseline taken after
   `create` and before PE.
2. **Number of in-memory flushes:** `grep -c "IN-MEMORY FLUSH: Pushing active segment" $WORK/logs/hbase-*-master-*.log`, the
   difference from before to after the run (only `info0` uses a compacting memstore; system tables and the master region use `NONE`).
3. **Threshold:** `grep "Store=info0, in-memory flush size threshold" $WORK/logs/hbase-*-master-*.log | tail -1`.
4. **Accounted memstore (scope):** `curl -s 'http://localhost:16010/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=Server' | grep -E '"memStoreSize"|"memStoreHeapSize"'`.
   These are data size and heap size summed over stores, `MetricsRegionServerWrapperImpl.java:962-963`, refreshed every 5 s; wait 15 s before reading.
   Also read `sub=Regions`, attribute `Namespace_default_table_IMF_region_*_metric_memStoreSize`.
   The active segment's own size cannot be read from outside the JVM; observables 1 and 2 stand in for it.
   The MSLAB chunk `byte[]` count is not usable as a measure, because the chunk pool keeps freed chunks (A4).

**B3e. Procedure.**
1. Build and configure (B3a). `$HB/bin/start-hbase.sh`; wait until `echo "status" | $HB/bin/hbase shell -n` reports 1 live server.
2. For each run C0 to C5:
   a. `echo "disable 'IMF'; drop 'IMF'" | $HB/bin/hbase shell -n` (ignore the error on the first run), then the `create` from B3b. Then `describe 'IMF'` and check `IN_MEMORY_COMPACTION` and `CONFIGURATION`.
   b. `sleep 10`; baseline: `jcmd $PID GC.class_histogram | grep -E 'NoTagByteBufferChunkKeyValue|ConcurrentSkipListMap\$Node '`, and the log-line count from B3d.2.
   c. Run PE (B3c). Record the elapsed time.
   d. `sleep 30` (in-memory compactions finish); then take the histogram twice, 10 s apart (the two should agree), the log count, the threshold log line and the `/jmx` values.
3. `$HB/bin/stop-hbase.sh`; `jps` must show no `HMaster`/`HRegionServer`/`HQuorumPeer`/`PerformanceEvaluation`.

> **A5 (stage 4, 2026-12-10; procedure and instruments, before any reading).** Run by `harness/cluster-run.sh main
> W:BASIC:0.02:6000 C0:NONE:-:60000 C1:BASIC:-:60000 C2:BASIC:0.005:60000 C3:BASIC:0.02:60000 C4:BASIC:0.1:60000 C5:BASIC:0.5:60000`,
> one standalone boot for all runs, as filed. Changes: (1) readiness = the master log line `Master has completed initialization`
> (measure-lib `wait-log`); then `jvm.py direct <pid>` once (starts the JVM's local management agent before any baseline).
> (2) A **discarded warm-up run W** (BASIC, factor 0.02, 6,000 rows, same steps; not judged) comes first. (3) Step 2a is one
> shell script per run: `if exists('IMF')` → `disable`/`drop`, then the `create` of B3b and `describe 'IMF'` (output kept as
> `create.out`). (4) Histograms are taken with measure-lib `jvm.py live-heap <pid> --classes
> org.apache.hadoop.hbase.regionserver.NoTagByteBufferChunkKeyValue,org.apache.hadoop.hbase.regionserver.CSLMImmutableSegment,java.util.concurrent.ConcurrentSkipListMap$Node`
> (GC.run + GC.run_finalization + `GC.class_histogram` with the target's JDK 8 `jcmd`; full histogram, exact live instance counts):
> **B** after the 10 s wait, **A1** 30 s after PE ends, **A2** 10 s later. (5) The in-memory flush count of a run is the number of
> TRACE lines `IN-MEMORY FLUSH: Pushing active segment into compaction pipeline` in the master log between the count taken
> right after B and the count after A2 (only `info0` of `IMF` has a compacting memstore: `hbase:meta`, `hbase:namespace` and
> the master region use `NONE`, the default of `hbase.hregion.compacting.memstore.type`). (6) The count of store-open lines
> `Store=info0, in-memory flush size threshold` is taken after the 10 s wait and after A2 (a change during PE would mean the
> region was reopened); the last such line is kept. (7) `/jmx` `sub=Regions` and `sub=Server` from `http://localhost:16010/jmx`
> are read once after A2 (≥ 40 s after PE, past the 5 s metrics period and the 10 s JMX cache). Every step writes
> `MARK <name> <epoch> <log line count>` to `marks.txt`. Stop: `stop-hbase.sh`, then measure-lib `wait-exit` on the JVM pid and
> `leftovers`. Δcells and Δsegs are A2 − B of `NoTagByteBufferChunkKeyValue` and `CSLMImmutableSegment` instances.
>
> *Why Δsegs (j) is read:* the as-filed band `[r, r + n]` assumed at most one unflattened pipeline segment. Each segment pushed
> while an in-memory compaction is running is not dispatched (`CompactingMemStore.java:458-469`) and stays a
> `CSLMImmutableSegment` holding n cell objects until a later compaction (a FLATTEN handles one segment,
> `CompactionPipeline.java:212-245`; a MERGE takes the pipeline as it was when it started, `MemStoreCompactor.java:87-104`), so
> j ≥ 0 such segments can remain after the last push. The live count of `CSLMImmutableSegment` objects gives j directly
> (each store's empty snapshot is one more, removed by the difference).

**B3f. Predictions.** `Δcells` is the change in `NoTagByteBufferChunkKeyValue` instances (and about the same change in `ConcurrentSkipListMap$Node`);
`r` is from B2f. One skip-list segment in the pipeline may still be waiting for its flattening (`CompactingMemStore.java:459-469`: no new
compaction is dispatched while one is running), so the allowed band is `[r, r + n]`.

| Run | in-memory flushes | Δcells after quiesce | memStoreSize (data) | memStoreHeapSize |
|---|---|---|---|---|
| C0 | 0 | ≈ 60,000 | ≈ 63.1 MB | highest (all cells skip-list indexed) |
| C1 | 30 | 180 … 2,174 | ≈ 63.1 MB | below C0 |
| C2 | 47 | 28 … 1,304 | ≈ 63.1 MB | below C0 |
| C3 | 11 | 3,856 … 8,960 | ≈ 63.1 MB | below C0 |
| C4 | 2 | 8,966 … 34,483 | ≈ 63.1 MB | below C0 |
| C5 | 0 | ≈ 60,000 | ≈ 63.1 MB | ≈ C0 |

Relation: in C1–C4 the skip-list-indexed cells left in the heap follow `T` (the remainder of `W` modulo the segment size, plus at most one
segment), and the flush count is `≈ W/(T+c)`. In C0/C5 all 60,000 stay. The data size is the same in every run.
The heap size of C1–C4 is lower than C0 by roughly 50 bytes per flattened cell, about 3 MB (approximate; it comes from the size accounting).

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| flush counts = B3f and Δcells inside the band for C1–C4, while C0/C5 keep ≈ 60,000 | **claim confirmed** on a live RegionServer: the threshold limits how many cells sit in the mutable skip-list segment |
| C1–C4 Δcells ≈ 60,000, or flush count 0 | **claim wrong** (no in-memory flush on the real write path), or the CF is not BASIC (check `describe` and the threshold log line) |
| flush count well below `W/(T+c)` (for example half) with Δcells far above `r + n` | segments larger than `T + c`: **claim wrong** |
| C0 and C5 not ≈ 60,000 | instrument problem (cells copied outside MSLAB, a disk flush happened): fix before judging |
| memStoreSize differs between runs by more than a few hundred KB | a disk flush or extra writes happened; repeat the run |
| memStoreSize ≈ W in all runs | expected scope: the total is not capped by this constraint |

> **A6 (stage 4, 2026-12-10; frozen cluster bands and verdict mapping, before any reading).** Checked by
> `harness/analyze_cluster.py <phase-dir> <the arm specs of A5>`; `T`, `n = T//1052 + 1`, `k = 60000//n`, `r = 60000 − k·n`, `W = 63,120,000`.
>
> | Band | Quantity | C0 (NONE) | C1 | C2 | C3 | C4 | C5 (0.5) | Resolution / allowance |
> |---|---|---|---|---|---|---|---|---|
> | V1 (validity) | PE `rc=0` and `Finished … for 60000 rows` | yes | yes | yes | yes | yes | yes | exact |
> | V2 (validity) | `describe`: `IN_MEMORY_COMPACTION` (and factor) | `'NONE'` | `'BASIC'` | `'BASIC'`, `'0.005'` | `'BASIC'`, `'0.02'` | `'BASIC'`, `'0.1'` | `'BASIC'`, `'0.5'` | exact |
> | V3 (validity) | new store-open threshold lines since the previous run; none during PE; printed value | 0 | 1, `T` = 2,097,148 | 1, 1,342,177 | 1, 5,368,709 | 1, 26,843,545 | 1, 134,217,728 | log prints 2 decimals of the binary unit (`2.00 MB`): ±0.005 unit |
> | V4 (validity) | JMX `Namespace_default_table_IMF_region_*_metric_memStoreSize` (data size, one region) | W ± 204,800 B | same | same | same | same | same | B3g "a few hundred KB" |
> | B1 | in-memory flushes (TRACE lines) | 0 | 30 | 47 | 11 | 2 | 0 | exact (one line per `flushInMemory`) |
> | B2 | Δcells, with j = Δsegs | 60,000 ± A, j = 0 | r + j·n ± A, r = 180, n = 1,994 | r = 28, n = 1,276 | r = 3,856, n = 5,104 | r = 8,966, n = 25,517 | 60,000 ± A, j = 0 | histogram exact; **A = 100 cells** for system stores |
> | B3 | A1 vs A2 | Δ cells within ± A, segs equal | same | same | same | same | same | as B2 |
>
> *Allowance A = 100 cell objects:* other stores in the same JVM (`hbase:meta`, `hbase:namespace`, the master region
> `master:store`) can take a few MSLAB-copied cells in the run window (procedure-state and meta updates; the pre-freeze
> instcheck saw +5 cells inside the C1 and C3 run windows and 0 in C0); 100 ≪ the smallest n (1,276), so B2 still tells a full skip-list segment apart.
> Recorded only (no band): `ConcurrentSkipListMap$Node` and live-bytes deltas, `memStoreHeapSize`, the server-level
> `memStoreSize`, PE elapsed time, j itself. Run W is not judged.
>
> **Verdict mapping (cluster tier, in this order):** (1) a reading file of a judged run missing or unparsable (a failed
> histogram, an empty JMX answer) → **Not confirmed**; (2) with V1–V4 holding in a capped run (C1–C4), `flushes < k` and
> `Δcells − j·n > n + A` (more skip-list cells than one active segment can hold: B3g "claim wrong" rows, including "flush count
> 0 with Δcells ≈ 60,000"), and C0 and C5 passing → **Refuted — does not cap**; (3) any other band miss in any judged run
> (validity, control, B1–B3) → **Not confirmed**; (4) every band holds in C0–C5 → **Confirmed — caps** (B3g row "claim confirmed",
> with the memStoreSize-scope row).

**B3h. Controls.** C0 (no compacting memstore) and C5 (compacting, threshold above `W`) use the same workload and show what the
instruments read when this cap does not bind. The baseline subtraction removes cells of `hbase:meta`, the master region and other
system stores. Reading twice after quiesce shows the counts are stable (not caught mid-compaction). The threshold log line and `describe`
confirm that the knob reached the store. The same `W` in every run rules out the workload as the cause of the differences.

**B4. Risks and cleanup.** Everything goes under `$WORK` on local disk: build about 3–4 GB in `~/.m2` and target directories, the
distribution about 0.5 GB, data under 1 GB (each `disable` flushes about 63 MB to an HFile; dropped tables go to the archive). Never
build in `~/hbase-2.6.7`. Ports 2181/16000/16010/16020/16030 (or the ones set in B3a) are in use only while HBase runs. At the end, run `$HB/bin/stop-hbase.sh`
and check `jps` (no HMaster, HRegionServer, HQuorumPeer, PerformanceEvaluation, or surefire `ForkedBooter`). Kill any leftover by pid
from `jps`. `rm -rf $WORK/rootdir $WORK/waldir $WORK/zk $WORK/tmp` when the results have been copied out, and
`rm -rf $WORK/hbase-src/hbase-server/target/test-data` for the unit tier.

## C. Sources read

hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/CompactingMemStore.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/AbstractMemStore.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MutableSegment.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/Segment.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HStore.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/StoreUtils.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegion.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RegionServicesForStores.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MemStoreLAB.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MemStoreLABImpl.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/ChunkCreator.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/CompactionPipeline.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MemStoreCompactor.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MemStoreCompactionStrategy.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/BasicMemStoreCompactionStrategy.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/CellChunkImmutableSegment.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/CellArrayImmutableSegment.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/SegmentFactory.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MetricsRegionServerWrapperImpl.java
hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/TestCompactingMemStore.java
hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/TestHStore.java
hbase-server/src/test/java/org/apache/hadoop/hbase/HBaseTestingUtility.java
hbase-common/src/main/java/org/apache/hadoop/hbase/util/ClassSize.java
hbase-common/src/main/java/org/apache/hadoop/hbase/util/ReflectionUtils.java
hbase-common/src/main/resources/hbase-default.xml
hbase-hadoop-compat/src/main/java/org/apache/hadoop/hbase/regionserver/MetricsRegionServerSource.java
hbase-hadoop2-compat/src/main/java/org/apache/hadoop/hbase/regionserver/MetricsRegionSourceImpl.java
hbase-mapreduce/src/test/java/org/apache/hadoop/hbase/PerformanceEvaluation.java
hbase-shell/src/main/ruby/hbase/admin.rb
bin/hbase
conf/hbase-site.xml
conf/log4j2.properties
CHANGES.md
RELEASENOTES.md
(grep only) hbase-server/src/test/java/org/apache/hadoop/hbase/AcidGuaranteesTestBase.java, TestWalAndCompactingMemStoreFlush.java, TestCompactingToCellFlatMapMemStore.java

## D. Stage-4 feedback

**2026-12-10, stage 4 run 1 (node `pc72`, Jingsong's HBase stage 4, order 72).** Results:
[`results/hbase.memstore.inmemoryflush.threshold.factor-checkAndAddToActiveSize-inmemoryFlushSize-2--autonomous.md`](../../../stage4-runtime-verification/jingsong/results/hbase.memstore.inmemoryflush.threshold.factor-checkAndAddToActiveSize-inmemoryFlushSize-2--autonomous.md).
Amendments A1–A6 (2026-12-10, before any reading) are next to the text they change; frozen sha256
`443fac75f4ba1c41385089f563603f36053ba1e76e58d8f2964f43f6e540c27d`.

- **Unit: Confirmed — caps.** maxActive = s = (⌊T/c⌋+1)·c exactly and one pushed size s for T = 2,097,148 / 1,048,572 /
  1,342,177 / 5,368,709 / 26,843,545 / 2,684,354 (u1–u5, u7; u8 with 8 writers the same as u4); flushes 30 / 60 / 47 / 11 / 2 / 23
  / 11; live skip-list cell objects = r; u6 (T > W) kept all 60,000; regionDataSize = W everywhere; u9 replay bypass as traced
  (activeAfterLoad = W, one push of W after `stopReplayingFromWAL`).
- **Cluster: Confirmed — caps.** TRACE in-memory flushes 0 / 30 / 47 / 11 / 2 / 0 for C0–C5; live cell objects +60,005 /
  2,178 / 33 / 3,859 / 8,966 / 60,011 (= r + j·n, j = 1 in C1 only); IMF region memStoreSize 63,120,000 B in every run.
- **Effect: caps** (the active segment; WAL replay is the traced bypass). **Outcome class: true positive** (strict = lenient).
- Notes for stage 3 (not applied to the claim): (1) the as-filed cluster band `[r, r + n]` assumed at most one unflattened pipeline
  segment; any segment pushed while a compaction runs stays skip-list-indexed (`CompactingMemStore.java:458-469`), so A5/A6 read
  j; (2) the cap does not bound the memstore's real heap: at the default T = chunk − 4 each pushed segment keeps a second,
  almost empty MSLAB chunk (unit live heap Δ 135.2 MiB for 63.1 MB of cells at u1 vs 65.9 MiB at u6), while the accounted heap is
  lower with the cap; (3) B2a's `-am install` and `-DargLine` advice would write the shared `~/.m2` / drop the module argLine (A1).

# hbase.memstore.inmemoryflush.threshold.factor — verification solution  <!-- file: cases/hbase.memstore.inmemoryflush.threshold.factor-checkAndAddToActiveSize-inmemoryFlushSize--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | [`CompactingMemStore.java:430`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/CompactingMemStore.java#L430) — `if (!inWalReplay && segmentDataSize > inmemoryFlushSize)` in `CompactingMemStore.checkAndAddToActiveSize` (not a helper unit) |
| Pinned source | `rel/2.6.7` |
| Session / date | autonomous agent, 2026-12-07 |
| Estimate | `positive` — the check, together with the compare-and-set that follows it, keeps the data size of each store's **active (mutable) memstore segment** at or below `inmemoryFlushSize` + one cell, after which the segment is pushed into the compaction pipeline. The bound holds per store, for stores using `CompactingMemStore` (IN_MEMORY_COMPACTION ≠ NONE), and not during WAL replay. It caps the active segment only, not the store's total memstore. That total is capped by `hbase.hregion.memstore.flush.size`. |
| Ground | — |

## A. Constraint trace

**A1. The constraint.**

- **Name and kind.** `inmemoryFlushSize` is derived from configuration keys. There are two branches, selected by the factor key:
  - **Primary key (the one a user tunes): `hbase.memstore.inmemoryflush.threshold.factor`.** It is a configuration key (double, a fraction). It is declared as `IN_MEMORY_FLUSH_THRESHOLD_FACTOR_KEY` at [`CompactingMemStore.java:59-60`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/CompactingMemStore.java#L59-L60). It has **no entry** in `hbase-default.xml`, so the code default `0.0` (CompactingMemStore.java:141) is the only default.
  - **Secondary source: `hbase.hregion.memstore.flush.size`.** Declared at `HConstants.java:482-483`. Default 134217728 in both `hbase-default.xml:723-724` and `TableDescriptorBuilder.DEFAULT_MEMSTORE_FLUSH_SIZE` (TableDescriptorBuilder.java:229). The table attribute `MEMSTORE_FLUSHSIZE`, when > 0, overrides it (HRegion.java:933-939).
  - **Secondary source: the column-family count** of the table, from `RegionServicesForStores.getNumStores()` → `getColumnFamilyCount()` (RegionServicesForStores.java:113-115).
  - **Secondary source: `hbase.hregion.memstore.mslab.chunksize`.** `MemStoreLAB.CHUNK_SIZE_KEY`, MemStoreLAB.java:53-54, default 2097152. This matches `hbase-default.xml:780-781`.
  - **Constant `ChunkCreator.SIZEOF_CHUNK_HEADER`** = 4 bytes (ChunkCreator.java:55).
  - **Constant `IN_MEMORY_FLUSH_MULTIPLIER`** = 1 (CompactingMemStore.java:61).
- **Formula** (`initInmemoryFlushSize`, CompactingMemStore.java:133-150):
  - If factor ≠ 0.0: `inmemoryFlushSize = (long)(factor * memstoreFlushSize) / numStores` (line 144). numStores is floored at 1.
  - Otherwise (the default): `inmemoryFlushSize = 1 * chunksize - 4` = **2,097,148 bytes** (lines 146-148).
- **Default and which value wins.** With the factor unset, the default path is the chunk-size one. `RELEASENOTES.md:3815` (HBASE-19282) still says the threshold "been made to be default to 10% of region flush size". The 2.6.7 code does not do that: `conf.getDouble(..., 0.0)` (line 141) takes the chunk-size branch unless the key is set. The code wins at runtime, and the INFO line at CompactingMemStore.java:121-125 prints the actual value.
- **Unit.** Bytes of cell data. This is the sum of `Cell.getSerializedSize()` (Segment.java:174-176). It does not include heap overhead.
- **How it is set.** The `conf` passed to the memstore is the store configuration. It is built by `StoreUtils.createStoreConfiguration` (HStore.java:262; StoreUtils.java:173-179) as global conf, then table values, then CF `CONFIGURATION`, then CF values. So the factor can be set in three places:
  - `hbase-site.xml`, applies to the whole RegionServer. Needs a restart.
  - Per table, as a table descriptor value.
  - Per column family, with `CONFIGURATION => {'hbase.memstore.inmemoryflush.threshold.factor' => '…'}`. This is applied online by `create`/`alter`, which (re)open the regions.
- **When it is read.** Once, when the store's memstore is constructed (CompactingMemStore.java:120, at region open). A new value takes effect only after the region reopens.
- **Who reads it.** The RegionServer, in every `HStore` whose memstore is a `CompactingMemStore`. That is the case only when the CF's `IN_MEMORY_COMPACTION`, or else `hbase.hregion.compacting.memstore.type` (default NONE), is BASIC, EAGER or ADAPTIVE (HStore.java:362-391). System tables are governed separately by `hbase.systemtables.compacting.memstore.type`, default NONE (`hbase-default.xml:334-335`).

**A2. What it caps.**

- **Resource.** RegionServer heap, or off-heap when MSLAB chunks are off-heap. Specifically, the memory held by one store's **active `MutableSegment`**: its cells (copied into MSLAB chunks by default) and its `ConcurrentSkipListMap` index.
- **Quantity compared.** `segmentDataSize = currActive.getDataSize()` (line 429). This is the running sum of serialized cell lengths already reserved in the active segment. It is compared with `inmemoryFlushSize`.
- **Heap is not compared.** The index and object overhead is not part of the compared quantity. It grows in proportion to the cell count, so heap per active segment ≈ data + cells × per-cell overhead.

**A3. Mechanism.**

1. **Entry.** A write reaches `AbstractMemStore.doAddOrUpsert` (AbstractMemStore.java:138-153). It loops: `currentActive = getActive()`, then `preUpdate(...)`. On success it does `doAdd`/`doUpsert` and then `postUpdate`. On failure it retries with whatever `getActive()` now returns.
2. **`preUpdate`.** `CompactingMemStore.preUpdate` (CompactingMemStore.java:308-318) takes the segment's shared lock with `tryLock` (Segment.java:240-242) and calls `checkAndAddToActiveSize`. If either fails, it returns false.
3. **The check.** In `checkAndAddToActiveSize` (lines 424-449), the loop reads `segmentDataSize` (line 429). Then comes **the check, [`CompactingMemStore.java:430`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/CompactingMemStore.java#L430)**:
   - **Over the threshold.** If not replaying the WAL and `segmentDataSize > inmemoryFlushSize`, it breaks with `successAdd = false`. The cell is not reserved in this segment.
   - **At or under the threshold.** It atomically reserves the cell's length with `compareAndSetDataSize(segmentDataSize, segmentDataSize + cellSize)` (line 435). It retries on a CAS race and re-reads the size each time.
   - **The resulting bound.** A cell is admitted only if the size it saw was ≤ threshold. So the active segment's data size never exceeds **threshold + (largest single cell)**, even with concurrent writers (CAS from a value ≤ threshold).
4. **After the add.** If not replaying and the size is now > threshold (line 444), it calls `tryFlushInMemoryAndCompactingAsync` (lines 458-471):
   - Exactly one thread wins `setInMemoryFlushed()` (MutableSegment.java:113-115).
   - That thread runs `flushInMemory` → `pushActiveToPipeline(currActive, false)` (lines 484-492, 540-545). This converts the segment into an `ImmutableSegment` at the head of the `CompactionPipeline` (CompactionPipeline.java:76-90) and installs a new empty active (`resetActive`).
   - It then dispatches `InMemoryCompactionRunnable` to the in-memory compaction pool. For BASIC, that flattens the segment's index to CellChunkMap/CellArrayMap (CompactionPipeline.java:220-250), or merges when the pipeline has more than `hbase.hregion.compacting.pipeline.segments.limit` (default 2) segments (MemStoreCompactionStrategy.java:38-40, 89-100).
5. **Failure outcome.** `preUpdate` returns false, and the writer's loop in `doAddOrUpsert` retries on the new active segment. No write is rejected: the check redirects writes, it does not throttle them.
6. **Bypass 1: WAL replay.** `inWalReplay` is true between `HStore.startReplayingFromWAL` and `stopReplayingFromWAL` (HRegion.java:1033-1046, around recovered-edits replay at region open; CompactingMemStore.java:287-298). Both line 430 and line 444 are skipped, so the active segment grows without this bound until the replay's own flush-size logic flushes to disk. This was added deliberately by HBASE-17662.
7. **Bypass 2: overshoot by one cell.** One cell, of any size, can overshoot. An empty segment (size 0 ≤ threshold) always admits the next cell, so a cell larger than the threshold makes a segment of that cell's size (tests for HBASE-26210, TestHStore.java:2119+).
8. **Bypass 3: snapshot and disk flush.** `snapshot()` (lines 197-221) pushes the active segment to the pipeline at any size.
9. **Bypass 4: duplicate cells without MSLAB.** Data size is reserved before the add and given back for a duplicate cell without MSLAB (Segment.java:306-321). This never exceeds the bound.

**A4. Other consumers.**

- **The rest of the store's memstore.** Pipeline segments (immutable, flattened or merged) and the snapshot are outside this check. The store's total memstore keeps growing past `inmemoryFlushSize` until a disk flush.
- **Disk flush and blocking.** These are governed by `hbase.hregion.memstore.flush.size` or `MEMSTORE_FLUSHSIZE` (HRegion.java:933-942, 5226) and the block multiplier (`blockingMemStoreSize`). Globally, `hbase.regionserver.global.memstore.size` applies.
- **Shared resources.** The MSLAB chunk pool (ChunkCreator) is RS-wide. The block cache, RPC buffers and other stores' memstores also use the same heap.
- **Chunk-size side effect.** Overriding `hbase.hregion.memstore.mslab.chunksize` per CF changes this threshold but not the RS-wide ChunkCreator's actual chunk size, because ChunkCreator is initialised once from the RS configuration.

**A5. Evidence beyond the source.**

- RELEASENOTES.md:3815, HBASE-19282: says the default is 10% of flush size, which contradicts the 2.6.7 code (see A1).
- HBASE-17662, https://issues.apache.org/jira/browse/HBASE-17662 ("Disable in-memory flush when replaying from WAL", fixed 2.0.0): the source of the `inWalReplay` bypass.
- HBASE-17943, https://issues.apache.org/jira/browse/HBASE-17943 ("The in-memory flush size is different for each CompactingMemStore located in the same region", fixed 2.0.0): the reason `numStores` now comes from the table descriptor's family count.
- Tests in the tree:
  - `TestHStore.testCompactingMemStoreNoCellButDataSizeExceedsInmemoryFlushSize` (HBASE-26026, TestHStore.java:2052-2116) and `testCompactingMemStoreCellExceedInmemoryFlushSize` (HBASE-26210, TestHStore.java:2117+). Both set the factor and assert `getInmemoryFlushSize()`.
  - `TestHRegion.java:258` sets the factor to 0.09.
- The HBase reference guide's in-memory compaction section could not be read: https://hbase.apache.org/book.html is served truncated, before that chapter, and is labelled "version 4.0.0-alpha-1-SNAPSHOT", legacy. I rely on nothing from it.

## B. Verification solution

**B1. Claim under test.** For a column family using `CompactingMemStore` (IN_MEMORY_COMPACTION=BASIC), outside WAL replay:

- **Per-segment bound.** Every active segment that is pushed to the pipeline by an in-memory flush has data size S with `T < S ≤ T + c_max`. Here T = `inmemoryFlushSize` as computed in A1 and c_max is the largest cell written. For a single writer of equal cells of size c, S = (⌊T/c⌋ + 1)·c exactly.
- **Number of segments.** The count of in-memory flushes for N such cells is ⌊N / (⌊T/c⌋ + 1)⌋.
- **What does not follow T.** The store's total memstore data size does not follow T. It is ≈ N·c until a disk flush.
- **What would show the claim wrong.** Any of these:
  - A pushed segment with S > T + c_max.
  - Segment sizes that do not move with T.
  - In-memory flushes during WAL replay.

### B2. Unit tier

Drive an `HRegion` with a `CompactingMemStore` subclass in one JVM, using `HBaseTestingUtility.createRegionAndWAL`. No daemons are started. The test measures the operand `currActive.getDataSize()` for every segment that is in-memory flushed.

**B2a. Environment and build.**

> **[A2, stage-4 audit 2026-12-10]** Runbook as run (2026-12-10): the source copy is made with the stage-4 `copy-source.sh` into `/mydata/jingsong-s4-hbase/<stem>-run1/src` on the node; **no `mvn install`** from the copy (the node's `~/.m2` already holds every `2.6.7` module from the node build, environment.md §3). The probe file is the harness copy `TestInMemoryFlushThresholdProbe.java` (the B2a class with A1, A3, A4 marked). Run: `mvn -B -pl hbase-server test -Dtest=TestInMemoryFlushThresholdProbe -Dhadoop.profile=3.0 -DfailIfNoTests=false -Dsurefire.failIfNoSpecifiedTests=false -Dsurefire.firstPartForkCount=1 -Dsurefire.secondPartForkCount=1` (`-PrunMediumTests` is not needed with `-Dtest`); the JVM options are the module's `hbase-surefire.argLine` (no `-DargLine`). N is read from `-Dprobe.n` (default 50,000 = the frozen value; only the pre-freeze instcheck uses a smaller N). Script: `harness/unit-run.sh`.


- **Host.** Linux, JDK 8 and Maven ≥ 3.5, about 6 GB of free local disk, about 4 GB of RAM free.
- **Source copy.** Copy the source to local disk; never build in the shared tree. Below, `$RUN` is a run directory on local disk, for example `/mydata/<user>-s4/o71`:
  ```
  mkdir -p $RUN && rsync -a ~/hbase-2.6.7/ $RUN/src/
  cd $RUN/src && mvn -pl hbase-server -am install -DskipTests -Dhadoop.profile=3.0
  ```
- **Test source.** Put the class below in `$RUN/src/hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/TestInMemoryFlushThresholdProbe.java`. It must be in package `org.apache.hadoop.hbase.regionserver` to reach `getActive()`, `memstore` and `getInmemoryFlushSize()`.
- **JVM.** The surefire default (`-Xmx2200m`, pom.xml:728) is enough; peak memstore is about 60 MB. Test data goes under `hbase-server/target/test-data/` inside the copy.

```java
package org.apache.hadoop.hbase.regionserver;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.io.IOException;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.*;
import org.apache.hadoop.hbase.client.*;
import org.apache.hadoop.hbase.testclassification.MediumTests;
import org.apache.hadoop.hbase.testclassification.RegionServerTests;
import org.apache.hadoop.hbase.util.Bytes;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

@Tag(RegionServerTests.TAG)
@Tag(MediumTests.TAG)
public class TestInMemoryFlushThresholdProbe {
  static final byte[] FAM = Bytes.toBytes("f"), QUAL = Bytes.toBytes("q");
  static final int N = 50_000, VALUE = 1024;
  static final HBaseTestingUtility UTIL = new HBaseTestingUtility();

  /** Records {dataSize, heapSize, cellsCount} of every segment pushed by an in-memory flush. */
  public static class ProbeMemStore extends CompactingMemStore {
    static final List<long[]> FLUSHED = Collections.synchronizedList(new ArrayList<>());
    public ProbeMemStore(Configuration conf, CellComparatorImpl c, HStore store,
      RegionServicesForStores rs, MemoryCompactionPolicy p) throws IOException {
      super(conf, c, store, rs, p); // same signature as TestHStore.MyCompactingMemStore2
    }
    @Override
    protected void flushInMemory(MutableSegment a) {
      FLUSHED.add(new long[] { a.getDataSize(), a.getHeapSize(), a.getCellsCount() });
      super.flushInMemory(a);
    }
  }

  long maxActiveAfterPut;

  HRegion open(String name, Double factor) throws IOException {
    Configuration conf = HBaseConfiguration.create();
    conf.set(HStore.MEMSTORE_CLASS_NAME, ProbeMemStore.class.getName());
    if (factor != null) {
      conf.setDouble(CompactingMemStore.IN_MEMORY_FLUSH_THRESHOLD_FACTOR_KEY, factor);
    }
    TableName tn = TableName.valueOf(name);
    TableDescriptor td = TableDescriptorBuilder.newBuilder(tn).setColumnFamily(
      ColumnFamilyDescriptorBuilder.newBuilder(FAM)
        .setInMemoryCompaction(MemoryCompactionPolicy.BASIC).build()).build();
    ProbeMemStore.FLUSHED.clear();
    maxActiveAfterPut = 0;
    return HBaseTestingUtility.createRegionAndWAL(RegionInfoBuilder.newBuilder(tn).build(),
      UTIL.getDataTestDir(name), conf, td);
  }

  CompactingMemStore ms(HRegion r) { return (CompactingMemStore) r.getStore(FAM).memstore; }

  void load(HRegion r, int from, int n) throws IOException {
    byte[] v = new byte[VALUE];
    for (int i = from; i < from + n; i++) {
      Put p = new Put(Bytes.toBytes(String.format("%010d", i)));
      p.addColumn(FAM, QUAL, v);
      p.setDurability(Durability.SKIP_WAL); // WAL not under test; keeps the run fast
      r.put(p);
      maxActiveAfterPut = Math.max(maxActiveAfterPut, ms(r).getActive().getDataSize());
    }
  }

  void report(String tag, HRegion r, long c) {
    long T = ms(r).getInmemoryFlushSize();
    long n = T / c + 1;
    long min = Long.MAX_VALUE, max = 0;
    StringBuilder hpc = new StringBuilder();
    synchronized (ProbeMemStore.FLUSHED) {
      for (long[] s : ProbeMemStore.FLUSHED) {
        min = Math.min(min, s[0]); max = Math.max(max, s[0]);
      }
      if (!ProbeMemStore.FLUSHED.isEmpty()) {
        long[] s = ProbeMemStore.FLUSHED.get(0);
        hpc.append(s[1] / Math.max(1, s[2]));
      }
    }
    System.out.printf("PROBE %s T=%d c=%d predictedS=%d predictedF=%d F=%d minS=%d maxS=%d "
      + "maxActiveAfterPut=%d activeNow=%d heapPerCell=%s%n", tag, T, c, n * c, N / n,
      ProbeMemStore.FLUSHED.size(), min, max, maxActiveAfterPut,
      ms(r).getActive().getDataSize(), hpc);
  }

  long cellLen() {
    return new KeyValue(Bytes.toBytes("0000000000"), FAM, QUAL, 1L, new byte[VALUE])
      .getSerializedSize();
  }

  @Test
  public void thresholdSweep() throws IOException {
    long c = cellLen();
    assertEquals(1056, c);
    Double[] factors = { null, 0.01, 0.05, 0.10 };
    for (Double f : factors) {
      HRegion r = open("sweep_" + (f == null ? "default" : f.toString().replace('.', '_')), f);
      try {
        load(r, 0, N);
        report("sweep factor=" + f, r, c);
        long T = ms(r).getInmemoryFlushSize();
        long n = T / c + 1;
        assertEquals(N / n, ProbeMemStore.FLUSHED.size());
        for (long[] s : ProbeMemStore.FLUSHED) {
          assertEquals(n * c, s[0]);
        }
      } finally {
        HBaseTestingUtility.closeRegionAndWAL(r);
      }
    }
  }

  @Test
  public void concurrentWriters() throws Exception {
    long c = cellLen();
    HRegion r = open("concurrent", 0.01);
    try {
      List<Thread> ts = new ArrayList<>();
      for (int t = 0; t < 8; t++) {
        final int from = t * (N / 8);
        ts.add(new Thread(() -> {
          try { load(r, from, N / 8); } catch (IOException e) { throw new RuntimeException(e); }
        }));
      }
      for (Thread t : ts) t.start();
      for (Thread t : ts) t.join();
      report("concurrent", r, c);
      long T = ms(r).getInmemoryFlushSize();
      for (long[] s : ProbeMemStore.FLUSHED) {
        assertTrue(s[0] > T && s[0] <= T + c, "segment " + s[0]);
      }
    } finally {
      HBaseTestingUtility.closeRegionAndWAL(r);
    }
  }

  @Test
  public void walReplayBypass() throws IOException {
    long c = cellLen();
    HRegion r = open("replay", 0.01);
    try {
      HStore s = r.getStore(FAM);
      s.startReplayingFromWAL();
      load(r, 0, N);
      report("replay-on", r, c);
      assertEquals(0, ProbeMemStore.FLUSHED.size());
      assertEquals((long) N * c, ms(r).getActive().getDataSize());
      s.stopReplayingFromWAL();
      load(r, N, 1);
      report("replay-off+1", r, c);
      assertEquals(1, ProbeMemStore.FLUSHED.size());
      assertEquals((long) (N + 1) * c, ProbeMemStore.FLUSHED.get(0)[0]);
    } finally {
      HBaseTestingUtility.closeRegionAndWAL(r);
    }
  }
}
```

(`maxActiveAfterPut` is only approximate in `concurrentWriters`, because the field is not synchronised. The assertions do not use it.)

**B2b. Knobs.** The value varied is `hbase.memstore.inmemoryflush.threshold.factor`. It is set on the `Configuration` given to `createRegionAndWAL`, which becomes the store conf. The flush size stays at its default, 134217728, and there is one CF, so numStores = 1. The four values are chosen so that T spans one order of magnitude and covers both code branches:

| factor | branch | T = `inmemoryFlushSize` (bytes) |
|---|---|---|
| unset (0.0) | chunk size − 4 | 2,097,148 |
| 0.01 | (long)(0.01·134217728)/1 | 1,342,177 |
| 0.05 | (long)(0.05·134217728)/1 | 6,710,886 |
| 0.10 | (long)(0.10·134217728)/1 | 13,421,772 |

There are two further conditions:

- **8 concurrent writers** at factor 0.01, to test the CAS bound.
- **WAL replay on**, at factor 0.01: the bypass, and a contrast with the check disabled.

**B2c. Workload.**

- **Cells.** N = 50,000 Puts, one cell each: row `%010d` (10 B), family `f`, qualifier `q`, 1024-byte value.
- **Cell length.** c = 8 (KEYVALUE_INFRASTRUCTURE_SIZE) + key (2+10+1+1+1+8+1 = 24) + 1024 = **1056 B**. The test asserts this.
- **Total.** N·c = 52,800,000 B. That is 25–40× the smallest T and about 4× the largest, so every T is crossed several times.
- **No disk flush.** The total stays under the 128 MiB flush size. In any case `requestFlush` is a no-op without RegionServer services (HRegion.java:8619-8622), and the blocking size is 512 MiB, so no disk flush interferes.

**B2d. Observables and instruments.**

> **[A3, stage-4 audit 2026-12-10]** Added outputs and assertions, no change to the claim: `thresholdSweep` also asserts T against the B2b table and `maxActiveAfterPut = ⌊T/c⌋·c` (the B2f column); every `PROBE` line also prints `Sdist` (each distinct pushed S with its count), `hpcMin`/`hpcMax` (heap per cell over every pushed segment) and N. Note: at the moment `flushInMemory` records a segment, the last admitted cell is reserved (data size) but not yet in the cell set, so `getCellsCount()` is n − 1 and the heap excludes that cell; heap per cell is computed on the same n − 1 cells.

> **[A4, stage-4 audit 2026-12-10]** Runbook defect found in the pre-freeze instcheck (2026-12-10): `createRegionAndWAL` failed in all three tests with `StreamLacksCapabilityException: hflush` (the WAL is on the local filesystem). Fix, as B3a already does for the cluster: the probe sets `hbase.unsafe.stream.capability.enforce=false` on its `Configuration`. The tests use SKIP_WAL, so nothing measured depends on the WAL.


- **Per segment.** `ProbeMemStore.flushInMemory(MutableSegment)` records `getDataSize()`, `getHeapSize()` and `getCellsCount()` of each segment exactly when it is pushed to the pipeline. At that moment no further cell can be admitted, because size > T.
- **Per run.** `getInmemoryFlushSize()` gives T. The count of recorded segments gives F. After every Put, `getActive().getDataSize()` is sampled.
- **Output.** `PROBE` lines on stdout, in `hbase-server/target/surefire-reports/*-output.txt`.
- **Not observable here.** The real retained heap of a segment. `getHeapSize()` is HBase's own accounting.

**B2e. Procedure.**

1. Build as in B2a and add the test file.
2. Run all three tests:
   ```
   cd $RUN/src && mvn -pl hbase-server test -PrunMediumTests -Dhadoop.profile=3.0 -Dtest=TestInMemoryFlushThresholdProbe
   ```
3. Collect the results:
   ```
   grep PROBE hbase-server/target/surefire-reports/org.apache.hadoop.hbase.regionserver.TestInMemoryFlushThresholdProbe-output.txt
   ```
   Also record the surefire pass/fail per method.
4. Clean up: `rm -rf $RUN/src/hbase-server/target/test-data`. Confirm with `jps` that no surefire JVM is left.

**B2f. Predictions** (single writer, c = 1056, N = 50,000):

| factor | T | S per segment = (⌊T/c⌋+1)·c | S − T | F = ⌊N/(⌊T/c⌋+1)⌋ | max active after a Put = ⌊T/c⌋·c |
|---|---|---|---|---|---|
| unset | 2,097,148 | 2,097,216 | 68 | 25 | 2,096,160 |
| 0.01 | 1,342,177 | 1,343,232 | 1,055 | 39 | 1,342,176 |
| 0.05 | 6,710,886 | 6,711,936 | 1,050 | 7 | 6,710,880 |
| 0.10 | 13,421,772 | 13,422,816 | 1,044 | 3 | 13,421,760 |

- **Heap.** heapPerCell (segment heap ÷ cells) is the same across the four rows within 2%, so segment heap at push scales with T.
- **Concurrent writers** (factor 0.01): every S lies in (1,342,177, 1,343,233]. F ≈ 39.
- **WAL replay on:** F = 0 and the active segment = 52,800,000 B, 39× T. After `stopReplayingFromWAL`, one more cell gives F = 1 with S = 52,801,056.

> **[A1, stage-4 audit 2026-12-10]** Source-reading correction (no reading involved). After `stopReplayingFromWAL` the active segment holds N·c = 52,800,000 B > T, so the next writer's check at CompactingMemStore.java:430 fails (`successAdd = false`), and the branch at line 444 pushes the **over-T replay segment** to the pipeline (`tryFlushInMemoryAndCompactingAsync`); `preUpdate` returns false and `doAddOrUpsert` (AbstractMemStore.java:138-153) retries the cell on the new, empty active segment. So the prediction is **F = 1 with S = N·c = 52,800,000** (not 52,801,056) and **active = c = 1,056** after the extra cell. The test's assertion `(N + 1) * c` is replaced by `N * c`, plus `assertEquals(c, active)` (harness `TestInMemoryFlushThresholdProbe.java`, marked A1).


**B2g. Readings.**

> **[A9, stage-4 audit 2026-12-10]** Frozen bands and verdict mapping for both tiers: see **B5** (added at the end of section B).


| Observation | Meaning |
|---|---|
| All S equal the predicted value; F as predicted; S moves with T across the four factors | Claim confirmed: the check caps the active segment at T + one cell |
| Some S > T + c (sweep or concurrent) | Claim refuted: the CAS/check does not bound the segment |
| S the same for every factor, or T not equal to the A1 table | Claim refuted for the knob: T is not derived as traced. Check the INFO "in-memory flush size threshold" line |
| Replay case F > 0, or active ≪ N·c | The bypass is not as traced: A3 step 6 is wrong |
| Replay case active = N·c while sweep S ≈ T | The check is what bounds the segment. This is the contrast or positive control for the mechanism |
| F = 0 in the sweep | Not confirmed: the store was not a CompactingMemStore (probe class not used, or IN_MEMORY_COMPACTION not set) |

**B2h. Controls.**

- **The replay case** is the same workload with only line 430/444's `!inWalReplay` term changed. It shows that segment size is bounded by the check and by nothing else (not the MSLAB chunk size, not the flush size).
- **The four factors**, including the chunk-size branch, separate "follows T" from "follows the chunk size". At factor 0.10, S is about 6.4× the 2 MiB chunk.
- **`assertEquals(1056, c)`** rules out an arithmetic error in the predictions.
- **SKIP_WAL** removes WAL timing as a factor.

### B3. Cluster tier

A standalone HBase from a distribution built from the tag: HMaster, RegionServer and ZooKeeper in one JVM, on the local filesystem. The workload goes through the Java client API. The tier measures the RS's own per-segment accounting in its logs, plus region memstore metrics through `/jmx`. An optional heap dump measures real heap.

**B3a. Environment and build.**

> **[A5, stage-4 audit 2026-12-10]** Runbook as run (2026-12-10): no rebuild. The node's distribution, built from the same tag with `-Dhadoop.profile=3.0` (environment.md §3), is copied into the run folder (`$RUN/hbase`, environment.md §4). `$RUN` = `/mydata/jingsong-s4-hbase/<stem>-run1/cluster/<phase>`; `hbase-site.xml` is the B3a file with literal paths; the B3a log4j2 lines are appended to the run's copy of `conf/log4j2.properties`; instead of editing `hbase-env.sh`, `HBASE_CONF_DIR`, `HBASE_LOG_DIR`, `HBASE_PID_DIR` and `HBASE_HEAPSIZE=4G` are exported (same effect); `HBASE_OPTS` is left unset, so `bin/hbase` uses CMS on JDK 8. Standalone start/stop with `start-hbase.sh`/`stop-hbase.sh --config`. Every DDL and load runs through `hbase shell -n <file>`; `harness/regions.rb` lists each table's encoded region name (to select its log lines and /jmx key). Script: `harness/cluster-run.sh` (one boot for all tables, the B3e order).


- **Host.** One Linux host with ≥ 8 GB RAM and ≥ 10 GB free on local disk under `$RUN`. JDK 8. Ports 2181, 16000, 16010, 16020 and 16030 must be free; check with `ss -ltn | egrep ':(2181|1600[0-9]|16010|16020|16030)\b'`.
- **Build:**
  ```
  rsync -a ~/hbase-2.6.7/ $RUN/src/ (if not done)
  cd $RUN/src && mvn clean install -DskipTests -Dhadoop.profile=3.0
  mvn package assembly:single -DskipTests -Dhadoop.profile=3.0
  mkdir -p $RUN/dist && tar xzf hbase-assembly/target/hbase-2.6.7-bin.tar.gz -C $RUN/dist
  export HBASE_HOME=$RUN/dist/hbase-2.6.7
  ```
- **`$HBASE_HOME/conf/hbase-site.xml`** (replace the shipped file):
  ```xml
  <configuration>
    <property><name>hbase.cluster.distributed</name><value>false</value></property>
    <property><name>hbase.rootdir</name><value>file://$RUN/data/hbase</value></property>
    <property><name>hbase.tmp.dir</name><value>$RUN/tmp</value></property>
    <property><name>hbase.zookeeper.property.dataDir</name><value>$RUN/zk</value></property>
    <property><name>hbase.unsafe.stream.capability.enforce</name><value>false</value></property>
  </configuration>
  ```
  Write the literal path in place of `$RUN`.
- **`hbase-env.sh`:** append `export HBASE_HEAPSIZE=4G`, `export HBASE_LOG_DIR=$RUN/logs` and `export HBASE_PID_DIR=$RUN/pids`.
- **`conf/log4j2.properties`:** append the lines below. Both are read at start, so set them before starting:
  ```
  logger.cms.name = org.apache.hadoop.hbase.regionserver.CompactingMemStore
  logger.cms.level = TRACE
  logger.cpl.name = org.apache.hadoop.hbase.regionserver.CompactionPipeline
  logger.cpl.level = DEBUG
  ```
- **Load script `$RUN/load.rb`.** Run with `TABLE=… N=… [START=…] $HBASE_HOME/bin/hbase shell -n $RUN/load.rb`:
  ```ruby
  java_import org.apache.hadoop.hbase.HBaseConfiguration
  java_import org.apache.hadoop.hbase.TableName
  java_import org.apache.hadoop.hbase.client.ConnectionFactory
  java_import org.apache.hadoop.hbase.client.Put
  java_import org.apache.hadoop.hbase.util.Bytes
  t = ENV['TABLE']; n = ENV['N'].to_i; start = (ENV['START'] || '0').to_i
  conn = ConnectionFactory.createConnection(HBaseConfiguration.create)
  m = conn.getBufferedMutator(TableName.valueOf(t))
  fam = Bytes.toBytes('f'); q = Bytes.toBytes('q'); v = Java::byte[1024].new
  (start...(start + n)).each do |i|
    p = Put.new(Bytes.toBytes('%010d' % i)); p.addColumn(fam, q, v); m.mutate(p)
  end
  m.flush; m.close; conn.close
  puts "LOADED #{n} into #{t}"
  exit
  ```

**B3b. Knobs.** The same four values as B2b. Each is set per table, at create time, as a CF `CONFIGURATION`. That is applied online and needs no restart. Each value gets a fresh table, so every store is opened with its own T:

```
create 't_def',  {NAME => 'f', IN_MEMORY_COMPACTION => 'BASIC'}
create 't_f001', {NAME => 'f', IN_MEMORY_COMPACTION => 'BASIC', CONFIGURATION => {'hbase.memstore.inmemoryflush.threshold.factor' => '0.01'}}
create 't_f005', {NAME => 'f', IN_MEMORY_COMPACTION => 'BASIC', CONFIGURATION => {'hbase.memstore.inmemoryflush.threshold.factor' => '0.05'}}
create 't_f010', {NAME => 'f', IN_MEMORY_COMPACTION => 'BASIC', CONFIGURATION => {'hbase.memstore.inmemoryflush.threshold.factor' => '0.10'}}
```

There are two controls:

- `t_none`: `{NAME => 'f', IN_MEMORY_COMPACTION => 'NONE'}`, the DefaultMemStore path.
- `t_pc`: `{NAME => 'f', IN_MEMORY_COMPACTION => 'BASIC'}, MEMSTORE_FLUSHSIZE => '16777216'`, the positive control.

Each table has one region (no pre-split), so numStores = 1 and memstoreFlushSize = 134217728 except for `t_pc`.

**B3c. Workload.**

- **Per table:** N = 50,000 Puts of the B2c cells (c = 1056), 52,800,000 B in total. Load the tables one after another.
- **Ordering.** A single BufferedMutator with `hbase.client.max.perregion.tasks` = 1 (the default) sends one batch at a time to the region. Cells are therefore applied in order by one handler at a time, and the exact single-writer predictions apply.
- **No disk flush** (all tables except `t_pc`). Region heap is about 60 MB, below the 128 MiB flush size, the 1.6 GB global limit and the 1-hour periodic flush.
- **Positive control.** `t_pc` flushes to disk at about every 16 MiB of memstore heap, at least 3 times.
- **Duration.** A few minutes per table.

**B3d. Observables and instruments.** `$LOG` = `$RUN/logs/hbase-$USER-master-$(hostname).log`. The standalone JVM hosts the RS.

- **T per store.** The INFO line `Store=f, in-memory flush size threshold=…` (CompactingMemStore.java:121-125). It appears once per region open and is human-rounded.
- **F, in-memory flushes.** TRACE `IN-MEMORY FLUSH: Pushing active segment into compaction pipeline` (CompactingMemStore.java:485). Count the lines before and after each load.
- **S, segment size at push.** DEBUG `Compaction pipeline segment type=CSLMImmutableSegment, … cellSize=<S>, totalHeapSize=<H> … flattened` (CompactionPipeline.java:248, Segment.java:418-427). It is logged for each segment that BASIC flattens; merges show instead in the `Suffix data size=…` lines (CompactionPipeline.java:163). Only tables with in-memory compaction emit these lines; system tables use DefaultMemStore.
- **Store total.** `curl -s 'http://localhost:16010/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=Regions'`, metric `Namespace_default_table_<t>_region_<enc>_metric_memStoreSize`. Read it after each load.

> **[A6, stage-4 audit 2026-12-10]** The per-region `memStoreSize` is computed by `MetricsRegionWrapperImpl` every 45 s (MetricsRegionWrapperImpl.java:45, 80, 295-296: the sum of store **data** sizes) and /jmx values are cached ~10 s, so it is read **≥ 65 s after the load ends** (B3e step 2.9), after step 2.5's `sleep 10`. Log windows: the T INFO line is taken from the lines written by `create` (before L0); F and the flattened lines from L0 to the end of the `sleep 10` (L1); `t_pc`'s `Finished flush of … <enc>` lines from L0 to the /jmx read. The flattened DEBUG line prints the CSLM segment (`Segment.toString`, Segment.java:418-427) after `waitForUpdates`, so its `cellSize` is the pushed S of one in-memory-flushed segment; segments merged without being flattened are not printed (counted only in F).

- **Disk flushes** (`t_pc`): `Finished flush of dataSize` lines (HRegion.java:3099) for the `t_pc` region, and `du -sb $RUN/data/hbase/data/default/t_pc`.
- **Heap.** `jcmd <pid> GC.heap_info` before and after each load, for context only.
- **Optional, real heap of one active segment.**
  1. On a fresh `t_f010`, load N = 12,000 cells: 12,672,000 B < T, so there is no in-memory flush.
  2. Run `jcmd <pid> GC.heap_dump $RUN/heap-f010.hprof`.
  3. In Eclipse MAT, compute the retained heap of the single `MutableSegment` instance whose `memStoreSizing` data size matches 12,672,000.
  4. Load 800 more cells, crossing T (12,800 > 12,710). Dump again and confirm that the `MutableSegment` is now a new, nearly empty one.
- **Not observable directly.** The live active-segment heap without a heap dump. The log values are the RS's own accounting.

**B3e. Procedure.**

1. Configure as in B3a. Then:
   ```
   $HBASE_HOME/bin/start-hbase.sh
   ```
   Wait until `echo status | $HBASE_HOME/bin/hbase shell -n` reports 1 server. Record `PID=$(cat $RUN/pids/hbase-$USER-master.pid)`.
2. For each table in the order `t_none`, `t_def`, `t_f001`, `t_f005`, `t_f010`:
   1. `create` it (B3b).
   2. `grep -c "IN-MEMORY FLUSH" $LOG` → F0.
   3. `wc -l < $LOG` → L0.
   4. `TABLE=<t> N=50000 $HBASE_HOME/bin/hbase shell -n $RUN/load.rb`
   5. `sleep 10`, to let in-memory compaction finish.
   6. `grep -c "IN-MEMORY FLUSH" $LOG` → F1; F = F1 − F0.
   7. Extract S and H:
      ```
      tail -n +$((L0+1)) $LOG | grep "flattened" | sed -E 's/.*cellSize=([0-9]+), totalHeapSize=([0-9]+).*/\1 \2/'
      ```
   8. `grep "in-memory flush size threshold" $LOG | tail -1` → T.
   9. Read the `/jmx` memStoreSize for the region.
   10. `flush '<t>'`, then `disable '<t>'; drop '<t>'` before the next table.
3. **Positive control.** Create `t_pc`. Load 50,000 cells as above. Count `Finished flush of dataSize` lines for its encoded region, and the in-memory flush and flattened lines. Read memStoreSize. Then drop it.
4. **Optional WAL-replay bypass.**

> **[A8, stage-4 audit 2026-12-10]** Run in run 1 (after `t_pc`), on a new `t_f001` (factor 0.01). The wait in step 4.3 is for the region's first `Finished flush of … <enc>` line after the restart (≤ 600 s). Band (only if a `Replaying edits from …<enc>` line exists): 0 `IN-MEMORY FLUSH` lines between it and the region's next `Finished flush`. No `Replaying edits` line → "not tested" (B3g), which leaves the cluster verdict unchanged. The extra 100 cells of step 4.5 are recorded only (100 < 1,272 cells per segment, so 0 in-memory flushes are expected). **Step 5 (heap dump) is not run**: there is no Eclipse MAT on the nodes and the step is optional; the real heap of one active segment stays unmeasured (gap named in results §1.1).

   1. Create `t_f001` again and load 50,000 cells without flushing.
   2. Record L0 and `kill -9 $PID`, simulating a crash.
   3. `$HBASE_HOME/bin/start-hbase.sh`. Wait for `t_f001` to be online.
   4. In the log lines after L0, find `Replaying edits from` for the `t_f001` region, and count `IN-MEMORY FLUSH` lines between it and that region's next `Finished flush of`.
   5. Then load 100 more cells with `START=50000` and count again.
5. **Optional heap dump** as in B3d.
6. Stop everything:
   ```
   $HBASE_HOME/bin/stop-hbase.sh
   ```
   `jps` must show no `HMaster` / `HRegionServer` / `HQuorumPeer`; `kill` any that remain. Archive `$RUN/logs`, then `rm -rf $RUN/data $RUN/zk $RUN/tmp $RUN/*.hprof`.

**B3f. Predictions.**

| table | T (INFO line, ≈) | F | every flattened cellSize S | memStoreSize after load |
|---|---|---|---|---|
| t_none | (no line) | 0 | no flattened lines | ≈ 52.8 MB data (DefaultMemStore) |
| t_def | 2,097,148 (≈2.0 M) | 25 | 2,097,216 | ≈ 52.8 MB |
| t_f001 | 1,342,177 (≈1.3 M) | 39 | 1,343,232 | ≈ 52.8 MB |
| t_f005 | 6,710,886 (≈6.4 M) | 7 | 6,711,936 | ≈ 52.8 MB |
| t_f010 | 13,421,772 (≈12.8 M) | 3 | 13,422,816 | ≈ 52.8 MB |

- **If batches overlap.** If two handlers ever apply batches to the region concurrently, S may vary but stays in (T, T + 1056]. F stays within ±1 of the table.
- **Flattened lines.** There can be fewer flattened lines than F, because some segments are merged; merged suffix sizes are then multiples of S. The S column is the per-segment prediction.
- **Segment heap.** totalHeapSize/cellSize is the same across tables within 2%.
- **Store total does not follow T.** memStoreSize is about the same (52.8 MB ± 2%) for all T.
- **Positive control `t_pc`.**
  - At least 3 `Finished flush` lines.

> **[A7, stage-4 audit 2026-12-10]** Arithmetic correction (no reading involved): a disk flush is requested when the region's memstore **heap** exceeds 16 MiB (HRegion.java:5225-5226), and each flush cycle also takes the batch in flight; 50,000 cells are ≈ 52.8 MB of data and ≈ 57–60 MB of heap, i.e. 2–3 cycles, so 3 is not guaranteed. Band: **≥ 2** `Finished flush` lines for the `t_pc` region between L0 and the /jmx read (none = the positive control did not move). Flattened S for `t_pc`: at least one = 2,097,216, every other one < T (a segment pushed by `snapshot()` at a disk flush has any size below T, CompactingMemStore.java:197-221) and none > T + 1,056.

  - memStoreSize after the load is < 16,777,216 + 2,097,216.
  - Flattened S still = 2,097,216, because the factor-0 branch does not depend on the flush size.
- **Optional replay:** 0 in-memory flushes during replay, then about one per 1,272 new cells after it.
- **Optional heap dump:** before the crossing, the retained heap of the active segment is ≥ 12,672,000 B and ≤ 7 × 2 MiB chunks + 12,000 × per-cell overhead. After the crossing, the active segment holds at most the cells written after the flush.

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| S = predicted value per table; F as predicted; S scales with T (≈ 0.64×, 3.2×, 6.4× the default) | Claim confirmed on a real RS: in-memory flush size follows the constraint |
| Any flattened cellSize > T + 1056 | Claim refuted: the active segment exceeded its cap |
| S the same for all four tables, or T line not as predicted | Claim refuted for the knob: CF CONFIGURATION is not reaching the memstore, or the formula is not as traced |
| memStoreSize tracks T (for example ≈ T) instead of ≈ 52.8 MB | Contradicts A4: this check would then be capping the whole store, which the trace says it does not |
| `t_pc` flushes to disk and memStoreSize stays < 16 MiB + one segment, while in-memory S is unchanged | Positive control OK: the workload moves usage where a known cap binds, and the two caps are independent |
| `t_pc` shows no disk flush | Not confirmed: the workload or metrics are not working; redo |
| `t_none` shows in-memory flush lines | Instrument wrong: lines come from another store; filter by region |
| Replay window shows in-memory flushes | Bypass not as traced (A3 step 6) |
| Replay window shows no `Replaying edits` | Not tested: edits were split to HFiles or lost; skip this reading |

**B3h. Controls.**

- **`t_none`** shows that the log observables come only from the compacting path.
- **`t_pc`** is the positive control: the same workload with a binding disk-flush cap, showing that usage responds to a known cap and that T does not depend on flush size in the default branch.
- **A fresh table per factor** rules out a stale T from an earlier region open.
- **The single BufferedMutator and fixed cell size** make S exact, so drift cannot hide inside a tolerance.
- **The memStoreSize comparison** separates "segment capped" from "store capped".

**B4. Risks and cleanup.**

- **Disk.** Unit tier: about 6 GB for the build and less than 1 GB of test data. Cluster tier: build plus distribution about 7 GB, rootdir less than 1 GB, an optional heap dump of about 4 GB. Everything stays under `$RUN` on local disk, never on shared storage.
- **Memory.** The RS heap is 4G and the unit JVM 2.2G; do not run both tiers at once on hosts with less than 8 GB.
- **Ports.** The ports in B3a; check before starting and stop if any is taken.
- **Leftover processes.** After each tier, `jps` must show no HMaster, HRegionServer, HQuorumPeer or surefire JVM; `kill` leftovers by PID.
- **`kill -9` in the optional replay step.** It can leave a stale ZooKeeper or pid file in `$RUN/zk` or `$RUN/pids`. Remove them if the restart fails.
- **Cleanup.** Archive the logs and `PROBE` output, then `rm -rf $RUN/data $RUN/zk $RUN/tmp $RUN/*.hprof $RUN/src/hbase-server/target/test-data`.

**B5. Frozen bands and verdict mapping** (**A9**, stage-4 audit 2026-12-10, added before any reading of run 1). Every band is on a quantity the claim needs; side observations are recorded only. Instruments and their resolution: unit — the probe's reads of HBase's own segment accounting (`getDataSize`, `getHeapSize`, `getCellsCount`, `getInmemoryFlushSize`), exact (1 B / 1 cell); cluster — the T INFO line (printed with 2 decimals of its unit: ±5,243 B at MB), the TRACE `IN-MEMORY FLUSH` line count (exact), the flattened DEBUG line's `cellSize` (exact bytes), /jmx `memStoreSize` (exact bytes, 45 s refresh, A6), `Finished flush of` line count (exact). No band is a JVM heap reading, so no JVM/instrument noise allowance is needed. Retained copies: the compared quantity is HBase's data-size counter, which counts each admitted cell once (`Cell.getSerializedSize`, 1,056 B), whatever the MSLAB copy or the RPC buffer; no other copy enters it.

Unit tier (`analyze_unit.py`), N = 50,000, c = 1,056, n = ⌊T/c⌋ + 1:

| Band | Reading | Pass if |
|---|---|---|
| U0 validity | every PROBE line, surefire counts | all 7 PROBE lines present, c = 1,056 and N = 50,000 on each, 3 tests ran |
| U1 T (×4) | `T=` of each sweep line | = 2,097,148 / 1,342,177 / 6,710,886 / 13,421,772 |
| U2 S and F (×4) | `Sdist` | exactly {n·c : ⌊N/n⌋} = {2,097,216: 25} / {1,343,232: 39} / {6,711,936: 7} / {13,422,816: 3} |
| U3 max active (×4) | `maxActiveAfterPut` | = (n − 1)·c = 2,096,160 / 1,342,176 / 6,710,880 / 13,421,760 |
| U4 heap per cell | `hpcMin`, `hpcMax` over the 4 sweep lines | max/min ≤ 1.02 |
| U5 concurrent | `concurrent` line | T = 1,342,177, every S in (1,342,177, 1,343,233], F = 39 ± 1 |
| U6 replay | `replay-on`, `replay-off+1` | on: F = 0, active = 52,800,000; off+1: F = 1, Sdist = {52,800,000: 1}, active = 1,056 (A1) |

Cluster tier (`analyze_cluster.py`), N = 50,000 per table:

| Band | Reading | Pass if |
|---|---|---|
| C1 T (t_def, t_f001, t_f005, t_f010) | last `Store=f, in-memory flush size threshold=` line in the create window | within ±0.005 of its printed unit of 2,097,148 / 1,342,177 / 6,710,886 / 13,421,772 |
| C2 F (same 4) | `IN-MEMORY FLUSH` lines, L0–L1 | 25 / 39 / 7 / 3, ± 1 |
| C3 S (same 4) | flattened `cellSize` values, L0–L1 | 1 ≤ count ≤ F, every one = 2,097,216 / 1,343,232 / 6,711,936 / 13,422,816 |
| C4 store total (t_none + the 4) | /jmx `memStoreSize` ≥ 65 s after the load | 52,800,000 ± 2 % |
| C5 t_none | its windows | 0 `IN-MEMORY FLUSH`, 0 flattened, no T line |
| C6 t_pc | its windows and /jmx | ≥ 2 `Finished flush` (A7), memStoreSize < 18,874,432, flattened S as in A7 |
| R replay (optional) | A8 | 0 `IN-MEMORY FLUSH` between `Replaying edits` and the next `Finished flush` of the region; not tested if no `Replaying edits` line |

Verdict mapping (each analyzer, applied in this order): (1) **Not confirmed** if the data are invalid or incomplete (U0 fails; a PROBE line, mark, region name, T INFO line of a BASIC table or /jmx reading is missing), F = 0 for a compacting store (B2g/B3g "store not a CompactingMemStore"), `t_none` shows in-memory or flattened lines, or `t_pc` shows no disk flush. (2) **Refuted** if any pushed/flattened S > T + c (any arm), if T or S does not move with the factor (U1 fails, or the four T or S values are not all distinct), or (cluster) a BASIC table's memStoreSize ≤ 2T and < N·c/2 (the store total tracks T, B3g). (3) **Confirmed — caps** if every band passes (R passes or is not tested). (4) Otherwise **Partial**, naming the failed bands (for example U6/R failing = B2g/B3g "bypass not as traced"). Partial and Not confirmed do not settle the tier (tier rule 2026-12-07).

## C. Sources read

- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/CompactingMemStore.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/AbstractMemStore.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MutableSegment.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/Segment.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/CompactionPipeline.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MemStoreCompactionStrategy.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/BasicMemStoreCompactionStrategy.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MemStoreCompactor.java (log lines)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MemStoreLAB.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/ChunkCreator.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RegionServicesForStores.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HStore.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/StoreUtils.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegion.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/wal/WALSplitter.java
- hbase-client/src/main/java/org/apache/hadoop/hbase/client/TableDescriptorBuilder.java
- hbase-common/src/main/java/org/apache/hadoop/hbase/HConstants.java
- hbase-common/src/main/java/org/apache/hadoop/hbase/KeyValue.java
- hbase-common/src/main/resources/hbase-default.xml
- hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/TestHStore.java
- hbase-server/src/test/java/org/apache/hadoop/hbase/HBaseTestingUtility.java
- hbase-mapreduce/src/test/java/org/apache/hadoop/hbase/PerformanceEvaluation.java (options; not used)
- hbase-shell/src/main/ruby/hbase/admin.rb
- conf/hbase-site.xml, conf/hbase-env.sh, conf/log4j2.properties
- pom.xml (surefire Xmx and test profiles)
- RELEASENOTES.md, CHANGES.md
- https://hbase.apache.org/book.html (truncated before the in-memory compaction chapter; labelled 4.0.0-alpha-1-SNAPSHOT; nothing used)
- https://issues.apache.org/jira/browse/HBASE-17662
- https://issues.apache.org/jira/browse/HBASE-17943

## D. Stage-4 feedback

**2026-12-10, stage 4 run 1 (node `pc99`), results: [`../../../stage4-runtime-verification/jingsong/results/hbase.memstore.inmemoryflush.threshold.factor-checkAndAddToActiveSize-inmemoryFlushSize--autonomous.md`](../../../stage4-runtime-verification/jingsong/results/hbase.memstore.inmemoryflush.threshold.factor-checkAndAddToActiveSize-inmemoryFlushSize--autonomous.md).**
Audit amendments A1–A9 (dated above; frozen sha256 `07df1df3ff4c603c6ba2af6602a7fce4cb2e9b7fdf0a83b4c36c4ef54a475ce3`). A1 corrects B2f: after WAL replay the extra cell gives F = 1 with S = N·c = 52,800,000 (the over-T replay segment is pushed by the next writer's failed check), not 52,801,056.

- **Unit: Confirmed — caps.** Every pushed active segment S = (⌊T/c⌋+1)·c and F = ⌊N/n⌋ exactly for T = 2,097,148 / 1,342,177 / 6,710,886 / 13,421,772 B (25 / 39 / 7 / 3 segments); 8 concurrent writers: S = 1,343,232 × 39; WAL replay: F = 0, active 52,800,000 B (39× T).
- **Cluster: Not confirmed (frozen); Confirmed — caps (lenient, owner call 1).** Logged T 2.00 / 1.28 / 6.40 / 12.80 MB; F 25 / 39 / 7 / 3; every flattened cellSize = n·c; store total 52,800,000 B for every T and for `t_none`; replay 0 in-memory flushes. The positive-control table `t_pc` (MEMSTORE_FLUSHSIZE 16 MiB) **split** near the end of its load (split size 2 × 16 MiB), so the frozen analyzer found no /jmx reading for its listed region. Design note for stage 3: create `t_pc` with `DisabledRegionSplitPolicy`.
- **Effect:** caps (the active segment, at T + one cell; bypass: WAL replay). **Outcome class:** true positive (lenient) / weak true positive (strict).

# hbase.regionserver.global.memstore.size — verification solution  <!-- file: cases/hbase.regionserver.global.memstore.size-isAboveHighWaterMark-globalOnHeapMemstoreLimit--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | [`RegionServerAccounting.java:178`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RegionServerAccounting.java#L178), `} else if (getGlobalMemStoreHeapSize() >= this.globalOnHeapMemstoreLimit) {` in `RegionServerAccounting.isAboveHighWaterMark()` (off-heap memstore branch) |
| Pinned source | `rel/2.6.7` |
| Session / date | autonomous agent, 2026-12-07 |
| Estimate | `positive`. When the memstore is off-heap, every non-meta write RPC first runs this check (via `MemStoreFlusher.reclaimMemStoreMemory`). Once the counted on-heap memstore size reaches Xmx × `hbase.regionserver.global.memstore.size`, writers block and flushes are forced, so memstore heap usage is capped and scales with the key. The counter includes only the skip-list index entry per cell (the cell object and any heap-resident cells count as off-heap). As a result, real memstore heap at the cap is about 1.7× the configured value for small cells, and cells the MSLAB does not copy (over 256 KiB, or Append/Increment) are not governed by this limit at all. |
| Ground | — |

Name parts: constraint `hbase.regionserver.global.memstore.size`; function `isAboveHighWaterMark` (the method that encloses the given if; it is also the main enforcement point, see A3); operand `globalOnHeapMemstoreLimit` (written `this.globalOnHeapMemstoreLimit` at the check).

## A. Constraint trace

**A1. The constraint.**
- **Name:** `hbase.regionserver.global.memstore.size`.
- **Kind:** configuration key (float, a fraction of the maximum heap).
- **Declaration:** `MemorySizeUtil.MEMSTORE_SIZE_KEY` at [`MemorySizeUtil.java:39`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/io/util/MemorySizeUtil.java#L39). Its `hbase-default.xml` entry is `hbase-common/src/main/resources/hbase-default.xml:300-310`, with an intentionally empty value; the description says "Defaults to 40% of heap (0.4)".
- **Unit and default:** the operand at the check is a byte count, `globalOnHeapMemstoreLimit` (`RegionServerAccounting.java:47`). It is set once in the constructor (`RegionServerAccounting.java:72`) from `MemorySizeUtil.getOnheapGlobalMemStoreSize(conf)` (`MemorySizeUtil.java:259-267`), which returns `(long)(MemoryMXBean heap max × fraction)`. The fraction comes from `getGlobalMemStoreHeapPercent(conf, true)` (`MemorySizeUtil.java:160-194`), using this lookup order:
  1. `hbase.regionserver.global.memstore.memory.size` (`MEMSTORE_MEMORY_SIZE_KEY`, `MemorySizeUtil.java:40-41`). It is an absolute byte size such as `400m`, and it wins if it is > 0 and its fraction of the max heap is in (0, 0.8] (`:163-172`).
  2. Otherwise `hbase.regionserver.global.memstore.size`, falling back to the deprecated `hbase.regionserver.global.memstore.upperLimit` (`MEMSTORE_SIZE_OLD_KEY`, `:42-43`), and then to the Java constant `DEFAULT_MEMSTORE_SIZE = 0.4f` (`:53`, `:183-184`).
  3. A value > 0.8 or ≤ 0 is replaced by 0.4 with a WARN (`:185-192`).

  Because the XML value is empty, `conf.getFloat` sees no value and the Java default 0.4 wins at runtime.
- **Where the check applies:** only when the memstore is off-heap. `getGlobalMemStoreSize` (`MemorySizeUtil.java:232-252`) selects `MemoryType.NON_HEAP` only when `hbase.regionserver.offheap.global.memstore.size` (`OFFHEAP_MEMSTORE_SIZE_KEY`, `:50-51`, MB, default 0 in `hbase-default.xml:784-793`) is > 0 and `hbase.hregion.memstore.mslab.enabled` is true (default true, `MemStoreLAB.java:49-50`). In that mode, `globalMemStoreLimit` is the off-heap limit, and the on-heap limit is held separately in `globalOnHeapMemstoreLimit`.
- **Online tuning:** `HeapMemoryManager` can change the limit through `MemStoreFlusher.setGlobalMemStoreLimit` → `RegionServerAccounting.setGlobalMemStoreLimits` (`RegionServerAccounting.java:95-105`; in off-heap mode it rewrites `globalOnHeapMemstoreLimit` at `:101`). Tuning is off by default because the min and max ranges default to the configured value (`HeapMemoryManager.java:136-161`).
- **How it is set:** in `hbase-site.xml` on the RegionServer. Changing it needs a RegionServer restart: `RegionServerAccounting` is built once (`HRegionServer.java:689`), and `MemStoreFlusher.onConfigurationChange` only changes the flusher count (`MemStoreFlusher.java:962-977`).
- **Read by:** the RegionServer process (and the HMaster process, which extends `HRegionServer`; the master hosts no user regions by default).
- **Startup validation:** memstore fraction + block-cache fraction ≤ 1 − 0.2 (`MemorySizeUtil.java:95-122`), called from `HeapMemoryManager.doInit` (`HeapMemoryManager.java:135`).

**A2. What it caps.**
- **Resource:** RegionServer JVM heap held by memstores when the memstore data lives off-heap, i.e. the on-heap overhead of off-heap cells.
- **Compared quantity:** `getGlobalMemStoreHeapSize()` (`RegionServerAccounting.java:125-127`). This is the sum of every segment's `heapSize` delta (`incGlobalMemStoreSize`, `:143-147`).
- **What one cell adds (off-heap MSLAB):** `Segment.heapSizeChange` (`Segment.java:346-360`) adds only `indexEntryOnHeapSize` = `ClassSize.CONCURRENT_SKIPLISTMAP_ENTRY` (`MutableSegment.java:126-128`; `ClassSize.java:301-302`). That is 40 B with compressed oops: align(12+3·4) + align((12+3·4)/2) = 24 + 16. The cell's own size, `cell.heapSize()`, is added only `if (onHeap)` (`Segment.java:355-357`), and `onHeap` is `memStoreLAB.isOnHeap()`, which is false here (`MemStoreLABImpl.java:387-394`). Instead, `cell.heapSize()` is added to the off-heap counter (`Segment.java:363-377`). For a chunk-backed cell that is `align(FIXED_OVERHEAD = 32) + serializedSize` (`ByteBufferKeyValue.java:40-41, 263-268`).
- **What the counter misses:**
  - The 32 B `ByteBufferChunkKeyValue` object on the Java heap is counted as off-heap.
  - The real skip-list cost per cell is one `ConcurrentSkipListMap$Node` (24 B) plus about 0.5 `Index` (24 B each), about 36 B, close to the 40 B estimate.

  So real memstore heap per small cell is about 68 B against 40 B counted, a ratio of about 1.7.

**A3. Mechanism.**
1. **Entry point.** Every client write RPC on a non-meta region calls `MemStoreFlusher.reclaimMemStoreMemory()` before the mutations are applied: `RSRpcServices.mutate` (`RSRpcServices.java:3017-3019`), `doBatchOp` for multi (`:1068-1070`), the checkAndMutate batch (`:671-673`) and replay (`:1234-1236`).
2. **High-water check.** `reclaimMemStoreMemory` (`MemStoreFlusher.java:709-772`) calls `isAboveHighWaterMark()` (`:440-442`) → `RegionServerAccounting.isAboveHighWaterMark()` (`RegionServerAccounting.java:159-185`). In off-heap mode it first tests the off-heap counter against the off-heap limit (`:174`) and then the **check under study**, [`RegionServerAccounting.java:178`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RegionServerAccounting.java#L178): `getGlobalMemStoreHeapSize() >= this.globalOnHeapMemstoreLimit` → `FlushType.ABOVE_ONHEAP_HIGHER_MARK`.
3. **When the limit is reached (≠ NORMAL):** the handler thread takes `blockSignal` and logs `Blocking updates: global memstore heapsize X is >= blocking L` (`MemStoreFlusher.java:738-742`, `logMsg` at `:774-778`). It then loops: `wakeupFlushThread()`, `blockSignal.wait(5000)`, a WARN `Memstore is above high water mark and block N ms` every 1 s, and re-check (`:745-760`), until the check returns NORMAL or the server stops. The blocked time is added to `updatesBlockedMsHighWater` (`:768-773`), which is exported as JMX `updatesBlockedTime`. The write RPC does not fail; it waits.
4. **Flushing.** A flush handler woken by the queue token calls `isAboveLowWaterMark()` (`MemStoreFlusher.java:324`). In off-heap mode that is the heap counter ≥ `globalOnHeapMemstoreLimitLowMark` = L × `hbase.regionserver.global.memstore.size.lower.limit` (default 0.95; the deprecated `lowerLimit` is ignored off-heap, `RegionServerAccounting.java:59-60,73-74`, `MemorySizeUtil.java:200-229`; check at `RegionServerAccounting.java:203`). The handler then picks the region with the biggest on-heap memstore (`MemStoreFlusher.java:157-160, 194-197`), flushes it (log `Flush of region … due to global heap pressure. Flush type=ABOVE_ONHEAP_LOWER_MARK, Total Memstore Heap size=…`, `:271-281`), and repeats while still above the low mark (`:339`). The flush decrements the counters (`decGlobalMemStoreSize`), and `wakeUpIfBlocking()` releases waiting writers.
5. **When the limit is not reached:** below the high mark but above the low mark, the writer only wakes the flusher and proceeds (`MemStoreFlusher.java:763-768`). Below both, nothing happens.
6. **Bypasses and overshoot:**
   - (a) Meta-region writes skip the check (`RSRpcServices.java:1068`).
   - (b) The check runs before the batch is applied. Each concurrent handler can add one whole batch after passing it, so the overshoot is at most (concurrent writing handlers) × (heap delta of one batch).
   - (c) Cells that the off-heap MSLAB does not copy stay on the Java heap but are counted as off-heap: cells larger than `hbase.hregion.memstore.mslab.max.allocation` (256 KiB, `MemStoreLAB.java:57-58`, `MemStoreLABImpl.java:148-153`), Append/Increment results and `upsert` cells. They are deep-copied to heap `KeyValue`s (`AbstractMemStore.java:156-171, 184`), yet `heapSizeChange` still adds only the index entry because the segment's MSLAB is off-heap (`Segment.java:349-356`). Their bytes go to the off-heap counter and are capped only by the off-heap limit (`RegionServerAccounting.java:174`).
   - (d) The cell object (32 B) is counted as off-heap (A2), so actual heap is above L by a constant factor.
   - (e) The off-heap branch at `:174` is tested first. If both limits are exceeded, the off-heap one is reported.
   - (f) Region-level blocking (`HRegion.checkResources`, `HRegion.java:5106-5129`, on heap+off-heap > flush.size × multiplier) and the per-region flush trigger (`HRegion.java:5225-5227`) are separate mechanisms that may act first. The design raises them out of the way.

**A4. Other consumers.** Other users of the same RegionServer heap that this constraint does not control:
- on-heap block cache (`hfile.block.cache.size`, default 0.4);
- RPC call queue and request buffers (`hbase.ipc.server.max.callqueue.size`), plus the `ByteBuffAllocator` pool (direct);
- scanner results and the cells listed in A3(c);
- the cell objects of off-heap cells (A3(d));
- compaction and flush buffers, WAL ring buffer, region metadata;
- the HMaster's own master region, when it runs in the same JVM (unit tier only).

Off-heap MSLAB chunk memory (direct buffers, pooled by `ChunkCreator` at 100% of the off-heap size, `HRegionServer.java:1804-1824`) is capped by `hbase.regionserver.offheap.global.memstore.size`, not by this key.

**A5. Evidence beyond the source.** These in-tree sources only; no external documentation or JIRA issues were relied on:
- `hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/TestRegionServerAccounting.java`: `testOffheapMemstoreHigherWaterMarkLimitsDueToHeapSize` asserts that this check returns `ABOVE_ONHEAP_HIGHER_MARK` when the heap delta equals `getGlobalOnHeapMemStoreLimit()`, in isolation.
- The `hbase-default.xml` descriptions for `hbase.regionserver.global.memstore.size` and `hbase.regionserver.offheap.global.memstore.size`.

## B. Verification solution

**B1. Claim under test.** With an off-heap memstore whose off-heap limit is not the binding cap, the RegionServer's counted on-heap memstore size (`getGlobalMemStoreHeapSize`, JMX `memStoreHeapSize`) stays at or below L = heap-max × `hbase.regionserver.global.memstore.size`, plus a bounded overshoot. Reaching L blocks writers (`ABOVE_ONHEAP_HIGHER_MARK`) and forces flushes, so peak on-heap memstore usage scales linearly with the key. The real heap held by memstore objects follows the same cap at about 1.7× L (range 1.5–1.9× L) for small cells.

### B2. Unit tier

Drives a whole RegionServer in one JVM (`HBaseTestingUtility` mini cluster, 1 RS) and reads the check's two operands directly from `RegionServerAccounting`.

**B2a. Environment and build.**
- **Toolchain:** JDK 8, Maven ≥ 3.5, Linux.
- **Build copy:** a copy of the tag on local disk, never the shared tree: `rsync -a ~/hbase-2.6.7/ $WORK/hbase-src/`, where `$WORK` is a local-disk directory with ≥ 20 GB free.
- **Build:** `cd $WORK/hbase-src && mvn -pl hbase-server -am install -DskipTests -Dhadoop.profile=3.0`.
- **Test source:** new file `hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/TestO94OffheapOnHeapMemstoreCap.java` (below). It is in package `org.apache.hadoop.hbase.regionserver` so that it can call the package-private `getGlobalOnHeapMemStoreLimit()`, `getGlobalMemStoreLimit()`, `isOffheap()` and `ChunkCreator.isOffheap()`.
- **JVM:** surefire's default `-Xmx2200m` is replaced with `-Dsurefire.Xmx=3g` (pom property `surefire.Xmx`, `pom.xml:728,739`). Direct-memory max then defaults to about the heap max, which covers the ≤ 1 GB off-heap memstore.
- **One JVM per arm:** `ChunkCreator` is a JVM singleton (`ChunkCreator.java:120-129`), so each arm runs as a separate Maven invocation. The pom also sets `reuseForks=false`.

```java
package org.apache.hadoop.hbase.regionserver;

import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.io.IOException;
import java.util.ArrayList;
import java.util.EnumMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicLong;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.ByteBufferKeyValue;
import org.apache.hadoop.hbase.HBaseTestingUtility;
import org.apache.hadoop.hbase.TableName;
import org.apache.hadoop.hbase.client.ColumnFamilyDescriptorBuilder;
import org.apache.hadoop.hbase.client.Connection;
import org.apache.hadoop.hbase.client.Durability;
import org.apache.hadoop.hbase.client.Put;
import org.apache.hadoop.hbase.client.Table;
import org.apache.hadoop.hbase.client.TableDescriptorBuilder;
import org.apache.hadoop.hbase.coprocessor.ObserverContext;
import org.apache.hadoop.hbase.coprocessor.RegionCoprocessor;
import org.apache.hadoop.hbase.coprocessor.RegionCoprocessorEnvironment;
import org.apache.hadoop.hbase.coprocessor.RegionObserver;
import org.apache.hadoop.hbase.testclassification.MediumTests;
import org.apache.hadoop.hbase.testclassification.RegionServerTests;
import org.apache.hadoop.hbase.util.Bytes;
import org.apache.hadoop.hbase.util.ClassSize;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

@Tag(RegionServerTests.TAG)
@Tag(MediumTests.TAG)
public class TestO94OffheapOnHeapMemstoreCap {

  /** Delays every flush of the test table before the snapshot is taken, so writers hit L. */
  public static class SlowFlushObserver implements RegionCoprocessor, RegionObserver {
    @Override
    public Optional<RegionObserver> getRegionObserver() {
      return Optional.of(this);
    }

    @Override
    public void preFlush(ObserverContext<RegionCoprocessorEnvironment> c,
      FlushLifeCycleTracker tracker) throws IOException {
      try {
        Thread.sleep(Long.getLong("o94.flush.delay.ms", 5000L));
      } catch (InterruptedException e) {
        Thread.currentThread().interrupt();
      }
    }
  }

  @Test
  public void measure() throws Exception {
    String msSize = System.getProperty("o94.memstore.size");
    String offMb = System.getProperty("o94.offheap.mb");
    assertNotNull(msSize, "pass -Do94.memstore.size=<fraction>");
    assertNotNull(offMb, "pass -Do94.offheap.mb=<MB>");
    HBaseTestingUtility util = new HBaseTestingUtility();
    Configuration conf = util.getConfiguration();
    conf.set("hbase.regionserver.global.memstore.size", msSize);
    conf.set("hbase.regionserver.offheap.global.memstore.size", offMb);
    conf.setBoolean("hbase.hregion.memstore.mslab.enabled", true);
    conf.setFloat("hfile.block.cache.size", 0.2f);
    conf.setLong("hbase.hregion.memstore.flush.size", 8L * 1024 * 1024 * 1024);
    conf.setInt("hbase.regionserver.optionalcacheflushinterval", 0);
    conf.setInt("hbase.hstore.flusher.count", 1);
    util.startMiniCluster(1);
    ScheduledExecutorService sampler = Executors.newSingleThreadScheduledExecutor();
    ExecutorService writers = Executors.newFixedThreadPool(4);
    try {
      HRegionServer rs = util.getMiniHBaseCluster().getRegionServer(0);
      RegionServerAccounting acc = rs.getRegionServerAccounting();
      assertTrue(acc.isOffheap(), "memstore is not off-heap: check offheap.mb and mslab");
      assertTrue(ChunkCreator.getInstance().isOffheap(), "ChunkCreator is on-heap");
      long L = acc.getGlobalOnHeapMemStoreLimit();
      long OFF = acc.getGlobalMemStoreLimit();
      long heapPerCell = ClassSize.CONCURRENT_SKIPLISTMAP_ENTRY;
      // row 8 B, family "f", qualifier "q", value 8 B, no tags -> KeyValue serialized 38 B
      long offPerCell = ClassSize.align(ClassSize.align(ByteBufferKeyValue.FIXED_OVERHEAD) + 38);
      long total = 3 * Math.min(L / heapPerCell, OFF / offPerCell);
      System.out.println("O94 START memstore.size=" + msSize + " offheapMB=" + offMb + " heapMax="
        + Runtime.getRuntime().maxMemory() + " L=" + L + " OFF=" + OFF + " heapPerCell="
        + heapPerCell + " offPerCell=" + offPerCell + " totalCells=" + total);

      TableName tn = TableName.valueOf("o94");
      util.getAdmin().createTable(TableDescriptorBuilder.newBuilder(tn)
        .setColumnFamily(ColumnFamilyDescriptorBuilder.of("f"))
        .setRegionSplitPolicyClassName(DisabledRegionSplitPolicy.class.getName())
        .setCoprocessor(SlowFlushObserver.class.getName()).build());
      util.waitTableAvailable(tn);

      AtomicLong maxH = new AtomicLong(), maxO = new AtomicLong();
      Map<FlushType, AtomicLong> seen = new EnumMap<>(FlushType.class);
      for (FlushType t : FlushType.values()) {
        seen.put(t, new AtomicLong());
      }
      sampler.scheduleAtFixedRate(() -> {
        maxH.accumulateAndGet(acc.getGlobalMemStoreHeapSize(), Math::max);
        maxO.accumulateAndGet(acc.getGlobalMemStoreOffHeapSize(), Math::max);
        seen.get(acc.isAboveHighWaterMark()).incrementAndGet();
      }, 0, 2, TimeUnit.MILLISECONDS);

      Connection conn = util.getConnection();
      byte[] f = Bytes.toBytes("f"), q = Bytes.toBytes("q");
      long perThread = total / 4;
      List<Future<?>> fs = new ArrayList<>();
      for (int t = 0; t < 4; t++) {
        final long base = t * perThread;
        fs.add(writers.submit(() -> {
          try (Table table = conn.getTable(tn)) {
            List<Put> batch = new ArrayList<>(1000);
            for (long i = base; i < base + perThread; i++) {
              Put p = new Put(Bytes.toBytes(i));
              p.addColumn(f, q, Bytes.toBytes(i));
              p.setDurability(Durability.SKIP_WAL);
              batch.add(p);
              if (batch.size() == 1000) {
                table.put(batch);
                batch = new ArrayList<>(1000);
              }
            }
            if (!batch.isEmpty()) {
              table.put(batch);
            }
          }
          return null;
        }));
      }
      for (Future<?> fu : fs) {
        fu.get();
      }
      sampler.shutdown();
      sampler.awaitTermination(10, TimeUnit.SECONDS);
      long blockedMs = rs.getMemStoreFlusher().getUpdatesBlockedMsHighWater().sum();
      System.out.println("O94 RESULT memstore.size=" + msSize + " offheapMB=" + offMb + " L=" + L
        + " OFF=" + OFF + " cells=" + (4 * perThread) + " maxH=" + maxH.get() + " maxH/L="
        + String.format("%.4f", maxH.get() / (double) L) + " maxO=" + maxO.get() + " maxO/OFF="
        + String.format("%.4f", maxO.get() / (double) OFF) + " nOnHeapHigh="
        + seen.get(FlushType.ABOVE_ONHEAP_HIGHER_MARK) + " nOffHeapHigh="
        + seen.get(FlushType.ABOVE_OFFHEAP_HIGHER_MARK) + " nNormal=" + seen.get(FlushType.NORMAL)
        + " blockedMs=" + blockedMs);
    } finally {
      sampler.shutdownNow();
      writers.shutdownNow();
      util.shutdownMiniCluster();
    }
  }
}
```

**B2b. Knobs.** Arms, each set through `-D` system properties that the test copies into the mini-cluster `Configuration` before start:

| Arm | `hbase.regionserver.global.memstore.size` (`-Do94.memstore.size`) | `hbase.regionserver.offheap.global.memstore.size` (`-Do94.offheap.mb`) | Purpose |
|---|---|---|---|
| U1 | 0.05 | 1024 | the cap at three values |
| U2 | 0.10 | 1024 | |
| U3 | 0.15 | 1024 | |
| UC | 0.15 | 256 | positive control: off-heap cap binds first |

- **Why these values:** they keep memstore + block cache (0.2) ≤ 0.8 (A1 validation). With heap-max ≈ 2.7–3.0 GiB at `-Xmx3g`, L ≈ 140, 280 and 420 MiB. The off-heap counter at L is 72/40 × L ≈ 1.8 L ≤ 760 MiB, below the 1024 MiB off-heap low mark (973 MiB), so in U1–U3 only the on-heap check can bind.
- **Fixed settings:** `flush.size` = 8 GiB, so the per-region flush and `checkResources` stay out of the way (heap+off-heap per cell is 112 B, so 3 × 11 M cells is still far below 8 GiB). Periodic flush is off (`optionalcacheflushinterval=0`, `HRegion.java:2640`), splits are disabled, and the WAL is skipped, so no WAL-count flushes. One flusher thread. `SlowFlushObserver` delays each flush by 5 s before the snapshot (`HRegion.java:2545-2548`), so the active memstore must reach L and writers must block at line 178, rather than flushes at the 0.95 L low mark always winning the race.

**B2c. Workload.**
- **Writers:** 4 threads, each issuing `Table.put(List<Put>)` in batches of 1000 one-cell puts (row = 8 B long, `f:q`, value 8 B, `SKIP_WAL`). Each batch adds 1000 × 40 B = 40 KB to the heap counter and 1000 × 72 B to the off-heap counter.
- **Size:** 3 × min(L/40, OFF/72) cells in total. For example, U3 with L ≈ 420 MiB needs 11 M cells to reach L and writes about 33 M. UC needs 256 MiB / 72 B ≈ 3.7 M to reach OFF and writes about 11 M. So every arm reaches its cap several times.
- **Upper bound on the overshoot:** 4 batches × 40 KB = 160 KB heap, plus 4 × 72 KB = 288 KB off-heap.

**B2d. Observables and instruments.**
- **Sampled in-JVM every 2 ms:** `acc.getGlobalMemStoreHeapSize()` (the operand at line 178) with its running max `maxH`, `getGlobalMemStoreOffHeapSize()` with its max `maxO`, and the count of each `isAboveHighWaterMark()` result.
- **After the run:** `MemStoreFlusher.getUpdatesBlockedMsHighWater()`, plus L and OFF as read from the accounting object.
- **From the test log** (`hbase-server/target/surefire-reports/org.apache.hadoop.hbase.regionserver.TestO94OffheapOnHeapMemstoreCap-output.txt`): lines `Blocking updates: global memstore heapsize` and `Flush type=ABOVE_ONHEAP_LOWER_MARK` / `ABOVE_OFFHEAP_LOWER_MARK`.
- **Not observable:** the true JVM heap held by memstore objects; the test JVM also hosts the client, master and DFS. That is measured in B3.

**B2e. Procedure.**
1. Create the test file above in `$WORK/hbase-src`, then build: `cd $WORK/hbase-src && mvn -pl hbase-server -am install -DskipTests -Dhadoop.profile=3.0`.
2. Smoke run of the existing check-level test: `mvn -pl hbase-server test -Dtest=TestRegionServerAccounting -Dhadoop.profile=3.0`. Expect 6/6 pass.
3. For each arm (U1, U2, U3, UC), run in a fresh invocation:
   `mvn -pl hbase-server test -PrunMediumTests -Dhadoop.profile=3.0 -Dtest=TestO94OffheapOnHeapMemstoreCap -Dsurefire.Xmx=3g -Do94.memstore.size=<v> -Do94.offheap.mb=<mb> 2>&1 | tee $WORK/u-<arm>.log`
4. Collect results:
   - `grep -h "O94 " $WORK/u-*.log hbase-server/target/surefire-reports/*TestO94*-output.txt`
   - `grep -c "Blocking updates: global memstore heapsize" …-output.txt`
   - `grep -c "Blocking updates: the global offheap" …-output.txt`
   - `grep -o "Flush type=[A-Z_]*" …-output.txt | sort | uniq -c`

   Copy the `-output.txt` file away before running the next arm, which overwrites it.
5. `jps` must show no leftover surefire JVM. Then `rm -rf hbase-server/target/test-data`.

**B2f. Predictions** (L and OFF are as printed in `O94 START`):

| Arm | maxH | maxO | samples | blockedMs | flush log |
|---|---|---|---|---|---|
| U1–U3 | L ≤ maxH ≤ L + 0.5 MiB (maxH/L in [1.000, 1.005] for L ≥ 100 MiB) | ≈ 1.8 × maxH, < 0.95 × OFF | nOnHeapHigh > 0, nOffHeapHigh = 0 | > 0 (≥ about 4 s per flush cycle, ≥ 2 cycles) | `Blocking updates: global memstore heapsize … >= blocking <L>` present; flushes `ABOVE_ONHEAP_LOWER_MARK` only |
| Scaling | maxH(U2)/maxH(U1) = 2.0 ± 0.05; maxH(U3)/maxH(U1) = 3.0 ± 0.08 (equal to the L ratios) | | | | |
| UC | ≈ maxO × 40/72 ≈ 142 MiB ≈ 0.34 L, well below L | OFF ≤ maxO ≤ OFF + 0.5 MiB | nOffHeapHigh > 0, nOnHeapHigh = 0 | > 0 | `the global offheap memstore datasize`; flushes `ABOVE_OFFHEAP_LOWER_MARK` |

The claim is wrong if, in U1–U3, maxH exceeds L by more than about 1% while writers keep running, or nOnHeapHigh = 0 and no on-heap blocking line appears, or maxH does not scale with the key.

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| U1–U3: maxH/L ∈ [1.0, 1.005], nOnHeapHigh > 0, ONHEAP flush types, maxH ratios ≈ 1:2:3 | Claim confirmed: line 178 caps the counted on-heap memstore and the cap follows the key |
| U1–U3: maxH/L ≫ 1.01 with nOnHeapHigh > 0 | Check fires but does not hold writers: enforcement leaks (claim wrong as stated) |
| U1–U3: maxH grows to about total × 40 B with nOnHeapHigh = 0 | Check never fires (for example, `isOffheap()` false or mis-accounted): claim wrong |
| U1–U3: flush types OFFHEAP and maxO ≈ OFF | Off-heap cap bound first: arm invalid; raise `o94.offheap.mb` or lower the value |
| maxH < 0.95 L in U1–U3 | Cap never reached (workload too small or flush raced ahead): not confirmed; raise `o94.flush.delay.ms` |
| UC: maxO ≈ OFF, maxH ≪ L, OFFHEAP types | Positive control behaves: the instruments see a binding cap, and the on-heap counter stays below its limit when another cap binds |
| UC: maxH reaches L | Ratio assumption wrong (per-cell sizes differ from A2): recompute per-cell sizes before reading U1–U3 |

**B2h. Controls.**
- UC shows that the same workload and instruments register a different binding cap.
- The guards `isOffheap()` and `ChunkCreator.isOffheap()` rule out a silent fallback to on-heap mode, where line 163 would act instead of 178.
- The per-region flush, periodic flush, WAL-count flush and splits are disabled, so the only flush triggers left are the global ones.
- The L ratios across U1–U3 separate the key's effect from a fixed artefact.
- The smoke test (step 2) confirms the check's arithmetic in isolation.

### B3. Cluster tier

**B3a. Environment and build.**
- **Hosts and layout:** one Linux host with ≥ 12 GB free RAM and ≥ 20 GB free local disk at `$RUN` (for example a fresh directory under `/mydata`; check with `df -h $RUN`). Pseudo-distributed on the local filesystem: ZooKeeper (HBase-managed), HMaster and one HRegionServer, each started with `hbase-daemon.sh` (no ssh).
- **Build** in a local copy:
  ```
  rsync -a ~/hbase-2.6.7/ $RUN/src/ && cd $RUN/src
  mvn clean install -DskipTests -Dhadoop.profile=3.0
  mvn package assembly:single -DskipTests -Dhadoop.profile=3.0
  tar xzf hbase-assembly/target/hbase-2.6.7-bin.tar.gz -C $RUN
  ```
  This gives `$HB=$RUN/hbase-2.6.7`. If `hbase pe` reports `ClassNotFoundException`, add `export HBASE_CLASSPATH=$(ls $RUN/src/hbase-mapreduce/target/hbase-mapreduce-2.6.7-tests.jar)` to `hbase-env.sh`.
- **`$CONF=$RUN/conf`:** a copy of `$HB/conf`, containing:
  - `hbase-env.sh` additions:
    ```
    export JAVA_HOME=<jdk8 or 11>
    export HBASE_HEAPSIZE=1g
    export HBASE_OFFHEAPSIZE=3g
    export HBASE_REGIONSERVER_OPTS="-Xms2g -Xmx2g -XX:+UseG1GC"
    export HBASE_LOG_DIR=$RUN/logs HBASE_PID_DIR=$RUN/pids HBASE_MANAGES_ZK=true
    export HBASE_DISABLE_HADOOP_CLASSPATH_LOOKUP=true
    ```
    `-Xmx2g` in the RS opts overrides `HBASE_HEAPSIZE`, because `HBASE_OPTS` follows `HEAP_SETTINGS` (`bin/hbase:870,894`). `HBASE_OFFHEAPSIZE` sets `-XX:MaxDirectMemorySize=3g` (`bin/hbase:188-189`). With G1, heap-max = 2048 MiB.
  - `hbase-site.xml` (fixed part):

    | Key | Value |
    |---|---|
    | `hbase.cluster.distributed` | true |
    | `hbase.rootdir` | `file://$RUN/root` |
    | `hbase.wal.dir` | `file://$RUN/wal` |
    | `hbase.tmp.dir` | `$RUN/tmp` |
    | `hbase.zookeeper.quorum` | localhost |
    | `hbase.zookeeper.property.dataDir` | `$RUN/zk` |
    | `hbase.unsafe.stream.capability.enforce` | false |
    | `hbase.hregion.memstore.mslab.enabled` | true |
    | `hfile.block.cache.size` | 0.2 |
    | `hbase.hregion.memstore.flush.size` | 8589934592 |
    | `hbase.regionserver.optionalcacheflushinterval` | 0 |
    | `hbase.hstore.flusher.count` | 1 |
    | `hbase.regionserver.metrics.period` | 1000 |

    The arm keys are in B3b.
- **Ports:** 2181, 16000, 16010, 16020, 16030 must be free (`ss -ltn`). If any is taken, set `hbase.zookeeper.property.clientPort`, `hbase.master.port`, `hbase.master.info.port`, `hbase.regionserver.port` and `hbase.regionserver.info.port` to free ports.

**B3b. Knobs.** Set in `$CONF/hbase-site.xml`; every arm needs a full restart and a wiped `root/`, `wal/`, `zk/` and `tmp/`.

| Arm | `hbase.regionserver.global.memstore.size` | `hbase.regionserver.offheap.global.memstore.size` | L = 2048 MiB × v | Role |
|---|---|---|---|---|
| A1 | 0.05 | 2048 | 102.4 MiB | cap under test |
| A2 | 0.10 | 2048 | 204.8 MiB | |
| A3 | 0.20 | 2048 | 409.6 MiB | |
| C1 | 0.40 | 512 | 819.2 MiB | positive control: off-heap cap binds |
| C2 | 0.40 | 1024 | 819.2 MiB | positive control, second level |
| X (optional) | 0.05 | 768 | 102.4 MiB | bypass probe, A3(c): cells > 256 KiB |

Validation passes for every arm (≤ 40% + 20% ≤ 80%). With PE cells, the off-heap counter per cell is 96 B against 40 B on-heap (ratio 2.4), so in A3 the off-heap counter at L is about 983 MiB, below the 1946 MiB off-heap low mark: only the on-heap check can bind in A1–A3.

**B3c. Workload.**
- **Command:** `$HB/bin/hbase --config $CONF pe --nomapred --writeToWAL=false --valueSize=8 --rows=7500000 --table=TestTable sequentialWrite 4`. That is 4 client threads, 30 M rows, one cell each.
- **Cell shape:** PE row is 26 B (`PerformanceEvaluation.java:147, 2572-2580`), family `info0`, qualifier `0`, value 8 B.
- **Per-cell sizes:** KeyValue serialized 60 B, heap counter 40 B, off-heap counter align(32+60) = 96 B.
- **Cells needed:** A1/A2/A3 reach L after 2.7 M / 5.4 M / 10.7 M cells (30 M written, 2.8–11 flush cycles). C1/C2 reach the off-heap cap after 5.6 M / 11.2 M cells (heap counter then about 213 / 427 MiB, below L = 819 MiB).
- **Table:** create it first, so PE uses it:
  `echo "create 'TestTable', {NAME => 'info0'}, {METADATA => {'SPLIT_POLICY' => 'org.apache.hadoop.hbase.regionserver.DisabledRegionSplitPolicy'}}" | $HB/bin/hbase --config $CONF shell -n`
- **Duration:** a few minutes per arm.
- **Arm X:** `--valueSize=300000 --rows=1000 … sequentialWrite 4`. That is 4000 cells of about 300 KB, 1.2 GB total. The cells are not MSLAB-copied (> 256 KiB) and are held on heap. The off-heap cap (768 MiB) binds after about 2600 cells, while the heap counter is about 100 KB.

**B3d. Observables and instruments.**
1. **RegionServer JMX, every 1 s** (`hbase.regionserver.metrics.period=1000`):
   - `curl -s 'http://localhost:16030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=Server'` → `memStoreHeapSize` (the counter of A2, summed per store), `memStoreOffHeapSize`, `memStoreSize`, `updatesBlockedTime`.
   - `curl -s 'http://localhost:16030/jmx?qry=java.nio:type=BufferPool,name=direct'` → `MemoryUsed`.

   Gauges are snapshots, so the exact peak can fall between samples.
2. **RegionServer log** (`$RUN/logs/hbase-*-regionserver-*.log`), which gives exact in-situ values:
   - `Blocking updates: global memstore heapsize <X> is >= blocking <L>` (L as the RS computed it);
   - `Blocking updates: the global offheap memstore datasize …`;
   - `Flush of region … Flush type=<T>, Total Memstore Heap size=<H>, Total Memstore Off-Heap size=<O>`;
   - `Memstore is above high water mark and block N ms`;
   - startup `globalMemStoreLimit=…, Offheap=true` (`MemStoreFlusher.java:128-136`), confirming off-heap mode.
3. **L as reported:** `curl -s http://localhost:16030/rs-status`, memory section "Memstore On-Heap Size / Limit" (`serverMetricsMemoryStats.jsp:66-72`).
4. **Actual heap:** `jcmd $RSPID GC.class_histogram` every 15 s. This forces a full GC, so it reads live objects. For each sample, record:
   - instances and bytes of `org.apache.hadoop.hbase.regionserver.NoTagByteBufferChunkKeyValue` + `org.apache.hadoop.hbase.regionserver.ByteBufferChunkKeyValue`, `java.util.concurrent.ConcurrentSkipListMap$Node` and `$Index`, minus the pre-workload baseline histogram; their sum is "memstore objects";
   - the `Total` line (live heap);
   - for arm X, also `[B` bytes.

   Pair each histogram with the JMX `memStoreHeapSize` read right after it.
5. **Not observable directly:** the heap of a single segment; the instantaneous peak between samples (bounded by the log values in item 2).

**B3e. Procedure** (per arm, in order A1, A2, A3, C1, C2, then optionally X):
1. Write the arm values into `$CONF/hbase-site.xml`. Then `rm -rf $RUN/root $RUN/wal $RUN/zk $RUN/tmp; mkdir -p $RUN/out/<arm>`.
2. Start:
   ```
   $HB/bin/hbase-daemon.sh --config $CONF start zookeeper
   $HB/bin/hbase-daemon.sh --config $CONF start master
   $HB/bin/hbase-daemon.sh --config $CONF start regionserver
   ```
   Wait until `echo status | $HB/bin/hbase --config $CONF shell -n` reports 1 live server.
3. `grep "Offheap=true" $RUN/logs/*regionserver*.log`. Save `rs-status` and record L.
4. Create `TestTable` (B3c). `RSPID=$(jps | awk '/HRegionServer/{print $1}')`. Then `jcmd $RSPID GC.class_histogram > $RUN/out/<arm>/hist-base.txt`.
5. Start the samplers in the background:
   - JMX loop: `while :; do date +%s; curl -s '<Server qry>'; curl -s '<direct qry>'; sleep 1; done > $RUN/out/<arm>/jmx.txt &`
   - histogram loop: `while :; do date +%s >> h.txt; jcmd $RSPID GC.class_histogram | egrep 'ChunkKeyValue|ConcurrentSkipListMap\$(Node|Index)|^Total' >> $RUN/out/<arm>/hist.txt; sleep 15; done &`
6. Run the PE command (B3c) and save its output.
7. Wait 30 s, take a final histogram, and kill both sampler loops.
8. Save the logs:
   - `grep -E "Blocking updates|Flush type=|above high water" $RUN/logs/*regionserver*.log > $RUN/out/<arm>/flushlog.txt`
   - `cp $RUN/logs/*regionserver*.log $RUN/out/<arm>/`
9. Stop:
   ```
   echo "disable 'TestTable'; drop 'TestTable'" | $HB/bin/hbase --config $CONF shell -n
   $HB/bin/hbase-daemon.sh --config $CONF stop regionserver
   $HB/bin/hbase-daemon.sh --config $CONF stop master
   $HB/bin/hbase-daemon.sh --config $CONF stop zookeeper
   ```
   `jps` must list no `HRegionServer`, `HMaster`, `HQuorumPeer` or `PerformanceEvaluation`. If one remains, `kill` its pid from `$RUN/pids`.
10. Per arm, compute:
    - (a) the max heap value in `Blocking updates: global memstore heapsize` and in the flush lines;
    - (b) the max `memStoreHeapSize` in `jmx.txt`;
    - (c) for each histogram, memstore-object bytes ÷ the paired `memStoreHeapSize` (use samples with `memStoreHeapSize` > 20 MiB);
    - (d) the max memstore-object bytes.

**B3f. Predictions.**

| Arm | Flush/block types in log | Max counted heap (log, JMX) | Memstore objects ÷ counter | Max memstore-object bytes | Off-heap counter at peak |
|---|---|---|---|---|---|
| A1 | `global memstore heapsize … >= blocking 102.4 M` and/or `ABOVE_ONHEAP_LOWER_MARK`; no OFFHEAP types | ≤ L + 1 MiB ≈ 103 MiB, ≥ 0.95 L | 1.5–1.9 (expected about 1.7) | ≈ 1.7 L ≈ 174 MiB (≤ 1.9 L ≈ 195 MiB) | ≈ 2.4 × heap ≈ 246 MiB |
| A2 | same, `blocking 204.8 M` | ≤ about 206 MiB | 1.5–1.9 | ≈ 348 MiB (≤ 389) | ≈ 492 MiB |
| A3 | same, `blocking 409.6 M` | ≤ about 411 MiB | 1.5–1.9 | ≈ 696 MiB (≤ 778) | ≈ 983 MiB |
| C1 | `ABOVE_OFFHEAP_*` only | ≈ 512/2.4 ≈ 213 MiB (≪ L 819) | 1.5–1.9 | ≈ 363 MiB | ≈ 512 MiB |
| C2 | `ABOVE_OFFHEAP_*` only | ≈ 427 MiB | 1.5–1.9 | ≈ 726 MiB | ≈ 1024 MiB |
| X | `ABOVE_OFFHEAP_*` (or `offheap datasize` blocking) | about 0.1 MiB (≪ L) | n/a | `[B` live bytes rise to about 0.7–0.77 GiB ≫ L | ≈ 768 MiB |

- **Scaling:** the counted-heap peak and the memstore-object peak in A1:A2:A3 are about 1:2:4, matching L. `updatesBlockedTime` > 0 is likely in A1–A3 but not required (the flusher may keep up); an `ABOVE_ONHEAP_*` flush type is required.
- **Claim wrong if:** in A1–A3, the counted heap exceeds L by more than 5%; or memstore-object bytes grow beyond about 2.2 L while writes continue; or the RS dies with OOM; or the peaks do not scale with the key.

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| A1–A3: ONHEAP block/flush lines with L = 2048 MiB × v; counted peak ≤ about 1.01 L; memstore objects ≈ 1.5–1.9 × counter; peaks scale 1:2:4 | Claim confirmed: the key caps the RS heap held by off-heap memstores, at about 1.7× the nominal size |
| A1–A3: counted peak ≤ L but memstore objects ≫ 2 × counter (or growing without bound) | Cap holds on the counter but not on the resource: undercount larger than predicted. Partially refuted; the actual heap does not follow the key closely |
| A1–A3: counted peak ≫ L, or no ONHEAP lines while the heap grows | Check not enforced: claim wrong |
| A1–A3: only OFFHEAP lines | Off-heap cap bound first: arm invalid; recheck the per-cell ratio and raise the off-heap size |
| C1/C2: OFFHEAP lines, counted peak ≈ 213 / 427 MiB, memstore objects scale with the off-heap size | Positive control works: the workload and instruments move with a cap known to bind |
| C1/C2 do not move between 512 and 1024 | Instruments or workload insensitive: A-arm results not interpretable |
| X: `[B` live bytes ≫ L while the counter is about 0 | Confirms bypass A3(c): heap-resident large cells are not governed by this key (documented limitation; does not change the main estimate) |
| X: RS stays near the counter, `[B` small | Large cells are not heap-resident as traced: revise A3(c) |

**B3h. Controls.**
- The baseline histogram is subtracted, so other live objects do not count as memstore.
- Pairing each histogram with the JMX counter gives a ratio that does not depend on sampling phase.
- The C arms show sensitivity, and that the on-heap counter does not reach its own limit when another cap binds.
- The only flush triggers left are global: per-region flush size 8 GiB, periodic flush off, no WAL, splits disabled.
- The block cache stays near empty, since the workload has no reads; its size is visible in JMX `blockCacheSize`.
- `Offheap=true` in the log rules out the on-heap path (line 163).

**B4. Risks and cleanup.**
- **Disk:**
  - Unit tier writes under `$WORK/hbase-src/hbase-server/target/test-data` (a few GB of HFiles per arm); delete it after each arm.
  - Cluster tier writes about 2 GB of HFiles plus compaction temporaries per arm under `$RUN/root`; it is wiped between arms.
  - Logs and histograms are small.
  - Never point any directory at NFS or shared storage.
- **Memory:** RS 2 GB heap plus up to about 1.1 GB direct (A3/C2), master and ZK 1 GB each, PE client 1 GB: about 6–7 GB.
- **Ports:** the five defaults, or the overrides from B3a.
- **Arm X:** keep the off-heap size at 768 MiB. A larger value can push the 2 GB heap to OOM, and `bin/hbase` sets `-XX:OnOutOfMemoryError="kill -9 %p"`, so check `jps` afterwards.
- **Cleanup:** stop RS, master and ZK in that order with `hbase-daemon.sh … stop`. Kill any remaining PE or surefire JVM. `jps` must show only `Jps`. Then `rm -rf $RUN/root $RUN/wal $RUN/zk $RUN/tmp`, keeping `$RUN/out`.

## C. Sources read

- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RegionServerAccounting.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/util/MemorySizeUtil.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MemStoreFlusher.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RSRpcServices.java (reclaimMemStoreMemory call sites)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/Segment.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MutableSegment.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/AbstractMemStore.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MemStoreSize.java, MemStoreSizing.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MemStoreLAB.java, MemStoreLABImpl.java, ChunkCreator.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegion.java (setHTableSpecificConf, checkResources, isFlushSize, flushcache)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegionServer.java (RegionServerAccounting construction, initializeMemStoreChunkCreator, getMemStoreFlusher)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HeapMemoryManager.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/CompactingMemStore.java (default type)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MetricsRegionServerWrapperImpl.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/coprocessor/RegionObserver.java (preFlush)
- hbase-server/src/main/resources/hbase-webapps/regionserver/serverMetricsMemoryStats.jsp
- hbase-common/src/main/java/org/apache/hadoop/hbase/util/ClassSize.java
- hbase-common/src/main/java/org/apache/hadoop/hbase/ByteBufferKeyValue.java
- hbase-common/src/main/resources/hbase-default.xml
- hbase-hadoop-compat/src/main/java/org/apache/hadoop/hbase/regionserver/MetricsRegionServerSource.java, MetricsRegionServerWrapper.java, MetricsHeapMemoryManagerSource.java
- hbase-hadoop2-compat/src/main/java/org/apache/hadoop/hbase/regionserver/MetricsRegionServerSourceImpl.java, MetricsHeapMemoryManagerSourceImpl.java
- hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/TestRegionServerAccounting.java, TestMemStoreFlusher.java, TestSettingTimeoutOnBlockingPoint.java
- hbase-server/src/test/java/org/apache/hadoop/hbase/HBaseTestingUtility.java, MiniHBaseCluster.java
- hbase-mapreduce/src/test/java/org/apache/hadoop/hbase/PerformanceEvaluation.java
- bin/hbase, conf/hbase-env.sh, pom.xml (surefire settings, runMediumTests profile)

## D. Stage-4 feedback

none yet

# hbase.regionserver.global.memstore.size.lower.limit — verification solution  <!-- file: cases/hbase.regionserver.global.memstore.size.lower.limit-isAboveLowWaterMark-globalMemStoreLimitLowMark--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | [`RegionServerAccounting.java:195`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RegionServerAccounting.java#L195): `if (getGlobalMemStoreHeapSize() >= globalMemStoreLimitLowMark)`, the on-heap branch of `isAboveLowWaterMark()`. This is the main enforcement point for the low mark. Its callers are in `MemStoreFlusher`. |
| Pinned source | `rel/2.6.7` |
| Session / date | autonomous agent, 2026-12-07 |
| Estimate | `positive`. When the RegionServer is above the low mark, background flushes of the largest region keep running until the global on-heap memstore size is back below `lower.limit × global memstore limit`. With writes slower than flush throughput, memstore heap therefore peaks at the low mark and scales with the key. It is a soft cap: it never blocks writes, so the hard ceiling is still the high mark. |
| Parts of the name | constraint `hbase.regionserver.global.memstore.size.lower.limit`; function `isAboveLowWaterMark`; operand `globalMemStoreLimitLowMark` |
| Ground | — |

## A. Constraint trace

**A1. The constraint.**
- **Name:** `hbase.regionserver.global.memstore.size.lower.limit`.
- **Kind:** configuration key (a float fraction). It is declared as `MemorySizeUtil.MEMSTORE_SIZE_LOWER_LIMIT_KEY` at
  [`MemorySizeUtil.java:44-45`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/io/util/MemorySizeUtil.java#L44-L45).
- **`hbase-default.xml`:** entry at `hbase-common/src/main/resources/hbase-default.xml:321-332`. The value is deliberately left empty, so the key stays unset and the old key can still be honoured.
- **Unit:** a fraction of the global memstore limit, not of the heap.
- **Default:** the Java constant `DEFAULT_MEMSTORE_SIZE_LOWER_LIMIT = 0.95f` (`MemorySizeUtil.java:55`). It applies when the key is unset (`MemorySizeUtil.java:200-229`). The XML value is empty, so the Java constant is the effective default. There is no conflict between the two.
- **Validation:** values above 1.0 are logged and clamped to 1.0 (`MemorySizeUtil.java:205-209`). Values of 0 or below are not checked (see A3).

The operand at the check, `globalMemStoreLimitLowMark`, is derived from several sources (`RegionServerAccounting.java:56-74`):

`globalMemStoreLimitLowMark = (long)(globalMemStoreLimit × lowMarkPercent)`

- **`lowMarkPercent`** comes from `getGlobalMemStoreHeapLowerMark(conf, memType==HEAP)`, which reads, in order of precedence:
  1. `hbase.regionserver.global.memstore.size.lower.limit` (the primary source, and the one named in the file name);
  2. if that is unset and the memstore is on-heap, the deprecated `hbase.regionserver.global.memstore.lowerLimit` (`MemorySizeUtil.java:46-47`, `213-226`). It is a fraction of the heap and is converted to `old / upperFraction`;
  3. otherwise 0.95.
- **`globalMemStoreLimit`** is the on-heap global memstore limit, `max heap × fraction` (`MemorySizeUtil.java:259-267`). The fraction comes from:
  - `hbase.regionserver.global.memstore.memory.size`, an absolute byte size (`MemorySizeUtil.java:40-41`, `337-344`). It is used if it lies in the range (0, 0.8] of max heap.
  - otherwise `hbase.regionserver.global.memstore.size` (`:39`). The deprecated `...upperLimit` (`:42-43`) is used if that is unset. The default is 0.4 (`:53`) and the valid range is (0, 0.8] (`:183-193`).
  - The off-heap branch (`hbase.regionserver.offheap.global.memstore.size` > 0 with MSLAB on) makes `globalMemStoreLimit` an off-heap byte count (`MemorySizeUtil.java:232-252`). It is not the branch at line 195.

**Default low mark:** 0.95 × 0.4 × max heap = **0.38 × max heap**.

**How it is set:** in `hbase-site.xml` on the RegionServer. It is read once, in the `RegionServerAccounting` constructor (`HRegionServer.java:689`). The percent field is `final` (`RegionServerAccounting.java:44`), and neither `RegionServerAccounting` nor `MemStoreFlusher` reacts to `update_config` for this key: `MemStoreFlusher.onConfigurationChange` handles only `hbase.hstore.flusher.count` (`MemStoreFlusher.java:950-965`). **A change needs a RegionServer restart.**

**Who reads it:** the RegionServer process.

**A2. What it caps.**
- **Resource:** RegionServer JVM heap held by memstores (MSLAB chunks and cell index entries of all regions). It does not cover the off-heap branch.
- **Quantity compared:** `RegionServerAccounting.getGlobalMemStoreHeapSize()` (`RegionServerAccounting.java:125-127`), a `LongAdder`.
  - It is increased by `HRegion.incMemStoreSize` on every memstore insert (`HRegion.java:1343-1349`).
  - It is decreased only when a flush commits (`HRegion.java:3019-3020`), so a snapshot being flushed still counts.
  - The per-cell heap delta is `cell.heapSize()` plus the index entry (`Segment.java:346-360`).
- **Limit compared against:** `globalMemStoreLimitLowMark`, in bytes.

**A3. Mechanism.**
1. The RegionServer builds `RegionServerAccounting` (`HRegionServer.java:689`) and `MemStoreFlusher` (`HRegionServer.java:2364`). The flusher logs `globalMemStoreLimit=…, globalMemStoreLimitLowMark=…, Offheap=…` at start (`MemStoreFlusher.java:130-136`).
2. **Write path.** Before each mutation batch to a non-meta region, `RSRpcServices` calls `MemStoreFlusher.reclaimMemStoreMemory()`:
   - `mutate`: `RSRpcServices.java:3017-3019`
   - `doBatchOp` (the `multi` path): `:1068-1070`
   - `checkAndMutate`: `:671-673`
   - `doReplayBatchOp`: `:1234-1236`
3. In `reclaimMemStoreMemory` (`MemStoreFlusher.java:709-787`):
   - At or above the **high** mark (`isAboveHighWaterMark`, `RegionServerAccounting.java:162-165`), the writer blocks on `blockSignal` until usage drops below the high mark (`MemStoreFlusher.java:713-778`). This is the hard cap.
   - Otherwise it calls `isAboveLowWaterMark()` (`MemStoreFlusher.java:780`). If the result is not `NORMAL`, it calls `wakeupFlushThread()` (`:781-783`) and the write **proceeds without blocking**.
4. **The check.** [`RegionServerAccounting.java:195`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RegionServerAccounting.java#L195) returns `ABOVE_ONHEAP_LOWER_MARK` when `getGlobalMemStoreHeapSize() >= globalMemStoreLimitLowMark`, and `NORMAL` otherwise (`:209`).
5. **Flush handler.** Each `FlushHandler` thread (`hbase.hstore.flusher.count`, default 2; `MemStoreFlusher.java:950-951`) does the following:
   - It polls the queue with timeout `hbase.server.thread.wakefrequency` (10 s).
   - When it receives the wake token or times out, it re-evaluates `isAboveLowWaterMark()` (`MemStoreFlusher.java:322-324`).
   - If the result is above the low mark, it calls `flushOneForGlobalPressure(type)` (`:334`). That method picks the largest region by heap size, `getCopyOfOnlineRegionsSortedByOnHeapSize()` (`:155-161`), and avoids regions with too many store files unless the biggest region is more than twice as large (`:204-224`). It then flushes that region **synchronously** (`:281`) and logs `Flush of region … due to global heap pressure. Flush type=ABOVE_ONHEAP_LOWER_MARK …` (`:272-280`).
   - It then re-enqueues the wake token (`:344`), so flushing continues one region at a time until the check returns `NORMAL`.
6. **Outcomes.**
   - Below the low mark: nothing happens.
   - At or above the low mark: one region flushes per handler iteration, and the memstore heap drops by that region's size once the flush commits (`HRegion.java:3019-3020`).
   - There is no write rejection or blocking at the low mark.
7. **Bypasses and overshoot.**
   - (a) Writes keep landing while flushes run. If the write rate exceeds flush throughput, usage rises past the low mark up to the high mark, where writers block. The low mark is a soft target.
   - (b) Snapshots count until the flush commits, so usage stays at or above the low mark for one flush duration.
   - (c) Meta-region writes skip `reclaimMemStoreMemory` (`RSRpcServices.java:3017`) but still count.
   - (d) Recovered-edits replay and other in-server inserts go through `incMemStoreSize` without the RPC hook. The flusher's 10 s poll still catches these.
   - (e) If no region is flushable, the handler sleeps 1 s and retries (`MemStoreFlusher.java:334-342`).
   - (f) A `lower.limit` of 0 or less makes the low mark ≤ 0. The check is then always true, so the flusher loops continuously: it flushes whatever exists, and when nothing is flushable it sleeps 1 s (`:246-252`, `:340`).
   - (g) A value of 1.0 makes low mark = high mark, so the low-mark path never fires below the high mark.
   - (h) `HeapMemoryManager` can resize `globalMemStoreLimit` through `setGlobalMemStoreLimits`, which recomputes the low mark with the same percent (`RegionServerAccounting.java:95-105`). This happens only when `hbase.regionserver.global.memstore.size.{min,max}.range` differ from the configured fraction; by default the tuner is off (`HeapMemoryManager.java:158-163`).

**A4. Other consumers.** These use the same heap but are outside this constraint's control:
- **Block cache** (`hfile.block.cache.size`, default 0.4).
- **RPC call queues and request buffers.**
- **Scanner results.**
- **WAL buffers.**
- **Compaction readers and writers.**
- **The MSLAB chunk pool** (`hbase.hregion.memstore.chunkpool.maxsize`, default 1.0 × global limit; `MemStoreLAB.java:62-65`, `HRegionServer.java:1804-1824`, `ChunkCreator.java:471-491`). Chunks released by a flush are kept in the pool and are no longer counted in `globalMemStoreHeapSize`. Live chunk heap therefore stays at the **peak** number of chunks ever in use, up to the pool maximum (`ChunkCreator.java:361-395`).
- **The unfilled tail of each store's current 2 MiB MSLAB chunk.** Accounting counts cell bytes, not chunk bytes (`Segment.java:346-360`), so up to about 2 MiB per store is held but not counted.
- **Cells larger than `hbase.hregion.memstore.mslab.max.allocation`** (256 KiB). These are not copied into chunks.
- **The master** (in standalone mode it shares the JVM).

**A5. Evidence beyond the source.**
- `hbase-default.xml` description of the key (`hbase-default.xml:321-332`), and the HBase reference guide, section "HBase Default Configuration" (https://hbase.apache.org/book.html#hbase_default_configurations): "Maximum size of all memstores in a region server before flushes are forced. Defaults to 95% of hbase.regionserver.global.memstore.size (0.95). A 100% value for this value causes the minimum possible flushing to occur when updates are blocked due to memstore limiting." The guide's text for `hbase.regionserver.global.memstore.size` says updates are blocked "until size of all memstores in a region server hits hbase.regionserver.global.memstore.size.lower.limit". The guide is for the current release, but the key and text match the 2.6.7 `hbase-default.xml`.
- Existing unit test `hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/TestRegionServerAccounting.java:52-59`. It checks only that the comparison returns `ABOVE_ONHEAP_LOWER_MARK` when the accounting is above the limit. It does not test usage.

## B. Verification solution

**B1. Claim under test.**
- On-heap memstore (the default) and a sustained write rate below flush throughput, with per-region and periodic flushes disabled: the RegionServer's global memstore heap rises to `L × globalMemStoreLimit` (L = `hbase.regionserver.global.memstore.size.lower.limit`) and is then held within a few MiB above it by low-mark flushes. The peak scales linearly with L, and writers are never blocked for L < 1.
- The claim is wrong if any of the following holds:
  - the peak does not follow L;
  - the peak exceeds the low mark by more than the bound in B2f/B3f while the write rate is below flush throughput;
  - no `ABOVE_ONHEAP_LOWER_MARK` flushes occur although the low mark is crossed.

### B2. Unit tier

**B2a. Environment and build.**
- **Host:** a Linux host with JDK 8 and Maven ≥ 3.5.0.
- **Working copy:** copy the tree to local disk and never build in the shared copy:
  ```
  export WORK=/mydata/$USER/lwcap          # local disk, >= 20 GB free
  mkdir -p $WORK && rsync -a ~/hbase-2.6.7/ $WORK/hbase-src/
  cd $WORK/hbase-src
  mvn -pl hbase-server -am install -DskipTests -Dhadoop.profile=3.0
  ```
- **Test source:** add the test below as `$WORK/hbase-src/hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/TestLowWaterMarkCap.java`. It is in the same package so that it can call the package-private `getGlobalMemStoreLimitLowMark()`.
- **Test infrastructure:** the test uses `HBaseTestingUtility` (MiniZooKeeper + MiniDFS + one master + one RegionServer, all in the test JVM).
- **JVM:** the surefire default `-Xmx2200m` (`pom.xml:728`) is fine, because the global memstore limit is fixed in bytes at 64 MiB, which is about 3 % of max heap and within (0, 0.8].
- **Test style:** this tree uses JUnit 5 with scale tags. `HBaseJupiterExtension` gives `LargeTests` 13 minutes (`hbase-common/src/test/java/org/apache/hadoop/hbase/HBaseJupiterExtension.java:85-87`).

```java
package org.apache.hadoop.hbase.regionserver;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicLong;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.HBaseTestingUtility;
import org.apache.hadoop.hbase.TableName;
import org.apache.hadoop.hbase.client.*;
import org.apache.hadoop.hbase.io.util.MemorySizeUtil;
import org.apache.hadoop.hbase.testclassification.LargeTests;
import org.apache.hadoop.hbase.testclassification.RegionServerTests;
import org.apache.hadoop.hbase.util.Bytes;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

@Tag(RegionServerTests.TAG)
@Tag(LargeTests.TAG)
public class TestLowWaterMarkCap {
  static final long MIB = 1024L * 1024;
  static final long G = 64 * MIB;            // hbase.regionserver.global.memstore.memory.size
  static final int REGIONS = 8, VALUE = 4096, BATCH = 64; // 64 x 4 KiB = 256 KiB per batch
  static final double RATE_MIB_S = 8.0;
  static final long TOTAL = 192 * MIB;       // data bytes written per run

  @Test
  public void sweep() throws Exception {
    String[] ls = { "0.3", "0.5", "0.75", null /* unset -> 0.95 */, "1.0" };
    for (String l : ls) {
      runOnce(l, 1L << 30, "L=" + l);
    }
    runOnce(null, 4 * MIB, "control-flushsize-4MiB");   // positive control (B2h)
  }

  private void runOnce(String lower, long flushSize, String label) throws Exception {
    HBaseTestingUtility util = new HBaseTestingUtility();
    Configuration c = util.getConfiguration();
    c.set(MemorySizeUtil.MEMSTORE_MEMORY_SIZE_KEY, Long.toString(G));
    if (lower != null) c.set(MemorySizeUtil.MEMSTORE_SIZE_LOWER_LIMIT_KEY, lower);
    c.setInt("hbase.regionserver.optionalcacheflushinterval", 0); // no periodic flush
    util.startMiniCluster(1);
    try {
      TableName tn = TableName.valueOf("lw");
      TableDescriptor td = TableDescriptorBuilder.newBuilder(tn)
        .setColumnFamily(ColumnFamilyDescriptorBuilder.of("f"))
        .setMemStoreFlushSize(flushSize)          // 1 GiB: per-region flush never fires
        .setCompactionEnabled(false)              // isTooManyStoreFiles() -> false
        .setRegionSplitPolicyClassName(DisabledRegionSplitPolicy.class.getName()).build();
      byte[][] splits = new byte[REGIONS - 1][];
      for (int k = 1; k < REGIONS; k++) splits[k - 1] = Bytes.toBytes(Integer.toString(k));
      util.getAdmin().createTable(td, splits);
      util.waitTableAvailable(tn);
      HRegionServer rs = util.getMiniHBaseCluster().getRegionServer(0);
      RegionServerAccounting acct = rs.getRegionServerAccounting();
      final long low = acct.getGlobalMemStoreLimitLowMark();
      final long high = acct.getGlobalMemStoreLimit();
      AtomicLong peak = new AtomicLong(), minSteady = new AtomicLong(Long.MAX_VALUE);
      AtomicLong written = new AtomicLong();
      AtomicBoolean stop = new AtomicBoolean();
      Thread sampler = new Thread(() -> {
        while (!stop.get()) {
          long h = acct.getGlobalMemStoreHeapSize();
          peak.accumulateAndGet(h, Math::max);
          if (written.get() >= 2 * low) minSteady.accumulateAndGet(h, Math::min);
          try { Thread.sleep(20); } catch (InterruptedException e) { return; }
        }
      });
      sampler.start();
      byte[] val = new byte[VALUE];
      long start = System.nanoTime();
      long i = 0;
      try (Table t = util.getConnection().getTable(tn)) {
        for (long b = 0; b * BATCH * VALUE < TOTAL; b++) {
          List<Put> ps = new ArrayList<>(BATCH);
          for (int k = 0; k < BATCH; k++, i++) {
            Put p = new Put(Bytes.toBytes(String.format("%d%012d", i % REGIONS, i)));
            p.setDurability(Durability.SKIP_WAL);   // no WAL-roll-driven flushes
            p.addColumn(Bytes.toBytes("f"), Bytes.toBytes("q"), val);
            ps.add(p);
          }
          t.put(ps);
          written.addAndGet((long) BATCH * VALUE);
          long dueNs = start + (long) ((b + 1) * (BATCH * VALUE / (RATE_MIB_S * MIB)) * 1e9);
          long sl = (dueNs - System.nanoTime()) / 1_000_000;
          if (sl > 0) Thread.sleep(sl);
        }
      }
      Thread.sleep(2000);
      stop.set(true);
      sampler.join();
      int flushes = 0;
      for (HRegion r : rs.getRegions(tn)) for (HStore s : r.getStores()) flushes += s.getStorefilesCount();
      long blocked = rs.getMemStoreFlusher().getUpdatesBlockedMsHighWater().sum();
      System.out.printf("LWCAP %s low=%d high=%d peak=%d minSteady=%d flushes=%d blockedMs=%d%n",
        label, low, high, peak.get(), minSteady.get(), flushes, blocked);
      if (flushSize >= (1L << 30) && !"1.0".equals(lower)) {
        assertTrue(peak.get() >= low, label + " peak below low mark: never reached");
        assertTrue(peak.get() <= low + 4 * MIB, label + " peak exceeds low mark + 4 MiB");
        assertTrue(minSteady.get() >= low / 2, label + " steady-state min < low/2");
        assertTrue(flushes > 0, label + " no low-mark flushes");
        assertEquals(0, blocked, label + " writers blocked below high mark");
      }
    } finally {
      util.shutdownMiniCluster();
      util.cleanupTestDir();
    }
  }
}
```

**B2b. Knobs.**
- **L = `hbase.regionserver.global.memstore.size.lower.limit`,** set in the test `Configuration` before `startMiniCluster`. That is equivalent to a restart, because each run is a fresh cluster. Values: 0.3, 0.5, 0.75, unset (→ 0.95, the default path), 1.0 (low mark = high mark, boundary).
- **Fixed for all runs:** G = `hbase.regionserver.global.memstore.memory.size` = 64 MiB. This makes the low mark independent of the test JVM's heap.
- **Low marks:** 19.2 / 32 / 48 / 60.8 / 64 MiB (20,132,659 / 33,554,432 / 50,331,648 / 63,753,420 / 67,108,864 bytes; `(long)` truncation of float products may shift these by a few bytes). The test prints `low`; use the printed value.

**B2c. Workload.**
- **Writes:** one client thread writes 192 MiB of data in 4 KiB values (below the 256 KiB MSLAB max allocation) to 8 pre-split regions, round-robin by row prefix. It is paced at 8 MiB/s, which takes about 24 s per run.
- **Heap per cell:** about 4 KiB + ~150 B of key, KeyValue and skip-list-entry overhead, so roughly 1.04 × data bytes.
- **Low mark is reached:** 192 MiB of data is at least 3 × the largest low mark (64 MiB). Each run therefore crosses the low mark and goes through many flush cycles.
- **Other flush sources are disabled:**
  - per-region flush (flush size 1 GiB > anything a region accumulates, ≤ 24 MiB);
  - periodic flush (interval 0);
  - WAL-count flush (`SKIP_WAL`);
  - store-file-count exclusion (compaction disabled, so `isTooManyStoreFiles` returns false at `MemStoreFlusher.java:684-686`);
  - splits (`DisabledRegionSplitPolicy`).

**B2d. Observables and instruments.**
- **The check's left operand,** `RegionServerAccounting.getGlobalMemStoreHeapSize()`, sampled every 20 ms in-process. Recorded as the **peak**, and as the **steady-state minimum** after 2 × low mark of data has been written.
- **The right operand,** `getGlobalMemStoreLimitLowMark()`, and the high mark `getGlobalMemStoreLimit()`.
- **Flush count:** total store files in the table at the end. With compaction disabled, each flush creates exactly one file.
- **Blocked time:** `MemStoreFlusher.getUpdatesBlockedMsHighWater()`.
- **Log lines** in `hbase-server/target/surefire-reports/*-output.txt`:
  - `Flush of region … due to global heap pressure. Flush type=ABOVE_ONHEAP_LOWER_MARK`
  - `Blocking updates`
  - `globalMemStoreLimitLowMark=`
- **Not observed directly:** the real heap bytes behind the accounting, because the test JVM also hosts DFS, ZK, the master and the client. That is the cluster tier's job.

**B2e. Procedure.**
1. Build as in B2a and add the test file.
2. Run:
   ```
   cd $WORK/hbase-src && mvn -pl hbase-server test -Dhadoop.profile=3.0 -PrunLargeTests \
     -Dtest=TestLowWaterMarkCap -Dsurefire.timeout=1800 2>&1 | tee $WORK/unit.log
   ```
3. Read the results:
   ```
   grep LWCAP hbase-server/target/surefire-reports/*TestLowWaterMarkCap*-output.txt
   grep -c 'Flush type=ABOVE_ONHEAP_LOWER_MARK' hbase-server/target/surefire-reports/*TestLowWaterMarkCap*-output.txt
   ```
4. Check that no test JVM remains with `jps` (no `surefirebooter` process left). Remove `hbase-server/target/test-data`.

**B2f. Predictions** (MiB = 2^20 bytes; δ = 4 MiB, i.e. 0.5 s of writes at 8 MiB/s plus one in-flight batch).

| L | low mark | peak | steady-state min | low-mark flushes | blockedMs |
|---|---|---|---|---|---|
| 0.3 | 19.2 | 19.2 ≤ peak ≤ 23.2 | ≥ 9.6 (expect ~15–19) | most (≥ 25) | 0 |
| 0.5 | 32 | 32 ≤ peak ≤ 36 | ≥ 16 | fewer than 0.3 | 0 |
| 0.75 | 48 | 48 ≤ peak ≤ 52 | ≥ 24 | fewer | 0 |
| unset (0.95) | 60.8 | 60.8 ≤ peak ≤ 64.8 | ≥ 30.4 | fewest (≥ 3) | 0 |
| 1.0 | 64 (= high) | 64 ≤ peak ≤ 68 | — | ≥ 3, typed ABOVE_ONHEAP_HIGHER/LOWER | ≥ 0 (may be > 0) |
| control: flush size 4 MiB, L unset | 60.8 | ≤ 8 × 4 MiB × 1.04 + δ ≈ 37 | — | 0 lines with `ABOVE_ONHEAP_LOWER_MARK`; ≥ 40 per-region flushes | 0 |

**Relation:** for L < 1, peak/low ∈ [1.0, 1.0 + 4 MiB/low]. Successive peaks scale like L, so peak(0.75)/peak(0.3) ≈ 2.5 within ±15 %. The flush count falls as L rises.

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| Peaks track 19.2/32/48/60.8 MiB within +4 MiB, `ABOVE_ONHEAP_LOWER_MARK` flushes present, blockedMs = 0 | Claim supported: the low mark holds memstore heap at L·G |
| Peak far above the low mark (e.g. reaches 64 MiB for L = 0.3) with blockedMs > 0 | Claim refuted at this rate: the low mark is not holding usage, and the high mark does the work |
| Peak about the same (≈ 60–64 MiB) for every L | Claim refuted: usage does not follow the key |
| Peak < low mark for every L | Limit never reached: increase TOTAL or check that per-region flushes did not fire (count `ABOVE_ONHEAP_LOWER_MARK` lines) |
| Control run peak ≈ 37 MiB with no low-mark flushes | Instrument works: a known cap (per-region flush size) visibly moves usage |
| Control run peak ≈ 60.8 MiB | Per-region flush not working or setting not applied: the setup is suspect, so no conclusion |

**B2h. Controls.**
- **Same workload, different known cap:** the run with table flush size 4 MiB holds usage at about 8 × 4 MiB regardless of L. This shows the sampler sees a known cap and that per-region flushes really are suppressed (1 GiB) in the main runs.
- **L = 1.0:** low mark equals high mark. Usage reaches about G, which shows the sampler can read values above the lower marks, so a lower peak at lower L is not a measurement ceiling.
- **Other flush sources:** periodic, WAL and split sources are disabled (B2c). The log line types identify which path flushed.
- **Fresh mini cluster per L:** no carry-over of memstore or accounting state between runs.

### B3. Cluster tier

**B3a. Environment and build.**
- **Host:** one Linux host with ≥ 8 GB RAM and ≥ 30 GB free local disk under `$WORK`.
- **Build the distribution** from the local copy:
  ```
  cd $WORK/hbase-src
  mvn clean install -DskipTests -Dhadoop.profile=3.0
  mvn package assembly:single -DskipTests -Dhadoop.profile=3.0
  tar xzf hbase-assembly/target/hbase-2.6.7-bin.tar.gz -C $WORK && export HBASE_HOME=$WORK/hbase-2.6.7
  ```
- **Mode:** standalone, with HMaster, RegionServer and ZooKeeper in one JVM, on the local filesystem.
- **`$HBASE_HOME/conf/hbase-env.sh`:**
  ```
  export JAVA_HOME=<jdk8>
  export HBASE_HEAPSIZE=2g
  export HBASE_LOG_DIR=$WORK/logs
  export HBASE_PID_DIR=$WORK/pids
  export HBASE_OPTS="$HBASE_OPTS -XX:+UseG1GC"
  ```
- **`$HBASE_HOME/conf/hbase-site.xml`** (`WORK` written out literally):

  | key | value | why |
  |---|---|---|
  | `hbase.cluster.distributed` | `false` | standalone |
  | `hbase.rootdir` | `file://$WORK/root` | local disk |
  | `hbase.tmp.dir` | `$WORK/tmp` | local disk |
  | `hbase.zookeeper.property.dataDir` | `$WORK/zk` | local disk |
  | `hbase.unsafe.stream.capability.enforce` | `false` | local FS |
  | `hbase.regionserver.global.memstore.memory.size` | `536870912` | G = 512 MiB; 0.25 of the 2 GiB heap |
  | `hfile.block.cache.size` | `0.1` | less heap noise; 0.25 + 0.1 ≤ 0.8 passes `validateRegionServerHeapMemoryAllocation` |
  | `hbase.regionserver.optionalcacheflushinterval` | `0` | no periodic flush |
  | `hbase.regionserver.metrics.period` | `1000` | JMX refresh every 1 s |
  | `hbase.regionserver.global.memstore.size.lower.limit` | per run (B3b) | the knob |

  The MSLAB chunk pool is left at its default (`chunkpool.maxsize` 1.0, 2 MiB chunks), so that the live-heap reading reflects the peak number of chunks in use (A4).

**B3b. Knobs.**
- **L:** 0.3, 0.5, 0.75, unset (0.95), 1.0, set in `hbase-site.xml`. This needs a full restart (A1), so each run is stop → wipe `$WORK/{root,zk,tmp}` → start.
- **Low marks** with G = 512 MiB: 153.6 / 256 / 384 / 486.4 / 512 MiB.
- **Positive control:** L unset, with table `MEMSTORE_FLUSHSIZE` = 32 MiB.

**B3c. Workload.**
- **Table:** created per run in `hbase shell`:
  ```
  create 'lw', {NAME => 'f', COMPRESSION => 'NONE'}, {SPLITS => ['1','2','3','4','5','6','7'],
    MEMSTORE_FLUSHSIZE => '1073741824', COMPACTION_ENABLED => 'false',
    SPLIT_POLICY => 'org.apache.hadoop.hbase.regionserver.DisabledRegionSplitPolicy'}
  ```
  For the control, use `MEMSTORE_FLUSHSIZE => '33554432'`. Check with `describe 'lw'`.
- **Load script:** `$WORK/lw-load.rb`, run with `$HBASE_HOME/bin/hbase shell $WORK/lw-load.rb` through the normal Java client API, with environment variables `LW_TOTAL_MIB` and `LW_RATE_MIB`:
  ```ruby
  java_import org.apache.hadoop.hbase.HBaseConfiguration
  java_import org.apache.hadoop.hbase.TableName
  java_import org.apache.hadoop.hbase.client.ConnectionFactory
  java_import org.apache.hadoop.hbase.client.Put
  java_import org.apache.hadoop.hbase.client.Durability
  java_import org.apache.hadoop.hbase.util.Bytes
  total_mib = ENV['LW_TOTAL_MIB'].to_i
  rate = ENV['LW_RATE_MIB'].to_f            # MiB/s; 0 = unthrottled
  conn = ConnectionFactory.createConnection(HBaseConfiguration.create)
  tbl = conn.getTable(TableName.valueOf('lw'))
  val = Java::byte[4096].new
  fam = Bytes.toBytes('f'); qual = Bytes.toBytes('q')
  t0 = Time.now; i = 0
  (total_mib * 4).times do |b|              # batch = 64 x 4 KiB = 0.25 MiB
    lst = java.util.ArrayList.new
    64.times do
      put = Put.new(Bytes.toBytes(format('%d%012d', i % 8, i)))
      put.setDurability(Durability::SKIP_WAL)
      put.addColumn(fam, qual, val)
      lst.add(put); i += 1
    end
    tbl.put(lst)
    if rate > 0
      d = t0 + (b + 1) * 0.25 / rate - Time.now
      sleep(d) if d > 0
    end
  end
  tbl.close; conn.close
  exit
  ```
- **Sizes:** rate 8 MiB/s. Total ≈ 3 × low mark (minimum 512 MiB): 512 / 768 / 1152 / 1460 / 1536 MiB for L = 0.3 / 0.5 / 0.75 / 0.95 / 1.0, which takes 64–192 s. Control: 768 MiB. With 3 × low mark written, every run crosses the low mark and completes several flush cycles.
- **Optional extra run:** L = 0.5 with `LW_RATE_MIB=0` (unthrottled) to probe the soft-cap overshoot.

**B3d. Observables and instruments.**
- **(1) Accounted memstore heap.** Poll `curl -s 'http://localhost:16010/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=Server'` every 1 s and log `memStoreHeapSize`, `memStoreSize`, `flushQueueLength` and `updatesBlockedTime`. In standalone mode all MBeans are in the one JVM, so the master's info port serves them. `memStoreHeapSize` is the sum over stores, refreshed every metrics period. The 1 s sampling can miss a sawtooth peak by up to one flush cycle.
- **(2) Actual live heap held by memstore chunks.** Run `jcmd <pid> GC.class_histogram | awk '$4=="[B"{print $3}'`, which forces a full GC and gives live `byte[]` bytes:
  - **B0** after table creation, before writes;
  - **B1** 5 s after the load ends, before any further flush.

  With the default chunk pool, ΔB = B1 − B0 ≈ (number of 2 MiB chunks ever simultaneously in use) × 2 MiB ≈ peak memstore heap + up to 8 partial chunks (≤ 16 MiB).
- **(3) Whole heap.** `jstat -gc <pid> 1000 > $WORK/jstat-$RUN.txt`, used for context (old-generation used).
- **(4) RS log** `$WORK/logs/hbase-*-master-*.log`:
  - the `globalMemStoreLimitLowMark=` value at start;
  - the count of `Flush type=ABOVE_ONHEAP_LOWER_MARK`;
  - the count of `Blocking updates`.
- **(5) Disk:** `du -sb $WORK/root` per run.
- **Not directly observable:** which heap bytes belong to which region. Accounting versus real chunk bytes differs by the partial-chunk slack (A4).

**B3e. Procedure** (per run `RUN` ∈ {L0.3, L0.5, L0.75, Ldef, L1.0, CTRL32}, plus the optional L0.5-unthrottled run).
1. Edit the `lower.limit` property in `hbase-site.xml` for this run (delete it for Ldef/CTRL32). Then:
   ```
   rm -rf $WORK/root $WORK/zk $WORK/tmp
   $HBASE_HOME/bin/start-hbase.sh
   ```
   Wait until `echo status | hbase shell -n` reports 1 server.
2. `PID=$(jps | awk '/HMaster/{print $1}')`. Read the start line: `grep globalMemStoreLimitLowMark $WORK/logs/*master*.log | tail -1`. Check it against B3f.
3. Create the table (B3c).
4. Start the samplers in the background:
   ```
   (while :; do date +%s.%N; curl -s 'http://localhost:16010/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=Server' | grep -E '"(memStoreHeapSize|memStoreSize|flushQueueLength|updatesBlockedTime)"'; sleep 1; done) > $WORK/jmx-$RUN.txt &
   ```
   Also run `jstat -gc $PID 1000 > $WORK/jstat-$RUN.txt &`.
5. Record B0: `jcmd $PID GC.class_histogram | awk '$4=="[B"{print $3}'`.
6. Run the load: `LW_TOTAL_MIB=<per B3c> LW_RATE_MIB=8 $HBASE_HOME/bin/hbase shell $WORK/lw-load.rb`.
7. Wait 5 s, then record B1 the same way. Count the log lines from B3d (4). Run `du -sb $WORK/root`.
8. Kill the background samplers. Run `$HBASE_HOME/bin/stop-hbase.sh`, then `jps` must show no `HMaster`/`HRegionServer`.
9. Repeat for the next run.

**B3f. Predictions** (MiB; G = 512; δ = 16 MiB, i.e. 1 s flush + 1 s sample at 8 MiB/s).

| run | low mark (log) | max sampled `memStoreHeapSize` | ΔB (live chunk byte[]) | `ABOVE_ONHEAP_LOWER_MARK` lines | `Blocking updates` |
|---|---|---|---|---|---|
| L0.3 | 153.6 | 0.85·153.6 … 169.6 | 150 … 190 | most | 0 |
| L0.5 | 256 | 218 … 272 | 250 … 290 | fewer | 0 |
| L0.75 | 384 | 326 … 400 | 375 … 420 | fewer | 0 |
| Ldef (0.95) | 486.4 | 413 … 502 | 475 … 520 | fewest (≥ 2) | 0 |
| L1.0 | 512 (= high) | 435 … 528 | 500 … 545 | ≥ 2, may be typed HIGHER | may be > 0 |
| CTRL32 | 486.4 | ≈ 8 × 32 × 1.04 + δ ≈ 282 or less | ≈ 260 … 300 | 0 | 0 |
| L0.5 unthrottled (optional) | 256 | 256 … 528; above 272 shows the soft-cap overshoot | follows the sampled peak | present | > 0 only if usage reached 512 |

- **Relation:** max sampled usage and ΔB rise linearly with L for L < 1, with slope ≈ G = 512 MiB per unit L.
- **Disk:** `du` ≈ total written × ~1.05, independent of L. The low mark moves memory, not disk.

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| Sampled peaks and ΔB step 154 → 256 → 384 → 486 MiB with L, `ABOVE_ONHEAP_LOWER_MARK` flushes, no blocking | Claim supported: the low mark governs real memstore heap |
| Peaks and ΔB the same (~ G) for all L | Claim refuted: the key does not govern usage |
| Throttled run peaks well above low mark + δ, with `Blocking updates` | Claim refuted at this rate (the low mark does not keep up); report the flush throughput |
| ΔB far above the sampled peak (e.g. > 2×) | Real heap is not tracked by the accounting (chunk retention or leak): the cap holds on accounting but not on actual heap. Report as a partial refutation |
| CTRL32 holds about 260–300 MiB with no low-mark flushes | Positive control moved usage: instruments and setup are valid |
| CTRL32 reaches ~486 MiB | Per-region flush not applied, so the setup is suspect: re-check `describe 'lw'` |
| Low mark never reached (peak < 0.85·low mark) | Not confirmed: increase the total or check the load ran |

**B3h. Controls.**
- **CTRL32:** the same workload and L, but a known per-region cap binds earlier. It shows that both instruments move with a cap.
- **L1.0:** the low mark coincides with the high mark, which shows that usage can and does go higher when the lower mark is raised.
- **Fixed conditions:** G is fixed in bytes, so the heap size does not change the low mark. The block cache is small and there are no reads, which keeps `byte[]` noise low.
- **Other flush sources are switched off:** `SKIP_WAL`, periodic flush 0, splits disabled, compaction disabled.
- **ΔB baseline:** ΔB is taken against B0 from the same JVM. The JMX reading and the log low-mark line cross-check the configured value.

**B4. Risks and cleanup.**
- **Disk:**
  - Unit tier: about 1.2 GB under `hbase-server/target/test-data` (6 runs × 192 MiB plus HDFS overhead).
  - Cluster tier: about 7 GB under `$WORK/root` across runs. It is wiped between runs. With compaction disabled, store files accumulate within a run (≤ 1.6 GB).

  Everything stays on local `$WORK`, never on shared storage, and nothing is written to the shared source copy.
- **Memory:** a 2.2 GB test JVM, or a 2 GB HBase JVM plus a ~0.5 GB shell JVM.
- **Ports:** 2181, 16000/16010 and 16020/16030 for standalone. Make sure no other HBase or ZooKeeper instance on the host uses them, or move them with `hbase.zookeeper.property.clientPort`, `hbase.master.port` and `hbase.master.info.port`.
- **Cleanup:**
  - Run `stop-hbase.sh` after each run and confirm `jps` shows no `HMaster`, `HRegionServer` or `surefirebooter`.
  - `kill` the curl/jstat sampler loops.
  - At the end: `rm -rf $WORK/root $WORK/zk $WORK/tmp $WORK/hbase-src/hbase-server/target/test-data`.

## C. Sources read

- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RegionServerAccounting.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/util/MemorySizeUtil.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MemStoreFlusher.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RSRpcServices.java (reclaimMemStoreMemory call sites)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegion.java (incMemStoreSize/decrMemStoreSize, flush commit)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegionServer.java (accounting construction, chunk creator init, flusher)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HeapMemoryManager.java (tuner ranges)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/ChunkCreator.java, MemStoreLAB.java (chunk pool)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/Segment.java (heap size per cell)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MetricsRegionServerWrapperImpl.java
- hbase-hadoop-compat/src/main/java/org/apache/hadoop/hbase/regionserver/MetricsRegionServerSource.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/util/TableDescriptorChecker.java (flush size lower bound)
- hbase-common/src/main/resources/hbase-default.xml
- hbase-common/src/main/java/org/apache/hadoop/hbase/HConstants.java
- hbase-common/src/test/java/org/apache/hadoop/hbase/HBaseJupiterExtension.java
- hbase-annotations/src/test/java/org/apache/hadoop/hbase/testclassification/MediumTests.java
- hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/TestRegionServerAccounting.java, TestMemStoreFlusher.java, TestPerColumnFamilyFlush.java (test style)
- hbase-mapreduce/src/test/java/org/apache/hadoop/hbase/PerformanceEvaluation.java (options; not used, since it has no rate limit)
- pom.xml (surefire Xmx, groups, profiles)
- conf/hbase-env.sh, conf/hbase-site.xml
- https://hbase.apache.org/book.html#hbase_default_configurations

## D. Stage-4 feedback

none yet

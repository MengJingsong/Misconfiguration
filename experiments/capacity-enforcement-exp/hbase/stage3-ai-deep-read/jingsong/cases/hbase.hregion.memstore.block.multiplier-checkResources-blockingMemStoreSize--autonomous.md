# hbase.hregion.memstore.block.multiplier — verification solution  <!-- file: cases/hbase.hregion.memstore.block.multiplier-checkResources-blockingMemStoreSize--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | [`HRegion.java:942`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegion.java#L942) in `setHTableSpecificConf()`. The given line is not an if statement but the assignment `this.blockingMemStoreSize = this.memstoreFlushSize * mult;` that computes the limit. The check that enforces it is in `checkResources()`: [`HRegion.java:5113`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegion.java#L5113) `if (mss.getHeapSize() + mss.getOffHeapSize() > this.blockingMemStoreSize)`. The file name uses `checkResources` as `[function]` and `blockingMemStoreSize` as `[operand]` (the main enforcement point). |
| Pinned source | `rel/2.6.7` |
| Session / date | agent, 2026-12-07 |
| Estimate | `positive`. The multiplier sets the per-region memstore cap `blockingMemStoreSize = flushSize × multiplier`. Every client write path (put, delete, append, increment, checkAndMutate, batch, mutateRow) calls `checkResources()`, which throws `RegionTooBusyException` once the region's memstore heap+off-heap accounting goes over that value. So a region's memstore (RegionServer heap) stays at or below that value, give or take the writes already past the check. |
| Ground | — |

## A. Constraint trace

**A1. The constraint.**
- Name: `hbase.hregion.memstore.block.multiplier`. Kind: configuration key (an integer multiplier with no unit).
- Declared as `HConstants.HREGION_MEMSTORE_BLOCK_MULTIPLIER` at [`HConstants.java:473-474`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-common/src/main/java/org/apache/hadoop/hbase/HConstants.java#L473-L474). It is registered through `ConfigKey.INT(..., v -> v > 0)`.
- Default: `DEFAULT_HREGION_MEMSTORE_BLOCK_MULTIPLIER = 4` (`HConstants.java:479`). `hbase-default.xml:759-768` also gives `4`, so the Java constant and the XML agree and the default is 4.
- The limit is derived from two values. The cap is `blockingMemStoreSize` (bytes) = `memstoreFlushSize × multiplier` (`HRegion.java:940-942`). The flush-size operand comes from:
  - the table attribute `MEMSTORE_FLUSHSIZE` (`TableDescriptorBuilder.getMemStoreFlushSize`, `TableDescriptorBuilder.java:1056-1057`, -1 if unset; `HRegion.java:933`), or else
  - the key `hbase.hregion.memstore.flush.size` (`HConstants.HREGION_MEMSTORE_FLUSH_SIZE`, `HConstants.java:482-483`; default `TableDescriptorBuilder.DEFAULT_MEMSTORE_FLUSH_SIZE` = 128 MiB at `TableDescriptorBuilder.java:229`; `hbase-default.xml:723-724` = 134217728). The two flush-size defaults agree (`HRegion.java:935-937`).
- Default cap: 4 × 128 MiB = 512 MiB per region.
- The multiplier is the primary knob because its only job is setting this cap. The flush size also drives flushing.
- How it is set:
  - Through `hbase-site.xml` on the RegionServer.
  - Per table, through the table's `CONFIGURATION` map (`alter 't', CONFIGURATION => {'hbase.hregion.memstore.block.multiplier' => '8'}`). This works because the region's `conf` is a `CompoundConfiguration` of the server conf plus the table descriptor values (`HRegion.java:795`).
- When a change takes effect: the value is read only in `setHTableSpecificConf()`, called from the `HRegion` constructor (`HRegion.java:842`). It applies when a region opens (after a RegionServer restart, or a region reopen triggered by `alter`, `move`, disable/enable).
  - `HRegion.onConfigurationChange` (`HRegion.java:8527-8540`) does not recompute it, so `update_config` alone does not change the cap of open regions.
- Validation: `v > 0` is checked only in the master's `TableDescriptorChecker.sanityCheck` (`TableDescriptorChecker.java:89`, `ConfigKey.validate` at `ConfigKey.java:129-136`). The region constructor does not validate it, so a value ≤ 0 in the RegionServer's own `hbase-site.xml` reaches `HRegion`.
- Read by: the RegionServer process (the HRegion of each user region).

**A2. What it caps.**
- The resource: the in-memory write buffer (memstore) of one region, on the RegionServer's heap. Off-heap is included if an off-heap MSLAB is configured, which is not the default.
- The compared quantity: `memStoreSizing.getMemStoreSize()`'s `getHeapSize() + getOffHeapSize()` (`HRegion.java:5112-5113`), summed over all stores of the region. It includes snapshots being flushed until the flush commits.
- Heap size per cell is the cell's `heapSize()` plus the skip-list index entry (`Segment.heapSizeChange`, `Segment.java:346-361`). This is somewhat larger than the raw data size (`dataSize`) that the `memStoreSize` metric reports.

**A3. Mechanism.**
1. At region construction, `setHTableSpecificConf()` (`HRegion.java:929-943`) computes `memstoreFlushSize` (table attribute, else conf) and then `blockingMemStoreSize = memstoreFlushSize * mult` ([`HRegion.java:942`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegion.java#L942)). The field is declared at `HRegion.java:706`.
2. Every write entry point calls `checkResources()` before taking region or row locks:
   - `delete` (`HRegion.java:3202`), `put` (`:3294`)
   - `batchMutate` once per mini-batch, inside its loop (`:4592`)
   - `checkAndMutate` (`:4856`), `processRowsWithLocks` (`:7686`), `append` (`:7896`), `increment` (`:7915`)
3. `checkResources()` (`HRegion.java:5106-5131`):
   - It returns at once for the meta region (`:5108-5110`).
   - The check is the if statement at [`HRegion.java:5113`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegion.java#L5113): `if (mss.getHeapSize() + mss.getOffHeapSize() > this.blockingMemStoreSize)`.
   - If true, it increments `blockedRequestsCount` (`:5114`, exported as RS metric `blockedRequestCount`), calls `requestFlush()` (`:5115`), and throws `RegionTooBusyException("Over memstore limit=<humanSize(blockingMemStoreSize)>, regionName=..., server=...")` (`:5125-5129`). It also logs WARN "Region is too busy due to exceeding memstore size limit." The write is rejected and nothing is added to the memstore. The client retries with backoff.
   - If false, the write proceeds. After it is applied, `region.incMemStoreSize` (`:3431`, `:1343-1350`) grows both the region and the global accounting.
4. Memstore usage comes back down only through a flush. `requestFlush()` (`:8619-8642`) hands the region to `MemStoreFlusher` and does nothing when `rsServices == null` (`:8620-8622`), for example for a region opened directly in a test.
5. Overshoot paths:
   - The check happens before the write ("rough", as the comment at `:3290-3293` says). So up to one in-flight call per RPC handler can pass the check while the region is just under the cap and then land above it. A single `batchMutate` mini-batch can hold up to `hbase.regionserver.minibatch.size` = 20000 operations (`:251`), bounded by the RPC request size. The worst-case overshoot is about (handlers in flight) × (one mini-batch's heap).
   - With one serial writer, the overshoot is at most one mutation's heap delta, because the write that crosses the cap is accepted (strict `>`).
6. Bypasses:
   - The meta region is exempt (`:5108`).
   - Replay of recovered edits at region open does not call `checkResources()`; it flushes on `isFlushSize` instead (`:5569-5570`).
   - Bulk-loaded HFiles go straight to disk and never touch the memstore.
   - A multiplier ≤ 0 set server-side (not validated, A1) makes the cap ≤ 0, so every write after the first is rejected.

**A4. Other consumers.**
- The global memstore limit `hbase.regionserver.global.memstore.size`:
  - default 0.4 of heap (`MemorySizeUtil.java:39,53`)
  - enforced by `MemStoreFlusher.reclaimMemStoreMemory()`, which blocks RPC handlers (`RSRpcServices.java:672,1069,1235,3018`)
  - It caps the sum over all regions. The per-region cap here does not bound the RegionServer total: N regions can hold N × `blockingMemStoreSize` until the global limit binds.
- MSLAB chunks (2 MiB, `MemStoreLAB.java:54`): the partly used tail of the current chunk, and chunks kept in the chunk pool after flush (`hbase.hregion.memstore.chunkpool.maxsize`, default 1.0, `MemStoreLAB.java:62-65`). Neither is in the region's accounting.
- Other heap users: block cache, RPC call buffers and queues, WAL buffers, scanner results.
- Flushing is also delayed by the store-file limit (`hbase.hstore.blockingStoreFiles`, `HStore.java:139-145,2133-2135`; `MemStoreFlusher.flushRegion` delays up to `hbase.hstore.blockingWaitTime`, `MemStoreFlusher.java:564-597`). This is what lets a region's memstore climb from the flush size to the blocking size. The B3 workload uses it.
- `StoreHotnessProtector` (`hbase.region.store.parallel.put.limit`, default 0 = off, `StoreHotnessProtector.java:71-75`) is a separate concurrency limit.

**A5. Evidence beyond the source.**
- The `hbase-default.xml:759-768` description: "Block updates if memstore has hbase.hregion.memstore.block.multiplier times hbase.hregion.memstore.flush.size bytes … Without an upper-bound, memstore fills … or worse, we OOME."
- The in-tree test `hbase-server/src/test/java/org/apache/hadoop/hbase/client/ClientPushbackTestBase.java:70-74` sets the multiplier for client-pushback tests.
- No external documentation or JIRA was relied on.

## B. Verification solution

**B1. Claim under test.**
- For a user-table region, the memstore heap+off-heap accounting, and the RegionServer heap it represents, does not exceed `blockingMemStoreSize = flushSize × hbase.hregion.memstore.block.multiplier` by more than the writes in flight at the moment of crossing.
- At that point further writes are rejected with `RegionTooBusyException("Over memstore limit=…")` until a flush reduces usage.
- The plateau scales linearly with the multiplier at fixed flush size, and depends only on the product.

### B2. Unit tier

**B2a. Environment and build.**

> **[A1, stage-4 audit 2026-12-10]** Runbook as run. The source copy is made with the stage-4 `copy-source.sh` into `/mydata/jingsong-s4-hbase/<stem>-run1/src` on the node, and **no `mvn install`** is run from it: the node's `~/.m2` already holds every `2.6.7` module from the node build (environment.md §3), and a case copy must never be installed. The test class is the harness copy `TestBlockingMemStoreSizeCap.java` (the B2e class with A1–A3 marked). It also sets `hbase.unsafe.stream.capability.enforce=false` on the region's `Configuration`, because `createRegionAndWAL` on the nodes' local filesystem otherwise fails with `StreamLacksCapabilityException: hflush` (order 71). The puts use SKIP_WAL, so nothing measured depends on the WAL. Run: `mvn -B -pl hbase-server test -Dtest=TestBlockingMemStoreSizeCap -Dhadoop.profile=3.0 -DfailIfNoTests=false -Dsurefire.failIfNoSpecifiedTests=false -Dsurefire.firstPartForkCount=1 -Dsurefire.secondPartForkCount=1`. There is no `-DargLine`, so the JVM gets the module's `hbase-surefire.argLine`. Script: `harness/unit-run.sh`.

- JDK 8 and Maven ≥ 3.5 on Linux.
- Copy the tag tree to local disk, never building in the shared copy:
  ```
  WORK=/mydata/$USER/hbase-o75 ; mkdir -p $WORK
  rsync -a ~/hbase-2.6.7/ $WORK/hbase-src/
  ```
- Add the test file `$WORK/hbase-src/hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/TestBlockingMemStoreSizeCap.java` (code in B2e).
- Build:
  ```
  cd $WORK/hbase-src
  mvn -pl hbase-server -am install -DskipTests -Dhadoop.profile=3.0
  ```
- JVM: surefire defaults are enough. The test holds at most ~16 MiB of memstore.
- Test data goes under `hbase-server/target/test-data/` in the copy.

**B2b. Knobs.**

> **[A3, stage-4 audit 2026-12-10]** The case list and the thread count are read from `-Dprobe.cases` (default `1:1,1:2,1:4,1:8,2:4,1:0`, F in MiB) and `-Dprobe.threads` (default 8). The defaults are the values above. Only the pre-freeze instchecks use other values (`1:1,1:0` and `1:1,1:2,2:1,1:0` with 2 threads). Each CAPROW line also prints `h0` (the region's accounting right after open, before any put), `flushRead` (`getMemStoreFlushSize()`) and, for the concurrent case, `batchesOk`. All CAPROW fields are printed before any assertion. Ratios and bands are checked by `harness/analyze_unit.py` (B5), not by JUnit.

- Set on the `Configuration` passed to the region, with no table attribute: `hbase.hregion.memstore.flush.size` (F) and `hbase.hregion.memstore.block.multiplier` (m).
- Single-writer cases (F, m):
  - (1 MiB, 1), (1 MiB, 2), (1 MiB, 4), (1 MiB, 8): a linear sweep of the multiplier.
  - (2 MiB, 4): same product as (1 MiB, 8). Shows that only F × m matters.
  - (1 MiB, 0): edge case, a non-positive value that bypasses validation on the region path.
- One concurrent case: F = 1 MiB, m = 4, 8 threads × 100-put batches. Measures the in-flight overshoot.
- The region is created with no `RegionServerServices`. `requestFlush()` is then a no-op (`HRegion.java:8620-8622`), so nothing drains the memstore and the check is the only thing that stops growth.

**B2c. Workload.**
- Each put: distinct row `row%09d`, family `f`, qualifier `q`, a 1024-byte value, `Durability.SKIP_WAL` (the WAL is not part of the check).
- One put is about 1058 bytes of KeyValue, plus cell overhead and a skip-list index entry, so h ≈ 1.1–1.3 KiB of heap accounting.
- To reach B = F × m takes about B / h puts: ≈ 870 for 1 MiB, ≈ 7000 for 8 MiB. The loop cap of 200000 puts is far above that.
- After the first rejection: 100 more puts, all of which must be rejected, then `flush(true)` and one more put.

**B2d. Observables and instruments.**
- `r.getMemStoreHeapSize() + r.getMemStoreOffHeapSize()` (`HRegion.java:1411,1416`). This is exactly the left side of the check. It is read before and after every put.
- The `RegionTooBusyException` message, which carries `humanSize(B)`, so B can be read from it.
- `r.getMemStoreFlushSize()`.
- Output: lines prefixed `CAPROW`, written to `hbase-server/target/surefire-reports/org.apache.hadoop.hbase.regionserver.TestBlockingMemStoreSizeCap-output.txt`.
- Not observable here: the real JVM heap. The cluster tier covers that.

**B2e. Procedure.**
1. Write the test file:
```java
package org.apache.hadoop.hbase.regionserver;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.io.IOException;
import java.util.ArrayList;
import java.util.List;
import java.util.Random;
import java.util.concurrent.atomic.AtomicLong;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.HBaseTestingUtility;
import org.apache.hadoop.hbase.HConstants;
import org.apache.hadoop.hbase.RegionTooBusyException;
import org.apache.hadoop.hbase.TableName;
import org.apache.hadoop.hbase.client.ColumnFamilyDescriptorBuilder;
import org.apache.hadoop.hbase.client.Durability;
import org.apache.hadoop.hbase.client.Mutation;
import org.apache.hadoop.hbase.client.Put;
import org.apache.hadoop.hbase.client.RegionInfo;
import org.apache.hadoop.hbase.client.RegionInfoBuilder;
import org.apache.hadoop.hbase.client.TableDescriptor;
import org.apache.hadoop.hbase.client.TableDescriptorBuilder;
import org.apache.hadoop.hbase.testclassification.MediumTests;
import org.apache.hadoop.hbase.testclassification.RegionServerTests;
import org.apache.hadoop.hbase.util.Bytes;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

@Tag(RegionServerTests.TAG)
@Tag(MediumTests.TAG)
public class TestBlockingMemStoreSizeCap {
  private static final HBaseTestingUtility UTIL = new HBaseTestingUtility();
  private static final byte[] FAM = Bytes.toBytes("f");
  private static final byte[] Q = Bytes.toBytes("q");
  private static final long MB = 1024L * 1024L;

  private static long heap(HRegion r) {
    return r.getMemStoreHeapSize() + r.getMemStoreOffHeapSize();
  }

  private static Put put(String row, byte[] v) {
    Put p = new Put(Bytes.toBytes(row));
    p.addColumn(FAM, Q, v);
    p.setDurability(Durability.SKIP_WAL);
    return p;
  }

  private HRegion open(long flush, long mult, String name) throws IOException {
    Configuration conf = new Configuration(UTIL.getConfiguration());
    conf.setLong(HConstants.HREGION_MEMSTORE_FLUSH_SIZE, flush);
    conf.setLong(HConstants.HREGION_MEMSTORE_BLOCK_MULTIPLIER, mult);
    TableName tn = TableName.valueOf(name);
    TableDescriptor td = TableDescriptorBuilder.newBuilder(tn)
      .setColumnFamily(ColumnFamilyDescriptorBuilder.of(FAM)).build();
    RegionInfo ri = RegionInfoBuilder.newBuilder(tn).build();
    HRegion r = HBaseTestingUtility.createRegionAndWAL(ri, UTIL.getDataTestDir(name), conf, td);
    assertNull(r.getRegionServerServices()); // no flusher: requestFlush() is a no-op
    assertEquals(flush, r.getMemStoreFlushSize());
    return r;
  }

  @Test
  public void sweepSingleWriter() throws Exception {
    long[][] cases = { { MB, 1 }, { MB, 2 }, { MB, 4 }, { MB, 8 }, { 2 * MB, 4 }, { MB, 0 } };
    byte[] v = new byte[1024];
    new Random(42).nextBytes(v);
    for (long[] c : cases) {
      long flush = c[0], mult = c[1], b = flush * mult;
      HRegion r = open(flush, mult, "cap_s_" + flush + "_" + mult);
      try {
        long accepted = 0, lastDelta = 0;
        String msg = null;
        int i = 0;
        while (i < 200_000) {
          long before = heap(r);
          try {
            r.put(put(String.format("row%09d", i), v));
          } catch (RegionTooBusyException e) {
            msg = e.getMessage();
            break;
          }
          lastDelta = heap(r) - before;
          accepted++;
          i++;
        }
        long hFinal = heap(r);
        int rejected = 0;
        for (int k = 0; k < 100; k++) {
          try {
            r.put(put(String.format("row%09d", i + 1 + k), v));
          } catch (RegionTooBusyException e) {
            rejected++;
          }
        }
        long hAfterRejects = heap(r);
        r.flush(true);
        long hAfterFlush = heap(r);
        boolean acceptedAfterFlush = true;
        try {
          r.put(put("after-flush", v));
        } catch (RegionTooBusyException e) {
          acceptedAfterFlush = false;
        }
        System.out.println(String.format(
          "CAPROW mode=single flush=%d mult=%d B=%d accepted=%d lastDelta=%d hFinal=%d over=%d"
            + " rejected=%d/100 hAfterRejects=%d hAfterFlush=%d acceptedAfterFlush=%b msg=%s",
          flush, mult, b, accepted, lastDelta, hFinal, hFinal - b, rejected, hAfterRejects,
          hAfterFlush, acceptedAfterFlush, msg));
        assertNotNull(msg, "never rejected");
        assertTrue(hFinal > b, "rejected below the cap");
        assertTrue(hFinal - lastDelta <= b, "accepted a write while already over the cap");
        assertEquals(100, rejected);
        assertEquals(hFinal, hAfterRejects);
        assertTrue(acceptedAfterFlush);
      } finally {
        HBaseTestingUtility.closeRegionAndWAL(r);
      }
    }
  }

  @Test
  public void concurrentBatches() throws Exception {
    final long flush = MB, mult = 4, b = flush * mult;
    final int threads = 8, batch = 100;
    final HRegion r = open(flush, mult, "cap_c");
    final byte[] v = new byte[1024];
    new Random(7).nextBytes(v);
    final AtomicLong busy = new AtomicLong();
    try {
      List<Thread> ts = new ArrayList<>();
      for (int t = 0; t < threads; t++) {
        final int tid = t;
        Thread th = new Thread(() -> {
          for (int n = 0;; n++) {
            Mutation[] ms = new Mutation[batch];
            for (int k = 0; k < batch; k++) {
              ms[k] = put(String.format("t%02d-%09d", tid, n * batch + k), v);
            }
            try {
              r.batchMutate(ms);
            } catch (RegionTooBusyException e) {
              busy.incrementAndGet();
              return;
            } catch (IOException e) {
              throw new RuntimeException(e);
            }
          }
        });
        ts.add(th);
        th.start();
      }
      for (Thread th : ts) {
        th.join(120_000);
      }
      long hFinal = heap(r);
      System.out.println(String.format(
        "CAPROW mode=concurrent threads=%d batch=%d B=%d hFinal=%d over=%d busyThreads=%d",
        threads, batch, b, hFinal, hFinal - b, busy.get()));
      assertEquals(threads, busy.get());
      assertTrue(hFinal > b);
    } finally {
      HBaseTestingUtility.closeRegionAndWAL(r);
    }
  }
}
```
2. Run the test:
   ```
   cd $WORK/hbase-src
   mvn -pl hbase-server test -Dtest=TestBlockingMemStoreSizeCap -Dhadoop.profile=3.0 -Dsurefire.failIfNoSpecifiedTests=false
   ```
3. Collect the results:
   ```
   grep CAPROW hbase-server/target/surefire-reports/*TestBlockingMemStoreSizeCap-output.txt
   ```
   Record one row per case.
4. Check that no test JVM is left running: `jps | grep -i surefire` must print nothing.

**B2f. Predictions.**

> **[A2, stage-4 audit 2026-12-10]** Source correction, made before any reading. The region's accounting does not start at 0. `AbstractMemStore.resetActive` (AbstractMemStore.java:89-100) adds the new active segment's `MutableSegment.DEEP_OVERHEAD` to the region through `RegionServicesForStores.addMemStoreSize` → `HRegion.incMemStoreSize`. So right after open, `heap(r)` = h0 = one `MutableSegment.DEEP_OVERHEAD` per store (a few hundred bytes, < h). This holds with or without RegionServerServices. With a constant per-put delta h, accepted = ⌊(B − h0)/h⌋ + 1 and hFinal = h0 + accepted·h, which is still in (B, B + h]. After `flush(true)` the snapshot's size is subtracted and a fresh active segment's overhead is added (DefaultMemStore.snapshot, MutableSegment.java:44-50), so **hAfterFlush = h0** ("≈ 0" below means < h). **The m = 0 row is wrong as filed**: B = 0 < h0, so `checkResources` rejects the **first** put. The corrected row is accepted = **0**, hFinal = h0, message `Over memstore limit=0`, rejected 100/100, and **acceptedAfterFlush = false**, because a flush cannot bring the accounting below h0 > 0. A cap ≤ 0 therefore blocks every write. The harness test asserts this for m = 0 instead of the filed `hFinal − lastDelta ≤ B` and `acceptedAfterFlush`, which would fail by construction. The B2g row "m=0 row accepts more than 1 put" is read with this correction: more than 0 puts accepted at m = 0 means the arithmetic differs.

h is the per-put heap delta (`lastDelta`), expected 1100–1300 bytes and constant across cases.

| F, m | B (bytes) | msg limit | accepted puts | hFinal |
|---|---|---|---|---|
| 1 MiB, 1 | 1048576 | `1.0 M` | ≈ B/h (≈ 800–950) | in (B, B + h] |
| 1 MiB, 2 | 2097152 | `2.0 M` | ≈ 1600–1900 | in (B, B + h] |
| 1 MiB, 4 | 4194304 | `4.0 M` | ≈ 3200–3800 | in (B, B + h] |
| 1 MiB, 8 | 8388608 | `8.0 M` | ≈ 6500–7600 | in (B, B + h] |
| 2 MiB, 4 | 8388608 | `8.0 M` | same as (1 MiB, 8) to within 1 put | in (B, B + h] |
| 1 MiB, 0 | 0 | `0` (humanSize of 0) | exactly 1 | = h |

- In every single-writer case:
  - `rejected=100/100`
  - `hAfterRejects == hFinal`
  - `hAfterFlush` ≈ 0
  - `acceptedAfterFlush=true`
- Accepted puts double with m (ratio 2.0 ± 0.01 between successive m).
- Concurrent case:
  - `busyThreads=8`
  - `hFinal` in (4 MiB, 4 MiB + 8 × 100 × h], i.e. overshoot ≤ ≈ 1.0 MiB
  - Typical overshoot is less, because threads do not all pass the check at the same instant.

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| hFinal in (B, B+h], all 100 extra puts rejected, accepted count ∝ m | Claim confirmed at the operand level: the check caps the region memstore at F × m |
| (2 MiB, 4) row equals (1 MiB, 8) row | Only the product F × m matters, as traced at `HRegion.java:942` |
| No `RegionTooBusyException` within 200000 puts (≈ 230 MiB) | Claim wrong: the check does not bind, or the value is not read as traced |
| hFinal − lastDelta > B (a write accepted while already over) | Claim wrong about the check's strict-`>` gate (single writer) |
| hFinal grows during the 100 extra puts | Claim wrong: rejected writes still reach the memstore |
| Accepted count does not scale with m | Claim wrong: the multiplier is not the governing value |
| Concurrent overshoot > 8 × 100 × h | Overshoot model wrong (more in flight than the call count) |
| m=0 row accepts more than 1 put | The region does read the value but the arithmetic differs; recheck A3 |

**B2h. Controls.**
- `assertEquals(flush, r.getMemStoreFlushSize())` confirms that F was read as set.
- The region has no RS services, so no flush can lower usage and no global memstore limit or flusher interferes. The only limiter is the check.
- After `flush(true)`, writes are accepted again. This shows the rejection depends on current memstore size and not on a count or state.
- The two cases with the same product separate "product" from "multiplier alone".

### B3. Cluster tier

**B3a. Environment and build.**

> **[A4, stage-4 audit 2026-12-10]** Runbook as run. No rebuild: the node's distribution was built from the same tag with `-Dhadoop.profile=3.0` (environment.md §3) and is copied into the run folder (`$R/hbase`). Each run (arm) gets a fresh folder `$R/cluster/<phase>/<arm>/` with its own `conf`, `logs`, `pids`, `root`, `wal`, `tmp` and `zk`, which replaces B3e step 10's `rm -rf`. `hbase-site.xml` is the B3a file with literal paths. Instead of editing `hbase-env.sh`, the run exports `HBASE_CONF_DIR`, `HBASE_LOG_DIR`, `HBASE_PID_DIR`, `HBASE_HEAPSIZE=1G`, `HBASE_MANAGES_ZK=true` and `HBASE_REGIONSERVER_OPTS="-Xms2g -Xmx2g -XX:+UseG1GC"`, plus **`HBASE_OPTS=-XX:+UseG1GC`**. On JDK 8 `bin/hbase` adds `-XX:+UseConcMarkSweepGC` when `HBASE_OPTS` is unset, and that would conflict with the RegionServer's G1 flag. **Daemons are started with `hbase-daemon.sh start zookeeper|master|regionserver`** and stopped with `hbase master stop --shutDownCluster` plus `hbase-daemon.sh stop zookeeper`, waiting for each JVM pid to exit. `start-hbase.sh`/`stop-hbase.sh` ssh to localhost in pseudo-distributed mode, and that fails on the nodes (environment.md §4). Readiness is the master log line `Master has completed initialization`, and the create script prints `status`. Script: `harness/cluster-run.sh <phase> <arm> <duration>`, with arms m2, m4, m8, pc (product control) and ns (no-stall control), run in the B3e order.

- One Linux host, at least 8 GB RAM and at least 10 GB free local disk. Pseudo-distributed HBase on the local filesystem:
  - one HMaster
  - one HRegionServer
  - one HBase-managed ZooKeeper (HQuorumPeer)
  - all separate JVMs, so the RegionServer heap is measured alone
- JDK 8 (or 11).
- Build in the local copy from B2a:
  ```
  cd $WORK/hbase-src
  mvn clean install -DskipTests -Dhadoop.profile=3.0
  mvn package assembly:single -DskipTests -Dhadoop.profile=3.0
  RUN=/mydata/$USER/hbase-o75-run      # local disk; check: df -h /mydata
  mkdir -p $RUN/{root,wal,tmp,zk,logs,pids}
  tar xzf hbase-assembly/target/hbase-2.6.7-bin.tar.gz -C $RUN
  H=$RUN/hbase-2.6.7
  ```
- `$H/conf/hbase-env.sh`, appended:
  ```
  export JAVA_HOME=<jdk8 home>
  export HBASE_HEAPSIZE=1G
  export HBASE_REGIONSERVER_OPTS="-Xms2g -Xmx2g -XX:+UseG1GC"
  export HBASE_LOG_DIR=<RUN>/logs
  export HBASE_PID_DIR=<RUN>/pids
  export HBASE_MANAGES_ZK=true
  ```
  `bin/hbase` puts `HBASE_REGIONSERVER_OPTS` after the `HBASE_HEAPSIZE` `-Xmx` (`bin/hbase:642,897`), so the RegionServer gets 2 GiB.
- `$H/conf/hbase-site.xml` (replace the whole file; `<RUN>` written out literally):
  ```xml
  <configuration>
    <property><name>hbase.cluster.distributed</name><value>true</value></property>
    <property><name>hbase.rootdir</name><value>file://<RUN>/root</value></property>
    <property><name>hbase.wal.dir</name><value>file://<RUN>/wal</value></property>
    <property><name>hbase.tmp.dir</name><value><RUN>/tmp</value></property>
    <property><name>hbase.zookeeper.quorum</name><value>localhost</value></property>
    <property><name>hbase.zookeeper.property.dataDir</name><value><RUN>/zk</value></property>
    <property><name>hbase.unsafe.stream.capability.enforce</name><value>false</value></property>
    <!-- knob (B3b) -->
    <property><name>hbase.hregion.memstore.block.multiplier</name><value>2</value></property>
    <!-- stall memstore flushes so the memstore climbs from F to F*m (A4) -->
    <property><name>hbase.hstore.blockingStoreFiles</name><value>1</value></property>
    <property><name>hbase.hstore.blockingWaitTime</name><value>900000</value></property>
    <property><name>hbase.regionserver.compaction.enabled</name><value>false</value></property>
  </configuration>
  ```
- How the flush stall works:
  - With more than 1 store file, `MemStoreFlusher.flushRegion` requeues the region's flush every 9 s for up to 900 s (`MemStoreFlusher.java:564-597`, `HStore.java:2133-2135`).
  - Compaction is off, so the file count stays at 2. The check at `MemStoreFlusher.java:684` exempts tables with compaction disabled, so it must be the RegionServer switch and not the table attribute.
  - `DisabledRegionSplitPolicy` on the table stops the split that the flusher would request.
- Global memstore limit: 0.4 × 2 GiB ≈ 819 MiB, far above the largest B (64 MiB), so it does not bind.

**B3b. Knobs.**
- Table `blk`: `MEMSTORE_FLUSHSIZE` = 8388608 (8 MiB, above the 1 MiB sanity floor in `TableDescriptorChecker.java:111-123`).
- Multiplier m ∈ {2, 4, 8}, so B = 16, 32, 64 MiB. Set in `hbase-site.xml`, with a full restart (`stop-hbase.sh` / `start-hbase.sh`) between values, because the value is read only at region open (A1).
- Product control: `MEMSTORE_FLUSHSIZE` = 4194304 with m = 4 (B = 16 MiB, same as 8 MiB × 2).
- No-stall control: m = 2 with `hbase.hstore.blockingStoreFiles` = 16 and compaction enabled (both lines removed).
- Optional online variant, with no daemon restart: `alter 'blk', CONFIGURATION => {'hbase.hregion.memstore.block.multiplier' => '<m>'}` (the region reopens). Use it only as a cross-check of the site-file results.

**B3c. Workload.**

> **[A5, stage-4 audit 2026-12-10]** The writer below runs as `hbase shell -n writer.rb` (`harness/writer.rb`) instead of `hbase org.jruby.Main`. The shell is the same JRuby, and its classpath is the one the shell uses. Its arguments come from the environment (TABLE, DURATION = 300, MAXPUTS and PREFIX, used only by the warm-up). Added output: a `START` line, and a `FIRSTBUSY epoch=… t=… ok=… Over memstore limit=…` line printed at the moment of the first rejection, from which the harness times the plateau readings. stdout is unbuffered. The put loop, the client settings, the retry-same-row rule and the `RESULT` line are as filed. Parsers match only lines that start with `START `/`FIRSTBUSY `/`RESULT `, because `hbase shell -n` echoes source lines with an `hbase:NNN:0>` prefix.

- Writer script `$RUN/writer.rb`, run with `$H/bin/hbase org.jruby.Main $RUN/writer.rb 300` (JRuby is on the classpath for `org.jruby.Main`, `bin/hbase:472`). It is single-threaded and does synchronous single-row puts of a 1 KiB value. It retries the same row after a rejection, logs the first rejection, and runs for 300 s.
```ruby
java_import org.apache.hadoop.hbase.HBaseConfiguration
java_import org.apache.hadoop.hbase.client.ConnectionFactory
java_import org.apache.hadoop.hbase.client.Put
java_import org.apache.hadoop.hbase.TableName
java_import org.apache.hadoop.hbase.util.Bytes
conf = HBaseConfiguration.create
conf.setInt("hbase.client.retries.number", 2)
conf.setLong("hbase.client.pause", 100)
conf.setInt("hbase.client.operation.timeout", 10000)
conn = ConnectionFactory.createConnection(conf)
t = conn.getTable(TableName.valueOf("blk"))
fam = Bytes.toBytes("f"); q = Bytes.toBytes("q")
val = Java::byte[1024].new
java.util.Random.new(42).nextBytes(val)
duration = (ARGV[0] || "300").to_i
start = Time.now; ok = 0; busy = 0; other = 0; first_busy = nil; i = 0
while Time.now - start < duration
  p = Put.new(Bytes.toBytes(format("row%09d", i)))
  p.addColumn(fam, q, val)
  begin
    t.put(p); ok += 1; i += 1
  rescue java.io.IOException => e
    s = ""; c = e
    while c; s << c.to_s << " | "; c = c.getCause; end
    if s.include?("Over memstore limit")
      busy += 1
      first_busy ||= [(Time.now - start).round(1), ok, s[/Over memstore limit=[^,]*/]]
    else
      other += 1; puts "OTHER #{s[0, 300]}"
    end
    sleep 0.5
  end
  puts "PROGRESS t=#{(Time.now - start).round} ok=#{ok} busy=#{busy}" if (ok + busy) % 2000 == 0
end
puts "RESULT ok=#{ok} busy=#{busy} other=#{other} first_busy=#{first_busy.inspect}"
t.close; conn.close
```
- Arithmetic: h ≈ 1.15 KiB, so B = 64 MiB is reached after ≈ 58000 puts. Single-thread JRuby puts run at roughly 1000–5000/s, so that takes 12–60 s, well inside 300 s. The flush stall (900 s) outlasts writer plus sampling (≤ 420 s from the first flush request).
- Seeding before the writer (to create 2 store files):

> **[A6, stage-4 audit 2026-12-10]** **Discarded warm-up arm** (lessons of orders 7 and 26), run before the seeding. The same writer puts 1,500 rows into a second table `wu` (one family `f`, `DisabledRegionSplitPolicy`, default flush size), then `flush 'wu'`. This exercises the RegionServer's write path, RPC and MSLAB code before any baseline. `wu` is not used again. Seeding is then done as filed (two rounds of 100 puts + `flush 'blk'`, 3 s apart), and the run checks 2 store files. The baseline is two `live-heap` readings 10 s apart after the seeding (A7). The **second** one is the baseline, and both are recorded.

  ```
  for i in 0..99; put 'blk', "seed#{i}", 'f:q', 'x'; end
  flush 'blk'
  ```
  Run the loop and flush twice. Admin flush calls the region flush directly, not the delayed queue.

**B3d. Observables and instruments.**

> **[A7, stage-4 audit 2026-12-10]** Instruments as run, from measure-lib (`harness/measure-lib.version`). **Live heap** = `jvm.py live-heap <RS pid>`: the `jcmd GC.class_histogram` Total after `GC.run` + finalization, in exact bytes of live objects after a full GC. It is TLAB-free and replaces `jcmd GC.run; jstat -gc` (orders 16 and 26: eden/TLAB residue broke frozen bands). The local JMX agent is started (`jvm.py jmx`) before the baseline. **Region memstore** = the per-region `memStoreHeapSize` from `/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=Regions` (`jvm.py http-jmx`; key `Namespace_default_table_blk_region_<enc>_metric_memStoreHeapSize`, the sum of the stores' heap sizes = the left side of the check). It is exact bytes but refreshed every 45 s (+10 s /jmx cache). **Timing** for the stalled arms counts from FIRSTBUSY: live heap at +30 s (p1, recorded only) and +60 s (p2, banded), and region /jmx at +70 s. For the no-stall arm it counts from the writer's START: +90 s, +120 s and +130 s. The sampler polls the Server bean every 5 s (memStoreHeapSize, memStoreSize, memStoreOffHeapSize, blockedRequestCount) and `du -sb` (context only). RegionServer log counts come from the log after the stop: `too many store files`, `Region is too busy`, `Blocking updates`, `Finished flush of`.

- RegionServer JMX, `curl -s 'http://localhost:16030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=Server'`: `memStoreHeapSize`, `memStoreOffHeapSize`, `memStoreSize`, `blockedRequestCount`. Refreshed every 5 s (`hbase.regionserver.metrics.period`, `HConstants.java:1300-1301`). Includes small meta/namespace memstores (< 1 MiB).
- Per region, `curl -s 'http://localhost:16030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=Regions' | grep -E 'table_blk_region_.*_metric_memStore(Heap|OffHeap)?Size'`. Refreshed every 45 s (`MetricsRegionWrapperImpl.java:45,80`), so sample only after the plateau has lasted more than 50 s.
- The writer's `first_busy`: elapsed time, accepted count, and the `Over memstore limit=<B>` text.
- RS log `$RUN/logs/hbase-*-regionserver-*.log`: the WARN "Region is too busy due to exceeding memstore size limit." and "has too many store files(2); delaying flush up to 900000 ms" (`MemStoreFlusher.java:576`).
- Actual heap:
  ```
  RS=$(jps | awk '/HRegionServer/{print $1}')
  jcmd $RS GC.run; sleep 3; jstat -gc $RS
  ```
  heap_used_KB = S0U + S1U + EU + OU. Take it at baseline (after seeding, before the writer) and at the plateau (after `first_busy`, at +30 s and +60 s). Δheap = plateau − baseline.
- Sampling: a loop every 5 s for the whole writer run, logging `date`, the Server JMX fields, and the `du -sb $RUN/wal $RUN/root` sizes (context only).
- Not directly observable: the split of Δheap between memstore cells, MSLAB chunk slack, and other transient objects.

**B3e. Procedure.**
1. Pre-checks:
   - `df -h /mydata` (≥ 10 GB free), `free -g` (≥ 6 GB available).
   - `ss -ltn | grep -E ':(2181|16000|16010|16020|16030)\b'` must be empty.
   - `jps` must show no HBase processes.
2. Build and configure per B3a, with m = 2.
3. `$H/bin/start-hbase.sh`, then wait until `echo status | $H/bin/hbase shell -n` reports 1 live server.
4. Create the table:
   ```
   create 'blk', {NAME => 'f', VERSIONS => 1}, {MEMSTORE_FLUSHSIZE => '8388608', SPLIT_POLICY => 'org.apache.hadoop.hbase.regionserver.DisabledRegionSplitPolicy'}
   ```
5. Seed two store files (B3c). Check that `$RUN/root/data/default/blk/*/f/` holds 2 files.
6. Start the sampler loop (B3d). Take the baseline heap with `jcmd GC.run` + `jstat`.
7. Run the writer for 300 s and save its output.
8. While the writer is still running and blocked (shortly after `first_busy`), and again 60 s after `first_busy`:
   - take the plateau heap with `jcmd GC.run` + `jstat`
   - save the per-region JMX
9. When the writer exits, record the final Server JMX.
10. Run `disable 'blk'; drop 'blk'`, then `$H/bin/stop-hbase.sh`. Confirm with `jps` that HMaster, HRegionServer and HQuorumPeer are gone. Clear the old data with `rm -rf $RUN/{root,wal,zk,tmp}/*`.
11. Repeat steps 3–10 for m = 4 and m = 8, then for the product control (m = 4, `MEMSTORE_FLUSHSIZE` 4194304), then for the no-stall control (m = 2, `blockingStoreFiles` and `compaction.enabled` lines removed).

**B3f. Predictions.**

> **[A8, stage-4 audit 2026-12-10]** Live-heap bands recomputed from source, counting every retained copy (no reading involved). Δheap = p2 − baseline holds the memstore cells as stored. Each cell is copied into a 2 MiB MSLAB chunk (on-heap, `MemStoreLAB.CHUNK_SIZE_DEFAULT`), as the KeyValue's 1,058 serialized bytes (8 + key 26 + value 1,024). Next to it live a `ByteBufferChunkKeyValue` object and the skip-list node/index. Together these are 0.95–1.02 × the accounted h per cell. **Chunk pool:** `hbase.hregion.memstore.chunkpool.maxsize` defaults to 1.0, so chunks freed by the warm-up and seed flushes stay in the pool (`MemStoreChunkPool.putbackChunks`). They are inside the baseline and are reused first, at up to 2 chunks = −4 MiB. **The last chunk's unused tail** adds up to +2 MiB. **Not retained:** WAL entries (`RingBufferTruck.unloadAppend` drops the reference after the append), the RPC request buffers (transient, one call in flight), and the rejected calls' exceptions (garbage at the forced GC). **Noise allowance:** ±3 MiB for RegionServer-internal objects that change between two full GCs (metrics, logging, RPC bookkeeping). The instrument itself reads exact bytes. Band: **Δheap ∈ [0.95·B − 7 MiB, 1.02·B + 5 MiB]**, that is m=2 and the product control [8.20, 21.32] MiB, m=4 [23.40, 37.64] MiB, m=8 [53.80, 70.28] MiB. This replaces the column's 14–24 / 30–40 / 60–72 MiB, whose m=4 lower bound did not allow for the pooled chunk. The cross-arm bands are as filed: the slope of Δheap against B over m = 2, 4, 8 is 0.85–1.2, and Δ(m8) − Δ(m2) = 48 ± 8 MiB. The product control's Δheap is within ±4 MiB of m=2's. **No-stall control:** its Δheap is **recorded only**: after each flush the pool keeps the freed chunks, so the reading measures the pool's high-water mark, not the memstore. Its bands are busy = 0 with no FIRSTBUSY and 0 `Region is too busy` lines, region memStoreHeapSize ≤ 10 MiB, and ≥ 3 flushes of `blk` larger than 1 MB. The column "ok at first_busy" is **recorded only**, with the expected value ⌊(B − h0)/h⌋ + 1 from A2. `blockedRequestCount` and the Server-level memStoreHeapSize are also recorded only.

h ≈ 1.15 KiB; single writer, so in-flight overshoot ≤ one put.

| run | B | writer message | ok at first_busy | region memStoreHeapSize at plateau | Δheap (jstat, after full GC) |
|---|---|---|---|---|---|
| m=2 | 16 MiB | `Over memstore limit=16.0 M` | ≈ 13–15k | in (16 MiB, 16 MiB + 2 KiB] | 14–24 MiB |
| m=4 | 32 MiB | `32.0 M` | ≈ 26–30k | in (32 MiB, 32 MiB + 2 KiB] | 30–40 MiB |
| m=8 | 64 MiB | `64.0 M` | ≈ 52–60k | in (64 MiB, 64 MiB + 2 KiB] | 60–72 MiB |
| F=4 MiB, m=4 | 16 MiB | `16.0 M` | same as m=2 (± 1%) | same as m=2 | same as m=2 (± 4 MiB) |
| no-stall, m=2 | (16 MiB) | none | all puts ok, busy=0 | oscillates ≤ ≈ 8–10 MiB | ≤ 12 MiB |

- In the stalled runs:
  - `blockedRequestCount` is 0 before `first_busy` and grows by about 1 per writer retry after it.
  - After the plateau, `ok` stays flat while `busy` grows.
  - Server `memStoreHeapSize` stays flat (± a few KiB) from `first_busy` until the writer ends.
- Across m:
  - Δheap(m=8) − Δheap(m=2) ≈ 48 MiB ± 8 MiB.
  - The slope of Δheap against B is 0.85–1.2.
  - The upper allowance is MSLAB slack (≤ 2 MiB per chunk) plus GC noise.

**B3g. Readings.**

> **[A9, stage-4 audit 2026-12-10]** Frozen bands and verdict mapping for both tiers: see **B5** at the end of section B.


| Observation | Meaning |
|---|---|
| Plateau at B + ≤ one put, message shows B, Δheap tracks B with slope ≈ 1 | Claim confirmed: the multiplier caps the region's memstore and the heap it occupies |
| Product-control run matches m=2 run | The cap is F × m, as traced at `HRegion.java:942` |
| No-stall control never blocks and stays near F | The plateau in the stalled runs comes from the blocking cap, not from the flush threshold or the workload |
| Region memstore heap rises well above B (by more than a few KiB with one writer) with no rejection | Claim wrong: usage does not follow the constraint |
| Rejection message shows a value ≠ F × m | The limit is not derived as traced (for example the conf did not reach the region); recheck A1 |
| Plateau same for all m | Claim wrong: the multiplier does not govern |
| Region metric near B but Δheap does not scale with B | The accounting is capped but the real heap is not; claim refuted at the resource level |
| No `first_busy`, and log shows the flush went ahead (no "too many store files") | Not confirmed: the stall did not hold; recheck seeding (2 files) and the compaction switch, then rerun |

**B3h. Controls.**
- Baseline heap after full GC removes garbage noise. Plateau samples are also taken after full GC.
- The no-stall control shows the same workload without the cap ever binding. The memstore stays near F because flushes keep up, which is the reference for "usage when the cap does not bind".
- The product control separates F × m from m alone.
- Global memstore limit (≈ 819 MiB) and RS heap (2 GiB) are far above B, so neither can cause the plateau. The RS log must contain no "Blocking updates" message from `MemStoreFlusher.reclaimMemStoreMemory` (which would indicate the global limit).
- Only table `blk` receives writes. The meta region is exempt from the check and must not be targeted.
- Each value starts from a fresh table and restart, so open regions carry no cap from an earlier value.

**B4. Risks and cleanup.**
- Disk: the unit tier writes < 100 MiB under `$WORK/hbase-src/hbase-server/target/test-data`. The cluster tier writes up to about 3 × 64 MiB of WAL plus small HFiles per run under `$RUN`, all on local disk. The build needs about 5 GB under `$WORK` plus `~/.m2`.
- Nothing points at shared storage.
- Ports: 2181, 16000, 16010, 16020, 16030. Check they are free before starting. If another user holds them, move them with `hbase.zookeeper.property.clientPort`, `hbase.master.port`, `hbase.master.info.port`, `hbase.regionserver.port` and `hbase.regionserver.info.port` in `hbase-site.xml`, and adjust the curl ports.
- Memory: about 1 GiB each for master and ZK plus 2 GiB for the RS. About 4.5 GiB in total, with the build not running at the same time.
- Leftover processes: after each run, `stop-hbase.sh`. If `jps` still lists HMaster, HRegionServer or HQuorumPeer, run:
  ```
  $H/bin/hbase-daemon.sh stop regionserver
  $H/bin/hbase-daemon.sh stop master
  $H/bin/hbase-daemon.sh stop zookeeper
  ```
  Then stop the sampler loop and any writer JVM (`jps | grep Main`), and confirm `jps` is clean.
- Final cleanup: `rm -rf $RUN $WORK` once the results are copied out.
- The flush-stall settings (`blockingStoreFiles=1`, compaction off) exist only in `$H/conf`. Nothing outside the host changes.

**B5. Frozen bands and verdict mapping** (**A9**, stage-4 audit 2026-12-10, added before any reading of run 1). Every band is on a quantity the claim needs. Side observations are recorded only. Instruments and their resolution: unit, the test's reads of HBase's own accounting (`getMemStoreHeapSize` + `getMemStoreOffHeapSize`), the exception text and `getMemStoreFlushSize`, all exact (1 B). Cluster: the writer's FIRSTBUSY/RESULT lines (exact counts and text), per-region `memStoreHeapSize` from /jmx (exact bytes, 45 s refresh, A7), live heap from `jvm.py live-heap` (exact bytes of live objects after a full GC, with a ±3 MiB noise allowance in the band, A8), and the RegionServer log line counts (exact).

Unit tier (`harness/analyze_unit.py`, the six B2b cases and the 8-thread concurrent case):

| Band | Reading | Pass if |
|---|---|---|
| U0 validity | surefire summary, CAPROW lines | `Tests run: 2`; one single line per case; one concurrent line with threads = 8; flushRead = F |
| U1 cap (m = 1, 2, 4, 8 at 1 MiB; 4 at 2 MiB) | msg, hFinal, lastDelta, rejected, hAfterRejects | msg starts `Over memstore limit=<humanSize(B)>,`; B < hFinal ≤ B + lastDelta; rejected 100/100; hAfterRejects = hFinal |
| U2 h constant | lastDelta of the five m > 0 cases | one value, in [1,100, 1,300] |
| U3 scaling with m | accepted at F = 1 MiB | each ratio accepted(2m)/accepted(m) = 2.00 ± 0.01 |
| U4 product | (2 MiB, 4) vs (1 MiB, 8) | accepted within ±1; hFinal within h |
| U5 a flush lifts the block | hAfterFlush, acceptedAfterFlush (m > 0) | hAfterFlush < lastDelta; acceptedAfterFlush = true |
| U6 m = 0 (A2) | the m = 0 line | accepted = 0; hFinal = h0 > 0; msg starts `Over memstore limit=0,`; rejected 100/100; acceptedAfterFlush = false |
| U7 concurrent | the concurrent line | busyThreads = 8; 4 MiB < hFinal ≤ 4 MiB + 8·100·h |

Unit verdict, applied in this order: (1) **Not confirmed** if U0 fails. (2) **Refuted** if an m > 0 case is never rejected, if any hFinal − lastDelta > B (a write accepted while over), if hAfterRejects ≠ hFinal (rejected writes reached the memstore), if an accepted ratio is < 1.5 (the count does not scale with m), or if the concurrent hFinal > B + 8·100·h. (3) **Confirmed — caps** if every band passes. (4) Otherwise **Partial**, naming the failed bands.

Cluster tier (`harness/analyze_cluster.py`, arms m2, m4, m8, pc, ns; writer DURATION = 300 s):

| Band | Reading | Pass if |
|---|---|---|
| C0 validity (each stalled arm) | writer START/FIRSTBUSY/RESULT; store files after seeding; RS log counts; readings files | START present; 2 store files; ≥ 1 `too many store files`; 0 `Blocking updates`; region /jmx, base2, p2 and RESULT present; FIRSTBUSY present |
| C1 message (each stalled arm) | FIRSTBUSY text | = `Over memstore limit=` + humanSize(B): 16.0 M, 32.0 M, 64.0 M, 16.0 M |
| C2 plateau (each stalled arm) | per-region memStoreHeapSize at FIRSTBUSY + 70 s | in (B, B + 2,048] |
| C3 no write after the cap (each stalled arm) | RESULT ok and busy vs FIRSTBUSY ok | ok at end = ok at FIRSTBUSY; busy ≥ 10 |
| C4 live heap (each stalled arm) | p2 − base2 | in [0.95·B − 7 MiB, 1.02·B + 5 MiB] (A8) |
| X1 dose-response | Δheap of m2, m4, m8 | least-squares slope vs B in [0.85, 1.2]; Δ(m8) − Δ(m2) in [40, 56] MiB |
| X2 product control | Δheap pc vs m2 | within ±4 MiB |
| N1 ns never blocks | RESULT busy; FIRSTBUSY; `Region is too busy` | busy = 0; no FIRSTBUSY; 0 lines |
| N2 ns memstore | per-region memStoreHeapSize at START + 130 s | ≤ 10 MiB |
| N3 ns flushes | `Finished flush of` lines of `blk` with dataSize > 1 MB (not at region close) | ≥ 3 |

Cluster verdict, applied in this order: (1) **Not confirmed** if a stalled arm's C0 readings are missing, the stall did not hold (no `too many store files`) or the global limit bound (`Blocking updates`), if a stalled arm has no FIRSTBUSY and its region memstore is ≤ B + 2 KiB (limit never reached), or if the no-stall control is missing or blocked (busy > 0). (2) **Refuted** if a stalled arm's memstore is above B + 2 KiB (with or without a rejection), if a message is not humanSize(F × m), if ok grows after FIRSTBUSY, if the m2/m4/m8 plateaus do not increase with m, or if the Δheap slope is < 0.5 (the accounting is capped but the real heap does not follow). (3) **Confirmed — caps** if every band passes. (4) Otherwise **Partial**, naming the failed bands. Partial and Not confirmed do not settle a tier (tier rule 2026-12-07).

## C. Sources read

- ~/writeup-hbase/playbook-autonomous.md
- ~/writeup-hbase/_TEMPLATE-autonomous.md
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegion.java
- hbase-common/src/main/java/org/apache/hadoop/hbase/HConstants.java
- hbase-common/src/main/resources/hbase-default.xml
- hbase-common/src/main/java/org/apache/hadoop/hbase/conf/ConfigKey.java
- hbase-client/src/main/java/org/apache/hadoop/hbase/client/TableDescriptorBuilder.java
- hbase-client/src/main/java/org/apache/hadoop/hbase/RegionTooBusyException.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/util/TableDescriptorChecker.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/Segment.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MemStoreSize.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MemStoreFlusher.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HStore.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/CompactSplit.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MemStoreLAB.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/CompactingMemStore.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MetricsRegionWrapperImpl.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MetricsRegionServerWrapperImpl.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RSRpcServices.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegionServer.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/throttle/StoreHotnessProtector.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/DisabledRegionSplitPolicy.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/util/MemorySizeUtil.java
- hbase-hadoop-compat/src/main/java/org/apache/hadoop/hbase/regionserver/MetricsRegionServerSource.java
- hbase-hadoop2-compat/src/main/java/org/apache/hadoop/hbase/regionserver/MetricsRegionSourceImpl.java
- hbase-procedure/src/main/java/org/apache/hadoop/hbase/procedure2/util/StringUtils.java
- hbase-server/src/test/java/org/apache/hadoop/hbase/HBaseTestingUtility.java
- hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/TestHRegion.java
- hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/TestMinorCompaction.java
- hbase-server/src/test/java/org/apache/hadoop/hbase/client/ClientPushbackTestBase.java
- hbase-mapreduce/src/test/java/org/apache/hadoop/hbase/PerformanceEvaluation.java
- hbase-shell/src/main/ruby/hbase/admin.rb
- hbase-shell/src/main/ruby/shell/commands/compaction_switch.rb
- bin/hbase
- conf/hbase-site.xml
- conf/hbase-env.sh
- pom.xml

## D. Stage-4 feedback

- **2026-12-10, stage 4 run 1 (queue order 75, node `pc99`, worker of Jingsong's HBase stage 4).** Results:
  [`experiments/capacity-enforcement-exp/hbase/stage4-runtime-verification/jingsong/results/hbase.hregion.memstore.block.multiplier-checkResources-blockingMemStoreSize--autonomous.md`](../../../stage4-runtime-verification/jingsong/results/hbase.hregion.memstore.block.multiplier-checkResources-blockingMemStoreSize--autonomous.md).
  Audit amendments A1–A9 (2026-12-10, before any reading) are in this file. Frozen sha256 `922716adfaa88dd2bcc902d3c4605ee33f8a220a0f9ee889ed0fbabdb4972469`; the sha256 as filed was `c704872caa0b1cd84bdebc17a709aa6f6d10d36c1721c6cea31bddf4a246d6d5`.
- **Unit (B2): Confirmed — caps.** hFinal is in (B, B + h] for B = 1, 2, 4 and 8 MiB (h = 1,136 B; the region accounting starts at h0 = 256 B). Accepted puts double with m (923 / 1,846 / 3,692 / 7,385). (2 MiB, 4) is identical to (1 MiB, 8). 100/100 rejected after the cap, and a flush lifts the block. m = 0 accepts **0** puts and never unblocks (A2). 8 concurrent 100-put batch writers overshoot by 236,352 B ≤ 8·100·h.
- **Cluster (B3): Confirmed — caps.** The per-region memStoreHeapSize plateau is B + 624 / 992 / 592 B at B = 16 / 32 / 64 MiB, with the message `Over memstore limit=16.0 / 32.0 / 64.0 M`. No write is accepted after the first rejection. RegionServer live heap Δ = 15.31 / 30.51 / 62.19 MiB (slope 0.979 against B). The product control (4 MiB × 4) is identical to 8 MiB × 2. The no-stall control never blocks (5.16 MiB, 49 flushes).
- **Effect:** caps. **Outcome class:** **true positive** (strict = lenient).
- **For stage 3:** A3 step 6 says a multiplier ≤ 0 rejects "every write after the first". The region's accounting starts at one `MutableSegment.DEEP_OVERHEAD` (256 B) > 0, so the **first** write is rejected too, and a flush cannot lift the block (A2, observed in the unit tier). The trace text is left as filed.

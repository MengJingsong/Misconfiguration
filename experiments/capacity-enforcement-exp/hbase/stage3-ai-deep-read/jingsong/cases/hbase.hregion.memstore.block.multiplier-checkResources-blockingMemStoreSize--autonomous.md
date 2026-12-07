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
  ```
  for i in 0..99; put 'blk', "seed#{i}", 'f:q', 'x'; end
  flush 'blk'
  ```
  Run the loop and flush twice. Admin flush calls the region flush directly, not the delayed queue.

**B3d. Observables and instruments.**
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

none yet

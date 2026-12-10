# replication.source.nb.batches — verification solution  <!-- file: cases/replication.source.nb.batches-ReplicationSourceWALReader-batchCount--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | [`ReplicationSourceWALReader.java:110`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/replication/regionserver/ReplicationSourceWALReader.java#L110) — `this.entryBatchQueue = new LinkedBlockingQueue<>(batchCount);` in the constructor `ReplicationSourceWALReader`. The given line is not itself an `if`: it sets the capacity of a bounded queue; the comparison against that capacity is inside the JDK's `LinkedBlockingQueue.put` (blocks while `count == capacity`), reached from `put` calls at lines 124, 162 and 183. Name parts: function = `ReplicationSourceWALReader` (the constructor that encloses the given line), operand = `batchCount`. |
| Pinned source | `rel/2.6.7` |
| Session / date | agent, 2026-12-07 |
| Estimate | `positive` — `replication.source.nb.batches` bounds the reader-to-shipper queue, so each WAL group can hold at most nb.batches + 2 batches (queued + 1 being built + 1 being shipped), each capped near `replication.source.size.capacity`. Heap held by replication then rises in steps of one batch as nb.batches rises, as long as the RegionServer-wide `replication.total.buffer.quota` is not the tighter limit. With default settings it is the tighter limit for one source: 3 × 64 MiB = 192 MiB, below the 256 MiB quota. |
| Ground | — |

> **Link rule.** Two places must be links, not plain `file:line`: **the constraint's
> declaration** (A1) and **the if statement** (the check; the Entry pointer row above and
> A3). Use a permalink at the pinned tag,
> `[`File.java:123`](https://github.com/apache/hbase/blob/rel/2.6.7/<full path under the repository root>#L123)`
> (a range is `#L123-L130`). Check that the line number is the line you mean. Other citations may
> stay plain `file:line`.

## A. Constraint trace

**A1. The constraint.**
- **Name:** `replication.source.nb.batches` (exact key, no placeholder).
- **Kind:** a configuration key. It is read with an inline default. There is no `static final` key constant, no `HConstants` entry and no `hbase-default.xml` entry (`grep` of `hbase-common/src/main/resources/hbase-default.xml` finds none).
- **First declared and read:** [`ReplicationSourceWALReader.java:105`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/replication/regionserver/ReplicationSourceWALReader.java#L105) — `int batchCount = conf.getInt("replication.source.nb.batches", 1);`.
- **Unit:** a count of `WALEntryBatch` objects (queue slots). It is not bytes.
- **Default:** `1` (the Java inline default). No `*-default.xml` value exists, so nothing competes with it.
- **Valid range:** `0` or a negative value makes `new LinkedBlockingQueue<>(batchCount)` throw `IllegalArgumentException` (JDK contract), so the reader cannot be built.
- **Related keys (they set how big each slot is, and the global cap):**
  - `replication.source.size.capacity`: per-batch heap cap, default 64 MiB (`ReplicationSourceWALReader.java:100-101`).
  - `replication.source.nb.capacity`: per-batch entry-count cap, default 25000 (`:102`).
  - `replication.total.buffer.quota`: RegionServer-wide byte quota over all sources, default 256 MiB (`HConstants.java:1028,1030`, read at `ReplicationSourceManager.java:224-225`).
  - The source's own comment (`ReplicationSourceWALReader.java:103-104`) states the intended bound: "memory used will be batchSizeCapacity * (nb.batches + 1)".
- **How it is set:**
  - `hbase-site.xml` on the RegionServer. It is read when each WAL reader thread is built, so a change needs a RegionServer restart. `update_config` does not rebuild sources: `Replication.onConfigurationChange` only stores the conf (`Replication.java:273-275`).
  - Per peer, through the peer's `CONFIG` map (`add_peer ... CONFIG => {...}` or `update_peer_config`). `ReplicationSourceManager.createSource` merges the peer's configuration over the RS configuration (`ReplicationSourceManager.java:311-333`). A change to any `replication.source.*` key in a peer's config makes the RS rebuild that peer's source online (`PeerProcedureHandlerImpl.java:102-126,148-156`), with no restart.
- **Who reads it:** the RegionServer, once per WAL group per replication source. That is one reader per (peer × WAL-prefix group), plus one per recovered queue. Readers are built in `ReplicationSource.createNewWALReader` (`ReplicationSource.java:408-413`, called from `tryStartNewShipper` at `:338-351`). `SerialReplicationSourceWALReader` inherits the same constructor (`SerialReplicationSourceWALReader.java:36,52`).

**A2. What it caps.**
- **Resource:** RegionServer heap, namely the WAL entries (`WAL.Entry`: `WALKeyImpl` + `WALEdit` + cells) that a replication source has read from the WAL but not yet shipped to the peer.
- **Quantity compared against the limit:** the number of `WALEntryBatch` objects in `entryBatchQueue` (`LinkedBlockingQueue.count` vs `capacity = batchCount`).
- **How a count becomes bytes:** each non-EOF batch is closed once its accounted heap size reaches `replication.source.size.capacity` (or its entry count reaches `nb.capacity`) (`ReplicationSourceWALReader.java:226-227`). So per WAL group the held bytes are bounded by about (nb.batches + 2) × (size.capacity + one entry). The "+2" is the batch the reader has built and is blocked trying to `put`, plus the batch the shipper has taken and is still trying to ship.
- **How the code accounts bytes:** `WALEntryBatch.getEntrySizeExcludeBulkLoad` = `edit.heapSize() + key.estimatedSerializedSizeOf()` (`WALEntryBatch.java:179-183`). This sum feeds `ReplicationSourceManager.totalBufferUsed` and the gauge `source.walReaderEditsBufferUsage` (`ReplicationSourceManager.java:1009-1017`, `MetricsReplicationGlobalSourceSource.java:25`, `MetricsReplicationGlobalSourceSourceImpl.java:102-103`).

**A3. Mechanism.**

1. **The queue is created bounded.** [`ReplicationSourceWALReader.java:110`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/replication/regionserver/ReplicationSourceWALReader.java#L110) creates `entryBatchQueue` with capacity `batchCount`. This is the given line, and the limit-side operand of the check.
2. **The reader loop** (`run`, `:136-208`), for each pass:
   - If the peer is disabled, it sleeps and reads nothing (`:142-145`).
   - It checks the global quota (`checkBufferQuota`, `:149-151` → `ReplicationSourceManager.checkBufferQuota`, `ReplicationSourceManager.java:1025-1032`). While `totalBufferUsed > totalBufferLimit` it sleeps `sleepforretries` and does not read.
   - It creates a batch (`:175`; `WALEntryBatch` pre-sizes an `ArrayList(nb.capacity)`, `WALEntryBatch.java:64-67`) and fills it in `readWALEntries` (`:238-264`). Filling stops on any of:
     - `addEntryToBatch` returns true (`:211-228`). Each entry is added first and then accounted (`:220-223`, `acquireWALEntryBufferQuota` at `ReplicationSourceManager.java:965-968,990-996`). The method returns true when the global quota is reached, `heapSize >= size.capacity`, or `nbEntries >= nb.capacity` (`:226-227`).
     - The WAL file switched (`:252-254`).
     - The stream has nothing more right now (`:256-262`).
   - **The check:** `entryBatchQueue.put(batch)` (`:183`). It also sits in the EOF path (`:162`) and the end-of-queue path (`:124`). `LinkedBlockingQueue.put` waits while the queue holds `capacity` elements.
3. **At the limit:** with `batchCount` batches already queued, the reader thread blocks in `put` while holding the batch it just built. It reads no more WAL until the shipper removes a batch. The reader thread holds no other batch at that point.
4. **Below the limit:** `put` returns at once and the reader builds the next batch, so a backlog makes the queue fill.
5. **The consumer:** `ReplicationSourceShipper.run` polls one batch (`ReplicationSourceShipper.java:109`) and keeps it in `shipEdits` (`:147-220`) until `ReplicationEndpoint.replicate` returns true (`:178`). Only then is the batch's buffer quota released (`:198` → `ReplicationSource.postShipEdits` → `releaseBufferQuota`, `ReplicationSource.java:802-808`). The default endpoint `HBaseInterClusterReplicationEndpoint.replicate` retries inside its own loop on any `IOException` (`HBaseInterClusterReplicationEndpoint.java:506-590`). So a stuck peer pins one batch in the shipper and leaves the queue full.
6. **Bound per WAL group:** (nb.batches queued) + 1 (reader, blocked in `put`) + 1 (shipper, shipping) batches. The source comment's "(nb.batches + 1)" leaves out the shipper's batch.

**Overshoots and bypasses:**
- **Per-batch overshoot:** each batch can exceed `size.capacity` by up to one entry, because the entry is added before the size test (`:221,226`). A single huge entry (for example a large multi-row mini-batch WALEdit) makes one batch of arbitrary size, so the count bound turns into a large byte amount.
- **Batches that end early:** a batch closed by WAL tail, file switch or `nb.capacity` holds fewer bytes. EOF marker batches (`:162`, `WALEntryBatch.endOfFile`) take a queue slot but hold no entries. So with a slow write rate the queue fills with small batches and held bytes stay far below the bound.
- **Multiplication across sources:** every peer, every WAL group (multiwal) and every recovered queue has its own queue of `batchCount`. The only RS-wide bound is `replication.total.buffer.quota`.
- **Interaction with the global quota:** when (nb.batches + 2) × size.capacity exceeds the quota, the quota binds first. `acquireBufferQuota` returning true closes the batch and `checkBufferQuota` stops reading (`:149-151`, `:223,226`). Raising nb.batches past that point no longer changes usage. With defaults (64 MiB, 256 MiB) a single source is quota-bound from nb.batches ≥ 2 (4 × 64 MiB = 256 MiB).
- **Accounting asymmetry on termination:** on source termination, `clearWALEntryBatch` releases quota only for batches still in the queue (`ReplicationSourceShipper.java:341-372`). The reader's in-flight batch is released in its `finally` (`ReplicationSourceWALReader.java:186-192`). The batch held by a shipper stuck in `replicate` appears not to be released. This is an accounting effect only (`totalBufferUsed` may keep about one batch after removing a stalled peer), not retained heap; the B3 procedure avoids it by draining before removal.

**A4. Other consumers.**
Same heap, outside this constraint:
- The memstore, which also holds the same mutations until flush.
- The MSLAB chunk pool.
- The block cache.
- RPC buffers and call queues.
- The protobuf request the endpoint builds per `replicate` attempt: a transient copy of up to one batch, plus `createBatches` sub-lists.
- The per-batch pre-sized `ArrayList` of `nb.capacity` references (`WALEntryBatch.java:65`, about 100–200 KB per batch at the default 25000) is not counted in `heapSize`.
- Bulk-load HFile sizes are added to `heapSize` (`:319,374-397`) but not to `usedBufferSize`, and they are not held in heap.
- Other sources' queues on the same RS. They are bounded only by their own `nb.batches` and the shared `replication.total.buffer.quota`.

**A5. Evidence beyond the source.**
- **HBASE-15995**, "Separate replication WAL reading from shipping" (`CHANGES.md:5952`, https://issues.apache.org/jira/browse/HBASE-15995). It introduced the reader/shipper split and the batch queue.
- **HBASE-17314**, "Limit total buffered size for all replication sources" (`RELEASENOTES.md:7724-7727`, https://issues.apache.org/jira/browse/HBASE-17314). It added `replication.total.buffer.quota` "to prevent server getting OOM if there are many peers"; default 256 MB.
- **JDK 8 `LinkedBlockingQueue`** (https://docs.oracle.com/javase/8/docs/api/java/util/concurrent/LinkedBlockingQueue.html):
  - `LinkedBlockingQueue(int capacity)` throws `IllegalArgumentException` if capacity is not greater than zero.
  - `put` "waiting if necessary for space to become available".
- **Tests:**
  - `TestBasicWALEntryStream.java:296-331` shows how to drive the reader with a mocked `ReplicationSource` and a real `ReplicationSourceManager`; lines 635 and 675 set `nb.batches=10`.
  - `TestGlobalReplicationThrottler.java` measures `getTotalBufferUsed()` against the quota.

## B. Verification solution

**B1. Claim under test.**
For one replication source whose shipper cannot ship, and with `replication.total.buffer.quota` not binding, the replication buffer held in the RegionServer plateaus at (nb.batches + 2) × B, where B is one full batch (between `size.capacity` and `size.capacity` + one entry). In the unit tier, with no shipper, it plateaus at (nb.batches + 1) × B. It rises by one B per unit of nb.batches.

The claim is wrong if any of these is seen:
- The plateau does not change with nb.batches.
- The plateau exceeds the bound.
- The reader drains the whole backlog regardless of nb.batches.

### B2. Unit tier

**B2a. Environment and build.**
- Toolchain: JDK 8 and Maven ≥ 3.5.
- Source copy: copy the tree to local disk first, e.g. `rsync -a ~/hbase-2.6.7/ $RUN/src/`, where `$RUN` is a local-disk directory with ≥ 20 GB free (e.g. `/mydata/<user>-s4/nb-batches`).
- New test file: `$RUN/src/hbase-server/src/test/java/org/apache/hadoop/hbase/replication/regionserver/TestNbBatchesBound.java`. It is in that package so it can reach package-private `entryBatchQueue`, `WALEntryBatch` and `ReplicationSourceManager.getTotalBufferUsed`.
- Build: `cd $RUN/src && mvn -pl hbase-server -am install -DskipTests -Dhadoop.profile=3.0`.
- Run: `mvn -pl hbase-server test -PrunMediumTests -Dtest=TestNbBatchesBound -Dhadoop.profile=3.0`. The class is tagged `MediumTests`, and the profile `runMediumTests` puts Medium tests in the first surefire part (`pom.xml:4836-4844`).
- JVM options: surefire defaults are enough. The test needs well under 1 GB of heap.

> **A1 (2026-12-10, stage-4 audit, before any reading) — B2a/B2e runbook.** No `mvn install -am` from a case copy
> (shared `~/.m2` already holds `2.6.7` from the node build). From the per-case copy
> `/mydata/jingsong-s4-hbase/replication.source.nb.batches-ReplicationSourceWALReader-batchCount-run1/src` run
> `mvn -B -pl hbase-server test -Dtest=TestNbBatchesBound -Dhadoop.profile=3.0 -DfailIfNoTests=false
> -Dsurefire.failIfNoSpecifiedTests=false` (default surefire argLine; JUnit 5; the Medium class runs in the second
> surefire part), scripted in `harness/run-unit.sh`. The test class is `harness/TestNbBatchesBound.java`, not the code
> of B2e: one `@Test` runs every arm in a fixed order — a **discarded warm-up arm (N=2)**, then N1, N2, N4, N8, N16,
> N4hold, quota (N=16, quota 3C), then the N=0 row — each arm with a fresh WAL (`initWAL()` with the arm's name, closed
> after the arm), a fresh `ReplicationSourceManager`, `stubOnly()` mocks (no Mockito invocation retention), the 3,000
> entries synced before the reader starts, plateau = `getTotalBufferUsed()` and queue size unchanged for 10 × 100 ms
> (timeout 60 s). It writes one readings file (`NBB`, `HEAP`, `ZERO` lines); the verdict is computed by the frozen
> `harness/check-unit.py` (A3), not by JUnit assertions. The reader is stopped and joined after each arm.

**B2b. Knobs.**
- `replication.source.nb.batches` N ∈ {1, 2, 4, 8, 16}. This covers the default, small values, and a value large enough that a proportional rise is unmistakable.
- `replication.source.size.capacity` C = 65536 (64 KiB), fixed and small, so many batches fit in a small backlog.
- `replication.total.buffer.quota` = 1 GiB, so it never binds. The quota control (B2h) uses 3 × C.
- N = 0 is a boundary row: construction must fail.
- All are set on a per-test `Configuration` copy before the reader is built.

**B2c. Workload.**
- 3000 WAL entries, each one cell: row `String.format("row%06d", i)`, family `column`, qualifier `qualifier`, a 1024-byte value. All are appended to the test WAL and synced before the reader starts, so the whole backlog is readable at once.
- Every entry has the same layout, so its accounted size s (`WALEntryBatch.getEntrySizeExcludeBulkLoad`) is a constant of roughly 1.1–1.3 KB, measured in the test.
- Entries per batch: k = ceil(C / s), about 50–60. Bytes per batch: B = k × s, with C ≤ B < C + s.
- The largest case needs (16 + 2) × k ≈ 1100 entries, fewer than 3000, so the queue limit is always reached before the backlog runs out.

**B2d. Observables and instruments.**
Sampled every 100 ms until stable for 1 s (timeout 60 s):
- `reader.entryBatchQueue.size()`: the check's own operand.
- `mgr.getTotalBufferUsed()`: accounted bytes held.
- Entries consumed: Σ `getNbEntries()` of batches taken plus `queue.size() × k` + k.
- Secondary: `Runtime.totalMemory() - freeMemory()` after `System.gc()`, before the reader starts and at plateau. This is noisy because MiniDFS shares the JVM, so it is used for direction only.

The batch the reader holds while blocked in `put` cannot be inspected directly. It is inferred as `totalBufferUsed − (queued + taken) × B`.

> **A2 (2026-12-10, before any reading) — B2d instruments.** (i) **Direct disallow evidence:** at the plateau the
> reader thread's stack contains `java.util.concurrent.LinkedBlockingQueue.put` (blocked by the queue capacity); in
> the quota arm it must not (the reader sleeps in `checkBufferQuota`). (ii) **Real heap:** measure-lib `live-heap` on
> the test JVM's own pid (child process `jvm.py live-heap <pid>`: `jcmd GC.class_histogram` after `GC.run` +
> `GC.run_finalization`, TLAB-free), before the reader starts and at the plateau. The banded quantity is the live
> instance count of `org.apache.hadoop.hbase.wal.WAL$Entry`: only the reader's decoded entries have this exact class
> (the WAL writer uses `FSWALEntry`); resolution exact, allowance +1 for a stream look-ahead entry (none expected:
> `readWALEntries` breaks before `hasNext()` once a batch is full). The histogram `Total` is recorded only (MiniDFS
> shares the JVM, and each batch's pre-sized `ArrayList(25000)` of ≈ 100 KB is outside the accounting). This replaces
> the filed `Runtime` post-GC secondary and the "entries consumed" formula (the queued batches' `nbEntries` are
> printed instead). Library version: `harness/measure-lib.version`.

**B2e. Procedure.**
1. Write the test class:

```java
package org.apache.hadoop.hbase.replication.regionserver;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;
import java.util.concurrent.atomic.AtomicLong;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.*;
import org.apache.hadoop.hbase.testclassification.*;
import org.apache.hadoop.hbase.util.*;
import org.apache.hadoop.hbase.wal.*;
import org.junit.jupiter.api.*;
import org.junit.jupiter.api.Tag;   // explicit: org.apache.hadoop.hbase.Tag would be ambiguous
import org.junit.jupiter.api.Test;

@Tag(ReplicationTests.TAG) @Tag(MediumTests.TAG)
public class TestNbBatchesBound extends WALEntryStreamTestBase {
  static final long C = 64 * 1024; static final int ENTRIES = 3000;

  @BeforeAll public static void up() throws Exception {
    TEST_UTIL.getConfiguration().setClass(WALFactory.WAL_PROVIDER, FSHLogProvider.class,
      AbstractFSWALProvider.class);
    startCluster();
  }
  @BeforeEach public void wal() throws Exception { initWAL(); }

  private void backlog() throws Exception {
    byte[] v = new byte[1024]; long txid = -1;
    for (int i = 0; i < ENTRIES; i++) {
      WALEdit e = new WALEdit();
      e.add(new KeyValue(Bytes.toBytes(String.format("row%06d", i)), family, qualifier,
        EnvironmentEdgeManager.currentTime(), v));
      txid = log.appendData(info, new WALKeyImpl(info.getEncodedNameAsBytes(), tableName,
        EnvironmentEdgeManager.currentTime(), mvcc, scopes), e);
    }
    log.sync(txid);
  }

  /** returns {queueSize, totalBufferUsed, s, k} at plateau */
  private long[] run(int n, long quota, boolean shipperHoldsOne) throws Exception {
    Configuration conf = new Configuration(CONF);
    conf.setInt("replication.source.nb.batches", n);
    conf.setLong("replication.source.size.capacity", C);
    conf.setLong(HConstants.REPLICATION_SOURCE_TOTAL_BUFFER_KEY, quota);
    MetricsReplicationGlobalSourceSource gm = mock(MetricsReplicationGlobalSourceSource.class);
    ReplicationSourceManager mgr =
      new ReplicationSourceManager(null, null, conf, null, null, null, null, null, null, gm);
    ReplicationSource src = mock(ReplicationSource.class);
    when(src.getSourceManager()).thenReturn(mgr);
    when(src.getSourceMetrics()).thenReturn(new MetricsSource("1"));
    when(src.getWALFileLengthProvider()).thenReturn(log);
    when(src.getServer()).thenReturn(mock(Server.class));
    when(src.isPeerEnabled()).thenReturn(true);
    backlog();
    ReplicationSourceWALReader r =
      new ReplicationSourceWALReader(fs, conf, logQueue, 0, e -> e, src, fakeWalGroupId);
    r.start();
    WALEntryBatch held = shipperHoldsOne ? r.take() : null;   // emulate a stuck shipper
    long last = -1; int stable = 0; long deadline = System.currentTimeMillis() + 60000;
    while (stable < 10 && System.currentTimeMillis() < deadline) {
      Thread.sleep(100);
      long u = mgr.getTotalBufferUsed();
      stable = (u == last) ? stable + 1 : 0; last = u;
    }
    WALEntryBatch head = r.entryBatchQueue.peek();
    WAL.Entry any = (held != null ? held : head).getWalEntries().get(0);
    long s = WALEntryBatch.getEntrySizeExcludeBulkLoad(any);
    long k = (C + s - 1) / s;
    long[] out = { r.entryBatchQueue.size(), mgr.getTotalBufferUsed(), s, k };
    System.out.printf("NBB n=%d quota=%d hold=%b queue=%d used=%d s=%d k=%d%n",
      n, quota, shipperHoldsOne, out[0], out[1], s, k);
    r.setReaderRunning(false); r.interrupt(); r.join(10000);
    return out;
  }

  private void assertBound(int n, boolean hold) throws Exception {
    long[] o = run(n, 1L << 30, hold);
    long batches = n + 1 + (hold ? 1 : 0);
    assertEquals(n, o[0]);
    assertEquals(batches * o[3] * o[2], o[1]);
  }

  @Test public void nb1()  throws Exception { assertBound(1, false); }
  @Test public void nb2()  throws Exception { assertBound(2, false); }
  @Test public void nb4()  throws Exception { assertBound(4, false); }
  @Test public void nb8()  throws Exception { assertBound(8, false); }
  @Test public void nb16() throws Exception { assertBound(16, false); }
  @Test public void nb4ShipperHolds() throws Exception { assertBound(4, true); }
  @Test public void quotaControl() throws Exception {
    long[] o = run(16, 3 * C, false);
    assertTrue(o[1] >= 3 * C && o[1] < 3 * C + o[2], "used=" + o[1]);
    assertTrue(o[0] <= 3);
  }
  @Test public void zeroRejected() {
    Configuration conf = new Configuration(CONF);
    conf.setInt("replication.source.nb.batches", 0);
    ReplicationSource src = mock(ReplicationSource.class);
    assertThrows(IllegalArgumentException.class,
      () -> new ReplicationSourceWALReader(fs, conf, logQueue, 0, e -> e, src, fakeWalGroupId));
  }
}
```

   (Wildcard imports are for brevity. Expand them if checkstyle complains; checkstyle does not run under `test`.)
2. Run the build and test commands from B2a.
3. Collect the `NBB ...` lines from `hbase-server/target/surefire-reports/*TestNbBatchesBound-output.txt`.

**B2f. Predictions.**

| N | queue size | totalBufferUsed (= batches × k × s) | ≈ bytes (s ≈ 1.2 KB, k ≈ 55) |
|---|---|---|---|
| 1 | 1 | 2 × B | ≈ 131 KB |
| 2 | 2 | 3 × B | ≈ 197 KB |
| 4 | 4 | 5 × B | ≈ 328 KB |
| 8 | 8 | 9 × B | ≈ 590 KB |
| 16 | 16 | 17 × B | ≈ 1.11 MB |
| 4, shipper holds one | 4 | 6 × B | ≈ 393 KB |
| quota control (N=16, quota 3C) | ≤ 3 | in [196608, 196608 + s) | ≈ 197 KB |
| N = 0 | — | `IllegalArgumentException` at construction | — |

- The equalities are exact because all entries are the same size.
- The plateau rises linearly with N, slope exactly B.
- Secondary: the post-GC heap difference rises with N, roughly by B per step (direction only).

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| queue = N and used = (N+1)·k·s for every N (N+2 with a held batch) | Claim confirmed: the queue capacity bounds the batches held and the bytes follow it |
| used the same for every N while queue = N | Claim refuted: batches are empty or tiny. Check that the backlog was synced and that batches close on size, not on tail |
| used > (N+2)·(C+s) with no quota binding | Claim refuted: something bypasses the queue bound |
| queue < N and the reader consumed all 3000 entries | The limit was never reached (backlog too small or the stream stopped early): not confirmed. Increase ENTRIES |
| quotaControl: used ≈ 3C with queue ≤ 3 | Instrument and bound behave as traced: the known global cap binds and nb.batches=16 does not |
| quotaControl: used grows to 17·B | The quota is not working, or the configuration was not applied. The N rows are then not interpretable as "quota not binding" |

> **A3 (2026-12-10, before any reading) — B2f/B2g exact predictions and verdict mapping.** From source (64-bit,
> compressed oops, `ClassSize`): s = `ClassSize.ARRAYLIST` 40 + `KeyValue.heapSize()` (align(`FIXED_OVERHEAD`) 32 +
> align(16 + 1,068) = 1,088) + `WALKeyImpl.estimatedSerializedSizeOf()` 67 (encoded region name 32 + table name 9 +
> scope `column` 6 + 4 + sequence id 8 + write time 8) = **1,227 B**; k = ⌈65,536 / 1,227⌉ = **54**; B = k·s =
> **66,258 B** (C ≤ B < C + s). The pre-freeze instcheck read s = 1,227 and k = 54.
>
> | Arm | queue | used = batches · k · s | live `WAL$Entry` | reader in `put` |
> |---|---|---|---|---|
> | N1 | 1 | 2 · 66,258 = 132,516 | [108, 109] | yes |
> | N2 | 2 | 198,774 | [162, 163] | yes |
> | N4 | 4 | 331,290 | [270, 271] | yes |
> | N8 | 8 | 596,322 | [486, 487] | yes |
> | N16 | 16 | 1,126,386 | [918, 919] | yes |
> | N4hold (test holds one batch, k = 54 entries) | 4 | 6 · 66,258 = 397,548 | [324, 325] | yes |
> | quota (N=16, quota 3C = 196,608) | 3 | m · s, m = ⌈196,608 / 1,227⌉ = 161 → 197,547 | [161, 162] | no |
> | N = 0 | — | `IllegalArgumentException` at construction | — | — |
>
> All equalities are exact (frozen in `check-unit.py`, which computes them from the s read in the run and requires
> one s for all arms). Verdict (B2g as executed): **Refuted — does not cap** if any N arm has used > (N+2)·(C+s), or
> used is equal for every N while queue = N, or used follows N while the live entries do not; **Not confirmed** if
> queue < N in an N arm (limit not reached), or any band above is not met (including the quota control and an
> unreadable heap reading); **Invalid** if the readings are incomplete; **Confirmed — caps** if every band holds.
> Effect: Confirmed → caps; Refuted → does not cap; otherwise undetermined.

**B2h. Controls.**
- **Quota control:** the same workload with a cap known to bind (`replication.total.buffer.quota` = 3C) caps usage independently of N. This shows that `totalBufferUsed` really tracks the held batches.
- **Shipper-hold row:** taking exactly one batch frees exactly one slot and the plateau rises by exactly one B. This separates "queue capacity" from "something else stops the reader".
- **Fixed entries:** entry size and C are fixed, so only N varies.
- **Fresh state:** each test method gets a fresh WAL (`initWAL`) and a fresh `ReplicationSourceManager`, so no accounting carries over.
- **N = 0 row:** checks the lower boundary.

### B3. Cluster tier

**B3a. Environment and build.**
- **Host:** one Linux host with ≥ 8 GB RAM and ≥ 15 GB free on local disk at `$RUN` (e.g. `/mydata/<user>-s4/nb-batches`, not NFS). JDK 8 (or 11) and Maven.
- **Build** (from the local copy, never in the shared tree):

  ```
  cd $RUN/src
  mvn clean install -DskipTests -Dhadoop.profile=3.0
  mvn package assembly:single -DskipTests -Dhadoop.profile=3.0
  mkdir -p $RUN/a $RUN/b
  tar xzf hbase-assembly/target/hbase-2.6.7-bin.tar.gz -C $RUN/a
  tar xzf hbase-assembly/target/hbase-2.6.7-bin.tar.gz -C $RUN/b
  ```

  Use the `-bin` tarball (the `-client-bin` one has no server). Set `A=$RUN/a/hbase-2.6.7` and `B=$RUN/b/hbase-2.6.7`.
- **Two standalone clusters** (each one JVM = HMaster + RS + ZK, local filesystem):
  - **A (source):** the measured process.
  - **B (sink):** the peer.
- **Ports** (check they are free first: `ss -ltn | grep -E ':(2281|2282|162[0-3]0|163[0-3]0)\b'` prints nothing):
  - A: ZK 2281, master 16200/16210, RS 16220/16230.
  - B: ZK 2282, master 16300/16310, RS 16320/16330.
- **`$A/conf/hbase-env.sh`:**

  ```
  export HBASE_HEAPSIZE=3g
  export HBASE_LOG_DIR=$RUN/a/logs
  export HBASE_PID_DIR=$RUN/a/pids
  export HBASE_OPTS="$HBASE_OPTS -XX:+UseG1GC"
  ```

- **`$B/conf/hbase-env.sh`:** the same with `2g` and `$RUN/b/...`.
- **`$A/conf/hbase-site.xml`** (B is the same with `b`, ZK port 2282, ports 163x0, and no `replication.*` lines):

  | key | A value |
  |---|---|
  | `hbase.cluster.distributed` | `false` |
  | `hbase.rootdir` | `file://$RUN/a/root` (written out literally) |
  | `hbase.tmp.dir` | `$RUN/a/tmp` |
  | `hbase.zookeeper.quorum` | `localhost` |
  | `hbase.zookeeper.property.clientPort` | `2281` |
  | `hbase.zookeeper.property.dataDir` | `$RUN/a/zk` |
  | `hbase.master.port` / `hbase.master.info.port` | `16200` / `16210` |
  | `hbase.regionserver.port` / `hbase.regionserver.info.port` | `16220` / `16230` |
  | `hbase.unsafe.stream.capability.enforce` | `false` |
  | `hbase.wal.provider` | `filesystem` |
  | `hbase.regionserver.hlog.blocksize` | `1073741824` (WAL rolls at 0.5 × 1 GiB = 512 MiB, `AbstractFSWAL.java:493-495`, so the 400 MiB backlog stays in one WAL file and no EOF batch interferes) |
  | `replication.total.buffer.quota` | per phase, see B3b |

  `hbase.wal.dir` defaults under the rootdir.

> **A4 (2026-12-10, before any reading) — B3a/B3e runbook.** No source build or assembly: the node already holds
> the binary distribution built from the same pinned source with `-Dhadoop.profile=3.0` (environment.md §3); one copy
> `$R/hbase` (R = `/mydata/jingsong-s4-hbase/replication.source.nb.batches-ReplicationSourceWALReader-batchCount-run1`)
> serves A and B with separate conf dirs `$R/a/conf`, `$R/b/conf`. JVM settings come from the environment
> (`HBASE_HEAPSIZE` 3g for A, 2g for B; `HBASE_OPTS=-XX:+UseG1GC` + GC log; `HBASE_LOG_DIR`, `HBASE_PID_DIR`,
> `HBASE_IDENT_STRING` per cluster) instead of editing `hbase-env.sh`; each standalone JVM is started and stopped
> with `hbase-daemon.sh start|stop master` and the stop waits for the JVM itself. `hbase-site.xml` as in B3a, plus on A
> `hbase.hstore.compactionThreshold=100` (no minor compaction between baseline and plateau) and DEBUG level for
> `ReplicationSourceWALReader` and `ReplicationSourceShipper` in `log4j2.properties` (per-batch "Read k WAL
> entries" lines). Readiness = "Master has completed initialization" in the master log. Every step is scripted in
> `harness/run-cluster.sh` (run order P1N1, P1N3, P1N6, P2Q40, P3DEF; B started once; per run a fresh A). Step 8
> (drain) waits for 25 consecutive 1 s gauge samples at 0 (max 420 s), then counts the rows on B (recorded only),
> disables and removes the peer, and drops the table on B. A pre-freeze instcheck (`run-cluster.sh instcheck`: I1 =
> N 2, quota 1 GiB; I2 = N 6, quota 40 MiB; 1,600 rows each) exercises every band once.

**B3b. Knobs.**
- **Per-run peer config** (set online by `add_peer ... CONFIG`, which builds a fresh source):
  - `replication.source.nb.batches` N ∈ {1, 3, 6}.
  - `replication.source.size.capacity` C = 16777216 (16 MiB). This keeps (N+2)·C under 200 MiB, well below the heap.
- **RS-level** `replication.total.buffer.quota` in `$A/conf/hbase-site.xml` (needs A restart; every run restarts A anyway):
  - Phase 1 (runs N = 1, 3, 6): `1073741824` (1 GiB, not binding).
  - Phase 2 (positive control, N = 6): `41943040` (40 MiB, binding).
  - Phase 3 (defaults run): key absent, so 256 MiB. Peer without CONFIG, so N = 1 and C = 64 MiB.

**B3c. Workload.**
- **Table** `TestTable` with family `info0`, `REPLICATION_SCOPE => 1`, created on A only. It is deliberately absent on B.
- **Stall method:** with the table missing on B, every `replicate` attempt fails at the sink with a TableNotFound `RemoteException`. `hbase.replication.drop.on.deleted.table` defaults to false (`HBaseInterClusterReplicationEndpoint.java:190`), so the endpoint retries forever (`:545-590`). The shipper keeps its batch and the reader fills the queue.
- **Backlog:** written while the peer is still DISABLED, so the reader is idle (`ReplicationSourceWALReader.java:142-145`) and the backlog is full-size:

  ```
  $A/bin/hbase --config $A/conf pe --nomapred --oneCon=true --autoFlush=true --valueSize=65536 --rows=6400 sequentialWrite 1
  ```

  - `--autoFlush=true` sends one row per RPC, so there is one WAL entry per row.
  - Each entry is s ≈ 65,536 + about 200–300 bytes.
  - Total ≈ 6400 × 64 KiB = 400 MiB.
- **Batch arithmetic:**
  - k = ceil(16 MiB / s) ≈ 256 entries per batch. B ∈ [16 MiB, 16 MiB + s).
  - `nb.capacity` 25000 ≫ 256, so it does not bind.
  - The largest bound, (6+2) × B ≈ 128 MiB, is below 400 MiB, so the bound is reached.
  - Defaults run: 3 × 64 MiB = 192 MiB, also below 400 MiB.
- **Duration:** PE about 1–3 min. Reaching a plateau takes seconds. Each run is about 10 min including restarts.

**B3d. Observables and instruments.**
- **Accounted buffer** (the code's own usage value, RS-wide). The JMX gauge `source.walReaderEditsBufferUsage` in MBean `Hadoop:service=HBase,name=RegionServer,sub=Replication`:

  ```
  curl -s 'http://localhost:16210/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=Replication' | python3 -I -c 'import json,sys; b=json.load(sys.stdin)["beans"][0]; print(b.get("source.walReaderEditsBufferUsage"))'
  ```

  Sample every 2 s from `enable_peer` on. Plateau = the same value for 10 consecutive samples.
- **Actual heap** (live, after a full GC) of A's JVM (`PID=$(cat $RUN/a/pids/hbase-$USER-master.pid)`):
  - `jcmd $PID GC.class_histogram > hist-<phase>.txt`. This forces a full GC. Record the `Total` bytes, plus the summed instances and bytes of rows whose class ends in `KeyValue`.
  - Take it at baseline (after flush, before `enable_peer`) and at plateau.
  - Also `jcmd $PID GC.heap_info` as a cross-check.
- **Context:** the RS log lines "ReplicationSourceWALReaderThread : ... inited, replicationBatchSizeCapacity=..., replicationBatchQueueCapacity=N" (`ReplicationSourceWALReader.java:112-115`). They confirm the per-peer CONFIG took effect.
- **Cannot be observed directly:**
  - The queue occupancy itself. Infer it as plateau / B.
  - Which thread holds which batch. Optionally `jstack $PID | grep -A3 'wal-reader'` should show the reader in `LinkedBlockingQueue.put`.

> **A5 (2026-12-10, before any reading) — B3d/B3f instruments and exact predictions.**
> - **Gauge:** `source.walReaderEditsBufferUsage` read from A's RegionServer `/jmx` servlet (port 16230) by
>   `harness/gauge-poll.py`, every 1 s from `enable_peer` (NA for an unreadable sample). measure-lib's attach
>   `jmx`/`poll` cannot read it: it treats the `.` in the attribute name as a composite path (first instcheck attempt:
>   every sample NA, "source not found"). **Plateau** = 30 consecutive equal, non-zero samples (≥ 2 metrics2
>   refreshes), within 300 s.
> - **Live heap:** measure-lib `live-heap <A pid>` (histogram `Total` after `GC.run` + finalization, TLAB-free) at the
>   baseline, the plateau and after the drain, with live instances of `org.apache.hadoop.hbase.wal.WAL$Entry` (the
>   reader's decoded entries; the writer uses `FSWALEntry`). This replaces the raw `jcmd` reading; the `KeyValue`
>   count and `GC.heap_info` are recorded only.
> - **Direct disallow evidence:** JDK 8 `jstack` at the plateau — the `wal-reader` thread inside
>   `LinkedBlockingQueue.put` called from `ReplicationSourceWALReader.run` (runs P1N1–P1N6, P3DEF); for the quota
>   control P2Q40, ≥ 1 "can't read more edits from WAL as buffer usage" WARN in A's log and the reader not in `put`.
> - **Exact s from source:** a PE entry decodes to a `KeyValue` of 65,588 bytes (row 26, family `info0`, qualifier
>   `0`, value 65,536); s = 40 + 32 + align(16 + 65,588) = 65,608 + key estimate 66 (encoded name 32 + `TestTable` 9 +
>   scope `info0` 5 + 4 + 16) = **65,746**, plus 8 for each optional WALKey long that is present (nonceGroup, nonce,
>   origLogSeqNum): s ∈ {65,746, 65,754, 65,762, 65,770} (the instcheck read 65,762: nonceGroup and nonce present).
>   Every variant gives **k = 256** at C = 16 MiB, **k = 1,021** at C = 64 MiB and **m = 638** entries at the 40 MiB
>   quota (the batch that reaches the quota closes it; `checkBufferQuota` then stops the reader).
>
> | Run | Gauge plateau G (exact) | at s = 65,762 | Δ live `WAL$Entry` | Δ live heap |
> |---|---|---|---|---|
> | P1N1 (quota 1 GiB) | 3 · 256 · s | 50,505,216 (48.17 MiB) | [768, 769] | [0.95 G, G + 24 MiB] |
> | P1N3 | 5 · 256 · s | 84,175,360 (80.28 MiB) | [1,280, 1,281] | same |
> | P1N6 | 8 · 256 · s | 134,680,576 (128.44 MiB) | [2,048, 2,049] | same |
> | P2Q40 (N 6, quota 40 MiB) | 638 · s | 41,956,156 (40.01 MiB) | [638, 639] | same |
> | P3DEF (N 1, C 64 MiB, quota 256 MiB) | 3 · 1,021 · s | 201,429,006 (192.10 MiB) | [3,063, 3,064] | same |
> | every run, after the drain | 0 | 0 | [0, 1] vs baseline | recorded only |
>
> The Δ live band keeps the filed allowance: actual heap per entry exceeds the accounted s by ≈ 300 B of object
> headers (WAL$Entry, WALKeyImpl and its scope map, WALEdit list, `Pair`, `Long`), each batch adds its pre-sized
> `ArrayList(25000)` (≈ 100 KB), and the peer connection and failed-attempt buffers add a few MB; one in-flight
> request copy (≤ C = 16 MiB) is inside +24 MiB at C = 16 MiB. The filed "→ baseline ± 20 MiB" after the drain and
> the `KeyValue` counts become recorded only (not needed by the claim; lessons o26–o30); the drain is banded on the
> gauge and the live `WAL$Entry` count.

**B3e. Procedure.**
Repeat steps 1–9 for each run R ∈ {N=1, N=3, N=6 (Phase 1); N=6 (Phase 2); defaults (Phase 3)}.

0. **Once:** start B: `$B/bin/start-hbase.sh --config $B/conf` (or `HBASE_CONF_DIR=$B/conf $B/bin/start-hbase.sh`). Wait until `echo status | $B/bin/hbase --config $B/conf shell -n` reports 1 server.
1. **Clean start of A.** Set `replication.total.buffer.quota` in `$A/conf/hbase-site.xml` for the phase. Then `rm -rf $RUN/a/root $RUN/a/tmp $RUN/a/zk` and `HBASE_CONF_DIR=$A/conf $A/bin/start-hbase.sh`. Wait for 1 server.
2. **Create the table on A only:** `create 'TestTable', {NAME => 'info0', REPLICATION_SCOPE => 1}`. On B, `exists 'TestTable'` must be false.
3. **Add the peer, disabled.** Phase 1/2 uses CONFIG; Phase 3 omits it:

   ```
   add_peer 'p1', CLUSTER_KEY => "localhost:2282:/hbase", STATE => "DISABLED", CONFIG => { "replication.source.nb.batches" => "<N>", "replication.source.size.capacity" => "16777216" }
   ```

   Check the A log for `replicationBatchQueueCapacity=<N>` and that the source connected to B's ZK ("is replicating from cluster=... to cluster=...").
4. **Write the backlog** (PE command, B3c). Then `flush 'TestTable'` on A, so memstore data does not confound the heap reading. Then wait 30 s.
5. **Baseline:**
   - The gauge (expect 0).
   - `jcmd $PID GC.class_histogram > $RUN/out/R-base.txt`.
   - `du -sb $RUN/a/root` (WAL ≈ 400 MiB, for the record).
6. **Start the reader:** `enable_peer 'p1'`. Sample the gauge every 2 s until it plateaus, max 5 min.
7. **At plateau:** read the gauge, run `jcmd $PID GC.class_histogram > $RUN/out/R-plateau.txt`, and optionally `jstack $PID > $RUN/out/R-jstack.txt`.
8. **Drain control:**
   - On B: `create 'TestTable', {NAME => 'info0'}`.
   - Sample the gauge until it falls to ≤ 1 batch and then 0. The backlog ships (400 MiB to B; the endpoint's retry sleep can be up to `sleepforretries × multiplier`, so allow up to 5 min).
   - On A: `disable_peer 'p1'`, then `remove_peer 'p1'` (after draining, so no stuck shipper batch is left).
   - On B: `disable 'TestTable'; drop 'TestTable'`.
9. **Stop A:** `HBASE_CONF_DIR=$A/conf $A/bin/stop-hbase.sh`. `jps` shows only B's `HMaster`.

10. **After all runs:** stop B (`HBASE_CONF_DIR=$B/conf $B/bin/stop-hbase.sh`). `jps` shows no `HMaster` or `HRegionServer`. Then `rm -rf $RUN/a/root $RUN/b/root $RUN/*/tmp $RUN/*/zk`. Keep `$RUN/out` and the logs.

**B3f. Predictions.**
Here B = one full batch = k × s ≈ 16 MiB + < 66 KB. Δlive = plateau `Total` − baseline `Total` from the class histogram.

| Run | Gauge plateau | Δ KeyValue instances | Δlive heap |
|---|---|---|---|
| N=1, quota 1 GiB | 3 × B ∈ [48.0, 48.2] MiB | ≈ 3 × 256 = 768 | ≈ gauge (0.9× … gauge + 24 MiB) |
| N=3, quota 1 GiB | 5 × B ∈ [80.0, 80.4] MiB | ≈ 1280 | ≈ gauge (same band) |
| N=6, quota 1 GiB | 8 × B ∈ [128.0, 128.6] MiB | ≈ 2048 | ≈ gauge (same band) |
| N=6, quota 40 MiB (control) | ∈ [40.0, 40.1] MiB, not 128 MiB | ≈ 640 | ≈ 40 MiB (same band) |
| defaults (N=1, C=64 MiB, quota 256 MiB) | 3 × 64 MiB ∈ [192.0, 192.2] MiB, below 256 MiB | ≈ 3 × 1022 | ≈ gauge (same band) |
| any run, after drain | → 0 | → baseline | → baseline ± 20 MiB |

- Steps between runs: about +32 MiB from N=1→3 and +48 MiB from N=3→6, i.e. +16 MiB (one B) per unit of N.
- Allowance in the Δlive band: up to one in-flight serialized request (≈ C) plus noise.
- The claim is wrong if any of these is seen:
  - The N=1/3/6 plateaus are equal within 1 batch.
  - Any plateau exceeds (N+2) × (C + s) while the quota is 1 GiB.
  - Δlive heap stays flat while the gauge moves, which would mean the accounting does not reflect heap and nb.batches does not govern real memory.

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| Gauge plateaus at (N+2)·B for N = 1, 3, 6, Δlive ≈ gauge, and drain returns both to baseline | Claim confirmed: nb.batches caps the replication buffer in real heap |
| Gauge plateaus at (N+1)·B | The bound holds, but the shipper's batch was not counted. Check that the shipper actually took a batch (log "Shipper from source ... got entry batch"). Still confirms that usage follows N |
| Gauge rises past (N+2)·(C+s) with quota 1 GiB | Claim refuted: the queue bound is bypassed |
| Gauge identical across N=1/3/6 | Claim refuted, unless the backlog was not reached. Check the plateau against the WAL size and look for EOF batches (WAL rolled) |
| Gauge follows N but Δlive heap does not move | The accounting moves but real heap does not: the claim is refuted for actual memory |
| Control N=6/quota 40 MiB plateaus at ≈ 40 MiB | The known cap binds on the same workload, so the instruments respond to a binding cap. Phase 1's larger values are then due to nb.batches, not to an unbounded reader |
| Control does not cap (≈ 128 MiB) | The quota was not applied (configuration error): Phase 1 not interpretable until fixed |
| Plateau never reached within 5 min, or gauge stays 0 after `enable_peer` | Source not running (peer UUID not obtained, B down): not confirmed. Fix and re-run |

> **A6 (2026-12-10, before any reading) — B3g verdict mapping as executed by the frozen `harness/check-cluster.py`.**
> Invalid: a run's readings missing or incomplete. Not confirmed: a Phase-1 plateau not reached or the gauge 0/NA
> (source not running); the control at ≥ 6 · C (quota not applied); or any band of A5 not met. Refuted — does not
> cap: a Phase-1 G > (N+2)·(C + 66,000); the Phase-1 plateaus within one C of each other; or the gauge follows N while
> Δ live heap stays flat (all Phase-1 Δ live bands missed, spread < 16 MiB). Confirmed — caps: every band holds, or
> (B3g row 2) every Phase-1 G and Δ `WAL$Entry` sit at (N+1) batches with every other band held. Effect: Confirmed →
> caps; Refuted → does not cap; otherwise undetermined.

**B3h. Controls.**
- **Positive control:** the binding RS-wide quota on the same workload (Phase 2).
- **Drain control:** creating the table on B lets the same source ship, and the gauge and heap return to baseline. This shows the held memory is the shipper/queue backlog and not memstore, cache or leaks.
- **Flush before baseline:** removes memstore data. Taking the baseline after the flush also absorbs MSLAB chunk-pool retention. No client writes happen between baseline and plateau.
- **Fresh A per run:** a fresh rootdir per run means no leftover queues, WALs or buffer accounting (see A3 on the termination asymmetry). The WAL roll size is above the backlog, so no EOF batches.
- **Per-peer CONFIG:** confirmed by the reader's init log line (`:112-115`).
- **Defaults run:** shows which limit binds out of the box (nb.batches, not the quota).

**B4. Risks and cleanup.**
- **Disk:** per run, about 400 MiB WAL and 400 MiB of HFiles on A, plus about 400 MiB on B after the drain. Each run wipes A. Drop the table on B each run. Keep ≥ 15 GB free at `$RUN`. Never point any dir at NFS or shared storage.
- **Memory:** A 3 GB heap, B 2 GB heap, plus the Maven/test JVM in the unit tier. Do not run the two tiers at the same time on a small host.
- **Ports:** listed in B3a. Check before starting. MiniDFS/MiniHBase in the unit tier pick random ports.
- **Processes:**
  - After every run, `jps` must show no A `HMaster`. At the end, no `HMaster`, `HRegionServer`, `HQuorumPeer`, PE or surefire JVMs.
  - Kill leftovers with `kill $(cat $RUN/{a,b}/pids/*.pid)` only if `stop-hbase.sh` fails.
  - The unit test interrupts and joins its reader. The MiniDFS cluster is shut down in `tearDownAfterClass`.
- **Shared tree:** build only in `$RUN/src`. The new test file exists only there.
- **Cleanup:** `rm -rf $RUN/a/root $RUN/b/root $RUN/*/tmp $RUN/*/zk $RUN/src/*/target` after copying `$RUN/out`, the logs and the surefire reports.

> **A7 (2026-12-10, before any reading) — harness and analysis scripts frozen with this file.** Run 1 uses these files
> unchanged (stage-4 harness folder of this case); each analysis script was run on hand-made known-answer inputs
> for every verdict branch and on the real pre-freeze instcheck output (unit: warm-up, N1, N2hold, quota; cluster: I1,
> I2), all as expected (results file §1.2):
>
> | File | sha256 |
> |---|---|
> | `check-unit.py` | `855f6880e722db578455ed2ff81e750998eb9e9ec65e7042c9ce267d91d1101d` |
> | `check-cluster.py` | `71a180b4279954815cc74c09377ef167b96b408d6fd38b2d62c4a880fa5c2e8a` |
> | `gauge-poll.py` | `c6d2ea77074a4496c0537a9c2818d2c37f5ceef902fcca65c6a11e7946724487` |
> | `TestNbBatchesBound.java` | `a0011ba81a0a0422c7a43cf38db22930e6b56b1da7ae17e6d7267559951c8386` |
> | `run-unit.sh` | `b14fd3088f30ef0a1aaeef9516d3fffbbf8beb151f03de1c9a717d1cd8f9fb0c` |
> | `run-cluster.sh` | `86dfe9f3ce5ee81179fdac37cdc975268405bef1ce1deb3e59446f429ae19195` |
> | `chain.sh` | `3e1334f401e0629f6a66b3d03f12b4353644865f527f0f4e989061c59f3ec774` |

## C. Sources read

hbase-server/src/main/java/org/apache/hadoop/hbase/replication/regionserver/ReplicationSourceWALReader.java
hbase-server/src/main/java/org/apache/hadoop/hbase/replication/regionserver/WALEntryBatch.java
hbase-server/src/main/java/org/apache/hadoop/hbase/replication/regionserver/ReplicationSourceManager.java
hbase-server/src/main/java/org/apache/hadoop/hbase/replication/regionserver/ReplicationSourceShipper.java
hbase-server/src/main/java/org/apache/hadoop/hbase/replication/regionserver/ReplicationSource.java
hbase-server/src/main/java/org/apache/hadoop/hbase/replication/regionserver/SerialReplicationSourceWALReader.java
hbase-server/src/main/java/org/apache/hadoop/hbase/replication/regionserver/HBaseInterClusterReplicationEndpoint.java
hbase-server/src/main/java/org/apache/hadoop/hbase/replication/regionserver/PeerProcedureHandlerImpl.java
hbase-server/src/main/java/org/apache/hadoop/hbase/replication/regionserver/Replication.java
hbase-server/src/main/java/org/apache/hadoop/hbase/replication/regionserver/RecoveredReplicationSource.java (class header only)
hbase-server/src/main/java/org/apache/hadoop/hbase/replication/HBaseReplicationEndpoint.java (grep)
hbase-server/src/main/java/org/apache/hadoop/hbase/replication/WALEntryFilter.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/wal/AbstractFSWAL.java (roll size)
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/wal/WALUtil.java (grep)
hbase-server/src/main/java/org/apache/hadoop/hbase/wal/WAL.java (interface header)
hbase-server/src/main/java/org/apache/hadoop/hbase/LocalHBaseCluster.java (grep)
hbase-server/src/main/java/org/apache/hadoop/hbase/master/HMasterCommandLine.java (grep)
hbase-replication/src/main/java/org/apache/hadoop/hbase/replication/ReplicationUtils.java
hbase-common/src/main/java/org/apache/hadoop/hbase/HConstants.java
hbase-common/src/main/resources/hbase-default.xml (grep)
hbase-hadoop-compat/src/main/java/org/apache/hadoop/hbase/replication/regionserver/MetricsReplicationGlobalSourceSource.java
hbase-hadoop-compat/src/main/java/org/apache/hadoop/hbase/replication/regionserver/MetricsReplicationSource.java
hbase-hadoop2-compat/src/main/java/org/apache/hadoop/hbase/replication/regionserver/MetricsReplicationGlobalSourceSourceImpl.java
hbase-server/src/test/java/org/apache/hadoop/hbase/replication/regionserver/TestBasicWALEntryStream.java
hbase-server/src/test/java/org/apache/hadoop/hbase/replication/regionserver/TestBasicWALEntryStreamFSHLog.java
hbase-server/src/test/java/org/apache/hadoop/hbase/replication/regionserver/WALEntryStreamTestBase.java
hbase-server/src/test/java/org/apache/hadoop/hbase/replication/regionserver/TestGlobalReplicationThrottler.java
hbase-mapreduce/src/test/java/org/apache/hadoop/hbase/PerformanceEvaluation.java
hbase-shell/src/main/ruby/shell/commands/add_peer.rb
hbase-annotations/src/test/java/org/apache/hadoop/hbase/testclassification/MediumTests.java
conf/hbase-site.xml
conf/hbase-env.sh
pom.xml (surefire groups and profiles)
CHANGES.md (HBASE-15995 entry)
RELEASENOTES.md (HBASE-17314 entry)
https://docs.oracle.com/javase/8/docs/api/java/util/concurrent/LinkedBlockingQueue.html (cited for the documented `put` and constructor contract; not fetched in this session)
https://issues.apache.org/jira/browse/HBASE-15995 (cited from CHANGES.md; not fetched)
https://issues.apache.org/jira/browse/HBASE-17314 (cited from RELEASENOTES.md; not fetched)

## D. Stage-4 feedback

- **2026-12-10, stage 4 run 1 (node `pc82`, Jingsong's HBase share):** results file
  `experiments/capacity-enforcement-exp/hbase/stage4-runtime-verification/jingsong/results/replication.source.nb.batches-ReplicationSourceWALReader-batchCount--autonomous.md`.
  Frozen version sha256 `59bfc930b290d8e132e2a69a6979afd72168d0bffebc074e45d1b0d21d86e6f2` (amendments A1–A7, all
  dated 2026-12-10 and made before any run-1 reading).
- **Unit (B2): Confirmed — caps.** queue = N and accounted bytes exactly (N+1)·54·1,227 for N = 1, 2, 4, 8, 16
  (132,516 … 1,126,386 B), 6 batches with one held, reader blocked in `LinkedBlockingQueue.put`, live `WAL$Entry`
  exactly (N+1)·54; quota control 197,547 B with queue 3; N = 0 rejected (31/31 bands).
- **Cluster (B3): Confirmed — caps.** RS gauge exactly (N+2)·256·65,762 = 48.17 / 80.28 / 128.44 MiB for N = 1 / 3 / 6,
  live heap +47.9 / +80.4 / +129.3 MiB with Δ live `WAL$Entry` = (N+2)·256, reader blocked in `put`; quota-40 MiB
  control 40.01 MiB; shipped defaults 192.10 MiB (3 × 1,021 entries, below the 256 MiB quota); all released by the
  drain (35/35 bands).
- **Effect:** caps. **Outcome class:** true positive (estimate positive).
- **Notes for stage 3 (not applied):** each batch's pre-sized `ArrayList(nb.capacity)` (≈ 100 KB at 25,000) is outside
  the accounting, so with small edits real heap per batch is ≈ 3× the accounted bytes (unit: ≈ 194 KB live per 66 KB
  batch); puts from the 2.x client carry nonceGroup and nonce in each WALKey (+16 B per entry).

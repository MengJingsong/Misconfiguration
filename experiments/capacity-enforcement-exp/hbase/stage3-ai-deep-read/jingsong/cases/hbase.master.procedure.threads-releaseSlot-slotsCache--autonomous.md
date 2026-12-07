# hbase.master.procedure.threads — verification solution  <!-- file: cases/hbase.master.procedure.threads-releaseSlot-slotsCache--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | [`WALProcedureStore.java:701`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-procedure/src/main/java/org/apache/hadoop/hbase/procedure2/store/wal/WALProcedureStore.java#L701) — `slotsCache.offer(slot);` in `releaseSlot(ByteSlot)`. The given line is not an `if`; it is the capacity-style call `Queue.offer` (which on a bounded queue is the capacity check, returning `false` when full). The only comparison on this release path is in the helper called one line earlier, `ByteSlot.reset()` ([`ByteSlot.java:53`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-procedure/src/main/java/org/apache/hadoop/hbase/procedure2/util/ByteSlot.java#L53), `buf.length > RESET_THRESHOLD`), treated here as a secondary check and used as a positive control. |
| Pinned source | `rel/2.6.7` |
| Session / date | autonomous agent, 2026-12-07 |
| Estimate | `negative` — `slotsCache` is an unbounded `LinkedTransferQueue`, so `offer` at line 701 never refuses a slot, and `acquireSlot` makes a new `ByteSlot` whenever the cache is empty. The slot count `numSlots` (from `hbase.master.procedure.threads`) only sets the pre-fill (a floor) and the sync batch size. It does not cap how many `ByteSlot` buffers the pool keeps. In 2.6.7 daemons this write path does not run at all (the store is deprecated and only loaded for migration). |
| Ground | The pool has no upper bound. `LinkedTransferQueue` is unbounded (`offer` always returns `true`). The only size comparison on the release path (`RESET_THRESHOLD`, 64 MiB) limits the buffer each slot keeps, not the number of slots. The number of slots kept is the highest number of concurrent `insert/update/delete` callers ever seen, or `numSlots` if that is larger, and each keeps a buffer of up to 64 MiB for the life of the store. So retained memory follows writer concurrency and procedure size, not `numSlots`. In an HBase 2.6.7 HMaster the WAL store only runs `start/recoverLease/load/stop` during migration (`RegionProcedureStore.java:176-243`), so no slot is ever released there. |

> **Link rule.** Two places must be links: the constraint's declaration (A1) and the check
> (Entry pointer row and A3). Both are links at tag `rel/2.6.7`.

## A. Constraint trace

**A1. The constraint.**
- **Name:** `hbase.master.procedure.threads`, which becomes the `numSlots` argument of `WALProcedureStore.start(int numSlots)`. This is the value that sizes the slot pool that line 701 returns slots to.
- **Kind:** configuration key (integer).
- **Declaration:** [`MasterProcedureConstants.java:28`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/master/procedure/MasterProcedureConstants.java#L28) (`MASTER_PROCEDURE_THREADS = "hbase.master.procedure.threads"`), with `DEFAULT_MIN_MASTER_PROCEDURE_THREADS = 16` at `MasterProcedureConstants.java:29`. There is **no** `hbase-default.xml` entry (grep finds none).
- **Unit:** a count (executor threads, which equals store slots).
- **Default:** computed in `HMaster.java:1822-1830` as `max(availableProcessors/4, 16)`. A value ≤ 0 is rejected with a warning and replaced by that default. With no xml default, the Java expression wins.
- **Path to the store:** `HMaster` calls `procedureStore.start(numThreads)` (`HMaster.java:1835`) on a `RegionProcedureStore` (`HMaster.java:1809`), which saves it (`RegionProcedureStore.java:102`). `RegionProcedureStore.recoverLease` → `tryMigrate` then calls `new WALProcedureStore(conf, leaseRecovery).start(numThreads)` (`RegionProcedureStore.java:176-177`). Other callers pass a literal instead: `WALProcedureStore.main` uses `start(16)` (`WALProcedureStore.java:1409`), and tests and tools use their own values (`TestWALProcedureStore` 1, `TestStressWALProcedureStore` 8).
- **How to set it:** `hbase-site.xml` on the HMaster. Read once at master start, so a change needs a master restart (it is not part of the online `update_config` path).
- **Process that reads it:** HMaster.
- **Other sources of the same bound:**
  - `ByteSlot.RESET_THRESHOLD = 64 << 20` (a hard-coded constant, [`ByteSlot.java:45`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-procedure/src/main/java/org/apache/hadoop/hbase/procedure2/util/ByteSlot.java#L45)). It limits how large a buffer a slot may keep.
  - `runningProcCount`, set by `setRunningProcedureCount` (`WALProcedureStore.java:372-374`, clamped to `slots.length`), which becomes `syncMaxSlot` (`WALProcedureStore.java:831`).

**A2. What it caps.** Nominally, `numSlots` is the size of the slot pool. It sets the size of the `slots[]` sync array and the number of `ByteSlot` objects pre-loaded into `slotsCache` (`WALProcedureStore.java:279-285`).

The memory involved is HMaster heap, or the heap of any JVM that hosts a `WALProcedureStore`. It is held as `ByteSlot` objects, each a growable `byte[]` (`ByteSlot.java:48`) holding one serialized procedure WAL entry.

There is no explicit comparison at line 701. Implicitly, the quantity being "compared" is the cache's own capacity: `LinkedTransferQueue` has none (`remainingCapacity()` is `Integer.MAX_VALUE`). The comparison that does exist on this path is `buf.length > RESET_THRESHOLD` (`ByteSlot.java:53`), which compares one slot's buffer capacity with 64 MiB.

**A3. Mechanism.**
1. **Pool creation.** In `start(numSlots)` (`WALProcedureStore.java:272-285`), `slots = new ByteSlot[numSlots]` and `slotsCache = new LinkedTransferQueue<>()` (`WALProcedureStore.java:281-282`; the field is declared unbounded at `:183`). The loop `while (slotsCache.size() < numSlots) slotsCache.offer(new ByteSlot())` (`:283-285`) pre-fills `numSlots` empty slots, each with `buf == null`. This is the only place `numSlots` is compared with the cache size.
2. **Acquire.** Every `insert/update/delete` (`:530, :564, :593, :613, :638, :675`) first calls `acquireSlot()` (`:694-697`): `slotsCache.poll()`, or **`new ByteSlot()` when the cache is empty**. Nothing blocks or refuses here, so every concurrent caller gets its own slot.
3. **Serialize.** The procedure is serialized into the slot (`ProcedureWALFormat.writeEntry` → `writeDelimitedTo(slot)`, `ProcedureWALFormat.java:203-213`). The buffer grows by doubling up to 8 MiB, then by 1 MiB steps or straight to the size needed (`ByteSlot.java:103-118`). There is no size limit while the slot is in use.
4. **Push.** `pushData` (`WALProcedureStore.java:710-760`) blocks the caller while `slotIndex >= syncMaxSlot` (`:730`), with `syncMaxSlot = runningProcCount ≤ numSlots`. This bounds how many slots sit in one sync batch (`slots[slotIndex++] = slot`, `:740`). It does **not** bound slots already acquired and filled by callers waiting at `:730`.
5. **Release** (`releaseSlot`, `:699-702`), in the `finally` of every write method:
   - `slot.reset()`: the check [`ByteSlot.java:53`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-procedure/src/main/java/org/apache/hadoop/hbase/procedure2/util/ByteSlot.java#L53) `if (buf != null && buf.length > RESET_THRESHOLD) buf = null;`. A buffer over 64 MiB is dropped (GC-eligible). A buffer of 64 MiB or less is **kept**.
   - then **[`slotsCache.offer(slot)` at `WALProcedureStore.java:701`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-procedure/src/main/java/org/apache/hadoop/hbase/procedure2/store/wal/WALProcedureStore.java#L701)**, which always succeeds. The return value is ignored, and no slot is ever discarded.

**Outcomes at the limit:** none. Releasing more than `numSlots` slots just grows the cache. The cache is never trimmed: `stop()` (`:321-353`) does not clear it, and only a later `start()` replaces it.

**Result:** after a burst of M concurrent writers, `slotsCache.size() = max(numSlots, peak concurrent holders)`, and each slot keeps up to 64 MiB until the store object becomes unreachable.

**Bypass:** the store is deprecated (class javadoc, `WALProcedureStore.java:110-112`). In 2.6.7 the master's store is `RegionProcedureStore`, and the WAL store is used only in `tryMigrate`. There it calls `start`, `recoverLease`, `load` and `stop`; the subsequent `update(proc)` calls (`RegionProcedureStore.java:224`) go to the region store. So in a daemon, `releaseSlot` is never reached. The pool exists only during migration, holding `numThreads` empty slots.

**A4. Other consumers.**
- **On HMaster heap:**
  - the procedures themselves (`ProcedureExecutor` maps);
  - the WAL store's `ProcedureStoreTracker` bitmaps and the `ProcedureWALFile` list;
  - the `CircularFifoQueue<SyncMetrics>` (`:301-302`).
  - In 2.6.7 daemons, the dominant consumer is the `RegionProcedureStore`'s master local region (memstore, block cache).
- **On disk:** the `pv2-*.log` files under `<WAL root>/MasterProcWALs`. These are governed by `hbase.procedure.store.wal.roll.threshold` and by log cleanup, not by this pool.

**A5. Evidence beyond the source.**
- Class javadoc, `WALProcedureStore.java:110-112`: "@deprecated Since 2.3.0, will be removed in 4.0.0. Keep here only for rolling upgrading, now we use the new region based procedure store."
- JDK 8 `LinkedTransferQueue` javadoc: "an unbounded TransferQueue … `offer` … As the queue is unbounded, this method will never return false" (https://docs.oracle.com/javase/8/docs/api/java/util/concurrent/LinkedTransferQueue.html#offer-E-).
- Existing tests `TestStressWALProcedureStore` (8 slots, 8 writer threads) and `TestWALProcedureStore` (1 slot) drive the store in-JVM and show the harness pattern.
- HBASE-23326 (region-based procedure store, 2.3.0) is the change that retired this store: https://issues.apache.org/jira/browse/HBASE-23326. Not re-read here; the in-tree deprecation note is what this solution relies on.

## B. Verification solution

**B1. Claim under test.** For a `WALProcedureStore` started with `numSlots` slots, the number of `ByteSlot` objects kept in `slotsCache`, and the heap they hold, is **not** capped by `numSlots`. After M concurrent writers with M > `numSlots`, the cache holds about M slots, each keeping its serialized-procedure buffer (≤ 64 MiB). Retained memory therefore grows with M × entry size and is the same for every `numSlots` < M. The only bound that does bind on this path is per slot: a buffer over 64 MiB is dropped on release.

### B2. Unit tier

**B2a. Environment and build.**
- **Toolchain:** Linux, JDK 8, Maven ≥ 3.5.
- **Source copy:** copy the tree to local disk first, never building in the shared copy: `rsync -a ~/hbase-2.6.7/ /mydata/s4-slots/hbase-src/`. All commands below run in `/mydata/s4-slots/hbase-src`.
- **Test location:** add `hbase-procedure/src/test/java/org/apache/hadoop/hbase/procedure2/store/wal/TestSlotsCacheBound.java`. It is in the same package as `WALProcedureStore` and uses `ProcedureTestingUtility.createWalStore` and `TestProcedure`.
- **Build:** `mvn -pl hbase-procedure -am install -DskipTests -Dhadoop.profile=3.0`
- **Run:** `mvn -pl hbase-procedure test -Dtest=TestSlotsCacheBound -Dhadoop.profile=3.0 -Dsurefire.Xmx=3g -Dtest.output.tofile=false`. The test is tagged `MediumTests`, so it runs in the second surefire execution.
- **JVM options:** the module's surefire argLine (`-enableassertions -Xmx${surefire.Xmx}`).
- **Data:** the test data dir is under `hbase-procedure/target/test-data/` in the local copy.

Test source (complete; readings are printed as `SLOTREADING` lines):

```java
package org.apache.hadoop.hbase.procedure2.store.wal;

import java.lang.management.ManagementFactory;
import java.lang.reflect.Field;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.LinkedTransferQueue;
import java.util.concurrent.atomic.AtomicLong;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.fs.FileSystem;
import org.apache.hadoop.fs.Path;
import org.apache.hadoop.hbase.HBaseCommonTestingUtility;
import org.apache.hadoop.hbase.procedure2.ProcedureTestingUtility;
import org.apache.hadoop.hbase.procedure2.ProcedureTestingUtility.LoadCounter;
import org.apache.hadoop.hbase.procedure2.ProcedureTestingUtility.TestProcedure;
import org.apache.hadoop.hbase.procedure2.util.ByteSlot;
import org.apache.hadoop.hbase.testclassification.MasterTests;
import org.apache.hadoop.hbase.testclassification.MediumTests;
import org.apache.hadoop.hbase.util.CommonFSUtils;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

@Tag(MasterTests.TAG)
@Tag(MediumTests.TAG)
public class TestSlotsCacheBound {
  private static final Logger LOG = LoggerFactory.getLogger(TestSlotsCacheBound.class);
  private static final int MiB = 1 << 20;
  private static final AtomicLong PROC_ID = new AtomicLong(1);
  private final HBaseCommonTestingUtility htu = new HBaseCommonTestingUtility();

  @SuppressWarnings("unchecked")
  private static LinkedTransferQueue<ByteSlot> cache(WALProcedureStore s) throws Exception {
    Field f = WALProcedureStore.class.getDeclaredField("slotsCache");
    f.setAccessible(true);
    return (LinkedTransferQueue<ByteSlot>) f.get(s);
  }

  private static long retained(LinkedTransferQueue<ByteSlot> q) {
    long t = 0;
    for (ByteSlot b : q) {
      if (b.getBuffer() != null) t += b.getBuffer().length;
    }
    return t;
  }

  private static long heapAfterGc() throws InterruptedException {
    for (int i = 0; i < 3; i++) { System.gc(); Thread.sleep(200); }
    return ManagementFactory.getMemoryMXBean().getHeapMemoryUsage().getUsed();
  }

  private WALProcedureStore newStore(int numSlots, Path dir) throws Exception {
    Configuration conf = htu.getConfiguration();
    conf.setBoolean(CommonFSUtils.UNSAFE_STREAM_CAPABILITY_ENFORCE, false);
    conf.setBoolean(WALProcedureStore.USE_HSYNC_CONF_KEY, false);
    WALProcedureStore s = ProcedureTestingUtility.createWalStore(conf, dir);
    s.start(numSlots);
    s.recoverLease();
    s.load(new LoadCounter());
    return s;
  }

  /** M writers, R rounds; each round: all M insert one S-byte procedure at once, then delete it. */
  private void runOne(String label, int numSlots, int writers, int payload, int rounds)
    throws Exception {
    Path dir = new Path(htu.getDataTestDir(), "slots-" + label);
    FileSystem fs = dir.getFileSystem(htu.getConfiguration());
    WALProcedureStore store = newStore(numSlots, dir);
    LinkedTransferQueue<ByteSlot> q = cache(store);
    LOG.info("SLOTREADING {} phase=afterStart numSlots={} M={} S={} cacheSize={} retained={}",
      label, numSlots, writers, payload, q.size(), retained(q));
    for (int r = 0; r < rounds; r++) {
      CountDownLatch go = new CountDownLatch(1);
      List<Thread> ts = new ArrayList<>();
      for (int w = 0; w < writers; w++) {
        Thread t = new Thread(() -> {
          try {
            go.await();
            long id = PROC_ID.getAndIncrement();
            store.insert(new TestProcedure(id, 0, new byte[payload]), null);
            store.delete(id);
          } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
          }
        });
        t.start();
        ts.add(t);
      }
      go.countDown();
      for (Thread t : ts) t.join();
    }
    int maxBatch = 0;
    for (WALProcedureStore.SyncMetrics m : store.getSyncMetrics()) {
      maxBatch = (int) Math.max(maxBatch, m.getSyncedEntries());
    }
    long heapWith = heapAfterGc();
    int size = q.size();
    long ret = retained(q);
    store.stop(false);
    long heapStopped = heapAfterGc(); // stop() does not clear slotsCache
    q = null;
    store = null;
    long heapGone = heapAfterGc();
    LOG.info("SLOTREADING {} phase=afterWorkload numSlots={} M={} S={} rounds={} cacheSize={} "
      + "retained={} maxSyncBatch={} heapWith={} heapStopped={} heapGone={} heapDelta={}",
      label, numSlots, writers, payload, rounds, size, ret, maxBatch, heapWith, heapStopped,
      heapGone, heapWith - heapGone);
    fs.delete(dir, true);
  }

  @Test
  public void testGrid() throws Exception {
    int[] slotsValues = { 4, 16, 64 };
    int[] writerValues = { 1, 4, 16, 64, 128 };
    for (int n : slotsValues) {
      for (int m : writerValues) {
        runOne("n" + n + "-m" + m, n, m, 1 * MiB, 3);
      }
    }
  }

  @Test
  public void testResetThresholdControl() throws Exception {
    runOne("reset60", 4, 1, 60 * MiB, 1); // buffer <= 64 MiB: kept
    runOne("reset80", 4, 1, 80 * MiB, 1); // buffer > 64 MiB: dropped by ByteSlot.reset()
  }
}
```

**B2b. Knobs.**
- **`numSlots` ∈ {4, 16, 64}.** This is the value `hbase.master.procedure.threads` feeds into `start()`, passed directly here. The values cover below, at and well above the 2.6.7 default of 16.
- **Writer concurrency M ∈ {1, 4, 16, 64, 128}.** The values fall on both sides of each `numSlots`.
- **Payload S.** 1 MiB for the grid. For the reset control, 60 MiB and 80 MiB, which bracket `RESET_THRESHOLD` = 64 MiB.
- **Fixed settings:** rounds R = 3. `hbase.procedure.store.wal.use.hsync=false` (speed only). `hbase.unsafe.stream.capability.enforce=false` (the local FS lacks hsync capability). All other store keys stay at their defaults.

**B2c. Workload.**
- **What each round does:** M threads are released together by a latch. Each calls `insert` with a procedure whose state is S bytes, then `delete`.
- **Why all M threads hold a slot at once:** each thread acquires a slot and serializes into it before `pushData`. A thread beyond `syncMaxSlot = numSlots` waits at `WALProcedureStore.java:730` while still holding its filled slot, and all others wait for the sync (`:754`). So when M > `numSlots`, about M slots are held at once and must all have been allocated, M − `numSlots` of them by `new ByteSlot()` at `:696`.
- **Arithmetic:** each insert slot grows to b(S), with S ≤ b(S) ≤ 2S + 128 bytes. For S = 1 MiB and M = 128 that is ≥ 128 MiB retained, against `numSlots` × 2 MiB = 8 MiB, the most that 4 slots could hold.
- **Disk:** WAL bytes written are ≤ 128 × 3 × 1 MiB ≈ 384 MiB per run (deleted after each run). Rolls at 32 MiB, and fully deleted logs are removed at roll.

**B2d. Observables and instruments.**
- `slotsCache.size()` and the sum of `ByteSlot.getBuffer().length`, read by reflection after start and after the workload.
- `max(getSyncMetrics().syncedEntries)`, the largest sync batch.
- Heap used after `System.gc()` ×3 (`MemoryMXBean`) at three points: with the store alive, after `stop()`, and after dropping the store. `heapWith − heapGone` is the heap the pool held.
- **Not directly observable:**
  - the exact peak concurrency, which is inferred from the cache size;
  - the exact growth of b(S), which depends on protobuf's write chunking. The ratio `retained/(cacheSize·S)` gives it.

**B2e. Procedure.**
1. `mkdir -p /mydata/s4-slots && rsync -a ~/hbase-2.6.7/ /mydata/s4-slots/hbase-src/ && cd /mydata/s4-slots/hbase-src`
2. Write the test file above at the stated path.
3. `mvn -pl hbase-procedure -am install -DskipTests -Dhadoop.profile=3.0`
4. `mvn -pl hbase-procedure test -Dtest=TestSlotsCacheBound -Dhadoop.profile=3.0 -Dsurefire.Xmx=3g -Dtest.output.tofile=false 2>&1 | tee /mydata/s4-slots/unit.log`
5. `grep SLOTREADING /mydata/s4-slots/unit.log`, then tabulate cache size and retained bytes per (`numSlots`, M).
6. `jps` to confirm no surefire JVM is left. `du -sh hbase-procedure/target/test-data` should show the per-run directories were removed.

**B2f. Predictions** (S = 1 MiB, b = b(1 MiB) ∈ [1 MiB, 2 MiB]).
- **After start:** `cacheSize = numSlots` and `retained = 0` for every run.
- **After the workload, cache size:** `cacheSize = max(numSlots, M)`. Allow `≥ max(numSlots, 0.9·M)` in case the peak was missed. For example `numSlots=4`: 4, 4, 16, 64, 128 for M = 1, 4, 16, 64, 128.
- **After the workload, retained bytes:**
  - M > `numSlots`: `retained ≥ M·S` and `≤ cacheSize·2S`. At `numSlots=4`, M=128 this is ≥ 128 MiB.
  - M ≤ `numSlots`: `retained` lies between M·S and min(`numSlots`, 6M)·2S. Slots rotate FIFO, so fewer than `numSlots` of them may carry a payload.
- **Flat in `numSlots` for M > `numSlots`:** for fixed M = 128, `retained` is about the same (within 2×b) for `numSlots` = 4, 16, 64.
- **Heap:** `heapDelta` ≈ `retained` (±10% + 5 MiB), and `heapStopped ≈ heapWith`. The cache survives `stop()`.
- **Positive control, batch:** `maxSyncBatch ≤ numSlots` in every run, and `= numSlots` in runs with M ≥ `numSlots`.
- **Positive control, reset:** `reset60` gives `retained` ≈ 60–61 MiB on one slot. `reset80` gives `retained` = 0 (that slot's `buf` is null), with `cacheSize` = 4 in both.

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| `cacheSize` ≈ max(`numSlots`, M) and `retained` grows ~linearly in M beyond `numSlots`; `maxSyncBatch ≤ numSlots` | Claim confirmed. Usage does not follow `numSlots`, while the batch bound (positive control) binds. |
| `cacheSize ≤ numSlots` for M > `numSlots`, or `retained ≤ numSlots·2S` throughout | Claim refuted: the pool is bounded by `numSlots`. |
| For fixed M = 128, `retained` scales with `numSlots` (4 → 64) rather than staying flat | Claim refuted (usage follows the knob). |
| `retained` flat in M while `maxSyncBatch` and the reset control move as predicted | Pool not growing because concurrency was never reached. Not confirmed; raise R or add a barrier inside the writer. |
| `cacheSize` > `numSlots` but `heapDelta` ≪ `retained` | The measurement is suspect (GC or heap reading); re-run with `-verbose:gc`. |
| `reset80` keeps an 80 MiB buffer | `RESET_THRESHOLD` does not bind. That contradicts A3 step 5 and the positive control fails, so the run is not usable. |
| `maxSyncBatch > numSlots` | The batch bound did not bind. The trace is wrong at `:730`; re-examine. |

**B2h. Controls.**
- **M = 1 baseline:** shows the pool at `numSlots` when there is no concurrency.
- **The same M across three `numSlots` values:** separates the knob from concurrency.
- **`maxSyncBatch`:** shows `numSlots` does take effect where it is meant to (the batch).
- **Reset pair (60 vs 80 MiB):** shows the release path does enforce a size check, so the absence of a count check is not an instrument artifact.
- **Heap measured three times:** `heapGone` rules out other retained garbage.
- **Isolation:** each run uses a fresh store and a fresh directory.

### B3. Cluster tier

**n/a for measuring the cap.** In 2.6.7 an HMaster never writes through `WALProcedureStore`. The master's store is `RegionProcedureStore` (`HMaster.java:1809`). The WAL store is built only in `RegionProcedureStore.tryMigrate` (`RegionProcedureStore.java:168-249`), and only when `<WAL root>/MasterProcWALs` exists. There it is started, recovered, loaded and stopped, with no `insert/update/delete`, so `releaseSlot` (line 701) is never reached and no daemon workload can grow the pool.

**Instead:** a **reachability check** on real daemons. It shows that the pool is absent under normal procedure load. It also shows that, when migration is forced, the pool is created with `hbase.master.procedure.threads` empty slots and then dropped. This confirms the cluster-side half of the negative estimate: the constraint governs no measurable daemon memory.

**B3a. Environment and build.**
- **Host:** one Linux host, standalone mode (HMaster with in-process RegionServer and ZooKeeper).
- **Build:** distribution from the local copy:
  - `mvn clean install -DskipTests -Dhadoop.profile=3.0`
  - `mvn package assembly:single -DskipTests -Dhadoop.profile=3.0`
  - untar `hbase-assembly/target/hbase-2.6.7-bin.tar.gz` to `/mydata/s4-slots/hbase/`.
- **`conf/hbase-site.xml`:** the shipped standalone settings (`hbase.cluster.distributed=false`, `hbase.unsafe.stream.capability.enforce=false`) plus:
  - `hbase.rootdir=file:///mydata/s4-slots/root`
  - `hbase.tmp.dir=/mydata/s4-slots/tmp`
  - `hbase.zookeeper.property.dataDir=/mydata/s4-slots/zk`
  - `hbase.master.procedure.threads` (knob).
- **`conf/hbase-env.sh`:**
  - `export HBASE_HEAPSIZE=1G`
  - `export HBASE_LOG_DIR=/mydata/s4-slots/logs`
  - `export HBASE_PID_DIR=/mydata/s4-slots/pids`
  - `export HBASE_MASTER_OPTS="$HBASE_MASTER_OPTS -verbose:class"` (JDK 8 prints `[Loaded <class> from …]` to the `.out` file).
- **Disk:** under 2 GiB on local disk.

**B3b. Knobs.**
- **`hbase.master.procedure.threads` ∈ {4, 64}.** Set in `hbase-site.xml`; needs a restart.
- **Migration trigger:** an empty directory `/mydata/s4-slots/root/MasterProcWALs` created or not created before start. `fs.exists` alone triggers `tryMigrate` (`RegionProcedureStore.java:172`).

**B3c. Workload.**
- **Normal procedure load:** a loop of 200 × (`create 't$i','f'`, `disable 't$i'`, `drop 't$i'`) through `hbase shell -n` (non-interactive script), plus `hbase pe --nomapred --rows=10000 randomWrite 4` for background load.
- **Duration:** about 10 minutes.
- **Why this load:** every DDL is a procedure stored through `RegionProcedureStore`, which is many thousands of store writes.

**B3d. Observables and instruments.**
- **Class loading:**
  - `grep -c 'org.apache.hadoop.hbase.procedure2.util.ByteSlot ' logs/hbase-*-master-*.out`, to see whether the class was ever loaded;
  - `grep 'WALProcedureStore\|Migration of WALProcedureStore' logs/hbase-*-master-*.log`.
- **Live objects:** `jcmd <HMaster pid> GC.class_histogram | grep -E 'procedure2.util.ByteSlot|WALProcedureStore|RegionProcedureStore'`, sampled every 30 s during the workload.
- **Heap:** `jstat -gcutil <pid> 5s`, for context only.
- **Not observable:** the transient slot pool during migration, which lives only for milliseconds at startup. Class loading is its proxy.

**B3e. Procedure.**
1. Build and untar as in B3a. Set `hbase.master.procedure.threads=4`. Run `bin/start-hbase.sh`, then wait for the master UI at `http://localhost:16010`.
2. Run the workload (B3c) and take the histograms. Then `bin/stop-hbase.sh`, and `jps` should show no `HMaster`.
3. **Control run:** `mkdir /mydata/s4-slots/root/MasterProcWALs`, then set `hbase.master.procedure.threads=64` and restart with `bin/start-hbase.sh`. Check the master log for "The old WALProcedureStore wal directory … exists, migrating..." and "Migration of WALProcedureStore finished", and the `.out` for `ByteSlot` loaded. Run the same workload and the same histograms.
4. `bin/stop-hbase.sh`, then `jps` (none left). `rm -rf /mydata/s4-slots/{root,tmp,zk,logs,pids}`.

**B3f. Predictions.**
- **Run 1 (no migration):**
  - `ByteSlot` is never loaded (0 `[Loaded` lines);
  - the histogram shows 0 `ByteSlot` and 0 `WALProcedureStore` instances, and 1 `RegionProcedureStore`;
  - the workload completes normally.
- **Run 2 (migration forced):**
  - both migration log lines appear and `ByteSlot` is loaded at startup;
  - during the workload the histogram shows 0 `WALProcedureStore` instances, and `ByteSlot` at 0 once the pool from the migration has been collected (at most 64 objects with null buffers, a few KiB, before the first GC);
  - `MasterProcWALs` is deleted.
- **In both runs:** no `ByteSlot` heap that scales with the workload or with the knob.

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| Run 1: `ByteSlot` never loaded; Run 2: loaded at migration and then 0 instances, flat in the knob | Confirmed: in daemons the pool is not in the write path, so `hbase.master.procedure.threads` caps nothing here. |
| `ByteSlot` or `WALProcedureStore` instances grow during the DDL workload | Refuted: the WAL store is on a live write path. Re-trace and move the unit-tier design to the cluster. |
| Run 2 shows no migration log lines | The control did not fire (wrong WAL root). Check `hbase.wal.dir` / `hbase.rootdir` and redo; not confirmed. |
| `RegionProcedureStore` absent from the histogram | The instrument is wrong (wrong pid). Not usable. |

Positive control: the forced migration (Run 2) shows that the instrument does detect `ByteSlot` when the WAL store is started on the daemon.

**B3h. Controls.**
- Same workload in both runs, with only the migration trigger and the knob changed.
- The class-loading log is independent of GC timing.
- The `RegionProcedureStore` instance count shows the histogram is of the right JVM.

**B4. Risks and cleanup.**
- **Unit tier:**
  - Up to about 400 MiB WAL per grid run, plus 80 MiB WAL for the reset control, all under `target/test-data`. Directories are deleted per run.
  - JVM heap is 3 GiB, so check `free -g` ≥ 6 GiB.
  - No ports are used.
  - Kill leftover surefire forks found with `jps`.
- **Cluster tier:**
  - Ports 16000, 16010, 16020, 16030 and 2181 must be free; check with `ss -ltn` first.
  - All data stays under `/mydata/s4-slots/`, on local disk and never on shared storage.
  - Stop with `bin/stop-hbase.sh`. If `HMaster` is still in `jps`, run `bin/hbase-daemon.sh stop master`, then `kill <pid>`.
  - Remove `/mydata/s4-slots/` when done.
- **Both tiers:** never build in `~/hbase-2.6.7` or in any shared tree.

## C. Sources read

- hbase-procedure/src/main/java/org/apache/hadoop/hbase/procedure2/store/wal/WALProcedureStore.java
- hbase-procedure/src/main/java/org/apache/hadoop/hbase/procedure2/util/ByteSlot.java
- hbase-procedure/src/main/java/org/apache/hadoop/hbase/procedure2/store/wal/ProcedureWALFormat.java (lines 115-226, via grep)
- hbase-procedure/src/main/java/org/apache/hadoop/hbase/procedure2/ProcedureExecutor.java (lines 2095-2122)
- hbase-server/src/main/java/org/apache/hadoop/hbase/procedure2/store/region/RegionProcedureStore.java (lines 88-115, 160-255)
- hbase-server/src/main/java/org/apache/hadoop/hbase/master/HMaster.java (lines 1805-1840)
- hbase-server/src/main/java/org/apache/hadoop/hbase/master/procedure/MasterProcedureConstants.java (lines 25-32)
- hbase-procedure/src/test/java/org/apache/hadoop/hbase/procedure2/ProcedureTestingUtility.java (lines 55-75, 510-585)
- hbase-procedure/src/test/java/org/apache/hadoop/hbase/procedure2/store/wal/TestWALProcedureStore.java (lines 18-130)
- hbase-procedure/src/test/java/org/apache/hadoop/hbase/procedure2/store/wal/TestStressWALProcedureStore.java (grep)
- hbase-procedure/src/test/java/org/apache/hadoop/hbase/procedure2/store/wal/ProcedureWALPerformanceEvaluation.java (grep)
- hbase-common/src/main/resources/hbase-default.xml (grep: no `hbase.master.procedure.threads`, no `hbase.procedure.store.wal.*` match printed)
- hbase-common/src/main/java/org/apache/hadoop/hbase/util/CommonFSUtils.java (grep)
- conf/hbase-site.xml, conf/hbase-env.sh (grep)
- pom.xml (surefire configuration, lines 598-785, 1680-1745)
- CHANGES.md, RELEASENOTES.md (grep)
- https://docs.oracle.com/javase/8/docs/api/java/util/concurrent/LinkedTransferQueue.html (cited from knowledge of the JDK 8 API, not fetched)
- https://issues.apache.org/jira/browse/HBASE-23326 (cited, not fetched)

## D. Stage-4 feedback

none yet

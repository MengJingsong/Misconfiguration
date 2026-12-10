# hbase.hregion.memstore.chunkpool.maxsize — verification solution  <!-- file: cases/hbase.hregion.memstore.chunkpool.maxsize-onHeapMemoryTune-newMaxCount--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | [`ChunkCreator.java:451`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/ChunkCreator.java#L451). Line 451 is not itself an `if`. It is `this.maxCount = newMaxCount;`, the first statement in the "decrease" branch of `MemStoreChunkPool.onHeapMemoryTune`. The check that applies the new limit is the very next line, [`ChunkCreator.java:452`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/ChunkCreator.java#L452) `if (this.reclaimedChunks.size() > newMaxCount)`, together with its trimming loop at L454-L456. The branch is selected at [`ChunkCreator.java:437-439`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/ChunkCreator.java#L437-L439). Function: `onHeapMemoryTune` (the method of the inner class `ChunkCreator.MemStoreChunkPool`). Limit-side operand: `newMaxCount`. |
| Pinned source | `rel/2.6.7` |
| Session / date | autonomous agent, 2026-12-07 |
| Estimate | `negative`. When the heap tuner lowers the memstore size, the shrink branch removes idle pooled chunks only from the pool's `reclaimedChunks` queue (L455). They stay strongly referenced from `ChunkCreator.chunkIdMap` (L73, L267), and nothing ever calls `removeChunk` for them. So the heap the pool holds does not fall to `newMaxCount × chunkSize`; it stays at its earlier level. |
| Ground | The trimming at L454-L456 is `reclaimedChunks.poll()` with the result discarded. The chunk object, and its `chunkSize`-byte `ByteBuffer` (`OnheapChunk.java:39-43`), is still a value in the `ConcurrentHashMap chunkIdMap` (L73), where it was put when created (L267). Entries leave that map only through `removeChunk`/`removeChunks` (L291, L295). Those are called only from `putbackChunks` (L397, L597, L615), which a trimmed chunk never reaches, because no MSLAB holds it. The limit on the pool's bookkeeping (`reclaimedChunks.size() <= newMaxCount`) is met, but the memory is not freed. |

## A. Constraint trace

**A1. The constraint.**
- **Name:** `hbase.hregion.memstore.chunkpool.maxsize`.
- **Kind:** configuration key, a float fraction.
- **Declaration:** declared as `MemStoreLAB.CHUNK_POOL_MAXSIZE_KEY` at [`MemStoreLAB.java:62`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MemStoreLAB.java#L62).
- **Default:** `POOL_MAX_SIZE_DEFAULT = 1.0f` (`MemStoreLAB.java:64`). The key has no `hbase-default.xml` entry (grep finds none), so the Java default is what applies at runtime.
- **Unit:** fraction of the global memstore size. Valid values are 0.0 to 1.0; above 1.0 is rejected at `ChunkCreator.java:478-481`, and `<= 0` means no pool (L471-L474).
- **Where it is read:** in `HRegionServer.initializeMemStoreChunkCreator()` (`HRegionServer.java:1813-1815`), on the RegionServer at startup. `HMaster` calls the same method for its local store (`HMaster.java:954`). With an off-heap memstore the key is ignored and 1.0 is used (`HRegionServer.java:1813-1814`).
- **How to set it:** `hbase-site.xml` of the RegionServer. A change needs a restart: the value is read once, and `ChunkCreator` is a singleton (`ChunkCreator.java:120-129`).

The operand at the check, `newMaxCount`, is derived (`ChunkCreator.java:436`):
`newMaxCount = (int)(newMemstoreSize * poolSizePercentage / chunkSize)`.

The other sources of `newMaxCount`:
- **`poolSizePercentage`** is the per-pool share of the key above. The data pool gets `(1 - indexChunkSizePercentage) * maxsize` (L95-L96) and the index pool gets `indexChunkSizePercentage * maxsize` (L103). `indexChunkSizePercentage` comes from `hbase.hregion.memstore.mslab.indexchunksize.percent` (`MemStoreLAB.java:55-56`, default 0.1). With the defaults the data pool gets 0.9 and the index pool 0.1.
- **`chunkSize`** comes from `hbase.hregion.memstore.mslab.chunksize` (`MemStoreLAB.java:53-54`, default 2 MiB = 2097152, the same as `hbase-default.xml:780-782`). The index chunk size is `(int)(0.1 × chunkSize)` = 209715 bytes (L101).
- **`newMemstoreSize`** is the global on-heap memstore limit after a tuning step, `(long)(maxHeapSize * memstoreSize)` (`HeapMemoryManager.java:400`). The fraction is bounded by `hbase.regionserver.global.memstore.size.min.range` / `.max.range` (`HeapMemoryManager.java:55-58, 137-140, 360-368`). Its starting value is `hbase.regionserver.global.memstore.size` (default 0.4).

At startup the same formula sets the initial `maxCount` from the configured global memstore size (`ChunkCreator.java:482`). `hbase.hregion.memstore.chunkpool.initialsize` (`MemStoreLAB.java:63, 65`, default 0.0) sets how many of those chunks are allocated in advance (L487, L338-L343).

**A2. What it caps.**
- **Resource:** RegionServer JVM heap. MSLAB chunks are `OnheapChunk`s, each backed by `ByteBuffer.allocate(size)` (`OnheapChunk.java:39-43`). The off-heap case skips this tuning path (L432-L434).
- **Quantity compared at the target check:** `reclaimedChunks.size()`, the number of idle chunks the pool holds for reuse, against `newMaxCount`.
- **What the limit is meant to mean:** after the tuner shrinks the memstore, the heap the pool holds should be at most `newMaxCount × chunkSize` per pool.
- **The same `maxCount` also caps** how many chunks the pool creates (`created < this.maxCount`, L369) and how many returned chunks it keeps (`toAdd = maxCount - reclaimedChunks.size()`, L391-L392).

**A3. Mechanism.**
1. **Registration.** `HRegionServer` builds the `HeapMemoryManager` before the `ChunkCreator` (`HRegionServer.java:2357-2359`), so `hMemManager` is non-null when a block cache exists (`HRegionServer.java:1827-1832`). `initializePool` then registers each pool as a `HeapMemoryTuneObserver` (`ChunkCreator.java:492-495`).
2. **When tuning runs at all.** Tuning is on only if the memstore min/max range is not degenerate (`HeapMemoryManager.java:159-164`). With the range keys unset they default to the configured memstore fraction, so **by default the tuner is off and this code never runs**. When it is on, `HeapMemoryTunerChore.chore()` runs every `hbase.regionserver.heapmemory.tuner.period` (default 60 s, `HeapMemoryManager.java:59-61, 116-117`). It calls `tune()` unless heap occupancy is at or above `hbase.heap.occupancy.low_water_mark` (0.95) (L289-L316).
3. **Notification.** If the tuner's result is accepted (L355-L389), the manager sets the flusher's global limit (L408) and calls `observer.onHeapMemoryTune(newMemstoreSize, newBlockCacheSize)` for each pool (L409-L412).
4. **`onHeapMemoryTune`** (`ChunkCreator.java:430-461`):
   - L432-L435: an off-heap memstore returns early.
   - L436: computes `newMaxCount`.
   - L437-L444: if the count rose, it only updates `maxCount`; later `getChunk()` calls create pool chunks up to it (L367-L377).
   - L445-L451: if the count fell, it sets `this.maxCount = newMaxCount` (**target line 451**).
   - [**L452**](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/ChunkCreator.java#L452): `if (this.reclaimedChunks.size() > newMaxCount)`. When true, under `synchronized (this)` it calls `reclaimedChunks.poll()` until the queue size is `newMaxCount` (L453-L457). When false, nothing happens now; chunks in use are dealt with on return by `putbackChunks` (L390-L398), which keeps only up to `maxCount` and calls `ChunkCreator.this.removeChunk(c.getId())` (L397) for the rest.
5. **What the true branch actually does.** The polled chunk is dropped from the queue but **not** removed from `chunkIdMap`. Every chunk, pooled or not, is put into that map at creation (L267), and the class comment at L248-L266 explains that removal is the only way a chunk becomes collectable. No code path removes a trimmed chunk's id:
   - `MemStoreLABImpl.recycleChunks` (`MemStoreLABImpl.java:294-299`) passes back only the ids of chunks the MSLAB holds.
   - `clearChunkIds` (L304-L306) is used only by tests.
   - So the trimmed chunk's buffer stays reachable for the life of the process.
6. **Bookkeeping side effect.** `chunkCount` (L326) is never decremented: it is set at L343 and only incremented by the compare-and-set at L370. After a decrease, `created >= maxCount` holds, so the pool creates no new chunks; demand beyond what the pool holds is met by unpooled chunks (L201-L202). A later increase lets the pool create chunks again only once `maxCount` exceeds the old `chunkCount`. Heap held as leaked chunks plus pooled chunks therefore stays at the earlier high-water mark (at most the maximum `maxCount` ever reached × `chunkSize`), rather than following `newMaxCount`.
7. **Bypass and overshoot paths.**
   - Unpooled chunks (L201-L202, created when the pool is empty) and jumbo chunks (L217-L228) are outside the pool limit entirely.
   - Cells larger than `hbase.hregion.memstore.mslab.max.allocation` are not copied into MSLAB.
   - The trim takes the pool's monitor, but `ChunkCreator.putbackChunks` synchronizes on the `ChunkCreator` (L594). `putbackChunks` can therefore race with the trim and add a chunk after it; this is a minor overshoot of at most a few chunks.

**A4. Other consumers.** The same RegionServer heap also holds:
- memstore cells not in MSLAB (MSLAB disabled, or cells above the max allocation);
- unpooled and jumbo MSLAB chunks;
- the on-heap block cache (`LruBlockCache`), resized in the same tuning step (`HeapMemoryManager.java:404`);
- RPC buffers and call queues, scanner results, the WAL ring buffer, and Netty buffers (pooled, mostly direct);
- general JVM overhead.

The HMaster has its own `ChunkCreator` for its local region (`HMaster.java:954`), in a separate JVM in the cluster tier. None of these is governed by `newMaxCount`. The global memstore limit (`memStoreFlusher.setGlobalMemStoreLimit`, L408) governs memstore data size, not the pool's idle chunks.

**A5. Evidence beyond the source.**
- HBASE-16407, "Handle MemstoreChunkPool size when HeapMemoryManager tunes memory" (fix version 2.0.0), introduced this observer. Subtask of HBASE-16401, "Enable HeapMemoryManager by default in 2.0". https://issues.apache.org/jira/browse/HBASE-16407
- HBASE-18375 made pool chunks strongly referenced through `chunkIdMap`, which is why a chunk dropped from the queue is no longer collected. https://issues.apache.org/jira/browse/HBASE-18375
- HBASE-22929, "MemStoreLAB ChunkCreator may memory leak" (an OOM traced to `chunkIdMap`, fixed in 2.1.7/2.2.2/2.3.0, so before 2.6.7). The JIRA page I read does not mention the `onHeapMemoryTune` trim path, and that path is unchanged in 2.6.7. https://issues.apache.org/jira/browse/HBASE-22929
- The existing test `TestMemStoreChunkPool` (hbase-server/src/test/.../TestMemStoreChunkPool.java) builds `new ChunkCreator(...)` directly (L235-L236). It has no test of `onHeapMemoryTune`.

## B. Verification solution

**B1. Claim under test.** In HBase 2.6.7 with the on-heap MSLAB chunk pool, when the heap tuner lowers the global memstore size so that a pool's `maxCount` falls from N to n < N while the pool holds more than n idle chunks, the check at L452 trims the pool's queue to n. The heap held by MSLAB chunks does **not** fall to about n × chunkSize: the trimmed N − n chunks stay live, as many `OnheapChunk` objects and bytes as before. If instead live chunk heap falls by about (N − n) × chunkSize, the claim is refuted.

### B2. Unit tier

**B2a. Environment and build.**
- JDK 8 and Maven 3.5+.
- Work in a private copy of the tag on local disk, never the shared tree: `rsync -a <hbase-2.6.7 source>/ $WORK/hbase-src/`, then `cd $WORK/hbase-src`.
- Build the module and its dependencies once: `mvn -pl hbase-server -am install -DskipTests -Dhadoop.profile=3.0`.
- New test file: `hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/TestChunkPoolShrinkS4.java`, in the same package so the package-private constructor and methods can be used.
- JVM: the surefire default argLine (`pom.xml:739-743`: `-Xmx2200m`, assertions on, no `ExplicitGCInvokesConcurrent`), so `System.gc()` is a full stop-the-world collection on JDK 8 Parallel GC.

Test code. JUnit 5 with Mockito, as `TestMemStoreChunkPool` uses.

```java
package org.apache.hadoop.hbase.regionserver;

import static org.mockito.Mockito.*;
import java.lang.management.ManagementFactory;
import java.util.*;
import org.apache.hadoop.hbase.regionserver.HeapMemoryManager.HeapMemoryTuneObserver;
import org.apache.hadoop.hbase.testclassification.RegionServerTests;
import org.apache.hadoop.hbase.testclassification.SmallTests;
import org.junit.jupiter.api.*;
import org.mockito.ArgumentCaptor;

@Tag(RegionServerTests.TAG) @Tag(SmallTests.TAG)
public class TestChunkPoolShrinkS4 {
  static final int MB = 1024 * 1024;
  static final int N = 256;                       // initial maxCount: 256 MiB / 1 MiB
  static int targetMb() {                         // knob: env var, inherited by the forked JVM
    String s = System.getenv("S4_TARGET_MB"); return s == null ? 64 : Integer.parseInt(s);
  }
  static long liveHeap() throws InterruptedException {
    for (int i = 0; i < 3; i++) { System.gc(); Thread.sleep(300); }
    return ManagementFactory.getMemoryMXBean().getHeapMemoryUsage().getUsed();
  }
  static HeapMemoryTuneObserver observerOf(HeapMemoryManager hmm) {
    ArgumentCaptor<HeapMemoryTuneObserver> cap = ArgumentCaptor.forClass(HeapMemoryTuneObserver.class);
    verify(hmm, times(1)).registerTuneObserver(cap.capture());   // only the data pool (index % = 0)
    return cap.getValue();
  }
  static void p(String k, Object v) { System.out.println("S4 " + k + "=" + v); }

  /** Main test: pool pre-filled with N idle chunks, then the tuner shrinks it. */
  @Test public void idlePoolShrink() throws Exception {
    ChunkCreator.chunkPoolDisabled = false;
    long base = liveHeap();
    HeapMemoryManager hmm = mock(HeapMemoryManager.class);
    // chunkSize 1 MiB, on-heap, global memstore 256 MiB, maxsize 1.0, initialsize 1.0, index% 0
    ChunkCreator cc = new ChunkCreator(MB, false, 256L * MB, 1.0f, 1.0f, hmm, 0f);
    HeapMemoryTuneObserver pool = observerOf(hmm);
    long full = liveHeap();
    p("before.poolSize", cc.getPoolSize()); p("before.maxCount", cc.getMaxCount());
    p("before.mapped", cc.numberOfMappedChunks()); p("before.heapDeltaMB", (full - base) / MB);
    pool.onHeapMemoryTune((long) targetMb() * MB, 0L);           // -> L436..L457
    long after = liveHeap();
    int leaked = 0;
    for (int id = 1; id <= N; id++) if (cc.getChunk(id) != null && !cc.isChunkInPool(id)) leaked++;
    p("after.poolSize", cc.getPoolSize()); p("after.maxCount", cc.getMaxCount());
    p("after.mapped", cc.numberOfMappedChunks()); p("after.leaked", leaked);
    p("after.heapDeltaMB", (after - base) / MB);
    cc.clearChunkIds();                                           // control A: drop the map refs
    long cleared = liveHeap();
    p("cleared.poolSize", cc.getPoolSize()); p("cleared.heapDeltaMB", (cleared - base) / MB);
  }

  /** Positive control B: same shrink while all chunks are in use, then returned via putback. */
  @Test public void inUseShrinkThenPutback() throws Exception {
    ChunkCreator.chunkPoolDisabled = false;
    long base = liveHeap();
    HeapMemoryManager hmm = mock(HeapMemoryManager.class);
    ChunkCreator cc = new ChunkCreator(MB, false, 256L * MB, 1.0f, 0.0f, hmm, 0f);
    HeapMemoryTuneObserver pool = observerOf(hmm);
    Set<Integer> ids = new HashSet<>(); List<Chunk> held = new ArrayList<>();
    for (int i = 0; i < N; i++) { Chunk c = cc.getChunk(); held.add(c); ids.add(c.getId()); }
    long full = liveHeap();
    p("B.before.fromPool", held.stream().filter(Chunk::isFromPool).count());
    p("B.before.heapDeltaMB", (full - base) / MB);
    pool.onHeapMemoryTune((long) targetMb() * MB, 0L);           // queue empty: L452 false
    held.clear();
    cc.putbackChunks(ids);                                        // L390-L398 keep <= maxCount
    long after = liveHeap();
    p("B.after.poolSize", cc.getPoolSize()); p("B.after.mapped", cc.numberOfMappedChunks());
    p("B.after.heapDeltaMB", (after - base) / MB);
  }
}
```

If Mockito cannot mock `HeapMemoryManager` in this setup, use this fallback: pass `null` for `hmm` and obtain the observer with `HeapMemoryTuneObserver pool = cc.getDataChunksPool();` (an assignment to the accessible interface type). If javac rejects that because the declared type is private, get it by reflection: `ChunkCreator.class.getDeclaredMethod("getDataChunksPool")`, call `setAccessible(true)`, invoke it, and cast the result to `HeapMemoryTuneObserver`.

> **A1 (stage 4, 2026-12-10) — unit instrument.** Live heap is read with the shared measurement library, not with
> `MemoryMXBean` after `System.gc()` (which counts the reading thread's TLAB/eden; HBase orders 16, 26): the probe runs
> `python3 jvm.py live-heap <own pid> --classes org.apache.hadoop.hbase.regionserver.OnheapChunk,java.nio.HeapByteBuffer`
> as a child process (jcmd `GC.run` + `GC.run_finalization` + `GC.class_histogram`; `live_bytes` = the histogram Total,
> resolution a few KiB; live `OnheapChunk` instances exact). The filed `MemoryMXBean` value is still printed (`mxb.*`),
> recorded only.
>
> **A2 (stage 4, 2026-12-10) — no Mockito.** The probe uses the filed fallback: `hmm` = `null`, observer =
> `getDataChunksPool()` by reflection. A Mockito mock keeps every invocation's arguments (here the pool, hence the
> creator and its `chunkIdMap`) reachable, which would hide a release in control B.
>
> **A3 (stage 4, 2026-12-10) — warm-up and per-method baseline.** Each test method first builds and discards a small
> warm-up creator (8 pre-filled 1 MiB chunks, shrunk to 0, `clearChunkIds`) and takes one live-heap reading, then its
> baseline (`A.base` / `B.base`). All heap readings are deltas to the method's own baseline. Reason (pre-freeze run, not
> a claim reading): a creator from an earlier method of the same JVM stays reachable through its pool's never-stopped
> statistics executor (`ChunkCreator.java:345-348`), so a baseline taken before the first method does not hold for the
> second. The probe as run is `harness/TestChunkPoolShrinkS4.java`.

**B2b. Knobs.**
- **Varied:** the post-tune memstore size passed to `onHeapMemoryTune`, `S4_TARGET_MB` ∈ {256, 192, 64, 0}, one JVM per value. This gives `newMaxCount` = 256 (no change, a no-op control), 192, 64 and 0.
- **Fixed:**
  - `chunkSize` = 1 MiB, so each chunk is large enough to see in heap numbers.
  - Global memstore = 256 MiB and `poolSizePercentage` = 1.0, which stand for `hbase.hregion.memstore.chunkpool.maxsize`. With them the initial `maxCount` N = 256 (L482).
  - `initialCountPercentage` = 1.0 in the main test, to pre-fill the pool with N idle chunks (L338-L343); 0.0 in control B.
  - `indexChunkSizePercentage` = 0, so there is no index pool and only one observer registers.
- **Why these values:** 256 MiB is about 12% of the 2200 MiB test heap, which is easy to see against JVM noise of a few MiB.

**B2c. Workload.**
- **Main test:** the pre-fill allocates 256 × 1 MiB = 256 MiB. The shrink call with T MiB makes `newMaxCount = T`. Because 256 > T for T < 256, the check at L452 is true and the loop polls 256 − T chunks.
- **Control B:** 256 `getChunk()` calls create 256 pool chunks (L369-L371: `created < maxCount`), all held. The shrink then finds an empty queue (L452 false). `putbackChunks` returns all 256: T are kept (`toAdd > 0`), and 256 − T are passed to `removeChunk` (L397).

**B2d. Observables and instruments.**
- From test code:
  - `getPoolSize()` (the queue size, i.e. the check's own operand side) and `getMaxCount()` (= `newMaxCount`);
  - `numberOfMappedChunks()` (`chunkIdMap` size, L300-L302);
  - `leaked`, the count of ids still mapped but not in the pool;
  - heap used after three `System.gc()` calls, as a delta from the baseline taken before the `ChunkCreator` was built.
- Output appears as `S4 key=value` lines in `hbase-server/target/surefire-reports/org.apache.hadoop.hbase.regionserver.TestChunkPoolShrinkS4-output.txt`; HBase redirects test output there.
- What cannot be observed directly: the reachability path itself. As an optional extra, during a `Thread.sleep` added after the shrink, `jcmd <surefire pid> GC.class_histogram | grep OnheapChunk` gives the live `OnheapChunk` count.

**B2e. Procedure.**
1. `cd $WORK/hbase-src` and add the test file above.
2. For each T in 256, 192, 64, 0:
   `S4_TARGET_MB=$T mvn -pl hbase-server test -Dtest=TestChunkPoolShrinkS4 -Dhadoop.profile=3.0 -DfailIfNoTests=false -Dsurefire.firstPartForkCount=1`
   Then `grep '^S4 ' hbase-server/target/surefire-reports/*TestChunkPoolShrinkS4-output.txt > $WORK/s4-unit-T$T.txt`.
3. Repeat the whole set twice to check stability.

> **A4 (stage 4, 2026-12-10) — procedure as run.** `harness/unit-run.sh arm main <rep> <T>` on the node: one
> `mvn -B -pl hbase-server test -Dtest=TestChunkPoolShrinkS4 -Dhadoop.profile=3.0` per T (both methods, one forked JVM,
> module-default argLine `-Xmx2200m`, Parallel GC), T in 256, 192, 64, 0, two repetitions (`a`, `b`): 8 JVMs. The
> `S4 ` lines are copied to `<rep>-T<T>/s4-lines.txt`; `harness/analyze_unit.py` gives the bands and the row.

**B2f. Predictions.** "Delta" means heap after GC minus the baseline. Tolerance is ±8 MiB.

| T | after.poolSize | after.maxCount | after.mapped | after.leaked | after.heapDeltaMB | cleared.heapDeltaMB | B.after.poolSize | B.after.heapDeltaMB |
|---|---|---|---|---|---|---|---|---|
| 256 | 256 | 256 | 256 | 0 | ≈256 | ≈256 | 256 | ≈256 |
| 192 | 192 | 192 | 256 | 64 | **≈256** | ≈192 | 192 | ≈192 |
| 64 | 64 | 64 | 256 | 192 | **≈256** | ≈64 | 64 | ≈64 |
| 0 | 0 | 0 | 256 | 256 | **≈256** | ≈0 | 0 | ≈0 |

`before.*` is the same for every T: poolSize 256, maxCount 256, mapped 256, heapDeltaMB ≈ 256. `B.before.heapDeltaMB` ≈ 256 and `B.before.fromPool` = 256.

> **A4 (stage 4, 2026-12-10) — frozen bands (`analyze_unit.py`).** Per arm (T, N = 256): counters exact —
> `before.poolSize/maxCount/mapped` = N, `after.poolSize` = `after.maxCount` = T, `after.mapped` = N, `after.leaked` = N − T,
> `cleared.poolSize` = T, `cleared.mapped` = 0, `B.before.fromPool` = N, `B.tuned.maxCount` = T, `B.tuned.poolSize` = 0,
> `B.after.poolSize` = `B.after.mapped` = T. Live `OnheapChunk` instance deltas to the method baseline, exact:
> A.before +N, A.after +N, A.cleared +T, B.before +N, B.after +T. Live-byte deltas (histogram Total) in MiB, ±8 MiB (the
> filed tolerance; allowance for chunk headers, ~200 B × 256, and probe/JUnit objects, a few hundred KiB): A.before N,
> A.after N, A.cleared T, B.before N, B.after T. The retained copies on the measured path are the `OnheapChunk`, its
> `HeapByteBuffer` and its 1 MiB `byte[]`, one per chunk; nothing else copies chunk bytes.

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| `after.poolSize` = T but `after.heapDeltaMB` ≈ 256 for every T < 256, `after.leaked` = 256 − T; and `B.after.heapDeltaMB` ≈ T | **Claim confirmed.** The check trims the queue but not the memory, while the same shrink applied through putback frees memory (positive control moved). |
| `after.heapDeltaMB` ≈ T (falls with T), `after.mapped` = T | **Claim refuted.** Trimmed chunks are freed and usage follows `newMaxCount`. |
| `after.heapDeltaMB` ≈ 256 but `B.after.heapDeltaMB` also ≈ 256, or `cleared.heapDeltaMB` ≈ 256 | **Not confirmed.** The heap measurement cannot see releases (GC not run, or an unrelated reference); fix the harness before concluding. |
| `after.poolSize` stays 256 for T < 256 | Not confirmed: the limit was never applied (wrong observer captured, or the call did not reach L452). |
| `before.heapDeltaMB` ≪ 256 | Pre-fill did not allocate; check `chunkPoolDisabled` and `initialCountPercentage`. |

> **A4 (stage 4, 2026-12-10) — row mapping per arm and tier, as `analyze_unit.py` applies it.** *Refuted*: T < 256 and
> A.after's byte delta within 8 MiB of T, or its `OnheapChunk` delta = T, or `after.mapped` = T. *Not confirmed*: a heap
> reading NA; or (T < 256) B.after's or A.cleared's byte delta within 8 MiB of N, or `after.poolSize` = N; or A.before's
> byte delta < N/2. *Confirmed*: every band holds (T = 256 is the no-op control). Otherwise *Partial*. Tier: Confirmed
> if all 8 arms are confirmed; Not confirmed if any arm is; else Refuted if any arm is; else Partial.

**B2h. Controls.**
- T = 256 is a no-op control (L437 false): it shows the measurement is stable with no shrink.
- `cleared.heapDeltaMB` (control A) falling to ≈ T shows `chunkIdMap` is the only remaining holder of the trimmed chunks; the test holds no references to them.
- Control B uses the same knob and the same decrease, with chunks returned through `putbackChunks`. Its heap falling to ≈ T shows the JVM and the instrument can show a pool-driven release.
- Each T runs in a fresh JVM. The baseline is taken before construction. Three GCs settle the heap.

### B3. Cluster tier

**B3a. Environment and build.**
- **Hosts and daemons:** one Linux host with ≥ 6 GiB free RAM and ≥ 10 GiB free local disk under `$S4` (for example `/mydata/<user>-s4/o69`). Pseudo-distributed HBase on the local filesystem: one ZooKeeper (`hbase-daemon.sh start zookeeper`, `-Xmx256m`), one HMaster (`-Xmx1g`), one RegionServer (`-Xms2g -Xmx2g -XX:+UseParallelGC`, on JDK 8 or 11). No HDFS.
- **Build** in a private source copy: `mvn clean install -DskipTests -Dhadoop.profile=3.0 && mvn package assembly:single -DskipTests -Dhadoop.profile=3.0`. Then `tar xzf hbase-assembly/target/hbase-2.6.7-bin.tar.gz -C $S4` and `export HBASE_HOME=$S4/hbase-2.6.7`.
- **Scripted tuner plugin.** This is a 25-line class, set through the RegionServer key `hbase.regionserver.heapmemory.tuner.class` (`HeapMemoryManager.java:62-63, 269-271`). Note that `HeapMemoryTuner` is `@InterfaceAudience.Private`; it is used here only as a test harness. It makes the shrink happen at a chosen moment and to a chosen size. Source `$S4/tuner/s4/FileScriptedTuner.java`:
  ```java
  package s4;
  import java.nio.charset.StandardCharsets; import java.nio.file.*;
  import org.apache.hadoop.conf.Configuration;
  import org.apache.hadoop.hbase.regionserver.HeapMemoryTuner;
  import org.apache.hadoop.hbase.regionserver.HeapMemoryManager.TunerContext;
  import org.apache.hadoop.hbase.regionserver.HeapMemoryManager.TunerResult;
  public class FileScriptedTuner implements HeapMemoryTuner {
    private Configuration conf;
    public void setConf(Configuration c) { conf = c; }
    public Configuration getConf() { return conf; }
    public TunerResult tune(TunerContext ctx) {
      try {
        Path p = Paths.get(conf.get("s4.tuner.file"));
        if (!Files.exists(p)) return new TunerResult(false);
        String[] f = new String(Files.readAllBytes(p), StandardCharsets.UTF_8).trim().split("\\s+");
        float ms = Float.parseFloat(f[0]), bc = Float.parseFloat(f[1]);
        if (Math.abs(ms - ctx.getCurMemStoreSize()) < 1e-4 && Math.abs(bc - ctx.getCurBlockCacheSize()) < 1e-4)
          return new TunerResult(false);
        TunerResult r = new TunerResult(true); r.setMemStoreSize(ms); r.setBlockCacheSize(bc); return r;
      } catch (Exception e) { return new TunerResult(false); }
    }
  }
  ```
  Build it with `javac -cp "$($HBASE_HOME/bin/hbase classpath)" -d $S4/tuner/classes $S4/tuner/s4/FileScriptedTuner.java && jar cf $HBASE_HOME/lib/s4-tuner.jar -C $S4/tuner/classes .`
- **Two configuration directories**, so that only the RegionServer pre-fills the pool and runs the tuner: `cp -r $HBASE_HOME/conf $S4/conf-master` and `cp -r $HBASE_HOME/conf $S4/conf-rs`.
- **Shared `hbase-site.xml` content (both directories).** Ports are moved off the defaults so a shared host's other HBase instances are not hit.
  - `hbase.cluster.distributed`=`true`
  - `hbase.rootdir`=`file://$S4/data/root` (write the expanded absolute path)
  - `hbase.tmp.dir`=`$S4/data/tmp`
  - `hbase.zookeeper.quorum`=`localhost`
  - `hbase.zookeeper.property.clientPort`=`22181`
  - `hbase.zookeeper.property.dataDir`=`$S4/data/zk`
  - `hbase.master.port`=`26000`, `hbase.master.info.port`=`26010`
  - `hbase.regionserver.port`=`26020`, `hbase.regionserver.info.port`=`26030`
  - `hbase.unsafe.stream.capability.enforce`=`false` (needed for a WAL on the local FS)
- **`conf-rs/hbase-site.xml` additions:**
  - `hbase.hregion.memstore.chunkpool.maxsize`=`1.0` (the constraint; explicit default)
  - `hbase.hregion.memstore.chunkpool.initialsize`=`1.0` for run M, `0.0` for run P
  - `hbase.regionserver.global.memstore.size`=`0.4`
  - `hbase.regionserver.global.memstore.size.min.range`=`0.1` and `hbase.regionserver.global.memstore.size.max.range`=`0.4` (this makes `tunerOn` true, L159-L164)
  - `hfile.block.cache.size`=`0.3`, `hfile.block.cache.size.min.range`=`0.3`, `hfile.block.cache.size.max.range`=`0.3` (block cache held constant, so it does not confound the heap numbers)
  - `hbase.regionserver.heapmemory.tuner.period`=`10000`
  - `hbase.regionserver.heapmemory.tuner.class`=`s4.FileScriptedTuner`
  - `s4.tuner.file`=`$S4/tuner-target`
  - `hbase.hregion.memstore.flush.size`=`268435456` (run P: no per-region flush during the load)
  - > **A5 (stage 4, 2026-12-10) — design defect fixed before any run of the claim.** `hfile.block.cache.size.max.range`
    > = `0.35`, not `0.3`. With the block cache's size = min = max, `HeapMemoryManager.doInit` returns `tuningEnabled =
    > false` (`HeapMemoryManager.java:186-191`), so as filed the tuner never runs and no shrink happens. The scripted
    > tuner always asks for 0.3, so the cache size is still unchanged. Limits: 0.4 + 0.3 ≤ 0.8 and 0.1 + 0.35 ≤ 0.8.
  - The limit checks pass: 0.4 + 0.3 + 0.2 free ≤ 1 and 0.1 + 0.3 + 0.2 ≤ 1 (`HeapMemoryManager.java:193-196`, `HConstants.java:1095`).
- **`conf-rs/log4j2.properties`:** append `logger.s4chunk.name = org.apache.hadoop.hbase.regionserver.ChunkCreator` and `logger.s4chunk.level = DEBUG`. This turns on the pool statistics line every 300 s (L325, L412-L421).
- **`hbase-env.sh` in both directories:** `export HBASE_LOG_DIR=$S4/logs`, `export HBASE_PID_DIR=$S4/pids`, `export HBASE_MANAGES_ZK=false`, leave `HBASE_HEAPSIZE` unset, `export HBASE_MASTER_OPTS="-Xmx1g"`, `export HBASE_ZOOKEEPER_OPTS="-Xmx256m"`, `export HBASE_REGIONSERVER_OPTS="-Xms2g -Xmx2g -XX:+UseParallelGC"`.

> **A6 (stage 4, 2026-12-10) — runbook.** `export HBASE_OPTS="-XX:+UseParallelGC"` as well: with `HBASE_OPTS` unset,
> `bin/hbase` adds `-XX:+UseConcMarkSweepGC` on JDK 8 and the RegionServer JVM would get two collectors. Ports as filed
> (22181, 26000-26030). ChunkCreator and HeapMemoryManager loggers at DEBUG in `conf-rs`. The PE client and shell run
> with `HBASE_HEAPSIZE=1G`. Everything runs from `harness/cluster-run.sh <phase> M|P` (one boot per arm, empty data
> dirs) with the tuner built by `harness/build-tuner.sh` into the run's distribution copy.

**B3b. Knobs.**
- **Varied:** the tuned memstore fraction written to `$S4/tuner-target`:
  - "0.4 0.3" means no change (a control);
  - "0.1 0.3" means shrink, so `newMaxCount` falls to about a quarter of N;
  - optionally "0.4 0.3" again afterwards, to check whether the pool grows back.
- **How the change takes effect:** online, on the next tuner period (≤ 10 s); no restart.
- **Fixed per run, set in `conf-rs/hbase-site.xml` and needing a restart:** `chunkpool.maxsize` = 1.0, plus `chunkpool.initialsize` (1.0 for the idle-pool run M, 0.0 for the in-use run P).

**B3c. Workload.**
Let H be the RegionServer's heap max (JMX `java.lang:type=Memory` `HeapMemoryUsage.max`). With `-Xmx2g` and Parallel GC, H is roughly 1.85-1.95 GiB. The worked numbers below use H = 1900 MiB; recompute with the real H.
- **Run M (idle pool).**
  - At startup the data pool gets `maxCount` Nd = ⌊0.4H·0.9 / 2 MiB⌋ = ⌊760·0.9/2⌋ = 342, all pre-allocated: 684 MiB.
  - The index pool gets Ni = ⌊0.4H·0.1 / 209715 B⌋ = 380, also pre-allocated: about 76 MiB.
  - No client writes are needed: the pool is full and idle.
  - Writing "0.1 0.3" gives newMemstoreSize = 0.1H = 190 MiB. Then nd = ⌊190 MiB·0.9 / 2 MiB⌋ = 85 and ni = ⌊190 MiB·0.1 / 209715⌋ = 95.
  - So L452 is true for both pools; it polls 257 data chunks (514 MiB) and 285 index chunks (about 57 MiB).
- **Run P (positive control).**
  - Initial size is 0. Load about 400 MiB into the memstore with `hbase pe --nomapred --presplit=4 --table=s4t --valueSize=1000 --rows=400000 sequentialWrite 1`. At about 1.07 KiB per cell that is ≈ 205 data chunks, all created by the pool because 205 < Nd = 342.
  - There are no flushes during the load: about 100 MiB per region is below the 256 MiB flush size, and 400 MiB is below the global lower mark 0.95·760 = 722 MiB.
  - Then "0.1 0.3" lowers the global limit to 190 MiB. The queue is empty, so L452 is false. The flusher flushes regions (`MemStoreFlusher`, limit set at `HeapMemoryManager.java:408`), and an explicit `flush 's4t'` finishes the job. Closed MSLABs return their chunks through `putbackChunks`: 85 are kept and about 120 are removed.
- **Duration:** about 15 min per run, including one 300 s statistics period.

**B3d. Observables and instruments.** `PID=$(jps | awk '/HRegionServer/{print $1}')`.
- **Live chunk count**, the primary instrument: `jcmd $PID GC.class_histogram | grep -E 'regionserver\.OnheapChunk|java\.nio\.HeapByteBuffer'`. This forces a full GC and counts live instances. Chunk heap ≈ (data chunks × 2 MiB) + (index chunks × 0.2 MiB). The histogram does not split data from index chunks, so it is compared with the expected total.
- **Heap after GC:** `jcmd $PID GC.run; sleep 2; jstat -gc $PID`, reading OU plus EU, S0U and S1U in KiB.
- **Logs, from `$S4/logs/hbase-*-regionserver-*.log`:**
  - `Allocating data MemStoreChunkPool with chunk size 2 MB, max count Nd, initial count Nd` and the same for `index` (L488-L489), which give the real Nd and Ni;
  - `data max count for chunks decreased from Nd to nd` (L449-L450);
  - `Setting block cache heap size to … and memstore heap size to …` (`HeapMemoryManager.java:401-402`);
  - the DEBUG line `data stats (chunk size=2097152): current pool size=…, created chunk count=…` (L417-L421), which is the check's operand as seen in the cluster.
- **Memstore size:** `curl -s 'http://localhost:26030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=Server' | grep -i memStoreSize`, to confirm 0 in run M and ≈ 400 MiB then ≈ 0 in run P.
- **Not observable directly:** which map holds the chunks. An optional `jmap -dump:live,format=b,file=$S4/rs.hprof $PID` (about 2 GiB of disk) opened in Eclipse MAT would show the `OnheapChunk` objects retained via `ChunkCreator.chunkIdMap`.

> **A7 (stage 4, 2026-12-10) — cluster instrument.** Each sample is `python3 jvm.py live-heap <RS pid> --classes
> org.apache.hadoop.hbase.regionserver.OnheapChunk,java.nio.HeapByteBuffer` (GC + finalization + live histogram:
> `OnheapChunk` instances exact, `live_bytes` = Total, TLAB-free), replacing the `jcmd`/`jstat` pair. `jvm.py direct`
> is called once after start (starts the local JMX agent before any sample). `memStoreSize` is read from
> `http://localhost:26030/jmx` (validity only). No heap dump. Data and index chunks are not split by the histogram; the
> bands use the logged counts.

**B3e. Procedure.** All commands run from `$HBASE_HOME`.
1. Run `mkdir -p $S4/{data,logs,pids}` and `rm -f $S4/tuner-target`.
2. Start the daemons:
   ```
   HBASE_CONF_DIR=$S4/conf-master bin/hbase-daemon.sh start zookeeper
   HBASE_CONF_DIR=$S4/conf-master bin/hbase-daemon.sh start master
   HBASE_CONF_DIR=$S4/conf-rs bin/hbase-daemon.sh start regionserver
   ```
   Wait until `echo status | HBASE_CONF_DIR=$S4/conf-master bin/hbase shell -n` shows 1 live server.
3. **Run M** (`initialsize=1.0`).
   1. Record H from JMX and Nd and Ni from the log.
   2. Wait 60 s, then write `echo "0.4 0.3" > $S4/tuner-target` (no-op control). Wait 30 s and take sample M0: histogram and jstat. Check that no "decreased" log line appeared.
   3. Write `echo "0.1 0.3" > $S4/tuner-target`. Wait ≤ 20 s for both "max count for chunks decreased" lines (data and index).
   4. After 30 s take sample M1. After the next DEBUG stats line (≤ 5.5 min) take sample M2.
   5. Optional: write `echo "0.4 0.3" > $S4/tuner-target`, wait for "increased from nd to Nd", then take sample M3.
4. Stop everything: `HBASE_CONF_DIR=$S4/conf-rs bin/hbase-daemon.sh stop regionserver`, then the same for master and zookeeper with `conf-master`. Check with `jps` that nothing is left.
5. **Run P.** Set `initialsize=0.0` in `conf-rs`, wipe `$S4/data`, remove `$S4/tuner-target`, and start the daemons as in step 2.
   1. Run the PE load (B3c) with `HBASE_CONF_DIR=$S4/conf-master`.
   2. Check memStoreSize ≈ 400 MiB and no flush of `s4t` in the log. Take sample P0.
   3. Write "0.1 0.3", wait for the log lines, then run `echo "flush 's4t'" | bin/hbase shell -n`. Wait until memStoreSize is ≈ 0.
   4. Take sample P1 at once and sample P2 after the next stats line.
   5. Stop all daemons as in step 4.

> **A8 (stage 4, 2026-12-10) — procedure as run.** Run M: start; 60 s; "0.4 0.3" (no-op), wait 40 s for no line, 30 s,
> **M0**; "0.25 0.3" (added third knob value), wait for both "decreased" lines, 30 s, **M1a**; "0.1 0.3", lines, 30 s,
> **M1**; wait for the next `data stats` line, **M2**; "0.4 0.3", "increased" lines, 30 s, **M3** (recorded only); stop.
> Run P: start; **Pbase** (recorded only); PE as filed plus `--writeToWAL=false` (no WAL-count-triggered flush during
> the load); 5 s, **P0**; "0.1 0.3", "decreased" line; `flush 's4t'` (`harness/flush.rb`); poll `/jmx` until
> `memStoreSize` < 1 MiB (≤ 120 s); 3 s, **P1**; next `data stats` line, **P2**; stop. Marks with RS-log line counts in
> `marks.txt`.

**B3f. Predictions** (with H = 1900 MiB; recompute from the logged Nd, Ni, nd, ni).
- **M0** (before the shrink): live `OnheapChunk` = Nd + Ni ≈ 722 (+ ≤ 5 for `hbase:meta`/namespace memstores). Heap after GC ≈ 760 MiB + base (about 100-200 MiB).
- **M1 and M2:** the log shows "data … decreased from 342 to 85" and "index … decreased from 380 to 95", and the stats line shows `current pool size=85` / `95`.
  - Under the claim: live `OnheapChunk` stays ≈ 722 (±5), and heap after GC is within ±32 MiB of M0.
  - Refutation looks like: count ≈ 180 (85 + 95) and heap after GC about 570 MiB lower than M0.
- **M3** (optional re-increase): "increased" is logged. The chunk count stays ≈ 722 and does not rise, because `created` ≥ `maxCount` (L369).
- **P0:** live `OnheapChunk` ≈ 205 (±10). The data stats line shows `created chunk count`≈205.
- **P1 and P2:** live `OnheapChunk` ≈ nd = 85 (±10). Heap after GC is about 230 MiB below P0 ((205−85) × 2 MiB), and `current pool size=85`. This is usage following the decreased cap.

> **A9 (stage 4, 2026-12-10) — frozen bands with the real H (`analyze_cluster.py`).** On pc75 the RS heap max is
> 2,058,354,688 B (H = 1963 MiB), so Nd = ⌊0.4H·0.9/2 MiB⌋ = 353 and Ni = ⌊0.4H·0.1/209715⌋ = 392; 0.25 gives
> nd = 220, ni = 245; 0.1 gives nd2 = 88, ni2 = 98 (the bands use the logged values). *Validity* (fails →
> Not confirmed): M: `tuneOn=true`; both pools pre-filled (initial = max count); no "decreased" line before the first
> shrink; two data and two index "decreased" lines; M0 count ≥ 0.9 (Nd + Ni); no heap-occupancy alarm. P: `tuneOn=true`;
> data initial count 0; a data "decreased" line; no `Finished flush of` line between the start of PE and P0;
> `memStoreSize` < 1 MiB at P1. *Bands*: M-B1 M0 `OnheapChunk` in [Nd+Ni, Nd+Ni+5] (pre-filled pool; meta/namespace
> memstores take chunks from the queue, not new ones); M-B2 M1a, M1, M2 count within ±5 of M0; M-B3 their live bytes
> within ±32 MiB of M0 (allowance for RS background objects between samples); M-B4 the last `data stats` line before M2:
> current pool size in [nd2−5, nd2], `index stats` in [ni2−5, ni2]. P-B5 P0 count in [195, 215] (filed 205 ± 10: 1,052-B
> cells, 1,993 per chunk, 4 regions × ⌈100,000/1,993⌉ = 204 data chunks, plus ≤ 5 in use by meta/namespace); P-B6 P1, P2
> count in [nd−10, nd+10]; P-B7 P1 live bytes ≤ P0 live bytes − (P0 count − P1 count) × 2 MiB + 32 MiB (the chunks freed,
> less an allowance; the memstore's cell index is freed too, which only lowers P1); P-B8 the last `data stats` line
> before P2: pool size in [nd−5, nd]. M3 and Pbase are recorded only.

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| M: pool size logged as 85/95 while live `OnheapChunk` stays ≈ 722 and heap after GC flat; P: live `OnheapChunk` falls to ≈ 85 and heap drops ≈ 230 MiB | **Claim confirmed.** The shrink check governs only the queue length; heap does not follow `newMaxCount` for idle chunks. The control shows the same knob does release memory through putback. |
| M: live `OnheapChunk` falls to ≈ 180 and heap drops ≈ 570 MiB | **Claim refuted.** Usage follows the constraint. |
| M flat **and** P flat (count stays ≈ 205 after the flush) | **Not confirmed.** The instrument or flush did not work (check memStoreSize ≈ 0, that the histogram is live, and that the flush completed). |
| No "decreased" log line in M | **Not confirmed.** The limit was never applied: check `tuneOn=true` in "Starting, tuneOn=" (L202), the plugin class load, and whether "heapOccupancyPercent … above heap occupancy alarm watermark" was logged (L289-L304). |
| M0 count ≪ 722 | The pre-fill did not happen (`initialsize` not picked up from `conf-rs`); fix the setup. |

> **A9 (stage 4, 2026-12-10) — row mapping as `analyze_cluster.py` applies it.** *Refuted*: M1 or M2 count ≤ M0 − 0.5 ×
> ((Nd−nd2)+(Ni−ni2)), or a live-byte drop ≥ 0.5 × the trimmed bytes. *Not confirmed*: a validity check fails or a
> reading is NA; or M flat (M-B2, M-B3) while P did not move (Pn1 count ≤ nd, or P1 count > Pn1 − 0.5 (Pn1 − nd), or
> P-B7 fails; as amended by A10). *Confirmed*: every band holds. Otherwise *Partial*.

> **A10 (stage 4, 2026-12-10) — run P redesigned before the freeze (source ordering; supersedes run P in B3c, B3e,
> B3f, B3g and the P bands of A9).** As filed, run P loads 400 MiB, then lowers the memstore to 0.1. But
> `HeapMemoryManager` calls `memStoreFlusher.setGlobalMemStoreLimit(newMemstoreSize)` (`HeapMemoryManager.java:408`)
> *before* the observers (L409-L412), and `setGlobalMemStoreLimit` runs `reclaimMemStoreMemory()`
> (`MemStoreFlusher.java:835-837`), which blocks the tuner thread while the memstore is above the new limit
> (L709-L724). The regions flushed in that wait return their chunks at the **old** `maxCount`, so they enter the queue,
> and the trim that follows (L452-L456) drops them from the queue without freeing them: the filed P exercises the
> claimed leak too, and cannot serve as a positive control. (Found in the pre-freeze instcheck `instcheck2/P`: three
> regions flushed before the "decreased" line, live chunks 207 → 156 = 3 + 88 + 65 trimmed; then traced in source.)
> Amended run P, same workload and knob, with the decrease first: **P** — `initialsize` 0; Pbase; "0.1 0.3" on the
> empty pool (L452 false, nothing trimmed); 5 s; PE as filed (`--writeToWAL=false`; the flusher flushes under the 0.1
> limit during the load); `flush 's4t'`; `memStoreSize` < 1 MiB; **P1**; next `data stats` line, **P2**. Every s4t chunk
> reaches `putbackChunks` after the decrease, which keeps ≤ nd (L390-L398) and removes the rest; the pool also creates
> no chunk beyond nd (L369). **Pn** (reference, no tuning, no tuner-target file): same start, PE, flush; **Pn1**. **Pf**
> (the filed order: PE, Pf0, "0.1 0.3", flush, Pf1): recorded only. Bands replacing A9's P bands: P-B5 Pn1 count in
> [195, 215] (204 s4t chunks kept by a pool with maxCount 353, + ≤ 5 meta/namespace); P-B6 P1, P2 count in [nd−10,
> nd+10]; P-B7 P1 live bytes ≤ Pn1 live bytes − (Pn1 count − P1 count) × 2 MiB + 32 MiB; P-B8 the last `data stats`
> line before P2: pool size in [nd−5, nd]. Validity: P: `tuneOn=true`, data initial 0, the data "decreased" line
> before PE starts, `memStoreSize` < 1 MiB at P1; Pn: data initial 0, no "decreased" line, `memStoreSize` < 1 MiB at
> Pn1. P moved = Pn1 count > nd, P1 count ≤ Pn1 − 0.5 (Pn1 − nd), and P-B7. B3g's rows read with P1 for "P after the
> flush" and Pn1 for "P0": Confirmed = M flat (the claim) and P following nd; Not confirmed = M flat and P not moved.
> Arm order in run 1: M, P, Pn, Pf (`harness/chain.sh`); analysis `harness/analyze_cluster.py M P Pn Pf`.

**B3h. Controls.**
- The "0.4 0.3" write before the shrink is a no-op tuning (L437 false). It shows the count and heap are stable without a decrease.
- The block cache is fixed at 0.3 (min = max), so `blockCache.setMaxSize` does not change, and no reads are issued. Block-cache growth therefore cannot mask a release.
- Run M has no client writes, so memstore data stays about 0 and the only MSLAB heap is the pool.
- Run P uses the same knob and the same decrease, with the chunks in use at decrease time. It shows that the RegionServer, the histogram and the jstat readings register a release when chunks pass through `putbackChunks` (L397).
- The master runs from a separate conf directory without pre-fill and in its own JVM, so its `ChunkCreator` is not counted.
- An optional heap dump shows the retention path through `chunkIdMap`.

**Alternative without the plugin** (variant D, if the Private tuner interface is not wanted): keep `DefaultHeapMemoryTuner`.
- Set `hbase.regionserver.heapmemory.autotuner.lookup.periods`=`5` and `hbase.regionserver.heapmemory.autotuner.ignored.periods`=`5` (`DefaultHeapMemoryTuner.java:74-77, 408, 420`).
- Set `hfile.block.cache.size.max.range`=`0.5`.
- Load about 1.5 GB, flush it, then run `hbase pe --nomapred randomRead` with no writes. With zero flushes and evictions, the tuner picks `INCREASE_BLOCK_CACHE_SIZE`, and each period lowers the memstore by at most 2.5% of its current value (L349ff: `minMemstoreSize = (0.95+1)/2·cur`).
- Observe a series of "decreased from … to …" lines while live `OnheapChunk` stays at Nd + Ni. Heap after GC is confounded by block-cache growth here, so use only the chunk count.

**B4. Risks and cleanup.**
- **Unit tier:** the work is in `$WORK/hbase-src` on local disk. It uses about 2.2 GiB of heap per forked JVM and about 15 GB of `~/.m2` and build output. Delete `$WORK` afterwards if space is short. No ports are used.
- **Cluster tier:**
  - Data, logs and pids all live under `$S4` on local disk (about 2 GB: WAL and HFiles from run P, plus an optional 2 GiB heap dump). Never use shared storage.
  - Memory: RegionServer 2 GiB + master 1 GiB + ZooKeeper 256 MiB + PE client about 1 GiB.
  - Ports 22181 and 26000-26030 are non-default, to avoid clashing with other users; check with `ss -ltnp` before starting.
  - Stop all three daemons with `hbase-daemon.sh stop` (RegionServer, master, ZooKeeper, each with its conf dir). Kill any leftover `HRegionServer`/`HMaster`/`HQuorumPeer` from `jps` and confirm `jps` shows none.
  - Remove `$HBASE_HOME/lib/s4-tuner.jar` if the distribution is reused for other cases.
  - `rm -rf $S4/data` between runs.

## C. Sources read

- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/ChunkCreator.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MemStoreLAB.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MemStoreLABImpl.java (L270-L310)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/Chunk.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/OnheapChunk.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/OffheapChunk.java (grep)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HeapMemoryManager.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/DefaultHeapMemoryTuner.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HeapMemoryTuner.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegionServer.java (L1804-L1835, L2345-L2360)
- hbase-server/src/main/java/org/apache/hadoop/hbase/master/HMaster.java (L945-L960)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/CompactingMemStore.java (L54-L58)
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/util/MemorySizeUtil.java (L99-L160, L232-L267)
- hbase-common/src/main/java/org/apache/hadoop/hbase/HConstants.java (L1095, L1559-L1563)
- hbase-common/src/main/resources/hbase-default.xml (MSLAB, memstore, block cache entries)
- hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/TestMemStoreChunkPool.java
- pom.xml (surefire argLine, L714-L785)
- conf/log4j2.properties
- https://issues.apache.org/jira/browse/HBASE-22929
- https://issues.apache.org/jira/browse/HBASE-16407
- https://issues.apache.org/jira/browse/HBASE-18375 (search-result summary only)

## D. Stage-4 feedback

- **2026-12-10, stage 4 run 1 (node `pc75`):** results
  [`../../../stage4-runtime-verification/jingsong/results/hbase.hregion.memstore.chunkpool.maxsize-onHeapMemoryTune-newMaxCount--autonomous.md`](../../../stage4-runtime-verification/jingsong/results/hbase.hregion.memstore.chunkpool.maxsize-onHeapMemoryTune-newMaxCount--autonomous.md).
  Unit **Confirmed — does not cap** (T = 192/64/0: queue trimmed to T, live chunks stay +256 / 256.05 MiB; control B
  falls to T). Cluster **Confirmed — does not cap** (run M: 745 live chunks / 806 MiB at memstore 0.4, 0.25 and 0.1 while
  the pools log 88/98; amended run P 88 chunks vs. no-tuning reference 207). **Outcome class: true negative.**
  Amendments A1–A10 before the freeze (frozen sha256 in the results file). Two design defects for stage 3: the block
  cache range as filed disabled the tuner (A5), and the filed positive control P exercised the leak itself because
  `setGlobalMemStoreLimit` flushes before the observers run (A10; recorded-only arm Pf: 207 → 156 live chunks).

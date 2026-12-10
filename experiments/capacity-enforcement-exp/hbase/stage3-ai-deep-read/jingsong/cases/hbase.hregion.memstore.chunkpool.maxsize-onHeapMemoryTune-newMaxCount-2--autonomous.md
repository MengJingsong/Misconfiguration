# hbase.hregion.memstore.chunkpool.maxsize — verification solution  <!-- file: cases/hbase.hregion.memstore.chunkpool.maxsize-onHeapMemoryTune-newMaxCount--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | [`ChunkCreator.java:454`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/ChunkCreator.java#L454): `while (this.reclaimedChunks.size() > newMaxCount)` in `ChunkCreator.MemStoreChunkPool#onHeapMemoryTune` (the method directly enclosing the check; it is also the only place the pool is shrunk) |
| Pinned source | `rel/2.6.7` |
| Session / date | autonomous agent, 2026-12-07 |
| Estimate | `negative`. The trim loop at :454 makes the usage-side operand (the pool queue length) follow `newMaxCount`. But each chunk it polls stays strongly referenced from `ChunkCreator.chunkIdMap`, and nothing ever removes it. So the RegionServer heap held by pooled MSLAB chunks does not shrink to `newMaxCount × chunkSize` when the heap tuner lowers the memstore size. |
| Ground | `MemStoreChunkPool` creates every pool chunk through `createChunk`, which puts it into the strong `ConcurrentHashMap chunkIdMap` (ChunkCreator.java:73, :267). The decrease branch only calls `reclaimedChunks.poll()` (:455). It does not call `removeChunk(id)`, which the sibling path `putbackChunks` does call (:397). A chunk sitting in the queue is owned by no `MemStoreLAB`, so no later `putbackChunks(Set)` (:594-621) ever names its id. The trimmed chunk and its `chunkSize` byte array therefore stay reachable until the process exits. `chunkCount` is not decremented either (:343, :371). |

## A. Constraint trace

**A1. The constraint.**
- **Name and kind.** `hbase.hregion.memstore.chunkpool.maxsize` is a configuration key, declared as `MemStoreLAB.CHUNK_POOL_MAXSIZE_KEY` at [`MemStoreLAB.java:62`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MemStoreLAB.java#L62).
- **Default.** `POOL_MAX_SIZE_DEFAULT = 1.0f` (MemStoreLAB.java:64). The key has **no entry** in `hbase-common/src/main/resources/hbase-default.xml`, so the Java constant is the default.
- **Unit.** A fraction (0.0–1.0) of the global memstore size: the share of memstore memory that may be held as pooled MSLAB chunks.
- **Where it is read.** The RegionServer reads it once at start in `HRegionServer.initializeMemStoreChunkCreator` (HRegionServer.java:1804-1824; the key at :1815). The value is forced to 1.0 when the off-heap memstore is in use (:1812-1815).
- **How to set it.** In `hbase-site.xml` only. It needs a RegionServer restart: `ChunkCreator` is a process singleton (ChunkCreator.java:120-128) and the key is not re-read online.
- **Validation.** A value ≤ 0 disables the pool (:471-474). A value > 1.0 throws (:478-481).

The limit operand at the target, `newMaxCount`, is **derived from three sources** (ChunkCreator.java:436): `newMaxCount = (int)(newMemstoreSize * poolSizePercentage / chunkSize)`.
- `poolSizePercentage` comes from this key, multiplied by `(1 − hbase.hregion.memstore.mslab.indexchunksize.percent)` for the data pool (:93-95). The index-chunk percent is declared at MemStoreLAB.java:55-56 with default 0.1. A user tunes this key, so it names the case.
- `newMemstoreSize` is the global memstore size that `HeapMemoryManager` has just computed: `maxHeap × memstore fraction` (HeapMemoryManager.java:400). That fraction is clamped to the range set by `hbase.regionserver.global.memstore.size.min.range` / `.max.range` (HeapMemoryManager.java:55-58, :360-368). Tuning runs only if both the memstore range and the `hfile.block.cache.size.min.range` / `.max.range` are non-degenerate (:159-191). The tuner class is `hbase.regionserver.heapmemory.tuner.class`, with default `DefaultHeapMemoryTuner` (:62-63, :269-271). The period is `hbase.regionserver.heapmemory.tuner.period`, with default 60000 ms (:59-61).
- `chunkSize` is `hbase.hregion.memstore.mslab.chunksize` (MemStoreLAB.java:53-54, default 2 MiB; hbase-default.xml:780-782, same value).

The initial pool size is `maxCount = (int)(globalMemStoreSize * poolSizePercentage / chunkSize)` (ChunkCreator.java:482). It is pre-filled to `hbase.hregion.memstore.chunkpool.initialsize × maxCount` chunks (MemStoreLAB.java:63, default 0.0, also not in hbase-default.xml; ChunkCreator.java:487, :337-343).

Read by: every RegionServer, and the HMaster too (HMaster extends HRegionServer, HMaster.java:291, :954). Only the RegionServer has a `HeapMemoryManager` that calls `onHeapMemoryTune`.

**A2. What it caps.** RegionServer **heap**: the number of 2 MiB `OnheapChunk` buffers (each a `ByteBuffer.allocate(chunkSize)`, OnheapChunk.java:39-44) that the MSLAB chunk pool keeps for reuse.
- At the target, the quantity compared is `reclaimedChunks.size()`: the number of idle pooled chunks in the queue.
- The memory those chunks occupy is `chunkSize` per chunk. That heap is the actual resource.
- `maxCount` does not cap memstore allocation itself. When the pool cannot supply a chunk, an on-demand non-pool chunk is created (ChunkCreator.java:198-203).

**A3. Mechanism.**
1. At RS start: `startHeapMemoryManager()` then `initializeMemStoreChunkCreator()` (HRegionServer.java:2357-2359). This passes `hMemManager` into `ChunkCreator.initialize(...)` (:1822-1823).
2. `initializePools` (ChunkCreator.java:92-102) builds the data pool with percentage `(1 − indexPct) × poolSizePercentage`. It builds the index pool with `indexPct × poolSizePercentage`, or none if that is ≤ 0 (:471).
3. `initializePool` (:468-497) computes `maxCount` (:482) and `initialCount` (:487) and logs `Allocating data MemStoreChunkPool with chunk size …, max count …, initial count …` (:488-489). The pool constructor pre-creates `initialCount` chunks via `createChunk(true, …)` and `init()`s them (:337-343). It registers the pool as a `HeapMemoryTuneObserver` (:492-495).
4. **Every** chunk, pooled or not, is put into the strong map `chunkIdMap` (:73, :267). The comment at :249-266 states that the map deliberately keeps chunks alive, and that the only release is `removeChunk`.
5. Allocation path: `MemStoreLABImpl` → `ChunkCreator.getChunk()` (MemStoreLABImpl.java:335-339) → `getChunk(type, size)` (ChunkCreator.java:177-207) → `MemStoreChunkPool.getChunk()` (:360-381).
   - The pool polls the queue.
   - If the queue is empty, it creates a new pool chunk only while `chunkCount < maxCount` (:369).
   - Otherwise it returns null, and a non-pool chunk is created (:201-203).
6. Return path: when an MSLAB is closed or its refcount is released, `recycleChunks` → `ChunkCreator.putbackChunks(Set<Integer>)` (MemStoreLABImpl.java:294-297; ChunkCreator.java:594-621) → `MemStoreChunkPool.putbackChunks(c)` (:390-399).
   - If `toAdd = maxCount − queue.size() > 0`, the chunk is re-queued.
   - **Otherwise `removeChunk(id)`** drops it from `chunkIdMap`, so the GC can free it (:397).
   - Non-pool chunks are always removed (:615).
7. Tune: the `HeapMemoryTunerChore.tune()` (HeapMemoryManager.java:319-420) takes the tuner's result, clamps it, and checks the free-heap rule (:381). It then sets the global memstore limit (:408) and calls `observer.onHeapMemoryTune(newMemstoreSize, newBlockCacheSize)` on every observer (:409-412). Tuning is suspended while heap occupancy is ≥ `hbase.heap.occupancy.low_water_mark` (0.95; HConstants.java:1559-1561; HeapMemoryManager.java:289-316).
8. `onHeapMemoryTune` (ChunkCreator.java:430-461):
   - If the memstore is off-heap, it returns immediately (:432-435).
   - It computes `newMaxCount` (:436).
   - On an increase it only raises `maxCount` (:439-444).
   - On a decrease it sets `maxCount = newMaxCount` (:451). If the queue is longer than that (:452), it enters the check at [`ChunkCreator.java:454`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/ChunkCreator.java#L454): `while (this.reclaimedChunks.size() > newMaxCount)`.
9. Outcomes of the check:
   - **True:** `this.reclaimedChunks.poll()` (:455) removes one chunk from the queue and discards the returned reference.
   - **False** (queue ≤ `newMaxCount`): the loop exits.
   - After the loop, `reclaimedChunks.size() == newMaxCount` whenever it was larger before.
10. **The bypass.** The polled chunk is not removed from `chunkIdMap`. Only four places remove entries:
    - `removeChunk` (:294-296), called from pool `putbackChunks` (:397) and from `ChunkCreator.putbackChunks` (:615);
    - `removeChunks` (:290-292), for IDs that an MSLAB reports;
    - `clearChunkIds` (:304-306), used only by tests.

    A queued chunk belongs to no MSLAB (its id was cleared from that MSLAB's `chunks` set at MemStoreLABImpl.java:296-297). So its id never reaches any of these, and its `chunkSize` heap buffer stays reachable for the life of the process.
11. `chunkCount` stays at the number of pool chunks ever created (:343, :371). So the pool creates no replacement pool chunks while `chunkCount ≥ maxCount`. Total pool-origin heap is therefore bounded by the largest `maxCount` the pool ever had, × `chunkSize`, but it is **never reduced** by a decrease.
12. Chunks that are *in use* at tune time are handled correctly when they come back: `toAdd ≤ 0` → `removeChunk` (:391-397). So the decrease does bind on that path, but not on the trimmed-queue path.

**A4. Other consumers.** Other users of the same RS heap, outside this constraint:
- non-pool on-demand MSLAB chunks (ChunkCreator.java:201-203) and jumbo chunks (:216-227);
- cells larger than `hbase.hregion.memstore.mslab.max.allocation` (256 KiB, MemStoreLAB.java:57-58), which are not copied into MSLAB;
- memstore index structures (skip lists);
- the on-heap block cache (`hfile.block.cache.size`, resized by the same tuner, HeapMemoryManager.java:404);
- the index chunk pool, which is a separate `MemStoreChunkPool` with the same trim code;
- RPC buffers and call queue, scanners, WAL buffers.

The HMaster JVM has its own `ChunkCreator` pool (HMaster.java:954) on its own heap.

**A5. Evidence beyond the source.**
- HBASE-22929 "MemStoreLAB ChunkCreator may memory leak" (affects 2.1.2; fixed in 2.1.7, 2.2.2, 2.3.0, 3.0.0-alpha-1): a RegionServer OOM traced in a heap dump to `chunkIdMap`. The fix (PR #614) was not read. The `removeChunk` in the pool's `putbackChunks` else-branch (:393-397) is consistent with it, but that is not confirmed. https://issues.apache.org/jira/browse/HBASE-22929
- HBASE-18375: pool chunks are held through a strong map in `ChunkCreator` so that they are not GC'd (follow-up of HBASE-18010). https://issues.apache.org/jira/browse/HBASE-18375
- HBASE-16440: a concurrent `putbackChunks` race let the pool exceed `maxCount`. https://issues.apache.org/jira/browse/HBASE-16440
- The current master source on the HBase site shows the same `onHeapMemoryTune` body, with no `removeChunk` in the decrease branch: https://hbase.apache.org/devapidocs/src-html/org/apache/hadoop/hbase/regionserver/ChunkCreator.html
- In-tree tests: `TestMemStoreChunkPool` and `TestHeapMemoryManager` do not exercise `onHeapMemoryTune` on a chunk pool.

## B. Verification solution

**B1. Claim under test.** When `HeapMemoryManager` lowers the global memstore size, `MemStoreChunkPool.onHeapMemoryTune` cuts the pool queue to `newMaxCount`. However, the heap occupied by the trimmed chunks is **not** released: the number of live chunk buffers and the retained heap stay at their pre-tune values instead of dropping by `(queue − newMaxCount) × chunkSize`.

The claim is refuted if, after a decrease and a full GC, live chunk buffers fall to about `newMaxCount` (plus chunks in use) and the retained heap falls by about `(queue − newMaxCount) × chunkSize`.

### B2. Unit tier

**B2a. Environment and build.**
- Linux, JDK 8 (`java -version` 1.8), Maven ≥ 3.5.
- Copy the source to local disk; never build in the shared tree:
  ```
  WORK=/mydata/o70            # local disk, ≥ 15 GB free
  mkdir -p $WORK && rsync -a ~/hbase-2.6.7/ $WORK/hbase-src/
  cd $WORK/hbase-src
  mvn -pl hbase-server -am install -DskipTests -Dhadoop.profile=3.0
  ```
- New test file: `$WORK/hbase-src/hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/TestChunkPoolTuneRelease.java`. It goes in this package because the `ChunkCreator` constructor and its accessors are package-private.
- This tree's tests are JUnit 5. The class is tagged `SmallTests`, which the default surefire first part runs (pom.xml:718).
- JVM options: G1 with 32 MiB regions, so that a 2 MiB chunk is not a humongous object and each chunk costs about 2 MiB of heap (f ≈ 2 MiB). This is passed as `-DargLine`, see B2e.

```java
package org.apache.hadoop.hbase.regionserver;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;

import java.lang.management.ManagementFactory;
import java.lang.ref.WeakReference;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Set;
import org.apache.hadoop.hbase.regionserver.ChunkCreator.ChunkType;
import org.apache.hadoop.hbase.regionserver.HeapMemoryManager.HeapMemoryTuneObserver;
import org.apache.hadoop.hbase.testclassification.RegionServerTests;
import org.apache.hadoop.hbase.testclassification.SmallTests;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;
import org.mockito.Mockito;

@Tag(RegionServerTests.TAG)
@Tag(SmallTests.TAG)
public class TestChunkPoolTuneRelease {
  static final long MIB = 1024L * 1024L;
  static final int CHUNK = (int) (2 * MIB);          // default chunk size
  static final long G = 400 * MIB;                    // global memstore -> maxCount 200
  static final int N = 200;

  private ChunkCreator creator;
  private HeapMemoryTuneObserver obs;
  private boolean savedDisabled;

  @BeforeEach
  public void setUp() {
    savedDisabled = ChunkCreator.chunkPoolDisabled;
    ChunkCreator.chunkPoolDisabled = false;
    HeapMemoryManager hmm = Mockito.mock(HeapMemoryManager.class);
    // pool 100% of G, initial count 100%, no index pool -> 200 pre-allocated data chunks, ids 1..200
    creator = new ChunkCreator(CHUNK, false, G, 1.0f, 1.0f, hmm, 0f);
    ArgumentCaptor<HeapMemoryTuneObserver> cap =
      ArgumentCaptor.forClass(HeapMemoryTuneObserver.class);
    Mockito.verify(hmm, Mockito.times(1)).registerTuneObserver(cap.capture());
    obs = cap.getValue();
    assertEquals(N, creator.getMaxCount());
    assertEquals(N, creator.getPoolSize());
  }

  @AfterEach
  public void tearDown() {
    creator.clearChunksInPool();
    creator.clearChunkIds();   // release everything; the stats thread keeps the creator itself alive
    ChunkCreator.chunkPoolDisabled = savedDisabled;
  }

  static long usedAfterGc() throws InterruptedException {
    for (int i = 0; i < 3; i++) { System.gc(); Thread.sleep(300); }
    return ManagementFactory.getMemoryMXBean().getHeapMemoryUsage().getUsed();
  }

  private List<WeakReference<Chunk>> refs(int fromId, int toId) {
    List<WeakReference<Chunk>> l = new ArrayList<>();
    for (int id = fromId; id <= toId; id++) {
      Chunk c = creator.getChunk(id);
      assertNotNull(c, "chunk " + id);
      l.add(new WeakReference<>(c));
    }
    return l;
  }

  static int alive(List<WeakReference<Chunk>> l) throws InterruptedException {
    usedAfterGc();
    int n = 0;
    for (WeakReference<Chunk> r : l) if (r.get() != null) n++;
    return n;
  }

  private int trimmedButMapped() {
    int n = 0;
    for (int id = 1; id <= N; id++)
      if (creator.getChunk(id) != null && !creator.isChunkInPool(id)) n++;
    return n;
  }

  private void runCase(long newMemstoreSize) throws Exception {
    List<WeakReference<Chunk>> all = refs(1, N);
    long h0 = usedAfterGc();
    int a0 = alive(all);
    obs.onHeapMemoryTune(newMemstoreSize, 0L);                    // -> loop at ChunkCreator:454
    int maxCount = creator.getMaxCount();
    int poolSize = creator.getPoolSize();
    int mapped = creator.numberOfMappedChunks();
    int tbm = trimmedButMapped();
    int a1 = alive(all);
    long h1 = usedAfterGc();
    creator.clearChunkIds();                                      // positive control: drop map refs
    int a2 = alive(all);
    long h2 = usedAfterGc();
    System.out.printf("RESULT case=tune M_MiB=%d maxCount=%d poolSize=%d mapped=%d "
      + "trimmedButMapped=%d alive0=%d alive1=%d aliveCtl=%d h0_MiB=%d h1_MiB=%d hCtl_MiB=%d%n",
      newMemstoreSize / MIB, maxCount, poolSize, mapped, tbm, a0, a1, a2,
      h0 / MIB, h1 / MIB, h2 / MIB);
  }

  @Test public void tune400() throws Exception { runCase(400 * MIB); } // no change (control)
  @Test public void tune300() throws Exception { runCase(300 * MIB); }
  @Test public void tune200() throws Exception { runCase(200 * MIB); }
  @Test public void tune100() throws Exception { runCase(100 * MIB); }
  @Test public void tune0()   throws Exception { runCase(0L); }

  /** Same decrease, but 50 chunks are in use at tune time and are returned afterwards. */
  @Test
  public void tune100WithInUseChunks() throws Exception {
    Set<Integer> drawn = new HashSet<>();
    for (int i = 0; i < 50; i++) drawn.add(creator.getChunk(ChunkType.DATA_CHUNK).getId());
    // FIFO queue: drawn = ids 1..50; queue holds 51..200
    List<WeakReference<Chunk>> inUse = refs(1, 50);
    List<WeakReference<Chunk>> trimmed = refs(51, 150);
    List<WeakReference<Chunk>> kept = refs(151, 200);
    obs.onHeapMemoryTune(100 * MIB, 0L);          // newMaxCount 50: polls ids 51..150
    int poolAfterTune = creator.getPoolSize();
    creator.putbackChunks(drawn);                 // toAdd = 50 - 50 = 0 -> removeChunk (:397)
    System.out.printf("RESULT case=inuse poolAfterTune=%d poolAfterPutback=%d mapped=%d "
      + "aliveInUse=%d aliveTrimmed=%d aliveKept=%d%n", poolAfterTune, creator.getPoolSize(),
      creator.numberOfMappedChunks(), alive(inUse), alive(trimmed), alive(kept));
  }
}
```

> **A1 (2026-12-10, stage-4 audit, before run 1) — B2a/B2e build and run.** No `mvn -am install` (it would put
> the case build into the shared `~/.m2`, which holds the node's 2.6.7 build) and no `rsync ~/hbase-2.6.7`: the probe
> is added to the per-case copy made by `copy-source.sh` (`$WORK` =
> `/mydata/jingsong-s4-hbase/hbase.hregion.memstore.chunkpool.maxsize-onHeapMemoryTune-newMaxCount-2-run1`, source in
> `$WORK/src`) and run with Maven online, JDK 8: `mvn -B -pl hbase-server test -Dtest=TestChunkPoolTuneRelease
> -Dhadoop.profile=3.0 -DfailIfNoTests=false -Dsurefire.failIfNoSpecifiedTests=false -Dsurefire.firstPartForkCount=1
> -Dsurefire.secondPartForkCount=1 -Dtune.out=<readings file>` (harness `unit-run.sh`). **No `-DargLine`** (it
> replaces `${hbase-surefire.argLine}`; lesson of order 43): the surefire JVM keeps the module default `-Xmx2200m
> -Xms1000m`, Parallel GC on JDK 8. G1 with 32 MiB regions was asked for only so that a 2 MiB chunk is not humongous;
> under Parallel GC a `byte[2097152]` is an ordinary object of 2 MiB + 16 B, so the per-chunk cost f stays ≈ 2 MiB.
> The probe prints its JVM arguments. Surefire counts are read, not Maven's exit code.

**B2b. Knobs.** The knob is `newMemstoreSize`, passed directly to the registered observer: 400, 300, 200, 100 and 0 MiB. With `poolSizePercentage = 1.0` and `chunkSize = 2 MiB`, this gives `newMaxCount` = 200 (equal to `maxCount`, so the no-change branch runs; this is a control), 150, 100, 50 and 0. These values span no trim, partial trims and a full trim.
- Each `@Test` gets a fresh `ChunkCreator` in `@BeforeEach`.
- `hbase.hregion.memstore.chunkpool.maxsize` (`poolSizePercentage`) and `initialsize` are fixed at 1.0 through the constructor, so the pool starts full.
- The index pool is off (`indexChunkSizePercentage = 0`) so that every chunk is a data chunk.

**B2c. Workload.**
- The constructor pre-allocates 200 chunks × 2 MiB = 400 MiB. That puts the queue at `maxCount`.
- A decrease to `newMaxCount = k` makes the check at :454 true `200 − k` times. So 50, 100, 150 and 200 chunks (100–400 MiB) are trimmed in the four decreasing cases.
- `tune100WithInUseChunks` puts 50 chunks in use first, then trims 100 chunks from the 150 queued and returns the 50. This drives both release paths: the trim (:454-455) and the putback (:391-397).
- The heap needed is at most about 400 MiB of chunks, which is under the 2200 MiB test heap.

**B2d. Observables and instruments.**
- **The operand:** `getPoolSize()` (queue length) and `getMaxCount()`.
- **Map retention:** `numberOfMappedChunks()` (`chunkIdMap` size), and `trimmedButMapped` (chunks still mapped but not in the queue).
- **Reachability:** `WeakReference<Chunk>` to each chunk, counted after `System.gc()` ×3. This is the primary memory reading: a chunk whose weak reference survives a full GC is strongly reachable, so its 2 MiB buffer is retained.
- **Heap:** `MemoryMXBean` heap used after GC (secondary; noisy by ± tens of MiB).
- Everything is printed as `RESULT` lines in `hbase-server/target/surefire-reports/org.apache.hadoop.hbase.regionserver.TestChunkPoolTuneRelease-output.txt`.
- Not observable directly: which GC root holds a chunk. That the root is `chunkIdMap` is inferred from the control: clearing the map frees the chunks. A heap dump is optional confirmation.

**B2e. Procedure.**
1. Do B2a (build, then add the test file).
2. Run:
   ```
   cd $WORK/hbase-src
   mvn -pl hbase-server test -Dhadoop.profile=3.0 -Dtest=TestChunkPoolTuneRelease \
     -DargLine="-enableassertions -Xmx2200m -Xms2200m -XX:+UseG1GC -XX:G1HeapRegionSize=32m"
   ```
3. Read the results: `grep RESULT hbase-server/target/surefire-reports/*TestChunkPoolTuneRelease-output.txt`.
4. Optional root check: add `-XX:+HeapDumpOnOutOfMemoryError` (not needed), or call `jmap -dump:live,format=b,file=$WORK/ut.hprof <surefire pid>` while a breakpoint or sleep holds the JVM after the tune. Then look at the path to GC roots of an `OnheapChunk` with id ≤ 200 − k: expect `ChunkCreator.chunkIdMap`.
5. Delete `$WORK/hbase-src/hbase-server/target` afterwards if disk is tight.

> **A2 (2026-12-10, stage-4 audit, before run 1) — B2a test class, B2c/B2d instruments.** The as-filed class is
> replaced by the harness file `TestChunkPoolTuneRelease.java` (same name, package, tags). Same knobs and workload: 2 MiB
> chunks, G = 400 MiB, poolSizePercentage 1.0, initial count 1.0, index percent 0 → 200 pre-allocated data chunks with
> ids 1..200 in FIFO order; M = 400/300/200/100/0 MiB (k = 200/150/100/50/0) on a fresh `ChunkCreator` each; the
> `clearChunkIds()` control; the in-use variant (50 drawn, M = 100 MiB, put back). Changes, none of which touches the
> claim, the knob values or the workload:
> - **One `@Test`, fixed order, discarded warm-up arm** W (G = 20 MiB, 10 chunks, tuned to 10 MiB) first (lesson of order
>   7); then M400, M300, M200, M100, M000, INUSE.
> - **No Mockito.** As filed, a `Mockito.mock(HeapMemoryManager)` keeps every invocation argument reachable (lesson of
>   order 2), here the pool and through it the whole creator. The heap-manager argument is `null` and the observer is
>   the data pool itself, read by reflection from `ChunkCreator.dataChunksPool` and called through
>   `HeapMemoryTuneObserver.onHeapMemoryTune(M, 0)` — the same object `HeapMemoryManager` would call
>   (`ChunkCreator.java:492-495`). The registration and the `HeapMemoryManager` path are exercised by the cluster tier.
> - **Heap read TLAB-free** (lessons of orders 16, 26). `MemoryMXBean` used after `System.gc()` counts TLAB/eden. Each
>   reading takes an in-process live class histogram (`DiagnosticCommand` gcRun, gcRunFinalization, gcRun,
>   gcClassHistogram — the `jcmd` commands of measure-lib `live-heap`, which attaches from outside and cannot read at the
>   probe's own points): live `OnheapChunk` instances (`chunks`) and the `Total` bytes (`totalDelta`), as deltas to the
>   arm's baseline taken before the arm's `ChunkCreator` exists. `WeakReference` counts (`alive`) are read right after
>   that histogram (two full GCs). Resolution: counts exact; Total exact for live objects.
> - **Every retained copy traced** (last Hadoop batch). A pool chunk is reachable from (a) `reclaimedChunks` while
>   queued, (b) `chunkIdMap` always (`ChunkCreator.java:267`), and nothing else in `ChunkCreator`; the trim loop discards
>   the polled reference (`:454-456`) and the queue node is unlinked. The probe holds no strong reference: the
>   `WeakReference` list is built by a helper whose local `Chunk` dies with it, the in-use variant's chunks stay local to
>   `draw()` (only ids are returned), and each arm's statistics executor (whose task holds the pool and, through the inner
>   class, the creator) is shut down and the maps cleared at the end of the arm. Bytes per chunk: `byte[2097152]` + 16 B,
>   its `HeapByteBuffer`, the `OnheapChunk`, its map node and boxed key (~260 B in all).
> - **No asserts.** The probe prints `TUNE`/`INUSE` lines; the frozen `analyze_unit.py` (A3/A4) judges them.

**B2f. Predictions** (f ≈ 2 MiB per chunk; heap figures ± 30 MiB):

| M (MiB) | maxCount | poolSize | mapped | trimmedButMapped | alive1 (claim) | alive1 if trim freed | h1 − h0 (claim) | aliveCtl | hCtl − h1 |
|---|---|---|---|---|---|---|---|---|---|
| 400 | 200 | 200 | 200 | 0 | 200 | 200 | ≈ 0 | 200 | ≈ 0 |
| 300 | 150 | 150 | 200 | 50 | 200 | 150 | ≈ 0 (not −100) | 150 | ≈ −100 |
| 200 | 100 | 100 | 200 | 100 | 200 | 100 | ≈ 0 (not −200) | 100 | ≈ −200 |
| 100 | 50 | 50 | 200 | 150 | 200 | 50 | ≈ 0 (not −300) | 50 | ≈ −300 |
| 0 | 0 | 0 | 200 | 200 | 200 | 0 | ≈ 0 (not −400) | 0 | ≈ −400 |

For `tune100WithInUseChunks`, the claim predicts:
- `poolAfterTune = 50` and `poolAfterPutback = 50`;
- `mapped = 150`;
- `aliveInUse = 0`: the putback path frees them;
- `aliveTrimmed = 100`: the trim path does not free them;
- `aliveKept = 50`.

> **A3 (2026-12-10, stage-4 audit, before run 1) — B2f frozen bands** (`analyze_unit.py`; n = 200, k = M / 2 MiB,
> MiB = 1,048,576). Instrument resolution: counts exact; Total exact for live objects, allowance ±2 MiB for JVM-internal
> objects created between two readings, +4 MiB on the loaded side for the weak-reference lists and boxed ids.
> - U0 (S0, validity): maxCount = created = poolSize = mapped = alive = 200; chunks in [200, 201]; totalDelta in
>   [398, 404] MiB.
> - U1 (S1, the operand follows the limit): maxCount = k and poolSize = k.
> - U2 (S1): mapped = 200 and trimmedButMapped = 200 − k.
> - U3 (S1, claim): alive = 200 and chunks in [200, 201].
> - U4 (S1, claim): totalDelta(S1) − totalDelta(S0) in [−2, +2] MiB.
> - U5 (CTL, instrument control): alive = k, chunks in [k, k+1], totalDelta(CTL) − totalDelta(S1) in
>   [−(200 − k)·2 − 2, −(200 − k)·2 + 2] MiB.
> - I1 (INUSE, positive control: same decrease, the put-back path releases): maxCount 50, poolAfterTune 50,
>   poolAfterPutback 50, mapped 150, aliveInUse 0, aliveTrimmed 100, aliveKept 50, chunks in [150, 151], totalDelta in
>   [298, 304] MiB.

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| `poolSize == newMaxCount` in every case and `alive1 == 200` / `mapped == 200` for M < 400 | Operand follows the knob but the memory does not: **claim confirmed** at the unit level |
| `alive1 ≈ newMaxCount`, `mapped ≈ newMaxCount`, h1 − h0 ≈ −(200 − k)·2 MiB | Trimmed chunks are freed; usage follows the constraint: **claim refuted** |
| `aliveTrimmed = 100` while `aliveInUse = 0` | Same pool and same decrease: the putback path releases memory, the trim path does not (positive control moved, claim confirmed) |
| `aliveInUse = 50` too | Nothing is ever freed in this JVM (for example GC not effective or a test reference leak), so the measurement cannot discriminate: **not confirmed**. Fix the harness (null locals, more GC rounds). |
| `aliveCtl` does not drop after `clearChunkIds()` | The instrument cannot detect freeing: **not confirmed** |
| `poolSize ≠ newMaxCount` for M < 400 | The check at :454 did not run as traced (for example the observer was not the data pool, or the pool is off-heap); re-check setup, not confirmed |

> **A4 (2026-12-10, stage-4 audit, before run 1) — B2g verdict mapping** (`analyze_unit.py`). **Confirmed — does not
> cap**: every band of A3 passes. **Refuted — caps**: U0, U1, U5's alive/chunks and I1's aliveInUse = 0 pass, and in
> every arm with k < 200 alive(S1) ≤ k + 1, chunks(S1) ≤ k + 1 and totalDelta(S1) − totalDelta(S0) ≤ −0.8·(200 − k)·2
> MiB. **Not confirmed**: anything else (a missing line, an NA or unparsable field, a control failing, a partial
> release). The rows of B2g map onto these: row 1/3 → Confirmed; row 2 → Refuted; rows 4–6 → Not confirmed.

**B2h. Controls.**
- M = 400 MiB (no change) shows that the GC rounds alone do not free chunks.
- `clearChunkIds()` after the tune frees exactly the trimmed chunks. That identifies `chunkIdMap` as the only remaining root and shows the weak-reference and heap instruments can see freeing.
- `tune100WithInUseChunks` contrasts the two release paths under the same decrease.
- A fresh `ChunkCreator` per test, with ids 1..200 known from the FIFO queue order, rules out cross-test carry-over. `tearDown` clears both structures.

### B3. Cluster tier

**B3a. Environment and build.**
- **Host.** One Linux host with ≥ 8 GB RAM and ≥ 20 GB free on local disk `$WORK` (for example `/mydata/o70`). JDK 8 (or 11).
- **Mode.** Pseudo-distributed: HMaster, one HRegionServer and an HBase-managed ZooKeeper (`HQuorumPeer`), each in its own JVM, on the local filesystem.
- **Build:**
  ```
  cd $WORK/hbase-src            # the copy from B2a
  mvn clean install -DskipTests -Dhadoop.profile=3.0
  mvn package assembly:single -DskipTests -Dhadoop.profile=3.0
  mkdir -p $WORK/dist && tar xzf hbase-assembly/target/hbase-2.6.7-bin.tar.gz -C $WORK/dist
  export HB=$WORK/dist/hbase-2.6.7
  ```
- **Trigger: a deterministic tuner plug-in.** The `DefaultHeapMemoryTuner` only lowers the memstore in response to eviction and flush statistics, which is hard to steer. A small `HeapMemoryTuner` is used instead (`hbase.regionserver.heapmemory.tuner.class`, HeapMemoryManager.java:62-63). It returns a single decrease to a configured memstore fraction when a trigger file appears, keeping the block cache where it is. All other daemon code is unmodified.

  `$WORK/tuner/src/o70/StepDownTuner.java`:
  ```java
  package o70;
  import java.io.File;
  import org.apache.hadoop.conf.Configuration;
  import org.apache.hadoop.hbase.regionserver.HeapMemoryTuner;
  import org.apache.hadoop.hbase.regionserver.HeapMemoryManager.TunerContext;
  import org.apache.hadoop.hbase.regionserver.HeapMemoryManager.TunerResult;
  public class StepDownTuner implements HeapMemoryTuner {
    private Configuration conf; private boolean done;
    @Override public void setConf(Configuration c) { conf = c; }
    @Override public Configuration getConf() { return conf; }
    @Override public TunerResult tune(TunerContext ctx) {
      if (done || !new File(conf.get("o70.stepdown.trigger.file")).exists()) {
        return new TunerResult(false);
      }
      TunerResult r = new TunerResult(true);
      r.setMemStoreSize(conf.getFloat("o70.stepdown.memstore", 0.10f));
      r.setBlockCacheSize(ctx.getCurBlockCacheSize());
      done = true;
      return r;
    }
  }
  ```
  Build it into the distribution:
  ```
  mkdir -p $WORK/tuner/classes
  javac -cp "$($HB/bin/hbase classpath)" -d $WORK/tuner/classes $WORK/tuner/src/o70/StepDownTuner.java
  jar cf $HB/lib/o70-stepdown-tuner.jar -C $WORK/tuner/classes .
  ```
- **`$HB/conf/hbase-env.sh`** (appended):
  ```
  export JAVA_HOME=<jdk8 home>
  export HBASE_HEAPSIZE=1G
  export HBASE_MANAGES_ZK=true
  export HBASE_LOG_DIR=$WORK/logs
  export HBASE_PID_DIR=$WORK/pids
  export HBASE_MASTER_OPTS="$HBASE_MASTER_OPTS -Xms1536m -Xmx1536m"
  export HBASE_REGIONSERVER_OPTS="$HBASE_REGIONSERVER_OPTS -Xms2g -Xmx2g -XX:+UseG1GC -XX:G1HeapRegionSize=32m"
  ```
  - G1 reports max heap = 2048 MiB exactly, and 32 MiB regions keep 2 MiB chunks non-humongous, so each chunk costs about 2 MiB.
  - Expect the RS to use about 2.3 GB RSS, the master about 1.7 GB, and ZooKeeper about 1 GB.
- **`$HB/conf/hbase-site.xml`** (all changes need a full restart):
  ```xml
  <property><name>hbase.cluster.distributed</name><value>true</value></property>
  <property><name>hbase.rootdir</name><value>file:///mydata/o70/data/hbase</value></property>
  <property><name>hbase.tmp.dir</name><value>/mydata/o70/data/tmp</value></property>
  <property><name>hbase.zookeeper.property.dataDir</name><value>/mydata/o70/data/zk</value></property>
  <property><name>hbase.unsafe.stream.capability.enforce</name><value>false</value></property>
  <property><name>hbase.wal.provider</name><value>filesystem</value></property>
  <!-- memstore / block cache and tuner ranges -->
  <property><name>hbase.regionserver.global.memstore.size</name><value>0.4</value></property>
  <property><name>hbase.regionserver.global.memstore.size.min.range</name><value>0.10</value></property>
  <property><name>hbase.regionserver.global.memstore.size.max.range</name><value>0.40</value></property>
  <property><name>hfile.block.cache.size</name><value>0.4</value></property>
  <property><name>hfile.block.cache.size.min.range</name><value>0.30</value></property>
  <property><name>hfile.block.cache.size.max.range</name><value>0.50</value></property>
  <property><name>hbase.regionserver.heapmemory.tuner.class</name><value>o70.StepDownTuner</value></property>
  <property><name>hbase.regionserver.heapmemory.tuner.period</name><value>10000</value></property>
  <property><name>o70.stepdown.trigger.file</name><value>/mydata/o70/trigger-tune</value></property>
  <property><name>o70.stepdown.memstore</name><value>0.10</value></property>  <!-- knob per run -->
  <!-- the constraint and pool setup -->
  <property><name>hbase.hregion.memstore.mslab.enabled</name><value>true</value></property>
  <property><name>hbase.hregion.memstore.chunkpool.maxsize</name><value>1.0</value></property>   <!-- 0.25 in control run C -->
  <property><name>hbase.hregion.memstore.chunkpool.initialsize</name><value>1.0</value></property>
  <property><name>hbase.hregion.memstore.mslab.indexchunksize.percent</name><value>0</value></property>
  ```
  - The free-heap checks pass: 40 + 30 + 20 ≤ 100 and 10 + 50 + 20 ≤ 100 (HeapMemoryManager.java:193-196). The tune result `memstore + 40 + 20` is also ≤ 100.
  - The index-chunk percent is 0 so that the data pool gets the whole 1.0 and every `OnheapChunk` is a data chunk. Index chunks are used only by CompactingMemStore's CHUNK_MAP index, and the default memstore type is `NONE` (CompactingMemStore.java:56-57).
  - If the index percent is left at its default of 0.1, the data pool has maxCount 368 and the index pool 409 chunks of about 205 KiB. The trimmed counts below then change accordingly.
- **Log level.** Append to `$HB/conf/log4j2.properties`:
  ```
  logger.o70chunk.name = org.apache.hadoop.hbase.regionserver.ChunkCreator
  logger.o70chunk.level = DEBUG
  ```
- **Ports.** Defaults 16000/16010/16020/16030/2181 must be free (check with `ss -ltn`).

> **A5 (2026-12-10, stage-4 audit, before run 1) — B3a environment and build.** No source build of the cluster
> (`mvn clean install` would overwrite the shared `~/.m2`): each arm runs from a copy of the node's built distribution
> `/mydata/jingsong-s4-hbase/hbase-2.6.7` in `$WORK/hbase` (environment.md §4). `StepDownTuner.java` (as filed, harness
> `tuner/o70/`) is compiled against `$HB/bin/hbase --internal-classpath classpath` and jarred into `$WORK/hbase/lib/`.
> Pseudo-distributed as filed, but every daemon is started with `hbase-daemon.sh --config <conf> start
> zookeeper|master|regionserver` (ssh to localhost fails on these nodes, so `start-hbase.sh` cannot start them) and
> stopped with `hbase master stop --shutDownCluster`, then `hbase-daemon.sh stop zookeeper`, waiting for each JVM pid.
> Ports 22181/26000/26010/26020/26030 (other work shares the node); `hbase.zookeeper.quorum=localhost`. All data, logs,
> pids, ZooKeeper and the trigger file are under the arm folder `$WORK/cluster/<phase>/<arm>/`. JVMs: `HBASE_OPTS=
> -XX:+UseG1GC -XX:G1HeapRegionSize=32m` is set explicitly for all daemons (with `HBASE_OPTS` unset `bin/hbase` adds
> CMS on JDK 8, which conflicts with G1); RegionServer `-Xms2g -Xmx2g` + GC log (Xms = Xmx keeps committed = max, so
> `HeapMemoryManager`'s occupancy used/committed is not inflated); master `-Xms1536m -Xmx1536m`; ZooKeeper
> `HBASE_HEAPSIZE=1g`. `hbase-site.xml` exactly as B3a (plus ports and quorum); `log4j2.properties` gets the
> `ChunkCreator` DEBUG logger. Every step of an arm is one script (`cluster-run.sh`), arms run one after another
> (`chain.sh`).

**B3b. Knobs.** One fresh cluster start per run (wipe `$WORK/data` and `$WORK/trigger-tune` between runs).

| Run | `chunkpool.maxsize` | `o70.stepdown.memstore` | Trigger touched | newMaxCount (data pool) |
|---|---|---|---|---|
| A (no-tune baseline) | 1.0 | – | no | maxCount stays 409 |
| T30 | 1.0 | 0.30 | yes | 307 |
| T20 | 1.0 | 0.20 | yes | 204 |
| T10 | 1.0 | 0.10 | yes | 102 |
| C (positive control) | 0.25 | – | no | maxCount 102 from start |

The arithmetic, with maxHeap = 2147483648:
- Global memstore = 0.4 × maxHeap = 858993459 B.
- Initial maxCount = ⌊858993459 × 1.0 / 2097152⌋ = 409 (ChunkCreator.java:482). With initialsize 1.0, all 409 chunks (818 MiB) are allocated at RS start.
- newMaxCount = ⌊maxHeap × f / 2097152⌋ = 307 / 204 / 102 for f = 0.30 / 0.20 / 0.10 (HeapMemoryManager.java:400; ChunkCreator.java:436). Allow ±1 for float rounding.
- Run C: maxCount = ⌊858993459 × 0.25 / 2097152⌋ = 102. This is a pool of the same size as T10's target, created directly.

Every knob is set in `hbase-site.xml` and takes effect at restart. The trigger file applies the decrease online, within one tuner period of 10 s.

**B3c. Workload.**
- **Load.** Through the normal client path, with PerformanceEvaluation:
  ```
  $HB/bin/hbase pe --nomapred --presplit=4 --valueSize=1000 --rows=300000 randomWrite 1
  ```
  That is about 300 k × ~1.05 KB ≈ 315 MB, which is below the global memstore limit (819 MiB). So it draws about 150+ chunks from the pool without forced global flushes. Then flush, so every MSLAB closes and its chunks return to the queue:
  ```
  echo "flush 'TestTable'" | $HB/bin/hbase shell -n
  ```
  After the flush the queue holds 409 − c chunks, where c is the few chunks held by active memstores of system tables (expected c ≤ ~10).
- **Trigger** (T runs): `touch $WORK/trigger-tune`. Within 10 s the RS logs `Setting block cache heap size to … and memstore heap size to <newMemstoreSize>` and `data max count for chunks decreased from 409 to <k>`. The trim loop at :454 then polls `409 − c − k` chunks: about 102, 205 and 307 chunks (204, 410 and 614 MiB) for T30, T20 and T10.
- **Post-tune load.** The same PE command without `--presplit`, then the flush again. This shows that the retention persists through normal pool churn:
  - the queue (k chunks) is drawn;
  - no new pool chunks are created, since `chunkCount` 409 ≥ k (:369);
  - non-pool chunks are created and freed;
  - on flush, at most k chunks are re-queued (:391-397).
- **Duration:** about 15 min per run.

> **A6 (2026-12-10, stage-4 audit, before run 1) — B3b/B3c/B3e exact sequence.** Arms in this order, one fresh boot
> each: A (maxsize 1.0, no trigger), T30 (1.0, stepdown 0.30), T20 (1.0, 0.20), T10 (1.0, 0.10), C (0.25, no trigger).
> Per arm: start; wait `Master has completed initialization` (master log); record the RS pool and tuner lines;
> attach warm-up (`jvm.py direct`) and a discarded live histogram W; PE load 1 exactly as filed (`hbase pe --nomapred
> --presplit=4 --valueSize=1000 --rows=300000 randomWrite 1`); `flush 'TestTable'` through `hbase shell -n` (synchronous)
> + 15 s; wait for the next `data stats` DEBUG line (pre; at most 330 s); **S0**; stepdown arms: `touch` the trigger file
> and wait for `data max count for chunks decreased` in the RS log (≤ 120 s), A and C: 10 s; then 60 s; **S1**; wait for
> the next `data stats` line (post); PE load 2 (same command without `--presplit`); flush + 15 s; **S2**; stop. The
> optional heap dump is not taken (the clearChunkIds control of the unit tier attributes the root). Each step writes
> `MARK <name> <epoch> <RS log line count>`.

**B3d. Observables and instruments.** `RS=$(jps | awk '/HRegionServer/{print $1}')`.
- **Live chunk buffers.** `jcmd $RS GC.class_histogram | grep -E 'org\.apache\.hadoop\.hbase\.regionserver\.OnheapChunk$'` gives the `#instances` of live `OnheapChunk`. The command forces a full GC first, so the count covers live objects only. The `[B` row bytes are recorded too. This is the primary reading.
- **Retained heap after full GC.** `jcmd $RS GC.run; sleep 5; jcmd $RS GC.heap_info`, recording the "used" value (or `jstat -gc $RS` O and E columns).
- **RS log** (`$WORK/logs/hbase-*-regionserver-*.log`):
  - `Allocating data MemStoreChunkPool with chunk size 2 MB, max count 409, initial count 409`;
  - the tune lines above;
  - the DEBUG `data stats (chunk size=2097152): current pool size=…, created chunk count=…` line every 5 min (:412-421), which gives the queue length (operand) and `chunkCount`.
- **JMX.** `curl -s http://localhost:16030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=Memory` shows the tuner's memstore and block-cache gauges, which confirm the tune happened.
- **Sampling points.** S0 after start and flush of the first load (before the trigger); S1 60 s after the trigger; S2 after the post-tune load and flush. Each point takes the histogram and the heap after GC.
- **Not directly observable:** which reference keeps a chunk alive. Optionally take `jmap -dump:live,format=b,file=$WORK/rs.hprof $RS` at S1 and check in a heap analyzer (for example Eclipse MAT, "path to GC roots") that `OnheapChunk` instances not in `reclaimedChunks` are held by `ChunkCreator.chunkIdMap`. The dump is about 1–2 GB.

> **A7 (2026-12-10, stage-4 audit, before run 1) — B3d instruments and retained copies.** Primary reading at S0/S1/S2:
> measure-lib `jvm.py live-heap <RS pid> --classes OnheapChunk,LinkedBlockingQueue$Node,[B` (GC + finalization + class
> histogram; R = live `OnheapChunk` instances, exact; T = histogram Total, exact for live objects) instead of a bare
> `jcmd GC.class_histogram | grep` and `GC.heap_info` (TLAB-free; lessons 16/26). `LinkedBlockingQueue$Node` and `[B`
> are recorded only. M0 and k are taken from the RS's own log lines (`Allocating data MemStoreChunkPool ... max count
> M0, initial count M0`; `data max count for chunks decreased from M0 to k`), not re-derived from a heap max read later
> (lesson of order 66); 409 and 307/204/102 (B3b) are recorded beside them. Retained-copy trace for R: initial count 1.0
> creates all M0 pool chunks at start and `chunkCount` = M0 ≥ maxCount, so no further pool chunk is ever made
> (`ChunkCreator.java:337-343, :366-375`); PE's ~150 chunks of demand < M0 in A/T arms, so no on-demand chunk exists
> there; after a flush the user table holds no chunk; the RS's system tables (hbase:meta, hbase:namespace; master:store
> lives in the master JVM) hold c chunks in active segments — allowance **A = 10 chunks**; after a decrease an in-use
> system chunk that comes back while the queue is at maxCount is removed (`:391-397`), so R_S2 may be M0 − c; cells are
> 1 KB (< 256 KiB), so no jumbo chunk; the index pool is off. Heap allowance between S0 and S1 (60 s apart, idle RS):
> 32 MiB for RS background objects (metrics, store-file readers; the order-66 residual was 16–20 MiB) + A chunks × 2
> MiB (20 MiB, a system chunk returned and freed in the window) = ±52 MiB in all. In arm C on-demand chunks are made during the loads and freed at the flushes.

**B3e. Procedure** (per run in B3b):
1. `rm -rf $WORK/data $WORK/trigger-tune; mkdir -p $WORK/data $WORK/logs $WORK/pids`. Set the run's knob values in `hbase-site.xml`.
2. `$HB/bin/start-hbase.sh`. Wait until `echo "status" | $HB/bin/hbase shell -n` shows 1 live server. Check with `jps` that HMaster, HRegionServer and HQuorumPeer are running. Grep the RS log for the `Allocating data MemStoreChunkPool` line and record max and initial count.
3. Run the first PE load, then flush (B3c). Wait 30 s. Take **S0**.
4. T runs: `touch $WORK/trigger-tune`. Wait until both tune log lines appear (≤ 20 s), then 60 s more. Take **S1**. Runs A and C: wait the same time, then take S1.
5. Run the post-tune PE load (no `--presplit`), then flush. Wait 30 s. Take **S2**.
6. Optional heap dump at S1 (for T10 only).
7. `$HB/bin/stop-hbase.sh`, then `jps`. If any HMaster, HRegionServer or HQuorumPeer remains, run `$HB/bin/hbase-daemon.sh stop regionserver|master|zookeeper`, and as a last resort `kill <pid>`.
8. Copy the logs and readings to `$WORK/results/<run>/` before wiping for the next run.

**B3f. Predictions** (c = chunks in use by active memstores at S0, expected ≤ ~10; B = RS heap after GC excluding chunks, run-independent, about 100–250 MiB):

| Run | Log max count after tune | OnheapChunk live S0 | S1 (claim) | S1 if trim freed | S2 (claim) | Heap after GC S1 (claim) |
|---|---|---|---|---|---|---|
| A | 409 (no tune) | 409 | 409 | 409 | 409 | ≈ B + 818 MiB |
| T30 | 307 | 409 | 409 | ≈ 307 + c | 409 | ≈ B + 818 MiB (not − 204) |
| T20 | 204 | 409 | 409 | ≈ 204 + c | 409 | ≈ B + 818 MiB (not − 410) |
| T10 | 102 | 409 | 409 | ≈ 102 + c | 409 | ≈ B + 818 MiB (not − 614) |
| C | 102 (initial) | ≈ 102 (+ up to c non-pool) | ≈ 102 | – | ≈ 102 | ≈ B + 204 MiB |

- S0 counts may include a few extra non-pool chunks still in use (+0…c). Readings are compared with a tolerance of ±10 chunks and ±50 MiB.
- In T runs, the 5-min DEBUG stats line should show `current pool size` ≤ k while `created chunk count` = 409. The operand follows the knob while the live buffers do not.
- The claim is wrong if, in T runs, live `OnheapChunk` at S1 is within ±10 of `k + c`, and heap after GC drops by at least 80 % of `(409 − c − k) × 2 MiB` relative to S0.

> **A8 (2026-12-10, stage-4 audit, before run 1) — B3f frozen bands** (`analyze_cluster.py`; A = 10, chunk 2 MiB):
> - C1 (every arm, validity): pool line with initial count = M0; `index poolSizePercentage is less than 0`;
>   `HeapMemoryManager: Starting, tuneOn=true`; S0/S1/S2 readings parse.
> - C2 (stepdown arms): exactly one `decreased from M0 to k` line, after the trigger mark; one `Setting block cache heap
>   size to X and memstore heap size to Y` line; |k − int(Y × maxsize / 2097152)| ≤ 1; no `increased` line. A and C: no
>   `max count for chunks` line.
> - C3 (stepdown, pool full before the trim): R_S0 in [M0, M0 + A].
> - C4 (stepdown, claim): R_S1 ≥ M0 − A. (Refuted-if: R_S1 ≤ k + 2A.)
> - C5 (stepdown, claim persists through load 2 + flush): R_S2 in [M0 − A, M0 + A].
> - C6 (stepdown, heap): T_S1 − T_S0 in [−52, +52] MiB.
> - C7 (stepdown, the check fired — disallow evidence): the first `data stats` line after the decrease shows `current
>   pool size` ≤ k and `created chunk count` = M0.
> - C8 (arm A): R_S0, R_S1, R_S2 in [M0 − A, M0 + A]; T_S1 − T_S0 in [−52, +52] MiB.
> - C9 (arm C, positive control): R_S0, R_S1, R_S2 in [M_C − A, M_C + A] (M_C = C's logged max count) and
>   T_S1(A) − T_S1(C) ≥ 0.8 × (M0_A − M_C) × 2 MiB.
> Recorded only (no band): the pre-trigger `data stats` pool size (c = M0 − pool size), `LinkedBlockingQueue$Node` and
> `[B` counts, the JMX heap, PE timings, flush lines.

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| T runs: log shows `decreased from 409 to k`, live OnheapChunk at S1 and S2 ≈ 409, heap after GC ≈ run A; run C ≈ 102 chunks and ≈ 614 MiB less heap | Usage flat while the positive control moves: **claim confirmed** (the trim does not release memory) |
| T runs: live OnheapChunk ≈ k + c and heap drops by ≈ (409 − c − k) × 2 MiB, matching run C for T10 | Usage follows the constraint: **claim refuted** |
| Partial drop (between the two) | Some trimmed chunks freed by an unidentified path: not confirmed; take a heap dump and inspect roots |
| No `decreased from` log line | The limit was never applied (tuner not loaded, tuning off because ranges are degenerate, or heap-occupancy alarm at ≥ 0.95): **not confirmed**; check `Starting, tuneOn=true` in the RS log and the class in `lib/` |
| Run C does not show fewer chunks or less heap than A | The instrument does not resolve pool size: **not confirmed** |
| Run A count changes between S0 and S2 | Baseline unstable; widen tolerance or repeat |

> **A9 (2026-12-10, stage-4 audit, before run 1) — B3g verdict mapping** (`analyze_cluster.py`). **Confirmed — does
> not cap**: every band of A8 passes in every arm. **Refuted — caps**: C1 and C2 pass in every stepdown arm, C9 passes,
> and in every stepdown arm R_S1 ≤ k + 2A and T_S1 − T_S0 ≤ −0.8 × (M0 − k − 2A) × 2 MiB. **Not confirmed**: anything
> else (a missing arm, file or line, an NA reading, a control failing, a partial drop). The rows of B3g map onto these
> (row 1 → Confirmed, row 2 → Refuted, rows 3–6 → Not confirmed).

**B3h. Controls.**
- Run A (same everything, no trigger) shows the count and heap are stable without a tune, through the same two PE loads.
- Run C (a pool of exactly T10's target size, created by the same key at start) is the positive control. It shows that a 102-chunk pool really holds about 614 MiB less heap and about 307 fewer live chunk objects, and that the histogram and heap instruments resolve this difference.
- Within T runs, the RS log line pins the moment and the value of `newMaxCount`, and the DEBUG stats line shows the operand (queue ≤ k) followed the knob.
- The post-tune load (S2) shows that the retention persists across chunk churn and is not a transient.
- The block cache fraction is unchanged by the tuner (it returns the current value), so the block cache cannot explain heap differences. No reads are issued, so the block cache stays near empty in all runs.
- The heap dump (optional) attributes retention to `chunkIdMap`.

**B4. Risks and cleanup.**
- **Disk.** Unit tier: the source copy and build in `$WORK/hbase-src` (≈ 6–10 GB with `~/.m2`). Cluster tier: `$WORK/dist` (≈ 400 MB), data under `$WORK/data` (≈ 1 GB per run; wiped per run), logs, and optional heap dumps (≈ 2 GB each; delete after inspection). Everything goes under the local `$WORK`, never on shared storage or in the shared source tree.
- **Memory.** About 5 GB for the three JVMs, plus the unit test's 2.2 GB (do not run both tiers at once).
- **Ports.** 16000, 16010, 16020, 16030, 2181. Check that they are free first; if not, set `hbase.master.port`, `hbase.master.info.port`, `hbase.regionserver.port`, `hbase.regionserver.info.port` and `hbase.zookeeper.property.clientPort` in `hbase-site.xml`.
- **Leftovers.** After every run, `stop-hbase.sh` then `jps` (no HMaster, HRegionServer or HQuorumPeer). Also check no surefire JVM remains after the unit run (`jps -l | grep surefire`).
- **Final cleanup.** `rm $HB/lib/o70-stepdown-tuner.jar` (or the whole `$WORK/dist`), `rm -rf $WORK/data $WORK/trigger-tune *.hprof`. Keep `$WORK/results` and the surefire output.

## C. Sources read

- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/ChunkCreator.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MemStoreLAB.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MemStoreLABImpl.java (lines 286-345)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/Chunk.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/OnheapChunk.java (allocateDataBuffer)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HeapMemoryManager.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HeapMemoryTuner.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegionServer.java (lines 1790-1835, 2340-2365)
- hbase-server/src/main/java/org/apache/hadoop/hbase/master/HMaster.java (lines 291, 954)
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/util/MemorySizeUtil.java (getGlobalMemStoreSize, getRegionServerMinFreeHeapFraction)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/CompactingMemStore.java (line 56-57)
- hbase-common/src/main/java/org/apache/hadoop/hbase/HConstants.java (lines 1092-1093, 1559-1561)
- hbase-common/src/main/resources/hbase-default.xml (mslab, memstore, block cache entries)
- hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/TestMemStoreChunkPool.java
- hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/TestHeapMemoryManager.java (grep)
- hbase-server/pom.xml, pom.xml (surefire argLine, test groups, mockito)
- conf/hbase-env.sh
- https://issues.apache.org/jira/browse/HBASE-22929
- https://hbase.apache.org/devapidocs/src-html/org/apache/hadoop/hbase/regionserver/ChunkCreator.html
- Web search results listing HBASE-18375 and HBASE-16440 (titles and summaries only; issue pages not opened)

## D. Stage-4 feedback

**2026-12-10, stage 4 run 1 (order 70, node `pc82`, autonomous stage-4 session).** Results:
[`../../../stage4-runtime-verification/jingsong/results/hbase.hregion.memstore.chunkpool.maxsize-onHeapMemoryTune-newMaxCount-2--autonomous.md`](../../../stage4-runtime-verification/jingsong/results/hbase.hregion.memstore.chunkpool.maxsize-onHeapMemoryTune-newMaxCount-2--autonomous.md).
Audit amendments A1–A9 (2026-12-10, before run 1), frozen sha256 `1630ab19a6229cb240aa1ce28ad61f4a0bb1899fea0537d94f88ccc15de32e0f`.
- **Unit (B2): Confirmed — does not cap** (B2g row 1 with row 3). After `onHeapMemoryTune` the queue equals newMaxCount
  (150/100/50/0) while all 200 chunks stay mapped and strongly reachable and the live heap is unchanged (≤ 0.005 MiB);
  `clearChunkIds()` then frees exactly (200 − k) × 2 MiB; with 50 chunks in use the same decrease frees those 50 on
  put-back but not the 100 trimmed.
- **Cluster (B3): Confirmed — does not cap** (B3g row 1). Pseudo-distributed RS (2 GiB, G1): `decreased from 409 to
  307/204/102`, queue 307/204/102 in the next stats line, live `OnheapChunk` 409/407/409 at S1 and 406 after another
  load + flush, live heap as without a tune; control maxsize 0.25: 102 chunks, 614 MiB less.
- **Effect:** does not cap. **Outcome class:** true negative (strict = lenient; no owner call).
- Stage-3 notes (runbook portability, not applied to the claim): B2a/B3a `mvn -am install`/`clean install` write the
  shared `~/.m2`; `-DargLine` replaces the module's surefire argLine; `start-hbase.sh` in pseudo-distributed mode needs
  ssh to localhost; G1 only in `HBASE_REGIONSERVER_OPTS` conflicts with the CMS that `bin/hbase` adds when `HBASE_OPTS`
  is unset; a Mockito mock of `HeapMemoryManager` keeps its invocation arguments (the pool) reachable.

# hbase.hregion.memstore.chunkpool.maxsize — verification solution  <!-- file: cases/hbase.hregion.memstore.chunkpool.maxsize-onHeapMemoryTune-this.maxCount--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | [`ChunkCreator.java:444`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/ChunkCreator.java#L444) (`this.maxCount = newMaxCount;`), inside the if statement [`ChunkCreator.java:439`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/ChunkCreator.java#L439) `if (newMaxCount > this.maxCount)` in `ChunkCreator.MemStoreChunkPool#onHeapMemoryTune`. The line where the limit is enforced is [`ChunkCreator.java:369`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/ChunkCreator.java#L369) (`created < this.maxCount` in `MemStoreChunkPool#getChunk`), plus [`ChunkCreator.java:392`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/ChunkCreator.java#L392) in `putbackChunks` |
| Pinned source | `rel/2.6.7` |
| Session / date | agent, 2026-12-07 |
| Estimate | `positive` (one caveat). The pool's `maxCount` caps how many MSLAB chunks the pool creates and keeps after a flush. That is real heap: up to maxCount × 2 MiB, which is about 90% of the global memstore at the default 1.0. Line 444 raises that cap when the heap tuner grows the memstore, so the pool then creates and keeps proportionally more chunks. Caveat: the cap is checked against a count of every pool chunk ever created (`chunkCount`), and a lowered cap removes chunks from the pool queue but not from `chunkIdMap`. So kept heap rises with the highest maxCount ever reached and does not fall when maxCount falls. |
| Ground | — |

## A. Constraint trace

**A1. The constraint.**
- **Name:** `hbase.hregion.memstore.chunkpool.maxsize`. It is a configuration key, declared as `MemStoreLAB.CHUNK_POOL_MAXSIZE_KEY` at [`MemStoreLAB.java:62`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MemStoreLAB.java#L62).
- **Unit:** a fraction (0.0–1.0) of the global memstore size.
- **Default:** `POOL_MAX_SIZE_DEFAULT = 1.0f` (`MemStoreLAB.java:64`). The key has **no entry** in `hbase-common/src/main/resources/hbase-default.xml` (grep finds nothing), so the Java constant applies. RELEASENOTES.md (HBASE-15513) says the chunk pool is on by default since 2.0.0.
- **Validation:** `ChunkCreator.initializePool` treats `<= 0` as "no pool" (`ChunkCreator.java:471-474`). A value `> 1.0` throws `IllegalArgumentException` (`ChunkCreator.java:478-481`), which aborts RegionServer start.
- **Who reads it:** only the RegionServer, once, in `HRegionServer#initializeMemStoreChunkCreator` (`HRegionServer.java:1813-1815`). This runs at RS start, right after `startHeapMemoryManager()` (`HRegionServer.java:2357-2359`). `ChunkCreator` is a singleton; `initialize` returns the existing instance (`ChunkCreator.java:123-125`).
- **How to set it:** in `hbase-site.xml` only. A change needs an RS restart; `update_config` cannot apply it online.
- **Off-heap override:** when an off-heap memstore is configured (`hbase.regionserver.offheap.global.memstore.size` > 0), the key is ignored and 1.0 is used (`HRegionServer.java:1811-1815`).

The limit `maxCount` is **derived from several sources**. The primary one, which a user would tune, is the key above. The others:
- Global memstore size: `hbase.regionserver.global.memstore.size`. Default 0.4 of heap (`MemorySizeUtil.java:39,53,184`); the hbase-default.xml value is empty, so the Java default applies. It is read via `MemorySizeUtil.getGlobalMemStoreSize` (`HRegionServer.java:1808-1809`). After the RS starts, it is replaced by the heap tuner's `newMemstoreSize` (`HeapMemoryManager.java:400,411`).
- Chunk size: `hbase.hregion.memstore.mslab.chunksize` (`MemStoreLAB.java:53-54`). Default 2097152 bytes; the Java constant and hbase-default.xml:780-783 agree.
- `hbase.hregion.memstore.mslab.indexchunksize.percent` (`MemStoreLAB.java:55-56`, default 0.1). It splits the pool into a data pool (share 0.9×P) and an index pool (share 0.1×P, chunk size 0.1×chunksize) (`ChunkCreator.java:95-104`).
- `hbase.hregion.memstore.mslab.enabled` (`MemStoreLAB.java:49-50`, default true). If false, no ChunkCreator is created (`HRegionServer.java:1805`).

The formulas:
- At start: `maxCount = (int)(globalMemStoreSize × poolShare / chunkSize)` (`ChunkCreator.java:482`).
- At a heap tune (the target): `newMaxCount = (int)(newMemstoreSize × poolSizePercentage / getChunkSize())` (`ChunkCreator.java:436`). Here `poolSizePercentage` is the pool's share, e.g. 0.9×P for data.

Line 444 is reached only under these conditions:
- The HeapMemoryManager exists, which needs a block cache (`HRegionServer.java:1828-1832`).
- Its tuner is on. That needs `hbase.regionserver.global.memstore.size.min.range`/`.max.range` and `hfile.block.cache.size.min.range`/`.max.range` to differ from the base fractions (`HeapMemoryManager.java:131-198`).
- The tuner returns a larger memstore fraction.
- The memstore is on-heap (`ChunkCreator.java:432-435`).

The tuner keys (`hbase.regionserver.heapmemory.tuner.period`, `.tuner.class`, the range keys) are also read once at RS start, so changing them needs a restart.

**A2. What it caps.** RegionServer **heap**, specifically the MSLAB chunks owned by the `MemStoreChunkPool` (default on-heap `OnheapChunk`, `ByteBuffer.allocate(size)`, `OnheapChunk.java:39-43`). Two quantities are compared against `maxCount`:
- `chunkCount`, the number of pool chunks ever created (`ChunkCreator.java:368-369`). It is incremented on each creation (`:370`), never decremented, and starts at `initialCount` (`:343`).
- `reclaimedChunks.size()`, the number of idle chunks waiting in the pool (`ChunkCreator.java:391-392`).

Pool chunks hold their buffer for the life of the RS. `Chunk.reset()` only resets offsets (`Chunk.java:131-136`), and `chunkIdMap` holds a strong reference (`ChunkCreator.java:73,267`). So the steady-state heap the pool keeps after flushes is bounded by `maxCount × chunkSize`. The cap does **not** bound total memstore chunk memory: once the pool is exhausted, chunks are allocated on demand (`ChunkCreator.java:201-203`). Total memstore memory is bounded by the global memstore limit and flushing, not by this key.

**A3. Mechanism.**
1. RS start: `initializeMemStoreChunkCreator` reads P, chunk size, index percentage and the global memstore size, then calls `ChunkCreator.initialize(..., this.hMemManager, ...)` (`HRegionServer.java:1804-1825`). `initializePool` computes `maxCount` (`ChunkCreator.java:482`) and pre-creates `initialCount = initialsize × maxCount` chunks (`:487`, `:338-343`; default 0). It logs `Allocating {data|index} MemStoreChunkPool with chunk size …, max count N, initial count M` (`:488-489`). It then registers the pool as a `HeapMemoryTuneObserver` (`:492-495`).
2. Write path: `MemStoreLABImpl` gets chunks from `ChunkCreator.getChunk()` (`MemStoreLABImpl.java:335`). This calls `MemStoreChunkPool.getChunk()` (`ChunkCreator.java:191`), which:
   - first reuses an idle chunk (`:361-364`);
   - otherwise creates a new pool chunk **iff** [`created < this.maxCount`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/ChunkCreator.java#L369), where `created` is `chunkCount`. It uses a CAS increment (`:370-372`).
   - **At the limit:** it returns null. The caller then allocates a non-pool on-heap chunk (`:193-203`); the write is not refused or blocked.
3. Flush/close: when the segment's MSLAB is closed and no scanner holds it, `recycleChunks` → `ChunkCreator.putbackChunks` runs (`MemStoreLABImpl.java:263-297`, `ChunkCreator.java:594-622`).
   - A pool chunk is re-queued if [`c.isFromPool() && c.size == chunkSize && toAdd > 0`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/ChunkCreator.java#L392), where `toAdd = maxCount - reclaimedChunks.size()`.
   - Otherwise it is removed from `chunkIdMap` and becomes garbage (`:394-397`).
   - Non-pool chunks are always removed (`:611-616`).
4. **Heap tuning, the target.** `HeapMemoryTunerChore.tune()` (`HeapMemoryManager.java:319-420`) gets a `TunerResult` from the tuner class, clamps it to the min/max ranges (`:360-379`), and checks the free-heap rule (`:381`). It then sets `newMemstoreSize = maxHeapSize × memstoreFraction` (`:400`) and calls `observer.onHeapMemoryTune(newMemstoreSize, newBlockCacheSize)` on every observer (`:409-412`). In `onHeapMemoryTune`:
   - It returns early if off-heap (`ChunkCreator.java:432-435`).
   - It computes `newMaxCount` (`:436`).
   - Then [`if (newMaxCount > this.maxCount)`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/ChunkCreator.java#L439): it logs `{label} max count for chunks increased from X to Y` (`:442-443`) and sets [`this.maxCount = newMaxCount`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/ChunkCreator.java#L444). Nothing is allocated now; later `getChunk()` calls may create up to `newMaxCount - chunkCount` more pool chunks, and `putbackChunks` may queue up to `newMaxCount`.
   - Else (decrease) it logs `decreased` and polls idle chunks off `reclaimedChunks` until the queue holds at most `newMaxCount` (`:445-458`).

Paths that bypass the cap or overshoot it:
- **(a) Decrease does not free heap.** The chunks polled at `:455` are **not** removed from `chunkIdMap`, so they stay strongly reachable and are never returned (a leak until the RS exits).
- **(b) Re-increase does not refill the pool.** `chunkCount` is never decremented (on decrease at `:455`, nor when a pooled chunk is dropped at `:397`). After a decrease, a later increase back to the old value lets `getChunk()` create no new pool chunks (`created < maxCount` is false). The pool stays at the reduced size even though line 444 restored `maxCount`.
- **(c) Visibility.** `maxCount` is a non-volatile `int` (`:316`), written by the chore thread and read without synchronization by handler threads (`:369`). Visibility of line 444 is therefore not guaranteed immediately; in practice it is expected promptly.
- **(d) Cap is per pool.** It applies separately to the data pool (chunk size S) and the index pool (chunk size 0.1×S). The index pool is used only by CellChunkMap in-memory compaction, and the default `hbase.hregion.compacting.memstore.type` is NONE (`CompactingMemStore.java:55-57`).
- **(e) Tuner can skip tuning.** If heap occupancy is at or above `hbase.heap.occupancy.low_water_mark` (default 0.95), the tuner does not run at all (`HeapMemoryManager.java:289-316`).

Summary of the target line: line 444 can only **raise** the cap on pool-owned heap. The kept heap tracks `min(peak concurrent chunk demand, highest maxCount ever seen) × chunkSize`, and only goes down when chunks are dropped at putback.

**A4. Other consumers.** These use RS heap outside this constraint's control:
- Non-pool on-demand MSLAB chunks beyond the pool (`ChunkCreator.java:201-203`).
- Jumbo chunks (`:217-228`).
- Cells larger than `hbase.hregion.memstore.mslab.max.allocation` (256 KiB), which are not copied into MSLAB (`MemStoreLAB.java:57-58`).
- Memstore index/overhead objects (skip-list entries, Cell objects).
- The block cache (`hfile.block.cache.size`).
- RPC buffers and call queues, scanner results, WAL buffers.
- The index chunk pool (separately capped).

All memstore data is bounded by the global memstore limit and flush/blocking (`RegionServerAccounting.java:159-208`), not by this key.

**A5. Evidence beyond the source.**
- `RELEASENOTES.md` (HBASE-15513, <https://issues.apache.org/jira/browse/HBASE-15513>): the MSLAB chunk pool is on by default in 2.0.0.
- `CHANGES.md` entries, titles only; the JIRA pages were not read:
  - HBASE-16407 "Handle MemstoreChunkPool size when HeapMemoryManager tunes memory", <https://issues.apache.org/jira/browse/HBASE-16407>. This is the origin of `onHeapMemoryTune`.
  - HBASE-16440 "MemstoreChunkPool might cross its maxCount of chunks to pool", <https://issues.apache.org/jira/browse/HBASE-16440>.
  - HBASE-15513.
- Existing tests:
  - `hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/TestMemStoreChunkPool.java` (pool reuse; pool size ≤ maxCount under concurrent putback). None of its tests call `onHeapMemoryTune`.
  - `TestHeapMemoryManager.java` (`CustomHeapMemoryTuner` pattern, `:513-545`, `:857-878`). It uses no ChunkCreator.

## B. Verification solution

**B1. Claim under test.** On an on-heap RegionServer with MSLAB and the chunk pool enabled, a heap-tuner increase of the memstore fraction runs `ChunkCreator.java:444` and raises the data pool's `maxCount` to `(int)(newMemstoreSize × 0.9P / chunkSize)`. After a write load whose concurrent chunk demand exceeds both caps, followed by a full flush, the pool-kept on-heap chunk memory goes from `maxCount_old × chunkSize` to `maxCount_new × chunkSize`; with P halved, both values halve. Secondary claim, from the same trace: a later **decrease** in `maxCount` does not reduce kept chunk memory, and a re-increase does not grow the pool queue again. The claim is wrong if kept chunks after the post-tune load stay at `maxCount_old`, exceed `maxCount_new` by more than noise, or do not scale with P.

### B2. Unit tier

**B2a. Environment and build.**
- Linux, JDK 8, Maven ≥ 3.5.
- Copy the tree to local disk. Never build in the shared tree:
  ```
  export S4=/mydata/s4-chunkpool        # any local disk with >= 30 GB free
  mkdir -p $S4 && rsync -a ~/hbase-2.6.7/ $S4/hbase-src/
  cd $S4/hbase-src
  mvn -pl hbase-server -am install -DskipTests -Dhadoop.profile=3.0
  ```
- New test file `hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/TestChunkPoolTuneMaxCount.java`. It goes in this package because the `ChunkCreator` constructor, `getChunk()`, `putbackChunks`, `getMaxCount`, `getPoolSize`, `numberOfMappedChunks` and `getDataChunksPool` are package-private.
- JVM: the surefire default `-Xmx2200m -enableassertions` (`pom.xml:728,739`) is enough (peak ~100 MiB of chunks). Use JUnit 5 with `@Tag(SmallTests.TAG)` so the default surefire group (`pom.xml:718,1685`) includes it.

> **A1 (2026-12-10, stage-4 audit, before run 1) — B2a build and run.** No `mvn install` (the as-filed
> `-pl hbase-server -am install` would write the case build into the shared `~/.m2`, which already holds the node's
> 2.6.7 build). The probe is added to the per-case copy made by `copy-source.sh` (`/mydata/jingsong-s4-hbase/hbase.hregion.memstore.chunkpool.maxsize-onHeapMemoryTune-this.maxCount-run1/src`) and run with
> Maven online: `mvn -B -pl hbase-server test -Dtest=TestChunkPoolTuneMaxCount -Dhadoop.profile=3.0
> -DfailIfNoTests=false -Dsurefire.failIfNoSpecifiedTests=false -Dsurefire.firstPartForkCount=1
> -Dsurefire.secondPartForkCount=1 -Dcap.out=<readings file>` (harness `unit-run.sh`). The surefire JVM keeps the
> module default `${hbase-surefire.argLine}` (`-Xmx2200m -Xms1000m`, no GC flag: Parallel GC on JDK 8; the probe
> prints its JVM arguments); no `-DargLine`. Surefire counts (Tests run / Failures / Errors) are read, not Maven's
> exit code. Step 3 of B2e reads `Tests run: 1` (one test method runs all arms in order, A2).

**B2b. Knobs.**
- **P** (the constructor's `poolSizePercentage` = `hbase.hregion.memstore.chunkpool.maxsize`) ∈ {0.25, 0.5, 1.0}. Halving P should halve every cap. At 1.0, the cap after tune-up (512) exceeds demand (400), which shows the `min(demand, cap)` rule.
- **Tuned memstore size** fed to `onHeapMemoryTune`: 128 MiB (up ×2), then 32 MiB (down ×½), then 128 MiB again.
- **Fixed values:** chunk size 256 KiB; initial global memstore 64 MiB; index percentage 0 (so only a data pool exists, with share exactly P); initial count 0; offheap false; `heapMemoryManager` null (the observer is invoked directly).

**B2c. Workload.** Each "cycle" takes D = 400 data chunks with `creator.getChunk()` and keeps them all. It counts `isFromPool()`, records `numberOfMappedChunks()` at the peak, then returns them all with `creator.putbackChunks(ids)`, as a flushed MSLAB does.

The arithmetic:
- Initial `maxCount = (int)(64 MiB × P / 256 KiB) = 256P` → 64 / 128 / 256.
- After tune-up: 512P → 128 / 256 / 512.
- After tune-down: 128P → 32 / 64 / 128.

D = 400 exceeds every cap except the 512 at P=1.0, so the cap binds.

Sketch:
```java
package org.apache.hadoop.hbase.regionserver;
// imports: java.lang.management.*, java.util.*, org.junit.jupiter.api.*, testclassification.*
@Tag(RegionServerTests.TAG) @Tag(SmallTests.TAG)
public class TestChunkPoolTuneMaxCount {
  static final int CHUNK = 256 * 1024; static final long MIB = 1024L * 1024; static final int D = 400;
  static void tune(ChunkCreator cc, long memstore) {
    Object pool = cc.getDataChunksPool();   // inaccessible static type is fine as Object
    if (pool == null) return;               // P=0 control: no pool, nothing registered (as in the RS)
    ((HeapMemoryManager.HeapMemoryTuneObserver) pool).onHeapMemoryTune(memstore, 0L);
    // fallback if javac objects: HeapMemoryManager.HeapMemoryTuneObserver.class
    //   .getMethod("onHeapMemoryTune", long.class, long.class).invoke(pool, memstore, 0L)
  }
  static long heapAfterGc() throws Exception {
    for (int i = 0; i < 3; i++) { System.gc(); Thread.sleep(200); }
    return ManagementFactory.getMemoryMXBean().getHeapMemoryUsage().getUsed();
  }
  static void cycle(ChunkCreator cc, String tag, float p, long base) throws Exception {
    Set<Integer> ids = new HashSet<>(); int fromPool = 0;
    for (int i = 0; i < D; i++) { Chunk c = cc.getChunk(); ids.add(c.getId()); if (c.isFromPool()) fromPool++; }
    int peakMapped = cc.numberOfMappedChunks();
    cc.putbackChunks(ids);
    report(cc, tag, p, base, fromPool, peakMapped);
  }
  static void report(ChunkCreator cc, String tag, float p, long base, int fromPool, int peak) throws Exception {
    System.out.printf("CHUNKPOOL-READING P=%.2f phase=%s maxCount=%d poolSize=%d mapped=%d fromPool=%d peakMapped=%d heapDeltaMiB=%.1f%n",
      p, tag, cc.getMaxCount(), cc.getPoolSize(), cc.numberOfMappedChunks(), fromPool, peak,
      (heapAfterGc() - base) / (double) MIB);
  }
  void run(float p) throws Exception {
    ChunkCreator.chunkPoolDisabled = false;
    long base = heapAfterGc();
    ChunkCreator cc = new ChunkCreator(CHUNK, false, 64 * MIB, p, 0f, null, 0f);
    report(cc, "U0-init", p, base, 0, 0);
    cycle(cc, "U1-load", p, base);
    tune(cc, 128 * MIB); report(cc, "U2-tuneUp", p, base, 0, 0);     // line 444
    cycle(cc, "U3-load", p, base);
    tune(cc, 32 * MIB);  report(cc, "U4-tuneDown", p, base, 0, 0);
    tune(cc, 128 * MIB); report(cc, "U5a-tuneUpAgain", p, base, 0, 0); // line 444 again
    cycle(cc, "U5-load", p, base);
    cc.clearChunkIds();
  }
  @Test public void testP025() throws Exception { run(0.25f); }
  @Test public void testP050() throws Exception { run(0.5f); }
  @Test public void testP100() throws Exception { run(1.0f); }
  @Test public void testControlNoPool() throws Exception { run(0f); }  // control: no pool
}
```

**B2d. Observables and instruments.**
- `getMaxCount()`: the limit itself, which line 444 writes.
- `getPoolSize()`: `reclaimedChunks.size()`, the idle chunks the pool holds.
- `numberOfMappedChunks()`: `chunkIdMap.size()`, every chunk strongly held by ChunkCreator. When idle, this is the kept memory in chunks.
- `fromPool`: how many of the D chunks the pool supplied, i.e. reused plus newly created under `created < maxCount`.
- `heapDeltaMiB`: heap used after `System.gc()` minus the baseline. It is a coarse cross-check of `mapped × 0.25 MiB`.
- All readings are printed as `CHUNKPOOL-READING` lines, one per phase.
- Not directly observable: `chunkCount` (private). It is inferred from `fromPool` minus the reused count, or read by reflection on field `chunkCount` of the pool object if wanted.

**B2e. Procedure.**
1. Write the test file in `$S4/hbase-src` (B2c).
2. Run it:
   ```
   cd $S4/hbase-src
   mvn -pl hbase-server test -Dtest=TestChunkPoolTuneMaxCount -Dhadoop.profile=3.0
   ```
3. Check that surefire reports `Tests run: 4`. `failIfNoSpecifiedTests=false` (`pom.xml:1688`) would hide a filtered-out test.
4. Collect the readings:
   ```
   grep -h CHUNKPOOL-READING hbase-server/target/surefire-reports/*TestChunkPoolTuneMaxCount*-output.txt
   ```
   Use the console output if no such file exists.
5. Fill the table in B2f/B2g.

> **A2 (2026-12-10, stage-4 audit, before run 1) — B2c/B2d probe and instruments.** The sketch is implemented as the
> harness file `TestChunkPoolTuneMaxCount.java` (same package and tags, P = 0.0 / 0.25 / 0.5 / 1.0 (1.0 = default),
> chunk 256 KiB, global 64 MiB, index percent 0, initial 0, offheap false, no heap manager, D = 400, the sequence U0,
> U1, U2 (tune 128 MiB, line 444), U3, U4 (tune 32 MiB), U5a (tune 128 MiB, line 444 again), U5). Changes, none of
> which touches the claim:
> - **One test method, arms in order**, so a **discarded warm-up arm** `W` (P = 0.5, D = 40) runs first (lesson of
>   order 7). The P = 0 arm skips the observer call (no pool is registered, as in the RS).
> - **No probe-held chunk after a load.** The chunk list lives only inside `load()`, which takes the "loaded"
>   reading and returns the ids; `putbackChunks(ids)` runs after it returns. Each load gives two readings,
>   `Ux-loaded` (chunks held) and `Ux-flushed` (after putback); tune steps give one reading each.
> - **Real heap, TLAB-free** (orders 16, 26): `heapAfterGc()` (`MemoryMXBean` after `System.gc()`) is replaced by an
>   in-process live class histogram (`DiagnosticCommand` `gcRun`, `gcRunFinalization`, `gcRun`, `gcClassHistogram`,
>   the commands measure-lib `live-heap` runs; the library attaches from outside and cannot read at the probe's own
>   quiescent points). Read: live instances of exactly `org.apache.hadoop.hbase.regionserver.OnheapChunk` (`chunks`)
>   and the histogram `Total` (`totalDelta`), both as deltas to the arm baseline taken before the arm's creator is
>   built. Resolution: counts exact; Total exact to the byte for live objects.
> - **`created`** (`chunkCount`, the operand of `ChunkCreator.java:369`) is read by reflection on each reading.
> - **Every retained copy traced** (lesson of the last Hadoop batch): after `putbackChunks` a chunk is reachable only
>   from `reclaimedChunks` (idle pool chunks) and `chunkIdMap` (every pool chunk ever created and not dropped at
>   putback, **including the chunks the decrease polls out of the queue**, `ChunkCreator.java:452-457` vs 73, 267);
>   on-demand chunks and pool chunks that do not fit back are removed (`:397, 615`); `putbackChunks(Set)` keeps nothing
>   (`:594-622`). So live chunks = `mapped` at every reading (held chunks are mapped too). Bytes per chunk:
>   `byte[262144]` + 16 B header, `HeapByteBuffer`, `OnheapChunk` (40 B) with its `AtomicInteger`s, one `chunkIdMap`
>   node + `Integer`, one queue node: pre-freeze instcheck (D = 100) 262,399 B per retained chunk (255 B of objects).
> - **The B2f table is the output of `poolsim.unit_arm`** (harness `poolsim.py`, an exact model of `getChunk`,
>   `putbackChunks` and `onHeapMemoryTune` as traced in A3 of the case); every value of the filed table equals the
>   model's. The model also gives the readings the filed table leaves out (loaded `mapped`, `created` per stage).

**B2f. Predictions.** "mapped" is the value after putback. "fromPool" is for the load phases. The heap delta is approximately mapped × 0.25 MiB, ±10 MiB.

| Phase | P=0.25 | P=0.5 | P=1.0 | P=0 (control) |
|---|---|---|---|---|
| U0 maxCount / pool / mapped | 64 / 0 / 0 | 128 / 0 / 0 | 256 / 0 / 0 | 0 / 0 / 0 (no pool) |
| U1 fromPool / pool / mapped | 64 / 64 / 64 | 128 / 128 / 128 | 256 / 256 / 256 | 0 / 0 / 0 |
| U2 maxCount (line 444) / pool / mapped | **128** / 64 / 64 | **256** / 128 / 128 | **512** / 256 / 256 | 0 / 0 / 0 |
| U3 fromPool / pool / mapped | 128 / 128 / 128 (≈32 MiB) | 256 / 256 / 256 (≈64 MiB) | 400 / 400 / 400 (≈100 MiB, demand-bound) | 0 / 0 / 0 (≈0 MiB) |
| U4 maxCount / pool / mapped | 32 / 32 / **128** | 64 / 64 / **256** | 128 / 128 / **400** | 0 / 0 / 0 |
| U5a maxCount (line 444) | 128 | 256 | 512 | 0 |
| U5 fromPool / pool / mapped | 32 / 32 / 128 | 64 / 64 / 256 | 240 (128 reused + 112 new) / 240 / 512 | 0 / 0 / 0 |

- Main claim: U3 pool/mapped = min(D, 512P), i.e. twice U1 for P ≤ 0.5, and proportional to P.
- Secondary claim: in U4, mapped stays at the U3 value. In U5, the pool does not get back to U3's size for P ≤ 0.5.

> **A3 (2026-12-10, stage-4 audit, before run 1) — B2f frozen bands** (replace "approximately" and "±10 MiB";
> script `analyze_unit.py`, which takes every predicted value from `poolsim.unit_arm(P, D)`, both frozen with this
> file). At every one of the 10 readings of each arm P000 / P025 / P050 / P100 (CH = 262,144 B, MiB = 1,048,576 B):
> - **UA** (the knob reaches the check; line 444 writes it): `maxCount` == model (U0 = 256P; U2 and U5a = 512P; U4 =
>   128P; 0 at P = 0).
> - **UB** (the check's operand): `created` == model (U1 = 256P; U3 = min(D, 512P); U5 = 128 / 256 / 512).
> - **UC** (the disallow branch, loaded readings): `fromPool` == model and `held` == D, so D − fromPool chunks were
>   made on demand after `getChunk()` returned null.
> - **UD** (kept chunks): `mapped` == model and `poolSize` == model.
> - **UE** (real objects): live `OnheapChunk` delta in `[mapped, mapped + 1]` (+1: a stale interpreter slot).
> - **UF** (real heap): live Total delta in `[chunks·CH − 2 MiB, chunks·(CH + 1024 B) + 2 MiB]` (allowance: ≤ 1 KiB of
>   objects per chunk (255 B measured), plus probe/JUnit objects; the instcheck moved the Total by 2.9 KB at U0).
> Model values at D = 400 (U1 / U3 / U5 flushed `mapped`, U4 `mapped`, U5 `poolSize`): P = 0.25: 64 / 128 / 128, 128,
> 32; P = 0.5: 128 / 256 / 256, 256, 64; P = 1.0: 256 / 400 / 512, 400, 240; P = 0: 0 everywhere (as filed).

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| U2 maxCount = 2 × U0 and U3 pool = mapped = min(400, 2 × U1 cap), scaling with P | Claim confirmed at the operand level: line 444 raises the cap and the pool fills to it |
| U2 maxCount unchanged, or U3 pool = U1 pool | Claim wrong: line 444 not reached, or the raised cap not honored by `getChunk` |
| U3 pool > U2 maxCount | Cap overshoot (claim wrong; a putback race or accounting bug) |
| U3 pool equal for P=0.25 and P=0.5 | The key does not govern the cap (claim wrong) |
| U4 mapped drops to the new maxCount and heapDelta drops by the same | Secondary claim wrong: the decrease frees memory |
| U4 mapped unchanged while pool drops | Secondary claim confirmed: trimmed chunks are leaked in `chunkIdMap` |
| U5 pool returns to the U3 value for P ≤ 0.5 | Secondary claim wrong: `chunkCount` is effectively reset |
| heapDelta inconsistent with mapped × 0.25 MiB (beyond ±10 MiB) | The instrument is unreliable; trust the counters, not the heap delta |
| P=0 control shows a nonzero pool | Harness error (stale `chunkPoolDisabled` or wrong constructor arguments) |

> **A4 (2026-12-10, stage-4 audit, before run 1) — B2g verdict mapping** (`analyze_unit.py`, first match wins):
> (1) any arm/stage missing, malformed or NA → **Not confirmed**; (2) P = 0 shows a pool (row 9) → **Not confirmed**
> (harness error); (3) main claim wrong (rows 2–4): for P > 0 U2 `maxCount` ≤ U0 `maxCount`; or U3 `created` > U2
> `maxCount` or U3 `poolSize` > `maxCount`; or, where the model predicts a difference, U3 flushed `poolSize` == U1's
> (P = 0.25, 0.5) or equal for P = 0.25 and 0.5 → **Refuted**; (4) secondary clause wrong (rows 5, 7): U4 `mapped` <
> U3 flushed `mapped` − 1, or, where the model predicts a smaller value, U5 flushed `poolSize` ≥ U3's → **Refuted
> (secondary clause)**, the main claim and the effect `caps` still standing; (5) UF fails (row 8) → **Not confirmed**;
> (6) any other band fails → **Not confirmed**; (7) all bands pass → **Confirmed — caps** (rows 1 and 6, control row 9).

**B2h. Controls.**
- P=0 (no pool): every chunk is on-demand and released, so mapped and heap delta are ≈0. This shows the measurement responds to the pool and not to the harness.
- The P=1.0 column, where demand (400) is below the raised cap (512), separates "cap binds" from "demand binds".
- A fresh `ChunkCreator` per run isolates runs from the RS singleton. `ChunkCreator.chunkPoolDisabled` is forced false.
- The heap baseline is taken before the creator is built.

### B3. Cluster tier

**B3a. Environment and build.**
- One Linux host with ≥ 8 GB RAM and ≥ 30 GB free local disk under `$S4`.
- JDK 8 or 11. Build from the local copy:
  ```
  cd $S4/hbase-src
  mvn clean install -DskipTests -Dhadoop.profile=3.0
  mvn package assembly:single -DskipTests -Dhadoop.profile=3.0
  tar xzf hbase-assembly/target/hbase-2.6.7-bin.tar.gz -C $S4
  export HBASE_HOME=$S4/hbase-2.6.7 && export HBASE_CONF_DIR=$S4/conf
  cp -r $HBASE_HOME/conf $S4/conf
  ```
- Mode: pseudo-distributed on the local filesystem. HBase manages ZooKeeper, with one HQuorumPeer, one HMaster and one HRegionServer, each a separate JVM.

`$S4/conf/hbase-env.sh` (append):
```
export HBASE_HEAPSIZE=2g
export HBASE_OPTS="$HBASE_OPTS -XX:+UseG1GC"      # G1 so MemoryMXBean max == -Xmx (keeps arithmetic exact)
export HBASE_MANAGES_ZK=true
export HBASE_LOG_DIR=$S4/logs
export HBASE_PID_DIR=$S4/pids
export HBASE_CLASSPATH=$S4/tuner/filetuner.jar
```

`$S4/conf/hbase-site.xml`, replacing the shipped standalone properties:

| Key | Value | Why |
|---|---|---|
| `hbase.cluster.distributed` | `true` | separate RS JVM to measure |
| `hbase.rootdir` | `file://$S4/rootdir` (expand) | local disk |
| `hbase.wal.dir` | `file://$S4/waldir` | local disk |
| `hbase.tmp.dir` | `$S4/tmp` | local disk |
| `hbase.zookeeper.property.dataDir` | `$S4/zk` | local disk |
| `hbase.unsafe.stream.capability.enforce` | `false` | local FS |
| `hbase.hregion.memstore.chunkpool.maxsize` | **P** (knob) | the constraint |
| `hbase.regionserver.global.memstore.size` | `0.25` | initial memstore fraction |
| `hbase.regionserver.global.memstore.size.min.range` | `0.25` | tuner range |
| `hbase.regionserver.global.memstore.size.max.range` | `0.45` | tuner range (0.45 + 0.20 + 0.20 free ≤ 1) |
| `hfile.block.cache.size` | `0.4` | initial block cache |
| `hfile.block.cache.size.min.range` | `0.2` | tuner range |
| `hfile.block.cache.size.max.range` | `0.4` | tuner range |
| `hbase.regionserver.heapmemory.tuner.period` | `5000` | tune every 5 s |
| `hbase.regionserver.heapmemory.tuner.class` | `verif.FileHeapMemoryTuner` | deterministic tuner (below) |
| `verif.tuner.file` | `$S4/tuner-target` | tuner input |
| `hbase.hregion.memstore.flush.size` | `268435456` | per-region flush (256 MiB) above per-region share, so global pressure drives flushes |

Leave MSLAB, chunk size (2 MiB), index percentage (0.1) and initial size (0) at their defaults.

Deterministic tuner, `$S4/tuner/verif/FileHeapMemoryTuner.java`. It uses the documented pluggable key, so the RS code is not changed:
```java
package verif;
import java.nio.file.*;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.regionserver.HeapMemoryTuner;
import org.apache.hadoop.hbase.regionserver.HeapMemoryManager.TunerContext;
import org.apache.hadoop.hbase.regionserver.HeapMemoryManager.TunerResult;
public class FileHeapMemoryTuner implements HeapMemoryTuner {
  private Configuration conf;
  public Configuration getConf() { return conf; }
  public void setConf(Configuration c) { conf = c; }
  public TunerResult tune(TunerContext ctx) {
    try {
      String[] v = new String(Files.readAllBytes(Paths.get(conf.get("verif.tuner.file")))).trim().split("\\s+");
      TunerResult r = new TunerResult(true);
      r.setMemStoreSize(Float.parseFloat(v[0])); r.setBlockCacheSize(Float.parseFloat(v[1]));
      return r;
    } catch (Exception e) { return new TunerResult(false); }   // file absent -> no tuning
  }
}
```
Build it:
```
cd $S4/tuner && javac -cp "$($HBASE_HOME/bin/hbase classpath)" verif/FileHeapMemoryTuner.java && jar cf filetuner.jar verif/*.class
```

Fallback without the jar: use the default tuner with `hbase.regionserver.heapmemory.autotuner.ignored.periods=0`. A write-only load then gives no evictions and gets onheap-lower-mark flushes, so the tuner raises memstore by 0.04 per period up to 0.45 (`DefaultHeapMemoryTuner.java:236-275`). This is less deterministic and the intermediate maxCount values must be read from the log.

> **A5 (2026-12-10, stage-4 audit, before run 1) — B3a environment.** As filed the tier builds HBase from source
> with `mvn clean install` (shared `~/.m2`) and `assembly:single`; uses `$S4/conf/hbase-env.sh` with G1 and 2 GiB;
> and default ports. Replaced (environment.md §4, nothing about the claim changes):
> - The node's built distribution is copied into the run folder (`/mydata/jingsong-s4-hbase/hbase.hregion.memstore.chunkpool.maxsize-onHeapMemoryTune-this.maxCount-run1/hbase`); one arm folder per P under
>   `cluster/<phase>/<arm>/` holds conf, logs, pids, root, wal, tmp, zk. The site file is written by `cluster-run.sh`
>   with every key of the filed table (paths into the arm folder) plus ports 21891 / 16100 / 16110 / 16120 / 16130,
>   `hbase.hregion.memstore.chunkpool.initialsize=0.0`, `hbase.hregion.memstore.mslab.enabled=true`,
>   `hbase.hregion.compacting.memstore.type=NONE`, `hbase.hregion.memstore.flush.size=4294967296` (instead of 256 MiB:
>   no per-region flush inside a round of A6), `hbase.regionserver.maxlogs=256` and
>   `hbase.hstore.compactionThreshold=100` (no minor compaction during the readings; order 65 lesson).
> - Daemons start and stop with `hbase-daemon.sh` (ssh to localhost fails on the nodes); stop = `hbase master stop
>   --shutDownCluster`, then `hbase-daemon.sh stop zookeeper`, waiting for each JVM pid to exit.
> - **RS heap 4 GiB, Parallel GC**: `HBASE_OPTS=-XX:+UseParallelGC` (setting `HBASE_OPTS` stops `bin/hbase` adding CMS),
>   `HBASE_REGIONSERVER_OPTS=-Xms4g -Xmx4g` + GC log; master, ZooKeeper and the PE client `HBASE_HEAPSIZE=1g`. The
>   filed G1 / 2 GiB is replaced because the RS heap max fixes every cap, and Parallel GC with -Xms = -Xmx gives a
>   constant max of 4,116,185,088 B (order 65, same nodes) from which A6 predicts the caps exactly; 4 GiB leaves room
>   for the A6 workload under the start memstore limit. `HeapMemoryManager` uses the same max
>   (`HeapMemoryManager.java:94-96, 400`).
> - The tuner `verif/FileHeapMemoryTuner.java` (harness `tuner/`) is compiled by `cluster-run.sh` against
>   `hbase --internal-classpath classpath` (the server classes; the default `hbase classpath` is the shaded client
>   one) and put on `HBASE_CLASSPATH`. Change to the filed sketch: it returns "no tuning" when the file's values equal
>   the current fractions, so each target is applied once (one `onHeapMemoryTune` call per change instead of one every
>   5 s), and it logs `VERIF-TUNER target …`.
> - `log4j2.properties` of the arm sets `org.apache.hadoop.hbase.regionserver.ChunkCreator` to TRACE at start (the
>   filed online DEBUG step is dropped): DEBUG gives the 300-s stats line, TRACE gives one `The chunk pool is full.
>   Reached maxCount= N. Creating chunk onheap.` line per on-demand chunk (`ChunkCreator.java:192-197`), the direct
>   record of the disallow branch.

**B3b. Knobs.**
- **P** = `hbase.hregion.memstore.chunkpool.maxsize` ∈ {0.5, 0.25}; control 0. Changing it needs an RS restart. Clear `$S4/rootdir`, `$S4/waldir` and `$S4/zk` between P values so each run starts clean.
- **Tuner target**, written into `$S4/tuner-target`. It takes effect online within one tuner period:
  - absent: no tuning;
  - `0.45 0.20`: tune up, running line 444;
  - `0.25 0.40`: tune down.

The arithmetic for a 2 GiB heap (G1, so max heap = 2147483648 B; the authoritative values are the RS log lines):

| | data-pool cap formula | P=0.5 | P=0.25 |
|---|---|---|---|
| start (memstore 0.25 = 512 MiB) | 536870912 × 0.9P / 2097152 | **115** (230 MiB) | **57** (114 MiB) |
| after tune-up (memstore 0.45 ≈ 921.6 MiB) | 966367641 × 0.9P / 2097152 | **207** (414 MiB) | **103** (206 MiB) |
| after tune-down (0.25) | as start | 115 | 57 |

The index pool (unused here) logs its own values, e.g. 128 → 230 at P=0.5.

**B3c. Workload.** PerformanceEvaluation, write-only, no WAL (to save disk), 16 pre-split regions, 4 client threads, 1000-byte values:
```
W1:  $HBASE_HOME/bin/hbase pe --nomapred --presplit=16 --valueSize=1000 --rows=400000 \
       --writeToWAL=false --table=cpool sequentialWrite 4
```
- Volume: 1.6 M cells × ~1.05 KB ≈ 1.7 GB per run. That is above the post-tune global limit (≈ 921 MiB), so memstores reach the low/high water marks repeatedly.
- Expected peak concurrent chunk demand at the start config: 0.95 × 512 MiB ≈ 486 MiB of memstore heap, about 90% of which is cell data. That is ≈ 210–240 chunks, plus snapshot chunks during flushes, which exceeds 115 and 57.
- After tune-up: ≈ 0.95 × 921 MiB → ≈ 380–440 chunks, which exceeds 207 and 103.
- Each run takes about 2–6 minutes.
- After each run, flush everything so that every MSLAB is closed and only pool chunks remain:
  ```
  echo "flush 'cpool'
  flush 'hbase:meta'" | $HBASE_HOME/bin/hbase shell -n
  ```

**B3d. Observables and instruments.**
- **Live chunk count (primary):** `jcmd $RS GC.class_histogram | grep 'org.apache.hadoop.hbase.regionserver.OnheapChunk$'`, the `#instances` column. The histogram forces a full GC (live objects only). After a full flush with no writes, this equals the chunks strongly held in `chunkIdMap` (pool-kept plus any leaked). Index chunks would also be `OnheapChunk`, but none are used (memstore type NONE).
- **Heap used after GC:** `jcmd $RS GC.heap_info`, run right after the histogram. Expected ≈ baseline + chunks × 2 MiB.
- **Limit values:** the RS log `$S4/logs/hbase-*-regionserver-*.log`, grepped for:
  - `Allocating data MemStoreChunkPool` (start cap, `ChunkCreator.java:488`);
  - `data max count for chunks increased from` (line 442/444);
  - `decreased from`;
  - `Setting block cache heap size to … and memstore heap size to` (`HeapMemoryManager.java:401`).
- **Memstore empty check:** `curl -s 'http://localhost:16030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=Server' | grep -i memstore`. memStoreSize should be ≈ 0 after the flush.
- **Pool internals (optional):** set DEBUG on `org.apache.hadoop.hbase.regionserver.ChunkCreator` online with `curl 'http://localhost:16030/logLevel?log=org.apache.hadoop.hbase.regionserver.ChunkCreator&level=DEBUG'`. Every 300 s (`ChunkCreator.java:325`) the RS logs `data stats (chunk size=2097152): current pool size=…, created chunk count=…, reused chunk count=…` (`:417-421`). This gives `reclaimedChunks.size()` and `chunkCount` directly; wait ≥ 5 min per phase to see a line.
- **RS pid:** `RS=$(jps | awk '/HRegionServer/{print $1}')`.
- Not directly observable without DEBUG: the split between pooled and leaked chunks. The histogram counts both.

**B3e. Procedure** (for each P in 0.5, 0.25, then control 0):
1. Set P in `hbase-site.xml`, `rm -f $S4/tuner-target`, and clean data dirs: `rm -rf $S4/rootdir $S4/waldir $S4/zk $S4/tmp`.
2. Check the ports are free: `ss -ltn | grep -E ':(2181|16000|16010|16020|16030)\b'` should print nothing.
3. Start the daemons:
   ```
   $HBASE_HOME/bin/hbase-daemon.sh --config $S4/conf start zookeeper
   $HBASE_HOME/bin/hbase-daemon.sh --config $S4/conf start master
   $HBASE_HOME/bin/hbase-daemon.sh --config $S4/conf start regionserver
   ```
   Wait until `echo status | hbase shell -n` shows 1 live server.
4. Record the start cap: `grep 'Allocating data MemStoreChunkPool' $S4/logs/*regionserver*.log`, plus `Starting, tuneOn=true` from HeapMemoryManager.
5. **R0 (baseline):** histogram + heap_info.
6. **A:** run W1, flush, confirm memstore ≈ 0, then histogram + heap_info → R_A.
7. **B (tune-up, line 444):** `echo "0.45 0.20" > $S4/tuner-target`. Wait for the log line `data max count for chunks increased from X to Y` (≤ 10 s), then histogram + heap_info → R_B.
8. **C:** run W1, flush, histogram + heap_info → R_C.
9. **D (tune-down):** `echo "0.25 0.40" > $S4/tuner-target`. Wait for `decreased from`, then histogram + heap_info → R_D.
10. **E (re-increase):** `echo "0.45 0.20" > $S4/tuner-target`. Wait for `increased from`, run W1, flush, histogram + heap_info → R_E. Optionally wait 5 min for a DEBUG stats line.
11. Stop everything:
    ```
    hbase-daemon.sh --config $S4/conf stop regionserver
    hbase-daemon.sh --config $S4/conf stop master
    hbase-daemon.sh --config $S4/conf stop zookeeper
    ```
    `jps` must show no HRegionServer, HMaster or HQuorumPeer.

> **A6 (2026-12-10, stage-4 audit, before run 1) — B3b/B3c/B3e knobs, workload and procedure.**
> - **Knob values** P = 0.0 (control, no pool), 0.1, 0.25, 0.5, 1.0 (the default, `MemStoreLAB.java:64`): the filed
>   set {0.5, 0.25, 0} lacks the default and has two binding values only. One boot per P from empty data dirs, in
>   that order (a new arm folder per P replaces the `rm -rf`).
> - **Caps** (harness `caps.py`, Java float semantics of `ChunkCreator.java:95-97, 436, 482`,
>   `MemorySizeUtil.java:259-267`, `HeapMemoryManager.java:400`) from the RS heap max 4,116,185,088 B: memstore
>   0.25 → 1,029,046,272 B, 0.45 → 1,852,283,264 B; data-pool **N0 / N1 = 44 / 79, 110 / 198, 220 / 397, 441 / 794**
>   for P = 0.1, 0.25, 0.5, 1.0 (the filed 115/207 and 57/103 were for a 2 GiB G1 heap).
> - **Workload** (replaces the filed W1): one PE writer into one region, so the chunk count is exact:
>   `hbase pe --nomapred --rows=500000 --valueSize=1000 --autoFlush=false
>   --splitPolicy=org.apache.hadoop.hbase.regionserver.DisabledRegionSplitPolicy sequentialWrite 1` (with WAL).
>   The filed W1 (1.6 M cells, 16 regions, 4 threads, ~1.7 GB) is larger than the start memstore limit, so flushes
>   would fire inside the round and the peak chunk demand would not be defined; this one stays below it:
>   500,000 × 1052 B = 526,000,000 B of cells (heap ≈ 0.58 GB < 0.95 × 1.03 GB) and **U = ceil(500000/1993) = 251**
>   chunks per round, above N1 at P = 0.1 and 0.25, between N0 and N1 at P = 0.5 (so the raised cap is
>   demand-bound there, the filed P = 1.0 unit column's case), below N0 at P = 1.0 (non-binding default).
> - **Procedure per boot** (`cluster-run.sh`, every step logged, `MARK <name> <epoch> <RS-log lines>` in `marks.txt`):
>   start; record the pool lines and `Starting, tuneOn=true`; RS heap max (measure-lib `jmx`); **discarded warm-up**
>   (PE 20,000 rows, same options, creates `TestTable`, then `flush 'TestTable'`); measure-lib `direct` once (JMX
>   attach warm-up); reading **B**; round **A** (PE 500,000 rows → reading **LA** → flush, wait for one more `Finished
>   flush of` line → 3 s → **FA**); **tune up** (`echo "0.45 0.20"` into the arm's `tuner-target`, wait for one more
>   `and memstore heap size to` RS line, ≤ 60 s, +1 s) → **T1**; round **C** (→ LC, FC); **tune down** (`"0.25 0.40"`)
>   → **T2**; **tune up again** (`"0.45 0.20"`) → **T3**; round **E** (→ LE, FE); stop; leftovers check. The filed
>   optional 5-min DEBUG wait is dropped (stats lines are recorded only).

> **A7 (2026-12-10, stage-4 audit, before run 1) — B3d instruments and the retained-copy count.**
> - **R_x** = live `OnheapChunk` instances in reading x, **T_x** = live Total bytes: measure-lib `live-heap <RS pid>
>   --classes org.apache.hadoop.hbase.regionserver.OnheapChunk` (GC + finalization + `GC.class_histogram`, TLAB-free;
>   counts exact). Replaces `GC.heap_info` (not TLAB-free) and the JMX memstore read (10-s cache; the `Finished flush`
>   line gives the exact flushed `dataSize` instead).
> - **Limits** from the RS log: `Allocating data MemStoreChunkPool … max count N`, `data max count for chunks
>   increased/decreased from X to Y` (line 442/444, 449), `… and memstore heap size to G` (`HeapMemoryManager.java:401`).
> - **Retained copies, traced:** a chunk stays reachable only through (a) `chunkIdMap` (every pool chunk ever created
>   and not dropped at putback, idle, in use or polled out by a decrease) and (b) the current chunk of a still-active
>   segment (system regions `hbase:meta`/`hbase:namespace`, ≤ 4 stores, and TestTable's new active segment). The WAL
>   holds the RPC cells, not MSLAB copies; flushing caches no block; PE opens no scanner (order 65 trace).
>   **S = 3** chunks of system stores taken from the pool at start (order 65: R_B = 3 at P = 0 and 14 = 3 + 11 at
>   P > 0), **W = 11** warm-up chunks (`ceil(20000/1993)`).
> - **Predicted readings** = `poolsim.cluster_arm(P, N0, N1, U)` (harness `poolsim.py`, the same exact model as A2,
>   with S and W). R at B / FA / T1 / FC / T2 / T3 / FE: P = 0: 3 everywhere; P = 0.1: 14 / 44 / 44 / 79 / 79 / 79 / 79;
>   P = 0.25: 14 / 110 / 110 / 198 / 198 / 198 / 198; P = 0.5: 14 / 220 / 220 / 254 / 254 / 254 / **285**; P = 1.0:
>   14 / 254 / 254 / 254 / 254 / 254 / 254. Loaded LA / LC / LE: 254 / 254 / 254 except LE = 286 (P = 0.1), 339
>   (P = 0.25), 285 (P = 0.5): the leaked chunks stay live beside the round's chunks. On-demand chunks (TRACE lines)
>   per round A / C / E: 210 / 175 / 207 (P = 0.1), 144 / 56 / 141 (0.25), 34 / 0 / 0 (0.5), 0 / 0 / 0 (1.0).
>   Two consequences of the traced code that the filed table did not show: at P = 0.5, R_FE = 285 > R_FC = 254, because
>   the re-raised cap lets `getChunk` create 31 new pool chunks while the 31 polled ones stay leaked; and the "no
>   regrowth" of the pool queue (filed E row) shows in round E as more on-demand chunks than round C (207 vs 175,
>   141 vs 56), since `R_FE` itself equals `R_FC` at binding P (pool + leaked = created).
> - **Allowance A = 6 chunks** for every count (≤ 4 system stores moving a chunk between pool and active segment at a
>   system flush, + 1 TestTable active segment, + 1 for U's rounding). **CH = 2,097,352 B** per kept chunk.

**B3f. Predictions.** OnheapChunk live instances after flush; tolerance ±5 chunks (meta and region current chunks). Heap delta vs R0 ≈ chunks × 2 MiB ± 10%.

| Phase | P=0.5 | P=0.25 | P=0 (control) |
|---|---|---|---|
| start log cap | 115 | 57 | "poolSizePercentage is less than 0. So not using pool" |
| R0 | ≈0 | ≈0 | ≈0 |
| R_A (after load) | **115** (≈230 MiB) | **57** (≈114 MiB) | ≈0 |
| B log | increased 115→207 | increased 57→103 | no max-count line |
| R_B (right after tune) | 115 (unchanged) | 57 | ≈0 |
| R_C (after load) | **207** (≈414 MiB) | **103** (≈206 MiB) | ≈0 |
| D log / R_D | decreased 207→115 / **207** (no drop) | 103→57 / **103** | ≈0 |
| E log / R_E | increased 115→207 / **207**; DEBUG pool size 115, created 207 | 57→103 / **103**; pool 57, created 103 | ≈0 |

- Main claim: R_C / R_A ≈ 207/115 ≈ 1.8, and the P=0.25 values are about half of the P=0.5 values.
- The memstore global limit and blocking behavior follow the tuner in all columns. That is not part of the claim.

> **A8 (2026-12-10, stage-4 audit, before run 1) — B3f frozen bands** (replace the "≈" table and "±5 chunks", "±10%";
> script `analyze_cluster.py` with `caps.py` and `poolsim.py`, frozen with this file):
> - **C0** (knob and line 444): P > 0: start N within ±1 of N0; in the up1 / down / up2 tune windows exactly one
>   `data max count for chunks increased from N0 to N1` / `decreased from N1 to N0` / `increased from N0 to N1` line
>   (±1); P = 0: the `data poolSizePercentage is less than 0` line and no `data max count` line. Every P: exactly one
>   `and memstore heap size to G` line per tune window, G = 1,852,283,264 / 1,029,046,272 / 1,852,283,264 (±256 B).
> - **C1** (validity): exactly 4 `Finished flush` lines of TestTable per boot (warm-up, A, C, E), each round's
>   `dataSize` = 526,000,000 B ± 0.5 % (no flush inside a round).
> - **C2** (positive control, usage passes every cap): R_LA, R_LC, R_LE within model ± A.
> - **C3** (the cap and its tuning): R_B, R_FA, R_T1, R_FC, R_T2, R_T3, R_FE within model ± A.
> - **C4** (disallow branch): pool-full TRACE lines in round windows A (heap-B..flush-A), C (heap-T1..flush-C), E
>   (heap-T3..flush-E) within [max(0, model − A), model + A], each naming the round's maxCount (N0, N1, N1) ±1;
>   P = 0: none.
> - **C5** (real heap) at FA, T1, FC, T2, T3, FE: `(T_x − T_B) − (R_x − R_B)·CH` in [−16 MiB, +48 MiB] (block-cache
>   index/bloom blocks of up to 4 new HFiles, WAL and RPC objects, metrics; order 65 residuals ≤ 2.1 MiB).
> - **Recorded only:** stats lines, `VERIF-TUNER` lines, the index pool lines, loaded-point heap, heap-occupancy
>   alarm lines, flush heapSize, PE throughput.

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| R_A ≈ start cap, R_C ≈ raised cap, both scale with P | Claim confirmed: the cap governs kept heap and line 444 raises it |
| No "increased from" line after step 7 | Tuner did not run (tuneOn=false, heap-occupancy alarm, or jar not loaded). Not a reading; fix and repeat |
| R_C ≈ R_A despite the log line | Claim wrong: the raised maxCount is not honored (or demand did not exceed the old cap; check DEBUG "created chunk count") |
| R_C > raised cap + 5 | Overshoot: kept chunks not bounded by maxCount (claim wrong) |
| R_A same for P=0.5 and P=0.25 | Key does not govern the pool (claim wrong) |
| R_A well below the cap for both P | Demand did not reach the cap; enlarge W1 / heap share. Not confirmed |
| R_D drops to ≈115 (P=0.5) | Secondary claim wrong: tune-down frees chunks |
| R_D ≈ 207 and R_E ≈ 207 with DEBUG pool size 115 | Secondary claim confirmed (leak + no regrowth) |
| P=0 control shows hundreds of live chunks after flush | Instrument counts non-pool chunks still referenced. Re-check the flush, scanners and meta |

> **A9 (2026-12-10, stage-4 audit, before run 1) — B3g verdict mapping** (`analyze_cluster.py`, first match wins):
> (1) any missing or unreadable reading (heap JSON, pool line, heap max, marks) → **Not confirmed**; (2) a tune window
> without its `memstore heap size to` line (row 2: tuner did not run, e.g. heap-occupancy alarm, case A3 (e)) →
> **Not confirmed** (runbook); (3) main claim wrong → **Refuted**: P > 0 with the tune applied but no `increased` line
> (line 444 not reached); where the model's R_FC − R_FA > 2A (P = 0.1, 0.25, 0.5), R_FC ≤ R_FA + A (row 3); R_FA > N0 +
> A, R_FC > N1 + A or R_FE > N1 + A (row 4); R_FA of P = 0.1, 0.25, 0.5 within A of each other (row 5);
> (4) secondary clause wrong → **Refuted (secondary clause)**, main claim and effect `caps` standing: where the model's
> leaked count at T2 > 2A, R_T2 < R_FC − A (row 7); where the model's E on-demand count exceeds C's by > 2A
> (P = 0.1, 0.25) and the TRACE lines pass C4 in rounds A and C, E's pool-full lines < model − A (the queue regrew: filed row 8's "DEBUG pool size", read on the
> TRACE lines); (5) C1 or C2 fails → **Not confirmed** (row 6: invalid run / limit not reached); (6) C5 fails →
> **Not confirmed**; (7) any other band fails → **Not confirmed**; (8) all bands pass at all five P → **Confirmed —
> caps** (rows 1 and 8, control row 9; P = 1.0 is the non-binding default, P = 0.5 the demand-bound raise).

**B3h. Controls.**
- P=0, with otherwise identical config and workload, is the positive control for the instrument. Writes allocate the same number of chunks, but none are kept after the flush, so any kept heap in the P runs is attributable to the pool.
- R_B (after tune, before load) shows that line 444 itself allocates nothing.
- Each flush is followed by a check of memStoreSize ≈ 0, which rules out live memstore data.
- Writes go without WAL, there are no reads, and the block cache holds nothing written (cache-on-write is off by default). This keeps block-cache heap out of the heap delta, and the OnheapChunk count is independent of it.
- G1 keeps `maxHeapSize` equal to `-Xmx`, so the arithmetic holds. In any case the log lines give the exact caps used.

**B4. Risks and cleanup.**
- **Unit tier:** ~100 MiB of heap inside the surefire fork; build output only under `$S4/hbase-src`.
- **Cluster tier disk:** about 1.7 GB of HFiles per W1 run, three runs per P value, plus compactions: ≤ 15 GB per P under `$S4`. Check with `df -h $S4` and remove `$S4/rootdir` between P values.
- **Cluster tier memory:** three JVMs with 2 GiB heap each (ZK, Master, RS) plus the PE client; ≈ 7 GB worst case. Lower the ZK and Master heap with `HBASE_ZOOKEEPER_OPTS`/`HBASE_MASTER_OPTS="-Xmx512m"` on a smaller host.
- **Ports:** 2181, 16000, 16010, 16020, 16030; check they are free first.
- **Shared storage:** nothing goes to shared storage. Every directory (rootdir, WAL, tmp, ZK, logs, pids) is under `$S4`.
- **Cleanup:**
  - Stop the RS, Master and ZK with `hbase-daemon.sh … stop`.
  - Run `jps` to confirm no HBase JVM is left; `kill <pid>` any leftover.
  - `rm -rf $S4/rootdir $S4/waldir $S4/zk $S4/tmp` when done.
  - Remove `$S4` entirely if it is no longer needed.

## C. Sources read

- `~/writeup-hbase/playbook-autonomous.md`
- `~/writeup-hbase/_TEMPLATE-autonomous.md`
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/ChunkCreator.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MemStoreLAB.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MemStoreLABImpl.java (selected lines)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/Chunk.java (selected lines)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/OnheapChunk.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegionServer.java (1790-1835, 2345-2365)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HeapMemoryManager.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HeapMemoryTuner.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/DefaultHeapMemoryTuner.java (selected lines)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RegionServerAccounting.java (150-215)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MemStoreFlusher.java (selected lines)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/CompactingMemStore.java (55-57)
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/util/MemorySizeUtil.java (selected lines)
- hbase-common/src/main/java/org/apache/hadoop/hbase/HConstants.java (1095, 1559-1562)
- hbase-common/src/main/resources/hbase-default.xml (mslab entries; global memstore entry)
- hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/TestMemStoreChunkPool.java (selected lines)
- hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/TestHeapMemoryManager.java (selected lines)
- hbase-mapreduce/src/test/java/org/apache/hadoop/hbase/PerformanceEvaluation.java (option parsing)
- hbase-annotations/src/test/java/org/apache/hadoop/hbase/testclassification/SmallTests.java
- bin/hbase (pe command), conf/hbase-env.sh, conf/hbase-site.xml, pom.xml (surefire settings)
- CHANGES.md, RELEASENOTES.md (grep for chunk pool)
- https://issues.apache.org/jira/browse/HBASE-15513, HBASE-16407, HBASE-16440 (cited from CHANGES.md/RELEASENOTES.md; pages not fetched)

## D. Stage-4 feedback

**2026-12-10, stage 4 run 1 (autonomous worker, node `pc99`).** Results:
[`../../../stage4-runtime-verification/jingsong/results/hbase.hregion.memstore.chunkpool.maxsize-onHeapMemoryTune-this.maxCount--autonomous.md`](../../../stage4-runtime-verification/jingsong/results/hbase.hregion.memstore.chunkpool.maxsize-onHeapMemoryTune-this.maxCount--autonomous.md).
Audit amendments A1–A9 (2026-12-10, before any reading; frozen sha256
`74700ae69574fbd60106f1270bbfee61b26d05cb79ed52ad61a316c4c87b974a`).
- **Unit (B2): Confirmed — caps** (B2g rows 1 and 6, control row 9). Line 444 raised maxCount 64/128/256 → 128/256/512
  and the next load left 128/256/400 pool chunks (from 64/128/256) for P = 0.25/0.5/1.0; P = 0 kept none; every
  reading equal to the filed B2f table.
- **Cluster (B3): Confirmed — caps** (B3g rows 1 and 8, control row 9), with A5–A9's design (4 GiB Parallel GC RS,
  P = 0/0.1/0.25/0.5/1.0, one 500,000-row single-region round per phase). Kept chunks after a flush 44 → 79,
  110 → 198, 220 → 254 (demand-bound), 254 → 254 (default, non-binding), 3 → 3 (no pool) across the tuner raise; the
  decrease freed nothing; the re-raise did not refill the queue.
- **Effect:** caps. **Outcome class:** true positive.
- **Feedback for stage 3 (not applied):** the filed B3f "R_E ≈ 207" misses that a re-raised cap above `chunkCount`
  lets `getChunk` create new pool chunks while the polled ones stay leaked, so kept heap rises above the earlier peak
  (observed at P = 0.5: 254 → 285 chunks). The filed cluster workload W1 (≈1.7 GB) exceeds the start memstore limit,
  and its caps assumed a 2 GiB G1 heap; both replaced by A6.

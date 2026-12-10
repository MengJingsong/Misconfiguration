# hbase.hregion.memstore.chunkpool.maxsize — verification solution  <!-- file: cases/hbase.hregion.memstore.chunkpool.maxsize-getChunk-maxCount--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | [`ChunkCreator.java:369`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/ChunkCreator.java#L369) — `if (created < this.maxCount)` in `ChunkCreator.MemStoreChunkPool#getChunk()` (the inner pool class's `getChunk`, lines 360-380) |
| Pinned source | `rel/2.6.7` |
| Session / date | autonomous agent, 2026-12-07 |
| Estimate | `positive` — the check caps how many MSLAB chunks the pool ever creates (`chunkCount <= maxCount`, `maxCount = floor(globalMemStoreSize x maxsize x (1 - indexchunksize.percent) / chunkSize)`), so the memory the pool owns and retains between uses stays at or below `maxCount x chunkSize`. It does **not** cap total MSLAB memory: when the pool is exhausted, chunks are still allocated on the heap on demand (`ChunkCreator.java:201-203`). |
| Ground | — |

Parts of the file name: constraint `hbase.hregion.memstore.chunkpool.maxsize`; function `getChunk` (of the inner class `MemStoreChunkPool`, which holds the given check; this is also the main enforcement point); operand `maxCount` (written `this.maxCount` at the check).

## A. Constraint trace

**A1. The constraint.**
- **Name:** `hbase.hregion.memstore.chunkpool.maxsize`. **Kind:** configuration key (a float fraction).
- **Declared:** `MemStoreLAB.CHUNK_POOL_MAXSIZE_KEY` at
  [`MemStoreLAB.java:62`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MemStoreLAB.java#L62).
  Default `POOL_MAX_SIZE_DEFAULT = 1.0f` (`MemStoreLAB.java:64`). The key has **no** entry in
  `hbase-common/src/main/resources/hbase-default.xml`, so the Java default 1.0 always applies when
  it is unset. (HBASE-15513 changed the default from 0.0 to 1.0 for 2.0, `RELEASENOTES.md:7999-8001`.)
- **Unit:** fraction of the global memstore size, valid range (0.0, 1.0]; `<= 0` means no pool
  (`ChunkCreator.java:471-474`), `> 1.0` throws `IllegalArgumentException` at startup
  (`ChunkCreator.java:478-481`).
- **The limit actually compared at line 369 is `maxCount`**, derived from several sources
  (`ChunkCreator.java:482`, data pool built at `ChunkCreator.java:95-97`):
  `maxCount(data) = (int)(globalMemStoreSize * (1 - indexChunkSizePercent) * maxsize / chunkSize)`, where
  - `globalMemStoreSize` = `MemorySizeUtil.getGlobalMemStoreSize(conf)` (`HRegionServer.java:1809-1810`):
    on heap, `heapMax x hbase.regionserver.global.memstore.size` (default 0.4,
    `MemorySizeUtil.java:53`, `:184`, `:258-267`; `heapMax` is `MemoryMXBean` max heap) or
    `hbase.regionserver.global.memstore.memory.size` if set; off heap,
    `hbase.regionserver.offheap.global.memstore.size` MB (`MemorySizeUtil.java:233-240`).
  - `chunkSize` = `hbase.hregion.memstore.mslab.chunksize`, default 2097152 bytes
    (`MemStoreLAB.java:53-54`, `hbase-default.xml:780-783`; constant and XML agree).
  - `indexChunkSizePercent` = `hbase.hregion.memstore.mslab.indexchunksize.percent`, default 0.1
    (`MemStoreLAB.java:55-56`). The remaining 10 % of the pool budget goes to a separate index-chunk
    pool (`ChunkCreator.java:101-104`) with its own `maxCount` and the same check.
  - **Off-heap memstore overrides the key:** if `hbase.regionserver.offheap.global.memstore.size > 0`
    (and MSLAB on), `poolSizePercentage` is forced to 1.0 and `maxsize` is ignored
    (`HRegionServer.java:1812-1815`).
  - `hbase.hregion.memstore.chunkpool.initialsize` (default 0.0, `MemStoreLAB.java:63`, `:65`)
    pre-creates `initialsize x maxCount` chunks at startup; they count in `chunkCount`
    (`ChunkCreator.java:338-343`, `:487`).
- **Set in:** `hbase-site.xml` of the RegionServer (and the HMaster, which also hosts a memstore for
  its local store region, `HMaster.java:952-954`). Read once at startup in
  `HRegionServer.initializeMemStoreChunkCreator()` (`HRegionServer.java:1804-1825`, called at
  `:2359`), stored in a static singleton (`ChunkCreator.java:120-129`). **A change needs a daemon
  restart**; `update_config` does not rebuild the pool. The only runtime change to `maxCount` is the
  HeapMemoryManager tuner (A3, step 7), off by default.
- **Read by:** the RegionServer (and HMaster) process; in standalone mode both are one JVM sharing
  the singleton.

**A2. What it caps.** RegionServer memory held by the MSLAB chunk pool: on-heap `byte[chunkSize]`
buffers (`OnheapChunk.java:41`, `ByteBuffer.allocate`) or, in off-heap memstore mode, direct buffers
(`OffheapChunk.java:43`, `ByteBuffer.allocateDirect`). The usage-side quantity compared at line 369
is `created = this.chunkCount.get()` (`ChunkCreator.java:368`): the number of chunks this pool has
ever created (an `AtomicLong`, `ChunkCreator.java:326`, never decremented). So the pool owns at most
`maxCount` chunks, i.e. at most `maxCount x chunkSize` bytes, whether they are in use by memstores
or idle in `reclaimedChunks`. It does not cap the memstores' total chunk memory (A3, step 3).

**A3. Mechanism.**
1. A memstore segment's `MemStoreLABImpl.copyCellInto` needs a new chunk when its current one is full
   or absent (`MemStoreLABImpl.java:182-211`) and calls `chunkCreator.getChunk()`
   (`MemStoreLABImpl.java:335`) → `ChunkCreator.getChunk(DATA_CHUNK)` (`ChunkCreator.java:141-143`,
   `:161-166`) → `getChunk(type, size)` which, when a pool exists, calls `pool.getChunk()`
   (`ChunkCreator.java:182-191`).
2. `MemStoreChunkPool.getChunk()` (`ChunkCreator.java:360-380`) first polls a reclaimed chunk
   (`:361-364`; reuse, no new memory). If none is idle it enters the CAS loop: reads
   `created = chunkCount.get()` (`:368`) and checks
   [`if (created < this.maxCount)`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/ChunkCreator.java#L369).
   - **True:** CAS `chunkCount` to `created + 1` (`:370`) and create a pool chunk
     (`createChunkForPool` → `createChunk(true, …)`, `:371`, `:273-278`, `:237-269`); the chunk is
     marked `fromPool` and kept in `chunkIdMap` (`:267`). The CAS loop prevents concurrent creators
     from overshooting (the fix of HBASE-16440).
   - **False (limit reached):** `break` with `chunk == null` (`:374-376`).
3. On `null`, `ChunkCreator.getChunk(type,size)` logs at TRACE "The chunk pool is full …"
   (`:193-197`) and **allocates a non-pool chunk anyway**: `createChunk(false, …)` (`:201-203`), which
   is always `OnheapChunk` (`:242-246`, the off-heap branch requires `pool == true`). So the write is
   never refused or blocked by this check; overflow simply goes to ordinary heap that the GC frees
   later.
4. Release: on flush the snapshot segment is closed (`Segment.java:142-143`) → `MemStoreLABImpl.close()`
   → when no scanner holds it, `recycleChunks()` → `ChunkCreator.putbackChunks(ids)`
   (`MemStoreLABImpl.java:263-270`, `:294-299`; `ChunkCreator.java:594-622`). Pool chunks go back to
   `reclaimedChunks` if `maxCount - reclaimedChunks.size() > 0` (`ChunkCreator.java:390-398`);
   non-pool chunks are removed from `chunkIdMap` and become garbage (`:611-616`). Pool chunks are
   therefore retained for the life of the process: retained-idle memory ≤ `maxCount x chunkSize`.
5. Bypasses (memory not counted against `maxCount`): non-pool overflow chunks (step 3); jumbo chunks
   (`getJumboChunk`, `:217-228`, never pooled); cells larger than
   `hbase.hregion.memstore.mslab.max.allocation` (256 KiB) that skip the MSLAB
   (`MemStoreLABImpl.java:187-189`); `maxsize <= 0` or MSLAB disabled → no pool at all.
6. Undershoots: `chunkCount` is never decremented, so pool chunks that are dropped (tuner decrease,
   `:452-457`, or `putbackChunks` else-branch) are never re-created; `createChunkForPool` returning
   `null` on a size mismatch (`:274-276`) burns a slot after the CAS.
7. Runtime change: `onHeapMemoryTune` (`ChunkCreator.java:430-461`) recomputes
   `maxCount = newMemstoreSize x poolSizePercentage / chunkSize` when the HeapMemoryManager tuner
   moves the memstore size; the tuner is off unless
   `hbase.regionserver.global.memstore.size.min.range`/`.max.range` differ from the configured
   fraction (`HeapMemoryManager.java:159-164`). Not tuned in off-heap mode (`:432-435`).

**A4. Other consumers.** Of the same heap: non-pool MSLAB chunks (overflow), big cells outside the
MSLAB, the memstore skip-list index and cell objects, the on-heap block cache
(`hfile.block.cache.size`), RPC buffers and call queues, scanner results. The global memstore limit
(`hbase.regionserver.global.memstore.size`) bounds memstore **cell** bytes through flushes and
blocking, but accounting is per cell (`Segment.java:310-322`), not per chunk, so many regions each
holding a mostly empty 2 MiB chunk use far more chunk memory than the accounted memstore size. Off
heap: the off-heap BucketCache and RPC/netty direct buffers share `-XX:MaxDirectMemorySize`.

**A5. Evidence beyond the source.**
- HBASE-15513 "hbase.hregion.memstore.chunkpool.maxsize is 0.0 by default" — pool on by default since 2.0 (in-tree `RELEASENOTES.md:7999-8001`): https://issues.apache.org/jira/browse/HBASE-15513
- HBASE-16440 "MemstoreChunkPool might cross its maxCount of chunks to pool" (`CHANGES.md:6218`): https://issues.apache.org/jira/browse/HBASE-16440
- HBASE-16407 "Handle MemstoreChunkPool size when HeapMemoryManager tunes memory" (`CHANGES.md:6212`): https://issues.apache.org/jira/browse/HBASE-16407
- In-tree test `TestMemStoreChunkPool#testPutbackChunksMultiThreaded` (`hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/TestMemStoreChunkPool.java:231`) asserts `getMaxCount()==10` and pool size `<= maxCount`; it does not count created chunks or memory.

## B. Verification solution

**B1. Claim under test.** With MSLAB on (on-heap memstore), the number of chunks the data pool
ever creates never exceeds `maxCount = floor(G x 0.9 x maxsize / chunkSize)`, and after all
memstores are flushed the memory the RegionServer retains in MSLAB chunks equals
`min(peak concurrent chunk demand, maxCount) x chunkSize`, scaling with `maxsize` and not with
demand once demand exceeds `maxCount`; live chunk memory during the workload is not capped (overflow
chunks are allocated on heap). The claim is wrong if the created count exceeds `maxCount`, or if
retained chunk memory after flush follows demand rather than `maxsize`.

### B2. Unit tier

**B2a. Environment and build.**
- JDK 8 (use JDK 8 here: on JDK 11 the default G1 with surefire's `-Xmx2200m` has 1 MiB regions, so
  each 1 MiB chunk is a humongous object taking 2 regions and the heap readings double; the counter
  readings are unaffected). Maven 3.5+.
- Copy the tree to local disk, never build in the shared copy:
  `export WORK=/mydata/hbase-o66` (any local disk with ≥ 20 GB free);
  `rsync -a ~/hbase-2.6.7/ $WORK/src/ && cd $WORK/src`.
- Build: `mvn -pl hbase-server -am install -DskipTests -Dhadoop.profile=3.0`.
- Test source: `$WORK/src/hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/TestChunkPoolMaxCountCap.java`
  (same package, so the package-private constructor and accessors are reachable). JVM options:
  surefire defaults (`-Xmx2200m`, `pom.xml:728`, `:739-743`).

> **A1 (2026-12-09, stage-4 audit, before run 1) — B2a build and run.** No `mvn install` (the as-filed
> `mvn -pl hbase-server -am install` would put the case build into the shared `~/.m2`, which already holds the node's
> 2.6.7 build) and no `rsync` of `~/hbase-2.6.7`: the probe is added to the per-case copy made by `copy-source.sh`
> (`/mydata/jingsong-s4-hbase/hbase.hregion.memstore.chunkpool.maxsize-getChunk-maxCount-run1/src`, `$WORK` below is
> that run folder) and run with Maven online: `mvn -B -pl hbase-server test -Dtest=TestChunkPoolMaxCountCap
> -Dhadoop.profile=3.0 -DfailIfNoTests=false -Dsurefire.failIfNoSpecifiedTests=false -Dsurefire.firstPartForkCount=1
> -Dsurefire.secondPartForkCount=1 -Dcap.out=<readings file>` (harness `unit-run.sh`). JDK 8
> (`/usr/lib/jvm/java-8-openjdk-amd64`). The surefire JVM keeps the module default `${hbase-surefire.argLine}`
> (`-Xmx2200m -Xms1000m`, no GC flag: Parallel GC on JDK 8; the probe prints its JVM arguments); no `-DargLine`.
> Surefire counts (Tests run / Failures / Errors) are read, not Maven's exit code.

**B2b. Knobs.** `poolSizePercentage` (what `maxsize` becomes, passed to the package-private
constructor `ChunkCreator(chunkSize, offheap, globalMemStoreSize, poolSizePercentage,
initialCountPercentage, heapMemoryManager, indexChunkSizePercentage)`, `ChunkCreator.java:83-90`)
∈ {0.0, 0.25, 0.5, 1.0}, with `chunkSize = 1 MiB`, `globalMemStoreSize G = 64 MiB`,
`initialCount = 0`, `indexChunkSizePercentage = 0` (so the whole budget goes to the data pool and
`maxCount = G x p / chunkSize` exactly: 0, 16, 32, 64). 0.0 is the no-pool control; 1.0 the
default. Set in the test code.

**B2c. Workload.** Request `N = 100` data chunks while holding all of them (demand 100 > every
`maxCount`), then put them all back, then request 100 again (round 2). A second test drives the real
path: 100 `MemStoreLABImpl` instances each copy one 100-byte-value `KeyValue` (each needs one
chunk), then all are closed. 100 x 1 MiB = 100 MiB held at peak, within the 2200 MiB heap.

**B2d. Observables and instruments.**
- `created`: the pool's private `chunkCount` (the operand at line 368), read by reflection.
- `fromPool` count: `Chunk.isFromPool()` of each returned chunk.
- `getMaxCount()`, `getPoolSize()` (idle pool chunks), `numberOfMappedChunks()` (chunks still
  strongly referenced by the creator) — package-private accessors.
- Heap: `Runtime.totalMemory() - freeMemory()` after three `System.gc()` calls: `h0` before creating
  the creator, `h1` with all 100 chunks held, `h2` after put-back with the test's references dropped.
- Not observable directly: which concrete `byte[]` belongs to the pool; inferred from `h2 - h0`.

**B2e. Procedure.**
1. Write the test file:
```java
package org.apache.hadoop.hbase.regionserver;

import static org.junit.jupiter.api.Assertions.assertEquals;

import java.lang.reflect.Field;
import java.lang.reflect.Method;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Set;
import java.util.concurrent.atomic.AtomicLong;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.KeyValue;
import org.apache.hadoop.hbase.testclassification.RegionServerTests;
import org.apache.hadoop.hbase.testclassification.SmallTests;
import org.apache.hadoop.hbase.util.Bytes;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

@Tag(RegionServerTests.TAG)
@Tag(SmallTests.TAG)
public class TestChunkPoolMaxCountCap {
  static final int CHUNK = 1 << 20;   // 1 MiB
  static final long G = 64L << 20;    // 64 MiB global memstore size
  static final int N = 100;           // chunks demanded per round

  static long created(ChunkCreator c) throws Exception {
    Method m = ChunkCreator.class.getDeclaredMethod("getDataChunksPool");
    m.setAccessible(true);
    Object pool = m.invoke(c);
    if (pool == null) return 0;
    Field f = pool.getClass().getDeclaredField("chunkCount");
    f.setAccessible(true);
    return ((AtomicLong) f.get(pool)).get();
  }

  static long usedAfterGc() throws InterruptedException {
    for (int i = 0; i < 3; i++) { System.gc(); Thread.sleep(200); }
    Runtime rt = Runtime.getRuntime();
    return rt.totalMemory() - rt.freeMemory();
  }

  @Test
  public void directPoolCap() throws Exception {
    boolean saved = ChunkCreator.chunkPoolDisabled;
    ChunkCreator.chunkPoolDisabled = false;
    try {
      for (float p : new float[] { 0f, 0.25f, 0.5f, 1.0f }) {
        long h0 = usedAfterGc();
        ChunkCreator c = new ChunkCreator(CHUNK, false, G, p, 0f, null, 0f);
        int max = c.getMaxCount();
        List<Chunk> held = new ArrayList<>();
        Set<Integer> ids = new HashSet<>();
        int fromPool1 = 0;
        for (int i = 0; i < N; i++) {
          Chunk ch = c.getChunk();
          held.add(ch); ids.add(ch.getId());
          if (ch.isFromPool()) fromPool1++;
        }
        long created1 = created(c);
        long h1 = usedAfterGc();
        held.clear();
        c.putbackChunks(ids);
        long h2 = usedAfterGc();
        int idle = c.getPoolSize();
        int mapped = c.numberOfMappedChunks();
        ids.clear();
        int fromPool2 = 0;
        for (int i = 0; i < N; i++) {
          Chunk ch = c.getChunk();
          held.add(ch); ids.add(ch.getId());
          if (ch.isFromPool()) fromPool2++;
        }
        long created2 = created(c);
        held.clear();
        c.putbackChunks(ids);
        System.out.printf("CAP p=%.2f maxCount=%d fromPool1=%d created1=%d idle=%d mapped=%d "
          + "fromPool2=%d created2=%d heldMiB=%d retainedMiB=%d%n", p, max, fromPool1, created1,
          idle, mapped, fromPool2, created2, (h1 - h0) >> 20, (h2 - h0) >> 20);
        int exp = Math.min(N, (int) (G * p / CHUNK));
        assertEquals((int) (G * p / CHUNK), max);
        assertEquals(exp, fromPool1);
        assertEquals(exp, created1);
        assertEquals(exp, idle);
        assertEquals(exp, mapped);
        assertEquals(exp, fromPool2);
        assertEquals(created1, created2);
        c = null;
      }
    } finally {
      ChunkCreator.chunkPoolDisabled = saved;
    }
  }

  @Test
  public void mslabPathCap() throws Exception {
    ChunkCreator savedInstance = ChunkCreator.instance;
    boolean savedDisabled = ChunkCreator.chunkPoolDisabled;
    ChunkCreator.chunkPoolDisabled = false;
    try {
      ChunkCreator c = new ChunkCreator(CHUNK, false, G, 0.25f, 0f, null, 0f); // maxCount 16
      ChunkCreator.instance = c; // MemStoreLABImpl uses ChunkCreator.getInstance()
      Configuration conf = new Configuration();
      conf.setInt(MemStoreLAB.CHUNK_SIZE_KEY, CHUNK);
      KeyValue kv = new KeyValue(Bytes.toBytes("r"), Bytes.toBytes("f"), Bytes.toBytes("q"),
        new byte[100]);
      List<MemStoreLABImpl> labs = new ArrayList<>();
      for (int i = 0; i < N; i++) {
        MemStoreLABImpl lab = new MemStoreLABImpl(conf);
        lab.copyCellInto(kv);
        labs.add(lab);
      }
      long created = created(c);
      int mappedLive = c.numberOfMappedChunks();
      for (MemStoreLABImpl lab : labs) lab.close();
      System.out.printf("MSLAB maxCount=%d created=%d mappedLive=%d idle=%d mappedAfter=%d%n",
        c.getMaxCount(), created, mappedLive, c.getPoolSize(), c.numberOfMappedChunks());
      assertEquals(16, created);
      assertEquals(N, mappedLive);
      assertEquals(16, c.getPoolSize());
      assertEquals(16, c.numberOfMappedChunks());
    } finally {
      ChunkCreator.instance = savedInstance;
      ChunkCreator.chunkPoolDisabled = savedDisabled;
    }
  }
}
```
2. Run: `cd $WORK/src && mvn -pl hbase-server test -Dtest=TestChunkPoolMaxCountCap -Dhadoop.profile=3.0 -Dsurefire.failIfNoSpecifiedTests=false`.
3. Collect the `CAP` and `MSLAB` lines from the console or
   `hbase-server/target/surefire-reports/org.apache.hadoop.hbase.regionserver.TestChunkPoolMaxCountCap-output.txt`.

> **A2 (2026-12-09, stage-4 audit, before run 1) — B2c/B2d/B2e probe and instruments.** The as-filed class is
> replaced by the harness file `TestChunkPoolMaxCountCap.java` (same name, package and tags; same knobs: chunk 1 MiB,
> G = 64 MiB, initial 0, no heap manager, index percent 0, N = 100 chunks per round, p = 0.0/0.25/0.5/1.0 on a fresh
> `ChunkCreator` each, two rounds; same two methods `directPoolCap` and `mslabPathCap`, run in that order). Changes,
> none of which touches the claim or the workload:
> - **Warm-up arm** (lesson of order 7): arm `W` (p = 0.5, 10 chunks, one round) runs first and is discarded.
> - **Real heap, TLAB-free** (lessons of orders 16 and 26). `Runtime.totalMemory() - freeMemory()` after
>   `System.gc()` counts the reading thread's TLAB/eden (+5 to +13 MiB in orders 16 and 26 and the measure-lib README),
>   the size of the effect at p = 0.25 (16 MiB). Each reading instead takes an in-process live class histogram:
>   `DiagnosticCommand` `gcRun`, `gcRunFinalization`, `gcRun`, `gcClassHistogram` (the `jcmd` commands measure-lib
>   `live-heap` runs; the library attaches from outside the JVM and cannot read at the probe's own quiescent points).
>   Read: live instances of exactly `org.apache.hadoop.hbase.regionserver.OnheapChunk` (`chunks`) and the histogram
>   `Total` bytes (`totalDelta`), as deltas to the arm's baseline, taken before the arm's `ChunkCreator` exists.
>   Resolution: counts exact; Total exact to the byte for live objects. `heldMiB`/`retainedMiB` of B2d become
>   `totalDelta` at the loaded and flushed readings.
> - **Every retained copy traced** (last Hadoop batch). After `putbackChunks` a chunk is reachable only from (a)
>   `reclaimedChunks` (pool chunks, at most `maxCount`, `ChunkCreator.java:390-393`) and (b) `chunkIdMap` (pool
>   chunks stay mapped; a chunk not taken back into the pool is removed, `ChunkCreator.java:397`, `:611-616`);
>   `putbackChunks(Set)` keeps nothing (`:594-622`). As filed, `held` and the loop variable `ch` stayed in the test
>   frame; the probe now keeps the chunk list inside `load()`, which takes the loaded reading and returns only the ids.
>   In `mslabPathCap` a closed `MemStoreLABImpl` still references its current chunk (`currChunk` is never cleared,
>   `MemStoreLABImpl.java:73`, `:263-299`), so the probe drops the `labs` list before the closed reading; the test
>   frame still holds `conf` (a `Configuration` with its loaded resources, ~0.6 MiB) and `kv`. Bytes per chunk:
>   `byte[1048576]` + 16 B header, its `HeapByteBuffer`, the 40-B `OnheapChunk`, its map entry (~230 B in all).
> - **No asserts in the probe.** The as-filed `assertEquals` calls would stop the method at the first mismatch and lose
>   the remaining arms; the probe prints `CAP`/`MSLAB` lines and the frozen `analyze_unit.py` (A3/A4) judges them.
> - Each arm's pool statistics executor is shut down and its maps cleared at the end of the arm.

**B2f. Predictions.**

| p | maxCount | fromPool1 = created1 = idle = mapped = fromPool2 | created2 | heldMiB (h1-h0) | retainedMiB (h2-h0) |
|---|---|---|---|---|---|
| 0.0 | 0 (no pool) | 0 | 0 | ≈ 100 | ≈ 0 (±4) |
| 0.25 | 16 | 16 | 16 | ≈ 100 | ≈ 16 (±4) |
| 0.5 | 32 | 32 | 32 | ≈ 100 | ≈ 32 (±4) |
| 1.0 | 64 | 64 | 64 | ≈ 100 | ≈ 64 (±4) |

`mslabPathCap`: created 16, mappedLive 100, idle 16, mappedAfter 16.

> **A3 (2026-12-09, stage-4 audit, before run 1) — B2f frozen bands.** The "≈ 100" and "± 4" of B2f become the
> bands below (`analyze_unit.py`), with m = 0/16/32/64 for p = 0.0/0.25/0.5/1.0 (`ChunkCreator.java:95-97`, `:482`),
> e = min(N, m), N = 100, MiB = 1,048,576. Instrument resolution: counts exact; Total exact for live objects;
> allowance ±2 MiB on Total for JVM-internal objects created between two readings (class loading, the test frame's
> `conf`); +4 MiB on the loaded side for the round's `ArrayList`/`HashSet` of 100 entries and their boxed ids.
> - U0: `maxCount == m` on every line; U1: `created == e` at loaded-r1, flushed-r1, loaded-r2, flushed-r2.
> - U2 (loaded): `fromPool == e` and `held == N` (N − e chunks made on demand: the disallow branch fired).
> - U3 (flushed): `mapped == e`, `poolSize == e`, live `OnheapChunk` delta in [e, e+1].
> - U4 (flushed): Total delta in [e − 2, e + 2] MiB. U5 (loaded, positive control): chunks in [N, N+1], Total delta in
>   [N − 2, N + 4] MiB. U6: flushed-r2 chunks − flushed-r1 chunks in [−1, 1].
> - M1 (`mslabPathCap` live): maxCount 16, `created == 16`, `mapped == N`, chunks in [N, N+1], no `null` copy.
> - M2 (closed): `created == 16`, `poolSize == 16`, `mapped == 16`, chunks in [16, 17]. M3: Total delta in [14, 18] MiB.

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| `created1 == min(100, maxCount)` and `created2 == created1` for every p; retainedMiB ≈ maxCount | Claim confirmed: the check caps pool-created chunks and retained memory |
| `created1 > maxCount` or `created2 > created1` | Claim wrong: the check does not cap pool creation |
| retainedMiB ≈ 100 for p < 1 (all chunks retained) | Claim wrong: retention follows demand, not the cap |
| retainedMiB ≈ 0 for p > 0 while `idle == maxCount` | Pool chunks not actually holding memory (e.g. lazily allocated); the cap is then not memory-significant — revisit |
| heldMiB ≈ 100 for all p | Expected: live chunk memory not capped (overflow on heap); not a refutation |
| `mslabPathCap` created ≠ 16 | The real MSLAB path bypasses or crosses the check: claim wrong for the production path |

> **A4 (2026-12-09, stage-4 audit, before run 1) — B2g verdict mapping.** Any missing, malformed or NA reading →
> **Not confirmed**. `created > m`, a flushed `mapped > e` or chunks > e + 1 (retention follows demand), round-2
> growth > 1, `mslabPathCap` created > 16 or closed chunks > 17 → **Refuted** (B2g rows 2, 3, 6). Else U5 or M1 fails
> → Not confirmed (usage did not pass the limit). Else U4 or M3 fails → Not confirmed (B2g row 4: pool chunks not
> holding the predicted heap). Else any other band fails → Not confirmed. All pass → **Confirmed — caps** (B2g row 1,
> with row 5: loaded heap ≈ 100 MiB at every p).

**B2h. Controls.** p = 0.0 (no pool: retainedMiB ≈ 0 shows the heap reading isolates pool
retention); p = 1.0 with demand 100 > 64 still shows the cap; round 2 shows reuse rather than new
creation; `held.clear()` before `h2` removes the test's own references so only the creator's
remain; each p uses a fresh creator, dropped before the next `h0`.

### B3. Cluster tier

**B3a. Environment and build.**
- One Linux host, JDK 8, ≥ 8 GB RAM, ≥ 20 GB free local disk at `$WORK` (e.g. `/mydata/hbase-o66`).
- Build the distribution in the local copy:
  `cd $WORK/src && mvn clean install -DskipTests -Dhadoop.profile=3.0 && mvn package assembly:single -DskipTests -Dhadoop.profile=3.0`;
  `tar xzf hbase-assembly/target/hbase-2.6.7-bin.tar.gz -C $WORK` (→ `$WORK/hbase-2.6.7`, called `$HB`).
- Standalone mode: one JVM (`HMaster` with an in-process RegionServer and ZooKeeper), on the local
  filesystem.
- `$HB/conf/hbase-env.sh` (append):
```
export HBASE_HEAPSIZE=2g
export HBASE_OPTS="-XX:+UseParallelGC"
export HBASE_LOG_DIR=$WORK/logs
export HBASE_PID_DIR=$WORK/pids
```
  (Parallel GC is chosen so 2 MiB arrays are ordinary objects and a histogram forces a full GC.)
- `$HB/conf/hbase-site.xml`:
```xml
<configuration>
  <property><name>hbase.cluster.distributed</name><value>false</value></property>
  <property><name>hbase.rootdir</name><value>file://${WORK}/data/hbase</value></property>
  <property><name>hbase.tmp.dir</name><value>${WORK}/data/tmp</value></property>
  <property><name>hbase.zookeeper.property.dataDir</name><value>${WORK}/data/zk</value></property>
  <property><name>hbase.unsafe.stream.capability.enforce</name><value>false</value></property>
  <property><name>hbase.regionserver.optionalcacheflushinterval</name><value>0</value></property>
  <property><name>hbase.hregion.memstore.chunkpool.initialsize</name><value>0.0</value></property>
  <property><name>hbase.hregion.memstore.chunkpool.maxsize</name><value>P</value></property>
</configuration>
```
  Write `${WORK}` as the literal absolute path. `optionalcacheflushinterval=0` stops timed flushes
  from releasing chunks mid-run. All other memstore keys at defaults (MSLAB on, chunk 2 MiB,
  global memstore 0.4, default memstore type NONE so only data chunks are used).
- `$HB/conf/log4j2.properties` (append), so the pool's statistics line (every 300 s,
  `ChunkCreator.java:325`, `:347-348`, `:412-421`) is logged:
```
logger.chunkcreator.name = org.apache.hadoop.hbase.regionserver.ChunkCreator
logger.chunkcreator.level = DEBUG
```

> **A5 (2026-12-09, stage-4 audit, before run 1) — B3a environment.** No source build and no `mvn install`: each
> boot uses a copy of the node's built distribution `/mydata/jingsong-s4-hbase/hbase-2.6.7` in the run folder
> (environment.md §4), with a per-P conf dir `$WORK/cluster/<phase>/<arm>/conf` (harness `cluster-run.sh`). Standalone
> as filed, started with `hbase-daemon.sh --config <conf> start master` (what `start-hbase.sh` runs in standalone
> mode) and stopped with `hbase master stop --shutDownCluster` (pre-freeze instcheck: plain `master stop` refuses in
> 2.6.7) and a wait for the JVM pid to exit (not the pid file). `HBASE_HEAPSIZE=2g` and
> `HBASE_OPTS="-XX:+UseParallelGC"` as filed, plus a GC log. Non-default ports 21891 (ZooKeeper), 16100/16110
> (master), 16120/16130 (RegionServer) because other work shares the node; data, WAL, ZooKeeper and logs under the arm
> folder. The `ChunkCreator` logger is set to **TRACE** (includes DEBUG): each chunk made past the cap logs `The chunk
> pool is full. Reached maxCount= N. Creating chunk onheap.` (`ChunkCreator.java:193-197`), the direct evidence that
> the disallow branch fired. Added `hbase.hstore.compactionThreshold=100`: the 12 warm-up regions get three flushes
> (warm-up, round 1, round 2) and the default threshold 3 would start a minor compaction inside the post-flush
> reading. `hbase:meta`-touching steps (`disable`/`drop` of step 11) are dropped: the arm folder is deleted instead.

**B3b. Knobs.** `hbase.hregion.memstore.chunkpool.maxsize` = P ∈ {0.0, 0.05, 0.1, 0.2, 1.0}, set in
`hbase-site.xml`, one daemon start per value (restart required; the pool is built once at startup).
With heap max ≈ 1.9 GiB, G ≈ 0.4 x 1.9 GiB ≈ 780 MiB and data `maxCount` N_P ≈ floor(0.9 x P x G /
2 MiB) ≈ 17, 35, 70, 350 for P = 0.05, 0.1, 0.2, 1.0. The exact N_P is the one logged at startup
(`ChunkCreator.java:488-489`) and is the value to use. 0.05-0.2 make the cap bind under the
workload; 1.0 (default) is above demand; 0.0 is the no-pool control.

**B3c. Workload.** Chunk demand is driven by the number of regions holding an active segment, not
by data volume: each region whose memstore has any cell holds one 2 MiB chunk. Table `t`, one family
`f`, pre-split into R = 120 regions; 1200 puts of 100-byte values spread evenly so each region gets
10 rows (≈ 1.5 KB per region, far below any flush threshold). Peak concurrent demand
D = 120 + s0 chunks (s0 = system regions' chunks: `hbase:meta`, master local store), i.e.
≈ 240 MiB, greater than N_P for P ≤ 0.2 and below N_P for P = 1.0. Then `flush 't'` releases the 120
user chunks. Round 2 repeats the puts and the flush. Duration ≈ 20 min per P (two 5-minute
statistics periods).
`$WORK/put.rb`:
```ruby
(0...1200).each { |i| put 't', format('%08x', i * 3579139), 'f:q', 'v' * 100 }
exit
```
(`3579139 ≈ 2^32/1200`, keys `00000000`…`ffc9610d`, matching `HexStringSplit`'s 8-hex-digit key space.)

> **A6 (2026-12-09, stage-4 audit, before run 1) — B3c/B3e workload and reading points.** Values P = 0.0, 0.05,
> 0.1, 0.2, 1.0 and the workload (120 HexStringSplit regions, `put.rb` 1200 puts of 100-B values, 9–11 rows per region,
> checked by computing the split points) are unchanged. Exact steps per P (`cluster-run.sh`): start; wait for `Master
> has completed initialization`; record the pool line; `create.rb` creates `t` as filed and lists its regions through
> `Admin.getRegions` (`t-regions.txt`); **warm-up** (lesson of order 7): `warm.rb` puts one row into each of regions
> 0–11, then `flush 't'` (discarded); first measure-lib attach (`jvm.py direct`, starts the JMX agent); reading **B**;
> for r = 1, 2: `put.rb` → reading **L_r** → `flush.rb` (`flush 't'`), complete when the shell returns and the log
> holds ≥ 120 more `Finished flush` lines, + 3 s → reading **F_r** → (P > 0) wait for the next `data stats` line
> (≤ 340 s; it fires every 300 s from pool creation, `ChunkCreator.java:325`, `:347-348`). Then stop. The fixed
> "wait for the first stats line, record s0" of step 5 is dropped: the amended bands use absolute chunk counts, not
> s0. Every step writes `MARK <name> <epoch> <log line count>` to `marks.txt`; the analyzer slices the log by them.

**B3d. Observables and instruments.**
- Limit: startup INFO line `Allocating data MemStoreChunkPool with chunk size 2 MB, max count N_P, initial count 0` (or `data poolSizePercentage is less than 0. So not using pool` for P = 0).
- Operand: DEBUG line `data stats (chunk size=2097152): current pool size=I, created chunk count=C, reused chunk count=U, …` every 300 s in `$WORK/logs/hbase-*-master-*.log`.
- Actual resource: `jcmd <pid> GC.class_histogram` (forces a full GC; live objects only), the `[B`
  row's bytes: `awk '$4=="[B"{print $3}'`. Readings B0 (after table creation, before puts),
  B1 (after puts), B2 (after flush), B3 (after round 2 flush). Supplementary: `jstat -gc <pid>`
  old-gen used (OU) after the histogram.
- Not observable directly: which `byte[]` objects are pool chunks (there is no JMX metric for the
  pool); inferred from `[B` deltas in 2 MiB steps together with C.

**B3e. Procedure.** For each P:
1. `rm -rf $WORK/data $WORK/logs; mkdir -p $WORK/data $WORK/logs`; set P in `hbase-site.xml`;
   check free ports (`ss -ltn | grep -E ':(2181|16000|16010|16020|16030)\b'` must be empty).
2. `$HB/bin/start-hbase.sh`; wait until `echo "status" | $HB/bin/hbase shell -n` reports 1 server.
   `PID=$(jps | awk '/HMaster/{print $1}')`.
3. `grep -E "MemStoreChunkPool|not using pool" $WORK/logs/*.log` → record N_P.
4. `echo "create 't', 'f', {NUMREGIONS => 120, SPLITALGO => 'HexStringSplit'}" | $HB/bin/hbase shell -n`;
   confirm 120 regions online (`echo "list_regions 't'" | $HB/bin/hbase shell -n | grep -c 't,'`).
5. Wait for the first `data stats` line (≤ 5 min after startup); record s0 = its created count
   (P > 0 only).
6. `jcmd $PID GC.class_histogram > $WORK/h0.txt` → B0.
7. `$HB/bin/hbase shell -n $WORK/put.rb`; `jcmd $PID GC.class_histogram > $WORK/h1.txt` → B1.
8. `echo "flush 't'" | $HB/bin/hbase shell -n`; sleep 15; `jcmd $PID GC.class_histogram > $WORK/h2.txt` → B2.
9. Wait for the next `data stats` line → C1, I1, U1.
10. Round 2: repeat steps 7-8 (histogram after flush → B3); wait for the next `data stats` line → C2, U2.
11. `echo "disable 't'; drop 't'" | $HB/bin/hbase shell -n`; `$HB/bin/stop-hbase.sh`; `jps` shows no
    `HMaster`; keep `$WORK/logs` and `h*.txt` under `$WORK/results/P/`.

Optional supplementary run (shows the same check bounding **off-heap** memory; here `maxsize` is
ignored and the off-heap memstore size sets `maxCount`): add
`hbase.regionserver.offheap.global.memstore.size=64` (MB) to `hbase-site.xml` and
`export HBASE_OFFHEAPSIZE=512m` to `hbase-env.sh`; data `maxCount` = floor(64 MiB x 0.9 / 2 MiB) = 28.
Run steps 1-8 and read direct memory from `curl -s 'http://localhost:16010/jmx?qry=java.nio:type=BufferPool,name=direct'` (`MemoryUsed`) at each point: predicted growth ≤ 28 x 2 MiB = 56 MiB at B1 while `[B` grows by ≈ (120 + s0 − 28) x 2 MiB.

> **A7 (2026-12-09, stage-4 audit, before run 1) — B3d instruments and the retained-copy trace.** Real resource:
> measure-lib `live-heap <pid> --classes org.apache.hadoop.hbase.regionserver.OnheapChunk` (forced full GC, class
> histogram, TLAB-free) gives R = live `OnheapChunk` instances (an exact count of MSLAB chunks reachable, each
> pinning a 2 MiB `byte[]`) and T = histogram Total bytes. It replaces the `[B` row (all byte arrays mixed) and
> `jstat`. Operand: the `data stats` line's `created chunk count` (Y). Limit: the startup pool line (N). With the RS
> heap max of 2,000,158,720 B and 2,000,683,008 B read in the two pre-freeze instcheck boots (`MemoryMXBean`; it moves
> by < 1 MB per boot, so C0 uses each boot's own value), N = (int)((long)(max × 0.4) × 0.9P / 2 MiB) = 17, 34, 68, 343
> for P = 0.05, 0.1, 0.2, 1.0 (B3b's ≈ 17/35/70/350); U = 120 chunks per round.
> **Retained-copy trace.** After a flush a chunk stays reachable only from (a) the pool (`reclaimedChunks`,
> `chunkIdMap`: pool chunks, at most N), (b) the current chunk of an active segment's `MemStoreLABImpl` — after the
> flush only the system stores can have one (`t`'s new active segments get a chunk only on a write,
> `MemStoreLABImpl.java:319-341`): `hbase:meta` info/table/rep_barrier, `hbase:namespace` info, `master:store`
> info/proc/rs/state (8 stores, `FSTableDescriptors.java:145-180`, `MasterRegionFactory.java:88-101`) — and (c) a
> snapshot segment whose flush is in progress or that a scanner holds (no reads in the workload; a system flush in
> progress at a reading). So R_F = (pool chunks ever created) + (non-pool chunks of system segments); allowance
> **A = 10** chunks (8 system stores + 2 snapshot segments). Pre-freeze instcheck: P = 0: R_B = R_F = 6, R_L = 126;
> P = 0.05: R_B = R_F = 17 = N, R_L = 126, stats `created` 17, 109 pool-full lines per round.
> **Heap allowance.** T_F − T_B also holds the objects of the 120 (240) new store files per round (readers, block
> index, file info) and RPC/WAL buffers; pre-freeze instcheck: +16.5 / +19.0 MiB after rounds 1 / 2 at P = 0 and
> +16.5 / +19.6 MiB at P = 0.05, with no change in the chunk count (R_F = R_B). Band C7 is [−16, +48] MiB around (R_F − R_B) × 2,097,352 B: the hidden retention it must
> catch is a multiple of 2 MiB × tens of chunks.

**B3f. Predictions.** Using N_P from the log (approximate values in brackets), s0 ≈ 2-4,
tolerance ±8 MiB (four chunks) for unrelated heap:

| P | N_P | C1 = C2 | B1 − B0 | B2 − B0 | B3 − B0 | U2 − U1 |
|---|---|---|---|---|---|---|
| 0.0 | no pool | — | ≈ 240 MiB | ≈ 0 | ≈ 0 | — |
| 0.05 | (≈17) | N_P | ≈ 240 MiB | ≈ 2 MiB x (N_P − s0) (≈ 28) | = B2 − B0 | ≈ N_P − s0 |
| 0.1 | (≈35) | N_P | ≈ 240 MiB | ≈ 2 MiB x (N_P − s0) (≈ 64) | = B2 − B0 | ≈ N_P − s0 |
| 0.2 | (≈70) | N_P | ≈ 240 MiB | ≈ 2 MiB x (N_P − s0) (≈ 134) | = B2 − B0 | ≈ N_P − s0 |
| 1.0 | (≈350) | 120 + s0 | ≈ 240 MiB | ≈ 240 MiB | ≈ 240 MiB | ≈ 120 |

Relation: for P ≤ 0.2, B2 − B0 scales with P (≈ doubling with P) and C never exceeds N_P; B1 − B0
is the same for every P.

> **A8 (2026-12-09, stage-4 audit, before run 1) — B3f frozen bands** (`analyze_cluster.py`; binding = P > 0 and
> N < U, i.e. P = 0.05, 0.1, 0.2; P = 1.0 is the non-binding control, P = 0 the no-pool control):
> - C0 (knob reached the limit): P > 0: N == (int)((long)(max × 0.4) × 0.9P / 2 MiB) ± 1 from the heap max read at
>   boot; P = 0: `data poolSizePercentage is less than 0` and no data pool line.
> - C1 (validity): `t` has 120 regions; in each round's flush window all 120 log a `Finished flush`; no region of `t`
>   flushes outside the warm-up and round flush windows; no `compaction requested=true`.
> - C2 (positive control, usage passes every cap): R_L1, R_L2 in [U, U + A] = [120, 130].
> - C3 (cap): R_F1, R_F2 in [min(N, U), min(N, U) + A]. C4 (no growth): R_F2 − R_F1 in [−A, A].
> - C5 (operand, P > 0): the stats line after each round: binding Y == N; non-binding Y ≤ N and Y in [U, U + A].
> - C6 (disallow branch): pool-full TRACE lines in each round's write window (reading B → flush-r1, F1 → flush-r2):
>   binding ≥ 1, all `maxCount= N`; otherwise 0.
> - C7 (real heap): (T_Fr − T_B) − (R_Fr − R_B) × 2,097,352 B in [−16, +48] MiB.
> - Recorded only (no band): the number of pool-full lines, stats pool size and reused count, R_B, the GC log.

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| C ≤ N_P in every stats line; B2 − B0 ≈ 2 MiB x (N_P − s0) for P ≤ 0.2 and ≈ 240 MiB for P = 1.0; ≈ 0 for P = 0 | Claim confirmed: the cap bounds the pool's retained memory |
| C > N_P at any time | Claim wrong: pool creation crosses `maxCount` |
| B2 − B0 ≈ 240 MiB for P ≤ 0.2 | Claim wrong: retention follows demand, the cap does not govern it |
| C2 > C1, or B3 − B0 > B2 − B0 + 8 MiB | Pool grows across rounds: claim wrong |
| B1 − B0 ≈ 240 MiB for all P | Expected: live chunk memory is not capped (overflow on heap); not a refutation |
| B1 − B0 ≪ 240 MiB | Workload did not reach demand (puts not spread over all regions, or regions flushed early); not confirmed, fix the workload |
| No `data stats` line | DEBUG logging not active; use only the `[B` readings or fix `log4j2.properties` |

> **A9 (2026-12-09, stage-4 audit, before run 1) — B3g verdict mapping.** Any missing or NA reading (no pool line,
> a heap reading or stats line missing) → **Not confirmed**. R_F > N + A at a binding P, or Y > N, or R_F2 > R_F1 + A,
> or R_F1 of the four P > 0 arms within A of each other (flat) → **Refuted** (B3g rows 2–4). Else C1 or C2 fails → Not
> confirmed (invalid run, or the workload did not reach demand: B3g row 6). Else C7 fails → Not confirmed (heap not
> explained by the retained chunks). Else any other band fails (C0, C3 low side, C5, C6) → Not confirmed. All bands
> pass at all five P → **Confirmed — caps** (B3g row 1, with control rows 5 and 7 of B3g: loaded usage the same at
> every P; P = 0 retains nothing beyond the system segments). "B2 − B0 ≈ 2 MiB × (N_P − s0)" of B3f is read as
> R_F ≈ N (absolute chunk count) with the heap check C7.

**B3h. Controls.** P = 0.0 (no pool) gives the retention baseline; P = 1.0 (cap above demand) shows
the measurement tracks demand when the cap does not bind, so a flat result for small P is due to the
cap; B1 is identical across P, showing the workload is the same; round 2 checks reuse rather than
growth; `optionalcacheflushinterval=0` and no reads (no scanners holding segments, no block-cache
growth) keep other heap users flat; the histogram forces a full GC so only live objects count.

**B4. Risks and cleanup.** Unit tier: builds only in `$WORK/src`, never in `~/hbase-2.6.7`; ≈ 15 GB
for the Maven build and `~/.m2`; the test uses ≤ 200 MiB heap. Cluster tier: all data, WAL, ZK and
logs under `$WORK` (local disk; the run writes < 50 MB of data); 2 GiB heap (+512 MiB direct in the
optional run); ports 2181, 16000, 16010, 16020, 16030 must be free. After each run:
`$HB/bin/stop-hbase.sh`, then `jps` must show no `HMaster`; if one remains, `kill <pid>` and check
again. Remove `$WORK/data` between runs and `$WORK` at the end if not needed.

## C. Sources read

hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/ChunkCreator.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MemStoreLAB.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MemStoreLABImpl.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/Chunk.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/OnheapChunk.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/OffheapChunk.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegionServer.java (1795-1835, 2350-2362)
hbase-server/src/main/java/org/apache/hadoop/hbase/master/HMaster.java (291, 945-960)
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HeapMemoryManager.java (parts)
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/Segment.java (parts)
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/CompactingMemStore.java (50-60)
hbase-server/src/main/java/org/apache/hadoop/hbase/io/util/MemorySizeUtil.java (parts)
hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/TestMemStoreChunkPool.java
hbase-common/src/main/resources/hbase-default.xml
conf/hbase-env.sh, conf/hbase-site.xml, conf/log4j2.properties
bin/hbase (155-170)
pom.xml (surefire argLine)
RELEASENOTES.md, CHANGES.md (HBASE-15513, HBASE-16440, HBASE-16407 entries)
https://issues.apache.org/jira/browse/HBASE-15513 (cited from release notes, not fetched)
https://issues.apache.org/jira/browse/HBASE-16440 (cited from CHANGES.md, not fetched)
https://issues.apache.org/jira/browse/HBASE-16407 (cited from CHANGES.md, not fetched)

## D. Stage-4 feedback

**2026-12-10 — stage 4, run 1 (node `pc82`, frozen sha256 `91207f49c1b25157aca93a73173174bd1ffb836a182f6b474cf3834a21933d24`
after amendments A1–A9 of 2026-12-09).** Results:
`experiments/capacity-enforcement-exp/hbase/stage4-runtime-verification/jingsong/results/hbase.hregion.memstore.chunkpool.maxsize-getChunk-maxCount--autonomous.md`.
- **Unit (B2): Confirmed — caps.** Retained chunks after put-back = maxCount 16/32/64 for p = 0.25/0.5/1.0 (+16.01/32.01/
  64.02 MiB live heap), 0 without the pool, 100 chunks loaded at every p; `created` never passed maxCount; real MSLAB
  path: 100 labs, created 16, 16 retained after close.
- **Cluster (B3): Not confirmed (frozen)** — every cap band passed (live MSLAB chunks after a full flush 6/17/34/69/126
  for P = 0/0.05/0.1/0.2/1.0, N = 0/17/34/69/353, 126 loaded at every P, stats `created` = N, 109/92/57 pool-full lines
  per round), but band C0 (A8) failed at P = 1.0: N was predicted 343 ± 1 from a heap max read after start-up, the
  server logged 353 (its heap max at init was 1,965 MiB, not 1,908 MiB). Owner call 1: judge C0 on the logged
  `globalMemStoreLimit` (as B3b said, "the exact N_P is the one logged at startup"), which predicts N exactly at all
  five P → Confirmed — caps.
- **Effect:** caps. **Outcome class:** true positive (lenient, owner call 1) / weak true positive (strict).
- Runbook notes for stage 3 (not applied to the claim): `hbase master stop` needs `--shutDownCluster` to stop a
  standalone 2.6.7 master; a warm-up or any system write before B0 fills the pool first, so B3f's "B2 − B0 ≈ 2 MiB ×
  (N_P − s0)" is better read as an absolute retained-chunk count; 6 system stores hold chunks in standalone mode
  (s0 = 6).

# hbase.hregion.memstore.chunkpool.maxsize — verification solution  <!-- file: cases/hbase.hregion.memstore.chunkpool.maxsize-putbackChunks-toAdd--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | Target given as [`ChunkCreator.java:393`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/ChunkCreator.java#L393) (`reclaimedChunks.add(c);`), the then-branch of the if statement [`ChunkCreator.java:392`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/ChunkCreator.java#L392) `if (c.isFromPool() && c.size == chunkSize && toAdd > 0)`, with `toAdd = this.maxCount - reclaimedChunks.size()` on line 391. Enclosing method: `MemStoreChunkPool.putbackChunks(Chunk)` (inner class of `ChunkCreator`). Naming parts: constraint `hbase.hregion.memstore.chunkpool.maxsize`, function `putbackChunks`, operand `toAdd`. |
| Pinned source | `rel/2.6.7` |
| Session / date | autonomous stage-3 agent, 2026-12-07 |
| Estimate | `positive`. The key sets the pool's `maxCount` (= global memstore size x (1 - index-chunk percent) x maxsize / chunk size); creation (line 369) and put-back (line 392) both keep the number of pooled chunks, so the heap the pool keeps alive while idle (after flush), at or below `maxCount` x chunk size. Chunks beyond the cap are allocated on demand and become garbage after flush. The target check itself only binds after the heap-memory tuner has lowered `maxCount`; with a fixed `maxCount` the check at line 369 already holds the cap. |
| Ground | — |

## A. Constraint trace

**A1. The constraint.**
- Name: `hbase.hregion.memstore.chunkpool.maxsize`. Kind: configuration key (a float fraction).
- Declared at [`MemStoreLAB.java:62`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MemStoreLAB.java#L62) as `CHUNK_POOL_MAXSIZE_KEY`. Its default is `POOL_MAX_SIZE_DEFAULT = 1.0f` (MemStoreLAB.java:64).
- `hbase-default.xml` has **no entry** for this key (the MSLAB entries are `hbase.hregion.memstore.mslab.enabled`, `.mslab.chunksize` and `.mslab.max.allocation`, hbase-default.xml:769-800). So the Java default 1.0 always applies when the key is unset. `RELEASENOTES.md:7999-8001` (HBASE-15513) says the pool has been on by default since 2.0.0.
- Unit: a fraction of the global memstore size; valid range 0.0 to 1.0. A value `<= 0` gives no pool (ChunkCreator.java:471-474). A value `> 1.0` throws `IllegalArgumentException` at RegionServer start (ChunkCreator.java:478-481).
- The other sources of the derived limit `maxCount` (ChunkCreator.java:482, with the fraction already multiplied by `1 - indexChunkSizePercentage` at line 96):
  - the global memstore size, from `MemorySizeUtil.getGlobalMemStoreSize` (MemorySizeUtil.java:232-252). On-heap it is `hbase.regionserver.global.memstore.size` (default 0.4) x max heap. Off-heap it is `hbase.regionserver.offheap.global.memstore.size` (MB).
  - `hbase.hregion.memstore.mslab.indexchunksize.percent` (default 0.1, MemStoreLAB.java:55-56): the data pool gets `(1 - 0.1) x maxsize`, and the index pool gets `0.1 x maxsize`.
  - `hbase.hregion.memstore.mslab.chunksize` (default 2097152, MemStoreLAB.java:53-54).
  - `hbase.hregion.memstore.chunkpool.initialsize` (default 0.0) sets how many chunks are preallocated, as a share of `maxCount`.
  - At runtime, `HeapMemoryManager` may rewrite `maxCount` through `onHeapMemoryTune` (ChunkCreator.java:430-461). This happens only when the tuner is on, which needs `hbase.regionserver.global.memstore.size.min.range`/`.max.range` and the block-cache ranges to differ from the fixed sizes (HeapMemoryManager.java:131-198). The tuner is off by default.
- How to set it: `hbase-site.xml` on the RegionServer (and the Master, which builds its own `ChunkCreator` for its local store region, HMaster.java:954), or `-D` in `HBASE_REGIONSERVER_OPTS`.
  - The key is read once, in `HRegionServer.initializeMemStoreChunkCreator` (HRegionServer.java:1804-1825), and the singleton is built once (ChunkCreator.java:120-129). A change needs a **RegionServer restart**. `update_config` has no effect.
  - When the off-heap memstore is in use, the key is **ignored**: `poolSizePercentage` is forced to 1.0 (HRegionServer.java:1812-1815).
- Read by the RegionServer, and by the HMaster for its own local region.

**A2. What it caps.**
- Resource: RegionServer heap, namely the `OnheapChunk` buffers (`ByteBuffer.allocate(size)`, OnheapChunk.java:39-44) that the MSLAB chunk pool creates and keeps. With an off-heap memstore the pool chunks are `OffheapChunk` direct buffers, but then the key does not apply (A1).
- The quantity compared at the target check is `reclaimedChunks.size()`, the number of idle pooled chunks, against `maxCount`, written as `toAdd = maxCount - reclaimedChunks.size()` and `toAdd > 0`.
- The companion check at line 369 compares `chunkCount` (pool chunks created so far) with `maxCount`.
- Together they bound the heap the pool pins, both in use and idle, to `maxCount x chunkSize`. With defaults, a 2 GiB heap and G1 that is about 368 x 2 MiB ≈ 736 MiB.
- This memory stays live after a flush: the memstore accounting drops to zero, but the pool keeps the chunks.

**A3. Mechanism.**
1. At RegionServer start, `initializeMemStoreChunkCreator` (HRegionServer.java:1804-1825) reads the key, the chunk size, the index percent and the global memstore size. It then calls `ChunkCreator.initialize` (HRegionServer.java:1822), and does so after `startHeapMemoryManager` (HRegionServer.java:2357-2359).
2. `initializePools` (ChunkCreator.java:92-105) builds the data pool with fraction `(1 - indexPct) x maxsize` and the index pool with `indexPct x maxsize`. In `initializePool` (ChunkCreator.java:468-497):
   - `maxCount = (int)(globalMemStoreSize * poolSizePercentage / chunkSize)` (line 482);
   - `initialCount = (int)(initialCountPercentage * maxCount)` (line 487);
   - an INFO log line `Allocating data MemStoreChunkPool with chunk size …, max count …, initial count …` (line 488);
   - registration as a `HeapMemoryTuneObserver` (line 494).
   The pool constructor preallocates `initialCount` chunks and sets `chunkCount` to that number (lines 338-343).
3. Allocation. `MemStoreLABImpl.getOrMakeChunk` (MemStoreLABImpl.java:319-347) calls `ChunkCreator.getChunk()`, which uses `pool.getChunk()` (ChunkCreator.java:182-199).
   - `MemStoreChunkPool.getChunk` (lines 360-380) first polls the idle queue.
   - If the queue is empty, it creates a new pool chunk **only while `chunkCount < maxCount`** (line 369, CAS at 370). Otherwise it returns `null`.
   - On `null`, `ChunkCreator` creates a non-pool on-heap chunk (lines 201-203). On-demand chunks are always on heap (line 242).
4. Release. After a flush the snapshot segment's `MemStoreLAB.close()` (MemStoreLABImpl.java:263-270) releases its refcount. `recycleChunks` (lines 294-299) then calls `ChunkCreator.putbackChunks(Set)` (ChunkCreator.java:594-622, `synchronized`). That method routes pool data chunks to `dataChunksPool.putbackChunks(chunk)` (line 610) and drops non-pool chunks from `chunkIdMap` (line 615), so the GC can reclaim them.
5. **Target check**, [`ChunkCreator.java:392`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/ChunkCreator.java#L392):
   - Line 391 computes `toAdd = maxCount - reclaimedChunks.size()`.
   - **True** (a pool chunk of the pool's size, with room in the queue): `reclaimedChunks.add(c)` (line 393). The chunk stays strongly referenced (queue plus `chunkIdMap`) and its buffer stays on the heap for reuse.
   - **False**: `ChunkCreator.this.removeChunk(c.getId())` (line 397). The last strong reference is dropped and the buffer becomes garbage.
6. When the target check actually binds:
   - While `maxCount` is fixed, every pool chunk is either idle in the queue or held by a MemStoreLAB, and at most `chunkCount <= maxCount` exist (line 369). So when a pool chunk `c` is returned, `reclaimedChunks.size() <= maxCount - 1`, and `toAdd > 0` is always true. The `c.size == chunkSize` part is also always true for pool chunks.
   - The check becomes false only after `onHeapMemoryTune` has lowered `maxCount` (lines 445-458). That method trims only the idle queue (lines 452-457). Pool chunks that are in use at that moment come back later through line 392 and are rejected beyond the new `maxCount`. So the target line is what enforces a tune-down on in-flight chunks.
7. Bypasses and overshoots:
   - (a) On-demand chunks (step 3) are not limited by this key at all; only the global memstore flush and blocking limits bound them (RegionServerAccounting.java:159-210).
   - (b) The key is ignored for an off-heap memstore (A1), and the tune-down is skipped for off-heap pools (line 432-435).
   - (c) `chunkCount` is never decremented when chunks are dropped (lines 397, 455). After a tune-down the pool creates no new chunks until `maxCount` exceeds the old `chunkCount`. That is an undershoot, not an overshoot.
   - (d) `onHeapMemoryTune` trims under `synchronized (this)` on the pool, while put-back runs under the `ChunkCreator` monitor. A put-back racing a tune-down can therefore briefly leave the queue a few chunks above the new `maxCount`.
   - (e) The index pool (`0.1 x maxsize`, about 204 KiB chunks) is used only with the CompactingMemStore CellChunkMap index. It is not exercised by the default memstore.
   - (f) Cells larger than `hbase.hregion.memstore.mslab.max.allocation` (256 KiB) skip MSLAB (MemStoreLABImpl.java:152, 187).

**A4. Other consumers.**
Other users of the same RegionServer heap, outside this key's control:
- on-demand (non-pool) MSLAB chunks;
- memstore index objects (ConcurrentSkipListMap entries, Cell objects);
- cells above the max allocation;
- the on-heap block cache (`hfile.block.cache.size`, default 0.4);
- RPC buffers and call queues;
- scanner results;
- the index chunk pool;
- the HMaster's separate chunk pool, in the HMaster JVM.

**A5. Evidence beyond the source.**
- `RELEASENOTES.md:7999-8001` in the tree: HBASE-15513, "hbase.hregion.memstore.chunkpool.maxsize is 0.0 by default", resolved as "MSLAB chunk pool is on by default in hbase-2.0.0", <https://issues.apache.org/jira/browse/HBASE-15513>.
- Existing test `TestMemStoreChunkPool#testPutbackChunksMultiThreaded` (hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/TestMemStoreChunkPool.java:229-280) asserts `getPoolSize() <= maxCount` after put-back with a fixed `maxCount`.
- No existing test calls `onHeapMemoryTune`; a grep of `hbase-server/src/test` finds no match.
- No external documentation was relied on.

## B. Verification solution

**B1. Claim under test.**
- After memstores are flushed, the number of MSLAB chunks the RegionServer keeps live on its heap equals `min(C, maxCount)`, where `C` is the number of data chunks the workload needed and `maxCount = floor(G x (1 - 0.1) x maxsize / chunkSize)` with `G` the global memstore size. So the pool's retained heap is at most `maxCount x chunkSize`, and it scales with `hbase.hregion.memstore.chunkpool.maxsize`.
- After `maxCount` is lowered at runtime, in-use pool chunks that come back are kept only up to the new `maxCount` (target line 392).
- The claim is wrong if the retained chunk count (or the retained heap) after a flush exceeds `maxCount` (+2 for slack), or does not change with `maxsize` when `C > maxCount`.

### B2. Unit tier

**B2a. Environment and build.**
- Linux, JDK 8, Maven 3.5+.
- Copy the source to local disk (never build in the shared copy):
  ```
  WORK=/mydata/$USER-chunkpool-unit; mkdir -p $WORK
  rsync -a ~/hbase-2.6.7/ $WORK/hbase-src/
  cd $WORK/hbase-src
  mvn -pl hbase-server -am install -DskipTests -Dhadoop.profile=3.0
  ```
- Test source location: `$WORK/hbase-src/hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/TestChunkPoolMaxSizeCap.java`. It must be in the same package, because the `ChunkCreator` constructor, `getChunk()`, `putbackChunks(Set)`, `getPoolSize()`, `getMaxCount()` and `numberOfMappedChunks()` are package-private.
- JVM: the surefire defaults (`-Xmx2200m -enableassertions`, pom.xml:728, 739). The peak in-test allocation is about 400 MiB.

**B2b. Knobs.**
- `poolSizePercentage` (the value `HRegionServer` passes from `hbase.hregion.memstore.chunkpool.maxsize`) ∈ {0.0, 0.125, 0.5, 1.0}, passed straight to the `ChunkCreator` constructor. The fixed parameters are:
  - `chunkSize` = 262144 (256 KiB);
  - `globalMemStoreSize` = 268435456 (256 MiB);
  - `indexChunkSizePercentage` = 0, so the data pool gets the full fraction and `maxCount = p x 1024` exactly: 0 (no pool), 128, 512, 1024;
  - `initialCountPercentage` = 0.
  The four values cover no pool, a small cap, a mid cap, and a cap at or above the workload.
- `p = 1.5`: the out-of-range check; expect `IllegalArgumentException`.
- Runtime `maxCount` change for the target line: lower the global memstore size passed to `onHeapMemoryTune` from 256 MiB to 64 MiB, so `maxCount` goes from 1024 to 256.

**B2c. Workload.**
- `retainedFollowsMaxSize`: request N = 1536 data chunks with `getChunk()`, which calls `init()` and so allocates the buffer, keeping their ids. Then return them all with `putbackChunks(ids)`, which is the same call `MemStoreLABImpl.recycleChunks` makes after a flush. Since 1536 > 1024 ≥ every `maxCount`, the cap is passed at every knob value.
- Peak live chunk heap = 1536 x 256 KiB = 384 MiB.
- Positive control: the same at p = 1.0 with N = 200 (below the cap).
- `tuneDownCapsPutback`: at p = 1.0, take 1024 chunks (all from the pool, `chunkCount = 1024`). Then call the captured observer's `onHeapMemoryTune(64 MiB, 0)`, giving new `maxCount = 67108864 x 1.0 / 262144 = 256`, and return all 1024. The queue is empty at tune time, so line 452-457 trims nothing and only line 392 can hold the queue at 256. Control: the same with no tune call.

**B2d. Observables and instruments.**
- From the creator:
  - `fromPool`: count of `Chunk.isFromPool()` among the returned chunks;
  - `cc.getMaxCount()`;
  - `cc.getPoolSize()`: `reclaimedChunks.size()`, the target check's operand;
  - `cc.numberOfMappedChunks()`: chunks still strongly referenced by `chunkIdMap`.
- `rejected = fromPool - poolSize`: the number of times line 392 took the false branch for a pool chunk.
- Heap: `MemoryMXBean.getHeapMemoryUsage().getUsed()` after three `System.gc()` calls, as a delta from a baseline taken before the creator is built, both at peak and after put-back.
- What cannot be observed directly: per-branch hit counts. They are inferred from `rejected`; the JaCoCo report could confirm them but is not needed. Heap deltas carry a noise of a few MiB.

**B2e. Procedure.**
1. Create the test file:
```java
package org.apache.hadoop.hbase.regionserver;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;

import java.lang.management.ManagementFactory;
import java.util.HashSet;
import java.util.Set;
import org.apache.hadoop.hbase.regionserver.HeapMemoryManager.HeapMemoryTuneObserver;
import org.apache.hadoop.hbase.testclassification.RegionServerTests;
import org.apache.hadoop.hbase.testclassification.SmallTests;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;

@Tag(RegionServerTests.TAG)
@Tag(SmallTests.TAG)
public class TestChunkPoolMaxSizeCap {
  static final int CHUNK = 256 * 1024;
  static final long GLOBAL = 256L * 1024 * 1024;

  static long usedAfterGc() {
    for (int i = 0; i < 3; i++) System.gc();
    return ManagementFactory.getMemoryMXBean().getHeapMemoryUsage().getUsed();
  }

  private void run(float p, int n) {
    ChunkCreator.chunkPoolDisabled = false;
    long base = usedAfterGc();
    ChunkCreator cc = new ChunkCreator(CHUNK, false, GLOBAL, p, 0f, null, 0f);
    int max = cc.getMaxCount();
    Set<Integer> ids = new HashSet<>();
    int fromPool = 0;
    for (int i = 0; i < n; i++) {
      Chunk c = cc.getChunk();
      if (c.isFromPool()) fromPool++;
      ids.add(c.getId());
    }
    long peak = usedAfterGc() - base;
    cc.putbackChunks(ids);
    long retained = usedAfterGc() - base;
    System.out.printf("RESULT p=%.3f n=%d maxCount=%d fromPool=%d poolSize=%d rejected=%d"
      + " mapped=%d peakMiB=%.1f retainedMiB=%.1f%n", p, n, max, fromPool, cc.getPoolSize(),
      fromPool - cc.getPoolSize(), cc.numberOfMappedChunks(), peak / 1048576.0,
      retained / 1048576.0);
    assertEquals(Math.min(n, max), fromPool);
    assertEquals(Math.min(n, max), cc.getPoolSize());
    assertEquals(Math.min(n, max), cc.numberOfMappedChunks());
  }

  @Test public void retainedFollowsMaxSize() {
    for (float p : new float[] { 0.0f, 0.125f, 0.5f, 1.0f }) run(p, 1536);
  }

  @Test public void belowCapControl() { run(1.0f, 200); }

  @Test public void outOfRange() {
    assertThrows(IllegalArgumentException.class,
      () -> new ChunkCreator(CHUNK, false, GLOBAL, 1.5f, 0f, null, 0f));
  }

  private void tune(boolean doTune) {
    ChunkCreator.chunkPoolDisabled = false;
    HeapMemoryManager hmm = mock(HeapMemoryManager.class);
    ChunkCreator cc = new ChunkCreator(CHUNK, false, GLOBAL, 1.0f, 0f, hmm, 0f);
    ArgumentCaptor<HeapMemoryTuneObserver> cap =
      ArgumentCaptor.forClass(HeapMemoryTuneObserver.class);
    verify(hmm).registerTuneObserver(cap.capture());
    Set<Integer> ids = new HashSet<>();
    for (int i = 0; i < 1024; i++) ids.add(cc.getChunk().getId());
    if (doTune) cap.getValue().onHeapMemoryTune(64L * 1024 * 1024, 0L);
    int max = cc.getMaxCount();
    cc.putbackChunks(ids);
    System.out.printf("RESULT tune=%b maxCount=%d poolSize=%d rejected=%d mapped=%d%n",
      doTune, max, cc.getPoolSize(), 1024 - cc.getPoolSize(), cc.numberOfMappedChunks());
    assertEquals(doTune ? 256 : 1024, cc.getPoolSize());
    assertEquals(doTune ? 256 : 1024, cc.numberOfMappedChunks());
  }

  @Test public void tuneDownCapsPutback() { tune(true); }

  @Test public void noTuneControl() { tune(false); }
}
```
2. Run it:
```
cd $WORK/hbase-src
mvn -pl hbase-server test -Dtest=TestChunkPoolMaxSizeCap -Dhadoop.profile=3.0 2>&1 | tee $WORK/unit.log
grep -h RESULT $WORK/unit.log hbase-server/target/surefire-reports/*TestChunkPoolMaxSizeCap*-output.txt 2>/dev/null
```
3. Record each RESULT line in the readings table. Then `rm -rf $WORK` when done.

**B2f. Predictions.**

| run | maxCount | fromPool | poolSize | rejected | mapped | peakMiB | retainedMiB |
|---|---|---|---|---|---|---|---|
| p=0.0, n=1536 | 0 | 0 | 0 | 0 | 0 | ≈384 | ≈0 (±8) |
| p=0.125 | 128 | 128 | 128 | 0 | 128 | ≈384 | ≈32 (±8) |
| p=0.5 | 512 | 512 | 512 | 0 | 512 | ≈384 | ≈128 (±8) |
| p=1.0 | 1024 | 1024 | 1024 | 0 | 1024 | ≈384 | ≈256 (±8) |
| p=1.0, n=200 (control) | 1024 | 200 | 200 | 0 | 200 | ≈50 | ≈50 (±8) |
| p=1.5 | IllegalArgumentException | | | | | | |
| tune-down | 256 | (1024) | 256 | 768 | 256 | — | — |
| no tune (control) | 1024 | (1024) | 1024 | 0 | 1024 | — | — |

- Peak usage does not depend on `p`: the pool cap does not limit how much the memstore allocates.
- Retained usage after put-back follows `p`: about `min(n, p x 1024) x 0.25 MiB`.

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| poolSize = mapped = min(n, maxCount) and retainedMiB ≈ poolSize x 0.25 for every p | Claim confirmed: the retained pool heap is capped by the key and follows it |
| poolSize or mapped > maxCount for any p | Claim wrong: the pool keeps more than the key allows |
| retainedMiB about the same (≈256 or ≈384) for all p, while poolSize differs | The pool counters follow the key but memory does not. Something else holds the chunks (claim wrong for memory) |
| fromPool = min(n, maxCount) and rejected = 0 for fixed maxCount | Line 369 enforces the cap and line 392 never binds at fixed maxCount (as traced in A3.6) |
| rejected > 0 at fixed maxCount | The trace in A3.6 is wrong: line 392 binds in steady state |
| tune-down: poolSize = 256, rejected = 768 | Target line 392 enforces a lowered maxCount on in-flight chunks |
| tune-down: poolSize = 1024 | Line 392 does not enforce the tune-down: the claim is wrong for the target line |
| control n=200: poolSize = 200 | Usage follows the workload when below the cap, so the flat values above come from the cap |
| peakMiB not ≈ 384, or retainedMiB noise > ±16 MiB | Measurement unreliable (GC or heap noise). Rely on the counters, or rerun with `-Dsurefire.Xmx=1g` |

**B2h. Controls.**
- p = 0.0 shows that the retained memory comes from the pool. Without the pool, everything is garbage after put-back.
- n = 200 shows that the result is not fixed at `maxCount` regardless of workload.
- The no-tune run separates line 392 from line 454: the queue is empty at tune time, so only line 392 can reject chunks.
- A fresh `ChunkCreator` per run, not the static singleton, so no state is carried between runs.
- `indexChunkSizePercentage = 0` removes the 0.9 split, which keeps the numbers exact.

### B3. Cluster tier

**B3a. Environment and build.**
- One Linux host with at least 8 GB RAM and at least 15 GB free on a local disk. JDK 8 (or 11 to run).
- Build the distribution:
  ```
  BUILD=/mydata/$USER-chunkpool-build; mkdir -p $BUILD
  rsync -a ~/hbase-2.6.7/ $BUILD/hbase-src/ && cd $BUILD/hbase-src
  mvn clean install -DskipTests -Dhadoop.profile=3.0
  mvn package assembly:single -DskipTests -Dhadoop.profile=3.0
  RUN=/mydata/$USER-chunkpool-run; mkdir -p $RUN
  tar xzf hbase-assembly/target/hbase-2.6.7-bin.tar.gz -C $RUN
  HB=$RUN/hbase-2.6.7
  ```
- Mode: pseudo-distributed on the local filesystem. There are three JVMs: HBase-managed ZooKeeper, HMaster, and one HRegionServer (the measured process). Each is started with `hbase-daemon.sh`, so no SSH is needed.
- `$HB/conf/hbase-env.sh` (append):
  ```
  export JAVA_HOME=<jdk8 home>
  export HBASE_MANAGES_ZK=true
  export HBASE_HEAPSIZE=1G
  export HBASE_REGIONSERVER_OPTS="$HBASE_REGIONSERVER_OPTS -Xms2g -Xmx2g -XX:+UseG1GC"
  export HBASE_LOG_DIR=$RUN/logs
  export HBASE_PID_DIR=$RUN/pids
  ```
  The `-Xmx2g` comes after `-Xmx1G` on the RS command line, so it wins.
- `$HB/conf/log4j2.properties` (append), so the pool statistics thread logs:
  ```
  logger.chunkcreator.name = org.apache.hadoop.hbase.regionserver.ChunkCreator
  logger.chunkcreator.level = DEBUG
  ```
- `$HB/conf/hbase-site.xml` (replace the content; `P` is the knob):
  ```xml
  <configuration>
    <property><name>hbase.cluster.distributed</name><value>true</value></property>
    <property><name>hbase.rootdir</name><value>file:///mydata/USER-chunkpool-run/data/hbase</value></property>
    <property><name>hbase.wal.dir</name><value>file:///mydata/USER-chunkpool-run/data/wal</value></property>
    <property><name>hbase.tmp.dir</name><value>/mydata/USER-chunkpool-run/tmp</value></property>
    <property><name>hbase.zookeeper.property.dataDir</name><value>/mydata/USER-chunkpool-run/zk</value></property>
    <property><name>hbase.unsafe.stream.capability.enforce</name><value>false</value></property>
    <property><name>hbase.hregion.memstore.mslab.enabled</name><value>true</value></property>
    <property><name>hbase.hregion.memstore.chunkpool.maxsize</name><value>P</value></property>
    <property><name>hbase.hregion.memstore.chunkpool.initialsize</name><value>0.0</value></property>
    <property><name>hbase.regionserver.global.memstore.size</name><value>0.4</value></property>
    <property><name>hbase.hregion.memstore.flush.size</name><value>536870912</value></property>
    <property><name>hbase.regionserver.optionalcacheflushinterval</name><value>0</value></property>
  </configuration>
  ```
  Replace `USER` with the real user name. Leave the heap-tuner ranges unset, so the tuner is off and `maxCount` is fixed.
- Data and logs all go under `$RUN`, on local disk.

**B3b. Knobs.**
- `hbase.hregion.memstore.chunkpool.maxsize` P ∈ {1.0, 0.5, 0.25, 0.1, 0.0}, set in `hbase-site.xml`. Each value needs a **full restart** of the RegionServer; the procedure restarts everything, from clean data.
- Expected data-pool `maxCount = floor(0.4 x 2147483648 x 0.9 x P / 2097152)`: 368, 184, 92, 36, and no pool. Always use the number in the INFO log line. G1 reports the full `-Xmx` as the max heap; another collector may report less.
- 1.0 is above the workload, so the cap does not bind there. 0.5, 0.25 and 0.1 are below it, so it binds. 0.0 means no pool.

**B3c. Workload.**
- Command:
  ```
  $HB/bin/hbase pe --nomapred --presplit=8 --rows=125000 --valueSize=1000 --writeToWAL=false --table=ChunkPoolT sequentialWrite 4
  ```
  This writes 500,000 rows of about 1,050 B serialized cells (26 B row key, `info0:0`, 1000 B value), about 526 MB of cell data. That needs roughly C ≈ 251 full 2 MiB chunks plus one partial chunk per region, so C ≈ 255–270.
- The 8 regions get about 66 MB each, below the 512 MiB per-region flush size.
- The total memstore heap is about 526 MB plus per-cell overhead (≤ 80 MB), which stays below the global low mark of 0.95 x 0.4 x 2 GiB ≈ 816 MB. So no flush happens before the manual one.
- `--writeToWAL=false` avoids WAL-roll flushes and WAL disk.
- C > `maxCount` for P ≤ 0.5, and C < `maxCount` for P = 1.0.
- Small-workload control at P = 0.1: `--rows=12500` (50,000 rows, C ≈ 25–35 < 36).
- Duration: about 2 min to write. Plus at most 5 min waiting for the DEBUG statistics line.

**B3d. Observables and instruments.**
- `RSPID=$(jps | awk '/HRegionServer/{print $1}')`.
- Live chunk objects and bytes: `jcmd $RSPID GC.class_histogram`. This forces a full GC and so lists live objects only. Take:
  - the `org.apache.hadoop.hbase.regionserver.OnheapChunk` instance count, i.e. the live chunks;
  - the `[B` total bytes, which includes the chunks' 2 MiB arrays.
- Heap after that GC: `jstat -gc $RSPID`. Used = S0U+S1U+EU+OU, in KB.
- Memstore size: `curl -s 'http://localhost:16030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=Server' | grep -E '"memStoreSize"|"memStoreHeapSize"|"flushQueueLength"'`.
- Pool configuration: `grep 'Allocating data MemStoreChunkPool' $RUN/logs/hbase-*-regionserver-*.log` gives `maxCount` M.
- Pool state (the operand itself): the DEBUG line `data stats (chunk size=2097152): current pool size=X, created chunk count=Y, reused chunk count=Z`. It is logged every 300 s from pool creation (ChunkCreator.java:325, 347, 417-421). X is `reclaimedChunks.size()`; Y is `chunkCount`.
- What cannot be observed directly: which live `OnheapChunk`s are pooled versus on-demand. Read it from X and Y, and from the count dropping after flush. The `[B` bytes also include block-cache blocks, RPC buffers and so on (baseline subtracted).

**B3e. Procedure.** For each P in order 1.0, 0.5, 0.25, 0.1, 0.0, then the small-workload control:
1. Make sure no earlier run is left: `rm -rf $RUN/data $RUN/zk $RUN/tmp`. Write `hbase-site.xml` with P. Check the ports are free: `ss -ltn | grep -E ':(2181|16000|16010|16020|16030) '` should print nothing.
2. Start the daemons:
   ```
   $HB/bin/hbase-daemon.sh start zookeeper
   $HB/bin/hbase-daemon.sh start master
   $HB/bin/hbase-daemon.sh start regionserver
   ```
   Wait until `echo status | $HB/bin/hbase shell -n` reports `1 active master … 1 servers`.
3. Record M from the INFO line. Record the baseline B0: the OnheapChunk count and `[B` bytes from `jcmd $RSPID GC.class_histogram | grep -E 'regionserver\.OnheapChunk$|\[B$'`.
4. Run the workload (B3c).
5. Before the flush, read memStoreSize/flushQueueLength from `/jmx` (expect about 0.5–0.6 GB, and no flushes in the RS log `grep -c 'Flushed memstore' ...`). Take the histogram, giving C' = OnheapChunk count − B0.
6. Flush: `echo "flush 'ChunkPoolT'" | $HB/bin/hbase shell -n`. Poll `/jmx` until memStoreSize < 1 MB.
7. After the flush, take the histogram again (R = OnheapChunk count − B0, plus `[B` bytes) and `jstat -gc $RSPID`. Repeat once after 60 s.
8. Wait for the next `data stats` DEBUG line (at most 300 s) and record X and Y.
9. Optional second round: run the workload again with `--presplit` omitted (table exists), flush, and repeat steps 7–8. Y must not grow past M.
10. Stop and clean up:
    ```
    echo "disable 'ChunkPoolT'; drop 'ChunkPoolT'" | $HB/bin/hbase shell -n
    $HB/bin/hbase-daemon.sh stop regionserver
    $HB/bin/hbase-daemon.sh stop master
    $HB/bin/hbase-daemon.sh stop zookeeper
    ```
    `jps` must show no `HRegionServer`, `HMaster` or `HQuorumPeer`.

**B3f. Predictions.**
Written before any run. C' ≈ 255–270, the same for all P; let C denote the measured C'.

| P | M (log) | C' before flush | R after flush | retained chunk heap ≈ R x 2 MiB | X (pool size) | Y (created) |
|---|---|---|---|---|---|---|
| 1.0 | 368 | ≈C | ≈C (cap not binding) | ≈510–540 MiB | ≈C | ≈C |
| 0.5 | 184 | ≈C | 184 (±2) | ≈368 MiB | 184 | 184 |
| 0.25 | 92 | ≈C | 92 (±2) | ≈184 MiB | 92 | 92 |
| 0.1 | 36 | ≈C | 36 (±2) | ≈72 MiB | 36 | 36 |
| 0.0 | no pool line | ≈C | ≈0 (±2) | ≈0 | no stats line | — |
| 0.1, rows=12500 (control) | 36 | ≈25–35 | ≈C' | ≈50–70 MiB | ≈C' | ≈C' |

- The ±2 allows for hbase:meta and namespace memstore chunks.
- Post-GC heap used (jstat) after the flush should fall with P, in step with R x 2 MiB (±50 MiB for other heap).
- The claim is wrong if R > M + 2 at any P, or if R is about the same at P = 0.5, 0.25 and 0.1.

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| R ≈ min(C, M) at every P; X = R; Y ≤ M; post-GC heap falls with P | Claim confirmed: the key caps the heap the pool keeps |
| R > M + 2 at a binding P (0.5/0.25/0.1), or X > M | Claim wrong: more chunks are kept than the cap allows |
| R ≈ C at every P (no drop) | The key does not govern retention (claim wrong), or chunks are held elsewhere, e.g. an open scanner keeps the LAB refcount (check `/jmx` and rerun after 60 s) |
| R drops to ≈ 0 at every P | Pooled chunks are not kept: the pool or MSLAB is inactive (check the INFO line and `hbase.hregion.memstore.mslab.enabled`) |
| P=1.0 R ≈ C, and the control R ≈ C' < M | Positive control: retention follows the workload when the cap does not bind |
| C' much lower than predicted, or flushes logged before step 6 | Workload did not reach the cap. Recheck the global-low-mark arithmetic or increase heap; result not confirmed |
| P=0.0 R ≈ 0 | Negative control: what is retained is the pool |

**B3h. Controls.**
- P = 0.0: no pool, so nothing should be retained after the flush.
- P = 1.0 and the small-workload run at 0.1 (cap not binding): retention moves with the workload.
- Baseline B0 is subtracted.
- The flush is confirmed by `memStoreSize ≈ 0` before reading, so on-demand chunks are garbage and the GC triggered by `GC.class_histogram` collects them.
- The tuner is off, which is confirmed by `tuneOn=false` in the RS log (HeapMemoryManager.java:202), so M is fixed.
- WAL is off and the periodic flush is disabled, so flushes happen only on demand.
- The same JVM flags are used for every P, with a fresh start and clean data per P.
- The target line's tune-down role (A3.6) is covered in B2 only, because the default tuner cannot be driven to a predictable decrease from outside.

**B4. Risks and cleanup.**
- Disk: B2 builds about 2–3 GB under `$WORK`. B3 builds about 3–4 GB under `$BUILD`, plus about 0.6 GB of HFiles per run under `$RUN/data`, which is wiped per P.
- Never point any directory at NFS or shared storage, and never build inside `~/hbase-2.6.7`.
- Memory: B3 uses RS 2 GiB, Master 1 GiB, ZK 1 GiB, plus the PE client (default heap) — under 6 GB in total.
- Ports: 2181, 16000, 16010, 16020 and 16030. Check them first. If any is taken, set `hbase.zookeeper.property.clientPort`, `hbase.master.port`, `hbase.master.info.port`, `hbase.regionserver.port` and `hbase.regionserver.info.port` to free values, and adjust the `/jmx` URL.
- Cleanup: stop all three daemons (B3e step 10), check with `jps`, then `kill <pid>` any leftover `HRegionServer`/`HMaster`/`HQuorumPeer`/`PerformanceEvaluation`. Then `rm -rf $RUN $BUILD $WORK`.
- The surefire JVM exits on its own; check `jps` for stray `surefirebooter` processes.

## C. Sources read

hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/ChunkCreator.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MemStoreLAB.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MemStoreLABImpl.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/Chunk.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/OnheapChunk.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegionServer.java (1790-1840, 2345-2362)
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HeapMemoryManager.java (50-230, 395-415, 565-575)
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RegionServerAccounting.java (159-210)
hbase-server/src/main/java/org/apache/hadoop/hbase/io/util/MemorySizeUtil.java (39-55, 200-262)
hbase-server/src/main/java/org/apache/hadoop/hbase/master/HMaster.java (940-960)
hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/TestMemStoreChunkPool.java
hbase-hadoop-compat/src/main/java/org/apache/hadoop/hbase/regionserver/MetricsRegionServerSource.java (metric names)
hbase-mapreduce/src/test/java/org/apache/hadoop/hbase/PerformanceEvaluation.java (options, write path)
hbase-common/src/main/resources/hbase-default.xml (memstore and MSLAB entries)
hbase-server/pom.xml, pom.xml (test dependencies, surefire argLine), hbase-assembly/pom.xml, hbase-assembly/src/main/assembly/components.xml
bin/hbase (pe command), conf/hbase-env.sh, conf/hbase-site.xml, conf/log4j2.properties
RELEASENOTES.md (HBASE-15513 entry)

## D. Stage-4 feedback

none yet

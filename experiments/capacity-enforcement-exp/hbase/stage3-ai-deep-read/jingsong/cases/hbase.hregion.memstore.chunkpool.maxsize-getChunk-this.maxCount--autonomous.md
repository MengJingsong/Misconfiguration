# hbase.hregion.memstore.chunkpool.maxsize — verification solution  <!-- file: cases/hbase.hregion.memstore.chunkpool.maxsize-getChunk-this.maxCount--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | given target: [`ChunkCreator.java:335`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/ChunkCreator.java#L335) (`this.maxCount = maxCount;` in the `MemStoreChunkPool` constructor; an assignment, not an if statement). The check that enforces the value it stores, used for the name: [`ChunkCreator.java:369`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/ChunkCreator.java#L369) `if (created < this.maxCount)` in `MemStoreChunkPool.getChunk()`; second consumer [`ChunkCreator.java:391-392`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/ChunkCreator.java#L391-L392) in `putbackChunks(Chunk)` |
| Pinned source | `rel/2.6.7` |
| Session / date | autonomous agent, 2026-12-07 |
| Estimate | `positive`: `maxCount = (int)(globalMemStoreSize * poolSizePercentage / chunkSize)` caps how many chunks the MSLAB pool ever creates (`chunkCount <= maxCount`), and the pool is the only thing that keeps MSLAB chunks alive after a flush, so the RegionServer heap pinned by retired memstore chunks is bounded by about `maxCount x chunkSize`. It does **not** cap total memstore chunk memory (chunks beyond `maxCount` are made on demand on heap), and a heap-tuner decrease does not release memory (see A3). |
| Ground | — |

## A. Constraint trace

**A1. The constraint.**
- Name: `hbase.hregion.memstore.chunkpool.maxsize` (configuration key), declared as
  `MemStoreLAB.CHUNK_POOL_MAXSIZE_KEY` at
  [`MemStoreLAB.java:62`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MemStoreLAB.java#L62).
  Default constant `POOL_MAX_SIZE_DEFAULT = 1.0f` at `MemStoreLAB.java:64`. The key has **no entry** in
  `hbase-common/src/main/resources/hbase-default.xml` (grep finds no `chunkpool`), so the Java default 1.0 wins.
- Unit: a fraction (0.0–1.0) of the global memstore size. Values `<= 0` disable the pool
  (`ChunkCreator.java:471-474`); values `> 1.0` throw `IllegalArgumentException` and abort RegionServer start
  (`ChunkCreator.java:478-481`).
- The limit at the check, `maxCount`, is **derived from several sources** (`ChunkCreator.java:482`):
  `maxCount = (int)(globalMemStoreSize * poolSizePercentage / chunkSize)`, where for the data pool
  `poolSizePercentage = (1 - indexChunkSizePercentage) * chunkpool.maxsize` (`ChunkCreator.java:95-97`) and for the
  index pool `indexChunkSizePercentage * chunkpool.maxsize` with chunk size `indexChunkSizePercentage * chunkSize`
  (`ChunkCreator.java:101-104`). The other sources:
  - `globalMemStoreSize`: `MemorySizeUtil.getGlobalMemStoreSize` (`MemorySizeUtil.java:232-267`) =
    `hbase.regionserver.global.memstore.size` (default 0.4) x `MemoryMXBean` heap max, or, when
    `hbase.regionserver.offheap.global.memstore.size` (MB) > 0 and MSLAB is on, that off-heap size.
  - `hbase.hregion.memstore.mslab.chunksize` (`MemStoreLAB.java:53-54`, default 2097152 B; hbase-default.xml agrees).
  - `hbase.hregion.memstore.mslab.indexchunksize.percent` (`MemStoreLAB.java:55-56`, default 0.1).
  - `hbase.hregion.memstore.chunkpool.initialsize` (`MemStoreLAB.java:63,65`, default 0.0): number of chunks
    pre-allocated at construction, `initialCount = initialCountPercentage * maxCount` (`ChunkCreator.java:487`).
  - In off-heap memstore mode the key is **ignored**: `poolSizePercentage` is forced to 1.0
    (`HRegionServer.java:1813-1815`), so there the off-heap key is the knob.
- Set in `hbase-site.xml` of the RegionServer (also read by HMaster, which extends `HRegionServer`, `HMaster.java:291`,
  and builds its own pool for the master local region, `HMaster.java:954`). Read once in
  `HRegionServer.initializeMemStoreChunkCreator()` (`HRegionServer.java:1804-1825`), called at RS start
  (`HRegionServer.java:2359`); `ChunkCreator.initialize` is a singleton and returns the existing instance on any
  later call (`ChunkCreator.java:123-125`). **A change needs a RegionServer restart**; `update_config` has no effect.
- `maxCount` can later be changed in-process only by the heap memory tuner
  (`ChunkCreator.java:430-461`), which is off by default (`HeapMemoryManager.java:131-198`: tuning is enabled only
  when the memstore/block-cache min/max range keys differ from the fixed percentages).

**A2. What it caps.** RegionServer **JVM heap** (on-heap memstore mode, the default): the number of MSLAB data
chunks (2 MiB `byte[]`-backed `HeapByteBuffer`s, `OnheapChunk.java:39-44`) the pool creates and keeps. The quantity
compared at the check is `chunkCount` (chunks the pool has created, `ChunkCreator.java:326,368-371`); at putback the
quantity is `reclaimedChunks.size()` (chunks held idle in the pool, `ChunkCreator.java:391`). Since a pooled chunk
stays referenced by `reclaimedChunks` and `chunkIdMap` after its memstore is flushed, `maxCount x chunkSize` bounds
the heap the pool pins between flushes (with defaults up to 0.9 x 0.4 x heap for the data pool). In off-heap mode the
same `maxCount` bounds the direct memory of memstore chunks (pool chunks are the only `OffheapChunk`s,
`ChunkCreator.java:241-246`), but there `maxCount` does not follow this key (A1).

**A3. Mechanism.**
1. RS start: `initializeMemStoreChunkCreator` reads the key and calls `ChunkCreator.initialize`
   (`HRegionServer.java:1804-1825`) → `initializePools` → `initializePool` computes `maxCount`
   (`ChunkCreator.java:482`) and constructs `MemStoreChunkPool`, which stores it at
   [`ChunkCreator.java:335`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/ChunkCreator.java#L335)
   and eagerly creates `initialCount` chunks (`ChunkCreator.java:338-343`). A log line at INFO prints
   `Allocating data MemStoreChunkPool with chunk size 2 MB, max count N, initial count M` (`ChunkCreator.java:488-489`).
2. Write path: a cell of size <= `hbase.hregion.memstore.mslab.max.allocation` (256 KiB) is copied into the current
   chunk of the store's `MemStoreLABImpl` (`MemStoreLABImpl.java:182-211`); when it is full a new chunk comes from
   `ChunkCreator.getChunk()` (`MemStoreLABImpl.java:319-347`) → `getChunk(type, size)` (`ChunkCreator.java:177-209`)
   → `pool.getChunk()` (`ChunkCreator.java:360-380`).
3. The check: `pool.getChunk()` first reuses an idle chunk from `reclaimedChunks`; if none, it creates a new pool
   chunk only while
   [`if (created < this.maxCount)`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/ChunkCreator.java#L369)
   holds (CAS on `chunkCount`, `ChunkCreator.java:369-372`). Outcomes: below the limit → a pool chunk
   (`fromPool=true`, `createChunk(true, …)`, `ChunkCreator.java:273-278`); at the limit → returns `null`, and the
   caller creates an **on-demand on-heap chunk** (`fromPool=false`, `ChunkCreator.java:201-203`). Writes never fail
   or block because of this limit.
4. Flush: when the snapshot's `MemStoreLABImpl` is closed and no scanner holds it (`MemStoreLABImpl.java:263-299`),
   `ChunkCreator.putbackChunks(Set)` (`ChunkCreator.java:594-622`) puts pool chunks back into `reclaimedChunks` while
   `toAdd = maxCount - reclaimedChunks.size() > 0` (`ChunkCreator.java:391-393`); non-pool chunks (and any pool chunk
   over the limit) are removed from `chunkIdMap` (`ChunkCreator.java:397, 615`) and become garbage.
5. Net effect: chunks alive after a full flush = idle pool chunks <= `chunkCount` <= `maxCount`.

Bypasses / overshoots:
- **Total memstore chunk memory is not capped** by this limit: on-demand chunks past `maxCount` are unbounded here
  (they are bounded only by the global memstore flush/block limits). In off-heap mode the overflow chunks are on heap
  (`ChunkCreator.java:241-246`).
- Jumbo chunks (`getJumboChunk`, `ChunkCreator.java:217-228`) and cells > `max.allocation` (not copied into MSLAB,
  `MemStoreLABImpl.java:187-189`) never use the pool.
- **Tuner decrease leaks**: `onHeapMemoryTune` with a smaller size polls chunks out of `reclaimedChunks`
  (`ChunkCreator.java:452-457`) but leaves them in `chunkIdMap` (`ChunkCreator.java:73, 267`) and does not decrement
  `chunkCount`; the polled chunks stay strongly reachable until RS restart, so retained heap stays at the old
  `maxCount x chunkSize`, above the new cap. Only with the (non-default) heap tuner on.
- Release is delayed while scanners hold a snapshot's MSLAB (ref count, `MemStoreLABImpl.java:263-299`).
- `initialsize > 0` allocates `initialCount` chunks at startup regardless of load (`ChunkCreator.java:338-342`).
- Float arithmetic and `(int)` truncation at `ChunkCreator.java:482` round `maxCount` down.
- HMaster holds its own `ChunkCreator` in its own JVM (in standalone mode the singleton is shared with the RS).

**A4. Other consumers.** Of RS heap outside this control: the active memstores themselves (cells, skip-list index,
on-demand chunks; governed by `hbase.regionserver.global.memstore.size` and flush sizes), the on-heap block cache
(`hfile.block.cache.size`), RPC buffers and call queues, scanner results, the index-chunk pool (only used by
CompactingMemStore with CellChunkMap; default `hbase.hregion.compacting.memstore.type=NONE`,
`CompactingMemStore.java:54-57`, so unused in the default setup).

**A5. Evidence beyond the source.**
- HBASE-8163 "MemStoreChunkPool: An improvement for JAVA GC when using MSLAB" (fixed 0.95.0/0.98.0): introduces the
  pool and `hbase.hregion.memstore.chunkpool.maxsize` as a fraction of the global memstore size, then off by default
  (the 2.6.7 default is 1.0, `MemStoreLAB.java:64`): https://issues.apache.org/jira/browse/HBASE-8163
- Existing test `hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/TestMemStoreChunkPool.java`
  (constructs a `ChunkCreator` with `chunkpool.maxsize` 0.2 and checks reuse; used here as the pattern for B2).

## B. Verification solution

**B1. Claim under test.** In the default on-heap memstore mode, after a write load that needs more MSLAB chunks
than `maxCount` and a full flush, the RegionServer keeps alive at most `maxCount` data chunks
(`maxCount ~= floor(0.9 x chunkpool.maxsize x globalMemStoreSize / chunkSize)`), i.e. the heap retained by
memstore chunks after flush is `~= min(chunksUsed, maxCount) x chunkSize`, and it does not grow over repeated
write/flush cycles. The claim is wrong if retained chunks/heap exceed `maxCount x chunkSize` (beyond a few chunks of
other regions) or do not change with the key.

### B2. Unit tier

**B2a. Environment and build.** JDK 8, Maven 3.5+. Copy the tree to local disk first:
`rsync -a ~/hbase-2.6.7/ $RUN/src/` (`RUN` = a local scratch directory with >= 30 GB free, e.g. `/mydata/$USER/chunkpool`).
Build: `cd $RUN/src && mvn -pl hbase-server -am install -DskipTests -Dhadoop.profile=3.0`.
Test source: `hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/TestChunkPoolMaxSizeCap.java`
(same package, so the package-private `ChunkCreator` constructor and helpers are reachable). JVM options: the pom's
surefire default `-Xmx2200m` (`pom.xml:728,739`); no change needed.

**B2b. Knobs.** `poolSizePercentage` passed to `new ChunkCreator(...)` (the value `HRegionServer` passes from
`hbase.hregion.memstore.chunkpool.maxsize`), values `0.0, 0.1, 0.5, 1.0`: 0 disables the pool (control), 0.1 and
0.5 make the cap bind, 1.0 is the default. Fixed: `chunkSize = 1 MiB`, `globalMemStoreSize = 128 MiB`, offheap
false, initial 0, heap manager null, index percent 0.1. Each value uses a fresh `ChunkCreator` instance (not the
singleton).

**B2c. Workload.** Take `K = 200` data chunks with `getChunk()` and hold them (200 MiB live), then return all with
`putbackChunks(ids)`; repeat once (round 2). `maxCount` (data pool) =
`(int)(134217728 x 0.9p / 1048576)`: p=0.1 → 11 (11.52), p=0.5 → 57 (57.6), p=1.0 → 115 (115.2). K=200 exceeds
every `maxCount`, so the check's false branch is exercised at all p > 0.
Probe (p = 1.0 only, after round 2): call `onHeapMemoryTune(64 MiB, 0)` on the data pool (new max
`(int)(67108864 x 0.9 / 1048576)` = 57) to test the tuner-decrease path.

**B2d. Observables and instruments.** Per p: `getMaxCount()`; `chunkCount` of the data pool (the check's operand;
private `AtomicLong`, read by reflection); number of returned chunks with `isFromPool()`;
`numberOfMappedChunks()` (strongly held chunks); `getPoolSize()` (`reclaimedChunks.size()`); heap used after
`System.gc()` x3 (`MemoryMXBean.getHeapMemoryUsage().getUsed()`), as a delta to a baseline taken before the
`ChunkCreator` is built. Heap is approximate (GC timing), chunk counts are exact.

```java
package org.apache.hadoop.hbase.regionserver;

import java.lang.management.ManagementFactory;
import java.lang.reflect.Field;
import java.util.*;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.atomic.AtomicLong;
import org.apache.hadoop.hbase.testclassification.RegionServerTests;
import org.apache.hadoop.hbase.testclassification.SmallTests;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

@Tag(RegionServerTests.TAG)
@Tag(SmallTests.TAG)
public class TestChunkPoolMaxSizeCap {
  static final int CHUNK = 1024 * 1024;
  static final long GLOBAL = 128L * 1024 * 1024;
  static final int K = 200;

  static long usedAfterGc() throws Exception {
    for (int i = 0; i < 3; i++) { System.gc(); Thread.sleep(300); }
    return ManagementFactory.getMemoryMXBean().getHeapMemoryUsage().getUsed();
  }
  static Object field(Object o, Class<?> c, String n) throws Exception {
    Field f = c.getDeclaredField(n); f.setAccessible(true); return f.get(o);
  }
  static long created(ChunkCreator cc) throws Exception {
    Object pool = field(cc, ChunkCreator.class, "dataChunksPool");
    return pool == null ? 0 : ((AtomicLong) field(pool, pool.getClass(), "chunkCount")).get();
  }
  static void report(String tag, float p, ChunkCreator cc, int fromPool, long base) throws Exception {
    System.out.printf("CAP %s p=%.1f maxCount=%d created=%d fromPool=%d mapped=%d poolSize=%d heapMiB=%d%n",
      tag, p, cc.getMaxCount(), created(cc), fromPool, cc.numberOfMappedChunks(), cc.getPoolSize(),
      (usedAfterGc() - base) >> 20);
  }

  @Test
  public void capRetainedChunks() throws Exception {
    for (float p : new float[] { 0.0f, 0.1f, 0.5f, 1.0f }) {
      ChunkCreator.chunkPoolDisabled = false;
      long base = usedAfterGc();
      ChunkCreator cc = new ChunkCreator(CHUNK, false, GLOBAL, p, 0.0f, null, 0.1f);
      for (int round = 1; round <= 2; round++) {
        List<Chunk> held = new ArrayList<>(); Set<Integer> ids = new HashSet<>(); int fromPool = 0;
        for (int k = 0; k < K; k++) {
          Chunk c = cc.getChunk(); held.add(c); ids.add(c.getId()); if (c.isFromPool()) fromPool++;
        }
        report("loaded-r" + round, p, cc, fromPool, base);
        held.clear();
        cc.putbackChunks(ids);
        report("flushed-r" + round, p, cc, fromPool, base);
      }
      if (p == 1.0f) {
        HeapMemoryManager.HeapMemoryTuneObserver pool = (HeapMemoryManager.HeapMemoryTuneObserver)
          field(cc, ChunkCreator.class, "dataChunksPool");
        pool.onHeapMemoryTune(GLOBAL / 2, 0);
        report("tuned-down", p, cc, 0, base);
      }
      for (String n : new String[] { "dataChunksPool", "indexChunksPool" }) {   // release before next p
        Object pool = field(cc, ChunkCreator.class, n);
        if (pool != null) ((ScheduledExecutorService) field(pool, pool.getClass(), "scheduleThreadPool")).shutdownNow();
      }
      cc.clearChunksInPool(); cc.clearChunkIds();
    }
  }
}
```

**B2e. Procedure.**
1. Write the file above into `$RUN/src/hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/`.
2. `cd $RUN/src && mvn -pl hbase-server test -Dtest=TestChunkPoolMaxSizeCap -Dhadoop.profile=3.0`
   (if surefire filters it out by group, add `-PrunAllTests`).
3. `grep '^CAP ' hbase-server/target/surefire-reports/*TestChunkPoolMaxSizeCap-output.txt` (or the console if output
   is not redirected).

**B2f. Predictions.** (heap ±10 MiB; counts exact)

| line | p=0.0 | p=0.1 | p=0.5 | p=1.0 |
|---|---|---|---|---|
| maxCount | 0 (no pool) | 11 | 57 | 115 |
| loaded-r1: created / fromPool / mapped / heapMiB | 0 / 0 / 200 / ~200 | 11 / 11 / 200 / ~200 | 57 / 57 / 200 / ~200 | 115 / 115 / 200 / ~200 |
| flushed-r1: poolSize / mapped / heapMiB | 0 / 0 / ~0 | 11 / 11 / ~11 | 57 / 57 / ~57 | 115 / 115 / ~115 |
| loaded-r2: created / fromPool | 0 / 0 | 11 / 11 (reused) | 57 / 57 | 115 / 115 |
| flushed-r2: poolSize / mapped / heapMiB | 0 / 0 / ~0 | 11 / 11 / ~11 | 57 / 57 / ~57 | 115 / 115 / ~115 |
| tuned-down (p=1.0): maxCount / poolSize / mapped / heapMiB | | | | 57 / 57 / **115** / **~115** |

Relation: after a flush, `mapped == poolSize == created == maxCount` whenever `K > maxCount`, and heap ≈
`maxCount x 1 MiB`; `created` never exceeds `maxCount`. The tuned-down row predicts the leak (A3).

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| `created <= maxCount` and flushed `mapped`/heap ≈ `maxCount` x 1 MiB, scaling with p | Claim holds at unit level: the check bounds pool chunks and retained heap |
| `created > maxCount`, or flushed `mapped` > `maxCount` | Claim wrong: the check does not bound pool creation/retention |
| flushed heap well above `maxCount` x 1 MiB while `mapped == maxCount` | Something other than the pool retains chunks (test leak); repeat with a clean JVM before concluding |
| round 2 `created` > round 1 `created` | Cap does not hold across cycles: claim wrong |
| p=0.0 flushed heap ≈ 0 and loaded heap ≈ 200 MiB at all p | Control behaves: workload moves usage, retention is due to the pool |
| loaded heap not ≈ 200 MiB | Workload did not reach the limit; reading not conclusive |
| tuned-down `mapped` stays 115 while `maxCount`/`poolSize` drop to 57 | Confirms the tuner-decrease overshoot; if `mapped` drops to 57 the A3 leak claim is wrong |

**B2h. Controls.** p=0 (no pool) isolates pool retention; the loaded rows prove usage passes `maxCount`; counts
from `chunkIdMap` cross-check the noisy heap reading; fresh `ChunkCreator` per p and executor shutdown prevent
carry-over; round 2 checks reuse instead of growth.

### B3. Cluster tier

**B3a. Environment and build.** One Linux host, >= 10 GB free RAM, >= 30 GB free local disk under `$RUN`.
Pseudo-distributed on the local filesystem: HBase-managed ZooKeeper (`HQuorumPeer`), one `HMaster`, one
`HRegionServer`, separate JVMs. Build from the local copy:
`cd $RUN/src && mvn clean install -DskipTests -Dhadoop.profile=3.0 && mvn package assembly:single -DskipTests -Dhadoop.profile=3.0`,
then `mkdir $RUN/dist && tar xzf hbase-assembly/target/hbase-2.6.7-bin.tar.gz -C $RUN/dist`; `HB=$RUN/dist/hbase-2.6.7`.
`$HB/conf/hbase-env.sh` (append):
```
export JAVA_HOME=<jdk8 home>
export HBASE_MANAGES_ZK=true
export HBASE_LOG_DIR=$RUN/logs
export HBASE_PID_DIR=$RUN/pids
export HBASE_HEAPSIZE=1G
export HBASE_REGIONSERVER_OPTS="$HBASE_REGIONSERVER_OPTS -Xms4g -Xmx4g -XX:+UseParallelGC"
```
(`-Xmx` in `HBASE_REGIONSERVER_OPTS` comes after the `HBASE_HEAPSIZE` one and wins for the RS; master/ZK stay at 1 GB.)
`$HB/conf/hbase-site.xml`:
```xml
<property><name>hbase.cluster.distributed</name><value>true</value></property>
<property><name>hbase.rootdir</name><value>file://$RUN/hbase</value></property>
<property><name>hbase.wal.dir</name><value>file://$RUN/wal</value></property>
<property><name>hbase.tmp.dir</name><value>$RUN/tmp</value></property>
<property><name>hbase.zookeeper.property.dataDir</name><value>$RUN/zk</value></property>
<property><name>hbase.unsafe.stream.capability.enforce</name><value>false</value></property>
<property><name>hbase.hregion.memstore.chunkpool.maxsize</name><value>P</value></property>
<property><name>hbase.hregion.memstore.chunkpool.initialsize</name><value>0.0</value></property>
<property><name>hbase.hregion.memstore.mslab.enabled</name><value>true</value></property>
<property><name>hbase.hregion.compacting.memstore.type</name><value>NONE</value></property>
<property><name>hbase.regionserver.global.memstore.size</name><value>0.4</value></property>
<property><name>hbase.hregion.memstore.flush.size</name><value>4294967296</value></property>
<property><name>hbase.regionserver.maxlogs</name><value>256</value></property>
```
(write `$RUN` expanded as an absolute path). The large flush size and `maxlogs` keep the load in one memstore until
the manual flush. `$HB/conf/log4j2.properties` (append) for the pool statistics line (`ChunkCreator.java:412-421`):
```
logger.ChunkCreator.name = org.apache.hadoop.hbase.regionserver.ChunkCreator
logger.ChunkCreator.level = DEBUG
```

**B3b. Knobs.** `hbase.hregion.memstore.chunkpool.maxsize` = `0.0, 0.1, 0.5, 1.0` in `hbase-site.xml`; **full
restart** (`stop-hbase.sh` / `start-hbase.sh`) and wipe `$RUN/hbase $RUN/wal $RUN/zk $RUN/tmp` between values
(the value is read once at RS start, A1).

**B3c. Workload.** `$HB/bin/hbase pe --nomapred --rows=800000 --valueSize=1000 --autoFlush=false sequentialWrite 1`
(one client, one region of `TestTable`, family `info0`, qualifier `0`, 26-byte row keys). Cell = 8 + key
(2+26+1+5+1+8+1 = 44) + 1000 = 1052 B; per 2 MiB chunk floor(2097148/1052) = 1993 cells; chunks used
U = ceil(800000/1993) = **402** (~804 MiB), memstore data ≈ 842 MB, under the global lower mark
(0.95 x 0.4 x ~3.8–4 GiB ≈ 1.45–1.5 GiB) so no forced flush. Data-pool `maxCount` N(p) ≈ 0.9 x p x global / 2 MiB:
global ≈ 1.5–1.6 GiB → N(1.0) ≈ 690–737, N(0.5) ≈ 345–368, N(0.1) ≈ 69–73 (exact N from the RS log). So the cap binds
at 0.1 and 0.5 and not at 1.0. Then flush; then a second identical PE run (round 2, overwrites the same rows) and a
second flush. Duration ~5–15 min per value plus a 5-min wait for the stats line.

**B3d. Observables and instruments.**
- N(p): RS log `grep "Allocating data MemStoreChunkPool" $RUN/logs/*regionserver*.log`.
- Live chunk count (main reading): `jcmd $RS GC.class_histogram | grep -E 'regionserver.OnheapChunk$|HeapByteBuffer$'`
  (forces a full GC, counts live objects); `OnheapChunk` instances = chunks still referenced.
- Heap after full GC: `jcmd $RS GC.run; sleep 5; jstat -gc $RS` → used = S0U+S1U+EU+OU (KB).
- Memstore content: `curl -s http://localhost:16030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=Server`
  → `memStoreSize`, `memStoreHeapSize` (to confirm the load is in memstore before flush and ~0 after).
- Pool stats from the DEBUG line `data stats (chunk size=2097152): current pool size=X, created chunk count=Y,
  reused chunk count=Z` (every 300 s) — the check's operand `chunkCount` (Y) as seen by the daemon.
- `RS=$(jps | awk '/HRegionServer/{print $1}')`. Not directly observable: which `OnheapChunk` is pooled vs on-demand
  (only the stats line separates them).

**B3e. Procedure.** For each P in 0.0, 0.1, 0.5, 1.0:
1. Set P in `hbase-site.xml`; `rm -rf $RUN/hbase $RUN/wal $RUN/zk $RUN/tmp`; `$HB/bin/start-hbase.sh`; wait until
   `echo "status" | $HB/bin/hbase shell -n` shows 1 live server; record N(P) from the log.
2. Baseline: R0 = histogram `OnheapChunk` count, H0 = heap after GC.
3. Run PE (B3c). Record pre-flush R1, H1, `memStoreSize`; check the RS log has no `Flushing` of `TestTable` yet.
4. `echo "flush 'TestTable'" | $HB/bin/hbase shell -n`; wait until `memStoreSize` < 10 MB; record R2, H2.
5. Wait 5 min; record the DEBUG stats line (X, Y, Z).
6. Round 2: repeat PE, flush, wait; record R3 (pre-flush), R4, H4 (post-flush) and a new stats line.
7. `$HB/bin/stop-hbase.sh`; `jps` shows no `HMaster`, `HRegionServer`, `HQuorumPeer`; kill leftovers by pid.

**B3f. Predictions.** (b = R0, a few chunks of system regions; ± 5 chunks)

| P | N(P) | R1 (pre-flush) | R2 = R4 (post-flush) | H2 − H0 | stats Y (created) |
|---|---|---|---|---|---|
| 0.0 | no pool line (pool disabled log) | b + 402 | ≈ b (→ ~0 chunks retained) | ≈ 0 | n/a (no pool) |
| 0.1 | ~69–73 | b + 402 | ≈ N(0.1) | ≈ 140–146 MiB | = N(0.1) |
| 0.5 | ~345–368 | b + 402 | ≈ N(0.5) | ≈ 690–737 MiB | = N(0.5) |
| 1.0 | ~690–737 | b + 402 | ≈ b + 402 (cap not binding) | ≈ 804 MiB | ≈ 402 + b |

Relation: post-flush retained chunks = min(U + b, N(P)), in round 2 unchanged (no growth), and round 2 `reused` Z
increases by ≈ min(U, N(P)).

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| R2 ≈ min(U+b, N(P)) and H2−H0 ≈ that x 2 MiB for every P | Claim holds: the key caps heap pinned by memstore chunks after flush |
| R2 > N(P) + 5 at P = 0.1 or 0.5 | Claim wrong: retention exceeds the cap |
| R2 same for all P (≈ 402) | Claim wrong: key does not govern retention |
| R4 > R2 (round 2 grows retention) | Cap does not hold across cycles: claim wrong |
| R1 ≈ b + 402 at every P, including P = 0.0 | Positive control: the workload drives chunk usage past every cap; pre-flush usage is not capped by the pool (expected, A3) |
| R1 well below b + 402, or a flush occurred before step 4 | Limit not reached / premature flush; not conclusive, rerun with fewer rows or larger heap |
| P = 0.0: R2 ≈ b | Control: with no pool, flushed chunks are freed, so retention at P > 0 is the pool's |
| stats Y > N(P) | Check's operand exceeds limit: claim wrong |

**B3h. Controls.** P = 0.0 (no pool) as the zero-retention reference; P = 1.0 as the non-binding case (retention
follows usage, not the cap); identical heap, GC, workload and fresh data dirs per P; the `memStoreSize` metric
confirms data left the memstore; object counts (exact) cross-check heap readings; the heap tuner stays off (no
`hbase.regionserver.global.memstore.size.min.range`/`max.range` set), so `maxCount` is constant.

**B4. Risks and cleanup.** Unit: the test allocates ~200 MiB inside the 2200 MiB surefire heap; the source copy and
`target/` live under `$RUN`, never in the shared tree. Cluster: ~1–2 GB of WAL and HFiles under `$RUN`; RS 4 GB +
master 1 GB + ZK 1 GB heap; default ports 2181, 16000, 16010, 16020, 16030 must be free (else set
`hbase.zookeeper.property.clientPort`, `hbase.master.port`, `hbase.master.info.port`, `hbase.regionserver.port`,
`hbase.regionserver.info.port`). Cleanup: `$HB/bin/stop-hbase.sh`, `jps` must show no `HMaster`, `HRegionServer`,
`HQuorumPeer` (or `jps` leftovers killed by pid), then `rm -rf $RUN/hbase $RUN/wal $RUN/zk $RUN/tmp $RUN/logs $RUN/pids`.

## C. Sources read

- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/ChunkCreator.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MemStoreLAB.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MemStoreLABImpl.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/Chunk.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/OnheapChunk.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/OffheapChunk.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegionServer.java (1795-1835, 2352-2362)
- hbase-server/src/main/java/org/apache/hadoop/hbase/master/HMaster.java (291, 945-960)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HeapMemoryManager.java (53-55, 131-200, 564-566)
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/util/MemorySizeUtil.java (232-267)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/CompactingMemStore.java (54-57)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/wal/AbstractFSWAL.java (149, 383, 496)
- hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/TestMemStoreChunkPool.java
- hbase-mapreduce/src/test/java/org/apache/hadoop/hbase/PerformanceEvaluation.java (options, row/family layout)
- hbase-common/src/main/resources/hbase-default.xml
- hbase-common/src/main/java/org/apache/hadoop/hbase/util/CommonFSUtils.java (62-64)
- conf/hbase-env.sh, conf/log4j2.properties
- pom.xml (surefire settings)
- https://issues.apache.org/jira/browse/HBASE-8163

## D. Stage-4 feedback

none yet

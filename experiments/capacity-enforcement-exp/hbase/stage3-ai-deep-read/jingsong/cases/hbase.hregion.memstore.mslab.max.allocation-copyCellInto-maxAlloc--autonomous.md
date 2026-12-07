# hbase.hregion.memstore.mslab.max.allocation — verification solution  <!-- file: cases/hbase.hregion.memstore.mslab.max.allocation-copyCellInto-maxAlloc--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | [`MemStoreLABImpl.java:187`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MemStoreLABImpl.java#L187) `if (size > maxAlloc) { return null; }` in `MemStoreLABImpl.copyCellInto(Cell, int)` |
| Pinned source | `rel/2.6.7` |
| Session / date | autonomous agent, 2026-12-07 |
| Estimate | `negative`: the check only decides whether a cell is copied into a 2 MiB MSLAB chunk or kept as a separate heap copy. A cell over the limit is still stored on the RegionServer heap at full size and counted the same way, so the limit does not cap memstore memory. Total memstore memory is capped by the flush, blocking and global memstore limits. |
| Ground | The `false`/`null` outcome is a fallback, not a rejection. `Segment.maybeCloneWithAllocator` returns the original cell (`Segment.java:166-168`). `AbstractMemStore.doAdd` then deep-copies it onto the JVM heap (`AbstractMemStore.java:157-171`) and adds it to the cell set, with the same `dataSize` delta (`Segment.java:310-316`). Bytes held = N x cell size either way. Raising the limit can actually *increase* real heap, because each chunk can lose up to `maxAlloc` bytes of unused tail. |

> **Link rule.** Constraint declaration (A1) and if statement (Entry pointer, A3) are permalinks at `rel/2.6.7`.

## A. Constraint trace

**A1. The constraint.**
- **Name:** `hbase.hregion.memstore.mslab.max.allocation`.
- **Kind:** configuration key.
- **Declared at:** [`MemStoreLAB.java:57`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MemStoreLAB.java#L57) (`MAX_ALLOC_KEY`), with default `MAX_ALLOC_DEFAULT = 256 * 1024` at `MemStoreLAB.java:58`.
- **`hbase-default.xml` entry:** `hbase-common/src/main/resources/hbase-default.xml:794-800`, value `262144`. It is described as "The maximal size of one allocation in the MemStoreLAB; if the desired byte size exceeds this threshold then it will be just allocated from JVM heap rather than MemStoreLAB".
- **Unit:** bytes.
- **Default:** 262144 (256 KiB). The Java constant and the XML value agree. At runtime the XML value is loaded into the `Configuration` and is what `conf.getInt` returns.
- **Read at:** `MemStoreLABImpl.<init>` (`MemStoreLABImpl.java:102`) into the field `maxAlloc`.
- **Precondition:** `maxAlloc <= hbase.hregion.memstore.mslab.chunksize` (`MemStoreLABImpl.java:105-106`; chunk size `CHUNK_SIZE_KEY`/`CHUNK_SIZE_DEFAULT = 2048*1024`, `MemStoreLAB.java:53-54`). A larger value throws `IllegalArgumentException` when a segment's MSLAB is constructed.
- **Who reads it:** the RegionServer (and the in-process RS of standalone/MiniHBaseCluster). A new `MemStoreLABImpl` is created for every new mutable or immutable memstore segment through `MemStoreLAB.newInstance(conf)` (`MemStoreLAB.java:112-120`; `SegmentFactory.java:56,81`). It is only created when `hbase.hregion.memstore.mslab.enabled` is true (default true, `MemStoreLAB.java:49-50,122-124`).
- **Which conf it sees:** the store's configuration. `HStore` builds it as a `CompoundConfiguration` of site conf + table values + CF `CONFIGURATION` + CF values (`StoreUtils.java:173-178`, `HStore.java:262`) and passes it to the memstore (`HStore.java:380-383`; `AbstractMemStore.java:78-93`).
- **How to set it:**
  - in `hbase-site.xml` (RS restart), or
  - per column family with `CONFIGURATION => {'hbase.hregion.memstore.mslab.max.allocation' => 'N'}` on `create`/`alter`. `alter` reopens the regions, which builds a new store and memstore.
- **Not online:** `update_config` does not reach it. `HStore.onConfigurationChange` replaces only `HStore.conf`, the compaction policy and off-peak hours (`HStore.java:2195-2201`). The memstore keeps the `Configuration` it was built with (`AbstractMemStore.java:43,80`).
- **Related (not the primary):**
  - `hbase.hregion.memstore.mslab.chunksize`: chunk size and upper bound for this key. The RS-wide chunk size actually used by `ChunkCreator` comes from the RS conf (`HRegionServer.java:1818,1822`).
  - `hbase.hregion.memstore.chunkpool.maxsize`: the pool.

**A2. What it caps.**
- **What it really bounds:** the size of one *slice* bump-allocated inside an MSLAB data chunk. It does not bound the total.
- **Quantity compared:** `size = Segment.getCellLength(cell)` = `cell.getSerializedSize()` (`MemStoreLABImpl.java:183`, `Segment.java:174-176`). That is the KeyValue serialized length of one incoming cell: 4+4+key length+value length (+tags).
- **Resource nominally involved:** RegionServer memstore memory (on-heap 2 MiB `ByteBuffer.allocate` chunks, `OnheapChunk.java:39-44`; or off-heap chunks when `hbase.regionserver.offheap.global.memstore.size > 0`).
- **What the threshold changes:** only where a cell's bytes live (an MSLAB chunk vs. a separate heap `byte[]`). It does not change how many bytes the memstore holds.
- **Fragmentation bound:** it also caps per-chunk internal fragmentation. A chunk is retired when the next slice does not fit (`Chunk.java:160-162`; `MemStoreLABImpl.java:200-208`), so the unused tail of a retired chunk is below the size of the slice that failed, which is at most `maxAlloc`.

**A3. Mechanism.**
1. A write reaches `AbstractMemStore.add` → `doAdd` (`AbstractMemStore.java:140-171`) → `Segment.maybeCloneWithAllocator(cell, false)` (`Segment.java:157-169`) → `MemStoreLABImpl.copyCellInto(Cell)` (`MemStoreLABImpl.java:115-120`).
2. That method dispatches:
   - a `ByteBufferExtendedCell` (cell decoded from a direct RPC buffer) goes to `copyBBECellInto(cell, maxAlloc)`, whose twin check is at `MemStoreLABImpl.java:152`;
   - any other cell (`KeyValue`/`NoTagsKeyValue`, e.g. decoded from an on-heap RPC buffer, `KeyValueCodec.java:94-98`) goes to `copyCellInto(cell, maxAlloc)`.
3. In `copyCellInto(Cell, int)`, `size = getCellLength(cell)` (`:183`). Then the **check** [`MemStoreLABImpl.java:187`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MemStoreLABImpl.java#L187) `if (size > maxAlloc) return null;`. The operand `maxAlloc` here is the method parameter: callers pass the field `maxAlloc` (`:119`), or `dataChunkSize` from `forceCopyOfBigCellInto` (`:133`).
4. **`size <= maxAlloc`:** loop `getOrMakeChunk()` (`:319-347`, a new chunk from `ChunkCreator.getChunk()`, pooled or freshly allocated, `ChunkCreator.java:177-210`) → `Chunk.alloc(size)` (`Chunk.java:144-171`). When the slice does not fit, `tryRetireChunk` is called and the loop repeats. The cell is copied into the chunk and a `ByteBufferChunkKeyValue` is returned (`:211`, `:244-257`).
5. **`size > maxAlloc`:** returns `null`. `Segment.maybeCloneWithAllocator` returns the original cell (`Segment.java:168`). `doAdd` sees `mslabUsed == false` and calls `deepCopyIfNeeded` → `ExtendedCell.deepClone()` (`AbstractMemStore.java:158-170,207-212`), which creates a fresh heap `byte[]` of the same length. The cell is then added to the CSLM (`internalAdd`).
6. **Accounting:** `Segment.updateMetaInfo` adds `dataSize += cellSize` in both branches (`Segment.java:307-326`). `heapSizeChange` adds `cell.heapSize()` + index entry (`Segment.java:346-360`), so the counted heap is the same for both routes, about `FIXED_OVERHEAD + length` (`ByteBufferKeyValue.java:263-268`). The unused chunk tail is **not** counted anywhere.
7. **The memory actually capped:**
   - `memStoreHeapSize + offHeap > flush size` → flush request (`HRegion.java:5225-5227`);
   - `> flush size x hbase.hregion.memstore.block.multiplier` (default 4) → `RegionTooBusyException` (`HRegion.java:942, 5106-5131`);
   - RS-global `getGlobalMemStoreHeapSize() >= hbase.regionserver.global.memstore.size` → forced flushes/blocking (`RegionServerAccounting.java:159-185`).

   None of these involve `maxAlloc`.
8. **Bypasses and overshoot:**
   - **Above-limit cells are not refused.** They take the fallback path (step 5).
   - **`forceCopyOfBigCellInto`** (in-memory-compaction flattening to CellChunkMap, `CellChunkImmutableSegment.java:166,331`) uses `dataChunkSize` as the limit and puts larger cells into jumbo chunks (`MemStoreLABImpl.java:128-139,375-384`). `maxAlloc` does not apply there.
   - **Append/Increment** use `upsert`, which never uses MSLAB (`AbstractMemStore.java:174-189`).
   - **Real-heap overshoot.** With `maxAlloc >= S` for cells just over half a chunk, every 2 MiB chunk holds one cell. Real heap then reaches ~2x the counted `heapSize`, which is what the flush, blocking and global limits compare.
   - **Off-heap MSLAB mis-attribution.** A cell over `maxAlloc` stays on the JVM heap but is counted as off-heap (`Segment.java:349-353,366-374`: `onHeap = memStoreLAB.isOnHeap()` is false).

**A4. Other consumers.** The same RS heap also holds:
- block cache (`hfile.block.cache.size`);
- RPC request buffers and call queues (`hbase.ipc.server.max.callqueue.size`, `ByteBuffAllocator` pool);
- the WAL ring buffer and pending appends;
- scanner results;
- the MSLAB chunk pool. Chunks retained by the pool stay live after flush (`ChunkCreator.java:316-455`).
- the index chunks of CellChunkMap segments;
- memstores of other regions (meta, namespace, other tables).

Disk is not involved before flush. Each flushed cell is written once to the WAL and to an HFile, whichever path it took.

**A5. Evidence beyond the source.**
- `hbase-default.xml:794-800` description: "allocated from JVM heap rather than MemStoreLAB". The fallback is documented behaviour.
- Comments in the source: `AbstractMemStore.java:159-167`, citing HBASE-15180 (the deep copy of non-MSLAB cells).
- Tests: `TestMemStoreLAB.testForceCopyOfBigCellInto` (`TestMemStoreLAB.java:271-300`; HBASE-26467, HBASE-26576) and `TestHStore.testForceCloneOfBigCellForCellChunkImmutableSegment` (`TestHStore.java:2153-2200`; HBASE-27464). Both show that cells larger than `maxAlloc` are kept outside the MSLAB and are still stored.
- JIRA links (not fetched; referenced from the source only): https://issues.apache.org/jira/browse/HBASE-15180, https://issues.apache.org/jira/browse/HBASE-26467, https://issues.apache.org/jira/browse/HBASE-27464.

## B. Verification solution

**B1. Claim under test.**
1. For a fixed write workload of N cells of serialized size S, the memory the RegionServer memstore holds does **not** follow `hbase.hregion.memstore.mslab.max.allocation`. When the limit is set below S, every cell is still stored in full on the JVM heap: accounted `dataSize = N x S` is unchanged and real retained heap is ≈ N x S.
2. Raising the limit to ≥ S moves cells into 2 MiB chunks. For S just above half a chunk this *increases* real heap to ≈ N x 2 MiB, the opposite of a cap.

The claim is refuted if setting the limit below S lowers retained memory or `dataSize` (cells rejected, dropped, or not retained).

### B2. Unit tier

**B2a. Environment and build.**
- **JDK and copy:** JDK 8, Maven ≥ 3.5. Copy the tree to local disk first: `rsync -a ~/hbase-2.6.7/ $WORK/hbase-src/` with `$WORK` a local directory, e.g. `/mydata/o81`, ≥ 15 GB free.
- **Build:**
  ```
  cd $WORK/hbase-src && mvn -pl hbase-server -am install -DskipTests -Dhadoop.profile=3.0
  ```
- **New test file:** `hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/TestMslabMaxAllocBoundary.java`, in the same package so it can reach package-private `getActive()`, `MemStoreLABImpl.chunks`, `NonThreadSafeMemStoreSizing` and `ChunkCreator.numberOfMappedChunks()`.
- **Run:**
  ```
  mvn -pl hbase-server test -Dhadoop.profile=3.0 -Dtest=TestMslabMaxAllocBoundary -Dsurefire.Xmx=1g -Dsurefire.firstPartForkCount=1 -Dsurefire.secondPartForkCount=1
  ```
  Add `-DargLine=-XX:+UseSerialGC` if `System.gc()` does not compact reliably. On JDK 8 the default ParallelGC is fine.
- **JVM:** surefire forks a fresh JVM per class (`reuseForks=false`, `pom.xml:1696`), so the `ChunkCreator` singleton is first initialized by this class.

Test source (all APIs exist at the tag):
```java
package org.apache.hadoop.hbase.regionserver;

import static org.junit.jupiter.api.Assertions.*;
import java.lang.management.ManagementFactory;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.fs.Path;
import org.apache.hadoop.hbase.*;
import org.apache.hadoop.hbase.client.*;
import org.apache.hadoop.hbase.testclassification.MediumTests;
import org.apache.hadoop.hbase.util.Bytes;
import org.junit.jupiter.api.*;

@Tag(MediumTests.TAG)
public class TestMslabMaxAllocBoundary {
  static final int CHUNK = 2 * 1024 * 1024;           // 2,097,152
  static final int N = 100;
  static final int V = 1_048_543;                      // value bytes
  static final int S = 32 + V;                         // 1,048,575 serialized (4+4+key 24+V)
  static final byte[] F = Bytes.toBytes("f"), Q = Bytes.toBytes("q");

  @BeforeAll static void init() {
    // pool disabled (poolSizePercentage 0): chunks are freed when the MSLAB is closed
    ChunkCreator.initialize(CHUNK, false, 0L, 0f, 0f, null,
      MemStoreLAB.INDEX_CHUNK_SIZE_PERCENTAGE_DEFAULT);
    assertEquals(CHUNK, ChunkCreator.getInstance().getChunkSize());
  }

  static KeyValue cell(int i) {
    byte[] v = new byte[V]; v[0] = (byte) i;
    return new KeyValue(Bytes.toBytes(String.format("row-%06d", i)), F, Q, 1L, v);
  }

  static long usedAfterGc() throws InterruptedException {
    for (int k = 0; k < 3; k++) { System.gc(); Thread.sleep(200); }
    return ManagementFactory.getMemoryMXBean().getHeapMemoryUsage().getUsed();
  }

  @Test public void sweep() throws Exception {
    for (int maxAlloc : new int[] { 262144, 1048574, 1048575, 2097152 }) {
      Configuration conf = HBaseConfiguration.create();
      conf.setInt(MemStoreLAB.MAX_ALLOC_KEY, maxAlloc);
      // 1) the check itself
      MemStoreLABImpl probe = new MemStoreLABImpl(conf);
      KeyValue kv0 = cell(0);
      assertEquals(S, Segment.getCellLength(kv0));
      boolean probeNull = probe.copyCellInto(kv0) == null;
      probe.close();
      // 2) memory held by a memstore filled with N such cells
      long base = usedAfterGc();
      DefaultMemStore ms = new DefaultMemStore(conf, InnerStoreCellComparator.INNER_STORE_COMPARATOR);
      NonThreadSafeMemStoreSizing sz = new NonThreadSafeMemStoreSizing();
      for (int i = 0; i < N; i++) ms.add(cell(i), sz);
      long delta = usedAfterGc() - base;
      MemStoreLABImpl lab = (MemStoreLABImpl) ms.getActive().getMemStoreLAB();
      System.out.printf("RESULT maxAlloc=%d S=%d probeNull=%b cells=%d dataSize=%d heapSize=%d "
          + "labChunks=%d mappedChunks=%d chunkBytes=%d deltaUsedHeap=%d%n",
        maxAlloc, S, probeNull, sz.getCellsCount(), sz.getDataSize(), sz.getHeapSize(),
        lab.chunks.size(), ChunkCreator.getInstance().numberOfMappedChunks(),
        (long) lab.chunks.size() * CHUNK, delta);
      ms.getActive().close();                              // release chunks (no pool)
      ms = null;
    }
  }

  @Test public void aboveChunkSizeRejectedAtConstruction() {
    Configuration conf = HBaseConfiguration.create();
    conf.setInt(MemStoreLAB.MAX_ALLOC_KEY, 4 * CHUNK);
    assertThrows(IllegalArgumentException.class, () -> new MemStoreLABImpl(conf));
  }

  // Positive control: a cap known to bind (region blocking size = flush size x 4)
  @Test public void positiveControlBlockingMemstore() throws Exception {
    for (int maxAlloc : new int[] { 262144, 2097152 }) {
      HBaseTestingUtility util = new HBaseTestingUtility();
      Configuration conf = util.getConfiguration();
      conf.setInt(MemStoreLAB.MAX_ALLOC_KEY, maxAlloc);
      TableName tn = TableName.valueOf("pc" + maxAlloc);
      TableDescriptor td = TableDescriptorBuilder.newBuilder(tn).setMemStoreFlushSize(16L << 20)
        .setColumnFamily(ColumnFamilyDescriptorBuilder.of(F)).build();
      RegionInfo ri = RegionInfoBuilder.newBuilder(tn).build();
      HRegion r = HBaseTestingUtility.createRegionAndWAL(ri,
        util.getDataTestDir("pc" + maxAlloc), conf, td);
      int accepted = 0;
      long base = usedAfterGc();
      for (int i = 0; i < N; i++) {
        try { r.put(new Put(Bytes.toBytes(String.format("row-%06d", i))).addColumn(F, Q, 1L, new byte[V])); accepted++; }
        catch (RegionTooBusyException e) { /* cap bound */ }
      }
      long delta = usedAfterGc() - base;
      System.out.printf("CONTROL maxAlloc=%d accepted=%d dataSize=%d heapSize=%d deltaUsedHeap=%d%n",
        maxAlloc, accepted, r.getMemStoreDataSize(), r.getMemStoreHeapSize(), delta);
      HBaseTestingUtility.closeRegionAndWAL(r);
      util.cleanupTestDir();
    }
  }
}
```
If a getter name differs at compile time (e.g. `getMemStoreHeapSize`), use the `HRegion`/`Region` accessor of the same meaning. `HRegion.getMemStoreDataSize()` and `getMemStoreHeapSize()` exist on `Region`.

**B2b. Knobs.** `hbase.hregion.memstore.mslab.max.allocation` ∈ {262144 (default), 1048574 (= S-1), 1048575 (= S), 2097152 (= chunk size, the largest legal value)}. Set with `conf.setInt` on the `Configuration` passed to `MemStoreLABImpl`/`DefaultMemStore`. The pair S-1 / S brackets the `>` comparison exactly. 262144 and 2097152 are the default and the maximum. 4 x chunk (8 MiB) tests the precondition.

**B2c. Workload.**
- **Cells:** N = 100 cells of serialized size S = 1,048,575 B. Key = 2+10 (`row-%06d`)+1+1 (`f`)+1 (`q`)+8+1 = 24, plus 8 bytes of length prefixes, plus V = 1,048,543.
- **Data:** N x S = 104,857,500 B ≈ 100 MiB.
- **Reaching the limit:** with maxAlloc ≤ S-1 every cell exceeds the limit. With maxAlloc ≥ S none does.
- **Chunk packing:** chunk capacity 2,097,152 with a 4-byte header (`Chunk.java:117-121`, `ChunkCreator.SIZEOF_CHUNK_HEADER`). After one cell the offset is 1,048,579, and 1,048,579 + 1,048,575 = 2,097,154 > 2,097,152, so exactly one cell per chunk, wasting 1,048,573 B per chunk.
- **Positive control:** blocking size = 16 MiB x 4 = 67,108,864 B of counted heap. At ≈ 1,048,700 B counted per cell the 65th put is refused, so ≈ 64 puts are accepted.

**B2d. Observables and instruments.**
- **Check outcome:** the probe's return value (`null` = check true).
- **Counted sizes:** `cells`, `dataSize`, `heapSize` from `NonThreadSafeMemStoreSizing`.
- **Chunks:** `lab.chunks.size()` and `ChunkCreator.numberOfMappedChunks()` (chunk count); `chunkBytes` = chunks x 2 MiB.
- **Real heap:** `deltaUsedHeap` = live heap after full GC with the memstore reachable, minus the baseline before the fill (MemoryMXBean, after 3x `System.gc()`). This is the measured real memory.
- **Not directly observable:** per-object attribution of the delta. It also includes ~100 `KeyValue`/CSLM nodes and transient noise, a few hundred KB at most.

**B2e. Procedure.**
1. Copy the tree and build (B2a).
2. Add the test file.
3. Run the `mvn ... test` command.
4. Collect the `RESULT`/`CONTROL` lines from `hbase-server/target/surefire-reports/*TestMslabMaxAllocBoundary-output.txt`.
5. Run it 3 times and use the median `deltaUsedHeap`.
6. Remove `$WORK` afterwards if done.

**B2f. Predictions** (S = 1,048,575, N = 100):

| maxAlloc | probeNull | cells | dataSize (B) | heapSize (B) | labChunks | deltaUsedHeap |
|---|---|---|---|---|---|---|
| 262144 | true | 100 | 104,857,500 | ≈ 104.87–104.9 M | 0 | ≈ 100 MiB (105–112 MB) |
| 1048574 | true | 100 | 104,857,500 | same as above | 0 | ≈ 100 MiB |
| 1048575 | false | 100 | 104,857,500 | within 1% of above | 100 | ≈ 200 MiB (209.7–216 MB) |
| 2097152 | false | 100 | 104,857,500 | within 1% of above | 100 | ≈ 200 MiB |
| 8388608 | `IllegalArgumentException` at construction | — | — | — | — | — |

- **Control:** `accepted` ≈ 64 (63–65) for both maxAlloc values, with `dataSize` ≈ 67 MB. `deltaUsedHeap` ≈ 64–70 MB for 262144 and ≈ 128–140 MB for 2097152.
- **Relation:** `dataSize` is independent of maxAlloc. Retained heap is ≥ N x S for every value, and larger, not smaller, when maxAlloc ≥ S.

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| maxAlloc ≤ S-1: `dataSize` = 104,857,500, cells = 100, deltaUsedHeap ≈ 100 MiB; maxAlloc ≥ S: same dataSize, deltaUsedHeap ≈ 200 MiB; control accepted ≈ 64 | Claim confirmed: usage flat in the bytes stored (or inflated with a higher limit), while the blocking cap binds on the same workload |
| maxAlloc ≤ S-1 gives deltaUsedHeap ≪ N x S (e.g. < 50 MB) or cells < 100 / dataSize < N x S | Claim refuted: the check caps memory (cells dropped or not retained) |
| deltaUsedHeap scales down as maxAlloc goes down, with cells all present | Claim refuted in the sense that usage follows the knob; check whether the bytes were moved off-heap (should not be, pool/off-heap disabled) |
| probeNull does not flip between 1048574 and 1048575 | Trace wrong (size operand not S, or another path); not confirmed |
| Control `accepted` = 100 (blocking cap did not bind) or deltaUsedHeap not moving with N | Measurement invalid: not confirmed |
| maxAlloc = 8 MiB constructs without exception | A1 precondition trace wrong |

**B2h. Controls.**
- The S-1/S pair isolates the comparison itself.
- `dataSize`/`cells` show that no cell was lost.
- The chunk count shows which route was taken.
- The pool is disabled, so retained chunks are freed between iterations (`ChunkCreator.java:594-598`). Iteration order cannot leak memory into later iterations: `mappedChunks` must return to 0 after each `close()`. Add an assert or read it from the next line's baseline.
- Repeat runs (median).
- The blocking-size control shows that the same workload and instrument do register a binding cap.

### B3. Cluster tier

**B3a. Environment and build.**
- **Host:** one Linux host, ≥ 8 GB RAM, ≥ 20 GB free local disk at `$RUN` (e.g. `/mydata/o81-run`, local, not NFS). JDK 8 (or 11), Maven ≥ 3.5.
- **Build (in the local copy `$WORK/hbase-src`):**
  ```
  mvn clean install -DskipTests -Dhadoop.profile=3.0
  mvn package assembly:single -DskipTests -Dhadoop.profile=3.0
  tar xzf hbase-assembly/target/hbase-2.6.7-bin.tar.gz -C $RUN
  export HB=$RUN/hbase-2.6.7
  ```
- **Mode:** pseudo-distributed on the local filesystem: separate `HQuorumPeer`, `HMaster`, `HRegionServer` JVMs on one host.

`$HB/conf/hbase-env.sh` (append):
```
export JAVA_HOME=<jdk8 home>
export HBASE_HEAPSIZE=1g
export HBASE_REGIONSERVER_OPTS="$HBASE_REGIONSERVER_OPTS -Xms2g -Xmx2g -XX:+UseParallelGC"
export HBASE_LOG_DIR=$RUN/logs
export HBASE_PID_DIR=$RUN/pids
export HBASE_MANAGES_ZK=true
```
`$HB/conf/hbase-site.xml`:
```xml
<configuration>
  <property><name>hbase.cluster.distributed</name><value>true</value></property>
  <property><name>hbase.rootdir</name><value>file:///RUN/root</value></property>   <!-- replace RUN -->
  <property><name>hbase.wal.dir</name><value>file:///RUN/wal</value></property>
  <property><name>hbase.tmp.dir</name><value>/RUN/tmp</value></property>
  <property><name>hbase.zookeeper.property.dataDir</name><value>/RUN/zk</value></property>
  <property><name>hbase.unsafe.stream.capability.enforce</name><value>false</value></property>
  <!-- keep the whole 100 MiB load in the memstore: flush size well above it -->
  <property><name>hbase.hregion.memstore.flush.size</name><value>536870912</value></property>
  <!-- no chunk pool: chunks are freed after flush, so post-flush heap returns to baseline -->
  <property><name>hbase.hregion.memstore.chunkpool.maxsize</name><value>0.0</value></property>
  <!-- heap RPC buffers: incoming cells are NoTagsKeyValue, so the target line :187 is taken -->
  <property><name>hbase.server.allocator.pool.enabled</name><value>false</value></property>
</configuration>
```
- **Ports:** defaults (2181, 16000/16010, 16020/16030). Check they are free with `ss -ltn`.
- **Global memstore limit:** 0.4 x ~2 GiB ≈ 819 MiB (`hbase.regionserver.global.memstore.size` default 0.4), far above the counted heap (~105 MB) of this workload.

Client program `$RUN/client/MslabLoad.java`:
```java
import java.util.Arrays;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.*;
import org.apache.hadoop.hbase.client.*;
import org.apache.hadoop.hbase.util.Bytes;
public class MslabLoad {
  public static void main(String[] a) throws Exception {
    String table = a[0]; int n = Integer.parseInt(a[1]); int v = Integer.parseInt(a[2]);
    long sleepMs = a.length > 3 ? Long.parseLong(a[3]) : 0;
    Configuration conf = HBaseConfiguration.create();
    try (Connection c = ConnectionFactory.createConnection(conf);
         Table t = c.getTable(TableName.valueOf(table))) {
      byte[] f = Bytes.toBytes("f"), q = Bytes.toBytes("q");
      for (int i = 0; i < n; i++) {
        byte[] val = new byte[v]; Arrays.fill(val, (byte) (i & 0x7f));
        t.put(new Put(Bytes.toBytes(String.format("row-%06d", i))).addColumn(f, q, val));
        if (sleepMs > 0) Thread.sleep(sleepMs);
      }
    }
  }
}
```
Build it with `javac -cp "$($HB/bin/hbase classpath)" -d $RUN/client $RUN/client/MslabLoad.java`.

**B3b. Knobs.** The same four values as B2b: 262144, 1048574, 1048575, 2097152. Each is set per column family at table creation, so no restart is needed between runs:

`create 't_<X>', {NAME => 'f', CONFIGURATION => {'hbase.hregion.memstore.mslab.max.allocation' => '<X>'}}`

The CF configuration is merged into the store conf (`StoreUtils.java:177-178`) and used for each new segment's MSLAB. Confirm with `describe 't_<X>'`.

Optional extra run: set the key to 4194304 in the CF config. The region should fail to open, with `IllegalArgumentException ... must be less than hbase.hregion.memstore.mslab.chunksize` in the RS log.

**B3c. Workload.**
- **Writes:** `MslabLoad t_<X> 100 1048543 100`. That is 100 single-cell puts of S = 1,048,575 B each (same arithmetic as B2c; `Put.addColumn` without timestamp still yields an 8-byte timestamp field), with a 100 ms pause, for ≈ 10–15 s of load.
- **Totals:** 104,857,500 B of cell data per run. Counted memstore heap ≈ 105 MB < 512 MiB flush size, so no flush happens during the load.
- **Limits:** client and server `keyvalue.maxsize` (10 MiB) and `hbase.ipc.max.request.size` (256 MiB) are not hit.
- **Positive control:** table `tpc` (maxAlloc default) with `alter 'tpc', MEMSTORE_FLUSHSIZE => '16777216'`, same 100 puts.

**B3d. Observables and instruments** (RS pid: `RSPID=$(jps | awk '/HRegionServer/{print $1}')`):
- **Live heap:** JDK 8 `jmap -histo:live $RSPID | tail -n 1` (forces a full GC; total bytes); JDK 11 `jcmd $RSPID GC.class_histogram | tail -n 1`. Also record the `[B` line (byte[] bytes). Take 3 samples per point and use the median.
- **Memstore metrics:** `curl -s 'http://localhost:16030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=Server' | grep -E '"memStore(Size|HeapSize|OffHeapSize)"'`.
- **Per-region data size:** `curl -s 'http://localhost:16030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=Regions' | grep 't_<X>.*memStoreSize'`.
- **Process RSS** (secondary; Xms2g makes it coarse): `grep VmRSS /proc/$RSPID/status`.
- **Disk:** `du -sb $RUN/root/data/default/t_<X> $RUN/wal`.
- **Row count:** `count 't_<X>'` in `hbase shell`, after the measurement.
- **Not directly observable:** which byte[] are chunks and which are deep-cloned cells. The chunk count can be inferred as (Δ`[B` bytes) / 2 MiB on the MSLAB route only.
- **Control sampling:** poll `memStoreSize` of `tpc` every 0.5 s during the load: `while :; do curl -s ...; sleep 0.5; done > $RUN/pc.jmx`.

**B3e. Procedure.**
1. Build (B3a). `mkdir -p $RUN/{root,wal,tmp,zk,logs,pids,client}`. Write the configs. Compile `MslabLoad`.
2. `$HB/bin/start-hbase.sh`. Wait until `jps` shows `HQuorumPeer`, `HMaster`, `HRegionServer` and `echo status | $HB/bin/hbase shell -n` reports 1 live server.
3. For each X in 262144, 1048574, 1048575, 2097152:
   1. `create 't_X', {NAME => 'f', CONFIGURATION => {'hbase.hregion.memstore.mslab.max.allocation' => 'X'}}`, then `describe 't_X'`.
   2. Baseline: 3x live-histogram total (median) = `B0`; record the jmx memstore values.
   3. `java -cp "$RUN/client:$($HB/bin/hbase classpath)" MslabLoad t_X 100 1048543 100`.
   4. Loaded point: 3x live-histogram total (median) = `B1`; record jmx `memStoreSize`/`memStoreHeapSize`, the region's `memStoreSize`, and `[B` bytes. ΔLive = B1 − B0.
   5. `flush 't_X'`. Wait until the region's `memStoreSize` is 0. Live histogram = `B2`. Run `du -sb` on the table directory.
   6. `count 't_X'` (expect 100). Then `disable 't_X'; drop 't_X'`.
4. Positive control:
   1. `create 'tpc', 'f'` and `alter 'tpc', MEMSTORE_FLUSHSIZE => '16777216'`.
   2. Start the 0.5 s jmx poll.
   3. Run `MslabLoad tpc 100 1048543 100`.
   4. Stop the poll. Record the maximum sampled region `memStoreSize` and the number of HFiles: `ls $RUN/root/data/default/tpc/*/f | wc -l`.
   5. `count 'tpc'`, then disable and drop.
5. `$HB/bin/stop-hbase.sh` (also stops the managed ZK). Then `jps`: none of `HMaster`, `HRegionServer`, `HQuorumPeer` may remain. Otherwise `$HB/bin/hbase-daemon.sh stop <daemon>` or `kill <pid>`.
6. Clean up: `rm -rf $RUN/{root,wal,tmp,zk}` once the results are saved.

**B3f. Predictions.**

| X (maxAlloc) | region memStoreSize (dataSize) | memStoreHeapSize (RS) | ΔLive = B1 − B0 | after flush (B2 − B0) | count |
|---|---|---|---|---|---|
| 262144 | 104,857,500 B | ≈ 105 MB (+ system tables, small) | ≈ 100 MiB (95–120 MB) | < 10 MB | 100 |
| 1048574 | 104,857,500 B | ≈ 105 MB | ≈ 100 MiB (95–120 MB) | < 10 MB | 100 |
| 1048575 | 104,857,500 B | ≈ 105 MB (same within 1%) | ≈ 200 MiB (200–230 MB) | < 10 MB | 100 |
| 2097152 | 104,857,500 B | ≈ 105 MB | ≈ 200 MiB (200–230 MB) | < 10 MB | 100 |

- Store files after flush: ≈ 100 MB each run.
- Positive control: all 100 puts succeed. Sampled region `memStoreSize` never exceeds ≈ 25 MB (16 MiB flush size + a few in-flight cells). About 6 HFiles totalling ≈ 100 MB are written.
- Relation: cell data held is independent of X. Real heap is ≥ N x S at every X and about 2x at X ≥ S, so the knob never lowers memstore usage.

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| X < S: memStoreSize = 104,857,500, ΔLive ≈ 100 MiB, count = 100; X ≥ S: same memStoreSize, ΔLive ≈ 200 MiB; control memStoreSize capped ≈ 16–25 MB | Claim confirmed: usage not capped by the key (flat or inflated), while the flush-size cap binds on the same workload |
| X < S: ΔLive ≪ 100 MB, memStoreSize < N x S, or count < 100 / client errors | Claim refuted: the key caps memstore memory |
| ΔLive decreasing monotonically with X, all cells present, memStoreSize unchanged | Usage follows the knob; claim refuted (look for a different storage route) |
| ΔLive ≈ 100 MiB at every X (no 2x at X ≥ S) | MSLAB route not taken. Check `describe` shows the CF config and that `hbase.hregion.memstore.mslab.enabled` is true. Not a refutation of the negative but the route trace is unconfirmed |
| Control: memStoreSize grows to ≈ 105 MB without flushes | Control did not bind; run not conclusive |
| Puts fail with `RegionTooBusyException`/`maxsize` errors in main runs | Workload hit another limit; resize (lower N) and rerun |

**B3h. Controls.**
- **Same workload, table schema and client in every run;** only the CF configuration value changes.
- **S-1 vs S** brackets the comparison.
- **`count` and `memStoreSize`** rule out lost cells.
- **Post-flush return to baseline** shows ΔLive was memstore content (chunk pool disabled, so chunks are not retained).
- **Heap RPC allocator** pins the line-187 path. Enabling the pool would route direct-buffer cells to the identical twin check at `:152`, with the same expected outcome.
- **Big flush size** keeps flushes out of the main runs, while the 16 MiB flush-size control proves the same instruments register a binding cap.
- **Three histogram samples per point** absorb GC noise.

**B4. Risks and cleanup.**
- **Disk:** the build (~5–8 GB in `~/.m2` and `$WORK`), plus per run ≈ 100 MB WAL + ≈ 100 MB HFiles, all under `$RUN` on local disk. Nothing is written to shared storage or to the shared source tree. `hbase.tmp.dir` and the ZK data dir also go to `$RUN`.
- **Memory:** RS 2 GiB, master and ZK 1 GiB each (≈ 4 GiB total). The unit test JVM uses 1 GiB.
- **Ports:** 2181, 16000, 16010, 16020, 16030. Check that they are free first.
- **Stop:** `stop-hbase.sh`, then `jps` must show no `HMaster`/`HRegionServer`/`HQuorumPeer`. Kill any leftover MslabLoad or surefire JVM (`jps -l`).
- **Clean up:** `rm -rf $RUN/root $RUN/wal $RUN/tmp $RUN/zk` (keep `$RUN/logs` and the results). Optionally `rm -rf $WORK`.
- **Histogram pauses:** `jmap -histo:live` causes a full-GC pause, harmless here.

## C. Sources read

hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MemStoreLABImpl.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MemStoreLAB.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/AbstractMemStore.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/Segment.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/SegmentFactory.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/Chunk.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/OnheapChunk.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/ChunkCreator.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegionServer.java (initializeMemStoreChunkCreator)
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegion.java (checkResources, isFlushSize, blockingMemStoreSize, requestFlush, batchMutate)
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HStore.java (constructor conf, getMemstore, onConfigurationChange)
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/StoreUtils.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RegionServerAccounting.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/CompactingMemStore.java (type default)
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/DefaultMemStore.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/NonThreadSafeMemStoreSizing.java
hbase-server/src/main/java/org/apache/hadoop/hbase/util/TableDescriptorChecker.java
hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/TestMemStoreLAB.java
hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/TestHStore.java
hbase-server/src/test/java/org/apache/hadoop/hbase/HBaseTestingUtility.java (createRegionAndWAL)
hbase-common/src/main/java/org/apache/hadoop/hbase/codec/KeyValueCodec.java
hbase-common/src/main/java/org/apache/hadoop/hbase/codec/KeyValueCodecWithTags.java
hbase-common/src/main/java/org/apache/hadoop/hbase/ByteBufferKeyValue.java
hbase-common/src/main/java/org/apache/hadoop/hbase/KeyValue.java (constructors, size constants)
hbase-common/src/main/java/org/apache/hadoop/hbase/io/ByteBuffAllocator.java
hbase-common/src/main/java/org/apache/hadoop/hbase/HConstants.java (block multiplier)
hbase-common/src/main/resources/hbase-default.xml
hbase-hadoop-compat/src/main/java/org/apache/hadoop/hbase/regionserver/MetricsRegionServerSource.java
hbase-client/src/main/java/org/apache/hadoop/hbase/ipc/AbstractRpcClient.java (default codec)
pom.xml (surefire settings)
~/writeup-hbase/playbook-autonomous.md
~/writeup-hbase/_TEMPLATE-autonomous.md

## D. Stage-4 feedback

none yet

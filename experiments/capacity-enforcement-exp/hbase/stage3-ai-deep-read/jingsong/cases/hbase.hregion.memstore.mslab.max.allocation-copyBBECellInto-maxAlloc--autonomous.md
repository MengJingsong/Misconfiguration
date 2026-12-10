# hbase.hregion.memstore.mslab.max.allocation — verification solution  <!-- file: cases/hbase.hregion.memstore.mslab.max.allocation-copyBBECellInto-maxAlloc--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | [`MemStoreLABImpl.java:152`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MemStoreLABImpl.java#L152) `if (size > maxAlloc) { return null; }` in `MemStoreLABImpl#copyBBECellInto(ByteBufferExtendedCell, int)`; its twin for non-ByteBuffer cells is [`MemStoreLABImpl.java:187`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MemStoreLABImpl.java#L187) in `copyCellInto(Cell, int)` |
| Pinned source | `rel/2.6.7` |
| Session / date | autonomous agent, 2026-12-07 |
| Estimate | `negative`. The check is a routing threshold for one cell, not a usage cap. A cell larger than `maxAlloc` is not refused. It is deep-copied onto the general JVM heap (`AbstractMemStore.java:168-170`) instead of into a 2 MiB MSLAB chunk, and it is charged to the memstore at the same data size either way. |
| Ground | The failing branch only returns `null`, and the caller then stores the same bytes elsewhere (`Segment.java:168`, `AbstractMemStore.java:158-171`). Nothing is rejected, and no running total is compared with `maxAlloc`. Memstore memory is bounded by other keys: `hbase.hregion.memstore.flush.size`, `hbase.hregion.memstore.block.multiplier`, `hbase.regionserver.global.memstore.size` and the chunk pool size `hbase.hregion.memstore.chunkpool.maxsize`. `maxAlloc` only sets which of two heap areas holds a large cell, and it bounds the unused tail of each chunk. That tail is a second-order effect with the opposite sign: a larger `maxAlloc` allows more waste per chunk, and with the chunk pool on it keeps more heap after a flush. |

## A. Constraint trace

**A1. The constraint.**
- **Name:** `hbase.hregion.memstore.mslab.max.allocation`. This is a configuration key held in the Java constant `MemStoreLAB.MAX_ALLOC_KEY`.
- **Declared at:** [`MemStoreLAB.java:57`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MemStoreLAB.java#L57). Its default `MAX_ALLOC_DEFAULT = 256 * 1024` is on [`MemStoreLAB.java:58`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MemStoreLAB.java#L58).
- **`hbase-default.xml` entry:** `hbase-common/src/main/resources/hbase-default.xml:795-800`, value `262144`. Its description reads: "if the desired byte size exceed this threshold then it will be just allocated from JVM heap rather than MemStoreLAB".
- **Unit:** bytes, per allocation (one cell's serialized size).
- **Default:** 262144. The Java constant and the XML value are equal. The XML value is the one `conf.getInt` returns, because `HBaseConfiguration.create()` loads `hbase-default.xml`; the constant only applies when the XML is absent.
- **Read at:** `MemStoreLABImpl.java:102` (`maxAlloc = conf.getInt(MAX_ALLOC_KEY, MAX_ALLOC_DEFAULT)`), in the constructor. A new `MemStoreLABImpl` is built for every mutable segment (`SegmentFactory.java:81`, from `AbstractMemStore.resetActive()` at `AbstractMemStore.java:93`, after each snapshot or flush) and for every immutable segment built by in-memory compaction (`SegmentFactory.java:56`).
- **Which configuration it reads:** the store configuration, built at `HStore.java:262` by `StoreUtils.createStoreConfiguration`. That is site configuration plus table-descriptor values plus column-family `CONFIGURATION` values.
- **How to set it:**
  - in `hbase-site.xml` on the RegionServer, followed by a restart; or
  - per table or per column family with `alter '<t>', CONFIGURATION => {'hbase.hregion.memstore.mslab.max.allocation' => 'N'}`. The `alter` reopens the table's regions.
- **Online change:** `update_config` is not a reliable online path. The memstore keeps the configuration object it was constructed with in a `final` field (`AbstractMemStore.java:43,80`). `HStore.onConfigurationChange` (`HStore.java:2195-2201`) replaces only the store's own reference.
- **Related keys:**
  - `hbase.hregion.memstore.mslab.chunksize` (`MemStoreLAB.java:53-54`, default 2097152). The constructor enforces `maxAlloc <= chunksize` with `Preconditions.checkArgument` (`MemStoreLABImpl.java:105-106`); a larger value throws `IllegalArgumentException` when a segment is created.
  - `hbase.hregion.memstore.mslab.enabled` (`MemStoreLAB.java:49-50`, default true). When it is false, no `MemStoreLABImpl` exists and the check never runs (`MemStoreLAB.java:112-120`).
- **Process:** the RegionServer (the HMaster too, in 2.x, for any regions it hosts).

**A2. What it caps.**
- **What is compared:** the serialized size of one cell being added to a memstore (`cell.getSerializedSize()` at `MemStoreLABImpl.java:149`; `Segment.getCellLength` at `:183`) against `maxAlloc`. The key caps the size of a single slice carved from an MSLAB chunk, nothing more.
- **What it does not cap:** RegionServer heap, off-heap memory, or memstore size. A cell above the threshold uses the same number of bytes, held in a plain `byte[]` on the JVM heap rather than in a chunk.
- **Side effect:** the largest slice also bounds how much of a chunk can be left unused when the chunk is retired. This is the tail waste, which is less than the size of the cell that did not fit, so at most `maxAlloc - 1` bytes per chunk.

**A3. Mechanism.**

1. **Write path.**
   - `HRegion` → `HStore.add` → `AbstractMemStore.add` → `doAddOrUpsert` → `doAdd` (`AbstractMemStore.java:120-172`).
   - `doAdd` calls `maybeCloneWithAllocator(currentActive, cell, false)` (`:157`) → `Segment.maybeCloneWithAllocator` (`Segment.java:157-169`) → `MemStoreLABImpl.copyCellInto(Cell)` (`MemStoreLABImpl.java:115-120`).
   - That method dispatches cells from the RPC layer (ByteBuffer-backed, `ByteBufferExtendedCell`) to `copyBBECellInto(cell, maxAlloc)` and other cells to `copyCellInto(cell, maxAlloc)`.
2. **The check.** [`MemStoreLABImpl.java:152`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MemStoreLABImpl.java#L152) is `if (size > maxAlloc) return null;`. The twin is at [`MemStoreLABImpl.java:187`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MemStoreLABImpl.java#L187). The comparison is strict, so `size == maxAlloc` goes into the MSLAB.
3. **Outcome `size <= maxAlloc` (MSLAB route).**
   - The loop at `:157-175` takes the current chunk, or makes one with `getOrMakeChunk` (`:319-346`) → `ChunkCreator.getChunk()` (`ChunkCreator.java:141-207`).
   - That call takes a chunk from the pool if one is free. Otherwise it creates a pool chunk while fewer than `maxCount` exist (`ChunkCreator.java:360-382`), or else an unpooled `OnheapChunk` of `chunksize` bytes (`ChunkCreator.java:227-260`, `OnheapChunk.java:39-44`).
   - It then bump-allocates with `Chunk.alloc` (`Chunk.java:144-172`). The first 4 bytes hold the chunk id (`Chunk.java:118-120`).
   - If the cell does not fit in the remaining space, `tryRetireChunk` (`MemStoreLABImpl.java:306-314`) drops the chunk with its unused tail and the loop takes a new chunk.
   - The cell is copied in and a `ByteBufferChunkKeyValue` / `NoTagByteBufferChunkKeyValue` is returned (`:237-257`).
4. **Outcome `size > maxAlloc` (bypass route).**
   - The method returns `null`, and `Segment.maybeCloneWithAllocator` returns the original cell (`Segment.java:168`).
   - `doAdd` sees `mslabUsed == false` and calls `deepCopyIfNeeded` (`AbstractMemStore.java:168-170, 207-212`), which allocates a fresh `byte[length]` on the JVM heap and wraps it in a `KeyValue` / `NoTagsKeyValue` (`ByteBufferKeyValue.java:318-324`, `NoTagsByteBufferKeyValue.java:54-60`). The comment at `AbstractMemStore.java:159-167` names this key as one of the reasons.
   - The write succeeds. No exception is thrown, nothing is rejected, and nothing waits.
5. **Accounting.** Both routes add the same `dataSize` delta (`cellSize`, `Segment.java:307-326`).
   - For heap size, `heapSizeChange` (`Segment.java:346-361`) adds `cell.heapSize()` when the LAB is on-heap, whichever route the cell took.
   - The flush trigger compares `heapSize + offHeapSize` with `hbase.hregion.memstore.flush.size` (`HRegion.java:5225-5227`).
   - The size of a chunk and its unused tail are never charged. Only the bytes of each cell are.
6. **Paths that bypass or overshoot the threshold.**
   - `upsert` (Increment/Append with `VERSIONS => 1` upsert path) never uses the MSLAB (`AbstractMemStore.java:174-189`).
   - With in-memory compaction (`BASIC`/`EAGER`/`ADAPTIVE`; the default is `NONE`, `CompactingMemStore.java:56-57`), flattening to `CellChunkMap` force-copies big cells into the MSLAB via `forceCopyOfBigCellInto` (`MemStoreLABImpl.java:128-139`; `CellChunkImmutableSegment.java:166, 331`; HBASE-27464 test at `TestHStore.java:2149-2185`). A cell larger than a chunk then gets a dedicated jumbo chunk (`MemStoreLABImpl.java:374-384`, `ChunkCreator.java:215-226`). So on that path `maxAlloc` only delays where the cell ends up.
   - **Off-heap memstore** (`hbase.regionserver.offheap.global.memstore.size` > 0, `MemorySizeUtil.java:50-51, 232-251`): MSLAB chunks are off-heap, so `maxAlloc` decides whether a cell's bytes are off-heap (chunk) or on-heap (deep clone).
     - `heapSizeChange` and `offHeapSizeChange` (`Segment.java:346-377`) still charge the bypassed on-heap clone to the **off-heap** counter, because they look only at `memStoreLAB.isOffHeap()`.
     - So in that mode the heap used by big cells is not counted in `memStoreHeapSize`.

**A4. Other consumers.** These use the same heap, and `maxAlloc` controls none of them:
- the bypassed deep clones themselves (general JVM heap);
- chunks retained in the MSLAB chunk pool after a flush. The pool is bounded by `hbase.hregion.memstore.chunkpool.maxsize` (default 1.0 of the global memstore size; data pool `maxCount = globalMemStoreSize * 0.9 * 1.0 / chunksize`, `ChunkCreator.java:93-97, 482`; putback at `ChunkCreator.java:387-398, 593-622`);
- the memstore index (`ConcurrentSkipListMap` entries);
- the block cache;
- RPC call queues and request buffers. These are the `ByteBuffAllocator` pool, off-heap by default, which holds the request bytes until the call completes;
- the WAL's in-flight entries;
- other regions' memstores.

**A5. Evidence beyond the source.**
- `hbase-default.xml:795-800`, the key's description quoted in A1.
- Tests in the tree that show the null return and the forced copy:
  - `TestMemStoreLAB#testLABLargeAllocation` (`TestMemStoreLAB.java:129-135`): a 2 MiB cell → `copyCellInto` returns `null`.
  - `TestMemStoreLAB#testForceCopyOfBigCellInto` (`:273-300`).
  - `TestHStore#testForceCloneOfBigCellForCellChunkImmutableSegment` (`TestHStore.java:2149-2185`).
- JIRA issues referenced in comments in the pinned source; they were not opened in this session:
  - HBASE-15180 (deep copy when the MSLAB is not used, `AbstractMemStore.java:159`);
  - HBASE-20875 (`copyBBECellInto` split, `MemStoreLABImpl.java:145`);
  - HBASE-26467, HBASE-26576, HBASE-27464 (the tests above).
- No web pages were fetched.

## B. Verification solution

**B1. Claim under test.**
1. For a fixed write workload of cells larger than the threshold, memstore memory (memstore `dataSize`, and the live JVM heap the memstore retains) does not shrink as `hbase.hregion.memstore.mslab.max.allocation` is lowered below the cell size.
2. The same bytes move from MSLAB chunks to individually allocated heap arrays: live-heap usage stays within ±5 % between `maxAlloc` ≥ cell size and `maxAlloc` < cell size, while the MSLAB chunk count goes from `ceil(N / cellsPerChunk)` to 0.
3. The claim is wrong if lowering `maxAlloc` below the cell size cuts the retained heap or the memstore size by a large fraction, refuses writes, or makes usage scale with `maxAlloc`.

### B2. Unit tier

**B2a. Environment and build.**
- **Source copy:** copy the tree to local disk first: `rsync -a ~/hbase-2.6.7/ /mydata/hbase-s4/src/`. Never build in the shared copy.
- **Build:** JDK 8, Maven ≥ 3.5.0.
  ```
  cd /mydata/hbase-s4/src && mvn -pl hbase-server -am install -DskipTests -Dhadoop.profile=3.0
  ```
- **Test source:** new file `hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/TestMslabMaxAllocUsage.java` in the local copy (code in B2e). It must be in package `org.apache.hadoop.hbase.regionserver` to reach these package-private members:
  - `ChunkCreator.instance`
  - `ChunkCreator.numberOfMappedChunks()`
  - `AbstractMemStore.getActive()`
  - `Segment.getMemStoreLAB()`
  - `MemStoreLABImpl.chunks`
  - `NonThreadSafeMemStoreSizing`
- **JVM:** the project's surefire `argLine` (`pom.xml:739-743`) gives `-Xmx2200m` (`pom.xml:728`). Surefire uses `reuseForks=false` (`pom.xml:1696`), so the test class gets its own JVM and the `ChunkCreator` singleton starts clean.
- **Test framework:** JUnit 5. Tags `RegionServerTests` / `MediumTests`, as in `TestMemStoreLAB.java:59-60`.

> **A1 (stage-4 audit, 2026-12-10, before any run-1 reading) — B2a/B2e runbook.** `mvn install` from a case copy is
> not allowed on the stage-4 nodes, and one JVM for all knob values carries one arm's leftovers into the next. The unit
> tier therefore runs the B2e test body as a main class, `MslabMaxAllocProbe` (stage-4 harness), in package
> `org.apache.hadoop.hbase.regionserver`, compiled into the per-case copy's `hbase-server` test classes with
> `mvn -B -pl hbase-server test-compile -Dhadoop.profile=3.0` plus `dependency:build-classpath` (Maven online, no
> install, no `-am`). **One JVM per arm**, `java -Xms1g -Xmx1g` (Parallel GC, the JDK 8 default), each with a fresh
> `ChunkCreator` initialized exactly as in B2e (no pool). Arms (tag knob N flush): `K262144 262144 1000`,
> `K102432 102432 1000`, `K102431 102431 1000`, `K4096 4096 1000`, `KOFF off 1000`, `K4194304 4194304 1000`,
> `N500 262144 500`, `N2000 262144 2000`, `PC 4096 1000 33554432` (A3), then B2e step 4's repeat of the five knob arms
> (`R262144`, `R102432`, `R102431`, `R4096`, `ROFF`; recorded only). Cells, sizes and the add path are those of B2c/B2e.

**B2b. Knobs.** Each run sets `hbase.hregion.memstore.mslab.max.allocation` on the `Configuration` passed to `DefaultMemStore`. The cell size is S = 102,432 B (B2c).

| Value | Why | Expected route |
|---|---|---|
| `262144` | default | S ≤ maxAlloc → MSLAB |
| `102432` | = S, boundary; the check is strict `>` | MSLAB |
| `102431` | S − 1 | bypass |
| `4096` | far below | bypass |
| `off` | reference: `hbase.hregion.memstore.mslab.enabled=false`, so no LAB at all | no LAB |
| `4194304` | > chunksize | `IllegalArgumentException` from `MemStoreLABImpl.java:105` when the memstore is built |

- `ChunkCreator` is initialized with **no pool** (`poolSizePercentage = 0`, so `ChunkCreator.java:471-474` returns null). Released chunks then become garbage, and the unit tier isolates the routing effect from pool retention.
- **Positive-control knob:** cell count N ∈ {500, 1000, 2000} at `maxAlloc=262144`. Separately, a snapshot+clear (flush) after filling.

**B2c. Workload.**
- **Cells:** N = 1000 cells, each built as a `KeyValue`:
  - row `String.format("row%07d", i)` (10 B), family `f`, qualifier `q`, timestamp 1, value `new byte[102400]`;
  - wrapped as a `ByteBufferKeyValue` over a heap `ByteBuffer`, so the add path takes `copyBBECellInto` (the target line 152).
- **Cell size:**
  - Key length = 2 (row length) + 10 + 1 (family length) + 1 + 1 (qualifier) + 8 (timestamp) + 1 (type) = 24.
  - S = 4 + 4 (key/value length ints) + 24 + 102,400 = **102,432 B**. There are no tags, so `getSerializedSize()` = length.
- **Chunks:**
  - Chunk 2,097,152 B, minus a 4 B header, leaves 2,097,148 usable.
  - ⌊2,097,148 / 102,432⌋ = **20 cells per chunk**.
  - Tail waste per chunk = 2,097,148 − 20 × 102,432 = 48,508 B.
  - N = 1000 → **50 chunks = 104,857,600 B**.
- **Bypass:** 1000 × `byte[102,432]` (+16 B array header) = 102,448,000 B, plus 1000 `KeyValue` objects (~32 B each).
- **Data size:** 1000 × 102,432 = **102,432,000 B** in every case.
- Each input cell is dropped after `add`, so only the memstore's copy stays live.

**B2d. Observables and instruments.**
- **Operand vs. limit:**
  - `bbkv.getSerializedSize()` (S) is logged next to `maxAlloc`.
  - The route is observed as `((MemStoreLABImpl) ms.getActive().getMemStoreLAB()).chunks.size()` (MSLAB chunks owned by the active segment) and `ChunkCreator.getInstance().numberOfMappedChunks()` (delta).
- **Memstore accounting:** `sizing.getMemStoreSize().getDataSize()` and `.getHeapSize()`.
- **Actual heap:**
  - live heap = `MemoryMXBean.getHeapMemoryUsage().getUsed()` after three `System.gc()` calls, 200 ms apart;
  - taken before filling (baseline), after filling, and after `snapshot()`+`clearSnapshot()`.
  - Δ = reading − baseline.
- **Not observable directly:** per-object sizes, which are inferred from the arithmetic. GC noise is a few MiB, well below the ~100 MiB signal.

> **A2 (2026-12-10, before any run-1 reading) — B2d instruments.** `MemoryMXBean` used-heap after `System.gc()` counts
> TLABs/eden and objects pending finalization (stage-4 lessons of orders 3, 16, 26). Live heap is read instead with the
> shared measurement library: `jvm.py live-heap <own pid>` = `jcmd GC.class_histogram` **Total** after `GC.run` +
> `GC.run_finalization` (reachable bytes after a full GC; two readings of one state differ by ≤ 2 KB), with instance counts
> of `OnheapChunk`, `NoTagByteBufferChunkKeyValue`, `KeyValue` and `[B` (recorded). Readings: `base` (after a discarded
> warm-up arm — same knob, 40 cells, snapshot + clear, dropped — and a discarded first reading `base0`), `held` (after
> the fill), `flushed` (after `snapshot()` + `clearSnapshot()`). The configuration, the measured memstore and its
> sizing are static fields, so they are reachable at every reading. **Change to B2e:** the filed code sets `ms = null`
> before the after-flush reading, which measures a dropped memstore, not a flush; the probe keeps the memstore
> reachable after `snapshot()` + `clearSnapshot()`. The route is also read as the class of a stored cell (`cellClass`,
> recorded): `NoTagByteBufferChunkKeyValue` (MSLAB) or `KeyValue` (deep clone, `ByteBufferKeyValue.java:318-324`).

**B2e. Procedure.**
1. Create the test file in the local copy:

```java
package org.apache.hadoop.hbase.regionserver;

import java.lang.management.ManagementFactory;
import java.nio.ByteBuffer;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.ByteBufferKeyValue;
import org.apache.hadoop.hbase.HBaseConfiguration;
import org.apache.hadoop.hbase.InnerStoreCellComparator;
import org.apache.hadoop.hbase.KeyValue;
import org.apache.hadoop.hbase.testclassification.MediumTests;
import org.apache.hadoop.hbase.testclassification.RegionServerTests;
import org.apache.hadoop.hbase.util.Bytes;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

@Tag(RegionServerTests.TAG)
@Tag(MediumTests.TAG)
public class TestMslabMaxAllocUsage {
  private static final byte[] F = Bytes.toBytes("f");
  private static final byte[] Q = Bytes.toBytes("q");

  private static long liveHeap() throws InterruptedException {
    for (int i = 0; i < 3; i++) { System.gc(); Thread.sleep(200); }
    return ManagementFactory.getMemoryMXBean().getHeapMemoryUsage().getUsed();
  }

  @Test
  public void maxAllocDoesNotCapMemstoreHeap() throws Exception {
    ChunkCreator.instance = null; // fresh singleton, no pool
    ChunkCreator.initialize(MemStoreLAB.CHUNK_SIZE_DEFAULT, false, 1L << 30, 0f, 0f, null,
      MemStoreLAB.INDEX_CHUNK_SIZE_PERCENTAGE_DEFAULT);
    String knobs = System.getProperty("mslab.knobs", "262144,102432,102431,4096,off,4194304");
    int n = Integer.getInteger("mslab.cells", 1000);
    int valueLen = Integer.getInteger("mslab.value", 102400);
    for (String k : knobs.split(",")) {
      Configuration conf = HBaseConfiguration.create();
      if (k.equals("off")) {
        conf.setBoolean(MemStoreLAB.USEMSLAB_KEY, false);
      } else {
        conf.setInt(MemStoreLAB.MAX_ALLOC_KEY, Integer.parseInt(k));
      }
      long base = liveHeap();
      int mapped0 = ChunkCreator.getInstance().numberOfMappedChunks();
      DefaultMemStore ms;
      try {
        ms = new DefaultMemStore(conf, InnerStoreCellComparator.INNER_STORE_COMPARATOR);
      } catch (IllegalArgumentException e) {
        System.out.println("RESULT knob=" + k + " IAE: " + e.getMessage());
        continue;
      }
      NonThreadSafeMemStoreSizing sizing = new NonThreadSafeMemStoreSizing();
      int s = -1;
      for (int i = 0; i < n; i++) {
        KeyValue kv = new KeyValue(Bytes.toBytes(String.format("row%07d", i)), F, Q, 1L,
          new byte[valueLen]);
        ByteBufferKeyValue bbkv =
          new ByteBufferKeyValue(ByteBuffer.wrap(kv.getBuffer()), kv.getOffset(), kv.getLength());
        s = bbkv.getSerializedSize();
        ms.add(bbkv, sizing);
      }
      MemStoreLAB lab = ms.getActive().getMemStoreLAB();
      int labChunks = lab == null ? 0 : ((MemStoreLABImpl) lab).chunks.size();
      int mappedDelta = ChunkCreator.getInstance().numberOfMappedChunks() - mapped0;
      long filled = liveHeap() - base;
      MemStoreSnapshot snap = ms.snapshot();
      ms.clearSnapshot(snap.getId());
      ms = null; lab = null; snap = null;
      long cleared = liveHeap() - base;
      System.out.printf("RESULT knob=%s cells=%d S=%d labChunks=%d mappedDelta=%d dataSize=%d"
        + " heapSizeAcct=%d dHeapFilled=%d dHeapAfterFlush=%d%n", k, n, s, labChunks, mappedDelta,
        sizing.getMemStoreSize().getDataSize(), sizing.getMemStoreSize().getHeapSize(), filled,
        cleared);
    }
  }
}
```

2. Run the knob sweep:
   ```
   cd /mydata/hbase-s4/src && mvn -pl hbase-server test -Dhadoop.profile=3.0 -Dtest=TestMslabMaxAllocUsage#maxAllocDoesNotCapMemstoreHeap -DfailIfNoTests=false
   ```
   Then read the `RESULT` lines in `hbase-server/target/surefire-reports/org.apache.hadoop.hbase.regionserver.TestMslabMaxAllocUsage-output.txt`.
3. Run the positive control (N sweep) the same way, adding `-Dmslab.knobs=262144 -Dmslab.cells=500`, then `=1000`, then `=2000`. Surefire passes `-D` system properties to the forked JVM through `systemPropertyVariables`. If they do not arrive, edit the defaults in the file instead.
4. Repeat step 2 once more to check that the readings repeat.

**B2f. Predictions** (N = 1000, S = 102,432; before any run).

| knob | labChunks | mappedDelta | dataSize | ΔheapFilled | ΔheapAfterFlush |
|---|---|---|---|---|---|
| 262144 | 50 | 50 | 102,432,000 | ≈ 100.0 MiB (104.9 MB + < 0.2 MB of cell/index objects), within 95–106 MiB | ≤ 5 MiB |
| 102432 | 50 | 50 | 102,432,000 | as 262144 | ≤ 5 MiB |
| 102431 | 0 | 0 | 102,432,000 | ≈ 97.7 MiB (102.45 MB + objects), within 93–103 MiB | ≤ 5 MiB |
| 4096 | 0 | 0 | 102,432,000 | as 102431 | ≤ 5 MiB |
| off | 0 (lab null) | 0 | 102,432,000 | as 102431 | ≤ 5 MiB |
| 4194304 | — | — | — | `IllegalArgumentException` "… must be less than hbase.hregion.memstore.mslab.chunksize" | — |

- **Ratio:** Δheap(bypass) / Δheap(MSLAB) ∈ [0.93, 1.02]. The bypass route is about 2.3 % lower because it has no chunk tail waste (50 × 48,508 B = 2.43 MB).
- **Heap accounting:** `heapSizeAcct` is the same (±1 %) across all knob values.
- **Positive control:** Δheap ≈ 50, 100, 200 MiB for N = 500, 1000, 2000 (±5 %). After snapshot+clear it falls to ≤ 5 MiB.

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| labChunks 50 → 0 as maxAlloc crosses S (102432 → 102431), while dataSize and ΔheapFilled stay within ±5 % | The check fires and only re-routes; usage does not follow the knob. **Claim confirmed.** |
| ΔheapFilled at 102431/4096 is < 50 % of that at 262144, or dataSize differs | Bypassed cells are not stored, or are stored much more cheaply, so the knob does cut memory. **Claim refuted.** |
| ΔheapFilled grows or shrinks monotonically with maxAlloc by more than the tail waste (> 5 %) | Usage follows the knob. **Claim refuted.** |
| Usage flat across knobs **and** the N sweep scales 50/100/200 MiB **and** snapshot+clear drops it to ~0 | Usage is flat while the positive control moves. **Confirmed.** |
| labChunks never reaches 0 (the check never fired), or the N sweep does not move Δheap | The limit was never reached, or the instrument is blind. **Not confirmed**; fix the setup and rerun. |
| labChunks 0 even at 262144 | `ChunkCreator` was not initialized, or the MSLAB is off. **Invalid run.** |
| 4194304 does not throw | The precondition at `MemStoreLABImpl.java:105` is not active (contradicts A1). Note it; it does not affect the claim. |

**B2h. Controls.**
- The `off` run gives the no-LAB baseline. It should match the bypass runs, which shows that the bypass is the same as having no LAB.
- The boundary pair 102432/102431 differs only at the strict `>`, which isolates the check itself.
- No chunk pool, so released chunks cannot hide or add retained heap.
- The baseline is taken per knob after GC, so leftovers from the previous iteration cancel out.
- Input cells are not referenced after `add`.
- The N sweep shows that the instrument resolves memstore-sized changes.

> **A3 (2026-12-10, before any run-1 reading) — B2f/B2g/B2h: retained copies, exact bands, positive control, verdict
> mapping.** *Retained copies traced* (pinned source): MSLAB route — each chunk is one `byte[2,097,152]`
> (`OnheapChunk.allocateDataBuffer` → `ByteBuffer.allocate`, `OnheapChunk.java:39-44`) = 2,097,168 B with its array
> header, plus per chunk an `OnheapChunk`, a `HeapByteBuffer`, a `chunkIdMap` entry and an MSLAB `chunks` set entry
> (< 300 B); per cell a `NoTagByteBufferChunkKeyValue` (32 B, `MemStoreLABImpl.java:237-257`) and its `CellSet` skip-list
> node(s). Bypass route — per cell one `byte[102,432]` (102,448 B) and one `KeyValue` (32 B) from `deepClone`
> (`AbstractMemStore.java:168-170, 207-212`), plus the skip-list node(s). The input cell is not retained (only the copy
> enters the `CellSet`). No pool, so a released chunk is garbage. The pre-freeze instcheck (N = 300, `run1/prefreeze/unit/`)
> measured 95 B (MSLAB) and 81 B (bypass) per cell above the arrays, as traced.
> *Frozen bands* (Δ = reading − `base`; S = 102,432; chunks(N) = ⌈N/20⌉). Instrument allowance −512 KiB / +1 MiB on
> every absolute heap band (histogram jitter ≤ 2 KB, per-cell objects ≤ 100 KB at N = 1000, JVM-internal growth).
> CORE (needed by the claim): `dataSize` = N·S and `rejected` = 0 in every arm (else **Refuted**);
> `labChunks` = chunks(N) at 262144, 102432 and in the N sweep (0 at 262144 → **Invalid**); `labChunks` = 0 at 102431
> and 4096 (the check fired; else **Not confirmed**); ratio Δheld(bypass or off) / Δheld(MSLAB) for every pair of
> 102431/4096/off against 262144/102432 within [0.93, 1.02] (predicted 0.977; < 0.93 → **Refuted**, > 1.02 →
> **Partial**); positive controls: N sweep Δheld(N500)/Δheld(K262144) ∈ [0.475, 0.525] and Δheld(N2000)/Δheld(K262144) ∈
> [1.90, 2.10]; after snapshot + clear Δ ≤ 5 MiB in every arm; **PC** (maxAlloc 4096, emulated flush): flushes ∈ [2, 4]
> (predicted 3: the accounted heap per cell is 102,520 B, so a flush follows every 328 cells) and Δheld ≤ 32 MiB + 1 MiB
> (predicted 16 cells ≈ 1.6 MB); a failed control → **Not confirmed**.
> SIDE (a miss makes the tier **Partial**): S = 102,432; `mappedDelta` = `labChunks` (0 on bypass); `labChunks` = −1 (no LAB)
> at `off`; Δheld = chunks(N)·2,097,168 (MSLAB) or N·102,448 (bypass/off) within the allowance; `heapSizeAcct` within ±1 %
> of K262144. RECORDED only: the 4194304 arm (filed prediction: `IllegalArgumentException`; the instcheck shows it arrives
> wrapped in `UnsupportedOperationException` by `ReflectionUtils.instantiateWithCustomCtor`, root cause the IAE of
> `MemStoreLABImpl.java:105-106`), the repeat sweep, class counts. Missing core reading → **Not confirmed**.
> *PC (new):* the filed unit tier has no control where a cap binds. The probe applies HRegion's flush comparison
> (`heapSize + offHeapSize > flushSize`, `HRegion.java:5225-5227`) with flushSize = 32 MiB after each add and then runs
> `snapshot()` + `clearSnapshot()`, as a flush does once the HFile is written. The same workload and instruments must then
> show memstore heap bounded near the flush size.
> The mapping is applied by the frozen script `analyze_unit.py` (precedence Invalid > Refuted > Not confirmed > Partial >
> Confirmed). B2g's rows keep their meaning; this note fixes their thresholds.

### B3. Cluster tier

**B3a. Environment and build.**
- **Host:** one Linux host with ≥ 8 GiB free RAM and ≥ 10 GiB free local disk at `/mydata`. Check with `free -g; df -h /mydata`.
- **Build,** from the local copy:
  ```
  cd /mydata/hbase-s4/src
  mvn clean install -DskipTests -Dhadoop.profile=3.0
  mvn package assembly:single -DskipTests -Dhadoop.profile=3.0
  mkdir -p /mydata/hbase-s4/dist && tar xzf hbase-assembly/target/hbase-2.6.7-bin.tar.gz -C /mydata/hbase-s4/dist
  ```
  Use the `-bin` tarball, not `-client-bin`. Set `HB=/mydata/hbase-s4/dist/hbase-2.6.7`.
- **Daemons:** pseudo-distributed on the local filesystem, with one JVM each so the RegionServer heap can be measured alone: `HQuorumPeer` (managed ZooKeeper), `HMaster`, one `HRegionServer`.
- **`$HB/conf/hbase-env.sh`:**
  ```
  export JAVA_HOME=<jdk8>
  export HBASE_HEAPSIZE=1G
  export HBASE_REGIONSERVER_OPTS="-Xms4g -Xmx4g"
  export HBASE_LOG_DIR=/mydata/hbase-s4/logs
  export HBASE_PID_DIR=/mydata/hbase-s4/pids
  export HBASE_MANAGES_ZK=true
  ```
- **`$HB/conf/hbase-site.xml`:**

| key | value |
|---|---|
| `hbase.cluster.distributed` | `true` |
| `hbase.rootdir` | `file:///mydata/hbase-s4/root` |
| `hbase.wal.dir` | `file:///mydata/hbase-s4/wal` |
| `hbase.tmp.dir` | `/mydata/hbase-s4/tmp` |
| `hbase.zookeeper.property.dataDir` | `/mydata/hbase-s4/zk` |
| `hbase.zookeeper.quorum` | `localhost` |
| `hbase.unsafe.stream.capability.enforce` | `false` (needed for a WAL on the local filesystem) |
| `hbase.hregion.memstore.mslab.max.allocation` | the knob (B3b) |

  Leave everything else at defaults: flush size 128 MiB, MSLAB on, chunk 2 MiB, chunk pool `maxsize` 1.0, `initialsize` 0.0, in-memory compaction `NONE`.
- **Expected pool size:** the data chunk pool `maxCount` ≈ ⌊0.4 × 4 GiB × 0.9 / 2 MiB⌋ ≈ 737. The RegionServer logs the exact value as "Allocating data MemStoreChunkPool with chunk size 2 MB, max count N" (`ChunkCreator.java:488`).

> **A4 (2026-12-10, before any run-1 reading) — B3a/B3e runbook.** Builds from a case copy are not installed on these
> nodes, and `start-hbase.sh` needs ssh to localhost, which fails there. The cluster tier uses a per-case copy of the
> node's setup distribution (`/mydata/jingsong-s4-hbase/hbase-2.6.7`, the same `rel/2.6.7` build) and starts ZooKeeper,
> master and RegionServer with `hbase-daemon.sh` (stop: `hbase-daemon.sh stop` per daemon and `jvm.py wait-exit` on the
> JVM pid). Per arm: fresh conf and data under `<run>/cluster/<mode>/<arm>/` (site file: distributed, tmp/root/ZK dirs,
> quorum localhost, stream capability off, the knob; for the PC also `hbase.hregion.memstore.flush.size=33554432`);
> `HBASE_REGIONSERVER_OPTS="-Xms4g -Xmx4g"` (as filed; CMS from `bin/hbase`) plus a GC log, master 1 GiB, ZooKeeper
> 512 MiB. Arms: `K262144`, `K102452`, `K102451`, `K4096` (1000 rows), `PC` (4096 + 32 MiB flush, 1000 rows).
> Table set-up: `t0` (warm-up) and `TestTable`, both with family `info0` and `DisabledRegionSplitPolicy`; PE is run
> with `--table=… --splitPolicy=org.apache.hadoop.hbase.regionserver.DisabledRegionSplitPolicy` (without it PE's
> `checkTable` deletes and recreates a pre-created table whose split policy differs, `PerformanceEvaluation.java:354-437`,
> which would make the baseline region a different one). **Warm-up** (lesson of order 7): PE writes 60 rows of the same
> size into `t0`, created with `CONFIGURATION => {'hbase.hregion.memstore.mslab.enabled' => 'false'}`, then `flush 't0'`,
> 20 s, then the baseline. MSLAB is off for `t0` because a warm-up through the MSLAB would leave free chunks in the
> pool (`chunkpool.maxsize` 1.0) that the measured load would take instead of new ones, hiding the route in the
> `OnheapChunk` count. Steps: B (baseline) → `hbase pe --nomapred --valueSize=102400 --rows=1000 --presplit=0
> --table=TestTable --splitPolicy=… sequentialWrite 1` with a 90 s 1 s-poll window → N1 → `flush 'TestTable'`, 30 s → F
> → stop. Script `cluster-run.sh`.

**B3b. Knobs.**
- **Values:** `hbase.hregion.memstore.mslab.max.allocation` ∈ {**262144**, **102452** (= S), **102451** (S − 1), **4096**}. S at the server is 102,452 B (B3c).
- **How to set:** in `hbase-site.xml`, with a full restart and a fresh `hbase.rootdir`/`hbase.wal.dir` for each value. That way each run starts with an empty pool and a new table.
- **Online alternative,** without a restart: `alter 'TestTable', CONFIGURATION => {'hbase.hregion.memstore.mslab.max.allocation' => '102451'}`, which reopens the region. Do not use `update_config` (A1).
- **Positive control (PC):** `maxAlloc=4096` with `hbase.hregion.memstore.flush.size=33554432` (32 MiB), a cap known to bind, on the same workload.

**B3c. Workload.**
- **Command:**
  ```
  $HB/bin/hbase pe --nomapred --valueSize=102400 --rows=1000 --presplit=0 sequentialWrite 1
  ```
  This is one client thread writing 1000 rows to `TestTable` with one family `info0`, qualifier `0`, a 26-byte row key (`PerformanceEvaluation.java:142-147`) and the WAL on (default `writeToWAL=true`).
- **Cell size:** key = 2 + 26 + 1 + 5 + 1 + 8 + 1 = 44, so S = 8 + 44 + 102,400 = **102,452 B**.
- **Chunks:** ⌊2,097,148 / 102,452⌋ = 20 cells/chunk (tail waste 48,108 B), so 1000 cells → **50 chunks = 104,857,600 B**.
- **Bypass:** 1000 × `byte[102,452]` ≈ 102.47 MB.
- **Memstore:** dataSize = **102,452,000 B** (97.7 MiB). Accounted heap size is about 102.6 MB, which is below the 134,217,728 B flush size (`HRegion.java:5225-5227`), so no flush happens during the run.
- **Duration:** under 1 min.
- **Write requests:** about 2 MB multi-requests from the client write buffer. They are well below `hbase.ipc.max.request.size`.

**B3d. Observables and instruments.** Take `RS=$(jps | awk '/HRegionServer/{print $1}')`.
- **Live heap:**
  ```
  jcmd $RS GC.run; sleep 2; jcmd $RS GC.heap_info
  ```
  Read the used heap.
- **Object counts:**
  ```
  jcmd $RS GC.class_histogram > hist-<phase>.txt
  ```
  This forces a full GC and counts live objects. Take the `org.apache.hadoop.hbase.regionserver.OnheapChunk` instance count and the `[B` instances and bytes. A chunk is a `byte[2,097,152]`; a bypassed cell is a `byte[102,452]`. Count the 2 MiB arrays with `grep -c` on a `jmap -histo` dump or `jcmd GC.class_histogram -all`. Simplest is to compare the `OnheapChunk` count and the total `[B` bytes.
- **Memstore metrics:**
  ```
  curl -s 'http://localhost:16030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=Server'
  ```
  Read `memStoreSize`, `memStoreHeapSize` and `memStoreOffHeapSize` (names from `MetricsRegionServerSource.java:227-231`).
- **During the PC run:** sample `memStoreSize` every 1 s with a `while` loop.
- **Flush check:**
  ```
  grep -c "Finished flush of" $HBASE_LOG_DIR/*regionserver*.log
  ```
  Messages are from `HRegion.java:2902, 3099`. Read it before and after each phase; it must not change during the workload except in the PC run.
- **Not observable directly:** which cell sits in which chunk. That is inferred from the counts.

> **A5 (2026-12-10, before any run-1 reading) — B3d instruments.** Live heap and chunk count: `jvm.py live-heap <RS pid>`
> (histogram Total after `GC.run` + `GC.run_finalization`, TLAB-free) with instance counts of `OnheapChunk`,
> `NoTagByteBufferChunkKeyValue`, `NoTagsKeyValue`, `KeyValue`, `[B` (replaces `GC.run` + `GC.heap_info` and the grep). Memstore
> accounting: `memStoreSize`, `memStoreHeapSize`, `memStoreOffHeapSize` by `jvm.py jmx` (attach) at B, N1 (≥ 35 s after
> PE ends: the 90 s poll window plus 5 s) and F; `memStoreSize` is the sum of the stores' `dataSize`
> (`MetricsRegionServerWrapperImpl.java:962`) and is refreshed every few seconds, so the readings are taken quiesced. The
> first `jmx` call is made during the warm-up, before B (starts the local JMX agent). The 1 s `memStoreSize` poll during
> the load is **recorded only**: the gauge steps every ~5–10 s, so the filed "1 s peak < 64 MiB" is not resolvable and is
> not a band. Flush counts: RS log lines `Finished flush of … for <encoded region> in` (`HRegion.java:3099`), per region.
> The RS `/conf` value of the knob is saved per arm. At the server the cell is S = 102,452 B (B3c); the instcheck read
> Δ`memStoreSize` = 200 × 102,452 for 200 rows. Server cells arrive as `NoTagsByteBufferKeyValue` over the direct Netty
> request buffer (`NettyServerRpcConnection.java:87`, `KeyValueCodec.java:93-97`), so the server takes `copyBBECellInto`,
> the target line 152.

**B3e. Procedure** (once per knob value, then once for the PC).
1. Check that ports 2181/16000/16010/16020/16030 are free:
   ```
   ss -ltn | grep -E ':(2181|16000|16010|16020|16030)\b'
   ```
   This must print nothing. Then `rm -rf /mydata/hbase-s4/{root,wal,tmp,zk,logs}` and set the knob in `hbase-site.xml`.
2. Run `$HB/bin/start-hbase.sh`. Wait until `echo "status" | $HB/bin/hbase shell -n` shows 1 live server. Check the pool log line: `grep "MemStoreChunkPool" $HBASE_LOG_DIR/*regionserver*.log`.
3. Create the empty table so the pre-workload baseline includes it: `echo "create 'TestTable', 'info0'" | $HB/bin/hbase shell -n`. PE reuses an existing table with the same name.
4. **Baseline:** take the B3d readings (`GC.run` + `heap_info`, `class_histogram` → `hist-base.txt`, `/jmx`, flush count).
5. Run the workload command (B3c).
6. **Filled:** repeat step 4 → `hist-filled.txt`. Check that the flush count is unchanged.
7. **Flush:** `echo "flush 'TestTable'" | $HB/bin/hbase shell -n`. Wait until the flush count rises by 1 and `memStoreSize` is ≈ 0.
8. **After flush:** repeat step 4 → `hist-flushed.txt`.
9. Run `$HB/bin/stop-hbase.sh`, then `jps` (no HMaster/HRegionServer/HQuorumPeer left; `$HB/bin/hbase-daemon.sh stop zookeeper` if one is). Record `du -sh /mydata/hbase-s4/{root,wal}`.
10. **PC:** steps 1–9 with `maxAlloc=4096` and `hbase.hregion.memstore.flush.size=33554432`, sampling `memStoreSize` every 1 s during step 5.

**B3f. Predictions** (Δ = phase − baseline).

| knob | Δ memStoreSize (filled) | Δ OnheapChunk (filled) | Δ live heap (filled) | Δ OnheapChunk (after flush) | Δ live heap (after flush) |
|---|---|---|---|---|---|
| 262144 | 102,452,000 B (±1 %) | +50 | ≈ 100 MiB (95–110) | +50 (pooled; 50 < maxCount ≈ 737) | ≈ 100 MiB (chunks kept in pool) |
| 102452 | same | +50 | same | +50 | ≈ 100 MiB |
| 102451 | same | 0 | ≈ 97.7 MiB (93–108) | 0 | ≤ 8 MiB |
| 4096 | same | 0 | same as 102451 | 0 | ≤ 8 MiB |
| PC (4096, flush 32 MiB) | end-of-run < 40 MiB; 1 s peak < 64 MiB; ≥ 2 flushes | 0 | < 45 MiB | 0 | ≤ 8 MiB |

- **Ratio:** Δ live heap filled(bypass) / filled(MSLAB) ∈ [0.93, 1.03]. `memStoreSize` is identical across the four knob values.
- **After flush:** heap is *higher* with the larger `maxAlloc`, because pooled chunks are retained. That retained amount is bounded by `hbase.hregion.memstore.chunkpool.maxsize`, not by this key.
- **Disk:** per run about 100 MB of WAL plus about 100 MB of HFile, regardless of the knob.

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| Δ memStoreSize and Δ live heap (filled) equal within ±5 % across 262144/102452/102451/4096, while Δ OnheapChunk goes 50 → 0 | The threshold routes but does not cap. **Claim confirmed** (together with the PC below). |
| Δ live heap (filled) at 102451/4096 < 50 % of that at 262144, or Δ memStoreSize falls, or puts fail | Lowering the key cuts memory. **Claim refuted.** |
| Δ live heap (filled) changes monotonically with maxAlloc by more than about 5 % | Usage follows the knob. **Claim refuted.** |
| Flat across knobs **and** PC memStoreSize/heap are bounded near 32 MiB (vs about 98 MiB without it) | Usage is flat while a cap known to bind moves the same instruments. **Confirmed.** |
| Δ OnheapChunk is +50 at every knob (the check never fired, e.g. the key was not picked up), or the PC did not reduce memStoreSize | The limit was never reached, or the control did not move. **Not confirmed**; check `hbase-site.xml`, the restart and the table attributes, then rerun. |
| A flush occurred during the workload in a knob run | The filled reading is invalid. Rerun with fewer rows (e.g. 800). |
| Post-flush Δ heap ≈ +100 MiB only for the MSLAB route | Expected pool retention (A4). Not evidence that the key caps anything. |

**B3h. Controls.**
- Same table, row keys, value size and client for every run.
- Fresh daemons and data per knob value, so the pool starts empty and there are no earlier chunks.
- The baseline is taken after the table is created.
- The `memStoreSize` JMX value is HBase's own accounting, independent of the heap instrument.
- The boundary pair 102452/102451 differs only at the strict `>` of the check.
- The flush count shows no flush mixed into the filled reading.
- `OnheapChunk` counts show directly which route was taken.
- The PC shows both instruments respond when a real cap binds.
- Meta and other regions' activity appear in both baseline and filled readings and cancel out. Repeating one knob value twice gives the noise level.

> **A6 (2026-12-10, before any run-1 reading) — B3f/B3g: retained copies, exact bands, verdict mapping.** *Retained
> copies traced:* MSLAB route — 50 pool chunks (`byte[2,097,152]` each, 2,097,168 B; `ChunkCreator.java:360-382`), per cell a
> `NoTagByteBufferChunkKeyValue` and skip-list node(s). Bypass route — per cell one `byte[102,452]` (102,472 B aligned) and
> one `NoTagsKeyValue` (`NoTagsByteBufferKeyValue.java:54-60`). Not retained after the call: the request buffer (direct,
> Netty pool; released after the call), the WAL entry (`RingBufferTruck.unloadAppend` nulls its reference,
> `RingBufferTruck.java:69-74`; `WrapperAsyncFSOutput.flush` swaps its buffer, `:108-115`). *Frozen bands* (Δ = N1 − B;
> 1000 rows). CORE: RS `/conf` value = the arm's knob; PE finished 1000 rows and did not recreate the table; RS alive;
> 0 TestTable flushes at B and, in the knob arms, during the load (a flush there → **Not confirmed**, B3g row 6);
> Δ`memStoreSize` = 102,452,000 ± 1 % in every knob arm (lower → **Refuted**); Δ`OnheapChunk` at 262144 ∈ [48, 51]
> (predicted 50; ≤ 1 → **Invalid**); Δ`OnheapChunk` at 102451 and 4096 ∈ [−1, +1] (else the check did not fire →
> **Not confirmed**); ratio ΔLive(102451 or 4096) / ΔLive(262144 or 102452) for every pair within [0.93, 1.03]
> (predicted 0.977; < 0.93 → **Refuted**; > 1.03 → **Partial**); puts that fail only in the bypass arms → **Refuted**.
> PC (4096, flush 32 MiB): ≥ 2 TestTable flushes during the load, Δ`memStoreSize` < 40 MiB, ΔLive < 45 MiB (as filed;
> a miss → **Not confirmed**). SIDE (a miss → **Partial**): Δ`OnheapChunk` at 102452 ∈ [48, 51] (the boundary; S at the
> server); ΔLive = 50 × 2,097,168 = 104,858,400 (MSLAB) or 1000 × 102,472 = 102,472,000 (bypass) within [−2 MiB, +6 MiB]
> (RS allowance: histogram resolution, per-cell objects ≈ 0.1 MB, background objects of a live RegionServer; the
> instcheck at 200 rows read the arrays + ≈ 0.28 MB (IC262144 21,257,704 vs 20,971,680; IC4096 20,772,760 vs 20,494,400; Netty event-loop queues of the new client connection, not per cell)); Δ`OnheapChunk` of the PC ∈ [−1, +1]. RECORDED only: the after-flush
> readings F (filed B3f: pool retention keeps ≈ 100 MiB on the MSLAB route; not part of the claim, B3g last row),
> the 1 s poll, class counts. The mapping is applied by the frozen script `analyze_cluster.py` (precedence Invalid >
> Refuted > Not confirmed > Partial > Confirmed).

**B4. Risks and cleanup.**
- **Unit tier:**
  - Builds only in `/mydata/hbase-s4/src`, never in the shared tree.
  - The test JVM is capped at 2200 MiB; the 2000-cell control uses about 200 MiB.
  - Nothing is left running after `mvn` exits.
  - Delete `TestMslabMaxAllocUsage.java` from the local copy afterwards if the copy is reused.
- **Cluster tier:**
  - All data, WAL, ZK, tmp, log and pid directories are under `/mydata/hbase-s4/` on local disk. Each run uses < 1 GB; the build plus `~/.m2` takes several GB.
  - Do not point any of them at NFS or shared storage.
  - RegionServer heap is 4 GiB plus master and ZK at about 1 GiB each; make sure the host has the memory.
  - Ports 2181 and 16000–16030 are used. Check them first (B3e step 1), and do not run while another HBase/ZK on the host uses them.
  - After every run: `$HB/bin/stop-hbase.sh`, then `jps` must show no `HMaster`, `HRegionServer` or `HQuorumPeer` (stop leftovers with `$HB/bin/hbase-daemon.sh stop <master|regionserver|zookeeper>`, or as a last resort `kill <pid>`).
  - Finally `rm -rf /mydata/hbase-s4/{root,wal,tmp,zk}`. Keep `logs/` and the `hist-*.txt` files for the results.

## C. Sources read

hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MemStoreLABImpl.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MemStoreLAB.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/ChunkCreator.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/Chunk.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/OnheapChunk.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/Segment.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MutableSegment.java (grep)
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/AbstractMemStore.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/DefaultMemStore.java (constructors, snapshot)
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/CompactingMemStore.java (defaults, index type)
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/CellChunkImmutableSegment.java (grep)
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/SegmentFactory.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HStore.java (constructor, getMemstore, onConfigurationChange)
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegion.java (isFlushSize, flush log lines)
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegionServer.java (initializeMemStoreChunkCreator)
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MemStoreSnapshot.java (grep)
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/NonThreadSafeMemStoreSizing.java (grep)
hbase-server/src/main/java/org/apache/hadoop/hbase/io/util/MemorySizeUtil.java
hbase-common/src/main/java/org/apache/hadoop/hbase/KeyValue.java (constructors, deepClone)
hbase-common/src/main/java/org/apache/hadoop/hbase/ByteBufferKeyValue.java (constructors, heapSize, deepClone)
hbase-common/src/main/java/org/apache/hadoop/hbase/NoTagsByteBufferKeyValue.java (deepClone)
hbase-common/src/main/resources/hbase-default.xml
hbase-hadoop-compat/src/main/java/org/apache/hadoop/hbase/regionserver/MetricsRegionServerSource.java (grep)
hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/TestMemStoreLAB.java
hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/TestHStore.java (2140-2185)
hbase-mapreduce/src/test/java/org/apache/hadoop/hbase/PerformanceEvaluation.java (options, table/family names)
hbase-server/pom.xml (grep junit), pom.xml (surefire settings)
bin/hbase (pe command), conf/hbase-env.sh
No URLs fetched.

## D. Stage-4 feedback

**Stage 4, 2026-12-10 (queue order 80, node `pc75`).** Results: [`experiments/capacity-enforcement-exp/hbase/stage4-runtime-verification/jingsong/results/hbase.hregion.memstore.mslab.max.allocation-copyBBECellInto-maxAlloc--autonomous.md`](../../../stage4-runtime-verification/jingsong/results/hbase.hregion.memstore.mslab.max.allocation-copyBBECellInto-maxAlloc--autonomous.md).
Audit amendments A1–A6 (2026-12-10, above, before any run-1 reading); frozen sha256 `df4f7b9044504b96eb0546f2f8cd615530e9d8bda9283ad9667f7f7a7b0246e6`.
- **Unit (B2): Confirmed — does not cap** (B2g rows 1 and 4). 1000 cells of 102,432 B: `labChunks` 50/50/0/0 at 262,144/102,432/102,431/4,096, `dataSize` 102,432,000 in every arm, live heap bypass/MSLAB 0.977; N sweep ×0.50/×2.00; emulated 32 MiB flush held 1.6 MB.
- **Cluster (B3): Confirmed — does not cap** (B3g rows 1 and 4). PE 1000 rows (S = 102,452 at the server): Δ`memStoreSize` 102,452,000 at all four values, Δ`OnheapChunk` +50/+50/0/0, ΔLive bypass/MSLAB 0.977–0.980; the 32 MiB flush-size PC flushed 3 times and left 1.4 MB.
- **Effect:** does not cap. **Outcome class:** true negative (estimate `negative`).
- Findings: after a flush the MSLAB route keeps its chunks in the pool (ΔLive 105.8–106.1 MB vs 1.19 MB on the bypass route), so a larger value retains more heap, bounded by `chunkpool.maxsize`; a value > chunksize fails only at memstore construction, wrapped in `UnsupportedOperationException`. Server cells take `copyBBECellInto` (line 152), as A5 notes.

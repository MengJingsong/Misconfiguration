# hbase.hregion.memstore.mslab.chunksize — verification solution  <!-- file: cases/hbase.hregion.memstore.mslab.chunksize-alloc-data.capacity()--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | [`Chunk.java:160`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/Chunk.java#L160) — `if (oldOffset + size > data.capacity())` in `Chunk.alloc(int)` (this is also the main enforcement point; no better one exists) |
| Pinned source | `rel/2.6.7` |
| Session / date | agent, 2026-12-07 |
| Estimate | `negative` — the check only keeps a slice inside a chunk buffer that was already allocated in full at `init()`; when it fails, the MSLAB retires the chunk and allocates another one of the same size, with no bound. So the chunk size sets the step in which MemStore memory grows, not a cap on it. |
| Ground | (1) The memory is allocated before the check runs (`OnheapChunk.java:41` / `OffheapChunk.java:43` allocate `size` bytes in `init()`), so the check never changes how much is allocated. (2) The `-1` branch has no refuse or wait outcome: `MemStoreLABImpl.copyCellInto` loops `alloc → tryRetireChunk → getOrMakeChunk → ChunkCreator.getChunk()` (`MemStoreLABImpl.java:192-210, 319-347`), and a pool that is used up falls back to unpooled on-heap chunks (`ChunkCreator.java:189-203`). Total MSLAB memory therefore equals the number of chunks × chunk size and grows with the data written. Only the flush thresholds bound it, and those are elsewhere. (3) Edge case: when a cell's serialized size L meets `C − 4 < L ≤ maxAlloc` (allowed because the precondition is `maxAlloc ≤ chunksize`, `MemStoreLABImpl.java:105`), the check fails on every fresh chunk. The loop then allocates and keeps chunks until the JVM runs out of heap. |

## A. Constraint trace

**A1. The constraint.**
- **Name:** `hbase.hregion.memstore.mslab.chunksize` (configuration key).
- **Declared at:** [`MemStoreLAB.java:53`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MemStoreLAB.java#L53) (`CHUNK_SIZE_KEY`). Its Java default `CHUNK_SIZE_DEFAULT = 2048 * 1024` is at `MemStoreLAB.java:54`.
- **`hbase-default.xml` entry:** `hbase-common/src/main/resources/hbase-default.xml:780-782`, value `2097152`, described as "The maximum byte size of a chunk in the MemStoreLAB. Unit: bytes".
- **Unit and default:** bytes (Java `int`). The Java default and the XML value are both 2 MiB, so neither one overrides the other.
- **What the operand at the check is:** `data.capacity()`, the capacity of the chunk's `ByteBuffer`. That buffer is created with `ByteBuffer.allocate(this.size)` (`OnheapChunk.java:41`) or `ByteBuffer.allocateDirect(this.size)` (`OffheapChunk.java:43`). For a DATA chunk, `size` is `ChunkCreator.chunkSize`. The region server (and HMaster, which extends it: `HMaster.java:291, 954`) reads that value once at startup as `conf.getInt(MemStoreLAB.CHUNK_SIZE_KEY, CHUNK_SIZE_DEFAULT)` (`HRegionServer.java:1818`). It passes the value to the singleton `ChunkCreator.initialize(...)` (`HRegionServer.java:1822`, `ChunkCreator.java:120-129`); the pools use the same value (`ChunkCreator.java:95-97`).
- **Other sources of capacity:**
  - INDEX chunks get `hbase.hregion.memstore.mslab.indexchunksize.percent` × C, default 0.1 (`MemStoreLAB.java:55-56`, `ChunkCreator.java:101`). They are used only for CellChunkMap, i.e. with a CompactingMemStore.
  - JUMBO chunks are sized to the cell plus a 4-byte header (`ChunkCreator.java:217-228`).
  - A second, per-store copy of the key is read by `MemStoreLABImpl`'s constructor (`MemStoreLABImpl.java:101`) from the store configuration, which merges RS, table and column-family settings (`HStore.java:262`, `StoreUtils.java:173-178`). That copy is used only for the `maxAlloc ≤ chunksize` precondition (`MemStoreLABImpl.java:105-106`) and in `forceCopyOfBigCellInto` (`MemStoreLABImpl.java:131`). It does not size the buffers.
  - The related key `hbase.hregion.memstore.mslab.max.allocation` (`MemStoreLAB.java:57-58`, default 262144, `hbase-default.xml:795-800`) decides which cells reach the check at all.
- **How to set it:** in `hbase-site.xml` on the region server. A change needs a region-server restart, because `ChunkCreator` is a JVM singleton built once (`ChunkCreator.java:123-125`). A table or column-family `CONFIGURATION` override changes only the per-store copy, not the buffer size.
- **Who reads it:** HRegionServer and HMaster (both run `initializeMemStoreChunkCreator`). It applies only when `hbase.hregion.memstore.mslab.enabled` is true, which is the default (`MemStoreLAB.java:49-50`).

**A2. What it caps.**
- **Resource:** RegionServer heap (MSLAB chunks are on-heap unless `hbase.regionserver.offheap.global.memstore.size` > 0, in which case pool chunks are direct buffers).
- **Quantity compared:** `oldOffset + size`, the end offset of the requested slice inside one chunk, against the chunk's capacity C.
- **What it really bounds:** the bytes written into one chunk's buffer, which can be at most C. It does not bound the number of chunks or their total. The buffer is C bytes from `init()` on, whether the chunk is empty or full.

**A3. Mechanism.**
1. A write reaches `AbstractMemStore.add` → `maybeCloneWithAllocator` (`AbstractMemStore.java:157, 329-331`) → `Segment.maybeCloneWithAllocator` (`Segment.java:157-169`) → `MemStoreLABImpl.copyCellInto` (`MemStoreLABImpl.java:115-120`). The default memstore type is `NONE`, so `DefaultMemStore` is used (`CompactingMemStore.java:54-57`, `HStore.java:362-382`). Each new active segment gets its own `MemStoreLABImpl` (`SegmentFactory.java:81`).
2. If the cell's serialized size is above `maxAlloc`, the method returns `null` and the cell stays an ordinary heap object outside the MSLAB (`MemStoreLABImpl.java:187-189`, `Segment.java:168`).
3. Otherwise it loops (`MemStoreLABImpl.java:192-210`):
   - `c = getOrMakeChunk()` returns the current chunk. If there is none, it calls `ChunkCreator.getChunk()` (`MemStoreLABImpl.java:319-347`).
   - `ChunkCreator.getChunk()` takes a pool chunk or, when the pool is absent or at `maxCount`, makes a new unpooled `OnheapChunk` (`ChunkCreator.java:177-203`). It records the chunk in the strong `chunkIdMap` (`ChunkCreator.java:267`) and calls `chunk.init()`, which allocates all C bytes (`Chunk.java:109-124`, `OnheapChunk.java:39-44`). The first 4 bytes hold the chunk id, so `nextFreeOffset` starts at 4 (`Chunk.java:120`).
   - Then `c.alloc(size)` runs.
4. **The check:** [`Chunk.java:160`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/Chunk.java#L160), `if (oldOffset + size > data.capacity()) return -1;`.
   - **When it fits:** a CAS moves `nextFreeOffset` forward and the cell is copied in (`Chunk.java:165-168`).
   - **When it does not fit:** it returns `-1`. The caller then calls `tryRetireChunk(c)` (`MemStoreLABImpl.java:208, 306-314`), which nulls `currChunk`, and goes round the loop again, which allocates a fresh chunk. Nothing refuses the write, blocks it or counts it. The retired chunk stays referenced (in `chunks` and `chunkIdMap`) until the MSLAB is closed after a flush (`MemStoreLABImpl.java:263-299`, `ChunkCreator.java:594-621`).
   - A chunk whose `init()` hit an OOME returns `-1` at `Chunk.java:155-157`; the OOME itself is rethrown (`Chunk.java:113-116`).
5. **Overshoot and bypass paths:**
   - (a) Total MSLAB bytes = chunks × C, and the check never limits the number of chunks.
   - (b) Cells larger than `maxAlloc` bypass the MSLAB entirely.
   - (c) `forceCopyOfBigCellInto` creates JUMBO chunks larger than C (`MemStoreLABImpl.java:131-138`, `ChunkCreator.java:217-228`).
   - (d) The unterminated loop. A fresh chunk starts at offset 4, so a cell with `C − 4 < L ≤ maxAlloc` never fits. The precondition only demands `maxAlloc ≤ chunksize` (`MemStoreLABImpl.java:105`). It does not subtract the 4-byte header, while `forceCopyOfBigCellInto` does (`MemStoreLABImpl.java:131`). Each pass allocates and keeps another C-byte chunk, so the loop runs until `OutOfMemoryError`. This is reachable two ways:
     - RS-wide, with `max.allocation = chunksize`.
     - Per table or column family, by overriding `hbase.hregion.memstore.mslab.chunksize` and `max.allocation` above the RS-level C. The precondition then checks the per-store copy (`MemStoreLABImpl.java:101-106`), but the buffers keep the RS-level C (`ChunkCreator.java:165`).

     On the RS, an OOME in an RPC handler leads to `Runtime.halt(1)` (`CallRunner.java:163-173`, `RSRpcServices.java:1642-1656`), and `bin/hbase:894` adds `-XX:OnOutOfMemoryError="kill -9 %p"`.

**A4. Other consumers.**
- **Memstore accounting:** it counts cell bytes, not chunk capacity (`Segment.java:307-316` adds `getCellLength`; `Segment.java:346-361` adds per-cell heap overhead). Chunk tail waste, and the one partly filled chunk each non-empty store holds, are invisible to the global memstore limit and the flush-size limits. Those limits (`hbase.regionserver.global.memstore.size`, `hbase.hregion.memstore.flush.size`) are what actually bound memstore heap.
- **Outside the MSLAB:** cells above `maxAlloc` and the memstore index (ConcurrentSkipListMap entries).
- **Chunk pool:** it keeps up to `globalMemStoreSize × hbase.hregion.memstore.chunkpool.maxsize / C` chunks alive after flushes (`ChunkCreator.java:482`, `MemStoreChunkPool.putbackChunks`, `ChunkCreator.java:390-399`).
- **Other heap users:** the block cache, RPC buffers and other objects share the heap.

**A5. Evidence beyond the source.**
- `hbase-default.xml:770-800` (key descriptions).
- In-tree tests:
  - `hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/TestMemStoreLAB.java` `testLABRandomAllocation` asserts `offset + size <= capacity` for 1 KB chunks.
  - `testLABLargeAllocation` asserts that cells above `maxAlloc` return `null`.
  - The chunk-queue test (around line 214) sets chunk size equal to `MAX_ALLOC_DEFAULT` but writes values of `MAX_ALLOC_DEFAULT − 32`. These are serialized at about C − 8, which fits, so the `(C−4, C]` window is not covered by the in-tree tests.
- No external document or JIRA issue was relied on.

## B. Verification solution

**B1. Claim under test.** `hbase.hregion.memstore.mslab.chunksize`, enforced at `Chunk.java:160`, does **not** cap MemStore (MSLAB) memory:
- For a fixed amount of written data, live MSLAB bytes (chunks × C) stay at about the data volume, whatever C is. They are not at most C, and they do not scale with C.
- When a cell's serialized size falls in `(C − 4, maxAlloc]`, the failed check makes the region server allocate C-byte chunks without bound until the heap is exhausted.

The claim is refuted if live MSLAB bytes stay at or below C (or a fixed multiple of C) while data grows, or if a cell in the `(C−4, maxAlloc]` window is refused, or stored without unbounded chunk growth.

### B2. Unit tier

**B2a. Environment and build.**
- **Host and tools:** Linux, JDK 8, Maven ≥ 3.5.
- **Source copy:** copy the tag to local disk outside any shared tree:
  ```
  RUN=/mydata/<you>-s4/chunk-o64; mkdir -p $RUN
  rsync -a <hbase-2.6.7 source>/ $RUN/src/
  ```
- **Build:**
  ```
  cd $RUN/src && mvn -pl hbase-server -am install -DskipTests -Dhadoop.profile=3.0
  ```
> **Amendment A1 (stage 4, 2026-12-08, before the freeze; no run-1 reading existed).** B2a runbook. Run folder on `pc91`: `/mydata/jingsong-s4-hbase/hbase.hregion.memstore.mslab.chunksize-alloc-data.capacity-run1/` (`$RUN`; the "()" of the stem is dropped from the folder name and every path is quoted). The source copy is made with `copy-source.sh pc91:$RUN/src` (the pinned `rel/2.6.7` source with a git baseline) instead of the rsync above. The filed `mvn -pl hbase-server -am install` is replaced: installing from a case copy into the shared `~/.m2` is not allowed on these nodes, and the node already holds every `2.6.7` module. The probe (A2) is copied into the case copy and compiled from the pinned source with `mvn -B -pl hbase-server test-compile -Dhadoop.profile=3.0` (Maven online), then the classpath is written with the filed `dependency:build-classpath` command (`harness/unit-build.sh`); after a change to the probe only that class is recompiled with `javac` on the same classpath (`harness/probe-compile.sh`). Each run is `java -Xms512m -Xmx512m -cp hbase-server/target/test-classes:hbase-server/target/classes:<cp.txt> org.apache.hadoop.hbase.regionserver.MslabChunkProbe <args> <outdir> <tag>` on JDK 8 with its default (Parallel) GC (`harness/unit-run.sh run1`); stdout goes to `unit/run1/<tag>.out`.

- **Probe program:** create the file below at `$RUN/src/hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/MslabChunkProbe.java`. It is in that package because it uses package-private members: `ChunkCreator.instance`, `getChunk(int)`, `numberOfMappedChunks()`, `clearChunkIds()`, `MemStoreLABImpl.chunks`, `Chunk.getNextFreeOffset()`.

```java
package org.apache.hadoop.hbase.regionserver;

import java.lang.management.ManagementFactory;
import java.lang.management.MemoryMXBean;
import java.util.concurrent.atomic.AtomicReference;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.Cell;
import org.apache.hadoop.hbase.HBaseConfiguration;
import org.apache.hadoop.hbase.KeyValue;
import org.apache.hadoop.hbase.util.Bytes;

public class MslabChunkProbe {
  static final byte[] F = Bytes.toBytes("f"), Q = Bytes.toBytes("q");
  static final MemoryMXBean MX = ManagementFactory.getMemoryMXBean();

  static long usedAfterGc() { System.gc(); System.gc(); return MX.getHeapMemoryUsage().getUsed(); }

  /** KeyValue whose serialized size is exactly len: 20 B infrastructure + 8 B row + 1 + 1 + value. */
  static KeyValue cell(long i, int len) {
    byte[] row = Bytes.toBytes(i);
    KeyValue kv = new KeyValue(row, F, Q, 1L, new byte[len - 30]);
    if (kv.getSerializedSize() != len) throw new IllegalStateException("size " + kv.getSerializedSize());
    return kv;
  }

  public static void main(String[] a) throws Exception {
    String mode = a[0];
    final int chunk = Integer.parseInt(a[1]), maxAlloc = Integer.parseInt(a[2]);
    final int len = Integer.parseInt(a[3]), n = Integer.parseInt(a[4]);
    long h0 = usedAfterGc();
    ChunkCreator.instance = null;                                   // fresh singleton
    ChunkCreator.initialize(chunk, false, 1L << 30, 0f, 0f, null, 0.1f); // pool off: every chunk on-heap, unpooled
    final ChunkCreator cc = ChunkCreator.getInstance();
    Configuration conf = HBaseConfiguration.create();
    conf.setInt(MemStoreLAB.CHUNK_SIZE_KEY, chunk);
    conf.setInt(MemStoreLAB.MAX_ALLOC_KEY, maxAlloc);
    final MemStoreLABImpl lab = new MemStoreLABImpl(conf);

    if (mode.equals("fill")) {
      int copied = 0;
      for (int i = 0; i < n; i++) if (lab.copyCellInto(cell(i, len)) != null) copied++;
      long cap = 0, off = 0; int overruns = 0;
      for (Integer id : lab.chunks) {
        Chunk c = cc.getChunk(id);
        cap += c.getData().capacity(); off += c.getNextFreeOffset();
        if (c.getNextFreeOffset() > c.getData().capacity()) overruns++;
      }
      long h1 = usedAfterGc();
      System.out.printf("RESULT fill C=%d maxAlloc=%d len=%d n=%d copied=%d chunks=%d mapped=%d "
          + "sumCapacity=%d sumOffset=%d dataBytes=%d overruns=%d heapDelta=%d%n",
          chunk, maxAlloc, len, n, copied, lab.chunks.size(), cc.numberOfMappedChunks(),
          cap, off, (long) n * len, overruns, h1 - h0);
      lab.close();                                                  // control: release path
      System.out.printf("AFTERCLOSE mapped=%d heapDelta=%d%n", cc.numberOfMappedChunks(), usedAfterGc() - h0);
    } else {                                                        // "loop"
      final AtomicReference<String> out = new AtomicReference<>();
      final int[] atEnd = new int[1];
      Thread w = new Thread(() -> {
        try {
          Cell r = lab.copyCellInto(cell(0, len));
          atEnd[0] = cc.numberOfMappedChunks();
          out.set(r == null ? "NULL_BYPASS" : "COPIED");
        } catch (Throwable t) {
          atEnd[0] = cc.numberOfMappedChunks();
          cc.clearChunkIds(); lab.chunks.clear();                    // free heap so main can report
          out.set(t.getClass().getName());
        }
      }, "probe-worker");
      w.setDaemon(true);
      long t0 = System.nanoTime();
      w.start();
      while (out.get() == null && System.nanoTime() - t0 < 30_000_000_000L) {
        System.out.printf("SAMPLE t_ms=%d mapped=%d heapUsed=%d%n", (System.nanoTime() - t0) / 1_000_000,
            cc.numberOfMappedChunks(), MX.getHeapMemoryUsage().getUsed());
        Thread.sleep(50);
      }
      System.out.printf("RESULT loop C=%d maxAlloc=%d len=%d outcome=%s mappedAtEnd=%d elapsed_ms=%d%n",
          chunk, maxAlloc, len, out.get() == null ? "STILL_LOOPING_30s" : out.get(),
          out.get() == null ? cc.numberOfMappedChunks() : atEnd[0], (System.nanoTime() - t0) / 1_000_000);
      System.exit(0);
    }
  }
}
```

> **Amendment A2 (stage 4, 2026-12-08, before the freeze; no run-1 reading existed).** B2a probe and B2d instruments. The probe is `harness/MslabChunkProbe.java`: the program above with these changes and the same workload. (1) Heap is read with measure-lib `live-heap` (`jcmd GC.class_histogram` Total after `GC.run` + `GC.run_finalization`: live, reachable bytes, TLAB-free) on the probe's own pid, called from the probe, instead of `MemoryMXBean` used after `System.gc()`, which counts TLAB/eden space and was MBs off in earlier HBase cases. The same reading gives the live `OnheapChunk` instance count. (2) Fill mode: a discarded warm-up arm (same C and cell size, 2000 cells, closed and dropped) runs first; then a discarded reading `base0` and the baseline `base` (in the pre-freeze instcheck the first reading of a fresh JVM held 92–96 KB of one-time `int[]` that the next reading did not); then the measured fill; a `held` reading while the creator and the MSLAB are held in static fields; `close()`; a `closed` reading. The `Configuration` is static, so it is live at every reading. (3) Loop mode: the sampling loop survives an `OutOfMemoryError` in the main thread, and the worker's OOME message is printed. Resolution: live-heap Total and instance counts are exact for what is reachable at the GC; two readings of the same state differed by ≤ 2 KB in the instcheck.

- **Compile and classpath:**
  ```
  cd $RUN/src
  mvn -pl hbase-server test-compile -Dhadoop.profile=3.0
  mvn -pl hbase-server dependency:build-classpath -Dmdep.includeScope=test -Dmdep.outputFile=$RUN/cp.txt -Dhadoop.profile=3.0
  P="java -Xms512m -Xmx512m -cp hbase-server/target/test-classes:hbase-server/target/classes:$(cat $RUN/cp.txt) org.apache.hadoop.hbase.regionserver.MslabChunkProbe"
  ```
- **JVM options:** `-Xms512m -Xmx512m`, which sets a known ceiling for the loop mode.

**B2b. Knobs.**
- **Fill mode, C:** `C ∈ {65536, 2097152, 8388608}` (a small chunk, the default, and 4 × the default). `maxAlloc = 32768` for every run, so the precondition holds for all three and the cell routing is identical. Set C as the program argument; the program passes it to both `ChunkCreator.initialize` and the configuration.
- **Fill mode, data volume (sensitivity control):** `n ∈ {16384, 65536}`.
- **Loop mode:** `C = 65536`, `maxAlloc = 65536`, and the cell size `L ∈ {65532 (= C−4), 65533, 65534, 65536, 65537}`. A control run uses `maxAlloc = 32768`, `L = 65534`.

**B2c. Workload.**
- **Fill mode:** n cells of exactly 1000 B serialized, giving 65,536,000 B of data for n = 65536.
  - Each chunk holds `k = floor((C−4)/1000)` cells.
  - C = 64 KiB: k = 65, chunks = ceil(65536/65) = 1009.
  - C = 2 MiB: k = 2097, chunks = 32.
  - C = 8 MiB: k = 8388, chunks = 8.
  - In every case the data is about 1000× C (64 KiB), about 31× C (2 MiB) or about 7.8× C (8 MiB), so the check fails 1008, 31 or 7 times.
- **Loop mode:** one cell. A fresh chunk starts at offset 4, so a cell fits only if `4 + L ≤ C`. `L = 65532` fits; `65533 ≤ L ≤ 65536 = maxAlloc` never fits; `L = 65537 > maxAlloc` is routed around the MSLAB.

**B2d. Observables and instruments.**
- **The check's own operands, per chunk:** `getNextFreeOffset()` (the usage side) and `getData().capacity()` (the limit side). Summed over the MSLAB's chunks: `sumOffset` and `sumCapacity`.
- **Chunk counts:** `lab.chunks.size()` and `ChunkCreator.numberOfMappedChunks()`.
- **Heap:** `MemoryMXBean` heap used after `System.gc()`. This is only approximate.
- **Loop mode:** a sample every 50 ms of mapped chunks and heap used; the outcome; the elapsed time.
- **Not directly observable:** each individual `-1` return. It is inferred from the chunk count (one new chunk per failed check).

**B2e. Procedure.**
1. Build and compile as in B2a.
2. Fill runs:
   ```
   for C in 65536 2097152 8388608; do $P fill $C 32768 1000 65536 | tee -a $RUN/unit.txt; done
   $P fill 2097152 32768 1000 16384 | tee -a $RUN/unit.txt
   ```
3. Loop runs:
   ```
   for L in 65532 65533 65534 65536 65537; do $P loop 65536 65536 $L 1 | tee -a $RUN/unit-loop-$L.txt; done
   $P loop 65536 32768 65534 1 | tee -a $RUN/unit-loop-ctl.txt
   ```
4. Run `jps` and check that no `MslabChunkProbe` remains (each run ends with `System.exit`).

**B2f. Predictions.**

| Run | chunks | sumCapacity | sumOffset | overruns |
|---|---|---|---|---|
| fill C=65536, n=65536 | 1009 | 66,125,824 | 65,540,036 | 0 |
| fill C=2097152, n=65536 | 32 | 67,108,864 | 65,536,128 | 0 |
| fill C=8388608, n=65536 | 8 | 67,108,864 | 65,536,032 | 0 |
| fill C=2097152, n=16384 | 8 (16384/2097 → 8) | 16,777,216 | — | 0 |

- `copied = n` in every fill run.
- `sumCapacity / dataBytes` is between 1.00 and 1.03 for all three C values. It is never ≤ C.
- `heapDelta` is about `sumCapacity` (±10 MB).
- After `close()`: `mapped = 0`, and `heapDelta` returns to within a few MB of 0.

| Loop run | outcome | mappedAtEnd |
|---|---|---|
| L = 65532 | `COPIED` | 1 |
| L = 65533, 65534, 65536 | `java.lang.OutOfMemoryError` within 30 s (expected in under 5 s) | at least about 5,000 (≥ 60 % of 512 MiB / 64 KiB = 8192); SAMPLE lines show `mapped` rising monotonically |
| L = 65537 | `NULL_BYPASS` | 0 |
| maxAlloc = 32768, L = 65534 | `NULL_BYPASS` | 0 |

> **Amendment A3 (stage 4, 2026-12-08, before the freeze; no run-1 reading existed).** B2b/B2f. **Added runs P1–P3**, `fill C 32768 1000 1` for C ∈ {65536, 2097152, 8388608} (one cell): the unit tier's positive control. With less data than one chunk, MSLAB usage is exactly one chunk = C, so here usage does follow the knob (128× from 64 KiB to 8 MiB); the same probe and instruments must show it, so flat F1–F3 readings cannot come from instruments blind to C. **Bands** (frozen; computed per run from its own parameters by `harness/analyze_unit.py`), with k = floor((C−4)/1000):
>
> - Every fill run (F1–F4, P1–P3): copied = n; chunks = mapped = ceil(n/k); sumCapacity = chunks·C; sumOffset = n·1000 + 4·chunks; overruns = 0 (the table above; P runs: 1, C, 1004). F1–F3: sumCapacity/dataBytes ∈ [1.00, 1.03]; max/min of sumCapacity over the three C ≤ 1.05 (≈ 128 if usage followed C); ΔLive(F3)/ΔLive(F1) ≤ 1.1. Sensitivity: sumCapacity(F4)/sumCapacity(F2) ∈ [0.24, 0.26]. Positive control: ΔLive(P3)/ΔLive(P1) ≥ 100.
> - **Held heap, retained-copy trace.** Each chunk is its `byte[C]` (C + 16 B) plus its `OnheapChunk` (40 B), `HeapByteBuffer` (48 B), two `AtomicInteger` (32 B), a `chunkIdMap` ConcurrentHashMap node (32 B) with a boxed `Integer` key (16 B), and a node of `MemStoreLABImpl.chunks` (ConcurrentSkipListSet: 24 B, its `Integer` 16 B, index nodes < 24 B on average): ≤ 512 B per chunk besides the buffer, plus a constant ≤ 64 KiB (the `ChunkCreator`, the `MemStoreLABImpl`, the two maps' tables). The cells passed in and returned are garbage. Band: ΔLive(held − base) ∈ [sumCapacity − 16 KiB, sumCapacity + 512·chunks + 64 KiB] (16 KiB: instrument and baseline noise) and Δ`OnheapChunk`(held − base) = chunks. (Replaces "heapDelta is about sumCapacity (±10 MB)".)
> - **Release** (replaces "After close(): mapped = 0, and heapDelta returns to within a few MB of 0"). `close()` → `recycleChunks` → `putbackChunks` with no pool → `removeChunks` empties `chunkIdMap`, and `chunks.clear()` runs, but `close()` does not clear `currChunk`, so a closed MSLAB that is still reachable keeps its last chunk. Band: mapped after close = 0; Δ`OnheapChunk`(closed − base) = 1; ΔLive(closed − base) ∈ [C − 16 KiB, C + 64 KiB + 64·chunks] (a ConcurrentHashMap table does not shrink).
> - **Loop runs.** L = 65532: `COPIED`, mappedAtEnd = 1. L ∈ {65533, 65534, 65536}: outcome `java.lang.OutOfMemoryError`, mappedAtEnd ≥ ceil(0.6 × 512 MiB / C) = 4916 (the filed "at least about 5,000, ≥ 60 % of 8192" made exact), and ≥ 2 SAMPLE lines whose `mapped` never decreases and rises. L = 65537 and the control: `NULL_BYPASS`, 0. `heapUsed` in SAMPLE lines is recorded only.

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| Fill: `sumCapacity` ≈ data volume (65.5–67.1 MB) for all C; chunk count ≈ data / C | Usage does not follow the constraint, only the data. Claim confirmed. |
| Fill: `sumCapacity` ≤ C, or about a fixed multiple of C (for example 64 KiB vs 8 MiB totals differ by about 128×), or the copy fails or stops once C is reached | Usage follows the knob. Claim refuted. |
| Fill: `overruns > 0` | The check is broken (worse than claimed); report it. |
| Loop: `mapped` grows steadily and ends in OOME for L ∈ [C−3, C] while L = C−4 is `COPIED` with 1 chunk | Unbounded allocation behind the failed check. Claim confirmed. |
| Loop: L ∈ [C−3, C] returns quickly (`COPIED` or `NULL_BYPASS`) with a bounded chunk count | The edge path is bounded. Claim (second sentence) refuted. |
| Fill n = 16384 does not show about ¼ of the n = 65536 `sumCapacity`, or `close()` does not drop `mapped` to 0 | The instrument or positive control did not move. Not confirmed; check the probe. |
| Loop run hits `STILL_LOOPING_30s` with `mapped` flat | The worker is stuck elsewhere. Not confirmed; take a `jstack` of the worker. |

> **Amendment A4 (stage 4, 2026-12-08, before the freeze; no run-1 reading existed).** B2g. The rows are applied by the frozen `harness/analyze_unit.py`, in this order. **Refuted** if any of F1–F3 copies fewer than n cells or holds ≤ C, or max/min of sumCapacity over the three C is > 2 (part 1: usage follows or stops at C; effect `caps`), or any run with L ∈ [C−3, C] returns `COPIED` or `NULL_BYPASS` (part 2: the edge path is bounded; the effect stays as part 1 shows it). Else **Not confirmed** if a reading is missing or unparsable, a loop run hits `STILL_LOOPING_30s`, or a control band misses (F4 sensitivity, P1–P3 positive control, the release bands). Else **Partial** if any other band misses (an `overruns > 0` is reported as a finding). Else **Confirmed** (effect `does not cap`).

**B2h. Controls.**
- **Fixed workload:** the same cells and `maxAlloc` across all C values, so only C changes.
- **Sensitivity:** varying n shows the instrument tracks data volume, which is the positive control that usage does move.
- **Release:** `close()` shows the chunks are the memory being counted.
- **Boundary pair:** `L = C−4` fits and `L = C−3` loops, which isolates the 4-byte header plus the check.
- **Bypass:** `maxAlloc < L` shows the loop needs a cell to pass `maxAlloc`.
- **Pool:** the pool is off (`poolSizePercentage = 0`), so no pooled chunk is hidden from the count.

### B3. Cluster tier

**B3a. Environment and build.**
- **Host:** one Linux host with at least 6 GB free RAM and at least 5 GB free local disk under `$RUN`.
- **Build:**
  ```
  cd $RUN/src && mvn clean install -DskipTests -Dhadoop.profile=3.0 && mvn package assembly:single -DskipTests -Dhadoop.profile=3.0
  tar xzf hbase-assembly/target/hbase-2.6.7-bin.tar.gz -C $RUN
  H=$RUN/hbase-2.6.7
  ```
- **Daemons:** pseudo-distributed on the local filesystem: an HBase-managed ZooKeeper, one HMaster and one HRegionServer, each a separate JVM.
- **`$H/conf/hbase-env.sh`** (append):
  ```
  export JAVA_HOME=<jdk8>
  export HBASE_MANAGES_ZK=true
  export HBASE_LOG_DIR=$RUN/logs
  export HBASE_PID_DIR=$RUN/pids
  export HBASE_MASTER_OPTS="-Xms512m -Xmx512m"
  export HBASE_REGIONSERVER_OPTS="-Xms2g -Xmx2g -verbose:gc -XX:+PrintGCDetails -XX:+PrintGCDateStamps -Xloggc:$RUN/logs/rs-gc.log"
  ```
  The `-Xmx` in `*_OPTS` comes after `HEAP_SETTINGS` (`bin/hbase:894`), so it wins.
- **`$H/conf/hbase-site.xml`:**
  - `hbase.cluster.distributed=true`
  - `hbase.rootdir=file://$RUN/data/hbase`
  - `hbase.wal.dir=file://$RUN/data/wal`
  - `hbase.tmp.dir=$RUN/data/tmp`
  - `hbase.zookeeper.property.dataDir=$RUN/data/zk`
  - `hbase.zookeeper.quorum=localhost`
  - `hbase.unsafe.stream.capability.enforce=false` (required on the local filesystem)
  - `hbase.regionserver.optionalcacheflushinterval=0` (no timed flushes)
  - the knob keys from B3b
- **Ports:** before starting, check with `ss -ltn` that 2181, 16000, 16010, 16020 and 16030 are free. If not, set `hbase.zookeeper.property.clientPort`, `hbase.master.port`, `hbase.master.info.port`, `hbase.regionserver.port` and `hbase.regionserver.info.port` to free values.
- **Starting daemons:** start each one with `hbase-daemon.sh` (no SSH):
  ```
  $H/bin/hbase-daemon.sh start zookeeper; $H/bin/hbase-daemon.sh start master; $H/bin/hbase-daemon.sh start regionserver
  ```

> **Amendment A5 (stage 4, 2026-12-08, before the freeze; no run-1 reading existed).** B3a/B3e runbook. No `mvn install` or assembly from a case copy: the node's setup build is used, copied into the run folder (`$RUN/hbase` from `/mydata/jingsong-s4-hbase/hbase-2.6.7`; environment.md §4). Each arm is one call of `harness/cluster-run.sh run1 <arm> <kind> <C>` (kinds `C1`, `C2`, `C2CTL`; chain `harness/run-all.sh`) with a fresh arm folder `$RUN/cluster/run1/<arm>/` holding its own `conf/` (a fresh `hbase-site.xml` per arm, so every knob is reset; the filed keys, with `hbase.rootdir` and `hbase.zookeeper.property.dataDir` under the arm's `tmp/`), `logs/`, `pids/` (HBASE_CONF_DIR, HBASE_LOG_DIR and HBASE_PID_DIR exported) and fresh data. `HBASE_OPTS` is unset (bin/hbase then adds CMS on JDK 8). RegionServer: `-Xms2g -Xmx2g -XX:NativeMemoryTracking=summary`, GC log to `logs/rs-gc-%p.log` (one file per pid: after an RS exit, hbase-daemon.sh's cleanAfterRun starts a `zkcli` JVM with HBASE_REGIONSERVER_OPTS, which overwrote a shared GC log in the instcheck); it is started with `HBASE_NO_REDIRECT_LOG=1` (otherwise the wrapper's "Killed" message, written through its own non-append descriptor at offset 0, overwrote the JVM's OnOutOfMemoryError report in the `.out`, instcheck). Master `-Xms512m -Xmx512m`, ZooKeeper 256 MiB, shell 1 GiB. Default ports, checked free with measure-lib `leftovers`. Ready = master log `Master has completed initialization` and measure-lib `ready hbase regionserver`. The RS `/conf` page and the RS chunk-pool log lines are saved per arm (knob confirmation). Stop: `hbase-daemon.sh stop` regionserver, master, zookeeper, each followed by measure-lib `wait-exit` on the JVM pid (kill -9 after 120 s, logged).

**B3b. Knobs.**
All are set in `hbase-site.xml`; every change needs a restart of all daemons, because `ChunkCreator` is built once at RS start.
- **C1 (sizing):** `hbase.hregion.memstore.mslab.chunksize ∈ {65536, 2097152, 8388608}`, with `hbase.hregion.memstore.mslab.max.allocation=32768` and `hbase.hregion.memstore.chunkpool.maxsize=0.0`. With the pool off, flushed chunks are garbage and a live-object histogram shows only unflushed chunks.
- **C2 (edge loop):** `chunksize=2097152` and `max.allocation=2097152` (the precondition `≤` holds), with the chunk pool at its default.
  - Control C2-ctl: `max.allocation=262144` (the default).

**B3c. Workload.**
- **Loader:** a JRuby client `$RUN/load.rb` run by `hbase shell -n`. It writes NCELLS Puts, each with an 8-byte row key (`long i`), family `f`, qualifier `q` and a 970-byte value, which is 1000 B serialized (20 + 8 + 1 + 1 + 970). They go through a BufferedMutator.
  ```ruby
  java_import org.apache.hadoop.hbase.HBaseConfiguration
  java_import org.apache.hadoop.hbase.client.ConnectionFactory
  java_import org.apache.hadoop.hbase.client.Put
  java_import org.apache.hadoop.hbase.TableName
  java_import org.apache.hadoop.hbase.util.Bytes
  n = ENV['NCELLS'].to_i; vlen = ENV['VLEN'].to_i
  conn = ConnectionFactory.createConnection(HBaseConfiguration.create)
  bm = conn.getBufferedMutator(TableName.valueOf(ENV['TABLE']))
  f = Bytes.toBytes('f'); q = Bytes.toBytes('q'); v = Java::byte[vlen].new
  n.times { |i| p = Put.new(Bytes.java_send(:toBytes, [Java::long], i)); p.addColumn(f, q, v); bm.mutate(p) }
  bm.close; conn.close
  exit
  ```
- **C1 tables:**
  - `create 't1', {NAME=>'f'}, {MEMSTORE_FLUSHSIZE=>'1073741824'}` (one region, no flush during the load).
  - Load with `NCELLS=65536 VLEN=970 TABLE=t1`, which is 65,536,000 B of cell data. That is far above C (≥ 7.8× even for 8 MiB), so the check fails repeatedly.
  - Global memstore = 0.4 × 2 GiB ≈ 819 MiB, which is not reached.
- **C1 positive control:** `create 't2', {NAME=>'f'}, {MEMSTORE_FLUSHSIZE=>'16777216'}`, loaded the same way. Flush size is a cap known to bind: it flushes the region at 16 MiB of data.
- **C2 cell:** row `r1` (2 B), `f:q` and a value of `2097126` B, which gives L = 2,097,150 = C−2. That sits inside the window `(C−4, C]`, with a margin of ±1 B in case the server-side size differs slightly.
  - Shell command: `put 't3','r1','f:q','x'*2097126`.
  - Control cell: value `2096128` B (L = C−1000), which fits.
  - Both are well below `hbase.client.keyvalue.maxsize` and `hbase.server.keyvalue.maxsize` (10 MiB, `hbase-default.xml:581, 591`).
- **Duration:** about 1–3 minutes per C1 load; seconds for C2.

**B3d. Observables and instruments.**
- **MSLAB memory (primary):** `jcmd <RS pid> GC.class_histogram | grep -E 'regionserver\.(OnheapChunk|OffheapChunk)'`. This forces a full GC and counts live chunk objects; MSLAB bytes = count × C. The RS pid comes from `jps | grep HRegionServer`.
- **RS old-gen use:** `jstat -gcutil <pid> 1000`, plus the GC log.
- **Memstore accounting:** `curl -s 'http://localhost:16030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=Server'`, reading `memStoreSize`, `memStoreHeapSize` and `storeFileCount`.
- **Knob confirmation:** the RS log line `Allocating data MemStoreChunkPool with chunk size …`, or `poolSizePercentage is less than 0` when the pool is off (`ChunkCreator.java:472, 488`).
- **On disk:** `du -sb $RUN/data/hbase/data/default/t2` to see the flushed HFiles.
- **C2:**
  - RS liveness: `jps` and `ps -p <pid>`, every second.
  - The RS `.out` and `.log` files, looking for `java.lang.OutOfMemoryError` and `Run out of memory; RSRpcServices will abort itself immediately`.
  - `jstat -gcutil <pid> 250` for the heap climb.
- **Not directly observable:** individual `alloc` returns and the per-chunk offsets. These are covered in B2.

**B3e. Procedure.**
1. Build and configure (B3a). For each C1 value of C:
   1. Set the keys.
   2. `rm -rf $RUN/data $RUN/logs/*`.
   3. Start ZooKeeper, HMaster and the RegionServer; wait until `status` in `hbase shell` shows 1 live server.
   4. Confirm the chunk-size line in the RS log.
2. `create 't1' …` and `create 't2' …` (B3c). Wait 30 s. Baseline: `B = OnheapChunk count`, plus the JMX `memStoreSize`.
3. Run `NCELLS=65536 VLEN=970 TABLE=t1 $H/bin/hbase shell -n $RUN/load.rb`. Wait 30 s. Read the histogram count `N1`, the JMX values and `jstat`.
4. Run the same load with `TABLE=t2`. Wait 60 s, so that flushes complete. Read `N2` and `du` of t2.
5. Stop the RegionServer, then the master, then ZooKeeper, each with `hbase-daemon.sh stop …`. Check `jps`. Repeat from step 1 for the next C.
6. **C2:**
   1. Set `chunksize=2097152`, `max.allocation=2097152` and the default pool. Wipe the data, start the daemons, and `create 't3', 'f'`.
   2. Start `jstat -gcutil <rspid> 250 > $RUN/c2-jstat.txt &`.
   3. Control first: `echo "put 't3','c1','f:q','x'*2096128" | timeout 120 $H/bin/hbase shell -n`, which should succeed. Then `count 't3'`.
   4. Trigger: `echo "put 't3','r1','f:q','x'*2097126" | timeout 180 $H/bin/hbase shell -n`. Record the time T0, then poll `jps` each second for 120 s.
   5. Stop all daemons that are still running, kill the `jstat`, and run `rm -rf $RUN/data`. Do not restart the RS on this rootdir (see B4).
7. **C2-ctl:** repeat step 6 with `max.allocation=262144`. The same `r1` put should succeed and the RS should stay up.

> **Amendment A6 (stage 4, 2026-12-08, before the freeze; no run-1 reading existed).** B3c/B3d/B3e workload and instruments. **C1:** t0, t1 and t2 are created with `SPLIT_POLICY => 'org.apache.hadoop.hbase.regionserver.DisabledRegionSplitPolicy'` (under the default SteppingSplitPolicy t2's one region splits once its store files pass 2 × 16 MiB, and B3f assumes one region per table). Warm-up: a discarded table t0 loaded with 2000 cells by the same loader and flushed (`flush 't0'`), and one measure-lib `direct` call (starts the RS's local management agent), before the baseline; then 30 s. Readings B, N1 (30 s after the t1 load) and N2 (60 s after the t2 load) are measure-lib `live-heap` on the RS (live `OnheapChunk` instances and live Total; replaces the raw `jcmd … | grep` and `jstat`), each with the count of `Finished flush of … for <encoded region>` lines per table in the RS log at that moment. JMX `memStoreSize`/`memStoreHeapSize`/`storeFileCount` (measure-lib `jmx`), the `du` and HFile list of t2 are recorded only: minor compactions merge t2's flush files, so a file count is not a flush count. The loader `harness/load.rb` is the filed one plus a final `LOADED <n>` line. **C2/C2CTL:** table `t3` only. The RS also runs with `-XX:+PrintClassHistogramBeforeFullGC` (a class histogram in the GC log before every full GC: the only reading of the chunk count during a loop that lasts seconds; `harness/extract-c2.sh` extracts the `OnheapChunk` lines). Control put `c1` with L = C − 1000, then a read-back of its value length; trigger put `r1` with L = C − 2 under `timeout 180`; the RS pid is polled every 1 s for 120 s (RSS recorded); if the RS survives, the trigger cell is read back and liveness checked 30 s later. Data are removed with the arm folder; nothing restarts on a C2 rootdir.

**B3f. Predictions.**

| C | N1 − B (t1, no flush) | (N1 − B) × C |
|---|---|---|
| 65536 | ≈ 1009 (±5) | ≈ 63–64 MiB |
| 2097152 | ≈ 32 (±2) | ≈ 64–68 MiB |
| 8388608 | ≈ 8 (±1) | ≈ 64–72 MiB |

- **C1, unflushed table t1:** (N1 − B) × C is between 60 and 75 MiB for every C. It never approaches C alone, and it does not grow 128× from the smallest C to the largest.
- **C1 JMX:** `memStoreSize` (data) rises by about 65.5 MB for every C (cell bytes, independent of C). `jstat` old-gen use rises by at least about 64 MiB.
- **Positive control t2:** live chunks attributable to t2 satisfy `(N2 − N1) × C ≤ about 16 MiB + C`, which is at most 4 chunks at 8 MiB and at most about 260 at 64 KiB. t2's directory holds at least 3 HFiles totalling about 50–65 MB. So memory follows the flush-size cap while it ignores C.
- **C2 control (C−1000):** the put succeeds; the live chunk count rises by 1.
- **C2 trigger (C−2):**
  - The shell put does not return a success.
  - Within 60 s of T0 (expected in under 10 s), old gen reaches about 100 %, and the HRegionServer JVM disappears from `jps`.
  - The `.out` or `.log` file shows `java.lang.OutOfMemoryError: Java heap space`, followed by `kill -9` or the RSRpcServices abort line.
  - The HMaster stays up and logs the RS as dead.
- **C2-ctl (`max.allocation=262144`):** the same put succeeds and the RS stays alive; the cell bypasses the MSLAB.

> **Amendment A7 (stage 4, 2026-12-08, before the freeze; no run-1 reading existed).** B3f exact bands (frozen; `harness/analyze_cluster.py`). **C1 arm with C**, k = floor((C−4)/1000). Validity: `/conf` chunksize = C and max.allocation = 32768; RS log `data poolSizePercentage is less than 0`; both loads print `LOADED 65536`; t1 has no flush at N1 or N2. Core: Δ`OnheapChunk`(N1 − B) = ceil(65536/k) ± the filed tolerance (1009 ± 5, 32 ± 2, 8 ± 1); (N1 − B)·C ∈ [0.96, 1.2] × 65,536,000 B (the filed 60–75 MiB); ΔLive(N1 − B) ∈ [(N1 − B)·C − 4 MiB, (N1 − B)·C + 24 MiB]. Retained-copy trace for that band: the chunk buffers; per cell a `ByteBufferChunkKeyValue` (≈ 40 B) and its ConcurrentSkipListMap node and index share (≈ 32 B), ≈ 4.7 MB for 65,536 cells; ≤ 512 B of objects per chunk; the client's request cells, the RPC cell blocks and the WAL entries are released after each batch (instcheck, C = 1 MiB, 20,000 cells: ΔLive − chunks·C = +1.6 MB); −4/+24 MiB covers RS background objects. Across the three arms max/min of (N1 − B)·C ≤ 1.2. Positive control (flush size, a cap known to bind on the same memstore memory): t2's flush count at N2 ≥ floor(65,536,000 / (1.5 × 16 MiB)) = 2 (a flush overshoots its threshold: +23 % in the instcheck; replaces "at least 3 HFiles") and Δ`OnheapChunk`(N2 − N1) ≤ ceil(16 MiB / (k·1000)) + 1 = 260 / 10 / 4 chunks (at the reading t2 holds < 16 MiB of heap, so < 16 MiB of data, plus one partly filled chunk). JMX memstore sizes and old-gen use are recorded only. **C2** (C = 2 MiB, max.allocation = 2 MiB): validity: `/conf` both keys; RS log `Allocating data MemStoreChunkPool`; control put rc 0 with the RS alive, its value read back at 2,096,128 B. Trigger: the RS JVM is gone within 60 s of the trigger start; its `.out` shows `java.lang.OutOfMemoryError` and the `kill -9` OnOutOfMemoryError action; the shell put does not report success; the last pre-full-GC histogram shows ≥ 0.5 × 2 GiB / C = 512 `OnheapChunk` instances. **C2CTL** (max.allocation unset = 262144): the control as in C2; trigger put rc 0, its value read back at 2,097,126 B, the RS alive 30 s later, no OOME in the `.out`. Dropped from the filed list: "C2 control: the live chunk count rises by 1" (with the pool on, a pooled chunk may be reused, so 0 or 1) and "the HMaster logs the RS as dead" (recorded only).

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| (N1 − B) × C ≈ 64 MiB for all three C, and t2 is bounded by flush size | Usage follows the data and the flush-size cap, not the chunk size. Claim confirmed. |
| (N1 − B) × C ≤ C, or a constant chunk count across C (so bytes scale with C) | The chunk size caps usage. Claim refuted. |
| Writes block or fail once one chunk is full | The constraint acts as a cap. Claim refuted. |
| t2 not bounded (chunks ≈ t1's), or no HFiles | The positive control did not move. Not confirmed; check the flush settings and timing. |
| N1 − B ≈ 0 (no chunks seen) | The MSLAB is not active or the histogram is wrong. Not confirmed; check `hbase.hregion.memstore.mslab.enabled` and the class names. |
| C2: RS dies by OOME after the C−2 put, while the C−1000 put and the C2-ctl run survive | The failed check drives unbounded allocation. Claim confirmed. |
| C2: the C−2 put succeeds and the RS stays up with heap flat | The edge path is bounded. Claim (second sentence) refuted. |
| C2: the RS dies in the control runs too | The cause is something other than the check. Not confirmed; investigate heap sizing. |

> **Amendment A8 (stage 4, 2026-12-08, before the freeze; no run-1 reading existed).** B3g. The rows are applied by the frozen `harness/analyze_cluster.py`, in this order. **Refuted** if a C1 arm shows Δ`OnheapChunk`(N1 − B) ≤ 1, or the three arms' chunk counts are within 1.5× of each other (bytes then scale with C), with effect `caps`; or if the C2 trigger put succeeds with the RS up (part 2 refuted). Else **Not confirmed** if a reading is missing, a validity check fails, or a control misses (t2 positive control, the C2 control put, C2CTL). Else **Partial** if any other band misses. Else **Confirmed** (effect `does not cap`).

**B3h. Controls.**
- **Fixed workload:** the same loader, cell size and table settings across all C values; only C changes, which the startup log line confirms.
- **Baseline subtraction:** subtracting B removes chunks held by `hbase:meta` and other system regions.
- **Pool off:** with the pool off in C1, flushed chunks cannot hide in the pool.
- **Positive control (t2):** the flush-size cap shows that the histogram and JMX values do track a cap that binds.
- **C2 isolation:** the control cell (C−1000) and the C2-ctl run (`max.allocation` below C−4) show that only cells in `(C−4, maxAlloc]` cause the crash. Plain RS heap pressure (a 2 MiB put on a 2 GiB heap) does not.

**B4. Risks and cleanup.**
- **Disk:** data, WALs, ZooKeeper data and logs all stay under `$RUN` on local disk (≤ 1 GB per run); nothing is on shared storage. The build output stays under `$RUN/src`, and the shared tree is untouched.
- **Ports:** see B3a. Change the ports if they are already in use.
- **Memory:** 2 GiB RS + 512 MiB master + about 200 MB ZooKeeper; the unit tier is 512 MiB per JVM.
- **C2 kills the RS on purpose.**
  - The edit is appended to the WAL before the memstore write (`HRegion.java:4676` then `4689`). If it reached the WAL, restarting an RS on the same rootdir would replay it into the memstore and could crash again.
  - Therefore never restart on the C2 rootdir: stop the master and ZooKeeper (`hbase-daemon.sh stop master`, `… stop zookeeper`) and `rm -rf $RUN/data`.
  - The `timeout` wrapper ends the hung shell client.
- **Cleanup after every run:**
  - `hbase-daemon.sh stop regionserver|master|zookeeper`, then `jps`. No `HRegionServer`, `HMaster`, `HQuorumPeer`, `MslabChunkProbe` or `jstat` may remain; `kill` any that do.
  - `rm -rf $RUN/data`. Keep `$RUN/logs` for the results.

## C. Sources read

- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/Chunk.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/OnheapChunk.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/OffheapChunk.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MemStoreLAB.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MemStoreLABImpl.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/ChunkCreator.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegionServer.java (1804-1831, 3736)
- hbase-server/src/main/java/org/apache/hadoop/hbase/master/HMaster.java (291, 954)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/SegmentFactory.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/Segment.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/AbstractMemStore.java (grep)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HStore.java (262, 362-390)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/StoreUtils.java (173-179)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/CompactingMemStore.java (54-57)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegion.java (4618-4689, grep)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RSRpcServices.java (1638-1658)
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/CallRunner.java (160-180)
- hbase-server/src/main/java/org/apache/hadoop/hbase/util/TableDescriptorChecker.java (111-121)
- hbase-common/src/main/java/org/apache/hadoop/hbase/KeyValueUtil.java (52-57), KeyValue.java (constants)
- hbase-common/src/main/resources/hbase-default.xml (342-349, 581-600, 770-800)
- conf/hbase-env.sh, conf/hbase-site.xml, bin/hbase (894-897), bin/start-hbase.sh (grep)
- hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/TestMemStoreLAB.java, TestMemStoreChunkPool.java, TestMemstoreLABWithoutPool.java (grep)

## D. Stage-4 feedback

**2026-12-08/09, stage 4 (autonomous worker, queue order 64, node `pc91`).** Results: [`../../../stage4-runtime-verification/jingsong/results/hbase.hregion.memstore.mslab.chunksize-alloc-data.capacity()--autonomous.md`](../../../stage4-runtime-verification/jingsong/results/hbase.hregion.memstore.mslab.chunksize-alloc-data.capacity()--autonomous.md). The audit applied amendments A1–A8 above (2026-12-08, before any run-1 reading); frozen sha256 `2a4267aff7c44700e5a6e4b6b589fc955a508accc9f042943a761af9b1d7958b`.
- **Unit (B2): Confirmed — does not cap.** Live MSLAB bytes were 66,125,824 / 67,108,864 / 67,108,864 for 65,536,000 B of cells at C = 64 KiB / 2 MiB / 8 MiB, and live heap followed them. The positive control P1–P3 showed usage = C with one cell (ratio 125.7). L ∈ {C−3, C−2, C} ended in `OutOfMemoryError` after 7,436 chunks, while L = C−4 fit in one chunk and L > maxAlloc bypassed the MSLAB.
- **Cluster (B3): Confirmed — does not cap.** t1's chunks were 1,009 / 32 / 8 (63–64 MiB) at the three C. The flush-size control t2 flushed 4 times and kept ≤ 19 chunks. The C2 trigger put (L = C−2) killed the RegionServer by OOME after 979 × 2 MiB chunks, while the C−1000 put and the max.allocation = 262,144 control survived.
- **Effect:** does not cap. **Outcome class: true negative.**
- **Findings (feedback):** the `(C−4, maxAlloc]` window of Ground (3) is real at runtime: the precondition at `MemStoreLABImpl.java:105` should subtract the 4-byte chunk header, as `forceCopyOfBigCellInto` does. Idle stores each hold a full chunk that memstore accounting does not count. `close()` leaves `currChunk` set, so a closed, still-reachable MSLAB keeps one chunk; the filed B2f "after close, heapDelta returns to about 0" missed it (corrected in A3 before the freeze).

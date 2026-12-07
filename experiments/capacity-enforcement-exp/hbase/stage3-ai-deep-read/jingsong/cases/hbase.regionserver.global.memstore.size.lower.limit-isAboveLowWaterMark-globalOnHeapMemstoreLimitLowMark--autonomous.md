# hbase.regionserver.global.memstore.size.lower.limit — verification solution  <!-- file: cases/hbase.regionserver.global.memstore.size.lower.limit-isAboveLowWaterMark-globalOnHeapMemstoreLimitLowMark--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | [`RegionServerAccounting.java:102`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RegionServerAccounting.java#L102). That line is not an `if`: it is the assignment `globalOnHeapMemstoreLimitLowMark = (long) (globalOnHeapMemstoreLimit * globalMemStoreLimitLowMarkPercent)` in the `else` (off-heap) branch of the `if (this.memType == MemoryType.HEAP)` at [`RegionServerAccounting.java:96`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RegionServerAccounting.java#L96), in `setGlobalMemStoreLimits`. The comparison that uses the value it sets is [`RegionServerAccounting.java:203`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RegionServerAccounting.java#L203) in `isAboveLowWaterMark`. The file name uses that method as the main enforcement point. |
| Pinned source | `rel/2.6.7` |
| Session / date | autonomous agent, 2026-12-07 |
| Estimate | `positive`. With an off-heap memstore and the heap-memory tuner turned on, line 102 recomputes the on-heap low water mark from the tuned on-heap limit. `isAboveLowWaterMark` then compares the RS-wide memstore heap size against that mark, and crossing it starts global-pressure flushes that release memstore heap, so the memstore's heap level follows `lower.limit × tuned limit`. Caveats: the mark is soft (writes block only at the higher mark), and the heap size compared does not include the on-heap cell objects, so real heap is about 1.7× the compared value. |
| Ground | — |

## A. Constraint trace

**A1. The constraint.**
- **Name:** `hbase.regionserver.global.memstore.size.lower.limit` (configuration key).
- **Declared at:** [`MemorySizeUtil.java:44`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/io/util/MemorySizeUtil.java#L44-L45) as `MEMSTORE_SIZE_LOWER_LIMIT_KEY`.
- **hbase-default.xml:** `hbase-common/src/main/resources/hbase-default.xml:322` has an empty `<value>` and says "Defaults to 95% of hbase.regionserver.global.memstore.size (0.95)".
- **Unit:** a fraction of the global memstore limit, a float. It is not a byte size.
- **Default:** Because the XML value is empty, the key is unset at runtime. The Java constant `DEFAULT_MEMSTORE_SIZE_LOWER_LIMIT = 0.95f` (`MemorySizeUtil.java:55`) wins through `getGlobalMemStoreHeapLowerMark` (`MemorySizeUtil.java:200-229`).
- **Parsing:** The value is read with `Float.parseFloat`. Values above 1.0 are clamped to 1.0 (`:205-208`). There is no lower bound, so 0 or a negative value is accepted.
- **Deprecated key not used here:** With an off-heap memstore, `RegionServerAccounting` calls `getGlobalMemStoreHeapLowerMark(conf, memType == HEAP)` (`RegionServerAccounting.java:59-60`) with `honorOldConfig=false`. The deprecated `hbase.regionserver.global.memstore.lowerLimit` is therefore ignored on this path (`MemorySizeUtil.java:212`).

The operand at the check, `globalOnHeapMemstoreLimitLowMark`, is the product of two sources:
1. **This fraction** (field `globalMemStoreLimitLowMarkPercent`, `RegionServerAccounting.java:59`).
2. **The on-heap global memstore limit** `globalOnHeapMemstoreLimit`. At construction it is `maxHeap × hbase.regionserver.global.memstore.size` (`MEMSTORE_SIZE_KEY`, `MemorySizeUtil.java:39`). The fraction is valid in (0, 0.8]; the default is 0.4 (`:53`), or `hbase.regionserver.global.memstore.memory.size` in bytes if that is set (`:160-194`, `:259-267`; `RegionServerAccounting.java:72-74`). At line 102 the limit is instead the tuner's new value: `HeapMemoryManager` computes `newMemstoreSize = maxHeapSize × memstoreSize` (`HeapMemoryManager.java:400`) and passes it through `MemStoreFlusher.setGlobalMemStoreLimit` (`MemStoreFlusher.java:835-838`) to `setGlobalMemStoreLimits` (`RegionServerAccounting.java:95-105`). The tuner's value is clamped to `[hbase.regionserver.global.memstore.size.min.range, …max.range]` (`HeapMemoryManager.java:55-58, 360-368`).

**When line 102 is reached.** All three conditions must hold:
- **(a) Off-heap memstore:** `hbase.regionserver.offheap.global.memstore.size` > 0 (MB, `MemorySizeUtil.java:50-51`) and MSLAB enabled (`hbase.hregion.memstore.mslab.enabled`, default true). See `MemorySizeUtil.java:232-252`.
- **(b) Tuner on:** the memstore min/max range keys differ from the memstore fraction, or the block-cache range keys differ from the block-cache fraction (`HeapMemoryManager.java:131-199`). Neither is the default, so line 102 is dead code in a default configuration.
- **(c) Tuner returns a change:** the tuner (`hbase.regionserver.heapmemory.tuner.class`, default `DefaultHeapMemoryTuner`) returns `needsTuning`, and the heap-occupancy alarm is not raised (`HeapMemoryManager.java:289-316`).

**How it is set.** All of these keys go in `hbase-site.xml` and need a RegionServer restart. `RegionServerAccounting` is built once at `HRegionServer.java:689`, and none of these keys is re-read by `update_config`.

**Reader:** the RegionServer (`HRegionServer`, through `RegionServerAccounting`, `MemStoreFlusher` and `HeapMemoryManager`).

**A2. What it caps.** It caps RegionServer **JVM heap** held by memstores when the memstore *data* is off-heap. The compared quantity is `getGlobalMemStoreHeapSize()`: the RS-wide sum of `heapSizeChange` deltas (`RegionServerAccounting.java:125-127, 143-147`).

For an off-heap MSLAB this sum is only the per-cell index entry, `ClassSize.CONCURRENT_SKIPLISTMAP_ENTRY` (`Segment.java:346-360`, `MutableSegment.java:126-128`, `ClassSize.java:301-302`). With compressed oops that entry is 40 B, plus segment overheads. The cell object itself (`ByteBufferChunkKeyValue`, a 32 B on-heap POJO) is counted in **off-heap** size through `offHeapSizeChange` → `cell.heapSize()` (`Segment.java:363-376`, `ByteBufferKeyValue.java:40-41, 263-268`).

`lower.limit` turns the on-heap limit into the level at which background global-pressure flushing starts.

**A3. Mechanism.**
1. **Constructor** (`RegionServerAccounting.java:55-76`). The off-heap memstore gives `memType = NON_HEAP` and `globalMemStoreLimit = offheapMB × 2^20`. The two on-heap values are set as `globalOnHeapMemstoreLimit = getOnheapGlobalMemStoreSize(conf)` and `globalOnHeapMemstoreLimitLowMark = (long)(globalOnHeapMemstoreLimit × pct)` (`:72-74`).
2. **Tuner path.** `HeapMemoryTunerChore.tune()` (`HeapMemoryManager.java:319-420`) calls `memStoreFlusher.setGlobalMemStoreLimit(newMemstoreSize)` (`:408`), which reaches `setGlobalMemStoreLimits`. In the off-heap branch of the `if` at [`RegionServerAccounting.java:96`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RegionServerAccounting.java#L96), line 101 sets the on-heap limit and **line 102** recomputes the on-heap low mark. The arithmetic is `long × float`, which is evaluated in float: about 24 bits of precision, so the result is exact only to roughly 1 part in 1.7×10^7 (≤ 32 B at ~400 MB). After that, `setGlobalMemStoreLimit` calls `reclaimMemStoreMemory()` (`MemStoreFlusher.java:837`).
3. **The check.** `isAboveLowWaterMark()`, off-heap branch:
   - First the off-heap test: `getGlobalMemStoreOffHeapSize() >= globalMemStoreLimitLowMark` gives `ABOVE_OFFHEAP_LOWER_MARK` (`:199-202`).
   - Otherwise [`if (getGlobalMemStoreHeapSize() >= globalOnHeapMemstoreLimitLowMark)`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RegionServerAccounting.java#L203) gives `ABOVE_ONHEAP_LOWER_MARK` (`:203-206`).
   - Otherwise the result is `NORMAL`.
4. **Callers.**
   - Every client mutation RPC calls `reclaimMemStoreMemory()` (`RSRpcServices.java:672, 1069, 1235, 3018`). If the RS is above the low mark but below the high mark, that call only wakes the flush thread (`MemStoreFlusher.java:779-784`).
   - Each `FlushHandler` loops on `isAboveLowWaterMark()` (`:324`). When the result is not `NORMAL`, it calls `flushOneForGlobalPressure(type)` (`:334`). For `ABOVE_ONHEAP_*` that method picks the region with the largest memstore heap size (`:150-160, 194-197`, `HRegionServer.java:3276-3284`), logs `Flush of region … due to global heap pressure. Flush type=ABOVE_ONHEAP_LOWER_MARK, Total Memstore Heap size=…` (`MemStoreFlusher.java:272-279`) and flushes it. It then re-queues a wakeup (`:345`), and this repeats until the result is `NORMAL`.
   - `getFlushPressure()` (`RegionServerAccounting.java:217-223`) uses the same operand: heap size / on-heap low mark. That feeds the `PressureAwareFlushThroughputController`, which throttles flush I/O (`throttle/PressureAwareFlushThroughputController.java:77`).
5. **Outcomes.**
   - Below the mark: nothing happens.
   - At or above the mark: one region at a time is flushed in the background, and **writes are not blocked**.
   - Writes block only at the **high** mark, `getGlobalMemStoreHeapSize() >= globalOnHeapMemstoreLimit` (`:178-181`), inside `reclaimMemStoreMemory` (`MemStoreFlusher.java:713-776`).
6. **Bypass and overshoot.**
   - (i) The mark is soft. Usage keeps growing during a flush and can reach the on-heap high mark if writes outpace the flushes. The hard cap is the high mark.
   - (ii) The compared quantity leaves out the on-heap `ByteBufferChunkKeyValue` objects (32 B each), which are counted off-heap. Java's `ConcurrentSkipListMap` index nodes (about 0.5 × 24 B per entry on average) are also only approximated. Real memstore heap is therefore about (24 + 12 + 32)/40 ≈ 1.7× the operand.
   - (iii) The mark is checked only when a flush handler wakes: on a mutation RPC or every `hbase.server.thread.wakefrequency` (10 s, `MemStoreFlusher.java:126`). Usage can therefore pass the mark by up to the edits applied since the last check.
   - (iv) The fields `globalOnHeapMemstoreLimit` and `…LowMark` are not `volatile` (`RegionServerAccounting.java:47-48`). The tuner chore writes them and the handler threads read them. In practice the new values become visible through the lock operations in the flush queue, but the JMM does not guarantee it.
   - (v) If the off-heap low mark trips first, the flush type is `ABOVE_OFFHEAP_LOWER_MARK` and this operand is never consulted.
   - (vi) A `lower.limit` ≤ 0 makes the mark 0. The flush thread then spins, flushing whatever region has data, sleeping 1 s when none does (`MemStoreFlusher.java:334-343`).

**A4. Other consumers.** These use the same heap outside this mark's control:
- the block cache (`hfile.block.cache.size`, resized by the same tuner at `HeapMemoryManager.java:404`);
- RPC call queues and request buffers;
- client-side and RPC copies of cells before MSLAB copies them; the originals become garbage;
- scanner results;
- the `ByteBufferChunkKeyValue` POJOs and part of the skip-list index (see A3 6(ii));
- per-region flush (`hbase.hregion.memstore.flush.size`, compared against heap + off-heap size, `HRegion.java:5225-5227`) and per-region blocking (`HRegion.java:5113`). Both act on the same memstores independently of this mark;
- periodic flushes (`hbase.regionserver.optionalcacheflushinterval`);
- WAL-count-driven flushes;
- the off-heap memstore chunks themselves (direct memory), bounded by `hbase.regionserver.offheap.global.memstore.size`.

**A5. Evidence beyond the source.**
- `hbase-default.xml:301-331` (descriptions of `global.memstore.size` and `.lower.limit`) and `:785-791` (`offheap.global.memstore.size`).
- Existing tests: `hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/TestRegionServerAccounting.java:101-112` checks the off-heap `ABOVE_ONHEAP_LOWER_MARK` at the constructor-time limit, never after `setGlobalMemStoreLimits`. `TestHeapMemoryManager.java:332-365, 857-879` covers the off-heap tuner case and the pluggable-tuner pattern.
- No external documents were relied on.

## B. Verification solution

**B1. Claim under test.** In a RegionServer with an off-heap memstore, after the heap-memory tuner changes the on-heap memstore limit to T, the RS starts global-pressure flushes (`ABOVE_ONHEAP_LOWER_MARK`) when the accounted memstore heap size reaches `(long)(T × lower.limit)`. The memstore heap level therefore moves with both `lower.limit` and T. The claim is false if the trigger point stays at the constructor-time mark `(long)(0.4·maxHeap × lower.limit)` after tuning, or does not move with `lower.limit`.

### B2. Unit tier

**B2a. Environment and build.**
- **Machine and source:** a Linux host with JDK 8 and Maven ≥ 3.5. Copy the source to local disk: `rsync -a <shared source copy>/ $RUN/src/` (`$RUN` is a local-disk directory with ≥ 20 GB free). Do all work in `$RUN/src`.
- **Build:** `cd $RUN/src && mvn -pl hbase-server -am install -DskipTests -Dhadoop.profile=3.0`.
- **Test file:** add one test file, `hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/TestS3OnHeapLowMark.java`, in the copy only. It is in package `org.apache.hadoop.hbase.regionserver` so it can call the package-private `setGlobalMemStoreLimits`, `getGlobalOnHeapMemStoreLimit` and `getRegionServerAccounting()`.
- **JUnit style:** JUnit 5 like `TestRegionServerAccounting`, with `@Tag(SmallTests.TAG)` for U1 and `@Tag(MediumTests.TAG)` for U2.
- **JVM:** the surefire default `-Xmx2200m` (pom `surefire.Xmx`). `MaxDirectMemorySize` defaults to the same value.

**B2b. Knobs.**
- **U1 (accounting only):**
  - `lower.limit` L ∈ {0.95 (default), 0.75, 0.5, 0.25}, plus two edge values: 1.5 (should clamp to 1.0) and the deprecated `hbase.regionserver.global.memstore.lowerLimit=0.2` alone (should be ignored, giving 0.95).
  - Tuned limit T passed to `setGlobalMemStoreLimits` ∈ {none, 0.6·M, 0.2·M, 0.1·M}, where M = `MemorySizeUtil.safeGetHeapMemoryUsage().getMax()`. T is varied to show that line 102 drives the mark both up and down.
  - All values are set with `conf.set(...)` on a fresh `HBaseConfiguration`.
  - Fixed settings: `hbase.regionserver.global.memstore.size=0.4`, `hbase.regionserver.offheap.global.memstore.size=1024` (MB; MSLAB stays at its default, true).
- **U2 (mini cluster, one RS):**

  | Case | Memstore | Tuner | L | Expected on-heap limit OL | Expected low mark LM |
  |---|---|---|---|---|---|
  | a | off-heap | off | 0.95 | 0.2·M | 0.19·M |
  | b | off-heap | off | 0.50 | 0.2·M | 0.10·M |
  | c | off-heap | on → 0.1 | 0.95 | 0.1·M | 0.095·M |
  | d | off-heap | on → 0.1 | 0.50 | 0.1·M | 0.05·M |
  | e (positive control) | on-heap, `offheap…size=0` | on → 0.1 | 0.50 | 0.1·M | 0.05·M |

  Case e takes the heap branch, lines 97-99 and check line 195. Case pairs c/a and d/b isolate line 102.

  Configuration common to all cases (`UTIL.getConfiguration()` before `startMiniCluster(1)`):
  - Memstore and off-heap: `hbase.regionserver.global.memstore.size=0.2`, `hbase.regionserver.offheap.global.memstore.size=1536` (cases a-d), `hbase.regionserver.global.memstore.size.lower.limit=L`.
  - Flush suppression: `hbase.hregion.memstore.flush.size=2147483648`, `hbase.hstore.blockingStoreFiles=200`, `hbase.regionserver.optionalcacheflushinterval=0`.
  - Tuner alarm: `hbase.heap.occupancy.low_water_mark=1.01`, so the heap-occupancy alarm never suppresses tuning. The surefire JVM has no `-Xms`, so used/committed is often ≥ 0.95.
  - Tuner keys (cases c-e): `hbase.regionserver.global.memstore.size.min.range=0.1`, `hbase.regionserver.global.memstore.size.max.range=0.2`, `hfile.block.cache.size.min.range=0.4`, `hfile.block.cache.size.max.range=0.4`, `hbase.regionserver.heapmemory.tuner.period=1000`, `hbase.regionserver.heapmemory.tuner.class=org.apache.hadoop.hbase.regionserver.TestS3OnHeapLowMark$FixedTuner`, `s3.fixedtuner.memstore=0.1`, `s3.fixedtuner.blockcache=0.4`. The heap check stays within limits: 20+40+20 ≤ 100 at the max range, and 10+40+20 at the tuned value.

**B2c. Workload.**
- **U1:** call `incGlobalMemStoreSize(0, h, 0)` / `decGlobalMemStoreSize(0, h, 0)` on a fresh `RegionServerAccounting`. Data and off-heap stay at 0, so the off-heap test at line 199 cannot fire. Binary-search the smallest heap size H* for which `isAboveLowWaterMark() == ABOVE_ONHEAP_LOWER_MARK`, over [0, 2·M], at most 64 steps. Inc/dec to each probe value and reset to 0 after each probe.
- **U2:**
  - **Table:** `t` with family `f` and 4 regions (splits `000003000000`, `000006000000`, `000009000000`).
  - **Rows:** `String.format("%012d", i)`, qualifier `q`, empty value, `Durability.SKIP_WAL`, sent with `table.put(List<Put>)` in batches of 10 000.
  - **Per-cell accounting (compressed oops):**
    - heap 40 B;
    - off-heap `align(32 + (8 + 26 + 0))` = 72 B. The key is 2+12+1+1+1+8+1 = 26 B.
  - **Reaching the marks:** with M ≈ 2200 MiB (read M at runtime), LM_a ≈ 418 MiB ≈ 11.0 M cells. Write until three `ABOVE_ONHEAP_*` flushes have been seen, or 13 M cells (≈ 1.2 × OL_a/40 B), whichever comes first. The cap exceeds every case's high mark.
  - **Off-heap stays below its own mark:** at 11 M cells off-heap is ≈ 755 MiB, below the off-heap low mark of 0.95 × 1536 = 1459 MiB.
  - **Per-region flush cannot fire:** a region holds ≈ ¼ × (418 + 755) MiB ≈ 293 MiB, far below the 2 GiB flush size.

**B2d. Observables and instruments.**
- **U1:**
  - H* (the measured operand);
  - `getGlobalOnHeapMemStoreLimit()`;
  - `getFlushPressure()` at H*, which should be ≈ 1.0;
  - the flush type returned.
- **U2:**
  - **Listener:** registered on `rs.getMemStoreFlusher().registerFlushRequestListener(...)`. For each flush it records `(type, rs.getRegionServerAccounting().getGlobalMemStoreHeapSize(), getGlobalMemStoreOffHeapSize(), time)`. The listener is called with `type = isAboveLowWaterMark()` at flush start (`MemStoreFlusher.java:628, 662-673`).
  - **Sampler:** a thread samples `getGlobalMemStoreHeapSize()` every 50 ms.
  - **Tuning:** `getGlobalOnHeapMemStoreLimit()` before and after tuning.
  - **Log:** `Flush of region … Flush type=…` lines in the test log.
  - **Derived values:**
    - H_first = heap size at the first `ABOVE_ONHEAP_LOWER_MARK` event;
    - H_max = maximum sampled value;
    - the count of `ABOVE_OFFHEAP_*` events.
- **Not directly observable:** `globalOnHeapMemstoreLimitLowMark` itself (private; `getGlobalMemStoreLimitLowMark()` returns the *off-heap* mark). It is inferred as H* in U1 and bracketed by H_first in U2. Real heap bytes are not measured in this tier (see B3).

**B2e. Procedure.**
1. Write `TestS3OnHeapLowMark` with:
   - `public static class FixedTuner implements HeapMemoryTuner`: `setConf` stores the conf; `tune()` returns `new TunerResult(true)` with `setMemStoreSize(conf.getFloat("s3.fixedtuner.memstore",0.4f))` and `setBlockCacheSize(conf.getFloat("s3.fixedtuner.blockcache",0.4f))`.
   - `long boundary(RegionServerAccounting a)`: the binary search from B2c.
   - U1 tests:
     1. `u1Constructor(L)`: no tuning; expect H* = `(long)(acc.getGlobalOnHeapMemStoreLimit() * L)`.
     2. `u1Tuned(L, Tfrac)`: call `acc.setGlobalMemStoreLimits((long)(M*Tfrac))`, then assert `getGlobalOnHeapMemStoreLimit() == (long)(M*Tfrac)` and H* = `(long)((long)(M*Tfrac) * L)`, with L as a float so the float multiplication of line 102 is reproduced.
     3. `u1HeapModeControl`: `offheap…size=0`, same calls; the boundary goes through lines 97-99 / 195.
     4. Edge tests: L=1.5 → H* = T; old key 0.2 alone → H* = (long)(T×0.95f).

     Print one line per run, `U1 L=… T=… Hstar=… expected=… pressureAtHstar=…`.
   - U2 test `u2(case)`: start a mini cluster with the case's conf. For c-e, wait ≤ 30 s until `getGlobalOnHeapMemStoreLimit() == (long)(M*0.1)` and log the wait time. Register the listener, start the sampler, write as in B2c, stop the sampler and print a summary: `U2 case=… M=… OL=… LMexp=… Hfirst=… Hmax=… nOnheapLower=… nOnheapHigher=… nOffheap=… cells=…`. Then `UTIL.shutdownMiniCluster()`. Select the case with a system property, e.g. `-Ds3.case=c`.
2. Run U1: `cd $RUN/src && mvn -pl hbase-server test -Dtest=TestS3OnHeapLowMark#u1* -Dhadoop.profile=3.0 2>&1 | tee $RUN/u1.log`.
3. Run U2 once per case, each in its own `mvn` invocation. `ChunkCreator` is a JVM singleton (`ChunkCreator.java:120-129`), so on-heap and off-heap cases must not share a JVM:
   `for c in a b c d e; do mvn -pl hbase-server test -Dtest=TestS3OnHeapLowMark#u2 -Ds3.case=$c -Dhadoop.profile=3.0 -DforkCount=1 -DreuseForks=false 2>&1 | tee $RUN/u2-$c.log; done`.
   Check that surefire passes `-Ds3.case` to the fork. If it does not, use `-DargLine="-Ds3.case=$c ..."` while keeping the default `-Xmx2200m`, or split the test into one method per case.
4. Collect the summary lines: `grep -h "^U[12] " $RUN/u1.log $RUN/u2-*.log`.

**B2f. Predictions.** All values are bytes, with M read at runtime.
- **U1:**
  - Every case: H* = `(long)(base × L)`, exactly. `base` is the constructor's `(long)(M×0.4)` or the tuned T. `getFlushPressure()` at H* is in [1.0, 1.0+1e-6].
  - Ratios: with L=0.5, H* is 2/3 of its value at T=0.6M for T=0.4M (constructor), 1/3 for T=0.2M and 1/6 for T=0.1M.
  - Edges: L=1.5 → H* = T; old key alone → H* = (long)(T×0.95f).
  - The heap-mode control obeys the same formula through line 97.
- **U2:**
  - LM_exp = `(long)(OL × L)`, where OL is the observed on-heap limit after tuning.
  - **Trigger point:** for every case, LM_exp ≤ H_first ≤ LM_exp + 16 MiB. Each batch adds ≈ 0.4 MiB of heap, and the flush thread is woken on every batch.
  - **Expected values (M ≈ 2200 MiB):**
    - a: H_first ≈ 418 MiB
    - b: ≈ 220 MiB
    - c: ≈ 209 MiB
    - d: ≈ 110 MiB
    - e: ≈ 110 MiB
  - **Ratios:** H_first(c)/H_first(a) ≈ 0.5 and H_first(d)/H_first(b) ≈ 0.5, each ±5%.
  - **Flush types:** nOffheap = 0 in a-d. Case e records `ABOVE_ONHEAP_LOWER_MARK` as well.
  - **Peak:** H_max ≤ OL + 16 MiB in every case.
  - **What disproves the claim:**
    - H_first(c) ≈ H_first(a), or H_first(d) ≈ H_first(b): line 102 has no effect.
    - H_first(b) ≈ H_first(a): the low-mark fraction is ignored off-heap.

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| U1 H* = (long)(T×L) for every T and L | Line 102 and the check at 203 work as traced. |
| U1 H* after `setGlobalMemStoreLimits(T)` still equals (long)(0.4M×L) | Line 102 is not reached or not used. **Claim wrong.** |
| U2 H_first(c,d) ≈ half of H_first(a,b), and flush type is `ABOVE_ONHEAP_LOWER_MARK` | The tuned on-heap low mark governs when memstore heap is released. **Claim supported.** |
| U2 H_first(c) ≈ H_first(a) | The tuned mark is not effective in the running RS (for example a visibility problem, or the tuner never ran). **Claim wrong** unless the tuning wait in step 1 timed out (then it is a setup failure). |
| U2 first flush type is `ABOVE_OFFHEAP_*`, or per-region flushes occur before any global one | The workload or config did not isolate the on-heap mark. Inconclusive; fix the sizing. |
| Case e matches its prediction but c/d do not | The workload and instruments work, and the off-heap tuned path (line 102) is what fails. |
| Case e also fails | The harness is broken. Inconclusive. |

**B2h. Controls.**
- Case pair a/c differs only in the tuner, and b/d likewise.
- Case pair a/b differs only in L.
- Case e is the positive control: it is the on-heap path with the same tuned limit.
- U1 removes all RS and timing effects.
- Large `memstore.flush.size`, `blockingStoreFiles=200`, `optionalcacheflushinterval=0` and SKIP_WAL remove per-region, periodic and WAL-count flushes. The listener records every flush with its type, so any other flush cause is visible.
- The off-heap limit is set so the off-heap mark cannot trip first (B2c arithmetic). nOffheap = 0 confirms it.

### B3. Cluster tier

**B3a. Environment and build.**
- **Host:** one Linux host with ≥ 10 GB free RAM, ≥ 30 GB free local disk under `$RUN`, JDK 8 (JDK 11 also works) and Maven ≥ 3.5.
- **Build:**
  1. `rsync` the source to `$RUN/src`.
  2. `cd $RUN/src && mvn clean install -DskipTests -Dhadoop.profile=3.0 && mvn package assembly:single -DskipTests -Dhadoop.profile=3.0`.
  3. `tar xzf hbase-assembly/target/hbase-2.6.7-bin.tar.gz -C $RUN`, then `export HBASE_HOME=$RUN/hbase-2.6.7`.
- **Daemons:** pseudo-distributed on the local filesystem. HBase starts its own ZooKeeper, one HMaster and one HRegionServer.
- **Tuner jar** (`$RUN/tuner`): the same `FixedTuner` as in B2, in its own package `s3` and file `s3/FixedHeapMemoryTuner.java`. Build it with `javac -cp "$($HBASE_HOME/bin/hbase classpath)" -d $RUN/tuner/classes s3/FixedHeapMemoryTuner.java && jar cf $RUN/tuner/fixed-tuner.jar -C $RUN/tuner/classes .`.
- **`$HBASE_HOME/conf/hbase-env.sh`** (append):
  ```
  export JAVA_HOME=<jdk8>
  export HBASE_LOG_DIR=$RUN/logs
  export HBASE_PID_DIR=$RUN/pids
  export HBASE_MANAGES_ZK=true
  export HBASE_HEAPSIZE=1G
  export HBASE_CLASSPATH=$RUN/tuner/fixed-tuner.jar
  export HBASE_REGIONSERVER_OPTS="-Xms2g -Xmx2g -XX:MaxDirectMemorySize=4g -XX:+UseG1GC"
  ```
  The RS options come after `-Xmx1G` on the java command line, so they win (`bin/hbase:642, 870, 897`). Setting `-Xms` equal to `-Xmx` makes committed = max.
- **`hbase-site.xml`** (base, all runs):
  - Placement and data: `hbase.cluster.distributed=true`, `hbase.rootdir=file://$RUN/data/hbase`, `hbase.wal.dir=file://$RUN/data/wal`, `hbase.tmp.dir=$RUN/data/tmp`, `hbase.zookeeper.property.dataDir=$RUN/data/zk`, `hbase.unsafe.stream.capability.enforce=false`.
  - Memstore and flush suppression: `hbase.regionserver.global.memstore.size=0.4`, `hbase.hregion.memstore.flush.size=2147483648`, `hbase.hstore.blockingStoreFiles=200`, `hbase.regionserver.optionalcacheflushinterval=0`.
  - Instruments: `hbase.regionserver.metrics.period=1000`, `hbase.heap.occupancy.low_water_mark=1.01`.
  - Logging: add `logger.MSF.name=org.apache.hadoop.hbase.regionserver.MemStoreFlusher` and `logger.MSF.level=DEBUG` to `conf/log4j2.properties` (optional; the INFO lines are enough).

**B3b. Knobs.** Every change edits `hbase-site.xml` and needs a full restart with a wiped data directory.

| Run | `offheap.global.memstore.size` (MB) | Tuner | `lower.limit` L |
|---|---|---|---|
| R0 (positive control) | 0 (on-heap) | off | 0.50 |
| R1 | 3072 | off | 0.95 |
| R2 | 3072 | off | 0.50 |
| R3 | 3072 | on, fixed 0.2 | 0.95 |
| R4 | 3072 | on, fixed 0.2 | 0.50 |
| C3 (optional) | 3072 | on, fixed 0.4 (no change) | 0.95 |

- **Tuner off:** omit the range keys, so the log shows `tuneOn=false`.
- **Tuner on:** add `hbase.regionserver.global.memstore.size.min.range=0.1`, `hbase.regionserver.global.memstore.size.max.range=0.4`, `hfile.block.cache.size.min.range=0.4`, `hfile.block.cache.size.max.range=0.4`, `hbase.regionserver.heapmemory.tuner.class=s3.FixedHeapMemoryTuner`, `hbase.regionserver.heapmemory.tuner.period=5000`, `s3.fixedtuner.memstore=0.2` (0.4 for C3) and `s3.fixedtuner.blockcache=0.4`.
- **Why these values:**
  - L=0.95 versus 0.5 halves the mark.
  - Tuning 0.4 → 0.2 halves the base limit through line 102.
  - The 3072 MB off-heap limit keeps the off-heap mark out of the way (B3c).

**B3c. Workload.**
- **Command:** `$HBASE_HOME/bin/hbase pe --nomapred --presplit=8 --valueSize=8 --writeToWAL=false --autoFlush=false --splitPolicy=org.apache.hadoop.hbase.regionserver.DisabledRegionSplitPolicy --rows=6000000 sequentialWrite 4`. This writes 24 M one-cell rows: row 26 B, family `info0`, qualifier `0`, value 8 B. PE sets in-memory compaction NONE, so a `DefaultMemStore` is used.
- **Per-cell accounting:**
  - heap 40 B;
  - off-heap `align(32 + 60)` = 96 B, where the KeyValue is 8 + 44 + 8 = 60 B.
- **Arithmetic (M = 2048 MiB):**

  | Run | OL | LM | Cells to reach LM |
  |---|---|---|---|
  | R1 | 819.2 MiB | 778.2 MiB | 20.4 M |
  | R2 | 819.2 MiB | 409.6 MiB | 10.7 M |
  | R3 | 409.6 MiB | 389.1 MiB | 10.2 M |
  | R4 | 409.6 MiB | 204.8 MiB | 5.4 M |
  | R0 | 819.2 MiB | 409.6 MiB | on-heap per-cell heap is larger |

  The 24 M cells exceed every LM and also R1's high mark (21.5 M cells).
- **Off-heap stays below its own mark:** at R1's high mark off-heap is ≈ 21.5 M × 96 B ≈ 1.97 GiB, below the off-heap low mark of 0.95 × 3072 = 2918 MiB.
- **Per-region flush cannot fire:** a region holds at most ≈ (0.82 + 1.97)/8 GiB ≈ 0.35 GiB, below the 2 GiB flush size.
- **Duration:** a few minutes per run.

**B3d. Observables and instruments.**
1. **RS log** `$RUN/logs/hbase-*-regionserver-*.log`:
   - `globalMemStoreLimit=…, globalMemStoreLimitLowMark=…, Offheap=true|false` at start;
   - `HeapMemoryManager … Starting, tuneOn=…`;
   - `Setting block cache heap size to X and memstore heap size to Y` (tuner applied);
   - every `Flush of region … due to global heap pressure. Flush type=T, Total Memstore Heap size=H, Total Memstore Off-Heap size=O` line;
   - `Blocking updates: global memstore heapsize …` lines (high mark reached).
2. **On-heap limit:** the RS UI memory stats show it (`curl -s http://localhost:16030/rs-status | grep -i -A2 "on.heap"`; source `serverMetricsMemoryStats.jsp:68`). Read it once after tuning, before the load.
3. **JMX:** `curl -s 'http://localhost:16030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=Server'`, sampled every 1 s by a shell loop into a CSV. Fields:
   - `memStoreHeapSize`, `memStoreOffHeapSize`, `memStoreSize` (store aggregates refreshed every 1 s);
   - `flushQueueLength`, `updatesBlockedTime`.

   Also sample `java.nio:type=BufferPool,name=direct` `MemoryUsed`.
4. **Real heap.**
   - `jstat -gc <rspid> 1000` throughout.
   - Once after the load ends, with the memstore left in place (it stays below LM): `jcmd <rspid> GC.class_histogram | grep -E 'ByteBufferChunkKeyValue|ConcurrentSkipListMap\$(Node|Index)'`. This forces a full GC, so do it only at the end, after first reading `memStoreHeapSize` from `/jmx`.
5. **Process:** `jps -l` and `jcmd <rspid> VM.flags | grep -E 'MaxHeapSize|MaxDirectMemorySize'` to check the RS JVM sizes.

Not directly observable: the private low-mark field. It is bracketed by the first `ABOVE_ONHEAP_LOWER_MARK` line's H and the JMX series.

**B3e. Procedure** (per run, R0 to R4 and optionally C3):
1. **Pre-checks.** `jps` shows no HBase or ZK process. `ss -ltn | grep -E ':(2181|16000|16010|16020|16030)\b'` is empty. Run `rm -rf $RUN/data $RUN/logs/*` and write that run's `hbase-site.xml`.
2. **Start.** Run `$HBASE_HOME/bin/start-hbase.sh` and wait until `echo "status" | $HBASE_HOME/bin/hbase shell -n` reports 1 live server.
3. **Check the start-up state.**
   - Record `jcmd … VM.flags` and the start-up log lines: `Offheap=true` except R0, and `tuneOn` as expected.
   - For R3, R4 and C3, wait for `Setting … memstore heap size to` and check that Y = (long)(maxHeap × 0.2), or ×0.4 for C3. maxHeap is the JVM's reported max, ≈ 2147483648 with G1 and `-Xms=-Xmx`.
   - Record the UI on-heap limit (OL).
4. **Start the JMX sampler.** `while sleep 1; do echo "$(date +%s),$(curl -s '…sub=Server' | python3 -c '…print memStoreHeapSize,memStoreOffHeapSize,flushQueueLength,updatesBlockedTime')"; done > $RUN/jmx-$R.csv &`. Start `jstat -gc <rspid> 1000 > $RUN/jstat-$R.txt &` as well.
5. **Run the workload** from B3c, timed with `/usr/bin/time -v`.
6. **After PE exits:**
   - wait 15 s;
   - read `memStoreHeapSize` once;
   - run the `jcmd GC.class_histogram` from B3d 4;
   - stop the samplers.
7. **Extract the flush lines.** `grep -E "due to global heap pressure|Blocking updates|Setting block cache" $RUN/logs/*regionserver*.log > $RUN/flushes-$R.txt`.
8. **Stop and clean up.** Run `$HBASE_HOME/bin/stop-hbase.sh` and `$HBASE_HOME/bin/hbase-daemon.sh stop zookeeper` if ZK is still up. Check that `jps` shows no `HMaster`, `HRegionServer` or `HQuorumPeer`; `kill` any leftover by PID from `$RUN/pids`. Archive `$RUN/logs` to `$RUN/archive/$R/`.

**B3f. Predictions** (M = maxHeap; MiB values for M = 2048 MiB).
- **First trigger:** the first `Flush type=ABOVE_ONHEAP_LOWER_MARK` line has H in [LM, LM + 32 MiB], with 4 clients × ≤ 2 MiB write buffers in flight:

  | Run | LM | H_first upper bound |
  |---|---|---|
  | R1 | 778 MiB | ≤ 810 |
  | R2 | 410 MiB | ≤ 442 |
  | R3 | 389 MiB | ≤ 421 |
  | R4 | 205 MiB | ≤ 237 |
  | R0 | 410 MiB | ≤ 442 |
  | C3 | as R1 | as R1 |

- **No off-heap flushes:** no `ABOVE_OFFHEAP_*` lines in R1-R4.
- **Tuned on-heap limit:** in R3 and R4 the UI on-heap limit is 0.2·M (≈ 410 MiB), against 0.4·M in R1, R2 and C3.
- **Steady state** (from the first global flush to the end of the load), JMX `memStoreHeapSize`:
  - maximum ≤ OL + 32 MiB in all runs;
  - for the L=0.5 runs (R2, R4, R0): maximum ≤ LM + 100 MiB, and no `Blocking updates` lines are expected, because OL−LM ≥ 205 MiB of headroom;
  - time-averaged level ratios against R1 within ±25%: R2/R1 ≈ 0.53, R3/R1 ≈ 0.50, R4/R1 ≈ 0.26.
- **Real heap:** the histogram after the load gives (instances × size) for `ByteBufferChunkKeyValue` + `ConcurrentSkipListMap$Node` + `$Index`. That sum is 1.5-1.9 × `memStoreHeapSize`, about 1.7 by A3 6(ii). jstat old-gen use after the full GC orders R4 < R3 ≈ R2 < R1 by roughly the same ratios.
- **Falsification:**
  - R3 ≈ R1 and R4 ≈ R2 in H_first and level: the line-102 path does not govern usage.
  - R2 ≈ R1: `lower.limit` is ignored off-heap.

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| R3/R4 trigger at ≈ 0.5 × R1/R2's H_first, with flush type `ABOVE_ONHEAP_LOWER_MARK`, and the memstore heap level halves | The tuned on-heap low mark (line 102) governs real memstore heap. **Claim confirmed.** |
| R2 triggers at ≈ 0.53 × R1 | `lower.limit` governs the trigger. **Claim confirmed** for the constructor path. |
| R3 ≈ R1 although the tuner log shows `memstore heap size to ≈0.2·M` | The tuned mark is not enforced. **Claim wrong.** |
| No `Setting … memstore heap size` line in R3/R4 | The tuner did not run (config or alarm). Inconclusive; fix the setup. |
| `ABOVE_OFFHEAP_*` lines, or per-region flushes, before the on-heap global flush | The workload did not isolate the mark. Inconclusive. |
| R0 behaves as predicted but R1-R4 show no global flushes | The off-heap path is broken. **Claim wrong** for this constraint. |
| R0 fails too | The instrument or workload is broken. Inconclusive. |
| C3 ≈ R1 | Running the tuner alone has no effect; only the change in limit does. Supports attributing R3's effect to line 102. |
| Histogram ratio ≫ 2 or ≪ 1.3 | The A3 6(ii) accounting gap is mis-sized. Record it; the claim about the trigger still stands. |

**B3h. Controls.**
- R0 is the positive control: the standard on-heap path, the same L and the same workload. It shows the instruments detect a low mark that is known to bind.
- R1/R3 and R2/R4 differ only in the tuner change; C3 separates the tuner running from the limit changing.
- R1/R2 differ only in L.
- Flush suppression (large flush size, `blockingStoreFiles=200`, no periodic flush, no WAL, disabled splits) rules out other flush triggers. Every flush is logged with its type.
- The off-heap limit is sized so the off-heap mark cannot trip first (B3c arithmetic).
- Same host, same build, a fresh data directory per run, and `-Xms=-Xmx` keep heap metrics comparable.

**B4. Risks and cleanup.**
- **Disk:** about 24 M rows × ~70 B per run. HFiles are ≈ 2 GB plus compaction temp space, and runs are wiped between. Build ≈ 5 GB plus `~/.m2`.
- **Memory:**
  - unit tier ≈ 2.2 GB heap + ≤ 1.5 GB direct;
  - cluster RS 2 GB heap + ≤ 4 GB direct, master 1 GB, ZK ≈ 1 GB.

  Check `free -g` first.
- **Ports:** 2181, 16000, 16010, 16020 and 16030. Check they are free before each run and do not run two runs at once.
- **Placement:** every data, log, PID and tmp path is under `$RUN` on local disk. Nothing goes in the shared source tree; the test file and tuner source live only in the `$RUN` copy.
- **Leftover processes:** after each run, `stop-hbase.sh`, then `jps` must show no `HMaster`, `HRegionServer`, `HQuorumPeer` or PE client. Kill leftovers by PID from `$RUN/pids`, and stop the background `curl`/`jstat` loops with `kill %1 %2`. For the unit tier, check that no surefire fork or `MiniHBaseCluster` JVM remains (`jps | grep -i surefire`).
- **Final cleanup:** `rm -rf $RUN/data`; keep `$RUN/archive`.

## C. Sources read

- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RegionServerAccounting.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/util/MemorySizeUtil.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MemStoreFlusher.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HeapMemoryManager.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/DefaultHeapMemoryTuner.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HeapMemoryTuner.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegionServer.java (lines 689, 1804-1833, 2335-2365, 3276-3284, 4000-4024)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegion.java (lines 942, 5106-5126, 5225-5227)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/Segment.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MutableSegment.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/ChunkCreator.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/CompactingMemStore.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HStore.java (lines 365-395)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MemStoreLAB.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/ByteBufferChunkKeyValue.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MetricsRegionServerWrapperImpl.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RSRpcServices.java (grep for reclaimMemStoreMemory)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/FlushRequestListener.java
- hbase-server/src/main/resources/hbase-webapps/regionserver/serverMetricsMemoryStats.jsp
- hbase-common/src/main/java/org/apache/hadoop/hbase/ByteBufferKeyValue.java
- hbase-common/src/main/java/org/apache/hadoop/hbase/util/ClassSize.java
- hbase-common/src/main/java/org/apache/hadoop/hbase/HConstants.java
- hbase-common/src/main/resources/hbase-default.xml
- hbase-hadoop-compat/src/main/java/org/apache/hadoop/hbase/regionserver/MetricsRegionServerSource.java
- hbase-hadoop-compat/src/main/java/org/apache/hadoop/hbase/regionserver/MetricsHeapMemoryManagerSource.java
- hbase-hadoop2-compat/src/main/java/org/apache/hadoop/hbase/regionserver/MetricsRegionServerSourceImpl.java
- hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/TestRegionServerAccounting.java
- hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/TestHeapMemoryManager.java
- hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/TestRequestsPerSecondMetric.java
- hbase-mapreduce/src/test/java/org/apache/hadoop/hbase/PerformanceEvaluation.java
- bin/hbase, conf/hbase-env.sh, conf/hbase-site.xml, pom.xml (surefire argLine)

## D. Stage-4 feedback

none yet

# hbase.hregion.memstore.flush.size — verification solution  <!-- file: cases/hbase.hregion.memstore.flush.size-isFlushSize-getMemStoreFlushSize--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | [`HRegion.java:5226`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegion.java#L5226) — `return size.getHeapSize() + size.getOffHeapSize() > getMemStoreFlushSize();` in `isFlushSize(MemStoreSize)`. The comparison is a `return` expression, not an `if`; the `if` statements that act on it are its two callers, [`HRegion.java:8614`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegion.java#L8614) (`requestFlushIfNeeded`, the normal write path) and [`HRegion.java:5570-5571`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegion.java#L5570-L5571) (recovered-edits replay). Name parts: constraint `hbase.hregion.memstore.flush.size`, function `isFlushSize`, operand `getMemStoreFlushSize()` (file name drops the `()`). |
| Pinned source | `rel/2.6.7` |
| Session / date | autonomous agent, 2026-12-07 |
| Estimate | `positive` — the per-region memstore (heap + off-heap) is compared with this limit after every write batch and during WAL replay; crossing it requests a flush (async) or flushes inline (replay), and the derived hard block at `flush.size × hbase.hregion.memstore.block.multiplier` rejects writes, so a region's memstore oscillates between ~0 and ~flush.size and can never exceed ~4 × flush.size plus one in-flight batch. |
| Ground | — |

## A. Constraint trace

**A1. The constraint.**
- **Name:** `hbase.hregion.memstore.flush.size` (exact key, no placeholder).
- **Kind:** configuration key (long, bytes), with a per-table override.
- **Declared:** [`HConstants.java:482-483`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-common/src/main/java/org/apache/hadoop/hbase/HConstants.java#L482-L483) as `HREGION_MEMSTORE_FLUSH_SIZE = ConfigKey.LONG("hbase.hregion.memstore.flush.size", v -> v > 0)`. `hbase-default.xml:723-729` gives `134217728`.
- **Unit:** bytes. Compared with the memstore's **heap size + off-heap size** (not its data size).
- **Default:** the Java fallback `TableDescriptorBuilder.DEFAULT_MEMSTORE_FLUSH_SIZE = 1024*1024*128L` (`hbase-client/.../TableDescriptorBuilder.java:229`) and the `hbase-default.xml` value `134217728` are the same number (128 MiB). Since `hbase-default.xml` is always loaded, the XML value is what `conf.getLong` returns; they cannot disagree.
- **How the effective value is resolved** (`HRegion.setHTableSpecificConf`, `HRegion.java:929-943`):
  1. The table attribute `MEMSTORE_FLUSHSIZE` (`TableDescriptorBuilder.java:114`, read by `getMemStoreFlushSize()` at `TableDescriptorBuilder.java:1056-1057`, which returns -1 when unset) wins if it is > 0 (`HRegion.java:933-935`).
  2. Otherwise `conf.getLong("hbase.hregion.memstore.flush.size", 128 MiB)` (`HRegion.java:936-937`). Here `conf` is a `CompoundConfiguration` of the RegionServer conf overlaid with the table descriptor's values (`HRegion.java:795`), so a table-level `CONFIGURATION => {'hbase.hregion.memstore.flush.size' => ...}` also overrides `hbase-site.xml`.
  3. The result goes into the field `memstoreFlushSize` (`HRegion.java:694`, `939`), which `getMemStoreFlushSize()` returns (`HRegion.java:8563-8565`).
- **Related sources** (not the primary one): the table attribute `MEMSTORE_FLUSHSIZE`; `hbase.hregion.memstore.block.multiplier` (`HConstants.java:473-479`, default 4), which gives the hard limit `blockingMemStoreSize = memstoreFlushSize × mult` (`HRegion.java:940-942`).
- **Sanity floor:** `TableDescriptorChecker.java:111-123` rejects a table whose effective flush size is below `hbase.hregion.memstore.flush.size.limit` (default 1 MiB). It throws when `hbase.table.sanity.checks` is true (the default), so test values must be ≥ 1 MiB.
- **How it is set:** `hbase-site.xml` on the RegionServer, a table attribute (`create`/`alter ... MEMSTORE_FLUSHSIZE => N`), or the table's `CONFIGURATION` map.
- **Restart or online:** it is read only when an `HRegion` is constructed (`HRegion.java:842`). `HRegion.onConfigurationChange` (`HRegion.java:8527-8539`) does not reread it, so `update_config` does not change it for regions that are already open. A site change needs the RegionServer restarted (or the regions reopened). A table `alter` takes effect online because it reopens the regions.
- **Who reads it:** the RegionServer, per region (the client never reads it). The HMaster reads it for the sanity check and, separately, for its own local master region (`MasterRegionFlusherAndCompactor.java:129` sets the key on that region's private conf from its own setting).

**A2. What it caps.** RegionServer **memory**: the per-region memstore (on heap by default; off heap only when `hbase.regionserver.offheap.global.memstore.size` > 0), i.e. the cells written but not yet flushed. The quantity compared is `MemStoreSize.getHeapSize() + getOffHeapSize()` of the region's `memStoreSizing` (`HRegion.java:5226`). This is HBase's own accounting of the cell bytes plus per-cell index overhead (`HRegion.getMemStoreHeapSize()` at `HRegion.java:1411-1413`). The cap is soft: crossing it asks for a flush. The hard cap is the derived `blockingMemStoreSize`. There is also a disk effect: each size-triggered flush writes one HFile of about one flush-size worth of data per store, so the limit sets HFile granularity, not total disk.

**A3. Mechanism.**
1. **Write path** (`batchMutate`, `HRegion.java:4585-4609`; it serves put, delete, increment, append, checkAndMutate and replay batches):
   1. `checkResources()` runs before each mini-batch (`HRegion.java:4592`).
   2. `doMiniBatchMutate` applies up to `hbase.regionserver.minibatch.size` (20000) operations to the memstore and raises `memStoreSizing`.
   3. `requestFlushIfNeeded()` then runs (`HRegion.java:4602`). [`if (isFlushSize(this.memStoreSizing.getMemStoreSize()))`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegion.java#L8614) calls `requestFlush()` when the region's heap + off-heap exceeds [`getMemStoreFlushSize()`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegion.java#L5226). The same check follows `processRowsWithLocks` (`HRegion.java:7819`).
2. **Flush request** (`HRegion.java:8619-8642`):
   1. `requestFlush()` returns at once if `rsServices == null` (a standalone `HRegion` in a test).
   2. Otherwise `requestFlush0` sets `writestate.flushRequested` once (later requests are no-ops until the flush runs) and calls `rsServices.getFlushRequester().requestFlush(this, tracker)` (`HRegion.java:8636`).
   3. `MemStoreFlusher.requestFlush` (`MemStoreFlusher.java:457-482`) queues a non-delayed `FlushRegionEntry`.
   4. A `FlushHandler` thread (`MemStoreFlusher.java:308-322`) polls it and runs `flushRegion` → `region.flushcache` (`MemStoreFlusher.java:564-640`).
   5. When the flush commits, the memstore accounting drops by the flushed amount (`HRegion.java:3019-3020`). The log shows `Flushing <enc> 1/1 column families, dataSize=… heapSize=…` at start (`HRegion.java:2902-2906`) and `Finished flush of dataSize ~…, heapSize ~…` at end (`HRegion.java:3099-3105`).
3. **When the limit is reached:**
   - **Above `flush.size`:** a flush is queued. Writes keep going, and the memstore keeps growing while the flush is queued and running (the snapshot still counts until commit).
   - **Above `blockingMemStoreSize = flush.size × 4`:** `checkResources()` (`HRegion.java:5106-5130`) throws `RegionTooBusyException`, so the client backs off and retries. It is checked before each mini-batch, so it can overshoot by one in-flight mini-batch per concurrent handler. `hbase:meta` is exempt from this block (`HRegion.java:5108-5110`) but not from the flush check.
4. **Recovered-edits replay at region open** (`replayRecoveredEdits`, `HRegion.java:5454-5577`):
   1. After each WAL entry is applied, [`flush = isFlushSize(this.memStoreSizing.getMemStoreSize()); if (flush) internalFlushcache(...)`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegion.java#L5570-L5574) flushes **inline and synchronously**.
   2. During replay the region is not yet online, so global memstore pressure does not apply (javadoc `HRegion.java:5236-5250`). This check is the only cap on the replay heap. It overshoots by at most one WAL entry.
   3. A final flush follows the replay (`HRegion.java:5303-5305` / `5344-5346`).
5. **Bypasses and overshoots:**
   - **Overshoot on the write path:** one mini-batch per concurrent writer, plus everything written while a flush is queued or running, up to the blocking limit.
   - **Flush delayed by too many store files:** if any store has ≥ `hbase.hstore.blockingStoreFiles` files and compaction is enabled, `MemStoreFlusher.flushRegion` re-queues the flush for up to `hbase.hstore.blockingWaitTime` (90 s) (`MemStoreFlusher.java:566-594`, `681-693`). The memstore then climbs to the blocking limit.
   - **Flushes not running:** while the region is closing or has writes disabled, flushes do not run.
   - **Per-family flushes:** with several column families, `FlushAllLargeStoresPolicy` flushes only stores above `flush.size / #families` (`FlushLargeStoresPolicy.java:51-60`). The region total can then stay near `flush.size` and flush partially.
   - **Global pressure and periodic flushes:** neither changes this per-region cap.

**A4. Other consumers.** The same heap is also used by:
- other regions' memstores, governed together by `hbase.regionserver.global.memstore.size` (0.4 of the heap, `MemorySizeUtil.java:39,53`) and its `.lower.limit` (0.95). `MemStoreFlusher.flushOneForGlobalPressure` flushes the biggest region when the RegionServer total crosses the low mark;
- the MSLAB chunk pool: `hbase.hregion.memstore.chunkpool.maxsize`, default 1.0 of the global memstore (`MemStoreLAB.java:62-65`). Freed 2 MiB chunks stay in the pool, so the JVM heap holds the *peak* chunk count, not the current one;
- the block cache, RPC buffers and scanners.

Other triggers flush independently: the periodic flusher (`hbase.regionserver.optionalcacheflushinterval`, 1 h), `hbase.regionserver.flush.per.changes` (30 M edits, `HRegion.java:805`, `2632`, `2663`) and the WAL-count limit (`hbase.regionserver.maxlogs`).

The same key also seeds the split size of the default `SteppingSplitPolicy`/`IncreasingToUpperBoundRegionSplitPolicy` (`initialSize = 2 × flush.size`, `IncreasingToUpperBoundRegionSplitPolicy.java:64-71`; default policy `RegionSplitPolicy.java:42-43`). A small flush size therefore causes early splits, so the experiments below disable splitting.

Disk: WAL bytes are not capped by this key. HFile bytes grow with the data written, whatever the flush size.

**A5. Evidence beyond the source.**
- `hbase-default.xml:723-729` (the description says the value "is checked by a thread that runs every hbase.server.thread.wakefrequency"; in 2.6.7 the check is inline after each write batch, `HRegion.java:4602`, so that sentence is out of date) and `hbase-default.xml:759-768` (block multiplier).
- In-tree tests: `TestHRegion#testSkipRecoveredEditsReplay` (`hbase-server/src/test/.../regionserver/TestHRegion.java:728-776`) shows how to write recovered.edits and call `replayRecoveredEditsIfAny`, used in B2. `hbase-server/src/test/resources/hbase-site.xml` (test overrides: `hbase.hstore.flusher.count=1`, `hbase.regionserver.flush.check.period=1000`; neither changes the flush size).
- No external documents relied on.

## B. Verification solution

**B1. Claim under test.**
- **Normal write path:** a region's memstore (heap + off-heap, as HBase accounts it, and the JVM heap that holds it) follows `hbase.hregion.memstore.flush.size` = F. Each size-triggered flush starts once the memstore exceeds F. The memstore never exceeds `4·F` + one in-flight batch per concurrent writer. Lowering F lowers the peak and raises the flush count in proportion.
- **Recovered-edits replay:** every in-replay flush happens at a memstore between F and F + one WAL entry.
- **What would refute it:** a peak that does not scale with F, any reading above `4·F + overshoot`, or a size-triggered flush that starts below F.

### B2. Unit tier

**B2a. Environment and build.**
- **Build copy:** `rsync -a ~/hbase-2.6.7/ $SCRATCH/hbase-2.6.7-unit/` (`$SCRATCH` = a local disk with ≥ 15 GB free, not shared storage). Build only there.
- **Toolchain:** JDK 8, Maven ≥ 3.5.
- **Build:** `cd $SCRATCH/hbase-2.6.7-unit && mvn -pl hbase-server -am install -DskipTests -Dhadoop.profile=3.0`.
- **New test file:** `hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/TestFlushSizeCap.java`, package `org.apache.hadoop.hbase.regionserver`, because `replayRecoveredEditsIfAny` is package-private.
- **JVM:** the default surefire JVM (`-Xmx2200m`, `pom.xml:728,739`). Global memstore ≈ 0.4 × 2200 MB ≈ 880 MB, far above any per-region value used here.
- **Data:** the test data dir is under `hbase-server/target/test-data/` in the copy.

> **A1 (2026-12-10, stage-4 audit; runbook only, B2f/B2g unchanged in substance).** B2a/B2e as run: no build and no
> `mvn install` in the case copy (the node's `~/.m2` already holds the 2.6.7 artifacts); the probe is added to a per-case
> source copy (`copy-source.sh`) and run with `mvn -B -pl hbase-server test -Dtest=TestFlushSizeCap -Dhadoop.profile=3.0`
> (online, module-default `argLine`: `-Xmx2200m`). HBase 2.6.7 tests are JUnit 5: the class carries
> `@Tag(RegionServerTests.TAG) @Tag(MediumTests.TAG)` (no `@Category`/`HBaseClassTestRule`) and one `@Test` method that
> runs the arm named by `-Dfsc.arm`; every arm runs in its own Maven/surefire JVM (a fresh mini cluster or region per
> arm, as B2h asks; it also keeps each JVM inside the 6-min MediumTests timeout). Readings go to `-Dfsc.out` as
> `FSC-*` lines. U2 sets the conf's `hbase.rootdir` to the region's root before `createRegionAndWAL`, because
> `replayRecoveredEditsIfAny` looks for `recovered.edits` under the conf's root/WAL dir (`HRegion.java:5275-5300`); with
> the test-data root passed only as an argument the pre-freeze instcheck replayed nothing (seq 999).

**B2b. Knobs.**
- F = `hbase.hregion.memstore.flush.size` ∈ {2 MiB = 2097152, 8 MiB = 8388608, 32 MiB = 33554432}, set with `conf.setLong(...)` on the `HBaseTestingUtility` configuration before the cluster or region is created.
  - These values span 16×, all are ≥ the 1 MiB sanity floor, and each is ≥ 1.7× the per-batch increment, so the threshold is resolved.
- `hbase.hregion.memstore.block.multiplier` = 4 (default, set explicitly).
- **Control:** F = 1 GiB (1073741824). This is effectively no per-region threshold for this workload, and its blocking limit (4 GiB) is above the JVM heap.
- **Precedence check (U1-T):** conf F = 32 MiB, table attribute `MEMSTORE_FLUSHSIZE` = 8 MiB. Expected to behave as 8 MiB.

**B2c. Workload.**
- **U1, normal write path (in-JVM `MiniHBaseCluster`, 1 RS, so `MemStoreFlusher` is real):**
  - **Table:** one table, one family `f`, `setCompactionEnabled(false)` (each flush leaves one HFile, and `MemStoreFlusher.isTooManyStoreFiles` returns false so flushes are never delayed, `MemStoreFlusher.java:683-686`), `setRegionSplitPolicyClassName(DisabledRegionSplitPolicy)`.
  - **Writer:** one client thread sends 220 batches of 1000 `Put`s, each with a 10-byte row key, qualifier `q`, and a 1024-byte random value, via `Table.put(List<Put>)`.
  - **Arithmetic:** one cell is ≈ 1.07 KB of data plus ≈ 0.1 KB index overhead, so ≈ 1.15 KB heap. One batch B ≈ 1.15 MB heap and is one mini-batch (1000 < 20000). The total H ≈ 253 MB is ≥ 7.9 × F for every F (126 × F at 2 MiB), so the threshold is crossed many times.
- **U2, replay path (standalone `HRegion`, no RS needed because replay flushes inline):**
  - **Region:** `HBaseTestingUtility.createRegionAndWAL(...)` with the conf carrying F.
  - **Edits:** one recovered.edits file at `WALSplitUtil.getRegionDirRecoveredEditsDir(regionDir)/0000000000000001000`, written with `WALFactory.createRecoveredEditsWriter`. It holds 2000 `WAL.Entry` with sequence ids 1000…2999, each a `WALEdit` of 100 `KeyValue`s (1024-byte values), so ≈ 115 KB heap per entry (e) and H ≈ 230 MB.
  - **Replay:** call `region.replayRecoveredEditsIfAny(maxSeqIdInStores={f:999}, null, status)`, as in `TestHRegion.java:739-761`.

**B2d. Observables and instruments.**
- **U1:**
  - (a) Operand: `region.getMemStoreHeapSize() + region.getMemStoreOffHeapSize()` (`HRegion.java:1411-1418`), read by a sampler thread every 1 ms and after every `put` returns. Record the max and the full series.
  - (b) Flush count: `region.getStore(f).getStorefilesCount()` at the end (compaction off).
  - (c) Per-flush operand at flush start: the `Flushing <enc> 1/1 column families, dataSize=… heapSize=…` lines in the surefire output file (`hbase-server/target/surefire-reports/org.apache.hadoop.hbase.regionserver.TestFlushSizeCap-output.txt`).
  - (d) `region.getBlockedRequestsCount()` (RegionTooBusy events).
  - (e) The effective limit `region.getMemStoreFlushSize()`. Assert it equals F.
- **U2:**
  - (a) `Flushing … heapSize=` lines during replay (the operand at each in-replay flush).
  - (b) Store file count after replay. Expected: in-replay flushes + 1 final flush.
  - (c) Each HFile's length (`fs.getFileStatus`).
- **Not observable:** the exact moment `isFlushSize` turns true (no hook). The 1 ms sampler and the flush-start log lines bracket it. JVM heap is not measured in this tier.

> **A2 (2026-12-10, stage-4 audit; instrument).** The per-flush operand is read exactly instead of from the 2-decimal
> `Flushing … heapSize=` log line (10 KB resolution): the probe installs `RecordingRegion extends HRegion` with
> `hbase.hregion.impl`; its `internalFlushcache(WAL, long, …)` override records `getMemStoreHeapSize() +
> getMemStoreOffHeapSize()` of the measured table's region at every flush entry, then calls `super` unchanged (pure
> observation). Every write between a flush request (operand > F) and this entry only adds, and `flushRequested` is reset
> only after the previous flush commits (`HRegion.java:2592-2596`), so the recorded value of a size-triggered flush is
> ≥ the value that triggered it. Recording is armed only for the load (U1) or the replay call (U2) and disarmed before
> shutdown, so close-time flushes are not counted. U1: the 1 ms sampler keeps its max and sample count (the full 1 ms
> series is not stored); the "after every put" series (220 values) is stored. After the load the probe waits until no
> flush is requested or running for 3 s (max 120 s), then reads store files, blocked count and residual. The log lines
> are kept as a recorded-only cross-check. U2: the last recorded call is the final post-replay flush
> (`HRegion.java:5302-5305`); all earlier calls are in-replay flushes. An empty region already accounts 256 B (segment
> overhead), which the bands allow for with 1 KiB.

**B2e. Procedure.**
1. Write `TestFlushSizeCap` with:
   - `@Category({RegionServerTests.class, LargeTests.class})` and `@ClassRule public static final HBaseClassTestRule CLASS_RULE = HBaseClassTestRule.forClass(TestFlushSizeCap.class);`;
   - a helper `runU1(long F, Long tableAttr)`:
     1. New `HBaseTestingUtility`. Set the conf: F, multiplier 4.
     2. `startMiniCluster(1)`.
     3. Create the table (B2c). Set `.setMemStoreFlushSize(tableAttr)` when it is non-null.
     4. Get `HRegion r = util.getMiniHBaseCluster().getRegions(tn).get(0)`. Assert `r.getMemStoreFlushSize()` is the expected value.
     5. Start the sampler. Run the 220 batches. Stop the sampler.
     6. Print `RESULT U1 F=<F> peak=<max> flushes=<storefiles> blocked=<n> residual=<heap> totalHeapWritten=<sum of flushed heap + residual>` (the flushed heap is summed from the `Finished flush` lines afterwards, or from `getFlushedCellsSize` of the store).
     7. `shutdownMiniCluster()`.
   - a helper `runU2(long F)`:
     1. Create the region (B2c) and write the recovered.edits file.
     2. Call `replayRecoveredEditsIfAny`.
     3. Print `RESULT U2 F=<F> storefiles=<n> sizes=<list>`.
     4. `HBaseTestingUtility.closeRegionAndWAL(region)`.
   - one `@Test` method per knob: `u1_2m`, `u1_8m`, `u1_32m`, `u1_control_1g`, `u1_tableAttr_8m_over_32m`, `u2_2m`, `u2_8m`, `u2_32m`, `u2_control_1g`.
2. Run: `mvn -pl hbase-server test -Dtest=TestFlushSizeCap -Dhadoop.profile=3.0`. Each U1 case takes about 1–3 min.
3. Extract:
   - `grep '^RESULT\|RESULT U' <output.txt>`
   - `grep -o 'Flushing [0-9a-f]* 1/1 column families, dataSize=[^ ]* heapSize=[^ ;]*' <output.txt>` (split per test by the test's start and end log markers).
4. Clean up: `rm -rf hbase-server/target/test-data`. Check `jps` shows no surefire fork left.

**B2f. Predictions.** H is the total heap written: U1 ≈ 253 MB (B ≈ 1.15 MB); U2 ≈ 230 MB (e ≈ 115 KB).

| Case | Flushes (store files) | Per-flush heapSize at start | Peak operand (U1 sampler) |
|---|---|---|---|
| U1 F=2 MiB | 30–126 (≈ H/(F+δ), δ = growth during the flush); expected 80–120 | every one > 2 MiB and ≤ 8 MiB + B | ≤ 9.2 MiB; expected 3–5 MiB |
| U1 F=8 MiB | 8–31; expected 25–30 | > 8 MiB, ≤ 33.2 MiB | ≤ 33.2 MiB; expected 9–12 MiB |
| U1 F=32 MiB | 2–7; expected 6–7 | > 32 MiB, ≤ 129.2 MiB | ≤ 129.2 MiB; expected 33–40 MiB |
| U1 control F=1 GiB | 0 | — | ≈ H (≈ 253 MB), rising monotonically |
| U1-T (conf 32 MiB, table 8 MiB) | as U1 F=8 MiB | as U1 F=8 MiB | as U1 F=8 MiB; `getMemStoreFlushSize()` = 8388608 |
| U2 F=2 MiB | in-replay ∈ [⌊H/(F+e)⌋, ⌊H/F⌋] ≈ 104–109, + 1 final | each in-replay one ∈ (2 MiB, 2 MiB + e] | n/a (inline flush) |
| U2 F=8 MiB | ≈ 26–27, + 1 | ∈ (8 MiB, 8 MiB + e] | n/a |
| U2 F=32 MiB | ≈ 6, + 1 | ∈ (32 MiB, 32 MiB + e] | n/a |
| U2 control F=1 GiB | 0 in-replay, 1 final | final ≈ H (≈ 230 MB) | n/a |

> **A3 (2026-12-10, stage-4 audit; frozen bands, set from source before any run-1 reading).** The table above mixes hard
> bounds and "expected" values. Frozen bands are the hard bounds that B1 implies; every "expected" value is recorded only.
> Constants: heap per 1,056-B cell (10-B row, `f:q`, 1,024-B value) h ∈ [1,080, 1,200] B (`ByteBufferKeyValue`
> `FIXED_OVERHEAD` + 1,056, aligned, + `ConcurrentSkipListMap` entry); B_u = 1,000 × 1,200 B = 1,200,000 B; base allowance
> 1 KiB (A2); U1 total H_u = 220,000·h ∈ [237.6, 264.0] MB; U2 entry e = 100·h ∈ [108,000, 120,000] B, 2,000 entries.
> Instrument resolution: exact (HBase's own accounting, read in-process). With U = 4·F + B_u + 1 KiB:
>
> | Arm | Store files (= flushes) | Every recorded flush operand | Peak (sampler max and after-put max) |
> |---|---|---|---|
> | U1 F = 2 / 8 / 32 MiB, U1-T (F_eff 8 MiB) | ∈ [max(1, ⌊(H_u,min − U)/U⌋), ⌊H_u,max/F⌋] = [23, 125] / [5, 31] / [1, 7]; U1-T [5, 31] | ∈ (F, U] | ≤ U |
> | U1 control 1 GiB | 0 (and 0 recorded flushes) | — | ∈ [H_u,min, H_u,max] |
> | U2 F = 2 / 8 / 32 MiB | in-replay ∈ [⌊2000·108,000/(F+120,000)⌋, ⌊2000·120,000/F⌋] = [97, 114] / [25, 28] / [6, 7]; store files = in-replay + 1 if the final flush has data | each in-replay ∈ (F, F + 120,000 + 1 KiB] | n/a |
> | U2 control 1 GiB | 0 in-replay; store files 1 | final ∈ [2000·108,000, 2000·120,000] | n/a |
>
> Validity of an arm (not a band): `getMemStoreFlushSize()` equals F (8 MiB for U1-T), no `FSC-ERROR`, the arm reached
> `FSC-END`, the quiesce did not time out, U2 replayed up to seq 2999. The lower count bound 1 for 32 MiB holds because a
> flush is requested as soon as the operand exceeds F (H_u > F) and the idle flusher runs it during the ~40 s load.

The relation across F: U1 peak/F stays roughly constant, between 1 and 4 + B/F. Flush count × F ≈ H.

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| Peak scales with F, stays ≤ 4F + B; flush count ≈ H/F; every flush starts above F | Claim confirmed at the operand level |
| U2 in-replay flushes all in (F, F+e] | Replay path enforced exactly as traced |
| Peak > 4F + B for any F (single writer) | Claim wrong: hard cap bypassed |
| A size-triggered flush starts with heapSize ≤ F (and no other flush cause is logged) | Mechanism mis-traced (something else triggers flushes) |
| Flush count and peak the same for 2/8/32 MiB | Claim wrong: the key does not govern the region (check `getMemStoreFlushSize()`; if it ≠ F the precedence was mis-traced) |
| Control shows flushes or a flat peak | The workload or instrument is broken (another trigger is flushing, or the sampler reads the wrong region); the run is not valid |
| U1-T behaves like 32 MiB | Precedence in A1 wrong (table attribute does not win) |
| `blocked` > 0 at F=2 MiB only | Expected possibility (flush slower than writes at small F); the hard cap is working, not a refutation |

**B2h. Controls.**
- The F = 1 GiB control shows the same workload drives the operand to H when the per-region check cannot fire. So the bounded peak at small F comes from this check, not from the workload or from global pressure (≈ 880 MB, never reached).
- Compaction off and splits off remove store-file blocking and region splits as confounders.
- The assert on `getMemStoreFlushSize()` confirms the knob reached the region.
- U2 has no async flusher and no global accounting, which isolates the check.
- Each case uses a fresh mini cluster or region.

> **A4 (2026-12-10, stage-4 audit; verdict mapping, frozen with `harness/analyze_unit.py`).** Unit tier: **Confirmed —
> caps** when every arm is valid and every A3 band holds. **Refuted** when a B2g refutation row fires: a peak or a
> recorded flush operand > U (hard cap bypassed); a size-triggered flush (MemStoreFlusher thread) or an in-replay flush
> with operand ≤ F (mis-traced); an in-replay operand > F + e (replay overshoot); U1-T effective flush size 32 MiB
> (precedence wrong). **Not confirmed** when an arm is missing or invalid, or a control shows flushes. **Partial** when only
> other bands miss (it does not settle the tier). The B2g row "flush count and peak the same for 2/8/32 MiB" cannot occur
> while the per-F bands hold (their store-file intervals [23,125], [5,31], [1,7] and peak bounds differ), so it is not a
> separate check. `blocked` > 0 is recorded only (B2g: expected at small F).

### B3. Cluster tier

**B3a. Environment and build.**
- **Host:** one Linux host with ≥ 8 GB RAM and ≥ 20 GB free on a local disk. `$RUN` is a directory on that disk (for example `/mydata/<user>-s4/flushsize`), never shared or NFS storage.
- **Build:** in a copy (`rsync -a ~/hbase-2.6.7/ $RUN/src/`):
  ```
  cd $RUN/src
  mvn clean install -DskipTests -Dhadoop.profile=3.0
  mvn package assembly:single -DskipTests -Dhadoop.profile=3.0
  tar xzf hbase-assembly/target/hbase-2.6.7-bin.tar.gz -C $RUN
  ```
  This gives `HBASE_HOME=$RUN/hbase-2.6.7`.
- **Mode:** pseudo-distributed on the local filesystem (no HDFS). There are three JVMs (HQuorumPeer, HMaster, HRegionServer), so the RegionServer heap is measured alone.
- **`conf/hbase-env.sh`:**
  ```
  export JAVA_HOME=<jdk8 or 11>
  export HBASE_HEAPSIZE=1g
  export HBASE_REGIONSERVER_OPTS="-Xms2g -Xmx2g"
  export HBASE_OPTS="-XX:+UseG1GC"
  export HBASE_LOG_DIR=$RUN/logs
  export HBASE_PID_DIR=$RUN/pids
  export HBASE_MANAGES_ZK=true
  ```
  The RegionServer's `-Xmx2g` comes after `$JAVA_HEAP_MAX` on the command line, so it wins (`bin/hbase:642,894`). The global memstore upper limit is ≈ 0.4 × ~1.9 GiB ≈ 780 MB, and the low mark is ≈ 740 MB.
- **`conf/hbase-site.xml`:**

  | Key | Value |
  |---|---|
  | `hbase.cluster.distributed` | `true` |
  | `hbase.rootdir` | `file://$RUN/hbase` |
  | `hbase.wal.dir` | `file://$RUN/wal` |
  | `hbase.tmp.dir` | `$RUN/tmp` |
  | `hbase.zookeeper.property.dataDir` | `$RUN/zk` |
  | `hbase.unsafe.stream.capability.enforce` | `false` |
  | `hbase.zookeeper.property.clientPort` | `22181` |
  | `hbase.master.port` | `26000` |
  | `hbase.master.info.port` | `26010` |
  | `hbase.regionserver.port` | `26020` |
  | `hbase.regionserver.info.port` | `26030` |
  | `hbase.regionserver.metrics.period` | `1000` (refreshes the RS-level JMX gauges every 1 s) |
  | `hbase.hregion.memstore.chunkpool.maxsize` | `0.0` (freed MSLAB chunks are garbage-collected rather than pooled, so live heap tracks the current memstore; see A4) |
  | `hbase.hregion.memstore.block.multiplier` | `4` |
  | `hbase.hregion.memstore.flush.size` | the knob |

  The ports are non-default to avoid collisions on a shared host.

> **A5 (2026-12-10, stage-4 audit; runbook only).** B3a/B3e as run on `pc72`: no build from the case; the node's built
> distribution (`/mydata/jingsong-s4-hbase/hbase-2.6.7`, Hadoop-3 profile) is copied into the run folder (environment.md
> §4). SSH to localhost fails on these nodes, so the three daemons are started with `hbase-daemon.sh start
> zookeeper|master|regionserver` and stopped with `hbase master stop --shutDownCluster` + `hbase-daemon.sh stop
> zookeeper`, waiting for each JVM pid to exit (not `start-hbase.sh`/`stop-hbase.sh`). The `hbase-env.sh` values of B3a
> are exported in the run shell (`HBASE_HEAPSIZE=1g`, `HBASE_REGIONSERVER_OPTS="-Xms2g -Xmx2g"`,
> `HBASE_OPTS="-XX:+UseG1GC"`, `HBASE_MANAGES_ZK=true`, log/pid dirs) instead of editing the file; the RS command line
> carries `-Xmx1g … -Xmx2g` and the RS reports heap max 2,147,483,648 B (pre-freeze instcheck). Each arm gets a fresh
> run folder (conf, logs, pids, data). The table is created with the B3c shell command and checked with `describe`.

**B3b. Knobs.**
- F = `hbase.hregion.memstore.flush.size` ∈ {4 MiB = 4194304, 16 MiB = 16777216, 64 MiB = 67108864}, set in `hbase-site.xml`.
  - Every 4·F is below the global low mark (740 MB), so the per-region limit binds, not the global one.
  - Change F by `stop-hbase.sh`, wiping `$RUN/{hbase,wal,zk,tmp}`, editing the file, then `start-hbase.sh`. A restart is required (A1); a fresh rootdir per run avoids carry-over.
- **Control C1:** F = 1 GiB (1073741824).
- **Optional control C2:** F = 1 GiB with twice the rows, to show the known global cap binding.
- **Optional replay run R:** see B3e step 9.

> **A6 (2026-12-10, stage-4 audit; arms).** Group A needs the shipped default among the values: an arm **CD** with
> `hbase.hregion.memstore.flush.size` not set (shipped default 134,217,728 B; 4·F = 512 MiB is below the global low mark,
> ≈ 778 MiB) is added after the 64 MiB arm. Run order: 4 MiB, 16 MiB, 64 MiB, CD, C1, each with 400,000 rows. The optional
> C2 (a different knob: the global memstore limit) and R (replay on real daemons; the replay path is the unit tier's U2)
> are not run.

**B3c. Workload.**
1. Pre-create the table in `hbase shell`:
   ```
   create 'TestTable', {NAME => 'info0'}, {COMPACTION_ENABLED => false, SPLIT_POLICY => 'org.apache.hadoop.hbase.regionserver.DisabledRegionSplitPolicy'}
   ```
2. Drive it with PerformanceEvaluation through the normal client path:
   ```
   $HBASE_HOME/bin/hbase pe --nomapred --rows=400000 --valueSize=1000 --splitPolicy=org.apache.hadoop.hbase.regionserver.DisabledRegionSplitPolicy sequentialWrite 1
   ```
   - The `--splitPolicy` flag matches the existing table, so PE does not recreate it (`PerformanceEvaluation.java:374-381`).
   - PE uses 1 family `info0` and autoFlush=false, i.e. a BufferedMutator with a 2 MiB write buffer (`hbase.client.write.buffer`). So B ≈ 2.2 MB heap per RPC, with at most `hbase.client.max.perserver.tasks` = 2 in flight.
3. **Arithmetic:** ≈ 1.05 KB data and ≈ 1.15 KB heap per row, so H ≈ 460 MB of memstore heap (≈ 420 MB data, ≈ 440 MB WAL).
   - This is ≥ 7 × 64 MiB, and 460 MB < 740 MB, so global pressure is not reached in C1.
   - The WAL rolls at ~32 MB on the local FS. That gives ~14 WALs, below `hbase.regionserver.maxlogs` (≥ 32), so no WAL-count forced flush.
4. **Duration:** 1–5 min per run. C2 uses `--rows=800000` (H ≈ 920 MB > 780 MB).

**B3d. Observables and instruments.** Start these samplers before PE and stop them after it.
- **(M1) RS-level memstore heap**, HBase's accounting summed over regions (effectively the TestTable region plus a tiny `hbase:meta`). Sampled every 1 s:
  ```
  curl -s 'http://localhost:26030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=Server'
  ```
  Extract `memStoreHeapSize`, `memStoreOffHeapSize`, `blockedRequestCount` and `flushQueueLength`.
- **(M2) Per-flush operand.** From `$RUN/logs/hbase-*-regionserver-*.log`:
  ```
  grep 'Flushing .* 1/1 column families' | grep -o 'heapSize=[^ ;]*'
  grep 'Finished flush of'
  ```
  Also look for global-pressure lines (`due to global heap pressure` / `Flush of region .* due to global`) and `Too many WALs`.
- **(M3) Actual JVM heap held by the memstore.** Every 10 s:
  ```
  jmap -histo:live <RS pid> | awk '$4 ~ /OnheapChunk$/ {print $2}'
  ```
  This is the number of live MSLAB chunks; × 2 MiB (`hbase.hregion.memstore.mslab.chunksize`) gives the memstore cell bytes resident in heap. `-histo:live` forces a full GC, so keep the 10 s spacing.
- **(M4) GC-level heap.** `jstat -gc <RS pid> 1000`: sum of used columns (S0U+S1U+EU+OU), and OU right after each GC.
- **(M5) Disk.** After the run: `ls -l $RUN/hbase/data/default/TestTable/*/info0/` (HFile count and sizes), `du -sb $RUN/hbase $RUN/wal`.
- The RS pid comes from `$RUN/pids/hbase-*-regionserver.pid` or `jps | grep HRegionServer`.
- **Not observable directly:** the exact in-JVM peak between samples. M2 gives the exact value at each flush start, M1 gives 1 s resolution, and M3 is coarse but is the real heap.

> **A7 (2026-12-10, stage-4 audit; instruments).** M1 is read with measure-lib `poll` (attach, 1 s;
> `sub=Server` memStoreHeapSize, memStoreOffHeapSize, blockedRequestCount, flushQueueLength) from 3 s before PE to the end
> of the 60 s tail; metrics2 serves values up to ~10 s old, so M1 is used only for upper bounds and for C1's end value
> (reached long before the tail ends); a sample that cannot be read is `NA` and skipped. M2's banded reading is the exact
> byte value in `Finished flush of dataSize ~…/<B>, heapSize ~…/<B>` for the TestTable region (snapshot heap = the region
> memstore when the flush prepared, ± segment overhead, allowance 4 KiB), counted from the samplers' start mark to the
> stop mark (close-time flushes excluded); the `Flushing …` line is recorded only. M3 is measure-lib `live-heap <RS pid>
> --classes …OnheapChunk` (GC + finalization + class histogram) every 10 s; resolution one chunk (2 MiB); perturbation:
> a full GC per sample. M4 (jstat) and M5 (HFiles, du) are recorded only. Global-pressure (`global heap pressure`,
> `above high water mark`, `Blocking updates`), `Too many WALs` and `too many store files` lines in the window make an
> arm invalid.

**B3e. Procedure.**
1. Build and configure (B3a). `mkdir -p $RUN/{logs,pids,tmp}`.
2. For each F in 4 MiB, 16 MiB, 64 MiB, then C1 (and optionally C2):
   1. Set F in `hbase-site.xml`.
   2. `rm -rf $RUN/hbase $RUN/wal $RUN/zk $RUN/tmp/*`.
   3. `$HBASE_HOME/bin/start-hbase.sh`. Wait until `$HBASE_HOME/bin/hbase shell -n <<< 'status'` reports 1 live server.
3. Create the table (B3c). Note the encoded region name from `$RUN/hbase/data/default/TestTable/`.
4. Start the samplers M1 (1 s loop writing `ts,memStoreHeapSize,blockedRequestCount,flushQueueLength` to `$RUN/m1-<F>.csv`), M3 (10 s loop, to `$RUN/m3-<F>.csv`) and M4 (`jstat -gc <pid> 1000 > $RUN/m4-<F>.txt`).
5. Run PE (B3c) and wait for it to exit. Keep the samplers running for 60 s more so the last flush completes.
6. Stop the samplers. Collect M2 from the RS log (copy it to `$RUN/rslog-<F>.log`) and M5.
7. Stop: `$HBASE_HOME/bin/stop-hbase.sh` (it also stops the HBase-managed ZK). Check `jps` shows no HMaster, HRegionServer or HQuorumPeer. Kill the leftover pid from `$RUN/pids` if any.
8. Record the readings per F.
9. *(Optional R, replay path on real daemons.)*
   1. With F = 1 GiB, load `--rows=300000` (≈ 345 MB memstore, no flush).
   2. `kill -9` the RegionServer pid.
   3. Change F to 16 MiB in `hbase-site.xml`.
   4. `$HBASE_HOME/bin/hbase-daemon.sh start regionserver`. The ServerCrashProcedure splits the WAL into recovered.edits and the region opens on the restarted RS with F = 16 MiB.
   5. Read M2 (Flushing lines during open), M3 during the open, and M5.
   6. Repeat with F left at 1 GiB as its control.

   On the local FS a `kill -9` may lose the WAL tail (unsynced buffer), so judge the per-flush heap and file count, not exact totals.

**B3f. Predictions.** H ≈ 460 MB, B ≈ 2.2 MB, overshoot bound 2B ≈ 4.5 MB.

| F | M2 flushes; heapSize at each flush start | M1 max `memStoreHeapSize` | M3 live chunks × 2 MiB (max) | M5 HFiles |
|---|---|---|---|---|
| 4 MiB | ≈ 60–110; each > 4 MiB and ≤ 20.5 MiB; median 4–8 MiB | ≤ 20.5 MiB; expected 5–10 MiB | ≤ ~24 MiB | as many as flushes; each ≈ 3.5–7 MiB |
| 16 MiB | ≈ 20–28; each in (16, 68.5] MiB; median 16–22 MiB | ≤ 68.5 MiB; expected 17–25 MiB | ≤ ~72 MiB | each ≈ 14–20 MiB |
| 64 MiB | ≈ 5–7; each in (64, 260.5] MiB; median 64–75 MiB | ≤ 260.5 MiB; expected 65–80 MiB | ≤ ~264 MiB | each ≈ 58–70 MiB |
| C1 1 GiB | 0 during the load | rises monotonically to ≈ H (≈ 460 MB) | ≈ 420–460 MB | 0 during the load |
| C2 1 GiB, 800k rows | global-pressure flushes only | saw-tooth with peaks ≈ 740–780 MB (the global cap) | ≈ the same | each ≈ 0.7 GB |
| R, F 16 MiB on reopen | ≈ 20 in-replay + 1; each in (16 MiB, 16 MiB + one WAL entry] | — (region not online yet) | ≤ ~20 MiB during open | ≈ 21 files |
| R control, F 1 GiB | 1 final flush ≈ 345 MB | — | ≈ 345 MB during open | 1 file |

> **A8 (2026-12-10, stage-4 audit; frozen bands, set from source before any run-1 reading; the table above becomes
> recorded-only "expected" values).** Constants: N = 400,000 rows; PE cell 1,052 B serialized (26-B row, `info0:0`,
> 1,000-B value); heap per cell h_c ∈ [1,100, 1,200] B → H ∈ [440, 480] MB; B = 2.25 MiB (2,359,296 B) per in-flight
> RPC, 2 in flight; U = 4·F + 2·B; one 2 MiB chunk holds ⌊(2,097,152 − 4)/1,052⌋ = 1,993 cells. Bands per arm:
>
> | Arm | M2 flushes n | Every M2 flushed heap | M1 max | M3 max |
> |---|---|---|---|---|
> | F = 4 / 16 / 64 MiB, CD (128 MiB) | ∈ [max(1, ⌊(H_min − U)/U⌋), ⌊H_max/F⌋] = [19, 114] / [5, 28] / [1, 7] / [1, 3] | ∈ (F − 4 KiB, U + 4 KiB] | ≤ U + 1 MiB (hbase:meta/namespace) | chunks × 2 MiB ≤ U + 8 MiB (one partial chunk each for active, snapshot, meta, namespace) |
> | C1 (1 GiB) | 0 | — | ∈ [H_min, H_max + 1 MiB] | chunks ∈ [⌈N/1,993⌉, ⌈N/1,993⌉ + 5] = [201, 206] |
>
> Validity (not bands): PE logs `Finished class …SequentialWriteTest … for 400000 rows`, the table is not recreated, no
> other flush cause in the window (A7), ≥ 1 readable M1 and M3 sample. Median and M4 statements are recorded only.

- M4: heap used after GC scales with F: the 64 MiB run sits about +60 MB above the 4 MiB run, and C1 about +400 MB.
- `blockedRequestCount` stays at 0 for 16/64 MiB and may be > 0 at 4 MiB.

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| M1/M2/M3 peaks scale with F and stay ≤ 4F + 2B; flush count × F ≈ H; C1 grows to ≈ H | Claim confirmed: the key governs the actual memstore heap |
| Any M1 or M2 value > 4F + 2B with no global-pressure or other cause | Claim wrong: the hard cap is bypassed in practice |
| Peaks and flush counts unchanged across F | Claim wrong (check the RS log for the table's effective flush size, and that hbase-site was really reloaded) |
| M3 does not drop after flushes while M1 does | Chunks are retained (check `chunkpool.maxsize` really is 0); the accounting may be right but the actual heap does not follow. Report this as a partial refutation for actual heap |
| C1 shows flushes during the load, or M1 never rises | The control is invalid (another trigger: WAL count, periodic, global); the run is not confirming |
| C2 does not saw-tooth near ~780 MB | The instruments do not see a known binding cap; the cluster tier is inconclusive |
| R: in-replay flushes at ≈ F | Replay enforcement confirmed on real daemons |

> **A9 (2026-12-10, stage-4 audit; verdict mapping, frozen with `harness/analyze_cluster.py`).** Cluster tier:
> **Confirmed — caps** when all five arms are valid and every A8 band holds. **Refuted** when an M2 flushed heap > U + 4 KiB
> or M1 max > U + 1 MiB with no other cause (hard cap bypassed), or an M2 flushed heap ≤ F − 4 KiB (mis-traced). **Not
> confirmed** when an arm is missing or invalid or C1 flushes. **Partial** when only other bands miss, including M3 above
> its bound while M1/M2 hold (B3g "partial refutation for actual heap").

**B3h. Controls.**
- C1 (same workload, unreachable per-region threshold) and C2 (known global cap binding) show the instruments see memstore growth and a known cap.
- Compaction and splits are disabled, so store-file blocking and region splits do not interfere.
- 4F stays below the global low mark, so global pressure does not trigger flushes in the F runs. The log is checked for global-pressure and `Too many WALs` flushes.
- The chunk pool is off, so the JVM heap reflects the current memstore.
- Every run uses a fresh rootdir and a restart.
- The JMX metric period is 1 s, so the gauges are not stale.

**B4. Risks and cleanup.**
- **Disk:** the unit tier uses ≈ 1 GB under `target/test-data` per case. The cluster tier uses ≈ 1 GB per run (WAL + HFiles), and C2 ≈ 2 GB. Wipe `$RUN/{hbase,wal,zk,tmp}` between runs and the whole `$RUN` (except the result files) at the end.
- **Shared storage:** nothing is written to shared storage or to the shared source tree. All builds happen in copies.
- **Ports:** 22181, 26000, 26010, 26020, 26030, plus the mini cluster's random ports.
- **Memory:** ≈ 2 GB for the RS + 1 GB master + 1 GB ZK + 1 GB PE client, or 2.2 GB for the surefire JVM.
- **`jmap -histo:live`:** each sample causes a full-GC pause (<1 s at 2 GB), so it is spaced 10 s apart.
- **Cleanup:** after each tier run `jps`, and check no `HMaster`, `HRegionServer`, `HQuorumPeer`, `PerformanceEvaluation` or surefire `ForkedBooter` is left. `$HBASE_HOME/bin/stop-hbase.sh`, and `kill <pid>` from `$RUN/pids/*.pid` if needed. Stop the sampler loops (`kill %1 %2 %3`).
- **Optional R:** it deliberately kills the RS. Make sure the restarted RS and the master are stopped afterwards.

## C. Sources read

hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegion.java
hbase-common/src/main/java/org/apache/hadoop/hbase/HConstants.java
hbase-common/src/main/java/org/apache/hadoop/hbase/conf/ConfigKey.java
hbase-common/src/main/resources/hbase-default.xml
hbase-client/src/main/java/org/apache/hadoop/hbase/client/TableDescriptorBuilder.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MemStoreFlusher.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/FlushLargeStoresPolicy.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/FlushAllLargeStoresPolicy.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/FlushPolicyFactory.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/CompactingMemStore.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MemStoreLAB.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/OnheapChunk.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HStore.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/Region.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MetricsRegionWrapperImpl.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/IncreasingToUpperBoundRegionSplitPolicy.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RegionSplitPolicy.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MetricsRegionServer.java
hbase-server/src/main/java/org/apache/hadoop/hbase/util/TableDescriptorChecker.java
hbase-server/src/main/java/org/apache/hadoop/hbase/io/util/MemorySizeUtil.java
hbase-server/src/main/java/org/apache/hadoop/hbase/master/region/MasterRegionFlusherAndCompactor.java (grep only)
hbase-server/src/main/java/org/apache/hadoop/hbase/wal/WALSplitter.java (grep only)
hbase-hadoop-compat/src/main/java/org/apache/hadoop/hbase/regionserver/MetricsRegionServerSource.java
hbase-hadoop-compat/src/main/java/org/apache/hadoop/hbase/regionserver/MetricsRegionWrapper.java
hbase-hadoop2-compat/src/main/java/org/apache/hadoop/hbase/regionserver/MetricsRegionSourceImpl.java
hbase-hadoop2-compat/src/main/java/org/apache/hadoop/hbase/regionserver/MetricsRegionServerSourceImpl.java
hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/TestHRegion.java (testSkipRecoveredEditsReplay)
hbase-server/src/test/java/org/apache/hadoop/hbase/HBaseTestingUtility.java (grep only)
hbase-server/src/test/java/org/apache/hadoop/hbase/MiniHBaseCluster.java
hbase-server/src/test/resources/hbase-site.xml
hbase-mapreduce/src/test/java/org/apache/hadoop/hbase/PerformanceEvaluation.java
conf/hbase-site.xml
conf/hbase-env.sh
bin/hbase
pom.xml

## D. Stage-4 feedback

- **2026-12-10, run 1 (node `pc72`), autonomous stage-4 worker.** Results:
  [`../../../stage4-runtime-verification/jingsong/results/hbase.hregion.memstore.flush.size-isFlushSize-getMemStoreFlushSize--autonomous.md`](../../../stage4-runtime-verification/jingsong/results/hbase.hregion.memstore.flush.size-isFlushSize-getMemStoreFlushSize--autonomous.md).
  Amendments A1–A9 (2026-12-10, before any reading); frozen sha256 `016c7caabc6e1dd61876a29570e8eb2818eafc980ac7ccb7933dd2f786e964af`.
- **Unit (B2): Confirmed — caps.** 27/27 frozen bands: U1 store files 50/15/7 at 2/8/32 MiB, every recorded flush
  operand above F and peaks 9.02/33.84/69.9 MB ≤ 4F + B (the blocking check fired at 2 and 8 MiB: 108 and 10 rejections);
  U1-T effective 8 MiB; U2 in-replay flushes 105/26/6 at exactly ⌊F/e⌋+1 entries (e = 112,800 B); controls 0 flushes,
  248.2 MB (U1) and 225.6 MB final flush (U2).
- **Cluster (B3): Confirmed — caps.** 19/19 frozen bands: 87/26/6/3 flushes at 4/16/64 MiB and the 128 MiB default, each
  snapshot just above F (5.13/17.10/68.40/135.09 MB), live MSLAB chunks ≤ 67 vs 204 in C1 (1 GiB, 451.2 MB memstore,
  0 flushes).
- **Effect:** caps. **Outcome class:** true positive (estimate positive).
- For stage 3: the "expected" flush counts at small F assume the flusher keeps up with the writer; in the in-JVM mini
  cluster it did not (2 MiB: 50 flushes with the memstore held at the 4F blocking limit, not 80–120). The frozen hard
  bounds held. Recorded-only: M1 (`sub=Server memStoreHeapSize`, metrics2) under-reads the peak by up to 2×.

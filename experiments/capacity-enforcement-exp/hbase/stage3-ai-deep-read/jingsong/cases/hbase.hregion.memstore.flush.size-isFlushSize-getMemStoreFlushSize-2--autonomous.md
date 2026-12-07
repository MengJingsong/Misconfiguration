# hbase.hregion.memstore.flush.size — verification solution  <!-- file: cases/hbase.hregion.memstore.flush.size-isFlushSize-getMemStoreFlushSize--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | [`HRegion.java:5226`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegion.java#L5226), `return size.getHeapSize() + size.getOffHeapSize() > getMemStoreFlushSize();` in `HRegion.isFlushSize(MemStoreSize)` (lines 5225-5227). Name parts: constraint `hbase.hregion.memstore.flush.size`, function `isFlushSize`, operand `getMemStoreFlushSize` (written `getMemStoreFlushSize()` at the check; parentheses dropped in the file name) |
| Pinned source | `rel/2.6.7` |
| Session / date | autonomous stage-3 agent, 2026-12-07 |
| Estimate | `positive`. The comparison decides when a region's memstore (heap + off-heap bytes of cells held in RegionServer memory) is flushed to an HFile and freed, so per-region memstore occupancy follows the flush size; it is a soft limit (flush is requested asynchronously and writes keep arriving) whose hard backstop is `flush.size × hbase.hregion.memstore.block.multiplier` (default 4×) in `checkResources`. |
| Ground | — |

## A. Constraint trace

**A1. The constraint.**

- Name: `hbase.hregion.memstore.flush.size` (exact key, no placeholder). Kind: configuration key.
  First declared as `HConstants.HREGION_MEMSTORE_FLUSH_SIZE`,
  [`HConstants.java:482-483`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-common/src/main/java/org/apache/hadoop/hbase/HConstants.java#L482-L483)
  (`ConfigKey.LONG("hbase.hregion.memstore.flush.size", v -> v > 0)`, so a non-positive value is a
  validation failure in the table sanity check, `TableDescriptorChecker.java:89`).
  `hbase-default.xml:723-724`: value `134217728`.
- Second source (per-table override that wins when set): table attribute `MEMSTORE_FLUSHSIZE`,
  [`TableDescriptorBuilder.java:114`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-client/src/main/java/org/apache/hadoop/hbase/client/TableDescriptorBuilder.java#L114),
  read by `getMemStoreFlushSize()` (`TableDescriptorBuilder.java:1056-1057`, `-1` if unset).
  Java fallback default `TableDescriptorBuilder.DEFAULT_MEMSTORE_FLUSH_SIZE = 128 MiB`
  (`TableDescriptorBuilder.java:229`).
- Resolution (`HRegion.setHTableSpecificConf`, `HRegion.java:929-943`): if the table descriptor's
  `MEMSTORE_FLUSHSIZE` is > 0 it is used; otherwise `conf.getLong("hbase.hregion.memstore.flush.size",
  DEFAULT_MEMSTORE_FLUSH_SIZE)`. The Java default (134217728) and the `hbase-default.xml` value
  (134217728) are identical, so either way the default is 128 MiB; at runtime the
  `hbase-default.xml` value is what `conf` returns because that file is always loaded. The result is
  stored in the field `HRegion.memstoreFlushSize` (`HRegion.java:694`, `:939`) and returned by
  `getMemStoreFlushSize()` (`HRegion.java:8563-8565`), the operand at the check.
- Unit: bytes (compared with heap + off-heap bytes of the memstore).
- Also derived from it: `blockingMemStoreSize = memstoreFlushSize × hbase.hregion.memstore.block.multiplier`
  (default 4, `HConstants.java:473-479`, `HRegion.java:940-942`).
- How set: `hbase-site.xml` on each RegionServer (read when an `HRegion` object is constructed,
  `HRegion.java:842`; `HRegion.onConfigurationChange`, `HRegion.java:8527-8539`, does not re-read it, so
  `update_config` does not change open regions: needs a RegionServer restart), or online per table
  with `alter 't', MEMSTORE_FLUSHSIZE => '<bytes>'` in `hbase shell` (the alter reopens the
  regions, which constructs new `HRegion` objects). Sanity check at table create/alter: a value below
  `hbase.hregion.memstore.flush.size.limit` (default 1 MiB) is rejected (or only warned if
  `hbase.table.sanity.checks=false`), `TableDescriptorChecker.java:111-123`.
- Read by: the RegionServer (each `HRegion`); also by the Master's sanity check.

**A2. What it caps.** RegionServer memory held by one region's memstores: the region's
`memStoreSizing` heap size plus off-heap size (`HRegion.java:5226`). Heap size per cell is the cell
object's heap size plus the skip-list index entry overhead (`Segment.heapSizeChange`,
`Segment.java:346-361`); with an off-heap MSLAB the cell bytes count as off-heap
(`Segment.java:363-376`). The quantity compared is `size.getHeapSize() + size.getOffHeapSize()` of the
region's accumulated memstore size (including a snapshot being flushed, which is subtracted only when
the flush commits, `HRegion.java:3019-3020`). As a consequence it also sets the size of each flushed
HFile on disk (data under `hbase.rootdir`), but it does not cap disk usage in total.

**A3. Mechanism.**

1. The check: [`HRegion.java:5225-5227`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegion.java#L5225-L5227)
   `isFlushSize(size)` is true when heap + off-heap > `getMemStoreFlushSize()`.
2. Caller 1, normal writes (main enforcement point): `requestFlushIfNeeded()`
   (`HRegion.java:8613-8617`) calls `isFlushSize(this.memStoreSizing.getMemStoreSize())`; it is called
   after every mini-batch in `batchMutate` (`HRegion.java:4601-4602`) and after
   `processRowsWithLocks` (`HRegion.java:7817-7819`). True → `requestFlush()` →
   `requestFlush0()` (`HRegion.java:8619-8640`): if `writestate.flushRequested` is not already set,
   it is set and the region is queued on the `MemStoreFlusher` (`MemStoreFlusher.java:456-480`). If
   `rsServices == null` (a bare region in a test), `requestFlush()` returns without doing anything
   (`HRegion.java:8619-8623`). False → nothing.
3. The `MemStoreFlusher` handler thread takes the entry and calls `region.flushcache(...)`
   (`MemStoreFlusher.java:612-660`). The flush policy (default `FlushAllLargeStoresPolicy`) flushes
   all stores for a one-family table, otherwise the stores above
   `max(flushSize / #families, hbase.hregion.percolumnfamilyflush.size.lower.bound.min=16 MiB)`
   (`FlushLargeStoresPolicy.java:51-91`, `FlushAllLargeStoresPolicy.java:50-70`). The snapshot is
   written as an HFile and the region accounting is decreased by the flushed size
   (`HRegion.java:3019-3020`); `flushRequested` is cleared (`HRegion.java:2593-2596`) so the next
   write can request again.
4. Caller 2, recovered-edits replay on region open: `replayRecoveredEdits...`
   (`HRegion.java:5567-5574`) calls `isFlushSize` after each WAL entry and, if true, flushes **inline**
   with `internalFlushcache(null, currentEditSeqId, ...)`, so during replay the memstore cannot exceed
   the flush size by more than one WAL entry.
5. Hard backstop: `checkResources()` before each mini-batch (`HRegion.java:5106-5131`, called at
   `:4592`) throws `RegionTooBusyException("Over memstore limit=...")` when heap + off-heap >
   `blockingMemStoreSize` (4 × flush size by default), and requests a flush. Meta regions are exempt.

Overshoot / bypass paths:
- Asynchrony: between the request and the snapshot, and while the flush runs, writes continue into
  the active segment; the region's accounted size is snapshot + new writes, so it can exceed the
  flush size by (write rate × queue wait + flush duration) up to the 4× blocking bound.
- Granularity: the check runs after a whole mini-batch, so one batch (up to
  `hbase.regionserver.minibatch.size` = 20000 ops) is admitted past the line.
- "Too many store files": if a store has ≥ `hbase.hstore.blockingStoreFiles` (16) files the flush is
  deferred up to `hbase.hstore.blockingWaitTime` (90 s) (`MemStoreFlusher.java:564-597`), during which
  the memstore grows towards the 4× block.
- `checkResources` skips `hbase:meta`; `isFlushSize` itself is not skipped for meta.
- Real heap can differ from the accounted size: with MSLAB (on by default) cells are copied into
  2 MiB chunks, and chunks go back to a chunk pool (`hbase.hregion.memstore.chunkpool.maxsize`
  default 1.0 of the global memstore size, `MemStoreLAB.java:62-65`) rather than being freed; so the
  JVM heap retains about the peak memstore footprint after a flush.
- The `hbase-default.xml` description ("checked by a thread that runs every
  hbase.server.thread.wakefrequency") is inaccurate for 2.6.7: the check is inline after each
  mini-batch; the periodic thread only does the time-based flush
  (`hbase.regionserver.optionalcacheflushinterval`).

**A4. Other consumers.**
- Global memstore limit (`hbase.regionserver.global.memstore.size`, 0.4 of heap; low mark 0.95 of it,
  `MemorySizeUtil.java:44-55`, `RegionServerAccounting.java:59-71`): forces flushes of the biggest
  regions under global pressure (`MemStoreFlusher.java:150-280`) and blocks all writes above the high
  mark (`MemStoreFlusher.java:709-790`), independent of the per-region flush size.
- Other flush triggers not tied to the flush size: periodic flush (1 h), `hbase.regionserver.flush.per.changes`
  (30 M changes), WAL-count driven flushes (`hbase.regionserver.maxlogs`), explicit `flush` admin calls.
- Other heap users: block cache, RPC call queue and buffers, WAL ring buffer, MSLAB chunk pool,
  CompactingMemStore in-memory flushes (in-memory flush size = factor × flush size / #stores,
  `CompactingMemStore.java:135-144`; default memstore type NONE, `CompactingMemStore.java:54-57`).
- Other uses of the same value: split policy initial size (2 × flush size,
  `IncreasingToUpperBoundRegionSplitPolicy.java:66`), compaction min size
  (`CompactionConfiguration.java:149`).

**A5. Evidence beyond the source.**
- `hbase-common/src/main/resources/hbase-default.xml:723-729` (flush size), `:759-768` (block
  multiplier).
- Existing tests that set the key in-JVM: `TestPerColumnFamilyFlush.java:128` (200 KiB),
  `TestRecoveredEdits.java:128` (1 MiB); recovered-edits writer pattern
  `TestHRegion.testSkipRecoveredEditsReplay` (`TestHRegion.java:728-775`).
- The switch from data size to heap size for flush decisions is referenced as HBASE-15787 /
  HBASE-18294 in `TestFlushWithThroughputController.java:188` (JIRA pages not read).

## B. Verification solution

**B1. Claim under test.** When writes arrive at a single region with flush size F, every flush is
triggered once the region's accounted memstore heap+off-heap first exceeds F, so the memstore
(and, with MSLAB disabled, the RegionServer's live heap attributable to it) oscillates between ≈0 and
slightly above F, scales with F, and never exceeds 4F (the blocking limit); with F set so large that
it does not bind, the same workload drives memstore up to the global memstore limit instead.

### B2. Unit tier

Two in-JVM tests in one class. U-A drives the replay caller (`HRegion.java:5570`), which is
synchronous and therefore deterministic; U-B drives the normal write caller (`requestFlushIfNeeded`)
through an in-JVM `MiniHBaseCluster`.

**B2a. Environment and build.**
- Linux, JDK 8, Maven ≥ 3.5. Copy the tree to local disk: `rsync -a ~/hbase-2.6.7/ /mydata/s4/hbase-src/`
  (any local path with ≥ 10 GB free; never build in the shared copy).
- `cd /mydata/s4/hbase-src && mvn -pl hbase-server -am install -DskipTests -Dhadoop.profile=3.0`
- Test source: `hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/TestFlushSizeBound.java`
  (package `org.apache.hadoop.hbase.regionserver` so it can call package-private
  `replayRecoveredEditsIfAny`). Annotate `@Category({RegionServerTests.class, MediumTests.class})`
  with `@ClassRule public static final HBaseClassTestRule CLASS_RULE = HBaseClassTestRule.forClass(TestFlushSizeBound.class);`.
- JVM: the module's surefire default (`-Xmx2200m`, `pom.xml:728`) is enough.
- Run: `mvn -pl hbase-server test -Dtest=TestFlushSizeBound#<method> -Dhadoop.profile=3.0`.
  Test data goes to `hbase-server/target/test-data/` on the local copy.

**B2b. Knobs.**
- U-A: `conf.setLong(HConstants.HREGION_MEMSTORE_FLUSH_SIZE, F)` with F ∈ {1 MiB, 4 MiB, 16 MiB}
  (1 MiB is the sanity lower limit; 16 MiB gives ≥ 2 flushes on the workload), plus a control
  F = 1 GiB (never reached by the workload).
- U-B: F ∈ {2 MiB, 8 MiB, 32 MiB} set in the `HBaseTestingUtility` conf before `startMiniCluster(1)`
  (fresh cluster per value), plus control F = 1 GiB. Fixed for both: `hbase.regionserver.compaction.enabled=false`
  (store-file count = flush count), `hbase.hstore.blockingStoreFiles=10000` (no deferred flushes),
  `hbase.regionserver.optionalcacheflushinterval=0` (disables periodic flush),
  table created with `setRegionSplitPolicyClassName("org.apache.hadoop.hbase.regionserver.DisabledRegionSplitPolicy")`,
  one family `f`.

**B2c. Workload.**
- U-A: create a bare region with `initHRegion`-style code (`HBaseTestingUtility.createRegionAndWAL`
  with a one-family descriptor and the conf above). Write one recovered-edits file
  (`WALSplitUtil.getRegionDirRecoveredEditsDir(regionDir)/<%019d of first seqid>`) with
  `wals.createRecoveredEditsWriter(fs, path)` as in `TestHRegion.java:741-754`: N = 40,000 entries,
  seqids 1000..40999, each one `KeyValue` (row = `Bytes.toBytes(String.format("r%08d", i))`, family
  `f`, qualifier `q`, value 1000 random bytes). Each cell is ≈ 1,040 serialized bytes, ≈ 1.1–1.2 KB
  heap-accounted, so total H ≈ 44–48 MiB ≫ each F. Then call
  `region.replayRecoveredEditsIfAny(maxSeqIdInStores{f → 999}, null, status)`.
- U-B: after creating the table, one writer thread does `table.put(List<Put>)` with batches of 100
  puts (row `String.format("r%010d", i)`, value 1000 bytes; ≈ 115 KB heap per batch) for 250,000
  rows in total (≈ 280 MiB heap-accounted), so F = 32 MiB gives ≈ 8 flushes and
  F = 2 MiB ≈ 140. For the 1 GiB control, 250,000 rows (≈ 280 MiB) stays under the test JVM's global
  memstore limit (0.4 × ~2.1 GB ≈ 840 MB) so nothing should flush.
- Optional U-B2 (backstop): F = 2 MiB, `hbase.hstore.blockingStoreFiles=1`,
  `hbase.hstore.blockingWaitTime=600000`, compactions disabled: after the first flush every further
  flush is deferred, so the memstore climbs to 4F = 8 MiB and the next put fails with
  `RegionTooBusyException` ("Over memstore limit=8.0 M").

**B2d. Observables and instruments.**
- Operand (both): `region.getMemStoreHeapSize() + region.getMemStoreOffHeapSize()`
  (`HRegion.java:1411-1418`), i.e. the left side at `HRegion.java:5226`; limit side
  `region.getMemStoreFlushSize()` (assert it equals F at start).
- Sampler: a daemon thread polling the operand every 1 ms into a max-tracker and a list of
  (time, value); in U-A also record the value just before each drop (a drop = flush).
- Flush count: `region.getStore(f).getStorefilesCount()` after the run (compactions off), and the
  number of "Finished flush of dataSize ~.../<bytes>, heapSize ~.../<bytes>" log lines
  (`HRegion.java:3099-3105`, exact byte counts of each flushed snapshot), from the surefire output
  file `hbase-server/target/surefire-reports/...TestFlushSizeBound-output.txt`.
- U-B: `RegionTooBusyException` count in the writer (expected 0 except U-B2).
- Cannot be observed directly: the boolean returned by `isFlushSize` at each call (inferred from the
  flush that follows).

**B2e. Procedure.**
1. Copy tree, build (B2a). Add `TestFlushSizeBound.java` with methods `testReplay_F1M`,
   `testReplay_F4M`, `testReplay_F16M`, `testReplay_F1G`, `testWrite_F2M`, `testWrite_F8M`,
   `testWrite_F32M`, `testWrite_F1G`, `testWrite_backstop` (each parameterised as in B2b/B2c,
   printing one summary line: F, N, total flushed heap bytes, flush count, max sampled operand,
   memstore heap at end, RegionTooBusy count).
2. Run each method separately: `mvn -pl hbase-server test -Dtest=TestFlushSizeBound#testReplay_F1M -Dhadoop.profile=3.0`, etc.
3. Collect the summary lines and the "Finished flush" lines (`grep "Finished flush of" .../*-output.txt`).
4. `jps` afterwards: no `surefirebooter` process left.

**B2f. Predictions.** (h_e = heap of one WAL entry ≈ 1.1–1.2 KB, b = one client batch ≈ 115 KB.)

| Test | F | Predicted flush count | Each flushed snapshot heap | Max operand | Memstore at end |
|---|---|---|---|---|---|
| U-A | 1 MiB | ≈ H/F ≈ 42–46 | in (F, F + h_e] | ≤ F + h_e | < F + h_e |
| U-A | 4 MiB | ≈ 10–11 | in (F, F + h_e] | ≤ F + h_e | < F + h_e |
| U-A | 16 MiB | 2 | in (F, F + h_e] | ≤ F + h_e | < F + h_e |
| U-A ctrl | 1 GiB | 0 | — | = H (≈ 44–48 MiB) | = H |
| U-B | 2 MiB | ≈ 280 MiB / F ≈ 120–140 | ≥ F (none below F) | < 4F; typically ≤ 2F | < 4F |
| U-B | 8 MiB | ≈ 30–35 | ≥ F, median ≤ 1.5F | < 4F | < 4F |
| U-B | 32 MiB | ≈ 8 | ≥ F, median ≤ 1.25F | < 4F | < 4F |
| U-B ctrl | 1 GiB | 0 | — | ≈ 280 MiB | ≈ 280 MiB |
| U-B2 | 2 MiB, flushes deferred | 1 | — | ≤ 4F + b ≈ 8.1 MiB | RegionTooBusy ≥ 1 |

Max operand scales with F across F values (ratio max/F roughly constant for U-A, ≈ 1.0).

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| U-A: every flushed snapshot in (F, F+h_e], flush count ≈ H/F, control flushes 0 | Check at :5226 bounds replay memstore at F (claim holds on replay path) |
| U-B: all snapshots ≥ F, max < 4F, flush count ≈ total/F, control 0 flushes and max ≈ total | Normal-path trigger follows F; soft cap with backstop (claim holds) |
| Any snapshot clearly < F (e.g. < 0.9F) | Flush triggered by something else (periodic, per-changes, global pressure): check controls; if not explained, the check is not what fires flushes (claim wrong) |
| Max operand ≥ 4F without RegionTooBusyException | Backstop not applying (claim about hard bound wrong) |
| Flush count / max operand do not change with F | Usage does not follow the constraint (claim refuted) |
| Control (1 GiB) shows flushes | Some other limit binds; the test is not isolating F (inconclusive) |
| U-B2: memstore stops at ≈4F and RegionTooBusy thrown | Backstop confirmed |

**B2h. Controls.**
- F = 1 GiB control with the same workload shows the operand grows without bound under the workload
  (positive control that the workload moves usage when F does not bind).
- `getMemStoreFlushSize()` asserted equal to F (rules out a table attribute overriding the key).
- Compactions, periodic flush and store-file deferral disabled, splits disabled, so flush count and
  snapshot sizes come only from this check.
- In U-B the global memstore limit (≈ 840 MB in a 2.2 GB test JVM) is far above 4 × 32 MiB.

### B3. Cluster tier

**B3a. Environment and build.**
- One Linux host, ≥ 8 GB RAM, ≥ 30 GB free local disk at `/mydata/s4` (adjust the prefix; local disk,
  not NFS). JDK 8.
- Build in the local copy: `cd /mydata/s4/hbase-src && mvn clean install -DskipTests -Dhadoop.profile=3.0 && mvn package assembly:single -DskipTests -Dhadoop.profile=3.0`;
  unpack `hbase-assembly/target/hbase-2.6.7-bin.tar.gz` to `/mydata/s4/hbase-2.6.7`.
- Pseudo-distributed on the local filesystem: HBase-managed ZooKeeper, one HMaster, one
  RegionServer (separate JVMs).
- `conf/hbase-env.sh`: `export HBASE_HEAPSIZE=1G` (master/ZK), `export HBASE_REGIONSERVER_OPTS="-Xms2g -Xmx2g -XX:+UseG1GC"`,
  `export HBASE_LOG_DIR=/mydata/s4/logs`, `export HBASE_PID_DIR=/mydata/s4/pids`, `export HBASE_MANAGES_ZK=true`.
- `conf/hbase-site.xml`:
  - `hbase.cluster.distributed=true`, `hbase.rootdir=file:///mydata/s4/hbase-root`,
    `hbase.wal.dir=file:///mydata/s4/hbase-wal`, `hbase.tmp.dir=/mydata/s4/tmp`,
    `hbase.zookeeper.property.dataDir=/mydata/s4/zk`, `hbase.unsafe.stream.capability.enforce=false`
  - `hbase.hregion.memstore.flush.size=<F>` (knob)
  - `hbase.hregion.memstore.mslab.enabled=false` (arms C1/C0, so live heap ≈ accounted memstore)
  - `hbase.hstore.blockingStoreFiles=1000`, `hbase.regionserver.optionalcacheflushinterval=0`,
    `hbase.regionserver.metrics.period=1000`

**B3b. Knobs.**
- C1: F ∈ {8 MiB = 8388608, 32 MiB = 33554432, 128 MiB = 134217728 (default)}, set in
  `hbase-site.xml`, RegionServer restarted (`stop-hbase.sh`/`start-hbase.sh`) per value.
- C0 control: F = 1 GiB = 1073741824 (not binding; global memstore limit binds).
- C2 (realistic default memory layout): F = 32 MiB with `hbase.hregion.memstore.mslab.enabled=true`.
- Cross-check of the online path (optional): with site F = 128 MiB, `alter 'FlushT', MEMSTORE_FLUSHSIZE => '33554432'`
  and repeat C1 for 32 MiB; results should match the site-key run.

**B3c. Workload.**
- `bin/hbase pe --nomapred --table=FlushT --rows=1000000 --valueSize=1000 --splitPolicy=org.apache.hadoop.hbase.regionserver.DisabledRegionSplitPolicy sequentialWrite 1`
  (one client, one region, BufferedMutator 2 MB buffer, WAL on).
- Size: 1,000,000 × (≈1,052 B serialized cell) ≈ 1.05 GB data, ≈ 1.1–1.2 GB heap-accounted → at
  F = 8 MiB ≈ 135–145 flushes, 32 MiB ≈ 34–36, 128 MiB ≈ 8–9; at 1 GiB the global low mark
  (≈ 0.95 × 0.4 × max heap ≈ 690–780 MB, logged at RS start) is reached before F.
- Duration: a few minutes per arm. Disk per arm: ≈ 1.1 GB HFiles + ≈ 1.1 GB WAL (+ compaction
  rewrites) → ≤ 5 GB.

**B3d. Observables and instruments.**
- Per-flush snapshot (operand at the moment the flush starts and is committed): RS log lines
  `Flushing <enc> 1/1 column families, dataSize=... heapSize=...` and `Finished flush of dataSize ~.../<bytes>, heapSize ~.../<bytes>` for the FlushT region
  (`grep -E "Flushing|Finished flush" /mydata/s4/logs/hbase-*-regionserver-*.log | grep <encoded region name>`).
  Get the encoded name from `http://localhost:16010/table.jsp?name=FlushT` or `list_regions 'FlushT'`.
- Accounted memstore over time: `curl -s 'http://localhost:16030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=Server'`
  fields `memStoreHeapSize`, `memStoreOffHeapSize`, `memStoreSize`, `flushQueueLength`, sampled every
  1 s (metrics period set to 1 s).
- Actual resource: RegionServer live heap. Baseline B0 = `jmap -histo:live <rs-pid> | tail -1`
  (total bytes, forces a full GC) taken 3× while idle after table creation. During load, the same
  command every 10 s → live bytes L(t). Also `jstat -gc <rs-pid> 1000` for continuous used heap.
  RS pid: `cat /mydata/s4/pids/hbase-*-regionserver.pid`.
- Disk side effect: `find /mydata/s4/hbase-root/data/default/FlushT -path '*/info0/*' -type f -printf '%s\n'`
  (HFile sizes after each arm; with compactions on these are merged, so the flush log is primary).
- Blocking: `grep -c "Over memstore limit" <rs log>`; PE completes without error.
- Global pressure: `grep "due to global heap pressure\|Blocking updates" <rs log>`.
- Cannot be observed directly: the isFlushSize verdict; heap of individual memstore objects (the live
  heap includes other objects: B0 subtraction and MSLAB off make the difference attributable).

**B3e. Procedure.**
1. Build and unpack (B3a). Write `hbase-env.sh`, `hbase-site.xml` with F for the arm. `mkdir -p /mydata/s4/{logs,pids,tmp,zk}`.
2. `bin/start-hbase.sh`; wait until `echo status | bin/hbase shell -n` reports 1 server. Record the
   `globalMemStoreLimit=..., globalMemStoreLimitLowMark=...` line from the RS log.
3. If FlushT exists from a previous arm: `echo "disable 'FlushT'; drop 'FlushT'" | bin/hbase shell -n`.
4. Pre-create through PE's own path: PE creates FlushT with the split policy at start; to take B0 first,
   run PE once with `--rows=1` and then measure B0 (3 samples, 10 s apart).
5. Start samplers in the background: JMX curl loop (1 s) to `jmx-<F>.log`; `jmap -histo:live` loop
   (10 s) to `live-<F>.log`; `jstat -gc <pid> 1000 > jstat-<F>.log`.
6. Run the PE command (B3c). When it ends, keep samplers 30 s more, then stop them.
7. Extract the region's `Flushing`/`Finished flush` lines; compute count, min/median/max snapshot
   heapSize; max JMX `memStoreHeapSize`; max (L(t) − B0).
8. `bin/stop-hbase.sh`; `jps` shows no HMaster/HRegionServer/HQuorumPeer. Change F (and MSLAB for
   C2), repeat from step 1 for each arm (C1 ×3, C0, C2). Optionally delete `/mydata/s4/hbase-root`,
   `hbase-wal`, `zk` between arms for a clean start.

**B3f. Predictions.**

| Arm | F | Flushes of FlushT | Snapshot heapSize | Max JMX memStoreHeapSize | Max (L − B0) |
|---|---|---|---|---|---|
| C1 | 8 MiB | ≈ 135–145 | all ≥ 8 MiB, median ≤ 12 MiB | < 32 MiB (4F) | ≈ max memStoreHeapSize ± 30 MiB |
| C1 | 32 MiB | ≈ 34–36 | all ≥ 32 MiB, median ≤ 40 MiB | < 128 MiB, typically ≤ 48 MiB | ≈ 35–80 MiB |
| C1 | 128 MiB | ≈ 8–9 | all ≥ 128 MiB, median ≤ 150 MiB | < 512 MiB, typically ≤ 180 MiB | ≈ 130–210 MiB |
| C0 ctrl | 1 GiB | flushes only via "global heap pressure" | ≈ global low mark (≈ 690–780 MB) | ≈ global low/high mark, ≫ 180 MiB | ≈ 700–850 MB |
| C2 | 32 MiB, MSLAB on | ≈ 34–36 | as C1 32 MiB | as C1 32 MiB | rises to ≈ ceil(peak/2 MiB)×2 MiB and stays there after flushes (pooled chunks), still ≪ C0 |

Relation: max memStoreHeapSize and max (L − B0) increase monotonically with F, staying within
[F, 4F) for C1; zero "Over memstore limit" lines in C1. A reading of max memstore ≥ 4F, or of flat
usage across F values, contradicts the claim.

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| C1 snapshots all ≥ F, max < 4F, peak live-heap increment tracks F (8 < 32 < 128 MiB arms), C0 climbs to the global mark | Flush size governs region memstore memory (claim confirmed) |
| C1 peak memstore same for all F | Usage does not follow the constraint (claim refuted) |
| Snapshots ≪ F in C1 | Other triggers firing (check `optionalcacheflushinterval`, maxlogs WAL-count flushes, global pressure lines): inconclusive until removed |
| Max memStoreHeapSize ≥ 4F with "Over memstore limit" lines | Flush could not keep up; backstop binding rather than F (soft cap overshoot; claim holds only with the 4× bound) |
| Max memStoreHeapSize ≥ 4F with no "Over memstore limit" | Backstop bypassed (claim wrong) |
| L − B0 ≫ memStoreHeapSize in C1 | Accounted size underestimates real heap or other consumers dominate (report as discrepancy) |
| C0 does not exceed C1 128 MiB arm | Workload cannot drive memstore past F; positive control failed (not confirmed) |

**B3h. Controls.**
- C0 (F = 1 GiB) is the positive control: same workload, F not binding, memstore rises to the global
  limit, proving the workload can move usage far past the C1 values.
- MSLAB off in C1/C0 so cells are individually freed after a flush and live heap reflects the memstore;
  C2 shows the default layout separately.
- Splits disabled (otherwise at F = 8 MiB the region splits at 2F = 16 MiB and per-region numbers mix);
  `blockingStoreFiles` raised (no flush deferral); periodic flush off; one client, one region.
- Global limit logged at startup and checked to be > 4 × 128 MiB = 512 MiB for C1 arms (with
  `-Xmx2g`, 0.95 × 0.4 × ~1.9–2.0 GB ≈ 720–780 MB).
- B0 measured idle with the table created, same JVM, to subtract non-memstore live heap.

**B4. Risks and cleanup.**
- Disk: unit tier ≤ 2 GB under `hbase-server/target/test-data` of the local copy; cluster tier ≤ 5 GB
  per arm under `/mydata/s4` (HFiles, WAL, oldWALs kept ~10 min by the cleaner). Check `df -h /mydata`
  before each arm; delete `/mydata/s4/hbase-root`, `/mydata/s4/hbase-wal`, `/mydata/s4/zk`,
  `/mydata/s4/tmp` after the run.
- Memory: RS 2 GB + master 1 GB + ZK + PE client (default heap) + Maven/test JVM 2.2 GB; run tiers
  one at a time on an ≥ 8 GB host.
- Ports: 2181 (ZK), 16000/16010 (master), 16020/16030 (RS); check they are free (`ss -ltn`) before
  starting; if another user's HBase uses them, shift with `hbase.zookeeper.property.clientPort`,
  `hbase.master.port`, `hbase.master.info.port`, `hbase.regionserver.port`, `hbase.regionserver.info.port`.
- `jmap -histo:live` causes full GCs every 10 s; acceptable for this test, mention in results.
- Cleanup: `bin/stop-hbase.sh`; if anything remains, `bin/hbase-daemon.sh stop regionserver|master|zookeeper`;
  kill leftover sampler loops; `jps` must show no HMaster, HRegionServer, HQuorumPeer,
  PerformanceEvaluation or surefire processes.

## C. Sources read

- ~/writeup-hbase/playbook-autonomous.md
- ~/writeup-hbase/_TEMPLATE-autonomous.md
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegion.java (690-710, 830-850, 925-943, 1336-1360, 2524-2600, 2898-2910, 2960-3022, 3095-3110, 4560-4610, 5100-5140, 5150-5300, 5440-5640, 7790-7825, 8527-8640)
- hbase-common/src/main/java/org/apache/hadoop/hbase/HConstants.java (470-485, 1300-1301)
- hbase-client/src/main/java/org/apache/hadoop/hbase/client/TableDescriptorBuilder.java (114-115, 229-255, 487-494, 1047-1075)
- hbase-common/src/main/resources/hbase-default.xml (301-304, 343-346, 709-710, 721-799, 856-859)
- hbase-server/src/main/java/org/apache/hadoop/hbase/util/TableDescriptorChecker.java (60-130, 370-389)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MemStoreFlusher.java (125-135, 150-175, 268-276, 450-480, 560-660)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/FlushLargeStoresPolicy.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/FlushAllLargeStoresPolicy.java (50-70)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/FlushPolicyFactory.java (grep)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/Segment.java (50-62, 174-176, 307-376)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/CompactingMemStore.java (54-57, 135-144)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MemStoreLAB.java (50-65)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegionServer.java (1815-1818)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/CompactSplit.java (87)
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/util/MemorySizeUtil.java (grep 44-228)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RegionServerAccounting.java (grep 44-71)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MemStoreSize.java (grep)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MetricsRegionWrapperImpl.java (125, 295-298)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/DisabledRegionSplitPolicy.java (grep)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MetricsRegionServerWrapperImpl.java (104-105)
- grep of getMemStoreFlushSize users: RegionServicesForStores.java, FlushLargeStoresPolicy.java, CompactingMemStore.java, IncreasingToUpperBoundRegionSplitPolicy.java, HStore.java, StripeStoreConfig.java, CompactionConfiguration.java
- hbase-hadoop-compat/src/main/java/org/apache/hadoop/hbase/regionserver/MetricsRegionServerSource.java (227-230, 319, 481-561)
- hbase-hadoop2-compat/src/main/java/org/apache/hadoop/hbase/regionserver/MetricsRegionSourceImpl.java (70-90, 205-217, 286-293)
- hbase-hadoop2-compat/src/main/java/org/apache/hadoop/hbase/regionserver/MetricsRegionServerSourceImpl.java (515-517)
- hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/TestHRegion.java (720-780, grep)
- hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/TestPerColumnFamilyFlush.java (grep)
- hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/TestRecoveredEdits.java (grep)
- hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/throttle/TestFlushWithThroughputController.java (188)
- hbase-server/src/test/java/org/apache/hadoop/hbase/HBaseTestingUtility.java (grep: startMiniCluster, createRegionAndWAL)
- hbase-server/src/test/java/org/apache/hadoop/hbase/MiniHBaseCluster.java (781)
- hbase-mapreduce/src/test/java/org/apache/hadoop/hbase/PerformanceEvaluation.java (354-480, 2720-2800)
- bin/hbase (700-703)
- conf/hbase-env.sh (grep), conf/hbase-site.xml (20-60)
- pom.xml (728-785)

## D. Stage-4 feedback

none yet

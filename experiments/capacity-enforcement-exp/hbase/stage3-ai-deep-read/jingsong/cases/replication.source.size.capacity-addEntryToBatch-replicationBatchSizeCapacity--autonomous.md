# replication.source.size.capacity — verification solution  <!-- file: cases/replication.source.size.capacity-addEntryToBatch-replicationBatchSizeCapacity--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | [`ReplicationSourceWALReader.java:226`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/replication/regionserver/ReplicationSourceWALReader.java#L226) (the `return totalBufferTooLarge \|\| batch.getHeapSize() >= replicationBatchSizeCapacity \|\| batch.getNbEntries() >= replicationBatchCountCapacity` condition, lines 226-227, in method `addEntryToBatch`; not a helper unit) |
| Pinned source | `rel/2.6.7` |
| Session / date | autonomous agent, 2026-12-07 |
| Estimate | `positive`: the per-batch heap estimate of WAL entries a replication source reads ahead is cut off at the first entry that makes it reach `replication.source.size.capacity`, so the heap held per WAL group by the reader/shipper pair is bounded by about `(replication.source.nb.batches + 2) × (capacity + one entry)` and moves with the key. The bound is per batch and per WAL group per peer, not RS-wide, and overshoots by up to one WAL entry. |
| Ground | — |

> Parts of the file name: constraint `replication.source.size.capacity`; function `addEntryToBatch`
> (the method that encloses the given line; it is also the main enforcement point);
> limit-side operand `replicationBatchSizeCapacity`.
> Line 226 has three operands. This case covers the size operand. The other two are named in A1/A3 and serve as controls.

## A. Constraint trace

**A1. The constraint.**
- Name: `replication.source.size.capacity` (exact key, no placeholder).
- Kind: configuration key, read as a string literal with an inline default. No `HConstants` constant exists for it.
- First declared and read in the `ReplicationSourceWALReader` constructor:
  [`ReplicationSourceWALReader.java:100-101`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/replication/regionserver/ReplicationSourceWALReader.java#L100-L101)
  `this.replicationBatchSizeCapacity = this.conf.getLong("replication.source.size.capacity", 1024 * 1024 * 64);`
  The value goes into the field `replicationBatchSizeCapacity` (declared at `ReplicationSourceWALReader.java:66-67`, commented "max (heap) size of each batch").
- `hbase-default.xml`: **no entry** (I grepped `hbase-common/src/main/resources/hbase-default.xml`; no `replication.source.*capacity` key is there). The Java literal default wins: **67,108,864 bytes (64 MiB)**.
- Unit: bytes, compared against the batch's heap-size *estimate*. `Configuration.getLong` takes a plain number, not `64m`.
- How it can be set:
  1. In `hbase-site.xml` on each RegionServer. Takes effect when a new reader is built (RS restart, or any source refresh). `update_config` does not reach it: `Replication.onConfigurationChange` only swaps its own `conf` field (`Replication.java:273-275`), and existing readers keep the value from their constructor.
  2. Per peer, as a peer `CONFIG` entry (`add_peer ... CONFIG => {...}` / `update_peer_config`). `ReplicationSourceManager.createSource` merges peer config over the RS conf (`ReplicationSourceManager.java:322-331`). A change to any `replication.source.*` key in the peer config triggers `refreshSources` online (`PeerProcedureHandlerImpl.java:102-115, 150-156`), so this route needs no restart.
- Read by: every RegionServer replication source. One reader per WAL group per source, created in `ReplicationSource.createNewWALReader` (`ReplicationSource.java:408-413`). The serial variant `SerialReplicationSourceWALReader` inherits the field and the check (`SerialReplicationSourceWALReader.java:52,107`). Recovered queues (`RecoveredReplicationSource extends ReplicationSource`, `RecoveredReplicationSource.java:44`) get their own readers too. In standalone mode the RS runs inside the single `HMaster` JVM.
- Related sources at the same check (not the primary constraint):
  - `replication.source.nb.capacity` (int, default 25,000, `ReplicationSourceWALReader.java:102`): a count cap on entries per batch.
  - `replication.total.buffer.quota` (`HConstants.REPLICATION_SOURCE_TOTAL_BUFFER_KEY`, default 256 MiB, `HConstants.java:1023-1030`, read at `ReplicationSourceManager.java:224-225`): the RS-wide quota behind `totalBufferTooLarge`.
  - `replication.source.nb.batches` (default 1, `ReplicationSourceWALReader.java:105`): the capacity of the hand-off queue, which multiplies the per-batch bound.

**A2. What it caps.**
- Resource: RegionServer **on-heap** memory holding decoded WAL entries (`WAL.Entry` with `WALEdit` cells, i.e. `KeyValue` objects with their own `byte[]`). These are read ahead of shipping to a peer: one batch at a time, per WAL group, per replication source.
- Quantity compared: `WALEntryBatch.heapSize`. This is the sum, over the batch's entries, of `getEntrySizeIncludeBulkLoad(entry)` = `edit.heapSize() + key.estimatedSerializedSizeOf()` + the sum of bulk-loaded HFile sizes named in the edit (`ReplicationSourceWALReader.java:220-222, 317-320, 322-324`; `WALEntryBatch.java:153-155, 179-183`).
  - `WALEdit.heapSize()` = ArrayList overhead + Σ `cell.heapSize()` (`WALEdit.java:288-294`).
  - For a WAL-decoded cell, `cell.heapSize()` = KeyValue fixed overhead + `sizeOfByteArray(length)` (`KeyValue.java:2235-2247`), because the WAL decoder allocates one `byte[]` per cell and builds `new KeyValue(bytes, 0, len)` (`WALCellCodec.java:405-407` → `KeyValueCodecWithTags.java:77` → `KeyValueUtil.java:645-663`).
  - So the estimate tracks real heap closely for normal edits.
  - The bulk-load term counts bytes that are *not* on heap. It over-counts, which makes the cap conservative.

**A3. Mechanism.**
1. The reader thread loop (`ReplicationSourceWALReader.java:136-208`) does the following:
   - If the peer is disabled, it sleeps without reading (142-145).
   - It checks the RS-wide quota first (`checkBufferQuota`, 149-151 → 277-284 → `ReplicationSourceManager.checkBufferQuota`, `ReplicationSourceManager.java:1025-1032`: `totalBufferUsed > totalBufferLimit` → sleep `sleepForRetries` and retry).
   - It creates a batch (175, `createBatch` 286-288; this preallocates `new ArrayList<>(replication.source.nb.capacity)`, `WALEntryBatch.java:64-65`).
   - It fills the batch in `readWALEntries` (178, 238-264).
2. For each entry that passes the filter, `addEntryToBatch` (211-228):
   - appends the entry and its size (221) and adds the size to `heapSize` (222 → 324);
   - adds the entry's bulk-load-excluded size to the RS-wide `totalBufferUsed` (`acquireWALEntryBufferQuota`, 223 → `ReplicationSourceManager.java:965-968, 990-996`), which returns `newBufferUsed >= totalBufferLimit`.
3. **The check**,
   [`ReplicationSourceWALReader.java:226`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/replication/regionserver/ReplicationSourceWALReader.java#L226-L227):
   `return totalBufferTooLarge || batch.getHeapSize() >= replicationBatchSizeCapacity || batch.getNbEntries() >= replicationBatchCountCapacity;`
   - **true** → `readWALEntries` breaks (246-248). The batch is closed and handed to `entryBatchQueue.put(batch)` (183). The queue is a `LinkedBlockingQueue(replication.source.nb.batches)` (110), so `put` **blocks** while the queue is full. While blocked, the reader holds the finished batch and reads nothing more.
   - **false** → the reader takes the next entry. Other events also end a batch early: a WAL file switch (252-254), or no more readable data (256-261). So batches are often *smaller* than the cap. Batches never span WAL files, which means a cap larger than the WAL roll size can never be reached.
4. The shipper (`ReplicationSourceShipper.run`, `ReplicationSourceShipper.java:100-126`) works like this:
   - It `poll`s one batch at a time (109).
   - It may sleep in the bandwidth throttle (160 → `ReplicationSource.tryThrottle`, `ReplicationSource.java:463-476`).
   - It calls the endpoint's blocking `replicate` (178). For the default endpoint this retries internally until success (`HBaseInterClusterReplicationEndpoint.java:530-590`).
   - Only after success does it release the batch's quota (`postShipEdits`, 198 → `ReplicationSource.java:802-808`).
   - So while a shipment is slow, the shipper holds one batch, the queue holds `nb.batches`, and the reader holds one more, blocked in `put`.

   Steady-state heap pinned per WAL group per source when shipping lags:
   `(nb.batches + 2) × (C + e)`, where `C` = `replication.source.size.capacity` and `e` < size of the largest single entry. The code comment at 103-104 says "`× (nb.batches + 1)`". That omits the batch the shipper holds.

Bypasses and overshoot:
- **Overshoot by one entry.** The test is done *after* the entry is added (221 before 226). A batch ends with `C ≤ heapSize < C + e_last`.
  - A single entry larger than `C` makes a one-entry batch of any size.
  - Entry size is not bounded by this key. It is bounded by what one write can put into one WAL edit: per cell `hbase.client.keyvalue.maxsize` (10 MiB default, `hbase-default.xml:581-582`), per request `hbase.ipc.max.request.size` (256 MiB default, `RpcServer.java:181,196`).
- **Per batch, not per process.** The RS total scales with (#peers × #WAL groups + #recovered queues) × `(nb.batches+2)`. The RS-wide cap is `replication.total.buffer.quota`. That quota is checked *before* a batch is started (149) and ends a batch once reached (223/226), so it can itself be overshot by up to one batch per reader. `TestGlobalReplicationThrottler.java:136-142` says so.
- **Uncounted heap:**
  - the `WALKeyImpl` objects (only `estimatedSerializedSizeOf`, `WALKeyImpl.java:609-…`, is counted);
  - the preallocated `ArrayList` of `nb.capacity` references per batch (`WALEntryBatch.java:65`; about 100 KB at the default 25,000, but 40 MB per batch if `nb.capacity` were set to 10 million);
  - the shipper's copied entry list (`WALEntryBatch.java:81-83`, references only);
  - the serialized RPC copy built during `replicate` (A4).
- **Bulk-load term.** HFile sizes are added to `heapSize` (319) but not to `usedBufferSize` (`WALEntryBatch.java:161-165`), so the two accountings differ for bulk-load edits.

**A4. Other consumers.**
Same RS heap, outside this key:
- memstores (`hbase.regionserver.global.memstore.size`) and MSLAB chunk pool;
- block cache;
- RPC call queue and request buffers;
- WAL writer buffers;
- the endpoint's in-flight request. `HBaseInterClusterReplicationEndpoint` splits a batch into sub-batches of at most `replicationRpcLimit = 0.95 × hbase.ipc.max.request.size` (`HBaseInterClusterReplicationEndpoint.java:188-189, 257-270`) and serializes them into RPC cell blocks, a transient second copy of up to one batch;
- the peer's `ReplicationSink` buffers on the sink cluster.

Disk: WAL files whose edits are not yet shipped stay in `WALs/` / `oldWALs/` under `hbase.rootdir`. That retention follows replication lag, not this key.

**A5. Evidence beyond the source.**
- In-tree javadoc `HConstants.java:1023-1027`: the total quota "will prevent server getting OOM if there are many peers. Default value is 256MB which is four times to default replication.source.size.capacity". This confirms the 64 MiB per-batch default is understood as a heap bound.
- In-tree tests set the key low to force small batches: `TestMasterReplication.java:118`, `TestPerTableCFReplication.java:107`, `TestMultiSlaveReplication.java:91` (1024), and several at 10240.
- `TestGlobalReplicationThrottler.java:136-142` documents the one-batch overshoot of the RS-wide quota.
- `TestBasicWALEntryStream.java:296-331` shows how to drive the reader against a mocked source. The B2 harness is modelled on it.
- I tried the HBase reference guide (`https://hbase.apache.org/book.html`). The part I could read did not mention the key, so I rely on no external document.

## B. Verification solution

**B1. Claim under test.**
1. Every full batch the reader builds has an estimated heap size `C ≤ heapSize < C + e` (e = size of its last entry).
2. The heap the RegionServer actually pins for un-shipped replication edits, with the shipper stalled, is about `(nb.batches + 2) × C` (+ ≤ one entry per batch) and scales linearly with `C`, as long as `replication.total.buffer.quota` and `replication.source.nb.capacity` do not bind first.

The claim is wrong if:
- batch size does not change with `C`; or
- batches exceed `C` by more than one entry; or
- pinned heap does not scale with `C`; or
- pinned heap is far above `(nb.batches+2)×(C+e)`.

### B2. Unit tier

**B2a. Environment and build.**
- JDK 8, Maven ≥ 3.5, on local disk. Copy the tree: `rsync -a ~/hbase-2.6.7/ $WORK/hbase-src/`, where `$WORK` is a local-disk directory with ≥ 15 GB free (build + about 3 GB of MiniDFS data). Never use shared storage.
- `cd $WORK/hbase-src && mvn -pl hbase-server -am install -DskipTests -Dhadoop.profile=3.0`.
- New test file (in the copy only):
  `hbase-server/src/test/java/org/apache/hadoop/hbase/replication/regionserver/TestReplicationSourceBatchSizeCapacity.java`.
  It is in the same package so it can use package-private `WALEntryBatch`, `ReplicationSourceWALReader.entryBatchQueue` and `ReplicationSourceManager` quota methods. Skeleton:
  - `@Tag(ReplicationTests.TAG) @Tag(MediumTests.TAG) public class TestReplicationSourceBatchSizeCapacity extends WALEntryStreamTestBase`.
  - `@BeforeAll static void setUpBeforeClass()`:
    - `TEST_UTIL.getConfiguration().setClass(WALFactory.WAL_PROVIDER, FSHLogProvider.class, AbstractFSWALProvider.class)`;
    - `TEST_UTIL.getConfiguration().setLong("hbase.regionserver.hlog.blocksize", 4L << 30)` (so the WAL never asks to roll);
    - `startCluster()` (MiniDFSCluster with 3 DataNodes, `WALEntryStreamTestBase.java:135-143`).
  - `@BeforeEach void init() { CONF.setBoolean(HConstants.ENABLE_WAL_COMPRESSION, false); initWAL(); }`.
  - Helper `appendBig(int count, int valueSize)`: one random `byte[valueSize]` value; for `i` in `0..count-1`:
    - `WALEdit edit = new WALEdit(); edit.add(new KeyValue(Bytes.toBytes(i), family, qualifier, now, value));`
    - `txid = log.appendData(info, new WALKeyImpl(info.getEncodedNameAsBytes(), tableName, now, mvcc, scopes), edit);`
    - `log.sync(txid)` every 50 appends and at the end.
  - Helper `newReader(Configuration conf)`: copies `mockReplicationSource`/`createMockGlobalMetrics` from `TestBasicWALEntryStream.java:296-321`. It builds a real `ReplicationSourceManager(null, null, conf, null, null, null, null, null, null, globalMetrics)` (its constructor reads the quota from `conf`), a mocked `ReplicationSource` with `isPeerEnabled() == true`, and then `new ReplicationSourceWALReader(fs, conf, logQueue, 0, e -> e, source, fakeWalGroupId)`. It returns the reader (not yet started) and the manager.
  - Helper `runCase(long C, int V, int K, Long quota, Integer nbCap)`: see B2e. One `@Test` method per row in B2b (distinct method names, because `initWAL()` names the WAL after the method).
- JVM options: run with `-Dsurefire.Xmx=3g` (pom default 2200m, `pom.xml:728`).

> **A1 (2026-12-10, stage-4 audit, before any reading).** Build and run on node `pc99` from a per-case
> `copy-source.sh` copy (`/mydata/jingsong-s4-hbase/replication.source.size.capacity-addEntryToBatch-replicationBatchSizeCapacity-run1/src`).
> The `mvn ... install` step is dropped: every 2.6.7 module is already in `~/.m2` on the node, and a case copy is never
> installed. Command (Maven online): `mvn -B -pl hbase-server test -Dtest=TestReplicationSourceBatchSizeCapacity
> -Dhadoop.profile=3.0 -Dsurefire.Xmx=3g -DfailIfNoTests=false -Dsurefire.failIfNoSpecifiedTests=false`
> (harness `run-unit.sh`). Surefire's `hbase-surefire.argLine` gives -Xmx3g, Parallel GC on JDK 8.
>
> **A2 (2026-12-10).** The test methods are `t0Warmup`, `t1U1` … `t8U8`, run in name order
> (`@TestMethodOrder(MethodName)`). `t0Warmup` is a discarded warm-up arm (W0: C = 1 MiB, V = 100,000, K = 60, not
> judged) so every heap baseline is taken after the JVM's first-reading extras.
>
> **A4 (2026-12-10).** The mocked `ReplicationSource` and the global-metrics mock are `withSettings().stubOnly()` (Mockito
> keeps no invocation arguments); the reader's quota sleep is `replication.source.sleepforretries` = 10 ms, set by
> `WALEntryStreamTestBase.startCluster`. The reader's peer id is the row label (U1 … U8), so the quota WARN
> (`peer=<label>, can't read more edits from WAL as buffer usage …`) is attributable per row.

**B2b. Knobs.**
Set on `Configuration conf = new Configuration(CONF)` before building the reader. `nb.capacity` stays at the default 25,000 unless stated. The quota is set to 8 GiB (`HConstants.REPLICATION_SOURCE_TOTAL_BUFFER_KEY`) so it never binds, unless stated.

| Test | `replication.source.size.capacity` C | value size V | entries K | other | why |
|---|---|---|---|---|---|
| U1 | 1,048,576 | 100,000 | 1,000 | — | small cap, many batches |
| U2 | 4,194,304 | 100,000 | 1,000 | — | 4× U1 |
| U3 | 16,777,216 | 100,000 | 1,000 | — | 16× U1 |
| U4 | 67,108,864 (default) | 100,000 | 3,000 | — | default; heap delta measurable |
| U5 | 4,194,304 | 3,000,000 | 20 | — | overshoot by < one entry |
| U6 | 4,194,304 | 8,000,000 | 6 | — | single entry > C |
| U7 (control) | 67,108,864 | 100,000 | 1,000 | quota = 8,388,608 | the other operand (`totalBufferTooLarge`) binds instead |
| U8 (control) | 67,108,864 | 100,000 | 1,000 | `nb.capacity` = 50 | the count operand binds instead |

**B2c. Workload.**
- K WAL entries of one cell each, with value V, are appended and synced to a single WAL on MiniDFS before the reader starts. So the data exceeds several batches and no file switch happens.
- Per-entry estimated size `e ≈ V + ~150-300 B`: KeyValue overhead + array header + key bytes, plus `WALEdit` list overhead and the `WALKey` estimate. The exact `e` is measured as `heapSize / nbEntries` of the first batch.
- Expected entries per full batch: `k = ceil(C / e)`. With `e ≈ 100,250`:

  | Test | k | heapSize |
  |---|---|---|
  | U1 | 11 | ≈ 1.10 MB |
  | U2 | 42 | ≈ 4.21 MB |
  | U3 | 168 | ≈ 16.84 MB |
  | U4 | 670 | ≈ 67.17 MB |

- Number of full batches = `floor(K / k)`: U1 90, U2 23, U3 5, U4 4.
- WAL bytes written: U1-U3 about 100 MB each, U4 about 300 MB (× 3 HDFS replicas).

**B2d. Observables and instruments.**
- Per batch, from the objects themselves: `batch.getHeapSize()` (the operand), `batch.getNbEntries()`, `batch.getUsedBufferSize()`.
- Plateau: `manager.getTotalBufferUsed()`, plus `reader.getState()` and `reader.entryBatchQueue.size()`.
- Coarse actual heap: `ManagementFactory.getMemoryMXBean().getHeapMemoryUsage().getUsed()` after three `System.gc()` calls with 200 ms sleeps. Taken before `reader.start()` (H0) and at the plateau (H1). This is only meaningful for U3/U4, where the expected delta (2 batches, about 34 / 134 MB) is above MiniDFS noise.
- Not observable directly: the exact retained size of the batches (no heap-dump analysis in-test).

> **A3 (2026-12-10, before any reading).** H0 and H1 are read with measure-lib `jvm.py live-heap <own pid>`
> (`jcmd GC.run` + `GC.run_finalization` + `GC.class_histogram` Total: live bytes after a full GC, TLAB-free), started by
> the test through `ProcessBuilder`, instead of `MemoryMXBean` after `System.gc()` (that reading carries the reading
> thread's TLAB/eden, 5–13 MB in earlier HBase cases). Resolution: exact live bytes; the ±25 % band below is the
> allowance for MiniDFS/JVM background objects (≥ 8.4 MB at U3). `KeyValue` instance counts are logged, recorded only.
> **Retained copies on the measured path (audit).** Per held batch: each entry's decoded `KeyValue` and its own
> `byte[]` (counted by `cell.heapSize()`), its `WALEdit` list (counted, `ClassSize.ARRAYLIST`), its `WALKeyImpl`
> objects, `WAL.Entry`, the `Pair<Entry, Long>` and boxed size (not counted; a few hundred bytes per entry, < 0.5 % of a
> 100 KB entry), and the batch's preallocated `ArrayList(nb.capacity)` (≈ 100 KB at 25,000; < 0.6 % of a 16.8 MB batch).
> The reader keeps no prefetched entry after the size check breaks (`readWALEntries` breaks before `hasNext`,
> `ReplicationSourceWALReader.java:246-248`), and its open `WALEntryStream` (a few hundred KB of stream buffers) is new
> between H0 and H1. Whatever the WAL writer keeps after the appends is in both H0 and H1. Expected `(H1 − H0)/P` ≈ 1.0–1.03.

**B2e. Procedure.** Inside `runCase`:
1. `appendBig(K, V)`.
2. Build the reader with knobs. Record H0. `reader.start()`.
3. Wait (with `Waiter.waitFor`, 60 s timeout) until the reader has stopped advancing. For U1-U6/U8 that means `reader.getState() == WAITING` and `entryBatchQueue.size() == 1` (blocked in `put`). For U7 it means `TIMED_WAITING` in `checkBufferQuota`'s sleep. Then sample `getTotalBufferUsed()` twice, 1 s apart; they must be equal. Record P and H1.
4. Loop `b = reader.poll(30_000)` until `null` or entries consumed == K. For each `b`, log `heapSize, nbEntries, usedBufferSize` and call `manager.releaseWALEntryBatchBufferQuota(b)` (this mimics the shipper's release).
5. Assert the predictions (B2f) on all batches except the last, which is partial. Stop the reader: `reader.setReaderRunning(false); reader.interrupt(); reader.join()`.
6. Command: `mvn -pl hbase-server test -Dtest=TestReplicationSourceBatchSizeCapacity -Dhadoop.profile=3.0 -Dsurefire.Xmx=3g`.
   Readings come from the test's log lines (prefix them, e.g. `O107:`) in `hbase-server/target/surefire-reports/*-output.txt`.

> **A5 (2026-12-10, before any reading).** Exact procedure and judgement. (3) Plateau = `getTotalBufferUsed()` > 0 and
> unchanged for 2 s (sampled every 20 ms, 60 s timeout); P2 is read 1 s later and must equal P; reader state and queue
> size are recorded. (4) The drain polls (30 s) until K entries are consumed, logging one `O107-BATCH` line per batch
> (nb, heapSize, usedBufferSize) and releasing its quota. (5) The test asserts only harness facts (plateau reached,
> consumed == K); it logs one `O107-RESULT` line per row, and the frozen `check-unit.py` judges B2f from those lines
> and from the reader's `inited, replicationBatchSizeCapacity=` line (effective value per row).

**B2f. Predictions.**
For U1-U4, every full batch has:
- `nbEntries == ceil(C/e)`;
- `C ≤ heapSize < C + e`;
- `usedBufferSize == heapSize` (no bulk load).

Values: U1 ≈ 1.10 MB, U2 ≈ 4.21 MB, U3 ≈ 16.84 MB, U4 ≈ 67.17 MB. `heapSize/C` falls in [1, 1 + e/C) and is the same function of C across U1-U4.

Plateau `P == 2 × heapSize(full batch)`: one batch queued and one held by the blocked reader; there is no shipper here.
- U3 ≈ 33.7 MB, U4 ≈ 134.3 MB.
- `H1 − H0` within ±25% of P for U3 and U4.

Single-test cases:
- U5: `nbEntries == 2`, heapSize ≈ 6.0 MB (≈ 1.43 C; overshoot < one entry).
- U6: `nbEntries == 1`, heapSize ≈ 8.0 MB (≈ 1.9 C; a single entry is not capped).
- U7: the first batch ends at `ceil(8,388,608 / e) = 84` entries (≈ 8.42 MB < C). The reader then stays in `checkBufferQuota` sleep. The plateau holds **one** batch, `P ≈ 8.42 MB`, not `2×C`.
- U8: every full batch has exactly 50 entries (≈ 5.0 MB < C).

> **A5 (cont., 2026-12-10): bands as judged.** e = the size of one entry (`getEntrySizeExcludeBulkLoad` of the first
> drained entry; all entries are equal: 4-byte row, one cell of V bytes, same key fields). A *full batch* is every
> drained batch but the last. **U1–U6:** k = ceil(C/e); every full batch has nb == k and C ≤ heapSize < C + e; every
> batch has usedBufferSize == heapSize; P == used(b1) + used(b2) (U5 and U6 obey the same rule with k = 2 and k = 1).
> **U3, U4:** |(H1 − H0) − P| ≤ 0.25 P. **U7:** batch 1 has nb == ceil(Q/e) and heapSize < C; P == used(b1); quota WARN
> lines for peer U7 > 0. **U8:** every full batch has nb == 50 and heapSize < C; P == used(b1) + used(b2).
> **B2g mapping:** *Refuted — does not cap* if any batch of U1–U6 has heapSize ≥ C + e, or the first-batch entry count is
> the same in U1–U4; *Confirmed — caps* if every band holds; *Partial* if every U1–U6 operand band holds but a control
> (U7, U8) or heap band misses; *Not confirmed* otherwise (rows missing, malformed lines, an operand band missed).

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| U1-U4 batch heap within `[C, C+e)` and scales with C; P = 2 batches | claim holds at the operand level |
| batches in U4 ≫ C + e (e.g. all 3,000 entries in one batch) | check not effective: claim wrong |
| batch size the same for all C | the key is not read or not applied: claim wrong |
| U5/U6 overshoot exactly one entry | expected overshoot; the bound is `C + e_max`, not `C` |
| `heapSize` far below C for all tests | batches end for another reason (file switch / RETRY). Check that the WAL did not roll and that K was synced before start. Not confirmed, not refuted |
| U7 plateau = one batch of ≈ 8.4 MB | quota operand works. Controls confirm the harness distinguishes operands |
| `H1−H0` ≪ P for U4 | the estimate over-counts real heap; claim weakened for the actual-resource side (go to B3) |

**B2h. Controls.**
- U7 and U8 show the same harness reacting to the other two operands. So the C-dependence in U1-U4 is attributable to the size operand.
- The quota is 8 GiB and `nb.capacity` is 25,000 (U4 needs only 670 entries per batch), so neither binds in U1-U6.
- A single WAL with no roll rules out file-switch truncation.
- H0 is taken after the WAL data are written and synced, so WAL writer buffers are in the baseline.

### B3. Cluster tier

**B3a. Environment and build.**

> **A6 (2026-12-10, before any reading).** Node `pc99`; `$WORK` = the run folder
> `/mydata/jingsong-s4-hbase/replication.source.size.capacity-addEntryToBatch-replicationBatchSizeCapacity-run1`. No build:
> the distribution `/mydata/jingsong-s4-hbase/hbase-2.6.7` (built 2026-12-07, `-Dhadoop.profile=3.0`) is copied once to
> `$WORK/hbase` and used for both clusters with separate conf dirs (`conf-src`, `conf-peer`); source data under
> `$WORK/src`, logs `$WORK/src-logs`, pids `$WORK/src-pids`; peer under `$WORK/peer`. `HBASE_OPTS` is left unset (CMS on
> JDK 8). Harness `run-cluster.sh`, judged by the frozen `check-cluster.py`.
- One Linux host, ≥ 8 GB free RAM, ≥ 10 GB free local disk under `$WORK`. JDK 8 (or 11).
- Build from the copy: `cd $WORK/hbase-src && mvn clean install -DskipTests -Dhadoop.profile=3.0 && mvn package assembly:single -DskipTests -Dhadoop.profile=3.0`.
- Extract `hbase-assembly/target/hbase-2.6.7-bin.tar.gz` twice:
  - `$WORK/src/hbase-2.6.7`: the **source** cluster, standalone (master + RS + ZK in one `HMaster` JVM);
  - `$WORK/peer/hbase-2.6.7`: the **peer** cluster, standalone. Its only job is to supply a cluster UUID and a sink.
- Source `conf/hbase-env.sh`:
  - `export HBASE_HEAPSIZE=4G`
  - `export HBASE_LOG_DIR=$WORK/src/logs HBASE_PID_DIR=$WORK/src/pids HBASE_IDENT_STRING=o107src`
- Source `conf/hbase-site.xml`:

  | Key | Value | Why |
  |---|---|---|
  | `hbase.cluster.distributed` | `false` | standalone |
  | `hbase.rootdir` | `file://$WORK/src/root` | |
  | `hbase.tmp.dir` | `$WORK/src/tmp` | |
  | `hbase.zookeeper.property.dataDir` | `$WORK/src/zk` | |
  | `hbase.zookeeper.property.clientPort` | `2181` | |
  | `hbase.unsafe.stream.capability.enforce` | `false` | local FS |
  | `hbase.wal.provider` | `filesystem` | one FSHLog, one WAL group |
  | `hbase.regionserver.hlog.blocksize` | `4294967296` | roll only at 2 GB, so all test data sit in one WAL and batches are not cut by file switches |
  | `hbase.regionserver.logroll.period` | `86400000` | no time-based roll |
  | `hbase.hregion.memstore.mslab.enabled` | `false` | no MSLAB chunk pool to confound heap readings |
  | `replication.total.buffer.quota` | `4294967296` | the RS-wide quota does not bind (except R5) |
  | `replication.source.size.capacity` | per run (B3b) | |
  | `replication.source.nb.batches` | per run (B3b) | |

- Peer `conf/hbase-env.sh`: `HBASE_HEAPSIZE=1G`, `HBASE_LOG_DIR=$WORK/peer/logs`, `HBASE_PID_DIR=$WORK/peer/pids`, `HBASE_IDENT_STRING=o107peer`.
- Peer `conf/hbase-site.xml`:
  - `hbase.cluster.distributed=false`
  - `hbase.rootdir=file://$WORK/peer/root`, `hbase.tmp.dir=$WORK/peer/tmp`, `hbase.zookeeper.property.dataDir=$WORK/peer/zk`
  - `hbase.zookeeper.property.clientPort=2182`
  - `hbase.master.port=16100`, `hbase.master.info.port=16110`, `hbase.regionserver.port=16120`, `hbase.regionserver.info.port=16130`
  - `hbase.unsafe.stream.capability.enforce=false`
- Before starting, check that ports 2181, 2182, 16000, 16010, 16020, 16030, 16100-16130 are free (`ss -ltn`). If not, shift all ports consistently. Standalone mode aborts if its ZK port is taken (`HMasterCommandLine.java:223-229`).

**B3b. Knobs.**
`replication.source.size.capacity` (C) in the source `hbase-site.xml`. Each run uses a **fresh** source cluster: stop, `rm -rf $WORK/src/{root,zk,tmp}`, edit, start. The peer is reused (only its table is truncated).

| Run | C | nb.batches | quota | why |
|---|---|---|---|---|
| R1 | 16,777,216 | 1 | 4 GiB | small |
| R2 | 67,108,864 (default) | 1 | 4 GiB | default |
| R3 | 134,217,728 | 1 | 4 GiB | 2× default |
| R4 | 67,108,864 | 3 | 4 GiB | tests the `(nb.batches+2)` multiplier |
| R5 (control) | 134,217,728 | 1 | default 268,435,456 (remove the key) | the RS-wide quota binds before the 3rd batch |

`replication.source.nb.capacity` stays at the default 25,000. The largest run needs about 128 MB / 2 MB ≈ 64 entries per batch, or ≈ 13k even if each row were its own entry at 10 KB. So the count cap never binds. Do not raise it: the batch list is preallocated with that capacity (A3).

Alternative online route (optional, same effect): `update_peer_config '1', CONFIG => {'replication.source.size.capacity' => '<C>'}` refreshes the source without a restart (A1).

> **A11 (2026-12-10).** The online route is not used. The source's `log4j2.properties` adds DEBUG for
> `org.apache.hadoop.hbase.replication.regionserver.ReplicationSourceWALReader` only: one `Read N WAL entries eligible
> for replication` line per batch (recorded only; direct evidence of where batches end). The shipper's DEBUG (which
> prints whole batches) stays off.

**B3c. Workload.**
- Table `TestTable`, family `info`, `REPLICATION_SCOPE => 1`, created on both clusters.
- With the peer **disabled**, load through the client path:
  `hbase pe --nomapred --rows=100000 --valueSize=10240 sequentialWrite 1`
  - This writes about 1.03 GB of values; with keys, about 1.1 GB of WAL.
  - PE writes through a `BufferedMutator` (2 MB buffer), so WAL entries are about 2 MB (one `WALEdit` per multi request per region). `e_max ≈ 2.5 MB`.
- Roll the WAL so all data sit in a closed file.
- Set a tiny peer bandwidth so the shipper ships batch 1 and then sleeps in `tryThrottle` holding batch 2:
  - `set_peer_bandwidth '1', 1024` = 102.4 B per 100 ms cycle.
  - The sleep is `ceil(C/102.4) × 100 ms`: about 4.5 h for C = 16 MiB, longer for larger C (`ReplicationThrottler.java`, `getNextSleepInterval`).
- Then enable the peer. The reader fills the queue and one more batch and blocks.
- Data needed for the largest run: 3 × 128 MB ≈ 400 MB of heap-equivalent. 1.1 GB is enough for every run, so the reader is blocked by the cap and never by end-of-data.
- Duration per run: about 10 min (load 3-5 min, plateau reached within 1 min of enabling).

> **A7 (2026-12-10, before any reading).** PerformanceEvaluation writes family `info0`, not `info`. The source table is
> created by PE itself (`hbase pe --nomapred --rows=1 --table=TestTable --splitPolicy=org.apache.hadoop.hbase.regionserver.DisabledRegionSplitPolicy sequentialWrite 1`,
> one region that never splits), then `alter 'TestTable', {NAME => 'info0', REPLICATION_SCOPE => '1'}`; the peer table
> is `create 'TestTable', {NAME => 'info0'}`.
>
> **A8 (2026-12-10, before any reading).** The load is `hbase pe --nomapred --autoFlush=true --valueSize=10240
> --rows=25000 --table=TestTable --splitPolicy=…DisabledRegionSplitPolicy sequentialWrite 4` (4 clients × 25,000 =
> 100,000 rows, ≈ 1.06 GB of WAL). With autoFlush every Put is its own RPC and so its own WAL entry: e = one row
> (26-byte key, family `info0`, 10,240-byte value) ≈ 10.4–10.7 KB, bounded here by **EMAX = 12,000 B**. The filed
> BufferedMutator load gave entries of one client flush (2 MiB buffer, up to the 4 MiB per-request limit), whose size is
> not fixed by source and could miss the filed MB bands for reasons unrelated to the cap. Batches then hold
> k ≈ C/10.6 KB entries (≈ 12,700 at C = 128 MiB), below `replication.source.nb.capacity` 25,000.
>
> **A12 (2026-12-10).** Order of steps 7–8: `set_peer_bandwidth '1', 1024` and `enable_peer '1'` are sent together
> after the baseline. The throttle cannot delay batch 1 (the throttler's cycle started at source start, so
> `getNextSleepInterval` returns 0 for the first push) and then sleeps ⌈C/102.4⌉ × 100 ms before batch 2.

**B3d. Observables and instruments.**
- **Operand side (accounting).** JMX gauge `source.walReaderEditsBufferUsage` (= RS `totalBufferUsed`, `ReplicationSourceManager.java:1010-1016`; name from `MetricsReplicationGlobalSourceSource.java:25`). Read it in bean `Hadoop:service=HBase,name=RegionServer,sub=Replication`:
  `curl -s 'http://localhost:16010/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=Replication'`.
  The standalone JVM serves every MBean on the master info port. Also read `source.shippedBatches` from the same bean (must stay at 1 during the plateau). Sample every 5 s.
- **Actual resource.** Live heap of the source JVM (`PID=$(cat $WORK/src/pids/hbase-o107src-master.pid)`):
  `jcmd $PID GC.class_histogram > hist.txt`. This forces a full GC (live objects only). Record:
  - the `Total` bytes line;
  - the `org.apache.hadoop.hbase.KeyValue` row (instances, bytes);
  - the `[B` row.

  Also `jstat -gc $PID` (OU/EU after GC) as a cross-check.

> **A9 (2026-12-10, before any reading).** Heap is read with measure-lib `jvm.py live-heap <HMaster pid> --classes
> KeyValue,[B,WAL$Entry,WALKeyImpl,WALEntryBatch` (GC.run + finalization + `GC.class_histogram` Total: exact live
> bytes). The baseline is read twice 30 s apart (H0a, H0); **H0 is the second**. ΔH = Total(H1) − Total(H0). H1b
> (2 min after H1), the `KeyValue` instance delta and `jstat` are recorded only. The local JMX agent is started (one
> `jvm.py direct`) right after the source starts, before any baseline.
> **Retained copies on the measured path (audit).** Per held batch: per entry the decoded `KeyValue` + `byte[]`
> (counted), `WALEdit` list (counted), `WALKeyImpl` with its region-name `byte[]`, scope map and cluster-id list,
> `WAL.Entry`, `Pair` and boxed size (not counted: ≈ 0.3–0.6 KB per 10.6 KB entry, ≤ 6 %); the batch's preallocated
> `ArrayList(25,000)` (≈ 100 KB); for the shipper's batch also the copied entry list (`getWalEntries()`, references only,
> ≈ 50 KB). The endpoint's serialized copy of batch 1 is gone after it shipped (Netty buffers, direct memory). Expected
> ΔH/P ≈ 1.0–1.08; the ±25 % band is the allowance for these and for master/RS background objects in the one JVM.
- **Effective value.** grep the source log for `replicationBatchSizeCapacity=` (`ReplicationSourceWALReader.java:112-115`). It must show this run's C and `replicationBatchQueueCapacity`.
- **R5 indicator.** WARN `can't read more edits from WAL as buffer usage` (`ReplicationSourceManager.java:1028-1029`).
- Not observable directly: per-batch heapSize (no per-batch metric; DEBUG logging would print whole batches). B2 covers that.

> **A10 (2026-12-10, before any reading).** `/jmx` on the master info port 16010 is polled every 5 s from the
> baseline on (`used.tsv`: epoch, `source.walReaderEditsBufferUsage`, `source.shippedBatches`; NA for an unreadable
> sample). **Plateau** = the last value > 0 that has been unchanged for ≥ 60 s with `shippedBatches` == 1; P = that
> value. No plateau within 600 s after `enable_peer` → the run is invalid. The metric is the exact `totalBufferUsed`
> (cached ≤ 10 s; the 60 s rule covers the cache).

**B3e. Procedure.**
1. Start the peer: `HBASE_CONF_DIR=$WORK/peer/hbase-2.6.7/conf $WORK/peer/hbase-2.6.7/bin/start-hbase.sh`. Wait for `localhost:16110`. In the peer shell: `create 'TestTable', {NAME => 'info', REPLICATION_SCOPE => 1}`.
2. Per run (R1…R5):
   1. Set up the source as in B3a/B3b.
   2. Start the source (`$WORK/src/hbase-2.6.7/bin/start-hbase.sh` with `HBASE_CONF_DIR` pointing at its conf). Check the log for ZK on 2181.
   3. Source shell:
      ```
      create 'TestTable', {NAME => 'info', REPLICATION_SCOPE => 1}
      add_peer '1', CLUSTER_KEY => "localhost:2182:/hbase", STATE => "DISABLED"
      ```
   4. Run the load: `$WORK/src/hbase-2.6.7/bin/hbase pe --nomapred --rows=100000 --valueSize=10240 sequentialWrite 1`.
   5. Source shell: `flush 'TestTable'`. Wait until the bean `Hadoop:service=HBase,name=RegionServer,sub=Server` shows `compactionQueueLength` = 0 and `memStoreSize` ≈ 0.
   6. Roll the WAL: `SN=$(ls $WORK/src/root/WALs | head -1)`, then `wal_roll "$SN"` (SN is a server name like `host,16020,<startcode>`).
   7. **Baseline:** `jcmd $PID GC.class_histogram > R<n>-H0.txt`. Read the JMX gauge; expect 0.
   8. Source shell: `set_peer_bandwidth '1', 1024` then `enable_peer '1'`.
   9. Poll JMX every 5 s. The plateau is reached when `source.walReaderEditsBufferUsage` is unchanged for 60 s and `source.shippedBatches` == 1. Record the value as P.
   10. **Plateau heap:** `flush 'TestTable'` (no-op safeguard), then `jcmd $PID GC.class_histogram > R<n>-H1.txt`. Take a second histogram 2 min later (stability).
   11. Stop: `bin/stop-hbase.sh` for the source. If the shipper sleep delays shutdown beyond 2 min, `kill $PID`. Then `jps` must not show the source `HMaster`. Truncate the peer table (`truncate 'TestTable'` in the peer shell).
3. After all runs, stop the peer and check `jps`.

**B3f. Predictions.** `e_max ≈ 2.5 MB`; ΔH = `Total(H1) − Total(H0)`.

| Run | P = `walReaderEditsBufferUsage` plateau | ΔH | KeyValue instances Δ |
|---|---|---|---|
| R1 | 3 batches, [50.3, 58] MB | ≈ P ± 25% | ≈ P / 10.4 KB ≈ 5k |
| R2 | [201, 209] MB | ≈ P ± 25% | ≈ 19.5k |
| R3 | [403, 410] MB | ≈ P ± 25% | ≈ 39k |
| R4 | 5 batches, [335, 348] MB | ≈ P ± 25% | — |
| R5 | 2 batches, [268, 276] MB, **not** ≈ 403 MB; WARN present | ≈ P ± 25% | — |

- ΔH/C is about 3 for R1-R3. R3/R1 ≈ 8 for both P and ΔH.
- R5 detail: batch 2 is held by the shipper and batch 3 ends at quota ≥ 256 MiB, after which `checkBufferQuota` stops the reader.

> **A8/A12 (cont., 2026-12-10, before any reading): bands in bytes.** The MB bands above are replaced by exact bands
> (EMAX = 12,000 B, one entry): **R1** P ∈ [3C, 3(C+EMAX)] = [50,331,648, 50,367,648]; **R2** [201,326,592,
> 201,362,592]; **R3** [402,653,184, 402,689,184]; **R4** (5 batches) [335,544,320, 335,604,320]; **R5** P ∈ [quota,
> quota + EMAX] = [268,435,456, 268,447,456] and the quota WARN present. R5 derivation: whichever order the shipper's
> release of batch 1 and the reader's batches 2–3 take, the reader stops (WARN, or blocked in `put` after the WARN) at
> the first batch end with `totalBufferUsed` ≥ quota (`acquireBufferQuota` `>=`, `checkBufferQuota` `>`), so the held
> total is in [quota, quota + e). **Every arm:** ΔH ∈ [0.75 P, 1.25 P]. Recorded only: P/C, ΔH/C, R3/R1, H1b, KeyValue
> delta, per-batch entry counts.
> **B3g mapping (frozen with `check-cluster.py`):** an arm without the effective-value line or without a plateau →
> *Not confirmed* (invalid arm); P equal within 20 % across R1–R3 → *Refuted — does not cap*; every band holds →
> *Confirmed — caps*; P in [(nb+1)C, (nb+1)(C+EMAX)] for R1–R4 → *Confirmed — caps (amended multiplier)*; ΔH > 2P in
> some arm → *Partial (claim weakened)*; every P band holds but another band misses → *Partial*; otherwise *Not confirmed*.

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| P and ΔH ≈ (nb.batches+2) × C across R1-R4, scaling with C | claim confirmed: the key governs the heap pinned per WAL group |
| P ≈ (nb.batches+1) × C | the shipper does not hold its batch while throttled. The multiplier differs, but the cap still governs: confirmed with amended multiplier |
| P and ΔH the same in R1, R2 and R3 | usage does not follow the key: claim wrong |
| ΔH ≫ P, e.g. > 2 × P | heap used beyond the estimate (uncounted copies). Cap does not govern real usage tightly: claim weakened |
| P ≈ 0 or `shippedBatches` keeps rising | stall failed (throttle not applied). Run invalid; redo with a lower bandwidth or a frozen peer (B4) |
| P far below 3C in R3 but WARN present | quota bound (raise `replication.total.buffer.quota`): not a refutation |
| R5 plateau ≈ 2 × C with WARN | positive control: the measurement responds to a known cap |

**B3h. Controls.**
- R5 shows the instruments move when a different known cap binds.
- R4 checks the queue multiplier independently of C.
- Measurement conditions:
  - H0 and H1 are taken in the same JVM, after a flush, with MSLAB off and no reads (block cache not populated), so memstore and cache stay out of ΔH;
  - nothing is written between H0 and H1;
  - one WAL group (`filesystem` provider) and one peer.
- The log line confirms each run used the intended C.
- The large WAL roll size rules out batches cut by file switches.

**B4. Risks and cleanup.**
- **Disk.**
  - B2: about 3 GB under `$WORK/hbase-src/hbase-server/target/test-data`. Delete it after the run.
  - B3: about 2.5 GB per source run (WAL + oldWALs + HFiles), wiped between runs; peer < 0.5 GB.
  - Build: about 5 GB in `~/.m2` and the copy.
  - All of it on local `$WORK`, never on shared storage or in the shared source tree.
- **Memory.** Source JVM 4 GB + peer 1 GB + shell/PE clients (about 1 GB each). Do not run B2 and B3 at the same time.
- **Ports.** As in B3a. If any port is taken, shift the whole set.
- **Fallback if local-FS WAL reading misbehaves.** For example, the reader logs checksum/EOF errors on the closed WAL. Run the source in pseudo-distributed mode on a single-node HDFS (Hadoop 3.4, `dfs.replication=1`, NameNode/DataNode dirs under `$WORK/hdfs`, `hbase.rootdir=hdfs://localhost:8020/hbase`). Stop HDFS afterwards.
- **Fallback stall if the throttle does not hold the shipper.** `kill -STOP` the peer JVM after `enable_peer` and once batch 1 has shipped. `replicate()` then retries while holding the batch. `kill -CONT` it before stopping.
- **Cleanup.**
  - `stop-hbase.sh` for each cluster (with the right `HBASE_CONF_DIR`/`HBASE_PID_DIR`).
  - `jps` must list no `HMaster`, `HRegionServer`, `PerformanceEvaluation` or surefire JVM from this run. `kill` any leftover by PID.
  - `rm -rf $WORK/src $WORK/peer` and the test-data directory when done.

> **A13 (2026-12-10, before any run-1 reading): pre-freeze instrument checks and analysis scripts at freeze.**
> Instrument checks (not run 1; inputs kept in `harness/known-answer/`): unit `CAPPROBE_MODE=instcheck` (W0, IC1:
> C = 2 MiB, K = 120; IC7: quota 1 MiB) — all 14 bands of `check-unit.py` passed; cluster `run-cluster.sh instcheck`
> (IC1: C = 4 MiB, 4 × 2,500 rows; IC5: C = 4 MiB, quota 8 MiB) — all 5 bands passed (P = 3 batches of 401 entries;
> quota WARN present at IC5). The first cluster instcheck attempt read the JMX counter as NA (the servlet writes
> `"name": value` without a space before the colon); the regex in `run-cluster.sh` was fixed and the instcheck re-run.
> The instchecks read ΔH/P = 1.09 (unit, 100 KB entries) and 1.12–1.15 (cluster, 10.5 KB entries at C = 4 MiB), above
> the audit's estimate of the uncounted objects (≈ 1 KB per cluster entry, not ≤ 0.6 KB); the frozen ±25 % bands are
> the filed ones and are not changed.
>
> | Script | sha256 | Known-answer inputs → verdict (expected = actual) |
> |---|---|---|
> | `check-unit.py` | `40bf1e1a4637367dbb698c4301e63219cdf31886f72a73cd97312d2edee8fd34` | pass → Confirmed; refuted (U4 one batch of 3,000) → Refuted; heapNA → Partial; malformed line → Not confirmed; missing U7 → Partial; missing U1 → Not confirmed; real instcheck → 14/14 pass |
> | `check-cluster.py` | `8acee4b59e8c1883acf5cb530e37e2556f3c479f237bf4ec0ee82ad1668d50ce` | pass → Confirmed; flat P → Refuted; (nb+1) multiplier → Confirmed (amended multiplier); ΔH > 2P → Partial (weakened); heap NA in R2 → Partial; no plateau in R3 → Not confirmed; no WARN in R5 → Partial; real instcheck → 5/5 pass |
> | `run-unit.sh` | `b05cc794d225329d6dd4ad9fa0be8deea29a5e63ec7e3d954fb72ffd0b6ce444` | (runner; extracts the lines both checks read) |
> | `run-cluster.sh` | `19a6deb2eeda941f828527bbba1898cc21a51409a3678d755c997f3e1bc39f94` | (runner; plateau rule A10) |
> | `TestReplicationSourceBatchSizeCapacity.java` | `60eff50c2c88ae53c12ae01e04d11c429ef436ad67aa059a23304b92020309fa` | (test class) |
> | measure-lib `jvm.py` | `7905186297cf042449a9bee60a49bd4584b0bd46621e74e31b4aa9916d2ab287` | (library, not edited) |

> **D1 (2026-12-10, runbook defect after the freeze, before any run-1 reading; predictions, bands and analysis scripts
> unchanged).** Run 1's first start (03:41 EST) found no unit source copy: the cluster instcheck's per-arm cleanup
> (`rm -rf $WORK/src`, the source cluster's data dir) had deleted the case copy that A1 placed at `$WORK/src`. The unit
> step stopped at Maven ("Could not find the selected project"), no test ran and no reading exists; the chained cluster
> step was stopped during peer start-up (no source cluster started). Fix: the case copy is `$WORK/srccopy`
> (`copy-source.sh pc99:$WORK/srccopy`; `run-unit.sh` paths changed, new sha256 in results §3); both tiers restart from
> their beginning.

## C. Sources read

hbase-server/src/main/java/org/apache/hadoop/hbase/replication/regionserver/ReplicationSourceWALReader.java
hbase-server/src/main/java/org/apache/hadoop/hbase/replication/regionserver/WALEntryBatch.java
hbase-server/src/main/java/org/apache/hadoop/hbase/replication/regionserver/SerialReplicationSourceWALReader.java
hbase-server/src/main/java/org/apache/hadoop/hbase/replication/regionserver/ReplicationSourceManager.java
hbase-server/src/main/java/org/apache/hadoop/hbase/replication/regionserver/ReplicationSourceShipper.java
hbase-server/src/main/java/org/apache/hadoop/hbase/replication/regionserver/ReplicationSource.java
hbase-server/src/main/java/org/apache/hadoop/hbase/replication/regionserver/RecoveredReplicationSource.java
hbase-server/src/main/java/org/apache/hadoop/hbase/replication/regionserver/ReplicationThrottler.java
hbase-server/src/main/java/org/apache/hadoop/hbase/replication/regionserver/HBaseInterClusterReplicationEndpoint.java
hbase-server/src/main/java/org/apache/hadoop/hbase/replication/regionserver/PeerProcedureHandlerImpl.java
hbase-server/src/main/java/org/apache/hadoop/hbase/replication/regionserver/Replication.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/wal/AbstractFSWAL.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/wal/WALUtil.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/wal/WALCellCodec.java
hbase-server/src/main/java/org/apache/hadoop/hbase/wal/WALEdit.java
hbase-server/src/main/java/org/apache/hadoop/hbase/wal/WALKeyImpl.java
hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/RpcServer.java
hbase-server/src/main/java/org/apache/hadoop/hbase/master/HMasterCommandLine.java
hbase-server/src/main/java/org/apache/hadoop/hbase/LocalHBaseCluster.java
hbase-common/src/main/java/org/apache/hadoop/hbase/HConstants.java
hbase-common/src/main/java/org/apache/hadoop/hbase/KeyValue.java
hbase-common/src/main/java/org/apache/hadoop/hbase/KeyValueUtil.java
hbase-common/src/main/java/org/apache/hadoop/hbase/codec/KeyValueCodecWithTags.java
hbase-common/src/main/resources/hbase-default.xml
hbase-hadoop-compat/src/main/java/org/apache/hadoop/hbase/replication/regionserver/MetricsReplicationGlobalSourceSource.java
hbase-hadoop-compat/src/main/java/org/apache/hadoop/hbase/replication/regionserver/MetricsReplicationSource.java
hbase-hadoop2-compat/src/main/java/org/apache/hadoop/hbase/replication/regionserver/MetricsReplicationGlobalSourceSourceImpl.java
hbase-server/src/test/java/org/apache/hadoop/hbase/replication/regionserver/TestBasicWALEntryStream.java
hbase-server/src/test/java/org/apache/hadoop/hbase/replication/regionserver/TestBasicWALEntryStreamFSHLog.java
hbase-server/src/test/java/org/apache/hadoop/hbase/replication/regionserver/WALEntryStreamTestBase.java
hbase-server/src/test/java/org/apache/hadoop/hbase/replication/regionserver/TestGlobalReplicationThrottler.java
hbase-mapreduce/src/test/java/org/apache/hadoop/hbase/PerformanceEvaluation.java
hbase-shell/src/main/ruby/shell/commands/add_peer.rb
hbase-shell/src/main/ruby/shell/commands/update_peer_config.rb
hbase-shell/src/main/ruby/shell/commands/set_peer_bandwidth.rb
hbase-shell/src/main/ruby/shell/commands/enable_table_replication.rb
conf/hbase-env.sh
conf/hbase-site.xml
pom.xml
https://hbase.apache.org/book.html (partially read; no relevant text found in the part read)

## D. Stage-4 feedback

**2026-12-10, stage 4 run 1 (autonomous AI, node `pc99`):** results
[`experiments/capacity-enforcement-exp/hbase/stage4-runtime-verification/jingsong/results/replication.source.size.capacity-addEntryToBatch-replicationBatchSizeCapacity--autonomous.md`](../../../stage4-runtime-verification/jingsong/results/replication.source.size.capacity-addEntryToBatch-replicationBatchSizeCapacity--autonomous.md).
Audit amendments A1–A13 before the freeze (frozen sha256 `d1207d8237f8303a4e62302386e9f07378146c7a096b4fe4f42c6eeb738aa893`),
runbook defect D1 after the freeze (path only, before any reading).
- **Unit: Confirmed — caps.** Every full batch ended at nb = ceil(C/e) with C ≤ heapSize < C + e at C = 1, 4, 16, 64 MiB
  (1.0511, 1.0033, 1.0033, 1.0003 C); P = 2 batches; live heap Δ = 1.013 P (U3) and 1.006 P (U4); U5/U6 overshoot by
  < one entry (a single 8 MB entry makes a 1.91 C batch); controls U7 (quota) and U8 (count) bound as predicted.
- **Cluster: Confirmed — caps.** With the shipper stalled by the throttle the RegionServer held P = 3.0018, 3.0004,
  3.0002 C at C = 16, 64, 128 MiB (nb.batches 1) and 5.0007 C at nb.batches 3; live heap Δ = 1.049–1.066 P; R5 (default
  256 MiB quota, C = 128 MiB) held quota + 6,978 B with the WARN.
- **Effect:** caps. **Outcome class: true positive** (strict = lenient).
- Feedback for the file: the held multiplier is (nb.batches + 2) as A3 says (the source comment's "+ 1" is wrong); real
  heap ≈ 1.05 × the accounted size for 10 KB entries. The filed B3 MB bands were replaced by byte bands (A8) because the
  R3 band [403, 410] MB excluded 3C = 402.65 MB and BufferedMutator entry sizes are not fixed by source.

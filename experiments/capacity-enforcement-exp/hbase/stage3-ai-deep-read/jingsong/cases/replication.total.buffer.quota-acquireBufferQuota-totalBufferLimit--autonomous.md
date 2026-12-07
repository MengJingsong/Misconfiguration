# replication.total.buffer.quota — verification solution  <!-- file: cases/replication.total.buffer.quota-acquireBufferQuota-totalBufferLimit--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | [`ReplicationSourceManager.java:995`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/replication/regionserver/ReplicationSourceManager.java#L995) — `return newBufferUsed >= totalBufferLimit;` in `acquireBufferQuota(long size)` (a comparison returned to the caller, not a literal `if`; its result is used in the caller's batch-stop condition). Companion gate: [`ReplicationSourceManager.java:1027`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/replication/regionserver/ReplicationSourceManager.java#L1027) in `checkBufferQuota`. The file name uses the given method `acquireBufferQuota`. |
| Pinned source | `rel/2.6.7` |
| Session / date | autonomous agent, 2026-12-07 |
| Estimate | `positive` — every WAL entry a replication reader buffers is charged to one RegionServer-wide counter, and a reader stops growing its batch (line 995) and stops starting new batches (line 1027) once the counter reaches `replication.total.buffer.quota`; the counter is only released after the batch is shipped. Held edits therefore stay within quota + (number of concurrently reading WAL readers × one WAL entry). |
| Ground | — |

## A. Constraint trace

**A1. The constraint.**
- Name: `replication.total.buffer.quota`. Kind: configuration key.
- Declared: [`HConstants.java:1028`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-common/src/main/java/org/apache/hadoop/hbase/HConstants.java#L1028)
  (`REPLICATION_SOURCE_TOTAL_BUFFER_KEY = "replication.total.buffer.quota"`), Javadoc at
  `HConstants.java:1023-1027` ("Max total size of buffered entries in all replication peers. It will prevent
  server getting OOM if there are many peers"). Default constant `REPLICATION_SOURCE_TOTAL_BUFFER_DFAULT = 256 * 1024 * 1024`
  at `HConstants.java:1030`.
- `hbase-default.xml`: **no entry** (grep finds none), so the Java default 268435456 bytes (256 MiB) wins; there is nothing to conflict.
- Unit: bytes (read with `conf.getLong`, so values above 2 GiB are accepted).
- Read once, in the `ReplicationSourceManager` constructor, into `private final long totalBufferLimit`
  (`ReplicationSourceManager.java:167`, `:224-225`). The manager is built once per RegionServer by
  `Replication.initialize` (`Replication.java:131`).
- How set: `hbase-site.xml` of the RegionServer (in standalone mode, the single HMaster+RS JVM). Not
  reloadable online: the field is `final`, and `Replication.onConfigurationChange` (`Replication.java:273-275`)
  only stores the new `Configuration` without rebuilding the manager, so `update_config` has no effect;
  a RegionServer restart is needed.
- Process that reads it: each RegionServer (replication source side). Related keys that shape the
  same buffer (not the constraint, but they matter to the design): `replication.source.size.capacity`
  (per-batch heap cap, default 64 MiB, `ReplicationSourceWALReader.java:100-101`),
  `replication.source.nb.capacity` (per-batch entry cap, default 25000, `:102`),
  `replication.source.nb.batches` (reader→shipper queue length, default 1, `:105`, `:110`).

**A2. What it caps.** RegionServer **heap** occupied by WAL entries that replication readers have
read from WAL files and are holding in `WALEntryBatch` objects until the shipper has delivered them to
the peer — summed over all peers, all WAL groups and recovered queues of the RegionServer (one shared
`AtomicLong totalBufferUsed`, `ReplicationSourceManager.java:165`). The quantity compared is
`totalBufferUsed`, which is the sum, over buffered entries, of
`WALEntryBatch.getEntrySizeExcludeBulkLoad(entry) = edit.heapSize() + key.estimatedSerializedSizeOf()`
(`WALEntryBatch.java:179-183`, charged at `WALEntryBatch.java:161-165`). For a KeyValue the
`heapSize()` is the object overhead plus the backing array (`KeyValue.java:2235-2242`), so the
accounting is an estimate of the actual heap of the decoded entries.

**A3. Mechanism.**
1. Reader thread loop, one `ReplicationSourceWALReader` per (peer, WAL group)
   (`ReplicationSourceWALReader.java:136-208`). Before starting each batch it calls
   `checkBufferQuota()` (`:149`, `:277-284`) → `ReplicationSourceManager.checkBufferQuota`
   ([`ReplicationSourceManager.java:1027`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/replication/regionserver/ReplicationSourceManager.java#L1027)):
   if `totalBufferUsed > totalBufferLimit` it logs
   `peer=…, can't read more edits from WAL as buffer usage {}B exceeds limit {}B` (`:1028-1029`),
   returns false, and the reader sleeps `replication.source.sleepforretries` (default 1000 ms) and retries
   without reading the WAL.
2. While building a batch, each accepted entry goes through `addEntryToBatch` (`:211-228`):
   `acquireWALEntryBufferQuota(batch, entry)` (`:223`, `ReplicationSourceManager.java:965-968`) charges
   the entry size to the batch's `usedBufferSize` and to the global counter via `acquireBufferQuota`
   (`ReplicationSourceManager.java:989-996`), whose
   [`return newBufferUsed >= totalBufferLimit;` (line 995)](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/replication/regionserver/ReplicationSourceManager.java#L995)
   tells the reader the global buffer is full. `addEntryToBatch` then returns true (`:226-227`), the
   batch is closed with the entry that crossed the line **kept** in it, and the batch is put on the
   reader→shipper queue (`:183`, blocking `put` on a `LinkedBlockingQueue` of capacity
   `replication.source.nb.batches`=1).
3. Outcome when the limit is reached: true at 995 ends the current batch (no more reading into it);
   the next loop iteration hits the 1027 gate and the reader idles until usage falls back to
   `<= limit`. Nothing is dropped, no error is raised; reading is just paused.
4. Release: after a successful `replicate()` the shipper calls `source.postShipEdits(entries,
   entryBatch.getUsedBufferSize())` (`ReplicationSourceShipper.java:198`) →
   `manager.releaseBufferQuota(batchSize)` (`ReplicationSource.java:802-808`). Also released when a
   batch could not be queued (`ReplicationSourceWALReader.java:186-192`) and on source shutdown
   (`ReplicationSourceShipper.java:341-372`, which gives up after `replication.source.shipedits.timeout`
   without releasing, so accounting can stay high — an under-use, not an overshoot). While the shipper is
   retrying a failed `replicate()` (`HBaseInterClusterReplicationEndpoint.java:530-590`) the batch remains
   charged.
5. Overshoot: (a) the crossing entry is kept, and up to R readers (R = peers × WAL groups, plus
   recovered queues) can each pass the 1027 gate while usage ≤ limit and each add one entry before
   seeing 995 true, so usage < limit + R × (largest WAL entry); (b) one WAL entry can be large (a
   client multi-put to one region is one `WALEdit`), so a single entry can overshoot by its own size;
   (c) the gate at 1027 uses `>` while 995 uses `>=`, so exactly-at-limit still lets one more batch start
   (one more entry). Bulk-load HFile bytes are not charged (`getEntrySizeExcludeBulkLoad`) but those
   HFiles are not held in heap either.
6. Bypass: none found in the reader classes — `SerialReplicationSourceWALReader` reuses
   `addEntryToBatch` (`SerialReplicationSourceWALReader.java:107`) and the same `run()` loop.
   Without a binding quota, per-reader holding is already bounded by
   `replication.source.size.capacity × (nb.batches + 2)` (one batch being shipped, `nb.batches` queued,
   one built and blocked on `put`); the comment at `ReplicationSourceWALReader.java:103-104` gives
   `(nb.batches + 1)`, omitting the batch held by the shipper.

**A4. Other consumers.** Outside this constraint: the replication endpoint's RPC request buffers built
from a batch on each attempt (`HBaseInterClusterReplicationEndpoint`, split into chunks of
0.95 × `hbase.ipc.max.request.size`, `:188-189`, up to `hbase.replication.source.maxthreads` threads);
WAL reader stream buffers; memstores, block cache, RPC call queues of the same RegionServer;
the replication **sink** on the peer cluster; and **disk**: WAL files are retained (not archived and
cleaned) until replicated, which this key does not limit at all.

**A5. Evidence beyond the source.**
- `RELEASENOTES.md` in the tree: HBASE-17314 "Limit total buffered size for all replication sources" —
  "Add a conf "replication.total.buffer.quota" to limit total size of buffered entries in all
  replication peers. It will prevent server getting OOM if there are many peers. Default value is 256MB."
  (https://issues.apache.org/jira/browse/HBASE-17314)
- Test `hbase-server/src/test/java/org/apache/hadoop/hbase/replication/regionserver/TestGlobalReplicationThrottler.java:59-146`
  sets the quota to 200 bytes with 3 peers and asserts `getTotalBufferUsed() <= quota × (peers + 1)`.
- `TestBasicWALEntryStream.java:796-840` (HBASE-27778) checks that buffer usage is released for batches
  that are not queued.

## B. Verification solution

**B1. Claim under test.** On a RegionServer whose replication shippers cannot deliver, the bytes of WAL
edits held by replication readers (the `source.walReaderEditsBufferUsage` gauge, and the matching growth
of live heap) plateau at no more than `replication.total.buffer.quota` + R × (one WAL entry), and the
plateau moves with the quota; when the quota is set above the workload's demand, the plateau is the
demand instead. The claim is wrong if the plateau exceeds quota + R × entry, or does not change when the
quota is lowered below demand.

### B2. Unit tier

**B2a. Environment and build.** JDK 8, Maven ≥ 3.5. Copy the tree to local disk first:
`rsync -a ~/hbase-2.6.7/ /mydata/<run>/hbase-src/` (never build in the shared copy). Then
`cd /mydata/<run>/hbase-src && mvn -pl hbase-server -am install -DskipTests -Dhadoop.profile=3.0`.
Add a new test file `hbase-server/src/test/java/org/apache/hadoop/hbase/replication/regionserver/TestTotalBufferQuotaCap.java`
(package-private access to `acquireBufferQuota`, `entryBatchQueue` is needed). JVM: Maven's default test
argLine (`-Xmx2200m`, `pom.xml:728`); data 4 × ~20 MiB fits easily. In-JVM `MiniDFSCluster` via the
existing `WALEntryStreamTestBase`.

**B2b. Knobs.** `replication.total.buffer.quota` set on the test `Configuration` passed to
`new ReplicationSourceManager(...)`, values (JUnit 5 `@ParameterizedTest @ValueSource(longs=…)`):
2097152 (2 MiB), 8388608 (8 MiB), 33554432 (32 MiB) — all below the demand of ~82 MiB, at three
decades of distance — and 268435456 (256 MiB, the default; above demand, the non-binding control).
Fixed: `replication.source.size.capacity` = 67108864 (default), `replication.source.nb.capacity` = 25000
(default), `replication.source.sleepforretries` = 10 (already set by `WALEntryStreamTestBase.startCluster`).

**B2c. Workload.** Append N = 2000 WAL entries to the test WAL (`log.appendData(info, new
WALKeyImpl(info.getEncodedNameAsBytes(), tableName, now, mvcc, scopes), edit)`), each `WALEdit` holding one
`KeyValue` with a distinct row (`Bytes.toBytes(i)`), family `column`, qualifier `qualifier`, and a
10240-byte value; `log.sync(txid)`; then `log.rollWriter()` so that file is closed. Entry charge
E = `WALEntryBatch.getEntrySizeExcludeBulkLoad(entry)` ≈ 10.3–10.6 KiB (measured in the test from the
first queued entry). Per-reader demand D = N × E ≈ 20.5 MiB (below the 64 MiB batch cap and 25000 entry
cap, so without the quota a reader puts the whole file in one batch). Start R = 4 readers, each with its
own `ReplicationSourceLogQueue` holding the same WAL paths (taken from the base `logQueue`), all sharing
**one** `ReplicationSourceManager`; nobody consumes the batch queues (a stuck shipper). Demand R × D ≈
82 MiB, i.e. 41×, 10× and 2.6× the three binding quotas and 0.32× the default.

**B2d. Observables and instruments.**
- Primary: `manager.getTotalBufferUsed()` (`ReplicationSourceManager.java:799-801`), the operand of the
  check, polled every 50 ms; record the maximum sampled and the plateau (unchanged for 2 s, timeout 60 s).
- Cross-check: the mocked global metric `getWALReaderEditsBufferBytes()` (same value, set in
  `addTotalBufferUsed`), and the sum of `getUsedBufferSize()` over batches in each reader's
  `entryBatchQueue` (the in-progress batch blocked in `put` is not visible, so this sum is ≤ the counter).
- Secondary (rough): heap used after `System.gc()` twice (`ManagementFactory.getMemoryMXBean()`) before
  starting readers and at the plateau; the MiniDFSCluster in the same JVM adds noise, so only the ordering
  across quotas is predicted.
- Not observable directly: the exact interleaving of readers that determines the overshoot.

**B2e. Procedure.**
1. Write `TestTotalBufferQuotaCap extends WALEntryStreamTestBase`, `@Tag(ReplicationTests.TAG)
   @Tag(MediumTests.TAG)`; `@BeforeAll`: set `WALFactory.WAL_PROVIDER` to `FSHLogProvider` (as
   `TestBasicWALEntryStreamFSHLog`) and call `startCluster()`; `@BeforeEach`: `initWAL()`.
2. Test body `(long quota)`: `Configuration c = new Configuration(CONF); c.setLong("replication.total.buffer.quota", quota);`
   build `ReplicationSourceManager m = new ReplicationSourceManager(null, null, c, null, null, null, null, null, null, mockGlobalMetrics())`
   (the same constructor call as `TestBasicWALEntryStream.java:298-299`; copy its `createMockGlobalMetrics`).
3. Write the workload (B2c), sync, `rollWriter()`. Record H0 (heap after GC).
4. For i in 0..3: mock a `ReplicationSource` as `TestBasicWALEntryStream.mockReplicationSource`
   (`getSourceManager()`→m, `getSourceMetrics()`→`new MetricsSource("q"+i)`, `getWALFileLengthProvider()`→`log`,
   `getServer()`→mock, `isRecovered()`→false, `isPeerEnabled()`→true, `getPeerId()`/`getQueueId()`→`"q"+i`);
   `ReplicationSourceLogQueue q = new ReplicationSourceLogQueue(c, metrics, source)`; for each path in
   `logQueue.getQueue(fakeWalGroupId)` call `q.enqueueLog(path, fakeWalGroupId)`;
   `new ReplicationSourceWALReader(fs, c, q, 0, e -> e, source, fakeWalGroupId).start()`.
5. Poll `m.getTotalBufferUsed()` until plateau; record max, plateau, E (from
   `reader0.entryBatchQueue.peek().getWalEntries().get(0)`), H1. Log one line:
   `quota=… R=4 E=… demand=… max=… plateau=… heapDelta=…`.
6. Release check (binding quotas only): `WALEntryBatch b = reader0.poll(1000); m.releaseWALEntryBatchBufferQuota(b);`
   then poll again: usage drops by `b.getUsedBufferSize()` and refills to a new plateau, still < quota + 4E.
7. Stop: for each reader `setReaderRunning(false); interrupt(); join(5000)`.
8. Run: `mvn -pl hbase-server test -Dtest=TestTotalBufferQuotaCap -Dhadoop.profile=3.0`; read the log
   lines from `hbase-server/target/surefire-reports/*TestTotalBufferQuotaCap-output.txt`.

**B2f. Predictions.** With E ≈ 10.5 KiB, R = 4:
| quota | plateau of `totalBufferUsed` | max sampled |
|---|---|---|
| 2 MiB | in [2 MiB, 2 MiB + 4E) ≈ 2.00–2.04 MiB | < 2 MiB + 4E |
| 8 MiB | in [8 MiB, 8 MiB + 4E) | < 8 MiB + 4E |
| 32 MiB | in [32 MiB, 32 MiB + 4E) | < 32 MiB + 4E |
| 256 MiB (default) | = R × D ≈ 82 MiB (4 × 2000 × E), all 2000 entries per reader queued | ≈ 82 MiB |
Heap delta H1−H0 ordered 2 MiB < 8 MiB < 32 MiB < 256 MiB runs, the 256 MiB run's delta roughly ≥ 60 MiB.
After the release step, usage refills to the same band. Claim wrong if any binding run's plateau or max is
≥ quota + 4E, or if the three binding plateaus are not separated in proportion to the quota.

**B2g. Readings.**
| Observation | Meaning |
|---|---|
| Binding runs plateau in [quota, quota + 4E); default run ≈ 82 MiB | Claim confirmed: the check caps the buffered bytes and the workload can exceed the quota |
| A binding run's max ≥ quota + 4E (e.g. ≈ 82 MiB at 2 MiB quota) | Claim refuted: buffering not bounded by the quota |
| Binding plateau well below quota (e.g. 0, or one batch only) | Not confirmed: something else stopped reading (filter, stream error, size cap) — check log |
| Default run plateau ≪ 82 MiB | Workload did not reach demand (positive control failed); results of binding runs are not conclusive |
| Counter and queued-batch sum disagree by more than one batch per reader | Accounting leak/bug, report separately |

**B2h. Controls.** The 256 MiB run with the same workload is the positive control (usage moves to the
demand when the quota does not bind). The only thing varied is the quota. Batch size and entry caps are
far above D so they cannot be what stops reading in binding runs. Same WAL contents across readers; the
quota is shared, demonstrated by the sum across readers (not per reader) hitting the limit.

### B3. Cluster tier

**B3a. Environment and build.** One Linux host, ≥ 8 GiB RAM, ≥ 10 GiB free on local `/mydata`. JDK 8.
Build from a local copy: `cd /mydata/<run>/hbase-src && mvn clean install -DskipTests -Dhadoop.profile=3.0 &&
mvn package assembly:single -DskipTests -Dhadoop.profile=3.0`; extract
`hbase-assembly/target/hbase-2.6.7-bin.tar.gz` twice, to `/mydata/<run>/a/` (source cluster A) and
`/mydata/<run>/b/` (peer cluster B). Both run standalone (HMaster + RegionServer + ZooKeeper in one JVM, local
filesystem). Each has its own `conf/`:
- A `conf/hbase-env.sh`: `export HBASE_HEAPSIZE=4G`, `export HBASE_LOG_DIR=/mydata/<run>/a/logs`,
  `export HBASE_PID_DIR=/mydata/<run>/a/pids`, `export HBASE_IDENT_STRING=s4a`.
- A `conf/hbase-site.xml`: `hbase.cluster.distributed=false`, `hbase.rootdir=file:///mydata/<run>/a/hbase`,
  `hbase.tmp.dir=/mydata/<run>/a/tmp`, `hbase.zookeeper.property.dataDir=/mydata/<run>/a/zk`,
  `hbase.unsafe.stream.capability.enforce=false`, `hbase.wal.provider=filesystem`,
  `hbase.regionserver.hlog.blocksize=268435456` (WAL roll at 0.5 × = 128 MiB, so batches end at the
  64 MiB size cap, not at file ends), `replication.source.size.capacity=67108864`,
  `replication.total.buffer.quota=<knob>`. Default ports (ZK 2181, master 16000/16010, RS 16020/16030).
- B `conf/hbase-env.sh`: `HBASE_HEAPSIZE=1G`, logs/pids under `/mydata/<run>/b/`, `HBASE_IDENT_STRING=s4b`.
- B `conf/hbase-site.xml`: same standalone keys with `/mydata/<run>/b/...` paths, plus
  `hbase.zookeeper.property.clientPort=2182`, `hbase.master.port=17000`, `hbase.master.info.port=17010`,
  `hbase.regionserver.port=17020`, `hbase.regionserver.info.port=17030`.

**B3b. Knobs.** `replication.total.buffer.quota` in A's `hbase-site.xml`; restart A for each value (not
reloadable, A1). Values: 4294967296 (4 GiB, above demand — positive control), 268435456 (256 MiB, default;
also run once with the key absent to confirm the default), 67108864 (64 MiB).

**B3c. Workload.** Stuck shipper: table exists on A with `REPLICATION_SCOPE => 1` but **not on B**, and
`hbase.replication.drop.on.deleted.table` stays false (default, `HBaseInterClusterReplicationEndpoint.java:190`),
so every `replicate()` gets a `TableNotFoundException` from B's sink and retries forever holding its batch
(`:546-590`). P = 4 peers, all to `localhost:2182:/hbase`, created DISABLED so the data is written before
readers start. Data: `hbase pe --nomapred --table=RepTest --valueSize=10240 --rows=40000 --autoFlush=true sequentialWrite 1`
— autoFlush makes each row its own Put, so one WAL entry per row, E ≈ 10.4 KiB; 40000 × E ≈ 410 MiB of WAL in
~4 files. After enabling, each peer's reader builds 64 MiB batches: one taken by the (stuck) shipper, one
queued, one built and blocked in `put` → ≈ 3 × 64 MiB = 192 MiB per peer (somewhat less if a batch ends at a
WAL file end), demand ≈ 4 × 160–192 MiB = 640–770 MiB, above 256 MiB and 64 MiB and below 4 GiB. Each peer's
reader decodes its own copy of the entries, so the heap held scales with P. Hold the plateau ≥ 3 minutes.

**B3d. Observables and instruments.**
- Gauge `source.walReaderEditsBufferUsage` (equal to `totalBufferUsed`, `ReplicationSourceManager.java:1015`,
  `MetricsReplicationGlobalSourceSource.java:25`): `curl -s 'http://localhost:16030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=Replication' | grep walReaderEditsBufferUsage`
  (if absent on 16030, the same JVM's master info port 16010), every 5 s.
- Live heap: `jcmd $PID GC.class_histogram | tail -1` (forces a full GC; last line "Total <instances> <bytes>"),
  at baseline and at plateau; plus `jstat -gc $PID 5000` (OU column) during the run. `PID=$(cat /mydata/<run>/a/pids/hbase-s4a-master.pid)`.
- Gate firing: `grep -c "can't read more edits from WAL as buffer usage" /mydata/<run>/a/logs/*s4a*master*.log`
  (the message carries the usage and limit in bytes).
- Stuck-shipper check: `grep -c "TableNotFoundException\|Peer encountered RemoteException" ` same log.
- Not observable directly: which object graph each byte belongs to (the histogram gives `byte[]`/`KeyValue`
  totals, not ownership); hence the heap delta is compared against a baseline taken with the same data
  and peers disabled.

**B3e. Procedure.** For each knob value:
1. `export HBASE_CONF_DIR=/mydata/<run>/b/conf; /mydata/<run>/b/bin/start-hbase.sh`; wait for
   `echo status | /mydata/<run>/b/bin/hbase shell -n` to report 1 server. (B stays up for all runs.)
2. Set the knob in A's `hbase-site.xml`; wipe A's data: `rm -rf /mydata/<run>/a/{hbase,tmp,zk,logs}`;
   `export HBASE_CONF_DIR=/mydata/<run>/a/conf; /mydata/<run>/a/bin/start-hbase.sh`; wait for status.
3. In A's shell: `create 'RepTest', {NAME => 'info0', REPLICATION_SCOPE => 1}`; then
   `add_peer 'p1', CLUSTER_KEY => "localhost:2182:/hbase", STATE => "DISABLED"` and the same for `p2`, `p3`, `p4`.
   Do not use `enable_table_replication` (it would create the table on B). Confirm `list_peers` shows 4 DISABLED.
4. Run the PE command (B3c) against A (`HBASE_CONF_DIR` pointing at A). Then `describe 'RepTest'` must still
   show `REPLICATION_SCOPE => '1'` (PE must not have recreated the table); `flush 'RepTest'`.
5. Baseline: wait 30 s, `jcmd $PID GC.class_histogram | tail -1` → H0; gauge must read 0.
6. `enable_peer 'p1'` … `'p4'`. Sample the gauge every 5 s for 5 minutes; plateau = value unchanged (± one
   entry per peer) for 2 minutes. Check the log for TableNotFoundException retries (stuck shipper) and for the
   gate message.
7. `flush 'RepTest'`, then `jcmd $PID GC.class_histogram | tail -1` → H1; ΔH = H1 − H0.
8. `/mydata/<run>/a/bin/stop-hbase.sh` (with A's `HBASE_CONF_DIR`), check `jps` shows no s4a HMaster.
At the end: stop B the same way, `jps` must show no HMaster from either install.

**B3f. Predictions.** E ≈ 10.4 KiB, P = R = 4:
| quota | gauge plateau | ΔH (live heap) | gate log message |
|---|---|---|---|
| 4 GiB | ≈ 640–770 MiB (demand, set by the 64 MiB batch cap × 3 × 4) | ≈ 0.8–1.3 × gauge | absent |
| 256 MiB (and key unset) | in [256 MiB, 256 MiB + 4E) | ≈ 0.8–1.3 × 256 MiB, and < ΔH of the 4 GiB run by ≥ 300 MiB | present, repeating |
| 64 MiB | in [64 MiB, 64 MiB + 4E) | ≈ 0.8–1.3 × 64 MiB, and < ΔH of the 256 MiB run | present |
Claim wrong if the gauge exceeds quota + 4E in a binding run, or if ΔH of the 64 MiB and 256 MiB runs are
within noise of the 4 GiB run.

**B3g. Readings.**
| Observation | Meaning |
|---|---|
| Binding runs' gauge in [quota, quota + 4E), ΔH tracks the gauge, 4 GiB run ≈ 640–770 MiB | Claim confirmed |
| Gauge in a binding run ≥ quota + 4E, or ≈ the 4 GiB plateau | Claim refuted (quota does not cap) |
| Gauge capped but ΔH ≈ the 4 GiB run's ΔH | Accounting capped but heap not: the charge misses the real holder — refutes "caps memory" |
| 4 GiB run plateau ≪ 640 MiB, or gauge 0 | Positive control failed (shipper not stuck, peers not enabled, scope lost, readers not started): not conclusive |
| No TableNotFoundException retries in the log | Sink was delivering; release path active; rerun with table absent on B |

**B3h. Controls.** The 4 GiB run is the positive control (same workload drives held edits far above the
binding quotas). Data, peer count and batch size are the same in every run; only the quota changes.
The baseline H0 is taken with the same data written and peers disabled, and memstores flushed before both
heap readings, so ΔH excludes memstore. `describe` confirms the replication scope; the log confirms
the shipper is stuck (so nothing is released) and whether the gate fired.

**B4. Risks and cleanup.** Disk: per A run ≈ 410 MiB WAL (retained because unreplicated) + ≈ 410 MiB HFiles under
`/mydata/<run>/a`; wipe between runs. Unit tier writes ~4 × 20 MiB to MiniDFS under
`hbase-server/target/test-data` in the local copy. Memory: A 4 GiB heap + B 1 GiB. Ports: A 2181/16000/16010/16020/16030,
B 2182/17000/17010/17020/17030 — check `ss -ltn` they are free before starting. Nothing on shared storage. Cleanup:
`stop-hbase.sh` for A and B with the matching `HBASE_CONF_DIR`; `jps` must list no `HMaster`; if one remains,
`kill $(cat /mydata/<run>/{a,b}/pids/*.pid)`; `rm -rf /mydata/<run>` when done. Unit tier: Maven surefire exits with
the JVM; `jps` must show no leftover `surefirebooter`.

## C. Sources read

hbase-server/src/main/java/org/apache/hadoop/hbase/replication/regionserver/ReplicationSourceManager.java
hbase-common/src/main/java/org/apache/hadoop/hbase/HConstants.java
hbase-common/src/main/resources/hbase-default.xml (grep only)
hbase-server/src/main/java/org/apache/hadoop/hbase/replication/regionserver/ReplicationSourceWALReader.java
hbase-server/src/main/java/org/apache/hadoop/hbase/replication/regionserver/WALEntryBatch.java
hbase-server/src/main/java/org/apache/hadoop/hbase/replication/regionserver/ReplicationSourceShipper.java
hbase-server/src/main/java/org/apache/hadoop/hbase/replication/regionserver/ReplicationSource.java
hbase-server/src/main/java/org/apache/hadoop/hbase/replication/regionserver/HBaseInterClusterReplicationEndpoint.java
hbase-server/src/main/java/org/apache/hadoop/hbase/replication/regionserver/SerialReplicationSourceWALReader.java (grep)
hbase-server/src/main/java/org/apache/hadoop/hbase/replication/regionserver/Replication.java
hbase-server/src/main/java/org/apache/hadoop/hbase/replication/regionserver/ReplicationSourceLogQueue.java (grep)
hbase-server/src/main/java/org/apache/hadoop/hbase/wal/WALEdit.java
hbase-server/src/main/java/org/apache/hadoop/hbase/wal/WALFactory.java (grep)
hbase-server/src/main/java/org/apache/hadoop/hbase/wal/WAL.java (grep)
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/wal/AbstractFSWAL.java (grep)
hbase-server/src/main/java/org/apache/hadoop/hbase/master/HMasterCommandLine.java
hbase-server/src/main/java/org/apache/hadoop/hbase/LocalHBaseCluster.java
hbase-common/src/main/java/org/apache/hadoop/hbase/KeyValue.java
hbase-hadoop-compat/src/main/java/org/apache/hadoop/hbase/replication/regionserver/MetricsReplicationGlobalSourceSource.java
hbase-hadoop-compat/src/main/java/org/apache/hadoop/hbase/replication/regionserver/MetricsReplicationSource.java
hbase-hadoop2-compat/src/main/java/org/apache/hadoop/hbase/replication/regionserver/MetricsReplicationGlobalSourceSourceImpl.java
hbase-server/src/test/java/org/apache/hadoop/hbase/replication/regionserver/TestGlobalReplicationThrottler.java
hbase-server/src/test/java/org/apache/hadoop/hbase/replication/regionserver/TestBasicWALEntryStream.java
hbase-server/src/test/java/org/apache/hadoop/hbase/replication/regionserver/TestBasicWALEntryStreamFSHLog.java
hbase-server/src/test/java/org/apache/hadoop/hbase/replication/regionserver/WALEntryStreamTestBase.java
hbase-mapreduce/src/test/java/org/apache/hadoop/hbase/PerformanceEvaluation.java
hbase-shell/src/main/ruby/shell/commands/add_peer.rb, hbase-shell/src/main/ruby/hbase/replication_admin.rb (grep)
hbase-assembly/pom.xml, hbase-assembly/src/main/assembly/hadoop-three-compat.xml (grep)
conf/hbase-site.xml, conf/hbase-env.sh, bin/hbase, bin/hbase-daemon.sh, bin/hbase-config.sh (grep)
pom.xml (surefire settings, grep)
RELEASENOTES.md (HBASE-17314 entry)
https://issues.apache.org/jira/browse/HBASE-17314 (cited from RELEASENOTES.md, not fetched)

## D. Stage-4 feedback

none yet

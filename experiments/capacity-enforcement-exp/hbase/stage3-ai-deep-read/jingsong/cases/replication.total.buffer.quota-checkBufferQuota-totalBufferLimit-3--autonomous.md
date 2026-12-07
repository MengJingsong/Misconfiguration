# replication.total.buffer.quota — verification solution  <!-- file: cases/replication.total.buffer.quota-checkBufferQuota-totalBufferLimit--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | [`ReplicationSourceManager.java:1027`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/replication/regionserver/ReplicationSourceManager.java#L1027): `if (totalBufferUsed.get() > totalBufferLimit) {`, in `ReplicationSourceManager.checkBufferQuota(String peerId)`. Its companion check, which ends a batch once the quota is reached, is [`ReplicationSourceManager.java:995`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/replication/regionserver/ReplicationSourceManager.java#L995) (`acquireBufferQuota`). The two together are the enforcement point; the file is named after the given check. |
| Pinned source | `rel/2.6.7` |
| Session / date | autonomous agent, 2026-12-07 |
| Estimate | `positive`. The quota caps the heap a RegionServer holds in WAL entries that have been read for replication but not yet shipped. It does this through one RS-wide counter across all peers. Line 1027 stops every WAL reader from starting a new batch once the counter is over the limit, and line 995 ends the current batch when the counter reaches the limit, so usage stays at or below the limit plus about one entry per active reader. Two caveats: the counter is an estimate (`WALEdit.heapSize()` plus `WALKey.estimatedSerializedSizeOf()`, which undercounts the key objects), and with stock per-source settings and a single peer the per-source batch limits bind before the 256 MB default does. |
| Ground | — |

## A. Constraint trace

**A1. The constraint.**
- **Name:** `replication.total.buffer.quota`.
- **Kind:** configuration key (a long, in bytes).
- **Declared:** [`HConstants.java:1028`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-common/src/main/java/org/apache/hadoop/hbase/HConstants.java#L1028) as `REPLICATION_SOURCE_TOTAL_BUFFER_KEY`. The default is `REPLICATION_SOURCE_TOTAL_BUFFER_DFAULT = 256 * 1024 * 1024` (`HConstants.java:1030`) = 268,435,456 bytes. The javadoc at `HConstants.java:1023-1027` says it is the "Max total size of buffered entries in all replication peers. It will prevent server getting OOM if there are many peers. Default value is 256MB which is four times to default replication.source.size.capacity."
- **`hbase-default.xml`:** the key has no entry (grep of `hbase-common/src/main/resources/hbase-default.xml` finds nothing). The Java constant therefore always supplies the default; nothing else competes with it.
- **Where it is read:** once, in the `ReplicationSourceManager` constructor, into `private final long totalBufferLimit` (`ReplicationSourceManager.java:167`, read at `ReplicationSourceManager.java:224-225` through `conf.getLong`). The RegionServer builds one manager per process (`Replication.java:131`).
- **How to set it:** in `hbase-site.xml` on the RegionServer.
- **Online change:** not possible; a RegionServer restart is required. The field is `final`, and `Replication.onConfigurationChange` (`Replication.java:273-275`) only swaps the `conf` reference and does not rebuild the manager. `update_config` therefore has no effect on the limit.
- **Who reads it:** the RegionServer, in its replication source side; one limit covers all normal peers, recovered queues and the catalog replication source.
- **Related keys** (not the constraint, but they interact with it):
  - `replication.source.size.capacity`: per-batch heap cap, default 64 MiB (`ReplicationSourceWALReader.java:100-101`).
  - `replication.source.nb.capacity`: per-batch entry cap, default 25,000 (`ReplicationSourceWALReader.java:102`).
  - `replication.source.nb.batches`: capacity of the per-reader batch queue, default 1 (`ReplicationSourceWALReader.java:105,110`).

**A2. What it caps.**
- **Resource:** RegionServer heap, specifically the `WAL.Entry` objects (a `WALEdit` with its `KeyValue`s, plus a `WALKeyImpl`) that the replication WAL readers have decoded from WAL files and that sit in a `WALEntryBatch`. A batch is in one of three places: being filled by a reader, queued in `entryBatchQueue`, or held by a shipper until the peer acknowledges it.
- **Quantity compared:** the RS-wide `AtomicLong totalBufferUsed` (`ReplicationSourceManager.java:165`). Each entry adds `WALEntryBatch.getEntrySizeExcludeBulkLoad(entry) = edit.heapSize() + key.estimatedSerializedSizeOf()` to it (`WALEntryBatch.java:161-165,179-183`).
  - `WALEdit.heapSize()` is `ClassSize.ARRAYLIST` plus the sum of the cells' `heapSize()` (`WALEdit.java:288-294`).
  - For a `KeyValue` cell decoded from the WAL (`WALCellCodec.java:351`, `KeyValueCodecWithTags.java:89`), that is the aligned object overhead plus the size of the backing `byte[]` (`KeyValue.java:2235-2247`).
- **Exclusions:** bulk-load HFile sizes are deliberately left out (they are on disk, not in heap; see HBASE-18116 in A5).

**A3. Mechanism.**
1. **Gate before reading (the given check).** On each loop iteration, `ReplicationSourceWALReader.run()` calls its private `checkBufferQuota()` (`ReplicationSourceWALReader.java:149`). That method calls `ReplicationSourceManager.checkBufferQuota(peerId)` (`ReplicationSourceWALReader.java:277-284`).
   - At [`ReplicationSourceManager.java:1027`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/replication/regionserver/ReplicationSourceManager.java#L1027), if `totalBufferUsed > totalBufferLimit`, it logs `peer=…, can't read more edits from WAL as buffer usage {}B exceeds limit {}B` (`:1028-1029`) and returns false.
   - The reader then sleeps `replication.source.sleepforretries` (default 1000 ms, `ReplicationSourceWALReader.java:280`) and `continue`s without reading anything.
   - If the counter is at or below the limit, the reader goes on to build a batch.
2. **Accounting while reading.** `readWALEntries` → `addEntryToBatch` (`ReplicationSourceWALReader.java:211-228`) adds the entry to the batch, then calls `acquireWALEntryBufferQuota` (`:223`) → `acquireBufferQuota` (`ReplicationSourceManager.java:990-996`), which does `addAndGet` on the counter. The batch is closed when one of these holds:
   - the counter reaches the limit, [`ReplicationSourceManager.java:995`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/replication/regionserver/ReplicationSourceManager.java#L995) (`newBufferUsed >= totalBufferLimit`);
   - `batch.getHeapSize() >= replication.source.size.capacity`;
   - `nbEntries >= replication.source.nb.capacity` (`ReplicationSourceWALReader.java:226-227`);
   - the WAL file switches, or the stream has no more entries for now.
3. **Hand-off.** The batch is `put` on `entryBatchQueue` (`:183`), a `LinkedBlockingQueue` with capacity `replication.source.nb.batches` (`:110`), so `put` blocks when the queue is full. If the put fails, the batch's quota is released (`:187-192`).
4. **Release.**
   - The shipper polls a batch (`ReplicationSourceShipper.java:109`) and calls `replicate` until the endpoint returns true. It holds the batch for the whole retry loop (`:150-200`).
   - Only after a successful ship does it call `source.postShipEdits(entries, usedBufferSize)` (`:198`), which runs `manager.releaseBufferQuota(batchSize)` (`ReplicationSource.java:807`).
   - When a source is stopped, queued batches are released by `clearWALEntryBatch` (`ReplicationSourceShipper.java:366`).
5. **When the limit is reached:** readers stop reading (they sleep and poll every 1 s), the WAL backlog stays on the filesystem, and memory stops growing. The shipper keeps retrying, and the counter falls as batches ship.
6. **Bound on overshoot.** Each reader that passed the gate before the limit was hit can still add entries until its own `addAndGet` crosses the limit. After that it adds nothing more until the counter drops below the limit. Peak usage is therefore at most `limit + Σ_active readers (one entry)`. `TestGlobalReplicationThrottler.java` encodes a looser `quota × (peers + 1)` bound for the same reason.
7. **Ways around or past the cap:**
   - A single huge WAL entry (for example a large multi-row `batchMutate`, written as one `WALEdit` per mini-batch) overshoots by its whole size.
   - The accounting is an estimate, and several kinds of heap are not counted: `WALKeyImpl` objects (replication-scope map, cluster-id list, write entry) are counted only by `estimatedSerializedSizeOf()`, a few tens of bytes, so real heap per entry is larger than the counted value, most visibly for small cells; decoder buffers are not counted; and the protobuf request that the endpoint builds per `replicate` call is not counted.
   - **Accounting leak:** if `clearWALEntryBatch` times out, it logs "Not cleaning buffer usage" (`ReplicationSourceShipper.java:344-357`) and the counter stays high with no memory behind it (HBASE-28620, A5). This errs toward under-use, not over-use.
   - **Not the binding limit at defaults:** a single reader holds at most three batches (one being shipped, `nb.batches` = 1 queued, and one blocked on `put`), each up to about 64 MiB. That is about 192 MiB, below the 256 MiB default, so with stock settings and one peer and one WAL group the per-source limits bind first and line 1027 is never true. The global quota binds with several peers or WAL groups, or with raised per-source capacities.

**A4. Other consumers.**
Heap not governed by this quota:
- memstores (`hbase.regionserver.global.memstore.size`);
- block cache;
- RPC call queues and buffers;
- the replication **sink** on the peer side;
- the endpoint's per-call serialized request (`HBaseInterClusterReplicationEndpoint.replicate`, `HBaseInterClusterReplicationEndpoint.java:506-560`);
- `WALEntryStream` decode buffers.

Disk is not governed either: while a peer is unreachable, WAL files stay under `oldWALs` without bound. The quota limits reading, not WAL retention.

**A5. Evidence beyond the source.**
- `hbase-server/src/test/java/org/apache/hadoop/hbase/replication/regionserver/TestGlobalReplicationThrottler.java`: sets the quota to 200 B with three peers and asserts `getTotalBufferUsed() <= quota × (peers + 1)` while replicating. This is a mechanism test only; it does not measure heap.
- Related JIRAs, found via web search; I relied only on their titles and summaries:
  - [HBASE-18116](https://issues.apache.org/jira/browse/HBASE-18116): "Replication source in-memory accounting should not include bulk transfer hfiles".
  - [HBASE-27778](https://issues.apache.org/jira/browse/HBASE-27778): incorrect `totalBufferUsed` calculation in `ReplicationSourceWALReader` can hang replication.
  - [HBASE-28620](https://issues.apache.org/jira/browse/HBASE-28620): quota leak when the shipper times out on a peer change.
  - [HBASE-23254](https://issues.apache.org/jira/browse/HBASE-23254): branch-1 release/acquire mismatch.

## B. Verification solution

**B1. Claim under test.** On one RegionServer replicating to a peer that cannot accept edits, both of these follow `replication.total.buffer.quota` = Q:
- the accounted buffer (`totalBufferUsed`, the JMX `source.walReaderEditsBufferUsage`) levels off in [Q, Q + one WAL entry];
- the live heap held in read-but-unshipped `WAL$Entry` objects scales with Q and does not grow with the WAL backlog.

The claim is wrong if, with Q below the backlog, the buffer or the held heap tracks the backlog the way the uncapped control does.

### B2. Unit tier

**B2a. Environment and build.**
- **Toolchain:** JDK 8, Maven ≥ 3.5.
- **Source copy:** on local disk: `export BASE=/mydata/o109` (any local directory with ≥ 10 GB free), then `rsync -a ~/hbase-2.6.7/ $BASE/hbase-build/`. All edits and builds happen in `$BASE/hbase-build`.
- **New test file:** `$BASE/hbase-build/hbase-server/src/test/java/org/apache/hadoop/hbase/replication/regionserver/TestO109TotalBufferQuota.java`. Use JUnit 5, as the neighbouring tests in this tree do (`@Tag(ReplicationTests.TAG)`, `@Tag(LargeTests.TAG)`).
- **Build:** `cd $BASE/hbase-build && mvn -pl hbase-server -am install -DskipTests -Dhadoop.profile=3.0`.
- **JVM:** the surefire default `-Xmx2200m` (`pom.xml:728`) is enough.

**B2b. Knobs.** Vary `replication.total.buffer.quota` across four values, each in its own test method with its own mini cluster, because the value is read only at RegionServer start:

| Method | Q (bytes) | Role |
|---|---|---|
| `q1m` | 1,048,576 | capped |
| `q8m` | 8,388,608 | capped |
| `q32m` | 33,554,432 | capped |
| `control1g` | 1,073,741,824 | uncapped positive control: Q far above the backlog |

Fixed in every method, so that only the global quota can stop the reader:
- `replication.source.size.capacity` = 1,073,741,824;
- `replication.source.nb.capacity` = 10,000,000;
- `replication.source.nb.batches` = 100,000 (so `put` never blocks);
- `replication.source.sleepforretries` = 100.

Set them with `UTIL.getConfiguration().setLong(...)` before `UTIL.startMiniCluster()`.

**B2c. Workload.**
- **Setup:** one mini cluster (1 master, 1 RS, MiniDFS). Table `o109` with family `f`, `REPLICATION_SCOPE_GLOBAL`.
- **Peer `1`:** a test endpoint `BlockingEndpoint`, modelled on `TestNonHBaseReplicationEndpoint.NonHBaseReplicationEndpoint`. Its peer config is `ReplicationPeerConfig.newBuilder().setReplicationEndpointImpl(BlockingEndpoint.class.getName()).setReplicateAllUserTables(false).setTableCFsMap(ImmutableMap.of(table, new ArrayList<>()))`. Endpoint behaviour:
  - `getPeerUUID()` returns a fixed `UUID`;
  - `replicate()` sleeps 100 ms and returns false while `static AtomicBoolean BLOCK` is true;
  - otherwise it adds `getEntries().size()` to `static AtomicLong SHIPPED` and returns true.
- **Warm-up:** with BLOCK = false, put one row and wait until `SHIPPED ≥ 1` and `getTotalBufferUsed() == 0`.
- **Load:** set BLOCK = true, then write N = 65,536 single-row `Table.put` calls, one at a time. Each put becomes its own WAL entry; do not use a `List<Put>` or `BufferedMutator`, which would merge rows into one `WALEdit`. Rows are `String.format("r%08d", i)`, qualifier `q`, value 1,000 bytes.
- **Per-entry counted size e:**
  - KeyValue: about 1,032 B of serialized cell plus 16 B array header plus 32 B object overhead, roughly 1,080 B;
  - plus `ARRAYLIST` (about 24 to 40 B) and a key estimate of about 40 to 60 B;
  - so e ≈ 1.1 to 1.2 KB.
- **Backlog:** N·e ≈ 72 to 79 MB. That is ≥ 2.2× the largest capped Q (32 MiB) and about 70× the smallest, so every capped Q is reached, and the control (1 GiB) never is.

**B2d. Observables and instruments.**
- **Primary (the check's operand):** `((Replication) UTIL.getMiniHBaseCluster().getRegionServer(0).getReplicationSourceService()).getReplicationManager().getTotalBufferUsed()`. A watcher thread samples it every 50 ms from the start of the load until the end of the release phase and writes `t_ms,used` to `target/o109-<method>.csv`. Derived values:
  - `maxUsed`: the maximum sample;
  - `plateau`: the median of the samples in the last 2 s after the value has not changed for 5 s (wait up to 120 s).
- **Also:** `getTotalBufferLimit()` (expected equal to Q), `SHIPPED`, and the count of log lines `can't read more edits from WAL as buffer usage` in `target/surefire-reports/*TestO109TotalBufferQuota-output.txt`.
- **Release:** set BLOCK = false, then `UTIL.waitFor(180000, () -> used == 0 && SHIPPED.get() >= 65537)`.
- **Not observable here:** real heap. The unit tier only measures the accounted operand; the cluster tier measures heap.

**B2e. Procedure.**
1. Write the test class:
   - a helper `run(long q)` holds the whole sequence in B2c and B2d, then calls `UTIL.shutdownMiniCluster()` in `finally`;
   - each method sets its Q;
   - the helper prints `O109 q=<Q> limit=<getTotalBufferLimit> max=<maxUsed> plateau=<plateau> N=65536 shipped=<SHIPPED> e_est=<plateau/65536 for control>`.
2. `cd $BASE/hbase-build && mvn -pl hbase-server test -Dhadoop.profile=3.0 -Dtest=TestO109TotalBufferQuota#control1g`. Run `control1g` first: it gives the measured e (= plateau/65,537) used to check the bounds of the capped runs. If surefire skips the class because of category or tag filtering, add `-PrunAllTests`.
3. Repeat step 2 with `#q32m`, `#q8m`, `#q1m`.
4. Collect the four CSVs and `O109` lines; `grep -c "can't read more edits" target/surefire-reports/*O109*-output.txt` for each run.
5. Check with `jps` that no surefire fork is left (`ps -ef | grep surefire`).

**B2f. Predictions** (e from `control1g`, about 1.1 to 1.2 KB):

| Q | `getTotalBufferLimit()` | plateau | maxUsed | "can't read more edits" lines | after release |
|---|---|---|---|---|---|
| 1 MiB | 1,048,576 | in [1,048,576, 1,048,576 + e) | < 1,048,576 + 2e | ≥ 1 (about 1 per second while blocked) | used = 0, SHIPPED ≥ 65,537 |
| 8 MiB | 8,388,608 | in [Q, Q + e) | < Q + 2e | ≥ 1 | same |
| 32 MiB | 33,554,432 | in [Q, Q + e) | < Q + 2e | ≥ 1 | same |
| 1 GiB (control) | 1,073,741,824 | ≈ N·e ≈ 72 to 79 MB (the whole backlog) | ≈ plateau | 0 | same |

Plateau and backlog should relate as: capped plateau / control plateau ≈ Q / (N·e), that is about 0.013, 0.11 and 0.43.

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| Capped plateau in [Q, Q + e), control plateau ≈ N·e, warning lines only when capped | Claim holds at the mechanism level. |
| Capped plateau ≈ control plateau (≈ N·e) | Claim wrong: the check does not stop reading. |
| Capped `maxUsed` ≫ Q + (a few entries) | Overshoot larger than traced: claim wrong as stated; look for a second reader or large entries. |
| Capped plateau < Q and backlog not read | Something else stopped the reader (batch queue, capacity): not a test of this constraint; fix the knobs. |
| Control plateau far below N·e | The control did not move: the run says nothing; check BLOCK, the table scope and the peer config. |
| Used not back to 0 after release | Accounting leak (compare HBASE-27778/28620): note it; it does not refute the cap but matters for stage 4. |

**B2h. Controls.**
- **Positive control:** `control1g` shows the same workload fills the buffer when the quota is not binding.
- **Isolation:** raising `size.capacity`, `nb.capacity` and `nb.batches` rules out the per-source limits.
- **`getTotalBufferLimit()`** confirms the value the RS actually read.
- **The warning count** ties the stop to line 1027.
- **Warm-up** proves the endpoint path works before blocking.
- **Release phase** proves the held entries are the counted ones: they ship, and the counter returns to 0.
- **Single RS with one WAL group** (default `asyncfs` provider) means one reader. `hbase:meta` uses a separate WAL that is not replicated to the peer.

### B3. Cluster tier

**B3a. Environment and build.**
- **Host:** one Linux host with ≥ 12 GB RAM and ≥ 10 GB free local disk under `$BASE`.
- **Build** (in the local copy from B2a): `mvn clean install -DskipTests -Dhadoop.profile=3.0`, then `mvn package assembly:single -DskipTests -Dhadoop.profile=3.0`. Extract the `*-bin.tar.gz` from `hbase-assembly/target/` twice: into `$BASE/src-hbase` (source cluster) and `$BASE/dst-hbase` (peer cluster). Both use the local filesystem, without HDFS.
- **Source cluster** (`$BASE/src-hbase/conf`):
  - `hbase-site.xml`:

    | Key | Value |
    |---|---|
    | `hbase.cluster.distributed` | `true` |
    | `hbase.rootdir` | `file://$BASE/data/src/root` |
    | `hbase.wal.dir` | `file://$BASE/data/src/wal` |
    | `hbase.tmp.dir` | `$BASE/data/src/tmp` |
    | `hbase.unsafe.stream.capability.enforce` | `false` |
    | `hbase.zookeeper.quorum` | `localhost` |
    | `hbase.zookeeper.property.clientPort` | `22181` |
    | `hbase.zookeeper.property.dataDir` | `$BASE/data/zk` |
    | `replication.total.buffer.quota` | Q (B3b) |
    | `replication.source.size.capacity` | `4294967296` (set A) |
    | `replication.source.nb.capacity` | `100000000` (set A) |
    | `replication.source.nb.batches` | `100000` (set A) |
    | `replication.stats.thread.period.seconds` | `30` (logs the limit and the used buffer) |

    Ports stay default: master 16000/16010, RS 16020/16030.
  - `hbase-env.sh`: `export HBASE_MANAGES_ZK=true`, `HBASE_LOG_DIR=$BASE/logs/src`, `HBASE_PID_DIR=$BASE/pids/src`, `HBASE_IDENT_STRING=o109src`, `HBASE_HEAPSIZE=1g`, `HBASE_REGIONSERVER_OPTS="-Xms4g -Xmx4g -XX:+UseG1GC"`.
- **Peer cluster** (`$BASE/dst-hbase/conf`):
  - `hbase-site.xml`:

    | Key | Value |
    |---|---|
    | `hbase.cluster.distributed` | `true` |
    | `hbase.rootdir` | `file://$BASE/data/dst/root` |
    | `hbase.wal.dir` | `file://$BASE/data/dst/wal` |
    | `hbase.tmp.dir` | `$BASE/data/dst/tmp` |
    | `hbase.unsafe.stream.capability.enforce` | `false` |
    | `hbase.zookeeper.quorum` | `localhost` |
    | `hbase.zookeeper.property.clientPort` | `22181` (shares the source's ZooKeeper) |
    | `zookeeper.znode.parent` | `/hbase-dst` |
    | `hbase.master.port` | `16100` |
    | `hbase.master.info.port` | `16110` |
    | `hbase.regionserver.port` | `16120` |
    | `hbase.regionserver.info.port` | `16130` |

  - `hbase-env.sh`: `HBASE_MANAGES_ZK=false`, `HBASE_LOG_DIR=$BASE/logs/dst`, `HBASE_PID_DIR=$BASE/pids/dst`, `HBASE_IDENT_STRING=o109dst`, `HBASE_HEAPSIZE=1g`.
- **Daemons:** started one by one with `hbase-daemon.sh` (no ssh): source ZooKeeper, master and RS; peer master and RS. Memory is about 4 + 1 + 1 GB for the source, 2 GB for the peer, and 1 GB for the client.

**B3b. Knobs.** Restart the source RS (and master) after each change. Each value gets a fresh run with wiped `$BASE/data`.
- **Set A** (per-source limits opened, as in B3a), Q in bytes:
  - 33,554,432 (32 MiB);
  - 134,217,728 (128 MiB);
  - 4,294,967,296 (4 GiB): positive control, above the backlog.
- **Set B** (optional, stock per-source limits: remove the three `replication.source.*` lines):
  - Q = 33,554,432: the quota should still bind;
  - Q = default (remove the key): shows the per-source limits bind first at defaults (A3, point 7).

**B3c. Workload.**
- **Shell setup:**
  - Source: `create 'TestTable', {NAME => 'info0', REPLICATION_SCOPE => 1}`.
  - Peer (`$BASE/dst-hbase/bin/hbase shell`): `create 'TestTable', {NAME => 'info0'}`.
  - Source: `add_peer '1', CLUSTER_KEY => 'localhost:22181:/hbase-dst'`.
  - Warm-up row: `put 'TestTable','warm','info0:0','x'`, which must appear on the peer.
- **Block the peer:** stop the peer RS. The peer master and ZooKeeper stay up, so the peer UUID is still resolvable (`ReplicationSource.java:567`). With no sinks, `HBaseInterClusterReplicationEndpoint.replicate` returns false (`HBaseInterClusterReplicationEndpoint.java:516-527`) and the shipper retries while holding its batch.
- **Load:** `$BASE/src-hbase/bin/hbase pe --nomapred --autoFlush=true --valueSize=1000 --rows=400000 --table=TestTable sequentialWrite 1`. With `autoFlush` each row is its own `Table.put`, so one WAL entry per row; PE uses family `info0`, one column, and reuses the existing table.
- **Arithmetic:** backlog ≈ 400,000 × about 1.1 to 1.2 KB counted ≈ 440 to 480 MB. That is ≥ 3.4× the 128 MiB run, ≥ 13× the 32 MiB run, and below the 4 GiB control. On disk it is about 0.5 GB of WAL plus HFiles on both sides, under 3 GB in total.
- **Duration:** a few minutes of load, then 2 minutes of hold.

**B3d. Observables and instruments.**
- **Accounted buffer:** `curl -s 'http://localhost:16030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=Replication'`, attribute `source.walReaderEditsBufferUsage`. The name comes from `MetricsReplicationGlobalSourceSource.java:25`, the context from `MetricsReplicationSource.java:42`, and the value is set at `ReplicationSourceManager.java:1015`. Sample every 1 s to `$BASE/runs/<Q>/buf.csv`. Also log `source.sizeOfLogQueue` in the same sampling, to see the backlog stays queued.
- **Actual heap:** on the source RS pid (`cat $BASE/pids/src/hbase-o109src-regionserver.pid`):
  - `jcmd <pid> GC.run; jcmd <pid> GC.heap_info` gives used heap after a full GC;
  - `jcmd <pid> GC.class_histogram` gives live instances and bytes of `org.apache.hadoop.hbase.wal.WAL$Entry`, `org.apache.hadoop.hbase.wal.WALKeyImpl`, `org.apache.hadoop.hbase.wal.WALEdit`, `org.apache.hadoop.hbase.KeyValue`, and `[B`.
  - Take both in two states: blocked (after the plateau and a `flush 'TestTable'` that empties the memstore) and drained (after the peer RS returns, the buffer reaches 0, and another flush).
  - **Held heap H** = used heap blocked − used heap drained.
  - **Held entries** = `WAL$Entry` instances blocked − drained. Memstore and WAL writers do not hold plain `WAL$Entry`; the writer uses the subclass `FSWALEntry`, which shows on its own histogram line.
- **Confirmation in the source RS log** (`$BASE/logs/src/*regionserver*.log`): "can't read more edits from WAL as buffer usage", and "No replication sinks found".
- **Not observable directly:** the exact retained size of each entry. H is a whole-heap difference and carries GC noise of a few MB.

**B3e. Procedure** (per Q):
1. `rm -rf $BASE/data $BASE/logs $BASE/pids; mkdir -p $BASE/runs/<Q>`. Set Q in `$BASE/src-hbase/conf/hbase-site.xml`.
2. Start the source: `S=$BASE/src-hbase; $S/bin/hbase-daemon.sh --config $S/conf start zookeeper; $S/bin/hbase-daemon.sh --config $S/conf start master; $S/bin/hbase-daemon.sh --config $S/conf start regionserver`.
3. Start the peer: `D=$BASE/dst-hbase; $D/bin/hbase-daemon.sh --config $D/conf start master; $D/bin/hbase-daemon.sh --config $D/conf start regionserver`. Wait until both web UIs (16010 and 16110) show 1 live RS.
4. Run the shell setup from B3c (`echo "..." | $S/bin/hbase shell -n`). Verify that `get 'TestTable','warm'` on the peer returns the row within 60 s.
5. Confirm the limit the RS read. `replication.stats.thread.period.seconds` = `30` is already in the source `hbase-site.xml` (B3a); it is read at `Replication.java:139`. The stats thread then logs `WAL Edits Buffer Used=…B, Limit=<Q>B` at INFO every 30 s (`Replication.java:240-248`, `ReplicationSourceManager.java:846-851`). Run `grep "WAL Edits Buffer Used" $BASE/logs/src/*regionserver*.log | tail -1`; it must show `Limit=<Q>B`. Also grep `replicationBatchSizeCapacity` (`ReplicationSourceWALReader.java:111-114`) to confirm the set-A per-source values.
6. `$D/bin/hbase-daemon.sh --config $D/conf stop regionserver`. Wait 30 s and check the source RS log for "No replication sinks found" or replicate failures.
7. Start the JMX sampler in the background (one curl per second), then run the `hbase pe` command from B3c. After PE ends, wait 120 s.
8. `echo "flush 'TestTable'" | $S/bin/hbase shell -n`; wait 30 s; `jcmd <rs> GC.run`; `jcmd <rs> GC.heap_info > blocked_heap.txt`; `jcmd <rs> GC.class_histogram > blocked_hist.txt`.
9. `$D/bin/hbase-daemon.sh --config $D/conf start regionserver`. Wait until `walReaderEditsBufferUsage` = 0 and the peer shows 400,001 rows (`count 'TestTable', CACHE => 10000` in the peer shell).
10. Flush the source again, then `GC.run`, `GC.heap_info > drained_heap.txt`, `GC.class_histogram > drained_hist.txt`.
11. Stop everything: peer RS, then peer master; source RS, source master, then ZooKeeper (`hbase-daemon.sh --config … stop …`). `jps` must show no `HMaster`, `HRegionServer` or `HQuorumPeer`. Kill the sampler.

**B3f. Predictions** (set A; e_c = control plateau / 400,001; r = control H / control plateau, the real-to-counted ratio, expected about 1.2 to 1.6 for 1 KB values because the key objects are undercounted):

| Q | `walReaderEditsBufferUsage` plateau | Held `WAL$Entry` | Held heap H |
|---|---|---|---|
| 32 MiB | in [33,554,432, 33,554,432 + e_c) | ≈ Q/e_c ≈ 28 to 30 K | ≈ r × 32 MiB ≈ 40 to 55 MB |
| 128 MiB | in [134,217,728, + e_c) | ≈ 112 to 120 K | ≈ r × 128 MiB; H(128)/H(32) in [3, 5] |
| 4 GiB (control) | ≈ backlog ≈ 440 to 480 MB | ≈ 400,000 | ≈ r × backlog, ≫ H(128 MiB) |

Set B predictions:
- Q = 32 MiB: same as set A at 32 MiB.
- Q = default: plateau ≤ about 3 × 64 MiB + 3e (about 192 MiB), no "can't read more edits" lines; the quota does not bind.

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| Plateau tracks Q (32 MiB to 128 MiB), held entries and H scale about 4×, control holds the whole backlog | Claim holds: the quota caps the replication read-ahead heap. |
| 32 MiB run holds about the same entries or H as the control | Claim wrong: usage does not follow the quota. |
| Plateau follows Q but H ≫ r × Q (r taken from the control) | Accounting holds but real heap escapes it: partial; report the ratio. |
| Control plateau or held entries far below the backlog | Control did not move (peer not blocked, scope missing, PE recreated the table): inconclusive; check `describe 'TestTable'` shows `REPLICATION_SCOPE => '1'`. |
| Set B default: plateau about 192 MiB or less, no warnings | Expected: at defaults with one peer the global quota is not the binding limit. |
| Buffer does not return to 0 after the peer comes back | Accounting leak; note it for stage 4. |

**B3h. Controls.**
- **Positive control:** the 4 GiB run shows the same workload fills heap when no cap binds.
- **Isolation:** set A's raised per-source capacities rule them out as the limit.
- **Same-run blocked − drained difference:** removes baseline heap; flushing before each snapshot removes the memstore.
- **`WAL$Entry` instance count:** separates replication-held entries from memstore and block cache.
- **"can't read more edits" log line:** ties the stop to line 1027.
- **Peer re-enabled, all 400,001 rows arrive:** shows the held entries were real backlog, not lost.
- **Optional:** `disable_peer '1'` instead of stopping the peer RS. Expect the buffer to stay near 0, because readers sleep while the peer is disabled (`ReplicationSourceWALReader.java:141-145`). This confirms that reading, not writing, fills the buffer.

**B4. Risks and cleanup.**
- **Disk:** all data, WAL, ZooKeeper, logs and pids live under `$BASE` on local disk, under 5 GB in total. Never use shared storage or the shared source tree; build only in `$BASE/hbase-build`.
- **Ports:** 22181, 16000/16010/16020/16030 and 16100/16110/16120/16130. Check that they are free first (`ss -ltn`).
- **Memory:** about 10 GB in daemons during the cluster tier; the unit tier needs one fork with -Xmx2200m.
- **Leftover processes:** after each tier run, `jps` must show no `HMaster`, `HRegionServer`, `HQuorumPeer`, or surefire `ForkedBooter`. If any is left, `hbase-daemon.sh … stop`, then `kill <pid>`.
- **Final cleanup:** `rm -rf $BASE/data $BASE/logs $BASE/pids` (keep `$BASE/runs`).
- **Mini cluster:** writes under `hbase-server/target/test-data` in the local copy only.

## C. Sources read

- hbase-server/src/main/java/org/apache/hadoop/hbase/replication/regionserver/ReplicationSourceManager.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/replication/regionserver/ReplicationSourceWALReader.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/replication/regionserver/ReplicationSourceShipper.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/replication/regionserver/ReplicationSource.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/replication/regionserver/WALEntryBatch.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/replication/regionserver/SerialReplicationSourceWALReader.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/replication/regionserver/Replication.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/replication/regionserver/HBaseInterClusterReplicationEndpoint.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/replication/regionserver/MetricsSource.java (grep)
- hbase-server/src/main/java/org/apache/hadoop/hbase/wal/WALEdit.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/wal/WALKeyImpl.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/wal/WAL.java (grep)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/wal/WALCellCodec.java (grep)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/wal/ProtobufWALStreamReader.java (grep)
- hbase-common/src/main/java/org/apache/hadoop/hbase/HConstants.java
- hbase-common/src/main/java/org/apache/hadoop/hbase/KeyValue.java
- hbase-common/src/main/java/org/apache/hadoop/hbase/codec/KeyValueCodecWithTags.java (grep)
- hbase-common/src/main/resources/hbase-default.xml (grep)
- hbase-common/src/main/java/org/apache/hadoop/hbase/util/CommonFSUtils.java (grep)
- hbase-hadoop-compat/src/main/java/org/apache/hadoop/hbase/replication/regionserver/MetricsReplicationGlobalSourceSource.java
- hbase-hadoop-compat/src/main/java/org/apache/hadoop/hbase/replication/regionserver/MetricsReplicationSource.java (grep)
- hbase-hadoop2-compat/src/main/java/org/apache/hadoop/hbase/replication/regionserver/MetricsReplicationGlobalSourceSourceImpl.java (grep)
- hbase-server/src/test/java/org/apache/hadoop/hbase/replication/regionserver/TestGlobalReplicationThrottler.java
- hbase-server/src/test/java/org/apache/hadoop/hbase/replication/TestNonHBaseReplicationEndpoint.java
- hbase-mapreduce/src/test/java/org/apache/hadoop/hbase/PerformanceEvaluation.java (options, existing-table handling)
- conf/hbase-site.xml, conf/hbase-env.sh, bin/hbase, pom.xml (surefire Xmx, JUnit version)
- https://issues.apache.org/jira/browse/HBASE-18116
- https://issues.apache.org/jira/browse/HBASE-27778
- https://issues.apache.org/jira/browse/HBASE-28620
- https://issues.apache.org/jira/browse/HBASE-23254

## D. Stage-4 feedback

none yet

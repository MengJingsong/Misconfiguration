# replication.source.size.capacity — verification solution  <!-- file: cases/replication.source.size.capacity-addEntryToBatch-replicationBatchSizeCapacity--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | [`ReplicationSourceWALReader.java:226`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/replication/regionserver/ReplicationSourceWALReader.java#L226) (`return totalBufferTooLarge \|\| batch.getHeapSize() >= replicationBatchSizeCapacity \|\| batch.getNbEntries() >= replicationBatchCountCapacity;`, lines 226-227, in `addEntryToBatch`; this is the main enforcement point; it is a `return` of a boolean that the caller's `if` at line 246 acts on) |
| Pinned source | `rel/2.6.7` |
| Session / date | autonomous agent, 2026-12-07 |
| Estimate | `positive`: the WAL-reader batch, which holds deserialized WAL entries on the RegionServer heap, is closed as soon as its estimated heap size reaches `replication.source.size.capacity`, so each batch holds at most C plus one entry. Per WAL group the source keeps at most `nb.batches + 2` such batches (queue, reader's batch in progress, shipper's batch in flight), so this source's buffered heap scales with C. |
| Ground | — |

Parts of the file name: constraint = `replication.source.size.capacity`; function = `addEntryToBatch`; operand = `replicationBatchSizeCapacity`.

## A. Constraint trace

**A1. The constraint.**
- **Name:** `replication.source.size.capacity` (exact key, no placeholder).
- **Kind:** configuration key read with `Configuration.getLong`.
- **First declared:** as the string literal at [`ReplicationSourceWALReader.java:100-101`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/replication/regionserver/ReplicationSourceWALReader.java#L100-L101). The value is stored in the field `replicationBatchSizeCapacity` (declared at `ReplicationSourceWALReader.java:67`). No `HConstants` constant is declared for it, and it has **no entry in `hbase-default.xml`**: `grep` of `hbase-common/src/main/resources/hbase-default.xml` finds no match. The only other mentions in `src/main` are comments: `HConstants.java:1023-1027` (Javadoc of `replication.total.buffer.quota`) and `RegionReplicaReplicationEndpoint.java:212`.
- **Unit:** bytes of *estimated* heap. The estimate per entry is `WALEdit.heapSize() + WALKey.estimatedSerializedSizeOf()` plus bulk-load HFile sizes (see A2).
- **Default:** `1024 * 1024 * 64` = 67 108 864 bytes (64 MiB), the Java default at line 101. Because no XML default exists, the Java default always applies when the key is unset.
- **How to set it:**
  - (a) `hbase-site.xml` on the source RegionServer. The value is read when each reader is constructed, which happens when a replication source starts (`ReplicationSource.java:408-413`), so it needs an RS restart or a source refresh.
  - (b) **Per peer, online:** `update_peer_config '<id>', CONFIG => {'replication.source.size.capacity' => '<bytes>'}`, or `add_peer ... CONFIG => {...}`.
    - Peer `CONFIG` entries are layered over the RS configuration in a `CompoundConfiguration` when the source is created (`ReplicationSourceManager.java:322-331`).
    - A change to any `replication.source.*` key triggers `refreshSources(peerId)` (`PeerProcedureHandlerImpl.java:102-125`, `:150-155`), which builds a new source and a new reader with the new value.
  - `update_config` does **not** apply it: `Replication.onConfigurationChange` only swaps the conf reference (`Replication.java:273-275`), and running readers keep their final field.
- **Who reads it:** each `ReplicationSourceWALReader`, and its subclass `SerialReplicationSourceWALReader`, inside the **RegionServer** process. There is one reader per (replication source × WAL group), counting both normal and recovered sources.
- **Related keys** (not the primary constraint):
  - `replication.source.nb.capacity` (count cap, default 25000, line 102).
  - `replication.source.nb.batches` (queue capacity, default 1, line 105).
  - `replication.total.buffer.quota` (RS-wide quota, default 256 MiB, [`HConstants.java:1028-1030`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-common/src/main/java/org/apache/hadoop/hbase/HConstants.java#L1028-L1030), read at `ReplicationSourceManager.java:224-225`).

**A2. What it caps.**
- **Resource:** RegionServer **JVM heap** held by deserialized WAL entries (`WAL.Entry`: `WALKeyImpl`, `WALEdit`, `KeyValue` with backing `byte[]`). These are entries that were read from a WAL for replication and are waiting to be shipped to a peer.
- **Quantity compared against the limit:** `WALEntryBatch.heapSize` (`WALEntryBatch.java:52`, `:128-130`). `updateBatchStats` adds `entrySize` to it for every accepted entry (`ReplicationSourceWALReader.java:222`, `:322-324`).
- **How `entrySize` is computed** (`getEntrySizeIncludeBulkLoad`, `:317-320`):
  - `WALEdit.heapSize()`, which is the ArrayList overhead plus Σ `cell.heapSize()` (`WALEdit.java:288-294`);
  - plus `WALKeyImpl.estimatedSerializedSizeOf()` (`WALEntryBatch.java:179-183`);
  - plus, for bulk-load marker cells, the sum of the referenced HFiles' `storeFileSizeBytes` (`:374-397`). Those bytes are not on the heap.
- **Scope:** the cap is per batch. It indirectly bounds the reader/shipper pipeline of one WAL group to about `(nb.batches + 2) × (C + one entry)`.

**A3. Mechanism.**
1. **Reader set-up.** `ReplicationSource.createNewWALReader` constructs the reader (`ReplicationSource.java:408-413`). The constructor reads C (`:100-101`), the count cap (`:102`) and the queue capacity `nb.batches` (`:105`), and creates `LinkedBlockingQueue<>(batchCount)` (`:110`). The comment at `:103-104` says memory is `batchSizeCapacity * (nb.batches + 1)`.
2. **Reader loop** (`run`, `:136-208`):
   - If the peer is disabled, the reader sleeps and does not read (`:142-145`).
   - `checkBufferQuota()` (`:149`, `:277-284`) sleeps while `totalBufferUsed > totalBufferLimit` (`ReplicationSourceManager.java:1025-1031`).
   - Otherwise, when `hasNext == YES`, it creates a batch (`:175`, `:286-288`) and fills it in `readWALEntries` (`:178`, `:238-264`).
3. **Per entry**, `addEntryToBatch` (`:211-228`) does the following:
   - `batch.addEntry(entry, entrySize)` (`:221`) and `updateBatchStats` (`:222`). The entry is **added before the check**.
   - `acquireWALEntryBufferQuota` adds the entry size without bulk loads to the RS-wide `totalBufferUsed`, and returns true if the new total `>= totalBufferLimit` (`:223`; `ReplicationSourceManager.java:965-996`).
   - **The check:** [`ReplicationSourceWALReader.java:226-227`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/replication/regionserver/ReplicationSourceWALReader.java#L226-L227) returns `totalBufferTooLarge || batch.getHeapSize() >= replicationBatchSizeCapacity || batch.getNbEntries() >= replicationBatchCountCapacity`.
4. **Outcome when the limit is reached (true):** `readWALEntries` breaks (`:246-248`). The batch is put on `entryBatchQueue` (`:183`), which **blocks while the queue is full**. The batch stays referenced until the shipper takes it and finishes shipping.
5. **Outcome when below the limit (false):** the loop reads the next entry. It also stops at a WAL file switch (`:252-254`) or when `hasNext != YES`, which happens when the reader has caught up with the writer (`:256-261`). Those exits make batches *smaller* than C.
6. **Shipper:**
   - `ReplicationSourceShipper.run` polls one batch (`ReplicationSourceShipper.java:109`) and `shipEdits` keeps it in the local `entries` while retrying `replicate()` until it succeeds (`:147-219`).
   - After success it releases the quota with `postShipEdits(entries, entryBatch.getUsedBufferSize())` (`:198`; `ReplicationSource.java:801-807`).
   - While the peer is unreachable (`HBaseInterClusterReplicationEndpoint.java:516-527`, or RPC exceptions), the shipper keeps holding its batch.
7. **Steady state when shipping stalls:** shipper holds 1 batch, the queue holds `nb.batches` batches, and the reader holds 1 batch while blocked in `put`. That is `nb.batches + 2` batches, each with estimated heap in `[C, C + e)`, where `e` is the size of the last entry added. The code comment's `+1` leaves out the shipper's batch.
8. **Overshoot and bypass:**
   - (i) **Overshoot by one entry:** the check runs after adding, so a batch ends in `[C, C + e)`. A single entry larger than C forms a batch of its own of any size. Entry size is bounded only by what a WAL entry can hold, for example a client multi-put mini-batch; `hbase.client.keyvalue.maxsize` (10 MiB, `hbase-default.xml:581-582`) bounds a single cell.
   - (ii) **Per batch, not per process:** total retention is the sum over every peer × WAL group × recovered queue. Only `replication.total.buffer.quota` bounds that sum.
   - (iii) **Estimate, not measurement:** `heapSize` is `KeyValue.heapSize()` plus key estimates, not a measured footprint. Bulk-load HFile bytes count toward it without being on the heap, which makes the cap conservative.
   - (iv) **`int` cast:** `ReplicationSourceShipper.java:154` casts `heapSize` to `int` (throttle and metrics only). Keep C below 2 GiB.
   - (v) **Serial peers:** `SerialReplicationSourceWALReader.readWALEntries` calls the same `addEntryToBatch` (`SerialReplicationSourceWALReader.java:107`). The cap applies there as well.

**A4. Other consumers.** The same RS heap is also used by:
- memstores (`hbase.regionserver.global.memstore.size`) and MSLAB chunks;
- block cache;
- RPC call queues and buffers;
- `HBaseInterClusterReplicationEndpoint`'s sub-batching and serialization of the shipped entries. It splits by `replicationRpcLimit = 0.95 × hbase.ipc.max.request.size` (`HBaseInterClusterReplicationEndpoint.java:188-189`, `:257-275`); these copies are transient and happen during `replicate`;
- `WALEntryStream` read buffers;
- the replication sink, when this RS is also a peer;
- `RegionReplicaReplicationEndpoint`'s own buffer (`hbase.region.replica.replication.buffersize`);
- recovered replication sources for dead RSs, each with its own readers.

On disk, WAL files are retained under `oldWALs` until replicated. That is outside this constraint.

**A5. Evidence beyond the source.**
- `RELEASENOTES.md` (HBASE-17314, "Limit total buffered size for all replication sources"): the total quota exists "to prevent server getting OOM if there are many peers"; https://issues.apache.org/jira/browse/HBASE-17314
- `CHANGES.md`: HBASE-15995 "Separate replication WAL reading from shipping", https://issues.apache.org/jira/browse/HBASE-15995 (introduced the reader/queue/shipper split); HBASE-18027 "Replication should respect RPC size limits when batching edits", https://issues.apache.org/jira/browse/HBASE-18027
- In-tree comment at `RegionReplicaReplicationEndpoint.java:209-214` describes the source batch as "a buffer of heap size replication.source.size.capacity (64MB)".
- Existing tests set the key low to force small batches (for example `TestReplicationBaseNoBeforeAll.java:186`, `TestMasterReplication.java:118`). Test harness: `TestBasicWALEntryStream.java:296-331` and `WALEntryStreamTestBase.java`.
- HBase reference guide (https://hbase.apache.org/book.html): fetched, but the replication chapter was not reached in the portion read. Nothing is relied on from it.

## B. Verification solution

**B1. Claim under test.**
1. With C = `replication.source.size.capacity`, every WAL-reader batch that closes on the size check has estimated heap in `[C, C + e)`.
2. When shipping stalls, the source's buffered WAL-entry heap plateaus at about `(nb.batches + 2) × C`, growing linearly with C, and does not grow with the WAL backlog.

The claim is wrong if any of these is seen:
- batch heap or retained heap does not scale with C;
- batch heap or retained heap grows past `(nb.batches + 2) × (C + e)` with a larger backlog;
- the measured RS heap does not follow the buffer metric.

### B2. Unit tier

**B2a. Environment and build.**
- **Toolchain:** Linux, JDK 8, Maven ≥ 3.5.
- **Source copy:** copy the tree to local disk, for example `rsync -a ~/hbase-2.6.7/ $BASE/src/`, where `$BASE` is a local-disk directory with ≥ 20 GiB free, such as `/mydata/hbase-o108`. Do not build in the shared copy.
- **New test:** add `hbase-server/src/test/java/org/apache/hadoop/hbase/replication/regionserver/TestReplicationBatchSizeCap.java` (sketch below). It is in the same package so it can reach package-private `WALEntryBatch`, `entryBatchQueue` and `ReplicationSourceManager.getTotalBufferUsed()`.
- **Infrastructure:** it extends `WALEntryStreamTestBase`, which starts an in-JVM `MiniDFSCluster` (3 DNs) and an `FSHLog` WAL with no log roller, so the WAL does not roll during the test.
- **Build:** `cd $BASE/src && mvn -pl hbase-server -am install -DskipTests -Dhadoop.profile=3.0`
- **Run:** `mvn -pl hbase-server test -Dtest=TestReplicationBatchSizeCap -Dhadoop.profile=3.0 -Dsurefire.Xmx=3g`. The default surefire heap is 2200m (`pom.xml:728`).
- If the Medium-test timeout is hit, change the tag to `LargeTests.TAG`.

Sketch (JUnit 5, matching `TestBasicWALEntryStreamFSHLog`):

```java
@Tag(ReplicationTests.TAG) @Tag(MediumTests.TAG)
public class TestReplicationBatchSizeCap extends WALEntryStreamTestBase {
  @BeforeAll public static void beforeAll() throws Exception {
    TEST_UTIL.getConfiguration().setClass(WALFactory.WAL_PROVIDER, FSHLogProvider.class,
      AbstractFSWALProvider.class);
    startCluster();
  }
  @BeforeEach public void init() throws IOException { initWAL(); }

  private void appendBig(int n, int valueBytes) throws IOException {
    long txid = 0;
    for (int i = 0; i < n; i++) {
      WALEdit edit = new WALEdit();
      edit.add(new KeyValue(Bytes.toBytes(String.format("row-%08d", i)), family, qualifier,
        EnvironmentEdgeManager.currentTime(), new byte[valueBytes]));
      txid = log.appendData(info, new WALKeyImpl(info.getEncodedNameAsBytes(), tableName,
        EnvironmentEdgeManager.currentTime(), mvcc, scopes), edit);
    }
    log.sync(txid);
  }

  // same as TestBasicWALEntryStream#mockReplicationSource + createMockGlobalMetrics,
  // with isPeerEnabled() -> true and filter e -> e
  private ReplicationSourceWALReader startReader(Configuration conf) { ... reader.start(); }

  // case(C, quota, nbCap, n, valueBytes): appendBig(n, valueBytes); start reader;
  // Phase A: do not take; wait (<=60 s) until reader.entryBatchQueue.size()==1 and
  //   reader.getState()==WAITING; print "BLOCKED C=.. totalBufferUsed=.. headHeap=.."
  // Phase B: loop take(); for each batch print "BATCH C=.. i=.. n=.. heap=.. eof=..";
  //   call mgr.releaseWALEntryBatchBufferQuota(batch) after each take (emulates the shipper);
  //   stop when sum(n)==n_total. Then setReaderRunning(false); interrupt(); join().
}
```

Each case uses `new Configuration(CONF)` with the keys from B2b.

**B2b. Knobs.**

| Case | `replication.source.size.capacity` | `replication.source.nb.capacity` | `replication.total.buffer.quota` | Entries × value | Purpose |
|---|---|---|---|---|---|
| U1 | 262144 (256 KiB) | 1000000 | 1073741824 | 512 × 64 KiB | size cap binds |
| U2 | 1048576 (1 MiB) | 1000000 | 1073741824 | 512 × 64 KiB | size cap binds |
| U3 | 4194304 (4 MiB) | 1000000 | 1073741824 | 512 × 64 KiB | size cap binds |
| U4 | 1048576 | 1000000 | 1073741824 | 8 × 3 MiB | single-entry overshoot |
| U5 | 4194304 | 10 | 1073741824 | 512 × 64 KiB | count cap binds instead (control) |
| U6 | 4194304 | 1000000 | 1048576 | 512 × 64 KiB | global quota binds instead (control) |

- `replication.source.nb.batches` stays at its default of 1.
- U1–U3 span 16× and stay well below the 32 MiB of WAL written, so each yields many full batches.
- The count and quota keys are set out of reach so that only the size check can close a batch.
- All keys are set with `conf.setLong` / `conf.setInt` before the reader is constructed.

**B2c. Workload.**
- 512 entries, each holding one KeyValue with a 65 536-byte value, are appended and synced *before* the reader starts. That is about 32 MiB of WAL, so `hasNext` stays `YES` until the end and only the caps close batches.
- Per-entry estimated size e ≈ 65 536 + KeyValue overhead (about 100 B) + ArrayList overhead + key estimate (about 50 B), so e ≈ 65.7 KB. Read the exact value from the first batch as `heap/n`.
- Full batches per case: U1 needs ⌈262144/e⌉ = 4 entries; U2 needs 16; U3 needs 64.
- 512 entries are enough for ≥ 8 full batches in each case.

**B2d. Observables and instruments.**
- Per batch, from the stdout lines in `target/surefire-reports/...TestReplicationBatchSizeCap-output.txt`:
  - `WALEntryBatch.getHeapSize()`, which is the operand at line 226;
  - `getNbEntries()`;
  - `isEndOfFile()`.
- In Phase A: `ReplicationSourceManager.getTotalBufferUsed()`, which is the reader-side buffered bytes with the queue full and the reader blocked.
- Not observable here: the real heap footprint. The MiniDFS cluster in the same JVM makes heap readings too noisy at this scale, so the cluster tier measures it.

**B2e. Procedure.**
1. Copy the source and add the test file (B2a).
2. Build `hbase-server` and its dependencies.
3. Run the test.
4. Collect the `BATCH` and `BLOCKED` lines per case into a table: case, i, n, heap.
5. Check the predictions (B2f). Encode them as assertions too, so a failure is visible.
6. Delete `$BASE/src/hbase-server/target/test-data` afterwards.

**B2f. Predictions** (stated before any run). Non-final batches are those not at the end of the written data.
- **U1–U3:**
  - Every non-final batch has `C ≤ heap < C + e`, with `n = ⌈C/e⌉`: 4, 16 and 64 respectively.
  - Heap per batch: about 0.263 MB for U1, about 1.05 MB for U2, about 4.2 MB for U3.
  - Only the final batch may be smaller.
  - `totalBufferUsed` in Phase A is in `[2C, 2(C + e))`: one batch queued plus one in the blocked reader. That is about 0.53 MB, 2.1 MB and 8.4 MB.
- **U4:** each batch has exactly 1 entry with heap ≈ 3.15 MB, more than C. This is the one-entry overshoot.
- **U5:** every non-final batch has n = 10 and heap ≈ 657 KB, well below C.
- **U6:** the first batch closes when `totalBufferUsed ≥ 1 MiB`, at 16 entries and about 1.05 MB, not at C = 4 MiB. Later batches are the same size because releases come after each `take`.

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| U1–U3 non-final batch heap in `[C, C+e)`, n = ⌈C/e⌉, scaling 1:4:16 | Claim holds at the operand level. |
| Any U1–U3 non-final batch with heap ≥ C + e or n > ⌈C/e⌉ | Claim wrong: the size check does not close the batch. |
| Batch heap the same across U1–U3 | Claim wrong: C is not what closes batches. Check which other exit fired (EOF flag, n = count cap). |
| Phase A `totalBufferUsed` ≈ 2C | Retention per WAL group is bounded by (queued + in-progress) × C, as traced. |
| Phase A `totalBufferUsed` keeps growing past 2(C+e) | Claim wrong: the reader keeps buffering past the batch cap. |
| U4 batches > C with 1 entry | Expected overshoot, confirming the one-entry bound. |
| U5 / U6 batches below C | The other exits work, and the instrument tells them apart from the size cap. |
| U5 / U6 batches still at C | The control did not work. Size-cap results are not attributable; recheck the configuration. |

**B2h. Controls.**
- U5 and U6 show which branch of line 226 fired.
- U4 bounds the overshoot.
- Writing all data before the reader starts rules out early "caught up" closes.
- No log roller means no EOF closes; check that `eof=false` on non-final batches.
- Releasing quota after each `take` keeps the global quota from stalling U1–U3.

### B3. Cluster tier

**B3a. Environment and build.**
- **Host:** one Linux host with ≥ 12 GiB free RAM and ≥ 20 GiB free local disk at `$BASE` (check with `df -h $BASE`). JDK 8.
- **Build:** in `$BASE/src`, run `mvn clean install -DskipTests -Dhadoop.profile=3.0`, then `mvn package assembly:single -DskipTests -Dhadoop.profile=3.0`. Untar `hbase-assembly/target/hbase-2.6.7-bin.tar.gz` to `$BASE/hbase`.
- **HDFS** (source cluster only): Hadoop 3.4.x binary (the pom's `hadoop-three.version` is 3.4.3) untarred to `$BASE/hadoop`.
  - `core-site.xml`: `fs.defaultFS=hdfs://localhost:9000`, `hadoop.tmp.dir=$BASE/hdfs/tmp`.
  - `hdfs-site.xml`: `dfs.replication=1`, `dfs.namenode.name.dir=$BASE/hdfs/nn`, `dfs.datanode.data.dir=$BASE/hdfs/dn`.
  - `HADOOP_HEAPSIZE_MAX=1g`. Logs go to `HADOOP_LOG_DIR=$BASE/logs/hdfs`.
  - HDFS is used so the open WAL is hflushed and the replication reader can read it; local-FS WALs do not support hflush.
- **Source HBase cluster** (pseudo-distributed): HMaster, one HRegionServer and an HBase-managed ZooKeeper on 2181. Conf dir `$BASE/conf-src`.
  - `hbase-site.xml`:

    | Key | Value |
    |---|---|
    | `hbase.cluster.distributed` | `true` |
    | `hbase.rootdir` | `hdfs://localhost:9000/hbase` |
    | `hbase.tmp.dir` | `$BASE/tmp-src` |
    | `hbase.zookeeper.property.dataDir` | `$BASE/zk-src` |
    | `hbase.zookeeper.property.clientPort` | `2181` |
    | `replication.total.buffer.quota` | `4294967296` (4 GiB, so it never binds in R1–R3) |
    | `hbase.regionserver.hlog.blocksize` | `2147483648` (rollsize = 0.5 × 2 GiB = 1 GiB per `AbstractFSWAL.java:494-495`, so WAL rolls rarely cut batches short) |
    | `hbase.hregion.memstore.mslab.enabled` | `false` (no chunk pool retaining heap after flush) |

  - `hbase-env.sh`:
    - `HBASE_HEAPSIZE=1g` (master);
    - `HBASE_REGIONSERVER_OPTS="-Xms4g -Xmx4g -XX:+UseG1GC"`;
    - `HBASE_LOG_DIR=$BASE/logs/src`, `HBASE_PID_DIR=$BASE/pids/src`, `HBASE_IDENT_STRING=src`, `HBASE_MANAGES_ZK=true`.
- **Peer HBase cluster** (standalone, local FS, used only as a sink that can be stopped): conf dir `$BASE/conf-peer`.
  - `hbase-site.xml`:

    | Key | Value |
    |---|---|
    | `hbase.cluster.distributed` | `false` |
    | `hbase.rootdir` | `file://$BASE/peer-root` |
    | `hbase.tmp.dir` | `$BASE/tmp-peer` |
    | `hbase.zookeeper.property.dataDir` | `$BASE/zk-peer` |
    | `hbase.zookeeper.property.clientPort` | `2182` |
    | `zookeeper.znode.parent` | `/hbase-peer` |
    | `hbase.master.port` | `26000` |
    | `hbase.master.info.port` | `26010` |
    | `hbase.unsafe.stream.capability.enforce` | `false` |

  - `hbase-env.sh`: `HBASE_HEAPSIZE=1g`, `HBASE_LOG_DIR=$BASE/logs/peer`, `HBASE_PID_DIR=$BASE/pids/peer`, `HBASE_IDENT_STRING=peer`.
  - Standalone mode moves the RS ports to random ports (`LocalHBaseCluster.java:131-155`).
- **Command shorthands:** `HS="env HBASE_CONF_DIR=$BASE/conf-src $BASE/hbase/bin/hbase"` and `HP="env HBASE_CONF_DIR=$BASE/conf-peer $BASE/hbase/bin/hbase"`.

**B3b. Knobs.**
- **C runs:** R1 = 33554432 (32 MiB), R2 = 67108864 (64 MiB, the default), R3 = 268435456 (256 MiB).
  - These span 8×. The predicted retention (B3f) is large against GC noise at R2/R3 and still fits a 4 GiB heap.
  - Each is set online per peer: `update_peer_config '1', CONFIG => {'replication.source.size.capacity' => '<C>'}`. This refreshes the source; the peer must be up at that moment.
  - Confirm in the source RS log: `grep 'replicationBatchSizeCapacity=<C>' $BASE/logs/src/*regionserver*.log`, which is the log line at `ReplicationSourceWALReader.java:112-115`.
- **Control R4:** C = 256 MiB, with `replication.total.buffer.quota=67108864` in `conf-src/hbase-site.xml`. This needs an RS restart (`$BASE/hbase/bin/hbase-daemon.sh --config $BASE/conf-src restart regionserver`) with the peer up.
- **Kept at default:** `replication.source.nb.batches` = 1, `replication.source.nb.capacity` = 25000. At 256 MiB / 65.7 KB ≈ 4100 entries per batch, the count cap does not bind.

**B3c. Workload.**
- Table on both clusters: `create 'TestTable', {NAME => 'info0', REPLICATION_SCOPE => 1}`. On the peer, leave out the scope.
- PerformanceEvaluation reuses an existing table that has one family and no presplit (`PerformanceEvaluation.java:369-417`).
- **Backlog write:** `$HS pe --nomapred --autoFlush=true --valueSize=65536 --rows=16384 --table=TestTable sequentialWrite 1`.
  - That is 16384 puts × 64 KiB = 1 GiB of WAL, one WAL entry of about 65.7 KB per put, because `autoFlush` sends one put per RPC.
  - The write happens **while the peer is disabled**, so the reader does not tail it in small "caught up" batches.
  - 1 GiB > 3 × 256 MiB + 3e, so even R3 fills every batch to C. That is the arithmetic showing the limit is reachable.
- **Stall:** the peer cluster is stopped, then the peer is enabled. The reader then reads the backlog in full batches; the shipper takes one batch and keeps retrying it (B3e steps 6–7).
- **Duration per run:** about 2–5 min to write, then a 2–3 min plateau, then drain.

**B3d. Observables and instruments.**
- **Buffer metric:** RS-wide `source.walReaderEditsBufferUsage`, which equals `totalBufferUsed`, set at `ReplicationSourceManager.java:1015`. Read it with `curl -s 'http://localhost:16030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=Replication' | grep -E '"source.walReaderEditsBufferUsage"|"source.1.sizeOfLogQueue"|"source.1.shippedBatches"'`, every 10 s.
- **Actual heap:**
  - Get the RS pid: `RSPID=$(cat $BASE/pids/src/hbase-src-regionserver.pid)`.
  - Flush the memstore first: `echo "flush 'TestTable'" | $HS shell -n`.
  - Then run `jcmd $RSPID GC.run`, wait 5 s, and run `jstat -gc $RSPID`.
  - Retained heap = S0U + S1U + EU + OU (KB) after the full GC.
  - Repeat 3× and take the median.
- **Secondary:** `jmap -histo:live $RSPID | grep -E ' \[B$|KeyValue$|WALEdit$|WALKeyImpl$'` for bytes held in `byte[]` and the count of KeyValue, WALEdit and WALKeyImpl objects. Optionally, take a heap dump (`jcmd $RSPID GC.heap_dump $BASE/dump.hprof`) and look at the retained size of `ReplicationSourceWALReader`, `ReplicationSourceShipper` and `LinkedBlockingQueue`. Delete the dump afterwards.
- **Not directly observable:** the size of an individual batch. It is inferred from the plateau ÷ (nb.batches + 2) and from the debug log line at `ReplicationSourceShipper.java:110` if DEBUG is enabled for that class.

**B3e. Procedure.**
1. Format and start HDFS:
   - `$BASE/hadoop/bin/hdfs namenode -format -nonInteractive`
   - `$BASE/hadoop/bin/hdfs --daemon start namenode`
   - `$BASE/hadoop/bin/hdfs --daemon start datanode`
2. Start both HBase clusters:
   - `HBASE_CONF_DIR=$BASE/conf-src $BASE/hbase/bin/start-hbase.sh`
   - `HBASE_CONF_DIR=$BASE/conf-peer $BASE/hbase/bin/start-hbase.sh`
   - Check `jps`: NameNode, DataNode, HQuorumPeer, two HMaster and one HRegionServer.
3. Create the tables and the peer:
   - `$HP shell`: `create 'TestTable', 'info0'`.
   - `$HS shell`: `create 'TestTable', {NAME=>'info0', REPLICATION_SCOPE=>1}` and `add_peer '1', CLUSTER_KEY => 'localhost:2182:/hbase-peer'`.
   - Smoke test: write 10 rows with `--rows=10`, then confirm `count 'TestTable'` on the peer is ≥ 10.
4. **For each run R1, R2, R3**, with the peer cluster up:
   1. `update_peer_config '1', CONFIG => {'replication.source.size.capacity' => '<C>'}`, then verify the log line (B3b).
   2. `disable_peer '1'`.
   3. Write the 1 GiB backlog with PE (B3c).
   4. `HBASE_CONF_DIR=$BASE/conf-peer $BASE/hbase/bin/stop-hbase.sh`.
   5. Flush, run GC and measure **H1** (heap with the backlog in the WAL, reader idle) and metric **M1**.
   6. `enable_peer '1'`.
   7. Sample the metric every 10 s until three consecutive readings agree within 1%. That is the plateau **M2**.
   8. Flush, run GC and measure **H2**. Take `jmap -histo:live`.
   9. Start the peer cluster again and wait until the metric is 0 and `source.1.sizeOfLogQueue` ≤ 1 (drained).
   10. Flush, run GC and measure **H3**.
5. **Run R4:** set the quota in `conf-src/hbase-site.xml` and restart the RS (peer up). Then repeat step 4 with C = 256 MiB.
6. **Cleanup:**
   - Stop both HBase clusters with `stop-hbase.sh` and their conf dirs.
   - Stop HDFS: `hdfs --daemon stop datanode`, then `hdfs --daemon stop namenode`.
   - `jps` must show no HMaster, HRegionServer, HQuorumPeer, NameNode or DataNode left by this run.
   - `rm -rf $BASE` (or keep only the logs).

**B3f. Predictions** (stated before any run; nb.batches = 1, so k = 3 batches; e ≈ 65.7 KB).

| Run | C | M1 | M2 plateau | H2 − H1 (heap after full GC) | H3 − H1 |
|---|---|---|---|---|---|
| R1 | 32 MiB | 0 | in [3C, 3(C+e)) ≈ 96–96.2 MiB | ≈ M2 ± 15% (≈ 82–110 MiB) | ≈ 0 (± 20 MiB) |
| R2 | 64 MiB | 0 | ≈ 192 MiB | ≈ 163–221 MiB | ≈ 0 |
| R3 | 256 MiB | 0 | ≈ 768 MiB | ≈ 653–883 MiB | ≈ 0 |
| R4 (quota 64 MiB) | 256 MiB | 0 | ≈ 64 MiB (+ ≤ 1 entry), **not** 768 MiB | ≈ 54–74 MiB | ≈ 0 |

- From R1 to R3, the slope of the plateau against C should be about 3, and H2 − H1 should be about 3 × C.
- The plateau should not depend on the backlog: a second 1 GiB write during the R2 stall should leave M2 unchanged.

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| M2 ≈ 3C and H2 − H1 ≈ M2 for R1–R3, slope ≈ 3 | Claim confirmed: batch size cap × (nb.batches + 2) bounds this buffer's real heap. |
| M2 in R2 grows when more backlog is written during the stall | Claim wrong: retention is not bounded by C. |
| M2 roughly equal across R1–R3 | Claim wrong for C. Check whether another exit (EOF, count, quota) closed batches; check the log line confirmed C. |
| M2 ≈ 3C but H2 − H1 ≫ M2 (for example > 1.5×) | The cap governs the estimate but not real usage: the estimate undercounts. The claim fails for actual heap. |
| M2 ≈ 2C | The shipper is not holding a batch (for example a partial first batch). Check that the peer was disabled during the write. The bound holds, but the k used here was wrong. |
| R4 plateau ≈ 64 MiB while R3 ≈ 768 MiB | The control works: the instrument tracks whichever cap binds. |
| R4 plateau ≈ 768 MiB | Control failed: quota not applied. R1–R3 interpretation is unaffected, but recheck the setup. |
| H1 − H0 large, where H0 is before the write | Memstore or other heap is not flushed. Fix the baseline before interpreting H2. |

**B3h. Controls.**
- H1 (backlog written, reader idle) and H3 (drained) bracket H2, which separates retained replication batches from memstore, block cache and WAL-writer state.
- R4 switches the binding cap to the total quota.
- The peer is disabled during the write, which forces full batches.
- The log line confirms the C that is in effect.
- `jmap -histo` counts of KeyValue and WALKeyImpl should be about 3 × ⌈C/e⌉ in excess at H2.
- MSLAB off and a flush before every GC remove memstore heap.

**B4. Risks and cleanup.**
- **Disk:**
  - Unit tier: about 32 MiB of WAL per case in MiniDFS under `target/test-data`.
  - Cluster tier: per run, 1 GiB of WAL plus about 1 GiB of HFiles plus compactions, about 3–4 GiB in total on HDFS; the peer gets about 4 GiB of HFiles on local FS. Everything stays under `$BASE` on local disk, never on shared storage.
  - Watch `df -h $BASE`.
- **Memory:** about 4 GiB RS, 1 GiB master, 1 GiB peer, 1 GiB NN, 1 GiB DN, plus ZK and PE. Keep ≥ 12 GiB free.
- **Ports:** 2181, 2182, 9000, 9864–9870, 16000/16010/16020/16030, 26000/26010, plus random standalone ports. Check `ss -ltn` first.
- **Leftover processes:** while the peer is stopped, the source logs connection retries, which is harmless. After the runs, stop the peer and source HBase clusters and then HDFS, and confirm with `jps` that no HMaster, HRegionServer, HQuorumPeer, NameNode or DataNode remains. Kill any surefire fork left by the unit tier.
- **Files:** remove `$BASE` (including any heap dump, which can be up to 4 GiB) after copying logs out.

## C. Sources read

- hbase-server/src/main/java/org/apache/hadoop/hbase/replication/regionserver/ReplicationSourceWALReader.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/replication/regionserver/WALEntryBatch.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/replication/regionserver/SerialReplicationSourceWALReader.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/replication/regionserver/ReplicationSourceManager.java (lines 160-230, 310-340, 795-850, 955-1035)
- hbase-server/src/main/java/org/apache/hadoop/hbase/replication/regionserver/ReplicationSourceShipper.java (lines 60-260, 355-375)
- hbase-server/src/main/java/org/apache/hadoop/hbase/replication/regionserver/ReplicationSource.java (lines 199, 320, 340-415, 440-475, 790-810)
- hbase-server/src/main/java/org/apache/hadoop/hbase/replication/regionserver/PeerProcedureHandlerImpl.java (lines 100-165)
- hbase-server/src/main/java/org/apache/hadoop/hbase/replication/regionserver/Replication.java (lines 265-285)
- hbase-server/src/main/java/org/apache/hadoop/hbase/replication/regionserver/HBaseInterClusterReplicationEndpoint.java (grep and lines 510-530)
- hbase-server/src/main/java/org/apache/hadoop/hbase/replication/regionserver/RegionReplicaReplicationEndpoint.java (lines 205-215)
- hbase-server/src/main/java/org/apache/hadoop/hbase/replication/regionserver/ReplicationThrottler.java (grep)
- hbase-server/src/main/java/org/apache/hadoop/hbase/replication/regionserver/MetricsSource.java (grep)
- hbase-server/src/main/java/org/apache/hadoop/hbase/replication/WALEntryFilter.java (grep)
- hbase-server/src/main/java/org/apache/hadoop/hbase/wal/WALEdit.java (lines 288-300)
- hbase-server/src/main/java/org/apache/hadoop/hbase/wal/WALKeyImpl.java (lines 609-617)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/wal/AbstractFSWAL.java (grep, lines 147, 494-498)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/wal/WALUtil.java (grep)
- hbase-server/src/main/java/org/apache/hadoop/hbase/LocalHBaseCluster.java (grep)
- hbase-common/src/main/java/org/apache/hadoop/hbase/HConstants.java (lines 1015-1040)
- hbase-common/src/main/resources/hbase-default.xml (grep)
- hbase-hadoop-compat/src/main/java/org/apache/hadoop/hbase/replication/regionserver/MetricsReplicationGlobalSourceSource.java (grep)
- hbase-hadoop-compat/src/main/java/org/apache/hadoop/hbase/replication/regionserver/MetricsReplicationSourceSource.java (grep)
- hbase-hadoop-compat/src/main/java/org/apache/hadoop/hbase/replication/regionserver/MetricsReplicationSource.java (grep)
- hbase-server/src/test/java/org/apache/hadoop/hbase/replication/regionserver/TestBasicWALEntryStream.java (lines 81-102, 290-375, grep)
- hbase-server/src/test/java/org/apache/hadoop/hbase/replication/regionserver/TestBasicWALEntryStreamFSHLog.java
- hbase-server/src/test/java/org/apache/hadoop/hbase/replication/regionserver/WALEntryStreamTestBase.java (lines 50-210)
- hbase-server/src/test/java/... (grep for the key across tests)
- hbase-mapreduce/src/test/java/org/apache/hadoop/hbase/PerformanceEvaluation.java (grep, lines 360-420)
- hbase-shell/src/main/ruby/shell/commands/ (listing; update_peer_config.rb grep)
- conf/hbase-env.sh (grep)
- pom.xml (grep: hadoop-three.version, surefire settings)
- RELEASENOTES.md (HBASE-17314 entry), CHANGES.md (grep)
- https://hbase.apache.org/book.html (fetched; replication chapter not reached in the portions read; nothing relied on)

## D. Stage-4 feedback

none yet

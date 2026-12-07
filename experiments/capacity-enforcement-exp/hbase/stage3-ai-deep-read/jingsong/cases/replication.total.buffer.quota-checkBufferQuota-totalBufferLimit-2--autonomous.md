# replication.total.buffer.quota — verification solution  <!-- file: cases/replication.total.buffer.quota-checkBufferQuota-totalBufferLimit--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | [`ReplicationSourceWALReader.java:279`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/replication/regionserver/ReplicationSourceWALReader.java#L279), in `ReplicationSourceWALReader.checkBufferQuota()`. The if calls the helper `ReplicationSourceManager.checkBufferQuota(String peerId)`, whose comparison is [`ReplicationSourceManager.java:1027`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/replication/regionserver/ReplicationSourceManager.java#L1027) (`totalBufferUsed.get() > totalBufferLimit`). The limit-side operand named in the file name is `totalBufferLimit` from that helper; the if at line 279 has no limit operand of its own. |
| Pinned source | `rel/2.6.7` |
| Session / date | autonomous agent, 2026-12-07 |
| Estimate | `positive`. Each RegionServer has one shared counter of the heap-size estimate of WAL entries that replication sources have read but not yet shipped. Every reader checks it before it reads more WAL, so the buffered entries (a heap object, roughly 1.0 to 1.3 times the estimate) stop at about `replication.total.buffer.quota`. The overshoot is at most about one WAL entry per reader thread. |
| Ground | — |

## A. Constraint trace

**A1. The constraint.**
- **Name:** `replication.total.buffer.quota`. **Kind:** configuration key.
- **Declared:** as `HConstants.REPLICATION_SOURCE_TOTAL_BUFFER_KEY` at [`HConstants.java:1028`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-common/src/main/java/org/apache/hadoop/hbase/HConstants.java#L1028). The default is `REPLICATION_SOURCE_TOTAL_BUFFER_DFAULT = 256 * 1024 * 1024` at [`HConstants.java:1030`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-common/src/main/java/org/apache/hadoop/hbase/HConstants.java#L1030). Its javadoc (`HConstants.java:1023-1027`) says "Max total size of buffered entries in all replication peers. It will prevent server getting OOM if there are many peers."
- **Unit and default:** bytes, 268435456 (256 MiB). The key has no entry in `hbase-common/src/main/resources/hbase-default.xml` (grep finds none). The Java constant is therefore the only default, and nothing overrides it unless a site file sets the key.
- **Where it is read:** once, in the `ReplicationSourceManager` constructor, `conf.getLong(...)` into the `final long totalBufferLimit` (`ReplicationSourceManager.java:167`, `:224-225`). Each RegionServer creates one `ReplicationSourceManager`, in `Replication.initialize` (`Replication.java:131`). All of that RS's replication sources share it: normal peers, recovered queues, and the hbase:meta catalog source (`ReplicationSourceManager.java:933`, `crs.init(conf, fs, this, ...)`).
- **How to set it:** `hbase-site.xml` on the RegionServer, or `-D` in `HBASE_REGIONSERVER_OPTS`. A change needs a RegionServer restart. The field is `final`, and `Replication.onConfigurationChange` (`Replication.java:273-275`) only stores the new `Configuration`, so `update_config` has no effect on it.
- **Other sources involved:** the per-reader batch limits `replication.source.size.capacity` (default 64 MiB, `ReplicationSourceWALReader.java:101`), `replication.source.nb.capacity` (25000, `:102`) and `replication.source.nb.batches` (queue capacity, default 1, `:105`, `:110`). These bound each reader independently. The total quota is what bounds the sum over readers.

**A2. What it caps.** It caps RegionServer heap held by the replication source side: the `WAL.Entry` objects (`WALKeyImpl` + `WALEdit` + `KeyValue`s) that `ReplicationSourceWALReader` threads have decoded from WAL files and put in `WALEntryBatch`es, waiting in `entryBatchQueue` or held by a `ReplicationSourceShipper`, until the endpoint acknowledges them. The compared quantity is `ReplicationSourceManager.totalBufferUsed`, an `AtomicLong` (`ReplicationSourceManager.java:165`). It holds the sum over all unshipped entries of `WALEntryBatch.getEntrySizeExcludeBulkLoad(entry) = edit.heapSize() + key.estimatedSerializedSizeOf()` (`WALEntryBatch.java:179-183`). `WALEdit.heapSize()` is the sum of `Cell.heapSize()` (`WALEdit.java:288-294`). For WAL-decoded cells that is `KeyValue.heapSize()` = aligned object overhead + `sizeOfByteArray(length)` (`KeyValue.java:2235-2242`). The cells come from `KeyValueCodecWithTags.KeyValueDecoder`, which allocates one `byte[]` per cell (`WALCellCodec.java:405-408`, `KeyValueCodecWithTags.java:75-77`). So the counter tracks real heap closely for cell payload. It undercounts the key object graph (`estimatedSerializedSizeOf`, `WALKeyImpl.java:609-633`, counts serialized bytes, not object headers or `TreeMap`/`ArrayList` overhead). The counter is exported as gauge `source.walReaderEditsBufferUsage` (`MetricsReplicationGlobalSourceSource.java:25`, set at `ReplicationSourceManager.java:1015`) in JMX bean `Hadoop:service=HBase,name=RegionServer,sub=Replication` (`MetricsReplicationSource.java:32-42`).

**A3. Mechanism.**
1. Reader loop: `ReplicationSourceWALReader.run()` (`ReplicationSourceWALReader.java:136-208`). On every pass, before it touches the WAL stream, the reader calls `checkBufferQuota()` (`:149`).
2. **The check:** [`ReplicationSourceWALReader.java:279`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/replication/regionserver/ReplicationSourceWALReader.java#L279) `if (!this.getSourceManager().checkBufferQuota(this.source.getPeerId()))`. It delegates to [`ReplicationSourceManager.java:1027`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/replication/regionserver/ReplicationSourceManager.java#L1027) `if (totalBufferUsed.get() > totalBufferLimit)`.
   - **Over the limit:** the helper logs WARN `peer=<id>, can't read more edits from WAL as buffer usage <n>B exceeds limit <q>B` (`:1028-1029`) and returns false. The reader sleeps `replication.source.sleepforretries` (default 1000 ms, `ReplicationSourceWALReader.java:107`, `:280`), returns false, and `run()` does `continue` (`:150`). No WAL entry is read, so no new heap is taken. The reader polls again after the sleep.
   - **Not over the limit:** the reader proceeds to `entryStream.hasNext()` and `readWALEntries` (`:153`, `:178`).
3. Acquire: `readWALEntries` (`:238-264`) calls `addEntryToBatch` for each entry that passes the filter (`:246`). It adds the entry to the batch (`:221`), then `acquireWALEntryBufferQuota` (`:223`). That calls `WALEntryBatch.incrementUsedBufferSize` (`WALEntryBatch.java:161-165`) and `acquireBufferQuota` (`ReplicationSourceManager.java:990-996`): `totalBufferUsed += size`, and it returns `newBufferUsed >= totalBufferLimit`. If true, `addEntryToBatch` returns true (`ReplicationSourceWALReader.java:226`) and the batch is closed. The reader then blocks on `entryBatchQueue.put` (`:183`) and, on its next loop pass, hits the check at line 279. The entry that crosses the limit is kept, not dropped.
4. Release: after the endpoint acknowledges a batch, `ReplicationSourceShipper.shipEdits` calls `source.postShipEdits(entries, entryBatch.getUsedBufferSize())` (`ReplicationSourceShipper.java:198`). That calls `manager.releaseBufferQuota` (`ReplicationSource.java:802-808`). Release also happens on a failed enqueue (`ReplicationSourceWALReader.java:186-192`, the HBASE-27778 fix) and on shutdown of a shipper, for queued batches (`ReplicationSourceShipper.java:360-367`). A batch held by a shipper whose endpoint keeps failing stays counted. This is what lets the counter fill when the peer is slow or down.
5. **Overshoot bound:**
   - The check uses `>` and the acquire uses `>=`. Each reader thread can be mid-batch when the counter crosses the limit. Each such reader adds at most one more entry (its own `acquire` returns true at once), and a reader that sees exactly `used == limit` can add one more.
   - So `used < Q + 2·R·e_max`, and in practice about `Q + R·e_max`. Here R is the number of reader threads (peers × WAL groups, plus recovered queues) and e_max is the largest single WAL entry.
   - A WAL entry is one region mini-batch: all cells of one multi-put to one region, up to `hbase.regionserver.minibatch.size` 20000 ops (`HRegion.java:250-251`). It is bounded only by the client request size (`hbase.ipc.max.request.size`, 256 MiB, `RpcServer.java:181`, `:196`). So e_max can be MBs (for a 2 MiB `BufferedMutator` flush, about 2 MiB) and in extreme cases hundreds of MBs.
6. **Bypasses:**
   - Bulk-load HFile bytes are excluded from the quota (`getEntrySizeExcludeBulkLoad`). They are on-disk files, not heap.
   - `SerialReplicationSourceWALReader` inherits `run()` and calls `addEntryToBatch` (`SerialReplicationSourceWALReader.java:107`), so it is gated the same way.
   - Peer-disabled readers do not read at all (`ReplicationSourceWALReader.java:142-145`).

**A4. Other consumers.** Heap outside this counter:
- RS heap generally: memstores (`hbase.regionserver.global.memstore.size`), block cache, RPC call queues (`hbase.ipc.server.max.callqueue.size`).
- `HBaseInterClusterReplicationEndpoint`: on each send attempt, the shipper builds the `ReplicateWALEntryRequest` and cell block for a batch (`HBaseInterClusterReplicationEndpoint.java:639`, `ReplicationProtbufUtil.replicateWALEntry`). That is up to one more batch-sized serialized copy per shipper thread, transient and not counted, with up to `replication.source.maxthreads` parallel sub-batches (`:180`).
- `WALKeyImpl` object overhead beyond `estimatedSerializedSizeOf`.
- The peer cluster's `ReplicationSink`.
- Disk: WAL files under `oldWALs` retained until shipped. This quota does not govern them, and they grow while replication is stalled.
- The RS log: while capped, each reader writes one WARN line per `sleepforretries` (about R lines per second).

**A5. Evidence beyond the source.**
- `RELEASENOTES.md:7724-7726`: [HBASE-17314](https://issues.apache.org/jira/browse/HBASE-17314) "Limit total buffered size for all replication sources". It adds `replication.total.buffer.quota` "to prevent server getting OOM if there are many peers", default 256MB.
- `CHANGES.md:1330`: [HBASE-27778](https://issues.apache.org/jira/browse/HBASE-27778) "Incorrect ReplicationSourceWALReader.totalBufferUsed may cause replication hang up" (the release-on-failure path).
- `CHANGES.md:5952`: [HBASE-15995](https://issues.apache.org/jira/browse/HBASE-15995), which split WAL reading from shipping.
- Existing tests:
  - `hbase-server/src/test/java/org/apache/hadoop/hbase/replication/regionserver/TestGlobalReplicationThrottler.java`. With a 200 B quota and 3 peers it asserts `getTotalBufferUsed() <= quota*(numOfPeer+1)` (lines 136-146). This agrees with the per-reader one-entry overshoot.
  - `TestBasicWALEntryStream.java:835-836`, which checks the counter equals the sum of entry sizes.
- I did not consult the HBase reference guide or JIRA pages beyond the links recorded in the tree.

## B. Verification solution

**B1. Claim under test.** On one RegionServer, with replication shipping stalled and readers able to buffer more than Q bytes in total, the buffered unshipped WAL entries stop growing once `totalBufferUsed` reaches `replication.total.buffer.quota` = Q:
- **Unit tier:** the plateau is in `[Q, Q + 2·R·e_max]`.
- **Cluster tier:** live RS heap held by those entries tracks Q, not demand.

With Q above demand, the same workload buffers all of it. The claim is wrong if the capped plateau tracks demand, or if it exceeds `Q + 2·R·e_max` (unit) or about `1.5·(Q + R·e_max)` live heap (cluster).

### B2. Unit tier

**B2a. Environment and build.**
- Linux, JDK 8, Maven ≥ 3.5.
- Copy the source to local disk; do not build in the shared copy: `mkdir -p /mydata/o106 && rsync -a ~/hbase-2.6.7/ /mydata/o106/hbase-src/`. Check `df -h /mydata` shows at least 15 GB free.
- Build: `cd /mydata/o106/hbase-src && mvn -pl hbase-server -am install -DskipTests -Dhadoop.profile=3.0`.
- New test file: `hbase-server/src/test/java/org/apache/hadoop/hbase/replication/regionserver/TestReplicationTotalBufferQuotaCap.java`. It goes in this package to reach package-private `WALEntryBatch.getEntrySizeExcludeBulkLoad`. Use JUnit 5, like `TestGlobalReplicationThrottler`: `@Tag(ReplicationTests.TAG) @Tag(LargeTests.TAG)`.
- JVM: the surefire default (`-Xmx2200m`, `pom.xml:728`) is enough. Peak demand is about 82 MiB of counted bytes.

**B2b. Knobs.**
- `replication.total.buffer.quota` Q, set in the test `Configuration` before `startMiniCluster`. It is read once per RS, so each Q value gets its own mini cluster (one test method per value):
  - Q = 8 MiB (8388608), well below demand;
  - Q = 32 MiB (33554432), a second capped point to show the plateau moves with Q;
  - Q = 1 GiB (1073741824), above demand: the positive control and demand measurement.
- Held fixed so that only the total quota can bind:
  - `replication.source.nb.batches=1000` and `replication.source.size.capacity=1048576`. The per-reader structural cap is then about 1002 MiB, far above the per-peer data.
  - `replication.source.sleepforretries=100` and `replication.source.maxretriesmultiplier=10`, for faster polling.

**B2c. Workload.**
- One mini cluster, one RS (`startMiniCluster(1)`). Table `quota_t`, one region, family `f` with `REPLICATION_SCOPE_GLOBAL`.
- Four peers `p1`..`p4`, each `ReplicationPeerConfig.newBuilder().setReplicationEndpointImpl(BlockingEndpoint.class.getName()).build()`. A non-`HBaseReplicationEndpoint` needs no cluster key (`ReplicationPeerManager.java:296-303`). So R = 4 readers (one WAL group each). Each peer re-reads the same WAL and decodes its own copy of every entry.
- `BlockingEndpoint extends BaseReplicationEndpoint`, a nested public static class modelled on `DummyReplicationEndpoint`:
  - `getPeerUUID()` returns a fixed random UUID; `start()`/`stop()` call `startAsync()`/`stopAsync()`; `doStart()`/`doStop()` call `notifyStarted()`/`notifyStopped()`.
  - `replicate(ctx)`: for every entry, update the static `MAX_ENTRY = max(MAX_ENTRY, WALEntryBatch.getEntrySizeExcludeBulkLoad(e))`. While static `BLOCK` is true, sleep 100 ms and return false, so the shipper keeps the batch and retries (`ReplicationSourceShipper.java:178-183`). When `BLOCK` is false, add the batch's entry count and summed entry sizes to static per-peer maps keyed by `ctx.getPeerId()`, and return true.
- Load, after all four peers are added: 16384 single `Put`s, `table.put(put)` one at a time, so each WAL entry holds one cell. Row `String.format("row-%08d", i)`, column `f:q`, 1024-byte value.
- Arithmetic:
  - KeyValue length is 8 + 26 key + 1024 + 2 tag-length = 1060 B, so `KeyValue.heapSize` is about 40 + 1080 = 1120 B.
  - `WALEdit` list overhead is about 40 B. `WALKeyImpl.estimatedSerializedSizeOf` is about 32 (region) + about 7 (table) + 16 (one cluster id added by `ClusterMarkingEntryFilter` before accounting) + 16 (nonces) + 5 (scope) + 16 = about 92 B.
  - So e ≈ 1.25 KB and demand D ≈ 4 × 16384 × 1.25 KB ≈ 82 MiB (±10%). That is above 8 and 32 MiB and below 1 GiB.

**B2d. Observables and instruments.**
- The operand: `ReplicationSourceManager.getTotalBufferUsed()`, from `((Replication) util.getMiniHBaseCluster().getRegionServer(0).getReplicationSourceService()).getReplicationManager()`.
  - A sampler thread reads it every 5 ms and keeps `peak`. Every 500 ms it logs `t, used`.
  - The plateau `P` is the value once `used` has not changed for 10 s.
- Cross-check: `manager.getGlobalMetrics().getWALReaderEditsBufferBytes()` should equal `used`.
- `D_exact`: the sum of shipped entry sizes over all peers after release. `e_max` = `MAX_ENTRY`.
- Count of WARN lines "can't read more edits from WAL" in the test output (`target/surefire-reports/*-output.txt`).
- Secondary and coarse: `MemoryMXBean.getHeapMemoryUsage().getUsed()` after `System.gc()`, at baseline and at plateau.
- Not observable directly: per-object real heap. The unit tier tests the counter, not bytes.

**B2e. Procedure.** One test method per Q (`testQ8m`, `testQ32m`, `testQ1g`), each calling `run(long q)`:
1. Build `conf` with the B2b keys and `conf.setLong(HConstants.REPLICATION_SOURCE_TOTAL_BUFFER_KEY, q)`. Then `util = new HBaseTestingUtility(conf); util.startMiniCluster(1)`.
2. Create the table (single region). Add peers `p1`..`p4`. Wait until `manager.getSources().size()==4`. A newly added source enqueues the current WAL from position 0 (`ReplicationSourceManager.java:346-361`), so no load is missed.
3. Start the sampler. `BLOCK=true`. Write the 16384 Puts.
4. Wait for the plateau (no change for 10 s, timeout 180 s). Record `P`, `peak`, the WARN count, and the heap used after `System.gc()`.
5. Set `BLOCK=false`. Wait (timeout 300 s) until every peer has shipped 16384 entries and `getTotalBufferUsed()==0`. Record `D_exact` and `e_max`.
6. Log `RESULT q=<q> R=4 peak=<> plateau=<> D=<> emax=<> warns=<>`. Assert per B2f. Then `util.shutdownMiniCluster()`.

Run each one with `mvn -pl hbase-server test -Dtest=TestReplicationTotalBufferQuotaCap#testQ8m -Dhadoop.profile=3.0`, then `#testQ32m`, then `#testQ1g`. If surefire's group filter selects zero tests, add `-PrunAllTests`.

**B2f. Predictions** (stated before any run; e_max ≈ 1.3 KB, so `2·R·e_max` ≈ 10 KB):

| Q | plateau P | peak | WARN lines | after release |
|---|---|---|---|---|
| 8 MiB | 8388608 ≤ P ≤ 8388608 + 2·4·e_max (≈ 8.40 MB) | same bound | > 0, growing while capped | used → 0; each peer shipped 16384 entries |
| 32 MiB | 33554432 ≤ P ≤ 33554432 + 8·e_max | same bound | > 0 | same |
| 1 GiB | P = D_exact exactly (≈ 82 MiB ±10%) | = D_exact | 0 | same |

- In addition, `P(8 MiB) < P(32 MiB) < P(1 GiB)`.
- Heap after `gc` minus baseline, coarse: about 10 MB (8 MiB run), about 40 MB (32 MiB run), about 90–110 MB (1 GiB run).

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| Capped runs plateau within `[Q, Q+2·R·e_max]`; the 1 GiB run reaches `D_exact` | Claim confirmed: the check stops reading at Q, and the same workload fills to demand when Q does not bind |
| A capped run's P ≫ Q + 2·R·e_max (e.g. tens of MB in the 8 MiB run) | Claim wrong: some path acquires without the check, or the check is ineffective |
| P about equal in all three runs (≈ D) | Claim wrong: usage does not follow the knob |
| 1 GiB run's P < D_exact | Workload did not reach demand (shipping not stalled, or readers stopped early): not confirmed. Check `BLOCK` and the reader states |
| Capped P < Q, with no WARN lines | Limit never reached (D smaller than expected): not confirmed. Raise rows |
| After release, used ≠ 0 or entries missing | Accounting leak or lost data (a separate finding; it would also make later capping fire early) |

**B2h. Controls.**
- The 1 GiB run is the positive control: same workload and same stall, with only Q changed.
- The `nb.batches`/`size.capacity` settings keep the per-reader caps out of the way, so a plateau below D can only come from the total quota.
- `D_exact` is measured from the shipped entries, not assumed.
- The gauge cross-check shows the counter that is read is the one compared.
- After release, used drops to 0 and all entries ship, so the stall is the only reason entries were held.

### B3. Cluster tier

**B3a. Environment and build.**
- **Host:** one Linux host, ≥ 8 GB free RAM, ≥ 20 GB free local disk at `BASE=/mydata/o106` (check with `df -h`). JDK 8 (or 11).
- **Build:** `cd $BASE/hbase-src && mvn clean install -DskipTests -Dhadoop.profile=3.0 && mvn package assembly:single -DskipTests -Dhadoop.profile=3.0`, then `tar xzf hbase-assembly/target/hbase-2.6.7-bin.tar.gz -C $BASE && mv $BASE/hbase-2.6.7 $BASE/hbase`.
- **HDFS:** Hadoop 3.4.3, the version in `pom.xml:551`, from the Apache binary tarball, unpacked to `$BASE/hadoop`. HDFS is used so the WAL being written can be tailed through the normal `asyncfs` provider.
  - `core-site.xml`: `fs.defaultFS=hdfs://localhost:9000`, `hadoop.tmp.dir=$BASE/hdfs/tmp`.
  - `hdfs-site.xml`: `dfs.replication=1`, `dfs.namenode.name.dir=file://$BASE/hdfs/nn`, `dfs.datanode.data.dir=file://$BASE/hdfs/dn`.
  - `HADOOP_LOG_DIR=$BASE/logs-hdfs`, `HADOOP_PID_DIR=$BASE/pids-hdfs`.
- **Source cluster**, conf dir `$BASE/conf-src` (a copy of `$BASE/hbase/conf`):
  - `hbase-site.xml`:
    - `hbase.cluster.distributed=true`, `hbase.rootdir=hdfs://localhost:9000/hbase-src`, `hbase.tmp.dir=$BASE/tmp-src`;
    - `hbase.zookeeper.quorum=localhost`, `hbase.zookeeper.property.clientPort=2181`, `hbase.zookeeper.property.dataDir=$BASE/zk`;
    - `dfs.replication=1`;
    - `replication.source.nb.batches=10`, so each reader can buffer all of its data and only the total quota binds;
    - `replication.source.maxretriesmultiplier=10`;
    - `replication.total.buffer.quota=<Q>` per run (B3b).
  - `hbase-env.sh`: `JAVA_HOME=...`, `HBASE_HEAPSIZE=1G`, `HBASE_REGIONSERVER_OPTS="$HBASE_REGIONSERVER_OPTS -Xms4g -Xmx4g"` (check with `jcmd <rs> VM.flags | grep MaxHeapSize`), `HBASE_MANAGES_ZK=true`, `HBASE_LOG_DIR=$BASE/logs-src`, `HBASE_PID_DIR=$BASE/pids-src`. Daemons: HQuorumPeer, HMaster, HRegionServer.
- **Sink cluster**, conf dir `$BASE/conf-sink`:
  - `hbase-site.xml`: `hbase.cluster.distributed=true`, `hbase.rootdir=hdfs://localhost:9000/hbase-sink`, `zookeeper.znode.parent=/hbase-sink`, `hbase.zookeeper.quorum=localhost`, `hbase.zookeeper.property.clientPort=2181`, `hbase.master.port=16100`, `hbase.master.info.port=16110`, `hbase.regionserver.port=16120`, `hbase.regionserver.info.port=16130`, `hbase.tmp.dir=$BASE/tmp-sink`, `dfs.replication=1`.
  - `hbase-env.sh`: `HBASE_MANAGES_ZK=false`, `HBASE_HEAPSIZE=1G`, `HBASE_LOG_DIR=$BASE/logs-sink`, `HBASE_PID_DIR=$BASE/pids-sink`. Daemons: HMaster, HRegionServer.
  - The sink only provides a reachable peer whose `TestTable` is missing, so shipping stalls by retrying.
- **Daemons:** start each with `hbase-daemon.sh --config <dir> start <daemon>` (no ssh to localhost).

**B3b. Knobs.** `replication.total.buffer.quota` in `$BASE/conf-src/hbase-site.xml`:
- Q = 64 MiB (67108864);
- Q unset, i.e. the default 256 MiB (268435456);
- Q = 2 GiB (2147483648), above demand: the positive control.

Each change needs a source RegionServer restart: `hbase-daemon.sh --config $BASE/conf-src restart regionserver`. Verify after restart with `grep "replicationBatchSizeCapacity" $BASE/logs-src/*regionserver*.log`, and in `status 'replication'`, or with the stats line `WAL Edits Buffer Used=...B, Limit=<Q>B` (`ReplicationSourceManager.java:850-851`). That line is printed every `replication.stats.thread.period.seconds`; set it to 30 in `hbase-site.xml` to see it sooner.

**B3c. Workload.**
- Four peers on the source, `add_peer '1'..'4', CLUSTER_KEY => "localhost:2181:/hbase-sink"`, so R = 4 readers on one RS (default single WAL group).
- Table `TestTable` pre-created on the source only: `create 'TestTable', {NAME => 'info0', REPLICATION_SCOPE => 1}`. `PerformanceEvaluation.checkTable` keeps an existing table whose family count, splits, policy and replicas match (`PerformanceEvaluation.java:354-381`).
- Writes: `$BASE/hbase/bin/hbase --config $BASE/conf-src pe --nomapred --rows=150000 --valueSize=1000 --autoFlush=false sequentialWrite 1`.
  - Rows are 26 B with column `info0:0`, so KeyValue length is 8 + 44 + 1000 + 2 = 1054 B and heap is about 1112 B per cell.
  - `BufferedMutator` flushes about 2 MiB (`hbase.client.write.buffer` 2097152, `ConnectionConfiguration.java:41`), so a WAL entry is about 1900 cells, and e_max ≈ 2.2 MB.
  - Counted bytes per peer W ≈ 150000 × 1112 ≈ 167 MB. Demand D ≈ 4 × 167 ≈ 667 MB, which exceeds 64 MiB and 256 MiB and is under 2 GiB.
  - The per-reader structural cap is (10+2) batches × 64 MiB = 768 MiB > W, so it does not bind.
- Shipping stall: the sink lacks `TestTable`. Sink RPCs fail with a remote `TableNotFoundException`, and with `hbase.replication.drop.on.deleted.table=false` (the default, `HBaseInterClusterReplicationEndpoint.java:190`) `replicate()` retries indefinitely (`:530-588`), keeping the batch counted. The same behaviour is relied on by `TestReplicationStuckWithDroppedTable`.
- Duration: about 1–3 min of writes, then 1–2 min to plateau.

**B3d. Observables and instruments.**
- **Operand:** gauge `source.walReaderEditsBufferUsage` from `curl -s 'http://localhost:16030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=Replication'`, sampled every 2 s into `$BASE/run-<Q>/gauge.csv`. Plateau P = the value unchanged over 30 s.
- **Actual resource:** RS live heap, with `RS=$(cat $BASE/pids-src/hbase-*-regionserver.pid)`.
  - (a) `jcmd $RS GC.run; sleep 3; jstat -gc $RS`. Used heap H = S0U+S1U+EU+OU (KB).
  - (b) `jcmd $RS GC.class_histogram > hist.txt` (live objects). Record the instance count and bytes of `org.apache.hadoop.hbase.KeyValue` (WAL-decoded cells are exactly this class; memstore cells after the flush below are gone, and MSLAB cells are other classes), `org.apache.hadoop.hbase.wal.WALKeyImpl`, `org.apache.hadoop.hbase.wal.WALEdit`, and `[B`.
  - Baseline B0 = H after peers are added, before writes.
- Count of RS-log WARN lines `can't read more edits from WAL as buffer usage`.
- Sink row count after release.
- **Not observable directly:** which `byte[]`s belong to replication versus other RS structures. The `KeyValue` instance count stands in for that.

**B3e. Procedure.**
1. Start HDFS:
   ```
   $BASE/hadoop/bin/hdfs namenode -format -nonInteractive
   $BASE/hadoop/bin/hdfs --daemon start namenode
   $BASE/hadoop/bin/hdfs --daemon start datanode
   ```
   Check with `hdfs dfsadmin -report` (1 live DN).
2. Before starting, check the ports are free: `ss -ltn | grep -E ':(2181|9000|9870|9864|9866|9867|1600[0-9]|1601[0-9]|1602[0-9]|1603[0-9]|161[0-3]0) '` must print nothing.
3. Start the source: `hbase-daemon.sh --config $BASE/conf-src start zookeeper`, then `start master`, then `start regionserver`.
4. Start the sink: `hbase-daemon.sh --config $BASE/conf-sink start master`, then `start regionserver`.
5. Check `jps`: NameNode, DataNode, HQuorumPeer, 2× HMaster, 2× HRegionServer.
6. Run each Q (64 MiB, default, 2 GiB) in turn:
   1. Edit Q in `conf-src/hbase-site.xml`, restart the source RS, and wait for `status` to show 1 live server.
   2. Source shell: `create 'TestTable', {NAME => 'info0', REPLICATION_SCOPE => 1}`. Then `add_peer '1', CLUSTER_KEY => "localhost:2181:/hbase-sink"`, and the same for '2', '3', '4'.
   3. Sink shell: `exists 'TestTable'` must be false.
   4. Wait 30 s. `status 'replication'` lists 4 sources. Gauge = 0. Take B0.
   5. Start the gauge sampler. Run PE (B3c). Then source shell `flush 'TestTable'`.
   6. Wait for the plateau. Record P, `jstat` H, `hist.txt`, and the WARN count.
   7. Release: sink shell `create 'TestTable', {NAME => 'info0'}`. The gauge should fall to 0 within about 2 min (retry sleep ≤ 10 s). The sink `count 'TestTable', INTERVAL => 50000` should be 150000.
   8. Clean up for the next run. Source: `remove_peer '1'..'4'`, `disable 'TestTable'`, `drop 'TestTable'`. Sink: `disable 'TestTable'`, `drop 'TestTable'`.
7. Stop everything per B4.

**B3f. Predictions** (e_max ≈ 2.2 MB, R = 4):

| Q | gauge plateau P | live `KeyValue` count (±10%) | H − B0 | WARN lines |
|---|---|---|---|---|
| 64 MiB | 67.1 MB ≤ P ≤ about 76 MB (Q + 4·e_max) | about 60k–68k | about 65–100 MB | > 0 |
| 256 MiB (default) | 268.4 MB ≤ P ≤ about 277 MB | about 240k–250k | about 260–360 MB | > 0 |
| 2 GiB | P ≈ D ≈ 667 MB (±5%), not near Q | about 600,000 (4 peers × 150,000 rows) | about 650–850 MB | 0 |

- P and H rise with Q in the two capped runs and stop at demand in the 2 GiB run.
- After release the gauge reaches 0 in every run, and the sink holds 150000 rows.

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| Capped runs: P in `[Q, Q+R·e_max]`, KeyValue count ≈ P/1112, H − B0 ≈ 1.0–1.4·P; 2 GiB run reaches about 667 MB | Claim confirmed: the quota governs the real heap held for replication |
| 64 MiB run: P or KeyValue count near the 2 GiB run's (≈ 600k cells) | Claim wrong: the limit does not cap usage |
| P within bounds but H − B0 ≫ 1.5·(Q + R·e_max) in capped runs | The counter is capped but heap is not: the estimate undercounts (e.g. key overhead, endpoint request copies). Claim refuted for the actual resource |
| 2 GiB run's P well below 667 MB | Demand not reached (shipping not stalled, or WAL not fully read): not confirmed. Check the sink table is absent and the RS log for TableNotFound retries |
| Capped run with P < Q and no WARN lines | The limit was never reached: not confirmed |
| Gauge never returns to 0 after release | Accounting leak (separate finding) |

**B3h. Controls.**
- The 2 GiB run uses the same workload and the same stall, and shows that usage follows demand when the cap does not bind (positive control).
- `nb.batches=10` keeps the per-reader limits non-binding in all runs.
- `flush 'TestTable'` before measurement removes memstore cells. Using the `KeyValue` class count separates WAL-decoded replication copies from other heap.
- Baseline B0 is taken in the same RS process after peers are added.
- Release confirms the stall caused the buffering and that no data was dropped.

**B4. Risks and cleanup.**
- **Disk:** all data is under `$BASE` on local disk.
  - Unit tier: the mini cluster writes under `hbase-server/target/test-data` in the local copy, a few hundred MB. Delete it with `rm -rf $BASE/hbase-src/hbase-server/target/test-data` afterwards.
  - Cluster tier: HDFS holds about 200 MB of WAL per run (retained in `oldWALs` until shipped) plus HFiles, about 2 GB total over three runs.
  - Nothing goes to shared storage, and nothing is built in `~/hbase-2.6.7`.
- **Memory:** the source RS uses up to 4 GB; all daemons together up to about 8 GB.
- **Ports:** 2181, 9000, 9870, 9864/9866/9867, 16000/16010/16020/16030, 16100/16110/16120/16130. Check them before starting.
- **Stop, in order:**
  1. `hbase-daemon.sh --config $BASE/conf-sink stop regionserver`, then `stop master`.
  2. `hbase-daemon.sh --config $BASE/conf-src stop regionserver`, then `stop master`, then `stop zookeeper`.
  3. `$BASE/hadoop/bin/hdfs --daemon stop datanode`, then `stop namenode`.
  4. `jps` must show none of HMaster, HRegionServer, HQuorumPeer, NameNode, DataNode. If any remains, `kill <pid>` (then `kill -9`).
  5. Surefire forks end with the test. Check `jps` for leftover `surefirebooter`.
- **Cleanup:** `rm -rf $BASE/hdfs $BASE/zk $BASE/tmp-* $BASE/logs-* $BASE/pids-*` once the results are copied out.

## C. Sources read

- ~/writeup-hbase/playbook-autonomous.md
- ~/writeup-hbase/_TEMPLATE-autonomous.md
- hbase-server/src/main/java/org/apache/hadoop/hbase/replication/regionserver/ReplicationSourceWALReader.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/replication/regionserver/ReplicationSourceManager.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/replication/regionserver/WALEntryBatch.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/replication/regionserver/ReplicationSourceShipper.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/replication/regionserver/ReplicationSource.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/replication/regionserver/Replication.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/replication/regionserver/HBaseInterClusterReplicationEndpoint.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/replication/regionserver/SerialReplicationSourceWALReader.java (grep)
- hbase-server/src/main/java/org/apache/hadoop/hbase/replication/regionserver/MetricsSource.java (grep)
- hbase-server/src/main/java/org/apache/hadoop/hbase/replication/ClusterMarkingEntryFilter.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/replication/BaseReplicationEndpoint.java (grep)
- hbase-server/src/main/java/org/apache/hadoop/hbase/replication/ReplicationEndpoint.java (grep)
- hbase-server/src/main/java/org/apache/hadoop/hbase/master/replication/ReplicationPeerManager.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/wal/WALEdit.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/wal/WALKeyImpl.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/wal/WALCellCodec.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegion.java (grep)
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/RpcServer.java (grep)
- hbase-common/src/main/java/org/apache/hadoop/hbase/HConstants.java
- hbase-common/src/main/java/org/apache/hadoop/hbase/KeyValue.java
- hbase-common/src/main/java/org/apache/hadoop/hbase/codec/KeyValueCodecWithTags.java
- hbase-common/src/main/resources/hbase-default.xml (grep: key absent)
- hbase-client/src/main/java/org/apache/hadoop/hbase/client/ConnectionConfiguration.java (grep)
- hbase-hadoop-compat/src/main/java/org/apache/hadoop/hbase/replication/regionserver/MetricsReplicationGlobalSourceSource.java
- hbase-hadoop-compat/src/main/java/org/apache/hadoop/hbase/replication/regionserver/MetricsReplicationSource.java
- hbase-hadoop2-compat/src/main/java/org/apache/hadoop/hbase/replication/regionserver/MetricsReplicationGlobalSourceSourceImpl.java
- hbase-mapreduce/src/test/java/org/apache/hadoop/hbase/PerformanceEvaluation.java
- hbase-server/src/test/java/org/apache/hadoop/hbase/replication/regionserver/TestGlobalReplicationThrottler.java
- hbase-server/src/test/java/org/apache/hadoop/hbase/replication/regionserver/TestBasicWALEntryStream.java
- hbase-server/src/test/java/org/apache/hadoop/hbase/replication/TestNonHBaseReplicationEndpoint.java
- hbase-server/src/test/java/org/apache/hadoop/hbase/replication/DummyReplicationEndpoint.java
- hbase-server/src/test/java/org/apache/hadoop/hbase/replication/TestReplicationStuckWithDroppedTable.java (grep)
- conf/hbase-env.sh
- pom.xml (surefire.Xmx, hadoop-three.version)
- RELEASENOTES.md, CHANGES.md (grep)
- https://issues.apache.org/jira/browse/HBASE-17314, HBASE-27778, HBASE-15995 (cited from the in-tree release notes; not fetched)

## D. Stage-4 feedback

none yet

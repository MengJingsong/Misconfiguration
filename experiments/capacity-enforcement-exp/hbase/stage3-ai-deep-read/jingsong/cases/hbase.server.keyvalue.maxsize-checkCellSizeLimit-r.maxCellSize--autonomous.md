# hbase.server.keyvalue.maxsize — verification solution  <!-- file: cases/hbase.server.keyvalue.maxsize-checkCellSizeLimit-r.maxCellSize--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | Given target [`HRegion.java:908`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegion.java#L908) is not an if statement: it is the assignment `this.maxCellSize = conf.getLong(HBASE_MAX_CELL_SIZE_KEY, DEFAULT_MAX_CELL_SIZE);` in the `HRegion` constructor. The main enforcement point used for naming is the if statement in `RSRpcServices.checkCellSizeLimit`: [`RSRpcServices.java:972`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RSRpcServices.java#L972) (`if (size > r.maxCellSize)`, with the enable guard at L968). Second enforcement point, for the result of Append/Increment: [`HRegion.java:4109`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegion.java#L4109) in `MutationBatchOperation.reckonDeltasByStore`. |
| Pinned source | `rel/2.6.7` |
| Session / date | autonomous agent, 2026-12-07 |
| Estimate | `positive`. The limit caps the size of each cell that a client write can put into the memstore, the WAL and, after a flush, an HFile. The check runs on the RegionServer before `region.put`/`batchMutate`, and an oversize cell gets `DoNotRetryIOException` and adds zero bytes. It is a per-cell cap only: it does not bound total memstore or disk use, and it does not bound the RPC buffer that already holds the request when the check runs. |
| Ground | — |

## A. Constraint trace

**A1. The constraint.**
- Name: `hbase.server.keyvalue.maxsize` (exact key, no placeholder).
- Kind: configuration key, declared as `HRegion.HBASE_MAX_CELL_SIZE_KEY` with default constant `DEFAULT_MAX_CELL_SIZE`.
- Declaration: [`HRegion.java:245-247`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegion.java#L245-L247), i.e. `HBASE_MAX_CELL_SIZE_KEY = ConfigKey.LONG("hbase.server.keyvalue.maxsize")` and `DEFAULT_MAX_CELL_SIZE = 10485760`.
- `hbase-default.xml` entry: `hbase-common/src/main/resources/hbase-default.xml:591-598`, value `10485760`. It says the size includes "value and all key components", that "0 or less disables the check", and that it is "a safety setting to protect the server from OOM situations".
- Unit: bytes.
- Default: 10485760 (10 MiB). The Java constant and the XML value are equal. At runtime the XML value is what is loaded, because `hbase-default.xml` is always on the configuration; the constant applies only when the key is missing.
- Read once per region, at region construction (`HRegion.java:908`), into the `final long maxCellSize` field (`HRegion.java:415`). The configuration it reads is `new CompoundConfiguration().add(confParam).addBytesMap(htd.getValues())` (`HRegion.java:795`). `CompoundConfiguration.add*` puts each new source at the front of the list (`CompoundConfiguration.java:141`, `:155`, `:211`), and `get` returns the first match (`:258-272`). So a **table-descriptor value overrides the RegionServer's `hbase-site.xml`**.
- How to set it:
  - (a) RegionServer `hbase-site.xml`. Needs a RegionServer restart (or at least a region reopen), because the field is `final` and `HRegion.onConfigurationChange` (`HRegion.java:8527-8539`) does not re-read it. Do not count on `update_config` to change it.
  - (b) Per table, as a table attribute: in the shell `alter 't', CONFIGURATION => {'hbase.server.keyvalue.maxsize' => '<n>'}` (`admin.rb:1379-1383` calls `HTableDescriptor.setConfiguration`, which calls `setValue`, `HTableDescriptor.java:905-907`), or in Java `TableDescriptorBuilder.setValue(HRegion.HBASE_MAX_CELL_SIZE_KEY, "<n>")`. This is applied online: modifying the table reopens its regions.
- Process that reads it: the RegionServer (each `HRegion`).
- A related key that is a separate constraint: the client-side `hbase.client.keyvalue.maxsize` (`ConnectionConfiguration.java:48-49`, default 10485760, checked in `ConnectionUtils.validateMutation`, `ConnectionUtils.java:517-536`). It rejects before the RPC is sent, so it must be disabled (set to `0`) in the verification client for the server check to be reached.

**A2. What it caps.**
- The resource is RegionServer memory and disk taken by **one cell**: the memstore (on-heap, or MSLAB chunks), the WAL entry on the filesystem under `hbase.rootdir`/`hbase.wal.dir`, the HFile cell after a flush, and the full-cell materialization on later reads (a cell is never split across a `Result`).
- The quantity compared is `PrivateCellUtil.estimatedSerializedSizeOf(cell)`, which is `cell.getSerializedSize() + 4` (`PrivateCellUtil.java:2749-2751`).
- For a tagless cell decoded by the default RPC codec (`KeyValueCodec`, `AbstractRpcClient.java:234-235`, producing a `NoTagsKeyValue`, `KeyValueCodec.java:109`), `getSerializedSize()` is the KeyValue length `8 + keyLen + valueLen`, where `keyLen = rowLen + famLen + qualLen + 12` (`KeyValue.java:124-136`). So for row length R, family length F, qualifier length Q and value length V:

  **operand = V + R + F + Q + 24**.

  With R=5, F=1, Q=1 (used below), operand = V + 31. The check rejects when operand > L, so the largest value accepted is **V\* = L − 31**.

**A3. Mechanism.**

1. `HRegion.<init>` reads the limit: [`HRegion.java:908`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegion.java#L908).
2. Every client write RPC decodes its protobuf and cell block into a `Mutation`, then calls `checkCellSizeLimit(region, mutation)` **before** any region write:
   - single `mutate` Put: `RSRpcServices.java:3088`, then `region.put` at `:3091`;
   - Delete: `:3104`;
   - Append: `:753`;
   - Increment: `:776`;
   - single checkAndMutate: `:3123`;
   - `multi` batch (atomic and non-atomic): `doBatchOp`, `:1062`, then `batchMutate`;
   - multi-action checkAndMutate: `:687`, `:701`, `:709`. A Delete there is not checked, which does not matter because a Delete has no value.
3. `checkCellSizeLimit` (`RSRpcServices.java:967-980`):
   - If `r.maxCellSize > 0` (`:968`), it iterates every cell and computes `size = estimatedSerializedSizeOf(cell)` (`:971`).
   - [`if (size > r.maxCellSize)`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RSRpcServices.java#L972) is true: it logs at DEBUG and throws `DoNotRetryIOException("Cell[...] with size <size> exceeds limit of <L> bytes")` (`:973-976`). The whole mutation is rejected. The client does not retry, and nothing reaches the memstore or the WAL.
   - The check is false for every cell: the mutation goes on to the space-quota check and the region write.
   - In a non-atomic `multi`, the exception is attached to every action of that `RegionAction` (`:998-1004`).
4. Append/Increment, second check: the new cell is built server-side from the old cell plus the delta, in `reckonDeltasByStore` (`HRegion.java:4044-4126`). For Append, the new value is old value + delta (`:4097-4103`). [`if (newCellSize > region.maxCellSize)`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegion.java#L4109) throws `DoNotRetryIOException` before the WAL or memstore apply. This closes the case where each Append delta is small but the stored cell grows past the limit (HBASE-22274).
5. Disabled: with `L <= 0`, neither check runs.

Paths that bypass or overshoot the limit:
- The request is fully read into RPC buffers and decoded **before** the check. So a cell of up to `hbase.ipc.max.request.size` (default 256 MiB, `RpcServer.java:181,196`) still takes transient heap or off-heap memory on the RegionServer even when it is rejected. The check limits what is **retained**, not what is received.
- No check runs on:
  - bulk-loaded HFiles (`LoadIncrementalHFiles`/`BulkLoadHFiles`; there is no `maxCellSize` reference outside the two checks, confirmed by grep);
  - writes that coprocessors make directly on the region, such as `MultiRowMutationEndpoint` calling `region.mutateRowsWithLocks` (`MultiRowMutationEndpoint.java:170`);
  - cells that a `RegionObserver` enlarges in `prePut`/`preBatchMutate` (these run after the RPC check);
  - WAL replay (`ReplayBatchOperation`).
- `postAppendBeforeWAL`/`postIncrementBeforeWAL` can rewrite the cell after the `reckonDeltasByStore` check (`HRegion.java:4122-4126`).
- It is a per-cell bound: N accepted cells of size ≤ L each still use N×L.

**A4. Other consumers.** The same memstore, WAL and disk are filled by any number of cells at or under L. Aggregate limits belong to other keys:
- `hbase.hregion.memstore.flush.size` and the block multiplier;
- `hbase.regionserver.global.memstore.size`;
- `hbase.ipc.max.request.size` and the call-queue size for RPC buffers;
- space quotas for disk;
- `hbase.client.keyvalue.maxsize` on the client.

Also outside this constraint: the RPC buffer that holds a rejected request, the block cache, and compactions (which rewrite cells but cannot make them bigger).

**A5. Evidence beyond the source.**
- HBASE-18043, "Institute a hard limit for individual cell size that cannot be overridden by clients" (fixed 1.4.0/2.0.0): https://issues.apache.org/jira/browse/HBASE-18043. Notes that the client check is kept "because it's expensive to reject a RPC that has already come in", which confirms the check runs after the RPC has been received.
- HBASE-22274, Append result size not checked against the cell size limit: https://issues.apache.org/jira/browse/HBASE-22274.
- Existing tests: `hbase-server/src/test/java/org/apache/hadoop/hbase/client/FromClientSideTest5.java:1116-1161` (`testCellSizeLimit`, `testCellSizeNoLimit`, which set the limit as a table value) and `TestMalformedCellFromClient.java:83`.

## B. Verification solution

**B1. Claim under test.** With `hbase.server.keyvalue.maxsize = L > 0`:
- A client write whose cell has `estimatedSerializedSizeOf` > L (for R=5, F=Q=1: value length V > L − 31) is rejected and adds **zero** bytes to the region's memstore, the WAL and (after flush) the HFiles.
- Every accepted cell is ≤ L, so the largest stored value is ≤ L − 31.
- With L ≤ 0, the same writes are stored and memory and disk grow by about V per write.

The claim is wrong if an over-limit cell is stored, if memstore or disk grows for rejected writes, or if the accept/reject boundary does not follow L.

### B2. Unit tier

**B2a. Environment and build.**
- Linux, JDK 8, Maven ≥ 3.5.0.
- Copy the source tree to local disk first and work only in the copy: `rsync -a ~/hbase-2.6.7/ /local/disk/hbase-2.6.7-cs/` (any local path with ≥ 20 GB free; call it `$SRC`).
- Build: `cd $SRC && mvn -pl hbase-server -am install -DskipTests -Dhadoop.profile=3.0`.
- New test file: `$SRC/hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/TestCellSizeLimitVerification.java`.
  - It is in package `org.apache.hadoop.hbase.regionserver`, so it can read the package-private `HRegion.maxCellSize` field (`HRegion.java:415`) directly.
  - JUnit 5 with `@Tag(MediumTests.TAG)`, like `TestMalformedCellFromClient.java:62-64`.
  - It uses `HBaseTestingUtility.startMiniCluster(1)`: one in-JVM master, RegionServer, ZooKeeper and local filesystem.
- JVM: Surefire default `-Xmx2200m` (`pom.xml:728,739`). The largest single test writes at most about 60 MiB, so this is enough.
- Run: `mvn -pl hbase-server test -Dtest=TestCellSizeLimitVerification -Dhadoop.profile=3.0`.
- Test data goes under `$SRC/hbase-server/target/test-data/`, which is local disk.

**B2b. Knobs.**
- L, as a table attribute (`TableDescriptorBuilder.setValue(HRegion.HBASE_MAX_CELL_SIZE_KEY, String.valueOf(L))`), one fresh table per value, so the same mini cluster serves all values:
  - **L = 65536 (64 KiB)**: small, fast.
  - **L = 1048576 (1 MiB)**: a typical tuned value.
  - **L = 0**: disabled; the positive control.
- Site-level value plus the precedence check: before `startMiniCluster`, `TEST_UTIL.getConfiguration().setLong("hbase.server.keyvalue.maxsize", 1048576)`. Then:
  - table T_site with no attribute: limit 1 MiB from site;
  - table T_over with attribute 4194304: the table value overrides the site value.
- Client side, all tests: create a separate client `Configuration` copy with:
  - `hbase.client.keyvalue.maxsize = 0`, so client validation is disabled and every cell reaches the server check;
  - `hbase.client.retries.number = 0`.

**B2c. Workload.**
- For each table (single region, family `f`), issue `Table.put(new Put(row).addColumn(f, q, new byte[V]))` with 5-byte rows (`String.format("r%04d", i)`) and qualifier `q`. Operand = V + 31.
- Values per L > 0: V ∈ {L/2, L − 32, L − 31, L − 30, 2L}, 5 puts each.
  - L − 31 is the largest accepted value (operand = L).
  - L − 30 is the smallest rejected value (operand = L + 1).
  - 2L is far over.
- For L = 0: the same V list as for L = 1 MiB.
- Append check (L = 1 MiB):
  1. put V = 600 KiB into row `r9000`;
  2. `Table.append` 600 KiB more to the same cell. The result would be 1,228,800 + 31 > 1,048,576, so it should be rejected by the `HRegion.java:4109` check, although each request's own cell (614,431 B) passes the RPC check;
  3. append 400 KiB to a fresh cell `r9001` holding 600 KiB. The result is 1,024,000 + 31 ≤ L, so it is accepted.
- Batch: one `Table.put(List<Put>)` per table with 3 Puts of V = L − 31 and 1 Put of V = L − 30 (non-atomic `multi`). Expected: 3 accepted, 1 rejected, because the exception is attached per `RegionAction` (`RSRpcServices.java:998-1004`). The client's `RetriesExhaustedWithDetailsException` then lists which rows failed. Record which rows are readable.
- Arithmetic: 5 × (0.5 + 1 + 1 + 1 + 2) × L ≈ 27.5 MiB written attempts for L = 1 MiB; the accepted part is about 17.5 MiB. All within one region; the 128 MiB flush size is not reached, so memstore deltas are clean.

**B2d. Observables and instruments.**
- Per put:
  - outcome: success, or `IOException` whose message contains `exceeds limit of <L> bytes`;
  - the operand, computed client-side as `PrivateCellUtil.estimatedSerializedSizeOf(put.getFamilyCellMap().get(f).get(0))`. The client `KeyValue` has the same length as the server `NoTagsKeyValue` when there are no tags;
  - the region's `maxCellSize` field, read once per table: `HRegion r = TEST_UTIL.getHBaseCluster().getRegions(tn).get(0)`, then `r.maxCellSize`;
  - `r.getMemStoreDataSize()` before and after each put; the delta is in bytes of cell serialized size (`Segment.java:174-175,310`).
- After the run:
  - `TEST_UTIL.flush(tn)`, then for each store file the max value length, read with `HFile.createReader` and a scan over cells (or a `Get`/`Scan` asserting every returned `cell.getValueLength() ≤ L − 31`);
  - WAL: `r.getWAL()`, then `AbstractFSWAL#getNumLogFiles` and `getLogFileSize()` before and after each put, as a coarse cross-check.
- Output: a TSV line per put on stdout, `L  V  operand  accepted  memstoreDelta  walSizeDelta`.
- Not directly observable: the transient RPC buffer for a rejected request.

**B2e. Procedure.**
1. Copy and build as in B2a.
2. Write the test class:
   - `@BeforeAll`: set site `hbase.server.keyvalue.maxsize=1048576`, then `startMiniCluster(1)`. Make the client conf copy described in B2b.
   - One `@Test` per table: `T64K` (attribute 65536), `T1M` (attribute 1048576), `T0` (attribute 0), `T_site` (no attribute), `T_over` (attribute 4194304).
   - In each test: create the table; read and log `r.maxCellSize`; run the V list from B2c, logging a TSV line each; for `T1M`, also run the append and batch cases; flush; scan and record the max stored value length.
   - Assertions match B2f, so a failure is reported directly.
   - `@AfterAll`: `shutdownMiniCluster()`.
3. `mvn -pl hbase-server test -Dtest=TestCellSizeLimitVerification -Dhadoop.profile=3.0 2>&1 | tee /local/disk/cs-unit.log`.
4. Collect the TSV lines from `hbase-server/target/surefire-reports/*TestCellSizeLimitVerification*-output.txt`.
5. Confirm with `jps` that no surefire JVM is left.

**B2f. Predictions.**

| Table | `r.maxCellSize` | Accepted | Rejected | memstore Δ per accepted put | memstore Δ per rejected put | max stored V after flush |
|---|---|---|---|---|---|---|
| T64K | 65536 | V ∈ {32768, 65504, 65505} | V ∈ {65506, 131072} | V + 27 B | 0 | 65505 |
| T1M | 1048576 | V ≤ 1048545 | V ≥ 1048546 | V + 27 B | 0 | 1048545 |
| T0 | 0 | all, including 2 MiB | none | V + 27 B | n/a | 2097152 |
| T_site | 1048576 (from site) | same as T1M | same as T1M | same | 0 | 1048545 |
| T_over | 4194304 (table wins) | all V ≤ 2 MiB | none in the 1 MiB list | V + 27 B | n/a | 2097152 |

- WAL size Δ is about V per accepted put and 0 per rejected put. WAL file size can include compression and header overhead, so this is a coarse check only.
- Append (T1M): 600 KiB + 600 KiB append is rejected and the stored value stays 614,400 B. 600 KiB + 400 KiB is accepted and becomes 1,024,000 B.
- Batch: the 3 Puts at L − 31 are readable and the 1 Put at L − 30 is not.
- The rejection message gives size = V + 31 and limit = L.

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| Boundary exactly at V = L − 31 for L = 64 KiB and 1 MiB; memstore Δ = 0 on every rejection; max stored V = L − 31 | Claim confirmed at the operand level |
| A put with operand > L succeeds, or the flushed HFile has value length > L − 31 | **Claim wrong**: the check does not cap the stored cell |
| Rejected put but memstore Δ > 0 or WAL grows by about V | **Claim wrong**: rejected bytes are still retained |
| Boundary shifted by a constant (for example ±2 or ±4 bytes) | Mechanism confirmed, operand formula in A2 off; correct A2 and record it |
| T_site behaves as unlimited, or T_over as 1 MiB | The precedence in A1 is wrong (site vs table value); correct A1 |
| Rejection message comes from the client ("KeyValue size too large") | Client check not disabled; fix the client conf and rerun (not a reading) |
| Concatenating Append accepted beyond L | `HRegion.java:4109` path not effective; the claim holds only for Put |
| T0 also rejects | Something else caps the cell (for example the request size); not confirmed |

**B2h. Controls.**
- T0 (disabled), with identical writes, shows that the workload does move memstore and storage when the limit is off. This is the positive control.
- The client-side check is disabled, so rejections can only come from the server; the exception message names the server text.
- Each table has a single region, and the 128 MiB flush threshold is not reached, so memstore deltas are not disturbed by flushes. Assert that `r.getMemStoreDataSize()` never drops during a table's run.
- Reading `r.maxCellSize` shows the limit each region actually received.
- Separate tables per L avoid carry-over.

### B3. Cluster tier

**B3a. Environment and build.**
- One Linux host with JDK 8 (or 11), ≥ 8 GB RAM, and a local data disk with ≥ 10 GB free, mounted at `$RUN` (for example `/local/disk/cs-run`, not NFS).
- Build from the copy:
  1. `cd $SRC && mvn clean install -DskipTests -Dhadoop.profile=3.0`
  2. `mvn package assembly:single -DskipTests -Dhadoop.profile=3.0`
  3. `tar xzf hbase-assembly/target/hbase-2.6.7-bin.tar.gz -C $RUN`, giving `HB=$RUN/hbase-2.6.7`.
- Mode: standalone (`hbase.cluster.distributed=false`, as in `conf/hbase-site.xml`). HMaster, RegionServer and ZooKeeper run in one JVM (`HMaster`), on the local filesystem.
- `$HB/conf/hbase-env.sh`:
  - `export HBASE_HEAPSIZE=2g`
  - `export HBASE_LOG_DIR=$RUN/logs`
  - `export HBASE_PID_DIR=$RUN/pids`
  - `export HBASE_OPTS="$HBASE_OPTS -XX:+UseG1GC"`
- `$HB/conf/hbase-site.xml`:
  - `hbase.rootdir=file://$RUN/root` (WALs under `$RUN/root/WALs` and `oldWALs`, HFiles under `$RUN/root/data/default/<table>`)
  - `hbase.tmp.dir=$RUN/tmp`
  - `hbase.zookeeper.property.dataDir=$RUN/zk`
  - `hbase.unsafe.stream.capability.enforce=false`
  - `hbase.server.keyvalue.maxsize=<L>`
  - `hbase.client.keyvalue.maxsize=0` (the shared conf is also read by the client; this disables the client pre-check)
- Ports (defaults): 2181, 16000, 16010, 16020, 16030. Check they are free first: `ss -ltnp | egrep ':(2181|16000|16010|16020|16030)\b'`.

**B3b. Knobs.**
- `hbase.server.keyvalue.maxsize` in `hbase-site.xml`: **L ∈ {1048576, 4194304, 0}**.
  - 1 MiB and 4 MiB bracket the 2 MiB and 3 MiB workload values.
  - 0 is the disabled positive control.
- A change needs `stop-hbase.sh` and `start-hbase.sh`, because the field is final and read at region open. Restarting also reopens the region.
- Online alternative, for a second pass at L = 1 MiB: keep the site value at 0 and run `alter 'cs1m', CONFIGURATION => {'hbase.server.keyvalue.maxsize' => '1048576'}` in `hbase shell`. This reopens the table's regions. It must give the same result as the site value.
- A new table per L (`cs1m`, `cs4m`, `cs0`) keeps on-disk accounting separate.

**B3c. Workload.**
- Java client, run through JRuby, at `$RUN/load.rb` (outside the source tree): `$HB/bin/hbase org.jruby.Main $RUN/load.rb <table> <V> <N> <rowStart>` (`bin/hbase:472` puts JRuby on the classpath for `org.jruby.Main`). Script body:

  ```ruby
  include Java
  java_import org.apache.hadoop.hbase.HBaseConfiguration
  java_import org.apache.hadoop.hbase.TableName
  java_import org.apache.hadoop.hbase.client.ConnectionFactory
  java_import org.apache.hadoop.hbase.client.Put
  t, v, n, s = ARGV[0], ARGV[1].to_i, ARGV[2].to_i, ARGV[3].to_i
  c = HBaseConfiguration.create
  c.setInt("hbase.client.keyvalue.maxsize", 0); c.setInt("hbase.client.retries.number", 1)
  conn = ConnectionFactory.createConnection(c); tbl = conn.getTable(TableName.valueOf(t))
  val = Java::byte[v].new; ok = 0; rej = 0
  n.times do |i|
    row = ("r%04d" % (s + i)).to_java_bytes
    begin
      tbl.put(Put.new(row).addColumn("f".to_java_bytes, "q".to_java_bytes, val)); ok += 1
    rescue java.io.IOException => e
      rej += 1; puts "REJ #{v} #{e.getMessage[0,160]}" if rej == 1
    end
  end
  puts "TABLE=#{t} V=#{v} N=#{n} accepted=#{ok} rejected=#{rej}"
  tbl.close; conn.close
  ```

- Per table, run these value classes in order, N = 20 each, with distinct row ranges:

  | Class | V | Operand | Row start |
  |---|---|---|---|
  | A | 524288 (512 KiB) | V + 31 | 0 |
  | B | 1048545 | exactly 1 MiB | 100 |
  | C | 1048546 | 1 MiB + 1 | 200 |
  | D | 2097152 (2 MiB) | | 300 |
  | E | 3145728 (3 MiB) | | 400 |

- Arithmetic: attempts total 20 × (0.5 + 1 + 1 + 2 + 3) MiB = 150 MiB per table. Accepted:
  - L = 1 MiB: A + B = 30 MiB;
  - L = 4 MiB: all = 150 MiB;
  - L = 0: all = 150 MiB.
- The max RPC request is 3 MiB, far below `hbase.ipc.max.request.size` (256 MiB). A full 150 MiB per table crosses the 128 MiB flush size once at most. Measure after an explicit flush, so automatic flushes do not matter.
- Duration: under 5 minutes per L.

**B3d. Observables and instruments.**
1. Disk, HFiles: after `flush '<table>'` (in `hbase shell -n`, or `echo "flush 'cs1m'" | $HB/bin/hbase shell -n`), run `du -sb $RUN/root/data/default/<table>` before and after the workload.
2. Disk, WAL: `du -sb $RUN/root/WALs $RUN/root/oldWALs` before the workload and right after it, before the flush. One table is active per JVM run, so the WAL delta belongs to the workload.
3. Memstore: `curl -s 'http://localhost:16010/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=Server' | grep -E '"memStoreSize"|"memStoreHeapSize"'`. The standalone JVM serves all MBeans on the master info port. Read it after each value class, before any flush. If an automatic flush happens, `flushedMemstoreBytes` in the same bean shows it. Per region: `qry=Hadoop:service=HBase,name=RegionServer,sub=Regions`, keys `..._table_<t>_region_<enc>_metric_memStoreSize`.
4. Largest stored cell: `$HB/bin/hbase hfile -s -f <each file under $RUN/root/data/default/<table>/*/f/>`. In the "Val length" statistics, read `max` (`HFilePrettyPrinter.java:671,689`).
5. Client output: accepted and rejected counts per class, and the first rejection message (`exceeds limit of <L> bytes`).
6. Optional, coarse: heap with `jcmd <HMaster pid> GC.heap_info` after each class.

Not directly observable: transient RPC buffer bytes for rejected requests.

**B3e. Procedure.**
1. Build and unpack as in B3a. `mkdir -p $RUN/{root,tmp,zk,logs,pids}`. Write `hbase-env.sh` and `hbase-site.xml` with L = 1048576.
2. `$HB/bin/start-hbase.sh`. Wait until `echo "status" | $HB/bin/hbase shell -n` reports 1 live server.
3. `echo "create 'cs1m', {NAME => 'f'}" | $HB/bin/hbase shell -n`. Record the B3d baselines: `du` of data and WALs, `memStoreSize`.
4. For each class A to E: `$HB/bin/hbase org.jruby.Main $RUN/load.rb cs1m <V> 20 <rowStart>`. After each class, record the client counts, `memStoreSize` and the `du` of `WALs` + `oldWALs`.
5. `echo "flush 'cs1m'" | $HB/bin/hbase shell -n`, then record `du` of the table directory and run `hbase hfile -s` on each store file.
6. `$HB/bin/stop-hbase.sh`. Set L = 4194304 and start. Repeat steps 3 to 5 with table `cs4m`.
7. Repeat with L = 0 and table `cs0`. This is the positive control.
8. Optional online pass: with the site value at 0, create `csalt`, run `alter 'csalt', CONFIGURATION => {'hbase.server.keyvalue.maxsize' => '1048576'}`, then repeat steps 4 and 5. Expect the same as `cs1m`.
9. `$HB/bin/stop-hbase.sh`. Check that `jps` shows no `HMaster`/`HRegionServer`/`HQuorumPeer`. Keep `$RUN/logs`, then `rm -rf $RUN/root $RUN/zk $RUN/tmp`.

**B3f. Predictions.** Let MB = MiB.

| L | Class A (512K) | B (1M−31) | C (1M−30) | D (2M) | E (3M) | memstore growth | WAL growth | HFile bytes after flush | max Val length |
|---|---|---|---|---|---|---|---|---|---|
| 1048576 | 20 acc | 20 acc | 20 rej | 20 rej | 20 rej | ≈ 30 MB (A+B), **0** during C, D, E | ≈ 30 MB, about 0 during C to E | ≈ 30 MB | 1048545 |
| 4194304 | acc | acc | acc | acc | acc | ≈ 150 MB in total | ≈ 150 MB | ≈ 150 MB | 3145728 |
| 0 | acc | acc | acc | acc | acc | ≈ 150 MB in total | ≈ 150 MB | ≈ 150 MB | 3145728 |

- With 150 MB, an automatic flush at 128 MB may happen. Use `flushedMemstoreBytes` plus `memStoreSize` as the combined growth.
- For L = 1 MiB, the growth of `memStoreSize`, WAL and HFile bytes from classes C, D and E together is < 1 MB, compared with 140 MB attempted. The rejection message shows "with size 1048577" for class C.
- `cs4m` and `cs0` match each other. This shows that L, not the workload, made the difference for `cs1m`.

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| `cs1m`: C, D, E all rejected; memstore, WAL and HFile bytes flat through C to E; max Val length = 1048545; `cs0` stores all 150 MB | Claim confirmed: the constraint caps per-cell memory and disk |
| `cs1m` stores any cell with value > 1048545, or `hbase hfile -s` max > 1048545 | **Claim wrong** |
| `cs1m` rejects writes but `memStoreSize`, WAL or HFile bytes grow by about the attempted size | **Claim wrong**: rejected cells still consume memory or disk |
| `cs0` (control) also flat or rejecting | Workload or environment problem (for example client limit not disabled, request-size cap); not confirmed |
| `cs4m` rejects D or E | Another cap is binding; investigate (A4) |
| Online `alter` pass differs from the site pass | A1 statement on how to set the key is wrong; correct A1 |
| Heap (`GC.heap_info`) spikes briefly during rejected classes | Expected: RPC buffers hold the request before the check (A3); does not refute the claim |

**B3h. Controls.**
- L = 0 and L = 4 MiB, with the identical workload, are positive controls. They show the workload moves memstore, WAL and HFile bytes when the cap does not bind.
- The client-side check is disabled, and the server message is required, so rejections come from the server.
- Distinct row ranges and one table per L.
- Baselines are taken before each class.
- Explicit flush before HFile measurement.
- Region count is checked to be 1: `list_regions 'cs1m'`.

**B4. Risks and cleanup.**
- Disk: at most about 450 MB of data per full run plus logs, all under `$RUN` on local disk; nothing is written to shared storage or to the source tree. The unit tier writes under `$SRC/hbase-server/target/test-data`; delete `$SRC` afterwards if space matters.
- Memory: HMaster JVM 2 GB, Surefire JVM 2.2 GB; at most one of them runs at a time.
- Ports: 2181 and 16000-16030. Do not run if they are taken by another HBase or ZooKeeper on the host.
- Leftovers: `$HB/bin/stop-hbase.sh` after each L. If it hangs, use `$HB/bin/hbase-daemon.sh stop master`, then `kill` the pid in `$RUN/pids/*.pid`. Finish with `jps` showing no `HMaster`, `HRegionServer`, `HQuorumPeer` or surefire `ForkedBooter` started by the run.
- Remove `$RUN/root $RUN/zk $RUN/tmp` after collecting results.
- `hbase.unsafe.stream.capability.enforce=false` is for this test host only.

## C. Sources read

- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegion.java (lines 240-250, 410-418, 779-830, 860-930, 4007-4130, 8520-8545)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RSRpcServices.java (lines 660-790, 960-1075, 3075-3130, 3437-3444)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/Segment.java (lines 174-175, 310)
- hbase-server/src/main/java/org/apache/hadoop/hbase/coprocessor/MultiRowMutationEndpoint.java (line 170)
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/HFilePrettyPrinter.java (stats options, lines 147-182, 670-703)
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/RpcServer.java (lines 181, 196, 294)
- hbase-common/src/main/java/org/apache/hadoop/hbase/PrivateCellUtil.java (lines 2740-2760)
- hbase-common/src/main/java/org/apache/hadoop/hbase/KeyValue.java (lines 120-137, 2199-2209)
- hbase-common/src/main/java/org/apache/hadoop/hbase/NoTagsKeyValue.java (line 46)
- hbase-common/src/main/java/org/apache/hadoop/hbase/codec/KeyValueCodec.java (line 109)
- hbase-common/src/main/java/org/apache/hadoop/hbase/CompoundConfiguration.java (lines 40-145, 255-275)
- hbase-common/src/main/resources/hbase-default.xml (lines 581-598, 723-765)
- hbase-client/src/main/java/org/apache/hadoop/hbase/client/ConnectionConfiguration.java (lines 48-49, 155)
- hbase-client/src/main/java/org/apache/hadoop/hbase/client/ConnectionUtils.java (lines 515-540)
- hbase-client/src/main/java/org/apache/hadoop/hbase/client/HTable.java (line 210)
- hbase-client/src/main/java/org/apache/hadoop/hbase/client/TableDescriptorBuilder.java (lines 727, 743)
- hbase-client/src/main/java/org/apache/hadoop/hbase/HTableDescriptor.java (lines 895-915)
- hbase-client/src/main/java/org/apache/hadoop/hbase/ipc/AbstractRpcClient.java (lines 234-235)
- hbase-hadoop-compat/src/main/java/org/apache/hadoop/hbase/regionserver/MetricsRegionServerSource.java (lines 227, 454-455)
- hbase-shell/src/main/ruby/hbase/admin.rb (lines 1183, 1379-1383, 1545)
- hbase-server/src/test/java/org/apache/hadoop/hbase/client/FromClientSideTest5.java (lines 1116-1161)
- hbase-server/src/test/java/org/apache/hadoop/hbase/client/TestMalformedCellFromClient.java (lines 44-80)
- hbase-server/src/test/java/org/apache/hadoop/hbase/mob/TestMobStoreScanner.java (line 86)
- conf/hbase-site.xml
- bin/hbase (lines 463-545)
- pom.xml (lines 725-785)
- https://issues.apache.org/jira/browse/HBASE-18043
- https://issues.apache.org/jira/browse/HBASE-22274 (from search-result summary)

## D. Stage-4 feedback

none yet

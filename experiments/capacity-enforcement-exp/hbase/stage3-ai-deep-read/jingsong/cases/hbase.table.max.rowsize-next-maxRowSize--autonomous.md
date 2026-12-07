# hbase.table.max.rowsize — verification solution  <!-- file: cases/hbase.table.max.rowsize-next-maxRowSize--autonomous.md -->

<!-- HBase version of ../../stage3-ai-deep-read/_TEMPLATE-autonomous.md (2026-12-07, from the Hadoop
     version of 2026-11-06): same headings; tag, permalinks, configuration and build wording changed for
     HBase 2.6.7. -->

| Field | Value |
|---|---|
| Entry pointer | Given target: [`StoreScanner.java:194`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/StoreScanner.java#L194) (`this.maxRowSize = scanInfo.getTableMaxRowSize();` in the private `StoreScanner` constructor). This line is an assignment, not an if statement. It loads the limit that two checks later use. The main enforcement point used for naming is the if statement in `StoreScanner.next(List<Cell>, ScannerContext)`: [`StoreScanner.java:682`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/StoreScanner.java#L682) `if (matcher.isUserScan() && totalBytesRead > maxRowSize)`. A second check is in `seekScanners`: [`StoreScanner.java:428`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/StoreScanner.java#L428). |
| Pinned source | `rel/2.6.7` |
| Session / date | autonomous agent, 2026-12-07 |
| Estimate | `positive`. When one user Get, or one whole-row scan call, adds a row's cells for one store to the result list, the RegionServer throws `RowTooBigException` as soon as the bytes added pass `hbase.table.max.rowsize`. This bounds the row data that the read retains, and the response it builds, to about the limit plus one cell (per store, per `next()` call). Default client scans split rows into partial results, so for them the check rarely fires. There the scanner size limit bounds memory instead. |
| Ground | — |

> **Link rule.** Two places must be links, not plain `file:line`: **the constraint's
> declaration** (A1) and **the if statement** (the check; the Entry pointer row above and
> A3). Use a permalink at the pinned tag,
> `[`File.java:123`](https://github.com/apache/hbase/blob/rel/2.6.7/<full path under the repository root>#L123)`
> (a range is `#L123-L130`). Check that the line number is the line you mean. Other citations may
> stay plain `file:line`.

## A. Constraint trace

**A1. The constraint.**
- **Name:** `hbase.table.max.rowsize` (exact key, no placeholder).
- **Kind:** configuration key.
- **First declared:** as `HConstants.TABLE_MAX_ROWSIZE_KEY` at
  [`HConstants.java:449`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-common/src/main/java/org/apache/hadoop/hbase/HConstants.java#L449).
  The Java default is `TABLE_MAX_ROWSIZE_DEFAULT = 1024 * 1024 * 1024L` at `HConstants.java:454`.
- **`hbase-default.xml` entry:** `hbase-common/src/main/resources/hbase-default.xml:1378-1386`,
  value `1073741824`, described as "Maximum size of single row in bytes (default is 1 Gb) for
  Get'ting or Scan'ning without in-row scan flag set ... RowTooBigException is thrown to client".
  The two defaults are equal (1 GiB), so it does not matter which one wins. The XML value is loaded into
  every `Configuration` built through `HBaseConfiguration`, and the Java constant is used only if the key
  is missing.
- **Unit:** bytes. The value is compared with the sum of `PrivateCellUtil.estimatedSerializedSizeOf(cell)`
  (`hbase-common/.../PrivateCellUtil.java:2749-2751`: `cell.getSerializedSize() + 4`). That is the
  KeyValue serialized length plus 4, not the cell's heap size.
- **Read path:** `ScanInfo(Configuration, byte[] family, ...)` reads
  `conf.getLong(TABLE_MAX_ROWSIZE_KEY, TABLE_MAX_ROWSIZE_DEFAULT)` at
  `hbase-server/.../regionserver/ScanInfo.java:92`. That `ScanInfo` is built once per store in the
  `HStore` constructor (`HStore.java:286-287`), from
  `StoreUtils.createStoreConfiguration(conf, tableDescriptor, cfDescriptor)` (`HStore.java:261`,
  `StoreUtils.java:173-179`). That is a `CompoundConfiguration` in which the column-family configuration
  overrides the table descriptor values, which override the RegionServer site configuration.
  `ScanInfo.getTableMaxRowSize()` (`ScanInfo.java:117`) feeds `StoreScanner.maxRowSize` at line 194.
- **How to set it:**
  - (a) `hbase-site.xml` on every RegionServer. This needs a RegionServer restart, or at least a region reopen.
  - (b) Table attribute: `alter 't', CONFIGURATION => {'hbase.table.max.rowsize' => 'N'}`.
  - (c) Column-family attribute: `alter 't', {NAME => 'f', CONFIGURATION => {'hbase.table.max.rowsize' => 'N'}}`.

  Options (b) and (c) are applied online: `alter` reopens the regions, which builds new `HStore` and
  `ScanInfo` objects. `update_config` / `update_all_config` does **not** change the limit for open regions.
  `HStore.onConfigurationChange` (`HStore.java:2195-2201`) rebuilds `this.conf` but not `scanInfo`.
- **Reader:** the HRegionServer (the HMaster too, for regions it hosts, such as master-local regions). The
  client never reads this key.

**A2. What it caps.**
- **Resource:** RegionServer memory, mostly heap, plus off-heap when the ByteBuffAllocator pool
  is used. It is held by one user read of one row: the cells added to the read's result list, the
  HFile blocks those cells keep referenced until the response is sent, and the response cell block
  built from them.
- **Compared quantity:** `totalBytesRead`, a local in `StoreScanner.next` (`StoreScanner.java:610`).
  It is the running sum of `estimatedSerializedSizeOf` over the cells that this one `next()` call has
  **added to `outResult`** for this store (`StoreScanner.java:666-671`).
- **Second check:** in `seekScanners`, `totalScannersSoughtBytes`. This is the sum of the first peeked
  cell of each store-file/memstore scanner already sought (`StoreScanner.java:425-435`).

**A3. Mechanism.**
1. **Store open.** `HStore` builds `ScanInfo` with the limit (`HStore.java:286-287`, `ScanInfo.java:92`).
2. **Scanner construction.** `HStore.getScanner` → `createScanner` (`HStore.java:1717-1738`) → the
   `StoreScanner` user-scan constructor. The internal constructor copies the limit at line 194.
3. **Seek-stage check.** If the scan is not lazily sought (no explicit column, or a non-Get scan with a
   filter, `StoreScanner.java:275-277`) and not in parallel-seek mode, `seekScanners` loops over the scanners. Before each
   seek it tests
   [`StoreScanner.java:428`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/StoreScanner.java#L428)
   `if (matcher.isUserScan() && totalScannersSoughtBytes >= maxRowSize)`, then throws
   `RowTooBigException` (`:429-430`). The constructor's catch block closes the scanners and
   deregisters the observer (`:287-293`). This protects against many store files, each holding a
   large first cell (HBASE-10925 use case, `TestRowTooBig.testScannersSeekOnFewLargeCells`).
4. **Main check, in `next()`.** For every cell the matcher includes (`INCLUDE*`, `:655-657`), past the
   per-CF offset (`:666`):
   - the cell is added to `outResult` (`:667`);
   - `totalBytesRead += cellSize` (`:671`);
   - then
     [`StoreScanner.java:682`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/StoreScanner.java#L682)
     `if (matcher.isUserScan() && totalBytesRead > maxRowSize)` logs a WARN and throws
     `RowTooBigException` (`:683-689`).

   The server class `regionserver.RowTooBigException` extends the client class, which is a
   `DoNotRetryRegionException` (`hbase-client/.../client/RowTooBigException.java`). So the client gets
   the error once and does not retry it.
5. **Outcome when the limit is reached.** The exception propagates out of `RegionScannerImpl` and `HRegion.get`
   (`HRegion.java:7544-7551`) or `RSRpcServices.get` (`RSRpcServices.java:2681-2682`). The partially
   filled result list becomes garbage, and the scanner is closed (try-with-resources in
   `HRegion.getInternal`; the RPC callback in `RSRpcServices`). No response cell block is built. If the
   limit is not reached, all cells are returned:
   - `HRegion.getInternal` copies every `ByteBufferExtendedCell` to a new on-heap KeyValue (`HRegion.java:7550-7552`,
     `CellUtil.java:1692-1693`).
   - The RPC path keeps the block references until the call is sent, and builds a cell block of
     about the row size (`RSRpcServices.java:2625-2631`, `ServerCall.java:307-309`).
6. **Overshoot and bypass paths.**
   - **Overshoot of one cell.** The check runs after the add, so the retained bytes can reach
     `maxRowSize + one cell`. A single cell is otherwise limited by `hbase.server.keyvalue.maxsize`
     (10 MiB default, `hbase-default.xml:591-592`). Bulk-loaded cells are not checked by that key.
   - **Per store, not per row.** `totalBytesRead` is local to one `StoreScanner.next` call, so a row
     with k column families can return up to k × (limit + one cell).
     `KeyValueHeap.next` calls each store's scanner separately (`KeyValueHeap.java:146-151`).
   - **Per `next()` call, not per row, when limits split a row.** For scans from the 2.x client,
     `clientHandlesPartials=true` (`RequestConverter.java:389-390`), so the size limit scope is
     `BETWEEN_CELLS` (`RSRpcServices.java:3421-3422`). `StoreScanner.next` then breaks out at the
     scanner size limit (`StoreScanner.java:720-722`), which is `hbase.client.scanner.max.result.size`,
     2 MiB by default, capped by the server's 100 MiB. `totalBytesRead` restarts on the next call. A
     row larger than the limit is therefore returned in pieces with no `RowTooBigException`, unless
     `maxRowSize` is below about one size-limit chunk. The same happens with `Scan.setBatch(n)`. For
     these scans, memory is bounded by the scanner size limit, not by this key. A client scan without
     `allowPartialResults` then assembles the whole row in the **client** heap, which this key does
     not limit.
   - **Paths where the check does see the whole row in one call:**
     - Gets. `HRegion.get` and `RSRpcServices.get` call `scanner.next(results)` with the default
       context, which has only a batch limit (`RegionScannerImpl.java:124`, `:248-251`).
     - Multi-gets: the check applies to each Get, not to the whole `multi` RPC.
     - Scans whose filter has `hasFilterRow()`. They are forced to the `BETWEEN_ROWS` scope
       (`RegionScannerImpl.java:462-470`).
     - Clients that do not handle partial results.
   - **Not applied:**
     - compaction and flush scanners (`matcher.isUserScan()` is false);
     - cells skipped by the offset, filters or version and delete handling (they are not added and not counted);
     - the seek-stage check when lazy seek (explicit columns) or `hbase.storescanner.parallel.seek.enable` is used (`:420-424`, `:438-439`).
   - **Concurrency.** The limit applies to each request. With `hbase.regionserver.handler.count` = 30
     (`hbase-default.xml:199-200`), up to 30 × (limit + one cell) can be held at once. At the 1 GiB
     default, that is far more than a normal heap.
   - **Blocks read past the limit.** Blocks that `heap.next()` reads ahead after the last counted cell are
     not counted. They add at most about one HFile block per store file.

**A4. Other consumers.** These use the same RegionServer memory outside this constraint's control:
- the memstores (`hbase.regionserver.global.memstore.size`);
- the block cache (`hfile.block.cache.size`, BucketCache);
- RPC call queues and request buffers (`hbase.ipc.server.max.callqueue.size`, `hbase.ipc.max.request.size`, 256 MiB default, `RpcServer.java:196`);
- the scanner size limits (`hbase.server.scanner.max.result.size` and `hbase.client.scanner.max.result.size`), which govern partial-result scans;
- per-cell limits (`hbase.server.keyvalue.maxsize`, `hbase.client.keyvalue.maxsize`);
- the ByteBuffAllocator pool (`hbase.server.allocator.*`, `ByteBuffAllocator.java:69-75,184-185`);
- coprocessor `preGet`/`postGet` result lists;
- client-side assembly of partial results (client heap).

**A5. Evidence beyond the source.**
- HBASE-10925 "Do not OOME, throw RowTooBigException instead", fixed in 0.99.0. Its release note says
  RowTooBigException is thrown "if accumulated row size is > the configured hbase.table.max.rowsize
  (1G by default)": https://issues.apache.org/jira/browse/HBASE-10925
- The existing test `hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/TestRowTooBig.java`
  uses `HRegion.get` with a limit of 10 MiB. It covers 5 × 5 MiB cells in 5 HFiles (seek-stage check)
  and 1M × 10 B cells after a major compaction (`next()` check). It asserts only that the exception is
  thrown, not how much memory is retained.
- The javadoc of `HConstants.java:446-454` and the `hbase-default.xml` description quoted in A1.

## B. Verification solution

**B1. Claim under test.**
- **Main claim.** For a user Get of one row in one column family, the bytes the RegionServer adds to
  the result list (and, through them, the RegionServer memory allocated and retained to serve that
  Get) follow `hbase.table.max.rowsize`. The read is cut off with `RowTooBigException` as soon as the
  bytes added pass the limit L. The retained result is therefore at most L + one cell when the row is
  larger than L, and the whole row when the row is at most L.
- **Refutation.** The claim is wrong if a Get on a row larger than L succeeds, or if its allocation or
  retained bytes stay at about the full row size, whatever L is.

### B2. Unit tier

**B2a. Environment and build.**
- **Platform:** Linux, JDK 8 (or 11), Maven ≥ 3.5.0.
- **Copy the tree** to local disk, never into the shared tree:
  `rsync -a ~/hbase-2.6.7/ /mydata/rowsize-s4/hbase-src/` (any local directory with ≥ 20 GB free;
  called `$SRC` below).
- **Build:** `cd $SRC && mvn -pl hbase-server -am install -DskipTests -Dhadoop.profile=3.0`.
- **Test source:** new file
  `$SRC/hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/TestRowSizeCapVerification.java`.
  It goes in package `org.apache.hadoop.hbase.regionserver`, so it can call `StoreScanner.next` and
  `HStore.getScanner` directly. It uses JUnit 5 tags like `TestRowTooBig`.
- **Run:** `mvn -pl hbase-server test -Dhadoop.profile=3.0 -PrunMediumTests -Dtest=TestRowSizeCapVerification`.
  If surefire reports 0 tests, add `-Dsurefire.firstPartGroups= -Dsurefire.secondPartGroups=`.
- **JVM:** the surefire default heap is enough. The largest row is 32 MiB.
- **Data:** `HBaseTestingUtility.createLocalHTU()` writes under `$SRC/hbase-server/target/test-data/`
  on local disk. Expect about 300 MB.

**B2b. Knobs.**
- **Varied value:** L = `hbase.table.max.rowsize`. It is set with `conf.setLong(HConstants.TABLE_MAX_ROWSIZE_KEY, L)`
  on a fresh `Configuration` copy **before** each region is created, because `ScanInfo` is built at store open.
- **Values:**

  | L | Value in bytes | Why |
  |---|---|---|
  | unset | 1 GiB = 1,073,741,824 | Default. Above the row size, so nothing should fire. |
  | 64 MiB | 67,108,864 | Above the row, so no cut-off. |
  | 16 MiB | 16,777,216 | Half the row. |
  | 4 MiB | 4,194,304 | One eighth of the row. It is still ≥ 2 cells, so the seek-stage check does not fire on the one-file layout. |

- **Fixed:** one CF `f`, no compression, default block size 64 KiB (each 1 MiB cell becomes its own
  about 1 MiB block), `Get.setCacheBlocks(false)`.

**B2c. Workload.**
- **Layout A (exercises the `next()` check).**
  - Row `row1` gets 32 cells, qualifiers `q0000`..`q0031`, each value 1,048,576 zero bytes.
  - Write them with `region.put` as 32 Puts, calling `region.flush(true)` after every 8. Then call
    `region.compact(true)`, which leaves 1 HFile and an empty memstore.
  - Cell size: s = estimatedSerializedSizeOf = 4 + 4 + keylen + vlen + 4. Here keylen = 2 + 4 (row) + 1 + 1 (fam) +
    5 (qual) + 8 + 1 = 22, so s = 1,048,610 B. The test logs the exact s of the first cell it gets.
  - Row size R = 32 s = 33,555,520 B.
  - The throw comes at the first n with n·s > L, so n(L) = floor(L/s) + 1:
    - L = 4 MiB: 3s = 3,145,830 ≤ L and 4s = 4,194,440 > L, so n = 4.
    - L = 16 MiB: 15s = 15,729,150 ≤ L and 16s = 16,777,760 > L, so n = 16.
    - L = 64 MiB and 1 GiB: R < L, so there is no throw.
- **Layout B (exercises the seek check).**
  - Same row with 8 cells (`q0000`..`q0007`), with a flush after **each** Put and no compaction. This
    gives 8 HFiles of one 1 MiB cell each.
  - Run it with L = 4 MiB and L = 16 MiB.
  - Use a Get with no columns, so the seek is not lazy (`StoreScanner.java:275-277`).
  - With L = 4 MiB, four sought files give a sum of 4s = 4,194,440 ≥ L, so the throw comes before the 5th seek, inside `getScanner`.
- **Layout B′.** Layout B with all 8 columns named in the Get (`addColumn`), so the seek is lazy and
  the seek check is skipped. The `next()` check still applies.

**B2d. Observables and instruments.**
1. **The operand itself.** Give `StoreScanner.next` a recording list:
   `class RecordingList extends ArrayList<Cell> { long bytes; int n; @Override public boolean add(Cell c){ bytes += PrivateCellUtil.estimatedSerializedSizeOf(c); n++; return super.add(c);} }`.
   - `StoreScanner.java:667` calls `outResult.add(cell)` before line 671 adds the same `cellSize`.
     So after the call returns, or after it throws, `rec.bytes` equals `totalBytesRead` at the last check.
   - The scanner is opened as
     `StoreScanner ss = (StoreScanner) region.getStore(FAM).getScanner(new Scan(get), null, region.getReadPoint(IsolationLevel.READ_COMMITTED));`.
     Then call `ss.next(rec, ScannerContext.newBuilder().build())` in a try/catch for `RowTooBigException`, with `ss.close()` in finally.
   - Record: whether it threw, where (constructor/`getScanner` or `next`), `rec.n`, `rec.bytes`, and the
     "already have process row cells = N" number from the exception message.
2. **Memory allocated to serve a whole `region.get`.** This is the full HRegion path, including the clone at `HRegion.java:7550-7552`.
   - Measure the delta of `ByteBuffAllocator.HEAP.getHeapAllocationBytes()` around `region.get(get)`.
     This counts HFile block buffers (`HFileBlock.java:1699-1700,1805`).
   - Measure the delta of `((com.sun.management.ThreadMXBean) ManagementFactory.getThreadMXBean()).getThreadAllocatedBytes(Thread.currentThread().getId())`.
     This counts all heap the calling thread allocates. `region.get` runs on the calling thread.
   - Do one warm-up Get, then take the median of 5 Gets for each L.
3. **Cannot be observed directly:** the live retained set during the call. Allocation is used as its
   upper-bound proxy. The live set is checked in the cluster tier.

**B2e. Procedure.**
1. Copy and build (B2a).
2. Write `TestRowSizeCapVerification` with the following methods. Each method creates its own region
   with `HBaseTestingUtility.createRegionAndWAL(RegionInfoBuilder.newBuilder(tn).build(), HTU.getDataTestDir(name), conf, td)`
   and closes it in finally with `HBaseTestingUtility.closeRegionAndWAL(region)`:
   - `operandLayoutA_L{default,64M,16M,4M}`: build layout A, run instrument 1, print one line
     `L=<L> layout=A threw=<bool> at=<next|ctor> n=<rec.n> bytes=<rec.bytes> s=<first cell size>`.
   - `allocLayoutA_L{default,16M,4M}`: build layout A, run instrument 2 on `region.get(new Get(row1).setCacheBlocks(false))`.
     Catch `RowTooBigException`. Print `L=<L> heapAllocDelta=<..> threadAllocDelta=<..> outcome=<OK cells=k | RTBE>`.
   - `seekLayoutB_L{16M,4M}` and `lazyLayoutB_L4M`: as instrument 1 on layouts B and B′.
3. Run (B2a command). Collect the printed lines from `hbase-server/target/surefire-reports/*TestRowSizeCapVerification-output.txt`.
4. Delete `$SRC/hbase-server/target/test-data/` afterwards.

**B2f. Predictions.** s ≈ 1,048,610 B and R = 33,555,520 B.

| Case | Prediction |
|---|---|
| A, L = 1 GiB / 64 MiB | No exception. `rec.n` = 32, `rec.bytes` = R. |
| A, L = 16 MiB | `RowTooBigException` from `next`. `rec.n` = 16, `rec.bytes` = 16,777,760 (= L + 544 B, which is less than one cell over L). The message reports cells = 16. |
| A, L = 4 MiB | Throws from `next`. `rec.n` = 4, `rec.bytes` = 4,194,440. |
| Relation | For every L < R: L < `rec.bytes` ≤ L + s. For L ≥ R: `rec.bytes` = R. |
| B, L = 4 MiB | Throws while constructing the scanner (`getScanner`), with `rec.n` = 0. |
| B, L = 16 MiB | No throw. `rec.n` = 8. |
| B′, L = 4 MiB | No seek-stage throw. Throws from `next` with `rec.n` = 4. |
| Allocation | `heapAllocDelta(1 GiB)` ≥ 32 × 1 MiB (≥ 33.5 MB; every block is read). `heapAllocDelta(L)` for L = 16 MiB is between 16 × 1 MiB and 19 × 1.1 MiB, and for L = 4 MiB between 4 × 1 MiB and 7 × 1.1 MiB. That is (n + 0..3) blocks of about 1 MiB, allowing read-ahead of the next block. `threadAllocDelta` scales the same way: ratio(L = 16 MiB) / ratio(default) ≤ 0.65 and ratio(L = 4 MiB) / ratio(default) ≤ 0.25. |

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| `rec.bytes` just above L (≤ L + s) and an exception for L < R; the full row for L ≥ R | Mechanism works as traced. The claim holds at the operand level. |
| Allocation deltas scale with min(n(L), 32) blocks | The cap governs the memory allocated to serve the Get. The claim holds. |
| A Get with L < R succeeds, or `rec.bytes` ≫ L + s | Claim refuted: the check does not fire, or fires late. |
| Exception thrown, but `heapAllocDelta` about equal to the default run for every L | Claim refuted for memory: all data is read and allocated before the check, so the check limits only the reply. |
| Layout B, L = 4 MiB fails to throw in the constructor | The seek-stage check (`:428`) does not work as traced. A3 step 3 is wrong; this does not by itself refute B1. |
| `rec.n` = 32 for L = 16 MiB with the default 1 GiB in effect | The knob was not applied: the configuration was set after store open. Fix the setup; this is not a refutation. |

**B2h. Controls.**
- The default-L run is the positive control on the same data. It shows that the full row is read and allocated when there is no cap.
- Layout B′ separates the seek check from the `next()` check.
- `setCacheBlocks(false)`, a warm-up Get and the median of 5 rule out block-cache hits that would hide block allocations.
- A single HFile after major compaction rules out multi-file seek effects in layout A.
- Each L gets a fresh region and configuration copy, so no stale `ScanInfo` is reused.

### B3. Cluster tier

**B3a. Environment and build.**
- **Host:** one Linux host with at least 8 GB free RAM and 4 GB free local disk.
- **Build the distribution** in `$SRC` (the local copy from B2a):
  `mvn clean install -DskipTests -Dhadoop.profile=3.0 && mvn package assembly:single -DskipTests -Dhadoop.profile=3.0`.
  Unpack `hbase-assembly/target/hbase-2.6.7-bin.tar.gz` into `/mydata/rowsize-s4/hbase` (`$HB`).
- **Mode:** pseudo-distributed on the local filesystem. The daemons are HQuorumPeer, HMaster and
  HRegionServer, each a separate JVM, so the RegionServer heap is measured alone.
- **`$HB/conf/hbase-site.xml`:**
  - `hbase.cluster.distributed` = `true`
  - `hbase.rootdir` = `file:///mydata/rowsize-s4/data/root`
  - `hbase.wal.dir` = `file:///mydata/rowsize-s4/data/wal`
  - `hbase.tmp.dir` = `/mydata/rowsize-s4/data/tmp`
  - `hbase.zookeeper.property.dataDir` = `/mydata/rowsize-s4/data/zk`
  - `hbase.unsafe.stream.capability.enforce` = `false`
  - `hbase.zookeeper.quorum` = `localhost`
  - `hbase.server.allocator.pool.enabled` = `false`. All block buffers are then on heap and counted in
    `ByteBuffAllocatorHeapAllocationBytes` (`ByteBuffAllocator.java:295-310`). Without this, the pooled
    off-heap buffers would split the accounting.
  - `hbase.rpc.timeout` = `180000`
- **`$HB/conf/hbase-env.sh`:**
  - `export HBASE_LOG_DIR=/mydata/rowsize-s4/logs`
  - `export HBASE_PID_DIR=/mydata/rowsize-s4/pids`
  - `export HBASE_HEAPSIZE=1g` (Master and ZooKeeper)
  - `export HBASE_REGIONSERVER_OPTS="-Xms2g -Xmx2g -XX:+UseG1GC -XX:NativeMemoryTracking=summary -Xloggc:/mydata/rowsize-s4/logs/rs-gc.log -XX:+PrintGCDetails -XX:+PrintGCDateStamps"`.
    On JDK 11, replace the last three flags with `-Xlog:gc*:file=/mydata/rowsize-s4/logs/rs-gc.log:time,uptime`.
    `bin/hbase` puts `$HBASE_OPTS` after the heap settings (`bin/hbase:870,897`), so this `-Xmx2g` wins.
- **Note on OOM:** `bin/hbase` adds `-XX:OnOutOfMemoryError="kill -9 %p"` (`bin/hbase:897`). An OOM
  kills the RegionServer.
- **Ports:** the defaults are 2181, 16000/16010 and 16020/16030. If they are taken on a shared host,
  set `hbase.zookeeper.property.clientPort`, `hbase.master.port`, `hbase.master.info.port`,
  `hbase.regionserver.port` and `hbase.regionserver.info.port` to free values.
- **Client program `BigRowTool.java`** in `/mydata/rowsize-s4/client/`, compiled with
  `javac -cp "$($HB/bin/hbase classpath)" BigRowTool.java`. It does the following:
  - `put <table> <row> <cells> <valueBytes>`: writes `cells` cells, qualifiers `q%04d`, values of
    zero bytes, in Puts of 16 cells (16 MiB, below the 256 MiB request limit; each cell below the 10 MiB cell limit).
  - `get <table> <row> <threads> <seconds>`: each thread loops
    `Result r = table.get(new Get(row).setCacheBlocks(false))` until the deadline.
    - On success it prints `OK cells=<r.size()> bytes=<sum of r.rawCells() serialized sizes> ms=<latency>`.
    - On `IOException` it prints `FAIL <exception class> <first 200 chars of message>`. It sets
      `hbase.client.operation.timeout=300000`. It runs with `java -Xmx6g -cp "$($HB/bin/hbase classpath):."`.

**B3b. Knobs.**
- **Varied value:** L = `hbase.table.max.rowsize` at the table level, applied online with
  `alter 'bigrow_t', CONFIGURATION => {'hbase.table.max.rowsize' => '<L>'}`. `alter` reopens the
  region, which rebuilds `ScanInfo`. Do not use `update_config`; it does not reach `ScanInfo` (A1).
  Check the value with `describe 'bigrow_t'`. Before each measurement, wait until
  `is_enabled 'bigrow_t'` is true and the region is online.
- **Values:**

  | L | Why |
  |---|---|
  | Unset (1 GiB default) | Uncapped, because the row is 256 MiB < 1 GiB. |
  | 64 MiB = 67,108,864 | One quarter of the row. |
  | 16 MiB = 16,777,216 | One sixteenth of the row. |

- **Alternative:** to confirm that the site key works too, put L = 16 MiB in `hbase-site.xml` and
  restart with `stop-hbase.sh`, then `start-hbase.sh`, with the table attribute removed:
  `alter 'bigrow_t', METHOD => 'table_conf_unset', NAME => 'hbase.table.max.rowsize'`.

**B3c. Workload.**
- **Setup:**
  - `create 'bigrow_t', {NAME => 'f'}`.
  - `BigRowTool put bigrow_t bigrow 256 1048576`. This writes R = 256 × s with
    s = 4 + 4 + (2 + 6 + 1 + 1 + 5 + 8 + 1) + 1,048,576 + 4 = 1,048,612 B, so R = 268,444,672 B
    (about 256 MiB). The WAL plus HFiles take about 0.8 GB on disk.
  - `BigRowTool put bigrow_t smallrow 4 1048576`. This is the small-row control, about 4 MiB.
  - `flush 'bigrow_t'`, then `major_compact 'bigrow_t'`, then poll `compaction_state 'bigrow_t'` until
    `NONE`. This leaves one HFile.
- **Expected cut-off:** for L < R, n(L) = floor(L/s) + 1:
  - L = 16 MiB: 15s = 15,729,180 ≤ L < 16s = 16,777,792, so n = 16.
  - L = 64 MiB: 63s = 66,062,556 ≤ L < 64s = 67,111,168, so n = 64.
- **Run 1, per-Get cost (T = 1):** `get bigrow_t bigrow 1 60` for each L.
- **Run 2, concurrency stress (T = 4):** `get bigrow_t bigrow 4 120` for L = 16 MiB first, then for the
  default. The uncapped run is expected to kill the RegionServer. Uncapped demand is about 4 Gets in
  flight × (R of block buffers referenced + about R of response cell block) ≈ 2 GiB, which is at or
  above the 2 GiB heap.
- **Run 3, controls (L = 16 MiB):**
  - `get bigrow_t smallrow 1 30`;
  - a scan of `bigrow` with the default client (partials): `scan 'bigrow_t', {STARTROW => 'bigrow', LIMIT => 1}` in the shell, counting the cells;
  - a scan of `bigrow` with a filter that has `hasFilterRow()`, for example
    `SingleColumnValueFilter` on `f:q0000` with `filterIfMissing=true`, through the shell
    `scan 'bigrow_t', {FILTER => "SingleColumnValueFilter('f','q0000',=,'binary:x',true,true)"}`.
    The filter does not match, but the whole row must be read before the filter decides.

**B3d. Observables and instruments.**
1. **RegionServer allocator counter.** Read `ByteBuffAllocatorHeapAllocationBytes` from
   `curl -s 'http://localhost:16030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=Server'`. The
   value is live (`MetricsRegionServerWrapperImpl.java:1216-1218`). Sample it before and after each
   run, and divide the delta by the number of Gets completed or failed, as counted from the client
   output. This gives bytes of HFile block buffers allocated per Get.
2. **RegionServer heap.**
   - Run `jstat -gc <rs-pid> 200` during each run. Heap used = S0U + S1U + EU + OU. Record the peak and the baseline.
   - From the GC log, take the **maximum heap occupancy after GC** during the run. This is the live
     set, so it is the retained bytes.
   - Run `jcmd <rs-pid> VM.native_memory summary` before and after each run to check that direct and
     internal memory do not move much.
3. **RegionServer survival.** Check `jps` for HRegionServer after each run, and grep the RS log for
   `RowTooBigException`, `OutOfMemoryError` and `Max row size allowed`.
4. **Client side:** the counts of OK and FAIL lines, cells and bytes per OK line, and latency.
5. **Cannot be observed directly:** the exact per-Get live set at the moment of the throw. It is
   bracketed by the allocation delta (upper bound of what was read) and by the post-GC occupancy.

**B3e. Procedure.**
1. Build and unpack (B3a). `mkdir -p /mydata/rowsize-s4/{data,logs,pids,client}`. Write the configuration.
2. Run `$HB/bin/start-hbase.sh`. `jps` should show HQuorumPeer, HMaster and HRegionServer. Find the
   RegionServer PID with `jps | awk '/HRegionServer/{print $1}'`.
3. Compile `BigRowTool`. Create the table, load both rows, flush, major compact and wait (B3c).
4. For L in (default, 64 MiB, 16 MiB):
   - `alter` (skip for the default), then `describe` to confirm the value;
   - read the allocator counter;
   - start `jstat` in the background, writing to `/mydata/rowsize-s4/logs/jstat-L<L>-T1.txt`;
   - run Run 1;
   - stop `jstat`, read the counter again, and note the GC-log time window.
5. With L = 16 MiB, do Run 3 (controls), then Run 2 with T = 4. Record survival.
6. Unset the table attribute so the default applies, `alter` and confirm, then do Run 2 with T = 4. Record
   survival and the peak after GC. If the RegionServer died, restart it with
   `$HB/bin/hbase-daemon.sh start regionserver` before any further runs.
7. Clean up: `disable 'bigrow_t'; drop 'bigrow_t'`, then `$HB/bin/stop-hbase.sh`. If needed, run
   `$HB/bin/hbase-daemon.sh stop regionserver|master|zookeeper`. Check that `jps` shows no HBase
   processes, then `rm -rf /mydata/rowsize-s4/data`.

**B3f. Predictions.** Here s = 1,048,612 B and R ≈ 268.4 MB. "Block" means one HFile block of one cell, about 1.05 MiB including header and checksums.

| L | Client result, T = 1 | Allocator delta per Get | Post-GC heap peak above baseline (T = 1) |
|---|---|---|---|
| default (1 GiB) | All OK, `cells=256`, bytes ≈ 268.4 MB | ≥ 256 blocks ≈ 270–285 MB | ≥ 200 MB. A GC during the reply sees ≥ R of block buffers still referenced. |
| 64 MiB | All FAIL with `RowTooBigException` and "process row cells = 64" | 64–67 blocks ≈ 67–74 MB | ≤ 100 MB |
| 16 MiB | All FAIL with `RowTooBigException` and "process row cells = 16" | 16–19 blocks ≈ 17–21 MB | ≤ 50 MB |

- **Relation:** the allocation per Get is proportional to min(n(L), 256). The ratio of default to 16 MiB is ≥ 12.
- **T = 4 at L = 16 MiB:** the RegionServer survives the 120 s run. The post-GC peak is ≤ baseline + 100 MB. All Gets fail fast, in under 1 s each.
- **T = 4 at the default:** the RegionServer is OOM-killed (missing from `jps`, `OutOfMemoryError` or a
  kill in the `.out` file), or it shows back-to-back full GCs with Gets taking more than 10 s. In both
  cases the post-GC peak is ≥ 1 GB.
- **Controls at L = 16 MiB:**
  - `smallrow` Gets are all OK with `cells=4`.
  - The default-client scan of `bigrow` returns all 256 cells with no exception (partials, A3 step 6).
  - The `hasFilterRow` scan fails with `RowTooBigException`.

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| Allocation and post-GC peak follow min(n(L), 256) blocks; capped Gets fail with the predicted cell counts; the RegionServer survives T = 4 when capped but not when uncapped | The limit governs the RegionServer memory used by a read of one big row. The claim holds. |
| Capped Gets fail, but the allocation per Get is about 256 blocks for every L | Refuted for memory. The row is read in full before the check, so the check bounds only the reply. |
| A capped Get returns OK with 256 cells | Refuted, or the knob was not applied. Check `describe` and the region reopen. If L is confirmed, the claim is refuted. |
| The uncapped run (positive control) does not move the allocation or heap well above the capped runs | The workload does not stress memory. The result is not confirmed; increase R (for example 512 cells) or T. |
| The RegionServer dies under T = 4 even with L = 16 MiB | Something other than this read is consuming memory (see B3h). Not a confirmation. Investigate the GC log and NMT. |
| The default-client scan returns 256 cells with no exception at L = 16 MiB | Expected scope limit (per `next()` call with partials). This does not refute B1, which is about Gets and whole-row reads. |

**B3h. Controls.**
- **Positive control:** the default-L Get of the same 256 MiB row on the same RegionServer shows that the workload does move memory when uncapped.
- **Small-row control:** shows that the cap does not affect rows below L.
- **`setCacheBlocks(false)`:** keeps the block cache from absorbing reads or retaining blocks between Gets.
- **Allocator pool disabled:** puts all block buffers on the heap, so one counter captures them.
- **NMT before and after:** rules out a hidden move to direct memory.
- **No writes during measurement:** the memstores stay empty after the flush and compaction.
- **Idle-RegionServer baseline:** a 60 s `jstat` sample before Run 1 gives the baseline heap.

**B4. Risks and cleanup.**
- **Disk:** the unit tier uses about 300 MB under `target/test-data`. The cluster tier uses about 1 GB
  under `/mydata/rowsize-s4/data` plus logs. Use local disk only, never shared storage or the source
  tree. Delete the directories afterwards.
- **Memory:** RegionServer 2 GB + Master 1 GB + ZooKeeper 1 GB + client 6 GB ≈ 10 GB at peak. Lower
  the client to `-Xmx4g` and T to 2 if the host has less memory. The uncapped T = 4 run is expected to
  OOM-kill the RegionServer. That is intended, and it only affects this test instance.
- **Ports:** the defaults may collide on a shared host; move them (B3a).
- **Leftovers:** at the end, run `stop-hbase.sh` and the `hbase-daemon.sh stop` commands; kill
  `jstat` and the `BigRowTool` JVMs. `jps` must show no HMaster, HRegionServer, HQuorumPeer or
  BigRowTool. The unit tier leaves no processes after surefire exits; check for stray surefire JVMs
  with `jps`.

## C. Sources read

- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/StoreScanner.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/ScanInfo.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HStore.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/StoreUtils.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegion.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RegionScannerImpl.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RSRpcServices.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/KeyValueHeap.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/ScannerContext.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MetricsRegionServerWrapperImpl.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/HFileBlock.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/ServerCall.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/RpcServer.java
- hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/TestRowTooBig.java
- hbase-server/src/test/java/org/apache/hadoop/hbase/HBaseTestingUtility.java
- hbase-common/src/main/java/org/apache/hadoop/hbase/HConstants.java
- hbase-common/src/main/java/org/apache/hadoop/hbase/PrivateCellUtil.java
- hbase-common/src/main/java/org/apache/hadoop/hbase/CellUtil.java
- hbase-common/src/main/java/org/apache/hadoop/hbase/io/ByteBuffAllocator.java
- hbase-common/src/main/resources/hbase-default.xml
- hbase-client/src/main/java/org/apache/hadoop/hbase/client/RowTooBigException.java
- hbase-client/src/main/java/org/apache/hadoop/hbase/shaded/protobuf/RequestConverter.java
- hbase-hadoop-compat/src/main/java/org/apache/hadoop/hbase/regionserver/MetricsRegionServerSource.java
- hbase-hadoop-compat/src/main/java/org/apache/hadoop/hbase/regionserver/MetricsRegionServerWrapper.java
- bin/hbase
- conf/hbase-env.sh
- pom.xml
- https://issues.apache.org/jira/browse/HBASE-10925
- https://raw.githubusercontent.com/apache/hbase/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/StoreScanner.java (checked that lines 194 and 428 match the local copy; line 682 is taken from `grep -n` on the local copy of the tag)

## D. Stage-4 feedback

none yet

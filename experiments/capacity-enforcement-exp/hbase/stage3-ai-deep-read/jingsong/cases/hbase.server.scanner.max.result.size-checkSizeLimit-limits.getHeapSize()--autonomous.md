# hbase.server.scanner.max.result.size — verification solution  <!-- file: cases/hbase.server.scanner.max.result.size-checkSizeLimit-limits.getHeapSize()--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | [`RSRpcServices.java:4241`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RSRpcServices.java#L4241), in `setReloadableGuardrails`. This line is not an if statement. It is the assignment `maxScannerResultSize = conf.getLong(HConstants.HBASE_SERVER_SCANNER_MAX_RESULT_SIZE_KEY, ...)`. The value is enforced at the main enforcement point [`ScannerContext.java:399-404`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/ScannerContext.java#L399-L404) (`checkSizeLimit`, limit-side operand `limits.getHeapSize()` at [L402](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/ScannerContext.java#L402)). That check is called per cell or per row by the scanners and once per row by the RPC loop in `RSRpcServices.scan` at [`RSRpcServices.java:3533-3538`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RSRpcServices.java#L3533-L3538). The file name uses `checkSizeLimit` / `limits.getHeapSize()`. |
| Pinned source | `rel/2.6.7` |
| Session / date | autonomous agent, 2026-12-07 |
| Estimate | `positive`. The key is the server-side bound on the bytes that one scan RPC collects into RegionServer memory: the `List<Result>`, the cells pinned with it, and the response cellblock built from it. When it is below the client's own max result size, each scan response stops at the first cell or row whose cumulative heap size reaches the key, so the bytes held per RPC are capped at about the key plus one cell. The cap is per RPC, not total, and a whole row overshoots it when partial results are not allowed. |
| Ground | — |

## A. Constraint trace

**A1. The constraint.**
- Name: `hbase.server.scanner.max.result.size`.
- Kind: configuration key.
- Declared as `HConstants.HBASE_SERVER_SCANNER_MAX_RESULT_SIZE_KEY` at
  [`HConstants.java:781-782`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-common/src/main/java/org/apache/hadoop/hbase/HConstants.java#L781-L782).
  The Java default `DEFAULT_HBASE_SERVER_SCANNER_MAX_RESULT_SIZE = 100 * 1024 * 1024` is at
  `HConstants.java:796`. The `hbase-default.xml` entry is at
  `hbase-common/src/main/resources/hbase-default.xml:1587-1594`, with value `104857600`. The
  description there says "Maximum number of bytes returned when calling a scanner's next method …
  when a single row is larger than this limit the row is still returned completely … a safety
  setting to protect the server from OOM situations."
- Unit: bytes (long).
- Default: 104,857,600 (100 MiB). The Java constant and the XML value are equal. At runtime the
  value from `hbase-default.xml` (loaded into every `Configuration`) wins over the
  `conf.getLong(..., DEFAULT)` fallback, but here they are the same.
- Where to set it: `hbase-site.xml` of the RegionServer. It is also read by the HMaster's
  `RSRpcServices` subclass, but only RegionServer scans matter here.
- Restart: not needed. `RSRpcServices` reads it at construction (`RSRpcServices.java:1300`, which
  calls `setReloadableGuardrails`, `:4236-4243`). It re-reads it on `onConfigurationChange`
  (`:1346-1351`), and `RSRpcServices` is registered as a configuration observer
  (`HRegionServer.java:2464`). So `update_config '<server>'` or `update_all_config` in `hbase shell`
  applies a changed `hbase-site.xml` online, to RPCs that start afterwards. The field is
  `private volatile long maxScannerResultSize` (`RSRpcServices.java:357`).
- Reader: the RegionServer, in `RSRpcServices`. It is also read in
  `RegionCoprocessorHost.java:216-218`, which only passes it to the quota estimator when a
  coprocessor asks for a scan quota check.
- Related sources of the same per-RPC limit, which are not the primary knob:
  - The client's `Scan.setMaxResultSize`. It defaults to `hbase.client.scanner.max.result.size`,
    2 MiB (`HConstants.java:774-775, 788`; `ConnectionConfiguration.java:136-137`). The client
    always fills it in (`HTable.java:315-317`; `RawAsyncTableImpl.java:644-646`).
  - The read quota's `OperationQuota.getMaxResultSize()` (`OperationQuota.java:114-116`). It is
    `Long.MAX_VALUE` when no quota is set (`NoopOperationQuota.java:78-85`).
  - The effective limit is the minimum of all three (A3).

**A2. What it caps.**
- Resource: RegionServer heap, plus off-heap memory when the RPC `ByteBuffAllocator` pool is on.
  It covers the results that one scan RPC (one `ScanRequest` / `next` call) accumulates and
  returns:
  - the `List<Result>` built in `RSRpcServices.scan`;
  - the HFile blocks and memstore chunks those cells pin until the response is sent;
  - the response cellblock that `ServerCall` builds from the cells (`ServerCall.java:307-321`).
    It is pooled (`ByteBuffAllocator`) when the reservoir is enabled, and a single heap
    `ByteBuffer` from `CellBlockBuilder.buildCellBlock` when it is disabled.
- The same key also bounds the response-cell bytes of a multi (batch Get) RPC (A3, step 7).
- Compared quantities, in `ScannerContext.checkSizeLimit`:
  - `progress.getHeapSize()` against `limits.getHeapSize()`. The left side is the sum of
    `cell.heapSize()` over cells added in this RPC (`StoreScanner.java:679`,
    `RegionScannerImpl.java:562`).
  - `progress.getDataSize()` against `limits.getDataSize()`. The left side is the sum of
    serialized cell sizes.
  - `progress.getBlockSize()` against `limits.getBlockSize()`. The left side is the HFile block
    bytes read in this RPC.
- Both the data and heap limits are set to `maxCellSize`, which is derived from the key. Since
  `heapSize >= serialized size` for every cell type (`KeyValue.java:2235-2247`,
  `ByteBufferKeyValue.java:263-268`), the heap operand trips first. The block limit gets
  `maxQuotaResultSize`, which is also derived from the key.

**A3. Mechanism.**
1. The value is loaded into `maxScannerResultSize` at
   [`RSRpcServices.java:4241`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RSRpcServices.java#L4241)
   (the target).
2. Per scan RPC, `RSRpcServices.scan(RpcController, ScanRequest)` computes
   `maxQuotaResultSize = Math.min(maxScannerResultSize, quota.getMaxResultSize())` at
   `RSRpcServices.java:3701`.
3. `scan(...)` (private, `:3370`) combines it with the client's request:
   `maxResultSize = min(scanner.getMaxResultSize(), maxQuotaResultSize)` when the client sent a
   positive value (`:3377-3381`). `scanner.getMaxResultSize()` is `Scan.getMaxResultSize()` from
   the request (`RegionScannerImpl.java:112, 218-219`).
   - **Consequence:** the server key binds only when it is smaller than the client's value, or the
     client sets none. With default client settings (2 MiB) the default server key (100 MiB) never
     binds.
4. It subtracts sizes already accumulated by a coprocessor `preScannerNext` (`:3437-3442`). It
   then sets `contextBuilder.setSizeLimit(sizeScope, maxCellSize, maxCellSize, maxBlockSize)`
   (`:3444`, `ScannerContext.java:489-495`). The size scope is `BETWEEN_CELLS` if the client
   handles partial results (all 2.x clients do: `RequestConverter.java:389, 408, 425`) and no
   coprocessor pre-filled results. Otherwise it is `BETWEEN_ROWS` (`:3399-3424`).
5. The check is
   [`ScannerContext.checkSizeLimit`, `ScannerContext.java:399-404`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/ScannerContext.java#L399-L404):
   `progress.getDataSize() >= limits.getDataSize() || progress.getHeapSize() >= limits.getHeapSize() || progress.getBlockSize() >= limits.getBlockSize()`.
   It is evaluated in three places:
   - inside the store scan after each included cell
     (`StoreScanner.java:679` increments the progress, `:720` and `:792` check `BETWEEN_CELLS`,
     and break out of the loop);
   - after each row or partial row in `RegionScannerImpl.nextInternal`
     (`RegionScannerImpl.java:358-361`, returning `SIZE_LIMIT_REACHED[_MID_ROW]`; and `:630` after
     filtered rows);
   - in the RPC loop:
     [`RSRpcServices.java:3533-3538`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RSRpcServices.java#L3533-L3538),
     `sizeLimitReached = scannerContext.checkSizeLimit(LimitScope.BETWEEN_ROWS)`, then
     `if (limitReached || !moreRows) { … break; }`.
6. Outcome when the limit is reached: the loop stops collecting. The results gathered so far
   (possibly a partial row, flagged `mayHaveMoreCellsInRow`) are returned with
   `moreResultsInRegion=true`, and the client issues another `next` RPC. If the limit is hit with
   no results (block limit only), a heartbeat or cursor is sent (`:3542-3555`). There is no error.
   It is a chunking cap. `rpcCall.incrementResponseCellSize(heapSizeProgress)` (`:3564`) records
   the amount, and `addResults` (`:646-662`) hands the cells to the cellblock builder.
   - Overshoot under `BETWEEN_CELLS`: the progress is checked after a cell is added, so one RPC
     holds at most `L + (one cell's heapSize)`.
7. Multi (batch Get) path: `doNonAtomicRegionMutation` uses the same `maxScannerResultSize`
   (`RSRpcServices.java:812`). Once the response cell size or the block bytes exceed it
   (`:822-826`), it returns `MultiActionResultTooLarge` for the remaining actions, so the client
   retries them. This only applies when the client supports retry-immediately.
8. Bypasses and overshoots:
   - (a) Any filter with `hasFilterRow()==true` switches the scope to `BETWEEN_ROWS`
     (`RegionScannerImpl.java:457-470`). A whole row is then collected however large it is,
     bounded only by `hbase.table.max.rowsize` (1 GiB default, `HConstants.java:449-454`,
     `StoreScanner.java:682-690`). The same happens when a coprocessor pre-filled results.
   - (b) The key binds only below the client's value (step 3).
   - (c) The cap is per RPC. Total memory is concurrency × L: up to `hbase.regionserver.handler.count`
     (30) handlers at once, plus finished responses still queued for the socket.
   - (d) `heapSize` and serialized size are estimates. The real cellblock is about the serialized
     size, and with the pool disabled `ByteBufferOutputStream` growth can transiently allocate
     more.
   - (e) Gets (single row) are not chunked by this key.

**A4. Other consumers.**
- Memstores (`hbase.regionserver.global.memstore.size`).
- Block cache (`hfile.block.cache.size`, BucketCache).
- RPC call queue and request buffers (`hbase.ipc.server.max.callqueue.size`,
  `hbase.ipc.max.request.size`).
- The `ByteBuffAllocator` pool. Its default size is handlers × 32 × 2 buffers of 65 KiB
  (`ByteBuffAllocator.java:163-186`); beyond that it allocates on the heap.
- Netty write buffers.
- Single-row Gets.
- Coprocessor-added results.
- Compaction and flush buffers.
- On the client: the scanner cache (bounded by the client's own max result size and caching).
- None of these is controlled by this key.

**A5. Evidence beyond the source.**
- `hbase-default.xml:1587-1594` (the description quoted in A1).
- In-tree tests that set the key to force chunking:
  - `hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/TestScannerBlockSizeLimits.java`
    (sets 4200 bytes, asserts RPC counts);
  - `hbase-server/src/test/java/org/apache/hadoop/hbase/client/TestMultiRespectsLimits.java`
    (sets 90 bytes, asserts `exceptions.multiResponseTooLarge` grows);
  - `TestAsyncTableBatchRetryImmediately.java` and `TestBlockBytesScannedQuota.java` (listed only).
- No JIRA or external document relied on.

## B. Verification solution

**B1. Claim under test.**
- When `hbase.server.scanner.max.result.size = L` is below the client's max result size, every
  scan RPC except the last returns cells whose summed heap size is in `[L, L + h)`, where `h` is
  the largest cell's heap size. The serialized payload per RPC is at most `L + h`.
- Consequently, the RegionServer memory held for one scan response (results, pinned blocks and
  the response cellblock) grows with L and stops growing with the table size once L is smaller
  than the table.
- The claim is wrong if an RPC carries materially more than `L + h` (outside the documented
  whole-row case), or if RS heap use per scan does not fall as L is lowered below the table size.

### B2. Unit tier

**B2a. Environment and build.**
- JDK 8 and Maven 3.5+.
- Copy the tree to local disk: `rsync -a ~/hbase-2.6.7/ /mydata/sms-unit/src/`. All work happens
  in this copy.
- Build:
  ```
  cd /mydata/sms-unit/src
  mvn -pl hbase-server -am install -DskipTests -Dhadoop.profile=3.0
  ```
- New test file:
  `hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/TestServerScannerMaxResultSizeCap.java`.
  It uses JUnit 5 with `@Tag(LargeTests.TAG)`, like `TestScannerBlockSizeLimits`.
- Run:
  ```
  mvn -pl hbase-server test -PrunAllTests -Dhadoop.profile=3.0 \
    -Dtest=TestServerScannerMaxResultSizeCap -DfailIfNoTests=false
  ```
  `-PrunAllTests` makes the LargeTests group eligible.
- Surefire's default fork JVM options are fine (about 20 MB of data).
- Set `java.io.tmpdir` / `test.build.data.basedirectory` to local disk if the tree's `target/`
  is not local; under `/mydata` it is.

**B2b. Knobs.**
- Server L, applied online in the same mini cluster:
  - 65,536 (64 KiB);
  - 1,048,576 (1 MiB);
  - 8,388,608 (8 MiB);
  - 104,857,600 (default; larger than the 20.6 MB table, so it does not bind).
- How each value is set:
  `Configuration c = new Configuration(rs.getConfiguration()); c.setLong(HConstants.HBASE_SERVER_SCANNER_MAX_RESULT_SIZE_KEY, L); rs.getRSRpcServices().onConfigurationChange(c);`.
  This is the same code path as `update_config`. Confirm the value took effect by reading the
  private field `maxScannerResultSize` through reflection.
- Client side: `Scan.setMaxResultSize(1L << 40)`, so the client value never binds, except in the
  positive control.

**B2c. Workload.**
- Table `capProbe`: one family `f`, a single region, data left in the memstore (no flush, so the
  block limit stays 0 and the heap operand is the one that binds).
- N = 2,000 rows `row-%08d`, each with one cell `f:q` holding a 10,240-byte value.
- Cell sizes:
  - Serialized KeyValue length is 4+4+26+10,240 = 10,274 B.
  - `heapSize` is about 10,274 + `align(FIXED_OVERHEAD)`, about 10,320 B, for MSLAB chunk-backed
    cells. Call this `h`; the test measures it from the first cell.
  - The table totals about 20.6 MB of heap-size progress.
- Each L ≤ 8 MiB is exceeded many times (20.6 MB / 8 MiB ≈ 2.5 RPCs' worth). Rows per RPC =
  `k = ceil(L/h)`:
  - L = 64 KiB: k = 7;
  - L = 1 MiB: k = 102;
  - L = 8 MiB: k = 813.
- Scan: `new Scan().setCaching(Integer.MAX_VALUE).setMaxResultSize(1L<<40).setAllowPartialResults(true).setCacheBlocks(false).setScanMetricsEnabled(true)`.
- Wide-row bypass table `capProbeWide`: one row with 500 cells `f:q0…q499` of 10,240 B each,
  about 5.16 MB of heap-size progress.

**B2d. Observables and instruments.**
- Primary: a test `RegionObserver` registered via `hbase.coprocessor.region.classes`
  (`CoprocessorHost.REGION_COPROCESSOR_CONF_KEY`).
  - Its `postScannerNext(ctx, s, results, limit, hasNext)` runs at the end of each scan RPC with
    exactly that RPC's `results` (`RSRpcServices.java:3594-3597`).
  - For tables whose names start with `capProbe`, it records `{Σ cell.heapSize(), Σ PrivateCellUtil.estimatedSerializedSizeOf(cell), #cells}`.
  - This is the check's own operand (heap progress) per RPC.
- Secondary: the client's `ScanMetrics.countOfRPCcalls` and `countOfBytesInResults`.
- Secondary: RS metric `ScanSize` (sub=Server). It is fed by `rpcCall.getResponseCellSize()`
  (`RSRpcServices.java:3564, 3580-3591`).
- Not observable here: the real cellblock bytes and the heap held. These are left to the cluster
  tier.

**B2e. Procedure.**
1. `@BeforeAll`: set the coprocessor key, `startMiniCluster(1)`, create both tables, and load the
   data with `Table.put` in batches of 100. No flush.
2. Test 1, the sweep. For each L in [64 KiB, 1 MiB, 8 MiB, 100 MiB]:
   - set L (B2b) and assert the reflected field equals L;
   - clear the recorder;
   - run the full scan of `capProbe` and assert 2,000 rows were returned;
   - log the recorder list and the client RPC count.
3. Test 2, positive control:
   - set server L back to 100 MiB;
   - scan with `Scan.setMaxResultSize(Lc)` for Lc in [64 KiB, 1 MiB, 8 MiB] (a cap known to bind,
     the client value at `RSRpcServices.java:3377-3378`);
   - record the same quantities.
4. Test 3, row bypass. With server L = 64 KiB, scan `capProbeWide` twice:
   - (a) no filter;
   - (b) with `new SingleColumnValueFilter(f, q0, CompareOperator.EQUAL, value).setFilterIfMissing(true)`,
     which has `hasFilterRow()==true`.
5. Test 4, multi path (optional):
   - set L = 64 KiB;
   - `table.get(List<Get>)` for 200 rows;
   - assert all 200 results come back;
   - assert the RPC metric `exceptions.multiResponseTooLarge` increased (as `TestMultiRespectsLimits`).
6. `@AfterAll`: `shutdownMiniCluster()`.

**B2f. Predictions.** With `h ≈ 10,320 B` (use the measured value):

| Server L | Non-final RPC heap operand | RPCs with results | Max serialized per RPC |
|---|---|---|---|
| 64 KiB | 7·h ≈ 72,240 (in [65,536, 75,856)) | ceil(2000/7) = 286 | ≈ 71,918 |
| 1 MiB | 102·h ≈ 1,052,640 | ceil(2000/102) = 20 | ≈ 1,047,948 |
| 8 MiB | 813·h ≈ 8,390,160 | ceil(2000/813) = 3 | ≈ 8,352,762 |
| 100 MiB | n/a (single RPC) | 1 | ≈ 20.6 MB (all rows) |

- The last RPC carries the remainder.
- The client `countOfRPCcalls` equals the table's RPCs with results plus at most 2 (open/close or
  an empty trailing call).
- Positive control: with client Lc, the same numbers as the server-L rows for the same value.
- Bypass:
  - (a) no filter: about ceil(500/7) = 72 RPCs, each ≤ L + h;
  - (b) SCVF: one RPC whose heap operand is about 500·h ≈ 5.16 MB, about 79× L.
- Refutation: any non-final RPC in tests 1 or 2 with operand ≥ L + h, or a count that does not
  shrink as L grows.

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| Every non-final RPC operand in [L, L+h), counts as in B2f, and the 100 MiB value returns all rows in 1 RPC | Mechanism works as traced; the claim is confirmed at the operand level. |
| Some non-final RPC operand ≥ L + h with no filterRow filter | The claim is wrong: overshoot beyond one cell. Inspect which check was skipped. |
| Server-L sweep identical to 100 MiB (1 RPC) while the client-Lc control chunks | The server key was not applied: the reload did not take effect, or the field was not read. Either way the claim is refuted for the online path. Retry with a mini cluster started with L in its conf before concluding. |
| Client-Lc control does not chunk either | Instrument or workload problem (not confirmed). |
| SCVF case returns the whole 5 MB row in one RPC | Expected documented bypass; it does not refute B1, which excludes filterRow scans. |

**B2h. Controls.**
- Reflection read of the field rules out a reload that did not apply.
- The client-Lc control shows the observer measures a known binding cap.
- The 100 MiB value shows the workload exceeds the small L values.
- Memstore-only data removes the block-size limit as a confounder.
- Optional: repeat test 1 after `admin.flush`. The block limit then may trip first, so expect the
  per-RPC operand ≤ L + one 64 KiB block + h.

### B3. Cluster tier

**B3a. Environment and build.**
- One Linux host, ≥ 8 GB RAM, with ≥ 5 GB free on local disk `/mydata`.
- Copy and build:
  ```
  rsync -a ~/hbase-2.6.7/ /mydata/sms/src/ && cd /mydata/sms/src
  mvn clean install -DskipTests -Dhadoop.profile=3.0
  mvn package assembly:single -DskipTests -Dhadoop.profile=3.0
  tar xzf hbase-assembly/target/hbase-2.6.7-bin.tar.gz -C /mydata/sms/
  ```
  `H=/mydata/sms/hbase-2.6.7` below.
- Mode: pseudo-distributed on the local filesystem. Daemons are one HMaster, one HRegionServer,
  and an HBase-managed ZooKeeper (`HQuorumPeer`).
- `$H/conf/hbase-site.xml`:

  | Key | Value |
  |---|---|
  | `hbase.cluster.distributed` | `true` |
  | `hbase.rootdir` | `file:///mydata/sms/rootdir` |
  | `hbase.wal.dir` | `file:///mydata/sms/wal` |
  | `hbase.tmp.dir` | `/mydata/sms/tmp` |
  | `hbase.zookeeper.property.dataDir` | `/mydata/sms/zk` |
  | `hbase.unsafe.stream.capability.enforce` | `false` |
  | `hbase.server.allocator.pool.enabled` | `false` |
  | `hbase.server.scanner.max.result.size` | `8388608` (initial) |

  `hbase.server.allocator.pool.enabled=false` puts the response cellblock on the heap as one
  buffer (`ServerCall.java:314-320`), so it is measurable with heap tools.
- `$H/conf/hbase-env.sh`:
  ```
  export HBASE_LOG_DIR=/mydata/sms/logs
  export HBASE_PID_DIR=/mydata/sms/pids
  export HBASE_MASTER_OPTS="-Xms1g -Xmx1g"
  export HBASE_REGIONSERVER_OPTS="-Xms3g -Xmx3g -Xmn256m -XX:+UseParallelGC -XX:NativeMemoryTracking=summary -verbose:gc -XX:+PrintGCDetails -XX:+PrintGCDateStamps -Xloggc:/mydata/sms/logs/rs-gc.log"
  ```
  Use JDK 8 GC flags; on JDK 11 replace the logging flags with `-Xlog:gc*:file=/mydata/sms/logs/rs-gc.log`.
  The 256 MB young generation means a large live response is promoted, or allocated directly,
  into the old generation and is visible in `OU`.
- Client probe `ScanProbe.java` in `/mydata/sms/probe-src/`. Compile:
  `javac -cp "$($H/bin/hbase classpath)" -d /mydata/sms/probe /mydata/sms/probe-src/ScanProbe.java`.
  - `load N` mode:
    - creates `capprobe` (family `f`,
      `setRegionSplitPolicyClassName("org.apache.hadoop.hbase.regionserver.DisabledRegionSplitPolicy")`,
      so the single region never splits);
    - writes N rows `row-%08d` with one 10,240-byte random value each through a `BufferedMutator`;
    - calls `admin.flush`.
  - `scan CLIENTMAX` mode:
    - opens an `AsyncConnection` and calls `getTable(tn).scan(scan, AdvancedScanResultConsumer)`
      with `new Scan().setAllowPartialResults(true).setCacheBlocks(false).setCaching(Integer.MAX_VALUE).setMaxResultSize(CLIENTMAX)`;
    - `onNext(Result[] rs, …)` is called once per RPC response
      (`AsyncScanSingleRegionRpcRetryingCaller.java:542`). It records `#cells`,
      `Σ cell.getSerializedSize()` and `Σ cell.heapSize()`. `onHeartbeat` records an empty entry;
    - at completion it prints the RPC count, total bytes, max / median / min per-RPC serialized
      bytes excluding the last RPC, and the full list to `/mydata/sms/out/probe-<tag>.csv`.
  - Run it as `HBASE_CLASSPATH=/mydata/sms/probe HBASE_HEAPSIZE=2g $H/bin/hbase ScanProbe …`.

**B3b. Knobs.**
- `hbase.server.scanner.max.result.size` ∈ {8,388,608 (8 MiB, set at startup), 1,048,576
  (1 MiB), 104,857,600 (default), 2,147,483,648 (2 GiB, larger than the table)}.
- Change between values online: edit `$H/conf/hbase-site.xml`, then
  `echo "update_all_config" | $H/bin/hbase shell -n`. Check:
  - the RS log has a "Reloading the configuration" line;
  - `curl -s http://localhost:16030/conf | grep -A1 hbase.server.scanner.max.result.size` shows
    the new value.
- The 8 MiB value is set at startup, which covers the restart path.
- Client max is 4,294,967,296 (4 GiB) so the client never binds, except in the positive control.

**B3c. Workload.**
- 30,000 rows × 10,274 B serialized = 308.2 MB of cell data (about 309.6 MB of heap-size
  progress) in one region. The HFile is about 310 MB under `/mydata/sms/rootdir`, the WAL about
  310 MB.
- Expected RPCs: about 37–39 at L = 8 MiB, about 294–300 at 1 MiB, 3–4 at 100 MiB, 1 (+1) at
  2 GiB.
- One scan takes seconds to a minute. Three repetitions per value.

**B3d. Observables and instruments.**
- (1) Per-RPC payload actually produced by the RS: the probe's per-`onNext` serialized bytes.
- (2) RS heap, with `RS=$(jps | awk '/HRegionServer/{print $1}')`:
  - `jcmd $RS GC.run` before each run, for a full-GC baseline;
  - `jstat -gc -t $RS 100 > /mydata/sms/out/jstat-<tag>.txt` during the run;
  - derived: `ΔOU = max(OU during run) − OU at baseline`;
  - derived: `peak used = max(S0U+S1U+EU+OU) − baseline used`;
  - the GC log's young-GC "after" occupancies inside the run window.
- (3) RS JMX at `http://localhost:16030/jmx`, before and after each run:
  - `Hadoop:service=HBase,name=RegionServer,sub=Server` → `ScanSize_max`, `ScanSize_num_ops`;
  - `…sub=IPC` → `ResponseSize_max`, `sentBytes`.
  - These histograms are snapshot per metrics period, so read them right after the run; they are
    secondary.
- (4) Optional: `jcmd $RS VM.native_memory summary` before and after, for Netty / direct growth.
- Not directly observable: the exact live bytes at each instant. ΔOU and post-GC occupancy bound
  them from below, and peak used bounds them from above (it includes garbage).

**B3e. Procedure.**
1. `mkdir -p /mydata/sms/{rootdir,wal,tmp,zk,logs,pids,out,probe}`.
2. Check that ports 2181, 16000, 16010, 16020 and 16030 are free (`ss -ltn`).
3. `$H/bin/start-hbase.sh`; wait for `jps` to show HMaster, HRegionServer and HQuorumPeer.
4. Load: `ScanProbe load 30000`. Check with `du -sh /mydata/sms/rootdir/data/default/capprobe`
   (about 300 MB).
5. For tag/L in the order 8 MiB (startup), 1 MiB, 100 MiB, 2 GiB, then back to 8 MiB:
   - (a) set L online (B3b, except the first);
   - (b) `jcmd $RS GC.run; sleep 5`; record a `jstat -gc $RS` baseline and the JMX `sentBytes`;
   - (c) start `jstat` sampling in the background;
   - (d) `ScanProbe scan 4294967296`;
   - (e) stop `jstat`, read JMX, and copy the GC-log lines of the window;
   - (f) repeat (b)–(e) three times.
6. Positive control:
   - set server L = 2 GiB;
   - run `ScanProbe scan 8388608`, so the client binds at 8 MiB;
   - then run `ScanProbe scan 4294967296` again as the not-capped reference.
7. `$H/bin/stop-hbase.sh`. Then `jps` must list no HMaster, HRegionServer or HQuorumPeer; kill
   any leftover with `kill <pid>`, then `kill -9` if needed.

**B3f. Predictions.**

| Server L | Non-final per-RPC serialized bytes | RPCs | ΔOU per run | Peak used − baseline |
|---|---|---|---|---|
| 1 MiB | in [0.95·1 MiB, 1 MiB + 75 KiB] | 294–300 | < 64 MB | < 300 MB (eden churn only) |
| 8 MiB | in [0.95·8 MiB, 8 MiB + 75 KiB] | 37–39 | < 64 MB | similar to 1 MiB |
| 100 MiB | in [0.95·100 MiB, 100 MiB + 75 KiB] | 3–4 | 100–400 MB | ≥ 100 MB |
| 2 GiB | single RPC ≈ 308.2 MB | 1 (+1 empty) | ≥ 300 MB | ≥ 300 MB |

- The 0.95 lower bound allows for the block limit (block bytes ≥ cell bytes) tripping slightly
  before the heap limit. The 75 KiB margin covers one cell plus one 64 KiB block.
- At 100 MiB the expected heap is one response buffer of about 100 MB plus pinned blocks.
- At 2 GiB the expected heap is the whole response cellblock plus pinned blocks.
- `ScanSize_max` tracks the per-RPC heap operand: about L for the capped values, about 309.6 MB
  for 2 GiB.
- Relation: per-RPC bytes and the heap measures rise with L until L exceeds the table, then flat.
  1 MiB and 8 MiB are indistinguishable in heap.
- Positive control (client 8 MiB with server 2 GiB) matches the server-8 MiB row.
- Refutation: a non-final RPC above L + 75 KiB at 1 MiB or 8 MiB, or ΔOU at 8 MiB within 100 MB
  of the 2 GiB case.

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| Per-RPC bytes ≤ L + 75 KiB at 1 MiB, 8 MiB and 100 MiB; 2 GiB delivers about 308 MB in one RPC; ΔOU small at 1–8 MiB and ≥ 300 MB at 2 GiB | Confirmed: the key caps per-response RS memory. |
| Per-RPC bytes exceed L + 75 KiB at a capped value | Refuted: the response is not capped by the key. |
| Per-RPC bytes capped, but ΔOU / peak at 8 MiB about the same as at 2 GiB | The cap governs the response but heap is dominated by something else. The claim is not confirmed for the actual resource; check block cache (should be off via `setCacheBlocks(false)`) and the memstore. |
| Online change had no effect (8 MiB pattern at every L) but the startup 8 MiB run was capped | The online reload path is broken; the cap itself holds. Repeat with restarts. |
| Positive control (client 8 MiB) not capped | Instrument problem; not confirmed. |
| 2 GiB run fails with `OutOfMemoryError` in the RS log | Consistent with the claim (the uncapped response exhausted the heap). Record it, and rerun with N = 20,000. |

**B3h. Controls.**
- The client-side cap is the known binding positive control.
- The 2 GiB run is the uncapped reference, on the same data and the same process.
- `jcmd GC.run` baselines.
- `setCacheBlocks(false)` keeps the block cache from retaining data.
- Data is flushed, so the memstore is empty.
- A single region with splits disabled keeps all chunks on one RS and one region.
- Repetitions and the return-to-8-MiB run check that the readings are repeatable.
- The allocator pool is disabled, so the response is not hidden in fixed off-heap buffers.
- Optional: rerun 8 MiB and 2 GiB with the pool enabled and watch
  `ByteBuffAllocatorPoolAllocationBytes` / `ByteBuffAllocatorHeapAllocationBytes` (sub=Server)
  and NMT.

**B4. Risks and cleanup.**
- Disk: the unit tier writes under `/mydata/sms-unit/src/hbase-server/target` (< 1 GB). The
  cluster tier writes about 1 GB of data and WAL, plus logs and the build (about 3 GB for the
  `.m2` and target directories). Nothing goes to shared storage; the source copy is local.
- Memory: RS 3 GB, master 1 GB, probe 2 GB, ZooKeeper default (about 1 GB max): ≤ 7 GB in total.
  The 2 GiB-limit run transiently needs about 1 GB of RS heap.
- Ports: HBase defaults (2181, 16000/16010, 16020/16030). If they are taken, change
  `hbase.zookeeper.property.clientPort`, `hbase.master.port`, `hbase.master.info.port`,
  `hbase.regionserver.port` and `hbase.regionserver.info.port`.
- Cleanup:
  - `$H/bin/stop-hbase.sh`;
  - `jps`: no HMaster, HRegionServer, HQuorumPeer or surefire `ForkedBooter` left;
  - `pkill -f ScanProbe` if a probe hung;
  - `rm -rf /mydata/sms /mydata/sms-unit` after results are copied.

## C. Sources read

- ~/writeup-hbase/playbook-autonomous.md
- ~/writeup-hbase/_TEMPLATE-autonomous.md
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RSRpcServices.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/ScannerContext.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/StoreScanner.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RegionScannerImpl.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RegionCoprocessorHost.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegionServer.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MetricsRegionServer.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/quotas/OperationQuota.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/quotas/NoopOperationQuota.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/quotas/DefaultOperationQuota.java (grep)
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/RpcServer.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/ServerCall.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/coprocessor/RegionObserver.java
- hbase-common/src/main/java/org/apache/hadoop/hbase/HConstants.java
- hbase-common/src/main/java/org/apache/hadoop/hbase/KeyValue.java
- hbase-common/src/main/java/org/apache/hadoop/hbase/ByteBufferKeyValue.java
- hbase-common/src/main/java/org/apache/hadoop/hbase/Cell.java
- hbase-common/src/main/java/org/apache/hadoop/hbase/PrivateCellUtil.java (grep)
- hbase-common/src/main/java/org/apache/hadoop/hbase/io/ByteBuffAllocator.java
- hbase-common/src/main/resources/hbase-default.xml
- hbase-client/src/main/java/org/apache/hadoop/hbase/client/HTable.java
- hbase-client/src/main/java/org/apache/hadoop/hbase/client/RawAsyncTableImpl.java
- hbase-client/src/main/java/org/apache/hadoop/hbase/client/Scan.java
- hbase-client/src/main/java/org/apache/hadoop/hbase/client/ConnectionConfiguration.java (grep)
- hbase-client/src/main/java/org/apache/hadoop/hbase/client/AdvancedScanResultConsumer.java
- hbase-client/src/main/java/org/apache/hadoop/hbase/client/AsyncScanSingleRegionRpcRetryingCaller.java (grep)
- hbase-client/src/main/java/org/apache/hadoop/hbase/shaded/protobuf/RequestConverter.java (grep)
- hbase-client/src/main/java/org/apache/hadoop/hbase/filter/SingleColumnValueFilter.java
- hbase-client/src/main/java/org/apache/hadoop/hbase/ipc/CellBlockBuilder.java (grep)
- hbase-hadoop-compat/src/main/java/org/apache/hadoop/hbase/regionserver/MetricsRegionServerSource.java (grep)
- hbase-hadoop-compat/src/main/java/org/apache/hadoop/hbase/ipc/MetricsHBaseServerSource.java (grep)
- hbase-hadoop-compat/src/main/java/org/apache/hadoop/metrics2/MetricHistogram.java (grep)
- hbase-hadoop2-compat/src/main/java/org/apache/hadoop/metrics2/lib/MutableHistogram.java (grep)
- hbase-hadoop2-compat/src/main/java/org/apache/hadoop/hbase/regionserver/MetricsRegionServerSourceImpl.java (grep)
- hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/TestScannerBlockSizeLimits.java
- hbase-server/src/test/java/org/apache/hadoop/hbase/client/TestMultiRespectsLimits.java
- conf/hbase-env.sh, conf/hbase-site.xml
- pom.xml (test profiles)

## D. Stage-4 feedback

none yet

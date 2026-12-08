# Scan_maxResultSize — verification solution  <!-- file: cases/Scan_maxResultSize-checkSizeLimit-limits.getHeapSize()--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | [`Scan.java:708`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-client/src/main/java/org/apache/hadoop/hbase/client/Scan.java#L708) as given. **The given line is not an if statement**: it is `this.maxResultSize = maxResultSize;` inside `Scan.setMaxResultSize(long)` (checked against the upstream file at the tag: identical). The constraint that line sets is followed to its main enforcement point, the size comparison in `ScannerContext.checkSizeLimit` ([`ScannerContext.java:399-404`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/ScannerContext.java#L399-L404)), consumed by the if statements [`StoreScanner.java:720`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/StoreScanner.java#L720) and [`RSRpcServices.java:3533-3538`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RSRpcServices.java#L3533-L3538). The nearest if statement in the file, `setFilter` at line 714 (batch vs. row filter), is a different constraint; see A6. |
| Pinned source | `rel/2.6.7` |
| Session / date | autonomous agent, 2026-12-07 |
| Estimate | `positive` — the per-scan `maxResultSize` (or, if unset, `hbase.client.scanner.max.result.size`, further min'd with `hbase.server.scanner.max.result.size`) caps the bytes of cells a RegionServer accumulates for one scan RPC (overshoot at most one cell), and the client's `ClientScanner` stops buffering once that many bytes are cached; the cap is lost only on row-granular paths (filters with `hasFilterRow()`, client stitching whole rows when partial results are not allowed). |
| Ground | — |

## A. Constraint trace

**A1. The constraint.**
- **Name:** the `Scan` field `maxResultSize` (named `Scan_maxResultSize`, because `maxResultSize` is also declared in `RegionScannerImpl.java:91` and as a local in `RSRpcServices.java:3376`). Kind: per-operation client API parameter (a field of the `Scan` object, carried in the RPC). Declared at [`Scan.java:141`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-client/src/main/java/org/apache/hadoop/hbase/client/Scan.java#L141) as `private long maxResultSize = -1;`; set by `setMaxResultSize` (`Scan.java:707-710`, the target line 708); copied by the copy constructor (`Scan.java:253`); read by `getMaxResultSize` (`Scan.java:697-698`).
- **Unit:** bytes (javadoc `Scan.java:701-706`). Compared on the server with the sum of `Cell.heapSize()` and with the sum of `PrivateCellUtil.estimatedSerializedSizeOf(cell)` (= serialized size + 4) of the cells collected in one RPC.
- **Default and derivation:** `-1` = "not set". When not set, the client fills it in when the scanner is opened from the connection default:
  - `HTable.getScannerInternal` (`HTable.java:315-317`) and `RawAsyncTableImpl.setDefaultScanConfig` (`RawAsyncTableImpl.java:644-646`) set it to `ConnectionConfiguration.scannerMaxResultSize`, read at `ConnectionConfiguration.java:136-137` from key **`hbase.client.scanner.max.result.size`** ([`HConstants.java:774-775`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-common/src/main/java/org/apache/hadoop/hbase/HConstants.java#L774-L775)), Java default `DEFAULT_HBASE_CLIENT_SCANNER_MAX_RESULT_SIZE = 2 * 1024 * 1024` (`HConstants.java:788`), `hbase-default.xml:1577-1585` value `2097152`. The two agree (2 MiB).
  - Server-side ceiling: key **`hbase.server.scanner.max.result.size`** ([`HConstants.java:781-782`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-common/src/main/java/org/apache/hadoop/hbase/HConstants.java#L781-L782)), default `100 * 1024 * 1024` (`HConstants.java:796`), `hbase-default.xml:1586-1594` value `104857600` (agree). Read into `RSRpcServices.maxScannerResultSize` at `RSRpcServices.java:4241-4242` in `setReloadableGuardrails`, called at start (`:1300`) and from `onConfigurationChange` (`:1349`), so it can be changed online with `update_config` / `update_all_config`.
  - Read quota: `quota.getMaxResultSize()` = `max(readAvailable, readConsumed)` (`OperationQuota.java:114-116`); with quotas off (`hbase.quota.enabled=false`, default, `QuotaUtil.java:70-71`) it is `Long.MAX_VALUE` (`NoopOperationQuota.java:78-85`), i.e. no effect.
  - Effective per-RPC limit on the server: `min(scan.maxResultSize, hbase.server.scanner.max.result.size, quota)` if the scan carries a value, else `min(server key, quota)` (`RSRpcServices.java:3376-3381`, `:3701`).
- **How set:** per scan in application code (`Scan#setMaxResultSize`), in `hbase shell` `scan 't', {MAX_RESULT_SIZE => n}` (`hbase-shell/src/main/ruby/hbase/table.rb:535,587`); the client default via `hbase.client.scanner.max.result.size` in the client's `hbase-site.xml` (or `Configuration.setLong`), read when a `Connection` is created (new connection needed); the server ceiling in the RegionServer's `hbase-site.xml` (restart or `update_config`).
- **Who reads it:** the client library (`ClientScanner`, `HTable`, `RawAsyncTableImpl`, `AsyncTableResultScanner`) and the RegionServer (`ProtobufUtil.toScan` `shaded/protobuf/ProtobufUtil.java:1122-1124` → `RegionScannerImpl.java:112` → `RSRpcServices.scan`). The client only sends it if `> 0` (`shaded/protobuf/ProtobufUtil.java:973-975`).

**A2. What it caps.** Heap (and, for pooled RPC buffers, possibly off-heap) memory per scan RPC:
1. **RegionServer:** the cells collected into the `List<Result>` for one `scan` RPC, and therefore the cell-block response built from them. The compared quantity is the scanner-context *progress*: `progress.heapSize` (sum of `cell.heapSize()`, `StoreScanner.java:679`) and `progress.dataSize` (sum of `estimatedSerializedSizeOf`, `StoreScanner.java:631,679`), both against the same limit `maxCellSize = maxResultSize − responseCellSize already accumulated` (`RSRpcServices.java:3437-3444`). The heap-size comparison binds first for normal cells, because `heapSize()` ≥ serialized size (e.g. `ByteBufferKeyValue.java:263-268`).
2. **Client:** the per-`loadCache` buffer of `Result`s in `ClientScanner` (`ClientScanner.java:440-557`): it stops issuing scan RPCs once the summed `calcEstimatedSize` (sum of `cell.heapSize()`, `ConnectionUtils.java:253-260`) of the cached results reaches `maxScannerResultSize` (`ClientScanner.java:130-134`, `:548-551`). With async prefetch the cache bound is `2 × maxResultSize` (`ClientAsyncPrefetchScanner.java:88-95,158-160`; `RawAsyncTableImpl.java:657-668` for `AsyncTable`).

**A3. Mechanism.**
1. `Scan.setMaxResultSize` stores the value ([`Scan.java:708`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-client/src/main/java/org/apache/hadoop/hbase/client/Scan.java#L708)). If ≤ 0 when the scanner opens, the client substitutes the connection default (`HTable.java:315-317`). The value goes into the `ScanRequest` protobuf (`ProtobufUtil.java:973-975`); every request also sets `clientHandlesPartials=true` and `clientHandlesHeartbeats=true` (`RequestConverter.java:389-390,408-409,425-426`).
2. Server: `RSRpcServices.scan` — the if [`RSRpcServices.java:3377-3381`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RSRpcServices.java#L3377-L3381) `if (scanner.getMaxResultSize() > 0) maxResultSize = Math.min(scanner.getMaxResultSize(), maxQuotaResultSize); else maxResultSize = maxQuotaResultSize;`.
3. Size scope: `BETWEEN_CELLS` when the client handles partials and no coprocessor pre-filled results, else `BETWEEN_ROWS` (`RSRpcServices.java:3406-3407,3421-3422`). The context is built with data, heap and block limits (`:3437-3449`); data and heap limits = `maxCellSize`, block limit = `maxQuotaResultSize` (server/quota only).
4. Accumulation: `StoreScanner.next` adds each included cell to the output and calls `scannerContext.incrementSizeProgress(cellSize, cell.heapSize())` (`StoreScanner.java:667-680`), then the if [`StoreScanner.java:720`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/StoreScanner.java#L720) `if (scannerContext.checkSizeLimit(LimitScope.BETWEEN_CELLS)) break LOOP;`.
5. **The comparison** ([`ScannerContext.java:399-404`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/ScannerContext.java#L399-L404)): `return !skippingRow && hasSizeLimit(checkerScope) && (progress.getDataSize() >= limits.getDataSize() || progress.getHeapSize() >= limits.getHeapSize() || progress.getBlockSize() >= limits.getBlockSize());` — the named operand is `limits.getHeapSize()` (the binding one; `limits.getDataSize()` holds the same value).
6. `RegionScannerImpl.populateResult` returns `SIZE_LIMIT_REACHED_MID_ROW` (`RegionScannerImpl.java:358-361`); the `Result` is created with `mayHaveMoreCellsInRow=true` (`RSRpcServices.java:3503-3504`); the RPC loop then checks `sizeLimitReached = scannerContext.checkSizeLimit(LimitScope.BETWEEN_ROWS)` and breaks (if [`RSRpcServices.java:3533-3538`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RSRpcServices.java#L3533-L3538)). The response heap size is recorded at `:3563-3565` and in the `scanSize` histogram (`:3590`, `MetricsRegionServerSourceImpl.java:240-242`).
7. Outcome when reached: the RPC returns early with what it has (no error); the scan continues on the next RPC. Overshoot: the check runs **after** a cell is added, so one RPC holds at most `limit + one cell`.
8. Client: `ClientScanner.loadCache` subtracts each cached result's heap estimate from `remainingResultSize` (`ClientScanner.java:495-500`) and stops when `remainingResultSize <= 0` and the cache is non-empty (if at `ClientScanner.java:548-551`). Note the client keeps looping if the server returned less than M (e.g. because the server ceiling is lower), so the client buffer follows the client-side M, while each server RPC follows `min(M, server ceiling)`.

**Bypasses / overshoots.**
- **Row filters:** if `filter.hasFilterRow()` the size and time scopes are forced to `BETWEEN_ROWS` (`RegionScannerImpl.java:457-470`), so a whole row is accumulated before the limit is checked: one RPC can hold `limit + one full row`, bounded only by `hbase.table.max.rowsize` (default 1 GiB, `HConstants.java:449,454`; `StoreScanner.java:682-690` throws `RowTooBigException`).
- **Coprocessor `preScannerNext` returning results:** partials disabled (`RSRpcServices.java:3406-3407`) → `BETWEEN_ROWS` scope.
- **One huge cell:** overshoot by its size (cells up to `hbase.client.keyvalue.maxsize`, 10 MiB default).
- **Client stitching:** with `allowPartialResults=false` (default) and no batch, the client uses `CompleteScanResultCache` (`ConnectionUtils.java:341-348`), which holds partial results until the row completes and does not count them against `remainingResultSize`, so the **client** buffers a full row regardless of M (the server still splits it into M-sized RPCs). The `hbase-default.xml` text "when a single row is larger than this limit the row is still returned completely" describes this client-visible behaviour (pre-HBASE-11544 it was also true on the server).
- **Async prefetch / AsyncTable:** client cache up to `2 × M`.
- **Concurrency:** the cap is per RPC; a RegionServer holds up to `handlers × limit` (`hbase.regionserver.handler.count`, default 30) transiently.

**A4. Other consumers.** RegionServer heap also holds memstores, block cache, RPC call queue (`hbase.ipc.server.max.callqueue.size`), WAL buffers; response cell blocks may come from the `ByteBuffAllocator` pool (`hbase.server.allocator.pool.enabled`, `ByteBuffAllocator.java:69`), which is off-heap and pooled, so a single RPC's buffer may not show as heap. The block-bytes limit (`progress.blockSize` vs `maxQuotaResultSize`) also stops RPCs for heavily filtered scans, independent of the user's M. The row-count `limit`, caching (`hbase.client.scanner.caching`, default `Integer.MAX_VALUE`), batch (`Scan.setBatch`) and the time limit (heartbeats) also end RPCs early. On the client the application's own retained `Result`s are outside this constraint.

**A5. Evidence beyond the source.**
- HBASE-11544 "[Ergonomics] hbase.client.scanner.caching is dogged and will try to return batch even if it means OOME" (fixed 1.1.0, 2.0.0) — introduced partial results / size limits mid-row: https://issues.apache.org/jira/browse/HBASE-11544
- HBASE-12976 "Set default value for hbase.client.scanner.max.result.size" (2 MiB default): https://issues.apache.org/jira/browse/HBASE-12976
- HBASE-13362 "Set max result size from client only (like scanner caching)" (server-side `hbase.server.scanner.max.result.size`): https://issues.apache.org/jira/browse/HBASE-13362
- Existing tests exercising the size limit with `setMaxResultSize`: `hbase-server/src/test/java/org/apache/hadoop/hbase/TestPartialResultsFromClientSide.java` (e.g. `testExpectedNumberOfCellsPerPartialResult`, `:310-335`; `testNoPartialResultsWhenRowFilterPresent`, `:517-519`).
- `hbase-default.xml:1577-1594` descriptions.

**A6. Note on the nearest if statement (`Scan.java:714`).** `setFilter` throws `IncompatibleFilterException` if `filter.hasFilterRow() && this.batch > 0` ([`Scan.java:714`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-client/src/main/java/org/apache/hadoop/hbase/client/Scan.java#L714)). It is an API-consistency check on `Scan.batch` (cells per `Result`, a count), not a memory/disk comparison; it does not bound usage itself. If the experiment meant line 714, this file does not cover it; a separate case would be needed.

## B. Verification solution

**B1. Claim under test.** For a scan whose rows can be split (no `hasFilterRow` filter), every scan RPC on the RegionServer carries cells whose summed `heapSize` is in `[L, L + one cell)` with `L = min(Scan.maxResultSize (or hbase.client.scanner.max.result.size if unset), hbase.server.scanner.max.result.size)` (last RPC of a region may be smaller), and a sync `ClientScanner` with `allowPartialResults(true)` buffers between `M` and `2M + one cell` bytes per `loadCache`, proportional to the client-side `M`; the cap does **not** hold per RPC for `hasFilterRow` filters (row-granular) or for the client buffer when partials are not allowed (whole row).

> **A7 (2026-12-08, stage-4 audit; scope note, the claim's cap is unchanged).** The *first* scan RPC of a scan is not
> sized by `L` when the scanner starts in pread mode (the default, `hbase.storescanner.use.pread=false`,
> `Scan.ReadType.DEFAULT`): `StoreScanner.next` adds every scanned cell's serialized size to `bytesRead`
> (`StoreScanner.java:631-632`) and, once `bytesRead > preadMaxBytes` (`hbase.storescanner.pread.max.bytes`, default
> `4 x blocksize` = 262,144 B, `ScanInfo.java:95`), calls `scannerContext.returnImmediately()` (`:633-643`), so the next
> loop iteration returns `TIME_LIMIT_REACHED` (`:619-624`, `ScannerContext.java:411-413`); the RPC ends as a heartbeat
> (`RSRpcServices.java:3534-3552`) and the sync `ClientScanner` stops its `loadCache` on a heartbeat with a non-empty
> cache (`ClientScanner.java:512-523`). The switch to stream read happens in `shipped()` (`StoreScanner.java:1269-1290,
> 1132-1141`), which the RPC callback runs when the response is set, before it is sent (`ServerCall.java:353-357`), so
> only the first RPC is affected. With this file's cells (65,573 B serialized) the first RPC carries **4 cells**
> (`4 x 65,573 = 262,292 > 262,144`) at every `L >= 262,144` (U1-U5, C1-C7); with a `hasFilterRow` filter the time scope is
> `BETWEEN_ROWS` (`RegionScannerImpl.java:463-470`), so the first RPC is one whole row (U6, C8). The first RPC is therefore
> never larger than `L + one cell`; B1's `[L, L + one cell)` lower end applies to every RPC except the first and the last
> of a region. (Cause of the "first response about 128 KiB whatever M" seen in orders 3 and 6, traced here from source.)

### B2. Unit tier

**B2a. Environment and build.** JDK 8, Maven ≥ 3.5. Copy the tree first: `rsync -a ~/hbase-2.6.7/ $RUN/src/` where `$RUN` is a directory on local disk with ≥ 20 GiB free (`df -h $RUN`). In `$RUN/src`: `mvn -pl hbase-server -am install -DskipTests -Dhadoop.profile=3.0`. Test file: `$RUN/src/hbase-server/src/test/java/org/apache/hadoop/hbase/client/TestScanMaxResultSizeCap.java`. JVM: surefire default (`-Xmx2200m`, `pom.xml:728,739`); set `-Djava.io.tmpdir=$RUN/tmp` via `-DargLine` is not needed — `HBaseTestingUtility` writes under `hbase-server/target/test-data` inside the copy (local disk).

> **A1 (2026-12-08, stage-4 audit; runbook, B2f/B2g unchanged by it).** Replaces the build line above: no `mvn install`
> from a case copy (it would overwrite the shared `~/.m2` 2.6.7 artifacts; the node's `~/.m2` already holds every 2.6.7
> module from the base build, `environment.md` §3). Source copy: `copy-source.sh pc75:$RUN/src` (from `pc63`), `$RUN =
> /mydata/jingsong-s4-hbase/Scan_maxResultSize-checkSizeLimit-limits.getHeapSize-run1`. JDK 8
> (`JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64`), Maven 3.6.3 online, `hadoop` off `PATH`. Test JVM: surefire's
> `hbase-surefire.argLine` (`-Xmx${surefire.Xmx}`, 2200m, `pom.xml:728,739`), no GC flag (Parallel GC on JDK 8);
> the test prints max heap, GC names and JVM args. The harness is `harness/run-unit.sh` (copies the test into the source
> copy, runs Maven, copies readings and surefire reports to `$RUN/unit/`) and `harness/check-unit.py` (checks the frozen
> bands of A3); pass/fail is read from the surefire counts (`Tests run / Failures / Errors`), not Maven's exit code.

**B2b. Knobs.**
| Run | `Scan.setMaxResultSize` (M) | client conf `hbase.client.scanner.max.result.size` | RS `hbase.server.scanner.max.result.size` | filter |
|---|---|---|---|---|
| U1 | 262144 (256 KiB) | default | default 100 MiB | none |
| U2 | 1048576 (1 MiB) | default | default | none |
| U3 | 4194304 (4 MiB) | default | default | none |
| U4 | not set (−1) | 524288 (512 KiB), via a second `Connection` built from a copied conf | default | none |
| U5 | 4194304 | default | 524288 (512 KiB), applied live via `rs.getRSRpcServices().onConfigurationChange(conf)` | none |
| U6 (bypass) | 262144 | default | default | `SingleColumnValueFilter(f, q00, NOT_EQUAL, "never")` (`hasFilterRow()==true`, `SingleColumnValueFilter.java:256-258`) |
Values span 16× and are all well above one cell (≈ 65.6 KB) and below the data per region (32 MiB), so each scan needs many RPCs.

**B2c. Workload.** One table `mrs`, family `f`, one region (no pre-split; 32 MiB stays below the default 10 GiB split size). 32 rows `row-00000`..`row-00031` × 16 qualifiers `q00`..`q15` × 65,536-byte random values = 512 cells, ≈ 32 MiB; then `admin.flush(T)` so cells come from an HFile. Per cell: key 25 bytes, serialized KeyValue 65,569 bytes, `estimatedSerializedSizeOf` 65,573, `heapSize` ≈ 65.6–65.7 KB (call it h). Every scan: `setAllowPartialResults(true)`, `setCacheBlocks(false)`, caching default (`Integer.MAX_VALUE`), full table. Cells per RPC = `ceil(L / h)`: U1 → 4, U2 → 16, U3 → 64, U4 → 8, U5 → 8, U6 → 16 (one whole row).

**B2d. Observables and instruments.** A `RegionObserver` loaded on the table records, per `postScannerNext` call (`RSRpcServices.java:3595-3596`, one call per scan RPC), `heap = Σ cell.heapSize()`, `data = Σ PrivateCellUtil.estimatedSerializedSizeOf(cell)`, cell count. These are the same formulas the server adds into `progress` (`StoreScanner.java:631,679`), so the per-call `heap` equals `progress.getHeapSize()` at the end of the RPC — the check's own usage-side operand. Also recorded: client `ScanMetrics` `RPC_CALLS` and `BYTES_IN_RESULTS`. The limit itself (`limits.getHeapSize()`) is not exposed; it is inferred as L.

**B2e. Procedure.**
1. Write the test (below), build as in B2a.
2. `mvn -pl hbase-server test -Dtest=TestScanMaxResultSizeCap -Dhadoop.profile=3.0` (from `$RUN/src`).
3. Read the printed `CALL run=… heap=… data=… cells=…` lines from `hbase-server/target/surefire-reports/org.apache.hadoop.hbase.client.TestScanMaxResultSizeCap-output.txt`.

```java
package org.apache.hadoop.hbase.client;

import java.util.*;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.*;
import org.apache.hadoop.hbase.client.metrics.ScanMetrics;
import org.apache.hadoop.hbase.coprocessor.*;
import org.apache.hadoop.hbase.filter.SingleColumnValueFilter;
import org.apache.hadoop.hbase.regionserver.*;
import org.apache.hadoop.hbase.testclassification.*;
import org.apache.hadoop.hbase.util.Bytes;
import org.junit.*;
import org.junit.experimental.categories.Category;

@Category({ MediumTests.class, ClientTests.class })
public class TestScanMaxResultSizeCap {
  @ClassRule
  public static final HBaseClassTestRule CLASS_RULE =
    HBaseClassTestRule.forClass(TestScanMaxResultSizeCap.class);
  private static final HBaseTestingUtility UTIL = new HBaseTestingUtility();
  private static final TableName T = TableName.valueOf("mrs");
  private static final byte[] F = Bytes.toBytes("f");
  static final List<long[]> CALLS = Collections.synchronizedList(new ArrayList<>());

  public static final class SizeRecorder implements RegionCoprocessor, RegionObserver {
    @Override public Optional<RegionObserver> getRegionObserver() { return Optional.of(this); }
    @Override
    public boolean postScannerNext(ObserverContext<RegionCoprocessorEnvironment> c,
        InternalScanner s, List<Result> results, int limit, boolean hasNext) {
      long heap = 0, data = 0, cells = 0;
      for (Result r : results) for (Cell cell : r.rawCells()) {
        heap += cell.heapSize(); data += PrivateCellUtil.estimatedSerializedSizeOf(cell); cells++;
      }
      if (cells > 0) CALLS.add(new long[] { heap, data, cells });
      return hasNext;
    }
  }

  @BeforeClass
  public static void setUp() throws Exception {
    UTIL.startMiniCluster(1);
    TableDescriptor td = TableDescriptorBuilder.newBuilder(T)
      .setColumnFamily(ColumnFamilyDescriptorBuilder.of(F))
      .setCoprocessor(SizeRecorder.class.getName()).build();
    UTIL.getAdmin().createTable(td);
    Random rnd = new Random(1);
    try (Table t = UTIL.getConnection().getTable(T)) {
      for (int r = 0; r < 32; r++) {
        Put p = new Put(Bytes.toBytes(String.format("row-%05d", r)));
        for (int q = 0; q < 16; q++) {
          byte[] v = new byte[65536]; rnd.nextBytes(v);
          p.addColumn(F, Bytes.toBytes(String.format("q%02d", q)), v);
        }
        t.put(p);
      }
    }
    UTIL.getAdmin().flush(T);
  }

  @AfterClass
  public static void tearDown() throws Exception { UTIL.shutdownMiniCluster(); }

  private void run(String name, Connection conn, long m, boolean rowFilter) throws Exception {
    CALLS.clear();
    Scan scan = new Scan().setAllowPartialResults(true).setCacheBlocks(false);
    scan.setScanMetricsEnabled(true);
    if (m > 0) scan.setMaxResultSize(m);
    if (rowFilter) scan.setFilter(new SingleColumnValueFilter(F, Bytes.toBytes("q00"),
      CompareOperator.NOT_EQUAL, Bytes.toBytes("never")));
    long n = 0;
    try (Table t = conn.getTable(T); ResultScanner rs = t.getScanner(scan)) {
      for (Result r; (r = rs.next()) != null;) n += r.rawCells().length;
      ScanMetrics sm = rs.getScanMetrics();
      System.out.println("RUN " + name + " cells=" + n + " rpcCalls=" + sm.countOfRPCcalls.get()
        + " bytesInResults=" + sm.countOfBytesInResults.get());
    }
    long maxHeap = 0;
    for (long[] c : CALLS) {
      System.out.println("CALL run=" + name + " heap=" + c[0] + " data=" + c[1] + " cells=" + c[2]);
      maxHeap = Math.max(maxHeap, c[0]);
    }
    System.out.println("SUMMARY run=" + name + " calls=" + CALLS.size() + " maxHeap=" + maxHeap);
    Assert.assertEquals(512, n);
  }

  @Test
  public void testSweep() throws Exception {
    Connection c = UTIL.getConnection();
    run("U1", c, 256L << 10, false);
    run("U2", c, 1L << 20, false);
    run("U3", c, 4L << 20, false);
    Configuration cc = new Configuration(UTIL.getConfiguration());
    cc.setLong(HConstants.HBASE_CLIENT_SCANNER_MAX_RESULT_SIZE_KEY, 512L << 10);
    try (Connection c2 = ConnectionFactory.createConnection(cc)) { run("U4", c2, -1, false); }
    HRegionServer rs = UTIL.getMiniHBaseCluster().getRegionServer(0);
    Configuration sc = new Configuration(rs.getConfiguration());
    sc.setLong(HConstants.HBASE_SERVER_SCANNER_MAX_RESULT_SIZE_KEY, 512L << 10);
    rs.getRSRpcServices().onConfigurationChange(sc);
    try { run("U5", c, 4L << 20, false); }
    finally { rs.getRSRpcServices().onConfigurationChange(rs.getConfiguration()); }
    run("U6", c, 256L << 10, true);
  }
}
```
(If `ScanMetrics` field names differ, use `sm.getMetricsMap().get("RPC_CALLS")` / `"BYTES_IN_RESULTS"`, `ScanMetrics.java:40,45`.)

> **A2 (2026-12-08, stage-4 audit; runbook).** HBase 2.6.7 tests run on JUnit 5: the test above (JUnit 4
> `@Category`/`@ClassRule HBaseClassTestRule`, `org.junit.*`) is replaced by `harness/TestScanMaxResultSizeCap.java`,
> the same arms, table, data and observer with: `@Tag(ClientTests.TAG) @Tag(MediumTests.TAG)`, `@BeforeAll/@AfterAll`;
> every reading also written to `hbase-server/target/mrs-readings.txt` (`CALL run=.. idx=.. of=.. heap data cells results
> maxCellHeap hasNext`, `RUN ... clientM= rpcCalls= bytesInResults=`, `SUMMARY`); the client's effective M
> (`ClientScanner.getMaxResultSize()`) and the server ceiling `RSRpcServices.maxScannerResultSize` (reflection) before,
> during and after U5 are printed; the 512-cell check is recorded per arm and asserted once at the end, so a miss does not
> stop the sweep. Step 2 becomes `mvn -B -pl hbase-server test -Dtest=TestScanMaxResultSizeCap -Dhadoop.profile=3.0
> -DfailIfNoTests=false -Dsurefire.failIfNoSpecifiedTests=false -Dsurefire.Xmx=2200m`; step 3 reads
> `$RUN/unit/mrs-readings.txt` with `python3 -I check-unit.py mrs-readings.txt <surefire .txt report>`.

**B2f. Predictions** (h ≈ 65.6 KB; "non-final" = every call except the last of the scan).
| Run | L | cells per non-final call | non-final call `heap` | calls (cells>0) |
|---|---|---|---|---|
| U1 | 262,144 | 4 | ≥ 262,144 and < 262,144 + 66,000 (≈ 262.6 K) | 128 |
| U2 | 1,048,576 | 16 | [1,048,576, 1,114,576) | 32 |
| U3 | 4,194,304 | 64 | [4,194,304, 4,260,304) | 8 |
| U4 | 524,288 (client default) | 8 | [524,288, 590,288) | 64 |
| U5 | 524,288 (server ceiling < M) | 8 | [524,288, 590,288) | 64 |
| U6 | 262,144 but row scope | 16 (one row) | ≈ 1.05 M ≈ 4 × L | 32 |
Relation: `maxHeap(U1) < maxHeap(U4) < maxHeap(U2) < maxHeap(U3)`, each ≈ proportional to L (ratio heap/L in [1, 1.25] for U1, ≈1.00–1.06 for the others). `data` ≤ `heap` on every call. For U5 the client `rpcCalls` is ≈ 64+ (it keeps requesting until its own 4 MiB is cached). All runs return 512 cells.

> **A3 (2026-12-08, stage-4 audit, before any reading; replaces the table above and the relation line as the frozen
> unit prediction).** Corrections from source: the first RPC is 4 cells at every L (A7), so the call counts change;
> the band constant is bounded from source. One cell: KeyValue 65,569 B (key 25 B), `estimatedSerializedSizeOf` 65,573 B;
> server `heapSize` h = 65,569 B + object overhead (`ByteBufferKeyValue.java:40-41,263-268` or `KeyValue.java:78-81,2235-2246`,
> plus 6 B for the `SizeCached*` subclasses), so **65,573 <= h < 66,000** (h_max = 66,000 B below). The observer's sums
> are computed with the same formulas the server adds to its progress (`StoreScanner.java:631,679`), not sampled, so no
> noise allowance is needed on them. Cells per full call k = the least k with k x h >= L (the data-size comparison binds at
> the same k: 4 x 65,573 >= 262,144, 8 x 65,573 >= 524,288, 16 x 65,573 >= 1,048,576, 64 x 65,573 >= 4,194,304).
>
> | Run | L | first call | full calls (k cells, heap in [L, L + h_max)) | last call | calls with cells |
> |---|---|---|---|---|---|
> | U1 | 262,144 | 4 cells | 4 | 4 cells | 128 |
> | U2 | 1,048,576 | 4 cells | 16 | 12 cells | 33 |
> | U3 | 4,194,304 | 4 cells | 64 | 60 cells | 9 |
> | U4 | 524,288 (client key, M unset) | 4 cells | 8 | 4 cells | 65 |
> | U5 | 524,288 (server ceiling < M = 4 MiB) | 4 cells | 8 | 4 cells | 65 |
> | U6 | 262,144, row scope | 16 cells (one row) | 16 (one row), heap >= L + h_max | 16 | 32 |
>
> **Bands checked (`check-unit.py`):** (a) **cap**: in U1-U5 every call's `heap < L + h_max`; (b) **follows L**: in U1-U5
> every call other than the first and the last has `L <= heap < L + h_max` with exactly k cells; (c) calls with cells =
> the table's count +- 1 (the +- 1 allows for the first-call rule of A7, the only part of the count not exercised before);
> (d) U6: every call is one whole row (16 cells) with `heap >= L + h_max`, 32 +- 1 calls; (e) `maxHeap(U1) < maxHeap(U4) <
> maxHeap(U2) < maxHeap(U3)`; (f) `data <= heap` on every call; (g) 512 cells per arm and the surefire counts 1 test,
> 0 failures, 0 errors; (h) U4's client-side M is 524,288 and U5's server ceiling reads 524,288 during U5 and 104,857,600
> after it. Validity cross-check (not a claim band): per arm, the client's `BYTES_IN_RESULTS` is within 2 % of the sum of
> the observer's call heaps. The first call's cell count is reported, not banded (it is covered by (a) and (c)).

**B2g. Readings.**
| Observation | Meaning |
|---|---|
| Every non-final call's `heap` in `[L, L + h)`, call counts as predicted, U1–U5 | Claim confirmed: the comparison at `ScannerContext.java:401-403` stops each RPC at L with ≤ one cell overshoot. |
| Any call (U1–U5) with `heap ≥ L + h` (two or more cells past L) | Claim wrong: the limit is not checked after every cell, or a path accumulates past it. |
| Non-final calls well below L (e.g. U3 calls ≈ 1 MiB) | Another limit (block-bytes, time/heartbeat, caching) ends RPCs first; the M sweep does not show the cap — inspect which (`moreResults`, heartbeat). |
| U4 ≈ U2/U3 sizes instead of 512 KiB | The client default key is not applied when M is unset — claim about default derivation wrong. |
| U5 calls ≈ 4 MiB | The server ceiling does not take the min — claim about `RSRpcServices.java:3377-3381` wrong. |
| U6 calls ≈ L (4 cells) instead of one full row | Row filters do not force `BETWEEN_ROWS`; the bypass claim is wrong (the cap would then be stronger than traced). |
| Cell count ≠ 512 | Workload problem; rerun. |

> **A3, conclusions (2026-12-08, before any reading; maps the readings above onto verdicts, with the Effect field).**
>
> | Readings | Verdict (unit) | Effect |
> |---|---|---|
> | (a)-(h) all hold | **Confirmed** — the per-RPC cap holds at L with at most one cell over, follows M, the client key and the server ceiling; row filters bypass it as traced | caps only on some paths (bypass) |
> | (a) misses in U1-U5 (a call >= L + h_max) | **Refuted** (cap clause) | caps if maxHeap still follows L (e), else does not cap |
> | (a), (e) hold but (b) or (c) misses (RPCs end below L or the count is off by more than 1) | **Not confirmed** (another limit ends RPCs; the cap is not shown binding) | undetermined |
> | (a)-(c), (e) hold, (h) misses (U4 not 512 KiB, or U5 not limited) | **Refuted** (limit-source clause, `RSRpcServices.java:3377-3381` or the client default) | caps |
> | (a)-(c), (e), (h) hold, (d) misses (U6 calls ~ L) | **Refuted** (bypass clause: row filters do not force row scope) | caps |
> | (g) misses (cells != 512, test error) or the cross-check misses | **Invalid run** (workload or instrument problem; rerun) | undetermined |
> | (f) misses only | **Partial** (data/heap relation wrong; cap evidence stands) | caps |

**B2h. Controls.** Same table and data for all runs; U4/U5 isolate client-default and server-ceiling sources; U6 shows the instrument sees overshoot when the code is expected to allow it, so a "within L" result is not an artefact of the observer. `ScanMetrics.BYTES_IN_RESULTS` / `RPC_CALLS` from the client cross-check the observer's totals (sum of call heaps ≈ client bytes, within per-cell estimate differences). The flush makes all cells come from one HFile (no memstore/HFile mix).

### B3. Cluster tier

**B3a. Environment and build.** One Linux host, ≥ 8 GiB free RAM, `$RUN` on local disk with ≥ 20 GiB free (never NFS/shared). JDK 8 (or 11). Build from the copy: `cd $RUN/src && mvn clean install -DskipTests -Dhadoop.profile=3.0 && mvn package assembly:single -DskipTests -Dhadoop.profile=3.0`; unpack `hbase-assembly/target/hbase-2.6.7-bin.tar.gz` to `$RUN/hbase`. Pseudo-distributed on the local filesystem, daemons started individually (no ssh): ZooKeeper (HBase-managed), one HMaster, one RegionServer. `$RUN/conf` = copy of `$RUN/hbase/conf`, with:
- `hbase-env.sh`: `export HBASE_HEAPSIZE=2g`, `export HBASE_MASTER_OPTS="-Xmx1g"`, `export HBASE_ZOOKEEPER_OPTS="-Xmx512m"`, `export HBASE_LOG_DIR=$RUN/logs`, `export HBASE_PID_DIR=$RUN/pids`, `export HBASE_MANAGES_ZK=true`, `export JAVA_HOME=<jdk8>`.
- `hbase-site.xml`: `hbase.cluster.distributed=true`; `hbase.rootdir=file://$RUN/root`; `hbase.wal.dir=file://$RUN/wal`; `hbase.tmp.dir=$RUN/tmp`; `hbase.zookeeper.property.dataDir=$RUN/zk`; `hbase.zookeeper.quorum=localhost`; `hbase.unsafe.stream.capability.enforce=false` (needed on LocalFileSystem, as in the shipped `conf/hbase-site.xml`). If default ports (2181, 16000, 16010, 16020, 16030) are in use (`ss -ltn`), set `hbase.zookeeper.property.clientPort`, `hbase.master.port`, `hbase.master.info.port`, `hbase.regionserver.port`, `hbase.regionserver.info.port` to free ports.
Client: a small program `MrsProbe.java` compiled against `HBASE_CONF_DIR=$RUN/conf $RUN/hbase/bin/hbase classpath`, run with `-Xmx2g -XX:+UseG1GC`.

> **A4 (2026-12-08, stage-4 audit; runbook, B3f/B3g unchanged by it).** No build from the copy and no `mvn install`
> (shared `~/.m2`): the cluster runs from a copy of the node's binary distribution, `cp -a
> /mydata/jingsong-s4-hbase/hbase-2.6.7 $RUN/hbase` (`environment.md` §4; built with `-Dhadoop.profile=3.0`). `$RUN/conf` =
> the shipped conf with `hbase-site.xml` holding exactly the seven properties listed above (`hbase.rootdir=file://$RUN/root`,
> `hbase.wal.dir=file://$RUN/wal`, ...), and the listed exports appended to `$RUN/conf/hbase-env.sh` (RS heap 2g via
> `HBASE_HEAPSIZE`, master 1g, ZooKeeper 512m; checked with `jcmd <pid> VM.flags`; CMS on JDK 8 as shipped). Daemons:
> `hbase-daemon.sh --config $RUN/conf start zookeeper|master|regionserver`; stop with `hbase master stop
> --shutDownCluster`, then `hbase-daemon.sh stop zookeeper`, waiting for the JVM pids themselves. Default ports (checked
> free). Client: `java -Xmx8g -XX:+UseG1GC` (raised from 2g: A6 counts a retained cell block per scanner, so C4 holds about
> 10 x 2 x 64 MiB), classpath `$(hbase classpath)` plus `lib/client-facing-thirdparty/*` (log4j binding); JDK 8 `jcmd`.
> Runner: `harness/run-cluster.sh`; checks: `harness/check-cluster.py`.

**B3b. Knobs.**
| Run | M (`Scan.setMaxResultSize`) | RS `hbase.server.scanner.max.result.size` | table / rows | `allowPartialResults` | filter | N scanners |
|---|---|---|---|---|---|---|
| C1–C4 | 1, 4, 16, 64 MiB | default 100 MiB | `mrs` (1 MiB rows) | true | none | 10 |
| C5 | unset (client default 2 MiB) | default | `mrs` | true | none | 10 |
| C6 | 64 MiB | 4 MiB (`update_config` on the RS, online, `RSRpcServices.java:1349`) | `mrs` | true | none | 10 |
| C7 (bypass, client) | 1 MiB | default | `mrs_wide` (128 MiB rows) | **false** | none | 2 |
| C8 (bypass, server) | 1 MiB | default | `mrs_wide` | true | SCVF `f:q0000 != "never"` | 1 |
M is set in the client program; the client default is the shipped 2 MiB; C6 edits `$RUN/conf/hbase-site.xml` then `echo "update_config 'localhost,<port>,<startcode>'" | hbase shell -n` (or `update_all_config`), and restores and re-applies after C6.

> **A5 (2026-12-08, stage-4 audit, before any reading; probe and procedure).** Two defects found in source would make the
> probe above measure something else: (1) `rs.next()` once returns the first RPC's Result, and the first RPC is 4 cells
> whatever M (A7), so after one `next()` the scanner's cache would hold about 0-4 cells at every M (a false "flat" reading);
> (2) the probe drops the Result that `next()` returns, so in C7 the whole stitched row (the bypass under test) would be
> garbage before H1 (a false "client caps without partials" reading). Changes (`harness/MrsProbe.java`): each scanner
> calls `next()` **twice** in C1-C6 (the second call runs the second `loadCache`, which fetches until M is buffered) and
> **once** in C7/C8, and **every returned Result is held** in a list until after H1 (what `next()` returned plus what stays
> in the cache is what the scanner buffered); a warm-up `Get` on both tables and a 3 s settle before H0; `used()` calls
> `System.runFinalization()` before each of its three `System.gc()`; a second baseline H0b just before the scanners open
> (after the runner's baseline histogram); the decisive reading is **ΔH = H1 - H0b** (`DELTA_B`); per scanner the probe
> prints returned Results/cells and their `heapSize` sum and the `ClientScanner` cache length. The runner takes `jcmd
> GC.run`, `GC.run_finalization`, `GC.run`, then the full `GC.class_histogram` (with its `Total` line) at PHASE BASELINE
> and PHASE HELD. JMX: the RS `sub=Server` bean is polled every 1 s for the whole session (`ScanSize_max`,
> `ScanSize_num_ops`); the histogram resets at every snapshot (`HistogramImpl.java:80-82`), so runs are 25 s apart and a
> run's reading is the largest `ScanSize_max` polled between its START and END + 20 s. Order: C1, C2, C3, C4, C5, C6,
> C7, C8, then the repetition C1r-C4r (step 5). C6: add `hbase.server.scanner.max.result.size=4194304` to
> `$RUN/conf/hbase-site.xml`, `update_all_config`, check the RS log for `Reloading the configuration from disk`; after C6
> remove it, `update_all_config` again, wait 20 s.

**B3c. Workload.**
- Load (once): table `mrs` (`create 'mrs', {NAME=>'f'}, {SPLIT_POLICY=>'org.apache.hadoop.hbase.regionserver.DisabledRegionSplitPolicy'}`): 128 rows × 16 cells × 64 KiB random = 128 MiB. Table `mrs_wide` (same attributes): 2 rows × 2048 cells (`q0000`..`q2047`) × 64 KiB = 256 MiB. Loader = `MrsProbe load` with a `BufferedMutator`; then `flush 'mrs'; flush 'mrs_wide'; major_compact` both (wait until `compaction_state` is `NONE`). Disk: ≈ 384 MiB HFiles + ≈ 384 MiB WAL (+ compaction temp) < 2 GiB.
- Probe (per run): baseline: create `Connection`, do one `Get` on each table (meta cached), `System.gc()` ×3 with 1 s sleeps, read `MemoryMXBean.getHeapMemoryUsage().getUsed()` = H0. Then open N scanners (each `Scan` from the first row, `setCacheBlocks(false)`, `setScanMetricsEnabled(true)`, M and partial flag per run), call `next()` once on each, keep all scanners open (their `ClientScanner` caches hold the rest of the first `loadCache`). `System.gc()` ×3, read H1, also `jcmd <pid> GC.class_histogram | head -15` while paused. Print ΔH = H1 − H0 and per-scanner `RPC_CALLS`, `BYTES_IN_RESULTS`. Pause 20 s total (below the 60 s scanner lease), then close all. Arithmetic: per scanner ≈ M (C1–C4) of 128 MiB available, so N = 10 × 64 MiB = 640 MiB < 2 GiB client heap; C7 2 × 128 MiB = 256 MiB.
- Duration: < 1 min per run; 8 runs plus loading ≈ 15 min.

```java
// MrsProbe.java (default package); usage:
//   java MrsProbe load
//   java MrsProbe probe <table> <M bytes or -1> <N> <allowPartial true|false> <rowFilter true|false>
import java.lang.management.ManagementFactory;
import java.util.*;
import org.apache.hadoop.hbase.*;
import org.apache.hadoop.hbase.client.*;
import org.apache.hadoop.hbase.filter.SingleColumnValueFilter;
import org.apache.hadoop.hbase.util.Bytes;

public class MrsProbe {
  static final byte[] F = Bytes.toBytes("f");
  static long used() throws Exception {
    for (int i = 0; i < 3; i++) { System.gc(); Thread.sleep(1000); }
    return ManagementFactory.getMemoryMXBean().getHeapMemoryUsage().getUsed();
  }
  public static void main(String[] a) throws Exception {
    try (Connection c = ConnectionFactory.createConnection(HBaseConfiguration.create())) {
      if (a[0].equals("load")) {
        load(c, "mrs", 128, 16, "q%02d"); load(c, "mrs_wide", 2, 2048, "q%04d"); return;
      }
      TableName tn = TableName.valueOf(a[1]);
      long m = Long.parseLong(a[2]); int n = Integer.parseInt(a[3]);
      boolean partial = Boolean.parseBoolean(a[4]), rowFilter = Boolean.parseBoolean(a[5]);
      Table t = c.getTable(tn);
      t.get(new Get(Bytes.toBytes("row-00000")).addColumn(F, Bytes.toBytes("none")));
      long h0 = used();
      List<ResultScanner> open = new ArrayList<>();
      for (int i = 0; i < n; i++) {
        Scan s = new Scan().setCacheBlocks(false).setAllowPartialResults(partial);
        s.setScanMetricsEnabled(true);
        if (m > 0) s.setMaxResultSize(m);
        if (rowFilter) s.setFilter(new SingleColumnValueFilter(F,
          Bytes.toBytes(tn.getNameAsString().equals("mrs") ? "q00" : "q0000"),
          CompareOperator.NOT_EQUAL, Bytes.toBytes("never")));
        ResultScanner rs = t.getScanner(s); rs.next(); open.add(rs);
      }
      long h1 = used();
      System.out.println("PID " + ManagementFactory.getRuntimeMXBean().getName());
      System.out.println("H0 " + h0 + " H1 " + h1 + " DELTA " + (h1 - h0)
        + " PER_SCANNER " + (h1 - h0) / n);
      for (ResultScanner rs : open) System.out.println("METRICS " + rs.getScanMetrics().getMetricsMap());
      Thread.sleep(15000);   // window for jcmd GC.class_histogram
      for (ResultScanner rs : open) rs.close();
      t.close();
    }
  }
  static void load(Connection c, String name, int rows, int cols, String qf) throws Exception {
    Random rnd = new Random(1);
    try (BufferedMutator bm = c.getBufferedMutator(TableName.valueOf(name))) {
      for (int r = 0; r < rows; r++) for (int q = 0; q < cols; q++) {
        byte[] v = new byte[65536]; rnd.nextBytes(v);
        bm.mutate(new Put(Bytes.toBytes(String.format("row-%05d", r)))
          .addColumn(F, Bytes.toBytes(String.format(qf, q)), v));
      }
    }
  }
}
```

**B3d. Observables and instruments.**
- **Client heap** (the actual resource the client-side cap governs): ΔH from `MemoryMXBean` after forced GC (retained, not transient), cross-checked with `jcmd <pid> GC.class_histogram` (`[B` and `KeyValue`/`NoTagsKeyValue` bytes) and `jstat -gc <pid> 1000`.
- **RegionServer per-RPC response size**: JMX `http://localhost:16030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=Server`, attributes matching `ScanSize_*` (case-insensitive `grep -i scansize`): `_max`, `_num_ops` (the heap-size progress of each scan RPC, `RSRpcServices.java:3563-3565,3590`). Poll every 1 s during each run (`while :; do curl -s ...; sleep 1; done > $RUN/jmx-Cx.log`) and take the max of `ScanSize_max` over the run (the histogram is windowed).
- **Client RPC count**: `ScanMetrics` `RPC_CALLS`, `BYTES_IN_RESULTS` per scanner.
- **RS heap** (secondary, C8): `jstat -gc <rs-pid> 500` (old/young used) and GC log to see the row-sized transient.
- Not directly observable: the server's `limits.getHeapSize()` value; the transient server-side `List<Result>` (only its size via `ScanSize`); whether the response buffer was pooled off-heap.

**B3e. Procedure.**
1. Build and unpack (B3a). `mkdir -p $RUN/{root,wal,tmp,zk,logs,pids}`; write `$RUN/conf`.
2. `export HBASE_CONF_DIR=$RUN/conf; B=$RUN/hbase/bin`; `$B/hbase-daemon.sh --config $RUN/conf start zookeeper`; `... start master`; `... start regionserver`; wait for `status` in `hbase shell` to show 1 live server.
3. Create tables (B3c), `javac -cp "$($B/hbase classpath)" -d $RUN/probe MrsProbe.java`, `java -Xmx2g -cp "$RUN/probe:$($B/hbase classpath)" MrsProbe load`, flush and major-compact both tables.
4. For each run C1–C8 in order: start the JMX poller; run `java -Xmx2g -XX:+UseG1GC -cp "$RUN/probe:$($B/hbase classpath)" MrsProbe probe <table> <M> <N> <partial> <filter> | tee $RUN/out-Cx.txt`; during the 15 s pause run `jcmd <pid> GC.class_histogram | head -15 >> $RUN/out-Cx.txt`; stop the poller. Before C6: set `hbase.server.scanner.max.result.size=4194304` in `$RUN/conf/hbase-site.xml`, `update_all_config`, check RS log for the configuration reload; after C6: remove it, `update_all_config` again.
5. Repeat C1–C4 once more (2 repetitions) to check stability.
6. Cleanup (B4).

**B3f. Predictions** (h ≈ 65.6 KB; per-scanner client buffer = M rounded up to whole cells, possibly one extra RPC if the client's cell heap estimate is slightly below the server's).
| Run | Per-scanner ΔH | Total ΔH | `RPC_CALLS` per scanner | RS `ScanSize_max` |
|---|---|---|---|---|
| C1 (1 MiB) | 1.0–2.2 MiB | 10–22 MiB | 1–2 | [1.00, 1.07) MiB |
| C2 (4 MiB) | 4.0–8.2 MiB | 40–82 MiB | 1–2 | [4.00, 4.07) MiB |
| C3 (16 MiB) | 16–32.2 MiB | 160–322 MiB | 1–2 | [16.0, 16.07) MiB |
| C4 (64 MiB) | 64–128.2 MiB | 640–1282 MiB | 1–2 | [64.0, 64.07) MiB |
| C5 (unset) | 2.0–4.2 MiB | 20–42 MiB | 1–2 | [2.00, 2.07) MiB |
| C6 (64 MiB, RS 4 MiB) | 64–68.1 MiB (same as C4's lower end) | 640–681 MiB | ≈ 16–17 | [4.00, 4.07) MiB |
| C7 (wide, no partials) | ≈ 128 MiB (full row), not ≈ 1 MiB | ≈ 256 MiB | ≈ 128 | [1.00, 1.07) MiB |
| C8 (wide, row filter) | ≈ 128 MiB | ≈ 128 MiB | 1 | ≈ 128 MiB (whole row) |
Key relations: in C1–C4 ΔH grows ≈ linearly with M (slope ≈ N, the ratio ΔH/(N·M) the same within ±15 % across the four, and either ≈1 or ≈2 consistently); C6 has the same client ΔH as C4 but 16× the RPCs and a 16× smaller `ScanSize_max`; C7 shows the client cap does not hold without partials while the server per-RPC cap still holds.

> **A6 (2026-12-08, stage-4 audit, before any reading; replaces the table and "Key relations" above as the frozen
> cluster prediction).** Every retained copy on the measured path counted from source:
> - **F**, the first RPC's 4 cells (A7), held by the probe: 4 x 65,569..65,800 B (client cells are copies,
>   `CellBlockBuilder.java:245-249`, `KeyValue` + `byte[]`, `KeyValue.java:2235-2246`).
> - the second `loadCache`: 1 RPC of k ~ M bytes, or 2 if the client's per-cell estimate is a few bytes below the
>   server's (`ClientScanner.java:495-500,548-551`), so M to 2M + 2h of cells;
> - **the last response's cell block** (`byte[size]`, `RpcConnection.java:388-390`), which stays referenced by the
>   scanner's reused callable/controller until its next call (orders 3 and 6 measured it: 0.97-1.01 M): about M per
>   scanner while the scanners are parked;
> - object overhead (`KeyValue` objects, array headers, `Result`s): <= 0.5 % of the cell bytes.
>
> Noise allowance **delta = 4 MiB** on each total ΔH (JVM/instrument noise of a fresh HBase client: class loading, RPC and
> ZooKeeper buffers, objects pending finalization; earlier HBase runs saw 7.2-18 MB offsets *without* the finalization
> and second baseline of A5, which remove the known causes; 4 MiB is the residue allowed), stated before any reading.
> Bands (total ΔH = H1 - H0b, MiB = 1,048,576 B, h = 66,000 B):
>
> | Run | M | N | total ΔH band | RPC_CALLS per scanner | RS `ScanSize_max` (run window) |
> |---|---|---|---|---|---|
> | C1, C1r | 1 MiB | 10 | [N(M + F_lo) - delta, N(3.005 M + F_hi + 3h) + delta] = [8.50, 38.45] MiB | 2-3 | [M, M + h) |
> | C2, C2r | 4 MiB | 10 | same formula = [38.50, 128.60] MiB | 2-3 | [M, M + h) |
> | C3, C3r | 16 MiB | 10 | [158.50, 489.20] MiB | 2-3 | [M, M + h) |
> | C4, C4r | 64 MiB | 10 | [638.50, 1931.60] MiB | 2-3 | [M, M + h) |
> | C5 (unset, key 2 MiB) | 2 MiB | 10 | [18.50, 68.50] MiB | 2-3 | [2 MiB, 2 MiB + h) |
> | C6 (RS ceiling 4 MiB) | 64 MiB | 10 | [N(M + F_lo) - delta, N(1.005(M + 8 MiB) + 2h + F_hi) + delta] = [638.50, 731.37] MiB | 17-18 | [4 MiB, 4 MiB + h) |
> | C7 (wide, no partials) | 1 MiB | 2 | [2 x 2048 x 65,569 - delta, 2(2048 x 65,800 + 4 x 65,800 + M + h) + delta] = [252.13, 263.66] MiB | 128-130 | [M, M + h) |
> | C8 (wide, row filter) | 1 MiB | 1 | [2048 x 65,569 - delta, 2 x 2048 x 65,800 + delta] = [124.06, 261.03] MiB | 1 | [2048 x 65,569, 2048 x 66,000] B (one whole row) |
>
> RPC_CALLS counts the open call (which carries the first RPC): C1-C5 1 + (1 or 2); C6 1 + 16 (+1), 4 MiB per RPC until
> 64 MiB are cached; C7 1 + 128 (+-1), 16 cells per RPC until row 0's 2,048 cells complete; C8 1 (the open RPC returns row
> 0 whole and fills M). Relations: ΔH increases strictly C1 < C2 < C3 < C4 (and in the repetition), and ΔH(C4)/ΔH(C1) >= 16
> (M grows 64x; flat would be about 1). The filed "ratio within +-15 %" is dropped: with F and the retained cell block
> the per-scanner ΔH is F + (2 to 3) M, so the ratio ΔH/(N M) legitimately runs from about 2.0 (C4) to 2.25 (C1) or up to 3,
> and delta is 40 % of N x M at C1; the bands above bound the same proportionality. The band numbers are those `check-cluster.py` computes
> from these formulas (its constants: h = 66,000, client cell 65,569..65,800 B, delta = 4 MiB).

**B3g. Readings.**
| Observation | Meaning |
|---|---|
| C1–C4 ΔH ∝ M within the predicted bands, `ScanSize_max` ∈ [M, M+h) | Claim confirmed at runtime: per-scan `maxResultSize` caps both the RS per-RPC result and the client buffer. |
| ΔH flat across C1–C4 (e.g. all ≈ the same) or `ScanSize_max` ≫ M (≥ M + 2h) | Claim wrong: the value does not govern memory. |
| ΔH ≫ 2·N·M in C1–C4 (e.g. whole table cached) | Client loop does not stop on size (`ClientScanner.java:548`) — claim wrong on the client side. |
| C5 ≈ C1/C2 pattern of 2 MiB | Default derivation confirmed; otherwise wrong. |
| C6 `ScanSize_max` ≈ 64 MiB | Server ceiling not applied (claim wrong at `RSRpcServices.java:3377-3381`). C6 ΔH ≈ 4 MiB per scanner would show the client also follows the server ceiling (claim about the client loop wrong). |
| C7 ΔH ≈ 1 MiB per scanner | Client does cap even without partials (bypass claim wrong — stronger cap). |
| C8 `ScanSize_max` ≈ 1 MiB | Row filters do not bypass (bypass claim wrong). |
| `RPC_CALLS` ≫ predicted in C1–C4 with small ΔH | Another limit (block bytes, time/heartbeat) ends RPCs first; the run did not test this cap. |

> **A6, conclusions (2026-12-08, before any reading; maps the readings onto verdicts, with the Effect field).**
> "Core bands" = C1-C4 (run 1) total ΔH, RPC_CALLS and `ScanSize_max` bands and both relations.
>
> | Readings | Verdict (cluster) | Effect |
> |---|---|---|
> | every band of A6 holds (C1-C8 and C1r-C4r) | **Confirmed** — per-scan maxResultSize caps the RS per-RPC result and the client buffer, the client key and the RS ceiling act as traced, and the two row-granular paths bypass as traced | caps only on some paths (bypass) |
> | any C1-C5 `ScanSize_max >= M + h`, or ΔH flat (C4/C1 < 4), or C1-C4 ΔH above the band with RPC_CALLS above 3 (client does not stop) | **Refuted** (cap clause) | does not cap (if flat or not stopping) / caps (soft, if only the per-RPC overshoot exceeds one cell) |
> | core bands hold; C6 `ScanSize_max` ~ 64 MiB | **Refuted** (server-ceiling clause) | caps |
> | core bands hold; C7 ΔH ~ 1-3 MiB per scanner (client caps without partials) or C8 `ScanSize_max` ~ 1 MiB (row filter does not bypass) | **Refuted** (bypass clause; the cap is stronger than traced) | caps |
> | core bands hold; a C5-C8 or repetition band misses in a way no row above names (e.g. C5 ΔH just outside, a JMX window empty) | **Partial** | caps |
> | core bands: RPC_CALLS far above the band with ΔH and `ScanSize_max` well below M (another limit ends RPCs), or the JMX poll returns nothing | **Not confirmed** | undetermined |
> | a probe fails (exception, cells missing), the RS dies, or regions != 1 | **Invalid run** | undetermined |

**B3h. Controls.** Baseline H0 after the same connection warm-up removes connection/meta overhead; forced GC before H0/H1 measures retained bytes only; identical data and scanner count across C1–C6; C5 (default) and C6 (server ceiling) separate the three sources of the limit; C7/C8 show the instruments register growth where the code lets usage escape the cap, so a capped reading is not an instrument floor; `cacheBlocks=false` and a fresh major compaction keep the block cache from changing between runs; two repetitions of C1–C4.

**B4. Risks and cleanup.**
- Disk: everything under `$RUN` on local disk (≈ 1 GiB data/WAL, ≈ 3 GiB build artifacts + `~/.m2`); check `df -h $RUN` before and after.
- Memory: `HBASE_HEAPSIZE=2g` becomes `-Xmx2g` for every daemon started by `bin/hbase` (`bin/hbase:185,870,894`); cap the others in `hbase-env.sh` with `export HBASE_MASTER_OPTS="-Xmx1g"` and `export HBASE_ZOOKEEPER_OPTS="-Xmx512m"` (appended after the heap setting, `bin/hbase:637,662`, so they win). Total ≈ RS 2 GiB + master 1 GiB + ZK 0.5 GiB + client 2 GiB; unit test 2.2 GiB; do not run both tiers at once. C8 makes the RS hold a 128 MiB row transiently (fits in 2 GiB).
- Ports: defaults 2181/16000/16010/16020/16030; change if taken (B3a).
- Shared tree: never build in `~/hbase-2.6.7`; only in `$RUN/src`.
- Cleanup: `$B/hbase-daemon.sh --config $RUN/conf stop regionserver`; `... stop master`; `... stop zookeeper`; `jps` must show no `HMaster`, `HRegionServer`, `HQuorumPeer`, `MrsProbe`, or surefire fork; `kill` any leftover by PID from `$RUN/pids`. Then `rm -rf $RUN/root $RUN/wal $RUN/zk $RUN/tmp` (keep logs/outputs as needed). The unit tier's minicluster is torn down in `@AfterClass`; check `jps` for stray `surefirebooter` processes.

## C. Sources read

- hbase-client/src/main/java/org/apache/hadoop/hbase/client/Scan.java
- hbase-client/src/main/java/org/apache/hadoop/hbase/client/HTable.java
- hbase-client/src/main/java/org/apache/hadoop/hbase/client/ClientScanner.java
- hbase-client/src/main/java/org/apache/hadoop/hbase/client/ClientAsyncPrefetchScanner.java
- hbase-client/src/main/java/org/apache/hadoop/hbase/client/RawAsyncTableImpl.java
- hbase-client/src/main/java/org/apache/hadoop/hbase/client/AsyncTableResultScanner.java
- hbase-client/src/main/java/org/apache/hadoop/hbase/client/ConnectionUtils.java
- hbase-client/src/main/java/org/apache/hadoop/hbase/client/ConnectionConfiguration.java
- hbase-client/src/main/java/org/apache/hadoop/hbase/client/AsyncConnectionConfiguration.java
- hbase-client/src/main/java/org/apache/hadoop/hbase/client/CompleteScanResultCache.java
- hbase-client/src/main/java/org/apache/hadoop/hbase/client/ImmutableScan.java
- hbase-client/src/main/java/org/apache/hadoop/hbase/client/ScannerCallable.java
- hbase-client/src/main/java/org/apache/hadoop/hbase/client/metrics/ScanMetrics.java
- hbase-client/src/main/java/org/apache/hadoop/hbase/shaded/protobuf/ProtobufUtil.java
- hbase-client/src/main/java/org/apache/hadoop/hbase/shaded/protobuf/RequestConverter.java
- hbase-client/src/main/java/org/apache/hadoop/hbase/protobuf/ProtobufUtil.java
- hbase-client/src/main/java/org/apache/hadoop/hbase/filter/SingleColumnValueFilter.java
- hbase-common/src/main/java/org/apache/hadoop/hbase/HConstants.java
- hbase-common/src/main/java/org/apache/hadoop/hbase/PrivateCellUtil.java
- hbase-common/src/main/java/org/apache/hadoop/hbase/KeyValue.java
- hbase-common/src/main/java/org/apache/hadoop/hbase/SizeCachedKeyValue.java
- hbase-common/src/main/java/org/apache/hadoop/hbase/ByteBufferKeyValue.java
- hbase-common/src/main/java/org/apache/hadoop/hbase/codec/KeyValueCodec.java
- hbase-common/src/main/java/org/apache/hadoop/hbase/io/ByteBuffAllocator.java
- hbase-common/src/main/java/org/apache/hadoop/hbase/HBaseConfiguration.java
- hbase-common/src/main/java/org/apache/hadoop/hbase/util/CommonFSUtils.java
- hbase-common/src/main/resources/hbase-default.xml
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RSRpcServices.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/ScannerContext.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/StoreScanner.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RegionScannerImpl.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegionServer.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MetricsRegionServer.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/metrics/MetricsTableRequests.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/quotas/OperationQuota.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/quotas/NoopOperationQuota.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/quotas/QuotaUtil.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/coprocessor/RegionObserver.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/RpcServer.java
- hbase-server/src/test/java/org/apache/hadoop/hbase/TestPartialResultsFromClientSide.java (method list)
- hbase-server/src/test/java/org/apache/hadoop/hbase/HBaseTestingUtility.java (API lookup)
- hbase-hadoop-compat/src/main/java/org/apache/hadoop/hbase/regionserver/MetricsRegionServerSource.java
- hbase-hadoop2-compat/src/main/java/org/apache/hadoop/hbase/regionserver/MetricsRegionServerSourceImpl.java
- hbase-shell/src/main/ruby/hbase/table.rb, hbase-shell/src/main/ruby/hbase_constants.rb, hbase-shell/src/main/ruby/shell/commands/scan.rb
- conf/hbase-site.xml
- bin/hbase (heap option order)
- pom.xml (surefire settings)
- https://raw.githubusercontent.com/apache/hbase/rel/2.6.7/hbase-client/src/main/java/org/apache/hadoop/hbase/client/Scan.java (line-number check: identical to the local copy)
- https://issues.apache.org/jira/browse/HBASE-11544
- https://issues.apache.org/jira/browse/HBASE-12976
- https://issues.apache.org/jira/browse/HBASE-13362

## D. Stage-4 feedback

**2026-12-08 (stage 4, run 1, node `pc75`; results:
[`../../../stage4-runtime-verification/jingsong/results/Scan_maxResultSize-checkSizeLimit-limits.getHeapSize()--autonomous.md`](<../../../stage4-runtime-verification/jingsong/results/Scan_maxResultSize-checkSizeLimit-limits.getHeapSize()--autonomous.md>)).**

- **Unit tier: Confirmed — caps only on some paths (bypass)** (A3 row 1). Every middle scan RPC carried exactly ⌈L/h⌉
  cells with heap in [L, L + one cell) at L = 256 KiB, 512 KiB (client key; RS ceiling), 1 MiB, 4 MiB (largest overshoot
  4,544 B); call counts 128/33/9/65/65 exact; a `hasFilterRow` filter made every RPC one whole row (4 L).
- **Cluster tier: Confirmed — caps only on some paths (bypass)** (A6 row 1, 40/40 bands, repetition identical). RS
  `ScanSize_max` = M + < 1 cell at M = 1–64 MiB and 2 MiB with M unset; with the RS ceiling at 4 MiB (online) every RPC
  was 4 MiB while the client still buffered 64 MiB; client held heap 2.26 → 128.27 MiB per scanner for M = 1 → 64 MiB
  (cached cells ≈ M plus the last response's cell block ≈ M, plus the first response); a row filter returned a 128 MiB
  row in one RPC and a scan without partial results held the whole 128 MiB row at M = 1 MiB.
- **Effect:** caps only on some paths (bypass). **Outcome class: true positive** (estimate positive).
- **Amendments before the freeze:** A1–A7 (sha256 of the frozen file `a94aff5df31e530589b13dba8e48cabe3529051c9dfc896beeb1228a67f34bd2`).
  A7 adds to A3: the first RPC of a scan ends after `hbase.storescanner.pread.max.bytes` (4 x block size) scanned bytes
  (pread→stream switch, heartbeat), 4 cells here at every M — confirmed at runtime (`Switch to stream read
  (scanned=262292 bytes)`).
- **For stage 3:** name the pread→stream first-RPC rule in scan-size designs and size client probes past the first
  response; count the retained last-response cell block in client-heap bands.

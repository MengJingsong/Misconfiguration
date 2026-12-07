# hbase.server.scanner.max.result.size — verification solution  <!-- file: cases/hbase.server.scanner.max.result.size-checkSizeLimit-limits.getHeapSize--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | [`ScannerContext.java:402`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/ScannerContext.java#L402), the second disjunct `progress.getHeapSize() >= limits.getHeapSize()` of the return expression of `ScannerContext.checkSizeLimit(LimitScope)` ([L399-L404](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/ScannerContext.java#L399-L404)) |
| Pinned source | `rel/2.6.7` |
| Session / date | autonomous agent, 2026-12-07 |
| Estimate | `positive`. The heap-size limit of a user scan RPC is `min(hbase.server.scanner.max.result.size, per-scan max result size, quota)`, and the RegionServer stops adding cells to the RPC's results as soon as the summed `Cell.heapSize()` reaches it. That bounds the cells one scan RPC holds and ships (and the response buffers built from them) to about the limit plus one cell. Because `heapSize() > serialized size` for every cell type, this line, not the data-size line above it, is the one that trips. The bound applies to each RPC, not to the server as a whole, and it is disabled when the value is `<= 0`. |
| Ground | — |

File-name parts: constraint `hbase.server.scanner.max.result.size`; function `checkSizeLimit`; operand
`limits.getHeapSize` (written `limits.getHeapSize()` at the check; the parentheses are dropped from the
file name only).

## A. Constraint trace

**A1. The constraint.**
- **Name:** `hbase.server.scanner.max.result.size`. It is a **configuration key**, declared as
  `HConstants.HBASE_SERVER_SCANNER_MAX_RESULT_SIZE_KEY` at
  [`HConstants.java:781-782`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-common/src/main/java/org/apache/hadoop/hbase/HConstants.java#L781-L782).
  Its default is `DEFAULT_HBASE_SERVER_SCANNER_MAX_RESULT_SIZE = 100 * 1024 * 1024` at
  [`HConstants.java:796`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-common/src/main/java/org/apache/hadoop/hbase/HConstants.java#L796).
- **`hbase-default.xml` entry:** `hbase-common/src/main/resources/hbase-default.xml:1586-1594`, value
  `104857600`. The description says "This is a safety setting to protect the server from OOM
  situations". The Java constant and the XML value are both 104,857,600, so they do not conflict.
  The XML value is the one loaded into every `Configuration`.
- **Unit:** bytes, of `Cell.heapSize()` and of the cells' estimated serialized size (A3).
- **Read by:** each RegionServer, in `RSRpcServices.setReloadableGuardrails`
  (`RSRpcServices.java:4241-4242`), which is called at construction (`RSRpcServices.java:1300`) and from
  `onConfigurationChange` (`RSRpcServices.java:1346-1350`). `HRegionServer` registers `rpcServices` with
  the configuration manager (`HRegionServer.java:2464`).
- **How to set it:** in `hbase-site.xml` on the RegionServer. A change takes effect after a RegionServer
  restart, or online with `update_config '<server>'` / `update_all_config` in `hbase shell`; the field is
  `volatile` (`RSRpcServices.java:357`). The key is server-side only; a client cannot raise it.
- **Other sources of the same operand.** `limits.getHeapSize()` is set from `maxCellSize` in
  `RSRpcServices.scan` (`RSRpcServices.java:3376-3381, 3437-3444`):
  `min(scan.getMaxResultSize() if > 0, maxQuotaResultSize) - responseCellSize already in this call`,
  where `maxQuotaResultSize = min(hbase.server.scanner.max.result.size, quota.getMaxResultSize())`
  (`RSRpcServices.java:3701`).
  - The per-scan value comes from `Scan.setMaxResultSize`. If that is unset, the client fills in
    `hbase.client.scanner.max.result.size` (`HConstants.java:774-775`, default 2 MiB at `:788`) through
    `HTable.java:315-316` / `RawAsyncTableImpl.java:644-645`.
  - `quota.getMaxResultSize()` is `Long.MAX_VALUE` when quotas are off (`NoopOperationQuota.java:78-85`,
    `OperationQuota.java:114-116`).
  - The server key is the primary source: it is the one the RegionServer operator tunes, and the only
    one the client cannot override upward.
  - The block-size limit of the same check (line 403) is set from `maxQuotaResultSize`, the server key
    without the client's value (`RSRpcServices.java:3438-3440`).

**A2. What it caps.**
- **Resource:** RegionServer memory used by one scan RPC's result set:
  - the `Cell`s collected into `List<Result> results` (`RSRpcServices.java:3385, 3511`), which keep
    their HFile blocks or memstore chunks referenced until the call is shipped;
  - the response cell block that `addResults` (`RSRpcServices.java:646-664`) and `ServerCall`
    (`ServerCall.java:307-309`) build from them, in `ByteBuffAllocator` buffers. These are pooled
    off-heap 65 KiB buffers, with on-heap fallback when the pool is exhausted (`ByteBuffAllocator.java:306-333`).
- **Quantity compared (line 402):** `progress.getHeapSize()`, the running sum of `cell.heapSize()` for
  every cell added to the RPC's results. It is incremented at `StoreScanner.java:679` and re-derived
  after row filtering at `RegionScannerImpl.java:561-564`. The context is built with
  `keepProgress=true` (`RSRpcServices.java:3428`), so the sum runs across all `nextRaw` calls of one RPC.
- **Cell sizes:** `heapSize()` is the object overhead plus the cell length for on-heap backed cells
  (`ByteBufferKeyValue.java:263-268`, `KeyValue.java:2235-2246`, `SizeCachedKeyValue.java:70-72`), and the
  aligned overhead plus the serialized size for off-heap backed cells. In both cases it is larger than
  `estimatedSerializedSizeOf(cell) = getSerializedSize() + 4` (`PrivateCellUtil.java:2749-2751`), which
  line 401 compares against the same limit value.
- The final value of this operand is what the server records as the RPC's response cell size
  (`RSRpcServices.java:3563-3565`). It feeds the RegionServer `scanSize` histogram
  (`MetricsRegionServer.java:204-208`, `MetricsRegionServerSourceImpl.java:242`).

**A3. Mechanism.**
1. Per scan RPC, `RSRpcServices.scan(...)` computes `maxQuotaResultSize` (`:3701`). The inner `scan`
   sets `maxResultSize` (`:3376-3381`) and `maxCellSize = maxResultSize - rpcCall.getResponseCellSize()`
   (`:3437-3442`, which subtracts cells a coprocessor `preScannerNext` already added, `:3719-3727`).
   It then calls `contextBuilder.setSizeLimit(sizeScope, maxCellSize, maxCellSize, maxBlockSize)` (`:3444`).
   Data-size and heap-size limits are therefore the **same number**.
2. Scope: `sizeScope` is `BETWEEN_CELLS` when the client handles partials, otherwise `BETWEEN_ROWS`
   (`:3421-3422`). Every 2.x client request sets `clientHandlesPartials=true`
   (`RequestConverter.java:389, 408, 425`).
3. `StoreScanner.next` adds each included cell, increments size progress (`:679`), then checks
   `scannerContext.checkSizeLimit(LimitScope.BETWEEN_CELLS)` (`:720`) and breaks out after the cell that
   crossed the limit. `RegionScannerImpl.populateResult` checks again (`:358-361`) and sets
   `SIZE_LIMIT_REACHED_MID_ROW` or `SIZE_LIMIT_REACHED`. `nextInternal` returns (`:528-535`). The RPC loop
   checks `scannerContext.checkSizeLimit(LimitScope.BETWEEN_ROWS)` (`RSRpcServices.java:3533`), sets
   `limitReached`, and breaks (`:3536-3559`). The response is sent with `moreResultsInRegion=true`, and the
   client issues the next RPC.
4. **The check:**
   [`ScannerContext.java:402`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/ScannerContext.java#L402),
   `progress.getHeapSize() >= limits.getHeapSize()`, inside `checkSizeLimit`
   ([`:399-404`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/ScannerContext.java#L399-L404)).
   It is guarded by `!skippingRow` and `hasSizeLimit(scope)` (`:345-348`), which requires the scope to be
   enforceable (`:612-614`; `BETWEEN_ROWS` depth 0, `BETWEEN_CELLS` depth 1) and at least one of the three
   limits to be `> 0`.
   - **True:** the scan stops collecting for this RPC, as in step 3.
   - **False:** scanning continues, up to the next time-limit, batch, row-count (`caching`), or region-end
     stop.
   - **Which line trips:** `heapSize > serialized size` for every cell (A2), and both limits are equal.
     So whenever line 401 is true, line 402 is true as well, and line 402 alone trips earlier. Line 403
     (block bytes) can trip first only when the block bytes read exceed the result's heap size: heavy
     filtering, or many blocks for few returned cells.
5. **Overshoot and bypass:**
   - **One cell past the limit:** the check runs after the cell is added, so the heap progress at stop is
     in `[L, L + heapSize(last cell))` with partials.
   - **A whole row:** with `BETWEEN_ROWS` scope the overshoot is a whole row. This happens when the filter
     has `hasFilterRow()` true (`RegionScannerImpl.java:463-471`, e.g. `SingleColumnValueFilter`), or with
     old clients without partials. That row is bounded only by `hbase.table.max.rowsize` (1 GiB,
     `HConstants.java:449-454`, enforced at `StoreScanner.java:682-690`). This is the documented "a single
     row larger than this limit is still returned completely".
   - **Disabled at `<= 0`:** a key value `<= 0` makes `maxCellSize` and `maxBlockSize <= 0`
     (`min` at `:3378`, `:3701`). `hasSizeLimit` is then false (`ScannerContext.java:347`), and **no size
     limit applies at all**. The RPC is then bounded only by `caching` rows, the time limit (half the
     smaller of the RPC timeout and the scanner lease, `RSRpcServices.java:3312-3339`) and the region end.
   - **Ignored while skipping rows:** `skippingRow` mode ignores the limit (`ScannerContext.java:400`),
     but those cells are discarded.
   - **Not a global cap:** the limit applies per RPC. `N` concurrent scan RPCs (up to
     `hbase.regionserver.handler.count`, default 30, plus responses queued for writing) can hold
     `N x L`.
   - **Internal scans:** compactions use `Long.MAX_VALUE` limits (`Compactor.java:440`,
     `DefaultMobStoreCompactor.java:374`).

**A4. Other consumers.**
- **Users of the same key:**
  - multi-get responses are cut off with `MultiActionResultTooLarge` when the response cell size or
    block bytes exceed `maxQuotaResultSize` (`RSRpcServices.java:812-842`);
  - read-quota estimation (`RSRpcServices.java:4255, 4262`; `RegionCoprocessorHost.java:216-219`;
    `DefaultOperationQuota.java:244-281`).
- **The same memory, outside this key's control:**
  - concurrent RPCs (A3);
  - the `ByteBuffAllocator` pool itself (`hbase.server.allocator.*`, default max
    `handlers x 32 x 2` buffers of 65 KiB, `ByteBuffAllocator.java:163-190`);
  - the block cache, memstores, RPC call queues and request buffers (`hbase.ipc.max.request.size`);
  - Netty outbound buffers for slow clients;
  - the client-side scanner cache (client heap).

**A5. Evidence beyond the source.**
- `hbase-common/src/main/resources/hbase-default.xml:1577-1594`: the descriptions of both keys,
  including "protect the server from OOM".
- Existing test `hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/TestScannerBlockSizeLimits.java`
  sets the key to 4200 and checks RPC counts for the block-size branch (line 403), not the heap branch.
- The design of the unit tier's RPC stub follows
  `hbase-server/src/test/java/org/apache/hadoop/hbase/client/TestScanWithoutFetchingData.java`.
- No external documents or JIRA issues relied on.

## B. Verification solution

**B1. Claim under test.** For a user scan, each scan RPC served by the RegionServer stops adding cells
once the summed `Cell.heapSize()` of its cells reaches `L = hbase.server.scanner.max.result.size`
(when the client's per-scan size is larger). So per-RPC heap progress lies in `[L, L + one cell)`,
and the cells returned per RPC equal `ceil(L / h)` for uniform cells of heap size `h`, not `ceil(L / s)`
for serialized size `s`. In consequence, the response bytes and the RegionServer memory used per scan RPC
follow `L` when `L > 0`, and are no longer bounded by it when `L <= 0`. The claim is wrong if
cells per RPC do not follow `L`, follow `ceil(L/s)`, or exceed `ceil(L/h)` by more than one cell for
non-final responses.

### B2. Unit tier

**B2a. Environment and build.**
- **Host and tree:** Linux, JDK 8, Maven 3.5+. Copy the tree to local disk first and never build in the
  shared tree:
  `export WORK=/path/on/local/disk/o99 && mkdir -p $WORK && rsync -a ~/hbase-2.6.7/ $WORK/hbase/`.
- **Test source:** create
  `$WORK/hbase/hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/TestO99ScanHeapSizeLimit.java`
  with the code below. It is in package `org.apache.hadoop.hbase.regionserver` to read the package-private
  progress getters.
- **Build:** `cd $WORK/hbase && mvn -pl hbase-server -am install -DskipTests -Dhadoop.profile=3.0`.
- **Run:** `mvn -pl hbase-server test -Dtest=TestO99ScanHeapSizeLimit -Dhadoop.profile=3.0 -Dsurefire.Xmx=3g`
  (surefire argLine from the root `pom.xml:739-743`; `-Xmx3g` keeps compressed oops).
- **Mini-cluster data:** goes under `$WORK/hbase/hbase-server/target/test-data/`.

```java
package org.apache.hadoop.hbase.regionserver;

import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.List;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.Cell;
import org.apache.hadoop.hbase.CompareOperator;
import org.apache.hadoop.hbase.HBaseTestingUtility;
import org.apache.hadoop.hbase.HConstants;
import org.apache.hadoop.hbase.PrivateCellUtil;
import org.apache.hadoop.hbase.TableName;
import org.apache.hadoop.hbase.client.ConnectionImplementation;
import org.apache.hadoop.hbase.client.Put;
import org.apache.hadoop.hbase.client.Result;
import org.apache.hadoop.hbase.client.Scan;
import org.apache.hadoop.hbase.client.Table;
import org.apache.hadoop.hbase.filter.SingleColumnValueFilter;
import org.apache.hadoop.hbase.ipc.HBaseRpcController;
import org.apache.hadoop.hbase.ipc.HBaseRpcControllerImpl;
import org.apache.hadoop.hbase.regionserver.ScannerContext.LimitScope;
import org.apache.hadoop.hbase.testclassification.MediumTests;
import org.apache.hadoop.hbase.testclassification.RegionServerTests;
import org.apache.hadoop.hbase.util.Bytes;
import org.junit.jupiter.api.*;
import org.apache.hadoop.hbase.shaded.protobuf.RequestConverter;
import org.apache.hadoop.hbase.shaded.protobuf.ResponseConverter;
import org.apache.hadoop.hbase.shaded.protobuf.generated.ClientProtos;
import org.apache.hadoop.hbase.shaded.protobuf.generated.ClientProtos.ScanRequest;
import org.apache.hadoop.hbase.shaded.protobuf.generated.ClientProtos.ScanResponse;

@Tag(RegionServerTests.TAG) @Tag(MediumTests.TAG)
@TestMethodOrder(MethodOrderer.OrderAnnotation.class)
public class TestO99ScanHeapSizeLimit {
  static final HBaseTestingUtility UTIL = new HBaseTestingUtility();
  static final TableName TN = TableName.valueOf("o99"), WIDE = TableName.valueOf("o99wide");
  static final byte[] CF = Bytes.toBytes("f");
  static final int ROWS = 50_000, COLS = 10, VAL = 16, WIDE_COLS = 100_000;
  static final String KEY = HConstants.HBASE_SERVER_SCANNER_MAX_RESULT_SIZE_KEY;
  static long H, S; // heap size and serialized size of one (uniform) cell, measured server side
  static HRegionServer RS; static HRegion REGION;
  static ClientProtos.ClientService.BlockingInterface STUB;

  @BeforeAll static void setUp() throws Exception {
    Configuration c = UTIL.getConfiguration();
    c.setLong(KEY, 1L << 20);
    c.setInt(HConstants.HBASE_RPC_TIMEOUT_KEY, 600_000);
    c.setInt(HConstants.HBASE_CLIENT_SCANNER_TIMEOUT_PERIOD, 600_000);
    UTIL.startMiniCluster(1);
    try (Table t = UTIL.createTable(TN, CF)) {
      List<Put> b = new ArrayList<>();
      for (int r = 0; r < ROWS; r++) {
        Put p = new Put(Bytes.toBytes(String.format("row-%08d", r)));
        for (int q = 0; q < COLS; q++) p.addColumn(CF, Bytes.toBytes(String.format("q%02d", q)), new byte[VAL]);
        b.add(p); if (b.size() == 1000) { t.put(b); b.clear(); }
      }
      t.put(b);
    }
    try (Table t = UTIL.createTable(WIDE, CF)) {           // one row of 100,000 cells (Part C)
      Put p = new Put(Bytes.toBytes("wide"));
      for (int q = 0; q < WIDE_COLS; q++) p.addColumn(CF, Bytes.toBytes(String.format("q%06d", q)), new byte[VAL]);
      t.put(p);
    }
    RS = UTIL.getMiniHBaseCluster().getRegionServer(0);
    REGION = UTIL.getMiniHBaseCluster().getRegions(TN).get(0);
    // NO flush: data stays in memstore so block-size progress (line 403) stays 0.
    assertEquals(0, REGION.getStores().get(0).getStorefilesCount(), "data must be memstore-only");
    try (RegionScanner s = REGION.getScanner(new Scan())) {
      List<Cell> v = new ArrayList<>(); s.nextRaw(v);
      H = v.get(0).heapSize(); S = PrivateCellUtil.estimatedSerializedSizeOf(v.get(0));
      for (Cell x : v) { assertEquals(H, x.heapSize()); assertEquals(S, PrivateCellUtil.estimatedSerializedSizeOf(x)); }
    }
    System.out.printf("O99 cellType=%s H=%d S=%d%n", "memstore", H, S);
    STUB = ((ConnectionImplementation) UTIL.getConnection()).getClient(RS.getServerName());
  }

  @AfterAll static void tearDown() throws Exception { UTIL.shutdownMiniCluster(); }

  /** Part A: drive nextRaw with the same ScannerContext the RPC builds; read the operand directly. */
  @Test @Order(1) void partA_operand() throws Exception {
    for (long L : new long[] { 65_536L, 1L << 20, 4L << 20 }) {
      int calls = 0; long total = 0;
      try (RegionScanner s = REGION.getScanner(new Scan())) {
        List<Cell> v = new ArrayList<>(); boolean more = true;
        while (more) {
          ScannerContext ctx = ScannerContext.newBuilder(true)
            .setSizeLimit(LimitScope.BETWEEN_CELLS, L, L, L).build();
          long n = 0, sumH = 0;
          do { more = s.nextRaw(v, ctx); for (Cell x : v) { n++; sumH += x.heapSize(); } v.clear(); }
          while (more && !ctx.checkSizeLimit(LimitScope.BETWEEN_ROWS));
          System.out.printf("O99A L=%d call=%d cells=%d heapProg=%d dataProg=%d blockProg=%d more=%b%n",
            L, calls, n, ctx.getHeapSizeProgress(), ctx.getDataSizeProgress(), ctx.getBlockSizeProgress(), more);
          assertEquals(sumH, ctx.getHeapSizeProgress());
          if (more) {
            assertTrue(ctx.getHeapSizeProgress() >= L);              // line 402 true
            assertTrue(ctx.getHeapSizeProgress() - H < L);           // stopped at the first crossing cell
            assertTrue(ctx.getDataSizeProgress() < L);               // line 401 false
            assertEquals(0, ctx.getBlockSizeProgress());             // line 403 false (memstore only)
            assertEquals((L + H - 1) / H, n);                        // ceil(L/H)
          }
          calls++; total += n;
        }
      }
      assertEquals((long) ROWS * COLS, total);
      System.out.printf("O99A L=%d calls=%d predictedCalls=%d%n", L, calls, ((long) ROWS * COLS + (L + H - 1) / H - 1) / ((L + H - 1) / H));
    }
  }

  /** Part B: real scan RPCs through the in-JVM RPC server; the key is changed via onConfigurationChange. */
  @Test @Order(2) void partB_rpc() throws Exception {
    for (long L : new long[] { 65_536L, 1L << 20, 4L << 20, 0L, -1L }) {
      setKey(L);
      rpcScan(REGION, new Scan(), "L=" + L, L > 0 ? L : -1);
    }
    setKey(64L << 20);                                           // positive control: per-scan cap binds
    rpcScan(REGION, new Scan().setMaxResultSize(256 * 1024), "control L=64MiB scanMax=256KiB", 256 * 1024);
    setKey(1L << 20);
  }

  /** Part C: a filter with hasFilterRow() moves the size scope to BETWEEN_ROWS: whole row overshoot. */
  @Test @Order(3) void partC_wholeRow() throws Exception {
    setKey(1L << 20);
    HRegion wide = UTIL.getMiniHBaseCluster().getRegions(WIDE).get(0);
    Scan scan = new Scan().setFilter(new SingleColumnValueFilter(CF, Bytes.toBytes("q000000"),
      CompareOperator.EQUAL, new byte[VAL]));
    long[] r = rpcScan(wide, scan, "partC L=1MiB hasFilterRow", -1);
    assertEquals(WIDE_COLS, r[1]);                                // all 100,000 cells in one response
  }

  static void setKey(long L) {
    Configuration c = new Configuration(UTIL.getConfiguration()); c.setLong(KEY, L);
    RS.getRSRpcServices().onConfigurationChange(c);             // same path as update_config
  }

  /** returns {responses, max cells in one response}; asserts ceil(cap/H) for non-final responses if cap>0 */
  static long[] rpcScan(HRegion region, Scan scan, String tag, long cap) throws Exception {
    HBaseRpcController hrc = new HBaseRpcControllerImpl();
    ScanResponse resp = STUB.scan(hrc,
      RequestConverter.buildScanRequest(region.getRegionInfo().getRegionName(), scan, Integer.MAX_VALUE, false));
    long id = resp.getScannerId(), seq = 0, i = 0, max = 0, total = 0;
    while (true) {
      long n = 0; for (Result x : ResponseConverter.getResults(hrc.cellScanner(), resp)) n += x.rawCells().length;
      boolean more = resp.getMoreResults() && resp.getMoreResultsInRegion();
      System.out.printf("O99B %s resp=%d cells=%d heapEst=%d more=%b%n", tag, i, n, n * H, more);
      if (cap > 0 && more) assertEquals((cap + H - 1) / H, n);
      max = Math.max(max, n); total += n; i++;
      if (!more) break;
      ScanRequest req = RequestConverter.buildScanRequest(id, Integer.MAX_VALUE, false, seq++, false, false, -1);
      hrc.reset(); resp = STUB.scan(hrc, req);
    }
    System.out.printf("O99B %s responses=%d maxCells=%d total=%d%n", tag, i, max, total);
    return new long[] { i, max, total };
  }
}
```

**B2b. Knobs.** `hbase.server.scanner.max.result.size = L`:
- **Part A:** `L ∈ {65,536; 1,048,576; 4,194,304}` bytes, passed straight into the `ScannerContext` (the
  same call `RSRpcServices.java:3444` makes).
- **Part B:** `L ∈ {65,536; 1 MiB; 4 MiB; 0; -1}`, set through `RSRpcServices.onConfigurationChange` (the
  online path). The initial 1 MiB comes from the mini-cluster `Configuration` (the restart path).
- **Why these values:** 64 KiB, 1 MiB and 4 MiB give 672, 42 and 11 RPCs over the data set, so
  several full responses are seen per value; 0 and -1 test the "disabled" edge.
- **Control:** server 64 MiB with `Scan.setMaxResultSize(262,144)` (per-scan cap known to bind via
  the `min` at `:3378`).
- **Part C:** `L = 1 MiB` with a `hasFilterRow` filter.

**B2c. Workload.**
- **Table `o99`:** 50,000 rows × 10 columns, cells of row 12 B, family 1 B, qualifier 3 B, value 16 B,
  kept in the memstore (no flush) so line 403 stays out.
- **Expected cell sizes** with JDK 8 64-bit and compressed oops:
  - key length is 2+12+1+1+3+8+1 = 28, so KeyValue length is 4+4+28+16 = 52;
  - `S = 52 + 4 = 56`;
  - on-heap MSLAB cell `H = align(ByteBufferKeyValue.FIXED_OVERHEAD 32 + 52) = 88`
    (`ByteBufferKeyValue.java:40-41, 263-266`);
  - the test prints the measured `H` and `S` and uses them.
- **Total:** 500,000 cells, about 44 MB of heap progress. Every `L` above is reached many times.
  `ceil(L/H)` is 745, 11,916 and 47,663 cells; `ceil(L/S)` would be 1,171, 18,725 and 74,899.
- **Part C:** one row of 100,000 cells, about 8.8 MB of heap progress at `H≈88`
  (qualifier 7 B), well past `L = 1 MiB`.

**B2d. Observables and instruments.**
- **Part A (the operand itself):** after each simulated RPC, `ctx.getHeapSizeProgress()`,
  `getDataSizeProgress()`, `getBlockSizeProgress()` and the cell count, read from the context
  (package-private getters, `ScannerContext.java:243-248, 267-269`).
- **Part B (through the RPC server):**
  - the cells per `ScanResponse` (decoded from the cell block by `ResponseConverter.getResults`);
  - `n x H` as the server-side heap progress. The cells are uniform, so this equals the operand that
    `RSRpcServices.java:3564` records.
- **Logs:** all values are printed with the prefix `O99A` / `O99B` to
  `hbase-server/target/surefire-reports/*TestO99ScanHeapSizeLimit-output.txt`.
- **Not observed here:** process memory (that is B3), and the exact branch in Part B, which is
  inferred from `n == ceil(L/H) != ceil(L/S)`.

**B2e. Procedure.**
1. Copy the tree and create the test file (B2a).
2. Run the `mvn ... install -DskipTests` command once.
3. Run the `mvn ... test -Dtest=TestO99ScanHeapSizeLimit` command.
4. `grep -h '^O99' $WORK/hbase/hbase-server/target/surefire-reports/*O99*-output.txt > $WORK/o99-unit.log`.
5. Fill the B2f table from the log, then check that no `java` process from surefire remains
   (`jps -l | grep surefire` is empty).

**B2f. Predictions** (stated with `H=88, S=56`; with measured values substitute in the formulas):

| Case | Cells per non-final RPC | Heap progress at stop | Data progress at stop | Block progress | RPCs over 500,000 cells |
|---|---|---|---|---|---|
| A/B `L=65,536` | `ceil(L/H)` = 745 | 65,560 (in `[L, L+H)`) | 41,720 (< L) | 0 | 672 |
| A/B `L=1 MiB` | 11,916 | 1,048,608 | 667,296 | 0 | 42 |
| A/B `L=4 MiB` | 47,663 | 4,194,344 | 2,669,128 | 0 | 11 |
| B `L=0`, `L=-1` | — | about 44,000,000 in the single response | — | 0 | 1 (all 500,000 cells; no size limit) |
| B control (64 MiB, scan 256 KiB) | `ceil(262,144/H)` = 2,979 | in `[262,144, +H)` | < 262,144 | 0 | 168 |
| C `L=1 MiB`, `hasFilterRow` | — | about 100,000 × H_wide ≫ 1 MiB | — | 0 | 1 (all 100,000 cells) |

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| Part A asserts pass; cells per RPC = `ceil(L/H)` for each `L`; `dataProg < L ≤ heapProg`; `blockProg = 0` | Line 402 is the tripping comparison and caps per-RPC heap progress at `[L, L+H)`: claim supported at the mechanism level |
| Part B cells per RPC = `ceil(L/H)` and scale with `L` (×16 from 64 KiB to 1 MiB, ×4 to 4 MiB) | The key reaches the check through the real RPC path, including online reload: claim supported |
| Cells per RPC = `ceil(L/S)` | Line 401 (data size), not 402, is binding: claim about the operand wrong |
| Cells per RPC do not change with `L`, or exceed `ceil(L/H)` by more than 1 | The key does not cap per-RPC accumulation: claim wrong |
| `L=0/-1` return everything in one response | The cap is disabled, not zero, at `<= 0`: confirms the A3 edge |
| `L=0/-1` give many small responses | The A3 edge reading is wrong |
| Control gives 2,979 cells per RPC | Instruments respond to a cap known to bind |
| Control gives otherwise | The test harness is broken; no conclusion |
| Part C gives one response with all cells | The whole-row overshoot path exists as traced |

**B2h. Controls.**
- **Memstore-only data** (asserted) removes line 403.
- **Uniform cells** make `n` an exact function of `H`.
- **Isolating the server key:** the per-scan max is left unset in Part B (the request is built without
  `HTable`), so `scanner.getMaxResultSize()` is `-1` and only the server key applies.
- **Time limit:** the RPC and lease timeouts are 600 s, so the time limit (300 s) cannot trip.
- **Row count:** `numberOfRows = Integer.MAX_VALUE` keeps the row-count limit out.
- **Control run:** the per-scan control shows that the harness detects a binding cap.

### B3. Cluster tier

**B3a. Environment and build.**
- **Host:** one Linux host with at least 16 GB RAM, 4+ cores, JDK 8 (or 11), and at least 10 GB free on a
  local disk. `RUN=/path/on/local/disk/o99-run` holds all data, logs and pids.
- **Build** (in the local copy `$WORK/hbase`, never the shared tree):
  `mvn clean install -DskipTests -Dhadoop.profile=3.0 && mvn package assembly:single -DskipTests -Dhadoop.profile=3.0`.
  Then `mkdir -p $RUN && tar xzf hbase-assembly/target/hbase-2.6.7-bin.tar.gz -C $RUN && export HBASE_HOME=$RUN/hbase-2.6.7`.
- **Daemons:** pseudo-distributed on the local filesystem: one HQuorumPeer, one HMaster and one
  HRegionServer, each started with `hbase-daemon.sh` (no ssh).
- **`$HBASE_HOME/conf/hbase-site.xml`:**
  - `hbase.cluster.distributed=true`
  - `hbase.rootdir=file://$RUN/root`
  - `hbase.wal.dir=file://$RUN/wal`
  - `hbase.tmp.dir=$RUN/tmp`
  - `hbase.zookeeper.quorum=localhost`
  - `hbase.zookeeper.property.dataDir=$RUN/zk`
  - `hbase.zookeeper.property.clientPort=22181`
  - `hbase.master.port=26000`, `hbase.master.info.port=26010`
  - `hbase.regionserver.port=26020`, `hbase.regionserver.info.port=26030`
  - `hbase.unsafe.stream.capability.enforce=false`
  - `hfile.block.cache.size=0.1` (keeps the heap baseline small)
  - `hbase.rpc.timeout=600000`, `hbase.client.scanner.timeout.period=600000` (time limit 300 s)
  - `hbase.regionserver.handler.count=30` (default; pool max is then 1,920 × 65 KiB ≈ 122 MiB)
  - `hbase.server.scanner.max.result.size=<L>` (B3b)
  - Check the ports are free first with `ss -ltn`.
- **`$HBASE_HOME/conf/hbase-env.sh`:**
  - `export HBASE_LOG_DIR=$RUN/logs HBASE_PID_DIR=$RUN/pids HBASE_MANAGES_ZK=true`
  - `export HBASE_MASTER_OPTS="-Xms512m -Xmx512m"`
  - `export HBASE_ZOOKEEPER_OPTS="-Xmx256m"`
  - `export HBASE_REGIONSERVER_OPTS="-Xms3g -Xmx3g -XX:+UseG1GC -XX:MaxDirectMemorySize=1g -XX:NativeMemoryTracking=summary -Xloggc:$RUN/logs/rs-gc.log -XX:+PrintGCDetails -XX:+PrintGCDateStamps"`
    (on JDK 11 replace the last three with `-Xlog:gc*:file=$RUN/logs/rs-gc.log:time`).
- **Client program** `$RUN/client/O99ScanLoad.java`, compiled with
  `javac -cp "$($HBASE_HOME/bin/hbase classpath)" -d $RUN/client $RUN/client/O99ScanLoad.java` and run with
  `java -Xmx6g -cp "$RUN/client:$HBASE_HOME/conf:$($HBASE_HOME/bin/hbase classpath)" O99ScanLoad ...`:

```java
import java.util.*; import java.util.concurrent.*;
import org.apache.hadoop.conf.Configuration; import org.apache.hadoop.hbase.*;
import org.apache.hadoop.hbase.client.*; import org.apache.hadoop.hbase.client.metrics.ScanMetrics;
import org.apache.hadoop.hbase.util.Bytes;
public class O99ScanLoad {
  public static void main(String[] a) throws Exception {
    Configuration conf = HBaseConfiguration.create();
    TableName tn = TableName.valueOf("o99"); byte[] cf = Bytes.toBytes("f");
    try (Connection conn = ConnectionFactory.createConnection(conf)) {
      if (a[0].equals("load")) {                       // load <rows>
        byte[] v = new byte[100]; new Random(1).nextBytes(v);
        try (BufferedMutator bm = conn.getBufferedMutator(tn)) {
          for (int r = 0; r < Integer.parseInt(a[1]); r++) {
            Put p = new Put(Bytes.toBytes(String.format("row-%08d", r)));
            for (int q = 0; q < 10; q++) p.addColumn(cf, Bytes.toBytes(String.format("q%02d", q)), v);
            bm.mutate(p);
          }
        }
        return;
      }
      // scan <threads> <passes> <caching> <scanMaxResultSize>
      int th = Integer.parseInt(a[1]), passes = Integer.parseInt(a[2]), caching = Integer.parseInt(a[3]);
      long smax = Long.parseLong(a[4]);
      ExecutorService ex = Executors.newFixedThreadPool(th); List<Future<long[]>> fs = new ArrayList<>();
      for (int t = 0; t < th; t++) fs.add(ex.submit(() -> {
        long cells = 0, rpcs = 0, bytes = 0;
        for (int p = 0; p < passes; p++) {
          Scan s = new Scan().setCaching(caching).setMaxResultSize(smax).setCacheBlocks(false)
            .setAllowPartialResults(true).setScanMetricsEnabled(true);
          try (Table tb = conn.getTable(tn); ResultScanner rs = tb.getScanner(s)) {
            for (Result r; (r = rs.next()) != null;) cells += r.size();
            ScanMetrics m = rs.getScanMetrics(); rpcs += m.countOfRPCcalls.get(); bytes += m.countOfBytesInResults.get();
          }
        }
        return new long[] { cells, rpcs, bytes };
      }));
      for (Future<long[]> f : fs) { long[] r = f.get();
        System.out.printf("O99C cells=%d rpcs=%d bytesPerRpc=%d%n", r[0], r[1], r[1] == 0 ? 0 : r[2] / r[1]); }
      ex.shutdown();
    }
  }
}
```

**B3b. Knobs.**
- **`hbase.server.scanner.max.result.size`** in `hbase-site.xml`, with a **RegionServer restart per
  value**. A restart resets the allocator pool counters and the histograms; `update_config` would
  work for the operand but not for the peak memory readings. The values:
  - 1 MiB = 1048576
  - 8 MiB = 8388608
  - 32 MiB = 33554432
  - key removed (default 104857600)
  - `-1` (cap disabled, A3)
- **Client:** per-scan `setMaxResultSize(Long.MAX_VALUE)` (= 9223372036854775807), so the server key is
  the binding term of the `min`, and `caching = 100000` rows. Caching is a fixed second bound of
  1,000,000 cells ≈ 170–176 MB of heap progress. It is above every finite `L`, so `L` binds when finite.
- **Positive control:** the key at its default (100 MiB) with the client `setMaxResultSize(1048576)`.

**B3c. Workload.**
- **Table:** `o99`, family `f`, 300,000 rows × 10 cells × 100-byte value.
  - Serialized cell in an HFile v3 with tags: KeyValue length 8+28+100+2 = 138, `s = 142`.
  - `h ≈ 170`: the off-heap pooled block gives a `ByteBufferKeyValue` with align(32)+138
    (`ByteBufferKeyValue.java:267`). An on-heap block gives a `SizeCachedKeyValue` with 32+138+6 = 176.
  - Totals: about 426 MB serialized and about 510–530 MB of heap progress per full scan; about 0.5 GB
    HFile plus about 0.5 GB WAL on `$RUN`.
- **Load:** once, then `flush 'o99'` and `major_compact 'o99'`. One region (10 GiB split size), one HFile,
  memstore empty. With one HFile, block progress leads the result by at most one 64 KiB block.
  Since `h/s ≈ 1.2`, the heap progress reaches `L` before the block progress for every `L ≥ 1 MiB`,
  so line 402 binds.
- **Scan per run:** `O99ScanLoad scan 8 2 100000 <smax>`, i.e. 8 concurrent full scans, each twice
  (about 8 GB of heap progress per run).
- **Arithmetic:**
  - at `L = 1 MiB`: about 500 RPCs per scan;
  - at `L = 100 MiB`: about 5;
  - at `L = -1`: 3 RPCs of up to the caching bound (about 170 MB of heap progress, about 142 MB
    serialized), so up to about 1.1 GB of responses are in flight at once across 8 threads.
- **Duration:** a few minutes per run.

**B3d. Observables and instruments.**
- **Per-RPC operand.** Poll RegionServer JMX every 2 s:
  `curl -s 'http://localhost:26030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=Server'`.
  Record `ScanSize_max`, `ScanSize_num_ops` and `ScanSize_99th_percentile` (histogram `scanSize`,
  fed from `RSRpcServices.java:3564`; `grep -i scansize` if the case differs). Histograms may reset
  per metrics snapshot, so keep the **maximum over all polls**.
- **Actual response bytes per RPC.** From the same polls, IPC
  `qry=Hadoop:service=HBase,name=IPC,sub=IPC`: `ResponseSize_max` (and `sentBytes`).
- **Response buffers.** Also from the polls, under `sub=Server`:
  `ByteBuffAllocatorTotalBufferCount` (pooled 65 KiB direct buffers ever created, a monotonic peak),
  `ByteBuffAllocatorUsedBufferCount`, `ByteBuffAllocatorHeapAllocationBytes` and
  `ByteBuffAllocatorPoolAllocationBytes`.
- **RS heap.**
  - `jstat -gc <rs-pid> 1000` for the whole run; peak used heap = max(S0U+S1U+EU+OU) in KB.
  - The GC log.
  - `jcmd <rs-pid> GC.heap_info` at the end.
- **RS native and process memory.**
  - `jcmd <rs-pid> VM.native_memory summary` at the start and the end ("Other"/"Internal" carries
    direct buffers).
  - `grep -E 'VmRSS|VmHWM' /proc/<rs-pid>/status` every 2 s.
- **Client.** `O99C` lines: cells, RPC count, and bytes per RPC (`countOfBytesInResults` per RPC).
- **Not directly observable:** heap held by one in-flight RPC. It is inferred from the per-RPC response
  size and the pool and heap-fallback counters. Heap peaks are noisy, so they are predicted only as
  relations.

**B3e. Procedure.**
1. Build and unpack (B3a), then write the config files and `O99ScanLoad.java` and compile it.
2. Start the daemons and wait for the RS to register (`echo status | $HBASE_HOME/bin/hbase shell -n`
   shows 1 live):

   ```
   $HBASE_HOME/bin/hbase-daemon.sh start zookeeper
   $HBASE_HOME/bin/hbase-daemon.sh start master
   $HBASE_HOME/bin/hbase-daemon.sh start regionserver
   ```

3. Create, load and compact the table:
   `echo "create 'o99', {NAME=>'f'}" | hbase shell -n`; `java ... O99ScanLoad load 300000`; then in the
   shell, `flush 'o99'`, `major_compact 'o99'`. Wait until `$RUN/root/data/default/o99/*/f/` holds one
   file and the RS log shows the compaction completed.
4. For each knob row in order (1 MiB, 8 MiB, 32 MiB, default, -1, control):
   1. Set the key in `hbase-site.xml` (or remove it).
   2. Restart the RS: `hbase-daemon.sh stop regionserver; hbase-daemon.sh start regionserver`, and wait
      until the region is open (`scan 'o99', {LIMIT=>1}` succeeds).
   3. Start the samplers in the background: the JMX poll loop, writing to `$RUN/obs/<run>-jmx.jsonl`;
      `jstat -gc <pid> 1000 > $RUN/obs/<run>-jstat.txt`; the `/proc` poll; and an NMT baseline. Get
      the pid from `cat $RUN/pids/hbase-*-regionserver.pid`.
   4. Run `java ... O99ScanLoad scan 8 2 100000 <smax>`, where `smax = 9223372036854775807`, or
      `1048576` for the control.
   5. Take the NMT summary, then stop the samplers.
5. Compute per run: max `ScanSize_max`, max `ResponseSize_max`, final `ByteBuffAllocatorTotalBufferCount`,
   `ByteBuffAllocatorHeapAllocationBytes / ScanSize_num_ops` (summed `num_ops` over polls), peak jstat heap,
   and peak `VmHWM`. Check that the RS did not die, and grep the RS log for `OutOfMemoryError`.
6. Clean up (B4).

**B3f. Predictions** (`h ≈ 170–176`, `s = 142`, 8 threads):

| Run | `ScanSize_max` (bytes) | `ResponseSize_max` | Pool `TotalBufferCount` (max 1,920) | Heap fallback per scan RPC | Peak RS heap |
|---|---|---|---|---|---|
| `L=1 MiB` | in `[1,048,576, 1,048,752)` | ≈ 0.81–0.84 × ScanSize_max (≈ 0.85 MB) | ≲ 300 | ≤ 11 KiB (only sub-`minSizeForReservoirUse` tails) | baseline + < 200 MB |
| `L=8 MiB` | in `[8,388,608, +176)` | ≈ 6.8–7.0 MB | ≲ 2,100 → may reach 1,920 | small | ≥ the 1 MiB run |
| `L=32 MiB` | in `[33,554,432, +176)` | ≈ 27–28 MB | = 1,920 (saturated) | ≫ 11 KiB (pool exhausted) | > the 1 MiB run |
| default (100 MiB) | in `[104,857,600, +176)` | ≈ 85–88 MB | 1,920 | ≫ 1 MiB | ≥ 1 MiB-run peak + 400 MB |
| `L=-1` | ≈ caching bound, 1,000,000 × h ≈ 170–176 MB (above 104,857,600: no size cap) | ≈ 142 MB | 1,920 | largest | largest; ≥ default-run peak (OOM or long GC pauses possible; recorded as a result) |
| control (100 MiB, scan 1 MiB) | in `[1,048,576, 1,048,752)` | ≈ 0.85 MB | as the 1 MiB run | as the 1 MiB run | as the 1 MiB run |

Two more predictions follow from the table:
- `ScanSize_max` follows `L` (ratio 8 and 4 between the first three runs, within 0.1 %).
- Client bytes per RPC rise and fall with `L` in the same way.

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| `ScanSize_max` sits in `[L, L+176)` for each finite `L`; `ResponseSize_max` and the pool and heap-fallback counters rise with `L` | The key caps per-RPC result memory in a real RS: claim confirmed |
| `ScanSize_max ≈ L × h/s` (about 1.2 L) or response size ≈ L | Data size (line 401) binds instead of heap size; the cap is looser than traced |
| `ScanSize_max` far above `L` (more than one row's heap) for a finite `L` | The cap is not enforced on this path: claim wrong |
| `ScanSize_max` and response size the same for all `L` | The key does not govern usage: claim wrong (check the control first) |
| `L=-1` shows `ScanSize_max` at the caching bound and the largest memory | Confirms "disabled at `<= 0`" and that the cap is what limited the other runs |
| `L=-1` behaves like a small cap | The A3 edge is wrong |
| Control: `ScanSize_max ≈ 1 MiB` at server 100 MiB | Instruments respond to a cap known to bind, so the finite-`L` readings are meaningful |
| Control did not move | Instrument or harness problem; no conclusion |
| Peak heap and `VmHWM` flat across runs while the response size follows `L` | The per-RPC cap holds, but host-level memory is dominated by other consumers (A4) at this concurrency: report as partial |

**B3h. Controls.**
- **Client cap out of the way:** the per-scan max is set to `Long.MAX_VALUE`, so the client default
  2 MiB cannot be the binding term.
- **Caching above every finite `L`:** caching is fixed at 100,000 rows.
- **Line 403 kept out:** one HFile after major compaction, and `cacheBlocks=false` keeps the block cache
  constant.
- **Time limit kept out:** 600 s timeouts.
- **Fresh counters:** a RegionServer restart per run resets the pool, the histograms and the heap.
- **Same workload in every run:** 8 threads × 2 passes over the same data.
- **Binding-cap check:** the control run.

**B4. Risks and cleanup.**
- **Disk:**
  - unit tier: under `$WORK/hbase/hbase-server/target/test-data` (< 1 GB);
  - cluster tier: `$RUN` (≤ 3 GB plus the distribution);
  - both on local disk, never shared storage.
- **Ports:** 22181 and 26000–26030; check them before starting.
- **Memory:** RS 3 GB heap + 1 GB direct, master 0.5 GB, ZK 0.25 GB, client 6 GB. The `L=-1` and
  default runs may drive RS GC thrash or OOM. That is a reading, not a failure; the RS is restarted
  for the next run.
- **Cleanup:**
  - Stop the daemons:

    ```
    $HBASE_HOME/bin/hbase-daemon.sh stop regionserver
    $HBASE_HOME/bin/hbase-daemon.sh stop master
    $HBASE_HOME/bin/hbase-daemon.sh stop zookeeper
    ```

  - Kill the sampler loops, `jstat` and any client JVM.
  - `jps -l` must show no `HRegionServer`, `HMaster`, `HQuorumPeer`, `O99ScanLoad` or surefire
    process; `kill` any leftover by pid.
  - `rm -rf $RUN $WORK` when done.

## C. Sources read

- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/ScannerContext.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RSRpcServices.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RegionScannerImpl.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/StoreScanner.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RegionCoprocessorHost.java (grep)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegionServer.java (grep)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MetricsRegionServer.java (grep)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/ByteBufferChunkKeyValue.java (grep)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MemStoreLAB.java (grep)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/compactions/Compactor.java (grep)
- hbase-server/src/main/java/org/apache/hadoop/hbase/mob/DefaultMobStoreCompactor.java (grep)
- hbase-server/src/main/java/org/apache/hadoop/hbase/quotas/OperationQuota.java, NoopOperationQuota.java, DefaultOperationQuota.java, RegionServerRpcQuotaManager.java (grep)
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/ServerCall.java, RpcServer.java, RpcCallContext.java (grep)
- hbase-common/src/main/java/org/apache/hadoop/hbase/HConstants.java
- hbase-common/src/main/java/org/apache/hadoop/hbase/KeyValue.java, ByteBufferKeyValue.java, SizeCachedKeyValue.java, NoTagsByteBufferKeyValue.java, PrivateCellUtil.java (parts)
- hbase-common/src/main/java/org/apache/hadoop/hbase/util/ClassSize.java (grep)
- hbase-common/src/main/java/org/apache/hadoop/hbase/io/ByteBuffAllocator.java (parts)
- hbase-common/src/main/resources/hbase-default.xml
- hbase-hadoop-compat/src/main/java/org/apache/hadoop/hbase/regionserver/MetricsRegionServerSource.java (grep)
- hbase-hadoop-compat/src/main/java/org/apache/hadoop/hbase/ipc/MetricsHBaseServerSource.java (grep)
- hbase-hadoop2-compat/src/main/java/org/apache/hadoop/hbase/regionserver/MetricsRegionServerSourceImpl.java (grep)
- hbase-client/src/main/java/org/apache/hadoop/hbase/shaded/protobuf/RequestConverter.java (grep)
- hbase-client/src/main/java/org/apache/hadoop/hbase/client/ConnectionConfiguration.java, ClientScanner.java, HTable.java, RawAsyncTableImpl.java, AsyncConnectionConfiguration.java, ConnectionImplementation.java, Admin.java (grep)
- hbase-client/src/main/java/org/apache/hadoop/hbase/filter/SingleColumnValueFilter.java (grep)
- hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/TestScannerBlockSizeLimits.java (lines 1-140)
- hbase-server/src/test/java/org/apache/hadoop/hbase/client/TestScanWithoutFetchingData.java
- hbase-server/src/test/java/org/apache/hadoop/hbase/MiniHBaseCluster.java (grep)
- hbase-server/pom.xml, pom.xml (grep: JUnit 5 deps, surefire Xmx)
- conf/hbase-env.sh, conf/hbase-site.xml (grep)
- bin/regionservers.sh, bin/zookeepers.sh, bin/hbase-daemon.sh (grep)

## D. Stage-4 feedback

none yet

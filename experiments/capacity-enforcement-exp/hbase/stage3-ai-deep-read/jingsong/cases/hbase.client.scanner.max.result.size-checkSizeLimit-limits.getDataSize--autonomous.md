# hbase.client.scanner.max.result.size — verification solution  <!-- file: cases/hbase.client.scanner.max.result.size-checkSizeLimit-limits.getDataSize--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | [`ScannerContext.java:401`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/ScannerContext.java#L401) — `progress.getDataSize() >= limits.getDataSize()`, the first term of the size check in `ScannerContext#checkSizeLimit` ([`ScannerContext.java:399-404`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/ScannerContext.java#L399-L404)). Not a helper unit. |
| Pinned source | `rel/2.6.7` |
| Session / date | agent, 2026-12-07 |
| Estimate | `positive` — the per-scan-RPC data-size limit `limits.dataSize` is `min(hbase.client.scanner.max.result.size (or Scan#setMaxResultSize), hbase.server.scanner.max.result.size, read quota)`, and the scan stops accumulating cells for one RPC response once that limit is reached, so the cells (and the cell block) a RegionServer holds for one scan RPC are bounded by the limit plus at most one cell (one row when partials are not allowed). Caveat: the heap-size term on line 402 uses the same limit value and its progress is always larger per cell, so in practice line 402 trips at or before line 401; the cap still follows the constraint. |
| Ground | — |

> Naming. `[constraint]` = `hbase.client.scanner.max.result.size` (the source a user tunes and the
> one that binds by default: 2 MiB vs the server's 100 MiB); `[function]` = `checkSizeLimit`;
> `[operand]` = `limits.getDataSize` (written `limits.getDataSize()` at the check; parentheses dropped
> from the file name).

## A. Constraint trace

**A1. The constraint.**

- **Name:** `hbase.client.scanner.max.result.size`. Kind: configuration key (client side), with a
  per-scan override `Scan#setMaxResultSize(long)`.
- **Declared:** [`HConstants.java:774-775`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-common/src/main/java/org/apache/hadoop/hbase/HConstants.java#L774-L775)
  (`HBASE_CLIENT_SCANNER_MAX_RESULT_SIZE_KEY`); Java default `DEFAULT_HBASE_CLIENT_SCANNER_MAX_RESULT_SIZE = 2 * 1024 * 1024`
  at `HConstants.java:788`; `hbase-default.xml:1577-1585` gives `2097152`. Both are 2 MiB, so there is no conflict.
- **Unit:** bytes. The server measures them as the sum of `PrivateCellUtil.estimatedSerializedSizeOf(cell)`
  (serialized KeyValue length + 4) for the data term, and `cell.heapSize()` for the heap term.
- **How it is set:** `hbase-site.xml` on the **client** classpath, `-Dhbase.client.scanner.max.result.size=…`
  to `hbase shell` (`jar-bootstrap.rb:73-78`), the client `Configuration`, or per scan through `Scan#setMaxResultSize`
  (shell: `scan 't', {MAX_RESULT_SIZE => n}`, `scan.rb:62`). It is read when a connection is created
  (`ConnectionConfiguration.java:136-137`, `AsyncConnectionConfiguration.java:111`). A change needs a **new client
  connection**, not a daemon restart. It is copied into each `Scan` whose own value is `<= 0`
  (`HTable.java:315-316`, `RawAsyncTableImpl.java:644-645`), sent in the protobuf Scan (`ProtobufUtil.java:973-974`),
  decoded on the RegionServer (`ProtobufUtil.java:1122-1123`), and stored in the region scanner
  (`RegionScannerImpl.java:112`, returned by `getMaxResultSize()` at `RegionScannerImpl.java:218-220`).
- **Read by:** the RegionServer (RS) process, in `RSRpcServices#scan`.
- **Other sources of the same limit** (the data limit is their minimum):
  - `hbase.server.scanner.max.result.size`, declared at `HConstants.java:781-782`, default `100 * 1024 * 1024`
    (`HConstants.java:796`; `hbase-default.xml:1586-1594` gives `104857600`, the same value). It is read into
    `RSRpcServices.maxScannerResultSize` (`RSRpcServices.java:357`, `4241-4242`), in `setReloadableGuardrails`, which
    is called from the constructor (`RSRpcServices.java:1300`) and from `onConfigurationChange` (`RSRpcServices.java:1346-1350`;
    `RSRpcServices` is registered with the configuration manager at `HRegionServer.java:2464`). It can therefore be changed
    **online** with `update_config` / `update_all_config`.
  - The read quota: `OperationQuota#getMaxResultSize()` (`OperationQuota.java:114-116`) is `Long.MAX_VALUE` when quotas
    are off (`NoopOperationQuota.java:78-80`; `hbase.quota.enabled` defaults to false, `QuotaUtil.java:70-71`).
  - The server key also alone sets the **block-bytes** limit of the same check (line 403).

**A2. What it caps.** RegionServer memory held for **one scan RPC response**. That is the `List<Result> results`
built in `RSRpcServices#scan` (`RSRpcServices.java:3713`), whose cells pin the HFile blocks they were read from until the
response is sent, plus the cell block that `addResults` (`RSRpcServices.java:646-664`) hands to the RPC layer, encoded into
`ByteBuffAllocator` buffers (pooled off-heap, falling back to heap) by `CellBlockBuilder#buildCellBlockStream`
(`ServerCall.java:307-309`, `CellBlockBuilder.java:214-222`). Indirectly it also caps the per-RPC batch the client receives
and caches (`ClientAsyncPrefetchScanner.java:88`, `AsyncTableResultScanner.java:106`). The quantity compared on line 401 is
`progress.dataSize`, the sum of `estimatedSerializedSizeOf(cell)` over the cells included so far in this RPC.

**A3. Mechanism.**

1. `RSRpcServices#scan(RpcController, ScanRequest)` computes `maxQuotaResultSize = min(maxScannerResultSize, quota.getMaxResultSize())`
   (`RSRpcServices.java:3701`) and calls the private `scan(...)` (`RSRpcServices.java:3733`).
2. `maxResultSize = min(scanner.getMaxResultSize(), maxQuotaResultSize)` if the client sent a positive value, else
   `maxQuotaResultSize` (`RSRpcServices.java:3376-3381`).
3. `maxCellSize = maxResultSize - rpcCall.getResponseCellSize()` and `maxBlockSize = maxQuotaResultSize - rpcCall.getBlockBytesScanned()`
   (`RSRpcServices.java:3437-3442`). The context is built with `keepProgress = true` and
   `setSizeLimit(sizeScope, maxCellSize, maxCellSize, maxBlockSize)` (`RSRpcServices.java:3428`, `3444`).
   **The data limit and the heap limit get the same value.** `sizeScope` is `BETWEEN_CELLS` when the client handles partials,
   which every 2.x client request does (`RequestConverter.java:389`, `408`, `425`; `RSRpcServices.java:3396-3423`), else `BETWEEN_ROWS`.
4. `StoreScanner#next` adds each included cell to the output and calls `incrementSizeProgress(cellSize, cell.heapSize())`
   with `cellSize = PrivateCellUtil.estimatedSerializedSizeOf(cell)` (`StoreScanner.java:631`, `679`; `PrivateCellUtil.java:2749-2751`).
   It then checks `checkSizeLimit(BETWEEN_CELLS)` and leaves its loop (`StoreScanner.java:720-722`, `792-794`).
5. **The check**, [`ScannerContext.java:401`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/ScannerContext.java#L401):
   `!skippingRow && hasSizeLimit(scope) && (progress.getDataSize() >= limits.getDataSize() || progress.getHeapSize() >= limits.getHeapSize() || progress.getBlockSize() >= limits.getBlockSize())`
   (`ScannerContext.java:399-404`). `hasSizeLimit` requires an enforceable scope and at least one positive limit (`ScannerContext.java:345-348`).
6. **When it is true:** `RegionScannerImpl#populateResult` returns `SIZE_LIMIT_REACHED` or `SIZE_LIMIT_REACHED_MID_ROW` (`RegionScannerImpl.java:356-361`),
   `nextInternal` returns (`RegionScannerImpl.java:528-535`), and the RPC loop re-checks at `BETWEEN_ROWS` and breaks
   (`RSRpcServices.java:3533-3558`). The response is sent with `moreResultsInRegion = true`, and the client issues the next
   scan RPC. **When it is false:** scanning continues, limited only by the time limit, the batch limit, `caching` (rows,
   default `Integer.MAX_VALUE`, `hbase-default.xml:565-566`) and the end of the region.
7. **Line 402 shadows line 401.** Every cell's `heapSize()` is larger than its `estimatedSerializedSizeOf()`:
   - `ByteBufferKeyValue.heapSize()` is `align(FIXED_OVERHEAD + length)` (`ByteBufferKeyValue.java:263-268`).
   - `KeyValue.heapSize()` is `align(FIXED_OVERHEAD) + length or array size` (`KeyValue.java:2235-2247`).
   - `SizeCachedKeyValue` adds more (`SizeCachedKeyValue.java:70-72`).

   With both limits equal to `maxCellSize`, `progress.heapSize >= L` therefore holds at the same cell as `progress.dataSize >= L`
   or at an earlier one. The data term on line 401 is never the only true term at the point where the scan stops, except when a
   coprocessor or filter path resets progress (`RegionScannerImpl.java:546-565`). The in-tree test helper sizes
   `setMaxResultSize` by cell **heap** size for this reason (`TestPartialResultsFromClientSide.java:391-393`).
8. **Overshoot and bypass:**
   - The check runs **after** a cell is added, so one RPC can exceed the limit by up to one cell.
   - With `BETWEEN_ROWS` scope (the client does not handle partials, or the filter has `hasFilterRow()`, which forces
     `BETWEEN_ROWS` at `RegionScannerImpl.java:463-471`), it can exceed the limit by up to one whole row, which is bounded only by
     `hbase.table.max.rowsize` (1 GiB, `HConstants.java:449-454`; `StoreScanner.java:682-690`).
   - Results that a coprocessor `preScannerNext` adds are subtracted from the limit but not stopped by it (`RSRpcServices.java:3716-3728`).
   - `skippingRow` turns the check off while the scanner skips a row (`ScannerContext.java:400`).
   - Nothing caps the **number of concurrent** scan RPCs except the handler count, so total RS memory for in-flight scan responses
     is roughly `#concurrent scan handlers × limit`.
   - If a client sets an enormous value, the server key (100 MiB default) is the effective ceiling. If both are enormous,
     nothing but `caching` and the region end bounds a response.

**A4. Other consumers.** Other RS memory that is not controlled by this constraint:

- the memstore (`hbase.regionserver.global.memstore.size`);
- the block cache (`hfile.block.cache.size`, BucketCache);
- RPC request buffers and the call queue (`hbase.ipc.server.max.callqueue.size`);
- the `ByteBuffAllocator` pool (`hbase.server.allocator.*`, `ByteBuffAllocator.java:69-75`);
- multi-get and batch responses, which are governed by `maxQuotaResultSize`, i.e. the server key (`RSRpcServices.java:812-819`);
- block bytes scanned, also governed by the server key (line 403);
- the client-side prefetch cache (`ClientAsyncPrefetchScanner.java:88`).

**A5. Evidence beyond the source.**

- The `hbase-default.xml` descriptions (`hbase-default.xml:1577-1594`): the server key is "a safety setting to protect the
  server from OOM situations".
- In-tree tests: `TestPartialResultsFromClientSide.java` (sizes `setMaxResultSize` by cell heap size, `:391-393`) and
  `TestScannerBlockSizeLimits.java` (sets the server key to 4200, `:69-74`).
- No external documents were relied on.

## B. Verification solution

**B1. Claim under test.** For a scan RPC served by a RegionServer, the cell data accumulated for one response is at most
`L + one cell` (partials allowed), where `L = min(hbase.client.scanner.max.result.size, hbase.server.scanner.max.result.size)`.
The RS memory held by in-flight scan responses therefore rises with `L` (about `#concurrent scans × L`).

Within a call, the stop happens when `progress.heapSize >= L` (line 402) at or before `progress.dataSize >= L` (line 401).
The claim is wrong if any of the following is seen:
- per-RPC data exceeds `L + one cell` while partials are allowed;
- per-RPC data does not change with `L`;
- in-flight RS memory does not grow with `L` while per-RPC data does;
- for small cells, the stop point matches the data-only threshold `ceil(L/d)` rather than the heap threshold `ceil(L/h)`.

### B2. Unit tier

**B2a. Environment and build.**

- JDK 8, Maven ≥ 3.5.
- Copy the tree to local disk: `mkdir -p /mydata/ce-o84 && rsync -a ~/hbase-2.6.7/ /mydata/ce-o84/hbase-src/`. All edits and
  builds happen there.
- Build: `cd /mydata/ce-o84/hbase-src && mvn -pl hbase-server -am install -DskipTests -Dhadoop.profile=3.0`.
- Two JUnit 5 test classes go into `hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/` (same package, so the
  package-private `ScannerContext` getters are accessible), tagged `@Tag(LargeTests.TAG)` like `TestScannerBlockSizeLimits`.
- Run: `mvn -pl hbase-server test -Dtest=TestScannerDataSizeLimitProbe -Dhadoop.profile=3.0`, and the same for
  `TestScanMaxResultSizeProbe`.
- Surefire's default fork JVM options are fine; the data is under 30 MB. Output lines prefixed `PROBE` appear in
  `hbase-server/target/surefire-reports/*-output.txt`.

**B2b. Knobs.**

- **U1 (operand level).** The `ScannerContext` limits are passed exactly as `RSRpcServices.java:3444` does, with `L` ∈
  {65,536; 1,048,576}. These are small and large relative to the cell sizes, and each needs only a few MB of data. Three variants:
  - **A** = production shape `setSizeLimit(BETWEEN_CELLS, L, L, 104,857,600)`;
  - **B** = data term alone `(L, Long.MAX_VALUE, Long.MAX_VALUE)`;
  - **C** = heap term alone `(Long.MAX_VALUE, L, Long.MAX_VALUE)`.

  Note that `-1` cannot be used to disable a term: `progress >= -1` is always true.
- **U2 (key level, minicluster).** Set on the client `Configuration` before creating the connection:
  `hbase.client.scanner.max.result.size` ∈ {65,536; 1,048,576; 4,194,304; `Long.MAX_VALUE`}. The server key is set to
  1,073,741,824 in the minicluster conf so it does not bind. Control: server key changed online to 262,144 via
  `getRSRpcServices().onConfigurationChange(conf2)`.

**B2c. Workload.** Row key `String.format("%010d", i)` (10 B), family `f`, qualifier `q`, no tags, so the key length is
2+10+1+1+1+8+1 = 24 B.

- **Small cells:** 10-byte value, so `d = 4+4+24+10 + 4 = 46` B per cell. 50,000 rows (2.3 MB). The 1 MiB limit is reached
  after 22,796 cells, so at least two full calls fit.
- **Large cells:** 10,000-byte value, so `d = 10,036` B. 2,000 rows (20.1 MB): 7 cells per call at 64 KiB, 105 at 1 MiB.

U1 loads each into a local region (`UTIL.createLocalHRegion(td, null, null)`) and runs once from the memstore (no flush) and
once after `region.flush(true)` (HFile cells). U2 loads the large set into a 1-RS minicluster table and flushes it.

**B2d. Observables and instruments.**

- **U1:** per simulated RPC, `ctx.getDataSizeProgress()` (the line-401 operand), `ctx.getHeapSizeProgress()`, the number of cells
  returned, and whether more remain. Per dataset, the first cell's `d = PrivateCellUtil.estimatedSerializedSizeOf(c)` and
  `h = c.heapSize()`.
- **U2:** per RPC, the sum of `estimatedSerializedSizeOf` over the `Result[]` delivered to
  `AdvancedScanResultConsumer#onNext` (one call per RPC response when `setAllowPartialResults(true)`); the number of `onNext`
  calls; and `ScanMetrics.countOfRPCcalls`.
- **Not observable here:** actual heap bytes. That is the job of B3.

**B2e. Procedure.**

1. Write `TestScannerDataSizeLimitProbe`. Its core, mirroring `RSRpcServices.java:3428-3537`:
   ```java
   static long[] oneCall(RegionScanner s, long dL, long hL, long bL) throws IOException {
     ScannerContext ctx = ScannerContext.newBuilder(true)
       .setSizeLimit(ScannerContext.LimitScope.BETWEEN_CELLS, dL, hL, bL).build();
     List<Cell> v = new ArrayList<>(); long cells = 0; boolean more;
     do { ctx.setBatchProgress(0); more = s.nextRaw(v, ctx); cells += v.size(); v.clear(); }
     while (more && !ctx.checkSizeLimit(ScannerContext.LimitScope.BETWEEN_ROWS));
     return new long[] { cells, ctx.getDataSizeProgress(), ctx.getHeapSizeProgress(), more ? 1 : 0 };
   }
   ```
   For each dataset × {memstore, flushed} × `L` × variant {A, B, C}:
   - open `region.getScanner(new Scan())`;
   - call `oneCall` three times and print `PROBE ds=.. src=.. L=.. var=.. call=i cells=.. data=.. heap=.. more=..`;
   - close the scanner.

   Also print `d` and `h` per dataset and source. Close the regions with `HBaseTestingUtility.closeRegionAndWAL`.
2. Write `TestScanMaxResultSizeProbe`:
   - `@BeforeAll`: set `HBASE_SERVER_SCANNER_MAX_RESULT_SIZE_KEY = 1L<<30`, `startMiniCluster(1)`, create the table, load the large
     set with `Table.put` in batches of 100, then `UTIL.flush(tn)`.
   - For each `L`: copy the conf, set `HBASE_CLIENT_SCANNER_MAX_RESULT_SIZE_KEY = L`, open `ConnectionFactory.createAsyncConnection(c).get()`,
     and scan with `new Scan().setAllowPartialResults(true).setScanMetricsEnabled(true)` and a consumer that records per-`onNext`
     bytes and counts `onComplete` on a latch. Print `PROBE L=.. rpcs=.. maxRpcBytes=.. totalBytes=..`.
   - Then the control: build `conf2` with the server key 262,144, call
     `UTIL.getMiniHBaseCluster().getRegionServer(0).getRSRpcServices().onConfigurationChange(conf2)`, scan with `L = 4,194,304`,
     print, and restore 1 GiB the same way.
3. Run both tests (B2a). Then `grep PROBE hbase-server/target/surefire-reports/*-output.txt`.

**B2f. Predictions.** Here `n(x) = ceil(L/x)`. "Full call" means `more = 1`.

- **U1 variant B (data term alone):** every full call stops at `n(d)` cells with `data ∈ [L, L+d)`:
  - small cells: 1,425 cells / 65,550 B at 64 KiB; 22,796 / 1,048,616 B at 1 MiB;
  - large cells: 7 / 70,252 B at 64 KiB; 105 / 1,053,780 B at 1 MiB.
- **U1 variant C (heap term alone):** stops at `n(h)` cells with `heap ∈ [L, L+h)`.
- **U1 variant A (production):** cell count equals variant C's, not B's, whenever `n(h) < n(d)`. The data progress at the stop is
  `n(h)·d < L` (≈ `L·d/h`). For small cells, where `h` exceeds `d` by at least ~12 B against `d = 46` B, A stops at clearly fewer
  cells than B and with `data < L`. For large cells, A, B and C may coincide or differ by one cell. Variant A never returns more
  cells than B. Memstore and flushed sources give the same pattern; only `h` differs.
- **U2:** per-RPC `maxRpcBytes ≤ L + 10,036` and `≥ L − n·(h−d)`, with about `ceil(2000/n(h_large))` RPCs carrying results
  (≈ 286, 20, 5 for 64 KiB, 1 MiB, 4 MiB).
  - With `L = Long.MAX_VALUE`, the server key (1 GiB) is the minimum, so all 2,000 cells (20,072,000 B) arrive in one RPC.
  - The control (server key 256 KiB, client 4 MiB) gives `maxRpcBytes ≤ 262,144 + 10,036`: the server key takes over.

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| U1-B stops at `ceil(L/d)` cells with data ∈ [L, L+d); U2 `maxRpcBytes` ≤ L + one cell and scales with L | The line-401 mechanism works as traced, and the key reaches it (claim holds) |
| U1-A cell count = U1-C, and U1-A data at stop < L for small cells | Line 402 (heap) decides; line 401 is shadowed (A3 step 7 confirmed) |
| U1-A cell count = U1-B, data at stop ≥ L for small cells | Line 401 decides, so A3 step 7 is wrong (cap claim unaffected) |
| U2 `maxRpcBytes` > L + one cell with partials allowed | The cap claim is wrong (overshoot path not traced) |
| U2 `maxRpcBytes` does not change between 64 KiB and 4 MiB | The key does not reach the check, so the claim is refuted |
| `L = Long.MAX_VALUE` does not give one RPC, or the control does not drop to ~256 KiB | The instrument or the server-minimum path is not as traced; not confirmed |

**B2h. Controls.**

- Variants B and C isolate each term.
- `L = Long.MAX_VALUE` shows the instrument moves when the cap is lifted, and the server-key control shows a second known cap binding.
- Memstore vs flushed rules out a cell-type artefact.
- `caching` stays at its default (`Integer.MAX_VALUE`), so the row count cannot be what stops a call; check that `cells/call` is
  not a constant independent of `L`.
- The time limit: the minicluster's RPC timeout is 60 s and the calls are short. A heartbeat (an empty `onNext`) would show if
  the time limit fired instead; count heartbeats via `onHeartbeat`.

### B3. Cluster tier

**B3a. Environment and build.**

- **Host:** one Linux host with ≥ 16 GB RAM and ≥ 15 GB free on local disk `/mydata` (check with `free -g` and `df -h /mydata`).
  JDK 8 (or 11) and Maven 3.5+.
- **Build:**
  ```
  cd /mydata/ce-o84/hbase-src
  mvn clean install -DskipTests -Dhadoop.profile=3.0
  mvn package assembly:single -DskipTests -Dhadoop.profile=3.0
  tar xzf hbase-assembly/target/hbase-2.6.7*-bin.tar.gz -C /mydata/ce-o84/
  ```
  Use `ls hbase-assembly/target/*bin.tar.gz` to find the exact name. `H=/mydata/ce-o84/hbase-2.6.7`.
- **Mode:** pseudo-distributed on the local filesystem with three JVMs: HMaster, one RegionServer, and HBase-managed ZooKeeper (HQuorumPeer).
- **`$H/conf/hbase-site.xml`:**
  ```
  hbase.cluster.distributed=true
  hbase.rootdir=file:///mydata/ce-o84/hbase-root
  hbase.tmp.dir=/mydata/ce-o84/tmp
  hbase.zookeeper.property.dataDir=/mydata/ce-o84/zk
  hbase.zookeeper.quorum=localhost
  hbase.unsafe.stream.capability.enforce=false
  hbase.wal.provider=filesystem
  hbase.server.scanner.max.result.size=1073741824
  hfile.block.cache.size=0.1
  hbase.regionserver.global.memstore.size=0.2
  ```
  Setting the server key to 1 GiB makes the client key bind; the smaller block cache and memstore leave working heap for responses.
- **`$H/conf/hbase-env.sh`:**
  ```
  export HBASE_LOG_DIR=/mydata/ce-o84/logs
  export HBASE_PID_DIR=/mydata/ce-o84/pids
  export HBASE_MANAGES_ZK=true
  export HBASE_MASTER_OPTS="-Xms1g -Xmx1g"
  export HBASE_REGIONSERVER_OPTS="-Xms3g -Xmx3g -XX:MaxDirectMemorySize=1g -XX:+UseG1GC -Xloggc:/mydata/ce-o84/logs/rs-gc.log -XX:+PrintGCDetails -XX:+PrintGCDateStamps"
  ```
  On JDK 11, replace the GC-log flags with `-Xlog:gc*:file=/mydata/ce-o84/logs/rs-gc.log:time`. Check the effective heap with
  `jcmd <rs-pid> VM.flags | grep MaxHeapSize`.
- **Client probe** `ScanProbe.java`, kept in `/mydata/ce-o84/probe/`, outside the distribution:
  - `load <rows> <valueSize>` writes rows `%010d`, `f:q`, random value, through a `BufferedMutator`.
  - `scan <L> <C> [caching]` sets `hbase.client.scanner.max.result.size=L` **on the client conf** (exercising the key path
    `RawAsyncTableImpl.java:644-645`). It runs `C` concurrent full-table scans on one `AsyncConnection` with
    `new Scan().setAllowPartialResults(true).setCacheBlocks(false)` (plus `setCaching(caching)` if given). The consumer is an
    `AdvancedScanResultConsumer` that adds `PrivateCellUtil.estimatedSerializedSizeOf` per `onNext`, keeps the max, counts RPCs,
    and discards the results.
  - It prints `L C rpcs totalBytes maxPerRpcBytes elapsedMs errors`.
  - Compile with `javac -cp "$($H/bin/hbase classpath)" -d /mydata/ce-o84/probe ScanProbe.java`. Run with
    `java -Xmx6g -cp "/mydata/ce-o84/probe:$($H/bin/hbase classpath)" ScanProbe …`.

**B3b. Knobs.**

- **Sweep:** `hbase.client.scanner.max.result.size` (client conf, new connection per run, no daemon restart) ∈
  {2,097,152 (the default); 16,777,216; 67,108,864; 134,217,728} at `C = 4`.
- **Server-key control:** with `L = 134,217,728`, set `hbase.server.scanner.max.result.size = 8388608` in `hbase-site.xml` and
  apply it online with `update_all_config`. Restore 1 GiB the same way afterwards.
- **Caching control:** `L = 134,217,728`, `caching = 10`.
- **Breaking step:** restart the RS with `-Xms1g -Xmx1g -XX:MaxDirectMemorySize=512m`, `C = 8`, and `L` ∈ {2,097,152; 268,435,456}.

**B3c. Workload.**

- Create the table:
  `echo "create 'ce_scan', {NAME => 'f'}, {SPLIT_ENABLED => false}" | $H/bin/hbase shell -n`
- Load and flush:
  `java … ScanProbe load 100000 10000`, then `echo "flush 'ce_scan'" | $H/bin/hbase shell -n`.

This gives 100,000 cells × 10,036 B = 1.004 GB in one region. Disk use is about 1 GB of HFile plus about 1 GB of WAL until it
is archived, so 15 GB free is ample. Each of the C scanners reads the whole table, so at L = 128 MiB each scanner makes about 8
RPCs of about 128 MiB and the 4 scanners overlap. One run takes 1–3 minutes. Repeat each value 3 times.

**B3d. Observables and instruments.**

1. **Client per-RPC bytes:** `maxPerRpcBytes` and `rpcs` from `ScanProbe` (the line-401 operand as delivered).
2. **RS JMX:** `curl -s 'http://localhost:16030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=Server' | grep -i '"scansize'`
   gives the `ScanSize_max` and `_num_ops` histograms, i.e. per-RPC `responseCellSize` = heap progress
   (`RSRpcServices.java:3564`, `MetricsRegionServer.java:204-209`).
   `…sub=IPC` with `grep -i responsesize` gives the per-response size (`RpcServer.java:464-475`).
   Read them immediately after each run.
3. **ByteBuffAllocator:** the delta in `ByteBuffAllocatorPoolAllocationBytes` + `ByteBuffAllocatorHeapAllocationBytes` (sub=Server)
   across a run, divided by `rpcs`, gives the cell-block bytes per RPC.
4. **Heap actually held:** in the GC log, the maximum **post-GC** heap occupancy during the run minus the idle baseline (the maximum
   post-GC occupancy over 60 s idle before the run): `ΔH`. As a cross-check, run `jstat -gc <rs-pid> 200` and record
   `S0U+S1U+OU` right after each YGC increment.
5. **Direct memory:** `curl -s 'http://localhost:16030/jmx?qry=java.nio:type=BufferPool,name=direct'` (`MemoryUsed`), sampled every
   1 s by a shell loop.
6. **Warnings:** `grep -c responseTooLarge $HBASE_LOG_DIR/*regionserver*.log`. Responses over 100 MB are logged (`RpcServer.java:184`, `198`, `479`).
7. **Breaking step:** `jps`, and `grep "Run out of memory" …regionserver*.log` (`RSRpcServices.java:1642-1659` halts the RS on an
   OOME in a handler).

**Not directly observable:** the exact bytes pinned by each in-flight response. `ΔH` plus direct memory is the proxy.

**B3e. Procedure.**

1. Check that ports 2181, 16000, 16010, 16020 and 16030 are free: `ss -ltn | egrep ':(2181|160[0-3]0)\b'`.
   Then `mkdir -p /mydata/ce-o84/{logs,pids,tmp,zk}`.
2. `$H/bin/start-hbase.sh`. Wait for `status` in `hbase shell -n` to show 1 live server; `jps` should show HMaster,
   HRegionServer and HQuorumPeer.
3. Create, load and flush (B3c). Wait 60 s idle and record the baseline (B3d items 2–5).
4. For each L in the sweep, ×3:
   - snapshot JMX;
   - start the direct-memory sampler;
   - `java … ScanProbe scan L 4`;
   - snapshot JMX again;
   - stop the sampler;
   - note the GC-log time window;
   - idle 30 s.
5. Server-key control: edit `hbase.server.scanner.max.result.size` to 8388608 in `$H/conf/hbase-site.xml`, then
   `echo "update_all_config" | $H/bin/hbase shell -n`, then `ScanProbe scan 134217728 4`. Restore 1073741824 and run `update_all_config` again.
6. Caching control: `ScanProbe scan 134217728 4 10`.
7. Breaking step:
   - `$H/bin/hbase-daemon.sh stop regionserver`, set the RS opts to 1g / 512m, `$H/bin/hbase-daemon.sh start regionserver`, wait
     for the region to open;
   - run `ScanProbe scan 2097152 8`;
   - then `ScanProbe scan 268435456 8` (client `-Xmx8g`);
   - check `jps` and the RS log.
8. Stop everything: `$H/bin/stop-hbase.sh`. Stop ZooKeeper if it is left (`$H/bin/hbase-daemon.sh stop zookeeper`). Check that
   `jps` shows no HMaster, HRegionServer, HQuorumPeer or ScanProbe.

**B3f. Predictions.**

| L (C=4) | maxPerRpcBytes | ScanSize_max | Alloc bytes / RPC | ΔH + Δdirect |
|---|---|---|---|---|
| 2 MiB | ≤ 2,107,188 | ≈ 2.1 MB | ≈ 2.1 MB | < 64 MB (noise level) |
| 16 MiB | ≤ 16,787,252 | ≈ 16.8 MB | ≈ 16.8 MB | ~64–200 MB |
| 64 MiB | ≤ 67,118,900 | ≈ 67 MB | ≈ 67 MB | ≥ 256 MB |
| 128 MiB | ≤ 134,227,764 | ≈ 134 MB | ≈ 134 MB | ≥ 512 MB |

- `maxPerRpcBytes` is `≤ L + 10,036`, and within `L·(1 − (h−d)/h)` of `L`.
- `ΔH + Δdirect` grows monotonically with `L`, roughly between `C·L` and `3·C·L` once `C·L` is well above GC noise. The
  in-flight response holds its pinned blocks (~L) plus its cell block (~L).
- Expected `rpcs` is about `4 × ceil(1.004e9 / L)`.
- `responseTooLarge` count is 0 for L ≤ 64 MiB and > 0 for 128 MiB.
- **Server-key control:** `maxPerRpcBytes ≤ 8,398,644`, and `ΔH` drops to the 16 MiB level or below.
- **Caching control:** `maxPerRpcBytes ≤ 10 × 10,036`.
- **Breaking step:** L = 2 MiB completes with no errors and the RS stays alive. L = 256 MiB at C = 8 (≥ 2 GiB in flight against a
  1 GiB heap) leads to "Run out of memory; RSRpcServices will abort itself immediately" or an `OutOfMemoryError: Direct buffer memory`
  in the RS log, the HRegionServer gone from `jps`, and probe errors.

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| `maxPerRpcBytes`, `ScanSize_max` and alloc/RPC track L, and ΔH rises with L | The constraint governs real RS memory per scan RPC (claim confirmed) |
| `maxPerRpcBytes` > L + one cell | The cap does not hold (claim refuted) |
| `maxPerRpcBytes` tracks L but ΔH is flat at all L, while the server-key control or breaking step does move memory | Per-RPC size is capped but does not translate into held memory (claim refuted for "actual resource") |
| ΔH flat **and** the breaking step shows no OOM at 256 MiB | Measurement too coarse or responses streamed; not confirmed. Repeat with C = 16 |
| Server-key control does not reduce `maxPerRpcBytes` to ~8 MiB | The min() path is wrong, or `update_all_config` did not apply. Check the RS log for "Reloading configuration" |
| Breaking step: OOM at 2 MiB too | Memory is set by something else (cache or memstore sizing); not attributable to L |

**B3h. Controls.**

- The idle baseline, and the 2 MiB run as the low reference.
- The server-key control and the caching control are two known caps on the same path.
- `setCacheBlocks(false)` keeps the block cache from growing with the scan, and the block cache is capped at 0.1 of the heap
  anyway, so ΔH is not cache fill.
- Writes are finished and flushed before the scans, so the memstore is constant.
- Repeat each value 3 times. A run that shows heartbeats (time limit) is reported separately.
- The same table and the same `C` in every run.

**B4. Risks and cleanup.**

- **Disk:** about 2–3 GB under `/mydata/ce-o84`, plus the build (~5 GB in `~/.m2` and `target/`). Delete
  `/mydata/ce-o84/{hbase-root,zk,tmp,logs}` after the logs are saved.
- **Shared storage:** none is used. Do not build in `~/hbase-2.6.7` or in the repository.
- **Ports:** 2181 and 16000–16030. If they are taken, set `hbase.zookeeper.property.clientPort`, `hbase.master.port`,
  `hbase.master.info.port`, `hbase.regionserver.port` and `hbase.regionserver.info.port`.
- **Memory:** about 1 + 3 + 0.5 GB of daemons plus a 6 GB client (8 GB in the breaking step). Do not run on a host with less
  than 16 GB free.
- **The breaking step deliberately kills the RS.** Afterwards run `stop-hbase.sh`, and kill any remaining HMaster or HQuorumPeer
  with `hbase-daemon.sh stop master` / `stop zookeeper`.
- **Unit tier:** the minicluster runs inside the surefire JVM. Check `jps` for leftover `surefirebooter` processes.
- **Final check:** `jps` shows no HMaster, HRegionServer, HQuorumPeer, ScanProbe or surefire process.

## C. Sources read

hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/ScannerContext.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RSRpcServices.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RegionScannerImpl.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/StoreScanner.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RegionCoprocessorHost.java (grep)
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MetricsRegionServer.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegionServer.java (grep)
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RegionScanner.java (grep)
hbase-server/src/main/java/org/apache/hadoop/hbase/quotas/OperationQuota.java
hbase-server/src/main/java/org/apache/hadoop/hbase/quotas/NoopOperationQuota.java
hbase-server/src/main/java/org/apache/hadoop/hbase/quotas/QuotaUtil.java (grep)
hbase-server/src/main/java/org/apache/hadoop/hbase/quotas/DefaultOperationQuota.java (grep)
hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/RpcServer.java
hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/ServerCall.java (grep)
hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/CallRunner.java
hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/MetricsHBaseServer.java (grep)
hbase-client/src/main/java/org/apache/hadoop/hbase/ipc/CellBlockBuilder.java (grep)
hbase-client/src/main/java/org/apache/hadoop/hbase/client/ConnectionConfiguration.java (grep)
hbase-client/src/main/java/org/apache/hadoop/hbase/client/AsyncConnectionConfiguration.java (grep)
hbase-client/src/main/java/org/apache/hadoop/hbase/client/RawAsyncTableImpl.java
hbase-client/src/main/java/org/apache/hadoop/hbase/client/HTable.java
hbase-client/src/main/java/org/apache/hadoop/hbase/client/Scan.java (grep)
hbase-client/src/main/java/org/apache/hadoop/hbase/client/ClientAsyncPrefetchScanner.java (grep)
hbase-client/src/main/java/org/apache/hadoop/hbase/client/AsyncTableResultScanner.java (grep)
hbase-client/src/main/java/org/apache/hadoop/hbase/client/AdvancedScanResultConsumer.java (grep)
hbase-client/src/main/java/org/apache/hadoop/hbase/client/metrics/ScanMetrics.java (grep)
hbase-client/src/main/java/org/apache/hadoop/hbase/shaded/protobuf/ProtobufUtil.java (grep)
hbase-client/src/main/java/org/apache/hadoop/hbase/shaded/protobuf/RequestConverter.java (grep)
hbase-common/src/main/java/org/apache/hadoop/hbase/HConstants.java
hbase-common/src/main/java/org/apache/hadoop/hbase/PrivateCellUtil.java
hbase-common/src/main/java/org/apache/hadoop/hbase/KeyValue.java
hbase-common/src/main/java/org/apache/hadoop/hbase/ByteBufferKeyValue.java
hbase-common/src/main/java/org/apache/hadoop/hbase/SizeCachedKeyValue.java
hbase-common/src/main/java/org/apache/hadoop/hbase/io/ByteBuffAllocator.java (grep)
hbase-common/src/main/resources/hbase-default.xml
hbase-hadoop-compat/src/main/java/org/apache/hadoop/hbase/regionserver/MetricsRegionServerSource.java (grep)
hbase-hadoop-compat/src/main/java/org/apache/hadoop/hbase/ipc/MetricsHBaseServerSource.java (grep)
hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/TestScannerBlockSizeLimits.java
hbase-server/src/test/java/org/apache/hadoop/hbase/TestPartialResultsFromClientSide.java (grep)
hbase-server/src/test/java/org/apache/hadoop/hbase/HBaseTestingUtility.java (grep)
hbase-mapreduce/src/test/java/org/apache/hadoop/hbase/PerformanceEvaluation.java (grep)
hbase-shell/src/main/ruby/shell/commands/scan.rb, hbase-shell/src/main/ruby/hbase/admin.rb, hbase-shell/src/main/ruby/jar-bootstrap.rb (grep)
bin/hbase, conf/hbase-env.sh (grep)

## D. Stage-4 feedback

none yet

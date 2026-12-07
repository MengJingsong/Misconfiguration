# hbase.server.scanner.max.result.size — verification solution  <!-- file: cases/hbase.server.scanner.max.result.size-checkSizeLimit-limits.getDataSize--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | [`ScannerContext.java:401`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/ScannerContext.java#L401), the data-size comparison `progress.getDataSize() >= limits.getDataSize()` inside `checkSizeLimit(LimitScope)` ([`#L399-L404`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/ScannerContext.java#L399-L404)). Name parts: constraint `hbase.server.scanner.max.result.size`; function `checkSizeLimit`; operand `limits.getDataSize()` (the `()` is dropped in the file name) |
| Pinned source | `rel/2.6.7` |
| Session / date | agent, 2026-12-07 |
| Estimate | `positive`. The limit is set from `min(Scan.maxResultSize, hbase.server.scanner.max.result.size, read quota)`. It stops each scan RPC once the cells collected reach it, so the cells, and the response cellblock the RegionServer builds for that RPC, stay at most about one cell (one row for `hasFilterRow` filters) over the limit. Caveat: on the RPC path the heap-size comparison on the next line (402) gets the same value and always fires first. The data-size comparison at line 401 is therefore never the one that decides there, and the cap actually works through 402 and 403. |
| Ground | — |

## A. Constraint trace

**A1. The constraint.**
- **Name:** `hbase.server.scanner.max.result.size`. **Kind:** configuration key.
- **Declared** as `HConstants.HBASE_SERVER_SCANNER_MAX_RESULT_SIZE_KEY` at
  [`HConstants.java:781-782`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-common/src/main/java/org/apache/hadoop/hbase/HConstants.java#L781-L782).
  The Java default is `DEFAULT_HBASE_SERVER_SCANNER_MAX_RESULT_SIZE = 100 * 1024 * 1024` (`HConstants.java:796`).
  The `hbase-default.xml` entry is at `hbase-common/src/main/resources/hbase-default.xml:1587-1594`. Its value is `104857600`, the same as the Java default, and it is described as "a safety setting to protect the server from OOM situations".
- **Unit:** bytes (`long`).
- **Read by:** the RegionServer (and the HMaster's own RPC services). `RSRpcServices.setReloadableGuardrails` reads it into the field `maxScannerResultSize` (`RSRpcServices.java:357`, `:4236-4243`). That method runs at construction (`:1300`) and again on `onConfigurationChange` (`:1346-1351`), and the RegionServer registers `RSRpcServices` as a configuration observer (`HRegionServer.java:2464`).
- **Setting it:** in `hbase-site.xml` on the RegionServer. It can be applied **online** with `update_config '<server>'` or `update_all_config` in `hbase shell`; no restart is needed.
- **Other sources of the same limit.** The value the check compares is not the key alone:
  1. **Client key `hbase.client.scanner.max.result.size`** (`HConstants.java:774-775`, default 2 MiB at `:788`, `hbase-default.xml:1578-1579`). The client copies it into the `Scan` when the scan does not set `maxResultSize` itself (`HTable.java:315-317`, `RawAsyncTableImpl.java:644-646`, `ConnectionConfiguration.java:136-137`). The server sees it as `RegionScannerImpl.maxResultSize` (`RegionScannerImpl.java:112`).
  2. **Read quota** (`OperationQuota.getMaxResultSize()`, `OperationQuota.java:114-116`). It is effectively unbounded when quotas are off.
- **How they combine:** `maxQuotaResultSize = min(maxScannerResultSize, quota.getMaxResultSize())` (`RSRpcServices.java:3701`). Then `maxResultSize = min(scan.maxResultSize, maxQuotaResultSize)` when the scan's value is greater than 0, else `maxQuotaResultSize` (`:3376-3381`).
- **Why the server key is the primary constraint:** it is the operator's RegionServer-side ceiling and always takes part in the `min`. With stock settings the client's 2 MiB is smaller and is what binds.

**A2. What it caps.** It caps the RegionServer heap held for **one scan RPC's results**. That memory is the `List<Result>` collected in `RSRpcServices.scan` (cells pointing at HFile block or memstore buffers), plus the response cellblock that `ServerCall` encodes from it: on heap, or in pooled direct buffers when `hbase.server.allocator.pool.enabled=true`, falling back to heap when the pool is exhausted (`ServerCall.java:307-320`, `ByteBuffAllocator.java:182-185`, `:376-395`).
- **Quantity compared at line 401:** `progress.dataSize` = Σ `PrivateCellUtil.estimatedSerializedSizeOf(cell)` = Σ (`cell.getSerializedSize() + 4`) over the cells added to the result (`StoreScanner.java:679`, `PrivateCellUtil.java:2749-2751`).
- **Line 402** compares Σ `cell.heapSize()` against the same value.
- **Line 403** compares the bytes of the blocks scanned against `maxQuotaResultSize`, which is the server key without the client's value.
- **Scope:** this is a per-RPC (per-call) limit, not a global one. Total use is about (concurrent scan RPCs, at most `hbase.regionserver.handler.count` = 30) × limit.

**A3. Mechanism.**
1. **Building the limits.** `RSRpcServices.scan(...)` (`RSRpcServices.java:3370`) computes `maxResultSize` (`:3376-3381`). It then sets `maxCellSize = maxResultSize - rpcCall.getResponseCellSize()` and `maxBlockSize = maxQuotaResultSize - rpcCall.getBlockBytesScanned()` (`:3437-3442`); the subtraction accounts for results a coprocessor's `preScannerNext` already added. It builds a `ScannerContext` with `keepProgress=true` and `setSizeLimit(sizeScope, maxCellSize, maxCellSize, maxBlockSize)` (`:3427`, `:3444`), so the **data-size and heap-size limits are the same number** (`ScannerContext.Builder.setSizeLimit`, `ScannerContext.java:489-496`).
2. **Scope.** `sizeScope` is `BETWEEN_CELLS` when the client handles partials, which every 2.x client sets (`RequestConverter.java:389`, `:408`, `:425`). Otherwise it is `BETWEEN_ROWS` (`RSRpcServices.java:3417-3418`). A filter with `hasFilterRow()==true` forces `BETWEEN_ROWS` (`RegionScannerImpl.java:457-470`).
3. **Progress.** For each included cell, `StoreScanner.next` calls `scannerContext.incrementSizeProgress(cellSize, cell.heapSize())` (`StoreScanner.java:679`). It then checks `checkSizeLimit(BETWEEN_CELLS)` and breaks out of the loop when the limit is reached (`:720-721`, and `:792` for filtered cells). `RegionScannerImpl.populateResult` checks again and sets `SIZE_LIMIT_REACHED[_MID_ROW]` (`RegionScannerImpl.java:358-361`). `RSRpcServices.scan` checks `checkSizeLimit(BETWEEN_ROWS)` after every `nextRaw` and leaves the loop, returning the results gathered so far (`RSRpcServices.java:3523-3550`).
4. **The check:** [`ScannerContext.java:401`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/ScannerContext.java#L401), `progress.getDataSize() >= limits.getDataSize()`. It is OR-ed with heap (402) and block (403). The whole expression is guarded by `!skippingRow && hasSizeLimit(scope)` (`:400`).
   - **True** (limit reached): the scan stops collecting. The RPC returns the `Result`s so far (partial if mid-row), the client issues the next `ScanRequest`, and the next RPC's progress starts at 0 because a new `ScannerContext` is built per RPC.
   - **False:** the scan continues.
5. **Overshoot.** The check runs after a cell has already been added, so one RPC holds at most limit + one cell (`BETWEEN_CELLS`), or limit + one row (`BETWEEN_ROWS`). A row is bounded only by `hbase.table.max.rowsize` (default 1 GiB, `HConstants.java:449-454`, `StoreScanner.java:683-690`).
6. **Line 401 never decides on the RPC path.** For every cell type the reader produces, `heapSize() ≥ estimatedSerializedSizeOf()`:
   - `SizeCachedKeyValue`/`NoTags`: align(40) + length + 6 (`KeyValue.java:2235-2246`, `SizeCachedKeyValue.java:35,70-72`).
   - `ByteBufferKeyValue`: align(FIXED_OVERHEAD) + length (`ByteBufferKeyValue.java:263-268`).

   Both limits hold the same value, so the heap comparison (402) is true no later than 401. The block comparison (403) can fire earlier still, by up to one block. Line 401 is decisive only where a caller sets distinct limits, for example a coprocessor or a direct `ScannerContext` user. Compaction sets every size limit to `Long.MAX_VALUE` (`Compactor.java:440`).
7. **Bypasses.**
   - **The key set to 0 or a negative value:** `maxCellSize` and `maxBlockSize` are ≤ 0, so `hasSizeLimit` is false (`ScannerContext.java:345-348`). **The size limit is then disabled**, and an RPC returns up to `caching` rows (default `Integer.MAX_VALUE`, `hbase-default.xml:565-566`). Only the time limit and heartbeats remain.
   - **`skippingRow`:** sizes are not tracked while a row is being skipped (`:199-218`).
   - **Gets and multi-gets** use a different path (`RSRpcServices.java:812-826`).

**A4. Other consumers.** Other things use RegionServer heap that this limit does not control:
- block cache (`hfile.block.cache.size`) and memstores (`hbase.regionserver.global.memstore.size`);
- concurrent scan RPCs. The cap is per RPC, so N handlers can hold N × limit;
- blocks retained by cells until `shipped()`;
- RPC call queues (`hbase.ipc.server.max.callqueue.size`);
- the `ByteBuffAllocator` direct pool;
- write-path request buffers;
- on the client, the scanner cache (bounded separately by the client key).

**A5. Evidence beyond the source.**
- HBASE-13362 "Set max result size from client only (like scanner caching)" (https://issues.apache.org/jira/browse/HBASE-13362). It introduced `hbase.server.scanner.max.result.size` as a server-side safety limit ("server returns the results it has gathered so far" when reached), unlimited in 0.98/1.0 and 100 MB from 1.1. Fix versions include 2.0.0.
- `hbase-default.xml` description (above).
- Test `hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/TestScannerBlockSizeLimits.java` sets this key to 4200 and checks RPC counts. It concerns the block-size limb (403); used only as a pattern.

## B. Verification solution

**B1. Claim under test.** For a scan, each scan RPC returns cells whose summed `estimatedSerializedSizeOf` (the line-401 operand) is at most L + one cell. Here L = min(`hbase.server.scanner.max.result.size`, the scan's max result size). The RegionServer's per-RPC response size, and the heap it uses for in-flight scan responses, therefore scale with L. With the key set to 0 the cap disappears and a single RPC returns the whole scan range. The claim is false if per-RPC size does not track L, or if it exceeds L by more than one cell (one row for `hasFilterRow` scans).

### B2. Unit tier

**B2a. Environment and build.**
- JDK 8, Maven ≥ 3.5, on a Linux host with ≥ 8 GB RAM.
- Copy the tree to local disk; never build in the shared copy: `WORK=/mydata/o98` (local disk, ≥ 20 GB free; check with `df -h /mydata`), then `rsync -a ~/hbase-2.6.7/ $WORK/src/`.
- Build: `cd $WORK/src && mvn -pl hbase-server -am install -DskipTests -Dhadoop.profile=3.0`.
- Test source: `$WORK/src/hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/TestO98DataSizeLimit.java`. It must be in package `org.apache.hadoop.hbase.regionserver`, because `ScannerContext.getDataSizeProgress()`, `getHeapSizeProgress()` and `setBatchProgress()` are package-private.
- Use JUnit 5 with `@Tag(LargeTests.TAG)`, like `TestScannerBlockSizeLimits`.
- Surefire's default heap (from `pom.xml` `argLine`) is enough: data is ≤ 11 MB.

**B2b. Knobs.**
- **U1 (region level, isolates line 401):** a data-size limit L ∈ {16384, 262144, 1048576, 4194304} bytes (16 KiB to 4 MiB, ×16 steps; the largest stays below the 10 MB dataset). Heap and block limits are set to `Long.MAX_VALUE` so only line 401 can fire, via `ScannerContext.newBuilder(true).setSizeLimit(LimitScope.BETWEEN_CELLS, L, Long.MAX_VALUE, Long.MAX_VALUE).build()`.
  - U1-shadow: the same L for data and heap, as the RPC path sets it.
  - U1-none: all three limits 0, so no size limit.
- **U2 (RPC path in a `MiniHBaseCluster`):** the server key L_s ∈ {65536, 1048576} with the client key at 1073741824 (1 GiB), so the server key binds.
  - U2-client: server key 1048576, client `Scan.setMaxResultSize(65536)`, so the client value binds.
  - U2-off: server key 0, so the cap is disabled.
  - Set it online: `Configuration c = new Configuration(rs.getConfiguration()); c.setLong(HConstants.HBASE_SERVER_SCANNER_MAX_RESULT_SIZE_KEY, Ls); rs.getRSRpcServices().onConfigurationChange(c);`. This is the same path `update_config` uses (`RSRpcServices.java:1346-1351`).

**B2c. Workload.**
- **Table:** one region, one family `f`, qualifier `q`, `VERSIONS=1`, default 64 KiB blocks.
- **Rows:** 10,000 rows with key `String.format("row%07d", i)` (10 bytes) and a 1000-byte value.
- **Per-cell sizes:** KeyValue length = 4+4+(2+10+1+1+1+8+1)+1000 = 1032. The line-401 increment is c = `estimatedSerializedSizeOf` ≈ 1036; heap h ≈ 1032+46 = 1078 per cell from on-heap blocks. The test reads c and h from the first returned cell rather than assuming them.
- **Total:** ≈ 10.36 MB of data-size progress, so every L ≤ 4 MiB is reached: 4 MiB needs 4049 cells < 10,000.
- `region.flush(true)` after loading, so cells come from HFile blocks.
- **U1:** `HRegion region = TEST_UTIL.createLocalHRegion(td, null, null)`. Load with `region.put`, flush, open `RegionScannerImpl s = region.getScanner(new Scan())`. Then loop as `RSRpcServices.scan` does:
  `do { ctx.setBatchProgress(0); more = s.nextRaw(values, ctx); for (Cell x : values) { sumData += PrivateCellUtil.estimatedSerializedSizeOf(x); sumHeap += x.heapSize(); cells++; } values.clear(); } while (more && !ctx.checkSizeLimit(LimitScope.BETWEEN_ROWS));`
  Inside `region.startRegionOperation()`/`closeRegionOperation()`, with a fresh scanner per L.
- **U2:** `TEST_UTIL.startMiniCluster(1)` with conf `hbase.client.scanner.max.result.size=1073741824`. Create the same table with a test `RegionObserver` (`O98Observer`, a static nested class, attached via `TableDescriptorBuilder.setCoprocessor`). In `postScannerNext(ctx, s, List<Result> result, int limit, boolean hasNext)` it records, per call, Σ `estimatedSerializedSizeOf` and Σ `heapSize` over `result`'s cells into static `AtomicLong maxData`, `maxHeap` and a `List<Long>` of per-call data sizes.
  - Load with `table.put` in batches of 500 and `admin.flush`.
  - Scan the full table with `table.getScanner(new Scan().setScanMetricsEnabled(true))` and drain it.
  - Read `ScanMetrics.countOfRPCcalls` and `countOfBytesInResults`.

**B2d. Observables and instruments.**
- **U1:** `ctx.getDataSizeProgress()` and `ctx.getHeapSizeProgress()` at loop exit (the operands of 401 and 402), `sumData`, `cells`, and `ctx.scannerState`.
- **U2:**
  - the per-call data size from the observer (the RPC's operand, from the same formula);
  - the per-call heap sum;
  - client `countOfRPCcalls`;
  - the RS metric `scanSize` through `rs.getMetrics()`, which is the heap progress per RPC (`RSRpcServices.java:3564`, `:3590`).
- **Not observable here:** the actual heap or direct memory held by the response buffer (cluster tier).

**B2e. Procedure.**
1. Write `TestO98DataSizeLimit` with methods `u1DataOnly`, `u1Shadow`, `u1None`, `u2ServerBinds`, `u2ClientBinds`, `u2Off`. U2 uses its own `@BeforeAll` mini cluster; U1 needs no cluster, so U1 and U2 can be two classes. Each method prints one line per L: `L, c, h, cells, dataProgress, heapProgress, sumData, state` (U1) or `Ls, rpcCalls, maxData, maxHeap, perCallData[]` (U2).
2. Run `cd $WORK/src && mvn -pl hbase-server test -Dtest=TestO98DataSizeLimit -Dhadoop.profile=3.0 2>&1 | tee $WORK/u.log`.
3. Copy the printed lines and `hbase-server/target/surefire-reports/*TestO98*` to `$WORK/results/`.

**B2f. Predictions** (c ≈ 1036, h ≈ 1078; the test recomputes them with the actual c and h):

| Run | L | Prediction |
|---|---|---|
| U1 data-only | 16384 | stops at n = ceil(L/c) = 16 cells; dataProgress = sumData = 16·c ≈ 16,576; L ≤ dataProgress < L + c; state `SIZE_LIMIT_REACHED` |
| U1 data-only | 262144 | 254 cells, ≈ 263,144 |
| U1 data-only | 1048576 | 1013 cells, ≈ 1,049,468 |
| U1 data-only | 4194304 | 4049 cells, ≈ 4,194,764 |
| U1 shadow | each L | stops at ceil(L/h) cells (16, 244, 973, 3891); heapProgress ∈ [L, L+h); dataProgress ≈ L·c/h < L (about 0.96·L), so line 402, not 401, decided |
| U1 none | — | one loop returns all 10,000 cells; dataProgress = 10,000·c ≈ 10.36 MB |
| U2 server binds | 65536 | every call's data ≤ 65536 + c; most full calls between about 0.96·L − 64 KiB and L + c (heap or block limb fires first); rpcCalls ≈ ceil(10.36 MB / ~0.96·L) + 1, so about 160–330 |
| U2 server binds | 1048576 | per-call data ≤ L + c, most between about 0.9·L and L; rpcCalls ≈ 11–13 |
| U2 client binds | server 1 MiB, client 64 KiB | the same as the 64 KiB row; the client value binds |
| U2 off | server 0 | one call carries all ≈ 10.36 MB; rpcCalls ≤ 2 |

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| U1 dataProgress within [L, L+c) and n = ceil(L/c) for every L | Line 401 works as traced: the cap binds with at most one cell of overshoot. |
| U1 dataProgress ≥ L + c, or the scan runs to the end with L < total | Claim wrong: line 401 does not stop the scan. |
| U1-shadow dataProgress < L with heapProgress ≥ L | Confirms that line 402 shadows 401 on the RPC path (A3.6). |
| U1-shadow stops exactly at data ≥ L | Heap per cell ≤ data per cell; A3.6 is wrong (recheck the cell class). |
| U2 per-call max data ≤ L_eff + c and rpcCalls scaling ~1/L_eff | The key (or the min with the client value) caps per-RPC result size. |
| U2 per-call data > L_eff + c | Claim wrong: an RPC-path bypass exists. |
| U2-off returns all data in one call | Confirms that 0 disables the cap (the control moves). |
| U2-off still splits into ~L-sized calls | Some other limit binds; A3.7 is wrong. |

**B2h. Controls.**
- U1-none shows that the same scanner and data run past every L when no limit is set, so stopping is caused by the limit.
- U2-off is the same control on the RPC path.
- U2-client shows the `min()` with the client value.
- One column per row removes row-boundary effects; flushing before the scan fixes the cell class. The time limit cannot fire: U1 sets none, and in U2 it is half the 60 s scanner lease, far longer than the run.
- Fresh scanners per L avoid carried progress.

### B3. Cluster tier

**B3a. Environment and build.**
- **Host:** one Linux host with ≥ 16 GB RAM, local disk with ≥ 20 GB free at `/mydata` (verify with `df -h /mydata`), JDK 8.
- **Build** from the copy: `cd $WORK/src && mvn clean install -DskipTests -Dhadoop.profile=3.0 && mvn package assembly:single -DskipTests -Dhadoop.profile=3.0`. Then `tar xzf hbase-assembly/target/hbase-2.6.7-bin.tar.gz -C $WORK` gives `HB=$WORK/hbase-2.6.7`.
- **Mode:** pseudo-distributed on the local filesystem, with separate JVMs for the HBase-managed ZooKeeper, the HMaster and one RegionServer.
- **`$HB/conf/hbase-site.xml`:**
  - `hbase.cluster.distributed=true`, `hbase.rootdir=file://$WORK/data/root`, `hbase.wal.dir=file://$WORK/data/wal`, `hbase.tmp.dir=$WORK/data/tmp`, `hbase.zookeeper.property.dataDir=$WORK/data/zk`, `hbase.unsafe.stream.capability.enforce=false`;
  - `hfile.block.cache.size=0.25` (1.5 GB, which holds the ≈1.1 GB table, so reads are steady after warm-up);
  - `hbase.server.allocator.pool.enabled=false`, so cellblocks are built on heap and the response memory shows up in heap;
  - `hbase.ipc.warn.response.size.scan=33554432` (32 MiB, the threshold for a WARN log line);
  - `hbase.server.scanner.max.result.size=<knob>`;
  - ports: defaults (16000/16010/16020/16030/2181), checked free first with `ss -ltn`.
- **`$HB/conf/hbase-env.sh`:**
  - `export HBASE_LOG_DIR=$WORK/logs`, `export HBASE_PID_DIR=$WORK/pids`, `export HBASE_MANAGES_ZK=true`;
  - `export HBASE_MASTER_OPTS="-Xmx1g"`;
  - `export HBASE_REGIONSERVER_OPTS="-Xms6g -Xmx6g -XX:+UseG1GC -XX:NativeMemoryTracking=summary -XX:+PrintGCDetails -XX:+PrintGCDateStamps -Xloggc:$WORK/logs/rs-gc.log"`.
- **Total daemon memory** ≈ 8 GB, plus a 4 GB client.
- **Client:** a small program `ScanLoad.java` in `$WORK/client/`, built with `javac -cp $($HB/bin/hbase classpath) ScanLoad.java` and run as `java -Xmx4g -cp .:$($HB/bin/hbase classpath) ScanLoad <threads> <stopRow|-> <tag>`.
  - It uses `AsyncConnection` with client conf `hbase.client.scanner.max.result.size=4294967296` (so the server key binds).
  - Each thread runs `table.scan(new Scan()[.withStopRow(..)], AdvancedScanResultConsumer)`. `onNext(Result[] rs, ScanController c)` is called once per RPC response; for each call it sums `cell.getSerializedSize()+4` over all cells and appends `thread, callNo, cells, bytes, wallclock` to `$WORK/results/<tag>-client.csv`.
  - Each thread waits for `onComplete`.

**B3b. Knobs.** `hbase.server.scanner.max.result.size` ∈ {1048576 (1 MiB), 16777216 (16 MiB), 67108864 (64 MiB), 268435456 (256 MiB)}, plus control 0 (disabled).
- The ×16 spacing (×4 at the top) makes heap differences larger than noise at the top end.
- Set each value in `hbase-site.xml`, then apply it online with `echo "update_all_config" | $HB/bin/hbase shell -n` (the reload path, A1).
- Restart the RegionServer instead (`hbase-daemon.sh restart regionserver`) if `update_all_config` fails, and recheck the effective value in `http://localhost:16030/conf` (search for the key).

**B3c. Workload.**
- **Load:** `$HB/bin/hbase pe --nomapred --rows=1000000 --valueSize=1000 --presplit=0 sequentialWrite 1` creates `TestTable` with family `info` and one region. Then `flush 'TestTable'` and `major_compact 'TestTable'` in `hbase shell`; wait until `du -sh $WORK/data/root` is stable (≈ 1.1 GB).
- **Data:** about 1.05 KB of line-401 data per row × 1e6 rows ≈ 1.05 GB, more than 4 × 256 MiB, so every L is reached many times.
- **Warm-up:** one single-thread full scan (fills the block cache).
- **Per knob value:**
  - **Main runs:** T = 4 threads, each doing a full-table scan (4 × 1.05 GB). A run takes about 10–60 s per value.
  - **Control (key = 0):** T = 1 with `stopRow` = the PE key of row 300000 (`String.format("%026d", 300000)`). PE key format is the zero-padded 26-character string from `PerformanceEvaluation.format`; confirm with `scan 'TestTable', {LIMIT=>1}`. That is about 315 MB in one RPC, sized to stay within the 6 GB heap.
  - **Same bounded scan at 64 MiB:** for comparison with the control.

**B3d. Observables and instruments.**
1. **Client per-RPC bytes:** the CSV from `onNext`. This is the actual size of each response's cells, the same quantity as the line-401 operand.
2. **RS JMX, sampled every 1 s** with `curl -s 'http://localhost:16030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=IPC'` and `...sub=Server`:
   - `responseSize_max`: the bytes of each RPC response, protobuf plus cell heap size (`RpcServer.java:464-475`);
   - `scanSize_max`, `scanSize_num_ops`.

   The histograms reset on every snapshot (`HistogramImpl.java:80-82`), so keep the maximum over all samples.
3. **RS heap:** `jstat -gc <rspid> 250` throughout the run; used heap = S0U+S1U+EU+OU. Peak minus the baseline taken in the 10 s before the run. Also the G1 log (`rs-gc.log`): the "Heap before GC" maxima and `humongous` allocations, since buffers ≥ half a G1 region (1 MiB at a 6 GB heap) are humongous.
4. **RS log:** count of `(responseTooLarge)` WARN lines (`RpcServer.java:594`) in `$WORK/logs/hbase-*-regionserver-*.log`.
5. **Direct memory:** `jcmd <rspid> VM.native_memory summary` before and after. It should not move, because the pool is off.

Not directly observable: heap attributable to one response (only per-RPC bytes and peaks of the whole heap are visible).

**B3e. Procedure.**
1. `mkdir -p $WORK/{data,logs,pids,results,client}`. Build and unpack (B3a), write the configuration, then `$HB/bin/start-hbase.sh`. `jps` should show `HQuorumPeer`, `HMaster` and `HRegionServer`. Get `RSPID=$(cat $WORK/pids/hbase-*-regionserver.pid)`.
2. Load, flush and compact (B3c), then run the warm-up scan.
3. For each L in {1 MiB, 16 MiB, 64 MiB, 256 MiB}:
   1. set the key and run `update_all_config`, then verify it in `/conf`;
   2. start the samplers: `jstat -gc $RSPID 250 > $WORK/results/L-jstat.txt &` and a `while sleep 1` curl loop to `$WORK/results/L-jmx.jsonl`;
   3. take a 10 s baseline;
   4. run `ScanLoad 4 - L`;
   5. stop the samplers and record the `(responseTooLarge)` line count since the run started (`grep -c` on the log, minus the count before).
4. Control: set L = 64 MiB and run `ScanLoad 1 <row300000> b64`. Then set the key to 0, run `update_all_config` and run `ScanLoad 1 <row300000> b0` with the same samplers.
5. Restore the key to 104857600. `$HB/bin/stop-hbase.sh`, then `$HB/bin/hbase-daemon.sh stop zookeeper` if it is still up. `jps` must show none of `HMaster`, `HRegionServer`, `HQuorumPeer` or `ScanLoad`.
6. Summarize per L:
   - max, median and count of per-RPC client bytes;
   - max `responseSize_max` and `scanSize_max`;
   - heap peak over baseline;
   - WARN count.

**B3f. Predictions** (T = 4, full scans of ≈ 1.05 GB per thread):

| L | per-RPC client bytes (max; typical full call) | RPCs per thread | `responseSize_max` | heap peak over baseline | `(responseTooLarge)` WARNs |
|---|---|---|---|---|---|
| 1 MiB | ≤ 1 MiB + 1.1 KB; about 0.9–1.0 MiB | ≈ 1050–1150 | ≈ 1.0–1.1 MiB | indistinguishable from noise (< 100 MB) | 0 |
| 16 MiB | ≤ 16 MiB + 1.1 KB; about 15.3–16 MiB | ≈ 66–70 | ≈ 16–17 MiB | modest (≤ 4·16·3 ≈ 200 MB) | 0 |
| 64 MiB | ≤ 64 MiB + 1.1 KB; about 61–64 MiB | ≈ 17 | ≈ 64–67 MiB | ≥ 250 MB more than the 1 MiB run | > 0 (64 MiB > 32 MiB warn level) |
| 256 MiB | ≤ 256 MiB + 1.1 KB; about 245–256 MiB | ≈ 5 | ≈ 256–268 MiB | ≥ 1 GB more than the 1 MiB run (four responses of ~256 MiB plus their cellblocks) | > 0 |
| control 64 MiB, 300k rows, T=1 | ≤ 64 MiB + 1.1 KB | ≈ 5–6 | ≈ 64–67 MiB | — | > 0 |
| control 0 (disabled), 300k rows, T=1 | one call of ≈ 315 MB (all rows) | 1 (+1 empty) | ≈ 330 MB | ≥ 315 MB spike | ≥ 1 |

General relations:
- The per-RPC max never exceeds L + one cell.
- The median per-RPC size of full calls rises with L by about ×16 between steps (×4 at the top).
- The heap-peak excess is monotone in L, scaling about with T·L once T·L ≫ noise.

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| Per-RPC client bytes ≤ L + one cell at every L, typical ≈ 0.9–1.0·L, and RPC count ∝ 1/L | The key caps per-RPC result size (claim holds). |
| Any per-RPC size > L + one cell (rows here are one cell) | Claim wrong: overshoot or bypass beyond A3.5. |
| Per-RPC size flat (e.g. always about 2 MiB) regardless of L | The key not applied (check `/conf` and the client key); not confirmed, rerun. If confirmed applied, the claim is wrong. |
| Heap peak excess grows with L (256 MiB ≫ 1 MiB) and `responseSize_max` tracks L | The key governs the actual memory used by in-flight scan responses. |
| `responseSize_max` tracks L but the heap peak does not move between 1 MiB and 256 MiB | Per-RPC size capped, but heap effect not shown (GC masking). Rerun with T=8 or a 4 GB heap; the per-RPC part of the claim still holds. |
| Control 0 returns ≈ 315 MB in one RPC while the same scan at 64 MiB takes ≥ 5 RPCs of ≤ 64 MiB | The control moves: removing the cap removes the per-RPC bound, so the bound is the key's doing. |
| Control 0 still splits into ~2 MiB or ~L chunks | Another limit binds (client key or time); recheck B3a. |

**B3h. Controls.**
- The 0-valued run is the positive control: the same client and data, with only the key changed.
- The 64 MiB and 0 runs scan the same bounded range.
- The client key is set to 4 GiB so it cannot bind. Quotas are off (`hbase.quota.enabled` default false), so the quota term is unbounded.
- Block cache warm-up removes disk-read timing effects.
- The time limit is half of the 60 s lease (`RSRpcServices.java:3312-3333`). A time-limited response would show as a smaller, heartbeat-sized call: check that full-scan runs have no early short calls except the last one.
- With the allocator pool off, response bytes go to heap. Confirm with NMT that the `Internal`/direct category does not change.

**B4. Risks and cleanup.**
- **Disk:** about 1.2 GB of data, the build (about 5 GB in `~/.m2` and `$WORK/src`), plus logs. All under `$WORK` on local disk; nothing on shared storage, nothing added to `~/hbase-2.6.7`.
- **Memory:** RS 6 GB + Master 1 GB + ZK ~0.2 GB + client 4 GB ≈ 11 GB, on a host with ≥ 16 GB. If the control-0 run hits `OutOfMemoryError` in the RS, the cap's absence is shown. Record it, then stop everything.
- **Ports:** 2181 and 16000–16030 must be free beforehand (`ss -ltn`). If they are taken, change `hbase.zookeeper.property.clientPort` and `hbase.{master,regionserver}.{port,info.port}`.
- **Leftovers:**
  - Cluster tier: `$HB/bin/stop-hbase.sh`; `$HB/bin/hbase-daemon.sh stop zookeeper`; kill the `jstat` and curl samplers (`kill %1 %2` or `pkill -f "jstat -gc $RSPID"`); `jps` must list none of `HMaster`, `HRegionServer`, `HQuorumPeer`, `ScanLoad`.
  - Unit tier: surefire forks exit at the end; check `jps` for leftover `surefirebooter` JVMs.
- **Cleanup:** after copying the results, `rm -rf $WORK/data $WORK/hbase-2.6.7`.

## C. Sources read

- `~/writeup-hbase/playbook-autonomous.md`
- `~/writeup-hbase/_TEMPLATE-autonomous.md`
- `hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/ScannerContext.java`
- `hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RSRpcServices.java` (357, 800-840, 1296-1351, 3312-3339, 3370-3600, 3640-3760, 4236-4262)
- `hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RegionScannerImpl.java` (112, 300-370, 452-640)
- `hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/StoreScanner.java` (590-800)
- `hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegionServer.java` (2464, 2823)
- `hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MetricsRegionServer.java` (204-210)
- `hbase-server/src/main/java/org/apache/hadoop/hbase/quotas/OperationQuota.java` (105-117)
- `hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/RpcServer.java` (180-198, 464-494, 593-609)
- `hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/ServerCall.java` (300-320)
- `hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/HFileReaderImpl.java` (808-831, grep)
- `hbase-server/src/main/java/org/apache/hadoop/hbase/coprocessor/RegionObserver.java` (1311-1314)
- `hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/compactions/Compactor.java` (440, grep)
- `hbase-common/src/main/java/org/apache/hadoop/hbase/HConstants.java` (449-454, 765-800)
- `hbase-common/src/main/resources/hbase-default.xml` (565-579, 1577-1594)
- `hbase-common/src/main/java/org/apache/hadoop/hbase/io/ByteBuffAllocator.java` (69-121, 163-205, 370-395)
- `hbase-common/src/main/java/org/apache/hadoop/hbase/PrivateCellUtil.java` (2749-2751)
- `hbase-common/src/main/java/org/apache/hadoop/hbase/KeyValue.java` (78-81, 2235-2246)
- `hbase-common/src/main/java/org/apache/hadoop/hbase/SizeCachedKeyValue.java` (35, 70-72)
- `hbase-common/src/main/java/org/apache/hadoop/hbase/ByteBufferKeyValue.java` (40-41, 263-268)
- `hbase-common/src/main/java/org/apache/hadoop/hbase/Cell.java` (152)
- `hbase-client/src/main/java/org/apache/hadoop/hbase/client/ConnectionConfiguration.java` (136-137)
- `hbase-client/src/main/java/org/apache/hadoop/hbase/client/HTable.java` (310-318)
- `hbase-client/src/main/java/org/apache/hadoop/hbase/client/RawAsyncTableImpl.java` (640-647)
- `hbase-client/src/main/java/org/apache/hadoop/hbase/client/Result.java` (805-814)
- `hbase-client/src/main/java/org/apache/hadoop/hbase/client/AdvancedScanResultConsumer.java` (100)
- `hbase-client/src/main/java/org/apache/hadoop/hbase/client/metrics/ScanMetrics.java` (45-75)
- `hbase-client/src/main/java/org/apache/hadoop/hbase/shaded/protobuf/RequestConverter.java` (389-426)
- `hbase-hadoop-compat/src/main/java/org/apache/hadoop/hbase/regionserver/MetricsRegionServerSource.java` (33-48, 459)
- `hbase-hadoop-compat/src/main/java/org/apache/hadoop/hbase/ipc/MetricsHBaseServerSource.java` (41)
- `hbase-hadoop-compat/src/main/java/org/apache/hadoop/hbase/ipc/MetricsHBaseServerSourceFactory.java` (27-54)
- `hbase-hadoop-compat/src/main/java/org/apache/hadoop/metrics2/MetricHistogram.java` (30-32)
- `hbase-hadoop2-compat/src/main/java/org/apache/hadoop/hbase/regionserver/MetricsRegionServerSourceImpl.java` (48, 130, 242)
- `hbase-hadoop2-compat/src/main/java/org/apache/hadoop/metrics2/lib/MutableHistogram.java` (64-83)
- `hbase-metrics/src/main/java/org/apache/hadoop/hbase/metrics/impl/HistogramImpl.java` (80-82)
- `hbase-mapreduce/src/test/java/org/apache/hadoop/hbase/PerformanceEvaluation.java` (options, grep)
- `hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/TestScannerBlockSizeLimits.java` (1-140)
- `hbase-server/src/test/java/org/apache/hadoop/hbase/TestPartialResultsFromClientSide.java` (imports)
- `hbase-server/src/test/java/org/apache/hadoop/hbase/HBaseTestingUtility.java` (2084-2121, grep)
- `bin/hbase` (pe/ltt commands)
- https://issues.apache.org/jira/browse/HBASE-13362

## D. Stage-4 feedback

none yet

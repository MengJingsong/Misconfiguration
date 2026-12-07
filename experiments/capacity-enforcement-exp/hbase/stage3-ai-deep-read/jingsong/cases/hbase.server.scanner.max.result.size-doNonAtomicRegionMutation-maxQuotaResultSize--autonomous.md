# hbase.server.scanner.max.result.size — verification solution  <!-- file: cases/hbase.server.scanner.max.result.size-doNonAtomicRegionMutation-maxQuotaResultSize--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | [`RSRpcServices.java:823`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RSRpcServices.java#L823-L827) (the `if` spans L823-L827), in `RSRpcServices#doNonAtomicRegionMutation`, which is also the main enforcement point for multi responses |
| Pinned source | `rel/2.6.7` |
| Session / date | autonomous agent, 2026-12-07 |
| Estimate | `positive`: per `multi` RPC, the RegionServer stops adding action results once the accumulated response cell bytes (or block bytes scanned) exceed `min(hbase.server.scanner.max.result.size, quota limit)`, and refuses the rest with a retry-immediately exception. So the response a RegionServer builds and holds for one multi call is capped at about the limit plus one action's result. The cap is per call (not per server), and one action can overshoot it. |
| Ground | — |

## A. Constraint trace

**A1. The constraint.**
- Name: `hbase.server.scanner.max.result.size`. Kind: configuration key.
- Declared as `HConstants.HBASE_SERVER_SCANNER_MAX_RESULT_SIZE_KEY` at
  [`HConstants.java:781`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-common/src/main/java/org/apache/hadoop/hbase/HConstants.java#L781-L782).
  The default constant `DEFAULT_HBASE_SERVER_SCANNER_MAX_RESULT_SIZE = 100 * 1024 * 1024` is at
  `HConstants.java:796`. In `hbase-common/src/main/resources/hbase-default.xml:1587-1594` the value is
  `104857600` ("Maximum number of bytes returned when calling a scanner's next method ... protect the
  server from OOM situations"). The constant and the XML give the same value, 100 MiB.
- Unit: bytes (a `long`).
- Read by the RegionServer: `RSRpcServices.setReloadableGuardrails` (`RSRpcServices.java:4236-4243`)
  stores it in the `volatile long maxScannerResultSize` field (`RSRpcServices.java:357`). That method
  runs in the constructor (`RSRpcServices.java:1300`) and again from `onConfigurationChange`
  (`RSRpcServices.java:1346-1350`). `HRegionServer` registers `rpcServices` with its
  `ConfigurationManager` (`HRegionServer.java:2464`). `RpcServer` implements `ConfigurationObserver`
  (`RpcServer.java:88`), so the guard at L1347 passes.
- How to set it: in `hbase-site.xml` on the RegionServer. The change applies **online** through
  `update_config '<server>'` or `update_all_config` in `hbase shell`, which re-read `hbase-site.xml`
  from disk. A RegionServer restart also applies it. A client-side value has no effect on this check.
- Second source (derived limit): the operand at the check is
  `maxQuotaResultSize = Math.min(maxScannerResultSize, quota.getMaxResultSize())`
  (`RSRpcServices.java:812`). `OperationQuota.getMaxResultSize()` returns
  `max(readAvailable, readConsumed)` (`OperationQuota.java:114-116`). With RPC quotas off
  (`hbase.quota.enabled`, default `false`, `QuotaUtil.java:70-71`), the quota is
  `NoopOperationQuota` with `getReadAvailable() = Long.MAX_VALUE` (`NoopOperationQuota.java:78-80`).
  So by default the operand equals `hbase.server.scanner.max.result.size`. A user would tune that key.
  A read-size quota can only lower the operand.
- Process: the RegionServer, within `multi()` handler threads.

**A2. What it caps.**
- The resource is RegionServer memory held for one `multi` (batch Get, Append or Increment) RPC
  response. That covers the `Result` cells kept in `cellsToReturn`, plus the protobuf
  `ResultOrException`s, until `ServerCall.setResponse` encodes them into a cellblock buffer. That
  buffer lives on the heap (`CellBlockBuilder.buildCellBlock`, `ByteBufferOutputStream`,
  `CellBlockBuilder.java:94-95,112-116`), or in pooled `ByteBuffAllocator` buffers with heap fallback
  (`ServerCall.java:307-321`). The response is then queued for the socket write.
- Quantities compared against the limit (L824-L826):
  1. `context.getResponseCellSize()`: the sum of `PrivateCellUtil.estimatedSerializedSizeOf(cell)`
     (= `cell.getSerializedSize() + 4`, `PrivateCellUtil.java:2749-2751`) over every cell already added
     to this call's response, added by `addSize` (`RSRpcServices.java:1425-1431`, called at L939).
  2. `blockBytesScannedBefore + context.getResponseExceptionSize()`: HFile data-block bytes
     (uncompressed, without header) touched by this call's user scans. These are recorded once per
     block, `HFileReaderImpl.java:445-450`, via `StoreScanner.java:602-606,648`. Memstore reads add 0
     (`SegmentScanner.java:295-297`). The serialized size of exceptions already added counts too.
- Both quantities are per call. `RpcCallContext` accumulates them across all `RegionAction`s of the
  same `MultiRequest`, because the same `context` is passed for each region (`RSRpcServices.java:2847,2934-2936`).

**A3. Mechanism.**
1. `multi()` (`RSRpcServices.java:2759`) takes the current call as `context` (L2847). For each
   non-atomic, unconditioned `RegionAction` it calls `doNonAtomicRegionMutation` (L2934-2936).
   Atomic actions and actions with a condition take other paths (L2869-2927) that do not pass this check.
2. `doNonAtomicRegionMutation` computes `maxQuotaResultSize` once per region action (L812). Then,
   **before** each action, it evaluates the check
   [`RSRpcServices.java:823-827`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RSRpcServices.java#L823-L827):
   `context != null && context.isRetryImmediatelySupported() && (context.getResponseCellSize() > maxQuotaResultSize || blockBytesScannedBefore + context.getResponseExceptionSize() > maxQuotaResultSize)`.
3. **True (limit exceeded):**
   - The first time, it builds one `MultiActionResultTooLarge` (no stack unwinding) and counts it once
     in `exceptions.multiResponseTooLarge` (L830-841, `MetricsHBaseServer.java:137-138`).
   - It adds that exception as this action's result and adds its serialized size to
     `responseExceptionSize` (L846-851).
   - It skips the action's request cells (`skipCellsForMutation`, L853, L2971) and `continue`s.
   - The action is **not executed**: no Get is run and no result is held.
   - All remaining actions in this and later region actions of the same call get the same exception.
4. **False:** the action runs. For a Get, `get(...)` (L2658-2716) runs a region scanner with no size
   limit over the whole row (`scanner.next(results)`, L2682) and returns the full row. Append and
   Increment return their result row. Then `cellsToReturn.add(r)` (L935) and `addSize(context, r)`
   (L939) grow the operand.
5. After the loop, `multi()` hands all retained results to the controller
   (`controller.setCellScanner(...)`, L2949-2950). `ServerCall.setResponse` encodes them into the
   cellblock (`ServerCall.java:307-321`). `RpcServer.call` records
   `responseSize = pb size + responseCellSize` and `blockBytesScanned` (`RpcServer.java:463-475`).
6. Client side: `MultiActionResultTooLarge extends RetryImmediatelyException`
   (`MultiActionResultTooLarge.java:28`).
   - The classic client resubmits the refused actions at once without incrementing the attempt
     counter (`AsyncRequestFutureImpl.java:852-855`).
   - The async client does the same (`AsyncBatchRpcRetryingCaller.java:354-357,513-517`).
   - The whole batch is therefore fetched as a chain of multi RPCs, each capped. Retries are not
     exhausted.
7. `isRetryImmediatelySupported()` is true only for clients that report version ≥ 1.2
   (`ServerRpcConnection.java:476-478`). Any 2.6.7 client qualifies.

Bypasses and overshoot:
- **Overshoot by one action.** The check runs before an action, never after it. The last admitted
  action's result can be of any size, for example one Get on a wide row. The worst-case cell bytes
  per call are therefore `L + size(one action's result) - 1`, plus with `L` just reached.
  `hbase-default.xml` says so for scans: "when a single row is larger than this limit the row is
  still returned completely."
- **Single-row `get` RPC** (`RSRpcServices.get`, L2573-2606) has no such check. Its response is the
  whole row.
- **Atomic or conditioned region actions** in `multi()` (L2788-2927) are not checked.
- **Coprocessor service calls** inside multi (L885-893) leave `r == null`, so their result bytes are
  never added to the operand.
- **`context == null`** (no RPC call, for example direct in-JVM invocation) skips the check.
- **Per call only.** Concurrent multi calls on `hbase.regionserver.handler.count` handlers (default
  30) each hold up to ≈L. Responses already built but not yet written to slow clients are not bounded
  by this key.

**A4. Other consumers.**
- The same key also caps scanner `next` responses: `RSRpcServices.java:3701`, `3377-3378`, and the
  scan quota at `4255,4262`. These are separate checks, not the subject here.
- Other RegionServer memory consumers outside this cap:
  - block cache (`hfile.block.cache.size`)
  - memstores
  - RPC call queues and request buffers (`hbase.ipc.max.request.size`, call-queue size limits)
  - single-Get responses
  - the netty outbound path. A heap cellblock is usually copied into a direct buffer for the socket
    write, so off-heap memory also rises transiently by about the response size.
  - the `ByteBuffAllocator` pool (default max buffers
    `handlers × (2 MiB / bufsize) × 2`, `ByteBuffAllocator.java:182-185`)
  - the large/slow-log ring buffer.
- Cells already in the on-heap block cache are referenced, not copied, by the results, so the main
  extra heap per call is the encoded cellblock.

**A5. Evidence beyond the source.**
- `hbase-server/src/test/java/org/apache/hadoop/hbase/client/TestMultiRespectsLimits.java` sets the key
  to 90 bytes. It asserts that a 90-row multi-get still returns all rows while
  `exceptions.multiResponseTooLarge` increases (`testMultiLimits`). `testBlockMultiLimits` asserts the
  block-bytes clause.
- `hbase-default.xml:1587-1594` (key description).
- HBase reference guide (`https://hbase.apache.org/book.html`) not relied on. No JIRA read.

## B. Verification solution

**B1. Claim under test.** For non-atomic batch Gets on a RegionServer, the bytes of results that one
`multi` RPC accumulates and sends back stay at or below `L + one row`, where L is
`hbase.server.scanner.max.result.size`. This holds whatever the batch size. With L at or above the
batch's total size, the response (and the RegionServer memory it takes) grows with the batch. The
claim is wrong if a capped run gives a multi response well above `L + one row`, or if per-RPC
response size does not change with L.

### B2. Unit tier

**B2a. Environment and build.**
- JDK 8, Maven ≥ 3.5.
- Copy the tree to local disk:
  `rsync -a ~/hbase-2.6.7/ $W/hbase-2.6.7-o82/`, with `W` a local directory with ≥ 20 GB free.
  Never build in `~/hbase-2.6.7`.
- Build: `cd $W/hbase-2.6.7-o82 && mvn -pl hbase-server -am install -DskipTests -Dhadoop.profile=3.0`.
- Test file: `hbase-server/src/test/java/org/apache/hadoop/hbase/client/TestO82MultiResponseCap.java`.
  It is JUnit 5, in the style of `TestMultiRespectsLimits`.
- Run: `mvn -pl hbase-server test -Dtest=TestO82MultiResponseCap -Dhadoop.profile=3.0 -Dsurefire.firstPartForkCount=1 -DargLine="-Xmx3g"`.
- `MiniHBaseCluster` has 1 RegionServer. Data and logs go under `target/test-data` of the copy.

**B2b. Knobs.**
- L ∈ {262144 (256 KiB), 1048576 (1 MiB), 4194304 (4 MiB), 104857600 (default 100 MiB)}.
- These values give clearly different predicted chunk counts against a 25.6 MB batch. The largest
  value is the uncapped control, since the whole batch fits.
- Set in-JVM between runs without restart. Copy the RegionServer configuration, `setLong` the key on
  the copy, then call `rs.getRSRpcServices().onConfigurationChange(copy)`. This is the same path
  `update_config` uses (`RSRpcServices.java:1346-1350`).
- Before cluster start, also set:
  - `hbase.regionserver.slowlog.buffer.enabled=true`
  - `hbase.regionserver.slowlog.ringbuffer.size=2048`
  - `hbase.ipc.warn.response.size=1024`

  With these, every multi response over 1 KiB is recorded with its `responseSize` and
  `blockBytesScanned` (`RpcServer.java:479-493,604-610`).

**B2c. Workload.**
- Table `o82` with family `f` and one region (no split: 25.6 MB is far below the 10 GB split size).
- 400 rows `r0000`..`r0399`, each with one cell `f:q` of 65,536 bytes. Each cell's estimated size is
  s = 65,536 + 8 + key length 19 + 4 = **65,567 B**.
  - Total = 400·s ≈ 26.2 MB.
  - That is below the 128 MB flush size, so phase M (memstore) has block bytes = 0 and isolates the
    cell clause.
- Phase F: `UTIL.flush(table)` after loading. With 64 KiB HFile blocks, each cell sits in its own
  block of ≈65.5 KB, which exercises the block clause.
- One `table.get(List<Get>)` of all 400 rows per L value per phase, so all 400 Gets go to one RS in
  one initial multi.
- Arithmetic: the action at index k is refused once `k·s > L`, so each RPC returns
  `k = floor(L/s)+1` results:
  - 262144/65567 = 3.998 → k = 4
  - 1048576/65567 = 15.99 → k = 16
  - 4194304/65567 = 63.97 → k = 64
  - 104857600/65567 = 1599 → all 400 fit
- Overshoot sub-case W (phase M, L = 256 KiB): a row `wide` with 64 qualifiers × 65,536 B
  (≈4.20 MB). Run `get([wide, r0000, r0001])`.

**B2d. Observables and instruments.**
- Per multi RPC: `OnlineLogRecord.getResponseSize()`, `getBlockBytesScanned()` and `getMethodName()`.
  Read them with `admin.getLogEntries(Collections.singleton(sn), "LARGE_LOG",
  ServerType.REGION_SERVER, 2048, new HashMap<>())`. Clear first with `admin.clearSlowLogResponses`.
  - `responseSize = pb message size + responseCellSize` (`RpcServer.java:464-468`). It is the check's
    operand at the end of the call, plus a small protobuf overhead.
  - The ring buffer fills asynchronously, so wait 3 s before reading.
- Count of multi RPCs = number of `Multi` records.
- Server counter `exceptions.multiResponseTooLarge`, read with `MetricsAssertHelper.getCounter` on
  `rs.getRpcServer().getMetrics().getMetricsSource()`. Take the delta per run.
- Correctness: 400 non-empty results, value length 65,536, first byte `(byte) i`.
- The operand at each individual check (between actions) is not observed directly. Only its final
  value per call is.

**B2e. Procedure.**
1. Write the test. In `@BeforeAll`, set the three ring-buffer keys above plus
   `hbase.server.scanner.max.result.size=104857600`, then call `UTIL.startMiniCluster(1)`.
2. Create `o82` (family `f`). Load 400 Puts (`r%04d`, value `byte[65536]` filled with `(byte) i`)
   and the `wide` row (64 qualifiers `c00`..`c63`).
3. Phase M: for each L in the knob list:
   1. Apply L via `onConfigurationChange`.
   2. Clear the large log and record counter c0.
   3. Run `Result[] r = t.get(gets400)` and verify the results.
   4. Sleep 3 s, fetch the records and filter `getMethodName().equals("Multi")`.
   5. Print `phase, L, nRpc, min/max/sum responseSize, max blockBytesScanned, counter - c0`.
4. Sub-case W at L = 262144: run `get([wide, r0000, r0001])` and print the same.
5. `UTIL.flush(TableName.valueOf("o82"))`. Phase F: repeat step 3.
6. In `@AfterAll`, call `UTIL.shutdownMiniCluster()`.

**B2f. Predictions.**
In each case, sum responseSize ≈ 26.2 MB + overhead, and all rows are correct.

| Phase | L | Multi RPCs | max responseSize | max blockBytesScanned | Δ multiResponseTooLarge |
|---|---|---|---|---|---|
| M | 256 KiB | 100 | ≈ 4·65,567 = 262,268 B (+ pb, < 270 KB) | 0 | 99 |
| M | 1 MiB | 25 | ≈ 1,049,072 B (< 1.06 MB) | 0 | 24 |
| M | 4 MiB | 7 (6×64 + 16) | ≈ 4,196,288 B (< 4.21 MB) | 0 | 6 |
| M | 100 MiB | 1 | ≈ 26.2 MB | 0 | 0 |
| W | 256 KiB | 3 | ≈ 4.20 MB, the wide row alone | 0 | 1 or 2 |
| F | each L | between M's count and 2× it | ≤ L + one cell (block clause ≈ cell clause, may trip one action earlier) | ≈ responseSize (±1 block) | ≈ RPCs − 1 |

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| Per-RPC max responseSize ≤ L + 65,567 + small overhead for every L < batch, and RPC count ≈ ceil(400/k) | Claim holds: the check caps the per-call result bytes |
| 100 MiB run: one RPC of ≈26.2 MB | Positive control: the same workload makes a large response when the cap does not bind |
| W: one RPC ≈ 4.2 MB with L = 256 KiB | Confirms the one-action overshoot (expected, not a refutation) |
| A capped run with a multi record well above L + one row (for example ≥ 2L with 64 KB rows) | **Claim wrong** |
| RPC count and responseSize the same for all L | **Claim wrong**: the key does not reach the check (for example the reload failed); verify with a restart-based run |
| Fewer than 400 results, or wrong values | Chunking broke correctness: report separately |
| Phase F tripping much earlier than M | The block clause dominates: a reading about the operand, not a refutation |

**B2h. Controls.**
- The 100 MiB run uses the same data and code path with the cap not binding.
- Phase M removes the block clause.
- Counter deltas cross-check the log records.
- Repeat L = 1 MiB through a fresh `startMiniCluster` with the key set before start. Same numbers
  would rule out a reload artefact.
- Check that no quota is active (`hbase.quota.enabled` unset), so `maxQuotaResultSize = L`.

### B3. Cluster tier

**B3a. Environment and build.**
- One Linux host with ≥ 16 GB RAM and ≥ 20 GB free on local disk `$W` (check with `df -h $W` and
  `free -g`). JDK 8.
- Build in the copy:
  - `mvn clean install -DskipTests -Dhadoop.profile=3.0`
  - `mvn package assembly:single -DskipTests -Dhadoop.profile=3.0`
  - `tar xzf hbase-assembly/target/hbase-2.6.7-bin.tar.gz -C $W`, then `H=$W/hbase-2.6.7`.
- Pseudo-distributed on the local filesystem, with three daemons started by `hbase-daemon.sh`
  (no ssh): ZooKeeper, HMaster, one RegionServer.
- `$H/conf/hbase-site.xml`:
  - `hbase.cluster.distributed=true`
  - `hbase.rootdir=file://$W/data/root`
  - `hbase.wal.dir=file://$W/data/wal`
  - `hbase.tmp.dir=$W/data/tmp`
  - `hbase.zookeeper.property.dataDir=$W/data/zk`
  - `hbase.unsafe.stream.capability.enforce=false`
  - `hbase.wal.provider=filesystem`
  - `hfile.block.cache.size=0.3`
  - `hbase.server.allocator.pool.enabled=false`. This puts the cellblock in one heap buffer, so heap
    shows it. A second pass leaves it at the default `true`.
  - `hbase.regionserver.slowlog.buffer.enabled=true`
  - `hbase.regionserver.slowlog.ringbuffer.size=1024`
  - `hbase.ipc.warn.response.size=1048576`
  - `hbase.server.scanner.max.result.size=<L>`
- `$H/conf/hbase-env.sh`:
  - `export HBASE_MANAGES_ZK=true`
  - `export HBASE_LOG_DIR=$W/logs`
  - `export HBASE_PID_DIR=$W/pids`
  - `export HBASE_MASTER_OPTS="-Xms1g -Xmx1g"`
  - `export HBASE_REGIONSERVER_OPTS="-Xms3g -Xmx3g -Xmn256m -XX:+UseG1GC -XX:G1HeapRegionSize=32m -XX:NativeMemoryTracking=summary -verbose:gc -XX:+PrintGCDetails -XX:+PrintGCDateStamps -Xloggc:$W/logs/rs-gc.log"`
  - With 32 MiB regions, 1 MiB cells are not humongous, while cellblocks ≥ 16 MiB are and land in old
    space directly. `-Xmn256m` bounds eden noise.
- Client program `MultiGetProbe.java` in `$W/probe/`:
  - `load N`: puts rows `r%04d` with a 1,048,576 B value in `f:q`, one row per Put, then flushes and
    major-compacts via Admin.
  - `get N C R`: C threads, each running `table.get(List<Get>)` of rows 0..N-1, R times. It prints
    elapsed time and validates value lengths.
  - `wide`: writes row `wide` with 64 qualifiers × 1 MiB, then runs `get([wide, r0000])`.
  - Compile: `javac -cp "$($H/bin/hbase classpath)" MultiGetProbe.java`.
  - Run: `java -Xmx6g -cp "$($H/bin/hbase classpath):$W/probe" MultiGetProbe ...`.

**B3b. Knobs.**
- L ∈ {16777216 (16 MiB), 67108864 (64 MiB), 104857600 (default), 2147483648 (2 GiB, uncapped control: larger than the 600 MiB batch)}.
- Set in `hbase-site.xml`, then **restart the RegionServer** (`hbase-daemon.sh stop/start regionserver`)
  for each L, so `/proc` VmHWM and the GC log start fresh.
- One extra run checks the online path. Change the file from 2 GiB to 16 MiB, run
  `echo "update_config '<rs servername>'" | $H/bin/hbase shell -n`, and repeat the 600-row get
  without restart.
- Secondary knobs: batch size N ∈ {200, 600} and concurrency C ∈ {1, 4}.

**B3c. Workload.**
- Load 600 rows × 1 MiB (≈ 600 MiB on disk under `$W/data`; well under the 10 GiB split size, so
  one region). Keep `hbase.client.keyvalue.maxsize` at 10 MiB (> 1 MiB cell).
- After load, flush and major-compact. Warm up by running `get 600 1 1` once at L = 2 GiB, so the
  ≈630 MB of blocks sit in the 0.9 GiB block cache.
- Per-cell estimate: s = 1,048,576 + 8 + 19 + 4 = 1,048,607 B. Results per RPC k = floor(L/s)+1:
  - 16 MiB → 16
  - 64 MiB → 64
  - 100 MiB → 100
  - 2 GiB → all 600
- RPCs for N = 600: 38, 10, 6, 1.
- The block clause, with one ≈1 MiB block per Get, gives the same or one fewer per RPC.
- Each run: `get N C R` with R = 5. A run takes under a minute.
- Overshoot run W at L = 16 MiB: one 64 MiB row returned in a single RPC.

**B3d. Observables and instruments.**
- (1) Per-RPC response size, the actual bytes the RegionServer built for each call:
  - `echo "get_largelog_responses '*', {'LIMIT' => 1000}" | hbase shell -n`, giving `ResponseSize`
    and `BlockBytesScanned` per `Multi` record. Clear with `clear_slowlog_responses` before each run.
  - Cross-check with `(responseTooLarge)` WARN lines in `$W/logs/hbase-*-regionserver-*.log`.
- (2) Counters from `curl -s http://localhost:16030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=IPC`:
  `exceptions.multiResponseTooLarge`, plus the `responseSize_max` and `responseSize_99th_percentile`
  histograms.
- (3) RegionServer heap: `jstat -gc -t <rspid> 50 > jstat.txt` during each run. Report peak OU
  (old/humongous) minus the idle baseline (median of 10 s before the run), and peak (EU+OU) minus
  baseline. Also the GC log.
- (4) RegionServer total memory: `/proc/<rspid>/status` VmHWM after the run (fresh after restart)
  and VmRSS sampled every 100 ms. Run `jcmd <rspid> VM.native_memory summary` before and after, for
  netty direct and other off-heap.
- (5) The client's elapsed time and result validation.
- Cannot be observed directly: the instantaneous size of `cellsToReturn` inside the handler, and
  how much of the heap peak is the cellblock versus netty copies. Instrument (1) gives the cellblock
  size; (3)/(4) give the effect.

**B3e. Procedure.**
1. Build and unpack (B3a). Make the data directories with `mkdir -p $W/{data,logs,pids,probe}`.
   Check ports 2181, 16000, 16010, 16020 and 16030 are free (`ss -ltn`).
2. Write the configuration with L = 2147483648.
3. Start the daemons:
   `$H/bin/hbase-daemon.sh start zookeeper; $H/bin/hbase-daemon.sh start master; $H/bin/hbase-daemon.sh start regionserver`.
   Wait until `status` in the shell shows 1 server.
4. `create 'o82', {NAME => 'f'}`. Then run `MultiGetProbe load 600`, followed by the warm-up get.
5. For L in [2147483648, 104857600, 67108864, 16777216]:
   1. Edit `hbase-site.xml` and restart the RegionServer. Wait for the region to reopen, then run
      warm-up `get 600 1 1`.
   2. Clear the large log and record the JMX counters.
   3. Sample the idle baseline with `jstat` for 10 s.
   4. Start `jstat` at 50 ms and the VmRSS sampler.
   5. Run `MultiGetProbe get 600 1 5`, then `get 200 1 5`, then `get 600 4 5`.
   6. Stop the samplers. Collect large-log records, JMX counters, VmHWM and an NMT summary.
6. At L = 16 MiB: run `MultiGetProbe wide` and collect the large-log record.
7. Online check: set L = 2 GiB with a restart, then set L = 16 MiB in the file, `update_config`,
   and run `get 600 1 1`. Check the RPC count.
8. Optional second pass with `hbase.server.allocator.pool.enabled=true` (default) at L ∈ {16 MiB, 2 GiB}.
   Read `jcmd VM.native_memory summary` and VmRSS for off-heap growth.
9. Cleanup (B4).

**B3f. Predictions.**
Per-RPC sizes are from the large log. Heap is peak minus baseline.

| L | N, C | Multi RPCs (per get call) | max ResponseSize | Peak ΔOU (heap) | Peak VmRSS growth |
|---|---|---|---|---|---|
| 2 GiB | 600, 1 | 1 | ≈ 629 MB (600·s) | ≥ 629 MB (cellblock; up to ≈2-3× while the buffer doubles) | ≥ 629 MB above post-warm-up level (heap + netty direct copy) |
| 2 GiB | 200, 1 | 1 | ≈ 210 MB | ≥ 210 MB | grows with N |
| 2 GiB | 600, 4 | 4 concurrent | ≈ 629 MB each | ≥ ≈1.5 GB, or Full GC / OOM risk at 3 GiB heap | large |
| 100 MiB | 600, 1 | 6 | ≤ 104.86 MB + 1.05 MB (≈ 104.9 MB) | ≤ ≈ 3·105 MB, and ≪ the 2 GiB run | ≪ 2 GiB run |
| 64 MiB | 600, 1 | 10 | ≈ 67.1 MB | ≤ ≈ 3·67 MB | ≪ |
| 16 MiB | 600 or 200, 1 | 38 or 13 | ≈ 16.78 MB, **the same for N = 200 and 600** | ≤ ≈ 50 MB (near noise) | ≈ flat |
| 16 MiB | 600, 4 | 4×38 | ≈ 16.78 MB each | ≤ ≈ 4·50 MB | small |
| 16 MiB, W | 1 wide row | 2 | ≈ 67.1 MB (> L) | ≥ 67 MB | — |

Online check: the RPC count goes from 1 to 38 after `update_config`, without a restart.

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| Capped runs: max ResponseSize ≤ L + 1.05 MB, independent of N; heap and RSS peaks scale with L, not with the batch | Claim holds: the key caps the memory a RegionServer holds for one multi response |
| 2 GiB run: one ≈ 629 MB response, heap peak ≥ 629 MB, grows with N and C | Positive control: the workload can move memory when the cap does not bind |
| W: ≈ 67 MB response at L = 16 MiB | Expected one-action overshoot: the cap is "L + one action", not a hard L |
| A capped run with ResponseSize ≥ 2L (rows are 1 MiB) or responses that grow with N | **Claim wrong** |
| Per-RPC size the same at every L, or only one RPC for every L | **Claim wrong**, or the key did not reach the RegionServer (check `hbase-site.xml` and the startup log) |
| Response sizes capped but heap peak still ≈ batch size | Cap works on the operand but memory is held elsewhere, for example by the client side or the netty backlog. Report it as "operand capped, actual usage not" |
| Heap ΔOU noise ≥ predicted differences | Inconclusive for heap. Rely on VmRSS and ResponseSize, or raise N |

**B3h. Controls.**
- The 2 GiB run is the same workload with the cap effectively off.
- Varying N at a fixed L separates "capped" from "small workload".
- Warm-up removes disk-read and block-cache-fill effects from the heap peak.
- The RegionServer restart per L gives fresh VmHWM and GC logs.
- The quota is off (default), so the operand equals L.
- Only one RegionServer, so every Get goes to the measured process.
- The master runs in its own JVM and is not measured.
- Pool disabled versus enabled separates heap from pooled direct buffers.

**B4. Risks and cleanup.**
- Unit tier: data under the copy's `hbase-server/target/test-data`, about 1 GB. Remove it with
  `rm -rf $W/hbase-2.6.7-o82/hbase-server/target/test-data` afterwards. Surefire stops the mini
  cluster; check with `jps` that no `surefirebooter` JVM is left.
- Cluster tier: ≈ 1.3 GB under `$W/data` (600 MiB of HFiles plus WAL) and logs under `$W/logs`.
  Never on shared storage.
- The C = 4 uncapped run can trigger a Full GC or an `OutOfMemoryError` in the RegionServer, which
  then aborts. That is acceptable on this host. Record it as a reading and restart the RegionServer.
- Ports 2181 and 16000-16030 are local only.
- Stop everything:
  `$H/bin/hbase-daemon.sh stop regionserver; $H/bin/hbase-daemon.sh stop master; $H/bin/hbase-daemon.sh stop zookeeper`.
  Also stop any `jstat` or sampler loop. `jps` should show no `HRegionServer`, `HMaster`,
  `HQuorumPeer` or `MultiGetProbe` left.
- Then `rm -rf $W/data $W/pids` if the data is no longer needed.

## C. Sources read

- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RSRpcServices.java
- hbase-common/src/main/java/org/apache/hadoop/hbase/HConstants.java
- hbase-common/src/main/resources/hbase-default.xml
- hbase-server/src/main/java/org/apache/hadoop/hbase/quotas/OperationQuota.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/quotas/NoopOperationQuota.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/quotas/DefaultOperationQuota.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/quotas/QuotaUtil.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/RpcServer.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/ServerCall.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/ServerRpcConnection.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/RpcCallContext.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/MetricsHBaseServer.java
- hbase-hadoop-compat/src/main/java/org/apache/hadoop/hbase/ipc/MetricsHBaseServerSource.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegionServer.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/StoreScanner.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/SegmentScanner.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/HFileReaderImpl.java
- hbase-common/src/main/java/org/apache/hadoop/hbase/PrivateCellUtil.java
- hbase-common/src/main/java/org/apache/hadoop/hbase/io/ByteBuffAllocator.java
- hbase-client/src/main/java/org/apache/hadoop/hbase/ipc/CellBlockBuilder.java
- hbase-client/src/main/java/org/apache/hadoop/hbase/MultiActionResultTooLarge.java
- hbase-client/src/main/java/org/apache/hadoop/hbase/RetryImmediatelyException.java
- hbase-client/src/main/java/org/apache/hadoop/hbase/client/AsyncRequestFutureImpl.java
- hbase-client/src/main/java/org/apache/hadoop/hbase/client/AsyncBatchRpcRetryingCaller.java
- hbase-client/src/main/java/org/apache/hadoop/hbase/client/AsyncProcess.java
- hbase-client/src/main/java/org/apache/hadoop/hbase/client/SimpleRequestController.java
- hbase-client/src/main/java/org/apache/hadoop/hbase/client/HTable.java
- hbase-client/src/main/java/org/apache/hadoop/hbase/client/OnlineLogRecord.java
- hbase-client/src/main/java/org/apache/hadoop/hbase/client/Admin.java
- hbase-server/src/test/java/org/apache/hadoop/hbase/client/TestMultiRespectsLimits.java
- hbase-shell/src/main/ruby/shell/commands/ (listing: get_largelog_responses, update_config)
- conf/hbase-site.xml

## D. Stage-4 feedback

none yet

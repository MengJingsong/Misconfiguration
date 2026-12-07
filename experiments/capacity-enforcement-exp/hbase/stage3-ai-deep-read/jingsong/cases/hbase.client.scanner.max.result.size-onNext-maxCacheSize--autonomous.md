# hbase.client.scanner.max.result.size — verification solution  <!-- file: cases/hbase.client.scanner.max.result.size-onNext-maxCacheSize--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | given: [`AsyncTableResultScanner.java:68`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-client/src/main/java/org/apache/hadoop/hbase/client/AsyncTableResultScanner.java#L68) (constructor assignment `this.maxCacheSize = maxCacheSize;`, not an if statement). Main enforcement point used for naming: the check in `onNext`, [`AsyncTableResultScanner.java:106`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-client/src/main/java/org/apache/hadoop/hbase/client/AsyncTableResultScanner.java#L106) `if (cacheSize >= maxCacheSize)`; limit-side operand `maxCacheSize` |
| Pinned source | `rel/2.6.7` |
| Session / date | autonomous stage-3 agent, 2026-12-07 |
| Estimate | `positive` — the per-scanner client-side prefetch cache of an `AsyncTable` scanner is suspended (no further scan RPC is sent) once its estimated heap size reaches `2 × hbase.client.scanner.max.result.size`, and every batch that can land before the suspension is itself bounded by the same key on the RegionServer, so the cache stays below about `3 × max.result.size` (rows not larger than the limit). |
| Ground | — |

## A. Constraint trace

**A1. The constraint.**

- Name: `hbase.client.scanner.max.result.size` (no placeholder). Kind: configuration key.
- First declared:
  [`HConstants.java:774-775`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-common/src/main/java/org/apache/hadoop/hbase/HConstants.java#L774-L775)
  (`HBASE_CLIENT_SCANNER_MAX_RESULT_SIZE_KEY`); Java default
  `DEFAULT_HBASE_CLIENT_SCANNER_MAX_RESULT_SIZE = 2 * 1024 * 1024` at `HConstants.java:788`;
  `hbase-default.xml` entry at `hbase-common/src/main/resources/hbase-default.xml:1578-1585`, value
  `2097152`. The two agree (2 MiB), so it does not matter which one wins. (When the default xml is on the
  classpath, which it always is because it ships in `hbase-common.jar`, the xml value is the one actually
  read by `conf.getLong`; the Java constant applies only if the key is absent.)
- Unit: bytes (compared against the heap-size estimate of cells, see A2).
- Read: `ConnectionConfiguration.java:136-137` (`conf.getLong(HBASE_CLIENT_SCANNER_MAX_RESULT_SIZE_KEY, DEFAULT_…)`),
  copied into `AsyncConnectionConfiguration.java:111`, then into `RawAsyncTableImpl.defaultScannerMaxResultSize`
  at `RawAsyncTableImpl.java:149`. The per-scan value `Scan#setMaxResultSize(long)` overrides it
  (`RawAsyncTableImpl.java:663-665`).
- Derived limit: `maxCacheSize = 2 × maxResultSize` (`resultSize2CacheSize`, `RawAsyncTableImpl.java:657-660`;
  not doubled if it would overflow). The other source of the same value is the per-scan
  `Scan.setMaxResultSize`; the server-side key `hbase.server.scanner.max.result.size`
  (`HConstants.java:781-782`, default 100 MiB at `:796`) only bounds the per-RPC batch (A3 step 5), not the cache.
- How set: client-side `hbase-site.xml` on the application classpath, `Configuration.setLong` /
  `-D` in the client program before the `AsyncConnection` is created, or per scan with
  `Scan#setMaxResultSize`. It is read once when the `AsyncConnection` is built, so a change needs a new
  connection (client restart); no HBase daemon restart is involved, and `update_config` does not apply
  (it is not a server key).
- Process that reads it: the client library inside the application JVM (the asynchronous client,
  `AsyncConnection` / `AsyncTable`; the synchronous `Table` uses the same key in
  `ClientScanner`/`ClientAsyncPrefetchScanner`, a different code path not traced here).

**A2. What it caps.** Client-process heap: the queue of `Result` objects that an
`AsyncTableResultScanner` prefetches in the background ahead of the application's `next()` calls
(`AsyncTableResultScanner.java:51`, `queue`). The quantity compared is `cacheSize`, the sum over queued
results of `calcEstimatedSize(result)` = Σ `cell.heapSize()` (`ConnectionUtils.java:253-260`). On the
client every decoded cell is a `KeyValue` with its own byte[] (`CellBlockBuilder.java:245-249` decodes
through a `ByteArrayInputStream` on purpose so cells do not share the response buffer;
`KeyValueCodec.java:72-74`), and `KeyValue.heapSize()` with `offset == 0` counts the object plus its whole
backing array (`KeyValue.java:2235-2242`). So `cacheSize` is a close estimate of the heap the queue
really retains.

**A3. Mechanism.**

1. `AsyncTable.getScanner(scan)` → `AsyncTableImpl.java:238-239` → `RawAsyncTableImpl.getScanner`
   (`RawAsyncTableImpl.java:663-670`): `maxCacheSize = resultSize2CacheSize(scan.getMaxResultSize() > 0 ?
   scan.getMaxResultSize() : defaultScannerMaxResultSize)`, constructs the scanner (stores it at the
   given line 68) and starts the scan with `scan(scan, scanner)` (`:651-655`).
2. `setDefaultScanConfig` (`RawAsyncTableImpl.java:638-648`) puts the same `maxResultSize` on the scan
   sent to the server (and caching defaults to `Integer.MAX_VALUE` from `hbase.client.scanner.caching`,
   so size, not row count, ends each RPC). `ProtobufUtil.java:974` ships it in the request.
3. Each scan RPC response is handled in `AsyncScanSingleRegionRpcRetryingCaller.onComplete`
   (`AsyncScanSingleRegionRpcRetryingCaller.java:512-582`): results go through the
   `ScanResultCache` (`:525`; `CompleteScanResultCache` by default, `ConnectionUtils.java:341-349`), then
   `consumer.onNext(results, scanController)` (`:542`). Only one RPC is outstanding per region scanner:
   the next RPC is sent only from `completeOrNext → next()` (`:491-509`, `:616-625`) after the consumer returns.
4. The check, [`AsyncTableResultScanner.java:106`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-client/src/main/java/org/apache/hadoop/hbase/client/AsyncTableResultScanner.java#L106):
   `onNext` first adds **all** results of the batch to the queue (`:102-104`, `addToCache` `:72-75`), then
   `if (cacheSize >= maxCacheSize) stopPrefetch(controller)` → `controller.suspend()` (`:77-85`).
   - True: the controller state becomes SUSPENDED (`AsyncScanSingleRegionRpcRetryingCaller.java:190-196`);
     back in `onComplete` the resumer's `prepare` stores the response and returns (`:567-571`, `:316-331`):
     no further scan RPC; only a lease-renewal RPC every `scannerLeaseTimeoutPeriod/2` (`:300-313`, `:627-635`),
     which carries no rows (`renew=true`, caching 0).
   - False: `completeOrNext` sends the next scan RPC immediately (`:580`).
5. Per-RPC batch bound (server): `RSRpcServices.java:3376-3381` takes `min(scan maxResultSize,
   hbase.server.scanner.max.result.size/quota)` and sets it as the `ScannerContext` size limit
   (`:3437-3444`), with scope `BETWEEN_CELLS` because the async client sets `client_handles_partials`
   (`RequestConverter.java:389`, `:408`, `:425`; `RSRpcServices.java:3396-3422`). So one batch is ≈ M plus at
   most one cell (server-side size accounting, which may differ by a few % from the client's `heapSize`).
6. Release: `next()` (`AsyncTableResultScanner.java:166-189`) subtracts the polled result and, if
   suspended and `cacheSize <= maxCacheSize / 2` (= M), resumes (`:184-186`, `:139-145`). `close()` clears
   the queue and terminates the suspended scan (`:191-198`, `:147-164`).

Resulting bound: just before the batch that triggers suspension `cacheSize < 2M`; one batch ≤ ~M + one cell;
so **peak `cacheSize` < ~3M + one cell** (for M = default 2 MiB: < ~6 MiB per scanner).

Overshoots and bypasses:

- **Rows larger than M.** With `allowPartialResults=false` (default) and no batch, `CompleteScanResultCache`
  (`CompleteScanResultCache.java:35`, `:69-114`) accumulates partial results of one row across RPCs
  (those RPCs are not suspended, because `onNext` is not called while `results.length == 0`,
  `AsyncScanSingleRegionRpcRetryingCaller.java:540-562`) and delivers the whole row in one `onNext`. A row of
  size R therefore pushes `cacheSize` up to ~2M + R, unbounded by M (`hbase-default.xml:1580-1581` documents
  that an oversized row is still returned whole). `Scan#setAllowPartialResults(true)` or `setBatch` avoids this.
- **M ≤ 0** (key set to 0 or negative): `maxCacheSize ≤ 0`, so the check is always true and the scanner
  suspends after every batch, resuming only when the queue is empty (`cacheSize <= 0`); the batch itself is
  then bounded only by `hbase.server.scanner.max.result.size` (100 MiB), since `setDefaultScanConfig`
  leaves a non-positive size unset.
- **M > Long.MAX_VALUE/2**: not doubled (`RawAsyncTableImpl.java:658-659`), effectively unbounded.
- **Heartbeat cursors** (`onHeartbeat`, `:111-120`) add cursor results to the queue without counting them
  (only when `scan.isNeedCursorResult()`; tiny objects).
- The cap is **per scanner**: N open scanners hold up to N × ~3M; there is no connection-wide cap.

**A4. Other consumers.**

- `CompleteScanResultCache.partialResults` (one row being assembled) and the in-flight RPC response
  (Netty `ByteBuf` plus the decoded byte[] cellblock, `CellBlockBuilder.java:238-250`), up to ~M per
  scanner, transient and not counted in `cacheSize`.
- `AsyncTable.scanAll` (`RawAsyncTableImpl.java:674-694`) and a user-supplied
  `AdvancedScanResultConsumer` passed to `scan(scan, consumer)` have no cache cap; the application holds or
  suspends itself.
- The synchronous `Table` scanners (`ClientScanner`, `ClientAsyncPrefetchScanner.java:88`, `:92`, `:159`)
  have their own, analogous use of the same key.
- Region location cache, connection buffers, the application's own retention of returned `Result`s.
- Server side: `hbase.server.scanner.max.result.size` bounds what the RegionServer builds per RPC.

**A5. Evidence beyond the source.**

- `hbase-default.xml:1578-1585` (description of the key: bytes returned per scanner `next` RPC; whole row
  returned if larger).
- Class Javadoc `AsyncTableResultScanner.java:35-39` ("Typically, the maxCacheSize will be
  2 * scan.getMaxResultSize()").
- Existing tests that exercise the suspend path: `hbase-server/src/test/java/org/apache/hadoop/hbase/client/TestAsyncTableScannerCloseWhileSuspending.java`
  (constructs the scanner with `maxCacheSize = 1` and waits for `isSuspended()`), and
  `TestAsyncTableScanMetricsWithScannerSuspending.java` (same package, not read in detail).
- No external documentation or JIRA relied on.

## B. Verification solution

**B1. Claim under test.** For an `AsyncTable` scanner obtained with `getScanner(new Scan())`, the bytes
held in the client-side prefetch queue (and the client heap they occupy) stay below about
`3 × hbase.client.scanner.max.result.size` (plus one row) however long the application stalls, scale
linearly with that key, and the scanner stops issuing scan RPCs once `2 ×` the key is reached; the claim is
wrong if the queued bytes grow toward the full table size during a stall or do not change with the key.

### B2. Unit tier

**B2a. Environment and build.**

- JDK 8, Maven ≥ 3.5. Copy the tree to local disk first: `rsync -a ~/hbase-2.6.7/ $RUN/src/`
  (`$RUN` = a run directory on local disk with ≥ 20 GB free, e.g. `/mydata/<user>-s4/hbase-scancap`; the
  Maven repository `~/.m2` must also be on local disk).
- Build: `cd $RUN/src && mvn -pl hbase-server -am install -DskipTests -Dhadoop.profile=3.0`.
- Test source: new file `$RUN/src/hbase-server/src/test/java/org/apache/hadoop/hbase/client/TestAsyncScanCacheCap.java`
  (package `org.apache.hadoop.hbase.client`, needed because `AsyncTableResultScanner` and
  `ConnectionUtils.calcEstimatedSize` are package-private). JUnit 5 with `@Tag(MediumTests.TAG)`,
  `@Tag(ClientTests.TAG)` like `TestAsyncTableScannerCloseWhileSuspending`.
- JVM: surefire default `-Xmx2200m` (`pom.xml:728`, `:739`) is enough (table ≈ 66 MB). Test data goes to
  the module's `target/test-data` inside `$RUN/src` (local disk).

**B2b. Knobs.** `hbase.client.scanner.max.result.size` = M ∈ {262144 (256 KiB), 1048576 (1 MiB),
2097152 (default, key not set), 4194304 (4 MiB)}. Spread over 16× so a linear relation is visible, all well
below the 66 MB table so the cap, not the table end, stops the prefetch. Set per value on a copy of the
mini-cluster configuration (`c.setLong("hbase.client.scanner.max.result.size", M)`) and a **new**
`AsyncConnection` per value (the key is read at connection creation). `hbase.server.scanner.max.result.size`
stays at 100 MiB (above all M). Extra variant: key unset, `Scan#setMaxResultSize(1048576)` (per-scan override).

**B2c. Workload.**

- Table `capt`, family `cf`, 6,400 rows, row key `String.format("%05d", i)`, one cell `cf:q` with a
  10,240-byte value; `TEST_UTIL.flush(TABLE)` after loading (single region).
- Per cell on the client: key ≈ 2+5+1+2+1+8+1 = 20 B, KeyValue array = 8+20+10,240 = 10,268 B, plus array
  header and `KeyValue` object ≈ 10,320–10,340 B (call it c ≈ 10.33 KB). Table ≈ 6,400 × c ≈ 66 MB.
- The application stalls: it calls `getScanner` and does not call `next()`, so the background prefetch runs
  until the check fires. 2M for the largest M is 8 MiB ≈ 812 rows, far below 6,400 rows, so the limit is
  reached and the producer is pushed past it (the triggering batch overshoots).
- Then it drains slowly (`next()` in a loop with `Thread.sleep(1)` every 50 rows) so the cache refills and
  re-suspends repeatedly.
- Large-row probe (bypass, separate table `capt_big`): one row with 64 cells × 100 KiB (≈ 6.4 MB),
  M = 262144.

**B2d. Observables and instruments.**

- `maxCacheSize` and `cacheSize` of the scanner, read by reflection (`Field f =
  AsyncTableResultScanner.class.getDeclaredField("cacheSize"); f.setAccessible(true)`), inside
  `synchronized (scanner)` so the read is consistent.
- Per-batch size: a second variant builds the scanner as an anonymous subclass (as the existing test does,
  `new AsyncTableResultScanner(TABLE, scan, 2*M) { onNext(...) { record Σ calcEstimatedSize(results);
  super.onNext(...); record cacheSize after } }`) and passes it to `conn.getTable(TABLE).scan(scan, scanner)`
  on a connection with the key = M (so the per-RPC size comes from the key through `setDefaultScanConfig`).
- `scanner.isSuspended()` (`:207-210`), and the number of `onNext` calls before and after a 2 s wait in the
  suspended state.
- Scan RPC count: `Scan#setScanMetricsEnabled(true)`, `scanner.getScanMetrics().countOfRPCcalls`.
- Not observable here: the actual heap (that is the cluster tier); `cacheSize` is the code's estimate.

**B2e. Procedure.**

1. `@BeforeAll`: `TEST_UTIL.startMiniCluster(1)`; create and load `capt` (put in batches of 100 via
   `AsyncTable.putAll`), flush; create and load `capt_big` the same way.
2. For each M (and the per-scan variant):
   a. `AsyncConnection conn = ConnectionFactory.createAsyncConnection(c).get()`;
      `AsyncTableResultScanner s = (AsyncTableResultScanner) conn.getTable(TABLE, ForkJoinPool.commonPool())
      .getScanner(new Scan().setScanMetricsEnabled(true))`.
   b. `TEST_UTIL.waitFor(30000, 10, s::isSuspended)`; record `maxCacheSize`, `cacheSize`, `countOfRPCcalls`.
   c. `Thread.sleep(2000)`; record again (must be unchanged except possibly one lease RPC — lease period
      default 60 s, so none expected in 2 s).
   d. Drain with `next()` as in B2c, sampling `cacheSize` every row (under `synchronized(s)`) and keeping
      the maximum; count rows; `s.close()`, `conn.close()`.
   e. Subclass variant: same M, record per-batch sizes and peak `cacheSize` over the whole scan.
3. Positive control: on the default connection, `conn.getTable(TABLE).scan(new Scan(), consumer)` with an
   `AdvancedScanResultConsumer` that adds every result to a list and never suspends; record Σ
   `calcEstimatedSize` when `onComplete` fires; and `scanAll(new Scan()).get()` likewise.
4. Large-row probe on `capt_big` with M = 262144: record peak `cacheSize`; repeat with
   `Scan#setAllowPartialResults(true)`.
5. Run: `cd $RUN/src && mvn -pl hbase-server test -Dtest=TestAsyncScanCacheCap -Dhadoop.profile=3.0`;
   print all recorded values with `LOG.info` / `System.out` and keep `hbase-server/target/surefire-reports/`.
6. `@AfterAll`: close connections, `TEST_UTIL.shutdownMiniCluster()`; check `jps` shows no surefire JVM left.

**B2f. Predictions.** (c ≈ 10.33 KB per row.)

| M | `maxCacheSize` (exact) | `cacheSize` at suspension | rows queued | peak `cacheSize` over drain |
|---|---|---|---|---|
| 262,144 | 524,288 | 524,288 ≤ x < ~797,000 | ≈ 51–77 | < 3M + c ≈ 797 KB |
| 1,048,576 | 2,097,152 | 2.10 MB ≤ x < ~3.16 MB | ≈ 203–305 | < ~3.16 MB |
| 2,097,152 (default) | 4,194,304 | 4.19 MB ≤ x < ~6.30 MB | ≈ 406–610 | < ~6.30 MB |
| 4,194,304 | 8,388,608 | 8.39 MB ≤ x < ~12.6 MB | ≈ 812–1,219 | < ~12.6 MB |
| per-scan 1 MiB, key unset | 2,097,152 | as for 1 MiB | as for 1 MiB | as for 1 MiB |

(Allow ~2 % on the upper bound for server/client size-accounting differences.) Each per-batch size ≈ M
(within a few % plus one cell); the last batch before the stall is the one that crosses 2M. No `onNext` and
no change in `countOfRPCcalls` during the 2 s suspended wait. All 6,400 rows returned. Positive control:
Σ ≈ 66 MB (6,400 × c). Large-row probe: peak `cacheSize` ≈ 6.4 MB (≫ 3M = 786 KB) with the default
scan; ≤ ~3M with `setAllowPartialResults(true)`.

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| `maxCacheSize = 2M`, suspension within the predicted band, flat during the wait, peak < ~3M, scales with M | claim confirmed at the operand level |
| `cacheSize` keeps rising during the wait or reaches tens of MB (toward 66 MB) with M ≤ 4 MiB | claim wrong: suspension does not stop the prefetch |
| `cacheSize` at suspension the same for all M | claim wrong: the key does not govern the limit (look for another source of `maxCacheSize`) |
| peak > 3M + c (beyond ~2 % slack) with single-cell rows | trace wrong about the per-RPC batch bound (step 5); record per-batch sizes |
| never suspends, all rows queued | limit not reached / check not working; if the positive control also did not reach 66 MB, the workload is broken (not confirmed) |
| large-row probe overshoots, partial-results variant does not | expected bypass (A3), not a refutation |
| per-scan variant behaves like the 1 MiB key | per-scan override confirmed |

**B2h. Controls.** The never-suspending consumer and `scanAll` on the same table show the same workload
does move the buffered size to the full table, so a flat capped reading is due to the check. Varying M
over 16× separates the cap from fixed effects (region end, caching). One region and single-cell rows keep
the bound arithmetic exact; the large-row probe isolates the known bypass.

### B3. Cluster tier

**B3a. Environment and build.**

- One Linux host, JDK 8 (or 11), Maven ≥ 3.5; `$RUN` on local disk with ≥ 20 GB free (build + ~0.25 GB data).
- Build from a local copy: `rsync -a ~/hbase-2.6.7/ $RUN/src/ && cd $RUN/src &&
  mvn clean install -DskipTests -Dhadoop.profile=3.0 && mvn package assembly:single -DskipTests -Dhadoop.profile=3.0`;
  `tar xzf hbase-assembly/target/hbase-2.6.7-bin.tar.gz -C $RUN`; `HBASE_HOME=$RUN/hbase-2.6.7`.
- Daemons: HBase standalone mode (HMaster + RegionServer + ZooKeeper in one JVM) on the local filesystem.
  The client under test is a separate JVM (the probe below).
- `$HBASE_HOME/conf/hbase-env.sh`: `export HBASE_HEAPSIZE=2g`, `export HBASE_LOG_DIR=$RUN/logs`,
  `export HBASE_PID_DIR=$RUN/pids`.
- `$HBASE_HOME/conf/hbase-site.xml`: `hbase.cluster.distributed=false`,
  `hbase.rootdir=file://$RUN/hbase-root`, `hbase.tmp.dir=$RUN/tmp`,
  `hbase.zookeeper.property.dataDir=$RUN/zk`, `hbase.unsafe.stream.capability.enforce=false`. If the
  default ports are taken on a shared host, also set `hbase.zookeeper.property.clientPort`,
  `hbase.master.port`, `hbase.master.info.port`, `hbase.regionserver.port`, `hbase.regionserver.info.port`
  to free values (check with `ss -ltn`).
- `$HBASE_HOME/conf/log4j2.properties`: append
  `logger.atrs.name = org.apache.hadoop.hbase.client.AsyncTableResultScanner` and
  `logger.atrs.level = DEBUG` (prints the `stopPrefetch` line, `AsyncTableResultScanner.java:78-83`, which
  contains `cacheSize` and `maxCacheSize`).
- Client conf dir: `cp -r $HBASE_HOME/conf $RUN/client-conf`; it is put first on the probe's classpath.
  Client JVM: `-Xmx512m` (needs > 2 × the 103 MB positive-control table).
- Probe program `$RUN/probe/ScanCapProbe.java`:

```java
import java.lang.management.ManagementFactory;
import java.util.List;
import java.util.concurrent.ForkJoinPool;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.HBaseConfiguration;
import org.apache.hadoop.hbase.TableName;
import org.apache.hadoop.hbase.client.*;

public class ScanCapProbe {
  // args: mode (capped|perscan|uncapped) [M bytes, -1 = take from client hbase-site.xml]
  public static void main(String[] a) throws Exception {
    String mode = a[0];
    long m = a.length > 1 ? Long.parseLong(a[1]) : -1;
    Configuration conf = HBaseConfiguration.create();
    if (mode.equals("capped") && m > 0) conf.setLong("hbase.client.scanner.max.result.size", m);
    String pid = ManagementFactory.getRuntimeMXBean().getName().split("@")[0];
    System.out.println("KEY " + conf.get("hbase.client.scanner.max.result.size"));
    try (AsyncConnection conn = ConnectionFactory.createAsyncConnection(conf).get()) {
      AsyncTable<?> t = conn.getTable(TableName.valueOf("TestTable"), ForkJoinPool.commonPool());
      phase("BASELINE", pid, 20);
      if (mode.equals("uncapped")) {
        List<Result> all = t.scanAll(new Scan()).get();
        phase("HOLDING rows=" + all.size(), pid, 20);
        System.out.println("END " + all.size());
        return;
      }
      Scan scan = new Scan().setScanMetricsEnabled(true);
      if (mode.equals("perscan")) scan.setMaxResultSize(m);
      ResultScanner s = t.getScanner(scan);
      Thread.sleep(10000);
      System.out.println("RPCS_AT_STALL " + s.getScanMetrics().countOfRPCcalls.get());
      phase("STALLED", pid, 20);
      System.out.println("RPCS_AFTER_STALL " + s.getScanMetrics().countOfRPCcalls.get());
      long n = 0;
      while (s.next() != null) n++;
      System.out.println("ROWS " + n + " RPCS " + s.getScanMetrics().countOfRPCcalls.get());
      s.close();
    }
  }
  static void phase(String p, String pid, int sec) throws InterruptedException {
    System.out.println("PHASE " + p + " pid=" + pid);
    System.out.flush();
    Thread.sleep(sec * 1000L);
  }
}
```

  Compile: `cd $RUN/probe && javac -cp "$($HBASE_HOME/bin/hbase classpath)" ScanCapProbe.java`.
  Run: `java -Xmx512m -cp "$RUN/client-conf:$($HBASE_HOME/bin/hbase classpath):$RUN/probe" ScanCapProbe <mode> <M>`.

**B3b. Knobs.** Client key `hbase.client.scanner.max.result.size` = M ∈ {1048576, 2097152 (default,
pass `-1` with the key absent from `client-conf/hbase-site.xml`), 4194304, 16777216}. Set by the probe
argument (equivalent to the client `hbase-site.xml`); one extra run with M = 4194304 written into
`$RUN/client-conf/hbase-site.xml` and argument `-1` to show the file path works; one `perscan 4194304`
run. Each value is a new client JVM; the HBase daemon is **not** restarted (the key is client-only).
`hbase.server.scanner.max.result.size` stays 100 MiB.

**B3c. Workload.**

- Load once: `$HBASE_HOME/bin/hbase pe --nomapred --rows=10000 --valueSize=10240 sequentialWrite 1`
  (table `TestTable`, family `info0`, one column, 10,000 rows, one region), then
  `echo "flush 'TestTable'" | $HBASE_HOME/bin/hbase shell -n`.
- Per row on the client: key = 2+26+1+5+1+8+1 = 44 B, KeyValue array 8+44+10,240 = 10,292 B, plus headers
  ≈ c ≈ 10.35 KB; table ≈ 103.5 MB of client heap if fully buffered.
- Probe stalls 30 s after `getScanner` (no `next()`), then drains everything. 3 × 16 MiB = 48 MiB is below the
  103 MB table, so even the largest M is capped by the check, not by the table end. Each run ≈ 1 min.

**B3d. Observables and instruments.**

- Operand: the DEBUG line `stop prefetching when scanning TestTable as the cache size X is greater than the
  maxCacheSize Y` in the probe's stdout (first occurrence = the suspension during the stall).
- Actual heap: `jcmd <pid> GC.class_histogram` (forces a full GC, live objects only) during `PHASE BASELINE`
  and during `PHASE STALLED` (or `HOLDING`). From each take the total bytes of `[B` (`awk '$4=="[B"{print $3}'`)
  and the instance count of `org.apache.hadoop.hbase.KeyValue` and its subclasses
  (`grep -E 'org\.apache\.hadoop\.hbase\..*KeyValue'`). Δbytes = STALLED − BASELINE.
- Also `jstat -gc <pid> 1000` during the stall (old-gen use stays flat when suspended).
- Scan RPCs: `RPCS_AT_STALL` vs `RPCS_AFTER_STALL` (ScanMetrics).
- Not directly observable: transient Netty buffers (gone after the histogram's GC); heap of a single
  in-flight response is not separable.

**B3e. Procedure.**

1. Build and configure as B3a; `$HBASE_HOME/bin/start-hbase.sh`; `jps` shows `HMaster`;
   load and flush as B3c; `du -sh $RUN/hbase-root` (≈ 0.2 GB with WAL).
2. Edit `log4j2.properties` (B3a) in both conf dirs; compile the probe.
3. For each run (capped 1 MiB, default, 4 MiB, 16 MiB, file-set 4 MiB, perscan 4 MiB, uncapped):
   a. Start `java … ScanCapProbe <mode> <M> > $RUN/out/<run>.log 2>&1 &`.
   b. When `PHASE BASELINE` appears: `jcmd $PID GC.class_histogram > $RUN/out/<run>-base.txt`.
   c. When `PHASE STALLED` (or `HOLDING`) appears: wait 2 s, `jcmd $PID GC.class_histogram >
      $RUN/out/<run>-stall.txt`; `jstat -gc $PID 1000 10 > $RUN/out/<run>-jstat.txt`.
   d. Wait for the probe to exit; record `ROWS`, the DEBUG lines, RPC counts.
4. Repeat each capped run twice (order shuffled) to see run-to-run spread.
5. `$HBASE_HOME/bin/stop-hbase.sh`; `jps` must show no `HMaster`/`HRegionServer`/probe.

**B3f. Predictions.** (c ≈ 10.35 KB.)

| Run | DEBUG `maxCacheSize` Y | DEBUG `cacheSize` X | KeyValue instances at stall | Δ `[B` bytes at stall |
|---|---|---|---|---|
| capped 1 MiB | 2,097,152 | 2.10–3.16 MB | ≈ 203–305 | ≈ X (within ±1 MB) |
| default 2 MiB | 4,194,304 | 4.19–6.30 MB | ≈ 406–610 | ≈ X ± 1 MB |
| capped / file-set / perscan 4 MiB | 8,388,608 | 8.39–12.6 MB | ≈ 811–1,216 | ≈ X ± 1 MB |
| capped 16 MiB | 33,554,432 | 33.6–50.3 MB | ≈ 3,243–4,865 | ≈ X ± 2 MB |
| uncapped (`scanAll`) | no DEBUG line | — | 10,000 | ≈ 103 MB (≥ 90 MB) |

Δ for 16 MiB / Δ for 1 MiB ≈ 16 (between ~10 and ~24). `RPCS_AFTER_STALL − RPCS_AT_STALL` ≤ 1 (one
lease renewal possible at 30 s). `ROWS 10000` in every run. Old-gen use flat during the stall.

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| Δ within the band of its M, grows ~linearly with M, uncapped ≈ 103 MB, RPCs stop during the stall | claim confirmed: the key governs the real client heap held by the prefetch |
| capped Δ approaches the uncapped ≈ 103 MB, or old gen keeps growing during the stall | claim wrong: the cap does not hold the real heap |
| Δ roughly the same for 1 MiB and 16 MiB | claim wrong: the key does not govern usage |
| X in band but Δ ≫ X (e.g. 2× X) | `cacheSize` underestimates real retention (estimate wrong, mechanism right): note it |
| RPC count keeps increasing while stalled | suspension does not stop fetching: claim wrong |
| uncapped Δ small (control did not move) or rows ≠ 10,000 | workload/instrument broken: not confirmed, fix and rerun |
| file-set run differs from the argument run | the probe is not reading `client-conf` first: fix classpath and rerun |

**B3h. Controls.** The uncapped `scanAll` run on the same table, same client JVM settings, shows the
instrument sees ~103 MB when nothing caps the buffer. The BASELINE histogram (connection open, no scan)
removes fixed client heap. Four values of M over 16× rule out a fixed effect; the file-set and per-scan
runs check both ways the value reaches the code. The server-side key is held constant above all M, so the
per-RPC size is set by the client key alone. Single region, single-cell rows below M, so the large-row
bypass does not apply.

**B4. Risks and cleanup.**

- Disk: all data, logs, ZooKeeper and tmp under `$RUN` on local disk (checked with `df -h $RUN` before);
  nothing on shared storage; never build in the shared source tree (only in `$RUN/src`).
- Memory: daemon 2 GB + client 512 MB + surefire 2.2 GB (unit tier, not concurrently).
- Ports: standalone uses 2181, 16000, 16010, 16020, 16030 by default; change them if occupied.
- Cleanup: `$HBASE_HOME/bin/stop-hbase.sh`; kill any leftover probe (`pkill -f ScanCapProbe`);
  `jps` must list no `HMaster`, `HRegionServer`, `ScanCapProbe`, or surefire JVM; then
  `rm -rf $RUN/hbase-root $RUN/zk $RUN/tmp` (keep `$RUN/out` and logs for the results file).

## C. Sources read

- hbase-client/src/main/java/org/apache/hadoop/hbase/client/AsyncTableResultScanner.java
- hbase-client/src/main/java/org/apache/hadoop/hbase/client/RawAsyncTableImpl.java (lines 130-160, 560-700)
- hbase-client/src/main/java/org/apache/hadoop/hbase/client/AsyncTableImpl.java (lines 238-256)
- hbase-client/src/main/java/org/apache/hadoop/hbase/client/AsyncScanSingleRegionRpcRetryingCaller.java (lines 143-332, 475-649)
- hbase-client/src/main/java/org/apache/hadoop/hbase/client/AsyncConnectionConfiguration.java (lines 100-115, 208)
- hbase-client/src/main/java/org/apache/hadoop/hbase/client/ConnectionConfiguration.java (lines 130-138, 205, 286)
- hbase-client/src/main/java/org/apache/hadoop/hbase/client/ConnectionUtils.java (lines 253-260, 335-349)
- hbase-client/src/main/java/org/apache/hadoop/hbase/client/CompleteScanResultCache.java (grep)
- hbase-client/src/main/java/org/apache/hadoop/hbase/client/AsyncClientScanner.java (grep)
- hbase-client/src/main/java/org/apache/hadoop/hbase/client/ClientAsyncPrefetchScanner.java (grep)
- hbase-client/src/main/java/org/apache/hadoop/hbase/client/HTable.java, ClientScanner.java (grep)
- hbase-client/src/main/java/org/apache/hadoop/hbase/ipc/CellBlockBuilder.java (lines 238-277)
- hbase-client/src/main/java/org/apache/hadoop/hbase/ipc/NettyRpcDuplexHandler.java (grep)
- hbase-client/src/main/java/org/apache/hadoop/hbase/shaded/protobuf/RequestConverter.java, ProtobufUtil.java (grep)
- hbase-client/src/main/java/org/apache/hadoop/hbase/client/ConnectionFactory.java (grep)
- hbase-common/src/main/java/org/apache/hadoop/hbase/HConstants.java (lines 765-800)
- hbase-common/src/main/java/org/apache/hadoop/hbase/KeyValue.java (lines 2235-2245)
- hbase-common/src/main/java/org/apache/hadoop/hbase/codec/KeyValueCodec.java (grep)
- hbase-common/src/main/resources/hbase-default.xml (lines 567-579, 1578-1594)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RSRpcServices.java (lines 3370-3450, grep)
- hbase-server/src/test/java/org/apache/hadoop/hbase/client/TestAsyncTableScannerCloseWhileSuspending.java
- hbase-mapreduce/src/test/java/org/apache/hadoop/hbase/PerformanceEvaluation.java (AsyncScanTest, options; grep)
- conf/log4j2.properties, bin/hbase (grep)
- pom.xml (surefire settings, grep), hbase-server/pom.xml (grep)

## D. Stage-4 feedback

none yet

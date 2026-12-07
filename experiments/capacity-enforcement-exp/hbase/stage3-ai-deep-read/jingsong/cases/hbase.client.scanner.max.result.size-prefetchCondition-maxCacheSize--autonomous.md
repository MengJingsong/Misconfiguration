# hbase.client.scanner.max.result.size — verification solution  <!-- file: cases/hbase.client.scanner.max.result.size-prefetchCondition-maxCacheSize--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | [`ClientAsyncPrefetchScanner.java:88`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-client/src/main/java/org/apache/hadoop/hbase/client/ClientAsyncPrefetchScanner.java#L88) (`maxCacheSize = resultSize2CacheSize(maxScannerResultSize);` in `initCache()`). This line is an assignment, not an if statement: it sets the limit. The check that uses the limit is `prefetchCondition()` at [`ClientAsyncPrefetchScanner.java:159`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-client/src/main/java/org/apache/hadoop/hbase/client/ClientAsyncPrefetchScanner.java#L159), evaluated in the prefetch loop at [`:177`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-client/src/main/java/org/apache/hadoop/hbase/client/ClientAsyncPrefetchScanner.java#L177). The file name uses that main enforcement point (`prefetchCondition`, operand `maxCacheSize`). |
| Pinned source | `rel/2.6.7` |
| Session / date | autonomous agent, 2026-12-07 |
| Estimate | `positive`. The background prefetch thread loads more results only while the cache's estimated size is below `maxCacheSize / 2` (= the scan's max result size M), and each load stops once it has added about M. So the client-side prefetch cache stays at about 2·M (at most about 3·M plus one row) and grows in proportion to the key. The exception is a single row larger than M. |
| Ground | — |

## A. Constraint trace

**A1. The constraint.**
- **Name:** `hbase.client.scanner.max.result.size`. **Kind:** configuration key (client side).
- **Declared:** [`HConstants.java:774-775`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-common/src/main/java/org/apache/hadoop/hbase/HConstants.java#L774-L775) (`HBASE_CLIENT_SCANNER_MAX_RESULT_SIZE_KEY`). Default constant `DEFAULT_HBASE_CLIENT_SCANNER_MAX_RESULT_SIZE = 2 * 1024 * 1024` at `HConstants.java:788`. `hbase-default.xml:1577-1585` has `2097152`. The two agree (2 MiB), so it does not matter which one wins.
- **Unit:** bytes. The client measures them as estimated heap bytes of the returned cells (`ConnectionUtils.calcEstimatedSize`, `ConnectionUtils.java:253-260`, which sums `Cell.heapSize()`). The server measures them as cell data and heap size (see A3).
- **Read by:** the client library inside the application process, not by any daemon. `ConnectionConfiguration.java:136-137` reads it when the `Connection` is created. `HTable.java:200` copies it, and `HTable.getScannerInternal` sets it on the Scan if the Scan has none (`HTable.java:315-317`). `ClientScanner` then takes `scan.getMaxResultSize()` if it is greater than 0, else the connection value (`ClientScanner.java:130-134`), into `maxScannerResultSize`.
- **Other sources (the effective M):**
  - A per-scan override, `Scan#setMaxResultSize(long)`, wins over the key (`ClientScanner.java:130-131`).
  - `initCache()` doubles M into `maxCacheSize` (`resultSize2CacheSize`, `ClientAsyncPrefetchScanner.java:92-95`; not doubled if M > `Long.MAX_VALUE/2`).
  - On the server, each RPC is capped by min(M, `hbase.server.scanner.max.result.size` (default 100 MiB, `HConstants.java:781,796`; read in `RSRpcServices.java:4241`), quota) (`RSRpcServices.java:812, 3376-3381`).
- **How to set it:**
  - in the client's `hbase-site.xml` or the `Configuration` passed to `ConnectionFactory.createConnection`; or
  - per scan with `Scan#setMaxResultSize`.
  
  Changing it needs a new `Connection` (the value is read once at `ConnectionConfiguration` construction). It needs no daemon restart: the key is not read by HMaster or RegionServer.
- **Scope of the target:** this code path runs only for the blocking `Table#getScanner` when async prefetch is on, either through `Scan#setAsyncPrefetch(true)` or through `hbase.client.scanner.async.prefetch=true` (`Scan.java:154-160`, default `false`; `HTable.java:322-336`). It also requires a non-reversed scan.

**A2. What it caps.**
- **Resource:** client process heap, specifically the `Result` objects queued in the async-prefetch cache (`LinkedBlockingQueue<Result> cache`, `ClientAsyncPrefetchScanner.java:87`).
- **Quantity compared:** `cacheSizeInBytes` (an `AtomicLong`). It is incremented by `calcEstimatedSize(rs)` for every result added in `ClientScanner.loadCache` (`ClientScanner.java:496-500` calls the override at `ClientAsyncPrefetchScanner.java:140-142`) and decremented in `pollCache` (`:162-166`).
- **The comparison:** `cacheSizeInBytes < maxCacheSize / 2`, that is, < M.

**A3. Mechanism.**
1. Constructor: `ClientScanner` sets `maxScannerResultSize` (`ClientScanner.java:130-134`), then calls `initCache()` (`:162`). The override creates the unbounded `LinkedBlockingQueue`, sets `maxCacheSize = 2·M` at [`ClientAsyncPrefetchScanner.java:88`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-client/src/main/java/org/apache/hadoop/hbase/client/ClientAsyncPrefetchScanner.java#L88) and sets the counter to 0 (`:85-90`). The constructor then starts a daemon thread `<table>.asyncPrefetcher` running `PrefetchRunnable` (`:74-77`).
2. `PrefetchRunnable.run` (`:172-193`): it takes `lock`, then runs `while (!prefetchCondition()) notFull.await();` at [`:177`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-client/src/main/java/org/apache/hadoop/hbase/client/ClientAsyncPrefetchScanner.java#L177), with the check itself at [`ClientAsyncPrefetchScanner.java:159`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-client/src/main/java/org/apache/hadoop/hbase/client/ClientAsyncPrefetchScanner.java#L159) (`return cacheSizeInBytes.get() < maxCacheSize / 2;`). If the check is true it calls `loadCache()` (`:180`) **while still holding the lock**, then signals `notEmpty`.
3. `ClientScanner.loadCache` (`ClientScanner.java:436-565`):
   - It sets `remainingResultSize = maxScannerResultSize` (`:440`) and `countdown = caching` (`:441`; the default caching is `Integer.MAX_VALUE`, `hbase-default.xml:565-566`, so size is the binding limit).
   - It repeats scan RPCs. For each one it adds every completed result to the cache and subtracts its estimated size (`:495-502`).
   - It breaks when `remainingResultSize <= 0` and the cache is non-empty (`:548-553`), when the caching count is reached (`:543-547`), when the scan is exhausted, on a heartbeat with a non-empty cache (`:515-526`), or on a cursor result.
   - If the size limit is hit with an empty cache, it resets the budget and continues (`:555`).
4. Server side, per RPC: the RegionServer limits the response to `maxResultSize = min(scan M, hbase.server.scanner.max.result.size, quota)` (`RSRpcServices.java:3376-3381`). It sets the limit as both data-size and heap-size limit in the `ScannerContext` (`:3437-3444`). The client always sends `client_handles_partials=true` (`RequestConverter.java:389, 408, 425`), so the server stops between cells (`LimitScope.BETWEEN_CELLS`, `:3420-3421`). The overshoot of one RPC is therefore at most one cell.
5. Consumer: `next()` (`:98-124`) waits on `notEmpty` while the cache is empty. It polls one result and decrements the counter (`:162-166`). When the counter drops below M it signals `notFull` (`:115-117`), which wakes the prefetcher.

**What the check does at the limit:**
- When the counter is ≥ M, the prefetcher parks and makes no RPCs.
- When it is < M, the prefetcher does exactly one `loadCache`, which adds ≥ M (unless the scan ends) and < M + R_last, where R_last is the client-estimated size of the last RPC's results. Normally R_last ≤ about M plus one cell. If the client estimate falls below the server's accounting, a load needs several RPCs and R_last can be close to M.

Expected bounds:

| Situation | Bound |
|---|---|
| Steady state with a stalled consumer | the counter settles in [M, 2M + R_last) |
| Peak while draining | < M + (M + R_last), so normally about 2M plus one cell, and at most about 3M plus one row |

**Bypasses and overshoots:**
- **A row larger than M:** with the default `CompleteScanResultCache` (no `allowPartialResults`, no batch; `ConnectionUtils.java:341-349`), partial results are assembled into a whole row in `scanResultCache` before they reach `cache`. One row of size X is therefore held whole (X ≫ M is possible). `hbase-default.xml:1580-1581` documents this ("when a single row is larger than this limit the row is still returned completely").
- **Not counted in `cacheSizeInBytes`:** the assembled partial row and the RPC response buffers being decoded are not in the counter.
- **Sizing mismatch:** the counter uses `Cell.heapSize()` estimates, not real retained bytes. These include, for example, the `Result` objects and the queue nodes.
- **Unbounded setting:** `Scan#setMaxResultSize(Long.MAX_VALUE)` or a huge key value makes the cap ineffective: the cache can then hold the whole scan range.
- **Path not affected:** the sync scanner (`ClientSimpleScanner`) uses M only per load (`ClientScanner.java:440`). It loads only when the cache is empty (`:325-335`).

**A4. Other consumers.** Other things in the same client heap are outside this constraint:

- the scanner's `scanResultCache` (partial rows);
- RPC client buffers (Netty);
- other scanners (each has its own 2·M cache);
- the `AsyncTable` scanner `AsyncTableResultScanner`. It applies its own `maxCacheSize` (derived from the same M through `RawAsyncTableImpl.java:664-668`) by suspending the scan when `cacheSize >= maxCacheSize` (`AsyncTableResultScanner.java:106`). It is a different class and path.
- `BufferedMutator` write buffers;
- the application's own retention of returned `Result`s.

On the RegionServer, the server-side limit `hbase.server.scanner.max.result.size` governs the response building.

**A5. Evidence beyond the source.**
- `hbase-default.xml` descriptions of `hbase.client.scanner.max.result.size` (lines 1577-1585) and `hbase.client.scanner.caching` (lines 565-578, "works together with hbase.client.scanner.max.result.size").
- The existing test `hbase-server/src/test/java/org/apache/hadoop/hbase/client/TestScannersFromClientSide.java:700-775` (`testAsyncScanner`, which uses `setPrefetchListener`; it references HBASE-17376 in a comment). It checks correctness only, not cache size.
- No external documentation or JIRA issue was fetched for this design.

## B. Verification solution

**B1. Claim under test.** With async prefetch on, the bytes the client holds in the prefetch cache (the `cacheSizeInBytes` counter in the unit tier; the retained client heap in the cluster tier) stay within about [M, 2M + one RPC] for any M, and therefore scale linearly with M (`hbase.client.scanner.max.result.size` or `Scan#setMaxResultSize`). The cache does not grow toward the size of the scanned data. The claim is wrong if usage does not scale with M, exceeds about 3M plus one row at a bounded M, or reaches the full scan size at a bounded M.

### B2. Unit tier

**B2a. Environment and build.**
- **JDK and Maven:** JDK 8 and Maven ≥ 3.5.
- **Source copy:** copy the tree to local disk first:
  ```
  RUN=/local/disk/o6   # local dir, >= 10 GB free
  rsync -a ~/hbase-2.6.7/ $RUN/src/
  cd $RUN/src
  ```
- **Build:**
  ```
  mvn -pl hbase-server -am install -DskipTests -Dhadoop.profile=3.0
  ```
- **Test:** add a new test class at `$RUN/src/hbase-server/src/test/java/org/apache/hadoop/hbase/client/TestAsyncPrefetchCacheBound.java`. It goes in the same package as the scanner so it can use the package-private `setPrefetchListener` and `ConnectionUtils.calcEstimatedSize`, and the protected `cache` / `getMaxResultSize()`. Use JUnit 5 like the neighbouring tests (`TestGetScanPartialResult.java:28-39`). Run it with:
  ```
  mvn -pl hbase-server test -Dtest=TestAsyncPrefetchCacheBound -Dhadoop.profile=3.0
  ```
- **JVM:** the surefire defaults of the module are enough (the table is about 22 MB).

**B2b. Knobs.**
- **M via `Scan#setMaxResultSize`:** 64 KiB, 256 KiB, 1 MiB, 4 MiB. This is a factor of 64 range, every value is well above one row (about 1.1 KB) and below the table size, and all are below the server cap of 100 MiB, so the per-RPC server limit equals M.
- **M via the key:** one run with `hbase.client.scanner.max.result.size=1048576` set on a copied `Configuration` for a new `Connection`, and no per-scan value. This shows that the key path gives the same result as the per-scan path.
- **Controls:**
  - M = `Long.MAX_VALUE` (no cap);
  - the sync scanner (`setAsyncPrefetch(false)`) at M = 1 MiB.

**B2c. Workload.**
- **Table:** one table `pf`, family `f`, one region, 20,000 rows `r%08d`. Each row has one cell with a 1,024-byte random value.
- **Client estimate per row:**
  - KeyValue length = 4+4+2+9+1+1+1+8+1+1024 = 1,055 B;
  - `heapSize()` = align(`FIXED_OVERHEAD`, `KeyValue.java:78-81`, about 32-40 B) + byte[] (1,055 + 16 header, aligned);
  - total about 1.1 KB, so the table is about 22 MB in client units.
- **Load size:** M = 4 MiB gives about 3.8 k rows per load, so the predicted peak (about 8-12 MiB) is well below 22 MB. The cap, not the table end, must stop the prefetcher. M = 64 KiB gives about 58 rows per load.
- **Driving it past the limit:** the consumer stalls after the first `next()`, so the prefetcher runs until the check is false. Then it drains slowly so that the prefetcher keeps refilling.

**B2d. Observables and instruments.**
- **Counter:** `cacheSizeInBytes`, private, read by reflection.
- **Limit:** `maxCacheSize`, read by reflection.
- **Independent recount:** Σ `ConnectionUtils.calcEstimatedSize(r)` over `scanner.cache`, iterated while stalled.
- **Number of loads:** counted by the prefetch listener. The listener also records `cacheSizeInBytes` after each load.
- **Peak while draining:** the max of the counter, sampled after every `next()` and in the listener.
- **RPC count:** `scanner.getScanMetrics().countOfRPCcalls` (with `setScanMetricsEnabled(true)`).
- **Not observed:** the real retained heap. That is the cluster tier's job.

**B2e. Procedure.**
1. Write the test below, then run the command in B2a.
   ```java
   package org.apache.hadoop.hbase.client;
   // imports: HBaseTestingUtility, TableName, Bytes, testclassification.{ClientTests,MediumTests},
   // org.junit.jupiter.api.*, java.util.*, java.util.concurrent.atomic.*, java.lang.reflect.Field,
   // org.apache.hadoop.conf.Configuration, org.slf4j.*
   @Tag(ClientTests.TAG) @Tag(MediumTests.TAG)
   public class TestAsyncPrefetchCacheBound {
     static final Logger LOG = LoggerFactory.getLogger(TestAsyncPrefetchCacheBound.class);
     static final HBaseTestingUtility UTIL = new HBaseTestingUtility();
     static final TableName TN = TableName.valueOf("pf");
     static final byte[] CF = Bytes.toBytes("f"), Q = Bytes.toBytes("q");
     static final int ROWS = 20000, VAL = 1024;

     @BeforeAll static void up() throws Exception {
       UTIL.startMiniCluster(1);
       Random rnd = new Random(42);
       try (Table t = UTIL.createTable(TN, CF)) {
         List<Put> puts = new ArrayList<>();
         for (int i = 0; i < ROWS; i++) {
           byte[] v = new byte[VAL]; rnd.nextBytes(v);
           puts.add(new Put(Bytes.toBytes(String.format("r%08d", i))).addColumn(CF, Q, v));
           if (puts.size() == 1000) { t.put(puts); puts.clear(); }
         }
         if (!puts.isEmpty()) t.put(puts);
       }
       UTIL.flush(TN);
     }
     @AfterAll static void down() throws Exception { UTIL.shutdownMiniCluster(); }

     static Object get(Object o, String f) throws Exception {
       Field fd = ClientAsyncPrefetchScanner.class.getDeclaredField(f); fd.setAccessible(true);
       return fd.get(o);
     }

     /** m > 0: Scan#setMaxResultSize(m); m <= 0: leave to the connection's key. */
     long[] probe(Connection conn, long m, boolean async) throws Exception {
       Scan scan = new Scan().setAsyncPrefetch(async).setScanMetricsEnabled(true);
       if (m > 0) scan.setMaxResultSize(m);
       try (Table t = conn.getTable(TN); ResultScanner rs = t.getScanner(scan)) {
         ClientScanner cs = (ClientScanner) rs;
         long effM = cs.getMaxResultSize();
         AtomicLong peak = new AtomicLong(), loads = new AtomicLong();
         AtomicLong ctr = async ? (AtomicLong) get(rs, "cacheSizeInBytes") : null;
         long maxCache = async ? (Long) get(rs, "maxCacheSize") : -1;
         if (async) ((ClientAsyncPrefetchScanner) rs).setPrefetchListener(ok -> {
           loads.incrementAndGet(); peak.accumulateAndGet(ctr.get(), Math::max); });
         int rows = rs.next() != null ? 1 : 0;
         Thread.sleep(3000);                                    // stalled consumer
         long recount = 0;
         for (Result r : cs.cache) recount += ConnectionUtils.calcEstimatedSize(r);
         long stall = async ? ctr.get() : recount;
         long loadsAtStall = loads.get();
         int lastCount = cs.getCacheCount();
         Result r;
         while ((r = rs.next()) != null) {
           rows++;
           if (async) peak.accumulateAndGet(ctr.get(), Math::max);
           else if (cs.getCacheCount() > lastCount) {        // sync: just reloaded
             long s = 0; for (Result x : cs.cache) s += ConnectionUtils.calcEstimatedSize(x);
             peak.accumulateAndGet(s + ConnectionUtils.calcEstimatedSize(r), Math::max);
           }
           lastCount = cs.getCacheCount();
           if (rows % 50 == 0) Thread.sleep(1);               // slow consumer
         }
         long rpcs = rs.getScanMetrics().countOfRPCcalls.get();
         LOG.info("PROBE async={} M={} maxCacheSize={} stall={} recount={} loadsAtStall={} "
           + "peak={} loads={} rows={} rpcs={} peak/M={}", async, effM, maxCache, stall, recount,
           loadsAtStall, peak.get(), loads.get(), rows, rpcs, (double) peak.get() / effM);
         Assertions.assertEquals(ROWS, rows);
         return new long[] { effM, maxCache, stall, recount, peak.get(), loads.get(), rpcs };
       }
     }

     @Test public void sweep() throws Exception {
       Connection conn = UTIL.getConnection();
       for (long m : new long[] { 64L << 10, 256L << 10, 1L << 20, 4L << 20 }) {
         long[] p = probe(conn, m, true);
         Assertions.assertEquals(2 * m, p[1]);                       // limit wiring
         Assertions.assertTrue(p[2] >= m, "stall >= M");            // prefetcher fills to M
         Assertions.assertTrue(p[4] < 3 * m + 4096, "peak < 3M + row"); // claim
       }
       Configuration c = new Configuration(UTIL.getConfiguration());
       c.setLong("hbase.client.scanner.max.result.size", 1L << 20);
       try (Connection kc = ConnectionFactory.createConnection(c)) {
         long[] p = probe(kc, 0, true);
         Assertions.assertEquals(1L << 20, p[0]);
         Assertions.assertTrue(p[4] < 3 * (1L << 20) + 4096);
       }
       probe(conn, Long.MAX_VALUE, true);   // control: no cap
       probe(conn, 1L << 20, false);        // control: sync scanner
     }
   }
   ```
2. Collect the `PROBE` lines from `hbase-server/target/surefire-reports/*TestAsyncPrefetchCacheBound-output.txt`, and their pass/fail status.
3. Optional: repeat with 3 runs to see the variance in `peak/M`.

**B2f. Predictions.**

| M | maxCacheSize | stall (counter, consumer stopped) | peak while draining | loads |
|---|---|---|---|---|
| 64 KiB | 128 KiB | 64-130 KiB (about 1-2·M) | < 3·M + 1 row, expected about 2·M (about 130 KiB) | about 20,000 / 58 ≈ 340 or more |
| 256 KiB | 512 KiB | 256-520 KiB | expected about 520 KiB, < 772 KiB | about 85 or more |
| 1 MiB | 2 MiB | 1-2 MiB | expected about 2 MiB, < 3 MiB | about 21 or more |
| 4 MiB | 8 MiB | 4-8 MiB | expected about 8 MiB, < 12 MiB | about 6 |
| key = 1 MiB (no per-scan value) | 2 MiB | same as the 1 MiB row | same | same |
| Long.MAX_VALUE (control) | Long.MAX_VALUE | about the whole table, about 22 MB (all 20 k rows cached) | about 22 MB | 1 |
| sync, 1 MiB (control) | n/a | 1-2 MiB (the one load) | < 1 MiB + one RPC, about half the async peak at the same M | n/a |

Two more predictions:
- `recount` = `stall` to within 0 bytes while stalled. The counter is exact bookkeeping of the queued results.
- `peak/M` is about the same (between 1 and 3) across all four M values. Peak scales linearly over the 64× range.

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| stall and peak in [M, 3M + row], `peak/M` roughly constant across M, the Long.MAX control caches about 22 MB | Claim supported: the check caps the cache in proportion to M. |
| peak ≥ 3M + row at a bounded M, or the stall at 4 MiB reaches about 22 MB (whole table) | Claim refuted: the check does not bound the cache (overshoot path not traced). |
| peak the same for 64 KiB and 4 MiB | Refuted: M does not govern the cache (some other limit, such as caching or table end, is binding). |
| stall < M at bounded M, with rows remaining | The prefetcher stopped for another reason (heartbeat, region end); not a refutation, but check `loadsAtStall` and the RPC count. |
| `maxCacheSize` ≠ 2·M, or the key run gives `effM` ≠ 1 MiB | The wiring from A1 is wrong. Re-trace before reading the sizes. |
| `recount` ≠ `stall` | The counter drifts from the queue content. The cap is applied to a wrong quantity. Report it. |
| The Long.MAX control does not grow beyond 4·M of the largest run | The workload cannot exceed the cap anyway; the test cannot show binding (not confirmed). |
| loads ≈ 1 per RPC, and the RPC count about rows / (M / 1.1 KB) | As traced: one RPC per load. More RPCs per load means the server and client size accounting differ, so the bound moves toward 3M. |

**B2h. Controls.**
- The Long.MAX run uses the same table and consumer with the cap removed. It shows that the stall level at bounded M comes from the check, not from the data size.
- The sync scanner run shows the prefetch-specific doubling.
- The `recount` validates the instrument.
- The key run shows that the configuration key, not only the Scan setter, reaches `maxCacheSize`.
- `caching` stays at its `Integer.MAX_VALUE` default, so the row count does not cut loads short. Check this with the loads column.

### B3. Cluster tier

**B3a. Environment and build.**
- **Host:** one Linux host with at least 8 GB RAM and at least 5 GB free on a local disk. Set `RUN=/local/disk/o6`, which must be local, not shared storage.
- **Build:**
  ```
  rsync -a ~/hbase-2.6.7/ $RUN/src/
  cd $RUN/src
  mvn clean install -DskipTests -Dhadoop.profile=3.0
  mvn package assembly:single -DskipTests -Dhadoop.profile=3.0
  tar xzf hbase-assembly/target/hbase-2.6.7-bin.tar.gz -C $RUN
  export HBASE_HOME=$RUN/hbase-2.6.7
  ```
- **Daemons:** standalone HBase (one JVM: HMaster, RegionServer and ZooKeeper) on the local filesystem. JDK 8 (or 11).
- **`$HBASE_HOME/conf/hbase-env.sh`:**
  ```
  export HBASE_HEAPSIZE=2g
  export HBASE_LOG_DIR=$RUN/logs
  export HBASE_PID_DIR=$RUN/pids
  ```
- **`$HBASE_HOME/conf/hbase-site.xml`:**

  | Key | Value |
  |---|---|
  | `hbase.cluster.distributed` | `false` |
  | `hbase.rootdir` | `file://$RUN/root` |
  | `hbase.wal.dir` | `file://$RUN/wal` |
  | `hbase.tmp.dir` | `$RUN/tmp` |
  | `hbase.zookeeper.property.dataDir` | `$RUN/zk` |
  | `hbase.unsafe.stream.capability.enforce` | `false` (local FS WAL) |

  Leave `hbase.server.scanner.max.result.size` at its default of 100 MiB. All bounded M values are below it.
- **Client:** a separate JVM running `PrefetchProbe` (below), compiled and run against `$($HBASE_HOME/bin/hbase classpath)`, with `-Xmx2g -XX:+UseG1GC`. It gets its own client `hbase-site.xml` through that classpath (the same conf dir). The M value is passed per run as a `-D` system property and applied to the probe's `Configuration`.

**B3b. Knobs.**
- **M** = `hbase.client.scanner.max.result.size` set on the client `Configuration` (key path, no per-scan value): 4 MiB, 16 MiB, 64 MiB. A factor of 16, all below the server's 100 MiB cap. This is a client-side change only: a new probe process per value, no daemon restart.
- **Controls:**
  - M = `9223372036854775807` (no cap);
  - async off (`hbase.client.scanner.async.prefetch=false`) at 64 MiB;
  - a baseline run that connects and opens the table but does not scan.

**B3c. Workload.**
- **Load:**
  ```
  $HBASE_HOME/bin/hbase pe --nomapred --oneCon=true --valueSize=1024 --rows=400000 --table=pf sequentialWrite 1
  ```
  then in `hbase shell`: `flush 'pf'` and `major_compact 'pf'`. Wait until compaction finishes (`compaction_state 'pf'` reports `NONE`).
- **Data size:** 400,000 rows × about 1.1 KB, about 450 MB in client estimate. That is more than 3 × 64 MiB = 192 MiB, so the table end cannot be what bounds the cache at the largest M. On disk that is about 450 MB of HFile plus about 450 MB of WAL. Check `du -sh $RUN` stays below 3 GB.
- **Region:** the table stays one region (the default max file size is 10 GB), so region ends do not interrupt loads.
- **Probe, per run:**
  1. `scan.setAsyncPrefetch(true)` (or not, for the sync control), no per-scan max result size;
  2. read one row, then print `STALLED pid=<pid>`, and stall for 60 s;
  3. drain slowly (sleep 1 ms every 100 rows), and print `DRAINING` before starting;
  4. after each 10,000 rows, print the reflected `cacheSizeInBytes` (diagnostic only);
  5. at the end, print `DONE rows=<n>`.
- **Duration:** about 2-4 minutes per run.

**B3d. Observables and instruments.**
- **Live client heap at the stall:**
  - `jcmd <pid> GC.class_histogram` (which forces a full GC) at 20 s and 40 s into the stall. Record the `Total` bytes and the bytes of `org.apache.hadoop.hbase.KeyValue`/`NoTagsKeyValue`/`SizeCachedKeyValue`, `[B` and `org.apache.hadoop.hbase.client.Result`.
  - `jcmd <pid> GC.heap_info` and `jstat -gc <pid> 1000` throughout, for used heap after GC.
- **Peak during the drain:** `jstat -gcold <pid> 500`, plus `jcmd GC.class_histogram` three times during the drain at about 1/4, 1/2 and 3/4 of the rows (read `DRAINING` and the row prints).
- **Process memory:** `grep VmRSS /proc/<pid>/status` every second. RSS is context only: it does not shrink after GC.
- **Not observable directly:** the instantaneous peak between samples. Use the reflected counter prints as a cross-check of when the cache was full.

**B3e. Procedure.**
1. Build, unpack and configure (B3a). `mkdir -p $RUN/{logs,pids,tmp,zk}`. Start HBase: `$HBASE_HOME/bin/start-hbase.sh`, then check with `jps` that `HMaster` is listed. Load the data (B3c).
2. Compile the probe:
   ```
   javac -cp "$($HBASE_HOME/bin/hbase classpath)" -d $RUN/probe PrefetchProbe.java
   ```
   The probe reads `-Dm=<bytes>`, `-Dasync=true|false` and `-Dscan=true|false`. It does `conf.setLong("hbase.client.scanner.max.result.size", m)` and `conf.setBoolean("hbase.client.scanner.async.prefetch", async)`, then creates the `Connection` and scans `pf`. Reflection on `cacheSizeInBytes` is guarded by `instanceof ClientAsyncPrefetchScanner`.
3. For each run (baseline, then 4 MiB, 16 MiB, 64 MiB, the Long.MAX control, the sync control at 64 MiB):
   ```
   java -Xmx2g -XX:+UseG1GC -Dm=$M -Dasync=… -Dscan=… -cp "$RUN/probe:$($HBASE_HOME/bin/hbase classpath)" PrefetchProbe > $RUN/probe-$TAG.log &
   ```
   Wait for `STALLED`, then take the histograms at about 20 s and 40 s, and run jstat and RSS sampling in the background. Run the drain samples after `DRAINING`, and stop the samplers after `DONE`. Run each value twice.
4. `$HBASE_HOME/bin/stop-hbase.sh`, then check with `jps` that no `HMaster`, `HRegionServer` or `PrefetchProbe` is left. Kill stray PIDs from `$RUN/pids`.

**B3f. Predictions.** Δ is the live heap after full GC at the stall minus the baseline run. The cache cells are KeyValues plus their byte[]s, so Δ should be about equal to the counter, plus small `Result`/queue overhead and the one row already handed out.

| M | Δ live heap at stall | Δ peak during drain | reflected counter |
|---|---|---|---|
| 4 MiB | about 4-9 MiB | < about 13 MiB | 4-8 MiB |
| 16 MiB | about 16-34 MiB | < about 50 MiB | 16-32 MiB |
| 64 MiB | about 64-135 MiB | < about 200 MiB | 64-128 MiB |
| Long.MAX (control) | about 450 MB (the whole table, ± overhead), well above every bounded run | about 450 MB | about 450 MB |
| sync, 64 MiB (control) | about 64-70 MiB (one load) | < about 135 MiB | n/a |

- Δ grows roughly linearly with M (ratio Δ/M about constant, between 1 and 3).
- A bounded run never approaches the Long.MAX control's Δ.

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| Δ in the predicted band, Δ/M roughly constant over 4-64 MiB, Long.MAX control far larger | Claim supported: the client heap held by the prefetch cache follows the key. |
| Δ at 64 MiB close to the Long.MAX control (about 450 MB), or Δ > 3M + one row + overhead | Claim refuted: the cap does not bound the retained heap. |
| Δ flat across M (the same for 4 and 64 MiB) while the counter changes | Refuted for the real resource: other heap (for example RPC buffers) dominates, and the counter does not reflect usage. |
| Counter within its band but Δ ≫ counter (for example 2-3× over) | The estimate undercounts real retention (for example shared response buffers). Usage is still proportional but the cap is loose. Report the ratio. |
| Long.MAX control does not exceed the 64 MiB run | The workload does not get past the cap at all. Not confirmed; enlarge the table. |
| Client OOM at bounded M | Refuted (or another consumer). Check the histogram classes. |

**B3h. Controls.**
- The baseline run (connection only) removes the fixed client footprint.
- The Long.MAX run is the same workload with no cap, so it shows usage moving where nothing binds.
- The sync run at the same M isolates the doubling done by `maxCacheSize = 2·M`.
- Forcing a full GC (`GC.class_histogram`) removes garbage from the readings.
- The one-region table and the default caching keep region ends and row counts from cutting loads short.
- Repeating each value twice shows variance.
- The server cap (100 MiB) is above every bounded M, so the server is not the binding limit.

**B4. Risks and cleanup.**
- **Disk:** about 1 GB of data, WAL and logs in `$RUN` plus about 3 GB of build output (`~/.m2` grows too). Keep everything on local disk; nothing goes in the shared tree.
- **Ports:** standalone HBase uses ZooKeeper 2181, master 16000/16010 and RS 16020/16030. Check that they are free first (`ss -ltnp`). If another person's HBase uses them on the host, move them (`hbase.zookeeper.property.clientPort`, `hbase.master.port`, `hbase.master.info.port`, `hbase.regionserver.port`, `hbase.regionserver.info.port`).
- **Memory:** the daemon uses 2 GB and the client up to 2 GB.
- **Unit tier:** the MiniCluster writes under `hbase-server/target/test-data` in the copied tree. Delete it with `rm -rf $RUN/src/hbase-server/target/test-data` after the run. Check with `jps` that no surefire JVM is left.
- **Cluster tier:** `stop-hbase.sh`, then `jps` (no HMaster, HRegionServer or probe), then `rm -rf $RUN/{root,wal,zk,tmp,logs,pids}` when done.

## C. Sources read

- `~/writeup-hbase/playbook-autonomous.md`
- `~/writeup-hbase/_TEMPLATE-autonomous.md`
- `hbase-client/src/main/java/org/apache/hadoop/hbase/client/ClientAsyncPrefetchScanner.java`
- `hbase-client/src/main/java/org/apache/hadoop/hbase/client/ClientScanner.java`
- `hbase-client/src/main/java/org/apache/hadoop/hbase/client/ClientSimpleScanner.java` (grep)
- `hbase-client/src/main/java/org/apache/hadoop/hbase/client/HTable.java`
- `hbase-client/src/main/java/org/apache/hadoop/hbase/client/ConnectionConfiguration.java`
- `hbase-client/src/main/java/org/apache/hadoop/hbase/client/ConnectionUtils.java`
- `hbase-client/src/main/java/org/apache/hadoop/hbase/client/Scan.java`
- `hbase-client/src/main/java/org/apache/hadoop/hbase/client/RawAsyncTableImpl.java` (grep)
- `hbase-client/src/main/java/org/apache/hadoop/hbase/client/AsyncTableResultScanner.java`
- `hbase-client/src/main/java/org/apache/hadoop/hbase/client/metrics/ScanMetrics.java` (grep)
- `hbase-client/src/main/java/org/apache/hadoop/hbase/shaded/protobuf/RequestConverter.java` (grep)
- `hbase-client/src/main/java/org/apache/hadoop/hbase/shaded/protobuf/ProtobufUtil.java` (grep)
- `hbase-common/src/main/java/org/apache/hadoop/hbase/HConstants.java`
- `hbase-common/src/main/java/org/apache/hadoop/hbase/KeyValue.java`
- `hbase-common/src/main/resources/hbase-default.xml`
- `hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RSRpcServices.java`
- `hbase-server/src/test/java/org/apache/hadoop/hbase/client/TestScannersFromClientSide.java`
- `hbase-server/src/test/java/org/apache/hadoop/hbase/client/TestGetScanPartialResult.java` (imports)
- `hbase-server/src/test/java/org/apache/hadoop/hbase/HBaseTestingUtility.java` (grep)
- `conf/hbase-env.sh` (grep)

## D. Stage-4 feedback

none yet

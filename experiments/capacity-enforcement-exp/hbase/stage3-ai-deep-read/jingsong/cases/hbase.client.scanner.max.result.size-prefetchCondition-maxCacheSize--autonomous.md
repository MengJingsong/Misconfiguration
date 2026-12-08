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

> **Amendment A1 (stage 4, 2026-12-08, before any reading) — B2a environment and build.** Runbook only; the claim,
> predictions and conclusions are unchanged. On the shared stage-4 nodes the filed steps are not allowed (`rsync` of
> `~/hbase-2.6.7` and `mvn … install`, which would overwrite the shared `~/.m2`). Instead: node `pc75`, run folder
> `R=/mydata/jingsong-s4-hbase/hbase.client.scanner.max.result.size-prefetchCondition-maxCacheSize-run1`; source copy
> made from the session node with `copy-source.sh pc75:$R/src` (rel/2.6.7 from the repository); JDK 8
> (`/usr/lib/jvm/java-8-openjdk-amd64`), Maven 3.6.3 **online**, HBase `2.6.7` artifacts already in `~/.m2` (built with
> `-Dhadoop.profile=3.0`); no `install`. The test class is the harness file `TestAsyncPrefetchCacheBound.java`, copied into
> `$R/src/hbase-server/src/test/java/org/apache/hadoop/hbase/client/` by `run-unit.sh`, which runs
> `mvn -B -pl hbase-server test -Dtest=TestAsyncPrefetchCacheBound -Dhadoop.profile=3.0 -DfailIfNoTests=false
> -Dsurefire.failIfNoSpecifiedTests=false -Dsurefire.Xmx=2200m` and copies `target/prefetch-readings.txt` and the
> surefire reports to `$R/unit/`. The surefire JVM options come from `hbase-surefire.argLine` (`pom.xml:739-743`,
> `-Xmx${surefire.Xmx}`, no GC flag → Parallel GC on JDK 8); the test prints them (`ENV` line). Results are read from
> the surefire counts and the readings file, not from Maven's exit code.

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

> **Amendment A2 (stage 4, 2026-12-08, before any reading) — B2b–B2e arms, instruments and procedure.** Runbook and
> instrument changes; the claim is unchanged.
> 1. **Default value added** (group A needs ≥ 3 values including the default): an arm `DEF` with no per-scan value on
>    `UTIL.getConnection()`, whose conf does not set the key (printed in the `CONF` line), so M = 2,097,152.
>    Arms, in run order: `PS64K`, `PS256K`, `PS1024K`, `PS4096K` (per-scan 64 KiB … 4 MiB), `DEF`, `KEY1M` (key = 1 MiB on a
>    copied `Configuration`, new `Connection`), `LONGMAX` (per-scan `Long.MAX_VALUE`), `SYNC1M` (sync scanner, per-scan 1 MiB).
> 2. **Readings, not early assertions.** Every arm runs; each writes one `ARM` line and one `THREADS` line to
>    `target/prefetch-readings.txt`; the bands of A3 are checked only after the last arm (`PASS`/`FAIL` lines and a
>    `SUMMARY`), and the test fails at the end if any band is missed. A filed assertion inside the loop would have
>    stopped the sweep at the first miss.
> 3. **Stall readings** (disallow evidence, B group): after the first `next()` the consumer sleeps 1 s, reads the counter,
>    the RPC count (`countOfRPCcalls`) and the listener's load count, sleeps 2 s more and reads them again with the
>    recount over `cs.cache`; "flat" means all three unchanged from 1 s to 3 s. At 3 s the test records the state and
>    the `ClientAsyncPrefetchScanner` frame of every live `*.asyncPrefetcher` thread (`awaitNotFull=true` when the frame
>    is `PrefetchRunnable.run` line 178, `notFull.await()`).
> 4. **Peak while draining** = max of the counter read in the prefetch listener (after each load) and after each
>    `next()`. Both read the counter after the prefetcher has released the lock, so the consumer may already have
>    polled a row: the reading can be below the true post-load value by a few rows, never above it (stated allowance:
>    peak readings are lower bounds of the true peak; no band below uses a lower bound on the peak).
> 5. **c measured per arm** from the first row (`calcEstimatedSize`), with `cVar` = rows whose estimate differs.
> 6. Sync control: "stall" is the recount of `cs.cache` after the first `next()`, and its peak is the largest
>    (cache recount + the row just returned) right after a reload, including the first load.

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

> **Amendment A3 (stage 4, 2026-12-08, before any reading) — exact unit bands.** The table above stays as the filed
> expectation; the verdict uses these bands, derived from source (A3 mechanism, re-checked 2026-12-08):
> - **c** = `KeyValue.heapSize()` of a client cell = align(`FIXED_OVERHEAD` = 12 + 4 + 2·4 + 8 = 32) +
>   align(16 + 1,055) = 32 + 1,072 = **1,104 B** (`KeyValue.java:78-81, 2235-2246`; client cells are `NoTagsKeyValue` with
>   their own array, offset 0: `KeyValueCodec.java:72-74`). Table T = 20,000 · c = 22,080,000 B.
> - **One RPC's batch in client units**, B ≤ B_max = 1.05·M + c: the server stops a response once its size progress
>   (data size 1,055 B/cell or heap size ≥ 1,087 B/cell, whichever reaches M first) reaches M, one cell after the limit
>   (`RSRpcServices.java:3376-3444`, `BETWEEN_CELLS` since the client handles partials), so a batch has at most
>   ⌈M/1,055⌉ rows ≤ (M/1,055 + 1) rows, and (M/1,055 + 1)·1,104 ≤ 1.0465·M + c. **The first response is not banded**
>   (lesson of order 3: it may be smaller than M); it only enters as one more batch ≤ B_max.
> - **Load size A:** `loadCache` adds batches until Σ ≥ M (`ClientScanner.java:440, 495-502, 548-551`), so
>   M ≤ A < M + B_max (unless the scan ends).
> - Per bounded arm (M ∈ {64 KiB, 256 KiB, 1 MiB, 4 MiB, default 2 MiB, key 1 MiB}):
>   `effM` = M exactly; `maxCacheSize` = 2·M exactly; **stall ∈ [M, 2M + B_max]** (the prefetcher parks only at
>   counter ≥ M, `ClientAsyncPrefetchScanner.java:159, 177-178`, and a load starts below M); **flat** from 1 s to 3 s
>   (counter, RPC count, loads); `recount` = stall exactly; **peak ≤ 2M + B_max** (= 3.05·M + c, "about 3M plus one
>   row"); rows = 20,000; c = 1,104 and cVar = 0.
> - **Scaling:** stall(4 MiB)/stall(64 KiB) ≥ 16 and peak(4 MiB)/peak(64 KiB) ≥ 16 (64× range; worst case inside the
>   bands is 21×).
> - **Control `LONGMAX`:** stall ≥ 0.9·T, > 4 × 4 MiB = 16,777,216, and > every bounded peak; rows = 20,000.
> - **Control `SYNC1M`:** rows = 20,000; its first-load size and its peak/async-peak ratio are **diagnostics** (no band:
>   they explain the doubling, which the claim does not need).
> - **Diagnostics only (no band):** loads, RPC count, the per-load values (`afterLoad`), `peak/M`.
> - **Noise allowance: none.** The counter and the recount are exact bookkeeping of `calcEstimatedSize` (no JVM or
>   sampling noise enters them); the only instrument error is the peak under-read of A2.4, which can only lower a
>   peak reading.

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

> **Amendment A4 (stage 4, 2026-12-08, before any reading) — unit verdict rows.** The meanings above are kept; the
> verdict is the **first** row below that matches (bands of A3):
>
> | Row | Readings | Verdict |
> |---|---|---|
> | U-I | the test errors before the `SUMMARY` line, or any arm has rows ≠ 20,000, c ≠ 1,104 or cVar ≠ 0, or `recount` ≠ stall | **Invalid** (instrument or run fault) |
> | U-W | `maxCacheSize` ≠ 2·M or `effM` ≠ the arm's M (key / default wiring) | **Not confirmed** (trace wrong; back to stage 3) |
> | U-N1 | `LONGMAX` stall ≤ 16,777,216 or < 0.9·T | **Not confirmed** (workload cannot pass the cap) |
> | U-R1 | any bounded stall or peak > 2M + B_max, or a bounded arm not flat with stall ≥ M (the prefetcher keeps loading past the check) | **Refuted — does not cap** |
> | U-R2 | stall(4 MiB)/stall(64 KiB) < 2 or peak ratio < 2 (flat across M) | **Refuted — M does not govern the cache** |
> | U-C | every A3 band holds (all six bounded arms, scaling ≥ 16, `LONGMAX`) | **Confirmed — caps** |
> | U-P | anything else (e.g. a stall < M with rows left, scaling between 2 and 16, the prefetch thread not seen in `notFull.await` while flat) | **Partial** (does not settle, tier rule) |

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

> **Amendment A5 (stage 4, 2026-12-08, before any reading) — B3a/B3c environment, build and load.** Runbook only.
> - **No build:** use the node's built distribution: `cp -a /mydata/jingsong-s4-hbase/hbase-2.6.7 $R/hbase`
>   (`HBASE_HOME=$R/hbase`; environment.md §4). `RUN` above = `R` of A1.
> - **Conf:** `$R/conf` = the shipped `conf/` with `hbase.tmp.dir` = `$R/tmp` (rootdir and ZooKeeper data follow it;
>   the shipped file already sets `hbase.cluster.distributed=false` and `hbase.unsafe.stream.capability.enforce=false`);
>   `hbase-env.sh` is left as shipped and `HBASE_HEAPSIZE=2g`, `HBASE_CONF_DIR`, `HBASE_LOG_DIR=$R/logs/hbase`,
>   `HBASE_PID_DIR=$R/pids` are exported by `run-cluster.sh` (same effect as the filed `hbase-env.sh` lines). The key is
>   never written to the conf dir; the probe sets it on its own `Configuration`. Default ports (checked free first).
> - **One region needs a split policy:** the filed premise "the default max file size is 10 GB" is wrong for a table's
>   first region: the default `SteppingSplitPolicy` (`hbase-default.xml:365`) splits a table's only region at
>   2 × the flush size = 256 MiB (`SteppingSplitPolicy.getSizeToCheck`), below the ≈ 430 MB loaded. The load is therefore
>   `hbase pe --nomapred --oneCon=true --valueSize=1024 --rows=400000 --table=pf
>   --splitPolicy=org.apache.hadoop.hbase.regionserver.DisabledRegionSplitPolicy sequentialWrite 1`, then `flush` and
>   `major_compact` and a wait for `compaction_state` = `NONE`; the run stops if `pf` has ≠ 1 region on disk.
> - Cell layout of the PE table: row 26 B, family `info0`, qualifier `0`, value 1,024 B → KeyValue length
>   L = 8 + (2 + 26 + 1 + 5 + 1 + 8 + 1) + 1,024 = 1,076 B; client c = 32 + align(16 + 1,076) = **1,128 B**; the cell's
>   own `byte[]` is c − 32 = 1,096 B; table = 400,000 · c = 451,200,000 B in client units.
> - **Client:** `PrefetchProbe` (harness) compiled and run against `$($HBASE_HOME/bin/hbase classpath)` plus
>   `$HBASE_HOME/lib/client-facing-thirdparty/*` (order-1/3 lesson: `hbase classpath` lacks a log4j binding),
>   `java -Xmx2g -XX:+UseG1GC` as filed.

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

> **Amendment A6 (stage 4, 2026-12-08, before any reading) — B3b/B3d/B3e arms, probe and sampling.** Runbook and
> instrument changes; the claim is unchanged.
> 1. **Default added:** arm `def` with the key absent (M = 2 MiB). Runs, in this fixed order: `noscan` (the filed
>    baseline run: connects, warms up, no scan), `c16m-a`, `c4m-a`, `def-a`, `c64m-a`, `sync64m`, `uncapped`
>    (M = 9223372036854775807), `c4m-b`, `c64m-b`, `def-b`, `c16m-b` — each bounded value twice, as filed.
> 2. **Baseline in the same JVM** (order-2/3 lesson; a separate baseline JVM differs in class loading): the probe
>    connects, opens `pf`, runs a warm-up sync scan of one row (closed), prints `PHASE BASELINE` and waits 20 s; the
>    BASELINE histogram is taken 2 s in. Δ is always a histogram minus this run's own BASELINE histogram.
> 3. **Stall 45 s, not 60 s:** a 60 s stall equals the scanner lease (`hbase.client.scanner.timeout.period` = 60,000 ms,
>    `hbase-default.xml:600-602`), so the server would expire the scanner during the stall. Stall histograms at 15 s and
>    30 s after `PHASE STALLED`; the probe prints the reflected counter, recount, cached rows and RPC count at 1 s
>    (`STALL1`) and every 5 s up to 46 s, and the prefetch thread's state at the end of the stall (`THREADS`).
> 4. **Drain:** `PHASE DRAINING`, then `next()` with a 1 ms sleep every 100 rows, a `ROWS` line every 10,000 rows;
>    drain histograms when `ROWS 100000`, `ROWS 200000` and `ROWS 300000` appear (≈ 1/4, 1/2, 3/4).
> 5. **END:** after `DONE` the scanner is closed and dropped, `PHASE END`, histogram 2 s in. **Drift** = END [B −
>    BASELINE [B; a run with drift < −2 MiB is repeated once at the end (order-3 rule).
> 6. Every histogram is `jcmd GC.run` + `GC.run_finalization` + `GC.class_histogram` (order-3 A10). jcmd/jstat from
>    `/usr/lib/jvm/java-8-openjdk-amd64/bin`. `jstat -gc <pid> 1000` and `VmRSS` every ≈ 0.5 s for the whole run (context).
> 7. The probe reads `maxScannerResultSize` (effective M), `maxCacheSize`, `cacheSizeInBytes` and `cache` by reflection
>    (`instanceof`-guarded), measures c on the first row and counts rows with another c (`CVAR`).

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

> **Amendment A7 (stage 4, 2026-12-08, before any reading) — exact cluster bands, every retained copy counted.** The
> filed table compares Δ live heap with the counter "plus small overhead"; source shows a second copy of about M on
> the measured path, so the verdict uses these bands instead:
> - **Copies of the scanned bytes on the client while stalled** (traced 2026-12-08):
>   (1) the queued `Result`s: per row one `byte[]` of c − 32 = 1,096 B (the cell's own array, `KeyValueCodec.java:72-74`),
>   a `NoTagsKeyValue`, a `Cell[1]`, a `Result` and a `LinkedBlockingQueue$Node` (non-array objects, not banded);
>   (2) **the last response's cell block**: `RpcConnection.java:388-390` reads it into `new byte[size]` and wraps it in
>   the decoder set on the call's controller; `ScannerCallable` reuses one controller per region and resets it only at
>   the start of the next call (`RegionServerCallable.java:113-117`), so while the prefetcher is parked the last batch's
>   block (Σ(L + 4) over its rows) stays reachable: 0 ≤ block ≤ (M/1,076 + 1)·1,080 ≤ **1.004·M + c**;
>   (3) the open-scanner response's block is released by the next call's reset (not counted);
>   (4) Netty buffers are direct (off-heap) and not in the heap histogram; `scanResultCache` holds nothing for
>   one-cell rows; the row already returned is one row.
> - **Per bounded run** (M ∈ {2 MiB default, 4, 16, 64 MiB}; B_max = 1.05·M + c as in A3):
>   `KEY` as set; reflected `effM` = M and `maxCacheSize` = 2·M exactly; reflected counter X at `STALL1` ∈ [M, 2M + B_max]
>   and n = X / c exactly (CVAR 0); **flat**: X, cached rows and the RPC count unchanged from `STALL1` to `STALL46`;
>   **Δ[B at each stall histogram ∈ [n·1,096 − tol, n·1,096 + 1.004·M + c + tol]**;
>   **Δ[B at each drain histogram ≤ (2M + B_max)/c · 1,096 + 1.004·M + c + tol**; rows = 400,000.
> - **Allowance** tol = 1 MiB + 2 % of the band's upper value, for JVM and instrument noise (class-histogram rounding,
>   metrics/RPC objects created by the scan, TLAB and finalization residue; order 3 measured +8 KB drift with the A6.6
>   histogram routine, order 2 an 18 MB early-baseline residue that the warm-up of A6.2 removes).
> - **Scaling:** n(64 MiB)/n(4 MiB) ∈ [4, 64] and Δ[B_stall(64)/Δ[B_stall(4) ≥ 4 in each repeat pair (16× expected).
> - **Uncapped control:** n = 400,000 at the stall; Δ[B_stall ≥ 0.9 · 400,000 · 1,096 = 394,560,000 B and
>   > 1.5 × the largest bounded Δ[B_stall.
> - **Sync control (64 MiB):** rows = 400,000; its stall recount and Δ[B are **diagnostics** (no band).
> - **`noscan`:** drift only (context). Total live heap Δ and the KeyValue count are reported, not banded.
> - **Validity:** pf has one region; HBase up through all runs; drift ≥ −2 MiB (after one repeat); no `ERROR`/exception
>   in a probe; `C_PER_ROW 1128 CVAR 0`.

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| Δ in the predicted band, Δ/M roughly constant over 4-64 MiB, Long.MAX control far larger | Claim supported: the client heap held by the prefetch cache follows the key. |
| Δ at 64 MiB close to the Long.MAX control (about 450 MB), or Δ > 3M + one row + overhead | Claim refuted: the cap does not bound the retained heap. |
| Δ flat across M (the same for 4 and 64 MiB) while the counter changes | Refuted for the real resource: other heap (for example RPC buffers) dominates, and the counter does not reflect usage. |
| Counter within its band but Δ ≫ counter (for example 2-3× over) | The estimate undercounts real retention (for example shared response buffers). Usage is still proportional but the cap is loose. Report the ratio. |
| Long.MAX control does not exceed the 64 MiB run | The workload does not get past the cap at all. Not confirmed; enlarge the table. |
| Client OOM at bounded M | Refuted (or another consumer). Check the histogram classes. |

> **Amendment A8 (stage 4, 2026-12-08, before any reading) — cluster verdict rows.** The meanings above are kept
> (the row "Counter within its band but Δ ≫ counter" now means Δ[B above its A7 upper band, since A7 counts the
> retained cell block); the verdict is the **first** row below that matches:
>
> | Row | Readings | Verdict |
> |---|---|---|
> | C-I | a validity condition of A7 fails | **Invalid** |
> | C-W | `effM` ≠ M or `maxCacheSize` ≠ 2·M in a bounded run, or the key run's `KEY` ≠ the value set | **Not confirmed** (wiring) |
> | C-N1 | uncapped n < 360,000 or its Δ[B_stall ≤ 1.5 × the largest bounded Δ[B_stall | **Not confirmed** (workload does not pass the cap) |
> | C-R1 | any bounded X > 2M + B_max; or a bounded Δ[B (stall or drain) > 2 × its A7 upper value; or at M ≤ 16 MiB Δ[B_stall ≥ 0.5 × the uncapped Δ[B_stall; or a bounded run not flat (counter or RPCs rise while X ≥ M); or a client OOM at bounded M | **Refuted — does not cap** |
> | C-R2 | n(64)/n(4) < 2 or Δ[B_stall(64)/Δ[B_stall(4) < 2 | **Refuted — M does not govern the held heap** |
> | C-C | every A7 band holds in every bounded run, scaling and the uncapped control hold | **Confirmed — caps** |
> | C-P | anything else (e.g. a Δ[B outside its band by less than C-R1's threshold) | **Partial** (does not settle) |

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

**2026-12-08 (stage 4, Jingsong's HBase share, queue order 6, node `pc75`).** Results:
[`experiments/capacity-enforcement-exp/hbase/stage4-runtime-verification/jingsong/results/hbase.client.scanner.max.result.size-prefetchCondition-maxCacheSize--autonomous.md`](../../../stage4-runtime-verification/jingsong/results/hbase.client.scanner.max.result.size-prefetchCondition-maxCacheSize--autonomous.md).
Audit amendments A1–A8 (dated 2026-12-08, above), frozen sha256
`093413ca2f779045a3e9c10e8494806d6a430e02479bc4e24d67d5f56317628a` (before any reading); no runbook defect after the freeze.

- **Unit tier (B2 + A1–A4): Confirmed — caps** (row U-C). `maxCacheSize` = 2·M exactly in all six bounded arms
  (64 KiB … 4 MiB per scan, default 2 MiB, key 1 MiB); the prefetcher parked in `notFull.await()` (line 178) with the
  counter flat for 2 s at 1.04–2.00·M (stall) and peaks 1.996–2.008·M while draining; stall and peak scale 33× and 64×
  over the 64× range of M; the uncapped control cached the whole table (22,078,896 B); 39/39 band checks pass.
- **Cluster tier (B3 + A5–A8): Confirmed — caps** (row C-C). Standalone HBase, 400,000 × 1 KiB rows in one region,
  client JVM per run: the held `byte[]` at the stall is the queue's arrays plus one response cell block
  (residual 0.9695·M in every run, as A7 traced) — 4.2 MB at 2 MiB, 8.3 MB at 4 MiB, 32.9 MB at 16 MiB, 131.2 MB at
  64 MiB (n ratio 64/4 MiB = 15.5) against 438.4 MB for the uncapped scan; the two repeats are byte-identical;
  137/137 checks pass.
- **Effect on the constraint: caps. Outcome class: true positive** (estimate `positive`, both tiers settle and agree).
- **Retained copy beyond the counter** (the filed B3f would have missed it): while the prefetcher is parked, the last
  scan response's cell block stays referenced by the region's reused `ScannerCallable` controller until the next call
  resets it (`RpcConnection.java:388-390`, `RegionServerCallable.java:113-117`), ≈ 0.97·M of `byte[]`. Real held heap
  per scanner at the stall ≈ 1.085·X + 0.97·M (≈ 2.07·M at X ≈ M), up to ≈ 3.2·M at a post-load peak.
- **Not in the trace:** the first scan response of every scan is ≈ 128 KiB (122–124 one-KiB rows; 13 ten-KiB rows in
  order 3) whatever M, and `loadCache` stops after it (the first load and the sync scanner's first `next()` hold only
  those rows). Cause not traced; it only lowers usage.
- Filed premise corrected before the run (A5): a table's only region splits at 256 MiB under the default
  `SteppingSplitPolicy`, not at 10 GB; the cluster load used `DisabledRegionSplitPolicy`. The 60 s stall equalled the
  scanner lease and was shortened to 45 s (A6).

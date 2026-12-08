# hbase.client.scanner.max.result.size — verification solution  <!-- file: cases/hbase.client.scanner.max.result.size-onNext-maxCacheSize--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | given: [`AsyncTableResultScanner.java:68`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-client/src/main/java/org/apache/hadoop/hbase/client/AsyncTableResultScanner.java#L68) (constructor assignment `this.maxCacheSize = maxCacheSize;`, not an if statement). Main enforcement point used for naming: the check in `onNext`, [`AsyncTableResultScanner.java:106`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-client/src/main/java/org/apache/hadoop/hbase/client/AsyncTableResultScanner.java#L106) `if (cacheSize >= maxCacheSize)`; limit-side operand `maxCacheSize` |
| Pinned source | `rel/2.6.7` |
| Session / date | autonomous stage-3 agent, 2026-12-07 |
| Estimate | `positive` — the per-scanner client-side prefetch cache of an `AsyncTable` scanner is suspended (no further scan RPC is sent) once its estimated heap size reaches `2 × hbase.client.scanner.max.result.size`, and every batch that can land before the suspension is itself bounded by the same key on the RegionServer, so the cache stays below about `3 × max.result.size` (rows not larger than the limit). |
| Ground | — |

> **Stage-4 audit (2026-12-07, autonomous stage-4 worker, node `pc99`).** Amendments A1–A8 below are dated and sit
> before the text they change (A1 → B2a, A2 → B2b–B2e, A3/A4 → B2f/B2g, A5/A6 → B3a–B3e, A7/A8 → B3f/B3g). B1, the
> Estimate and section A are unchanged. Results: see section D.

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

> **Amendment A1 (stage 4 audit, 2026-12-07; replaces the B2a build and run lines).** Node `pc99`, run folder
> `R=/mydata/jingsong-s4-hbase/hbase.client.scanner.max.result.size-onNext-maxCacheSize-run1` (local disk). Source copy made
> with `experiments/capacity-enforcement-exp/hbase/stage4-runtime-verification/jingsong/copy-source.sh pc99:$R/src` (not `rsync ~/hbase-2.6.7`).
> **No `mvn install`** from the copy: the HBase `2.6.7` artifacts (with test-jars) are in `~/.m2` from the node build
> (environment.md §3). The test file is copied from the harness to
> `$R/src/hbase-server/src/test/java/org/apache/hadoop/hbase/client/TestAsyncScanCacheCap.java` and run with Maven online:
> `cd $R/src && mvn -B -pl hbase-server test -Dtest=TestAsyncScanCacheCap -Dhadoop.profile=3.0 -DfailIfNoTests=false
> -Dsurefire.failIfNoSpecifiedTests=false -Dsurefire.Xmx=2200m` (script `run-unit.sh`, `JAVA_HOME` = JDK 8, `hadoop` off
> `PATH`). The class is `@Tag(MediumTests.TAG)`, so it runs in surefire's second execution; surefire JVM options come
> from `hbase-surefire.argLine` (`pom.xml:739-743`: `-enableassertions -Xmx${surefire.Xmx} -Xms1000m`, no GC flag). The
> test prints an `ENV` line (max heap, collector names, JVM arguments) to confirm them from inside the JVM. Pass/fail is
> read from the surefire report counts (Tests run / Failures / Errors), not Maven's exit code. Readings go to
> `hbase-server/target/scancap-readings.txt` and are copied to `$R/unit/`.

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

> **Amendment A2 (stage 4 audit, 2026-12-07; makes B2b–B2e exact).**
>
> - **Arms and order** (one new `AsyncConnection` per arm, on `new Configuration(TEST_UTIL.getConfiguration())`):
>   K256 (key 262144), K1M (key 1048576), DEF (key not set: `hbase-default.xml` 2097152 applies), K4M (key 4194304),
>   PS1M (key not set, `Scan#setMaxResultSize(1048576)`). Effective M per arm = the per-scan value if set, else the key.
>   Each arm runs (i) the **getScanner** variant (B2e 2a–2d) and then (ii) the **subclass** variant (B2e 2e) on its own new
>   connection with the same configuration.
> - **Wait for suspension:** poll `isSuspended()` every 10 ms for up to 30 s (no assertion: a scanner that never
>   suspends is a reading, `suspended=false`). Record at suspension (t1) and again after `Thread.sleep(2000)` (t2):
>   `maxCacheSize` and `cacheSize` (reflection, inside `synchronized (scanner)`), `countOfRPCcalls`, and in the subclass
>   variant the `onNext` count.
> - **Drain:** `next()` until `null`, `Thread.sleep(1)` after every 50th row; after each `next()` read `cacheSize` under
>   `synchronized (scanner)` and keep the maximum (`peakDrainSampled`). Count rows; check every row's
>   `calcEstimatedSize` equals c (`cVar` = number of rows that differ).
> - **Subclass variant:** `new AsyncTableResultScanner(TABLE, scan, 2·M)` overriding `onNext` to record the batch size
>   Σ `calcEstimatedSize(results)` before `super.onNext` and `cacheSize` after it; passed to
>   `conn.getTable(TABLE).scan(scan, scanner)`. `peakOnNext` = maximum `cacheSize` after any `onNext` (the true peak).
> - **c (per-row estimate)** is measured, not assumed: the `calcEstimatedSize` of every returned row. Source arithmetic
>   for the unit rows (key 20 B, KeyValue array 10,268 B, `ClassSize` with compressed oops: `align(FIXED_OVERHEAD)` = 32,
>   `align(16 + 10,268)` = 10,288) gives **c = 10,320 B**; the bands below are written in c and M, so they hold for the
>   measured c.
> - **Positive control (B2e 3):** on a default connection, `scan(new Scan(), consumer)` with a consumer that keeps every
>   result in a list and never suspends, completion awaited ≤ 120 s; then `scanAll(new Scan()).get()`. Record rows and
>   Σ `calcEstimatedSize`.
> - **Large-row probe (B2e 4):** table `capt_big`, one row `r0`, 64 cells `cf:q00…q63` of 102,400 B, flushed; connection
>   key 262144; subclass variant (maxCacheSize 524,288) with `new Scan()` and with `new Scan().setAllowPartialResults(true)`;
>   record `peakOnNext`, batches and onNext count, drained fully.
> - **Output lines** (`scancap-readings.txt`): `ENV`, `SERVERKEY` (the server's `hbase.server.scanner.max.result.size`),
>   one `ARM` line per arm and variant, one `BATCHES` line per subclass arm, `CONTROL` lines, `LARGE` lines.
> - B2e 6's `jps` check is done by the run script after Maven exits (`ps -eo user,pid,comm`, no java left).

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

> **Amendment A3 (stage 4 audit, 2026-12-07; exact bands for B2f, before any reading).** Counted on the measured path
> (`cacheSize` is the code's own sum of `cell.heapSize()` over queued results, `AsyncTableResultScanner.java:72-75`; the
> unit tier measures only this operand, not heap, so no JVM copy enters it). The batch that crosses 2M is added whole
> (`:102-104`) before the check (`:106`), and each server batch stops at the first cell that brings its data size or
> cell heap size to ≥ M (`ScannerContext.java:399-403`, `RSRpcServices.java:3437-3444`), so a batch is between M and
> M + one cell by the server's measure. **Allowance 2 %** for the server/client size-accounting difference (server cells
> from HFile blocks count `length` without an array header, client cells count a whole array, ≈ 0.5 %; doubled and
> rounded up). No JVM noise applies (the reading is an exact counter). For each arm with effective M and measured c:
>
> | Observable | Band |
> |---|---|
> | `maxCacheSize` | exactly 2M (PS1M: 2,097,152) |
> | `suspended` at t1 | true (within 30 s) |
> | `cacheSize` at t1 (x1) | 2M ≤ x1 ≤ 1.02·(3M + c); rows queued = x1 / c, an integer |
> | t1 → t2 (2 s) | `cacheSize`, `countOfRPCcalls` and (subclass) `onNext` count unchanged |
> | `peakDrainSampled`, `peakOnNext` | ≤ 1.02·(3M + c) |
> | each subclass batch except the scan's last | 0.98·M ≤ batch ≤ 1.02·(M + c) |
> | rows returned | 6,400 in every arm; `cVar` = 0 |
>
> With c = 10,320: K256 x1 ∈ [524,288, 812,687] (51–78 rows); K1M [2,097,152, 3,219,169] (204–311); DEF
> [4,194,304, 6,427,812] (407–622); K4M [8,388,608, 12,845,097] (813–1,244); PS1M as K1M. Scaling: x1(K4M) / x1(K256) ≥ 8.
> Positive control: rows 6,400 and Σ = 6,400·c exactly (66,048,000 B at c = 10,320) in both the consumer and `scanAll`.
> Large-row probe (c_big = `heapSize` of one 102,400-B cell): default scan `peakOnNext` = 64·c_big ≈ 6.56 MB (band
> [6.4 MB, 6.7 MB], ≥ 8 × 3M), delivered in one `onNext`; `setAllowPartialResults(true)` `peakOnNext` ≤ 1.02·(3M + c_big)
> ≈ 906,700 B.
>
> **Amendment A4 (stage 4 audit, 2026-12-07; verdict words for B2g, checked in this order; the first row that matches
> is the verdict).**
>
> | Row | Observation | Verdict (effect) |
> |---|---|---|
> | U-I | the test class errors before the readings are complete, or `cVar` ≠ 0, or rows ≠ 6,400 in an arm that completed | **Invalid** (undetermined): fix and rerun |
> | U-N1 | positive control below 0.9 × 6,400·c, or rows ≠ 6,400 there | **Not confirmed** (undetermined): workload broken |
> | U-R1 | in any key arm (K256, K1M, DEF, K4M): never suspends, or `cacheSize`/RPC count/onNext rises during the 2 s wait, or a peak ≥ min(10·(3M + c), 0.5 × 6,400·c) | **Refuted — does not cap** |
> | U-R2 | `maxCacheSize` not 2M in a key arm, or x1(K4M) / x1(K256) < 2 | **Refuted — does not cap** (the key does not govern the limit) |
> | U-C | all bands of A3 met in the four key arms | **Confirmed — caps** |
> | U-P | every key arm suspends at 2M and stays flat and scaling holds (≥ 8), but a peak or batch misses its A3 band by less than the U-R1 threshold | **Partial — caps (bound wrong)**: does not settle (tier rule) |
>
> PS1M (per-scan override), and the large-row probe and its partial-results variant, are recorded as notes and do not
> change the verdict: B1 is about the key and excludes rows larger than the limit ("plus one row"). A PS1M arm that
> differs from K1M, a large-row default scan that stays within 3M + c, or a partial-results variant that overshoots
> its band are filed as findings against A3's bypass trace.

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

> **Amendment A5 (stage 4 audit, 2026-12-07; replaces B3a's build and daemon lines).** No rebuild: copy the node's built
> distribution, `cp -a /mydata/jingsong-s4-hbase/hbase-2.6.7 $R/hbase` (environment.md §4; `$R` as in A1), conf at
> `$R/conf` (copy of `$R/hbase/conf`, `hbase.tmp.dir` = `$R/tmp`, so the rootdir and ZooKeeper data follow it),
> `HBASE_CONF_DIR=$R/conf HBASE_LOG_DIR=$R/logs/hbase HBASE_PID_DIR=$R/pids`, **`HBASE_HEAPSIZE=2G` set explicitly** (the
> shipped default is 30 GiB per JVM), standalone mode (`hbase.cluster.distributed=false`, as shipped) started with
> `$R/hbase/bin/start-hbase.sh` (standalone starts only the master JVM, no ssh) and stopped with `stop-hbase.sh`; ports
> 2181/16000/16010/16020/16030 checked free first (`ss -ltn`). Client conf dirs: `$R/client-conf` (copy of `$R/conf` plus
> the two `logger.atrs.*` lines) for every run, and **`$R/client-conf-4m`** (the same plus
> `hbase.client.scanner.max.result.size` = 4194304 in its `hbase-site.xml`) used **only** by the file-set run, so the
> file value cannot leak into the other runs. The probe JVM: `java -Xms512m -Xmx512m -XX:+UseParallelGC
> -Dlog4j2.configurationFile=<client conf>/log4j2.properties -cp "<client conf>:$($R/hbase/bin/hbase classpath):$R/probe"`;
> the probe prints `DEBUGENABLED` (whether the `AsyncTableResultScanner` logger is at DEBUG) so the instrument is checked in
> every run. Probe compiled with the JDK 8 `javac`. All of it is in `run-cluster.sh`.
>
> **Amendment A6 (stage 4 audit, 2026-12-07; probe and procedure, B3b–B3e).** The probe (`harness/ScanCapProbe.java`) is
> the B3a program with these changes: (1) a **warm-up** `scanAll(new Scan().setLimit(1))` before `PHASE BASELINE`, so the
> region location, the RPC connection to the RegionServer and the scan classes exist before the baseline (order-2
> lesson: a baseline taken right after connection set-up carries start-up objects); (2) modes `capped <M>` (M > 0 set on
> the `Configuration`; `-1` = take it from the client conf dir), `perscan <M>`, `uncapped`; (3) after the drain it prints
> `C_PER_ROW` (Σ `cell.heapSize()` of the first row) and `CVAR` (rows whose size differs), closes the scanner, drops every
> reference and enters **`PHASE END`** (20 s); `uncapped` prints `SUMHEAP` (Σ heapSize of all rows) during `HOLDING`, then
> drops the list and enters `PHASE END`. Histograms (`jcmd <pid> GC.class_histogram`, full GC, live objects) 2 s after
> `PHASE BASELINE`, after `PHASE STALLED`/`HOLDING` and after `PHASE END`; `jstat -gc <pid> 1000 10` right after the stall
> histogram. **Runs, in this fixed (shuffled) order:** 1 capped 16 MiB (a), 2 capped 1 MiB (a), 3 default (a; `capped -1`,
> key absent), 4 capped 4 MiB (a), 5 uncapped, 6 file-set 4 MiB (`capped -1` with `client-conf-4m`), 7 capped 1 MiB (b),
> 8 perscan 4 MiB, 9 capped 16 MiB (b), 10 capped 4 MiB (b), 11 default (b). Each run is a new client JVM; the HBase
> daemon is not restarted. A run whose drift check (A7) fails is repeated once at the end (`-r` suffix).
> Load (B3c) unchanged: `hbase pe --nomapred --rows=10000 --valueSize=10240 sequentialWrite 1`, then `flush 'TestTable'`
> via `hbase shell -n`; the run script checks the table has one region.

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

> **Amendment A7 (stage 4 audit, 2026-12-07; exact B3f bands, before any reading).** Per row on the client (B3c key
> 44 B, KeyValue array 10,292 B): c = 32 + align(16 + 10,292) = **10,344 B**, of which the `byte[]` is a = c − 32 =
> 10,312 B; c is checked by `C_PER_ROW`/`CVAR`. **Retained copies counted in the source** for the stall histogram:
> (1) the queued results: n KeyValues, n·a bytes of `[B` (= X·a/c), plus `Result`/`Cell[]` objects (not `[B`);
> (2) **the last scan response's cell block**: the client reads each response's cell block into one new `byte[]`
> (`RpcConnection.java:383-390`) and builds the cells from a `ByteArrayInputStream` over it
> (`CellBlockBuilder.java:249`); the decoder stays in the controller's `cellScanner` (`HBaseRpcControllerImpl.java:75`,
> set by `AbstractRpcClient.java:404`), and the scan caller keeps **one controller for the whole scan**
> (`AsyncScanSingleRegionRpcRetryingCaller.java:118`) that is reset only by the next scan or lease RPC (`:382` close, `:605` next, `:630` lease renewal,
> `HBaseRpcControllerImpl.java:143-145`). While suspended no RPC is sent before the lease renewal at
> `scannerLeaseTimeoutPeriod/2` = 30 s, so at the stall histogram (~12 s) the triggering batch's cell block
> (rows × (4 + 10,292) B ≈ M to M + one cell) is held **in addition** to its decoded copies; (3) possibly the open-scanner
> response's cell block (the first batch, ≈ M), held by the open call's controller in `OpenScannerResponse`
> (`AsyncClientScanner.java:149-168`, `:195`) if that future chain stays reachable (not settled from source).
> So L = retained cell blocks ∈ [0.97·M, 2.04·M + 2c]. **Allowance A = 2 MiB + 0.02·(X + M)** for live arrays unrelated
> to the scan created between the histograms (after the warm-up: logging, metrics, location cache) and accounting
> differences; why 2 MiB: live-only histograms after a forced full GC remove garbage, the warm-up removes connection
> set-up, and what remains is small but not zero. For each capped run with effective M:
>
> | Observable | Band |
> |---|---|
> | DEBUG `maxCacheSize` Y (first line) | exactly 2M |
> | DEBUG `cacheSize` X (first line) | 2M ≤ X ≤ 1.02·(3M + c) |
> | KeyValue instances, stall − baseline (n) | X/c − 5 ≤ n ≤ X/c + 20 (classes matching `org.apache.hadoop.hbase.*KeyValue`) |
> | Δ`[B` = stall − baseline | X·a/c + 0.97·M − A ≤ Δ ≤ X·a/c + 2.04·M + 2c + A |
> | drift: `[B` end − baseline | ≥ −2 MiB (else the run is repeated once; a second failure makes it invalid) |
> | `RPCS_AFTER_STALL − RPCS_AT_STALL` | ≤ 1 |
> | old gen (`jstat` OU) during the stall | max − min ≤ 1,024 KB |
> | `ROWS` | 10,000; `CVAR` 0 |
>
> M = 1 MiB: Y 2,097,152, X ∈ [2,097,152, 3,219,193], n ≈ 203–311; default: Y 4,194,304, X ∈ [4,194,304, 6,427,836];
> 4 MiB (capped, file-set, perscan): Y 8,388,608, X ∈ [8,388,608, 12,845,121]; 16 MiB: Y 33,554,432,
> X ∈ [33,554,432, 51,348,832], n ≈ 3,244–4,964. Scaling: n(16 MiB) / n(1 MiB) ∈ [10, 25] in each repeat pair.
> Uncapped: no DEBUG `stop prefetching` line, n ∈ [9,990, 10,020], Δ`[B` ≥ 90 MB (≈ 10,000·a = 103.1 MB), `SUMHEAP` =
> 10,000·c. This replaces the "Δ ≈ X ± 1 MB" column of B3f (it left out copies (2) and (3)) and the Δ-ratio line
> (replaced by the exact n ratio).
>
> **Amendment A8 (stage 4 audit, 2026-12-07; verdict words for B3g, checked in this order).**
>
> | Row | Observation | Verdict (effect) |
> |---|---|---|
> | C-I | a probe fails, `ROWS` ≠ 10,000, `CVAR` ≠ 0, `DEBUGENABLED` false, the `KEY` line wrong for its run, the table has > 1 region, or a drift check fails twice | **Invalid** (undetermined) |
> | C-F | file-set run's Y ≠ 8,388,608 while capped 4 MiB is right | **Invalid**: classpath defect, fix and rerun |
> | C-N1 | uncapped control: n < 9,990 or Δ`[B` < 90 MB | **Not confirmed** (undetermined): instrument/workload cannot show retention |
> | C-R1 | in a run with M ≤ 4 MiB: Δ`[B` ≥ 0.8 × the uncapped Δ, or n ≥ 0.8 × 10,000; or in any capped run the old gen grows > 10 MB or the RPC count rises by ≥ 3 during the stall | **Refuted — does not cap** (the cap does not hold the real heap) |
> | C-R2 | n(16 MiB) / n(1 MiB) < 3, or Y equal for 1 MiB and 16 MiB | **Refuted — does not cap** (the key does not govern usage) |
> | C-C | every capped, default, file-set and perscan run meets all A7 bands, and the uncapped control meets its band | **Confirmed — caps** |
> | C-P | Y, X and n in band and scaling holds in every run, but some Δ`[B` above its band (more real heap than the estimate and the counted copies) or below it | **Partial — caps** (estimate or copy count wrong): does not settle (tier rule) |
> | C-N2 | any other mix | **Not confirmed** (undetermined) |

> **Amendment A9 (runbook defect 1, 2026-12-07 21:41 MST, after the first cluster attempt; predictions, bands and
> conclusions unchanged).** `$R/hbase/bin/hbase classpath` gives the **shaded client** classpath
> (`lib/shaded-clients/hbase-shaded-client-2.6.7.jar` plus `slf4j-api`, no SLF4J binding), so in the first attempt the probe
> logged nothing (`SLF4J: Defaulting to no-operation (NOP) logger`, `DEBUGENABLED false`) and the B3d DEBUG observable did
> not exist. Fix: the probe classpath is `<client conf>:$($R/hbase/bin/hbase classpath):$R/hbase/lib/client-facing-thirdparty/*:$R/probe`
> (adds `log4j-api`, `log4j-core`, `log4j-slf4j-impl` 2.25.4, as `bin/hbase` does for its own commands). The cluster tier
> restarts from its beginning (HBase stopped, data deleted, fresh load); the first attempt's outputs are kept apart
> (`cluster-attempt0/`) and not used for the verdict.

> **Amendment A10 (runbook defect 2, 2026-12-07 21:44 MST, after the second cluster attempt's first run; predictions,
> bands, the drift rule and conclusions unchanged).** The BASELINE histogram counted 1,084
> `java.util.zip.ZipFile$ZipFileInflaterInputStream` objects (and 2,290 `java.lang.ref.Finalizer`) that class loading had
> left **pending finalization**: unreachable, but still counted by a live-only histogram, with ≈ 7.2 MB of `[B` buffers
> that were gone by `PHASE END` (end − baseline `[B` = −7,165,592 B; every other class within 0.1 MB). That is an
> instrument artefact of the baseline, not scan retention. Fix: before **every** histogram the run script runs
> `jcmd <pid> GC.run`, then `jcmd <pid> GC.run_finalization`, then `jcmd <pid> GC.class_histogram`. The cluster tier
> restarts from its beginning again; the second attempt's outputs are kept apart (`cluster-attempt1/`) and not used.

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

**2026-12-08 — stage 4 run 1 (autonomous stage-4 worker, node `pc99`).** Results:
`experiments/capacity-enforcement-exp/hbase/stage4-runtime-verification/jingsong/results/hbase.client.scanner.max.result.size-onNext-maxCacheSize--autonomous.md`.

- Frozen version: sha256 `8ad78cdd6409ea4c5db37bfe0c9d45a95ff7c3bd3a18661641b51f6440ba6ca3` (after A1–A8, before any
  reading); A9 and A10 are runbook-defect fixes of the cluster tier made after the freeze (predictions unchanged; the tier
  restarted each time).
- **Unit (B2): Partial — caps** (A4 row U-P). Every cap band held at M = 256 KiB, 1 MiB, 2 MiB (default), 4 MiB and
  per-scan 1 MiB (`maxCacheSize` = 2M, suspension after the 134,160-B first response plus two size-M batches, no RPC or `onNext` during the 2 s wait,
  peak ≤ 1.02·(3M + c), scaling 12.7× for 16×, positive control 66,048,000 B), but the A3 batch band's lower bound was
  missed: the first scan response is 13 rows (134,160 B) at every M. Partial does not settle the effect.
- **Cluster (B3): Confirmed — caps** (A8 row C-C). Real client heap at the stall = the queue's arrays plus one response
  cell block (residual 0.998–1.009 M): Δ`[B` 3.30 MB (1 MiB), 6.45 MB (default), 12.73 MB (4 MiB, also file-set and
  per-scan), 50.39 MB (16 MiB) against 103.12 MB uncapped; n(16 MiB)/n(1 MiB) = 15.0; RPC count and old gen flat.
- **Effect:** undetermined (the unit tier does not settle). **Outcome class: undetermined** (estimate `positive`).
  Owner call: without the batch lower bound (which does not bear on the cap) the unit tier is Confirmed — caps and the
  class true positive. Retry list: yes (verdict hinged on a frozen band set wrong).
- Trace notes for stage 3 (not refutations): A3 step 5 "one batch is ≈ M" does not hold for the first (open-scanner)
  response; B3f's "Δ ≈ X" left out the last response's cell block, which the scan caller's reused controller keeps
  while suspended (≈ M more real heap than `cacheSize`).

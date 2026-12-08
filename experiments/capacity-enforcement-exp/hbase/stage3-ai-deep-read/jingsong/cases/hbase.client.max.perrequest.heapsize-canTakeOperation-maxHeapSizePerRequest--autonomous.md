# hbase.client.max.perrequest.heapsize — verification solution  <!-- file: cases/hbase.client.max.perrequest.heapsize-canTakeOperation-maxHeapSizePerRequest--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | given target [`SimpleRequestController.java:499`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-client/src/main/java/org/apache/hadoop/hbase/client/SimpleRequestController.java#L499) (`this.maxHeapSizePerRequest = maxHeapSizePerRequest;` in the constructor `RequestHeapSizeChecker`, not an if statement). The check that this field feeds, and the enforcement point this file uses, is [`SimpleRequestController.java:514`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-client/src/main/java/org/apache/hadoop/hbase/client/SimpleRequestController.java#L514) in `RequestHeapSizeChecker.canTakeOperation`: `if (currentRequestSize == 0 \|\| currentRequestSize + heapSizeOfRow <= maxHeapSizePerRequest)` |
| Pinned source | `rel/2.6.7` |
| Session / date | autonomous stage-3 agent, 2026-12-07 |
| Estimate | `positive`, with a narrow scope. On the `BufferedMutator` write path, the key caps the estimated heap size (`Mutation.heapSize()` sum) of each multi RPC sent to one RegionServer in one submit round. That also bounds the request's wire bytes, which both the client and the RegionServer hold in memory per call. Exceptions: the first row always goes in (so a request can be one row above the limit), retries regroup without the check, and `Table.put(List)`/`batch` (`SubmittedRows.ALL`) and `HTableMultiplexer` bypass the check completely. |
| Ground | — |

> Naming. `[constraint]` = `hbase.client.max.perrequest.heapsize`, the configuration key that first
> sets the limit. `[function]` = `canTakeOperation`. The given line 499 sits in the constructor
> `RequestHeapSizeChecker(long)`, which only stores the limit. The comparison is in
> `canTakeOperation` at line 514, so this file uses that method as the main enforcement point.
> `[operand]` = `maxHeapSizePerRequest`, the limit-side operand at line 514.

## A. Constraint trace

**A1. The constraint.**
- Name: `hbase.client.max.perrequest.heapsize` (exact key, no placeholder).
- Kind: client-side configuration key.
- First declared: [`SimpleRequestController.java:60-61`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-client/src/main/java/org/apache/hadoop/hbase/client/SimpleRequestController.java#L60-L61) (`HBASE_CLIENT_MAX_PERREQUEST_HEAPSIZE = "hbase.client.max.perrequest.heapsize"`).
- Default: `DEFAULT_HBASE_CLIENT_MAX_PERREQUEST_HEAPSIZE = 4194304` (4 MiB), at `SimpleRequestController.java:66`.
- No `hbase-default.xml` entry: a grep of `hbase-common/src/main/resources/hbase-default.xml` finds no match. So the Java constant is the only default, and nothing overrides it unless a site file or the client sets the key.
- Unit: bytes of *estimated JVM heap* (`Mutation.heapSize()`, `Mutation.java:443-468`). This is not wire bytes.
- How it is read:
  - `SimpleRequestController(Configuration)` reads it at `SimpleRequestController.java:133-134` through `checkAndGet` (`:153-159`). A value `<= 0` throws `IllegalArgumentException`.
  - The controller is built once per `AsyncProcess` (`AsyncProcess.java:194` → `RequestControllerFactory.create`, `RequestControllerFactory.java:37-41`). That factory uses `SimpleRequestController` unless `hbase.client.request.controller.impl` names another class.
  - A new `AsyncProcess` is created per `BufferedMutatorImpl`, from the connection's `Configuration` (`BufferedMutatorImpl.java:151-156`), and one per `ConnectionImplementation` (`ConnectionImplementation.java:374`).
- How to set it: client `hbase-site.xml` on the application's classpath, `conf.setLong(...)` before `ConnectionFactory.createConnection`, or `-D` on a `ToolRunner` tool such as `hbase pe`. No daemon reads it for user traffic, so no daemon restart is needed. A change takes effect for new `BufferedMutator`s created from a connection whose `Configuration` holds the new value. In practice that means a new client connection or process.
- Related constraints that limit the same submit round. Each is a separate key, and a test must set them out of the way:
  - `hbase.client.max.submit.heapsize`, default 4 MiB (`:80-85`), checked at `:328`.
  - `hbase.client.max.perrequest.rows`, default 2048 (`:71-75`), checked at `:474`.
  - The task-count limits `hbase.client.max.total.tasks`, `.perserver.tasks` and `.perregion.tasks` (`:125-132`), checked at `:416-440`.
  - The `BufferedMutator` write buffer `hbase.client.write.buffer`, default 2097152 (`ConnectionConfiguration.java:40-41`, `hbase-default.xml:497-505`).

**A2. What it caps.** The resource is memory. The cap applies to the size of one multi (`ClientService.Multi`) RPC request that one client `AsyncProcess` submit round sends to one RegionServer. The compared quantity is `currentRequestSize + heapSizeOfRow`. `currentRequestSize` is the running sum of `Mutation.heapSize()` of rows already accepted for that `ServerName` in this round (`serverRequestSizes`, `SimpleRequestController.java:496, 510-512, 521-527`). `heapSizeOfRow` is the candidate row's `Mutation.heapSize()` (`:170`).

The request is materialised twice. The client serialises it (protobuf plus cell block) to send it. The RegionServer reads the whole frame into a buffer and accounts it in `callQueueSizeInBytes` while the call is queued or running (`ServerRpcConnection.java:537, 582`, `RpcServer.java:153-159`). Its byte length is what RS metric `requestSize` records (`RpcServer.java:467-474`). So the key indirectly bounds the per-call memory one `BufferedMutator` puts on the RegionServer and in its own serialisation buffer.

It does not cap these:
- The client's write buffer. `hbase.client.write.buffer` caps that.
- Total RegionServer memory. That is the number of clients times the request size, and `hbase.ipc.server.max.callqueue.size` (1 GiB) and `hbase.ipc.max.request.size` (256 MiB) cap it on the server side.

**A3. Mechanism.**
1. `BufferedMutatorImpl.mutate(List)` appends to `writeAsyncBuffer` and adds `heapSize()` to `currentWriteBufferSize` (`BufferedMutatorImpl.java:189-207`). `doFlush(false)` then loops while the buffer is above `writeBufferSize` (`:288-298`). `flush()` and `close()` call `doFlush(true)`, which loops until the queue is empty (`:278-281, 244`).
2. Each loop iteration wraps the whole queue in a `QueueRowAccess` (`:300, 431-502`). It calls `ap.submit(task)` with `SubmittedRows.AT_LEAST_ONE` (`:263, 305`), then **waits for that round to finish** (`asf.waitUntilDone()`, `:309`) before the next one. So one `BufferedMutator` has at most one round in flight.
3. `AsyncProcess.submit` with `AT_LEAST_ONE` goes to `submit(task, true)` (`AsyncProcess.java:211-216`). That creates a new `Checker` per round (`:241`), which `SimpleRequestController.newChecker()` builds from `TaskCountChecker`, `RequestHeapSizeChecker(maxHeapSizePerRequest)`, `SubmittedSizeChecker` and `RequestRowsChecker` (`SimpleRequestController.java:213-222`). For each row it locates the region and calls `checker.canTakeRow(loc, r)` (`AsyncProcess.java:283`). Only `INCLUDE` rows are added to the per-server `MultiAction` and removed from the queue (`:287-299`). A `SKIP` row stays in the buffer: `QueueRowAccess.restoreLastMutation`, `BufferedMutatorImpl.java:439-446`.
4. `canTakeRow` computes `heapSizeOfRow = ((Mutation) row).heapSize()` (`SimpleRequestController.java:170`) and asks each checker (`:172-188`). Then it calls `notifyFinal` with the combined code (`:189-191`).
5. **The check:** [`SimpleRequestController.java:514`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-client/src/main/java/org/apache/hadoop/hbase/client/SimpleRequestController.java#L514), `if (currentRequestSize == 0 || currentRequestSize + heapSizeOfRow <= maxHeapSizePerRequest) return INCLUDE; return SKIP;` (`:508-518`).
   - INCLUDE (and every other checker also says INCLUDE): `notifyFinal` adds `heapSizeOfRow` to that server's sum (`:520-528`). The row goes into this round's request to that server.
   - SKIP (limit reached): the row is not sent in this round and stays in the buffer for a later round. Iteration continues, so rows for other servers, and smaller rows for the same server, can still be taken (`AsyncProcess.java:283-300`).
   - The other checkers can also end or skip. `SubmittedSizeChecker` returns END once the round's total included heap is `>= maxHeapSizeSubmit` (`SimpleRequestController.java:327-332`). `RequestRowsChecker` returns SKIP once a server already has `maxRowsPerRequest` rows (`:470-478`).
6. The round's per-server `MultiAction`s are sent as one Multi RPC per server (`AsyncProcess.java:306-307, 324`).

The result: for uniform rows of heap size `h <= L`, each per-server request in a round holds `k = floor(L/h)` rows, as long as the submit and rows checkers do not bind first. Its heap sum is `k·h <= L`. Wire bytes per row (cell block `4 + KeyValue length`, plus a small `MutationProto` per action) are smaller than `heapSize()`, which adds object overhead (`Mutation.java:66-80, 443-468`). So wire bytes per request are also below L plus an RPC header.

Paths that bypass the check or overshoot it:
- **First row always taken.** `currentRequestSize == 0` lets one row of any size through. A single row larger than L produces a request of size `h > L`. Each cell is bounded only by `hbase.client.keyvalue.maxsize`, 10 MiB (`ConnectionConfiguration.java:49`), and the whole request by the server's `hbase.ipc.max.request.size`.
- **`SubmittedRows.ALL` bypasses all checkers.** `submitAll` (`AsyncProcess.java:355-381`) groups every row by server with no checker. `HTable` uses `ALL` for `batch`, `put(List)`, `delete(List)`, `mutateRow` and similar (`HTable.java:467, 502, 629, 863, 1352`). So `Table.put(List)` of any size sends one request per server, uncapped by this key.
- **`HTableMultiplexer`** (deprecated) calls `submitMultiActions` directly (`HTableMultiplexer.java:577`), with no checker.
- **Retries** go through `groupAndSendMultiAction` (`AsyncRequestFutureImpl.java:446, 842-905`) with no checker. Failed actions of one round that now all map to one server (for example after a region move) can form one request up to the round's total, which is about `hbase.client.max.submit.heapsize`.
- **Another controller.** Setting `hbase.client.request.controller.impl` to a different class removes the check.
- **Effective only above the write buffer.** With `mutate(single)` and the default 2 MiB write buffer, a round starts when the buffer just exceeds 2 MiB. So per-request size is about 2 MiB or less and the 4 MiB default never binds. With 1 KB rows, the 2048-row cap binds first (`2048 × ~1.3 KB ≈ 2.7 MB < 4 MiB`). The key binds only with a larger buffer, `mutate(List)` of a large list, or `flush()`/`close()` of a buffer larger than L.

**A4. Other consumers.** Memory that is outside this key's control:
- Client side:
  - the `BufferedMutator` write buffer itself (`hbase.client.write.buffer`);
  - the HTable/`batch` path (uncapped by this key);
  - the client's Netty buffers;
  - scanner results.
- RegionServer side:
  - requests from every other client and connection; the server's own limits are `hbase.ipc.max.request.size`, 256 MiB (`RpcServer.java:181, 196`), and `hbase.ipc.server.max.callqueue.size`, 1 GiB (`RpcServer.java:153, 286`);
  - memstores, block cache, WAL buffers;
  - the response path.

**A5. Evidence beyond the source.** Existing tests (read, not run):
- `hbase-client/src/test/java/org/apache/hadoop/hbase/client/TestAsyncProcess.java:636-760`. `testSubmitRandomSizeRequest`, `testSubmitSmallRequest` and `testSubmitLargeRequest` use a mocked connection and assert that each per-server request heap sum is `<= maxHeapSizePerRequest` on the `BufferedMutatorImpl` path.
- `hbase-client/src/test/java/org/apache/hadoop/hbase/client/TestSimpleRequestController.java:70, 105-200` (`testIllegalRequestHeapSize`, `testRequestHeapSizeChecker`): checker semantics, including "accept at least one".
- No JIRA or reference-guide text was relied on. The key is not documented in `hbase-default.xml`.

## B. Verification solution

**B1. Claim under test.** On the `BufferedMutator` path, every Multi RPC request sent to one RegionServer in one submit round carries at most `L = hbase.client.max.perrequest.heapsize` bytes of `Mutation.heapSize()`, or exactly one row when that row alone exceeds L. Its wire size, which is what the RegionServer buffers per call, is therefore at most about L. The per-request size follows L when L is changed. The claim is wrong if, with the other limits out of the way, a BufferedMutator request contains more than `max(L, h)` heap bytes, or carries more than `L + 4 KiB` wire bytes when `h <= L`, or does not change with L.

### B2. Unit tier

**B2a. Environment and build.**
- JDK 8, Maven 3.5+, Linux host with at least 8 GB RAM and 20 GB free local disk.
- Copy the source tree to local disk first and work only in the copy: `export W=/mydata/$USER/perreq` (any local disk of known size), `mkdir -p $W && rsync -a ~/hbase-2.6.7/ $W/src/`.
- Build: `cd $W/src && mvn -pl hbase-server -am install -DskipTests -Dhadoop.profile=3.0`.
- Test sources, two new files in `$W/src/hbase-server/src/test/java/org/apache/hadoop/hbase/client/`. They go in package `org.apache.hadoop.hbase.client` because `SimpleRequestController`, `MetricsConnection.CallTracker.reqHist` and `ConnectionImplementation` are package-private or package-visible:
  - `RecordingRequestController.java`:
    ```java
    package org.apache.hadoop.hbase.client;
    import java.io.InterruptedIOException; import java.util.*;
    import org.apache.hadoop.conf.Configuration;
    import org.apache.hadoop.hbase.HRegionLocation; import org.apache.hadoop.hbase.ServerName;
    public class RecordingRequestController extends SimpleRequestController {
      /** one map per submit round: server -> sum of Mutation.heapSize() of INCLUDEd rows */
      public static final List<Map<ServerName, Long>> ROUNDS = Collections.synchronizedList(new ArrayList<>());
      public static final List<Map<ServerName, Integer>> ROWS = Collections.synchronizedList(new ArrayList<>());
      public RecordingRequestController(Configuration conf) { super(conf); }
      @Override public Checker newChecker() {
        final Checker inner = super.newChecker();
        final Map<ServerName, Long> bytes = new HashMap<>(); final Map<ServerName, Integer> rows = new HashMap<>();
        ROUNDS.add(bytes); ROWS.add(rows);
        return new Checker() {
          @Override public ReturnCode canTakeRow(HRegionLocation loc, Row row) {
            ReturnCode c = inner.canTakeRow(loc, row);
            if (c == ReturnCode.INCLUDE) {
              bytes.merge(loc.getServerName(), ((Mutation) row).heapSize(), Long::sum);
              rows.merge(loc.getServerName(), 1, Integer::sum);
            }
            return c;
          }
          @Override public void reset() throws InterruptedIOException { inner.reset(); }
        };
      }
    }
    ```
    `RequestControllerFactory` instantiates it by reflection with `(Configuration)` (`RequestControllerFactory.java:37-41`, `ReflectionUtils.java:97-122`). The wrapper only observes: it returns the inner code unchanged.
  - `TestPerRequestHeapSizeCap.java`: JUnit 5 (`@Tag(MediumTests.TAG) @Tag(ClientTests.TAG)`), the same style as `TestBufferedMutator.java`. It uses `HBaseTestingUtility.startMiniCluster(2)`, so the test JVM runs 1 master, 2 RegionServers and a MiniDFS.
- JVM options: the surefire default is enough. If the default fork heap is smaller, add `-DargLine="-Xmx3g"`.

> **A1 (2026-12-08, stage-4 audit; runbook only, B2f/B2g unchanged by it).** Node `pc99`, run folder `$B` = `/mydata/jingsong-s4-hbase/hbase.client.max.perrequest.heapsize-canTakeOperation-maxHeapSizePerRequest-run1`.
> The source copy is `copy-source.sh pc99:$B/src` (from the repository's `systems/hbase/source/`, `rel/2.6.7`), not an rsync
> of `~/hbase-2.6.7`. **No `mvn install`** from the copy (it would overwrite the shared `~/.m2` 2.6.7 artifacts, which the
> node build already installed): the two files go to `$B/src/hbase-server/src/test/java/org/apache/hadoop/hbase/client/`
> and the test runs with `mvn -B -pl hbase-server test -Dtest=TestPerRequestHeapSizeCap -Dhadoop.profile=3.0
> -DfailIfNoTests=false -Dsurefire.Xmx=3g -Dsurefire.timeout=2400` (Maven online). The default fork heap is
> `-Xmx${surefire.Xmx}` = 2200m (root `pom.xml:728,739`), smaller than 3g, so the filed fallback applies; it is set through
> `surefire.Xmx`, because `-DargLine` would replace the whole `hbase-surefire.argLine`. The class is `MediumTests`, so it
> runs in surefire's second part. `-Dtest.build.data.basedirectory` is dropped: test data stay in
> `$B/src/hbase-server/target/test-data` on local disk. Script: harness `unit-run.sh`; a `precheck` mode test-compiles only.
> The result is read from the surefire counts and the `CHECK` lines, not from Maven's exit code.
>
> **A2 (2026-12-08, stage-4 audit; instruments).** (1) `RecordingRequestController` keeps the filed `ROUNDS`/`ROWS` and adds
> `SKIPS`: a shadow `SimpleRequestController.RequestHeapSizeChecker(L)` is fed exactly what the real one gets
> (`canTakeOperation`, then `notifyFinal` with the combined code, `reset` with `reset`), so each `SKIP` the real checker
> returns is attributed: `heapSkip` (the per-request heap checker's own disallow arm, `SimpleRequestController.java:514-517`)
> or `otherSkip` (another checker; the task-count race below). This is the direct evidence of the disallow branch that group B
> requires; the wrapper still returns the inner code unchanged. (2) `TestPerRequestHeapSizeCap` prints `ENV` (Java, max heap,
> GC), per run a `CONF` line with the limits read from the live controller of the `BufferedMutatorImpl`'s `AsyncProcess`
> (and the controller class), `PLACE` lines, one `ROUND` line per non-empty round (per server: heap, rows, heapSkip,
> otherSkip), a `RUN` summary and one `CHECK` line per frozen band (A3); it asserts only after printing them.

**B2b. Knobs.**
- Varied: `L = hbase.client.max.perrequest.heapsize`, with values:
  - `4096`, below one row: tests the first-row exception;
  - `65536`;
  - `262144`;
  - `1048576`;
  - `4194304` (the default).
- Held out of the way for every run, so that only this checker binds:
  - `hbase.client.max.submit.heapsize = 1073741824`
  - `hbase.client.max.perrequest.rows = 1000000`
  - `hbase.client.request.controller.impl = org.apache.hadoop.hbase.client.RecordingRequestController`
  - `hbase.client.metrics.enable = true`
  - `BufferedMutatorParams.writeBufferSize(64L << 20)`
- How each run is set: on a fresh `Configuration c = new Configuration(TEST_UTIL.getConfiguration())`, then `ConnectionFactory.createConnection(c)`. Use one connection per knob value.

**B2c. Workload.**
- Table `perreq` with family `cf`, pre-split at row key `"m"` into 2 regions. Move one region to each RegionServer with `admin.move(ri.getEncodedNameAsBytes(), rs.getServerName())`, then `TEST_UTIL.waitUntilNoRegionsInTransition()`. Assert that `RegionLocator.getAllRegionLocations()` shows 2 distinct servers.
- Rows: N = 3200 `Put`s, each with one cell `cf:q` and a 10,000-byte random value. Row keys are `String.format("a%07d", i)` for i < 1600 and `"n%07d"` for the rest, so exactly 1600 rows go to each server.
- The test logs `h = put.heapSize()` of one put (about 10.3–10.4 KB from `Mutation.java:443-468`) and the total `ΣheapSize ≈ 33 MB`.
- Drive: `mutator.mutate(allPuts)`, which does not flush because 33 MB < the 64 MiB buffer (`BufferedMutatorImpl.java:292-297`). Then `mutator.flush()`, which sends rounds until empty, and `mutator.close()`.
- Arithmetic: with L ≥ h, each round per server takes `k = floor(L/h)` rows, so 1600 rows take `ceil(1600/k)` rounds. For L = 4096 < h, use N = 400 (200 per server) to keep the RPC count under the 1028-sample histogram reservoir.
- Contrast run, the ALL path: on a fresh connection with L = 65536, `table.put(allPuts)` with the same 3200 puts (`HTable.java:502`).

> **A2 (cont., 2026-12-08; workload).** Before **every** run the table is dropped and re-created (split at `"m"`,
> `DisabledRegionSplitPolicy`), the balancer is switched off, region `''` is moved to the first and region `m` to the
> second RegionServer (sorted `ServerName`s), and the test asserts 2 distinct servers. The filed `truncateTable` is replaced
> because a truncate re-assigns the regions and can put both on one server. The 10,000-byte values come from
> `new Random(42)`. Exact sizes from the pinned code (`HCalc`, run before the freeze): **h = `Put.heapSize()` = 10,336 B**
> for every key; the KeyValueCodec cell-block bytes per Put are **10,035 B** (4-byte length + 10,031-byte KeyValue, no tags,
> `KeyValueCodec.java:58-62`). Σ heap = 3200·h = 33,075,200 B. Rows are counted with a `FirstKeyOnlyFilter` scan.

**B2d. Observables and instruments.**
1. **The check's operand.** `RecordingRequestController.ROUNDS`: per round, per server, the included heap sum. Report its maximum `Mmax`, the row count per request (`ROWS`), and the number of rounds. Clear both lists before each run.
2. **Wire bytes per Multi RPC.** Use `((ConnectionImplementation) conn).getConnectionMetrics().getMultiTracker().reqHist.getSnapshot()`, reading `getMax()`, `getMean()` and `getCount()` from `hbase.client.metrics.enable`. The histogram is fed with the bytes written per call (`NettyRpcDuplexHandler.java:106`, `MetricsConnection.java:221-225, 815-817`). Read it after `close()`.
3. **Correctness.** Count the rows in the table afterwards (scan) and expect N. This rules out a "cap" that just loses data.

The operand is observed directly. RegionServer-side buffer memory is not observed in this tier; B3 measures it.

> **A2 (cont., 2026-12-08; observables).** Added: 4. `heapSkip`/`otherSkip` per round and server (A2 (1)). 5. `roundsBeforeFlush`
> = rounds recorded after `mutate(allPuts)` and before `flush()` (must be 0: nothing is sent before the flush). Recorded only, not
> banded: `wireCount`, `wireMean`, the number of per-server requests, `otherSkip`. The `reqHist` reservoir holds 1028 samples;
> the largest run sends ≤ 2·267 + a few Multi calls, so its max is exact.

**B2e. Procedure.**
1. Write both files (B2a). Implement `@Test void capFollowsL()` as a loop over L ∈ {65536, 262144, 1048576, 4194304}, a separate `@Test void firstRowOvershoot()` with L = 4096 and N = 400, and `@Test void allPathBypasses()`. Each one:
   1. truncates the table (`admin.disableTable` / `truncateTable`);
   2. clears `ROUNDS`/`ROWS`;
   3. creates a connection;
   4. runs the workload;
   5. logs `L, h, k_pred, rounds, Mmax, maxRowsPerReq, wireMax, wireCount`;
   6. asserts (B2f);
   7. closes the connection.
2. Run: `cd $W/src && mvn -pl hbase-server test -Dtest=TestPerRequestHeapSizeCap -Dhadoop.profile=3.0 -Dtest.build.data.basedirectory=$W/testdata 2>&1 | tee $W/unit.log`.
3. Collect the lines from `hbase-server/target/surefire-reports/*TestPerRequestHeapSizeCap*-output.txt`.

> **A1 (cont., 2026-12-08).** Steps 1–3 are `unit-run.sh` (A1). `capFollowsL` runs the four L values in one test method
> and checks after all four; `firstRowOvershoot` and `allPathBypasses` as filed. Raw lines: `$B/unit/unit-lines.txt`
> (`ENV|CONF|PLACE|ROUND|RUN|CHECK`), surefire counts from `$B/unit/mvn-test.log`; bands checked again by harness `analyze.py unit`.

**B2f. Predictions** (h ≈ 10,350 B; the test recomputes `k = floor(L/h)` from the logged h). Here w is the per-row wire size, `w ≈ 10,056 + ~60 ≈ 10,100` B, which is less than h.

| L (bytes) | rows/request per server (k) | Mmax (heap) | rounds per server (1600 rows) | wire max per Multi RPC |
|---|---|---|---|---|
| 4,096 (N=400) | 1 | = h ≈ 10,350 (> L: first-row rule) | 200 | ≈ w + header ≈ 10.2 KB |
| 65,536 | 6 | 6h ≈ 62,100 ≤ L | 267 | ≈ 6w ≈ 61 KB ≤ L |
| 262,144 | 25 | ≈ 258,800 ≤ L | 64 | ≈ 253 KB ≤ L |
| 1,048,576 | 101 | ≈ 1,045,400 ≤ L | 16 | ≈ 1.02 MB ≤ L |
| 4,194,304 | 405 | ≈ 4,191,800 ≤ L | 4 | ≈ 4.09 MB ≤ L |
| ALL path, L = 65,536 | 1600 (all) | not recorded (0 rounds: checker never created) | 1 | ≈ 16.2 MB ≫ L |

Relations to assert:
- For L ≥ h: `Mmax ≤ L`, `Mmax > L − h`, and `wireMax ≤ L + 4096`.
- `Mmax` and `wireMax` increase roughly in proportion to L across the four values.
- The row count is N in every run.

> **A3 (2026-12-08, stage-4 audit, before any reading; frozen bands of the unit tier).** The filed h ≈ 10,350 and k
> values are replaced by the exact ones (h = 10,336, A2), which leaves k = 6 / 25 / 101 / 405 as filed. Bands (each is a
> `CHECK` line; all must hold):
>
> | Run | k | Mmax (exact) | max rows per request | rounds | wireMax band | other |
> |---|---|---|---|---|---|---|
> | L = 65,536 | 6 | = 62,016 | = 6 | ≥ 267 | [6·10,035, L + 4096] = [60,210, 69,632] | heapSkip > 0; roundsBeforeFlush = 0; rows = 3200 |
> | L = 262,144 | 25 | = 258,400 | = 25 | ≥ 64 | [250,875, 266,240] | same |
> | L = 1,048,576 | 101 | = 1,043,936 | = 101 | ≥ 16 | [1,013,535, 1,052,672] | same |
> | L = 4,194,304 | 405 | = 4,186,080 | = 405 | ≥ 4 | [4,064,175, 4,198,400] | same |
> | L = 4,096, N = 400 | 1 | = h = 10,336 (> L) | = 1 | ≥ 200 | [10,035, h + 4096 = 14,432] | heapSkip > 0; rows = 400 |
> | ALL path, L = 65,536 | — | no checker round (`ROUNDS` empty) | — | 0 | ≥ 1600·10,035 = 16,056,000 (≫ L) | rows = 3200 |
>
> Every run also checks h = 10,336. "Scales with L": across the four capped runs k, Mmax and wireMax all strictly increase
> (with the per-L bands above this is a 4× step within 1%). `Mmax = k·h` exactly is the filed "Mmax ≤ L and Mmax > L − h" made
> exact (uniform rows). **Rounds** are banded only from below: `ceil(1600/k)` is exact unless a round finds a region still
> counted busy (`decTaskCounters` runs after the actions complete, so the next round can race it and `TaskCountChecker`
> returns SKIP; it then lands in `otherSkip`), which only adds rounds with fewer rows. **Retained copies:** this tier bands the
> checker's operand and the per-call request bytes the client writes (`NettyRpcDuplexHandler.java:83-106`: header + `MultiRequest`
> + cell block, without the 4-byte frame length); no heap band is set, so no client copy enters a band. **Noise allowance:**
> none on the exact counts; on wire bytes the lower bound is the cell block alone and the upper bound L + 4096 covers the
> request header and the per-action protobuf (≈ 30–50 B per action, less than h − 10,035 = 301 B per row).

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| For every L ≥ h: Mmax ≤ L and Mmax > L − h; wireMax ≤ L + 4 KiB; both scale with L; ALL path wireMax ≈ 16 MB | Claim confirmed at the operand: the checker caps per-server request size, and the cap applies only to the checked path |
| Mmax > L for some L ≥ h | Claim wrong: the check does not bound the operand (e.g. a second path adds rows unchecked) |
| wireMax > L + 4 KiB while Mmax ≤ L | Heap estimate under-counts wire bytes; the key does not bound the memory-significant request as claimed (memory claim wrong in part) |
| Mmax roughly constant (≈ 2 MiB or ≈ 2048·h) across L | Another limit binds (write buffer, rows, submit); setup error, not confirmed; recheck B2b |
| L = 4096 run: request = 1 row of h > L | First-row exception confirmed (expected) |
| ALL path also small (≤ L) | The ALL path is checked after all; A3 bypass statement wrong |
| Row count ≠ N | Data loss or errors; run invalid |

> **A3 (cont., 2026-12-08; verdict words, unit tier).** Effect wording is fixed here, before any reading.
>
> | Readings | Verdict (unit) | Effect |
> |---|---|---|
> | Surefire 3 tests, 0 failures/errors, and every `CHECK` PASS (capped runs, L = 4096, ALL path) | **Confirmed** | caps only on some paths (bypass): the BufferedMutator path is capped per server request; `Table.put(List)` (ALL) is not checked, as B1 states |
> | Mmax > L for some L ≥ h, or max rows > k | **Refuted** | does not cap |
> | Mmax ≤ L but wireMax > L + 4096 | **Refuted** (memory part) | does not cap (the request bytes are not bounded by L) |
> | Mmax and wireMax flat across L, or heapSkip = 0 in a capped run | **Not confirmed** (another limit binds, or no disallow evidence) | undetermined |
> | ALL-path wireMax ≤ L or ALL path creates checker rounds | **Partial** (cap holds, bypass statement refuted) | caps |
> | Any other single band missed with the cap bands (Mmax, max rows, wireMax upper) held | **Partial** | caps |
> | Row count ≠ N, regions not on 2 servers, test error | **Invalid** | undetermined |

**B2h. Controls.**
- The submit, rows and write-buffer limits are set far above the data, so only this checker can split rounds.
- The ALL-path run, with the same data and the same L, shows that the instruments do see requests far above L when the check is not on the path. A small wireMax under the BufferedMutator therefore comes from the check, not from the instruments or the transport.
- The 2-RS layout shows the limit is per server (each server gets its own k rows per round).
- The recording wrapper returns the inner code unchanged, so it cannot alter behaviour.
- `h` is logged so that k predictions are computed, not assumed.

### B3. Cluster tier

**B3a. Environment and build.**
- One Linux host (≥ 16 GB RAM, ≥ 20 GB free local disk under `$W`).
- JDK 8 to build, JDK 8 or 11 to run.
- Distribution:
  ```
  cd $W/src && mvn clean install -DskipTests -Dhadoop.profile=3.0 && mvn package assembly:single -DskipTests -Dhadoop.profile=3.0
  tar xzf hbase-assembly/target/hbase-2.6.7-bin.tar.gz -C $W && export HBASE_HOME=$W/hbase-2.6.7
  ```
  Use the actual tarball name under `hbase-assembly/target/`.
- Pseudo-distributed on the local filesystem: one HMaster, one HRegionServer, and HBase-managed ZooKeeper, all separate JVMs.
- `$HBASE_HOME/conf/hbase-site.xml`:
  - `hbase.cluster.distributed=true`
  - `hbase.rootdir=file://$W/hbase-root`
  - `hbase.wal.dir=file://$W/hbase-wal`
  - `hbase.tmp.dir=$W/tmp`
  - `hbase.zookeeper.quorum=localhost`
  - `hbase.zookeeper.property.dataDir=$W/zk`
  - `hbase.unsafe.stream.capability.enforce=false` (the local FS has no hflush)

  Write literal paths, not `$W`.
- `$HBASE_HOME/conf/hbase-env.sh`:
  - `export HBASE_HEAPSIZE=2G` (master, RS, ZK and the `hbase pe` client JVM)
  - `export HBASE_MANAGES_ZK=true`
  - `export HBASE_LOG_DIR=$W/logs`
  - `export HBASE_PID_DIR=$W/pids`
- The tested key is client-only. It is passed on the `hbase pe` command line, so no daemon config change or restart is needed between runs.

> **A4 (2026-12-08, stage-4 audit; runbook only).** No build: the distribution is a copy of the node's built
> `/mydata/jingsong-s4-hbase/hbase-2.6.7` (same `rel/2.6.7`, `-Dhadoop.profile=3.0`, environment.md §3) at `$B/cluster/hbase`;
> a second full build from the case copy would only reproduce it. Config: `$B/cluster/conf` (`HBASE_CONF_DIR`), the shipped
> `hbase-site.xml` with `hbase.tmp.dir=$B/cluster/tmp`, `hbase.cluster.distributed=true`, `hbase.rootdir=file://$B/cluster/hbase-root`,
> `hbase.wal.dir=file://$B/cluster/hbase-wal`, `hbase.zookeeper.quorum=localhost`, `hbase.zookeeper.property.dataDir=$B/cluster/zk`
> (literal paths; `hbase.unsafe.stream.capability.enforce=false` is shipped). `hbase-env.sh` stays as shipped; the four filed
> lines are exported in the run shell instead (`HBASE_HEAPSIZE=2G`, `HBASE_MANAGES_ZK=true`, `HBASE_LOG_DIR`, `HBASE_PID_DIR`), which
> `bin/hbase` reads the same way. JDK 8 (`1.8.0_514`) runs everything. Script: harness `cluster-run.sh`.

**B3b. Knobs.**
- Varied: `L = hbase.client.max.perrequest.heapsize` ∈ {262144, 1048576, 4194304, 16777216}, given as `-D` to `hbase pe` (ToolRunner, `PerformanceEvaluation.java:3073`; the connection is built from `getConf()`, `:2670-2680`).
- Held for every run: `-Dhbase.client.max.submit.heapsize=1073741824 -Dhbase.client.max.perrequest.rows=1000000`, and `--bufferSize=67108864`, which makes the BufferedMutator write buffer 64 MiB (`PerformanceEvaluation.java:1803-1805, 2880`). Together these make L the binding limit.
- No daemon restart between values.

**B3c. Workload.**
```
hbase pe -D... --nomapred --autoFlush=false --bufferSize=67108864 --valueSize=10000 --rows=10000 sequentialWrite 8
```
- 8 client threads, each with its own connection (`oneCon` default false, `:734`) and its own BufferedMutator (`:1803-1806`), each calling `mutator.mutate(put)` per row (`:2439`).
- Row heap h ≈ 10.35 KB (26-byte key, family `info`, qualifier `0`, 10,000-byte value; `:143-147`).
- Per thread: 10,000 rows ≈ 103 MB heap. The buffer fills to 64 MiB. After that, each `mutate` triggers one round of `floor(L/h)` rows (`BufferedMutatorImpl.java:292-309`), and `close()` flushes the remaining ~64 MiB in rounds of about L.
- Totals: about 0.8 GB of puts. Disk: about 0.8 GB data + 0.8 GB WAL. Run time: a few minutes per L.
- Drop and recreate the table between runs: `echo "disable 'TestTable'; drop 'TestTable'" | hbase shell -n`.
- Positive control, the ALL path. Same command with `--autoFlush=true --multiPut=1000` and L = 262144. Each `table.put(List of 1000)` goes uncapped (`PerformanceEvaluation.java:2427-2433`, `HTable.java:502`), so expect about 10 MB per RPC.
- Second control, write buffer binding. L = 16777216 with `--bufferSize=2097152`: the request size is set by the 2 MiB buffer, not by L.

> **A5 (2026-12-08, stage-4 audit; workload).** PE's family is `info0` (`FAMILY_ZERO`, `PerformanceEvaluation.java:143-144,
> 2404`), not `info`; the row is `format(i)`, 26 digits (`:2572-2580`); `SYNC_WAL` (`:2425`). Exact sizes (`HCalc`, before the
> freeze): **h = 10,384 B**, cell-block bytes per Put **10,056 B**. Every PE run adds
> `--splitPolicy=org.apache.hadoop.hbase.regionserver.DisabledRegionSplitPolicy`: each run writes 80,000·10,056 ≈ 804 MB into
> one region, above the 256 MiB first split of the default `SteppingSplitPolicy`, and a split would turn the run's rounds into
> retries (lesson of orders 5–6). The table is dropped before each run and PE re-creates it (`PerformanceEvaluation.java:360-470`).
> Each thread has its own connection (`connCount` = threads, `:488-517`). Expected rows per full round: k = floor(L/h) =
> 25 / 100 / 403 / 1615; buffer control: floor(2,097,152/h) + 1 = 202 rows per round (the round starts once the buffer
> exceeds 2 MiB and then takes the whole buffer, `BufferedMutatorImpl.java:288-313`); ALL control: 1000 rows per request.

**B3d. Observables and instruments.**
- RegionServer JMX servlet, polled every 1 s throughout each run and for 30 s after it:
  ```
  curl -s 'http://localhost:16030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=IPC'
  ```
  Extract `requestSize_max`, `requestSize_num_ops`, `requestSize_99th_percentile`, `queueSize` and `receivedBytes` with `python3 -I -c 'import json,sys; ...'` into `$W/ipc-<L>.csv`.
  - `requestSize` is the whole frame length of each call (`ServerRpcConnection.java:537`, `RpcServer.java:467-474`).
  - `queueSize` is the bytes of calls read and held in queue or executing (`MetricsHBaseServerSource.java:57-59`). That is the actual RS memory held for requests.
  - The histogram resets at each metrics snapshot (`HistogramImpl.java:56-57`), so take the **maximum over all samples** as the run's max.
- Secondary: RS heap with `jstat -gc <rs-pid> 1000` (only a coarse cross-check; memstore growth dominates heap), and `/proc/<rs-pid>/status` VmRSS.
- Optional client side: start `hbase pe` with `HBASE_OPTS="-Dhbase.client.metrics.enable=true -Dcom.sun.management.jmxremote.port=19999 -Dcom.sun.management.jmxremote.authenticate=false -Dcom.sun.management.jmxremote.ssl=false"`. Read the `metrics` domain MBean containing `rpcCallRequestSizeBytes_ClientService_Multi` (attribute `Max`) with jconsole or jmxterm.
- Not observable directly: the per-round heap sum (that is the B2 operand), and the client's serialisation buffer.

> **A5 (cont., 2026-12-08; observables).** The RegionServer `/jmx` names are `RequestSize_max`, `RequestSize_num_ops`,
> `queueSize`, `receivedBytes` (IPC bean) and `rpcMultiRequestCount` (Server bean); values are refreshed about every 10 s,
> so the poller runs every 1 s from just before PE starts until 30 s after it exits, and the run's value is the maximum over
> all samples. `queueSize` is a gauge read only at those refreshes, so it is a sampled, one-sided check. Secondary,
> recorded only: RS `jstat -gc` (1 s) and RS `VmRSS` per sample. The optional client-side JMX read is not run (the unit tier
> measures the client's per-call wire bytes directly).

**B3e. Procedure.**
1. `jps` shows no HBase JVMs. Check `df -h $W`. Create `$W/{hbase-root,hbase-wal,tmp,zk,logs,pids}`.
2. `$HBASE_HOME/bin/start-hbase.sh`. Wait until `echo status | hbase shell -n` reports 1 live server.
3. For each L in the B3b list:
   1. start the poller in the background;
   2. `hbase pe -Dhbase.client.max.perrequest.heapsize=$L -Dhbase.client.max.submit.heapsize=1073741824 -Dhbase.client.max.perrequest.rows=1000000 --nomapred --autoFlush=false --bufferSize=67108864 --valueSize=10000 --rows=10000 sequentialWrite 8 2>&1 | tee $W/pe-$L.log`;
   3. poll 30 s more, then stop the poller;
   4. record max `requestSize_max` and max `queueSize`;
   5. `count 'TestTable'` in the shell and expect 80,000;
   6. drop the table.
4. Run the two controls from B3c the same way.
5. `$HBASE_HOME/bin/stop-hbase.sh`. Wait, then run `jps`. Kill any leftover `HMaster`/`HRegionServer`/`HQuorumPeer`/`PerformanceEvaluation` with `$HBASE_HOME/bin/hbase-daemon.sh stop <role>` or `kill`.

> **A4 (cont., 2026-12-08; procedure).** Step 2: `hbase-daemon.sh start zookeeper|master|regionserver` (`start-hbase.sh` ssh-es
> to localhost in distributed mode, which fails on these nodes). Step 3.2 also passes `--splitPolicy` (A5); step 3.5:
> `count 'TestTable', INTERVAL => 100000, CACHE => 1000`; step 3.6 happens before the next run. Step 5: `hbase master stop
> --shutDownCluster`, `hbase-daemon.sh stop zookeeper`, then wait for the JVM pids (not the pid files) and check with
> `ps -eo user,pid,comm` (no `jps` on PATH for JDK 8) and `ss -ltn`. The run order is the four L values ascending, then the ALL
> control, then the buffer control; each run is dropped and re-created, so a run's 30 s tail plus the count separates it from
> the next by more than two metric refreshes.

**B3f. Predictions** (per-row wire w ≈ 10.1 KB; requestSize_max ≈ floor(L/h)·w + header):

| Run | requestSize_max | max queueSize (8 clients) |
|---|---|---|
| L = 256 KiB | ≈ 253 KB (in [0.85·L, L + 4 KiB]) | ≤ 8·(L + 4 KiB) ≈ 2.1 MB |
| L = 1 MiB | ≈ 1.02 MB | ≤ ≈ 8.4 MB |
| L = 4 MiB | ≈ 4.09 MB | ≤ ≈ 33.6 MB |
| L = 16 MiB | ≈ 16.4 MB | ≤ ≈ 134 MB |
| Control ALL path (multiPut=1000, L = 256 KiB) | ≈ 10.1 MB (≫ L) | up to ≈ 8 × 10 MB |
| Control buffer 2 MiB, L = 16 MiB | ≤ ≈ 2.1 MB (buffer binds, not L) | ≤ ≈ 17 MB |

Relations:
- `requestSize_max` rises roughly 4× per 4× step in L, and stays ≤ L + 4 KiB.
- Max `queueSize` stays ≤ 8·(L + 4 KiB) and grows with L.
- The claim is wrong if `requestSize_max > L + 4 KiB` for any L in the list, or if it stays flat across L while the controls behave as predicted.

> **A6 (2026-12-08, stage-4 audit, before any reading; frozen bands of the cluster tier).**
>
> | Run | predicted `RequestSize_max` (k·(10,056 + ≈ 51) + header) | band (max over polls) | `queueSize` max |
> |---|---|---|---|
> | L = 262,144 | ≈ 252.7 KB | [0.85·L, L + 4096] = [222,822, 266,240] | ≤ 8·(L + 4096) = 2,129,920 |
> | L = 1,048,576 | ≈ 1.011 MB | [891,289, 1,052,672] | ≤ 8,421,376 |
> | L = 4,194,304 | ≈ 4.073 MB | [3,565,158, 4,198,400] | ≤ 33,587,200 |
> | L = 16,777,216 | ≈ 16.32 MB | [14,260,633, 16,781,312] | ≤ 134,250,496 |
> | ALL control (`--autoFlush=true --multiPut=1000`, L = 262,144) | ≈ 10.11 MB | [1000·10,056, 1000·h + 4096] = [10,056,000, 10,388,096] | recorded |
> | buffer control (L = 16 MiB, `--bufferSize=2097152`) | ≈ 2.04 MB | [202·10,056, 202·h + 4096] = [2,031,312, 2,101,664] | recorded |
>
> Every run: PE exit 0 and `count` = 80,000. Scaling: each ratio of successive L-run maxima in [3.7, 4.3] (k ratios 4.00 /
> 4.03 / 4.01). The filed "max `queueSize` grows with L" is dropped as a requirement (sampled gauge, A5): only the one-sided bound
> is checked. **Retained copies:** the RegionServer reads each call into one buffer of the call's size and counts it once in
> `queueSize` until the call finishes (`CallRunner.java:69,148`); the BufferedMutator's write buffer and the memstore are
> outside this key (file A4) and not banded. **Noise allowance:** `RequestSize_max` is the maximum over every call the
> RegionServer received in a window; the other calls (meta lookups, PE's table check) are KB-scale, far below 0.85·L, so
> they cannot move a run's maximum into or past its band. The + 4096 above L covers the request header and per-action
> protobuf (≈ 51 B per action, less than h − 10,056 = 328 B per row). Recorded only: Δ`rpcMultiRequestCount`,
> Δ`receivedBytes`, Δ`RequestSize_num_ops`, RS `VmRSS`/`jstat`, the idle-baseline deltas. Checked by harness `analyze.py cluster`.

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| requestSize_max within [0.85·L, L + 4 KiB] for all four L, scaling with L; queueSize_max ≤ 8·(L+4 KiB); ALL control ≈ 10 MB | Claim confirmed: the key governs the size of each request the RS buffers from a BufferedMutator |
| requestSize_max > L + 4 KiB on the BufferedMutator runs | Claim wrong: requests exceed the cap |
| requestSize_max flat (≈ 2 MiB, or ≈ 2048·w ≈ 20 MB) across L | Another limit binds (buffer or rows); setup error, not confirmed |
| ALL control also ≤ L | Instrument or path assumption wrong; the A3 bypass statement is refuted |
| requestSize_max ≪ 0.85·L for large L | Rounds triggered before L of data is available (buffer too small); check `--bufferSize` took effect |
| queueSize_max > 8·(L + 4 KiB) | Some requests exceed L or come from another source; inspect the `requestSize_max` samples |
| Row count ≠ 80,000 or PE errors | Run invalid |

> **A6 (cont., 2026-12-08; verdict words, cluster tier).**
>
> | Readings | Verdict (cluster) | Effect |
> |---|---|---|
> | Every A6 band holds (four L runs, ratios, both controls, exit and count) | **Confirmed** | caps only on some paths (bypass): the BufferedMutator requests follow L; the `put(List)` control is not capped by L |
> | `RequestSize_max` > L + 4096 in an L run, or `queueSize` max > 8·(L + 4096) | **Refuted** | does not cap |
> | Maxima flat across L (a ratio < 1.5) | **Not confirmed** (another limit binds) | undetermined |
> | ALL control ≤ L | **Partial** (cap holds; bypass statement refuted) | caps |
> | Any other band missed with every L-run upper band held | **Partial** | caps |
> | PE exit ≠ 0 or count ≠ 80,000 in an L run | **Invalid** for that run; the tier is **Not confirmed** if a capped run is lost | undetermined |

**B3h. Controls.**
- The ALL-path control (same data, same server, same instruments) shows the RS metric records requests far above L when the check is not on the path.
- The 2 MiB-buffer control shows which limit is binding when the buffer is smaller than L, so a "follows L" reading cannot come from the buffer.
- Submit and rows limits are raised for every run.
- Only the PE workload runs against the RS, and the table is recreated per run. A baseline poll for 30 s before the first run gives the idle `requestSize_max` (heartbeats and meta RPCs, expected well under 10 KB).

**B4. Risks and cleanup.**
- Disk: about 2 GB per cluster run plus about 1 GB of mini-cluster test data, all under `$W` on local disk. Check `df` before starting. `rm -rf $W/hbase-root $W/hbase-wal $W/zk $W/tmp $W/testdata` afterwards. Keep the logs and CSVs.
- Shared storage: nothing goes under the shared source tree. Builds and tests run in `$W/src`.
- Ports: 16000/16010 (master), 16020/16030 (RS), 2181 (ZK). Check they are free first with `ss -ltn`. If another HBase uses them on a shared node, change `hbase.master.port`, `hbase.master.info.port`, `hbase.regionserver.port`, `hbase.regionserver.info.port` and `hbase.zookeeper.property.clientPort` in `hbase-site.xml`, and the poller URL.
- Memory: 3 × 2 GB daemons plus a 2 GB client, plus the mini cluster's test JVM (run the tiers one after the other, not together).
- Processes: after each tier, run `jps` and make sure there is no `HMaster`, `HRegionServer`, `HQuorumPeer`, `PerformanceEvaluation` or surefire `ForkedBooter`. Stop leftovers with `stop-hbase.sh`, `hbase-daemon.sh stop …` or `kill`. Stop the poller loop.

> **A7 (2026-12-08, stage-4 audit; cleanup).** All run data stay under `/mydata/jingsong-s4-hbase/hbase.client.max.perrequest.heapsize-canTakeOperation-maxHeapSizePerRequest-run1` (source copy, distribution copy, conf, logs,
> pids, data). The node lock `/mydata/s4/NODE-LOCK` (held for o13) is not touched. After the tiers: no java process and no
> listener on 2181/16000/16010/16020/16030; then the source copy, distribution copy, `target/` trees and data dirs are deleted
> and only logs, conf, harness and small readings are kept (< 50 MB).

## C. Sources read

- hbase-client/src/main/java/org/apache/hadoop/hbase/client/SimpleRequestController.java
- hbase-client/src/main/java/org/apache/hadoop/hbase/client/RequestControllerFactory.java
- hbase-client/src/main/java/org/apache/hadoop/hbase/client/RequestController.java (grep)
- hbase-client/src/main/java/org/apache/hadoop/hbase/client/AsyncProcess.java
- hbase-client/src/main/java/org/apache/hadoop/hbase/client/AsyncProcessTask.java (grep)
- hbase-client/src/main/java/org/apache/hadoop/hbase/client/AsyncRequestFutureImpl.java (grep)
- hbase-client/src/main/java/org/apache/hadoop/hbase/client/BufferedMutatorImpl.java
- hbase-client/src/main/java/org/apache/hadoop/hbase/client/ConnectionImplementation.java (getBufferedMutator, AsyncProcess creation)
- hbase-client/src/main/java/org/apache/hadoop/hbase/client/ConnectionConfiguration.java (grep)
- hbase-client/src/main/java/org/apache/hadoop/hbase/client/ConnectionFactory.java (grep)
- hbase-client/src/main/java/org/apache/hadoop/hbase/client/HTable.java (grep)
- hbase-client/src/main/java/org/apache/hadoop/hbase/client/HTableMultiplexer.java (grep)
- hbase-client/src/main/java/org/apache/hadoop/hbase/client/Mutation.java (heapSize)
- hbase-client/src/main/java/org/apache/hadoop/hbase/client/MetricsConnection.java
- hbase-client/src/main/java/org/apache/hadoop/hbase/ipc/NettyRpcDuplexHandler.java, BlockingRpcConnection.java (grep)
- hbase-common/src/main/java/org/apache/hadoop/hbase/util/ReflectionUtils.java
- hbase-common/src/main/java/org/apache/hadoop/hbase/io/ByteBuffAllocator.java (grep)
- hbase-common/src/main/resources/hbase-default.xml (grep)
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/RpcServer.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/ServerCall.java, ServerRpcConnection.java, NettyRpcFrameDecoder.java (grep)
- hbase-hadoop-compat/src/main/java/org/apache/hadoop/hbase/ipc/MetricsHBaseServerSource.java
- hbase-hadoop2-compat/src/main/java/org/apache/hadoop/metrics2/lib/MutableHistogram.java
- hbase-metrics/src/main/java/org/apache/hadoop/hbase/metrics/impl/HistogramImpl.java
- hbase-client/src/test/java/org/apache/hadoop/hbase/client/TestAsyncProcess.java
- hbase-client/src/test/java/org/apache/hadoop/hbase/client/TestSimpleRequestController.java (grep)
- hbase-server/src/test/java/org/apache/hadoop/hbase/client/TestBufferedMutator.java
- hbase-server/src/test/java/org/apache/hadoop/hbase/HBaseTestingUtility.java (grep)
- hbase-mapreduce/src/test/java/org/apache/hadoop/hbase/PerformanceEvaluation.java
- bin/hbase, conf/hbase-env.sh
- pom.xml (metrics-core version)

## D. Stage-4 feedback

**2026-12-08 (stage 4, run 1, node `pc99`).** Results: [`../../../stage4-runtime-verification/jingsong/results/hbase.client.max.perrequest.heapsize-canTakeOperation-maxHeapSizePerRequest--autonomous.md`](../../../stage4-runtime-verification/jingsong/results/hbase.client.max.perrequest.heapsize-canTakeOperation-maxHeapSizePerRequest--autonomous.md).
Audit amendments A1–A7 (dated 2026-12-08, above); frozen sha256 `34d440e8387214ec467a1fa8fa70f4bdd59112b5c6f27860043402f15e43e76d`.
- **Unit tier: Confirmed — caps only on some paths (bypass).** Mini cluster with 2 RegionServers: every BufferedMutator request to a
  server held exactly floor(L/h) rows (Mmax = 62,016 / 258,400 / 1,043,936 / 4,186,080 B at L = 64 KiB / 256 KiB / 1 MiB / 4 MiB), the
  per-request checker's own SKIPs were counted directly, and the client wrote 0.92–0.97 L per request; at L = 4096 each request was
  one 10,336-heap-byte row (first-row rule); `Table.put(List)` built no checker round and sent 16.1 MB requests at L = 64 KiB.
- **Cluster tier: Confirmed — caps only on some paths (bypass).** The RegionServer's largest request was 0.964–0.973 L at
  L = 256 KiB / 1 / 4 / 16 MiB (ratios 4.0); the `put(List)` control sent 10.1 MB at L = 256 KiB, and with a 2 MiB buffer the request
  was 2.04 MB at L = 16 MiB (the buffer, not L, binds).
- **Outcome class: true positive** (estimate `positive`, effect caps with the bypass the Estimate names).

# hbase.client.max.submit.heapsize — verification solution  <!-- file: cases/hbase.client.max.submit.heapsize-canTakeRow-maxHeapSizeSubmit--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | [`SimpleRequestController.java:173`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-client/src/main/java/org/apache/hadoop/hbase/client/SimpleRequestController.java#L173): the `switch` on `checker.canTakeOperation(loc, heapSizeOfRow)` inside `canTakeRow` (the anonymous `Checker` built by `SimpleRequestController.newChecker(List<RowChecker>)`). The `END` arm of the switch is fed only by `SubmittedSizeChecker.canTakeOperation`, whose comparison [`SimpleRequestController.java:328`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-client/src/main/java/org/apache/hadoop/hbase/client/SimpleRequestController.java#L328) `heapSize >= maxHeapSizeSubmit` holds the limit-side operand. File name: function = `canTakeRow` (encloses the given line), operand = `maxHeapSizeSubmit` (the limit operand that line 173 acts on through the `END` arm). |
| Pinned source | `rel/2.6.7` |
| Session / date | autonomous agent, 2026-12-07 |
| Estimate | `positive`. In the blocking client's `BufferedMutator` path, each `AsyncProcess.submit` stops taking mutations once their summed `Mutation.heapSize()` reaches the limit. So the payload of one submit (the multi-RPC request bytes the client builds and each RegionServer buffers) is capped at `limit + one mutation`. The cap is per submit and per mutator, not per process. `Table.put(List)`/`batch` (`SubmittedRows.ALL`) and the async client skip it. On a single RegionServer under default settings the equal 4 MiB per-request cap binds first. |
| Ground | — |

> **Link rule.** Two places must be links, not plain `file:line`: **the constraint's
> declaration** (A1) and **the if statement** (the check; the Entry pointer row above and
> A3). Use a permalink at the pinned tag,
> `[`File.java:123`](https://github.com/apache/hbase/blob/rel/2.6.7/<full path under the repository root>#L123)`
> (a range is `#L123-L130`). Check that the line number is the line you mean. Other citations may
> stay plain `file:line`.

## A. Constraint trace

**A1. The constraint.**

- **Name:** `hbase.client.max.submit.heapsize` (exact key, no placeholder).
- **Kind:** configuration key, client side.
- **Declared at:** [`SimpleRequestController.java:80`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-client/src/main/java/org/apache/hadoop/hbase/client/SimpleRequestController.java#L80) (`HBASE_CLIENT_MAX_SUBMIT_HEAPSIZE`).
- **Default:** [`SimpleRequestController.java:84-85`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-client/src/main/java/org/apache/hadoop/hbase/client/SimpleRequestController.java#L84-L85), `DEFAULT_HBASE_CLIENT_MAX_SUBMIT_HEAPSIZE = DEFAULT_HBASE_CLIENT_MAX_PERREQUEST_HEAPSIZE`, which is `4194304` (`:66`).
- **Unit:** bytes of estimated Java heap (`Mutation.heapSize()`). It is not wire bytes.
- **`hbase-default.xml`:** no entry. A grep of the whole tree finds the key only in `SimpleRequestController` and its tests. The Java constant is the only default, so nothing conflicts.
- **Where it is read:** `SimpleRequestController.java:137-138` through `checkAndGet` (`:153-158`). A value `<= 0` throws `IllegalArgumentException`.
  - The controller is built by `RequestControllerFactory.create(conf)` (`RequestControllerFactory.java:37-40`; the implementation class itself is pluggable through `hbase.client.request.controller.impl`, `:29-30`).
  - That call happens in the `AsyncProcess` constructor (`AsyncProcess.java:194`).
  - An `AsyncProcess` is made once per `ConnectionImplementation` (`ConnectionImplementation.java:374`). Every `BufferedMutatorImpl` also makes its own (`BufferedMutatorImpl.java:155`, reached from `ConnectionImplementation.java:533`).
- **How to set it:** in the client process's `Configuration`: the client-side `hbase-site.xml`, `conf.setLong(...)`, or `-D` for a `ToolRunner` tool such as `hbase pe`. It takes effect for connections and mutators created afterwards.
  - No daemon reads it for user traffic, so no daemon restart is needed.
  - `update_config` does not apply, because the value lives in the client JVM.
- **Who reads it:** any process using the blocking client (`ConnectionFactory.createConnection`).
- **Sibling limits checked at the same line 173** (all built in `newChecker()`, `:215-221`):
  - `hbase.client.max.perrequest.heapsize` (`:60-66`, 4 MiB): per server, returns `SKIP`.
  - `hbase.client.max.perrequest.rows` (`:71-75`, 2048): per server, returns `SKIP`.
  - `hbase.client.max.total.tasks`, `hbase.client.max.perserver.tasks`, `hbase.client.max.perregion.tasks` (`HConstants.java:820-845`, defaults 100/2/1): task counts, return `SKIP`.
  - Only the submit-heap checker can return `END`. That is why it is taken as the constraint of this line.

**A2. What it caps.**

- **Resource:** client and RegionServer heap (or direct memory) used by one batch of mutations sent in a single `AsyncProcess.submit` call.
  - On the client: the `MultiAction`s and the serialized multi request (protobuf plus cell block) built from them.
  - On each RegionServer: the request buffer it reads and holds per call. `call.getSize()` is recorded in the `requestSize` histogram (`RpcServer.java:463,474`; `MetricsHBaseServerSource.java:39`).
- **Quantity compared:** `SubmittedSizeChecker.heapSize`, the sum of `Mutation.heapSize()` over the rows already `INCLUDE`d in the current submit iteration (`:320`, `:335-338`). The limit is `maxHeapSizeSubmit`.
- **What it does not cap:** the client's buffered-but-unsent mutations. They stay in `BufferedMutatorImpl.writeAsyncBuffer` and are bounded by `hbase.client.write.buffer` and the caller.

**A3. Mechanism.**

1. `BufferedMutatorImpl.mutate` adds mutations to `writeAsyncBuffer` and calls `doFlush(false)` (`BufferedMutatorImpl.java:189-207`).
   - `doFlush` loops while the buffer is over `writeBufferSize` (or on every pass when `flushAll`, from `flush()`/`close()`) (`:288-313`).
   - Each pass submits one `QueueRowAccess` with `SubmittedRows.AT_LEAST_ONE` (`:263`, `:305`).
   - It then **waits for that submit to finish** (`asf.waitUntilDone()`, `:309`) before the next pass.
2. `AsyncProcess.submit(task, atLeastOne)` (`AsyncProcess.java:228-308`) works through the rows:
   - It gets a fresh `Checker` (`:241`) and walks the rows (`:250-300`).
   - For each row it calls `checker.canTakeRow(loc, r)` (`:283`).
   - `END` → `break` (`:284-286`): stop taking rows for this submit.
   - `INCLUDE` → the row is added to the per-server `MultiAction` and removed from the access (`:287-299`).
   - `SKIP` → the row is left in the buffer.
3. `canTakeRow` ([`SimpleRequestController.java:166-193`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-client/src/main/java/org/apache/hadoop/hbase/client/SimpleRequestController.java#L166-L193)) works as follows:
   - `heapSizeOfRow = Mutation.heapSize()`, or 0 for a non-`Mutation` (`:170`).
   - Each checker is asked in turn, and **the given switch is [`SimpleRequestController.java:173`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-client/src/main/java/org/apache/hadoop/hbase/client/SimpleRequestController.java#L173)**:
     - `END` sets `isEnd = true` and the result `END`, then leaves the loop (`:174-177`, `:185-187`). After that, every later row returns `END` at once (`:167-169`).
     - `SKIP` sets the result `SKIP` and keeps asking (`:178-180`).
     - `INCLUDE` leaves the result unchanged (`:181-183`).
   - All checkers are then told the final code (`:189-191`), so only rows that were really `INCLUDE`d are counted.
4. `SubmittedSizeChecker` (`:317-345`):
   - `canTakeOperation` returns `END` when [`heapSize >= maxHeapSizeSubmit`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-client/src/main/java/org/apache/hadoop/hbase/client/SimpleRequestController.java#L328), otherwise `INCLUDE` (`:327-332`).
   - `notifyFinal` adds the row heap on `INCLUDE` (`:335-338`).
   - `reset` sets it back to 0 (`:342-344`).
   - The check is made **before** a row is added. So a submit keeps taking rows while the sum is `< limit` and ends at the first row after the sum reaches `>= limit`.
   - With equal-sized rows of heap `h`, a submit therefore takes exactly `ceil(limit/h)` rows (when that many are available and no other checker skips them). Its submitted heap is in `[limit, limit + h)`.
5. When the limit is reached:
   - The rest of the buffer is not sent in this submit. `QueueRowAccess.close()` puts back the polled-but-untaken row and restores the counts (`BufferedMutatorImpl.java:435-455`).
   - `doFlush` submits the remainder in later passes, one at a time.
   - The memory effect is that one submit's payload never exceeds `limit + one mutation`.
6. Overshoot and bypasses:
   - **Overshoot:**
     - The last mutation taken can push the total up to `limit + h - 1`.
     - A single mutation larger than the limit is always taken, because the first row sees `heapSize = 0 < limit`.
     - So the true bound is `limit + max mutation heap`.
     - The size of one mutation is bounded only per cell, by `hbase.client.keyvalue.maxsize` (10 MiB per cell; `ConnectionUtils.validateMutation` at `BufferedMutatorImpl.java:196`).
   - **`Table.put(List)`, `Table.batch`, `delete(List)`, `mutateRow`, etc.** use `SubmittedRows.ALL` (`HTable.java:467`, `:502`, `:629`, `:863`, `:1352`). That path goes to `AsyncProcess.submitAll` (`AsyncProcess.java:211-213`, `:355-381`), which never builds a `Checker`, so no limit of line 173 applies. A `put(List)` of any size becomes one request per server, subject only to the RegionServer's `hbase.ipc.max.request.size` (256 MiB, `RpcServer.java:181,196`).
   - **The async client** (`AsyncConnection`, `AsyncBufferedMutator`) does not use `AsyncProcess` or `RequestController` at all.
   - **A custom `hbase.client.request.controller.impl`** replaces the checker.
   - **Scope:** the cap applies per submit. Two threads calling `mutate`/`flush` on one mutator can run `doFlush` together (it is not synchronized). Each `BufferedMutatorImpl` has its own controller, and so does the connection's shared `AsyncProcess`. Several mutators or threads can therefore have `k × limit` in flight.
7. Interaction with the per-request cap:
   - `RequestHeapSizeChecker` (`:507-518`) includes a row for a server only while `current + h <= maxHeapSizePerRequest`. This includes the first row at `current == 0`.
   - With one RegionServer and `perrequest.heapsize == submit.heapsize` (both 4 MiB by default), the per-server sum after `floor(4MiB/h)` rows is `< 4 MiB`. The next row is `SKIP`ped by the per-request checker before the submit sum can reach `>= 4 MiB`. **So under defaults on a single RegionServer, `END` is never returned and the per-request cap is the one that binds.**
   - The submit cap binds when rows go to two or more servers, or when it is set below the per-request cap.

**A4. Other consumers.**

- **On the client, outside this limit:**
  - `writeAsyncBuffer`, bounded by `hbase.client.write.buffer`/`BufferedMutatorParams.writeBufferSize` (`ConnectionConfiguration.java:40-41`, default 2 MiB; `hbase-default.xml:497-498`).
  - Optionally `hbase.client.write.buffer.maxmutations` (`ConnectionConfiguration.java:50-52`).
  - Results and retries in `AsyncRequestFutureImpl`.
  - Netty or blocking-RPC buffers.
- **Mutations retried after a failure** are regrouped by `AsyncRequestFutureImpl` and resent without passing through the checker.
- **On the RegionServer:**
  - The call queue, bounded by `hbase.ipc.server.max.callqueue.size`.
  - The per-request maximum `hbase.ipc.max.request.size` (`RpcServer.java:181-196`).
  - Memstores, which take the data after the call (`hbase.hregion.memstore.flush.size`, block multiplier).
- **Other clients and paths:** the `Table` batch paths and the async client send without this check (A3.6).

**A5. Evidence beyond the source.**

- In-tree tests:
  - `hbase-client/src/test/java/org/apache/hadoop/hbase/client/TestSimpleRequestController.java:247-274` (`testSubmittedSizeChecker`: `INCLUDE` until `heapSize >= max`, then `END`, cleared by `reset`) and `:86` (a negative value is rejected).
  - `TestAsyncProcess.java:662-760` (`testSubmitLargeRequest`/`doSubmitRequest`) checks the sibling per-request cap through `BufferedMutatorImpl` with a mocked connection. B2 reuses its pattern.
- History (in-tree `CHANGES.md`/`RELEASENOTES.md`):
  - [HBASE-16224](https://issues.apache.org/jira/browse/HBASE-16224) "Reduce the number of RPCs for the large PUTs" (`CHANGES.md:3247`).
  - [HBASE-17174](https://issues.apache.org/jira/browse/HBASE-17174) "Refactor the AsyncProcess, BufferedMutatorImpl, and HTable". It introduced `RequestController`/`SimpleRequestController` and `hbase.client.request.controller.impl` (`RELEASENOTES.md:7731-7737`).
- The JIRA pages were not opened. The reference guide (book.html) was not consulted. The key has no `hbase-default.xml` entry.

## B. Verification solution

**B1. Claim under test.** For mutations sent through a blocking-client `BufferedMutator`:

1. Every `AsyncProcess.submit` carries mutations whose summed `Mutation.heapSize()` is below `hbase.client.max.submit.heapsize + (heap of the last mutation taken)`.
2. When the buffer holds enough and no other checker binds first, the submitted heap is at least the limit. So the multi-RPC request bytes per submit (client-built and RegionServer-received) scale with the limit.
3. If request size does not follow the limit when it is the smallest binding cap, the claim is refuted. The claim is also refuted if a submit carries more than `limit + one mutation`.

### B2. Unit tier

Drive `BufferedMutatorImpl` → `AsyncProcess.submit` → `SimpleRequestController` in one JVM with a Mockito `ClusterConnection`, as `TestAsyncProcess` does. Record, per submit, the heap and the rows the checker let through (the operand at line 328). No RPC is sent.

**B2a. Environment and build.**

1. JDK 8, Maven ≥ 3.5.
2. Copy the source to local disk first, then build `hbase-client` and its dependencies:
   ```
   WORK=$HOME/s4-submitcap              # local disk, >= 15 GB free (check: df -h $HOME)
   mkdir -p $WORK && rsync -a ~/hbase-2.6.7/ $WORK/hbase-src/
   cd $WORK/hbase-src
   mvn -pl hbase-client -am install -DskipTests -Dhadoop.profile=3.0
   ```
3. The test source goes in `$WORK/hbase-src/hbase-client/src/test/java/org/apache/hadoop/hbase/client/TestSubmitHeapSizeCap.java`. It uses the same package, for package-private access to `AsyncProcess.submitMultiActions`, `MultiAction.actions` and `BufferedMutatorImpl(conn, params, ap)`.
4. JVM: the surefire default `-Xmx2200m` (`pom.xml:728`) is enough. The largest run holds about 270 MB of puts.

> **A1 (2026-12-08, stage 4 audit; environment and instruments for B2a/B2d/B2e).** Runs on node `pc99`, not `$HOME`:
> - Source: a per-case copy, `copy-source.sh pc99:/mydata/jingsong-s4-hbase/hbase.client.max.submit.heapsize-canTakeRow-maxHeapSizeSubmit-run1/src`
>   (from the repository's `systems/hbase/source/`, `rel/2.6.7`). **No `mvn install`** from the copy (step 2 above is replaced): the
>   node's `~/.m2` already holds every `2.6.7` module from the node build (environment.md §3), so the test runs with
>   `mvn -B -pl hbase-client test -Dtest=TestSubmitHeapSizeCap -Dhadoop.profile=3.0 -DfailIfNoTests=false` (online Maven).
>   The result is read from surefire's counts (`Tests run / Failures / Errors`), not from Maven's exit code. Script: `harness/unit-run.sh`.
> - JVM: surefire's `hbase-surefire.argLine` gives `-Xmx2200m`, no GC flag (Parallel GC on JDK 8). The test prints an `ENV` line
>   (java version, max heap, collectors) to confirm it from inside.
> - The two Mockito mocks are created with `withSettings().stubOnly()`: U7 and U8 call `locateRegion` about 0.2 M and 0.85 M
>   times, and a recording mock would keep every invocation (and its row argument) reachable.
> - **Direct evidence of the `END` arm:** the `Configuration` sets `hbase.client.request.controller.impl` to a test class
>   `CountingController extends SimpleRequestController`, whose `newChecker()` returns `super.newChecker()` wrapped in a
>   checker that only counts the `ReturnCode`s it returns (INCLUDE / SKIP / END) for the current submit. No decision changes.
>   `Recorder.submitMultiActions` adds `end=<n> skip=<n>` to every `SUBMIT` line. A `CONF` line per run prints the limits the
>   live controller holds (`maxHeapSizeSubmit`, `maxHeapSizePerRequest`, `maxRowsPerRequest`, read by reflection), the write
>   buffer W, n and h, and a `DONE` line gives the submit count.
> - The filed test skeleton is used otherwise unchanged; the `@Test` methods implement B2f as amended (A3). Harness:
>   `harness/TestSubmitHeapSizeCap.java`.


**B2b. Knobs.** All are set on the `Configuration` given to `AsyncProcess` (and therefore to `SimpleRequestController`), or on `BufferedMutatorParams`.

| Run | `hbase.client.max.submit.heapsize` (C) | `max.perrequest.heapsize` | `max.perrequest.rows` | servers | write buffer W | drive | why |
|---|---|---|---|---|---|---|---|
| U0 | 1 MiB | — | — | 1 | — | `SimpleRequestController.newChecker()` called directly | the line-173 switch itself: `INCLUDE…INCLUDE, END, END…` |
| U1–U4 | 1, 4, 16, 64 MiB | 1 GiB | 10,000,000 | 1 | 1 GiB | `mutate(list)` + `flush()` | sweep C alone (other caps lifted) |
| U5 | 1 MiB | 1 GiB | 10,000,000 | 1 | 1 GiB | one 8-cell × 1 MB Put first, then 200 normal Puts, `flush()` | overshoot by one large mutation |
| U6 | 8 MiB | 4 MiB (default) | 2048 (default) | 4 | 1 GiB | rows round-robin over 4 servers, `flush()` | `END` (C) binds across servers while per-server ≤ 4 MiB |
| U7 | 64 MiB | 4 MiB | 2048 | 4 | 1 GiB | same | per-request `SKIP` binds, C does not |
| U8 | defaults (4 MiB) | defaults (4 MiB) | default | 1 | 1 GiB | `flush()` | default single-server masking (A3.7) |
| U9a/b (positive control) | 1 GiB | 1 GiB | 10,000,000 | 1 | 2 MiB / 8 MiB | `mutate(put)` one at a time, no `flush()` until `close()` | known-binding write-buffer cap moves the same recorder |

Values: 1 MiB is below and 64 MiB well above the 4 MiB default. The cap is a heap size, so powers of two keep the arithmetic exact.

**B2c. Workload.**

- **Puts:** each Put has a 5-byte row (`[bucket byte] + Bytes.toBytes(i)`), family `f`, qualifier `q` and a 10,000-byte value. Every Put has the same `h = put.heapSize()`. That is about 10.3 KB: `KeyValue` length 10,027 plus array and object overhead, plus `Mutation` overhead (`Mutation.java:443-468`, `KeyValue.java:2235-2247`). The test prints the exact `h`.
- **Size:** N = 26,000 Puts, about 268 MB total heap, for U1–U4 and U6–U8. That is about 4 × 64 MiB, so even U4 has at least 3 full submits.
- **Per-run arithmetic** (with `h ≈ 10,290`; the test recomputes it with the printed `h`):
  - **U1–U4:** each full submit takes `r = ceil(C/h)` rows: about 102, 408, 1,631, 6,522. There are `ceil(N/r)` submits: about 255, 64, 16, 4.
  - **U5:** the big Put has heap ≈ 8 MiB + overhead, which is more than C.
  - **U9:** `mutate` triggers a flush once the buffer exceeds W. With C lifted, that submit takes the whole buffer, `floor(W/h)+1` rows: about 204 for 2 MiB and 816 for 8 MiB. Use N = 8,160 (10 × 816) here.

> **A2 (2026-12-08, stage 4 audit; exact workload inputs).** Before the freeze, `harness/HCalc.java` (run on the node against
> the 2.6.7 distribution, `run1/hcalc.txt`) printed `Put.heapSize()` for the design's Puts: **h = 10,336 B** (unit rows
> `[bucket] + Bytes.toBytes(i)` and cluster rows `['a' + bucket] + Bytes.toBytes(i)` with SKIP_WAL alike, for i = 0, 1, 25,999),
> not ≈ 10,290. This is a workload input, not an observable. With it: U1–U4 take r = ceil(C/h) = 102 / 406 / 1,624 / 6,493 rows per
> full submit, in 255 / 65 / 17 / 5 submits (the filed 64 / 16 / 4 were off by one because 26,000 is not a multiple of r).
> **U5's large Put** is fixed as 8 cells with qualifiers `q0`…`q7` and 1,048,576-byte values (filed: "8-cell × 1 MB"); its heap is
> **8,389,528 B** (> C = 1 MiB, each cell below the 10 MiB `hbase.client.keyvalue.maxsize`). U9 keeps N = 8,160 (no longer 10 × r).


**B2d. Observables and instruments.**

- **Recording:** a subclass `Recorder extends AsyncProcess` overrides `submitMultiActions(...)` (`AsyncProcess.java:310-326`, the single place where a non-`ALL` submit's chosen rows end up). Per submit it records:
  - `heap` = Σ `Mutation.heapSize()` over `retainedActions`. This is exactly `SubmittedSizeChecker.heapSize` at the end of the iteration.
  - `rows`, `servers` = `actionsByServer.size()`, and `maxServerHeap` = max over servers of Σ heap in `MultiAction.actions`.
  - It returns an already-done `AsyncRequestFuture`.
- **Output:** one line per submit to stdout, `SUBMIT run=<id> i=<k> heap=<b> rows=<n> servers=<s> maxServerHeap=<b>`. It lands in `hbase-client/target/surefire-reports/org.apache.hadoop.hbase.client.TestSubmitHeapSizeCap-output.txt`.
- **U0:** records the `ReturnCode` sequence returned by the `Checker` directly.
- **Not observed:**
  - Wire bytes and real RPC buffers (cluster tier).
  - Task-count effects: the override never increments task counters, so `TaskCountChecker` always includes.

**B2e. Procedure.**

1. Write the test below into the copy (B2a). Core code:
   ```java
   package org.apache.hadoop.hbase.client;
   // imports: java.io.*, java.util.*, java.util.concurrent.*, org.apache.hadoop.conf.Configuration,
   // org.apache.hadoop.hbase.*, org.apache.hadoop.hbase.client.RequestController.ReturnCode,
   // org.apache.hadoop.hbase.ipc.RpcControllerFactory, org.apache.hadoop.hbase.util.Bytes,
   // org.apache.hadoop.hbase.testclassification.{ClientTests,SmallTests}, org.junit.jupiter.api.*, org.mockito.Mockito
   @Tag(ClientTests.TAG) @Tag(SmallTests.TAG)
   public class TestSubmitHeapSizeCap {
     static final TableName T = TableName.valueOf("capprobe");
     static final byte[] F = Bytes.toBytes("f"), Q = Bytes.toBytes("q");
     static final long MiB = 1L << 20;
     static final AsyncRequestFuture DONE = new AsyncRequestFuture() {
       public boolean hasError() { return false; }
       public RetriesExhaustedWithDetailsException getErrors() { return null; }
       public List<? extends Row> getFailedOperations() { return Collections.emptyList(); }
       public Object[] getResults() { return new Object[0]; }
       public void waitUntilDone() { }
     };
     static final class Recorder extends AsyncProcess {
       final List<long[]> subs = new ArrayList<>(); // {heap, rows, servers, maxServerHeap}
       Recorder(ClusterConnection c, Configuration conf) {
         super(c, conf, new RpcRetryingCallerFactory(conf, c.getConnectionConfiguration()),
           new RpcControllerFactory(conf));
       }
       @Override
       <CResult> AsyncRequestFuture submitMultiActions(AsyncProcessTask task, List<Action> retained,
         long ng, List<Exception> le, List<Integer> ler, Map<ServerName, MultiAction> byServer) {
         long heap = 0, maxS = 0;
         for (Action a : retained) heap += ((Mutation) a.getAction()).heapSize();
         for (MultiAction ma : byServer.values()) {
           long s = 0;
           for (List<Action> l : ma.actions.values()) for (Action a : l) s += ((Mutation) a.getAction()).heapSize();
           maxS = Math.max(maxS, s);
         }
         subs.add(new long[] { heap, retained.size(), byServer.size(), maxS });
         return DONE;
       }
     }
     static ClusterConnection conn(Configuration conf, int servers) throws IOException {
       ClusterConnection hc = Mockito.mock(ClusterConnection.class);
       NonceGenerator ng = Mockito.mock(NonceGenerator.class);
       Mockito.when(ng.getNonceGroup()).thenReturn(HConstants.NO_NONCE);
       Mockito.when(hc.getNonceGenerator()).thenReturn(ng);
       Mockito.when(hc.getConfiguration()).thenReturn(conf);
       Mockito.when(hc.getConnectionConfiguration()).thenReturn(new ConnectionConfiguration(conf));
       RegionLocations[] locs = new RegionLocations[servers];
       for (int s = 0; s < servers; s++) {
         locs[s] = new RegionLocations(new HRegionLocation(
           new HRegionInfo(T, new byte[] { (byte) s }, new byte[] { (byte) (s + 1) }),
           ServerName.valueOf("rs" + s, 16020, 1L)));
       }
       Mockito.when(hc.locateRegion(Mockito.eq(T), Mockito.any(byte[].class), Mockito.anyBoolean(),
         Mockito.anyBoolean(), Mockito.anyInt()))
         .thenAnswer(inv -> locs[((byte[]) inv.getArgument(1))[0]]);
       return hc;
     }
     static Put put(int i, int servers, int valueLen) {
       byte[] row = Bytes.add(new byte[] { (byte) (i % servers) }, Bytes.toBytes(i));
       return new Put(row).addColumn(F, Q, new byte[valueLen]);
     }
     /** returns the per-submit records; flushMode true = mutate(list)+flush, false = mutate one by one */
     static List<long[]> run(String id, long c, long perReq, long perRows, int servers, long w,
       List<Put> puts, boolean flushMode) throws Exception {
       Configuration conf = HBaseConfiguration.create();
       if (c > 0) conf.setLong("hbase.client.max.submit.heapsize", c);
       if (perReq > 0) conf.setLong("hbase.client.max.perrequest.heapsize", perReq);
       if (perRows > 0) conf.setLong("hbase.client.max.perrequest.rows", perRows);
       ClusterConnection hc = conn(conf, servers);
       Recorder ap = new Recorder(hc, conf);
       ExecutorService pool = Executors.newFixedThreadPool(2);
       BufferedMutatorParams p = new BufferedMutatorParams(T).pool(pool).writeBufferSize(w);
       try (BufferedMutatorImpl m = new BufferedMutatorImpl(hc, p, ap)) {
         if (flushMode) { m.mutate(puts); m.flush(); } else { for (Put x : puts) m.mutate(x); }
       }
       pool.shutdownNow();
       int k = 0;
       for (long[] s : ap.subs) System.out.printf("SUBMIT run=%s i=%d heap=%d rows=%d servers=%d maxServerHeap=%d%n",
         id, k++, s[0], s[1], s[2], s[3]);
       return ap.subs;
     }
     // @Test methods U0..U9 build the puts per B2c, call run(...), print h = puts.get(0).heapSize(),
     // and assert the B2f predictions.
   }
   ```
   - Close the `BufferedMutatorImpl` before shutting down its pool. The `try` block does this, because `close()` flushes and the pool was passed in, so it is not closed by the mutator.
   - U0 is a separate `@Test`:
     ```
     Checker ck = new SimpleRequestController(conf).newChecker();
     loop: ck.canTakeRow(loc0, put)
     ```
     with C = 1 MiB and caps lifted. Record the codes for 200 Puts.
2. Run each test:
   ```
   cd $WORK/hbase-src
   mvn -pl hbase-client test -Dtest=TestSubmitHeapSizeCap -Dhadoop.profile=3.0
   ```
3. Collect `grep '^SUBMIT\|^h=' hbase-client/target/surefire-reports/*TestSubmitHeapSizeCap-output.txt` into a table with one row per run: max, min and median `heap`, the number of submits, and `rows` of full submits.

**B2f. Predictions** (`h` = printed Put heap ≈ 10,290 B; "full" = every submit but the last).

- **U0:** the first `ceil(C/h)` calls (≈ 102) return `INCLUDE`. Call `ceil(C/h)+1` returns `END`, and every later call returns `END` (`isEnd`).
- **U1–U4:**
  - Every full submit has `rows = ceil(C/h)` and `heap = ceil(C/h)·h`, which is in `[C, C + h)`.
  - The last submit has `heap ≤` that. Max `heap` over the run is `< C + h`.
  - Submit counts are `ceil(26000/ceil(C/h))`, about 255, 64, 16, 4.
  - `heap/C` is constant within `[1, 1 + h/C)`: max heap grows ×4 per step (≈ 1.05 MB, 4.20 MB, 16.78 MB, 67.11 MB).
- **U5:** the first submit has exactly 1 row with `heap` = big-Put heap (≈ 8.4 MB > C). That is the one-mutation overshoot. Later submits behave as in U1.
- **U6:**
  - Full submits have `heap ∈ [8 MiB, 8 MiB + h)`, `servers = 4` and `maxServerHeap ≈ 2 MiB` (≤ 4 MiB).
  - Submit count ≈ 26000/816 ≈ 32.
- **U7:**
  - Full submits have `heap ≈ 4 × floor(4MiB/h)·h ≈ 16.8 MB`, much less than C = 64 MiB, and `maxServerHeap ≤ 4 MiB`.
  - Changing C between 16 MiB and 64 MiB leaves this unchanged, because the per-request cap binds.
- **U8:** full submits have `rows = floor(4MiB/h)` (≈ 407) and `heap < 4 MiB`. No `END` occurs (A3.7).
- **U9a/b (control):**
  - Full submits have `rows = floor(W/h)+1` (≈ 204 / 816) and `heap ∈ (W, W + h]`: about 2.1 MB and about 8.4 MB.
  - So heap per submit follows W when C is lifted.
- **What refutes the claim:**
  - Any U1–U4 full submit with `heap ≥ C + h`.
  - Full submits with `heap < C` while unsent rows remain and no other cap binds.
  - U1–U4 max heaps that do not scale with C.

> **A3 (2026-12-08, stage 4 audit; exact predictions and verdict rows for B2f/B2g).** With h = 10,336 (A2), N = 26,000,
> N9 = 8,160. "Full" = every submit but the last. `end`/`skip` = the `ReturnCode` counts of A1. Tag **V** = verdict condition,
> **C** = validity/control condition, **T** = trace check (recorded as a finding; it does not decide the verdict, because it tests
> A3.7's interaction with the per-request cap, not B1).
>
> | Run | Prediction (exact) | Tag |
> |---|---|---|
> | U0 (C = 1 MiB, caps lifted, 200 Puts) | codes `INCLUDE`×102 then `END`×98 | V |
> | U1 (C = 1 MiB) | 255 submits; full: rows 102, heap 1,054,272 ∈ [C, C+h), end = 1; last: 92 rows, end = 0 | V |
> | U2 (4 MiB) | 65 submits; full: rows 406, heap 4,196,416, end = 1; last 16 rows, end = 0 | V |
> | U3 (16 MiB) | 17 submits; full: rows 1,624, heap 16,785,664, end = 1; last 16 rows | V |
> | U4 (64 MiB) | 5 submits; full: rows 6,493, heap 67,111,648, end = 1; last 28 rows | V |
> | U5 (C = 1 MiB; big Put then 200 Puts) | 3 submits: (1 row, heap 8,389,528, end 1), (102, end 1), (98, end 0) | V |
> | U6 (C = 8 MiB, per-request defaults, 4 servers) | 33 submits; full: rows 812, heap 8,392,832 ∈ [C, C+h), servers 4, maxServerHeap ≤ 4 MiB, end 1; last 16 rows. (T: maxServerHeap = 203·h = 2,098,208) | V |
> | U7 (C = 64 MiB, per-request defaults, 4 servers) | 17 submits; full: rows 1,620 (405 per server), heap 16,744,320 < C, maxServerHeap ≤ 4 MiB, end 0 everywhere; last 80 | T |
> | U8 (all defaults, 1 server) | 65 submits; full: rows 405, heap 4,186,080 < 4 MiB, end 0 everywhere; last 80 | T |
> | U9a (W = 2 MiB, C and per-request 1 GiB) | 41 submits; full: rows 203, heap 2,098,208 ∈ (W, W+h]; last 40 | C (positive control) |
> | U9b (W = 8 MiB) | 11 submits; full: rows 812, heap 8,392,832 ∈ (W, W+h]; last 40 | C |
> | every run | the `CONF` line shows the configured limits in the live controller (U8: 4 MiB / 4 MiB / 2048) | C |
>
> **Noise allowance:** none. Every unit quantity is integer arithmetic on `heapSize()` in one thread; no heap is sampled.
> **Retained copies:** the unit tier reads the operand (the sum the checker compares), so copies do not enter its numbers; the
> copies of a submit's bytes (client cell block, RegionServer request buffer) are counted in A6 for the cluster tier.
>
> **Verdict rows (replace B2g's meanings for the verdict; B2g's table stays as the reading guide):**
> - **Confirmed — caps:** every V and C row holds (U0 and U5 exact; U1–U4 full submits exactly r rows with heap in [C, C+h) and one
>   `END` each, so the submitted heap follows C ×4 per step; U6 the same across 4 servers; U9 follows W).
> - **Refuted — does not cap:** any full submit with heap ≥ C + h in U1–U4/U6 (all mutations equal), or U1–U4 full-submit rows not
>   following ceil(C/h) (for example flat) while U9 follows W, or no `END` in full U1–U4 submits that stop with rows left.
> - **Not confirmed:** U1–U4 full submits with heap < C and rows left, with no `END` (another checker binds although the `CONF` line
>   shows the caps lifted), or any other V row missed in a way that is neither of the above.
> - **Invalid:** a C row fails (the `CONF` line does not show the configured values, U9 does not follow W), or the tests do not run.
> - T rows that miss are recorded as findings about A3.7; they do not change the verdict.


**B2g. Readings.**

| Observation | Meaning |
|---|---|
| U1–U4 full-submit heap in `[C, C+h)` and scaling ×4 per step, counts ≈ 255/64/16/4 | claim confirmed at the operand level |
| Some full submit `heap ≥ C + h` (with all mutations ≤ h) | claim refuted: the check lets more than one row past the limit |
| Full submits `heap < C` in U1–U4 with rows left unsent | another checker binds (inspect `servers`/rows; check that the caps were lifted); claim not confirmed as stated |
| U5 first submit = 1 row of 8 MB | overshoot = one mutation, as predicted in A3.6 (not a refutation) |
| U6 sum ≈ 8 MiB across 4 servers, U7 ≈ 16.8 MB independent of C | `END` (C) versus `SKIP` (per-request) behave as traced at line 173 |
| U8 has no submit reaching 4 MiB | default single-server masking confirmed |
| U9 heap follows W but U1–U4 do not follow C | the recorder works; the C path is ineffective → refuted |
| U9 does not follow W either | the instrument is broken; no conclusion |

**B2h. Controls.**

- U9 checks that the recorder sees a known cap move.
- U7 versus U6 separates the `END` from the `SKIP` checkers.
- U0 tests the given line directly, without `AsyncProcess`.
- Identical Puts make `h` constant, so row counts are exact integers.
- The override bypasses task counters, so `TaskCountChecker` cannot produce `SKIP`s. Check this: `servers` and `rows` match the predictions, and in U1–U4 there are no submits with fewer rows than predicted, except the last.

### B3. Cluster tier

Run real HMaster and RegionServer(s) from the 2.6.7 distribution and a small Java client using `BufferedMutator`. Measure the per-call multi request bytes on the client (`MetricsConnection` multi `reqHist`) and on the RegionServer (`requestSize`/`receivedBytes` IPC metrics).

**B3a. Environment and build.**

- **Host:** one Linux host with ≥ 16 GB RAM and ≥ 20 GB free on local disk at `$RUN` (not shared storage; check `df -h`). JDK 8.
- **Build** in the local copy from B2a:
  ```
  cd $WORK/hbase-src
  mvn clean install -DskipTests -Dhadoop.profile=3.0
  mvn package assembly:single -DskipTests -Dhadoop.profile=3.0
  RUN=$WORK/run; mkdir -p $RUN
  tar xzf hbase-assembly/target/hbase-2.6.7-bin.tar.gz -C $RUN    # use the produced tarball name
  HB=$RUN/hbase-2.6.7
  ```
- **Daemons:** pseudo-distributed on the local filesystem, with HBase-managed ZooKeeper: HMaster, 1 RegionServer (a second one for K8 via `bin/local-regionservers.sh start 1`, ports 16021/16031), and ZooKeeper.
- **`$HB/conf/hbase-site.xml`:**
  ```xml
  <property><name>hbase.cluster.distributed</name><value>true</value></property>
  <property><name>hbase.rootdir</name><value>file:///RUN/rootdir</value></property>   <!-- replace RUN with $RUN -->
  <property><name>hbase.tmp.dir</name><value>RUN/tmp</value></property>
  <property><name>hbase.zookeeper.property.dataDir</name><value>RUN/zk</value></property>
  <property><name>hbase.unsafe.stream.capability.enforce</name><value>false</value></property>
  ```
  - The WAL goes under `hbase.rootdir` (no separate `hbase.wal.dir`).
  - Do not put any `hbase.client.max.*` key here: the client sets them itself (B3b), so daemons never need a restart between runs.
- **`$HB/conf/hbase-env.sh`:**
  ```
  export HBASE_HEAPSIZE=2g
  export HBASE_LOG_DIR=$RUN/logs
  export HBASE_PID_DIR=$RUN/pids
  export HBASE_MANAGES_ZK=true
  ```
  2 GB per daemon: a 64 MiB request plus memstore fits easily.
- **Client:** `SubmitCapProbe.java` (below), compiled against `$HB/bin/hbase classpath` and run with `-Xmx2g`.
  ```java
  package org.apache.hadoop.hbase.client;   // same package: reads MetricsConnection.CallTracker.reqHist
  import com.codahale.metrics.Histogram; import com.codahale.metrics.Snapshot;
  import java.util.*; import org.apache.hadoop.conf.Configuration;
  import org.apache.hadoop.hbase.*; import org.apache.hadoop.hbase.util.Bytes;
  public class SubmitCapProbe {
    // args: mode(bm|putlist) nPuts valueLen writeBuffer buckets [key=value ...]
    public static void main(String[] a) throws Exception {
      Configuration conf = HBaseConfiguration.create();
      String mode = a[0]; int n = Integer.parseInt(a[1]); int vlen = Integer.parseInt(a[2]);
      long w = Long.parseLong(a[3]); int buckets = Integer.parseInt(a[4]);
      for (int i = 5; i < a.length; i++) { String[] kv = a[i].split("=", 2); conf.set(kv[0], kv[1]); }
      conf.setBoolean("hbase.client.metrics.enable", true);
      TableName t = TableName.valueOf("capprobe");
      byte[] f = Bytes.toBytes("f"), q = Bytes.toBytes("q");
      try (Connection c = ConnectionFactory.createConnection(conf)) {
        List<Put> puts = new ArrayList<>(n);
        for (int i = 0; i < n; i++) {
          byte[] row = Bytes.add(new byte[] { (byte) ('a' + i % buckets) }, Bytes.toBytes(i));
          Put p = new Put(row).addColumn(f, q, new byte[vlen]); p.setDurability(Durability.SKIP_WAL);
          puts.add(p);
        }
        System.out.println("h=" + puts.get(0).heapSize());
        long t0 = System.nanoTime();
        if (mode.equals("bm")) {
          try (BufferedMutator m = c.getBufferedMutator(new BufferedMutatorParams(t).writeBufferSize(w))) {
            for (Put p : puts) m.mutate(p);
            m.flush();
          }
        } else {
          try (Table tb = c.getTable(t)) { tb.put(puts); }
        }
        MetricsConnection mc = ((ClusterConnection) c).getConnectionMetrics();
        Histogram rq = mc.getMultiTracker().reqHist; Snapshot s = rq.getSnapshot();
        Snapshot na = mc.getNumActionsPerServerHist().getSnapshot();
        System.out.printf("multiCalls=%d reqMax=%d reqMin=%d reqMedian=%.0f actionsMax=%d actionsMedian=%.0f ms=%d%n",
          rq.getCount(), s.getMax(), s.getMin(), s.getMedian(), na.getMax(), na.getMedian(),
          (System.nanoTime() - t0) / 1000000);
      }
    }
  }
  ```
  - Compile: `mkdir -p $RUN/probe && javac -cp "$($HB/bin/hbase classpath)" -d $RUN/probe SubmitCapProbe.java`
  - Run: `HBASE_CLASSPATH=$RUN/probe HBASE_OPTS=-Xmx2g $HB/bin/hbase org.apache.hadoop.hbase.client.SubmitCapProbe <args>`
  - The multi request-size histogram is filled per call from the bytes actually written (`NettyRpcDuplexHandler.java:106` / `BlockingRpcConnection.java:746` → `AbstractRpcClient.java:388` → `MetricsConnection.java:815-817`).
  - Its reservoir (1028 samples) holds every call in these runs (≤ about 260 calls).

> **A4 (2026-12-08, stage 4 audit; B3a environment, runbook defects found before any run).**
> - Paths: run folder `R=/mydata/jingsong-s4-hbase/hbase.client.max.submit.heapsize-canTakeRow-maxHeapSizeSubmit-run1/cluster` on
>   `pc99`. No build: the distribution is a copy of the node's built `/mydata/jingsong-s4-hbase/hbase-2.6.7` (environment.md §3–4;
>   the filed `mvn clean install` + `assembly:single` from the case copy would overwrite the shared `~/.m2` and is not used).
> - Daemons: pseudo-distributed as filed (HBase-managed ZooKeeper, HMaster, one RegionServer on 16020/16030), but **started with
>   `hbase-daemon.sh start zookeeper|master|regionserver`**: `start-hbase.sh` in distributed mode uses ssh to localhost, which fails
>   on these nodes (environment.md §4). The second RegionServer: `local-regionservers.sh start 1` (16021/16031; it uses
>   `hbase-daemon.sh`, no ssh). Stop: `local-regionservers.sh stop 1`, `hbase master stop --shutDownCluster`,
>   `hbase-daemon.sh stop zookeeper`, then wait for every JVM whose arguments contain the run folder (not the pid file).
> - `hbase-site.xml` = the shipped file with `hbase.cluster.distributed=true`, `hbase.tmp.dir=$R/tmp`,
>   `hbase.rootdir=file://$R/rootdir`, `hbase.zookeeper.property.dataDir=$R/zk` (`hbase.unsafe.stream.capability.enforce=false`
>   is already in the shipped file). No `hbase.client.max.*` key. `hbase-env.sh` stays as shipped; the run script exports
>   `HBASE_HEAPSIZE=2g HBASE_MANAGES_ZK=true HBASE_LOG_DIR=$R/logs HBASE_PID_DIR=$R/pids HBASE_CONF_DIR=$R/conf` (same effect as
>   the filed `hbase-env.sh` lines). Daemon GC: CMS (bin/hbase default on JDK 8).
> - **Probe compile:** `hbase classpath` returns the *shaded* client (`hbase-shaded-client-2.6.7.jar`), where
>   `com.codahale.metrics` is relocated, so the filed `javac -cp "$(hbase classpath)"` cannot compile the probe, and the
>   filed run command (`bin/hbase <class>`) uses the unshaded `lib/*.jar`. The probe is compiled against
>   `hbase --internal-classpath classpath` (unshaded, the same jars `bin/hbase <class>` runs on) and run as filed:
>   `HBASE_CLASSPATH=$R/probe HBASE_OPTS=-Xmx2g bin/hbase org.apache.hadoop.hbase.client.SubmitCapProbe …` (client JVM: `-Xmx2g`,
>   Parallel GC).
> - The probe also prints a `CONF` line (the keys it set), `MUTATOR <class> writeBufferSize=<W>`, and `REQVALUES`/`ACTVALUES`:
>   every sampled per-call request size and action count (the reservoir keeps all calls when there are fewer than 1,028; the
>   line also prints count and sample size so this is checked). Harness: `harness/SubmitCapProbe.java`, `harness/cluster-run.sh`.


**B3b. Knobs.**

- All client-side keys are passed as `key=value` args, so no restart is needed.
- **K1–K4:** C = `hbase.client.max.submit.heapsize` ∈ {1048576, 4194304, 16777216, 67108864}, with `hbase.client.max.perrequest.heapsize=1073741824` and `hbase.client.max.perrequest.rows=10000000`. W = 536870912 (512 MiB, larger than the whole run, so all sending happens in `flush()` submits).
- **K5:** C = 64 MiB, per-request keys left at their defaults (4 MiB, 2048).
- **K6a/K6b (positive control):** C = per-request = 1 GiB, W = 4194304 / 16777216.
- **K7 (bypass):** `putlist` mode, C = 1 MiB, other keys default.
- **K8 (two RegionServers, all defaults; C = 4 MiB):**
  - **K8a:** defaults.
  - **K8b:** C = 64 MiB.
  - **K8c:** C = 1 MiB.

**B3c. Workload.**

- **Table:** single region, splits disabled, so no split retries disturb request sizes:
  ```
  echo "create 'capprobe', 'f', {SPLIT_POLICY => 'org.apache.hadoop.hbase.regionserver.DisabledRegionSplitPolicy'}" | $HB/bin/hbase shell -n
  ```
  For K8 use `SPLITS => ['b']` as well, then move one region to the second RegionServer (B3e).
- **Puts:** `vlen` = 10000, `buckets` = 1 (2 for K8). N = 26,000 for K1–K5 and K8 (≈ 268 MB heap, ≈ 261 MB on the wire). N = 8,160 for K6, N = 2,000 for K7.
- **Arithmetic:**
  - **K1–K4:** the wire size per Put is `w ≈ 10,050 B` (cell block 4 + 10,027 + about 20 bytes of `MutationProto`/`Action`). The heap is `h ≈ 10,290`, so wire/heap ≈ 0.977. A submit of `ceil(C/h)` rows is about `0.977 × C` wire bytes. 64 MiB is far below the RegionServer's 256 MiB `hbase.ipc.max.request.size`.
  - **K7:** 2,000 × 10,050 ≈ 20.1 MB in one call. That is above C and the 4 MiB per-request cap, and below 256 MiB.
  - **Duration:** each run takes well under a few minutes on local disk.
- **Disk:** SKIP_WAL plus truncation between runs keeps usage at ≤ about 300 MB per run.

**B3d. Observables and instruments.**

1. **Client (primary):** `multiCalls`, `reqMax`/`reqMin`/`reqMedian` (wire bytes per multi RPC), and `actionsMax`/`actionsMedian` (rows per server per call), from the probe's output.
2. **RegionServer (actual memory per call):** read `curl -s 'http://localhost:16030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=IPC'` (16031 for the second RegionServer) right before and right after each run.
   - Δ`receivedBytes` and Δ`requestSize_num_ops` are cumulative counters, and are reliable.
   - Also poll `requestSize_max` every 1 s during the run (`while sleep 1; do curl …; done > $RUN/k<id>.jmx`). This histogram is reset at each metrics snapshot (`HistogramImpl.java:80-81`), so the max of the polled values is a **lower bound** on the true per-call max.
   - Take an idle baseline: the same Δ over 60 s with no client running, to subtract background calls.
3. **Not directly observable:**
   - The transient client-side request buffer: Netty/heap ByteBufs, freed after the write.
   - The RegionServer's per-call buffer lifetime.
   - The request byte counts above stand in for both.
   - `queueSize` (`MetricsHBaseServerSource.java:57-58`) is an instantaneous gauge and would rarely catch a call. Record it optionally.

**B3e. Procedure.**

1. Check the ports: `ss -ltn | grep -E ':(2181|16000|16010|16020|16021|16030|16031)\b'` should print nothing.
2. Start: `$HB/bin/start-hbase.sh`. Then `jps` should show `HMaster`, `HRegionServer`, `HQuorumPeer`.
3. Create the table (B3c). Take a JMX baseline (B3d.2).
4. For each of K1–K6, in order:
   1. Snapshot JMX (`before`) and start the 1-s poller.
   2. Run the probe, e.g. for K2:
      ```
      HBASE_CLASSPATH=$RUN/probe HBASE_OPTS=-Xmx2g $HB/bin/hbase org.apache.hadoop.hbase.client.SubmitCapProbe \
        bm 26000 10000 536870912 1 hbase.client.max.submit.heapsize=4194304 \
        hbase.client.max.perrequest.heapsize=1073741824 hbase.client.max.perrequest.rows=10000000 | tee $RUN/k2.out
      ```
      K6: `bm 8160 10000 4194304 1 hbase.client.max.submit.heapsize=1073741824 hbase.client.max.perrequest.heapsize=1073741824 hbase.client.max.perrequest.rows=10000000`.
   3. Stop the poller and snapshot JMX (`after`).
   4. Check the RegionServer log for retries: `grep -c 'RegionTooBusyException\|CallQueueTooBigException\|RequestTooBig' $RUN/logs/*regionserver*.log` should be 0. Otherwise repeat the run after `flush 'capprobe'`.
   5. `echo "truncate 'capprobe'" | $HB/bin/hbase shell -n`. Truncate keeps the descriptor and its split policy.
5. K7: `putlist 2000 10000 0 1 hbase.client.max.submit.heapsize=1048576`.
6. Run K8:
   1. `$HB/bin/local-regionservers.sh start 1`.
   2. Recreate the table with `SPLITS => ['b']`.
   3. In `hbase shell`, use `list_regions 'capprobe'` to get the encoded name of the `b…` region, then `move '<encoded>', '<host>,16021,<startcode>'`. The server name is in `status 'simple'`.
   4. Confirm with `list_regions` that the two regions are on different servers.
   5. Run `bm 26000 10000 536870912 2 [C]` with the default per-request keys, for C = default / 64 MiB / 1 MiB, truncating between runs with `truncate_preserve 'capprobe'`.
   6. Read both RegionServers' JMX.

> **A5 (2026-12-08, stage 4 audit; B3c/B3e table set-up and order).** The table operations go through a small Admin-API tool,
> `harness/CapAdmin.java` (`create1`, `truncate1`, `create2`, `truncate2`, `regions`), instead of parsing `hbase shell` output:
> `create1` = `create 'capprobe', 'f'` with `DisabledRegionSplitPolicy` (as filed); `truncate1` = disable + `truncateTable(preserveSplits
> = true)` (the shell's `truncate_preserve`); `create2` = the same table with split key `b`, **balancer switched off** (else the
> balancer may move a region back during K8), then each region placed (start `''` → the RegionServer on 16020, start `b` → 16021)
> and the placement printed; `truncate2` = truncate preserving splits, then the same placement check and moves (truncate
> re-assigns the regions, possibly both to one server). Order: idle baseline (60 s), K1, K2, K3, K4, K5, K6a, K6b, K7 (one
> RegionServer, `truncate1` after each), then the second RegionServer, `create2`, K8a, K8b, K8c (`truncate2` between). The JMX
> snapshots and the 1-s poller read RegionServer IPC attributes `receivedBytes`, `RequestSize_num_ops`, `RequestSize_max`
> (case as served by `/jmx`). Per run the script records the count of RegionServer pushback lines (`RegionTooBusyException`,
> `CallQueueTooBigException`, `RequestTooBig`, `Over memstore limit`, `Blocking updates`) and client retry lines
> (`attempt=n/m failed`, `Exception`). A run with any of them is repeated once after a truncate (B3e.4); if it recurs the run is
> invalid.

> **A7 (2026-12-08 01:44 EST, after cluster attempt 1; runbook defect, predictions and conclusions unchanged).** The RegionServer
> `/jmx` values are refreshed only about every 10 s (the metrics source caches its attributes), so a snapshot taken 2 s after a
> 5–9 s client run can still show the values from before the run (attempt 1: K1 and K8b showed Δ = 0, K8c's BEFORE read was empty).
> Fix: wait 15 s after the previous truncate before the `BEFORE` snapshot, keep the 1-s poller running 15 s after the client exits
> before the `AFTER` snapshot, and retry an empty `/jmx` answer up to 5 times (`harness/defect1-jmx-cache.diff`). The cluster tier
> restarts from its beginning; attempt 1 is kept aside and not used for the verdict.

7. Stop everything:
   1. `$HB/bin/local-regionservers.sh stop 1`
   2. `$HB/bin/stop-hbase.sh`
   3. Check `jps` shows no `HMaster`, `HRegionServer`, `HQuorumPeer` or `SubmitCapProbe`. `kill` any left by their pid files in `$RUN/pids`.

**B3f. Predictions** (`h` = printed, ≈ 10,290; `w` ≈ 10,050 = ΔreceivedBytes/N measured in K1, used for all runs).

- **K1–K4:**
  - `multiCalls = ceil(26000/ceil(C/h))`, about 255 / 64 / 16 / 4.
  - `actionsMax = ceil(C/h)`, about 102 / 408 / 1,631 / 6,522.
  - `reqMax ≈ ceil(C/h)·w`, inside `[0.95·C, C + 11 KB]`: about 1.03 MB / 4.10 MB / 16.4 MB / 65.6 MB.
  - `reqMax` scales ×4 per step. `reqMin` is the final partial call.
  - On the RegionServer, Δ`requestSize_num_ops` minus the baseline ≈ `multiCalls` (± a few meta and master calls).
  - Δ`receivedBytes` ≈ 26000·w ≈ 261 MB in every run, independent of C (conservation). The polled `requestSize_max` ≤ `reqMax`, and equals it whenever a poll window held a full call.
- **K5:** `actionsMax = floor(4MiB/h)` (≈ 407), `reqMax ≈ 4.09 MB`, `multiCalls ≈ 64`. This is the same as K2, not K4. The per-request cap binds.
- **K6a/b (control):** `actionsMax = floor(W/h)+1` (≈ 408 / 1,631) and `reqMax ≈ 4.1 MB / 16.4 MB`. This follows W.
- **K7 (bypass):** `multiCalls = 1`, `reqMax ≈ 20.1 MB` (≫ C = 1 MiB).
- **K8a (C = 4 MiB, 2 RegionServers):**
  - Each submit sends 2 calls, one per RegionServer.
  - Per call `actions ≈ ceil(C/h)/2 ≈ 204` and `reqMax ≈ 2.05 MB`.
  - The per-submit sum is ≈ 4.1 MB. `multiCalls ≈ 2·64 = 128`.
- **K8b (C = 64 MiB):** per call ≈ 407 actions and ≈ 4.09 MB (the per-request cap), ≈ 8.2 MB per submit. Not 32 MiB per call.
- **K8c (C = 1 MiB):** per call ≈ 51 actions, ≈ 0.51 MB, `multiCalls ≈ 510`.
- **What refutes the claim:**
  - K1–K4 `reqMax` that does not scale with C, or exceeds `C + one Put's wire size` by more than protobuf framing (> 1%).
  - K8a/K8c per-call sizes that do not follow C.

> **A6 (2026-12-08, stage 4 audit; exact predictions and verdict rows for B3f/B3g).** h = 10,336 (A2). M = number of submits.
> Per-call wire bytes: the cell block is exactly 10,031 B per Put (`KeyValueCodec`: 4-byte length + 8 + 19-byte key + 10,000), plus
> a few tens of bytes of `MutationProto`/`Action` per Put and a per-call header, so the bytes per action lie in [10,031, h]; the
> bands below use only that, not a K1 measurement (the filed "w measured in K1, used for all runs" is dropped).
>
> **Task-counter race (source, counted before the freeze).** `doFlush` starts the next submit as soon as `waitUntilDone()`
> returns, but the per-region task counter is decremented a moment later in the pool thread's `finally`
> (`AsyncRequestFutureImpl.java:245-246`). If the next submit's checker runs first, `TaskCountChecker` SKIPs that region's first
> rows (`SimpleRequestController.java:422-425`, per-region limit 1). Those rows go back to the queue tail; the submit still takes
> r rows if enough remain, so only the last one or two submits can split. Allowance: +2 calls (one server), +4 calls (two servers),
> and in K8 a per-call imbalance between the two servers (the per-submit total is unchanged). The unit tier has no task counters.
>
> **Retained copies (counted before the freeze).** Per call the client builds one cell block (r × 10,031 B, a Netty buffer) and a
> small protobuf; the RegionServer reads the call into one request buffer of the call's size (`RequestSize`). These two copies are
> what "multi-RPC request bytes per submit" measures, so the bands are on per-call bytes, and no heap total is banded. The Puts
> themselves stay in the client's write buffer (W = 512 MiB, by design outside this cap, A2/A4 of the file); memstore copies on
> the RegionServer are outside the cap (A4). A completed call's cell block may stay referenced for a while (order-5/6 lesson);
> it is not measured. **Noise allowance:** none needed for counts (exact integers from the client metrics); the per-call byte
> bands carry ±1% for framing; the polled RegionServer `RequestSize_max` is a lower bound only (B3d.2).
>
> | Run | Prediction | Tag |
> |---|---|---|
> | K1 (C = 1 MiB) | actionsMax = 102; multiCalls ∈ [255, 257]; ≥ 252 calls with exactly 102 actions; reqMax ∈ [0.95 C, 1.01 (C+h)] = [996,147, 1,069,501] | V |
> | K2 (4 MiB) | actionsMax = 406; multiCalls ∈ [65, 67]; ≥ 62 calls of 406; reqMax ∈ [3,984,589, 4,246,686] | V |
> | K3 (16 MiB) | actionsMax = 1,624; multiCalls ∈ [17, 19]; ≥ 14 calls of 1,624; reqMax ∈ [15,938,355, 16,955,428] | V |
> | K4 (64 MiB) | actionsMax = 6,493; multiCalls ∈ [5, 7]; ≥ 2 calls of 6,493; reqMax ∈ [63,753,421, 67,790,392] | V |
> | K1–K4 | polled RegionServer `RequestSize_max` ≤ 1.01 (C+h) | V |
> | K5 (C = 64 MiB, per-request defaults) | actionsMax = 405; multiCalls ∈ [65, 67]; reqMax ≤ 1.01 × 4 MiB | T |
> | K6a (W = 4 MiB, C = per-request = 1 GiB, N = 8,160) | actionsMax = 406; multiCalls ∈ [21, 22]; reqMax ∈ [0.95 W, 1.01 (W+h)] | C (positive control) |
> | K6b (W = 16 MiB) | actionsMax = 1,624; multiCalls ∈ [6, 7]; reqMax ∈ [0.95 W, 1.01 (W+h)] | C |
> | K7 (`Table.put(List)`, 2,000 Puts, C = 1 MiB) | multiCalls = 1; actionsMax = 2,000; reqMax ∈ [20,062,000, 20,878,720] (≫ C) | T (bypass check) |
> | K8a (2 RS, all defaults, C = 4 MiB) | multiCalls ∈ [130, 134]; per-call actions median ∈ [201, 205] (≈ r/2 = 203), max ≤ 406 and < 405; reqMax ≤ 1.01·406·h | V |
> | K8b (2 RS, C = 64 MiB) | actionsMax = 405 and median 405 (per-request cap per server); multiCalls ∈ [66, 70]; reqMax ≤ 1.01 × 4 MiB | T |
> | K8c (2 RS, C = 1 MiB) | multiCalls ∈ [510, 514]; median ∈ [49, 53] (≈ 51); max ≤ 102; reqMax ≤ 1.01·102·h | V |
> | every run | client exit 0, no retry/exception line, `MUTATOR …BufferedMutatorImpl` (bm runs), every call sampled and Σ actions = n; RegionServer Δ`receivedBytes` (summed) ∈ [n·10,031, 1.01·n·h + 2 MiB]; K8: each RegionServer 40–60% of the bytes; no pushback line | C |
>
> Informative (not banded): RegionServer Δ`RequestSize_num_ops` against multiCalls (it also counts meta and master calls), reqMin,
> run time, bytes per action at the largest call.
>
> **Verdict rows (B3g, as amended):**
> - **Confirmed — caps:** all V and C rows hold: per-call actions and bytes follow C ×4 per step (K1–K4), stop exactly at ceil(C/h)
>   rows with the rest sent in later calls (the `END` arm; the unit tier observes it directly), the RegionServer never sees more than
>   1.01 (C+h), and across two servers the submit is split ≈ C/2 per call (K8a, K8c), while K6 follows W.
>   **Effect:** `caps`; if K7 sends its 2,000 Puts in one ≈ 20 MB call, the recorded bypass makes the effect
>   `caps only on some paths (bypass)` (verdict still Confirmed: B1 is scoped to `BufferedMutator`).
> - **Refuted — does not cap:** K1–K4 actionsMax/reqMax flat or not following C while K6 follows W; any K1–K4 reqMax or polled
>   RegionServer `RequestSize_max` above 1.01 (C+h); K8c per-call sizes that do not follow C.
> - **Not confirmed:** another V row missed (counts outside the race allowance, reqMax below 0.95 C, K8 medians off) with the cap
>   bands otherwise holding, or a run still invalid after one repeat.
> - **Invalid:** a C row fails: K6 does not follow W, the `CONF`/`MUTATOR` lines do not match, data did not arrive (conservation),
>   or the daemons/table placement could not be set up.
> - T rows that miss are recorded as findings (K5/K8b: A3.7's per-request masking; K7: the bypass).


**B3g. Readings.**

| Observation | Meaning |
|---|---|
| K1–K4 `reqMax`/`actionsMax`/`multiCalls` as predicted; RegionServer Δcalls match; Δbytes constant | claim confirmed: multi request memory per submit follows C |
| K1–K4 `reqMax` flat (for example ≈ 4 MB throughout) while K6 moves with W | claim refuted: C does not govern request size (check that the args reached the client conf: `actionsMax` should differ between runs) |
| Some `reqMax > C + w` (beyond about 1% framing) | claim refuted: overshoot beyond one mutation |
| K6 does not follow W | instrument or setup broken; no conclusion |
| K5 ≈ 4 MB and K8b ≈ 4 MB per call | per-request cap governs on a single server, as traced (A3.7) |
| K8a/K8c per-call ≈ C/2 | the `END` arm at line 173 binds across servers, also under defaults |
| K7 single ≈ 20 MB call | `Table.put(List)` bypasses the cap (A3.6), as predicted; not a refutation of B1 (which is scoped to `BufferedMutator`) |
| Extra calls with retries in the RegionServer log | resent actions skip the checker; discard and rerun |

**B3h. Controls.**

- K6 is the positive control: the same client, table and instruments, where the write-buffer cap is known to bind.
- The idle JMX baseline removes background RPCs.
- The Δ`receivedBytes` conservation check shows that all data arrived in every run, so smaller requests mean more calls, not lost data.
- A single region with splits disabled and SKIP_WAL removes split and WAL-sync retries.
- Daemon configuration is unchanged across runs, so only the client knob differs.
- K5 and K8b separate the per-request cap from C.

**B4. Risks and cleanup.**

- **Disk:** at most about 300 MB of HFiles per run under `$RUN/rootdir`, truncated between runs. `rm -rf $RUN/rootdir $RUN/zk $RUN/tmp $RUN/logs` at the end. Never use shared storage.
- **Memory:** about 2 GB per daemon (3 to 4 daemons) plus a 2 GB client. Unit tests stay within about 2.2 GB.
- **Ports:** 2181 and 16000/16010/16020/16021/16030/16031. Check them before starting (B3e.1). If another user holds them, change `hbase.zookeeper.property.clientPort`, `hbase.master.port` and `hbase.regionserver.port` and the info ports in `hbase-site.xml`.
- **Leftover processes:** run `stop-hbase.sh` and `local-regionservers.sh stop 1`, then check `jps`. Unit tier: surefire forks exit on their own. Check `jps` for leftover `surefirebooter` processes.
- **Source tree:** build only in `$WORK/hbase-src`. Delete `$WORK` when done.

## C. Sources read

- `hbase-client/src/main/java/org/apache/hadoop/hbase/client/SimpleRequestController.java`
- `hbase-client/src/main/java/org/apache/hadoop/hbase/client/RequestController.java`
- `hbase-client/src/main/java/org/apache/hadoop/hbase/client/RequestControllerFactory.java`
- `hbase-client/src/main/java/org/apache/hadoop/hbase/client/AsyncProcess.java`
- `hbase-client/src/main/java/org/apache/hadoop/hbase/client/AsyncRequestFutureImpl.java` (`sendMultiAction`, `getNewMultiActionRunnable`)
- `hbase-client/src/main/java/org/apache/hadoop/hbase/client/AsyncRequestFuture.java`
- `hbase-client/src/main/java/org/apache/hadoop/hbase/client/BufferedMutatorImpl.java`
- `hbase-client/src/main/java/org/apache/hadoop/hbase/client/BufferedMutatorParams.java` (setters)
- `hbase-client/src/main/java/org/apache/hadoop/hbase/client/ConnectionImplementation.java` (`getBufferedMutator`, metrics, `AsyncProcess` creation)
- `hbase-client/src/main/java/org/apache/hadoop/hbase/client/ConnectionConfiguration.java` (write buffer, max mutations)
- `hbase-client/src/main/java/org/apache/hadoop/hbase/client/HTable.java` (`SubmittedRows.ALL` call sites)
- `hbase-client/src/main/java/org/apache/hadoop/hbase/client/MultiAction.java`
- `hbase-client/src/main/java/org/apache/hadoop/hbase/client/Mutation.java` (`heapSize`)
- `hbase-client/src/main/java/org/apache/hadoop/hbase/client/MetricsConnection.java`
- `hbase-client/src/main/java/org/apache/hadoop/hbase/ipc/AbstractRpcClient.java`, `NettyRpcDuplexHandler.java`, `BlockingRpcConnection.java` (grep: request-size stats)
- `hbase-common/src/main/java/org/apache/hadoop/hbase/HConstants.java` (task-count keys)
- `hbase-common/src/main/java/org/apache/hadoop/hbase/KeyValue.java` (`heapSize`, `FIXED_OVERHEAD`)
- `hbase-common/src/main/resources/hbase-default.xml` (`hbase.client.write.buffer`, task keys, `keyvalue.maxsize`, memstore keys)
- `hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/RpcServer.java` (request size metric, `hbase.ipc.max.request.size`)
- `hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/MetricsHBaseServer.java`, `NettyRpcServerRequestDecoder.java`, `SimpleServerRpcConnection.java` (grep)
- `hbase-hadoop-compat/src/main/java/org/apache/hadoop/hbase/ipc/MetricsHBaseServerSource.java`
- `hbase-hadoop2-compat/src/main/java/org/apache/hadoop/hbase/ipc/MetricsHBaseServerSourceImpl.java`
- `hbase-hadoop2-compat/src/main/java/org/apache/hadoop/metrics2/lib/MutableHistogram.java`
- `hbase-metrics/src/main/java/org/apache/hadoop/hbase/metrics/impl/HistogramImpl.java`
- `hbase-client/src/test/java/org/apache/hadoop/hbase/client/TestSimpleRequestController.java`
- `hbase-client/src/test/java/org/apache/hadoop/hbase/client/TestAsyncProcess.java` (`MyAsyncProcess`, mock connection, `doSubmitRequest`)
- `hbase-mapreduce/src/test/java/org/apache/hadoop/hbase/PerformanceEvaluation.java` (`BufferedMutator` use, options; considered and not used as the workload)
- `hbase-assembly/pom.xml` (test jars in the distribution)
- `hbase-shell/src/main/ruby/hbase/admin.rb` (`SPLIT_POLICY`)
- `bin/hbase`, `bin/local-regionservers.sh`
- `conf/hadoop-metrics2-hbase.properties`
- `pom.xml` (`surefire.Xmx`)
- `CHANGES.md`, `RELEASENOTES.md` (HBASE-16224, HBASE-17174)
- No URLs were fetched.

## D. Stage-4 feedback

**2026-12-08, stage 4 run 1 (node `pc99`)** — results:
[`../../../stage4-runtime-verification/jingsong/results/hbase.client.max.submit.heapsize-canTakeRow-maxHeapSizeSubmit--autonomous.md`](../../../stage4-runtime-verification/jingsong/results/hbase.client.max.submit.heapsize-canTakeRow-maxHeapSizeSubmit--autonomous.md).
Amendments A1–A6 applied before the freeze (sha256 `8996a5f1f02bdc74489dff3d1eef89aad04a16ef45106f45940c3e5d9d0eb072`), A7 a
dated JMX-timing runbook fix after cluster attempt 1 (predictions unchanged).

- **Unit tier (B2): Confirmed — caps.** Every full submit took exactly ceil(C/h) rows (102 / 406 / 1,624 / 6,493 at C = 1 / 4 / 16 /
  64 MiB, h = 10,336) with heap in [C, C+h) and one `END` from the line-173 switch; U0 gave `INCLUDE`×102 then `END`×98; an 8.39 MB
  Put went alone at C = 1 MiB; the write-buffer control followed W.
- **Cluster tier (B3): Confirmed — caps only on some paths (bypass).** Per-call multi requests were 1.03 / 4.08 / 16.34 / 65.33 MB
  (0.97–0.98 × C) on the client and the RegionServer alike, never above C + one Put; with two RegionServers under the defaults each
  submit was split 2.04 + 2.04 MB; `Table.put(List)` sent 2,000 Puts as one 20.1 MB request at C = 1 MiB (the A3.6 bypass).
- **Outcome class: true positive** (estimate `positive`, effect caps, with the recorded `Table.put(List)` bypass).
- A3.7 confirmed: under the defaults on one RegionServer no `END` ever fires (the per-request cap SKIPs row 406 first: 405 rows,
  4.07 MB per call); the default C binds once rows go to two servers.
- For stage 3 (not applied): the default line in A1 could say that the default equals the per-request default and is therefore inert on
  one RegionServer; B3f's "w measured in K1" makes predictions depend on a reading (replaced by a source bound in A6).

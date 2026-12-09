# hbase.ipc.server.max.callqueue.length — verification solution  <!-- file: cases/hbase.ipc.server.max.callqueue.length-start-maxQueueLength--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | [`MasterFifoRpcScheduler.java:74`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/MasterFifoRpcScheduler.java#L74) — `new ArrayBlockingQueue<>(maxQueueLength)` in `start()`, the bounded work queue of the master's general RPC executor. The given line is not itself an `if`; the check that actually admits or rejects calls against the same operand is the `if` in the inherited helper `FifoRpcScheduler.executeRpcCall`, [`FifoRpcScheduler.java:103`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/FifoRpcScheduler.java#L103) (`if (maxQueueLength > 0 && queued >= maxQueueLength)`). The file name keeps the given location's method, `start`; the main enforcement point is `executeRpcCall` (A3). |
| Pinned source | `rel/2.6.7` |
| Session / date | agent, 2026-12-07 |
| Estimate | `positive` — the length cap bounds how many calls (queued plus running) the master's general executor holds at once, and every such call pins its whole request frame until it finishes, so master memory held by the call queue is at most `maxQueueLength` × request size; calls past the cap are rejected with `CallQueueTooBigException` and their frame is freed. (It caps memory only through that product. The byte cap `hbase.ipc.server.max.callqueue.size` is checked separately, and whichever cap is smaller binds.) |
| Ground | — |

> **Link rule.** Two places must be links, not plain `file:line`: **the constraint's
> declaration** (A1) and **the if statement** (the check; the Entry pointer row above and
> A3). Use a permalink at the pinned tag.

## A. Constraint trace

**A1. The constraint.**

- **Name:** `hbase.ipc.server.max.callqueue.length`. In the scheduler it becomes the field
  `maxQueueLength` (`FifoRpcScheduler.java:43`, inherited by `MasterFifoRpcScheduler`).
- **Kind:** configuration key.
- **First declared:** [`RpcScheduler.java:32-33`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/RpcScheduler.java#L32-L33)
  `IPC_SERVER_MAX_CALLQUEUE_LENGTH = "hbase.ipc.server.max.callqueue.length"`. There is **no
  entry** in `hbase-common/src/main/resources/hbase-default.xml` (grep finds only
  `hbase.ipc.server.callqueue.handler.factor`, `.read.ratio` and `.scan.ratio`), so only the Java
  default applies.
- **Unit:** number of RPC calls. It counts calls, not bytes.
- **Default and how it is derived:** `FifoRpcScheduler.java:49-50`:
  `conf.getInt(IPC_SERVER_MAX_CALLQUEUE_LENGTH, handlerCount * RpcServer.DEFAULT_MAX_CALLQUEUE_LENGTH_PER_HANDLER)`,
  with `DEFAULT_MAX_CALLQUEUE_LENGTH_PER_HANDLER = 10` (`RpcServer.java:114`). For the master scheduler,
  `handlerCount` is the *general* handler count `callHandlerCount` that the factory passes to
  `super(conf, callHandlerCount)` (`MasterFifoRpcScheduler.java:60`). The factory computes it at
  `MasterFifoRpcSchedulerFactory.java:37-42`: `total = hbase.regionserver.handler.count` (default 30,
  `HConstants.java:1153-1154`, same as `hbase-default.xml:199-200`);
  `rsReport = max(1, hbase.master.server.report.handler.count, default total/2)`;
  `callHandlerCount = max(1, total − rsReport)`. With all defaults that is 15 general handlers, so
  the default is `maxQueueLength = 150`. The same key, falling back to `rsReportHandlerCount × 10`,
  also sizes the second executor's queue `rsRsreportMaxQueueLength` (`MasterFifoRpcScheduler.java:62-63`).
- **How it is set:** `hbase-site.xml` of the HMaster. It is read once in the constructor into a
  `final` field. `FifoRpcScheduler` does not implement `ConfigurationObserver`: `RpcServer.onConfigurationChange`
  forwards only to schedulers that do (`RpcServer.java:321-325`), and only `SimpleRpcScheduler`
  has `onConfigurationChange` (`SimpleRpcScheduler.java:149`). So `update_config` has no effect, and
  **a master restart is needed**.
- **Precondition for this code path:** the master uses `MasterFifoRpcScheduler` only if
  `hbase.master.rpc.scheduler.factory.class` (`RSRpcServices.java:302-303`, read at
  `MasterRpcServices.java:429-436`) is set to
  `org.apache.hadoop.hbase.regionserver.MasterFifoRpcSchedulerFactory`. The default is
  `SimpleRpcSchedulerFactory` (`RSRpcServices.java:1339-1342`). The class Javadoc
  (`MasterFifoRpcScheduler.java:36-38`) says to set the key to the *scheduler* class. That is wrong:
  the value must be a `RpcSchedulerFactory` (`RSRpcServices.java:1262`, `asSubclass`).
- **Who reads it:** the HMaster (and, through `SimpleRpcScheduler`/`RpcExecutor`, every RegionServer
  that has the same key in its configuration; that use is outside this case).

**A2. What it caps.**

- **Resource:** HMaster JVM memory held by RPC calls that have been admitted to the
  general executor of `MasterFifoRpcScheduler` and not yet finished.
- **Where the memory lives:** each admitted call keeps its request frame, an RPC header plus a
  protobuf parameter of up to `hbase.ipc.max.request.size`, 256 MiB by default
  (`RpcServer.java:196`). The frame stays allocated until the call has run. It is on the heap when
  `hbase.netty.rpcserver.allocator=heap`, and in pooled direct memory under the default allocator
  (`NettyRpcServer.java:290-318`).
- **Quantity compared:** `queued = queueSize.getAndIncrement()` (`FifoRpcScheduler.java:102`).
  `queueSize` is the number of calls that have been dispatched and not yet completed, **queued plus
  running**: it is decremented only after `task.run()` returns (`FifoRpcScheduler.java:111-113`).
  So, apart from a few transient frames (A3), the memory bound is roughly
  `maxQueueLength × max request size`.

**A3. Mechanism.**

1. **Read and size the frame.** Netty reads a request frame. `NettyRpcFrameDecoder` refuses frames
   larger than `maxRequestSize` (`NettyRpcFrameDecoder.java:78-90`) and passes the frame on as a
   retained slice of the cumulation buffer (`:103`). `NettyServerRpcConnection.process` installs
   `callCleanup = buf.release()` (`NettyServerRpcConnection.java:86`). `processRequest` sets
   `totalRequestSize = buf.limit()` (`ServerRpcConnection.java:537`).
2. **Byte check (a different key).** `ServerRpcConnection.java:581-591` rejects the call if
   `totalRequestSize + callQueueSizeInBytes > maxQueueSizeInBytes`
   (`hbase.ipc.server.max.callqueue.size`, default 1 GiB, `RpcServer.java:152-153, 285-286`).
3. **Parse the parameter.** It is parsed with protobuf aliasing (`ServerRpcConnection.java:400-412`):
   for an array-backed buffer, `bytes` fields point into the frame rather than being copied.
4. **Wrap and account the call.** The `ServerCall` is wrapped in a `CallRunner`, whose constructor
   adds the call size to `callQueueSizeInBytes` (`CallRunner.java:68-70`). Then
   `scheduler.dispatch(...)` is called (`ServerRpcConnection.java:655`).
5. **Route.** `MasterFifoRpcScheduler.dispatch` (`:92-99`) sends `RegionServerReport` calls to
   `rsReportExecutor` and every other method to `executor`. Both go through
   `executeRpcCall(executor, queueSize, task)`.
6. **The check:** [`FifoRpcScheduler.java:103`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/FifoRpcScheduler.java#L103)
   `if (maxQueueLength > 0 && queued >= maxQueueLength)`.
   - **Limit reached (true):** the counter is decremented and `dispatch` returns `false`
     (`:104-105`). The connection then subtracts the size, records
     `exceptions.callQueueTooBig`, and sends `CallQueueTooBigException` ("Call queue is full …, too
     many items queued ?") (`ServerRpcConnection.java:658-664`). The response is sent and the frame
     is released through `ServerCall.done()/cleanup()` (`ServerCall.java:161-190`). The memory is not
     kept, and the client may retry.
   - **Below the limit (false):** the task goes to
     `executor.execute(...)` (`:108-115`), into the
     [`ArrayBlockingQueue` of capacity `maxQueueLength`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/MasterFifoRpcScheduler.java#L74)
     built in `start()` (`MasterFifoRpcScheduler.java:73-77`). The frame stays pinned until a
     handler has run the call. After the run, `call.cleanup()` releases it (`CallRunner.java:156`,
     then `:195`), and `queueSize` is decremented (`FifoRpcScheduler.java:113`).
7. **Role of the target line.** Because `queueSize` counts running and queued calls and is capped
   at `maxQueueLength` by step 6, the general `ArrayBlockingQueue` never holds more than
   `maxQueueLength` items. Its `CallerRunsPolicy` (`:77`) therefore cannot trigger for the general
   executor, and the capacity at line 74 is a backstop that never binds. The binding check is
   `executeRpcCall:103`.
8. **Edge values.** If the key is set to `0` or a negative value, the `if` is disabled, but line 74
   throws `IllegalArgumentException` (the `ArrayBlockingQueue` constructor requires capacity ≥ 1)
   when the RPC server starts the scheduler (`NettyRpcServer.java:342`), so the master fails to
   start. "Unlimited" is not reachable through this key.
9. **Bypass / overshoot:**
   - **RegionServerReport executor.** `executeRpcCall` compares `rsReportQueueSize` against the
     *general* `maxQueueLength`, but that executor's queue capacity is `rsRsreportMaxQueueLength`
     (`MasterFifoRpcScheduler.java:78-79`). With the key **unset** and fewer report handlers than
     general handlers, the `ArrayBlockingQueue` fills first, and the `CallerRunsPolicy` (`:82`) runs
     the report call on the calling thread, the Netty event loop. This blocks reads rather than
     growing memory. With the key **set**, both bounds equal the key. Either way, the master
     scheduler can hold up to about 2 × `maxQueueLength` calls in total: general plus report.
   - **Frames before the check.** Rejected calls have already been read in full and parsed
     (A4).
   - **Shared cumulation buffers.** Frames are retained slices of a shared cumulation buffer, so one
     admitted call can pin a buffer somewhat larger than its own frame (bounded by the cumulation
     growth step).

**A4. Other consumers.** Outside this constraint:

- The byte cap `hbase.ipc.server.max.callqueue.size`, which applies to all executors together.
- The per-frame cap `hbase.ipc.max.request.size`.
- Netty cumulation buffers holding partly received frames: one per connection, each up to the
  frame cap.
- Frames of rejected calls, held only while the event loop processes them.
- Outbound response buffers.
- Handler-side copies made while a call runs. For example, `MasterRpcServices.createTable` calls
  `ProtobufUtil.toTableDescriptor`, which copies values (`MasterRpcServices.java:704-710`).
- The `rsReportExecutor` queue (A3).
- All other master memory: procedures and the completed-procedure map, region states, the master
  local region, metrics.

**A5. Evidence beyond the source.** In-tree tests only:

- `hbase-server/src/test/java/org/apache/hadoop/hbase/ipc/TestMasterFifoRpcScheduler.java`: mock
  `CallRunner`s, two executors, and `dispatch` returning false counted as "unableToDispatch".
- `TestFifoRpcScheduler.java`: the test style (JUnit 5 tags, reflection on `executor`).

No external documentation or JIRA was relied on.

## B. Verification solution

**B1. Claim under test.** When the HMaster uses `MasterFifoRpcSchedulerFactory` and many large
non-report RPCs arrive while the general handlers are busy, the number of admitted calls
(`queueSize`) equals `min(N, L)`, where N is the number of concurrent calls and
L = `hbase.ipc.server.max.callqueue.length` (default `10 × callHandlerCount`). The master memory those
calls pin, `callQueueSizeInBytes` and the retained `byte[]` heap, grows linearly with `min(N, L)`.
Calls beyond L are rejected with `CallQueueTooBigException` and leave no retained memory. The claim
is wrong if admitted calls or retained memory keep growing with N past L, or do not change with L.

### B2. Unit tier

Three in-JVM tests in one new class:

- **U1:** the scheduler alone, with mock calls that carry a payload.
- **U2:** the RegionServerReport-path mismatch.
- **U3:** a `MiniHBaseCluster` driven through the real RPC path, measuring `callQueueSizeInBytes`.

**B2a. Environment and build.**

- JDK 8 and Maven ≥ 3.5, on a Linux host with ≥ 8 GB free RAM.
- Work only in a private copy on local disk:
  `RUN=/mydata/$USER/s4-maxcallqueuelength; mkdir -p $RUN && rsync -a ~/hbase-2.6.7/ $RUN/src/`.
- Build dependencies once:
  `cd $RUN/src && mvn -pl hbase-server -am install -DskipTests -Dhadoop.profile=3.0`.
- Test source:
  `$RUN/src/hbase-server/src/test/java/org/apache/hadoop/hbase/ipc/TestMasterFifoQueueCap.java`.
  Package `org.apache.hadoop.hbase.ipc` gives access to the protected fields `queueSize`,
  `maxQueueLength`, `executor`, `RpcServer.callQueueSizeInBytes`, and the private
  `rsReportQueueSize`/`rsReportExecutor` (through reflection, because they are
  private).
- Run:
  `mvn -pl hbase-server test -Dtest=TestMasterFifoQueueCap -Dhadoop.profile=3.0 -Dsurefire.firstPartForkCount=1`.
  If the build skips it because of the group filter, add `-PrunAllTests`.
- Default surefire heap (about 2 GB) is enough. Tag the class `@Tag(RPCTests.TAG) @Tag(MediumTests.TAG)`
  (JUnit 5, as in `TestMasterFifoRpcScheduler`).

> **A1 (2026-12-08, stage-4 audit, before any reading) — B2a runbook.** Replaces the build and run lines above.
> (1) Source: a per-case copy made with `copy-source.sh pc72:/mydata/jingsong-s4-hbase/<stem-without-suffix>-run1/src`
> (the node's pinned 2.6.7 tree with a git baseline); never `mvn install` from it: the filed
> `mvn -pl hbase-server -am install` would overwrite the shared `~/.m2` artifacts. The node's `~/.m2` already holds
> every 2.6.7 module (environment.md §3). (2) Two probe classes instead of one, both in package
> `org.apache.hadoop.hbase.ipc`: `TestMasterFifoQueueCap` (U1, U2, L = 0; `@Tag(SmallTests.TAG)`, 3-min class timeout)
> and `TestMasterFifoQueueCapMini` (U3, two mini clusters; `@Tag(MediumTests.TAG)`, 6-min class timeout,
> `HBaseJupiterExtension`) — two mini-cluster starts do not fit a Small class. (3) Run each with online Maven:
> `mvn -B -pl hbase-server test -Dtest=<Class> -Dhadoop.profile=3.0 -DfailIfNoTests=false -Dsurefire.failIfNoSpecifiedTests=false`
> (no `-o`, no `-DargLine`, no fork-count override: the module default `hbase-surefire.argLine` gives `-Xmx2200m -Xms1000m`,
> Parallel GC on JDK 8), then upstream `TestFifoRpcScheduler` as a regression check; read surefire's counts, not Maven's
> exit code. Scripted in `unit-run.sh` (`precheck` = copy + test-compile; `run`).

**B2b. Knobs.**

- **U1:** `hbase.ipc.server.max.callqueue.length` L ∈ {unset, 1, 5, 20, 60, 200}, set with
  `conf.setInt(RpcScheduler.IPC_SERVER_MAX_CALLQUEUE_LENGTH, L)` on a fresh `HBaseConfiguration`.
  - The scheduler is `new Sched(conf, callHandlerCount=1, rsReportHandlerCount=1)`.
  - "unset" tests the derived default (1 × 10 = 10).
  - 1 is the smallest legal value.
  - 5, 20 and 60 are below N, and 200 is above N, so the cap does not bind.
  - Plus L = 0, which must fail at `start()`.
- **U2:** key unset with `Sched(conf, 4, 1)` gives general cap 40 and report-queue capacity 10.
  The comparison case sets L = 5.
- **U3:** L ∈ {5, 20} in the mini cluster configuration, one cluster per value. Also set:
  - `hbase.master.rpc.scheduler.factory.class=org.apache.hadoop.hbase.regionserver.MasterFifoRpcSchedulerFactory`
  - `hbase.regionserver.handler.count=2`
  - `hbase.master.server.report.handler.count=1` (so callHandlerCount = 1)
  - `hbase.netty.rpcserver.allocator=heap`
  - `hbase.coprocessor.master.classes=org.apache.hadoop.hbase.ipc.TestMasterFifoQueueCap$HoldCreate`

**B2c. Workload.**

- **U1.**
  - From the test thread, dispatch N = 100 mock `CallRunner`s whose method name is `"Other"`.
  - Each mock's `run()` answer waits on a shared `CountDownLatch release`, so the one handler
    blocks. Every following call stays counted in `queueSize`.
  - Each answer closes over its own `byte[1 << 20]` payload (S = 1 MiB). This stands in for the
    request frame and is reachable only through the task held by the executor.
  - Create mocks with `mock(CallRunner.class, withSettings().stubOnly())` so Mockito does not keep
    invocations. Stub `getRpcCall().getHeader()` with `RPCProtos.RequestHeader.newBuilder().setMethodName(m).build()`
    and override `getCallMethod` to read the header name, as `TestMasterFifoRpcScheduler.java:143-160`
    does.
  - Arithmetic: with N = 100 > L for L ≤ 60, the limit is reached after L dispatches, and the
    remaining N − L dispatches test the rejection branch.
- **U2.**
  - A separate dispatcher thread dispatches 30 `"RegionServerReport"` mocks, each blocking on the
    latch, and records how many `dispatch` calls have returned.
  - With 1 report handler and queue capacity 10, call #12 meets a full `ArrayBlockingQueue`. The
    gate does not stop it, because 11 < 40.
- **U3.**
  - `HoldCreate implements MasterCoprocessor, MasterObserver`. Its `preCreateTable` waits on a
    static `CountDownLatch` (at most 300 s) for tables named `qfill_*`, then throws
    `new DoNotRetryIOException("harness: refused")`, so no table is created.
  - After `TEST_UTIL.startMiniCluster()` and `waitUntilNoRegionsInTransition()`, 40 client threads
    share one `Connection`. That connection is built from a copy of the configuration with
    `hbase.client.retries.number=1`, `hbase.rpc.timeout=600000` and
    `hbase.client.operation.timeout=600000`.
  - Each thread calls `admin.createTable(desc)`. The descriptor `qfill_i` has column family `f`
    and `setValue(Bytes.toBytes("PAD"), pad)`, with `pad` = 4 MiB (S = 4 MiB). The column family
    is needed because `TableDescriptorChecker.sanityCheck` runs before the hook (`HMaster.java:2431-2437`).
  - The single general handler blocks in the hook, so admitted calls accumulate up to L.

**B2d. Observables and instruments.**

- **U1, after the dispatch loop plus 500 ms:**
  - `accepted` (the count of `dispatch == true`)
  - `sched.queueSize.get()`
  - `sched.executor.getQueue().size()`
  - `sched.executor.getActiveCount()`
  - Heap used, from `ManagementFactory.getMemoryMXBean().getHeapMemoryUsage().getUsed()` after
    `System.gc()` three times with 200 ms sleeps, taken before the loop and after it. The delta is
    the retained payload.
  - Then `release.countDown()`, wait until `queueSize == 0`, and take a third heap reading.
- **U2:**
  - The dispatcher's return count after 2 s.
  - Its `Thread.getState()` and stack: expect `ThreadPoolExecutor$CallerRunsPolicy.rejectedExecution`
    above the mock's `run`.
  - `rsReportQueueSize` and `rsReportExecutor.getQueue().size()`, read through reflection.
- **U3, three samples 2 s apart once the client threads have all either returned
  CallQueueTooBig or are blocked (wait 10 s after the last thread starts):**
  - `MasterFifoRpcScheduler s = (MasterFifoRpcScheduler) master.getMasterRpcServices().getRpcScheduler()`,
    then `s.queueSize.get()` and `s.getGeneralQueueLength()`.
  - `((RpcServer) master.getRpcServer()).callQueueSizeInBytes.sum()`.
  - Client-side outcome counts, classified by cause chain: `CallQueueTooBigException`, "harness:
    refused", other.
- **Not observable here:** U3 runs master, RegionServer, DFS and client in one JVM, so JVM heap is
  not attributable to the queue. U3 measures only the byte operand. The cluster tier measures the
  heap.

> **A2 (2026-12-08, stage-4 audit, before any reading) — B2c/B2d instruments and the U3 client.**
> (1) *Tasks:* no Mockito. Each U1/U2 task is an anonymous subclass of `CallRunner` built with the package-private
> `new CallRunner(null, null)` (the null server skips `addCallSize`, `CallRunner.java:68`) that carries its method name and
> holds `byte[S]`; `Sched extends MasterFifoRpcScheduler` overrides only `getCallMethod` to read that name
> (`FifoRpcScheduler.java:249` would return null for a null call). A Mockito mock keeps its invocations reachable (order 2);
> `stubOnly()` would also do, but a plain subclass has no hidden references. (2) *Heap reading (U1):* the live-heap
> histogram `Total` of the test JVM (`jcmd <own pid> GC.class_histogram` after `System.runFinalization()` + `System.gc()`
> twice), taken after `start()` and before the first dispatch (base), 500 ms after the loop (hold) and after the release
> (release). This replaces `MemoryMXBean…getUsed()`, which counts TLAB/eden handed to the reading thread (orders 16, 26).
> The histogram is exact to the byte (resolution 1 B). (3) *Warm-up:* a discarded arm W (the U1 workload at L = 10) runs
> first; every baseline is taken after it (order 7). (4) *U3 client:* one `AsyncConnection`; `AsyncAdmin` built with
> `setMaxAttempts(1)` (no retry), rpc and operation timeout 600 s; the 40 `createTable` calls are issued without waiting
> instead of 40 threads on a synchronous `Connection`. Reason (source, not a reading): the synchronous client checks the
> master stub with `isMasterRunning` RPCs (`ConnectionImplementation.java:1489-1497`, `MasterServiceStubMaker`) under
> `masterLock`; those RPCs enter the same general queue, would occupy admitted slots and would serialize the threads behind
> the held handler. The async admin sends exactly one `CreateTable` RPC per call (`RawAsyncHBaseAdmin.java:628-660`,
> `AsyncConnectionImpl.java:286-317`, no `isMasterRunning`). With one attempt per call, every rejected call is rejected once.
> Outcomes are classified by the cause chain's class names and messages ("harness: refused" → held; "Call queue is full"
> or `CallQueueTooBigException` → tooBig; else other). (5) *U3 samples:* 10 s after the last call is issued, three samples
> 2 s apart; each also prints the client counters (pending = calls not yet completed).

**B2e. Procedure.**

1. Copy the tree and build (B2a).
2. Write `TestMasterFifoQueueCap` with:
   - `Sched extends MasterFifoRpcScheduler`, overriding `getCallMethod`.
   - `@Test u1()`, looping over the L values. For each: build `Sched`, `start()`, dispatch, read,
     release, `stop()`, and log
     `L, accepted, queueSize, queueLen, active, heapDeltaMiB, heapAfterReleaseDeltaMiB`.
   - `@Test u1Zero()`: `assertThrows(IllegalArgumentException.class, s::start)` for L = 0.
   - `@Test u2()`.
   - `@Test u3L5()` and `@Test u3L20()`, each starting and shutting down its own mini cluster in
     `try/finally`, with `HoldCreate` as a static nested class.
3. Run the `mvn ... test` command (B2a). Collect `hbase-server/target/surefire-reports/*TestMasterFifoQueueCap*-output.txt`.
4. Assert nothing about the numbers in code; log them, then compare them with B2f by hand. The
   test must pass even when a prediction fails.

**B2f. Predictions.**

| Test | L | accepted / `queueSize` | executor queue | active | heap Δ held | after release |
|---|---|---|---|---|---|---|
| U1 | unset → 10 | 10 / 10 | 9 | 1 | ≈ 10 MiB (8–14) | ≈ 0 (±3 MiB) |
| U1 | 1 | 1 / 1 | 0 | 1 | ≈ 1 MiB | ≈ 0 |
| U1 | 5 | 5 / 5 | 4 | 1 | ≈ 5 MiB | ≈ 0 |
| U1 | 20 | 20 / 20 | 19 | 1 | ≈ 20 MiB | ≈ 0 |
| U1 | 60 | 60 / 60 | 59 | 1 | ≈ 60 MiB | ≈ 0 |
| U1 | 200 | 100 / 100 (N) | 99 | 1 | ≈ 100 MiB | ≈ 0 |
| U1 | 0 | `start()` throws `IllegalArgumentException` | – | – | – | – |

- **U1, all rows:** rejections = N − accepted. The heap delta is linear in accepted, with a slope
  of about 1 MiB per call (±20%).
- **U2, key unset:**
  - Exactly 11 `dispatch` calls have returned (1 running + 10 queued) when sampled.
  - The dispatcher thread is blocked inside call #12, in `CallerRunsPolicy` → mock `run`.
  - `rsReportQueueSize` = 12, and the report queue holds 10.
  - After release, all 30 return `true`, with 0 rejections.
- **U2, L = 5:** 5 accepted, 25 rejected, and the dispatcher never blocks.
- **U3:**
  - `queueSize` = L (allow L − 1 if a background master RPC holds a slot).
  - `callQueueSizeInBytes` ∈ [L × 4 MiB, L × (4 MiB + 4 KiB)] plus at most one background call
    of < 64 KiB. That is about 21.0 MB for L = 5 and about 83.9 MB for L = 20.
  - Client outcomes: L "harness: refused" (after release) and 40 − L `CallQueueTooBigException`.
- **The claim is wrong if:**
  - accepted > L for N > L,
  - `queueSize`/`callQueueSizeInBytes` grows past L × S,
  - the heap delta does not scale with L, or
  - it stays high after release.

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| accepted = min(N, L) for every L, the heap Δ is linear in accepted (≈ S per call), and it returns to baseline after release | Mechanism as traced; the claim holds at the unit level |
| accepted grows with N past L, or rejections = 0 with N > L | The gate does not bind; the claim is refuted |
| accepted = L but the heap Δ stays flat across L (≈ same for L = 5 and 60) | The queue does not pin per-call memory in this harness (check that the payload is really referenced only by the task); not confirmed |
| Heap Δ after release ≫ 0 | Something other than the queued calls retains memory (Mockito retention?); repeat with `stubOnly`, otherwise inconclusive |
| unset → 10 accepted | Default derivation `callHandlerCount × 10` confirmed; any other number refutes A1 |
| U2: dispatcher blocks at #12 | Report path bounded by queue capacity plus caller-runs, not by the gate (A3 step 9) |
| U2: all 30 dispatched without blocking, or 30 queued | A3 step 9 is wrong |
| U3: `callQueueSizeInBytes` ≈ L × S and outcomes split L / N − L | The count cap bounds the bytes the server tracks for admitted calls; the claim holds through the real RPC path |
| U3: `callQueueSizeInBytes` ≫ L × S | Calls are admitted past the length cap; refuted |
| U3: fewer than L admitted and outcomes show timeouts | Workload did not reach the limit (client timing); not confirmed — lengthen the hold |

> **A3 (2026-12-08, stage-4 audit, before any reading) — B2f frozen bands and the B2g verdict mapping.** Replaces the
> approximate entries of the B2f table; every band is applied by `analyze.py unit` (known-answer tested, results §1).
> Retained copies counted from source for U1: per accepted task one `byte[1048576]` (1,048,592 B with its 16-B header) plus
> ≤ 256 B of objects (task, `FifoCallRunner`, the `ArrayBlockingQueue` slot); a rejected task is garbage at once (the test
> keeps no reference). Allowance −2 MiB / +4 MiB for the one handler thread and its status objects and jcmd/GC noise
> (histogram resolution 1 B).
> - **U1** (N = 100, L_eff ∈ {default → 10, 1, 5, 20, 60, 200}; a = min(100, L_eff)): `maxQueueLength` = L_eff (validity);
>   accepted = a, rejected = 100 − a, `queueSize` = a, executor queue = a − 1, active = 1, `queueSize` after release = 0
>   (exact); held = hold − base `Total` ∈ [a × 1,048,592 − 2 MiB, a × (1,048,592 + 256) + 4 MiB]; release = release − base
>   ∈ [−3, +3] MiB; slope of held vs accepted over the six arms ∈ [0.8, 1.2] MiB per call with R² ≥ 0.99. L = 200 is the
>   not-binding control (counts: control; heap: instrument).
> - **U2** exactly as filed: key unset (`Sched(conf, 4, 1)`: general cap 40, report queue capacity 10) → 11 returned at
>   the sample, dispatcher `WAITING` with `CallerRunsPolicy.rejectedExecution` in its stack, `rsReportQueueSize` = 12,
>   report queue 10, finally 30 accepted / 0 rejected; L = 5 → 5 accepted, 25 rejected, report queue 4,
>   `rsReportQueueSize` 5, dispatcher `TERMINATED` (never blocked).
> - **U3** (per sample, q = the sampled `queueSize`): q ∈ {L − 1, L}; `callQueueSizeInBytes` ∈ [q × 4 MiB,
>   q × (4 MiB + 4 KiB) + 64 KiB]; client pending = q; final outcomes held = q, tooBig = 40 − q, other = 0. The frame beyond
>   the 4 MiB value (header, table name, `PAD` key, family `f` with its default attributes) is < 4 KiB; 64 KiB is the filed
>   allowance for one background call.
> - **L = 0** is recorded only (`start()` is expected to throw `IllegalArgumentException`); it is not part of B1's claim.
> - **Mapping** (both tiers): a validity check fails (setting not as designed, a reading missing or malformed) → *Not
>   confirmed (invalid setup)*; any admitted count, `queueSize` or byte operand above L → *Refuted* (row 2 of B2g/B3g);
>   memory flat (U1: held ≥ 100 MiB − 8 MiB at a capped L) → *Refuted for memory* (row 3); the not-binding control's heap
>   band misses → *Not confirmed* (instrument); any other band misses → *Partial — caps* (does not settle); all pass →
>   *Confirmed — caps* (row 1 with the U2 and U3 rows).

**B2h. Controls.**

- **Same workload, different L:** the slope comes from L, not from the workload.
- **L = 200 > N:** retained memory equals N × S. This shows the count, not some other limit, binds
  in the lower rows.
- **After-release reading:** retention is due to the calls being held.
- **Byte totals:** in U3, L × S stays well below the 1 GiB byte cap, so the byte check
  (`ServerRpcConnection.java:581`) is not what binds.
- **Single handler:** handler-side copies add at most one S.

### B3. Cluster tier

**B3a. Environment and build.**

- **Host:** one Linux host with JDK 8, ≥ 12 GB free RAM, and ≥ 20 GB free on local `/mydata`.
- **Daemons:** pseudo-distributed on the local filesystem: an HBase-managed ZooKeeper
  (`HQuorumPeer`), one `HMaster`, one `HRegionServer`, and a client JVM.
- **Build** (the source copy from B2a can be reused):
  ```
  cd $RUN/src
  mvn clean install -DskipTests -Dhadoop.profile=3.0
  mvn package assembly:single -DskipTests -Dhadoop.profile=3.0
  tar xzf hbase-assembly/target/hbase-2.6.7-bin.tar.gz -C $RUN/
  HB=$RUN/hbase-2.6.7
  mkdir -p $RUN/{data,wal,tmp,zk,logs,pids,harness}
  cp -r $HB/conf $RUN/confM
  cp -r $HB/conf $RUN/confRS
  ```
- **Two configuration directories,** so that the master-only keys do not change the RegionServer.
- **`hbase-site.xml` in both `confM` and `confRS`:**
  - `hbase.cluster.distributed=true`
  - `hbase.rootdir=file://$RUN/data/hbase`
  - `hbase.wal.dir=file://$RUN/wal`
  - `hbase.tmp.dir=$RUN/tmp`
  - `hbase.zookeeper.quorum=localhost`
  - `hbase.zookeeper.property.dataDir=$RUN/zk`
  - `hbase.unsafe.stream.capability.enforce=false` (needed for the local filesystem)
- **Additional keys in `confM/hbase-site.xml` only:**
  - `hbase.master.rpc.scheduler.factory.class=org.apache.hadoop.hbase.regionserver.MasterFifoRpcSchedulerFactory`
  - `hbase.regionserver.handler.count=2` and `hbase.master.server.report.handler.count=1`, which
    give callHandlerCount = 1, so one blocked handler and no extra handler-side copies.
  - `hbase.netty.rpcserver.allocator=heap`, so request frames live on the Java heap and the heap
    histogram sees them (`NettyRpcServer.java:299-301`, `HeapByteBufAllocator.java:34-38`).
  - `hbase.coprocessor.master.classes=harness.HoldCreateObserver`
  - `harness.release.file=$RUN/release`
  - `hbase.ipc.server.max.callqueue.length=<L>` (B3b)
- **`hbase-env.sh` in both directories:**
  - `export HBASE_LOG_DIR=$RUN/logs`
  - `export HBASE_PID_DIR=$RUN/pids`
  - `export HBASE_MANAGES_ZK=true`
  - `export HBASE_HEAPSIZE=1g`
  - `export HBASE_REGIONSERVER_OPTS="-Xmx1g"`
- **Also in `confM/hbase-env.sh`:**
  `export HBASE_MASTER_OPTS="-Xms3g -Xmx3g -XX:+UseG1GC -XX:NativeMemoryTracking=summary"`
- **Harness**, compiled against the distribution and placed in `$HB/lib/harness.jar` (the private
  copy, not the shared tree):
  - **`HoldCreateObserver`** (`implements MasterCoprocessor, MasterObserver`):
    - `start(env)` reads `harness.release.file` and `harness.max.hold.ms` (default 600000).
    - `getMasterObserver()` returns `Optional.of(this)`.
    - `preCreateTable(ctx, desc, regions)` acts only on tables whose name starts with `qfill_`.
      It loops `Thread.sleep(100)` while the release file is absent and the maximum hold time has
      not passed, then throws `new DoNotRetryIOException("harness: refused " + desc.getTableName())`.
      The hook runs synchronously on the RPC handler (`HMaster.java:2433-2437`,
      `MasterProcedureUtil.java:127-132`), so the handler is held, and the throw means no table or
      procedure is created.
  - **`QueueFill <N> <S> <tag>`:**
    - Builds an `HBaseConfiguration` with `hbase.client.retries.number=1`,
      `hbase.rpc.timeout=900000` and `hbase.client.operation.timeout=900000`, and one
      `Connection`.
    - Uses a fixed pool of N threads. Each runs
      `admin.createTable(TableDescriptorBuilder.newBuilder(TableName.valueOf("qfill_"+tag+"_"+i)).setColumnFamily(ColumnFamilyDescriptorBuilder.of("f")).setValue(Bytes.toBytes("PAD"), pad).build())`,
      where `pad` is a shared random `byte[S]`.
    - Classifies each outcome by cause chain (`CallQueueTooBigException` → `tooBig`; message
      contains "harness: refused" → `held`; anything else → `other`, printed). It prints one
      line per outcome with a timestamp, and at the end `N S held tooBig other`.
  - **Build commands:**
    ```
    CP=$($HB/bin/hbase --config $RUN/confRS classpath)
    javac -cp "$CP" -d $RUN/harness/classes $RUN/harness/HoldCreateObserver.java $RUN/harness/QueueFill.java
    jar cf $HB/lib/harness.jar -C $RUN/harness/classes harness
    ```

> **A4 (2026-12-08, stage-4 audit, before any reading) — B3a runbook.** (1) No build: the node's built distribution
> `/mydata/jingsong-s4-hbase/hbase-2.6.7` is copied into the run folder (`…-run1/cluster/hbase`, environment.md §4; the
> shared copy is never modified); the filed `mvn clean install` would overwrite the shared `~/.m2`. (2) Directories:
> `$RUN/cluster/{conf-master,conf-rs,data,out/<arm>,pids}`; `hbase.rootdir`, `hbase.wal.dir`, `hbase.tmp.dir` and the ZK
> data dir under `data/`. (3) `conf-master/hbase-env.sh` also sets `HBASE_OPTS="-XX:+UseG1GC"`: with `HBASE_OPTS` unset,
> `bin/hbase` adds `-XX:+UseConcMarkSweepGC` on JDK 8, which conflicts with `-XX:+UseG1GC` in `HBASE_MASTER_OPTS`.
> `HBASE_MASTER_OPTS` adds a GC log. `conf-rs` keeps the shipped `hbase-site.xml` keys plus the common ones, heap 1g.
> (4) `conf-master/hbase-site.xml` also pushes the master chores that are not needed out of the window
> (`hbase.catalogjanitor.interval` and `hbase.balancer.period` = 3,600,000 ms). (5) Harness: the coprocessor is
> `qtest.HoldCreateObserver` (package `qtest`, not `harness`), compiled with `javac -source 8 -target 8` against
> `bin/hbase --internal-classpath classpath` (the default `hbase classpath` is the shaded client classpath) and placed in
> the copy's `lib/qtest-hold.jar`; the client's classpath is the `log4j*` jars of `lib/client-facing-thirdparty`, the
> class dir, then the internal classpath. (6) Daemons start with `hbase-daemon.sh --config <dir> start
> zookeeper|master|regionserver` and stop with `hbase --config conf-master master stop --shutDownCluster`, then
> `hbase-daemon.sh stop zookeeper`, waiting for each JVM pid (ssh to localhost fails on these nodes, so
> `start-hbase.sh` cannot be used); `HBASE_PID_DIR` and `HBASE_LOG_DIR` are exported on every path. (7) Every arm is a
> full restart on the same data dir (the filed master-only restart is equivalent; a full restart gives each arm the
> same state). Ready = master log "Master has completed initialization" and the RegionServer's `regionCount` ≥ 2
> (meta + namespace), then 5 s (replaces the shell `list` + 30 s). Scripted in `cluster-run.sh`.

> **A9 (2026-12-08 19:45 EST, after cluster attempt 1 — runbook defect D1; predictions and conclusions unchanged; the
> cluster tier restarts from its beginning as attempt 2).** `conf-rs/hbase-site.xml` also sets
> `hbase.server.bootstrap.request_master_min_interval.secs` = 3600 and `hbase.server.bootstrap.request_master_interval.secs`
> = 3600. Reason: on a cluster with fewer RegionServers than `hbase.client.bootstrap.node.limit` (10), the RegionServer's
> `BootstrapNodeManager` calls the master's `getLiveRegionServers` (`ClientMetaService`) every 30–36 s and retries with
> back-off on failure (`BootstrapNodeManager.java:64-75, 113-157`). That RPC enters the master's general executor, so
> during a hold with a full queue it is rejected and adds to `exceptions.callQueueTooBig` beyond the client's count (attempt
> 1, arm A: server Δ 77 vs client 75; RegionServer log "failed to get live region servers from master …
> CallQueueTooBigException"), and with a non-full queue it would take a slot. The audit missed this background caller; the
> filed design allowed "one background call" for admission but A7 pinned the server counter to the client's count. With
> the poll pushed to ≥ 3600 s after RegionServer start, no background RPC reaches the general executor in any window.
> Validity (A8) adds: the RegionServer `/conf` shows the key at 3600. Bands, counts, timeline and the verdict mapping are
> unchanged; the frozen `analyze.py` is used unchanged on both attempts.

> **A10 (2026-12-08 20:15 EST, after cluster attempt 2 — runbook defects D2 and D3; predictions and conclusions
> unchanged; the cluster tier restarts from its beginning as attempt 3).** (a) `conf-rs/hbase-site.xml` also sets
> `hbase.hfile.compaction.discharger.interval` = 3600000. Reason: every arm restarts on the same data dir, so on every
> third start the RegionServer compacts `hbase:meta` (3 store files); the `CompactedHFilesCleaner` chore (period 120 s,
> `HRegionServer.java:2212`) then archives the compacted files about 120 s after the RegionServer starts, inside the hold
> window, and `HStore.reportArchivedFilesForQuota` (`HStore.java:2423-2447`) calls the master's `ReportFileArchival`
> (`HRegionServer.java:4078-4092`), a general-executor RPC. A diagnostic arm with the master's `RpcServer` at TRACE
> (`cluster-run.sh diag`, not a measured arm) listed every request header: in the hold window only `CreateTable` and
> one `ReportFileArchival` (120 s after RegionServer start); `RegionServerReport` goes to the report executor. Attempt 2:
> arms A and B (meta compaction at start) read server Δ `callQueueTooBig` 76 / 61 against the client's 75 / 60, arms
> without a compaction exact. With the chore pushed to 3600 s no RegionServer RPC other than `RegionServerReport`
> reaches the master in any window. (b) The A9 validity check piped `curl` into `grep -q` under `pipefail`; on a match
> `grep` exits first and `curl` returns 23, so every attempt-2 arm was marked INVALID although the RegionServer `/conf`
> held the value (no bootstrap warning in any arm). The check now saves the RegionServer `/conf` to `rs-conf.xml` and
> greps the file; validity also requires the discharger interval at 3600000. Bands, counts, timeline and the verdict
> mapping are unchanged; the frozen `analyze.py` is used unchanged on all attempts.

**B3b. Knobs.**

- **Values:** `hbase.ipc.server.max.callqueue.length` L ∈ {unset (→ 1 × 10 = 10), 5, 20, 60,
  200}.
  - 5, 20 and 60 span a 12× range below N = 80.
  - 200 > N is the case where the length cap does not bind.
- **How to set:** in `confM/hbase-site.xml`. The key is not reloadable (A1), so restart the master
  for each value:
  `$HB/bin/hbase-daemon.sh --config $RUN/confM restart master`.
  Full restarts are also fine.
- **Positive control** (a known cap that binds on the same workload): L = 200 with
  `hbase.ipc.server.max.callqueue.size=209715200` (200 MiB) in `confM`.

**B3c. Workload.**

- **Command:**
  ```
  java -Xmx4g -cp "$HB/lib/harness.jar:$CP" harness.QueueFill 80 8388608 L<L>
  ```
  N = 80 concurrent `createTable` RPCs, each about S = 8 MiB plus less than 1 KiB of header,
  descriptor and name (S′).
- **What happens:**
  - The first call admitted occupies the only general handler, held in the hook.
  - The following calls are admitted until `queueSize` = L.
  - The rest are rejected, each tried at most twice because retries = 1.
- **Arithmetic:**
  - Admitted bytes are min(80, L) × S′: 41.9 MB at L = 5, 167.8 MB at L = 20, 503 MB at L = 60
    and 671 MB at L = 200.
  - All of these are below the 1 GiB byte cap, so the length cap binds whenever L < 80.
  - In the control, the byte cap admits ⌊200 MiB / S′⌋ = 24 calls. The 25th would make
    25 × S′ > 200 MiB.
  - The client sends 80 × 8 MiB = 640 MiB over loopback, which takes seconds.
- **Duration:** about 1 minute of hold per run. The hold ends when the release file is touched, at
  the latest after 600 s.

> **A5 (2026-12-08, stage-4 audit, before any reading) — B3c client.** `QueueFill <N> <S> <tag> <hold s>` uses one
> `AsyncConnection` and an `AsyncAdmin` with `setMaxAttempts(1)` (no retry) and rpc/operation timeouts of 900 s, and
> issues all N `createTable` calls without waiting (reason as A2 (4): the synchronous client's `isMasterRunning` checks
> enter the measured queue). So each call is offered once: the first-attempt counts are the counts, and the server's
> `exceptions.callQueueTooBig` rises by exactly the client's tooBig. Classification adds the message: "too many items
> queued" → `tooBigLen` (the length cap), "max.callqueue.size too small" → `tooBigSize` (the byte cap). The client prints
> a `QFILL HOLD` line every 5 s (pending = calls neither rejected nor completed), one `OUTCOME` line per call and
> `SUMMARY N S held tooBig other tooBigLen tooBigSize`. Its classifier is checked by `QueueFill --selftest` before the
> freeze. Client JVM `-Xmx4g -XX:MaxDirectMemorySize=4g`.

**B3d. Observables and instruments.**

- **Master PID:** `MPID=$(jps | awk '/HMaster/{print $1}')`.
- **Heap retained (the actual resource):**
  `jcmd $MPID GC.class_histogram | awk '$4=="[B"{print $3}'`, the live `byte[]` bytes after the full
  GC that the command forces.
  - Take one reading at baseline, three during the hold (10 s apart), and one 30 s after release.
  - Also record `jstat -gc $MPID` old-generation use (OU) at the same moments.
- **Check operand and server counters:**
  `curl -s 'http://localhost:16010/jmx?qry=Hadoop:service=HBase,name=Master,sub=IPC'`. Read:
  - `queueSize` (= `callQueueSizeInBytes`, `MetricsHBaseServerWrapperImpl.java:38-42`)
  - `numCallsInGeneralQueue` (general + report executor queue lengths, `MasterFifoRpcScheduler.java:102-104`)
  - `numActiveGeneralHandler`
  - `exceptions.callQueueTooBig`

  Metrics are refreshed by the metrics system, so sample after it has been stable for at least
  10 s.
- **Master log:** `grep "maxQueueLength=" $RUN/logs/*master*.log` gives the `start()` line
  (`MasterFifoRpcScheduler.java:68-72`), confirming the scheduler and the effective L for each run.
- **Client:** the summary line `held` / `tooBig` / `other`.
- **Not directly observable:** the slice of a shared Netty cumulation buffer that each call pins.
  The histogram shows the combined `byte[]` total, hence the per-call band below.

**B3e. Procedure.**

1. **Check the host.**
   - `ss -ltn | grep -E ':(2181|16000|16010|16020|16030)\b'` must print nothing.
   - `df -h /mydata` must show ≥ 20 GB free.
   - `free -g` must show ≥ 12 GB available.
   - `jps` must show no HBase daemons.
2. **Build** the distribution, the configuration directories and the harness (B3a). Set L in
   `confM` (first value: key absent).
3. **Start the daemons:**
   ```
   $HB/bin/hbase-daemon.sh --config $RUN/confM start zookeeper
   $HB/bin/hbase-daemon.sh --config $RUN/confM start master
   $HB/bin/hbase-daemon.sh --config $RUN/confRS start regionserver
   ```
   Wait until `echo "list" | $HB/bin/hbase --config $RUN/confRS shell -n` exits 0, then 30 s more.
4. **Confirm the configuration:** `grep "MasterFifoRpcScheduler as call queue" $RUN/logs/*master*.log | tail -1`
   shows `handlerCount=1 ... maxQueueLength=<L or 10>`.
5. **Baseline:** `rm -f $RUN/release`. Record the `[B` bytes, `jstat`, and the `/jmx` IPC
   values.
6. **Fill:** start QueueFill in the background, logging to `$RUN/logs/fill-L<L>.out`.
7. **Plateau:** wait until `numActiveGeneralHandler` = 1 and `numCallsInGeneralQueue` and
   `exceptions.callQueueTooBig` are unchanged over three samples 5 s apart (at most 120 s). Then
   take three hold readings 10 s apart (B3d).
8. **Release:** `touch $RUN/release`. Wait for the client to exit and print its summary. Wait 30 s,
   then take the post-release readings.
9. **Next value:** change L in `confM/hbase-site.xml`, then
   `$HB/bin/hbase-daemon.sh --config $RUN/confM restart master`. Wait as in step 3 and repeat
   steps 4–8 for each L (unset, 5, 20, 60, 200), then the byte-cap control.
10. **Optional off-heap variant:** remove `hbase.netty.rpcserver.allocator` (the default pooled
    allocator, direct memory). Repeat for L = 5 and 60, measuring `grep VmRSS /proc/$MPID/status`
    and `jcmd $MPID VM.native_memory summary` (the `Other`/`Internal` categories).
11. **Clean up** (B4).

> **A6 (2026-12-08, stage-4 audit, before any reading) — B3d/B3e timeline and instruments.** Per arm, after the
> restart (A4): validity (A8); a **discarded warm-up** with the release file present (QueueFill 10 × 1 KiB and 3 × 8 MiB,
> sequential, every call refused at once), then 15 s; **B0** = live histogram of the master (`jcmd GC.run` twice, then
> `GC.class_histogram`), NMT summary, `jstat -gc`, VmRSS and one `/jmx` read; `rm release` (hold on) and QueueFill
> `80 8388608 <arm> 90` at t0; **P** at t0 + 40 s and **P2** at t0 + 70 s (same reading); `touch release` at t0 + 90 s;
> wait for the client to exit; **DRAIN** 30 s later. A sampler reads the master IPC bean every 1 s (JMX values are cached
> about 10 s, order 10-12); the window is t0 + 20 … t0 + 90 s. **Memory reading = the live-histogram `[B` bytes** (as filed
> in B3d; resolution 1 B), minus B0. The master does not run the RegionServer report loop (`HMaster.waitForMasterActive`
> loops until stop when tables are not on the master, `HMaster.java:713-721`), and `hbase.taskmonitor.rpc.warn.time` is 0,
> so no periodic text dump of running RPCs occurs (the order-44 transient). Histogram `Total`, NMT, VmRSS, `jstat` OU,
> `numActiveGeneralHandler` and `numOpenConnections` are recorded only. The held count is the client's pending count at
> t = 40 and 70 s. The optional step 10 (off-heap variant) is not run: B1's claim is decided by steps 1–9. Arms in order:
> A (L = 5), D (key unset → 10), B (20), C (60), C1 (200), C2 (200 + `max.callqueue.size` = 209,715,200).
> *Pre-freeze instrument check* (`cluster-run.sh instcheck`, L = 5, 3 held 8 MiB calls, below the limit): `[B` +32.08 MiB
> at P, 4 × 8 MiB (three frames at k ≈ 1.0 plus the running call's copy); JMX `numCallsInGeneralQueue` 2, `queueSize`
> 25,166,978 B (8,388,993 B per call); DRAIN +0.02 MiB. The frozen bands below are those derived from source; k stays the
> filed [1.0, 2.0].

**B3f. Predictions.**

S′ ≈ 8.39 MB. "[B Δ" is the hold reading minus the baseline. The per-call factor k ∈ [1.0, 2.0],
because a call can pin a cumulation buffer larger than its frame. One extra S comes from the
running call's `toTableDescriptor` copy.

| Run | admitted (`held`) | `tooBig` (first attempts) | `/jmx queueSize` | `numCallsInGeneralQueue` | [B Δ during hold | [B Δ after release |
|---|---|---|---|---|---|---|
| unset (10) | 10 | 70 | ≈ 83.9 MB | 9 | (10k + 1) × 8 MiB ≈ 88–168 MiB | < 16 MiB |
| L = 5 | 5 | 75 | ≈ 41.9 MB | 4 | ≈ 48–88 MiB | < 16 MiB |
| L = 20 | 20 | 60 | ≈ 167.8 MB | 19 | ≈ 168–328 MiB | < 16 MiB |
| L = 60 | 60 | 20 | ≈ 503 MB | 59 | ≈ 488–968 MiB | < 16 MiB |
| L = 200 | 80 | 0 | ≈ 671 MB | 79 | ≈ 648–1288 MiB | < 16 MiB |
| control: L = 200, size cap 200 MiB | 24 | 56 | ≈ 201 MB (≤ 209.7 MB) | 23 | ≈ 200–392 MiB | < 16 MiB |

- **Admitted and rejected counts:** "admitted" may be one lower if a background master RPC holds a
  slot. The `exceptions.callQueueTooBig` counter is at least the `tooBig` count and can be up to
  twice it, because each rejected call is retried once.
- **Relations stated before the run:**
  - `queueSize` is within 1% of admitted × S′.
  - The [B Δ divided by admitted is the same k (within ±25%) across L = 5, 20, 60 and 200.
  - [B Δ(60) / [B Δ(5) ≈ 8–13.
  - Every row returns to baseline after release.
- **The claim is wrong if:**
  - admitted > L for L < 80,
  - [B Δ for L = 60 is within 2× of L = 5,
  - [B Δ for L = 200 is not larger than for L = 60, or
  - memory stays held after release.

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| admitted = min(80, L), `/jmx queueSize` ≈ admitted × S′, the [B Δ scales with admitted at a constant k, and it falls back after release | Usage follows the constraint; positive confirmed |
| admitted > L or `tooBig` = 0 with L < 80 | The cap does not bind at runtime; refuted |
| admitted = min(80, L) but the [B Δ is flat across L | The memory is held somewhere other than the queued calls (e.g. off-heap despite `heap` allocator); not confirmed — check the allocator log line "Using ...HeapByteBufAllocator" and run step 10 |
| unset run admits 10 | Default `callHandlerCount × 10` confirmed |
| Log line shows `SimpleRpcScheduler`, or a different `maxQueueLength` | The setup is wrong (factory key or config dir); the run is invalid |
| Control admits about 24 and holds about 200 MB while L = 200 alone holds about 670 MB | The workload drives memory, and a known cap binds on it; the instruments are valid |
| Control does not cut admission | The byte cap or the instruments are broken; the whole tier is inconclusive |
| `other` outcomes (timeouts) dominate | The workload never reached a steady plateau; not confirmed — raise the client timeouts or lower N |
| Master OOM or GC thrash at L = 200 | The heap is too small for the arithmetic; raise `-Xmx` (this does not refute the claim) |

> **A7 (2026-12-08, stage-4 audit, before any reading) — B3f frozen bands and the B3g verdict mapping.** Replaces the
> approximate B3f entries; applied by `analyze.py cluster` (known-answer tested). S = 8,388,608 B; a = min(80, L_eff)
> (C2: a = 24 from the byte cap: 24 × S′ ≤ 200 MiB < 25 × S′ since S′ − S > 0). **Retained copies counted from source:**
> per admitted call (queued or running) one pinned cumulation buffer holding the frame (capacity between the frame and
> 2 × the frame: `NettyRpcFrameDecoder.java:103` `readRetainedSlice`; growth by `calculateNewCapacity`); the parameter
> aliases the frame (`ServerRpcConnection.java:400-412`, `enableAliasing`), so a queued call holds no second copy; the one
> running call also holds one `byte[S]` copy from `ProtobufUtil.toTableDescriptor` (`MasterRpcServices.java:706`; the
> descriptor's `Bytes` wrap it, no further copy before the hook); a rejected call's frame is released at once
> (`ServerCall.done()/cleanup()`); no RegionServer-report or task-monitor dump on the master (A6). Allowance −8 / +16 MiB
> per reading for Netty pool chunks (4 MiB each) created during the burst and histogram noise; frame overhead ε ≤ 4 KiB.
> - **Counts** (exact): client held = a, tooBig = 80 − a (`tooBigLen` for A–C1, `tooBigSize` = 56 and `tooBigLen` = 0 for
>   C2), other = 0; pending at t = 40 and 70 s = a with 0 completed and pending + rejected = 80; server
>   `exceptions.callQueueTooBig` (DRAIN − B0) = 80 − a; window maximum of `numCallsInGeneralQueue` ∈ [a − 1, a] (general
>   queue a − 1, plus at most one report call); window maximum of `/jmx queueSize` ∈ [a × S, a × (S + 4 KiB) + 64 KiB].
> - **Memory:** Δ`[B` at P and P2 ∈ [a × S + (S + 16) − 8 MiB, a × 2 × (S + 4 KiB) + (S + 16) + 16 MiB]; at DRAIN
>   ∈ [−8, +16] MiB. Over A, D, B, C, C1: slope of Δ`[B`(P) vs a ∈ [0.95 × S, 2.05 × (S + 4 KiB)] per call with R² ≥ 0.98
>   (the filed "same k within ±25 %"), and Δ(C)/Δ(A) ∈ [8, 13] (as filed).
> - **Refuted:** any count above L_eff in A–C (held, pending, queue length, byte operand) → *Refuted* (B3g row 2);
>   Δ(C) < 2 × Δ(A) or Δ(C1) ≤ Δ(C) → *Refuted for memory* (the filed "claim is wrong if" lines).
> - **Controls:** C1 and C2 count bands → control (a miss gives *Partial*); their memory bands → instrument (a miss gives
>   *Not confirmed*, B3g "Control does not cut admission … inconclusive").
> - Mapping otherwise as A3: validity → *Not confirmed (invalid setup)*; another band miss → *Partial — caps*; all pass →
>   *Confirmed — caps* (B3g row 1 with the default and control rows).

**B3h. Controls.**

- **Baseline reading:** taken per run.
- **After-release reading:** retention is caused by the held calls.
- **L = 200 > N:** the count cap is not binding, so memory follows N.
- **Byte-cap control:** a known cap binds on the same workload.
- **Single general handler:** handler-side copies add at most one S.
- **Heap allocator:** the measured memory is the request frames, not hidden off-heap.
- **Master-only configuration:** the RegionServer is unchanged, so its scheduler is not involved.
- **Hook throws before any procedure:** no tables, regions or WAL growth confound the heap.
- **`RegionServerReport` calls:** they go to the other executor and do not occupy the measured
  slots. `numCallsInGeneralQueue` includes that queue, which should stay at 0.

**B4. Risks and cleanup.**

- **Disk:** only `$RUN` on local `/mydata`, under 5 GB (the build is the bulk). Nothing goes on
  shared storage or into `~/hbase-2.6.7`.
- **Memory:** master 3 GB + RegionServer 1 GB + ZooKeeper about 1 GB + client 4 GB = about 9 GB.
  Check `free -g` before each run.
- **Ports:** 2181, 16000, 16010, 16020 and 16030. Check them before starting; if any is in use,
  set `hbase.master.port`, `hbase.master.info.port`, `hbase.regionserver.port`,
  `hbase.regionserver.info.port` and `hbase.zookeeper.property.clientPort` in both directories.
- **Stuck handlers:** if a run aborts, `touch $RUN/release` before stopping, so the master stops
  promptly.
- **Stopping:**
  ```
  touch $RUN/release
  $HB/bin/hbase-daemon.sh --config $RUN/confRS stop regionserver
  $HB/bin/hbase-daemon.sh --config $RUN/confM stop master
  $HB/bin/hbase-daemon.sh --config $RUN/confM stop zookeeper
  ```
  Kill any leftover `QueueFill` (`pkill -f harness.QueueFill`).
- **Final check:** `jps` must show no `HMaster`, `HRegionServer`, `HQuorumPeer`, `QueueFill` or
  surefire JVMs. In the unit tier, the mini clusters are shut down in `finally`. If a surefire fork
  hangs, kill it via `jps`.
- **Optional:** `rm -rf $RUN/data $RUN/wal $RUN/zk $RUN/tmp` after copying the logs.

> **A8 (2026-12-08, stage-4 audit, before any reading) — B3e step 4 validity and B4 cleanup.** Each arm is valid only if:
> the master log shows `Using MasterFifoRpcScheduler as call queue; handlerCount=1; maxQueueLength=<L_eff>;` and `Using
> org.apache.hadoop.hbase.ipc.HeapByteBufAllocator for buffer allocation`; the master command line has `-Xmx3g`; the master
> `/conf` has `hbase.ipc.server.max.callqueue.size` = 209715200 in C2 and the key absent elsewhere; the warm-up's 13 calls
> were all refused by the hook; every MEM/SUMMARY line is numeric and the window has ≥ 10 numeric JMX samples. Cleanup:
> every stop path touches the release file first and waits for each JVM pid; afterwards no `java` process of the user and
> no listener on 2181/16000/16010/16020/16030; the run folder is trimmed (source copy, distribution copy, data dirs,
> `target/`, full histograms) to < 50 MB, keeping logs, conf, harness and small readings. The node lock is not touched.


## C. Sources read

- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/MasterFifoRpcScheduler.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/FifoRpcScheduler.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/RpcScheduler.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/RpcServer.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/ServerRpcConnection.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/NettyServerRpcConnection.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/NettyRpcFrameDecoder.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/NettyRpcServer.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/HeapByteBufAllocator.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/CallRunner.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/ServerCall.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/RpcExecutor.java (grep)
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/SimpleRpcScheduler.java (grep)
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/RpcServerFactory.java (grep)
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/MetricsHBaseServerWrapperImpl.java (grep)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MasterFifoRpcSchedulerFactory.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/FifoRpcSchedulerFactory.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RSRpcServices.java (excerpts)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegionServer.java (grep)
- hbase-server/src/main/java/org/apache/hadoop/hbase/master/MasterRpcServices.java (excerpts)
- hbase-server/src/main/java/org/apache/hadoop/hbase/master/HMaster.java (createTable)
- hbase-server/src/main/java/org/apache/hadoop/hbase/master/procedure/MasterProcedureUtil.java (submitProcedure)
- hbase-server/src/main/java/org/apache/hadoop/hbase/coprocessor/MasterObserver.java, MasterCoprocessor.java, CoprocessorHost.java (grep)
- hbase-server/src/test/java/org/apache/hadoop/hbase/ipc/TestMasterFifoRpcScheduler.java
- hbase-server/src/test/java/org/apache/hadoop/hbase/ipc/TestFifoRpcScheduler.java
- hbase-common/src/main/java/org/apache/hadoop/hbase/HConstants.java (grep)
- hbase-common/src/main/resources/hbase-default.xml (grep)
- hbase-hadoop-compat/src/main/java/org/apache/hadoop/hbase/ipc/MetricsHBaseServerSource.java (grep)
- hbase-hadoop-compat/src/main/java/org/apache/hadoop/hbase/metrics/ExceptionTrackingSource.java (grep)

## D. Stage-4 feedback

**2026-12-08 — stage 4, run 1 (node pc72; results: `../../../stage4-runtime-verification/jingsong/results/hbase.ipc.server.max.callqueue.length-start-maxQueueLength-2--autonomous.md`).**

- **Verdicts:** unit **Confirmed — caps** (B2g row 1; freeze 1); cluster **Confirmed — caps** (B3g row 1; attempt 3 under freeze 3).
  **Effect:** caps. **Outcome class:** **true positive** (owner call on A9/A10; weak true positive if they are rejected — the cluster
  tier then stands Partial under attempt 1).
- **Evidence in one line:** unit accepted exactly min(100, L) at L = 10 (default)/1/5/20/60, 100 at L = 200, 1.0001 MiB held per
  accepted 1 MiB call, released; cluster admitted exactly 5/10/20/60 (default 10) of 80 × 8 MiB `createTable` calls, the rest
  rejected with `CallQueueTooBigException` (server counter equal), live `[B` +56/116/236/716 MiB vs +956 MiB uncapped (12.000 MiB per
  call, R² 1.000000), byte-cap control 24 admitted, all released.
- **Amendments after a reading (owner call):** A9 (RegionServer `BootstrapNodeManager` poll of the master pushed out) after cluster
  attempt 1, A10 (RegionServer `CompactedHFilesCleaner` pushed out; validity grep fixed) after attempt 2. Predictions, bands and the
  analysis script unchanged.
- **For stage 3 / the design of master-queue cases:** (1) RegionServer background RPCs reach the master's general executor and count
  against L — `getLiveRegionServers` every 30–36 s on clusters with < 10 RegionServers and `ReportFileArchival` 120 s after a compaction;
  silence them (A9/A10 settings) or band the server counter with them. (2) Under a burst each 8 MiB frame pins ≈ 12 MiB of heap with the
  heap allocator (k ≈ 1.5), but ≈ 8 MiB when calls arrive one by one; the filed k ∈ [1, 2] covered both. (3) A3 step 9 holds: the
  report executor's admission uses the general `maxQueueLength` while its queue holds `rsRsreportMaxQueueLength`; with the default the
  12th report runs on the dispatching thread and blocks (U2). (4) L = 0 fails at `start()` with `IllegalArgumentException`. (5) The class
  Javadoc names the scheduler class where the factory class is configured (A1 note confirmed).

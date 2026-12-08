# hbase.ipc.server.max.callqueue.length — verification solution  <!-- file: cases/hbase.ipc.server.max.callqueue.length-AdaptiveLifoCoDelCallQueue-capacity--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | [`AdaptiveLifoCoDelCallQueue.java:76`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/AdaptiveLifoCoDelCallQueue.java#L76) — `this.queue = new LinkedBlockingDeque<>(capacity);` in the constructor `AdaptiveLifoCoDelCallQueue`. This line is not an `if`: it fixes the capacity of the backing deque, and the comparison against it happens inside `LinkedBlockingDeque.offer` (JDK), reached from [`AdaptiveLifoCoDelCallQueue.java:188`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/AdaptiveLifoCoDelCallQueue.java#L188). The check that usually binds first is the soft-limit `if` in [`BalancedQueueRpcExecutor.java:59`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/BalancedQueueRpcExecutor.java#L59). Both come from the same key, so the file is named after the given location (function `AdaptiveLifoCoDelCallQueue`, operand `capacity`). |
| Pinned source | `rel/2.6.7` |
| Session / date | autonomous agent, 2026-12-07 |
| Estimate | `positive`. The key sets both the soft limit (checked at dispatch) and the hard capacity (line 76) of each CoDel call queue. Each queued `CallRunner` keeps its whole request frame (the Netty `ByteBuf`) until it runs or is dropped. So the RegionServer memory held by queued requests is capped at about `numCallQueues x limit x request size`. This is a count cap, so the memory it bounds grows with request size. |
| Ground | — |

## A. Constraint trace

**A1. The constraint.**
- **Name:** `hbase.ipc.server.max.callqueue.length`. It is a configuration key declared as `RpcScheduler.IPC_SERVER_MAX_CALLQUEUE_LENGTH` at [`RpcScheduler.java:32-33`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/RpcScheduler.java#L32-L33).
- **`hbase-default.xml` entry:** none. `hbase-common/src/main/resources/hbase-default.xml` has no `max.callqueue.length` entry, so the Java default is the only default.
- **Unit:** a count of calls (`CallRunner` objects) per call queue.
- **How the operand `capacity` at line 76 is derived:**
  1. `SimpleRpcScheduler.java:70-71` reads `maxQueueLength = conf.getInt(IPC_SERVER_MAX_CALLQUEUE_LENGTH, RpcExecutor.UNDEFINED_MAX_CALLQUEUE_LENGTH /* -1 */)`.
  2. `RpcExecutor.java:164-167`: if the value is -1, `maxQueueLength = (handlerCount / numCallQueues) * RpcServer.DEFAULT_MAX_CALLQUEUE_LENGTH_PER_HANDLER` (=10, `RpcServer.java:114`).
  3. `numCallQueues = max(1, round(handlerCount * hbase.ipc.server.callqueue.handler.factor))` (`RpcExecutor.java:156`, `:209-211`; the factor defaults to 0.1).
  4. `RpcExecutor.java:168`: `currentQueueLimit = maxQueueLength` (the **soft limit**).
  5. `RpcExecutor.java:169`: `queueHardLimit = Math.max(maxQueueLength, DEFAULT_CALL_QUEUE_SIZE_HARD_LIMIT)`, where `DEFAULT_CALL_QUEUE_SIZE_HARD_LIMIT = 250` (`RpcExecutor.java:59`).
  6. For `hbase.ipc.server.callqueue.type=codel`, `RpcExecutor.java:183-185` passes `queueHardLimit` as the first constructor argument (`capacity`) and `currentQueueLimit` as the last (`softLimit`). The queue is created by reflection at `RpcExecutor.java:242`.
- **Default on a stock RegionServer:**
  - `hbase.regionserver.handler.count` = 30 and the factor is 0.1, so there are 3 queues.
  - The soft limit is 10 x 10 = 100 per queue.
  - `capacity` = max(100, 250) = **250**.
- **Other sources that feed the value:**
  - `hbase.regionserver.handler.count`
  - `hbase.ipc.server.callqueue.handler.factor`
  - the constant `DEFAULT_CALL_QUEUE_SIZE_HARD_LIMIT`
  - `hbase.ipc.server.callqueue.type`, which must be `codel` for this class to be used. Its default is `fifo` (`RpcExecutor.java:78-79`).
  - For the `priority.RWQ` executor (`MetaRWQueueRpcExecutor`, used by default because `DEFAULT_META_CALL_QUEUE_READ_SHARE = 0.8`, `MetaRWQueueRpcExecutor.java:39`), the sibling key `hbase.ipc.server.priority.max.callqueue.length`. That executor inherits the codel queue type from the configuration. The other non-general executors are forced to FIFO (`SimpleRpcScheduler.java:116, 122, 128, 133`).
- **How it is set:** in `hbase-site.xml` of the RegionServer (the Master's RPC server reads the same keys).
- **Restart or online:**
  - The hard capacity (line 76) is fixed when the queue is constructed, so changing it **needs a restart**.
  - The soft limit can be changed online with `update_config` / `update_all_config`. The path is `RSRpcServices.onConfigurationChange` → `RpcServer.onConfigurationChange:321-325` → `SimpleRpcScheduler.onConfigurationChange:149-170` → `RpcExecutor.resizeQueues:450-471`.
  - An online increase above `queueHardLimit` is refused and logs "A region server restart is required to grow the underlying queue" (`RpcExecutor.java:463-469`).
- **Read by:** HRegionServer (and HMaster), in the RPC scheduler built by `SimpleRpcSchedulerFactory` (`SimpleRpcSchedulerFactory.java:48-50`).

**A2. What it caps.** It caps the number of calls waiting in one call queue of the general RPC executor. The quantity compared is `queue.size()`, the count of `CallRunner` objects in the deque. Each one holds a `ServerCall`, which holds the request:
- the parsed protobuf `param`
- the `cellScanner` over the request cell block (`ServerCall.java:71-72`)
- the cleanup hook that releases the Netty frame `ByteBuf` (`NettyServerRpcConnection.java:86`)

The frame is a retained slice of the read buffer (`NettyRpcFrameDecoder.java:103`). It is released only by `ServerCall.cleanup()/done()` (`ServerCall.java:161-171`, `:174-194`), after the call has run or been dropped.

The resource is therefore **RegionServer memory held by queued requests**: Java heap with `hbase.netty.rpcserver.allocator=heap`, or Netty pooled direct memory by default (`NettyRpcServer.java:290-315`). The bound per general executor is about `numCallQueues x limit x avg request size`, with request size itself bounded by `hbase.ipc.max.request.size` (256 MiB default, `RpcServer.java:181,196,294`).

**A3. Mechanism.**
1. **Request parsed.** The Netty event loop decodes a frame (`NettyRpcFrameDecoder.java:103`), and `ServerRpcConnection.processRequest` parses it.
2. **Byte-size gate (a different key).** `ServerRpcConnection.java:581-590` rejects with `CallQueueTooBigException` if `totalRequestSize + callQueueSizeInBytes > hbase.ipc.server.max.callqueue.size` (1 GiB default, `RpcServer.java:153,285-286`).
3. **Call created and dispatched.** A `CallRunner` is created, and its constructor adds the call size to `callQueueSizeInBytes` (`CallRunner.java:66-70`). It is passed to `scheduler.dispatch` (`ServerRpcConnection.java:656`). `SimpleRpcScheduler.dispatch` sends normal-priority user calls to `callExecutor` (`SimpleRpcScheduler.java:215-235`).
4. **Fast path.** With codel and no read/write split, the general executor is `FastPathBalancedQueueRpcExecutor` (`SimpleRpcScheduler.java:93-98`). Its `dispatch` returns false when `currentQueueLimit == 0` (`FastPathBalancedQueueRpcExecutor.java:69-71`). Otherwise it hands the call directly to an idle handler if one is waiting, bypassing the queue (`:72-73`).
5. **Soft-limit check.** If no handler is idle, `BalancedQueueRpcExecutor.dispatch` picks a queue and applies the soft-limit check [`if (queue.size() >= currentQueueLimit) return false;`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/BalancedQueueRpcExecutor.java#L59) (`:59-61`).
   - The comment at `:58` admits the check and the offer are not atomic: "we can overflow by at most <num reader> size".
   - `RWQueueRpcExecutor.dispatchTo:153-156` is the same check for the read/write split.
6. **Hard-limit check (the target line).** `queue.offer(callTask)` → `AdaptiveLifoCoDelCallQueue.offer` ([`:187-189`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/AdaptiveLifoCoDelCallQueue.java#L187-L189)) → `LinkedBlockingDeque.offer`. That call returns false without inserting when `count >= capacity` ([`capacity` set at line 76](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/AdaptiveLifoCoDelCallQueue.java#L76)). This check is exact under concurrency, because the deque holds a lock. So it is the backstop for the soft-check race in step 5.
7. **When either check fails** (`dispatch` returns false):
   - `ServerRpcConnection.java:659-665` subtracts the call size from `callQueueSizeInBytes`, counts `exceptions.callQueueTooBig`, and answers `CallQueueTooBigException` ("Call queue is full on ..., too many items queued ?").
   - The request buffer is released when the error response is written (`NettyRpcServerResponseEncoder.java:49` → `ServerCall.done()` → `cleanup()`).
   - The client may retry (the exception is retriable), so memory is freed on the server. Retry pressure moves to the client.
8. **Dequeue.** On dequeue, `take()`/`poll()` (`:107-151`) compare `queue.size()/softLimit` with `lifoThreshold` to switch to LIFO. `needToDrop` (`:158-183`) drops calls that waited longer than `2 x codelTargetDelay` while overloaded (`CallRunner.drop()`, `CallRunner.java:203-235`). That frees memory early but is not a cap.
9. **Paths around or past the limit:**
   - **Soft limit:** concurrent dispatchers (Netty worker threads, `hbase.netty.worker.count`) can push one queue above `currentQueueLimit` by up to (number of concurrent dispatchers − 1). They can never push it above `capacity`. When `maxQueueLength >= 250`, the soft and hard limits are equal and there is no overshoot.
   - **Calls being handled are not counted:** calls handed to fast-path handlers, or already taken by a handler, are not in the queue. Memory held by **running** calls is bounded by the handler count, not by this key.
   - **Not inside the queue class:** the `softLimit` field inside `AdaptiveLifoCoDelCallQueue` only selects LIFO mode. It does **not** limit `offer`. A queue used directly accepts up to `capacity`, whatever `softLimit` is.
   - **Per queue, not total:** the bound is per queue. The total for the executor is `numCallQueues x limit`, plus the priority/replication/bulkload executors, each with its own key.

**A4. Other consumers.** Other things use the same memory and are outside this key's control:
- **Running calls:** at most `handlerCount`, each with its request and its response cell block.
- **Other executors' queues:** `hbase.ipc.server.{priority,replication,bulkload}.max.callqueue.length`.
- **Netty buffers not yet framed:** partial frames and the cumulation buffer for each connection.
- **Responses waiting to be written** to slow clients.
- **Byte-level cap:** `hbase.ipc.server.max.callqueue.size` caps queued plus running request bytes across all executors.
- **Everything else on the RegionServer heap:** memstore, block cache, scanners, WAL buffers.

**A5. Evidence beyond the source.**
- Existing tests: `TestSimpleRpcScheduler.testSoftAndHardQueueLimits` (`hbase-server/src/test/java/org/apache/hadoop/hbase/ipc/TestSimpleRpcScheduler.java:546-583`, deadline queue, soft limit changed online), plus `testCoDelScheduling` and `testCoDelLifoWithRpcCalls` (`:639`, `:846`).
- HBASE-15136 "Explore different queuing behaviors while busy" (adds the CoDel queue): https://issues.apache.org/jira/browse/HBASE-15136 (in-tree `RELEASENOTES.md:9399-9412`, `CHANGES.md:2842`).
- HBASE-15306 "Make RPC call queue length dynamically configurable" (soft/hard limit split): https://issues.apache.org/jira/browse/HBASE-15306 (`CHANGES.md:3375`).
- HBASE-16089 "Add on FastPath for CoDel": https://issues.apache.org/jira/browse/HBASE-16089 (`CHANGES.md:3287`); HBASE-17746 (`RELEASENOTES.md:7348-7350`, the CoDel executor became `FastPathBalancedQueueRpcExecutor`).
- JDK 8 `LinkedBlockingDeque(int capacity)` / `offer` contract ("returning false if no space is currently available"): https://docs.oracle.com/javase/8/docs/api/java/util/concurrent/LinkedBlockingDeque.html.

## B. Verification solution

**B1. Claim under test.**
- **Count:** with `hbase.ipc.server.callqueue.type=codel`, the number of calls held in a general call queue never exceeds `min(L + D − 1, capacity)`, where `L = hbase.ipc.server.max.callqueue.length`, `capacity = max(L, 250)` (line 76), and `D` is the number of concurrent dispatching threads. With a single dispatcher, the queue plateaus at exactly `L`, and calls beyond that are rejected with `CallQueueTooBigException`.
- **Memory:** the RegionServer memory pinned by queued requests rises linearly with `L` at about one request size per slot, and stops rising once the queue is full, however many more requests arrive.

### B2. Unit tier

**B2a. Environment and build.**
- **Machine:** Linux, JDK 8, Maven ≥ 3.5.
- **Copy the source to local disk** (never build in the shared tree): `rsync -a ~/hbase-2.6.7/ /mydata/$USER-s4/hbase-src/ && cd /mydata/$USER-s4/hbase-src`
- **Build:** `mvn -pl hbase-server -am install -DskipTests -Dhadoop.profile=3.0`
- **New test file:** `hbase-server/src/test/java/org/apache/hadoop/hbase/ipc/TestCodelQueueCapacityBound.java`, in package `org.apache.hadoop.hbase.ipc` so that protected `getQueues()` and the package-private executors are reachable.
  - Use JUnit 5 + Mockito like `TestSimpleRpcScheduler`: `@Tag(RPCTests.TAG) @Tag(MediumTests.TAG)`.
- **Run:** `mvn -pl hbase-server test -Dtest=TestCodelQueueCapacityBound -Dhadoop.profile=3.0 -Dsurefire.failIfNoSpecifiedTests=false`
- **Heap:** surefire runs with `-Xmx2200m` (`pom.xml:728,739`). The largest case below pins about 0.4 GiB.

> **Stage-4 amendment A1 (2026-12-08, runbook; B2a).** Build and run as follows instead of the lines above. The source is
> the per-case copy made by `copy-source.sh pc75:/mydata/jingsong-s4-hbase/hbase.ipc.server.max.callqueue.length-AdaptiveLifoCoDelCallQueue-capacity-run1/src`
> (never the shared tree); there is **no** `mvn install` (it would overwrite the shared `~/.m2` 2.6.7 artifacts, which
> already hold the node's full build). The test file is copied into that copy and run online with
> `mvn -B -pl hbase-server test -Dtest=TestCodelQueueCapacityBound -Dhadoop.profile=3.0 -DfailIfNoTests=false -Dsurefire.failIfNoSpecifiedTests=false`
> (harness `unit-run.sh`), then upstream `TestSimpleRpcScheduler` the same way as a regression check (recorded only). The
> outcome is read from the surefire counts (Tests run / Failures / Errors) and the printed `O41-` lines, not from Maven's
> exit code. The fork uses the module default `hbase-surefire.argLine` (`-Xmx2200m -Xms1000m`, no GC flag: Parallel GC on JDK 8).

**B2b. Knobs.**
- **U1 (the target line in isolation):** `capacity` C ∈ {1, 10, 250, 1000}, with constructor `softLimit` = 5 in every case. The fixed soft limit shows that `softLimit` does not bound `offer`.
- **U2 (executor, single dispatcher):** `L` ∈ {10, 50, 100, 200, 400}. These give `capacity` = 250, 250, 250, 250, 400. They cover the default per-queue value for 1 handler (10), values below the 250 floor, and one value above it.
  - Set with `conf.setInt(RpcScheduler.IPC_SERVER_MAX_CALLQUEUE_LENGTH, L)` and `conf.set(RpcExecutor.CALL_QUEUE_TYPE_CONF_KEY, "codel")`.
  - Use 1 handler and `hbase.ipc.server.callqueue.handler.factor=0`, giving 1 queue.
- **U3 (concurrent dispatchers):** `L` ∈ {100, 250, 400} with D = 16 dispatcher threads.
- **U4 (online resize against the hard capacity):** start at `L=100` (capacity 250). Resize to 200, then to 400. Separately, start at `L=300` and resize to 400. Resizing means `conf.setInt(...)`, then `executor.resizeQueues(conf)`, then `executor.onConfigurationChange(conf)`, the same order `SimpleRpcScheduler.onConfigurationChange` uses.

**B2c. Workload.**
- **Mock calls:** each call is a Mockito `CallRunner` whose `getRpcCall()` returns a mocked `ServerCall` with:
  - `getReceiveTime()` = now
  - a `RequestHeader` with `NORMAL_QOS`
  - `getSize()` = 1,048,576
  - a 1 MiB `byte[]` payload kept in a field of a small wrapper that the test keeps for accepted calls only. Rejected calls' payloads are discarded at once, as the server does.
- **Blocking the handler:** the first call's `run()` blocks on a `CountDownLatch release`, which occupies the single fast-path handler. Every later call goes to the queue.
- **U1:** `offer` C + 50 calls directly into `new AdaptiveLifoCoDelCallQueue(C, 100, 100, 0.8, new LongAdder(), new LongAdder(), 5)`.
- **U2:** build `new FastPathBalancedQueueRpcExecutor("default.FPBQ", 1, "codel", L, priority, conf, null)`, then `start(0)`, then dispatch N = 600 calls from one thread. Arithmetic: 600 > 400 + 1, so the limit is reached and passed for every L.
- **U3:** same executor; 16 threads each dispatch 100 calls after a common start barrier (1,600 calls > 400).
- **U4:** after each resize, dispatch 300 more calls.

**B2d. Observables and instruments.**
- **Queue count, accepted, rejected:** `executor.getQueueLength()` (`RpcExecutor.java:422-428`, the check's operand summed over queues) and `executor.getQueues().get(0).size()`. Count `dispatch` results (true/false).
- **U3 maximum:** sample `queue.size()` after every successful dispatch on every thread. Record the maximum with an `AtomicInteger`, plus the final size.
- **Pinned bytes:**
  - sum of payload lengths of accepted calls still referenced
  - `MemoryMXBean.getHeapMemoryUsage().getUsed()` after `System.gc()` three times with 200 ms sleeps between, taken before dispatch and at the plateau. This is coarse; report it as a delta.
- **Not observable here:** real Netty request buffers. The cluster tier covers them.

**B2e. Procedure.**
1. Write the test with four `@Test` methods (U1–U4). Each method creates its own executor and in `finally` calls `release.countDown()` and then `executor.stop()`.
2. Each method prints one line: `U<k> L=<L> cap=<C> accepted=<a> rejected=<r> queueLen=<q> maxSeen=<m> heapDeltaMiB=<h>`.
3. Run the command from B2a. Collect the lines from `hbase-server/target/surefire-reports/*TestCodelQueueCapacityBound-output.txt`.
4. Assertions encode B2f. The test must also print the values when an assertion fails, so stage 4 can record them.

> **Stage-4 amendment A2 (2026-12-08, instruments; B2b-B2e).** The test is one ordered JUnit 5 `@Test` (method order is not
> fixed in JUnit 5), harness `TestCodelQueueCapacityBound.java`, with these changes:
> - **Calls.** Each call is a `CallRunner` subclass (`ProbeCall`, same package, `rpcServer = null` so the constructor adds
>   no call size) whose `RpcCall` is a `java.lang.reflect.Proxy` stub that **holds the payload** (`byte[]`), as a real
>   `ServerCall` holds its request frame. No Mockito mock: Mockito records every invocation and keeps it reachable. The
>   test keeps no reference to accepted calls (only the queue does) and drops rejected calls at once. `run()` of the first
>   call blocks on the release latch; `drop()` only counts.
> - **Deterministic hold.** The first call is dispatched alone and the test waits (≤ 10 s) until the handler has entered its
>   `run()` before dispatching the rest, so exactly one call is with the handler (fast path or queue) and every later call
>   meets the queue.
> - **Discarded warm-up arm W** (the U2 workload at L = 10, codel) runs first; every baseline is taken after it.
> - **U1 payload 1 KiB** (U1 is count-only; C = 1000 × 1 MiB would pin ≈ 1 GiB of the 2200m fork).
> - **Heap reading:** `System.runFinalization()` + `System.gc()` twice, then this JVM's `jcmd GC.class_histogram` (JDK 8
>   `jcmd`, live objects after a full GC): `Total` bytes and `[B` bytes. This replaces `MemoryMXBean…getUsed()` (TLAB- and
>   eden-granular, lessons of orders 16/26). U2/F baseline H0 is taken after the executor is started and **before** the
>   first (blocking) call; H1 at the plateau. Resolution: exact bytes of live objects.
> - **Controls are arms of the same test:** F = U2 with `callqueue.type=fifo` at all five L; UB = codel L = 10 with the
>   handler never blocked (600 calls, then ≤ 10 s settle).
> - **Readings are printed** as `O41-<arm> key=value …` lines; the frozen bands (A3) are applied by `analyze.py`, not by
>   assertions (an assertion would stop the method at the first miss and lose the later arms).

**B2f. Predictions.**

| Case | Prediction |
|---|---|
| U1 | Exactly C `offer`s return true; offer number C+1 and later return false; `size()` = C. This holds for C = 1000 even though `softLimit` = 5. |
| U2 | For every L: accepted = L + 1 (one call to the fast-path handler), rejected = 599 − L, `getQueueLength()` = L. Heap delta ≈ (L+1) MiB (±30 MiB); accepted payload sum = (L+1) x 1 MiB exactly. |
| U3, L=100 | 100 ≤ final size ≤ 115 (= L + D − 1), and maximum seen ≤ 115. |
| U3, L=250 and L=400 | Final size = maximum seen = L exactly (soft = hard; the deque refuses the overflow). |
| U3, all L | The queue size never exceeds `capacity`. |
| U4, from 100 | After resize to 200: queue grows to 200, and 100 of the 300 new calls are rejected. After resize to 400: a WARN line, the queue stays at 200, and all 300 new calls are rejected. |
| U4, from 300 | Resize to 400 is refused; the queue plateaus at 300. |

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| U1 accepted = C, U2 queue = L, U3 maximum ≤ min(L+15, capacity), U4 refusal above 250 | Claim supported at the mechanism level. |
| U1 accepts more than C | Line 76 does not bound the deque. **Claim wrong.** |
| U2 queue length > L with one dispatcher, or accepted > L+1 | Soft check not effective. **Claim wrong** for the soft limit. |
| U3 maximum > capacity | Hard capacity bypassed. **Claim wrong.** |
| U3 maximum between L and L+15 for L < 250 | Expected soft-limit race; consistent with the claim. |
| U4 resize to 400 accepted (queue > 250) | Hard capacity not fixed at construction. The claim about line 76 is wrong; the soft-limit claim still stands. |
| Heap delta not tracking (L+1) MiB while counts are right | The memory link is unclear at unit level (GC noise). Defer to the cluster tier. |
| Fewer than L+1 accepted for every L (for example the handler never blocks) | Test setup invalid; the limit was not reached. Not a confirmation. |

> **Stage-4 amendment A3 (2026-12-08, prediction and readings; B2f, B2g). Frozen unit bands** (S = 1,048,576-byte payload;
> one `byte[1048576]` is 1,048,592 B in a histogram):
> - **U1** (C ∈ {1, 10, 250, 1000}, softLimit 5): accepted = C, rejected = 50, first refused offer = C + 1, `size()` = C.
> - **U2** (codel, L ∈ {10, 50, 100, 200, 400}): accepted = L + 1, rejected = 599 − L, `getQueueLength()` = L, and the live
>   heap rise H1 − H0 (histogram `Total`) ∈ [(L+1) × 1,048,592 − 2 MiB, (L+1) × 1,048,592 + 4 MiB]. Retained copies counted
>   from source: the payload array once per accepted call (held by the stub, reached from the `CallRunner` in the deque or
>   in the handler); `LinkedBlockingDeque` nodes, `ProbeCall`, proxy and handler objects ≈ 150 B per call (≤ 0.06 MiB at
>   L = 400); rejected calls unreachable. Allowance −2 MiB / +4 MiB: logging and `jcmd` attach objects, classes loaded
>   after H0, histogram rounding (none: exact).
> - **F** (fifo control): accepted = L + 1, `getQueueLength()` = L for every L (heap recorded only).
> - **UB** (unblocked control): queue length after the settle = 0 and ran + dropped = accepted (heap and rejections recorded only).
> - **U3** (D = 16): L = 100: 100 ≤ final size ≤ 115 and maximum seen ≤ 115; L = 250 and L = 400: final size = maximum seen = L;
>   all L: no sample above `capacity`, and queued + rejected = 1,600.
> - **U4** from L = 100: initial queue 100 (hard limit 250); after resize to 200: limit 200, **100 of the 300 new calls
>   accepted and 200 rejected**, queue 200 (the filed "100 of the 300 new calls are rejected" contradicts its own 100 → 200
>   growth and the cluster row B3f "B: 200"; arithmetic fix, not reading-dependent); after resize to 400: limit stays 200,
>   0 accepted, 300 rejected, queue 200, one WARN `Requested soft limit 400 exceeds queue hard limit/capacity 250`.
>   From L = 300: initial queue 300 (hard limit 300); after resize to 400: limit stays 300, 0 accepted, 300 rejected,
>   queue 300, one WARN `… capacity 300`.
> - **Verdict mapping:** every band above met (and `O41-HOLD … handlerEntered=true` for every held arm) → **Confirmed —
>   caps**. U1 accepts more than C, U2 queue > L or accepted > L + 1, U3 above `capacity`, or U4 limit above the hard limit
>   (queue > 250 from 100, > 300 from 300) → **Refuted** (B2g rows 2–4, 6). All count bands met but a U2 heap band missed
>   → **Partial — caps** (B2g row 7: memory link unclear at unit level; does not settle). A held arm whose handler never
>   entered, or accepted < L + 1 for every L → **Not confirmed (invalid setup)** (B2g row 8). Any other count miss (for
>   example a control band) → **Partial**.

**B2h. Controls.**
- **FIFO control:** repeat U2 with `callqueue.type=fifo` (`LinkedBlockingQueue(queueHardLimit)`). The same plateau shows that the limit is the executor's, applied the same way.
- **Unbounded-handler control:** with handlers not blocked (latch released before dispatch), queue length stays near 0. This shows the plateau comes from the cap, not from the test harness.
- **Delta-only heap:** the heap reading is a delta against a baseline taken in the same JVM after GC.

### B3. Cluster tier

**B3a. Environment and build.**
- **Host:** one Linux host with at least 8 GiB RAM and 10 GiB free local disk under `/mydata/$USER-s4/`. JDK 8 (or 11).
- **Distribution:**
  - Build: in the local copy from B2a, `mvn clean install -DskipTests -Dhadoop.profile=3.0 && mvn package assembly:single -DskipTests -Dhadoop.profile=3.0`.
  - Unpack: `tar xzf hbase-assembly/target/hbase-2.6.7-bin.tar.gz -C /mydata/$USER-s4/`, then set `HBASE_HOME=/mydata/$USER-s4/hbase-2.6.7`.
- **Mode:** pseudo-distributed on the local filesystem, with HBase-managed ZooKeeper, HMaster and one HRegionServer as separate JVMs.
- **Two configuration directories**, so the single-handler RegionServer settings do not affect the Master (both read `hbase.regionserver.handler.count`):
  - `R=/mydata/$USER-s4/cq`; `cp -r $HBASE_HOME/conf $R/conf-master; cp -r $HBASE_HOME/conf $R/conf-rs`
  - Both `hbase-site.xml` files:
    - `hbase.cluster.distributed=true`
    - `hbase.rootdir=file://$R/root`
    - `hbase.wal.dir=file://$R/wal`
    - `hbase.tmp.dir=$R/tmp`
    - `hbase.zookeeper.property.dataDir=$R/zk`
    - `hbase.unsafe.stream.capability.enforce=false`
    - `hbase.zookeeper.quorum=localhost`
  - `$R/conf-rs/hbase-site.xml` in addition:
    - `hbase.ipc.server.callqueue.type=codel`
    - `hbase.regionserver.handler.count=1`
    - `hbase.ipc.server.callqueue.handler.factor=0` (1 queue)
    - `hbase.ipc.server.max.callqueue.length=L`
    - `hbase.ipc.server.max.callqueue.size=1073741824` (default, stated explicitly; above 400 MiB, so it does not bind)
    - `hbase.netty.rpcserver.allocator=heap` (request frames land on the Java heap where they can be measured)
    - `hbase.netty.worker.count=1` (one dispatcher, so D = 1)
    - `test.gate.file=$R/gate`
  - Both `hbase-env.sh` files: `export HBASE_LOG_DIR=$R/logs`, `export HBASE_PID_DIR=$R/pids`, `export HBASE_MANAGES_ZK=true`. In `conf-rs`: `export HBASE_HEAPSIZE=2g`, `export HBASE_REGIONSERVER_OPTS="-XX:+UseG1GC -Xms2g"`.
- **Gate coprocessor** (holds the one handler deterministically). Source `$R/cp/qtest/GatePutObserver.java`:
  ```java
  package qtest;
  import java.io.*; import java.nio.file.*; import java.util.Optional;
  import org.apache.hadoop.hbase.CoprocessorEnvironment;
  import org.apache.hadoop.hbase.client.Put;
  import org.apache.hadoop.hbase.coprocessor.*;
  import org.apache.hadoop.hbase.wal.WALEdit;
  public class GatePutObserver implements RegionCoprocessor, RegionObserver {
    private Path gate;
    @Override public Optional<RegionObserver> getRegionObserver() { return Optional.of(this); }
    @Override public void start(CoprocessorEnvironment env) {
      gate = Paths.get(env.getConfiguration().get("test.gate.file", "/tmp/qtest.gate")); }
    @Override public void prePut(ObserverContext<RegionCoprocessorEnvironment> c, Put p, WALEdit e)
        throws IOException {
      while (Files.exists(gate)) {
        try { Thread.sleep(50); } catch (InterruptedException ie) {
          Thread.currentThread().interrupt(); throw new InterruptedIOException(); } } }
  }
  ```
  - Build: `javac -cp "$($HBASE_HOME/bin/hbase classpath)" -d $R/cp/cls $R/cp/qtest/GatePutObserver.java && jar cf $HBASE_HOME/lib/qtest-gate.jar -C $R/cp/cls .`
- **Client program** `$R/cp/qtest/QFill.java`:
  - Arguments: `N`, `valueBytes`, `rowPrefix`, `holdSeconds`.
  - Client settings: `hbase.client.retries.number=0`, `hbase.rpc.timeout=900000`, `hbase.client.operation.timeout=900000`.
  - Opens one `AsyncConnection`, issues N `AsyncTable.put`s of rows `rowPrefix%05d`, family `f`, qualifier `q`, value `valueBytes` random bytes, all without waiting.
  - Every 5 s for `holdSeconds` it prints `done_ok`, `rejected_tooBig` (cause chain contains `CallQueueTooBigException` or the message "Call queue is full"), `dropped` (`CallDroppedException`), `other`, and `pending`.
  - It then waits for all futures and exits.
  - Compile like the coprocessor; run with `java -Xmx3g -cp "$R/cp/cls:$($HBASE_HOME/bin/hbase classpath)" -Dhbase.zookeeper.quorum=localhost qtest.QFill ...`.

> **Stage-4 amendment A4 (2026-12-08, runbook; B3a, B3e).** Environment as run (harness `cluster-run.sh`):
> - **Distribution:** the node's built `/mydata/jingsong-s4-hbase/hbase-2.6.7` (same source, `-Dhadoop.profile=3.0`,
>   environment.md §3) copied to the run folder `…-run1/cluster/hbase`; no rebuild, no `mvn install`. `$R` is
>   `/mydata/jingsong-s4-hbase/hbase.ipc.server.max.callqueue.length-AdaptiveLifoCoDelCallQueue-capacity-run1/cluster`.
> - **Classpath:** `bin/hbase classpath` gives the shaded *client* classpath, on which `GatePutObserver` does not compile.
>   Compile and run QFill with `hbase --config $R/conf-master --internal-classpath classpath`, log4j jars prepended.
> - **JVM options:** both conf dirs set `HBASE_OPTS=-XX:+UseG1GC` (when `HBASE_OPTS` is unset `bin/hbase` adds CMS on
>   JDK 8, which conflicts with the RS's G1); conf-master `HBASE_HEAPSIZE=1g` (stated, the shipped default is 30 GiB);
>   conf-rs as filed (`HBASE_HEAPSIZE=2g`, `-Xms2g -XX:+UseG1GC`) plus `-XX:NativeMemoryTracking=summary` and a GC log.
>   `HBASE_LOG_DIR`/`HBASE_PID_DIR` are exported by the script per arm (`$R/out/<arm>/`, `$R/pids`).
> - **Restart:** every arm is a **full** restart (ZooKeeper, master, RS via `hbase-daemon.sh --config …`; stop with
>   `hbase master stop --shutDownCluster`, then ZooKeeper, waiting on each JVM pid) on the same data dir, instead of
>   restarting only the RS; the per-arm `conf-rs` differs only in L and `max.callqueue.size`.
> - **Table:** created once with `DisabledRegionSplitPolicy` (one region whatever is written after a release) plus the gate
>   coprocessor as filed.
> - **QFill:** `-Xmx4g -XX:MaxDirectMemorySize=4g` (the 2 MiB size control sends 1.2 GiB); one shared random value array
>   for all puts (content is irrelevant; the client holds one copy); the region location is fetched once before the burst;
>   hold < 0 means sequential puts (warm-up only). `jps` checks are replaced by `ps -eo user,pid,comm | awk '$3=="java"'`.

**B3b. Knobs.**
- **Main sweep:** `hbase.ipc.server.max.callqueue.length` L ∈ {10, 50, 100, 200, 400}, giving capacity 250, 250, 250, 250, 400. Set in `$R/conf-rs/hbase-site.xml`, with a **RegionServer restart** per value (line 76 is fixed at construction).
- **Online sub-run:** start at L=100, then `update_config` to 200, then to 400. This uses `hbase shell` `update_config '<rs servername>'` after editing `$R/conf-rs/hbase-site.xml`; no restart.
- **Positive control:** `hbase.ipc.server.max.callqueue.size=104857600` (100 MiB) with L=400 (restart).
- **Size control:** value size 2 MiB at L=100 (no config change).

**B3c. Workload.**
- One table `qtest` with one region and family `f`, with the gate coprocessor attached.
- With the gate file present, the first Put occupies the only handler indefinitely. Each further Put is a ~1 MiB request (1,048,576-byte value + row/keys + about 100 bytes of RPC header). These sit in the single CoDel queue or are rejected.
- N = 600 > 401 = L_max + 1, so the limit is reached and passed for every L. The client sends everything in under a few seconds on localhost.
- Hold the queue for `holdSeconds` = 120 while measuring, then delete the gate file so everything drains.
- **Memory arithmetic:**
  - At L=400 the RegionServer pins about 401 MiB of requests, within its 2 GiB heap and below the 1 GiB byte cap.
  - The client holds 600 MiB of values in 3 GiB.
- **Duration:** about 5 min per L value, including the restart.

**B3d. Observables and instruments.**
- **RS IPC metrics:** `curl -s 'http://localhost:16030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=IPC'`, every 5 s into `$R/meas/ipc-L<L>.jsonl`. Fields:
  - `numCallsInGeneralQueue` (the operand)
  - `queueSize` (`callQueueSizeInBytes`)
  - `numActiveGeneralHandler`
  - `exceptions.callQueueTooBig`
  - `numGeneralCallsDropped`
  - `numLifoModeSwitches`
- **RS heap (the actual resource):**
  - `jcmd $RSPID GC.class_histogram | head -15`, which forces a full GC first. Record the bytes of `[B`, and also `io.netty` heap-buffer classes if listed.
  - `jcmd $RSPID GC.heap_info`, taken right after.
  - Take one baseline after the table is created and before QFill starts, and one at the plateau (≥ 30 s after QFill reports `pending` steady).
  - `RSPID=$(cat $R/pids/hbase-$USER-regionserver.pid)`.
- **Process memory, as a cross-check:** `grep VmRSS /proc/$RSPID/status` at the same moments.
- **Config confirmation:** `grep "Instantiated default.FPBQ.Codel" $R/logs/*regionserver*.log`, which should show `queueClass=class org.apache.hadoop.hbase.ipc.AdaptiveLifoCoDelCallQueue; numCallQueues=1, maxQueueLength=<L>, handlerCount=1` (`RpcExecutor.java:203-206`). For the online sub-run, grep `Requested soft limit`.
- **Client:** QFill's counters.
- **Memstore control:** `memStoreSize` in `Hadoop:service=HBase,name=RegionServer,sub=Server`.
- **Not directly observable:**
  - the hard capacity value (it appears only through behaviour above 250, or through the WARN on resize)
  - per-call retained bytes. The heap delta mixes request frames with Netty cumulation slack.

**B3e. Procedure.**
1. Build the distribution, the coprocessor jar and QFill (B3a). Create the `$R` directories: `mkdir -p $R/{root,wal,tmp,zk,logs,pids,meas}`.
2. Start the cluster:
   ```
   $HBASE_HOME/bin/hbase-daemon.sh --config $R/conf-master start zookeeper
   $HBASE_HOME/bin/hbase-daemon.sh --config $R/conf-master start master
   $HBASE_HOME/bin/hbase-daemon.sh --config $R/conf-rs start regionserver
   ```
   Wait until `echo status | $HBASE_HOME/bin/hbase --config $R/conf-master shell -n` shows 1 live server.
3. Create the table (once):
   ```
   create 'qtest','f'
   alter 'qtest', METHOD=>'table_att', 'coprocessor'=>'|qtest.GatePutObserver|1073741823|'
   ```
4. For each L in {10, 50, 100, 200, 400}:
   1. Set L in `$R/conf-rs/hbase-site.xml`.
   2. Restart the RS: `hbase-daemon.sh --config $R/conf-rs restart regionserver`. Wait until `qtest` is online (`is_enabled 'qtest'` and a `get` works with the gate absent).
   3. Confirm the "Instantiated ... Codel" log line.
   4. Take the baseline heap and JMX readings.
   5. `touch $R/gate`.
   6. Run `QFill 600 1048576 L<L>- 120` in the background. Start the JMX sampler.
   7. At t = 60 s, take the plateau heap and JMX readings.
   8. At t = 120 s: `rm $R/gate`. Wait for QFill to exit and record its final counters. After release, CoDel may drop many queued calls as `CallDroppedException`; record this but do not use it for the claim.
5. **Online sub-run:**
   1. Set L=100 and restart; `touch $R/gate`; `QFill 600 1048576 A- 600` (keep it running). Read the plateau.
   2. Edit `conf-rs` to L=200 and run `update_config '<servername from status "detailed">'`. Run `QFill 300 1048576 B- 60`. Read the plateau.
   3. Edit to L=400 and run `update_config` again. Grep the RS log for `Requested soft limit 400 exceeds queue hard limit/capacity 250`. Run `QFill 300 1048576 C- 60`. Read the plateau.
   4. `rm $R/gate`.
6. **Positive control:** L=400 and `max.callqueue.size=104857600`, then restart and repeat step 4.
7. **Size control:** L=100 and restart, then `QFill 600 2097152 S- 120`.
8. **Teardown:**
   ```
   rm -f $R/gate
   $HBASE_HOME/bin/hbase-daemon.sh --config $R/conf-rs stop regionserver
   $HBASE_HOME/bin/hbase-daemon.sh --config $R/conf-master stop master
   $HBASE_HOME/bin/hbase-daemon.sh --config $R/conf-master stop zookeeper
   ```
   Then `jps` shows no HRegionServer, HMaster, HQuorumPeer or QFill.

> **Stage-4 amendment A5 (2026-12-08, workload timing and observables; B3c-B3e).** Per arm, after the RS is up with 3
> regions (`hbase:meta`, `hbase:namespace`, `qtest`) and the config is checked (A7 validity): a **discarded warm-up** with
> the gate absent, **sequential** (20 × 1 KiB, then 2 × 1 MiB puts, all must succeed: the instrument check of 10:02 MST
> sent 20 concurrent warm-up puts and one got `CallQueueTooBigException` at L = 10, the one handler being slower than the
> burst); 15 s idle; baseline **B0**; `touch gate`; QFill at t0 (N = 600 unless stated, `holdSeconds` 120); readings **P**
> at t0 + 60 s and **P2** at t0 + 100 s; `rm gate` at t0 + 120 s; QFill exit; **DRAIN** 15 s later; stop.
> - **Memory reading (B0, P, P2, DRAIN):** `jcmd <rs> GC.run` twice, then `GC.class_histogram` (`Total` = live heap after a
>   full GC; `[B` recorded) and `VM.native_memory summary` (`Internal` committed); `VmRSS` recorded only. **ΔM = Δ`Total` +
>   Δ`Internal`.** Reason (source, not a reading): with `hbase.netty.rpcserver.allocator=heap`, HBase's
>   `HeapByteBufAllocator` (`HeapByteBufAllocator.java:33-53`) is a pooled allocator whose `isDirectBufferPooled()` is true,
>   so Netty's `ioBuffer()` (socket reads, and the first cumulation of a frame) returns **pooled direct** buffers; only
>   cumulation re-allocations through `alloc.buffer()` are heap. Netty (shaded 4.1.131) allocates direct chunks with
>   `Unsafe.allocateMemory`, which NMT counts under `Internal` on JDK 8. A `[B`-only reading would miss frames held
>   off-heap. Resolution: histogram exact bytes; NMT 1 KB.
> - **JMX** (`jmxread.py --loop 1`, every 1 s through the arm): `numCallsInGeneralQueue`, `queueSize`,
>   `numActiveGeneralHandler`, `exceptions.callQueueTooBig`, `numGeneralCallsDropped`, `numLifoModeSwitches`,
>   `memStoreSize`. Values are cached up to 10 s, so a band on a gauge uses every sample in its window, never one read.
> - **Windows:** main arms: count window [t0 + 30 s, gate off); client counters: every QFill HOLD line with epoch in that
>   window. Online arm: A at t0 (600, hold 330); `update_config` to 200 at ≈ t0 + 45; B at t0 + 90 (300); `update_config`
>   to 400 at ≈ t0 + 135; C at t0 + 180 (300); readings PA/PB/PC at t0 + 45/135/225; gate off at t0 + 335; windows A
>   [t0 + 30, update200), B [B start + 30, update400), C [C start + 30, gate off).
> - **Recorded only** (no band): `numGeneralCallsDropped`, `numLifoModeSwitches`, P2, DRAIN, `VmRSS`, `[B` alone, CoDel
>   drops after release, warm-up outcomes, the master and ZooKeeper JVMs.


> **Stage-4 amendment A7 (2026-12-08, validity checks; B3d).** Per arm before the warm-up: the RS log line
> `Instantiated default.FPBQ.Codel with queueClass=class org.apache.hadoop.hbase.ipc.AdaptiveLifoCoDelCallQueue; numCallQueues=1, maxQueueLength=<L>, handlerCount=1`,
> `Using org.apache.hadoop.hbase.ipc.HeapByteBufAllocator for buffer allocation`, the RS `/conf` values of the eight
> conf-rs keys, and the RS command line (`-Xmx2g -Xms2g -XX:+UseG1GC -XX:NativeMemoryTracking=summary`). In each window
> `numActiveGeneralHandler` = 1 (the gate holds the handler). A failed check makes the arm invalid (Not confirmed).

**B3f. Predictions** (S ≈ 1.0 MiB per request; r = retained heap per request byte, expected 1.0–2.2 because of the Netty cumulation copies):

| Run | `numCallsInGeneralQueue` plateau | Client rejected (tooBig) | `queueSize` plateau | RS `[B` heap delta after full GC |
|---|---|---|---|---|
| L=10 | 10 | 589 | ≈ 11 MiB | 11–25 MiB |
| L=50 | 50 | 549 | ≈ 51 MiB | 51–115 MiB |
| L=100 | 100 | 499 | ≈ 101 MiB | 101–225 MiB |
| L=200 | 200 | 399 | ≈ 201 MiB | 201–445 MiB |
| L=400 | 400 | 199 | ≈ 401 MiB | 401–885 MiB |
| Online 100→200→400 | 100 → 200 → 200 (WARN logged) | A: 499, B: 200, C: 300 | 101 → 201 → 201 MiB | tracks the count |
| Positive control (bytes 100 MiB, L=400) | ≈ 98 | ≈ 501 | ≤ 100 MiB | ≈ 100–220 MiB |
| Size control (2 MiB, L=100) | 100 | 499 | ≈ 202 MiB | about 2x the L=100 value |

Further predictions:
- Across the sweep, the heap delta is linear in L (slope of r x 1 MiB per slot, R² > 0.95).
- During the hold, `numGeneralCallsDropped` = 0 and `memStoreSize` stays at its baseline.
- `VmRSS` may not shrink (the heap is pre-sized with `-Xms2g`); it is only a cross-check.

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| Plateau = L, rejected = 599 − L, heap delta linear in L and flat while extra requests are rejected | Claim confirmed: the key caps memory held by queued requests. |
| Queue count > L (with D = 1) or > capacity, or the client sees fewer rejections than 599 − L | Cap not enforced. **Claim wrong.** |
| Count capped at L but heap delta keeps growing with N, or exceeds (L+1) x 2.2 MiB + 30 MiB | Rejected requests' memory is not released, or memory is held outside the queue. **Claim wrong** for memory; the count claim stands. |
| Online resize to 400 takes effect (plateau > 250) | The line-76 capacity does not limit online growth. That part of the claim is wrong. |
| Positive control plateaus near 100 MiB while the main L=400 run reaches about 400 MiB | The workload does move memory, and a known cap binds. This validates the setup. |
| Plateau < L for every L, or `queueSize` approaching 1 GiB | Another limit bound first (byte cap, client limit). Not confirmed; check the B3a settings. |
| Handler not blocked (`numActiveGeneralHandler` = 0, puts succeed) | Gate failed; the limit was not reached. Not confirmed. |

> **Stage-4 amendment A6 (2026-12-08, frozen cluster bands; B3f, B3g).** S1 = request bytes of a 1 MiB put ∈
> [1,048,576, 1,049,600] (header + `MutateRequest` overhead measured at ≈ 135 B per 1 KiB put in the instrument check);
> S2 (2 MiB values) ∈ [2,097,152, 2,098,176].
> **Retained copies per queued request, counted from source before the freeze.** The frame is `readRetainedSlice` of the
> `ByteToMessageDecoder` cumulation (`NettyRpcFrameDecoder.java:103`); the param is parsed with aliasing
> (`ServerRpcConnection.java:400-413`), so a heap frame's value is not copied (a direct-backed frame may be copied once
> through `ByteInput`, ≤ 1 MiB for those few frames). The cumulation grows by `calculateNewCapacity` (next power of two up to
> 4 MiB), so a 1 MiB + ε frame sits in a 2 MiB buffer (a 2 MiB + ε frame in a 4 MiB one); while a slice is retained the
> buffer is neither compacted nor re-allocated (`refCnt() > 1`), and the next frame goes into its tail or into a new buffer
> (`expandCumulation`), so each queued frame keeps about one such buffer alive: r ≈ 2.0, never below 1.0 (its own bytes).
> Pooled chunks are 4 MiB (page 8 KiB, maxOrder 9). The filed r range **1.0-2.2** is kept. **Allowance:** −16 MiB (chunks
> the warm-up created and the burst reuses; baseline garbage freed later, lessons of orders 2/7), +32 MiB (one partly used
> chunk per pool kind, 2 × 4 MiB — the instrument check saw one new 4 MiB heap chunk for 5 small queued puts; per-call
> objects ≈ 2 KB × 401 ≈ 0.8 MiB; RS heap drift and NMT `Internal` noise over 60 s).
> - **C1 count:** `numCallsInGeneralQueue` = L in every sample of the window and ≤ L in every sample of the arm.
> - **C2 disallow:** server `exceptions.callQueueTooBig` (P − B0) = 599 − L; every client HOLD line in the window:
>   `rejected_tooBig` = 599 − L, `pending` = L + 1, `done_ok` = 0, `other` = 0.
> - **C3 bytes accounted:** `queueSize` at every sample in the window ∈ [(L+1) × S1min, (L+1) × S1max].
> - **C4 memory:** ΔM(P − B0) ∈ [(L+1) × 1.0 MiB − 16 MiB, (L+1) × 2.2 MiB + 32 MiB].
> - **C5 linearity:** least-squares slope of ΔM against (L + 1) over the five arms ∈ [1.0, 2.2] MiB per slot and R² ≥ 0.95.
> - **C6 memstore control:** `memStoreSize` in every window sample = its B0 value.
> - **Online (L 100 → 200 → 400, capacity 250):** O1 count = 100 in window A, 200 in B, 200 in C (never > 250); O2 client
>   rejections A = 499 (pending 101), B = 200 (pending 100), C = 300 (pending 0), server `callQueueTooBig` (PC − B0) = 999;
>   one WARN `Requested soft limit 400 exceeds queue hard limit/capacity 250`, none before update 400; O3 ΔM(PC) − ΔM(PB)
>   ≤ +24 MiB (300 more requests arrive, nothing more is held).
> - **Positive control PC** (L = 400, `max.callqueue.size` = 104,857,600): byte check `totalRequestSize + callQueueSizeInBytes
>   > max` (`ServerRpcConnection.java:581-590`) admits 99 calls of S1 > 1 MiB (1 running + **98 queued**): count = 98 in the
>   window, client `rejected_tooBig` = 501 (pending 99), server `callQueueTooBig` = 501, ΔM ∈ [99 × 1.0 MiB − 16 MiB,
>   99 × 2.2 MiB + 32 MiB].
> - **Size control SC** (L = 100, 2 MiB values): count = 100, client `rejected_tooBig` = 499 (pending 101), server 499,
>   `queueSize` ∈ [101 × S2min, 101 × S2max], ΔM ∈ [101 × 2.0 MiB − 16 MiB, 101 × 4.4 MiB + 32 MiB].
> - **Verdict mapping:** validity (A7) and C1-C6, O1-O3, PC and SC all met → **Confirmed — caps**. Count above L (D = 1) or
>   above capacity, rejections fewer than predicted, or an online plateau above 250 → **Refuted** (B3g rows 2, 4). Counts
>   met but ΔM above a C4/PC/SC upper bound, slope > 2.2, or O3 > 24 MiB → **Refuted for memory** (B3g row 3; effect: does
>   not cap the memory). Counts met and memory within the upper bounds, but a lower bound, R², C3, C6, or a control count
>   missed → **Partial — caps** (does not settle). Plateau < L for every L, gate not holding (`numActiveGeneralHandler` ≠ 1
>   in a window), `queueSize` near 1 GiB, or validity failed → **Not confirmed** (B3g rows 6, 7).

> **Stage-4 amendment A8 (2026-12-08 12:55 EST, runbook defect D1 found in cluster attempt 1; B3b online sub-run, B3e
> step 5, B3f online row; the cluster tier restarts from its beginning).** As filed, step 5 sends `update_config` while the
> gate holds the only general handler and the queue is full. `RSRpcServices.updateConfiguration`
> (`RSRpcServices.java:3911-3921`) has no `@QosPriority`, so the admin RPC is `NORMAL_QOS` and is dispatched to the same
> general executor: with the queue full it is refused with `CallQueueTooBigException` (with the queue not full it would
> wait behind the gated handler), so the step cannot run as written; this follows from source and does not depend on a
> reading. **Fix:** each `update_config` is sent between fills, with the gate off and the queue drained (handler free).
> The online sub-run becomes three fills of 600 × 1 MiB, each held 60 s by the gate (readings at + 45 s, gate off at
> + 60 s): **A** at L = 100; then `conf-rs` L = 200 and `update_config`; **B**; then L = 400 and `update_config`; **C**.
> The claim and the count predictions are unchanged (plateau 100 → 200 → 200, one WARN `Requested soft limit 400 exceeds
> queue hard limit/capacity 250`); the client numbers follow mechanically from 600 per fill: **A 499 rejected / 101
> pending, B 399 / 201, C 399 / 201**; server `callQueueTooBig` cumulative 499 / 898 / 1297; validity adds "two
> `Reloading the configuration from disk.` lines in the RS log" (both updates applied); O3 unchanged
> (ΔM(PC) − ΔM(PB) ≤ +24 MiB). The other arms and every other band are unchanged. Instrument defect D2 fixed at the same
> time: `analyze.py` read the `QFILL HOLD_END` marker line as a counter line (it crashed on attempt 1's online data); it
> now reads only `QFILL HOLD|SENT|FINAL` counter lines (known-answer cases added). Attempt 1's readings are kept in the
> results file as a void attempt and are not used for the verdict.

**B3h. Controls.**
- **Baseline:** heap taken per run after restart and table online, with the same full-GC method.
- **Memstore:** `memStoreSize` is unchanged, because the gate blocks before the memstore. This rules out write data as the source of the heap delta.
- **Separate Master configuration:** the Master runs with its own handler count, so the result is not a side effect on the Master.
- **One dispatcher:** `hbase.netty.worker.count=1` makes the soft limit exact and removes the race.
- **Byte cap set high:** `max.callqueue.size` is set well above the largest L x S, so the count key is the one binding.
- **Size control:** separates "count cap" from "byte cap": the count stays put and the bytes scale with request size.
- **Optional FIFO run:** at L=100 with `callqueue.type=fifo` (restart). The same plateau shows the soft limit is executor-level; the codel capacity only matters for growth above 250 and the race.

**B4. Risks and cleanup.**
- **Disk:** everything lives under `/mydata/$USER-s4/` (local disk). The WAL and rootdir stay tiny because no Put reaches the memstore while the gate is closed; after release, at most about 600 MiB per run is written. Delete `$R/root $R/wal` between runs if space is short, and remove `$R` at the end.
- **Memory:** RS heap 2 GiB, client 3 GiB, Master default 1 GiB, ZooKeeper small: under 8 GiB in total.
- **Ports:** 2181, 16000/16010, 16020/16030. Check that they are free with `ss -ltn` before starting. If another person's HBase uses them on a shared node, move all ports (`hbase.master.port`, `hbase.master.info.port`, `hbase.regionserver.port`, `hbase.regionserver.info.port`, `hbase.zookeeper.property.clientPort`) to a free range in both configuration directories.
- **Gate file:** always remove `$R/gate` before stopping. A blocked handler delays RS shutdown; if `stop` hangs past 120 s, use `kill` on the PID from `$R/pids`.
- **No shared storage**, no changes outside the host, and nothing built in the shared source tree.
- **Unit tier:** surefire forks exit at the end of the run. Check `jps` for stray `surefirebooter` processes and kill any found.
- **Final check:** `jps` must show no HMaster, HRegionServer, HQuorumPeer, QFill or surefire process started by the run.

## C. Sources read

hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/AdaptiveLifoCoDelCallQueue.java
hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/RpcExecutor.java
hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/RpcScheduler.java
hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/SimpleRpcScheduler.java
hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/BalancedQueueRpcExecutor.java
hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/FastPathBalancedQueueRpcExecutor.java
hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/FastPathRpcHandler.java
hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/RpcHandler.java
hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/RWQueueRpcExecutor.java
hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/MetaRWQueueRpcExecutor.java
hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/FifoRpcScheduler.java (grep only)
hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/RpcServer.java
hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/ServerRpcConnection.java
hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/ServerCall.java
hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/CallRunner.java
hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/NettyRpcServer.java
hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/NettyServerRpcConnection.java
hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/NettyRpcFrameDecoder.java
hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/RpcServerFactory.java (grep only)
hbase-server/src/main/java/org/apache/hadoop/hbase/util/NettyEventLoopGroupConfig.java (grep only)
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/SimpleRpcSchedulerFactory.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RSRpcServices.java (onConfigurationChange)
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegionServer.java (observer registration)
hbase-server/src/main/java/org/apache/hadoop/hbase/master/MasterRpcServices.java (grep only)
hbase-server/src/main/java/org/apache/hadoop/hbase/coprocessor/RegionObserver.java (prePut signature)
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegion.java (grep only)
hbase-server/src/test/java/org/apache/hadoop/hbase/ipc/TestSimpleRpcScheduler.java
hbase-hadoop-compat/src/main/java/org/apache/hadoop/hbase/ipc/MetricsHBaseServerSource.java (grep only)
hbase-hadoop-compat/src/main/java/org/apache/hadoop/hbase/metrics/ExceptionTrackingSource.java (grep only)
hbase-common/src/main/java/org/apache/hadoop/hbase/HConstants.java (grep only)
hbase-common/src/main/resources/hbase-default.xml
pom.xml (surefire settings)
CHANGES.md, RELEASENOTES.md (JIRA references)
https://issues.apache.org/jira/browse/HBASE-15136 (cited from CHANGES.md/RELEASENOTES.md; not fetched)
https://issues.apache.org/jira/browse/HBASE-15306 (cited from CHANGES.md; not fetched)
https://issues.apache.org/jira/browse/HBASE-16089 (cited from CHANGES.md; not fetched)
https://docs.oracle.com/javase/8/docs/api/java/util/concurrent/LinkedBlockingDeque.html (JDK contract; not fetched)

## D. Stage-4 feedback

**2026-12-08 — stage 4, run 1 (node `pc75`).** Results:
`experiments/capacity-enforcement-exp/hbase/stage4-runtime-verification/jingsong/results/hbase.ipc.server.max.callqueue.length-AdaptiveLifoCoDelCallQueue-capacity--autonomous.md`.
- **Unit tier: Confirmed — caps** (B2g row 1; every A3 band met: U1 accepted = C for C = 1/10/250/1000; U2 queue = L,
  accepted L + 1, rejected 599 − L, heap 1.000 MiB per call for L = 10…400; U3 maximum 100/250/400; U4 limit stays 200 and
  300 with the WARN). Ran under freeze 1 (A1–A7).
- **Cluster tier: Confirmed — caps** (B3g row 1; every A6 + A8 band met, attempt 2 under freeze 2 (A1–A8): plateau = L,
  599 − L rejected at server and client, ΔM 29.4 / 109.5 / 209.7 / 410.1 / 810.9 MiB, slope 2.004 MiB per slot, R² = 1.0000,
  flat while more requests arrived; online 100 → 200 → 400 gave 100 / 200 / 200 with one WARN; PC 98 calls and 205.8 MiB;
  SC 4.07 MiB per slot).
- **Effect:** caps. **Outcome class: true positive** (estimate positive, both tiers Confirmed — caps).
- **Runbook defect D1 (fixed by A8):** B3e step 5 sent `update_config` while the queue was full; `updateConfiguration` is
  NORMAL priority and was refused with `CallQueueTooBigException`, so the update never applied (attempt 1 void, tier
  restarted). D2: the analysis parser read a marker line as a counter (fixed with A8).
- **For stage 3:** the memory per queued request is about 2 × the request size (power-of-two Netty cumulation buffers), not
  1 ×; part of it is pooled direct memory even with `allocator=heap`; B2f's U4 sentence, B3e step 5 and the B2a/B3a build
  commands should be rewritten as in A1, A3, A4 and A8.

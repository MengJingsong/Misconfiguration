# hbase.ipc.server.max.callqueue.length — verification solution  <!-- file: cases/hbase.ipc.server.max.callqueue.length-dispatch-currentQueueLimit--autonomous.md -->

<!-- HBase version of ../../stage3-ai-deep-read/_TEMPLATE-autonomous.md (2026-12-07, from the Hadoop
     version of 2026-11-06): same headings; tag, permalinks, configuration and build wording changed for
     HBase 2.6.7. -->

| Field | Value |
|---|---|
| Entry pointer | As given: [`RpcExecutor.java:168`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/RpcExecutor.java#L168) (`currentQueueLimit = maxQueueLength;` in the constructor `RpcExecutor`). This line is an assignment, not an if statement. It sets the soft limit. The comparison that enforces the limit, used here as the main enforcement point and for naming, is [`BalancedQueueRpcExecutor.java:59`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/BalancedQueueRpcExecutor.java#L59) `if (queue.size() >= currentQueueLimit)` in `dispatch`. With the default configuration, that check is reached through `FastPathBalancedQueueRpcExecutor.dispatch`. The read/write-split twin is [`RWQueueRpcExecutor.java:153`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/RWQueueRpcExecutor.java#L153) in `dispatchTo`. |
| Pinned source | `rel/2.6.7` |
| Session / date | autonomous agent, 2026-12-07 |
| Estimate | `positive`: the key limits how many calls one RPC call queue holds. A queued call keeps its whole request buffer alive until a handler runs it. Under overload, the memory held by the general call queues is therefore about `numQueues × limit × request size` and follows the key. The key caps a count, not bytes: memory per unit of the key scales with request size. The byte cap `hbase.ipc.server.max.callqueue.size` is a separate bound. |
| Ground | — |

## A. Constraint trace

**A1. The constraint.**
- **Name:** `hbase.ipc.server.max.callqueue.length`.
- **Kind:** configuration key.
- **First declared:** [`RpcScheduler.java:32-33`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/RpcScheduler.java#L32-L33) (`IPC_SERVER_MAX_CALLQUEUE_LENGTH`).
- **`hbase-default.xml`:** has no entry for this key. A grep of `hbase-common/src/main/resources/hbase-default.xml` shows only `callqueue.handler.factor`, `read.ratio` and `scan.ratio`.
- **Unit:** number of queued calls (`CallRunner`s) per call queue. The limit applies to each queue of the general ("default") executor, not to the server as a whole.
- **Default:** none is declared. `SimpleRpcScheduler.java:70-71` reads the key with a fallback of `RpcExecutor.UNDEFINED_MAX_CALLQUEUE_LENGTH = -1` (`RpcExecutor.java:61`). When the value is -1, the constructor at `RpcExecutor.java:164-166` derives `maxQueueLength = (handlerCount / numCallQueues) × RpcServer.DEFAULT_MAX_CALLQUEUE_LENGTH_PER_HANDLER`, where that constant is 10 (`RpcServer.java:114`).
  - `numCallQueues = max(1, round(handlerCount × hbase.ipc.server.callqueue.handler.factor))` (`RpcExecutor.java:210`; the factor defaults to 0.1 at `RpcExecutor.java:60`, matching `hbase-default.xml:208-209`).
  - With the stock RegionServer settings (`hbase.regionserver.handler.count` = 30, `HConstants.java:1153-1154`, `hbase-default.xml:199-200`): 3 queues, each with a limit of 10 × 10 = **100**, so 300 queued calls in total.
- **Other sources of the limit:**
  - `hbase.regionserver.handler.count` and `hbase.ipc.server.callqueue.handler.factor`, which set the derived default.
  - The hard capacity `queueHardLimit = max(maxQueueLength, DEFAULT_CALL_QUEUE_SIZE_HARD_LIMIT = 250)` (`RpcExecutor.java:59,169`). This is the `BlockingQueue` capacity (`RpcExecutor.java:174,183,194,199`).
  - Sibling keys for the other executors: `hbase.ipc.server.priority.max.callqueue.length`, `.replication.`, `.bulkload.` (`RpcScheduler.java:34-39`). These are not this constraint.
- **How it is set:** in `hbase-site.xml` on the RegionServer or HMaster. Both build their RPC scheduler with `SimpleRpcSchedulerFactory` by default (`RSRpcServices.java:1341`, `MasterRpcServices.java:432`).
- **Online changes:** a change can be applied without a restart through `update_config` / `update_all_config`. The path is `HRegionServer.java:2464` → `RSRpcServices.onConfigurationChange` (`RSRpcServices.java:1346-1348`) → `RpcServer.onConfigurationChange` (`RpcServer.java:321-324`) → `SimpleRpcScheduler.onConfigurationChange` (`SimpleRpcScheduler.java:149-150`) → `RpcExecutor.resizeQueues` (`RpcExecutor.java:450-471`).
  - An online value above `queueHardLimit` is refused: a warning is logged and the old limit is kept (`RpcExecutor.java:463-469`).
  - Growing past the hard capacity, which is fixed at construction, needs a daemon restart.
- **Read by:** the RegionServer and the HMaster RPC servers. This case uses the RegionServer.

**A2. What it caps.**
- **Usage-side quantity:** `queue.size()`, the number of `CallRunner`s waiting in one call queue of the general executor (`BalancedQueueRpcExecutor.java:59`).
- **Memory significance:** each `CallRunner` holds a `ServerCall`. The `ServerCall` holds the request's whole received buffer: the parsed header, the protobuf param parsed with aliasing (`ServerRpcConnection.java:412`, so byte fields point into the buffer), and the cell-block scanner (`ServerRpcConnection.java:618-623`).
  - The buffer is released only by `call.cleanup()` after the handler runs it (`CallRunner.java:156`), or by `callCleanup` (`NettyServerRpcConnection.java:86`).
- **Resource:** the RegionServer memory held by queued request buffers.
  - With the default `NettyRpcServer`, the buffer comes from Netty's `PooledByteBufAllocator.DEFAULT` (`NettyRpcServer.java:314-316`), which is off-heap direct memory on a standard JVM.
  - With `hbase.netty.rpcserver.allocator=heap`, it comes from a pooled heap allocator.
  - With `SimpleRpcServer` and `hbase.server.allocator.pool.enabled=false`, it is a plain heap `ByteBuffer` of exactly the request length (`SimpleServerRpcConnection.java:377-378`, `ByteBuffAllocator.java:162,195`).
- **Bound:** under overload, queued request bytes ≤ `numQueues × currentQueueLimit × request size` (plus a small overshoot, see A3). Each request is itself capped by `hbase.ipc.max.request.size` (default 256 MiB, `RpcServer.java:181,196`).

**A3. Mechanism.**
1. At construction, `SimpleRpcScheduler` reads the key (`SimpleRpcScheduler.java:70-71`) and passes it to the general executor.
   - The executor is `FastPathBalancedQueueRpcExecutor` for the `fifo` (default), `codel` and fast-path pluggable types; `BalancedQueueRpcExecutor` for `deadline`; `FastPathRWQueueRpcExecutor` when `hbase.ipc.server.callqueue.read.ratio > 0` (`SimpleRpcScheduler.java:84-103`).
2. `RpcExecutor` derives the default if the value is unset (`RpcExecutor.java:164-166`). It stores the soft limit at the given line, [`RpcExecutor.java:168`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/RpcExecutor.java#L168), and sizes each `BlockingQueue` to `queueHardLimit = max(limit, 250)` (`RpcExecutor.java:169,199`).
3. The request is read in. On the Netty path, `NettyRpcFrameDecoder` takes a retained slice of the frame (`NettyRpcFrameDecoder.java:103`); the frame is limited by `hbase.ipc.max.request.size`. `ServerRpcConnection.processRequest` then runs:
   - a byte-cap check against `hbase.ipc.server.max.callqueue.size` (`ServerRpcConnection.java:581-591`);
   - parsing of the param (`:596-624`);
   - creation of the `ServerCall` (`:653`);
   - dispatch: `scheduler.dispatch(new CallRunner(...))` (`:656`). The `CallRunner` constructor adds the call size to `callQueueSizeInBytes` (`CallRunner.java:63-70`).
4. `SimpleRpcScheduler.dispatch` sends normal-priority calls to `callExecutor.dispatch` (`SimpleRpcScheduler.java:215-235`).
5. `FastPathBalancedQueueRpcExecutor.dispatch` (`FastPathBalancedQueueRpcExecutor.java:66-74`):
   - It returns `false` if `currentQueueLimit == 0`.
   - If a handler is idle on the fast-path stack, the call goes straight to that handler and **the queue limit is not checked**.
   - Otherwise it calls `BalancedQueueRpcExecutor.dispatch`.
6. **The check:** [`BalancedQueueRpcExecutor.java:59`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/BalancedQueueRpcExecutor.java#L59) `if (queue.size() >= currentQueueLimit) return false;` otherwise `queue.offer(callTask)` (`:62`).
   - The RW variant is [`RWQueueRpcExecutor.java:153`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/RWQueueRpcExecutor.java#L153).
   - `offer` can also return `false` when the queue is at its hard capacity.
7. **When the limit is reached** (`dispatch` returns false):
   - `processRequest` subtracts the call size from `callQueueSizeInBytes`.
   - It records `exceptions.callQueueTooBig` (`ExceptionTrackingSource.java:42`).
   - It answers with `CallQueueTooBigException` "Call queue is full on …, too many items queued ?" (`ServerRpcConnection.java:659-666`).
   - The client retries, with its server-overloaded pause.
   - The rejected call's buffer is released when the error response is sent. The call is never queued.
8. **When below the limit:** the call waits in the queue, holding its buffer, until a handler takes it (`RpcHandler.java:70-71,100-105`, `FastPathRpcHandler.java:47-64`) and runs it.
9. **Overshoot and bypass:**
   - The check and the `offer` are not atomic (comment at `BalancedQueueRpcExecutor.java:58`). With *k* threads dispatching at the same time (Netty event loops or `SimpleRpcServer` readers), a queue can exceed the limit by up to *k*−1, but never its hard capacity.
   - Calls handed over on the fast path and calls being executed (one per handler) are not counted.
   - Requests that have been read but are still being parsed or decoded are not counted.
   - A request is read in full before it can be rejected (comment at `ServerRpcConnection.java:578-580`), so rejected requests use memory briefly.
   - `codel` queues use the soft limit only to decide when to switch to LIFO (`AdaptiveLifoCoDelCallQueue.java:110,130`). Admission is still decided at the `dispatch` check.
   - Pluggable queues receive only the hard limit (`RpcExecutor.java:194`).
   - Priority, replication, meta-transition and bulk-load calls go to other executors with their own keys (`SimpleRpcScheduler.java:105-135,222-232`).

**A4. Other consumers.** These use the same memory outside this key's control:
- the calls being executed (≤ handler count);
- the other executors' queues;
- the byte cap `hbase.ipc.server.max.callqueue.size` (default 1 GiB, `RpcServer.java:152-153,285-286`), which counts queued plus executing call bytes;
- Netty's pooled arenas, which may keep chunks after release;
- response buffers;
- memstores, block cache, WAL buffers and the rest of the RegionServer heap.

**A5. Evidence beyond the source.**
- `hbase-server/src/test/java/org/apache/hadoop/hbase/ipc/TestSimpleRpcScheduler.java:546-583` (`testSoftAndHardQueueLimits`): with `max.callqueue.length=5`, a dispatch is accepted. After an online change to 0, a dispatch is rejected. After a change to 1, a dispatch is accepted again.
- `TestRpcExecutor.java:72,97` and `TestRWQueueRpcExecutor.java:77` assert the soft-limit value.
- `client/TestFastFail.java:288,302` sets the key to 0 and 250.
- No public documentation was needed. The key is absent from `hbase-default.xml`.

## B. Verification solution

**B1. Claim under test.** When the RPC handlers are saturated and the clients offer more concurrent requests than the queue admits:
- the number of calls waiting in a general call queue stays at most `hbase.ipc.server.max.callqueue.length` (plus at most the number of concurrent dispatching threads);
- the RegionServer memory held by those queued requests is therefore proportional to the key: about `numQueues × limit × request size`;
- lowering or raising the key, at restart or online within the hard limit, lowers or raises that memory accordingly.

### B2. Unit tier

**B2a. Environment and build.**
- JDK 8 and Maven 3.5+. Copy the tree to local disk first (`rsync -a ~/hbase-2.6.7/ /mydata/<run>/hbase-src/`) and work only in the copy.
- Build with `mvn -pl hbase-server -am install -DskipTests -Dhadoop.profile=3.0`.
- New test file: `hbase-server/src/test/java/org/apache/hadoop/hbase/ipc/TestCallQueueLengthCap.java` (package `org.apache.hadoop.hbase.ipc`, so the package-private `CallRunner(RpcServerInterface, RpcCall)` constructor is accessible).
- Use JUnit 5 with `@Tag(RPCTests.TAG) @Tag(MediumTests.TAG)`, as in `TestSimpleRpcScheduler`.
- Surefire JVM: `-Xmx1g`. Run with `-DargLine="-Xmx1g"` if you need to override.

> **Stage-4 amendment A1 (2026-12-08, runbook; B2a).** Build and run as follows instead of the build and `-DargLine`
> lines above. The source is the per-case copy made by `copy-source.sh pc75:/mydata/jingsong-s4-hbase/hbase.ipc.server.max.callqueue.length-dispatch-currentQueueLimit-run1/src` (never the shared
> tree). There is **no** `mvn install` (it would overwrite the node's shared `~/.m2` 2.6.7 artifacts, which already hold
> its full build). The test file (name, package and JUnit 5 tags as filed) is copied into that copy and run online with
> `mvn -B -pl hbase-server test -Dtest=TestCallQueueLengthCap -Dhadoop.profile=3.0 -DfailIfNoTests=false -Dsurefire.failIfNoSpecifiedTests=false`
> (harness `unit-run.sh run`), then upstream `TestSimpleRpcScheduler` the same way (the reference test of the case's section A5).
> **No `-DargLine`**: the module's `<argLine>${hbase-surefire.argLine} @{jacocoArgLine}</argLine>` (`pom.xml:785`) would be
> replaced whole; the default `-Xmx${surefire.Xmx}` = `-Xmx2200m -Xms1000m` (`pom.xml:728-743`) holds the largest arm
> (301 x 1 MiB). No GC flag: Parallel GC on JDK 8. The outcome is read from the surefire counts and the printed `O52-`
> lines, not from Maven's exit code. A reduced pre-freeze instrument run (`unit-run.sh instcheck`, environment
> `O52_MODE=instcheck`: D = 60, S = 64 KiB, L in {0, 3, unset, 20}, C at L = 5 x 3 repeats, PH at L = 20) checks the
> probe and `analyze.py` end to end before the freeze; it is not a reading of the claim.

**B2b. Knobs.** `hbase.ipc.server.max.callqueue.length` ∈ {0, 5, 50, unset, 100, 200, 300}.
- **unset:** shows the derived default. With 1 handler and factor 0.1, `numCallQueues = max(1, round(0.1)) = 1`, so the derived limit is 1 × 10 = **10**.
- **0:** the shut-off case.
- **200:** below the hard limit of 250.
- **300:** above 250, so the hard capacity becomes 300.

Set each value on a fresh `Configuration` before constructing `new SimpleRpcScheduler(conf, 1 /*handlers*/, 0, 0, priority, HConstants.QOS_THRESHOLD)`. Here `priority` is a Mockito `PriorityFunction` that returns `HConstants.NORMAL_QOS`.

Online sub-case:
1. Construct with 100.
2. Call `conf.setInt(key, 20); scheduler.onConfigurationChange(conf)`.
3. Then try 400. It must be refused, because 400 > hard limit 250.

**B2c. Workload.**
- **Blocked handler:** a `CountDownLatch release`. Each task is `new CallRunner(null, call) { final byte[] payload = new byte[SIZE]; @Override public void run() { release.await(); } }` with `SIZE = 1 << 20`. `call` is `mock(ServerCall.class)` with:
  - `getSize()` returning `SIZE`;
  - `getHeader()` returning `RequestHeader.newBuilder().setMethodName("mutate").build()`;
  - `getParam()` returning `RequestConverter.buildMutateRequest(Bytes.toBytes("r"), new Put(Bytes.toBytes("row")))`.

  With `rpcServer` null, the constructor skips `addCallSize` (`CallRunner.java:68`).
- **Single-threaded dispatch:** `scheduler.start()`, then call `scheduler.dispatch(task)` 400 times. The first task is taken by the single handler, through the fast path or the queue, and blocks. Later tasks fill the queue until `queue.size() >= limit`, and every task after that is rejected. 400 is above every limit tested, so every limit is reached.
- **Concurrent variant** (limit 50): 8 threads each dispatch 100 tasks at once (800 offered), to measure the overshoot from the non-atomic check.
- Afterwards, call `release.countDown()` and `scheduler.stop()`.

**B2d. Observables and instruments.**
- `accepted`: the count of `dispatch` calls that returned true.
- `scheduler.getGeneralQueueLength()`, which is `callExecutor.getQueueLength()`, the check's own operand summed over the queues.
- Queued bytes: `CallQueueInfo info = scheduler.getCallQueueInfo()`, then sum over `info.getCalledMethodNames("Call Queue")` of `info.getCallMethodSize("Call Queue", m)`. This sums `RpcCall.getSize()` over queued calls (`RpcExecutor.java:234-238`).
- Retained heap: `ManagementFactory.getMemoryMXBean().getHeapMemoryUsage().getUsed()` after `System.gc()` three times with 200 ms sleeps. Take it before dispatching (baseline) and after the dispatch loop.
- Log every reading with `LOG.info` and assert on the predictions.
- The executing call's payload (1 MiB) is in the heap reading but not in the queue count.

**B2e. Procedure.**
1. Copy the tree. Add the test file. Build as in B2a.
2. For each knob value, run a separate `@ParameterizedTest` case (or a separate method), each with a fresh scheduler.
3. `mvn -pl hbase-server test -Dtest=TestCallQueueLengthCap -Dhadoop.profile=3.0`.
4. Collect the readings from `hbase-server/target/surefire-reports/*TestCallQueueLengthCap-output.txt`.
5. Delete the copy afterwards, or keep it only under `/mydata/<run>`.

> **Stage-4 amendment A2 (2026-12-08, instruments and procedure; B2b-B2e).** One ordered JUnit 5 `@Test` (JUnit 5 does
> not fix method order), harness `TestCallQueueLengthCap.java`, arms in this order: W (discarded warm-up: the U arm at
> L = 10), U at L = 0, 5, unset, 50, 100, 200, 300, C, O, DC, DCU, PH. Changes to the filed design:
> - **Tasks.** As filed, each task is a `CallRunner` subclass with `rpcServer = null` holding `final byte[] payload =
>   new byte[S]` (S = 1 MiB), whose `run()` waits on the release latch. Its `RpcCall` is a `java.lang.reflect.Proxy`
>   stub, not `mock(ServerCall.class)`, and the `PriorityFunction` is an anonymous class returning `NORMAL_QOS`, not a
>   Mockito mock: Mockito keeps every invocation's arguments reachable (lesson of order 2). The stub returns the filed
>   `mutate` header from `getHeader()`, S from `getSize()` and `Optional.empty()` from `getRequestUser()`
>   (`SimpleRpcScheduler.java:217-219` dereferences it). The test keeps no reference to accepted tasks (only the
>   scheduler does) and drops rejected tasks at once.
> - **Held handler, deterministic.** After `scheduler.start()` the arm waits until the single handler is parked on the
>   fast-path stack, dispatches task 1 (fast-path hand-over, `FastPathBalancedQueueRpcExecutor.java:70-71`), waits until
>   that task has started (the handler is then blocked in it), then dispatches tasks 2..400 from the one test thread.
>   After the readings the latch is released, the arm waits until every accepted task ran, and the scheduler is stopped.
> - **Readings per U arm:** accepted, rejected, index of the first refusal, accepts after a refusal, the executor's
>   `currentQueueLimit` / `queueHardLimit` / queue capacity / handler count / name (fields of `callExecutor`, read by
>   reflection; the `Instantiated ...` log line is in the surefire output), `getGeneralQueueLength()`, the filed queued
>   bytes (sum of `CallQueueInfo.getCallMethodSize("Call Queue", m)`), and the **live-heap histogram** `Total` of the test
>   JVM (`jcmd <pid> GC.class_histogram`, after `System.runFinalization()` + `System.gc()` twice) before the dispatch loop
>   and after it, instead of `MemoryMXBean.getUsed()` (TLAB-granular, orders 16 and 26). Every baseline is taken after the
>   discarded warm-up arm W (orders 7 and 26).
> - **C (concurrent variant):** at L = 50 the handler is held by one task first, then 8 threads each dispatch 100 tasks
>   (S = 0) after a `CyclicBarrier`; 20 repeats, a fresh scheduler each.
> - **O (online sub-case):** at L = 100: offer 150 (1 + 149) -> O1; `conf.setInt(key, 20)` +
>   `scheduler.onConfigurationChange(conf)`, offer 50 more -> O2; release, wait until the queue is empty and the handler
>   is idle, hold it with a new latch, offer 150 -> O3; `setInt(key, 400)` + `onConfigurationChange`, offer 50 -> O4.
>   The `Requested soft limit` WARN lines are taken from the surefire output.
> - **Controls (B2h).** DC: latch released before the arm (the handler never blocks), L = 100, 400 x 1 MiB **paced**
>   (each dispatch waits until the previous task ran), heap histogram before/after; an unpaced loop can outrun one free
>   handler and overflow the queue (order 43), so the unpaced DCU is recorded only. PH: the U arm at L = 100 with
>   S = 512 KiB.
> - Readings are printed as one `O52-...` line each and judged by `analyze.py unit` (A3), not by assertions.

**B2f. Predictions** (single-threaded dispatch, 1 handler, 1 queue).

| limit | accepted | queue length | queued bytes | heap delta (MiB) |
|---|---|---|---|---|
| 0 | 0 (rejected at `FastPathBalancedQueueRpcExecutor.java:69`) | 0 | 0 | ≈0 |
| 5 | 6 | 5 | 5 MiB | ≈6 ±3 |
| unset (derived 10) | 11 | 10 | 10 MiB | ≈11 ±3 |
| 50 | 51 | 50 | 50 MiB | ≈51 ±5 |
| 100 | 101 | 100 | 100 MiB | ≈101 ±8 |
| 200 | 201 | 200 | 200 MiB | ≈201 ±10 |
| 300 (hard 300) | 301 | 300 | 300 MiB | ≈301 ±15 |

- `accepted = limit + 1`: one task is with the blocked handler, `limit` are queued.
- Online sub-case: start at 100 and fill. Change to 20: no new task is accepted while the length is ≥ 20. Queued tasks are not evicted, so the length stays 100. After `release` drains the queue and the handler blocks again on a new latch, refilling stops at 20. Changing to 400 logs "exceeds queue hard limit/capacity 250" and the limit stays 20.
- Concurrent variant (limit 50): queue length in [50, 57].

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| queue length = limit and queued bytes = limit × 1 MiB at every knob value; heap delta tracks it within the band | Mechanism works as traced; claim supported at unit level |
| queue length > limit + 7 in the concurrent variant, or > limit in single-threaded dispatch | Check is not enforced as traced; claim wrong |
| unset gives a limit other than 10 | Default derivation traced wrongly (A1) |
| 300 accepts only 251 | The hard capacity is not `max(limit, 250)`; A3 step 2 wrong |
| online 400 accepted beyond 250 | Online refusal (A1) wrong |
| heap delta far below queued bytes (e.g. < 0.5×) | Queued calls do not retain the payload; memory claim wrong for this path |

**B2h. Controls.**
- Same dispatch count with no blocked handler (latch released first): queue length ≈ 0 and heap delta ≈ 0. This shows that the retention comes from queuing.
- Payload size halved (512 KiB) at limit 100: heap delta halves. This shows that memory = count × size and that the key caps a count.
- Read the `numCallQueues=1, maxQueueLength=…` line that the constructor logs at `RpcExecutor.java:203-206`, to confirm the configuration took effect.

> **Stage-4 amendment A3 (2026-12-08, prediction and readings; B2f, B2g, B2h). Frozen unit bands** (D = 400,
> S = 1 MiB = 1,048,576 B; one `byte[1048576]` is 1,048,592 B in a histogram; L_eff = 10 for unset):
> - **Retained copies counted from source.** Each accepted task holds its payload once (the task's own field; the queue
>   or the blocked handler references the task); the stub holds no payload; rejected tasks are unreferenced after
>   `dispatch` returns. So held payload = (L + 1) x S (L queued + 1 with the handler). Per-task objects (task, Proxy,
>   handler lambda, queue node) are about 150 B (0.05 MiB at 301 tasks). Allowance -2 MiB / +4 MiB on the histogram
>   (exact bytes; allowance for class loading, handler threads and their `MonitoredRPCHandler` status objects; the
>   pre-freeze instrument run read +1 KB per arm after its warm-up).
> - **U arms:** accepted = L + 1 (0 at L = 0), rejected = 400 - accepted, `getGeneralQueueLength()` = L (also after the
>   second histogram), first refusal at L + 2 (1 at L = 0), no accept after a refusal, queued bytes = L x S exactly;
>   executor `default.FPBQ.Fifo`, 1 queue, 1 handler, `currentQueueLimit` = L_eff, `queueHardLimit` = capacity =
>   max(L_eff, 250) (300 at L = 300, so 301 accepted there); heap delta in [accepted x 1,048,592 - 2 MiB,
>   accepted x 1,048,592 + 4 MiB]. The filed "≈ (L + 1) ± 3..15 MiB" column is replaced by this band.
> - **C:** in each of 20 repeats the 8 threads together are accepted exactly `getGeneralQueueLength()` tasks, a value in
>   [50, 57] (filed), accepted + rejected = 800.
> - **O:** O1 accepted 101, queue 100, limit 100; O2 accepted 0, queue 100 (no eviction), limit 20; O3 queue 0 after the
>   drain, accepted 21, queue 20; O4 accepted 0, queue 20, limit 20; exactly one WARN, `Requested soft limit 400 exceeds
>   queue hard limit/capacity 250`.
> - **Controls:** DC accepted 400, rejected 0, ran 400, queue 0 at the end, heap delta in [-2, +4] MiB. PH accepted 101,
>   queue 100, queued bytes 100 x 524,288, heap delta in [101 x 524,304 - 2 MiB, + 4 MiB], and PH / U(L = 100) heap ratio
>   in [0.45, 0.55].
> - **Verdict mapping (`analyze.py unit`).** Setup or validity miss (surefire failures in either class, a missing arm, a
>   wrong executor name/queue/handler count) -> **Not confirmed**. A queue above the limit the executor itself reports, an
>   accept after a refusal, a C queue above 57, or a task admitted after the online lowering to 20 (O2/O3) -> **Refuted**
>   (B2g row 2). A heap delta below half of the held payload while tasks are held -> **Not confirmed** (the payload is a
>   test field, so a flat heap is an instrument failure; replaces the filed row "memory claim wrong for this path"). Any
>   other miss (an exact count, the derived default other than 10 (B2g row 3), 300 not accepting 301 (row 4), O4 or the
>   WARN (row 5), a heap band, a control) -> **Partial** (does not settle). All met -> **Confirmed — caps** (B2g row 1).
>   Recorded only: W, DCU, the `[B` deltas.

### B3. Cluster tier

**B3a. Environment and build.**
- **Host:** one Linux host with at least 12 GB RAM and at least 20 GB free on local disk at `/mydata/<run>/`.
- **Build:** copy the tree to `/mydata/<run>/hbase-src`, then:
  - `mvn clean install -DskipTests -Dhadoop.profile=3.0`
  - `mvn package assembly:single -DskipTests -Dhadoop.profile=3.0`
  - Untar `hbase-assembly/target/hbase-2.6.7-bin.tar.gz` to `/mydata/<run>/hbase`.
- **Mode:** pseudo-distributed on the local filesystem. HMaster, one RegionServer and HBase-managed ZooKeeper run as separate JVMs.
- **`conf/hbase-site.xml`:**
  - `hbase.cluster.distributed=true`
  - `hbase.rootdir=file:///mydata/<run>/root`
  - `hbase.wal.dir=file:///mydata/<run>/wal`
  - `hbase.tmp.dir=/mydata/<run>/tmp`
  - `hbase.zookeeper.property.dataDir=/mydata/<run>/zk`
  - `hbase.unsafe.stream.capability.enforce=false`
  - `hbase.regionserver.handler.count=10`, so `numCallQueues = max(1, round(10×0.1)) = 1` and the derived default limit is 10×10 = 100.
  - `hbase.rpc.server.impl=org.apache.hadoop.hbase.ipc.SimpleRpcServer` and `hbase.server.allocator.pool.enabled=false`. Each queued request is then a single heap `byte[]` of its exact length (A2), so live heap is a clean instrument.
  - `hbase.ipc.server.max.callqueue.size=4294967296` (4 GiB), so the byte cap never binds in the main runs.
- **`conf/hbase-env.sh`:**
  - `export HBASE_LOG_DIR=/mydata/<run>/logs`
  - `export HBASE_PID_DIR=/mydata/<run>/pids`
  - `export HBASE_MANAGES_ZK=true`
  - `export HBASE_REGIONSERVER_OPTS="-Xms3g -Xmx3g -XX:+UseG1GC -XX:NativeMemoryTracking=summary"`
  - `export HBASE_MASTER_OPTS="-Xmx1g"`
  - Do not set `HBASE_HEAPSIZE` in this file.
- **Sleep coprocessor** (keeps handlers busy without filling the memstore). Source `/mydata/<run>/cp/verif/SleepObserver.java`:
  ```java
  package verif;
  import java.io.IOException; import java.util.Optional;
  import org.apache.hadoop.hbase.client.Put;
  import org.apache.hadoop.hbase.coprocessor.*;
  import org.apache.hadoop.hbase.wal.WALEdit;
  public class SleepObserver implements RegionCoprocessor, RegionObserver {
    @Override public Optional<RegionObserver> getRegionObserver() { return Optional.of(this); }
    @Override public void prePut(ObserverContext<RegionCoprocessorEnvironment> c, Put put, WALEdit edit)
        throws IOException {
      long ms = c.getEnvironment().getConfiguration().getLong("verif.sleep.ms", 1000);
      try { Thread.sleep(ms); } catch (InterruptedException e) { Thread.currentThread().interrupt(); }
      c.bypass();   // do not apply the Put: no memstore/WAL growth
    }
  }
  ```
  Build it with `javac -cp "$(/mydata/<run>/hbase/bin/hbase classpath)" -d cp/classes cp/verif/SleepObserver.java && jar cf /mydata/<run>/cp/sleep-cp.jar -C cp/classes .`.

**B3b. Knobs.** `hbase.ipc.server.max.callqueue.length` ∈ {10, 50, unset (= 100), 200}.
- All are ≤ 250, so the hard capacity stays 250 and only the soft limit changes.
- Set each in `hbase-site.xml`, then restart with `stop-hbase.sh; start-hbase.sh`.
- Online run: from unset (100), edit `hbase-site.xml` to 20, then run `echo "update_all_config" | hbase shell -n`. Then edit to 400 and run `update_all_config` again; this should be refused (> 250).
- Positive control for the instrument: limit 200 with `hbase.ipc.server.max.callqueue.size=52428800` (50 MiB), applied with a restart.

> **Stage-4 amendment A4 (2026-12-08, runbook; B3a, B3b).** Instead of the build and start lines above (harness
> `cluster-run.sh`):
> - **Distribution.** A copy of the node's built 2.6.7 distribution `/mydata/jingsong-s4-hbase/hbase-2.6.7` (the
>   `install` + `assembly:single` build of B3a, made once per node on 2026-12-07 with `-Dhadoop.profile=3.0`) into
>   `/mydata/jingsong-s4-hbase/hbase.ipc.server.max.callqueue.length-dispatch-currentQueueLimit-run1/cluster/hbase`; no `mvn clean install` from the case copy (it would overwrite the shared `~/.m2`).
> - **Daemons.** `hbase-daemon.sh --config <dir> start zookeeper|master|regionserver` (`start-hbase.sh` sshes to
>   localhost, which fails on these nodes); stop with `hbase master stop --shutDownCluster`, then the ZooKeeper daemon,
>   waiting for each JVM pid. Two conf dirs: `conf-master` (ZooKeeper + master, `HBASE_HEAPSIZE=1g`, G1) and `conf-rs`
>   (the filed B3a keys: `hbase.regionserver.handler.count=10`, `hbase.rpc.server.impl=...SimpleRpcServer`,
>   `hbase.server.allocator.pool.enabled=false`, `hbase.ipc.server.max.callqueue.size`, L), so the master keeps its own
>   defaults. Both confs and the data dirs (`rootdir`, `wal.dir`, `tmp.dir`, ZooKeeper `dataDir`) are under the run folder
>   and are rewritten at every start. RS: `HBASE_OPTS="-XX:+UseG1GC"` set explicitly (`bin/hbase` adds CMS on JDK 8 when
>   it is unset), `HBASE_REGIONSERVER_OPTS="-Xms3g -Xmx3g -XX:+UseG1GC -XX:NativeMemoryTracking=summary"` as filed, plus a
>   GC log.
> - **Gate instead of the 1-s sleep.** The coprocessor is `SlowPutGate` (harness `cq/SlowPutGate.java`): `prePut` waits
>   while a gate file is absent (closed), then calls `c.bypass()` as the filed `SleepObserver` does (no memstore or WAL
>   growth). Reason: with a 1-s sleep the 10 handlers turn the queue over 10 calls per second, so neither the plateau nor
>   the moment of a histogram is fixed, and the client's retries hide each rejection; with the gate closed all 10
>   handlers stay busy and the queue stays exactly at its plateau for the whole window. Compiled against
>   `hbase --internal-classpath classpath` (the default `hbase classpath` is the shaded client one) and put on the daemons'
>   `HBASE_CLASSPATH`. Table `cq`, family `f`, `DisabledRegionSplitPolicy`, coprocessor attribute
>   `|SlowPutGate|1001|gate.file=<run folder>/cluster/gate` (created once by `cluster-run.sh setup`).
> - **Starts** (one fresh RegionServer each): L10, L50, U100 (key unset: derived 10 x 10 = 100), L200 as filed; PC
>   (L = 200, `max.callqueue.size` = 52,428,800 as filed); SC (L unset, values 512 KiB: the filed second control). The
>   byte cap is 4 GiB (4,294,967,296) in every start but PC, as filed. The online run is on U100, the race sub-run and the
>   drain control on L10 (A6). The optional 50-thread and Netty variants are not run.

**B3c. Workload.**
1. Set up the table in `hbase shell`:
   - `create 'TestTable', 'info0'`
   - `alter 'TestTable', METHOD => 'table_att', 'coprocessor' => 'file:///mydata/<run>/cp/sleep-cp.jar|verif.SleepObserver|1001|verif.sleep.ms=1000'`
2. Start the load:
   ```
   HBASE_HEAPSIZE=3g /mydata/<run>/hbase/bin/hbase pe --nomapred --oneCon=true --autoFlush=true --valueSize=1048576 --rows=100000 randomWrite 400
   ```
   - This runs 400 client threads, each issuing one synchronous 1 MiB `Mutate` at a time.
   - Every put takes 1 s in a handler, so 10 handlers serve 10 puts/s.
   - The server holds 10 executing calls plus up to `L` queued. With 400 outstanding and L ≤ 200, the queue is offered more than it admits at every knob value, and the rest are rejected and retried.
   - Queued request bytes ≈ L × (1 MiB + ~200 B): 10, 50, 100 and 200 MiB.
   - The longest queue wait is about L/10 s = 20 s, below the default `hbase.rpc.timeout` of 60 s.
3. Duration: 3 minutes per knob value after the queue fills, about 20 s after starting PE. Then stop PE (Ctrl-C or `kill <pid>`).

**B3d. Observables and instruments** (RegionServer pid from `jps | grep HRegionServer`).
- **Actual resource:** `jcmd <pid> GC.class_histogram`, which forces a full GC and lists live objects. Sum the bytes of `[B` (byte arrays). Take it once idle before PE (baseline) and three times at the plateau, 60 s apart.
  - Secondary: `jstat -gc <pid> 5000` (OU after full GC) and `jcmd <pid> VM.native_memory summary` (for completeness; the heap path should show no change in direct memory).
- **Check operand and accounting**, from `curl -s http://localhost:16030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=IPC`, every 5 s:
  - `numCallsInGeneralQueue`, the operand summed over queues;
  - `queueSize`, which is `callQueueSizeInBytes` (queued plus executing);
  - `numActiveHandler`;
  - `exceptions.callQueueTooBig`.
- **Configuration check:** the RegionServer log line `Instantiated default.FPBQ.Fifo with queueClass=… numCallQueues=1, maxQueueLength=<L>, handlerCount=10` (`RpcExecutor.java:203-206`).
- **Not directly observable:** how many bytes each queued call adds beyond its request buffer. This is inferred from the slope.

> **Stage-4 amendment A5 (2026-12-08, workload and instruments; B3c, B3d).**
> - **Driver instead of PE.** `CqFlood` (harness `cq/CqFlood.java`, the order-43 driver): one `AsyncConnection`
>   (`hbase.client.retries.number=0`, RPC and operation timeout 600 s), region location fetched once, then N = 400 puts
>   of one 1 MiB value (rows `<prefix>%%05d`, family `f`) issued without waiting: the filed 400 outstanding 1 MiB
>   mutates. With retries 0 every rejection is one client failure, classified as `tooBig` (count check, "too many items
>   queued ?"), `tooBig_bytes` ("max.callqueue.size too small?"), `dropped` or `other`; a counter line `CQ HOLD` every
>   5 s. PE is not used: its retries (15 with back-off) hide the rejections and can fail the run before a plateau, and
>   `hbase pe` would recreate the table. One connection means one SimpleRpcServer reader dispatches, so the main plateau
>   has no race overshoot; the race sub-run uses 8 connections.
> - **Warm-up** with the gate open at every start, sequential: 20 x 1 KiB and 2 x 1 MiB puts, all must succeed.
> - **JMX** `Hadoop:service=HBase,name=RegionServer,sub=IPC` and `sub=Server` sampled every 1 s (`jmxread.py`; values
>   are cached about 10 s, so windows start at t0 + 20 or 30 s); a sample whose read failed (all fields `NA`) is dropped.
> - **Memory instrument.** ΔM = Δ(live-histogram `[B` bytes) + Δ(NMT `Internal` committed), from B0 (gate open, idle,
>   just before the gate closes) to P (t0 + 30 s); `jcmd GC.run` twice, then `GC.class_histogram` (full GC) and
>   `VM.native_memory summary`. `[B` is the filed instrument and is immune to the RegionServer report, which renders
>   each running call's request as text (`char[]`) every 3 s (order 44); NMT `Internal` adds any direct buffer. Histogram
>   `Total`, `[C`, VmRSS and the P2 reading (t0 + 90 s) are recorded only.

**B3e. Procedure.**
1. Build, untar and configure as in B3a. Build the coprocessor jar.
2. Run `start-hbase.sh`. Check `jps` shows HMaster, HRegionServer and HQuorumPeer. Create and alter the table (B3c).
3. For L in {10, 50, unset, 200}:
   1. Set L in `hbase-site.xml` (remove the property for unset).
   2. Run `stop-hbase.sh && start-hbase.sh` and wait until `status` reports 1 live server.
   3. Grep the `Instantiated default.FPBQ` line in `/mydata/<run>/logs/*regionserver*.log`.
   4. Take the idle `GC.class_histogram`.
   5. Start PE in the background with output to `/mydata/<run>/pe-L.log`. Start the `/jmx` sampler loop (`while sleep 5; do curl …; done > /mydata/<run>/jmx-L.log`).
   6. After 20 s, take three histograms 60 s apart.
   7. Stop PE and the sampler. Wait for `numCallsInGeneralQueue=0`.
4. Online run, with L unset (100) and a restart:
   1. Start PE and confirm the plateau.
   2. Edit `hbase-site.xml` to L=20 and run `update_all_config`. Sample for 90 s and take one histogram.
   3. Edit to L=400 and run `update_all_config`. Grep the log for "exceeds queue hard limit/capacity 250". Sample for 60 s.
   4. Stop PE.
5. Positive control: L=200 with `max.callqueue.size=50 MiB`, applied with a restart. Repeat step 3.5–3.7.
6. Second control: L=100 with `--valueSize=524288`.
7. Clean up as in B4.

**B3f. Predictions** (live `[B` delta = plateau minus idle; ±15 MiB or ±10%, whichever is larger).

| L | `numCallsInGeneralQueue` (plateau) | `queueSize` | live `[B` delta |
|---|---|---|---|
| 10 | 10 (≤ 10 + #readers) | ≈ 20 MiB | ≈ 20 MiB |
| 50 | ≈ 50 | ≈ 60 MiB | ≈ 60 MiB |
| unset (100) | ≈ 100 | ≈ 110 MiB | ≈ 110 MiB |
| 200 | ≈ 200 | ≈ 210 MiB | ≈ 210 MiB |

- Slope: live-heap delta vs L is ≈ 1.0 MiB per unit of L. The acceptable band is 0.8–2.2, because aliasing should prevent a second copy; a ratio near 2 would mean the param is copied.
- `exceptions.callQueueTooBig` increases at every L.
- Online change to 20: the queue drains to ≤ 20 within about 10 s, since handlers drain 10 per second and no new call is admitted above 20. The live delta falls to ≈ 30 MiB.
- Online change to 400: the warning is logged and the queue stays ≤ 20.
- Positive control (byte cap 50 MiB, L=200): `queueSize` ≤ 50 MiB + 1 request, the queue is ≈ 40, and the live delta ≈ 50 MiB. The rejections come from the byte cap ("is hbase.ipc.server.max.callqueue.size too small?").
- Half-size values at L=100: delta ≈ 55 MiB.

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| Queue length plateaus at L and live heap delta rises ≈ 1 MiB per unit L across 10→200 | Claim confirmed: the key caps memory held by queued calls |
| Queue length plateaus at L but heap delta flat across L | Queued calls do not hold the request memory; claim refuted (memory not governed) |
| Queue length exceeds L by more than the reader/event-loop count | Enforcement not as traced; claim refuted |
| Queue never reaches L (e.g. stays < L/2) at L=200 | Offered load too low (raise PE threads or `verif.sleep.ms`); not confirmed |
| Online 20 does not lower queue/heap | Online path (A1) wrong |
| Byte-cap control does not cap `queueSize`/heap at ~50 MiB | Instrument or setup broken; readings of the main runs not trusted |
| Half-size values do not halve the delta | Memory is not count × size; revisit A2 |

**B3h. Controls.**
- The positive control (byte cap) shows that the instrument sees a known cap bind on the same workload.
- `c.bypass()` keeps memstore and WAL flat. Confirm with `/jmx` `memStoreSize` ≈ 0 for TestTable.
- The idle baseline histogram removes the static heap.
- Read the `Instantiated` log line on every restart to confirm L took effect.
- The 50-thread run at L=200 (optional) keeps the queue at ≈ 40, not at the limit. This shows that memory follows offered load when the cap does not bind, and follows the cap when it does.
- Optional variant on the default `NettyRpcServer` (remove `hbase.rpc.server.impl`): watch the NMT `Other`/`Internal` section and RSS. Pooled direct arenas may keep memory after release, so judge only the direction.

> **Stage-4 amendment A6 (2026-12-08, procedure, prediction, readings and controls; B3e-B3h). Frozen cluster bands.**
> S = 1 MiB (SC: 512 KiB); H = 10 handlers; t0 = flood start; s = one request frame = S + about 140 B.
> - **Procedure per start** (`cluster-run.sh cluster <start>`): write confs, start, wait for 3 regions, validity
>   readings (RS log `Instantiated default.FPBQ.Fifo ... numCallQueues=1, maxQueueLength=<L>, handlerCount=10`,
>   `Creating org.apache.hadoop.hbase.ipc.SimpleRpcServer`, `/conf` keys, RS command line), warm-up, 15 s, sampler on.
>   **main**: MEM B0, close the gate, flood 400 x S (1 connection, hold 120 s), MEM P at t0 + 30, P2 at t0 + 90, open the
>   gate at t0 + 120, wait for the driver and an empty queue. **race** (L10): the same with 8 connections, hold 60 s.
>   **online** (U100): edit `conf-rs` to L = 20, `update_config '<server>'` with the gate open and the queue empty (an
>   admin RPC would otherwise wait in the same queue, order 41), 15 s, flood 400 x S hold 60 s; then L = 400 the same way.
>   **drain** (L10): gate open, 400 x S with at most 10 in flight; then the same unpaced (drainU, recorded only).
> - **Retained copies counted from source.** Per admitted call (L queued + H running) one heap request frame of exactly
>   its length (SimpleRpcServer with the pool off: `SimpleServerRpcConnection.java:356-359`, `ByteBuffAllocator.java:162-199`;
>   a single put carries its value inside the protobuf, which aliases the frame, `ServerRpcConnection.java:400-413`), plus
>   one value copy per running handler (`ProtobufUtil.toPut` copies the value before `prePut`, order 44), and at most
>   4 KiB of non-`[B` objects per call. So ΔM ≈ (L + H) x s + H x S ≈ (L + 20) x S. The filed "≈ L + 10 MiB" misses the H
>   value copies. Allowance -8 MiB / +16 MiB: NMT `Internal` moves in KB but takes whole pooled chunks (a 4 MiB Netty
>   direct chunk on the RegionServer's own client side), and background `[B` (metrics, ZooKeeper, WAL roller) moves by a
>   few MiB.
> - **main bands** (every good 1-s sample in [t0 + 30, t0 + 119)): `numActiveGeneralHandler` = 10 (validity);
>   `numCallsInGeneralQueue` = L exactly and never above L in [t0, t0 + 120); server `callQueueTooBig` rise and client
>   `rejected_tooBig` = 400 - (L + 10), client pending = L + 10, `done_ok` 0, `other` 0, `tooBig_bytes` 0; `queueSize` in
>   [(L + 10) x S, (L + 10) x (S + 1024)]; ΔM in [(L + 20) x S - 8 MiB, (L + 20) x S + 16 MiB]: L10 [22, 46], L50 [62, 86],
>   U100 [112, 136], L200 [212, 236] MiB. Slope of ΔM against L (10, 50, 100, 200) in [0.8, 2.2] MiB per unit (filed)
>   with R² ≥ 0.95.
> - **PC** (L = 200, byte cap 52,428,800 B): the byte check admits k = floor(52,428,800 / s) = 49 calls for any
>   s in [S + 1, S + 1024] (`ServerRpcConnection.java:581-591`; `queueSize` counts queued + running), so plateau 39 (filed
>   "≈ 40"), 351 rejected at server and client, every one `tooBig_bytes`; `queueSize` in [49 S, 49 (S + 1024)]; ΔM in
>   [59 S - 8 MiB, 59 S + 16 MiB] = [51, 75] MiB (filed "≈ 50 MiB" misses the copies).
> - **SC** (L unset = 100, S = 512 KiB): plateau 100, 290 rejected, ΔM in [60 - 8, 60 + 16] MiB, and ΔM(SC) / ΔM(U100) in
>   [0.4, 0.6] (filed "≈ 55 MiB").
> - **race** (L10, 8 connections; at most 8 SimpleRpcServer readers dispatch at once, so overshoot <= 7): one constant
>   plateau q in [10, 17] in [t0 + 20, t0 + 59), server and client rejections = 400 - (q + 10).
> - **online** (U100): after L = 20, plateau 20 in [t0 + 20, t0 + 59), 370 rejected; after L = 400, exactly one WARN
>   `Requested soft limit 400 exceeds queue hard limit/capacity 250` and the plateau stays 20; two `Reloading the
>   configuration from disk` lines. (Replaces the filed "drains to <= 20 within 10 s": the gate holds every handler, so
>   the lowering is tested on the refill.)
> - **drain control** (L10): 400 ok, 0 rejected, `numCallsInGeneralQueue` <= 10 throughout.
> - **Verdict mapping (`analyze.py cluster`).** A validity miss (config line, SimpleRpcServer, pool off, command line,
>   warm-up, handlers held, reload lines, readings present) or a main plateau below L (B3g row 4, limit never reached)
>   -> **Not confirmed**. A main plateau above L + 9, a race plateau above 19, an online-20 plateau above 20 (B3g rows 3,
>   5) or a slope below 0.4 MiB per unit (memory flat, row 2) -> **Refuted**. A PC miss -> **Not confirmed** (row 6,
>   instrument). Any other miss (exact counts, `queueSize`, a ΔM band, the slope band, SC, drain, the WARN, online 400)
>   -> **Partial** (does not settle). All met -> **Confirmed — caps** (row 1). Recorded only: P2, `Total`, `[C`, VmRSS,
>   NMT total, `memStoreSize`, race and online ΔM, drainU, `bbaPoolAlloc`.

**B4. Risks and cleanup.**
- **Memory:** the RS heap is 3 GiB, the master 1 GiB and the PE client 3 GiB, about 8 GiB in total. Check `free -g` first.
- **Disk:** all data and logs go under `/mydata/<run>`. Puts are bypassed, so the rootdir stays small (< 1 GiB).
- **Ports:** 16000, 16010, 16020, 16030 and 2181. Check they are free (`ss -ltnp`) before starting.
- **Shutdown:**
  1. Kill PE.
  2. Run `stop-hbase.sh`. If needed, `hbase-daemon.sh stop regionserver|master|zookeeper`.
  3. Check that `jps` shows no HMaster, HRegionServer, HQuorumPeer or PerformanceEvaluation process.
  4. Remove `/mydata/<run>/{root,wal,tmp,zk}` if the space is needed.
- **Unit tier:** the surefire JVM exits by itself. Release the latch in `finally` and call `scheduler.stop()` so that no handler thread is left. Never build in the shared source tree.

## C. Sources read

hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/RpcExecutor.java
hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/BalancedQueueRpcExecutor.java
hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/FastPathBalancedQueueRpcExecutor.java
hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/RWQueueRpcExecutor.java
hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/SimpleRpcScheduler.java
hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/RpcScheduler.java
hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/RpcServer.java
hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/ServerRpcConnection.java
hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/CallRunner.java
hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/RpcHandler.java
hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/FastPathRpcHandler.java
hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/AdaptiveLifoCoDelCallQueue.java
hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/NettyServerRpcConnection.java
hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/NettyRpcServer.java
hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/NettyRpcFrameDecoder.java
hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/HeapByteBufAllocator.java
hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/SimpleServerRpcConnection.java
hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/SimpleRpcServer.java
hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/RpcServerFactory.java
hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/MetricsHBaseServerWrapperImpl.java
hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/CallQueueInfo.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/SimpleRpcSchedulerFactory.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RSRpcServices.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegionServer.java
hbase-server/src/main/java/org/apache/hadoop/hbase/master/MasterRpcServices.java
hbase-server/src/main/java/org/apache/hadoop/hbase/master/HMaster.java
hbase-server/src/main/java/org/apache/hadoop/hbase/coprocessor/RegionObserver.java
hbase-server/src/main/java/org/apache/hadoop/hbase/coprocessor/ObserverContextImpl.java
hbase-common/src/main/java/org/apache/hadoop/hbase/io/ByteBuffAllocator.java
hbase-common/src/main/java/org/apache/hadoop/hbase/HConstants.java
hbase-common/src/main/resources/hbase-default.xml
hbase-hadoop-compat/src/main/java/org/apache/hadoop/hbase/ipc/MetricsHBaseServerSource.java
hbase-hadoop-compat/src/main/java/org/apache/hadoop/hbase/metrics/ExceptionTrackingSource.java
hbase-mapreduce/src/test/java/org/apache/hadoop/hbase/PerformanceEvaluation.java
hbase-server/src/test/java/org/apache/hadoop/hbase/ipc/TestSimpleRpcScheduler.java
pom.xml

## D. Stage-4 feedback

**2026-12-08 — stage 4, Jingsong's HBase share, node `pc75` (fresh worker, order 52).**

- **Results:** `experiments/capacity-enforcement-exp/hbase/stage4-runtime-verification/jingsong/results/hbase.ipc.server.max.callqueue.length-dispatch-currentQueueLimit--autonomous.md`.
- **Verdicts:** unit tier **Confirmed — caps** (B2g row 1); cluster tier **Confirmed — caps** (B3g row 1). Effect: caps.
  **Outcome class: true positive** (estimate positive; both tiers Confirmed).
- **Amendments before the freeze:** A1 (unit runbook), A2 (unit instruments: Proxy call stub, anonymous `PriorityFunction`,
  in-JVM class histogram, warm-up arm), A3 (unit bands and mapping), A4 (cluster runbook: `SimpleRpcServer`, allocator pool off,
  gate coprocessor `SlowPutGate` with bypass instead of a sleeping observer), A5 (driver `CqFlood` and instruments: histogram
  `[B` + NMT `Internal`, 1-s JMX), A6 (cluster bands and mapping, refill test instead of the 10-s drain). Sections A–C were frozen
  2026-12-08 21:28:09 EST at sha256 `8e8d4f1f354389d3c8dcb69c57031471c2bb6acee4d326763d9b7322ecb85e17`; this section D was
  appended after the verdict, so the file's hash now differs (sections A–C unchanged).
- **Readings:** unit — queue length = L exactly at L = 0 / 5 / unset (→ 10) / 50 / 100 / 200 / 300, heap 1.0001–1.0003 × the
  held payload; online 100 → 20 lowers without eviction, 400 refused (WARN, > hard 250). Cluster (10 handlers held) — plateau
  10 / 50 / 100 / 200, 380 / 340 / 290 / 190 of 400 puts refused with `CallQueueTooBigException`, ΔM 30.1 / 70.1 / 120.2 / 220.2 MiB
  (slope 1.0003 MiB per unit of L, R² = 1.0000); byte-cap control 39 calls / 59.2 MiB; 512 KiB control 0.50 × memory at the same count.
- **For the next reader of this case:**
  - The memory per queued call depends on the server implementation: with `SimpleRpcServer` (pool off) it is exactly one request
    frame; with the default `NettyRpcServer` orders 41 and 43 measured ≈ 2 × (cumulation).
  - The "L + 10" memory figure misses one value copy per running put (`ProtobufUtil.toPut`): intercept 20 MiB for 10 handlers.
  - `hbase.ipc.server.max.callqueue.size` (byte cap) binds first for large requests (49 × 1 MiB at 50 MiB) and is not reloaded online.
  - `update_config` runs on a general-queue handler, so lowering the limit online on an overloaded RegionServer needs a free slot.
  - The RegionServer status report renders running calls as `char[]`: a reading based on the histogram `Total` jumps by up to
    59 MiB; use `[B` (+ NMT `Internal`).

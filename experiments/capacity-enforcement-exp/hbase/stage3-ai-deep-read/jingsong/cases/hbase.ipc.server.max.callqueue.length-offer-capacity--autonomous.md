# hbase.ipc.server.max.callqueue.length — verification solution  <!-- file: cases/hbase.ipc.server.max.callqueue.length-offer-capacity--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | [`AdaptiveLifoCoDelCallQueue.java:188`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/AdaptiveLifoCoDelCallQueue.java#L188), `return queue.offer(callRunner);` in `offer(CallRunner)`. It has no `if` of its own. The comparison is inside the JDK backing deque, `LinkedBlockingDeque.offer` → `offerLast` → `linkLast`: `if (count >= capacity) return false;`. `capacity` is the value passed to `new LinkedBlockingDeque<>(capacity)` at `AdaptiveLifoCoDelCallQueue.java:76`. The case keeps `offer` as the function and `capacity` as the operand. The soft-limit check in the caller, [`BalancedQueueRpcExecutor.java:59`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/BalancedQueueRpcExecutor.java#L59), is the main enforcement point for the same key (see A3). |
| Pinned source | `rel/2.6.7` |
| Session / date | autonomous agent, 2026-12-07 |
| Estimate | `positive`. Calls in a CoDel call queue keep their whole request buffer (the Netty frame and the parsed request) until a handler runs them. The number of calls the queue can hold is capped: by `capacity` = max(L, 250) at line 188, and by the soft limit L at the dispatch check, where L is `hbase.ipc.server.max.callqueue.length`. So the server memory held by queued requests is at most about (queues × cap × request size) and grows with L. |
| Ground | — |

## A. Constraint trace

**A1. The constraint.**
- **Name:** `hbase.ipc.server.max.callqueue.length`. This is a configuration key, declared as `RpcScheduler.IPC_SERVER_MAX_CALLQUEUE_LENGTH` at [`RpcScheduler.java:32-33`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/RpcScheduler.java#L32-L33).
- **`hbase-default.xml` entry:** none. The key is not in `hbase-common/src/main/resources/hbase-default.xml`; the only default is the code default.
- **Unit:** number of calls, per call queue.
- **Default and how it is derived:**
  - `SimpleRpcScheduler.java:70-71` reads the key with default `RpcExecutor.UNDEFINED_MAX_CALLQUEUE_LENGTH = -1` (`RpcExecutor.java:61`).
  - If the value is -1, `RpcExecutor.java:164-167` replaces it with (handlers per queue) × `RpcServer.DEFAULT_MAX_CALLQUEUE_LENGTH_PER_HANDLER` (10, `RpcServer.java:114`).
  - The number of queues comes from `RpcExecutor.java:156` and `209-211`: `max(1, round(handlers × hbase.ipc.server.callqueue.handler.factor))`. The factor defaults to 0.1 (`hbase-default.xml`, `RpcExecutor.java:60`).
  - With the defaults (30 handlers, factor 0.1) that gives 3 queues of 10 handlers each, so L = 100 per queue.
- **Other sources the limit is built from:**
  - `RpcExecutor.java:168`: `currentQueueLimit = L`. This is the soft limit, checked at dispatch.
  - `RpcExecutor.java:169`: `queueHardLimit = Math.max(L, DEFAULT_CALL_QUEUE_SIZE_HARD_LIMIT)`. The constant `DEFAULT_CALL_QUEUE_SIZE_HARD_LIMIT` = 250 is declared at `RpcExecutor.java:59`.
  - `RpcExecutor.java:182-185`: for `hbase.ipc.server.callqueue.type=codel` (key at `RpcExecutor.java:78`, default `fifo`), `queueHardLimit` is the first constructor argument of `AdaptiveLifoCoDelCallQueue`. It becomes `capacity` there (`AdaptiveLifoCoDelCallQueue.java:73-76`). `currentQueueLimit` becomes `softLimit`, which only controls the LIFO switch (line 110).
  - Also involved: `hbase.regionserver.handler.count` (default 30) and `hbase.ipc.server.callqueue.handler.factor`. The sibling keys `hbase.ipc.server.{priority,replication,bulkload}.max.callqueue.length` (`RpcScheduler.java:34-39`) apply to FIFO executors, not to the CoDel queue.
- **Which queues are CoDel:** only the general executor follows `callQueueType`. The priority, replication, meta-transition and bulk-load executors are forced to FIFO (`SimpleRpcScheduler.java:113-134`). With `hbase.ipc.server.callqueue.read.ratio > 0`, `FastPathRWQueueRpcExecutor` also builds CoDel queues, because the type is taken from conf (`RpcExecutor.java:126-129`).
- **How it is set:** in `hbase-site.xml` on the RegionServer (and the Master, which builds its own scheduler).
  - **Hard capacity (the operand at line 188):** fixed when the queues are built (`RpcExecutor.java:240-244`), so a change needs a daemon restart.
  - **Soft limit:** can be changed online with `update_config` / `update_all_config`. The path is `RSRpcServices.onConfigurationChange` (`RSRpcServices.java:1346-1349`) → `RpcServer.onConfigurationChange` (`RpcServer.java:321-325`) → `SimpleRpcScheduler.onConfigurationChange` (`:149`) → `RpcExecutor.resizeQueues` (`RpcExecutor.java:450-471`). A new soft value above `queueHardLimit` is refused with a warning (`:461-467`). For CoDel, `updateTunables` pushes the new soft limit into `softLimit` (`RpcExecutor.java:473-491`).
- **Who reads it:** the RegionServer, and the HMaster, through `SimpleRpcScheduler`.

**A2. What it caps.**
- **Quantity compared at line 188:** the backing `LinkedBlockingDeque.count`, the number of `CallRunner`s waiting in that one call queue, against `capacity` = max(L, 250).
- **Quantity compared at the soft check (`BalancedQueueRpcExecutor.java:59`):** `queue.size()` against L.
- **Resource behind the count:** RegionServer memory held by queued requests. Each queued `CallRunner` holds its `ServerCall`, and the `ServerCall` keeps the request bytes alive until it runs:
  - Netty path (the default server; `RpcServerFactory.java:56`): the request frame is a retained slice of the inbound `ByteBuf` (`NettyRpcFrameDecoder.java:103`). Its release is deferred into the call as `reqCleanup` (`NettyServerRpcConnection.java:86`, `ServerRpcConnection.java:652-654`). It runs only from `ServerCall.cleanup()` (`ServerCall.java:174-189`), after the call has run or been dropped.
  - Where the buffer lives: Netty's pooled direct allocator by default. `hbase.netty.rpcserver.allocator` can select `unpooled` (direct), `heap` (pooled heap) or `pooled` (`NettyRpcServer.java:290-316`).
  - The request message (`param`) and the cell scanner over the cell block (`ServerRpcConnection.java:600-620`) are also held.
  - The `CallRunner` javadoc says so itself: "Presumption is that we are put on a queue while we wait on an executor to run us. During this time we occupy heap." (`CallRunner.java:58-61`).
- **Bound on memory:** for one queue, queued-request memory ≤ capacity × (size of each queued request). Each request is at most `hbase.ipc.max.request.size` (default 256 MiB, `RpcServer.java:181,196`).

**A3. Mechanism.**
1. A connection parses a request (`ServerRpcConnection.processRequest`, `:536`).
2. The byte-size check runs first: `totalRequestSize + callQueueSizeInBytes > maxQueueSizeInBytes` (`ServerRpcConnection.java:581-591`). `hbase.ipc.server.max.callqueue.size` defaults to 1 GiB (`RpcServer.java:153,285-286`).
3. The call is wrapped: `new CallRunner(...)` adds `call.getSize()` to `callQueueSizeInBytes` (`CallRunner.java:63-71`). Then `scheduler.dispatch(...)` runs (`ServerRpcConnection.java:656`).
4. `SimpleRpcScheduler.dispatch` (`:214-235`) sends normal-QoS calls to `callExecutor`. With `codel`, that is a `FastPathBalancedQueueRpcExecutor` (`SimpleRpcScheduler.java:93-98`).
5. `FastPathBalancedQueueRpcExecutor.dispatch` (`:66-74`) hands the call straight to an idle handler if one is parked on the fast-path stack. That call is not queued. Otherwise it calls `BalancedQueueRpcExecutor.dispatch` (`:55-62`).
6. The balancer picks a queue.
7. **Soft check:** [`BalancedQueueRpcExecutor.java:59`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/BalancedQueueRpcExecutor.java#L59), `if (queue.size() >= currentQueueLimit) return false;`. The read/write executor has the same check at `RWQueueRpcExecutor.java:153`.
8. **Hard check (the entry point):** [`AdaptiveLifoCoDelCallQueue.java:188`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/AdaptiveLifoCoDelCallQueue.java#L188), `return queue.offer(callRunner);`. JDK 8 `LinkedBlockingDeque.offer(e)` → `offerLast(e)` → under the deque lock `linkLast(node)`: `if (count >= capacity) return false;`, otherwise link and `++count`.
   - The soft check (step 7) reads `size()` and then calls `offer` without holding a lock across the two. Several Netty event-loop threads dispatching at once can therefore all pass it. The code comment says so: "we can overflow by at most <num reader> size" (`BalancedQueueRpcExecutor.java:58`).
   - The hard check at line 188 is the atomic backstop. The deque can never hold more than `capacity` = max(L, 250) entries.
   - When L ≥ 250, capacity = L, so line 188 turns the soft limit into an exact bound.
   - When L < 250, the soft limit can be overshot by up to (concurrent dispatchers − 1), and line 188 only stops growth at 250.
9. **Outcome when full:** dispatch returns `false`. `ServerRpcConnection.java:659-666` subtracts the call size from `callQueueSizeInBytes`, records `exceptions.callQueueTooBig`, and answers with `CallQueueTooBigException` ("Call queue is full on …, too many items queued ?"). After the response is written, `RpcResponse.done()` → `ServerCall.done()` → `cleanup()` (`ServerCall.java:161-169`) releases the request buffer. A rejected request's memory is therefore held only briefly.
10. **Outcome when accepted:** the call keeps its buffer until a handler takes it. Handlers take calls with `take()` (`RpcHandler.java:70-71`) or `poll()` (`FastPathRpcHandler.java:47-62`; CoDel `poll` at `AdaptiveLifoCoDelCallQueue.java:126-151`). Either path may instead drop it: `needToDrop` → `CallRunner.drop()` (`:203-238`), which also releases it.
11. **Paths that bypass or overshoot the count cap:**
    - (a) Fast-path hand-off (step 5): up to one in-flight call per idle handler, not counted in the queue.
    - (b) The race between the soft and hard checks (step 8).
    - (c) Calls being run by handlers are not in the queue.
    - (d) Bytes already read but not yet dispatched (Netty cumulation of partly received frames) and rejected requests before their error response is flushed. Both are outside the count cap.
    - (e) Each executor and each queue has its own cap. The total is numQueues × cap, plus the FIFO executors' own caps.
    - (f) CoDel drops (`needToDrop`, lines 158-183) only shorten the queue; they never let it grow past capacity.

**A4. Other consumers.**
- `hbase.ipc.server.max.callqueue.size`: the byte cap over queued **and** running calls (`ServerRpcConnection.java:581-591`). Whichever of the count cap and the byte cap is smaller in bytes binds first.
- `hbase.ipc.max.request.size`: the largest single request.
- Netty receive cumulation and per-connection buffers; response buffers (`ByteBuffAllocator` reservoir, `hbase.server.allocator.*`); the Netty write-buffer watermarks.
- Memstores, block cache and other heap users of the RegionServer.
- The FIFO executors (priority, replication, meta-transition, bulk-load), which have their own length keys.
- The HMaster's own RPC queues.

**A5. Evidence beyond the source.**
- HBASE-15306, "Make RPC call queue length dynamically configurable" (fix 1.3.0/2.0.0). It proposes "setting fixed hard limit on call queue size and soft limit which is dynamically-updatable", which matches `queueHardLimit` and `currentQueueLimit` / `resizeQueues`. https://issues.apache.org/jira/browse/HBASE-15306
- HBASE-15136, "Explore different queuing behaviors while busy" (fix 1.3.0/2.0.0). It introduced the CoDel scheduler (`hbase.ipc.server.callqueue.type=codel`, the `hbase.ipc.server.callqueue.codel.*` keys). https://issues.apache.org/jira/browse/HBASE-15136
- JDK 8 `LinkedBlockingDeque` source (`linkLast`: `if (count >= capacity) return false;`; `offer` → `offerLast` → `linkLast`). https://raw.githubusercontent.com/openjdk/jdk8u/master/jdk/src/share/classes/java/util/concurrent/LinkedBlockingDeque.java
- Existing tests: `TestSimpleRpcScheduler#testCoDelLifoWithRpcCalls` / `#testCoDelQueueDrainAndFifoReturn` (`hbase-server/src/test/java/org/apache/hadoop/hbase/ipc/TestSimpleRpcScheduler.java:846-960`) build a CoDel `SimpleRpcScheduler` with mock `CallRunner`s. The unit tier copies this harness. `TestServerBusyException.SleepCoprocessor` (`hbase-server/src/test/java/org/apache/hadoop/hbase/client/TestServerBusyException.java:59-92`) is the model for the cluster tier's blocking observer.

## B. Verification solution

**B1. Claim under test.**
- With `hbase.ipc.server.callqueue.type=codel`, a CoDel call queue never holds more than `capacity` = max(L, 250) calls, and with a single dispatcher never more than L, where L = `hbase.ipc.server.max.callqueue.length`.
- Because every queued call keeps its request buffer, the server memory held by queued requests at saturation is proportional to the number of accepted calls: about L × S per queue for requests of S bytes (L ≥ 250, or L < 250 with a single dispatcher).
- Further calls are rejected with `CallQueueTooBigException`, and their memory is released.
- The claim is wrong if any of these is seen:
  - more than capacity calls in a queue;
  - queued-request memory that does not scale with L (for example the same at L = 300 and L = 600 while the byte cap is not binding);
  - memory that keeps growing past L × S while rejections are being issued.

### B2. Unit tier

**B2a. Environment and build.**
- Linux, JDK 8 (`JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64`), Maven ≥ 3.5.
- Copy the tree to local disk first, never into the shared copy: `RUN=/mydata/hbase-cq` (any local disk with ≥ 20 GB free; check with `df -h /mydata`), then `rsync -a ~/hbase-2.6.7/ $RUN/src/`.
- Build: `cd $RUN/src && mvn -pl hbase-server -am install -DskipTests -Dhadoop.profile=3.0`.
- Test source: new file `$RUN/src/hbase-server/src/test/java/org/apache/hadoop/hbase/ipc/TestCallQueueLengthCap.java`. It is in the same package, so the package-private `RpcExecutor` / `CallRunner` members are visible. The tree's tests use JUnit 5, with `@Tag(RPCTests.TAG) @Tag(MediumTests.TAG)` like `TestSimpleRpcScheduler`.
- Run with `-Dsurefire.Xmx=3g` (the pom's default is 2200m, `pom.xml:728`). The heap-delta readings assume no other test in that fork; run one method per invocation.

> **Amendment A1 (stage 4, 2026-12-08, before the freeze) — B2a unit runbook.** Use the per-case copy made by
> `copy-source.sh pc75:/mydata/jingsong-s4-hbase/hbase.ipc.server.max.callqueue.length-offer-capacity-run1/src` (not `rsync` to
> `/mydata/hbase-cq`), and **no `mvn install`**: the filed `mvn -pl hbase-server -am install` would overwrite the shared
> `~/.m2` 2.6.7 artifacts. The node's `~/.m2` already holds the 2.6.7 build. Run online Maven from the copy:
> `mvn -B -pl hbase-server test -Dtest=TestCallQueueLengthCap -Dhadoop.profile=3.0 -Dsurefire.Xmx=3g -DfailIfNoTests=false`
> (surefire `argLine` = `hbase-surefire.argLine`: `-Xmx3g -Xms1000m`, no GC flag → Parallel GC on JDK 8), then upstream
> `TestSimpleRpcScheduler` the same way as a regression check. Read surefire's Tests run / Failures / Errors, not Maven's
> exit code. All arms run in **one** surefire fork as one ordered `@Test` (A2 replaces the `getUsed()` heap reading that made
> "one method per invocation" necessary). Script: `harness/unit-run.sh` (precheck = copy the class + test-compile; run).

**B2b. Knobs.**
- **Direct-queue test:** `capacity` C ∈ {250, 300, 600}, passed straight to the `AdaptiveLifoCoDelCallQueue` constructor. These values isolate line 188 from the dispatch check.
- **Scheduler test:** `hbase.ipc.server.max.callqueue.length` L ∈ {50, 250, 300, 600}, set on the `Configuration` before `new SimpleRpcScheduler(...)`.
  - 50 is below the 250 floor, so the soft and hard limits differ (soft 50, capacity 250).
  - 250 is the boundary.
  - 300 and 600 have capacity = L and form a ×2 pair for proportionality.
- **Fixed for all runs:**
  - `hbase.ipc.server.callqueue.type=codel`;
  - `hbase.ipc.server.callqueue.codel.target.delay=3600000`, so `needToDrop` never reports overload and no call is dropped during the test;
  - `hbase.regionserver.handler.count=1`, so 1 handler gives 1 queue (`round(1 × 0.1)` → max 1);
  - payload S = 1 MiB per call.

**B2c. Workload.**
- K = 800 mock calls, each holding a `byte[1 MiB]` payload through a Mockito answer it captures.
- In the scheduler test the first call goes to the single handler, which blocks on a latch. The next K − 1 = 799 are dispatched while the handler is blocked.
- 799 > 600 ≥ every L, so every L is reached and exceeded.
- Expected retained payload at saturation: C × 1 MiB in the direct test, L × 1 MiB in the scheduler test (50 / 250 / 300 / 600 MiB). That fits in a 3 GiB heap.
- **Race variant (scheduler test only):** T = 8 dispatcher threads released together by a `CyclicBarrier`, each dispatching 100 calls. 20 trials per L.

**B2d. Observables and instruments.**
- **The check's operand side:** `q.size()` (direct test) and `scheduler.getGeneralQueueLength()` (scheduler test; it sums `queue.size()` over queues, `RpcExecutor.java:422-428`).
- **Outcome counts:** the number of `offer` / `dispatch` calls that returned true and false.
- **Memory:** heap used from `ManagementFactory.getMemoryMXBean().getHeapMemoryUsage().getUsed()` after three `System.gc()` calls. Take it before the workload (baseline, with handler and scheduler started) and at saturation.
- **Race variant:** the maximum `getGeneralQueueLength()` over trials.
- **Not observable here:** the Netty request buffers (mocks carry a plain `byte[]` instead). The cluster tier covers the real buffers.

**B2e. Procedure.**
1. Write the test (sketch; mock helper as in `TestSimpleRpcScheduler.createMockTask`):
   ```java
   @Tag(RPCTests.TAG) @Tag(MediumTests.TAG)
   public class TestCallQueueLengthCap {
     static final int S = 1 << 20, K = 800;
     static long heapAfterGc() { for (int i = 0; i < 3; i++) System.gc();
       return ManagementFactory.getMemoryMXBean().getHeapMemoryUsage().getUsed(); }
     static CallRunner task(CountDownLatch release) {
       byte[] payload = new byte[S];
       ServerCall call = mock(ServerCall.class); CallRunner t = mock(CallRunner.class);
       when(t.getRpcCall()).thenReturn(call);
       when(call.getHeader()).thenReturn(RequestHeader.newBuilder().setPriority(HConstants.NORMAL_QOS).build());
       when(call.getReceiveTime()).thenReturn(EnvironmentEdgeManager.currentTime());
       when(call.getSize()).thenAnswer(inv -> (long) payload.length);   // keeps payload reachable from t
       try { doAnswer(inv -> { release.await(); return null; }).when(t).run(); } catch (Exception e) { throw new RuntimeException(e); }
       return t;
     }
     @ParameterizedTest @ValueSource(ints = {250, 300, 600})
     void directQueue(int c) {
       AdaptiveLifoCoDelCallQueue q = new AdaptiveLifoCoDelCallQueue(c, 3_600_000, 100, 0.8,
         new LongAdder(), new LongAdder(), c);
       long h0 = heapAfterGc(); int ok = 0, no = 0; CountDownLatch never = new CountDownLatch(1);
       for (int i = 0; i < K; i++) { if (q.offer(task(never))) ok++; else no++; }
       long h1 = heapAfterGc();
       LOG.info("C={} accepted={} rejected={} size={} heapDeltaMiB={}", c, ok, no, q.size(), (h1 - h0) >> 20);
     }
     @ParameterizedTest @ValueSource(ints = {50, 250, 300, 600})
     void scheduler(int l) throws Exception {
       Configuration conf = HBaseConfiguration.create();
       conf.set(RpcExecutor.CALL_QUEUE_TYPE_CONF_KEY, RpcExecutor.CALL_QUEUE_TYPE_CODEL_CONF_VALUE);
       conf.setInt(RpcExecutor.CALL_QUEUE_CODEL_TARGET_DELAY, 3_600_000);
       conf.setInt(RpcScheduler.IPC_SERVER_MAX_CALLQUEUE_LENGTH, l);
       conf.setInt(HConstants.REGION_SERVER_HANDLER_COUNT, 1);
       PriorityFunction p = mock(PriorityFunction.class);
       when(p.getPriority(any(), any(), any())).thenReturn(HConstants.NORMAL_QOS);
       SimpleRpcScheduler s = new SimpleRpcScheduler(conf, 1, 0, 0, p, HConstants.QOS_THRESHOLD);
       s.init(() -> InetSocketAddress.createUnresolved("127.0.0.1", 1000)); s.start();
       CountDownLatch release = new CountDownLatch(1);
       try {
         long h0 = heapAfterGc();
         s.dispatch(task(release));
         await().atMost(10, TimeUnit.SECONDS).until(() -> s.getActiveRpcHandlerCount() == 1);
         int ok = 0, no = 0;
         for (int i = 1; i < K; i++) { if (s.dispatch(task(release))) ok++; else no++; }
         long h1 = heapAfterGc();
         LOG.info("L={} accepted={} rejected={} queueLen={} heapDeltaMiB={}", l, ok, no,
           s.getGeneralQueueLength(), (h1 - h0) >> 20);
       } finally { release.countDown(); s.stop(); }
     }
     // scheduler race variant: same set-up; after the handler is busy, 8 threads await a CyclicBarrier,
     // then each dispatches 100 tasks; record getGeneralQueueLength(); release, stop; repeat 20 trials per L.
   }
   ```
   Add the needed imports (`ManagementFactory`, `LongAdder`, `CountDownLatch`, `org.junit.jupiter.params.*`). If `junit-jupiter-params` is not on the module's test classpath, replace `@ParameterizedTest` with one `@Test` per value.
2. Run each method separately and capture the `LOG.info` lines from `hbase-server/target/surefire-reports/*-output.txt`:
   - `cd $RUN/src && mvn -pl hbase-server test -Dtest=TestCallQueueLengthCap#directQueue -Dhadoop.profile=3.0 -Dsurefire.Xmx=3g`
   - the same with `#scheduler`
   - the same with `#schedulerRace`
3. Repeat `scheduler` with `hbase.ipc.server.callqueue.type=fifo` as a control (same caps, `LinkedBlockingQueue` backing).

> **Amendment A2 (stage 4, 2026-12-08, before the freeze) — B2c–B2e unit instruments.** Not a change of claim, knob values or
> workload; it fixes instruments that cannot give the filed readings.
> - **No Mockito for the calls.** Each call is a `ProbeCall extends CallRunner` (`super(null, stub)`: `rpcServer` null, so no
>   `addCallSize`) whose `RpcCall` is a `java.lang.reflect.Proxy` stub holding the `byte[1048576]` payload, as a `ServerCall`
>   holds its frame (`getSize` = payload length, `getHeader` = a NORMAL_QOS header, `getRequestUser` = empty). Mockito mocks
>   record every invocation and keep its arguments reachable (orders 2, 7), which would add retained objects per call.
> - **`PriorityFunction`** is an anonymous class returning NORMAL_QOS (not a Mockito mock). The first call's entry into the
>   handler is confirmed with a latch (`started.await(10 s)`), not Awaitility.
> - **Heap reading:** `jcmd <own pid> GC.class_histogram` `Total` (live objects, after a full GC), taken after
>   `System.runFinalization()` + `System.gc()` twice, replaces `MemoryMXBean.getHeapMemoryUsage().getUsed()` (TLAB-granular
>   and includes the reading thread's fresh TLAB: orders 16, 26). Taken before the workload (direct: after the queue is
>   built; scheduler: after `start()`, before the first dispatch) and at saturation.
> - **Warm-up:** a discarded arm W (the scheduler arm at L = 50) runs first; every baseline is taken after it (order 7).
> - **Arms, in one fixed order:** W; D (direct queue, C = 250, 300, 600; constructor as in the sketch:
>   `(C, 3600000, 100, 0.8, ., ., C)`; K = 800 offers; also records the index of the first refused offer and any accept after a
>   refusal); S (scheduler, codel, L = 50, 250, 300, 600; `SimpleRpcScheduler(conf, 1, 0, 0, prio, QOS_THRESHOLD)`; first call held,
>   then 799 dispatches); SF (the B2e step 3 fifo control, same L); R (race: same set-up as S, then 8 threads released by a
>   `CyclicBarrier` each dispatch 100 calls; after each accepted dispatch the thread records `getGeneralQueueLength()` into a
>   running maximum; final length after all threads join; 20 trials per L, L = 50, 300, 600). The executor's queue class,
>   queue count, `currentQueueLimit`, `queueHardLimit` (via reflection on `SimpleRpcScheduler.callExecutor`) and
>   `getNumGeneralCallsDropped()` are printed with every S/SF/R line.
> - Every reading is one `O42-<arm> key=value …` line in the surefire output; `harness/analyze.py unit` applies the A3 bands.

**B2f. Predictions.**

| Test | Knob | accepted | rejected | size / queueLen | heap delta (MiB) |
|---|---|---|---|---|---|
| direct | C = 250 | 250 | 550 | 250 | ≈ 250 (± 10 %) |
| direct | C = 300 | 300 | 500 | 300 | ≈ 300 |
| direct | C = 600 | 600 | 200 | 600 | ≈ 600 |
| scheduler | L = 50 (capacity 250) | 50 | 749 | 50 | ≈ 51 (50 queued + 1 in handler) |
| scheduler | L = 250 | 250 | 549 | 250 | ≈ 251 |
| scheduler | L = 300 | 300 | 499 | 300 | ≈ 301 |
| scheduler | L = 600 | 600 | 199 | 600 | ≈ 601 |
| race, 8 threads | L = 50 | — | — | max over trials ∈ [50, 57] | — |
| race, 8 threads | L = 300 / 600 | — | — | max over trials exactly 300 / 600, never more | — |

- Heap delta ratio L = 600 / L = 300 ≈ 2.0 (± 0.2).
- The fifo control gives the same counts and deltas.

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| accepted = size = C (direct) and = L (scheduler); heap delta ≈ accepted × 1 MiB; 600/300 ratio ≈ 2 | Claim supported: the count cap holds and queued memory follows it |
| direct: size > C, or accepted > C | Claim wrong: line 188 does not cap the queue |
| race, L ≥ 250: max queueLen > L | Claim wrong: the hard capacity is not L, or `offer` does not enforce it |
| race, L = 50: max queueLen ∈ (50, 57] | Expected: soft-limit overshoot, still below capacity 250 |
| heap delta stays well below accepted × S (e.g. < 50 %) | Payload not retained by the mock (harness error); re-check the helper before concluding anything |
| heap delta grows with K (800) instead of with C / L | Claim wrong: rejected calls are retained, or the test keeps references |
| fifo control differs from codel in counts | The CoDel queue behaves differently from the shared executor logic; investigate before generalising |

> **Amendment A3 (stage 4, 2026-12-08, before the freeze) — B2f/B2g unit bands and verdict mapping.** The filed numbers are
> kept; tolerances that were missing are set from a source count of retained copies, and a verdict mapping is added.
> - **Retained copies per accepted call (counted from the probe and the source):** one `byte[1048576]` = 1,048,592 B in a
>   histogram (16-B array header), held by the proxy stub of the `ProbeCall` in the deque (`LinkedBlockingDeque.Node`,
>   `AdaptiveLifoCoDelCallQueue.java:76`) or `LinkedBlockingQueue.Node` (fifo), plus ≈ 150–250 B of `ProbeCall`, proxy,
>   handler and node objects. The scheduler arms also hold the call in the handler (L + 1 calls). Rejected calls are dropped
>   by the test at once, so they are garbage at the reading. No other copy exists on this path.
> - **Instrument allowance:** heap bands are the filed ± 10 % of n × 1,048,592 B, widened to at least ± 4 MiB (class metadata
>   loaded by the arm, JIT and logging objects; histogram resolution is exact for live objects).
> - **Bands.** D: accepted = C, rejected = 800 − C, first refusal at offer C + 1, no accept after a refusal, `size()` = C
>   (exact); heap Δ ∈ C × 1,048,592 × [0.9, 1.1] (≥ ± 4 MiB). S: of the 799, accepted = L, rejected = 799 − L, `queueLen` = L
>   (exact, also after the histogram); heap Δ ∈ (L + 1) × 1,048,592 × [0.9, 1.1] (≥ ± 4 MiB); heap Δ(600) / heap Δ(300) ∈
>   [1.8, 2.2]. SF: the same counts and heap band (control). R: L = 50: every trial's final length ∈ [50, 57] and running
>   maximum ≤ 57; L = 300 / 600: every trial final = L and running maximum ≤ L; accepted + rejected = 800 every trial.
> - **Validity:** first dispatch accepted and the handler entered; queue class `AdaptiveLifoCoDelCallQueue` (S, R) or
>   `LinkedBlockingQueue` (SF), one queue, `currentQueueLimit` = L, `queueHardLimit` = max(L, 250); no CoDel drop and nothing
>   ran or was dropped while held; a heap Δ below 50 % of accepted × S (B2g row "payload not retained": harness error).
> - **Verdict mapping (B2g).** A validity failure → **Not confirmed** (invalid run). A count above the cap (D accepted or
>   `size()` > C, or an accept after a refusal; S `queueLen` or accepted > L; R final or running maximum > L for L ≥ 250, or
>   > 250 for L = 50) → **Refuted** (B2g rows 2–3, "claim wrong"). A heap Δ above its upper band → **Refuted for memory**
>   (B2g row "heap grows with K"). Any other miss (a count below the band, a heap band, the ratio, R at L = 50 in (57, 250],
>   an SF control) → **Partial** (does not settle). All bands met → **Confirmed — caps** (B2g row 1).

**B2h. Controls.**
- A baseline heap reading after scheduler start and before dispatch.
- The 600/300 ratio factors out per-mock overhead.
- The target delay of 3 600 000 ms rules out CoDel drops shrinking the queue (verify `scheduler.getNumGeneralCallsDropped() == 0`).
- The fifo run separates the CoDel class from executor behaviour.
- A single dispatcher thread rules out the soft-check race in the main table. The race variant tests it on purpose.

### B3. Cluster tier

**B3a. Environment and build.**
- **Host:** one Linux host (pseudo-distributed): HBase-managed ZooKeeper, one HMaster, one HRegionServer, on the local filesystem.
  - Run directory `RUN=/mydata/hbase-cq` on local disk (≥ 20 GB free).
  - No HDFS, no shared storage.
  - The host needs about 6 GB of free RAM: RS 2 GB heap + 2 GB direct, Master 1 GB, client 1 GB.
- **Build** (in the local copy from B2a):
  ```
  cd $RUN/src
  mvn clean install -DskipTests -Dhadoop.profile=3.0
  mvn package assembly:single -DskipTests -Dhadoop.profile=3.0
  tar xzf hbase-assembly/target/hbase-2.6.7-bin.tar.gz -C $RUN
  export HBASE_HOME=$RUN/hbase-2.6.7
  ```
- **`$HBASE_HOME/conf/hbase-env.sh`** (append):
  ```
  export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
  export HBASE_HEAPSIZE=2G
  export HBASE_OFFHEAPSIZE=2G
  export HBASE_LOG_DIR=/mydata/hbase-cq/logs
  export HBASE_PID_DIR=/mydata/hbase-cq/pids
  export HBASE_MANAGES_ZK=true
  export HBASE_REGIONSERVER_OPTS="$HBASE_REGIONSERVER_OPTS -XX:NativeMemoryTracking=summary -Dcq.hold.file=/mydata/hbase-cq/hold"
  export HBASE_MASTER_OPTS="$HBASE_MASTER_OPTS -Xmx1g"
  ```
- **`$HBASE_HOME/conf/hbase-site.xml`** (properties):
  - `hbase.cluster.distributed=true`
  - `hbase.rootdir=file:///mydata/hbase-cq/root`
  - `hbase.wal.dir=file:///mydata/hbase-cq/wal`
  - `hbase.tmp.dir=/mydata/hbase-cq/tmp`
  - `hbase.zookeeper.property.dataDir=/mydata/hbase-cq/zk`
  - `hbase.unsafe.stream.capability.enforce=false` (local filesystem WAL)
  - `hbase.ipc.server.callqueue.type=codel`
  - `hbase.ipc.server.callqueue.codel.target.delay=3600000` (no CoDel drops)
  - `hbase.regionserver.handler.count=1` (1 general handler gives 1 general queue)
  - `hbase.master.handler.count=30` (keeps the Master normal)
  - `hbase.ipc.server.max.callqueue.size=4294967296` (4 GiB; the byte cap stays out of the way)
  - `hbase.netty.rpcserver.allocator=unpooled`. Released request buffers are freed rather than kept in a Netty pool, so direct-memory deltas reflect held buffers.
  - `hbase.ipc.server.max.callqueue.length=L` (knob, B3b)
- **Blocking observer** (holds the single handler while a file exists, so arrivals queue up):
  ```java
  // $RUN/cp/cq/HoldObserver.java
  package cq;
  import java.io.IOException; import java.io.InterruptedIOException;
  import java.nio.file.*; import java.util.Optional;
  import org.apache.hadoop.hbase.client.Durability; import org.apache.hadoop.hbase.client.Put;
  import org.apache.hadoop.hbase.coprocessor.*; import org.apache.hadoop.hbase.wal.WALEdit;
  public class HoldObserver implements RegionCoprocessor, RegionObserver {
    private static final Path HOLD = Paths.get(System.getProperty("cq.hold.file", "/mydata/hbase-cq/hold"));
    @Override public Optional<RegionObserver> getRegionObserver() { return Optional.of(this); }
    @Override public void prePut(ObserverContext<RegionCoprocessorEnvironment> c, Put p, WALEdit e,
        Durability d) throws IOException {
      while (Files.exists(HOLD)) {
        try { Thread.sleep(50); } catch (InterruptedException ie) { Thread.currentThread().interrupt(); throw new InterruptedIOException(); }
      }
    }
  }
  ```
  Build it: `cd $RUN/cp && javac -cp "$($HBASE_HOME/bin/hbase classpath)" cq/HoldObserver.java && jar cf $RUN/cq-hold.jar cq/*.class`.
- **Client** (`$RUN/cl/QueueFill.java`). It sends N concurrent single-row `Put`s of S bytes through one `AsyncConnection`, with no retries. Each `AsyncTable.put` is its own Mutate RPC.
  ```java
  import java.util.*; import java.util.concurrent.*;
  import org.apache.hadoop.conf.Configuration; import org.apache.hadoop.hbase.*;
  import org.apache.hadoop.hbase.client.*; import org.apache.hadoop.hbase.util.Bytes;
  public class QueueFill {
    public static void main(String[] a) throws Exception {
      int n = Integer.parseInt(a[0]), size = Integer.parseInt(a[1]); String tag = a.length > 2 ? a[2] : "c";
      Configuration conf = HBaseConfiguration.create();
      conf.setInt("hbase.client.retries.number", 0);
      conf.setInt("hbase.rpc.timeout", 3_600_000); conf.setInt("hbase.client.operation.timeout", 3_600_000);
      try (AsyncConnection c = ConnectionFactory.createAsyncConnection(conf).get()) {
        AsyncTable<?> t = c.getTable(TableName.valueOf("cq"));
        byte[] v = new byte[size]; new Random(1).nextBytes(v);
        List<CompletableFuture<Void>> fs = new ArrayList<>();
        for (int i = 0; i < n; i++)
          fs.add(t.put(new Put(Bytes.toBytes(String.format("%s-%06d", tag, i))).addColumn(Bytes.toBytes("f"), Bytes.toBytes("q"), v)));
        System.out.println("SUBMITTED " + n);
        int ok = 0, tooBig = 0, other = 0;
        for (CompletableFuture<Void> f : fs) {
          try { f.get(); ok++; } catch (ExecutionException e) {
            String s = ""; for (Throwable x = e; x != null; x = x.getCause()) s += x + "|";
            if (s.contains("CallQueueTooBig")) tooBig++; else { other++; System.err.println(s); } }
        }
        System.out.println("DONE ok=" + ok + " callQueueTooBig=" + tooBig + " other=" + other);
      }
    }
  }
  ```
  Build it: `cd $RUN/cl && javac -cp "$($HBASE_HOME/bin/hbase classpath)" QueueFill.java`.
  Run it: `java -Xmx1g -cp "$RUN/cl:$($HBASE_HOME/bin/hbase classpath)" QueueFill <N> <S> <tag>`. `hbase classpath` includes `$HBASE_HOME/conf`, so the client finds ZooKeeper on localhost.

> **Amendment A4 (stage 4, 2026-12-08, before the freeze) — B3a cluster runbook.** Same claim, knobs and workload; set-up
> steps that cannot run as written on these nodes are replaced. Script: `harness/cluster-run.sh`.
> - **No build:** the filed `mvn clean install` + `assembly:single` would overwrite the shared `~/.m2`; the node already has the
>   rel/2.6.7 (Hadoop-3 profile) build. Copy `/mydata/jingsong-s4-hbase/hbase-2.6.7` to `$R/cluster/hbase`
>   (`$R` = `/mydata/jingsong-s4-hbase/hbase.ipc.server.max.callqueue.length-offer-capacity-run1`); data, logs and pids under
>   `$R/cluster/` (not `/mydata/hbase-cq`).
> - **Daemons:** `start-hbase.sh` needs ssh to localhost, which fails on these nodes: start ZooKeeper, the master and the
>   RegionServer with `hbase-daemon.sh --config <dir> start …`; stop with `hbase master stop --shutDownCluster`, wait for each
>   JVM pid, then stop ZooKeeper. Two conf dirs: `conf-master` (ZooKeeper + HMaster: `HBASE_HEAPSIZE=1g`,
>   `hbase.master.handler.count=30`) and `conf-rs` (the RegionServer: every filed RS property, `HBASE_HEAPSIZE=2G`,
>   `HBASE_OFFHEAPSIZE=2G`, `HBASE_REGIONSERVER_OPTS=-Xms2g -XX:NativeMemoryTracking=summary` + GC log). `HBASE_OPTS` stays unset
>   (CMS, the shipped JDK 8 default). `hbase.ipc.server.callqueue.handler.factor` is not set (0.1 → one queue for one handler);
>   `hbase.netty.worker.count` is not set (default, so the race variant's connections land on different event loops).
> - **Blocking observer:** `qtest.GatePutObserver` (same `prePut` 50-ms wait loop as the filed `HoldObserver`, using the
>   3-argument `prePut`; gate path from the RS conf key `test.gate.file` = `$R/cluster/hold`), compiled against
>   `hbase --internal-classpath classpath` (the default `hbase classpath` is the shaded client classpath and cannot compile a
>   coprocessor) and put in `lib/`. Table `cq`, family `f`, created once with `DisabledRegionSplitPolicy` (one region for all
>   arms: each arm writes ≈ 0.6 GiB after the hold, and the default policy splits at 256 MiB) and the gate attached.
> - **Client:** `qtest.QFill` (the filed `QueueFill` plus counters): one `AsyncConnection`, retries 0, RPC and operation
>   timeouts 900 s, the region location fetched before the burst, N `AsyncTable.put`s of rows `<prefix>%05d` with one shared
>   random value of S bytes, issued without waiting; every 5 s during the hold it prints
>   `QFILL HOLD … done_ok rejected_tooBig dropped other pending`, then waits for all futures and prints `QFILL FINAL`. It
>   classifies a failure as tooBig if its cause chain holds `CallQueueTooBigException` or "Call queue is full"
>   (`QFill --selftest` known-answer). JVM `-Xmx4g -XX:MaxDirectMemorySize=4g` (800 × 1 MiB requests are serialized into
>   direct buffers at once; the filed 1 GiB could fail in the client); race clients `-Xmx1g`.
> - **Each arm is a full restart** (ZooKeeper, master, RS) on the same data dir (the filed RS-only restart would also work; a
>   full restart gives every arm the same fresh state).

**B3b. Knobs.**
- `hbase.ipc.server.max.callqueue.length` L ∈ {unset (default → 1 handler × 10 = 10, capacity 250), 50, 300, 600}.
  - L ≥ 250 makes line 188's `capacity` equal to L.
  - 300 and 600 form the ×2 pair for proportionality.
  - 50 and unset sit under the 250 floor.
- Each value is set in `hbase-site.xml` and needs an **RS restart** (`hbase-daemon.sh restart regionserver`), because capacity is fixed when the queues are built.
- **Online part (soft limit only):**
  - Start at L = 600. Set the value to 300 in `hbase-site.xml` and run `echo "update_config '<rs servername>'" | hbase shell -n`. The soft limit becomes 300 while capacity stays 600.
  - Then set 900 and run `update_config` again. The RS log should show "Requested soft limit 900 exceeds queue hard limit/capacity 600 …" and the limit stays 300.
- Request size S = 1 048 576 bytes, fixed.

**B3c. Workload.**
- One table `cq`, one family `f`, one region, with the observer attached.
- With the hold file present, the first Put occupies the single general handler (fast path) and blocks in `prePut`. Each later Put is either queued (up to the cap) or rejected right away.
- N = 800 > 1 + 600, so every L is exceeded.
- Expected held request memory per L: about (min(L, N − 1) + 1) × ~1 MiB, i.e. 11 / 51 / 301 / 601 MiB for unset / 50 / 300 / 600 (Netty cumulation can add up to about ×2, see B3f). The 4 GiB byte cap and the 2 GiB direct limit are not reached.
- Duration per point: about 1 min to fill and sample, then release.
- **Race variant (line 188 specifically):** 8 `QueueFill` processes started together (`N = 100` each, tags `p1..p8`). Each process opens its own connection, so dispatches arrive on several Netty event-loop threads. The default is 2 × cores threads, set by `hbase.netty.worker.count` = 0.

**B3d. Observables and instruments.**
- **RS JMX** (`curl -s 'http://localhost:16030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=IPC'`), sampled every 1 s during fill and hold. The attributes come from `MetricsHBaseServerSource.java:43-101` and `ExceptionTrackingSource.java:42`:
  - `numCallsInGeneralQueue` (the operand side: sum of `queue.size()`);
  - `queueSize` (`callQueueSizeInBytes`: queued + running call bytes);
  - `numActiveGeneralHandler`;
  - `exceptions.callQueueTooBig`;
  - `numGeneralCallsDropped`;
  - `numLifoModeSwitches`.
- **Actual direct memory (primary resource reading):** `jcmd $RSPID VM.native_memory baseline` before each fill, then `jcmd $RSPID VM.native_memory summary.diff` at saturation. Read the committed delta of the **Internal** category (JDK 8, where `Unsafe.allocateMemory` and `ByteBuffer.allocateDirect` are counted). On JDK 11 the category is **Other**. Get `RSPID` from `jps | awk '/HRegionServer/{print $1}'`.
- **Secondary:** `VmRSS` from `/proc/$RSPID/status`, sampled at baseline and saturation.
- **Heap:** `jstat -gc $RSPID 1000`. Old-gen should not grow by L × S, which shows the bytes are off-heap with the `unpooled` allocator.
- **Client output:** `DONE ok=… callQueueTooBig=…`.
- **Not directly observable:** the per-call buffer sizes inside Netty. Only the aggregate direct-memory delta can be read.

**B3e. Procedure.**
1. Set up and start the cluster:
   ```
   mkdir -p $RUN/{logs,pids,root,wal,tmp,zk}
   rm -f $RUN/hold
   $HBASE_HOME/bin/start-hbase.sh
   jps      # expect HQuorumPeer, HMaster, HRegionServer
   ```
2. Create the table and attach the observer:
   ```
   echo "create 'cq', 'f'
   alter 'cq', METHOD => 'table_att', 'coprocessor' => 'file:///mydata/hbase-cq/cq-hold.jar|cq.HoldObserver|1001|'
   put 'cq', 'warm', 'f:q', 'x'" | $HBASE_HOME/bin/hbase shell -n
   ```
   The `put` runs with no hold file, so it warms the region location cache and the JIT.
3. For each L (edit `hbase-site.xml`, then `hbase-daemon.sh restart regionserver`, wait until the region `cq` is online again):
   1. Get `RSPID`, then run `jcmd $RSPID GC.run` and `jcmd $RSPID VM.native_memory baseline`. Record `VmRSS` and the JMX snapshot.
   2. `touch $RUN/hold`.
   3. Start the sampler: `while true; do date +%s; curl -s '…sub=IPC' | grep -E '"(numCallsInGeneralQueue|queueSize|numActiveGeneralHandler|exceptions.callQueueTooBig|numGeneralCallsDropped)"'; sleep 1; done > $RUN/jmx-L$L.log &`
   4. `java … QueueFill 800 1048576 L$L > $RUN/client-L$L.log 2>&1 &`
   5. Wait until `numCallsInGeneralQueue` has been stable for 10 s. Record `jcmd $RSPID VM.native_memory summary.diff > $RUN/nmt-L$L.txt` and `VmRSS`.
   6. `rm $RUN/hold`. Wait for the client to print `DONE`, then stop the sampler.
4. **Race variant** (at L = 300, then L = 50): repeat step 3 with eight concurrent `QueueFill 100 1048576 p$i` processes instead of one. Record the stable `numCallsInGeneralQueue`. Do 5 trials per L.
5. **Online soft-limit check** (B3b), at RS start value L = 600: `update_config` to 300, repeat 3.1–3.6, and expect 300 queued. Then `update_config` to 900, grep the RS log for "exceeds queue hard limit", and expect 300 queued again.
6. **Positive control (byte cap binds):** restart with L = 600 and `hbase.ipc.server.max.callqueue.size=209715200` (200 MiB). Repeat 3.1–3.6.
7. **Negative control:** at L = 600, run `QueueFill 800 1048576` **without** the hold file.
8. **fifo control:** at L = 300, set `hbase.ipc.server.callqueue.type=fifo`, restart, repeat 3.1–3.6.
9. Clean up (B4).

> **Amendment A5 (stage 4, 2026-12-08, before the freeze) — B3c–B3e observables and timeline.**
> - **Warm-up per arm** (gate absent, sequential): `QFill 20 1024` then `QFill 2 1048576`; all must succeed. It replaces the
>   shell `put`, which does not warm the client path used by QFill (order 1).
> - **Memory reading ΔM** = Δ(`jcmd GC.class_histogram` `Total`, live, after two `jcmd GC.run`) + Δ(NMT `Internal` committed,
>   `jcmd VM.native_memory summary`) of the RS, between B0 and a later point. With `allocator=unpooled` the frames are Netty
>   unpooled **direct** buffers (`Unsafe.allocateMemory` → NMT Internal on JDK 8); the heap part is added so that any heap copy
>   is not missed. It replaces the NMT `baseline`/`summary.diff` pair (same quantity) and `jstat`. VmRSS, NMT total and the
>   `[B` line are recorded only.
> - **Timeline of a held arm** (L10 = key unset, L50, L300, L600, PC, FIFO): 1-s JMX sampler of `sub=IPC` and `sub=Server`
>   (JMX caches 10 s: orders 10–12); B0; gate on; `QFill 800 1048576` at t0; P at t0 + 60; **second burst** at t0 + 70:
>   `QFill 200 1048576` on a new connection (all must be refused; this makes "no growth while rejections continue", B3f/B3g,
>   testable, since the single burst of 800 ends within seconds); P2 at t0 + 100; gate off at t0 + 120; wait for both clients;
>   DRAIN 15 s later. Count and size windows: W1 = [t0 + 30, t0 + 65), W2 = [t0 + 80, gate off − 1).
> - **Race** (R300, R50): one boot per L, 5 trials: gate on, 8 `QFill 100 1048576` started together (`-Xmx1g`, 40-s hold),
>   window [t0 + 25, gate off), gate off at t0 + 42, wait for the 8 clients, 10 s pause.
> - **Online** (B3e step 5): boot at L = 600; with the gate **off** (the `update_config` RPC is NORMAL priority and would wait
>   behind, or be refused by, a held handler and full queue: o41 runbook defect D1) set 300 and `update_config`, 15 s, fill A
>   (`QFill 800`, P at t0 + 45, gate off at t0 + 60), drain; set 900 and `update_config`, 15 s, fill B the same way.
> - **NH** (B3e step 7, no hold): boot at L = 600, B0, `QFill 800 1048576` without the gate, DRAIN 15 s after it exits.
> - **PC** (B3e step 6): L = 600 with `max.callqueue.size=209715200`, held-arm timeline. **FIFO** (B3e step 8): L = 300 with
>   `callqueue.type=fifo`, held-arm timeline.
> - **Recorded only (no band):** client `done_ok` / `dropped` after the gate opens (the filed "ok" numbers), NH client counts,
>   `numLifoModeSwitches`, VmRSS, NMT total, heap old-gen, ΔM at DRAIN of held arms, the fitted slope of ΔM against L + 1.

**B3f. Predictions.**

| Run | stable `numCallsInGeneralQueue` | client `ok` / `callQueueTooBig` | `exceptions.callQueueTooBig` delta | `queueSize` (bytes) | NMT Internal committed delta |
|---|---|---|---|---|---|
| L unset (10, cap 250) | 10 | 11 / 789 | 789 | ≈ 11 × 1.0 MiB | ≈ 11–25 MiB |
| L = 50 (cap 250) | 50 | 51 / 749 | 749 | ≈ 51 MiB | ≈ 51–110 MiB |
| L = 300 | 300 | 301 / 499 | 499 | ≈ 301 MiB | ≈ 300–650 MiB |
| L = 600 | 600 | 601 / 199 | 199 | ≈ 601 MiB | ≈ 600–1300 MiB |
| race, L = 300 (8 × 100) | exactly 300 every trial | 301 ok in total | 499 | ≈ 301 MiB | — |
| race, L = 50 | 50 to 57 | 51–58 ok in total | rest | — | — |
| online 600 → 300 | 300 | 301 / 499 | 499 | ≈ 301 MiB | ≈ 300–650 MiB |
| online → 900 (refused) | 300 | 301 / 499 | 499 | — | — |
| positive control, byte cap 200 MiB, L = 600 | ≈ 199 (byte cap binds first) | ≈ 200 / ≈ 600, with "is hbase.ipc.server.max.callqueue.size too small?" errors | ≈ 600 | ≤ 200 MiB | ≈ 200–430 MiB |
| no hold | ~0 | 800 / 0 | 0 | ~0 at rest | returns to baseline after drain |
| fifo, L = 300 | 300 | same as L = 300 | same | same | same |

- The "ok" counts are reported only after release; queued Puts succeed then.
- The NMT range is wide because a queued frame pins the whole Netty cumulation buffer it was sliced from. Its capacity is between the frame size and about twice it.
- **Main relation:**
  - NMT delta(L = 600) / NMT delta(L = 300) = 2.0 ± 0.3;
  - `queueSize` / `numCallsInGeneralQueue` ≈ S;
  - no growth of NMT or `VmRSS` after `numCallsInGeneralQueue` stops rising, even though rejections continue.
- **Heap old-gen:** no growth proportional to L.

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| `numCallsInGeneralQueue` = L at saturation, rejections = N − 1 − L, NMT and `queueSize` ∝ L (600/300 ≈ 2) | Claim supported: the queue length cap bounds queued-request memory |
| `numCallsInGeneralQueue` > L for L ≥ 250 in any run (including race) | Claim wrong: line 188 does not enforce capacity = L |
| race at L = 50 gives 51–57 | Expected soft overshoot; capacity 250 not reached |
| NMT/RSS keeps rising while queue length is flat and rejections continue | Claim wrong for memory: rejected requests are held (or something else holds bytes); the count cap does not bound memory |
| NMT delta the same at L = 300 and L = 600 while `queueSize` differs | Memory not in the measured category (allocator or JDK category wrong); re-check with `hbase.netty.rpcserver.allocator=heap` and old-gen after GC before concluding |
| `queueSize` ≈ count × S but NMT flat | Buffers held elsewhere (heap); check `jstat` |
| positive control: queue stops at ≈ 199, memory ≈ 200 MiB | Instruments detect a binding cap; the byte cap overrides the count cap when smaller |
| positive control: queue still reaches 600 | Byte check not applied; does not refute this claim but invalidates the control |
| `numGeneralCallsDropped` > 0 | CoDel drops interfered; increase target delay and repeat |
| `numActiveGeneralHandler` ≠ 1 during hold, or queue empty | Observer not attached / hold file path wrong; fix set-up, no conclusion |

> **Amendment A6 (stage 4, 2026-12-08, before the freeze) — B3f/B3g cluster bands and verdict mapping.**
> - **Retained copies per queued call (source count):** the frame is `readRetainedSlice` of the `ByteToMessageDecoder`
>   cumulation (`NettyRpcFrameDecoder.java:103`); the cumulation grows by powers of two and is replaced, not reused, while a
>   slice holds it, so a 1 MiB + ε frame pins one ≈ 2 MiB direct buffer (ratio r ≈ 2, never below 1; o41 measured 2.0 with the
>   heap allocator). The parsed `param` aliases the frame (`ServerRpcConnection.createCis` `enableAliasing(true)`; the shaded
>   protobuf `ByteInputDecoder.readBytes` wraps instead of copying), so no second copy of the value. Fixed extras: the
>   `ByteBuffAllocator` reservoir (≤ 64 × 65 KiB ≈ 4 MiB direct for one handler). **Allowance:** −16 MiB / +32 MiB on every
>   ΔM band (reservoir, NMT Internal bookkeeping, metrics/JMX objects in the live histogram). The filed NMT ranges
>   (11–25, 51–110, 300–650, 600–1300 MiB) are these bands without the allowance.
> - **Held arm, L_eff = L (10 when unset), a = L_eff + 1 admitted:** C1 `numCallsInGeneralQueue` = L_eff in every W1 sample and
>   ≤ L_eff over the whole hold; C2 server Δ`exceptions.callQueueTooBig` (from B0) = 799 − L_eff in W1, and every client line
>   in W1 has `rejected_tooBig` = 799 − L_eff, `pending` = a, `done_ok` = 0, `other` = 0; C3 `queueSize` ∈ [a × 1,048,576,
>   a × 1,049,600] B in W1; C4 ΔM(B0→P) ∈ [a × 1.0 MiB − 16 MiB, a × 2.2 MiB + 32 MiB]; C5 ΔM(L600) / ΔM(L300) ∈ [1.7, 2.3]
>   (filed 2.0 ± 0.3); C6 after the second burst: count = L_eff in W2, server Δ = 999 − L_eff in W2, the burst client's FINAL
>   `rejected_tooBig` = 200 and `other` = 0, and ΔM(P2) − ΔM(P) ∈ [−16, +16] MiB; C7 `memStoreSize` flat in the window
>   (control). Validity: RS log `Instantiated default.FPBQ.Codel with queueClass=class …AdaptiveLifoCoDelCallQueue;
>   numCallQueues=1, maxQueueLength=L_eff, handlerCount=1`, `Using …UnpooledByteBufAllocator`, RS command line `-Xmx2G
>   -Xms2g … NativeMemoryTracking=summary`, warm-up all ok, `numActiveGeneralHandler` = 1 in every window sample,
>   `numGeneralCallsDropped` = 0.
> - **Race:** R300 every trial: count = 300 in every window sample and ≤ 300 over the trial; server Δ for the trial = 499; the 8
>   clients' last in-window lines sum to `pending` 301, `rejected_tooBig` 499, `other` 0. R50 every trial: count stable at
>   q ∈ [50, 57], ≤ 57 over the trial; server Δ = 799 − q; clients sum to `pending` q + 1, `rejected_tooBig` 799 − q.
> - **Online:** fills A and B: count = 300 (≤ 300 over the fill), server cumulative Δ 499 / 998, client `rejected_tooBig` 499
>   and `pending` 301 with `done_ok` 0, ΔM ∈ band for the observed count + 1; exactly two "Reloading the configuration from
>   disk." lines (validity: both updates were applied); exactly one WARN `Requested soft limit 900 exceeds queue hard limit/capacity 600` and no other.
> - **PC:** count stable at q ∈ [195, 200] (the byte cap binds first: ⌊200 MiB / (1 MiB + header)⌋ = 199 admitted → q = 198),
>   server Δ = 799 − q, clients `pending` q + 1, RS log has "is hbase.ipc.server.max.callqueue.size too small?", ΔM ∈ band for
>   q + 1 and below ½ ΔM(L600). **NH:** at DRAIN `numCallsInGeneralQueue` = 0 and `queueSize` = 0, and NMT Internal(DRAIN) −
>   Internal(B0) ≤ 64 MiB (≪ the ≥ 585 MiB lower bound of L600; the heap part is excluded because the puts now fill the
>   memstore). **FIFO:** the L300 bands with `default.FPBQ.Fifo` / `LinkedBlockingQueue`.
> - **Verdict mapping (B3g).** A validity failure → **Not confirmed** (invalid run; B3g rows "observer not attached",
>   "numGeneralCallsDropped > 0"). A count above the cap in a codel arm (C1 or C6 > L_eff; R300 > 300; R50 > 250; an online
>   count > 600) or fewer server rejections than 799 − L_eff → **Refuted** (B3g row 2). ΔM above its upper band, or ΔM rising by
>   more than 16 MiB after the second burst → **Refuted for memory** (B3g row 4). Any other miss (C2 client, C3, C4 low, C5,
>   R50 in (57, 250], online counts/WARN, a PC / NH / FIFO / C7 control) → **Partial** (does not settle). All met →
>   **Confirmed — caps** (B3g row 1).

**B3h. Controls.**
- The NMT baseline is taken right before each fill.
- No-hold run: the same traffic without queuing gives no lasting retention.
- Positive control: the byte cap binds and memory follows it.
- fifo run: the effect is the shared executor limit, not CoDel itself.
- `codel.target.delay` = 1 h: no drops; `numGeneralCallsDropped` stays 0.
- One region and a single client connection: no balancer or race effects in the main series. The race variant tests races on purpose.
- The `unpooled` allocator avoids Netty pool retention that would hide release.
- Puts are held in `prePut`, before the memstore write, so memstore growth does not contaminate the readings. Check that `memStoreSize` in the RS `sub=Server` bean stays flat during the hold.

**B4. Risks and cleanup.**
- **Disk:** everything is under `/mydata/hbase-cq` (local). The WAL plus root grows by about 600 MiB per drained run; delete the table between runs if space is short (`disable 'cq'; drop 'cq'`).
- **Ports:** 2181, 16000, 16010, 16020, 16030. Check first that they are free (`ss -ltnp | grep -E ':(2181|160[0-3]0)'`), and use different ports in `hbase-site.xml` if another user holds them.
- **Memory:** RS 2 GB heap + 2 GB direct, Master 1 GB, client 1 GB per process. The race variant runs 8 clients at 1 GB max each, but each uses about 100 MiB.
- **Stuck handler:** always `rm $RUN/hold` before stopping, or the RS will wait on the held handler.
- **Cleanup:**
  ```
  rm -f $RUN/hold
  $HBASE_HOME/bin/stop-hbase.sh
  # then, if anything is left: hbase-daemon.sh stop regionserver / master / zookeeper
  jps
  ```
  `jps` must show no `HMaster`, `HRegionServer`, `HQuorumPeer` or `QueueFill`; `kill` any leftover, then check again. Remove `$RUN` when done.
- **Unit tier:** a surefire fork that is left running: `jps | grep surefire`, then kill it.
- Nothing is written to the shared source tree.

## C. Sources read

- `hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/AdaptiveLifoCoDelCallQueue.java`
- `hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/RpcExecutor.java`
- `hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/RpcScheduler.java`
- `hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/SimpleRpcScheduler.java`
- `hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/BalancedQueueRpcExecutor.java`
- `hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/FastPathBalancedQueueRpcExecutor.java`
- `hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/RWQueueRpcExecutor.java`
- `hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/FastPathRWQueueRpcExecutor.java`
- `hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/MetaRWQueueRpcExecutor.java`
- `hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/FastPathRpcHandler.java`
- `hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/RpcHandler.java` (grep)
- `hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/RpcServer.java`
- `hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/ServerRpcConnection.java`
- `hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/ServerCall.java`
- `hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/CallRunner.java`
- `hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/NettyServerRpcConnection.java`
- `hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/NettyRpcFrameDecoder.java`
- `hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/NettyRpcServer.java`
- `hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/HeapByteBufAllocator.java`
- `hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/RpcServerFactory.java` (grep)
- `hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/MetricsHBaseServerWrapperImpl.java` (grep)
- `hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RSRpcServices.java` (onConfigurationChange)
- `hbase-server/src/main/java/org/apache/hadoop/hbase/coprocessor/RegionObserver.java` (prePut signatures)
- `hbase-common/src/main/java/org/apache/hadoop/hbase/io/ByteBuffAllocator.java`
- `hbase-common/src/main/java/org/apache/hadoop/hbase/HConstants.java` (grep)
- `hbase-common/src/main/resources/hbase-default.xml` (grep)
- `hbase-hadoop-compat/src/main/java/org/apache/hadoop/hbase/ipc/MetricsHBaseServerSource.java` (grep)
- `hbase-hadoop-compat/src/main/java/org/apache/hadoop/hbase/metrics/ExceptionTrackingSource.java` (grep)
- `hbase-server/src/test/java/org/apache/hadoop/hbase/ipc/TestSimpleRpcScheduler.java`
- `hbase-server/src/test/java/org/apache/hadoop/hbase/client/TestServerBusyException.java`
- `conf/hbase-env.sh`, `bin/hbase` (grep), `pom.xml` (grep)
- https://issues.apache.org/jira/browse/HBASE-15306
- https://issues.apache.org/jira/browse/HBASE-15136
- https://raw.githubusercontent.com/openjdk/jdk8u/master/jdk/src/share/classes/java/util/concurrent/LinkedBlockingDeque.java

## D. Stage-4 feedback

**2026-12-08 (stage 4, node `pc75`; results:
`experiments/capacity-enforcement-exp/hbase/stage4-runtime-verification/jingsong/results/hbase.ipc.server.max.callqueue.length-offer-capacity--autonomous.md`).**
Audited and frozen with amendments A1–A6 (sha256 `fc82b369410e2300c18853e53f4a05dc74c443dfe3abd716c542d310f073c98b`).
**Unit: Confirmed — caps** (B2g row 1: direct queue accepted exactly C = 250 / 300 / 600; scheduler queue exactly L = 50 / 250 /
300 / 600; heap 1.0001 MiB per held 1 MiB call; race never above L for L ≥ 250, 51 once at L = 50). **Cluster: Partial — caps
(does not settle)** under the frozen script: every claim band met (count = L at 10 / 50 / 300 / 600, 799 − L refused, ΔM 2.0 MiB
per admitted request, 600/300 = 1.994, flat while 200 more were refused, races exact, online 600 → 300 applied and 900 refused);
only control PC2 missed because A6 looked for the byte-cap message in the RS log, where the server never writes it (it is in the
client's `CallQueueTooBigException`; B3f's wording "errors" was right). A corrected script beside the frozen one gives Confirmed —
caps. **Outcome class: weak true positive** (true positive if the owner accepts the corrected check). For stage 3: (1) B2a/B3a's
`mvn install` and `start-hbase.sh` steps need the A1/A4 replacements; (2) a queued 1 MiB request pins ≈ 2 MiB of direct memory
(Netty cumulation buffer), so B3f's NMT ranges should use ≈ 2 × L × request size; (3) name where each expected message appears
(client exception vs. server log); (4) B3f's no-hold "800 / 0" depends on handler throughput (recorded only).

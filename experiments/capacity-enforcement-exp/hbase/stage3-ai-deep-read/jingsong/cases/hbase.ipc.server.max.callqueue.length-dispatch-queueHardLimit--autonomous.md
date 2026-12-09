# hbase.ipc.server.max.callqueue.length — verification solution  <!-- file: cases/hbase.ipc.server.max.callqueue.length-dispatch-queueHardLimit--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | [`BalancedQueueRpcExecutor.java:62`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/BalancedQueueRpcExecutor.java#L62) — `return queue.offer(callTask);` in `dispatch`. The line has no `if`; the check is inside `offer()` of the bounded queue (capacity `queueHardLimit`). The soft-limit `if` right before it, [`BalancedQueueRpcExecutor.java:59`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/BalancedQueueRpcExecutor.java#L59) (`queue.size() >= currentQueueLimit`), is the companion check and is covered as well. Enclosing method: `dispatch`. Limit-side operand: `queueHardLimit` (the capacity each queue was built with; line 62 does not name it). |
| Pinned source | `rel/2.6.7` |
| Session / date | autonomous agent, 2026-12-07; stage-4 audit amendments A1-A7, 2026-12-08 |
| Estimate | `positive`. Each queued call keeps its whole request frame and parsed request alive until it runs. So the number of calls a queue can hold (soft limit `currentQueueLimit`, hard capacity `queueHardLimit = max(hbase.ipc.server.max.callqueue.length, 250)`) bounds the RegionServer memory held by waiting requests at about (queue length × request size) per queue. For a fixed request size, that memory follows the key. |
| Ground | — |

> **Link rule.** Followed: A1 links the declaration; the Entry pointer and A3 link the checks.

## A. Constraint trace

**A1. The constraint.**
- **Name:** `hbase.ipc.server.max.callqueue.length` (exact key).
- **Kind:** configuration key.
- **Declared at:** [`RpcScheduler.java:32-33`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/RpcScheduler.java#L32-L33) as `IPC_SERVER_MAX_CALLQUEUE_LENGTH`. It has **no `hbase-default.xml` entry** (`grep -c max.callqueue hbase-common/src/main/resources/hbase-default.xml` = 0), so the Java default is the only default.
- **Unit:** number of calls (`CallRunner`s) per call queue.
- **Default, and how it is derived:**
  - `SimpleRpcScheduler.java:70-71` reads the key with default `UNDEFINED_MAX_CALLQUEUE_LENGTH = -1` (`RpcExecutor.java:61`).
  - In `RpcExecutor.java:164-167`, -1 is replaced by `(handlerCount / numCallQueues) × DEFAULT_MAX_CALLQUEUE_LENGTH_PER_HANDLER`, where the per-handler factor is 10 (`RpcServer.java:114`).
  - The other inputs are `numCallQueues = max(1, round(handlerCount × hbase.ipc.server.callqueue.handler.factor))` (`RpcExecutor.java:156, 209-210`; factor default 0.1, `hbase-default.xml` and `RpcExecutor.java:60`) and `hbase.regionserver.handler.count` (default 30, `HConstants.java:1153-1154`).
  - With the defaults: 3 queues, 10 handlers per queue, `maxQueueLength` = 100 per queue.
- **Derived values:**
  - **Soft limit:** `currentQueueLimit = maxQueueLength` (`RpcExecutor.java:168`).
  - **Hard limit:** `queueHardLimit = max(maxQueueLength, DEFAULT_CALL_QUEUE_SIZE_HARD_LIMIT)` (`RpcExecutor.java:169`). The constant `DEFAULT_CALL_QUEUE_SIZE_HARD_LIMIT = 250` (`RpcExecutor.java:59`) is the second source. The hard limit is the capacity passed to the queue constructor: `LinkedBlockingQueue` for fifo (`RpcExecutor.java:199-200`), `BoundedPriorityBlockingQueue` for deadline (`:173-175`), the `LinkedBlockingDeque` inside `AdaptiveLifoCoDelCallQueue` for codel (`:183-185`, `AdaptiveLifoCoDelCallQueue.java:76`), and a pluggable queue (`:194`).
  - With the defaults the hard limit is 250 per queue.
- **Sibling keys** for the other executors, using the same mechanism: `hbase.ipc.server.priority.max.callqueue.length`, `hbase.ipc.server.replication.max.callqueue.length` and `hbase.ipc.server.bulkload.max.callqueue.length` (`RpcScheduler.java:34-39`).
- **How it is set:** `hbase-site.xml` on the RegionServer (and the HMaster, which uses the same scheduler class for its RPC server).
  - **Online change** through `update_config '<server>'` / `update_all_config`: `HRegionServer.java:2464` registers RSRpcServices, which calls `RpcServer.onConfigurationChange`, which calls `SimpleRpcScheduler.onConfigurationChange` (`SimpleRpcScheduler.java:149-162`), which calls `RpcExecutor.resizeQueues` (`RpcExecutor.java:450-471`).
  - **What the online change can do:** it only moves the **soft** limit, and only up to `queueHardLimit`. A larger value logs a WARN ("A region server restart is required to grow the underlying queue") and keeps the old soft limit (`:463-469`).
  - **Restart needed:** the hard limit (queue capacity) changes only on restart.
- **Read by:** `SimpleRpcScheduler` in every RegionServer and HMaster. The scheduler factory is `SimpleRpcSchedulerFactory` (`RSRpcServices.java:1342`).

**A2. What it caps.**
- **Quantity compared:** `queue.size()`, the number of `CallRunner`s waiting in one call queue of an executor.
- **Memory meaning of a waiting call:**
  - The parsed request `param` and the cell-block `CellScanner`, which reuses the request frame (`ServerRpcConnection.java:595-620`).
  - The Netty request frame: a retained slice from `NettyRpcFrameDecoder.java:111`, released only by `callCleanup` when the call is done (`NettyServerRpcConnection.java:86`, `ServerCall.java:161-188`).
  - So a queued call holds about `totalRequestSize` bytes. The frame is on the Java heap if `hbase.netty.rpcserver.allocator=heap`; it is direct memory with the default pooled allocator (`NettyRpcServer.java:84-97, 290-319`).
  - `CallRunner`'s own Javadoc says waiting calls "occupy heap" (`CallRunner.java:57-60`).
- **Resource capped:** RegionServer heap (or Netty direct memory) held by RPC requests waiting in the call queue. The cap is ≈ `numCallQueues × limit × request size` per executor.

**A3. Mechanism.**
1. A connection reads a frame and parses the header (`ServerRpcConnection.java:545-548`).
2. **Byte check:** the request is rejected if `totalRequestSize + callQueueSizeInBytes > hbase.ipc.server.max.callqueue.size` (default 1 GiB, `RpcServer.java:153, 285-286`; check at `ServerRpcConnection.java:581-590`).
3. The param is parsed. `new CallRunner` adds `call.getSize()` to `callQueueSizeInBytes` (`CallRunner.java:63-70`). Then `scheduler.dispatch(...)` is called (`ServerRpcConnection.java:656`).
4. `SimpleRpcScheduler.dispatch` routes by QoS. User data calls (NORMAL_QOS) go to `callExecutor` (`SimpleRpcScheduler.java:215-235`). With the default `fifo` type and `read.ratio=0`, that is `FastPathBalancedQueueRpcExecutor` (`SimpleRpcScheduler.java:94-99`). The plain `BalancedQueueRpcExecutor` is used for `deadline` and for pluggable queues without fast path (`:100-101`).
5. `FastPathBalancedQueueRpcExecutor.dispatch`: it returns false if `currentQueueLimit == 0`. Otherwise it hands the call straight to an idle handler if one is parked. Only when none is parked does it call `super.dispatch`, which is the target method (`FastPathBalancedQueueRpcExecutor.java:65-74`).
6. In `BalancedQueueRpcExecutor.dispatch`, the balancer picks a queue (`:56-57`). Then:
   - **Soft check** [`BalancedQueueRpcExecutor.java:59`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/BalancedQueueRpcExecutor.java#L59): `if (queue.size() >= currentQueueLimit) return false;`
   - **Hard check (target)** [`BalancedQueueRpcExecutor.java:62`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/BalancedQueueRpcExecutor.java#L62): `return queue.offer(callTask);`. `offer` returns false when the queue holds `queueHardLimit` elements: JDK `LinkedBlockingQueue.offer` / `LinkedBlockingDeque.offer`, and `BoundedPriorityBlockingQueue.java:148-162` (`remainingCapacity() > 0`).
7. **On false** (`ServerRpcConnection.java:659-667`): the call's bytes are subtracted from `callQueueSizeInBytes`, the `exceptions.callQueueTooBig` metric is incremented, and the client gets `CallQueueTooBigException` ("Call queue is full …, too many items queued ?"). Sending the response releases the request buffer. The client retries after a pause.
8. **On true:** the call stays queued, with its buffer, until a handler runs it.

Why both checks matter, and where each can be bypassed or overshot:
- **Soft check overshoot.** The soft check is not atomic with `offer`. Several Netty event-loop threads (`hbase.netty.worker.count`, default 2 × cores) can pass line 59 at once. The comment at line 58 says the queue "can overflow by at most <num reader> size".
- **Hard check bounds it.** Line 62 stops this exactly at `queueHardLimit`, because the queue's capacity is atomic.
- **When line 62 is the only bound:** when `maxQueueLength ≥ 250`, soft = hard. Line 62 is then the only thing that keeps the overshoot at zero.
- **Line 59 never exceeds the hard limit:** `currentQueueLimit ≤ queueHardLimit` always holds, because `resizeQueues` refuses larger values.
- **Bypass 1, fast path:** a call handed to a parked handler never enters a queue (`FastPathBalancedQueueRpcExecutor.java:72`). It occupies a handler, not a queue slot, so in-flight calls can reach queue capacity + handler count.
- **Bypass 2, other executors:** priority, replication, meta-transition and bulk-load calls go to separate executors (`SimpleRpcScheduler.java:225-233`). Each has its own key or the default limit.
- **Limit is per queue:** with N queues the total is N × limit.
- **No byte bound:** the length limit says nothing about bytes. A single request can be up to `hbase.ipc.max.request.size` (256 MiB, `RpcServer.java:196`). Only the separate byte check in step 2 bounds the bytes of queued plus running calls.

**A4. Other consumers.**
- **Queued and running calls together:** bounded in bytes by `hbase.ipc.server.max.callqueue.size` (`ServerRpcConnection.java:581-583`), independently of the length limit.
- **Calls running in handlers:** not counted in queue length.
- **Fast-path handoffs:** not queued.
- **Other executors:** priority, replication and so on (A3).
- **Responses waiting to be written:** Netty outbound buffers, with writability backpressure in `NettyRpcServer`.
- **Data structures:** memstores, block cache and scanner state.
- **Netty buffer pinning:** a retained frame slice pins its whole cumulation buffer. Heap per queued call can therefore exceed its own frame size when several frames shared one read buffer.

**A5. Evidence beyond the source.**
- [HBASE-15306](https://issues.apache.org/jira/browse/HBASE-15306): introduced the fixed hard limit plus a dynamically updatable soft limit (fixed in 1.2.0, per the search result).
- [HBASE-29781](https://mail-archive.com/dev@hbase.apache.org/msg75225.html) (dev-list notice): raising the key online has no effect beyond the queue capacity. In the pinned tree, `resizeQueues` keeps the old soft limit and WARNs when asked to exceed `queueHardLimit` (`RpcExecutor.java:463-469`), and the hard limit has a floor of 250 (`:169`). The issue's resolution status was not checked; the source is what this file relies on.
- Existing test: `TestSimpleRpcScheduler#testSoftAndHardQueueLimits` (`hbase-server/src/test/java/org/apache/hadoop/hbase/ipc/TestSimpleRpcScheduler.java:547-582`). It changes only the soft limit and never fills a queue to capacity.

## B. Verification solution

**B1. Claim under test.**
- Each call queue of the general executor never holds more than `queueHardLimit = max(L, 250)` calls, where L is the effective `hbase.ipc.server.max.callqueue.length`. With a single dispatching thread it never holds more than the soft limit L. Calls beyond the limit are rejected with `CallQueueTooBigException`.
- The memory held by waiting requests is therefore ≈ (number of queued calls) × (request size). It rises with L up to the hard limit and stays flat beyond it.
- **What would refute the claim:**
  - a queue holding more than `queueHardLimit` calls;
  - queued-request memory not following L at fixed request size;
  - rejections absent while the queue is at its limit.

### B2. Unit tier

**B2a. Environment and build.**
- **Build:**
  - Copy the tree to local disk: `rsync -a ~/hbase-2.6.7/ /mydata/cq-unit/hbase-2.6.7/`. Work only in the copy.
  - JDK 8, Maven ≥ 3.5.
  - `cd /mydata/cq-unit/hbase-2.6.7 && mvn -pl hbase-server -am install -DskipTests -Dhadoop.profile=3.0`
- **Test location:** `hbase-server/src/test/java/org/apache/hadoop/hbase/ipc/TestCallQueueHardLimit.java`. It is in package `org.apache.hadoop.hbase.ipc` so it can use the package-private and protected members. Use the same JUnit 5 style as `TestSimpleRpcScheduler` (`@Tag(RPCTests.TAG) @Tag(MediumTests.TAG)`, `org.junit.jupiter.api.Test`).
- **JVM options:** Surefire `argLine` as in the module, plus `-Xmx2g` for the memory test: `-DargLine="-Xmx2g"` appended on the command line, or set in the test's fork config.

> **Stage-4 amendment A1 (2026-12-08, runbook; B2a).** Build and run as follows instead of the lines above. The source is
> the per-case copy made by `copy-source.sh pc99:/mydata/jingsong-s4-hbase/hbase.ipc.server.max.callqueue.length-dispatch-queueHardLimit-run1/src` (never the shared tree). There is **no** `mvn install` (it
> would overwrite the node's shared `~/.m2` 2.6.7 artifacts, which already hold its full build). The test file is
> copied into that copy and run online with
> `mvn -B -pl hbase-server test -Dtest=TestCallQueueHardLimit -Dhadoop.profile=3.0 -DfailIfNoTests=false -Dsurefire.failIfNoSpecifiedTests=false`
> (harness `unit-run.sh`), then upstream `TestSimpleRpcScheduler` the same way (B2h reference test). **No `-DargLine`**:
> the module sets `<argLine>${hbase-surefire.argLine} …</argLine>` (`pom.xml:785`), so `-DargLine="-Xmx2g"` would replace
> the whole HBase argLine; the default `-Xmx${surefire.Xmx}` = `-Xmx2200m -Xms1000m` (`pom.xml:728-743`) already gives the
> ≥ 2 GiB the memory arms need (largest hold 400 × 1 MiB). No GC flag: Parallel GC on JDK 8. The outcome is read from the
> surefire counts (Tests run / Failures / Errors) and the printed `O43-` lines, not from Maven's exit code.

**B2b. Knobs.**
- **`maxQueueLength` L**, passed straight to the executor constructor (this is what `SimpleRpcScheduler` passes from the key). Values:
  - 10: soft 10, hard 250.
  - 100: the default-like case; soft 100, hard 250.
  - 250: boundary; soft = hard = 250.
  - 400: soft = hard = 400.
- **Soft check on or off:**
  - **Normal:** both checks active.
  - **Hard-only:** a test subclass sets `currentQueueLimit = Integer.MAX_VALUE` after `super(...)`. The field is `protected volatile`, `RpcExecutor.java:111`. This disables line 59 so line 62 is isolated.
- **Dispatching threads T:** 1 or 16, to exercise the line-59 race that line 62 bounds.
- **Queue type:** `fifo` (`LinkedBlockingQueue`) as primary. Optionally `deadline` (`BoundedPriorityBlockingQueue`; needs a mocked `PriorityFunction` with `getDeadline` returning 0).
- **Configuration:** a `Configuration conf = HBaseConfiguration.create()` with `conf.setFloat("hbase.ipc.server.callqueue.handler.factor", 0f)`. This gives exactly one queue: `numCallQueues = max(1, round(0)) = 1`, `handlerCount = 1`.

**B2c. Workload.**
- **Executor:** construct `new BalancedQueueRpcExecutor("default.BQ", 1, "fifo", L, null, conf, null)`. Do **not** call `start()`, so no handler drains the queue. The executor is `@LimitedPrivate` and its constructor is public.
- **Calls:** dispatch D = L_hard + 150 mock calls (e.g. 400 for L ≤ 250, 550 for L = 400). Each call is `CallRunner cr = mock(CallRunner.class)` with `RpcCall rc = mock(RpcCall.class)`, `when(cr.getRpcCall()).thenReturn(rc)`.
- **Memory variant:** each `rc` holds a payload so it is memory-significant: `byte[] p = new byte[S]; when(rc.getSize()).thenAnswer(i -> (long) p.length);`. The lambda captures `p`, so the payload is reachable exactly while the call is held. Use S = 1 MiB. Keep **no** reference to rejected calls in the test.
- **Arithmetic:** D exceeds every limit by ≥ 150, so both outcomes of the check occur.
- **Race variant (T = 16):** a `CyclicBarrier(16)` releases 16 threads that each dispatch D/16 calls as fast as possible.

**B2d. Observables and instruments.**
- `accepted` = count of `dispatch` returning true; `rejected` = count returning false.
- `executor.getQueueLength()` (`RpcExecutor.java:422-428`) after dispatching. Since nothing drains, this equals `accepted`.
- `executor.getCallQueueSizeSummary()` (`RpcExecutor.java:229-233`): the sum of `getSize()` of queued calls, in bytes.
- Heap: `ManagementFactory.getMemoryMXBean().getHeapMemoryUsage().getUsed()`, after `System.gc()` three times with 200 ms sleeps. Take it before dispatching (baseline) and after.
- **Not directly observable:** which of line 59 and line 62 rejected a given call. It is inferred from the hard-only variant (only line 62 active) and from accepted counts above L in the race variant.

**B2e. Procedure.**
1. Write the test class with these methods, each repeated over L ∈ {10, 100, 250, 400}:
   - `normalSingleThread(L)`
   - `hardOnlySingleThread(L)`
   - `normalRace16(L)`
   - `memory(L, S=1 MiB)` (normal, single thread)
2. In each, assert nothing; log `L, variant, T, accepted, rejected, getQueueLength, summaryBytes, heapDelta` as one line with a fixed prefix `CQ-RESULT`.
3. Run: `mvn -pl hbase-server test -Dtest=TestCallQueueHardLimit -Dhadoop.profile=3.0 -DargLine="-Xmx2g"`
4. Collect: `grep CQ-RESULT hbase-server/target/surefire-reports/*TestCallQueueHardLimit*-output.txt`
5. Repeat `normalRace16` 20 times (a loop inside the test) and record the max and min of `accepted`.

> **Stage-4 amendment A2 (2026-12-08, instruments; B2b-B2e).** The test is one ordered JUnit 5 `@Test` (JUnit 5 does not
> fix method order), harness `TestCallQueueHardLimit.java`, with these changes:
> - **Calls.** Each call is a `CallRunner` subclass (`ProbeCall`, same package, `rpcServer = null`, so the constructor adds
>   no call size) whose `RpcCall` is a `java.lang.reflect.Proxy` stub that **holds the payload** `byte[S]` and returns its
>   length from `getSize()`. No Mockito mock: Mockito records every invocation and keeps it reachable (lesson of order 2).
>   Count arms (N, H, R) use S = 0. The test keeps no reference to accepted calls (only the queue does) and drops
>   rejected calls at once.
> - **Executor:** `new BalancedQueueRpcExecutor("default.BQ", 1, "fifo", L, null, conf, null)`, factor 0, not started (as
>   filed). Hard-only: subclass `HardOnlyExecutor` sets `currentQueueLimit = Integer.MAX_VALUE` after `super(...)`. Every
>   arm prints the executor's name, queue count, `currentQueueLimit`, `queueHardLimit`, queue class and capacity
>   (`size() + remainingCapacity()`).
> - **D:** 400 for L ≤ 250, 550 for L = 400 (as filed). Race at L = 400: 16 × 35 = **560** (550 is not divisible by 16);
>   L ≤ 250: 16 × 25 = 400. Each of the 20 race repeats uses a fresh executor.
> - **Heap reading:** `System.runFinalization()` + `System.gc()` twice, then this JVM's `jcmd GC.class_histogram` (JDK 8
>   `jcmd`; live objects after a full GC), `Total` bytes. This replaces `MemoryMXBean…getUsed()` (TLAB- and
>   eden-granular, orders 16/26). H0 is taken after the executor is built and before the first dispatch; H1 after the last.
>   Resolution: exact bytes of live objects.
> - **Discarded warm-up arm W** (the memory arm at L = 10) runs first; every baseline is taken after it. After each memory
>   arm the queue is cleared so the next baseline is clean.
> - **Added arm MH** (memory, hard-only, L = 10): line 62 alone holds the payloads, so the memory capped by the target line
>   itself is measured (filed design measured memory only with both checks on).
> - **Controls are arms of the same test:** payload control P0 = memory arm at L = 400 with S = 0; drain control DR =
>   executor `start(0)` (one consuming handler), L = 10, 400 calls **paced** (each dispatch waits ≤ 1 s until the previous
>   call ran), so the queue never fills; DRU = the same unpaced (recorded only: whether a fast dispatcher can outrun one
>   no-op handler is timing, not the claim).
> - **Readings are printed** as `O43-<arm> key=value …` lines; the frozen bands (A3) are applied by `analyze.py`, not by
>   assertions (an assertion would stop the method at the first miss and lose the later arms).

**B2f. Predictions.**

| L | variant | T | accepted (= queue length) | rejected (of D) |
|---|---|---|---|---|
| 10 | normal | 1 | 10 | 390 |
| 100 | normal | 1 | 100 | 300 |
| 250 | normal | 1 | 250 | 150 |
| 400 | normal | 1 | 400 | 150 (D = 550) |
| 10 | hard-only | 1 | **250** | 150 |
| 100 | hard-only | 1 | **250** | 150 |
| 250 | hard-only | 1 | 250 | 150 |
| 400 | hard-only | 1 | 400 | 150 |
| 10 | normal | 16 | between 10 and 25 (≤ L + T − 1), never > 250 | rest |
| 100 | normal | 16 | between 100 and 115, never > 250 | rest |
| 250 | normal | 16 | **exactly 250** in all 20 repeats | 150 |
| 400 | normal | 16 | **exactly 400** in all 20 repeats | 150 |

- **Memory, normal T = 1:** `summaryBytes` = accepted × 1 MiB, i.e. 10, 100, 250 and 400 MiB. `heapDelta` ≈ the same ± 10 % (Mockito overhead per mock is a few KB).

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| Accepted counts match B2f; hard-only stops at max(L, 250) | Claim supported: line 62 caps the queue at `queueHardLimit`, line 59 at L |
| Hard-only accepts more than max(L, 250) | Claim wrong: the offer capacity is not the hard limit (e.g. the queue built unbounded) |
| Race with L = 250 or 400 accepts > L | Claim wrong: line 62 does not bound the line-59 overshoot |
| Race with L = 10 or 100 accepts > 250 | Claim wrong |
| `heapDelta` ≈ accepted × S and grows with L up to the hard limit | Memory follows the constraint (claim supported) |
| `heapDelta` flat (≈ 0) while accepted grows | Payload not retained by queued calls in this harness; check the harness (payload capture) before concluding |
| Race never shows accepted > L for L < 250 | Not a contradiction (the race is timing-dependent); the line-62 bound is then shown by the hard-only variant only |

**B2h. Controls.**
- **Drain control:** the same run with `executor.start(0)` and handlers that consume. Mocks' `run()` does nothing, so the queue empties. This shows the rejections come from the full queue, not from the mock setup.
- **Payload control:** S = 0 (`getSize` returns 0, no array). `heapDelta` stays ≈ flat, which shows the memory comes from the payload the queue retains.
- **Baseline:** heap is measured before the first dispatch, after GC.
- **Reference test:** the existing `TestSimpleRpcScheduler#testSoftAndHardQueueLimits` is run once as a sanity check that the build is as expected.

> **Stage-4 amendment A3 (2026-12-08, prediction and readings; B2f, B2g, B2h). Frozen unit bands** (cap = max(L, 250);
> one `byte[1048576]` is 1,048,592 B in a histogram):
> - **Setup (validity):** every arm's executor is `default.BQ.Fifo`, 1 queue, `LinkedBlockingQueue` of capacity = cap,
>   `queueHardLimit` = cap, `currentQueueLimit` = L (normal) or 2147483647 (hard-only); surefire: the probe 1 test and
>   `TestSimpleRpcScheduler` ≥ 1 test, 0 failures, 0 errors; the probe prints `O43-END`.
> - **N** (normal, T = 1): accepted = queue length = L, rejected = D − L, first refused dispatch = L + 1, no acceptance
>   after a refusal, `summaryBytes` = 0. **H** (hard-only, T = 1): the same with cap in place of L (L = 10 and 100: **250**).
>   These are the B2f table rows, unchanged.
> - **R** (T = 16, 20 repeats): L = 10: L ≤ accepted ≤ L + 15 = 25; L = 100: 100…115; L = 250: exactly 250; L = 400: exactly
>   400; in every repeat queue length = accepted and accepted + rejected = D (400; 560 at L = 400).
> - **M** (normal, S = 1 MiB, L ∈ {10, 100, 250, 400}): accepted = queue length = L, rejected = D − L, `summaryBytes` =
>   L × 1,048,576 exactly, heap rise H1 − H0 ∈ [L × 1,048,592 − 2 MiB, L × 1,048,592 + 4 MiB]. **MH** (hard-only, L = 10):
>   accepted 250, `summaryBytes` 250 MiB, heap rise in [250 × 1,048,592 − 2 MiB, + 4 MiB]. Retained copies counted from
>   source: the payload array once per accepted call (held by the stub, reached from the `CallRunner` in the queue);
>   per call ≈ 110 B of `ProbeCall`, proxy, handler and `LinkedBlockingQueue$Node` (≤ 0.05 MiB at 400 calls); rejected calls
>   unreachable; no second copy (nothing copies the payload). Allowance −2 MiB / +4 MiB: classes loaded and `jcmd`
>   attach objects after H0, logging buffers; the histogram itself is exact. This replaces the filed "± 10 %".
> - **P0** (payload control): accepted 400, `summaryBytes` 0, heap rise ∈ [−2 MiB, +4 MiB].
> - **DR** (drain control): accepted 400, rejected 0, ran 400, queue empty after the settle, no pacing timeout.
> - **Recorded only:** W, DRU, `bytesBDeltaB`, the per-repeat race distribution.
> - **Verdict mapping:** every band met → **Confirmed — caps** (B2g row 1 and row 5). A queue above cap in any arm, H
>   above cap, R above L at L ≥ 250 or above 250 at L < 250 → **Refuted** (B2g rows 2-4). A heap rise below 10 % of the
>   expected value while calls are held → **Not confirmed** (B2g row 6: harness). Any other missed band (count, memory,
>   control) → **Partial**, which does not settle the tier. A validity miss → **Not confirmed** (invalid setup).
> - Optional `deadline` queue variant: not run (B2b lists it as optional).

### B3. Cluster tier

**B3a. Environment and build.**
- **Host:** one Linux host, pseudo-distributed on the local filesystem: separate HMaster, RegionServer and ZooKeeper JVMs, started by `start-hbase.sh`.
- **Build:**
  - In the local copy: `mvn clean install -DskipTests -Dhadoop.profile=3.0` then `mvn package assembly:single -DskipTests -Dhadoop.profile=3.0`.
  - Unpack `hbase-assembly/target/hbase-2.6.7-bin.tar.gz` to `/mydata/cq-s4/hbase-base`, and use a copy per run: `/mydata/cq-s4/run-L<value>/hbase`.
- **Directories:** all on local disk with ≥ 5 GB free:
  - `hbase.rootdir=file:///mydata/cq-s4/run/root`
  - `hbase.wal.dir=file:///mydata/cq-s4/run/wal`
  - `hbase.tmp.dir=/mydata/cq-s4/run/tmp`
  - `hbase.zookeeper.property.dataDir=/mydata/cq-s4/run/zk`
  - `HBASE_LOG_DIR=/mydata/cq-s4/run/logs`
  - `HBASE_PID_DIR=/mydata/cq-s4/run/pids`
- **`hbase-env.sh`:**
  - `export HBASE_HEAPSIZE=2g`
  - `export HBASE_MANAGES_ZK=true`
  - `export HBASE_REGIONSERVER_OPTS="$HBASE_REGIONSERVER_OPTS -XX:+UseG1GC -XX:NativeMemoryTracking=summary"`
  - `export HBASE_CLASSPATH=/mydata/cq-s4/cp/slowput.jar` (B3c)
- **`hbase-site.xml`, common to all runs:**
  - `hbase.cluster.distributed=true`
  - `hbase.unsafe.stream.capability.enforce=false` (local filesystem WAL)
  - `hbase.regionserver.handler.count=1`: one handler, factor 0.1 → `numCallQueues = 1`
  - `hbase.netty.rpcserver.allocator=heap`: request frames on the Java heap, so heap measures queued requests
  - `hbase.ipc.server.max.callqueue.size=1073741824` (default 1 GiB, stated explicitly)
  - `hbase.netty.worker.count=8` (for the race run)
- **Ports:** the default 16000/16010/16020/16030/2181 must be free (`ss -ltn`); otherwise shift them with `hbase.master.port`, `hbase.regionserver.port`, the info ports and `hbase.zookeeper.property.clientPort`.

**B3b. Knobs.**
- **`hbase.ipc.server.max.callqueue.length` L ∈ {10, 250, 400}**, set in `hbase-site.xml`; **a restart is needed**, since the hard limit is fixed at construction. The values:
  - 10: soft 10, hard 250.
  - 250: soft = hard.
  - 400: soft = hard, above the 250 floor.
- **Online step (on the L = 400 cluster):**
  - Set L = 50 in `hbase-site.xml`, then `update_config '<rs servername>'`. The soft limit drops to 50.
  - Then set L = 1000 and run `update_config` again. Expected: the WARN and the soft limit stays at 50 (`RpcExecutor.java:463-469`).
- **Unchanged across runs:** request size S = 256 KiB.

> **Stage-4 amendment A4 (2026-12-08, runbook; B3a, B3b).** Instead of the build and start lines above:
> - **No build.** The run uses a copy of the node's built distribution, `cp -a /mydata/jingsong-s4-hbase/hbase-2.6.7
>   /mydata/jingsong-s4-hbase/hbase.ipc.server.max.callqueue.length-dispatch-queueHardLimit-run1/cluster/hbase` (HBase 2.6.7, Hadoop 3 profile; `environment.md` §3-4); all run directories (`hbase.rootdir`,
>   `hbase.wal.dir`, `hbase.tmp.dir`, ZooKeeper data, logs, pids, gate file) are under `/mydata/jingsong-s4-hbase/hbase.ipc.server.max.callqueue.length-dispatch-queueHardLimit-run1/cluster/` instead of
>   `/mydata/cq-s4/`.
> - **Start/stop:** `start-hbase.sh` needs ssh to localhost, which fails on these nodes: ZooKeeper, master and
>   RegionServer are started with `bin/hbase-daemon.sh --config <dir> start zookeeper|master|regionserver` and stopped with
>   `bin/hbase master stop --shutDownCluster` and `hbase-daemon.sh stop zookeeper`, waiting for each JVM pid to exit.
> - **Two conf dirs:** `conf-master` (ZooKeeper and HMaster: the common site keys, `HBASE_HEAPSIZE=1g`, G1) and `conf-rs`
>   (the RegionServer: the B3a keys). The case's keys (`handler.count=1` etc.) would otherwise also give the HMaster one
>   RPC handler (A1 says the HMaster uses the same scheduler). `conf-rs/hbase-site.xml`: the B3a common keys
>   (`hbase.cluster.distributed=true`, `hbase.unsafe.stream.capability.enforce=false`, `hbase.regionserver.handler.count=1`,
>   `hbase.netty.rpcserver.allocator=heap`, `hbase.ipc.server.max.callqueue.size` 1 GiB (32 MiB in the positive control),
>   `hbase.netty.worker.count=8`), plus L; the call-queue type and handler factor are left at their defaults (fifo, 0.1 →
>   1 queue), as filed. `conf-rs/hbase-env.sh`: `HBASE_HEAPSIZE=2g`, **`HBASE_OPTS=-XX:+UseG1GC`** (`bin/hbase` sets CMS
>   on JDK 8 when `HBASE_OPTS` is unset), `HBASE_REGIONSERVER_OPTS="-Xms2g -XX:+UseG1GC -XX:NativeMemoryTracking=summary
>   -Xloggc:… -XX:+PrintGCDetails -XX:+PrintGCDateStamps"` (`-Xms2g` pins the heap size), `HBASE_MANAGES_ZK=true`,
>   `HBASE_CLASSPATH=<run>/cluster/cp/slowput.jar` (in both conf dirs: the master's table sanity check loads the
>   coprocessor class).
> - **Classpath:** the gate and the driver are compiled with `javac -source 8 -target 8 -cp "$(bin/hbase --internal-classpath classpath)"`;
>   the default `hbase classpath` is the shaded client classpath, against which a coprocessor does not compile. The
>   driver runs on `lib/client-facing-thirdparty/log4j*.jar` + its classes + the internal classpath, `-Xmx4g`.
> - **Values:** L ∈ {10, 100, 250, 400}: **L = 100 is added** so that the dose-response has four points; L = 10 is the
>   computed default for one handler (`(1 / 1) × 10`, `RpcExecutor.java:164-167`). One RegionServer restart per value.
> - **Table** (once, in a setup start; the data dir is kept across the restarts): `create 'cq', {NAME => 'f'},
>   {METADATA => {'SPLIT_POLICY' => 'org.apache.hadoop.hbase.regionserver.DisabledRegionSplitPolicy'}}` (one region for
>   the whole run; the sum of admitted puts nears the 256 MiB split size), then the filed `alter … 'coprocessor' =>
>   '|SlowPutGate|1001|gate.file=<run>/cluster/gate'` and the warm `put` with the gate present.

**B3c. Workload.**
- **Gate coprocessor** (to hold the one handler busy). One file, `SlowPutGate.java`, in the default package:
  - It implements `RegionCoprocessor, RegionObserver`.
  - `prePut` loops `Thread.sleep(200)` while `new File(conf.get("gate.file")).exists()` is false, then returns. `conf` is `env.getConfiguration()`; table-coprocessor args are merged into it.
  - Build it outside the tree: `javac -cp "$(/mydata/cq-s4/hbase-base/bin/hbase classpath)" -d /mydata/cq-s4/cp/classes SlowPutGate.java && jar cf /mydata/cq-s4/cp/slowput.jar -C /mydata/cq-s4/cp/classes .`
- **Table:**
  - `create 'cq', 'f'`
  - `alter 'cq', METHOD => 'table_att', 'coprocessor' => '|SlowPutGate|1001|gate.file=/mydata/cq-s4/run/gate'`
  - The empty path loads the class from the classpath.
  - Then `put 'cq','warm','f:q','x'` **with the gate file present**, to warm region location and meta. After that, remove the gate file.
- **Driver:** `CqFlood.java`, built the same way against `hbase classpath`. It runs on the same host as a separate JVM.
  - It opens C `AsyncConnection`s (C = 1, or 8 for the race run) with `hbase.client.retries.number=0` and `hbase.client.operation.timeout=600000`.
  - It issues N puts concurrently without waiting, round-robin over connections: `table.put(new Put(row_i).addColumn(f, q, new byte[262144]))`. N = 700; rows `r000`–`r699` all go to the single region.
  - It counts completions by exception type (`CallQueueTooBigException` versus other) and prints the counts.
- **What happens:**
  - The first put goes to the fast-path handler, which blocks in `prePut`.
  - The next calls fill the queue to its limit. The rest are rejected immediately.
  - The gate stays closed for 3 minutes (the measurement window), then `touch /mydata/cq-s4/run/gate` drains everything.
- **Arithmetic:**
  - Queued bytes ≤ 400 × 256 KiB = 100 MiB, well under the 1 GiB byte cap and the 2 GiB heap.
  - N = 700 > 1 + 400 + margin, so every L is exceeded.

**B3d. Observables and instruments.**
- **RS JMX** `http://localhost:16030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=IPC`, sampled every 2 s with `curl` for the whole run:
  - `numCallsInGeneralQueue`: the operand summed over queues; one queue here.
  - `queueSize`: bytes of queued and running calls (`MetricsHBaseServerWrapperImpl.java:38-42`).
  - `exceptions.callQueueTooBig`.
  - `numActiveGeneralHandler`.
- **Heap:**
  - In the window: `jmap -histo:live <rs-pid> | head -20`. This forces a full GC; record the `[B` (byte[]) bytes.
  - Also `jcmd <rs-pid> GC.heap_info` after `jcmd <rs-pid> GC.run`, for total used heap.
  - The same is taken before the flood (baseline, gate closed, queue empty).
- **RS log:** `grep -E "Instantiated default.FPBQ.Fifo|exceeds queue hard limit" $HBASE_LOG_DIR/*regionserver*.log`. The first gives `maxQueueLength` and `numCallQueues`; the second is the online-raise WARN.
- **Client counts** from `CqFlood`.
- **Not directly observable:** whether a given rejection came from line 59 or line 62. With L ≥ 250 they coincide; with L = 10, any `numCallsInGeneralQueue` > 10 indicates a line-59 overshoot, which line 62 bounds at 250.

> **Stage-4 amendment A5 (2026-12-08, instruments; B3c, B3d).**
> - **Gate** as filed (`SlowPutGate`, default package, holds `prePut` in 200 ms sleeps while the gate file is **absent**;
>   present = open). The gate file is created before every start and before every stop.
> - **Driver `CqFlood`** `<N> <C> <valueBytes> <rowPrefix> <holdSeconds> [maxOutstanding]`: C `AsyncConnection`s with
>   `hbase.client.retries.number=0`, `hbase.rpc.timeout` and `hbase.client.operation.timeout` 600 s; it fetches the region
>   location once per connection before the burst (meta lookups go to the priority executor), then issues N puts round-robin
>   without waiting. Every 5 s for `holdSeconds` it prints a counter line `CQ HOLD … done_ok rejected_tooBig tooBig_bytes
>   dropped other pending`; then it waits for all puts and prints `CQ FINAL`. Classification: `CallQueueTooBigException`
>   (or "Call queue is full") anywhere in the cause chain = tooBig, and **tooBig_bytes** if the message names
>   `max.callqueue.size` (the byte check, `ServerRpcConnection.java:581-590`). `CqFlood --selftest` checks the classifier
>   on seven hand-made exceptions before the freeze.
> - **Warm-up per start:** with the gate open, 20 × 1 KiB then 2 × 256 KiB puts, **sequential** (each waits for the
>   previous), all must succeed (a concurrent warm-up overflowed L = 10 in order 41).
> - **JMX** (`numCallsInGeneralQueue`, `queueSize`, `numActiveGeneralHandler`, `exceptions.callQueueTooBig`, `memStoreSize`)
>   is sampled **every 1 s** for the whole start (JMX values are cached ~10 s; a single sample can be stale).
> - **Memory:** `ΔM` = (live-heap histogram `Total` + NMT `Internal` committed) at a reading minus at the baseline, read
>   with JDK 8 `jcmd <rs-pid> GC.run` twice, `jcmd GC.class_histogram`, `jcmd VM.native_memory summary`. This replaces
>   `jmap -histo:live | head -20` and its `[B` line: with `allocator=heap` the socket reads are still pooled **direct**
>   buffers (`HeapByteBufAllocator.isDirectBufferPooled()` delegates to a pooled allocator; the first read buffer becomes
>   the cumulation), so `[B` alone can miss part of a frame, and `head` would cut the `Total` line. `[B`, VmRSS and the
>   NMT total are recorded only.

**B3e. Procedure.** For each L in {10, 250, 400}:
1. `cp -a /mydata/cq-s4/hbase-base /mydata/cq-s4/run-L$L/hbase`. Write `conf/hbase-site.xml` and `conf/hbase-env.sh` per B3a, plus L. `rm -rf /mydata/cq-s4/run && mkdir -p /mydata/cq-s4/run`.
2. `bin/start-hbase.sh`; wait until `echo status | bin/hbase shell -n` reports 1 live server. Record the RS pid with `jps | grep HRegionServer`.
3. Create the table with the coprocessor, put the warm-up row with the gate present, then `rm /mydata/cq-s4/run/gate`.
4. Baseline: `jmap -histo:live <pid> | head -5`; one JMX sample.
5. Start the JMX sampler: `while true; do curl -s '<jmx url>' >> jmx-L$L.json; sleep 2; done &`.
6. Run `java -cp "$(bin/hbase classpath):/mydata/cq-s4/cp/driver" CqFlood 700 1` (C = 1). After 30 s (the queue settled), take `jmap -histo:live` and `GC.heap_info`. Take them again at 90 s.
7. `touch /mydata/cq-s4/run/gate`. Wait for the driver to exit and for `numCallsInGeneralQueue` to reach 0; record the client counts.
8. Race run, for L = 10 and L = 250 only: `rm` the gate, run `CqFlood 700 8`, sample for 60 s, `touch` the gate.
9. Online step, for L = 400 only: `rm` the gate, edit L to 50, `echo "update_config '<servername>'" | bin/hbase shell -n`, run `CqFlood 700 1`, sample, `touch` the gate. Then set L to 1000, run `update_config`, grep the log for the WARN, repeat the flood, `touch` the gate.
10. `bin/stop-hbase.sh`; then check that `jps` shows no `HMaster`, `HRegionServer`, `HQuorumPeer` or `CqFlood`. `kill` the sampler loop.

> **Stage-4 amendment A6 (2026-12-08, procedure; B3e).** Per value one start (`cluster-run.sh cluster <name>`): write the
> two conf dirs; start; wait for 3 regions; validity (RS log `Instantiated default.FPBQ.Fifo … maxQueueLength=L,
> handlerCount=1`, `Using …HeapByteBufAllocator`, the RS `/conf` keys, the RS command line); warm-up; 15 s; start the 1-s
> sampler. Then the sub-runs in this order, each with the gate open and the general queue empty at its start:
> - **main** (every start): reading B0; `rm` gate; `CqFlood 700 1 262144 main- 180` in the background (t0); reading P at
>   t0 + 30 s, P2 at t0 + 90 s; `touch` gate at t0 + 180 s; wait for the driver to exit and the queue to reach 0.
> - **race** (L = 10 and 250 only): `rm` gate; `CqFlood 700 8 262144 R- 60`; reading at t0 + 45 s (recorded only); `touch`
>   gate at t0 + 60 s; wait.
> - **drain control** (L = 10 only, after race; A7): gate open; `CqFlood 700 1 262144 D- 0 10` (at most 10 puts in flight);
>   then **drainU** = the same with no in-flight limit (recorded only).
> - **online** (L = 400 only, after main): set L = 50 in `conf-rs/hbase-site.xml`, `update_config '<servername>'` (sent with
>   the gate open and the queue empty: `updateConfiguration` is a NORMAL-priority RPC and would otherwise join the same
>   general queue, order 41 defect D1), wait 15 s, then `rm` gate, `CqFlood 700 1 262144 on50- 90`, `touch` gate at
>   t0 + 90 s, wait. Then the same with L = 1000 (`on1000`). The RS log's "Reloading the configuration from disk." lines and
>   the `Requested soft limit` WARN are collected.
> - **Stop** (gate opened first), check no java process and no listener on 2181/16000/16010/16020/16030.
> - Controls PC and SC are starts of their own (A7). Order: L10, L100, L250, L400, PC, SC.

**B3f. Predictions.** S = 256 KiB.

| L | `numCallsInGeneralQueue` (plateau) | client CallQueueTooBig (of 700) | `queueSize` (bytes) | live byte[] above baseline |
|---|---|---|---|---|
| 10 | 10 | 689 | ≈ 11 × 256 KiB ≈ 2.8 MiB | ≈ 3 MiB (≤ 6 MiB) |
| 250 | 250 | 449 | ≈ 251 × 256 KiB ≈ 63 MiB | ≈ 63 MiB (between 60 and 130 MiB) |
| 400 | 400 | 299 | ≈ 401 × 256 KiB ≈ 100 MiB | ≈ 100 MiB (between 95 and 200 MiB) |

- **Upper bound of the byte[] range:** at most 2× the lower value, allowing for Netty cumulation buffers pinned by retained slices (A4).
- **Race (C = 8):**
  - L = 10: plateau between 10 and 17 (≤ L + 8 − 1), never > 250.
  - L = 250: plateau exactly 250, never above.
- **Online:**
  - Lowering to 50 gives a plateau of 50 and 649 rejections.
  - Raising to 1000 logs the WARN; the plateau stays 50.
- **Monotonicity:** heap held by queued requests rises monotonically with L, roughly linearly (slope ≈ S per unit of L).

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| Plateau = L, rejections = 700 − 1 − L, byte[] grows ≈ L × S | Claim supported: the key caps queued calls and thereby queued-request heap |
| Plateau > max(L, 250), or > L + C − 1 for L < 250 | Claim wrong: the queue limit does not bind |
| Plateau = L, but byte[] does not grow with L | The length limit holds, but queued calls do not retain request memory (e.g. frames copied and released early). The memory part of the claim is wrong; check the allocator setting first |
| Online raise to 1000 accepts > 400 calls | Contradicts the hard-limit claim (`resizeQueues` not capping) |
| Online lower to 50 not effective | Soft-limit path broken; the line-59 part of the claim is wrong |
| No rejections at all and plateau < L | Workload did not reach the limit (gate not closed, region moved); rerun, not a refutation |
| Rejections with message "is hbase.ipc.server.max.callqueue.size too small?" | The byte cap bound instead of the length cap; the run is invalid for this claim (reduce S or raise the byte cap) |

**B3h. Controls.**
- **Payload control:** L = 400 with S = 1 KiB. The plateau is still 400, but byte[] rises by only ≈ 0.4 MiB. This shows the heap growth comes from the payload size × count.
- **Positive control for the other cap:** L = 400, S = 256 KiB, `hbase.ipc.server.max.callqueue.size=33554432` (32 MiB). The plateau is ≈ 127 (32 MiB / 256 KiB, minus the running call), with "max.callqueue.size too small" rejections. This shows a known memory cap binds on the same workload and the instruments detect it.
- **Drain control:** with the gate present from the start, no rejections and the plateau stays ≈ 0. This shows the queue fills only because the handler is held.
- **Baseline heap:** taken with the cluster idle and the gate closed.
- **Executor identity:** the log line `Instantiated default.FPBQ.Fifo with queueClass=... numCallQueues=1, maxQueueLength=L` confirms the configuration took effect.

> **Stage-4 amendment A7 (2026-12-08, prediction, readings and controls; B3f, B3g, B3h). Frozen cluster bands.** S =
> 262,144-byte value; a put request is S + δ bytes, δ ≈ 132 B (pre-freeze instrument check: 5 queued 1 KiB puts gave
> `queueSize` 5,780 = 5 × 1,156); admitted = plateau + 1 (the call held in the handler). Window = the 1-s JMX samples in
> [t0 + 30 s, t0 + 179 s) for main, [t0 + 20, t0 + 59) for race, [t0 + 30, t0 + 89) for online.
> - **Validity (every start):** the RS log line `Instantiated default.FPBQ.Fifo with queueClass=class
>   java.util.concurrent.LinkedBlockingQueue; numCallQueues=1, maxQueueLength=L, handlerCount=1`, the heap allocator line,
>   `-Xmx2g -Xms2g`, G1 and NMT on the RS command line, `hbase.netty.worker.count` 8 in `/conf`, warm-up 22/22 ok;
>   `numActiveGeneralHandler` = 1 in every window sample; for online two "Reloading the configuration from disk." lines.
> - **Main, L ∈ {10, 100, 250, 400} (C1-C4):** `numCallsInGeneralQueue` = L in every window sample and never above L from
>   t0; server `callQueueTooBig` rise (from the last sample before the gate closed) = 699 − L in every window sample (689 /
>   599 / 449 / 299); client in every `CQ HOLD` line of the window: rejected_tooBig = 699 − L, tooBig_bytes 0, pending =
>   L + 1, done_ok 0, other 0, dropped 0; `queueSize` ∈ [(L+1) × S, (L+1) × (S + 1,024)];
>   **ΔM(P − B0) ∈ [(L+1) × S × 1.0 − 16 MiB, (L+1) × S × 2.2 + 32 MiB]**.
>   Retained copies counted from source: each admitted call keeps its frame as a `readRetainedSlice` of the
>   `ByteToMessageDecoder` cumulation (`NettyRpcFrameDecoder.java:103`), released only by `callCleanup`; the cumulation is
>   grown to the next power of two (`calculateNewCapacity`) out of 4 MiB pooled heap chunks, so a 256 KiB + δ frame pins
>   a 512 KiB run (r ≈ 2.0, never below 1.0: the frame itself); the parsed `MutateRequest` aliases the frame
>   (`createCis` with `unsafeWrap` + `enableAliasing(true)`, `ServerRpcConnection.java:400-413`), so the value is **not**
>   copied; `ServerCall`, `CallRunner`, protobuf objects ≈ 2 KB per call (≤ 1 MiB at 401). Allowance −16 MiB / +32 MiB: 4 MiB
>   pooled heap-chunk granularity (a few partly used chunks), one 4 MiB pooled direct chunk (NMT `Internal` +4 MiB in the
>   pre-freeze check with 5 × 1 KiB), RS background objects; the histogram is exact. The filed "≈ 63 MiB (60-130)" and
>   "≈ 100 MiB (95-200)" ranges of live `byte[]` are replaced (their upper bound 2× the lower one sits exactly on r = 2.0).
> - **C5:** the least-squares slope of ΔM against L + 1 over the four values ∈ [0.25, 0.55] MiB per slot (r ∈ [1.0, 2.2] ×
>   S) and R² ≥ 0.95.
> - **Race (C = 8; 8 Netty workers):** L = 10: constant plateau with 10 ≤ plateau ≤ 17 (≤ L + 8 − 1), never above 250
>   (refutes) ; L = 250: plateau exactly 250, never above (refutes). Server and client rejections = 700 − (plateau + 1),
>   pending = plateau + 1.
> - **Online (L = 400 start):** `on50`: plateau 50 (never above 50), 649 rejected at server and client, 51 pending;
>   `on1000`: plateau stays 50 (above 400 refutes), 649 / 51; exactly one WARN, `Requested soft limit 1000 exceeds queue
>   hard limit/capacity 400. A region server restart is required to grow the underlying queue.`, and no other.
> - **Positive control PC** (L = 400, `max.callqueue.size` = 33,554,432): admitted = ⌊33,554,432 / (S + δ)⌋ = **127** for
>   δ ≤ 2,064 B, so plateau **126**, 573 rejected at server and client, all of them **tooBig_bytes** (the "is
>   hbase.ipc.server.max.callqueue.size too small?" message), `queueSize` ∈ [127 × S, 127 × (S + 1,024)], ΔM ∈ [127 × S −
>   16 MiB, 127 × S × 2.2 + 32 MiB]. (The filed "≈ 127" is the admitted count; the plateau is one less.)
> - **Size control SC** (L = 400, 1 KiB values): plateau 400, 299 rejected, 401 pending, `queueSize` ∈ [401 × 1,024,
>   401 × 2,048], ΔM ∈ [−16 MiB, 401 × 1,024 × 2.2 + 32 MiB] (against ≈ 100-200 MiB at L = 400 with 256 KiB).
> - **Drain control (redefined):** the filed "gate present from the start, no rejections, plateau ≈ 0" cannot be predicted
>   for 700 concurrent puts against one running handler (the queue limit then binds by arrival rate, not by the gate). The
>   control is: gate open, L = 10, at most 10 puts in flight → at most 9 queued: 700 ok, 0 rejected, 0 other, and
>   `numCallsInGeneralQueue` ≤ 9 in every sample from its start to its end. drainU (unlimited) is recorded only.
> - **Recorded only:** ΔM at P2 and in race/online, `[B`, VmRSS, NMT total, memstore, `CQ FINAL` counts after the gate
>   opens (expected L + 1 ok: a FIFO queue does not drop), the client's first exception messages.
> - **Verdict mapping:** every band met → **Confirmed — caps** (B3g row 1). A plateau above L in main, above 250 (L = 10)
>   or above 250 (L = 250) in race, above 50 in on50, or above 400 in on1000 → **Refuted** (B3g rows 2, 4, 5). A validity
>   miss → **Not confirmed (invalid run)** (B3g row "no rejections … workload did not reach the limit"). Any other missed
>   band (count, memory, slope, control) → **Partial**, which does not settle the tier.

**B4. Risks and cleanup.**
- **Unit tier:** runs in the copied tree under `/mydata/cq-unit`; up to 2 GiB heap; no ports. Remove `/mydata/cq-unit` afterwards if space is needed.
- **Cluster tier:**
  - All data and logs live under `/mydata/cq-s4/run` (< 1 GB).
  - The RS uses ≤ 2 GiB heap and the driver ≤ 1 GiB.
  - Ports are 16000/16010/16020/16030/2181.
  - Always `touch` the gate before stopping, or `stop-hbase.sh` waits on blocked handlers. If the stop hangs, use `bin/hbase-daemon.sh stop regionserver`, then `kill -9` on the remaining pids from `$HBASE_PID_DIR`.
  - Finish with `jps`: no `HMaster`, `HRegionServer`, `HQuorumPeer`, `CqFlood` or `Surefire` left. Kill the JMX sampler loop.
  - `rm -rf /mydata/cq-s4/run*` when done; keep `hbase-base`.
- **Shared tree:** nothing is written into the shared source tree.

## C. Sources read

- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/BalancedQueueRpcExecutor.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/FastPathBalancedQueueRpcExecutor.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/RpcExecutor.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/RpcScheduler.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/SimpleRpcScheduler.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/RpcServer.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/ServerRpcConnection.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/NettyServerRpcConnection.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/NettyRpcFrameDecoder.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/NettyRpcServer.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/ServerCall.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/CallRunner.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/AdaptiveLifoCoDelCallQueue.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/FifoRpcScheduler.java (grep only)
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/MetricsHBaseServerWrapperImpl.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/RpcCall.java (grep only)
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/HeapByteBufAllocator.java (grep only)
- hbase-server/src/main/java/org/apache/hadoop/hbase/util/BoundedPriorityBlockingQueue.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/util/NettyEventLoopGroupConfig.java (grep only)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RSRpcServices.java (grep only)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegionServer.java (grep only)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/SimpleRpcSchedulerFactory.java (grep only)
- hbase-hadoop-compat/src/main/java/org/apache/hadoop/hbase/ipc/MetricsHBaseServerSource.java (grep only)
- hbase-hadoop-compat/src/main/java/org/apache/hadoop/hbase/metrics/ExceptionTrackingSource.java (grep only)
- hbase-common/src/main/java/org/apache/hadoop/hbase/HConstants.java (grep only)
- hbase-common/src/main/resources/hbase-default.xml
- hbase-server/src/test/java/org/apache/hadoop/hbase/ipc/TestSimpleRpcScheduler.java
- https://issues.apache.org/jira/browse/HBASE-15306 (search result summary)
- https://mail-archive.com/dev@hbase.apache.org/msg75225.html (HBASE-29781 notice, search result summary)

## D. Stage-4 feedback

- **2026-12-08, stage 4 run 1 (node `pc99`), verdicts: unit Confirmed — caps; cluster Confirmed — caps; Effect: caps;
  Outcome class: true positive.** Results: [`../../../stage4-runtime-verification/jingsong/results/hbase.ipc.server.max.callqueue.length-dispatch-queueHardLimit--autonomous.md`](../../../stage4-runtime-verification/jingsong/results/hbase.ipc.server.max.callqueue.length-dispatch-queueHardLimit--autonomous.md).
  Audit amendments A1–A7 (2026-12-08), frozen sha256 `7af68febfbb47f4430fda6d44dd8bb12e8e7732203297ccdf72f3356a85b0428`.
- Unit: one dispatcher N = L exactly (10/100/250/400); hard-only (line 62 alone) exactly max(L, 250) = 250/250/250/400; 16
  dispatchers ≤ L + 1 below 250 and exactly L at 250/400; 1.0001 MiB heap per 1 MiB queued call (also 250 MiB hard-only at
  L = 10). Cluster: plateau = L (10/100/250/400), 699 − L of 700 puts refused at server and client, RegionServer memory
  16.6 / 60.8 / 136.9 / 209.1 MiB (slope 0.495 MiB per 256 KiB request, R² 0.9999), flat past the limit; online 400 → 50
  effective, 50 → 1000 refused with the hard-limit WARN; byte-cap positive control 126 queued.
- For stage 3: memory per queued request is ≈ 2 × the request size (power-of-two cumulation run), not 1 ×; with several client
  connections the held frames are in pooled direct memory even with `allocator=heap`. The filed runbook needed A1–A7:
  no `mvn install`, no `-DargLine` (replaces HBase's argLine), `hbase-daemon.sh` instead of `start-hbase.sh`,
  `--internal-classpath` for the coprocessor, `jcmd` histogram `Total` + NMT `Internal` instead of `jmap … | head` `[B`, the
  filed cluster drain control (700 concurrent puts, gate open, "no rejections") is not predictable (the limit binds by arrival
  rate: 545 of 700 refused at L = 10 without any held handler), the PC plateau is 126 (127 admitted), and the cited
  `ServerRpcConnection.java:659-667` else branch is at 660-667.
- The frozen cluster analysis script crashed on one failed JMX sample after the readings; v2 (that sample skipped) was run
  beside it (results §3 D1; owner call).

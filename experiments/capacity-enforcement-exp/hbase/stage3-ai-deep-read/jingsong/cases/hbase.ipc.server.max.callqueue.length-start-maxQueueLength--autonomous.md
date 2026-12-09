# hbase.ipc.server.max.callqueue.length — verification solution  <!-- file: cases/hbase.ipc.server.max.callqueue.length-start-maxQueueLength--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | [`FifoRpcScheduler.java:63`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/FifoRpcScheduler.java#L63), `new ArrayBlockingQueue<>(maxQueueLength)` in `FifoRpcScheduler.start()`. The given line is not an `if` statement: it sets the capacity of the handler pool's queue. The check that actually rejects calls is the `if` in `executeRpcCall` at [`FifoRpcScheduler.java:103`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/FifoRpcScheduler.java#L103). The file name keeps the given method, `start`. The operand is `maxQueueLength` at both lines. |
| Pinned source | `rel/2.6.7` |
| Session / date | autonomous agent, 2026-12-07 |
| Estimate | `positive`. When a server uses the FIFO scheduler, `maxQueueLength` limits how many calls can be admitted and not yet finished (queued plus running). Each admitted call holds its whole request buffer until a handler has run it. So the request memory pinned by the call queue is at most `maxQueueLength × request size`, and it grows linearly with the key. The cap counts calls, not bytes, and the separate byte cap `hbase.ipc.server.max.callqueue.size` can bind first. |
| Ground | — |

## A. Constraint trace

**A1. The constraint.**
- **Name:** `hbase.ipc.server.max.callqueue.length`. This is a configuration key.
- **Declared as** `RpcScheduler.IPC_SERVER_MAX_CALLQUEUE_LENGTH` at
  [`RpcScheduler.java:32-33`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/RpcScheduler.java#L32-L33).
- **Entry in `hbase-default.xml`:** none. The key is not listed in `hbase-common/src/main/resources/hbase-default.xml`, so the Java default always applies.
- **Unit:** number of RPC calls.
- **Read at:** `FifoRpcScheduler.java:49-50`, as
  `conf.getInt(IPC_SERVER_MAX_CALLQUEUE_LENGTH, handlerCount * RpcServer.DEFAULT_MAX_CALLQUEUE_LENGTH_PER_HANDLER)`.
  - `DEFAULT_MAX_CALLQUEUE_LENGTH_PER_HANDLER` is 10 (`RpcServer.java:114`).
  - `handlerCount` comes from `hbase.regionserver.handler.count` in `FifoRpcSchedulerFactory.create` (`FifoRpcSchedulerFactory.java:37-39`). Its default is 30 in both `HConstants.java:1153-1154` and `hbase-default.xml:199-200`.
  - So the default is **300 calls**.
- **Other sources it is derived from:** `hbase.regionserver.handler.count`, but only when the key is unset.
- **Other readers of the same key:**
  - `MasterFifoRpcScheduler` uses it as the length of its separate RegionServerReport queue (`MasterFifoRpcScheduler.java:62-63`).
  - The default `SimpleRpcScheduler` and `RpcExecutor` also read it (`SimpleRpcScheduler.java:70`, `RpcExecutor.java:451`). That is a different path and is not traced here.
- **When the FIFO scheduler is used:** only when one of these is set:
  - `hbase.region.server.rpc.scheduler.factory.class=org.apache.hadoop.hbase.regionserver.FifoRpcSchedulerFactory`. The key is read at `RSRpcServices.java:298-299`; the default is `SimpleRpcSchedulerFactory` (`RSRpcServices.java:1339-1342`). The HMaster inherits this through `MasterRpcServices.java:429-435` unless `hbase.master.rpc.scheduler.factory.class` is set.
  - `hbase.master.rpc.scheduler.factory.class=org.apache.hadoop.hbase.regionserver.MasterFifoRpcSchedulerFactory`, which gives the master variant.
  - Many in-tree IPC tests also construct `new FifoRpcScheduler(conf, 1)` directly.
- **How to set it:** in `hbase-site.xml` of the daemon. A change needs a **daemon restart**:
  - The value is read once, in the constructor.
  - `FifoRpcScheduler` does not implement `ConfigurationObserver`, and `RpcServer.onConfigurationChange` only forwards a new configuration to a scheduler that does (`RpcServer.java:321-324`).
  - So `update_config` has no effect on it.
- **Which process reads it:** the RegionServer, or the HMaster, whose RPC server was built with the FIFO scheduler.
- **Values of 0 or less:** these do not mean "unlimited". The guard `maxQueueLength > 0 &&` at line 103 would allow it, but `start()` builds `new ArrayBlockingQueue<>(maxQueueLength)` (line 63) first. That constructor throws `IllegalArgumentException` when the capacity is below 1 (JDK `ArrayBlockingQueue(int)` documentation), so the RPC server fails to start.

**A2. What it caps.**
- **Quantity compared:** `queued = queueSize.getAndIncrement()` (`FifoRpcScheduler.java:102`). It is the number of calls dispatched to this scheduler that have not yet finished: queued in the `ArrayBlockingQueue` plus running in handlers. The counter is decremented only after `task.run()` returns (`FifoRpcScheduler.java:113`).
- **Resource:** daemon memory. Each admitted call is a `CallRunner` holding a `ServerCall`, and the `ServerCall` holds the request frame.
  - Under the default `NettyRpcServer` (`RpcServerFactory.java:57-58`), the frame is a `readRetainedSlice` of the Netty cumulation buffer (`NettyRpcFrameDecoder.java:103`).
  - It is released only by `callCleanup = () -> buf.release()` (`NettyServerRpcConnection.java:86`), which runs from `call.cleanup()` in `CallRunner.run` (`CallRunner.java:154`, `CallRunner.java:86`).
  - That buffer lives where the Netty allocator puts it. The default is `PooledByteBufAllocator.DEFAULT`, which is direct (off-heap) memory (`NettyRpcServer.java:290-317`). `hbase.netty.rpcserver.allocator=heap` puts it on the Java heap.
  - Parsed protobuf parameters alias that buffer (`cis.enableAliasing(true)`, `ServerRpcConnection.java:412`).
- **Bound:** the request memory pinned by this scheduler is at most `maxQueueLength × (per-call request size)`. The per-call size is itself limited to `hbase.ipc.max.request.size`, 256 MiB by default (`RpcServer.java:181, 196`).

**A3. Mechanism.**
1. A Netty event-loop thread decodes a frame and calls `ServerRpcConnection.processRequest`.
2. **Byte cap (a separate constraint).** If `totalRequestSize + callQueueSizeInBytes > maxQueueSizeInBytes` (`hbase.ipc.server.max.callqueue.size`, default 1 GiB, `RpcServer.java:155-156, 285-286`), the call is answered with `CallQueueTooBigException` (`ServerRpcConnection.java:580-591`).
3. A `ServerCall` is created. `new CallRunner(...)` adds `call.getSize()` to `callQueueSizeInBytes` (`CallRunner.java:63-70`). Then `scheduler.dispatch(...)` is called (`ServerRpcConnection.java:656`).
4. `FifoRpcScheduler.dispatch` calls `executeRpcCall(executor, queueSize, task)` (`FifoRpcScheduler.java:95-97`).
5. **The check:** [`FifoRpcScheduler.java:103`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/FifoRpcScheduler.java#L103), `if (maxQueueLength > 0 && queued >= maxQueueLength)`.
   - **True (limit reached):** the counter is restored (line 104) and `false` is returned (line 105). The caller then:
     - removes the call's size from `callQueueSizeInBytes`;
     - counts `exceptions.callQueueTooBig`;
     - answers the client with `CallQueueTooBigException` ("Call queue is full on …, too many items queued ?"; `ServerRpcConnection.java:659-665`).
     The response path of `ServerCall` then releases the request buffer. The client may retry: `CallQueueTooBigException` is retriable and backs off with `hbase.client.pause.server.overloaded`.
   - **False:** the task is submitted to the `ThreadPoolExecutor` (line 108). The executor has `handlerCount` threads and an `ArrayBlockingQueue` whose capacity is `maxQueueLength`, set at the entry line [`FifoRpcScheduler.java:63`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/FifoRpcScheduler.java#L63). After the call runs, `queueSize` is decremented (line 113).
6. **Second, latent bound (the entry line).** The `ArrayBlockingQueue(maxQueueLength)` would also stop the queue from growing past `maxQueueLength`. Its rejection handler is `CallerRunsPolicy` (line 66), which would run the call on the Netty I/O thread. This bound cannot be reached in normal operation:
   - `queueSize` counts both queued and running calls.
   - A worker takes a task off the queue before running it.
   - So queue length ≤ `queueSize` ≤ `maxQueueLength`.
   The capacity's only observable effect is the start-up failure for values ≤ 0 (A1).
7. **Overshoot and bypass paths.**
   - (a) If `task.run()` throws an `Error`, line 113 is skipped and the counter leaks one slot for good. `CallRunner.run` rethrows `Error` and an unhandled `OutOfMemoryError` (`CallRunner.java:145-147, 159-169`). This makes the cap tighter, not looser.
   - (b) The cap counts calls, not bytes, so the memory bound scales with request size up to 256 MiB per call. Only the byte cap in step 2 bounds the total in bytes.
   - (c) Frames still being read, and calls rejected but not yet answered, are outside the count. Rejected calls are short-lived.
   - (d) The Netty pooled allocator may pin a whole cumulation buffer or pool chunk for one retained slice. Physical memory per admitted call can therefore exceed `call.getSize()` by a constant factor.
   - (e) `MasterFifoRpcScheduler` applies the same key separately to its two executors, so up to 2× the key in total (`MasterFifoRpcScheduler.java:73-79, 92-98`).

**A4. Other consumers.** Other things that use the same daemon memory outside this cap:
- The byte cap `hbase.ipc.server.max.callqueue.size`.
- Response buffers waiting to be written, governed by Netty write-buffer watermarks (`NettyRpcServer.java` writability backpressure).
- Netty cumulation buffers for frames not yet complete.
- `ByteBuffAllocator` pooled buffers (`RpcServer.java:278`).
- Memstores and block cache, which are the main RegionServer heap users.
- Scanner results being built.
- In the master, procedure state.

None of these is limited by `hbase.ipc.server.max.callqueue.length`.

**A5. Evidence beyond the source.**
- In-tree tests:
  - `hbase-server/src/test/java/org/apache/hadoop/hbase/ipc/TestFifoRpcScheduler.java` dispatches 30 mock calls to a FIFO scheduler with one handler and checks that dispatched equals queued plus executed (lines 96-127).
  - `TestSimpleRpcScheduler` and `TestFastFail` set `hbase.ipc.server.max.callqueue.length` for the other scheduler.
- JDK: `java.util.concurrent.ArrayBlockingQueue(int capacity)` throws `IllegalArgumentException` if `capacity < 1` (https://docs.oracle.com/javase/8/docs/api/java/util/concurrent/ArrayBlockingQueue.html#ArrayBlockingQueue-int-).
- JDK: `ThreadPoolExecutor.CallerRunsPolicy` (https://docs.oracle.com/javase/8/docs/api/java/util/concurrent/ThreadPoolExecutor.CallerRunsPolicy.html).
- No JIRA was relied on.

## B. Verification solution

**B1. Claim under test.** With the FIFO RPC scheduler, the number of calls admitted and not yet finished never exceeds `hbase.ipc.server.max.callqueue.length` (`L`); every call beyond it is rejected with `CallQueueTooBigException`. As a result, the memory pinned by queued request buffers grows with `min(L, offered calls) × request size`, not with the number of calls offered. The claim is wrong if pinned memory follows the number of offered calls, or stays flat, regardless of `L` while the byte cap is not binding.

### B2. Unit tier

**B2a. Environment and build.**
- **Build:** JDK 8, Maven ≥ 3.5.0, on a local-disk copy of the tag:
  ```
  RUN=/mydata/hbase-fifo-cq        # local disk, ≥ 20 GB free
  mkdir -p $RUN && rsync -a ~/hbase-2.6.7/ $RUN/src/
  cd $RUN/src && mvn -pl hbase-server -am install -DskipTests -Dhadoop.profile=3.0
  ```
- **New test:** `$RUN/src/hbase-server/src/test/java/org/apache/hadoop/hbase/ipc/TestFifoCallQueueLengthMemory.java`. It goes in the same package so it can read the protected fields `FifoRpcScheduler.queueSize`, `FifoRpcScheduler.maxQueueLength` and `RpcServer.callQueueSizeInBytes`. It uses JUnit 5 (`org.junit.jupiter`) like `TestFifoRpcScheduler`, with `@Tag(RPCTests.TAG) @Tag(MediumTests.TAG)`.
- **Run:**
  ```
  mvn -pl hbase-server test -Dtest=TestFifoCallQueueLengthMemory -Dhadoop.profile=3.0 -Dsurefire.Xmx=3g
  ```
  The default fork heap is 2200m (`pom.xml:728`). Raise it to 3g as shown.

> **Stage-4 amendment A1 (2026-12-08, before the freeze; runbook B2a/B2e).** The filed `mvn -pl hbase-server -am install`
> would overwrite the shared `~/.m2` and is not run. The per-case copy is made with
> `copy-source.sh pc99:/mydata/jingsong-s4-hbase/hbase.ipc.server.max.callqueue.length-start-maxQueueLength-run1/src`
> (rel/2.6.7, git baseline) and the node's installed 2.6.7 artifacts are used. The probe is the harness file
> `TestFifoCallQueueLengthMemory.java` (package `org.apache.hadoop.hbase.ipc`, JUnit 5, `@Tag(RPCTests.TAG) @Tag(MediumTests.TAG)`),
> copied into the copy by `unit-run.sh precheck` (test-compile only). Run (`unit-run.sh run`, Maven online):
> `mvn -B -pl hbase-server test -Dtest=TestFifoCallQueueLengthMemory -Dhadoop.profile=3.0 -DfailIfNoTests=false -Dsurefire.failIfNoSpecifiedTests=false -Dsurefire.Xmx=3g`,
> three times (rep1-rep3, B2e step 4), each a fresh fork; no `-DargLine` (the module's `hbase-surefire.argLine` stays:
> `-Xmx3g -Xms1000m`, no GC flag = Parallel GC on JDK 8, `-Dio.netty.eventLoopThreads=3`); the fork's heap, GC and
> arguments are printed by the probe (`O45-JVM`). Surefire counts (Tests run / Failures / Errors) are read, not Maven's exit
> code; the reports of each rep are copied before the next rep. Upstream `TestFifoRpcScheduler` runs once afterwards as a
> regression check (recorded only).

**B2b. Knobs.**
- **Fixed settings:**
  - Handler count `H = 2`: `new FifoRpcScheduler(conf, 2)`.
  - `hbase.netty.rpcserver.allocator=heap`, so the request buffers are on the Java heap and can be measured.
  - `hbase.ipc.server.max.callqueue.size=2147483648` (2 GiB), so the byte cap cannot bind.
- **Varied:** `L = hbase.ipc.server.max.callqueue.length` ∈ {4, 20, 100}.
  - 4 is just above `H`.
  - 20 is the default for `H = 2`.
  - 100 is below the offered load.
- **Uncapped control:** `L = 100000`.
- **Edge case:** `L = 0`.
- **Positive control (byte cap known to bind):** `L = 100000` with `hbase.ipc.server.max.callqueue.size=33554432` (32 MiB).
- **How set:** each case calls `conf.setInt(...)` / `conf.setLong(...)` on a fresh `Configuration` before building the scheduler and server. No restart semantics are involved.

**B2c. Workload.**
1. Build an in-JVM `NettyRpcServer` hosting `TestProtobufRpcServiceImpl.SERVICE` on `localhost:0`. Use `RpcServerFactory.createRpcServer(server, "fifoCq", [new BlockingServiceAndInterface(SERVICE, null)], addr, conf, scheduler)` with a **Mockito-mocked `org.apache.hadoop.hbase.Server`**. `getServerName()` returns `ServerName.valueOf("localhost", 1, 1)` and `isAborted()` returns false.
   - The mock is required: both reject paths dereference `rpcServer.server.getServerName()` (`ServerRpcConnection.java:587, 663`).
   - With a `null` server, a rejection would throw `NullPointerException` instead of answering `CallQueueTooBigException`.
2. Client: `new NettyRpcClient(clientConf)` and the async stub `TestProtobufRpcServiceImpl.newStub(client, addr)`.
3. Fill the handlers: send `H = 2` `pause` calls with `ms = 20000`. Use a controller with `setCallTimeout(120000)`. Wait until `scheduler.getActiveRpcHandlerCount() == 2`.
4. Flood: send `N = 150` async `echo` calls. All of them use **one shared** `EchoRequestProto` whose `message` is a 1 MiB (1,048,576-character ASCII) string, so the client keeps one copy only. Each call gets its own `HBaseRpcControllerImpl` with `setCallTimeout(120000)`, and the callback records success, or failure by the class of the unwrapped remote exception.
5. **Arithmetic:** offered in flight = `2 + 150 = 152` calls, about 150 MiB of requests.
   - For `L` ∈ {4, 20, 100}, `L < 152`, so the cap binds. Admitted echoes = `L − 2`.
   - For `L = 100000` nothing is rejected; 150 MiB is below the 2 GiB byte cap.
   - Positive control: about 32 echoes are admitted (`32 MiB / (1 MiB + ~100 B)` rounds down to 31 or 32).

**B2d. Observables and instruments.** Take one sample about 3 s after the flood is sent, while both pauses are still running (window ≤ 17 s):
- `scheduler.queueSize.get()`: the check's operand.
- `executor.getQueue().size()` through `scheduler.getGeneralQueueLength()`.
- `rpcServer.callQueueSizeInBytes.sum()`: the bytes the server accounts as queued.
- Client-side counts: callbacks failed with `CallQueueTooBigException` so far, and not yet completed.
- `rpcServer.getMetrics()`, for the `exceptions.callQueueTooBig` counter if the wrapper exposes it. Optional.
- **Heap retained:** `System.gc()` twice, 200 ms apart, then `ManagementFactory.getMemoryMXBean().getHeapMemoryUsage().getUsed()`. Report it minus a baseline taken the same way after step 3 and before the flood.

Not directly observable: which exact `byte[]` belongs to which call. The heap delta also includes some Netty cumulation slack (A3 7d).

> **Stage-4 amendment A2 (2026-12-08, before the freeze; workload and instruments B2b-B2e).**
> - **Arms, in order, one JVM per rep:** W (discarded warm-up, L = 10, the full B2c workload), then L = 4, L = default (key
>   **unset**, so `2 x 10 = 20` comes from `FifoRpcScheduler.java:49-50`), L = 100, C1 (L = 100000, uncapped control),
>   C2 (L = 100000 with `hbase.ipc.server.max.callqueue.size = 33554432`, positive control), Z (L = 0). Fixed in every arm:
>   `FifoRpcScheduler(conf, 2)`, `hbase.netty.rpcserver.allocator=heap`, byte cap 2 GiB (except C2), N = 150 echoes of
>   one shared `EchoRequestProto` (1,048,576 ASCII chars, serialized 1,048,580 B), pause 20000 ms, call timeout 120 s.
> - **Server mock:** Mockito `mock(Server.class, withSettings().stubOnly())` (no invocation recording), `getServerName()` =
>   `localhost,1,1`, `isAborted()` = false.
> - **Heap instrument (replaces B2d's `System.gc()` + `getHeapMemoryUsage().getUsed()`, which is TLAB/eden-granular,
>   orders 16 and 26):** live-heap class histogram of the fork itself, `jcmd <pid> GC.class_histogram` (JDK 8 jcmd), after
>   `System.runFinalization()` + `System.gc()` twice 200 ms apart; reading = histogram **`Total`**. BASE is taken per arm after
>   both pauses are running and before the flood (B2d), HOLD at flood-sent + 3 s; **held = Total(HOLD) - Total(BASE)**.
>   `[B`, `[C`, the Netty heap pool's chunk bytes and run bytes (`HeapByteBufAllocator.DEFAULT` delegate metric),
>   `callQueueSizeInBytes`, the server's `exceptions.callQueueTooBig` counter and a RELEASE histogram after every callback
>   has completed are **recorded only**.
> - **Counts at HOLD:** `queueSize`, `getGeneralQueueLength()`, `getActiveRpcHandlerCount()`; client callbacks by class:
>   `tooBigLen` = `CallQueueTooBigException` whose message has "too many items queued" (the length check,
>   `ServerRpcConnection.java:656-665`), `tooBigBytes` = message "max.callqueue.size too small" (the byte check,
>   `ServerRpcConnection.java:580-591`), `ok`, `other`, `pending`. `queueSize` and `active` are read again after the
>   histogram (validity: the pauses still hold both handlers). FINAL after every callback: the same client counts.
> - **L = 0 (Z):** `rpcServer.start()` (which calls `scheduler.start()`) must throw `IllegalArgumentException` from
>   `ArrayBlockingQueue.<init>` (entry line 63). This is the only observable effect of the entry line (section A3 step 6) and is
>   checked in every rep.
> - Every reading is one `O45-...` line in the surefire `-output.txt`; the frozen bands are applied by `analyze.py`
>   (amendment A3), not by JUnit assertions.

**B2e. Procedure.**
1. Write the test with one `@Test` method per knob value. Each method builds a fresh conf, scheduler, server and client; runs B2c steps 1–4; samples per B2d; logs one line `L=<L> queueSize=<n> queued=<q> bytes=<b> heapDelta=<d> rejectedSoFar=<r>`; then waits for all callbacks and stops the client, server and scheduler in `finally`.
2. The `L = 0` method asserts that `scheduler.start()` throws `IllegalArgumentException`. Call `start()` directly, or `rpcServer.start()`, which calls `scheduler.start()`.
3. Run with the B2a `mvn ... test` command. Read the lines from `hbase-server/target/surefire-reports/org.apache.hadoop.hbase.ipc.TestFifoCallQueueLengthMemory-output.txt`.
4. Repeat the whole run three times and keep the median `heapDelta` per `L`.

**B2f. Predictions.** Predicted values while the two pauses run. `c` is the per-call physical overhead factor, expected in [1, 3).

| L | queueSize | queue length | callQueueSizeInBytes | rejected (of 150) | heapDelta |
|---|---|---|---|---|---|
| 4 | 4 | 2 | ≈ 2 MiB (+ 2 small pauses) | 148 | ≈ 2·c MiB (< 8 MiB) |
| 20 | 20 | 18 | ≈ 18 MiB | 132 | ≈ 18·c MiB |
| 100 | 100 | 98 | ≈ 98 MiB | 52 | ≈ 98·c MiB |
| 100000 (uncapped) | 152 | 150 | ≈ 150 MiB | 0 | ≈ 150·c MiB |
| 100000 + 32 MiB byte cap (positive control) | ≈ 33–34 | ≈ 31–32 | ≤ 32 MiB | ≈ 118 | ≈ 32·c MiB |
| 0 | — | — | — | — | `start()` throws `IllegalArgumentException` |

Relations:
- `queueSize` never exceeds `L`.
- `heapDelta` rises monotonically with `L` and is about linear in `min(L, 152) − 2`, with slope between 1 and 3 MiB per admitted call.

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| `queueSize ≤ L`, rejections = `150 − (L − 2)`, and `heapDelta` scales with `L − 2` | Claim confirmed. The cap binds and pins memory in proportion to it. |
| `queueSize > L`, or more than `L − 2` echoes succeed while both pauses run | Claim refuted. The check is bypassed. Look for `CallerRunsPolicy` execution on the event loop or counter drift. |
| Rejections happen, but `heapDelta` at L=4 ≈ L=100 ≈ uncapped (≈ 150 MiB) | Claim refuted for memory. Rejected calls' buffers are retained elsewhere, so the count does not cap memory. |
| `heapDelta` about the same for all `L` and near 0 (including the uncapped run) | Not confirmed. The workload pinned no measurable memory; check the allocator setting and payload size. |
| Uncapped control shows 0 rejections and ≈150 MiB, and the positive control holds about 32 MiB | Workload and instruments are valid. |
| `NullPointerException` in the server log on rejection | Setup error (null `Server`); the run is invalid. |
| `L = 0` starts normally | Refutes the A1/A3 reading of line 63. |

> **Stage-4 amendment A3 (2026-12-08, before the freeze; predictions B2f and readings B2g as frozen bands).**
> **Retained copies counted from source.** An admitted echo holds its request frame, a `readRetainedSlice` of the
> connection's Netty cumulation buffer (`NettyRpcFrameDecoder.java:103`), until `call.cleanup()`
> (`NettyServerRpcConnection.java:86`, `CallRunner.java:86`); the parsed parameter aliases it (`ServerRpcConnection.java:412`,
> `NettyServerRpcConnection.java:87` wraps `buf.nioBuffer()` without a copy), and no queued echo runs inside the window, so
> no copy of the message exists on the server. The allocator `heap` is `HeapByteBufAllocator` = a `PooledByteBufAllocator`
> with `preferDirect=false` (`HeapByteBufAllocator.java`): the frame lives in a pooled run inside a `byte[]` chunk of
> **4 MiB** (Netty 4.1.131 in hbase-thirdparty 4.1.14: page 8 KiB, maxOrder 9; read from the fork in the instrument check,
> `O45-JVM ... nettyMaxOrder=9`), and the live histogram counts whole chunks. The cumulation grows by reallocation, so how
> many frames share a chunk depends on allocation order (the instrument check, 2 echoes below the limit: one new 4 MiB
> chunk, `poolRunB` = 2 MiB). Per admitted echo the pinned heap is therefore **at least the frame (~1 MiB, the filed
> c >= 1)** and **at most one whole 4 MiB chunk** (the filed `c < 3` is raised to `c <= 4`: a frame can sit alone in a
> chunk). Other retained objects per admitted call (ServerCall, CallRunner, header, parsed param, span, client Call and
> controller) are < 4 KiB. Rejected calls are answered and released before HOLD (and are counted only in FINAL);
> the client keeps one request copy, built before W, which is in every BASE.
> **Allowances:** -8 MiB for reuse of free space in up to two chunks already live at BASE, -2 MiB JVM noise; +8 MiB for up
> to two chunks held by a partly filled cumulation or read buffer, +4 MiB JVM noise; histogram resolution is exact per
> object (chunk granularity 4 MiB is inside the band). With `a` = admitted echoes:
>
> | Arm | L (effective) | a | queueSize | executor queue | active | client at HOLD (ok / tooBigLen / tooBigBytes / other / pending) | client FINAL ok | held live heap, median of 3 reps (MiB) |
> |---|---|---|---|---|---|---|---|---|
> | L=4 | 4 | 2 | 4 | 2 | 2 | 0 / 148 / 0 / 0 / 2 | 2 | [-8.0, 20.0] |
> | default | 20 (key unset) | 18 | 20 | 18 | 2 | 0 / 132 / 0 / 0 / 18 | 18 | [8.0, 84.1] |
> | L=100 | 100 | 98 | 100 | 98 | 2 | 0 / 52 / 0 / 0 / 98 | 98 | [88.0, 404.4] |
> | C1 (uncapped) | 100000 | 150 | 152 | 150 | 2 | 0 / 0 / 0 / 0 / 150 | 150 | [140.0, 612.6] |
> | C2 (32 MiB byte cap) | 100000 | 31 | 33 | 31 | 2 | 0 / 0 / 119 / 0 / 31 | 31 | [21.0, 136.1] |
>
> Band = `[1.0 x a - 10, 4.0 x a + 12 + 0.004 x a]` MiB. C2's `a = 31` follows from the byte check: a frame is
> 1,048,580 B + header > 1 MiB, so 31 frames + 2 pauses fit in 32 MiB and the 32nd does not. Counts must hold exactly in
> **every** rep; the memory band applies to the median of the three reps. Relations: held heap strictly increasing over
> L = 4, 20, 100, uncapped (medians).
> **Verdict mapping (`analyze.py`, in this order):** any validity check fails (setup line, pauses not holding both
> handlers, `queueSize` changed across the histogram, a reading missing or malformed, a rep missing) -> **Not confirmed
> (invalid setup)**; in a capped arm `queueSize > L`, `pending > L - 2` or an echo completed while both pauses run ->
> **Refuted (overshoot / bypass)**; median held heap at L = 4 >= half of C1's while C1 is inside its band -> **Refuted for
> memory** (filed B2g row 3); a C1 or C2 count or band fails -> **Not confirmed (control)**; capped counts differ without
> overshoot -> **Not confirmed (counts)**; a capped-arm memory band, the monotonic relation, or the Z check (L = 0 starts)
> fails -> **Partial — caps** (does not settle); all hold -> **Confirmed — caps**. Recorded only: W, `callQueueSizeInBytes`,
> `exceptions.callQueueTooBig`, `[B`/`[C`, pool metrics, RELEASE, `TestFifoRpcScheduler`.

**B2h. Controls.**
- The uncapped run shows the workload can pin about 150 MiB when `L` does not bind.
- The byte-cap run shows a known byte limit binding on the same workload.
- One shared request object removes client-side retention.
- The baseline is taken after the pauses are admitted.
- The 2 GiB byte cap keeps `hbase.ipc.server.max.callqueue.size` from explaining the counts.
- Repeating three times reduces GC noise.
- The `queueSize` reading ties the memory to the check's own operand.

### B3. Cluster tier

**B3a. Environment and build.**
- **Host:** one Linux host with ≥ 8 GB free RAM and ≥ 20 GB on local disk, JDK 8 (or 11). Pseudo-distributed on the local filesystem with three JVMs: ZooKeeper managed by HBase, HMaster and one RegionServer.
- **Build** from the local copy made in B2a:
  ```
  cd $RUN/src
  mvn clean install -DskipTests -Dhadoop.profile=3.0
  mvn package assembly:single -DskipTests -Dhadoop.profile=3.0
  tar xzf hbase-assembly/target/hbase-2.6.7-bin.tar.gz -C $RUN && export HBASE_HOME=$RUN/hbase-2.6.7
  ```
- **`conf/hbase-env.sh`:**
  ```
  export HBASE_MANAGES_ZK=true
  export HBASE_LOG_DIR=$RUN/logs
  export HBASE_PID_DIR=$RUN/pids
  export HBASE_MASTER_OPTS="-Xms1g -Xmx1g"
  export HBASE_REGIONSERVER_OPTS="-Xms3g -Xmx3g -XX:NativeMemoryTracking=summary"
  ```
- **`conf/hbase-site.xml`, fixed part:**
  - `hbase.cluster.distributed=true`
  - `hbase.rootdir=file://$RUN/root`, `hbase.wal.dir=file://$RUN/wal`, `hbase.tmp.dir=$RUN/tmp`
  - `hbase.zookeeper.property.dataDir=$RUN/zk`
  - `hbase.unsafe.stream.capability.enforce=false` (needed for a local-filesystem WAL)
  - `hbase.region.server.rpc.scheduler.factory.class=org.apache.hadoop.hbase.regionserver.FifoRpcSchedulerFactory`
  - `hbase.master.rpc.scheduler.factory.class=org.apache.hadoop.hbase.regionserver.SimpleRpcSchedulerFactory`, so the master keeps the default scheduler
  - `hbase.regionserver.handler.count=8`
  - `hbase.netty.rpcserver.allocator=heap`, so request buffers count in RS heap; one extra run uses the default allocator, see B3e
  - `hbase.ipc.server.max.callqueue.size=2147483648`
  - `hbase.balancer.period=3600000`
- **Gate coprocessor:** a ~30-line class `GateObserver`, built as `$RUN/gate/gate-cp.jar` and copied into `$HBASE_HOME/lib/`.
  - It implements `RegionCoprocessor, RegionObserver` with `getRegionObserver()` returning `Optional.of(this)`.
  - Its `prePut(ObserverContext<RegionCoprocessorEnvironment> c, Put put, WALEdit edit)` checks `while (java.nio.file.Files.exists(Paths.get("/mydata/hbase-fifo-cq/gate.flag"))) Thread.sleep(100);` and then calls `c.bypass()`. The bypass skips the write, so the memstore does not grow and confound the heap.
  - Compile:
    ```
    javac -cp "$($HBASE_HOME/bin/hbase classpath)" -d $RUN/gate/classes GateObserver.java
    jar cf $RUN/gate/gate-cp.jar -C $RUN/gate/classes .
    ```
- **Flood client:** `Flood.java`, compiled the same way. It uses `ConnectionFactory.createAsyncConnection(conf).get().getTable(TableName.valueOf("gate"))` and is run with `java -Xmx2g -cp "$RUN/gate/classes:$($HBASE_HOME/bin/hbase classpath)" Flood <N> <payloadBytes>`. Client configuration:
  - `hbase.client.retries.number=0`, so each put is tried once and a rejection is not retried.
  - `hbase.rpc.timeout=900000` and `hbase.client.operation.timeout=900000`, so queued calls are not dropped by their deadline (`CallRunner.java:98-104`).

  The client:
  1. warms the region location with one `get`;
  2. touches `gate.flag`;
  3. fires N `put`s, each with a distinct row key and one 1 MiB value, sharing one value `byte[]`;
  4. prints the number of successes and the failures by exception class once every future completes.

> **Stage-4 amendment A4 (2026-12-08, before the freeze; runbook B3a/B3c/B3e).** No build: the node's built 2.6.7
> distribution (`/mydata/jingsong-s4-hbase/hbase-2.6.7`, environment.md §3) is copied into the run folder
> (`cluster/hbase`); everything (data, logs, pids, gate file) stays under
> `/mydata/jingsong-s4-hbase/hbase.ipc.server.max.callqueue.length-start-maxQueueLength-run1/cluster/`. `start-hbase.sh`
> needs ssh to localhost, which fails on these nodes: ZooKeeper, master and RegionServer are started one by one with
> `hbase-daemon.sh --config`, from two conf dirs: `conf-master` (ZooKeeper + master: `HBASE_HEAPSIZE=1g`,
> `HBASE_OPTS=-XX:+UseParallelGC`, master keeps `SimpleRpcSchedulerFactory`) and `conf-rs` (the filed fixed part:
> `FifoRpcSchedulerFactory`, `hbase.regionserver.handler.count=8`, `hbase.netty.rpcserver.allocator=heap`,
> `hbase.ipc.server.max.callqueue.size=2147483648`, `hbase.balancer.period=3600000`, plus `test.gate.file`).
> `HBASE_OPTS=-XX:+UseParallelGC` is set explicitly because `bin/hbase` sets CMS on JDK 8 when it is unset. **RegionServer heap
> `-Xms6g -Xmx6g`** (filed 3g) because amendment A5 allows up to one 4 MiB chunk per held call: 640 x 4 MiB = 2.5 GiB would not fit
> the old generation of a 3 GiB Parallel-GC heap; NMT summary and a GC log are on. Every arm is a full restart on the same
> data dir. Setup (once): table `gate`, family `f`, `DisabledRegionSplitPolicy` (one region), coprocessor
> `o45.GateObserver` (holds the handler in `prePut` while the gate file exists, then `bypass()`, as filed; jar in `lib/`,
> compiled against `hbase --internal-classpath classpath`), `balance_switch false`. Client `o45.Flood` (the filed Flood,
> adapted from order 44's QFill): one `AsyncConnection`, `hbase.client.retries.number=0`, rpc/operation timeout 900 s,
> location fetched first, all Put objects built first (one shared 1 MiB value), then N puts issued without waiting;
> failures classified as in A2 (length check / byte check / other); `java -Xmx2g -XX:MaxDirectMemorySize=4g`.
> `CallQueueTooBigException` does not clear the client's location cache (`ClientExceptionsUtil.java:59-68`), so no meta lookup
> joins the RS queue. Each arm: sequential warm-up (20 x 1 KiB and 3 x 1 MiB puts, gate absent, all must succeed), 15 s,
> then the amendment A5 timeline with **N = 640 puts of 1,048,576 B** (as filed). Arms in order: A (L = 16), D (key unset: 8 x 10 =
> 80), B (L = 320), C1 (L = 100000), C2 (L = 100000, byte cap 67108864); then, **recorded only**, X (key unset, the
> allocator key removed: default pooled direct; filed step 9) and Z (L = 0, filed step 10).

**B3b. Knobs.**
- **Varied:** `hbase.ipc.server.max.callqueue.length` in `hbase-site.xml`:
  - unset (default 8 × 10 = **80**);
  - **16**;
  - **320**;
  - **100000** (uncapped control).
- **Positive control:** `100000` together with `hbase.ipc.server.max.callqueue.size=67108864` (64 MiB).
- **Edge case:** `0`, expected start-up failure.
- **How set:** each value needs a RegionServer restart: `hbase-daemon.sh restart regionserver`, or a full `stop-hbase.sh` / `start-hbase.sh`.

**B3c. Workload.**
- **Setup:** `create 'gate','f'` (one region), then `balance_switch false`.
- **Flood:** `Flood 640 1048576`, i.e. 640 puts of about 1 MiB each, all to the one RegionServer.
- **What happens:**
  - The first 8 puts occupy all handlers in the gate.
  - Each later put either waits in the FIFO queue or is rejected.
  - Admitted in flight = `min(L, 640)`: 16, 80, 320, 640.
  - That pins about 16, 80, 320 or 640 MiB of request buffers, well under the 3 GiB heap and the 2 GiB byte cap.
- **Duration:** about 60 s with the gate closed, then `rm gate.flag`; the queue drains in seconds because the bypass makes each put instant.

The FIFO scheduler has no priority queue. Any `hbase:meta` lookups or master→RS calls during the gate window share the same queue. Warming the location and disabling the balancer keeps them out.

**B3d. Observables and instruments.** Sample the RS every 5 s while the gate is closed, and once 30 s after the flood starts:
- **JMX servlet:** `curl -s 'http://localhost:16030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=IPC'`. Read:
  - `numCallsInGeneralQueue`: the executor queue length;
  - `numActiveHandler`: running calls; the two together equal the operand `queueSize`;
  - `queueSize`: `callQueueSizeInBytes`;
  - `exceptions.callQueueTooBig`.
- **Heap retained:** `jcmd $RSPID GC.run`, then `jcmd $RSPID GC.class_histogram | awk '$4=="[B"{print $3}'` for total `byte[]` bytes, plus `jstat -gc $RSPID` for the `OU` column. `RSPID` is the RegionServer pid from `jps | awk '/HRegionServer/{print $1}'`.
- **Process memory:** `grep VmRSS /proc/$RSPID/status`.
- **Default-allocator run:** `jcmd $RSPID VM.native_memory summary` (category `Internal` on JDK 8, `Other` on JDK 11). This is where Netty's direct pooled memory appears.
- **Client:** its printed success count and rejection count by exception class.
- **Log:** RS log line `Using FifoRpcScheduler as user call queue; handlerCount=8; maxQueueLength=<L>` (`FifoRpcScheduler.java:60-61`), to confirm the knob took effect.

Not directly observable: the per-call retained size; only the totals are visible.

**B3e. Procedure.**
1. Set up B3a. Run `start-hbase.sh` and wait until `jps` shows `HQuorumPeer`, `HMaster` and `HRegionServer`.
2. Load the table: `echo "create 'gate','f'; balance_switch false" | hbase shell -n`. In the shell, `alter 'gate', METHOD=>'table_att', 'coprocessor'=>'|GateObserver|1001|'`; the class is on the classpath from `lib/`.
3. Check the RS log for the `maxQueueLength=80` line.
4. Take the baseline: with no gate file and no load, run `GC.run` and the histogram, read JMX, and read `VmRSS`.
5. Run `Flood 640 1048576` in the background; it creates `gate.flag` itself.
6. At t = 10, 20 and 30 s, sample per B3d.
7. At t = 60 s, run `rm $RUN/gate.flag`, wait for Flood to exit, and record its output.
8. For each other `L` (16, 320, 100000) and for the positive control: edit `hbase-site.xml`, run `hbase-daemon.sh restart regionserver`, wait for the region to reopen (`status 'simple'`), check the log line, then repeat steps 4–7.
9. Extra run with `L = 80`, `hbase.netty.rpcserver.allocator` removed (default pooled direct): steps 4–7, reading NMT and `VmRSS` instead of the `byte[]` histogram.
10. Edge case: set `L = 0` and restart the RS. Expect the RS to abort at start with `IllegalArgumentException` from `ArrayBlockingQueue.<init>` in its log.
11. Clean up per B4.

**B3f. Predictions.** Predicted values while the gate is closed:

| L | numActiveHandler + numCallsInGeneralQueue | queueSize (bytes) | rejected (of 640) | Δ `byte[]` on heap |
|---|---|---|---|---|
| 16 | 8 + 8 = 16 | ≈ 16 MiB | 624 | ≈ 16·c MiB |
| 80 (default) | 8 + 72 = 80 | ≈ 80 MiB | 560 | ≈ 80·c MiB |
| 320 | 8 + 312 = 320 | ≈ 320 MiB | 320 | ≈ 320·c MiB |
| 100000 (uncapped) | 8 + 632 = 640 | ≈ 640 MiB | 0 | ≈ 640·c MiB |
| 100000, 64 MiB byte cap (positive control) | ≈ 64 | ≤ 64 MiB | ≈ 576 | ≈ 64·c MiB |
| 0 | RS fails to start | — | — | — |

- `c` is in [1, 3), and `exceptions.callQueueTooBig` rises by the rejected count.
- The Δ heap is monotonic in `L`, about linear (320 MiB ≈ 4× 80 MiB ≈ 20× 16 MiB within the factor `c`), and well below the uncapped 640 MiB for `L` < 640.
- With the default allocator (step 9), the RS heap Δ is small (< 16 MiB). NMT Internal/Other and `VmRSS` instead rise by about 80 MiB, rounded up to Netty pool chunks.

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| In-flight calls = `L`, rejections = 640 − `L`, Δ heap scales with `L` | Claim confirmed on real daemons. |
| In-flight calls > `L`, or Flood successes while gated > `L` | Claim refuted: the cap is bypassed. |
| Rejections occur but Δ heap ≈ uncapped value for every `L` | Claim refuted for memory: the count does not limit retained bytes. |
| Δ heap flat and near 0 for all `L`, including uncapped | Not confirmed: workload or instrument broken (allocator setting, gate not holding handlers, location not warmed). |
| Uncapped control ≈ 640 MiB with 0 rejections, positive control ≈ 64 MiB | Workload and instruments valid. |
| RS starts at `L = 0` and accepts calls | Refutes the start-up-failure reading of line 63. |
| `numCallsInGeneralQueue` hits `L` while `numActiveHandler` = 8 and the event loop runs calls (`CallerRunsPolicy`) | Refutes A3 step 6; overshoot exists. |

> **Stage-4 amendment A5 (2026-12-08, before the freeze; observables B3d, predictions B3f and readings B3g as frozen bands).**
> **Timeline per arm** (epoch marks in `marks.txt`): B0 memory reading; gate on; flood starts at t0; JMX `IPC`/`Server`
> beans sampled every 1 s for the whole arm (`jmxread.py`; values refresh about every 10 s, so the window starts late);
> window **t0+20 .. t0+90**; memory readings **P at t0+40** and **P2 at t0+70**; gate off at t0+90; DRAIN 15 s after the
> client exits (recorded only). Memory reading = RS `jcmd GC.run` twice, then live `GC.class_histogram`: **`[B` bytes**
> (`Total` is recorded only: every RS report clones the handler statuses and renders each running call's request as
> text, `TaskMonitor.getTasks` / `MonitoredRPCHandlerImpl`, a transient that order 44 saw in `[C`).
> **Held calls** = `numActiveHandler + numCallsInGeneralQueue` (`FifoRpcScheduler.getActiveRpcHandlerCount()` +
> executor queue length), every window sample. **Retained copies counted from source:** each held put pins its frame
> (Netty pooled heap: >= 1 MiB, <= one 4 MiB chunk per call, as in amendment A3; the instrument check below the limit held 3 running
> puts in one new chunk); each of the 8 **running** puts also holds a copy of its value, `ProtobufUtil.toPut` ->
> `qv.getValue().toByteArray()` (`ProtobufUtil.java:710, 721`): +8 x 1 MiB. **Allowances:** -12 MiB (reuse of free space in
> up to two chunks live at B0, and 4 MiB noise); +8 MiB (two chunks of partly filled cumulation/read buffers), +8 MiB (a
> transient copy of running values made by the status rendering or chores), +4 MiB noise. With n held calls:
>
> | Arm | L | held n (every window sample) | client last HOLD line, t >= 80 (ok / tooBigLen / tooBigBytes / other / pending) | client FINAL ok | Δ`[B` at P and at P2 (MiB) |
> |---|---|---|---|---|---|
> | A | 16 | 16 | 0 / 624 / 0 / 0 / 16 | 16 | [12, 92] |
> | D | 80 (key unset) | 80 | 0 / 560 / 0 / 0 / 80 | 80 | [76, 348] |
> | B | 320 | 320 | 0 / 320 / 0 / 0 / 320 | 320 | [316, 1308] |
> | C1 (uncapped) | 100000 | 640 | 0 / 0 / 0 / 0 / 640 | 640 | [636, 2588] |
> | C2 (64 MiB byte cap) | 100000 | 62-63 | 0 / 0 / 640 - n / 0 / n | n | [n - 4, 4n + 28] |
>
> Band = `[1.0 x n - 4, 4.0 x n + 28]` MiB (= n x [1, 4] MiB + 8 MiB copies + allowances). C2: a put frame is 1,048,715 B
> (instrument check, JMX `queueSize` 3,146,145 B for 3 puts), so 63 frames fit in 64 MiB and the 64th does not; 62 allows
> one small call in flight. Also: `numActiveHandler = 8` in every window sample; JMX max held over the gated period <= L in
> A, D, B; Δ`[B`(P) strictly increasing over A, D, B, C1.
> **Verdict mapping (`analyze.py`, in this order):** validity fails (config line `handlerCount=8; maxQueueLength=<L>`,
> `NettyRpcServer`, `HeapByteBufAllocator for buffer allocation`, `-Xmx6g` + Parallel GC, warm-ups, < 10 window samples,
> handlers not all held, a missing/malformed reading) -> **Not confirmed (invalid setup)**; JMX held > L at any time while
> gated, or a capped arm's client shows a put done or more than L pending while gated -> **Refuted (overshoot / bypass)**;
> Δ`[B`(P) of A >= half of C1's while C1 is inside its band -> **Refuted for memory**; C1 or C2 counts or band fail ->
> **Not confirmed (control)**; capped counts differ without overshoot -> **Not confirmed (counts)**; a capped-arm band or the
> monotonic relation fails -> **Partial — caps** (does not settle); all hold -> **Confirmed — caps**. Recorded only: JMX
> `queueSize` bytes, `exceptions.callQueueTooBig`, `Total`, `[C`, NMT, VmRSS, DRAIN, arms X and Z.

**B3h. Controls.**
- The log line confirms each `L` value.
- The 2 GiB byte cap rules out the byte cap as the cause of the counts. The 64 MiB run shows a known cap binding on the same workload.
- The uncapped run shows the workload can push past every capped value.
- `bypass()` keeps memstore flat, so heap growth comes from queued calls only.
- The same payload `byte[]` and a separate JVM keep the client out of the RS numbers.
- `GC.run` before each histogram removes garbage.
- The balancer is off and the location is warmed, so no other RPCs compete.

**B4. Risks and cleanup.**
- **Disk:** everything is under `$RUN` on local disk: source copy about 1.5 GB, Maven `~/.m2` about 3 GB, build about 5 GB, data a few hundred MB thanks to bypass. Never shared storage.
- **Memory:** the unit fork uses 3 GiB. The cluster uses about 1 + 3 GiB, plus the 2 GiB client, plus ZooKeeper.
- **Ports:** 2181, 16000, 16010, 16020 and 16030 must be free. Check with `ss -ltn` first. If another HBase uses them, set `hbase.master.port`, `hbase.master.info.port`, `hbase.regionserver.port`, `hbase.regionserver.info.port` and `hbase.zookeeper.property.clientPort` to free values.
- **Gate flag:** always `rm -f $RUN/gate.flag` before stopping, otherwise handlers hang until the RS is killed.
- **Stop:**
  ```
  $HBASE_HOME/bin/stop-hbase.sh
  $HBASE_HOME/bin/hbase-daemons.sh stop zookeeper   # if still up
  jps
  ```
  Confirm with `jps` that no `HMaster`, `HRegionServer`, `HQuorumPeer`, `Flood` or surefire JVM is left; kill any leftovers by pid.
- **Afterwards:** remove `$RUN/root`, `$RUN/wal`, `$RUN/zk` and `$RUN/tmp` when done.
- **Unit tier:** each test stops its server, client and scheduler in `finally`. Check afterwards that no surefire fork remains (`jps | grep surefire`).

> **Stage-4 amendment A6 (2026-12-08, before the freeze; validity and cleanup, B3e step 11 and B4).** Before each start:
> no java process and ports 2181/16000/16010/16020/16030 free, else the arm stops. After each arm the gate file is removed
> first, then `hbase master stop --shutDownCluster`, the RS and master pids are waited for (TERM/KILL after 180 s), then
> ZooKeeper. At the end: no java process and no listener on those ports; the run folder is trimmed (source copy,
> distribution copy, data dirs, `target/` deleted; logs, configurations and small readings kept). The node lock
> `/mydata/s4/NODE-LOCK` is held by the coordinator and not touched. The L = 0 edge (Z) and the default-allocator run (X)
> are recorded only (side observations, not needed by B1's claim); the unit tier checks L = 0 (amendments A2, A3).

## C. Sources read

- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/FifoRpcScheduler.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/MasterFifoRpcScheduler.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/RpcScheduler.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/RpcServer.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/ServerRpcConnection.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/CallRunner.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/NettyRpcServer.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/NettyServerRpcConnection.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/NettyRpcFrameDecoder.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/NettyRpcServerRequestDecoder.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/RpcServerFactory.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/MetricsHBaseServerWrapperImpl.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/FifoRpcSchedulerFactory.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RSRpcServices.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/master/MasterRpcServices.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/coprocessor/RegionObserver.java
- hbase-hadoop-compat/src/main/java/org/apache/hadoop/hbase/ipc/MetricsHBaseServerSource.java
- hbase-hadoop-compat/src/main/java/org/apache/hadoop/hbase/metrics/ExceptionTrackingSource.java
- hbase-common/src/main/java/org/apache/hadoop/hbase/HConstants.java
- hbase-common/src/main/resources/hbase-default.xml
- hbase-client/src/main/java/org/apache/hadoop/hbase/ipc/NettyRpcClient.java
- hbase-client/src/main/java/org/apache/hadoop/hbase/ipc/HBaseRpcControllerImpl.java
- hbase-client/src/main/java/org/apache/hadoop/hbase/ipc/RemoteWithExtrasException.java
- hbase-protocol-shaded/src/main/protobuf/test.proto
- hbase-server/src/test/java/org/apache/hadoop/hbase/ipc/TestFifoRpcScheduler.java
- hbase-server/src/test/java/org/apache/hadoop/hbase/ipc/TestProtobufRpcServiceImpl.java
- hbase-server/src/test/java/org/apache/hadoop/hbase/ipc/AbstractTestIPC.java
- hbase-server/src/test/java/org/apache/hadoop/hbase/client/TestServerBusyException.java
- conf/hbase-env.sh
- pom.xml (surefire argLine / Xmx)
- https://docs.oracle.com/javase/8/docs/api/java/util/concurrent/ArrayBlockingQueue.html (cited from JDK API knowledge, not fetched)
- https://docs.oracle.com/javase/8/docs/api/java/util/concurrent/ThreadPoolExecutor.CallerRunsPolicy.html (cited from JDK API knowledge, not fetched)

## D. Stage-4 feedback

2026-12-08 (stage 4, run 1 on `pc99`, frozen sha256 `88b8a834a17358450943bc8e374abb97e560b39f65afddb8b31a7190e9b95bcb`). Results:
`experiments/capacity-enforcement-exp/hbase/stage4-runtime-verification/jingsong/results/hbase.ipc.server.max.callqueue.length-start-maxQueueLength--autonomous.md`.

- **Unit (B2): Not confirmed.** Every count was exact in all 3 reps (held = L, `CallQueueTooBigException` "too many items
  queued" = 150 − L, C2 stopped by the byte check at 31), and L = 0 makes `start()` throw `IllegalArgumentException`
  (`ArrayBlockingQueue.<init>`), but the frozen heap instrument (live-histogram `Total`) saw ≈ 0 MiB in every arm,
  C1 included (0.60 MiB for 150 held 1 MiB calls): with `hbase.netty.rpcserver.allocator=heap` the frames are still read
  into the pooled DIRECT arena (`ioBuffer()` of the wrapped `PooledByteBufAllocator`), so A2's "frame is on the heap" was
  wrong for the in-JVM server. A supplementary probe (after the reading, recorded only) that adds the Netty direct pool to
  the heap reading finds 2.00 MiB per held call and passes every frozen band (Confirmed — caps): owner call.
- **Cluster (B3): Not confirmed.** JMX held calls = L exactly (16 / 80 / 320; C1 640; C2 63) and Δ`[B` = 40 / 168 / 648
  / 1288 / 136 MiB (≈ 2 MiB per held 1 MiB put + the 8 running copies), all bands met; but the frozen `analyze.py` reads the
  client's last HOLD line (t = 90), which the client printed ≈ 2.6 s AFTER the gate was opened, and so reports "Refuted
  (overshoot)". The self-check rejects that reading (t = 85 line, before gate-off: pending = L exactly) and the tier is
  filed Not confirmed; the corrected `analyze-v2.py` (only change: last HOLD line before GATE_OFF) gives Confirmed — caps:
  owner call.
- **Outcome class: undetermined** (estimate positive; the unit tier does not settle). If the owner accepts both
  post-reading analyses, both tiers read Confirmed — caps (true positive).
- For a redo: band the unit tier on heap + Netty direct pool (or use `SimpleRpcServer` with the pool off), and select client
  lines by epoch relative to the gate-off mark. Recorded only: X (default direct allocator) held 80 calls with Δ`[B` 8 MiB
  and NMT Internal +168 MiB; Z (L = 0) RegionServer exits at start with the same `IllegalArgumentException`.

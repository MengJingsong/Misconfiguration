# hbase.ipc.server.max.callqueue.length — verification solution  <!-- file: cases/hbase.ipc.server.max.callqueue.length-start-rsRsreportMaxQueueLength--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | [`MasterFifoRpcScheduler.java:79`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/MasterFifoRpcScheduler.java#L79) in `MasterFifoRpcScheduler.start()`: `new ArrayBlockingQueue<>(rsRsreportMaxQueueLength)`, the work queue of the RegionServerReport executor. This line is a capacity bound, not an `if`. The admission `if` that goes with it is [`FifoRpcScheduler.java:103`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/FifoRpcScheduler.java#L103) in `executeRpcCall` (inherited), `if (maxQueueLength > 0 && queued >= maxQueueLength)`. Name parts: function = `start` (the method enclosing the given line), operand = `rsRsreportMaxQueueLength`. |
| Pinned source | `rel/2.6.7` |
| Session / date | autonomous agent, 2026-12-07 |
| Estimate | `positive`. When the master uses `MasterFifoRpcSchedulerFactory`, the key caps how many RegionServerReport calls the master can hold queued. It does this through the queue capacity at line 79, or through the count check at `FifoRpcScheduler.java:103`, whichever binds first. Each queued call pins its whole request frame until it runs, so the queue's retained heap is about (cap × request size), and it stops growing at the cap. The cap counts calls, not bytes; bytes are capped separately by `hbase.ipc.server.max.callqueue.size`. |
| Ground | — |

## A. Constraint trace

**A1. The constraint.**
- Name: `hbase.ipc.server.max.callqueue.length` (configuration key).
- Declared as `RpcScheduler.IPC_SERVER_MAX_CALLQUEUE_LENGTH` at [`RpcScheduler.java:32-33`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/RpcScheduler.java#L32-L33). It has **no entry** in `hbase-common/src/main/resources/hbase-default.xml`; grep for `max.callqueue` finds 0 matches. So the Java fallback always applies when the key is unset.
- Unit: number of calls (a count).
- Read at `MasterFifoRpcScheduler.java:62-63` into `rsRsreportMaxQueueLength`, the RSReport queue capacity. The fallback is `rsReportHandlerCount * RpcServer.DEFAULT_MAX_CALLQUEUE_LENGTH_PER_HANDLER`, with `DEFAULT_MAX_CALLQUEUE_LENGTH_PER_HANDLER = 10` at `RpcServer.java:114`.
- The same key is also read at `FifoRpcScheduler.java:49-50` into `maxQueueLength`, with fallback `callHandlerCount * 10`. That field is the general queue's capacity (`MasterFifoRpcScheduler.java:74`) **and** the limit used by the admission check for *both* executors (`FifoRpcScheduler.java:103`).
- Other sources that set the default: handler counts from `MasterFifoRpcSchedulerFactory.java:37-42`:
  - total = `hbase.regionserver.handler.count`, default 30 (`HConstants.java:1153-1154`; `hbase-default.xml:199-200`, same value);
  - `rsReportHandlerCount = max(1, hbase.master.server.report.handler.count (default total/2))`;
  - `callHandlerCount = max(1, total − rsReportHandlerCount)`.
  - Defaults: 15/15, so both fallbacks are 150.
- Where it is set: `hbase-site.xml` of the HMaster. Read once, in the scheduler constructor, into `final` fields. `FifoRpcScheduler` is not a `ConfigurationObserver` (`RpcServer.java:321-325` only forwards to schedulers that are one), so `update_config` has no effect. **A master restart is needed.**
- Reader: HMaster only. And only when `hbase.master.rpc.scheduler.factory.class` (`RSRpcServices.java:302-303`, read at `MasterRpcServices.java:429-436`) is `org.apache.hadoop.hbase.regionserver.MasterFifoRpcSchedulerFactory`. The master's default is `SimpleRpcSchedulerFactory`, where the same key feeds `RpcExecutor` instead; that is out of scope here.

**A2. What it caps.**
- The number of RegionServerReport RPC calls that the HMaster holds admitted but not finished.
- Each one is a `CallRunner` → `ServerCall` holding:
  - the request frame `ByteBuf` (released only at `call.cleanup()`; `NettyServerRpcConnection.java:86`, `CallRunner.java:154`);
  - the parsed `RegionServerReportRequest`. Its bytes and strings alias the frame, because `ServerRpcConnection.java:412` enables aliasing.
- Resource: HMaster heap, or netty direct memory with the default pooled allocator (`NettyRpcServer.java:290-316`). It is heap when `hbase.netty.rpcserver.allocator=heap`.
- Quantities compared:
  - at line 79: `ArrayBlockingQueue.count` (waiting tasks) against capacity `rsRsreportMaxQueueLength`;
  - at `FifoRpcScheduler.java:103`: `rsReportQueueSize`, an AtomicInteger of admitted-not-finished RSReport tasks (waiting + running + caller-run), against `maxQueueLength`.

**A3. Mechanism.**
1. Netty event-loop thread: `NettyRpcServerRequestDecoder.channelRead0` → `NettyServerRpcConnection.process` → `ServerRpcConnection.processRequest`.
   - The byte check at `ServerRpcConnection.java:581-591` (`hbase.ipc.server.max.callqueue.size`, default 1 GiB, `RpcServer.java:152-153, 285-286`) runs first.
   - The param is parsed, a `ServerCall` is created, and `new CallRunner(...)` adds `call.getSize()` to `callQueueSizeInBytes` (`CallRunner.java:63-71`).
   - Then `scheduler.dispatch(...)` is called (`ServerRpcConnection.java:656`).
2. `MasterFifoRpcScheduler.dispatch` (`MasterFifoRpcScheduler.java:92-99`): if the method name equals `"RegionServerReport"`, it calls `executeRpcCall(rsReportExecutor, rsReportQueueSize, task)`.
3. `FifoRpcScheduler.executeRpcCall` (`FifoRpcScheduler.java:99-118`): `queued = queueSize.getAndIncrement()`. **The if statement:** [`FifoRpcScheduler.java:103`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/FifoRpcScheduler.java#L103).
   - If `queued >= maxQueueLength`: the counter is decremented and `false` is returned. The caller subtracts the bytes, sets `CallQueueTooBigException` "too many items queued ?" and sends it (`ServerRpcConnection.java:659-666`). The frame is released when the response is sent. Nothing is retained.
   - Else: `executor.execute(wrapper)`. The wrapper decrements the counter after `task.run()` (`:108-115`).
   - Note: `maxQueueLength` is the **general** queue's value. `rsRsreportMaxQueueLength` is never used in this check.
4. `ThreadPoolExecutor.execute` on `rsReportExecutor`, built at [`MasterFifoRpcScheduler.java:78-82`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/MasterFifoRpcScheduler.java#L78-L82): core = max = `rsReportHandlerCount`, with [`ArrayBlockingQueue<>(rsRsreportMaxQueueLength)`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/MasterFifoRpcScheduler.java#L79) and `CallerRunsPolicy`.
   - While pool size < core, a new handler thread starts and runs the task.
   - Otherwise the task is offered to the queue.
   - If the queue is full (count == `rsRsreportMaxQueueLength`), `CallerRunsPolicy` runs the task **inline on the netty event-loop thread**. The call is not dropped and not retained; it is executed synchronously. Its wrapper then decrements the counter. That event loop stops reading sockets meanwhile, which is back-pressure through TCP, not heap.
5. So the number of RSReport calls retained in the master is at most `min(maxQueueLength, H_rs + rsRsreportMaxQueueLength)` (+ ≤1 per event-loop thread running inline):
   - **Key set to L:** both limits are L. The check at :103 binds at L admitted. The queue (capacity L) never overflows, so retained = L.
   - **Key unset, H_rs = H_call (default 15/15):** both limits are 150. Same as above with L = 150.
   - **Key unset, H_rs < H_call:** line 79 binds. Retained = H_rs + 10·H_rs. Overflow runs inline and is never rejected, because the counter sticks at H_rs+10·H_rs < 10·H_call.
   - **Key unset, H_rs > H_call:** :103 binds at 10·H_call, below the RSReport queue's own capacity.
6. Bypasses and overshoot:
   - The count cap is not a byte cap. Per-call size is bounded only by `hbase.ipc.max.request.size` (default 256 MB), and the total by `hbase.ipc.server.max.callqueue.size` (1 GiB, over all queues).
   - A queued call whose client has timed out stays queued until a handler picks it up. A deadline check exists only at run (`CallRunner.java:98-104`).
   - Before dispatch, every frame is already fully read into memory (comment at `ServerRpcConnection.java:579-580`).
   - In the real cluster, an RS sends one blocking report at a time (`HRegionServer.tryRegionServerReport`), so normally retained ≤ number of RSs plus timed-out leftovers.

**A4. Other consumers.**
- The general executor of the same scheduler (all other master RPCs, same key).
- Netty cumulation buffers in `NettyRpcFrameDecoder` (`readRetainedSlice` at `NettyRpcFrameDecoder.java:103`, which can pin a cumulation buffer shared by several frames).
- Response buffers.
- `ServerManager` state of real RSs (`onlineServers` `ServerMetrics`).
- All other master heap: procedures, meta cache, the `AssignmentManager`.
- None of these is controlled by this key.

**A5. Evidence beyond the source.**
- HBASE-20965 introduced `MasterFifoRpcScheduler` (separate RSReport handlers); HBASE-21019 is a follow-up (job stealing): https://issues.apache.org/jira/browse/HBASE-21019 (found via web search; the search summary named HBASE-20965 as the origin).
- Javadoc: https://hbase.apache.org/devapidocs/org/apache/hadoop/hbase/ipc/MasterFifoRpcScheduler.html.
- Existing test `hbase-server/src/test/java/org/apache/hadoop/hbase/ipc/TestMasterFifoRpcScheduler.java:81-121`. It uses `(conf, 2, 1)`, i.e. `maxQueueLength=20` and RSReport queue capacity 10, and only checks the bookkeeping identity, not the cap.
- Note: the class javadoc (`MasterFifoRpcScheduler.java:37-38`) tells users to set the factory key to the *scheduler* class. `RSRpcServices.java:1262` calls `asSubclass(RpcSchedulerFactory.class)`, so that value fails at master start. Use `org.apache.hadoop.hbase.regionserver.MasterFifoRpcSchedulerFactory`, as the test does (`TestMasterFifoRpcScheduler.java:61-62`).

## B. Verification solution

**B1. Claim under test.**
- With `MasterFifoRpcSchedulerFactory`, the number of RegionServerReport calls the HMaster holds queued (and their payload heap) rises with offered load only up to `min(maxQueueLength, H_rs + rsRsreportMaxQueueLength)`, then stays flat. Both limits come from `hbase.ipc.server.max.callqueue.length` when it is set (equal to L), and from 10 × handler counts when it is unset.
- Beyond the cap, calls are rejected with `CallQueueTooBigException` (the :103 limit binds) or run inline (the line-79 limit binds).
- The claim is wrong if:
  - the retained count or heap keeps growing with offered calls past that value; or
  - it is fixed at a value that does not follow L.

### B2. Unit tier

**B2a. Environment and build.**
- JDK 8, Maven ≥ 3.5, on a local copy of the tag (`rsync -a ~/hbase-2.6.7/ /local/o47-src/`; never build in the shared tree).
- Build: `cd /local/o47-src && mvn -pl hbase-server -am install -DskipTests -Dhadoop.profile=3.0`.
- New test file `hbase-server/src/test/java/org/apache/hadoop/hbase/ipc/TestMasterFifoRsReportQueueCap.java`:
  - package `org.apache.hadoop.hbase.ipc`, so it can use the package-private `CallRunner(RpcServerInterface, RpcCall)` constructor and the protected `RpcServer.getStatus()`;
  - JUnit 5, `@Tag(RPCTests.TAG) @Tag(SmallTests.TAG)`, the same as `TestFifoRpcScheduler`.
- Run: `mvn -pl hbase-server test -Dtest=TestMasterFifoRsReportQueueCap -Dhadoop.profile=3.0`.
- JVM: surefire's default `-Xms1000m -Xmx2200m` (root `pom.xml:728-729, 739-743`) is enough; the largest case retains 100 MiB.

> **A1 (2026-12-08, stage-4 audit, before any reading) — environment and procedure.** No `install` (the node's full build already put every `2.6.7` module in
> `~/.m2`; a case copy never installs). The source copy is made with the stage-4 `copy-source.sh` into the run folder
> on the node's local disk, and the test runs online: `mvn -B -pl hbase-server test -Dtest=TestMasterFifoRsReportQueueCap
> -Dhadoop.profile=3.0 -DfailIfNoTests=false` (no `-DargLine`, so the module's `-Xmx2200m -Xms1000m`, Parallel GC on JDK 8, apply;
> the test prints its own heap and GC). All arms run inside one `@Test`, in the fixed order W, U0, U1, U2, U3, U4, U5; the
> B2f check is made for every arm after the last one (one `O47U-CHECK` line per arm), so a miss in one arm does not skip
> the others; the test fails if any band misses. Harness: `harness/TestMasterFifoRsReportQueueCap.java`, `harness/unit-run.sh`.


**B2b. Knobs.**
- Constructor arguments `(conf, callHandlerCount, rsReportHandlerCount)` and `conf.setInt("hbase.ipc.server.max.callqueue.length", L)` on a fresh `HBaseConfiguration.create()` per case.
- Cases (N = 100 dispatched RSReport tasks each):

| Case | key | H_call | H_rs | maxQueueLength | rsRsreportMaxQueueLength | Purpose |
|---|---|---|---|---|---|---|
| U0 | unset | 3 | 1 | 30 | 10 | line-79 operand binds (overflow inline) |
| U1 | 20 | 3 | 1 | 20 | 20 | key binds via :103 |
| U2 | 50 | 3 | 1 | 50 | 50 | slope |
| U3 | 80 | 3 | 1 | 80 | 80 | slope |
| U4 | 200 | 3 | 1 | 200 | 200 | control: cap above load, all N retained |
| U5 | unset | 1 | 3 | 10 | 30 | :103 binds with the general limit, not the RSReport operand |

**B2c. Workload.**
- `PayloadTask extends CallRunner`, built with `super(null, null)`. A null server skips `addCallSize`.
- Fields: `byte[] payload = new byte[1 << 20]` (1 MiB, filled with `Arrays.fill` so it is not lazily zeroed), a shared `CountDownLatch gate`, and a shared `AtomicInteger inlineRuns`.
- `run()`:
  - if the current thread name starts with `MasterFifoRpcScheduler.RSReport.handler-pool`, it calls `gate.await()` (handler stalled);
  - else it does `inlineRuns.incrementAndGet()` and returns (caller-run).
- Scheduler subclass `TestSched extends MasterFifoRpcScheduler` overrides `getCallMethod` to return `"RegionServerReport"`, the same technique as `TestMasterFifoRpcScheduler.java:143-161`.
- Loop i = 1..N:
  1. create the task;
  2. register a `WeakReference` to its payload in a list;
  3. `boolean ok = sched.dispatch(task)`; count `accepted` and `rejected`;
  4. drop the task reference.
- Arithmetic: N = 100 ≥ every cap except U4 (200), so every case except U4 passes its cap; U4 retains all 100 (100 MiB).

**B2d. Observables and instruments.**
- `dispatch` return values: accepted and rejected counts.
- `rsReportQueueSize`: private, read by reflection (`MasterFifoRpcScheduler.class.getDeclaredField("rsReportQueueSize")`). This is the :103 operand.
- `rsReportExecutor.getQueue().size()` by reflection. This is the line-79 occupancy.
- `inlineRuns`.
- **Retained payload count:** run `System.gc()` three times with 200 ms sleeps, then count the `WeakReference`s not cleared.
- **Retained heap:** `MemoryMXBean.getHeapMemoryUsage().getUsed()` after the same GC, minus a baseline taken the same way before the loop.
- Log one line per case: `case, accepted, rejected, counter, abqSize, inlineRuns, retainedPayloads, heapDeltaMiB`.
- Cannot observe directly: anything from the real RPC server (frames, netty); that is covered in B3.

> **A2 (2026-12-08, stage-4 audit, before any reading) — heap instrument and retained copies.** "Heap Δ" is the change of the **`[B` bytes of the live class
> histogram** (`DiagnosticCommand.gcClassHistogram`, called in-process after `System.runFinalization()` + `System.gc()`
> twice; the histogram itself forces a full GC and is TLAB-free), loaded minus baseline. `MemoryMXBean` used and the
> histogram Total are **recorded only** (a reading of `MemoryMXBean` after `System.gc()` counts the reading thread's fresh
> TLAB/eden and missed a frozen band by 13 MiB in order 26). Retained copies per retained task, from source: one
> `byte[1 MiB]` payload (1,048,592 B with its 16-B header); `CallRunner(null, null)` adds no call size (`CallRunner.java:63-71`);
> the `FifoCallRunner` wrapper (`FifoRpcScheduler.java:107-114`), the `ThreadPoolExecutor` worker and the queue slot hold
> no `byte[]`. Band per arm: **`[B` Δ = retained × 1,048,592 B ± 3 MiB**; the ±3 MiB allows for other `byte[]` churn in the
> test JVM (logging buffers, the per-thread `MonitoredRPCHandler` that `RpcServer.getStatus()` creates, `RpcServer.java:857-866`)
> and is below 3 units of the 1 MiB-per-call slope, so it cannot hide a wrong cap. `retainedAfterRelease = 0` is banded;
> the `[B` value after release is recorded only.


**B2e. Procedure.** For each case, in its own `@Test`:
1. Create a conf and set the key if needed; `sched = new TestSched(conf, Hc, Hr)`; `sched.start()`.
2. Baseline GC and heap.
3. Dispatch the loop; then sleep 500 ms.
4. GC; read all observables; log.
5. `gate.countDown()`; wait until `rsReportQueueSize` is 0 (poll up to 10 s); GC; record `retainedAfterRelease` (expect 0).
6. `sched.stop()`.
- Assert the predictions in B2f, so the test fails loudly on a mismatch, and also print them.

> **A3 (2026-12-08, stage-4 audit, before any reading) — warm-up and frame hygiene.** Before U0 the test runs a **discarded warm-up arm W** (key unset, H_call = 3,
> H_rs = 1, N = 15: 11 retained, 4 inline), so the one-time allocations of a fresh JVM (class loading, the test thread's
> `MonitoredRPCHandler`, logging) precede every baseline (lesson of order 7). Each task is created, registered and
> dispatched inside a helper method, so no task reference stays in the test method's frame (the last dispatched task
> would otherwise stay reachable and add one to `retained`). The handler-held count (`held`) is recorded only.


**B2f. Predictions.** "retained" = handler-held + queued.

| Case | accepted | rejected | counter | abqSize | inlineRuns | retained payloads | heap Δ |
|---|---|---|---|---|---|---|---|
| U0 | 100 | 0 | 11 | 10 | 89 | 11 | ≈ 11 MiB (±3) |
| U1 | 20 | 80 | 20 | 19 | 0 | 20 | ≈ 20 MiB |
| U2 | 50 | 50 | 50 | 49 | 0 | 50 | ≈ 50 MiB |
| U3 | 80 | 20 | 80 | 79 | 0 | 80 | ≈ 80 MiB |
| U4 | 100 | 0 | 100 | 99 | 0 | 100 | ≈ 100 MiB |
| U5 | 10 | 90 | 10 | 7 | 0 | 10 | ≈ 10 MiB |

- U5: three handler threads hold three tasks.
- Across U1–U3, retained = L exactly (slope 1 call / unit of L, about 1 MiB per unit of heap).
- After release, retained = 0 in every case.

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| U1–U3 retained = L, rejected = N − L, heap Δ ≈ L MiB | claim confirmed: the key caps retained RSReport calls and their heap |
| U0 retained 11 with 89 inline, 0 rejected | line-79 capacity (`rsRsreportMaxQueueLength`) is the binding cap when the key is unset and H_rs < H_call; overflow is executed, not held |
| U5 retained 10 (not 33) | the reject check uses the general `maxQueueLength` for the RSReport executor; the RSReport operand is not what binds |
| Retained > cap in any case (e.g. U1 retained 100) | claim wrong: no cap on retention |
| U1–U3 retained equal to each other regardless of L | the key does not set the cap (claim wrong) |
| U4 retained < 100 | some other limit binds; instrument or setup problem; not confirmed |
| Heap Δ ≪ retained × 1 MiB while weak-ref count matches | heap instrument broken (GC not run); use the weak-ref count |
| *(A4 (2026-12-08, stage-4 audit, before any reading))* All count bands hold but a `[B` Δ band misses | **Partial** (instrument): does not settle the tier |
| *(A4)* Any arm missing from the output | **Not confirmed** |

> **A4 (2026-12-08, stage-4 audit, before any reading) — conclusions rows.** The row "Heap Δ ≪ retained × 1 MiB … use the weak-ref count" no longer applies (A2: the
> `[B` histogram forces its own full GC); a `[B` miss with matching counts is Partial (row above). **Confirmed — caps**
> needs every B2f band of U0–U5 to hold (counts exact, `[B` Δ within ±3 MiB, `retainedAfterRelease` = 0); Refuted needs the
> retained count above the cap (U1 > 20, U2 > 50, U3 > 80) or equal across U1–U3; U4 < 100 is Not confirmed. The verdict is
> computed by `harness/analyze.py unit` from the `O47U arm=` lines.


**B2h. Controls.**
- U4: the same workload with the cap above the load, so the instrument can see 100 retained payloads.
- `retainedAfterRelease = 0` shows retention was the queue's, not a leak in the test.
- Thread-name check in `run()` separates handler runs from caller-runs.
- Fresh scheduler per case.
- The baseline taken after GC removes the test's own allocations.

### B3. Cluster tier

**B3a. Environment and build.**
- One Linux host, ≥ 6 GB free RAM, ≥ 10 GB free local disk. JDK 8 to build and run.
- Build in the local copy:
  1. `mvn clean install -DskipTests -Dhadoop.profile=3.0`
  2. `mvn package assembly:single -DskipTests -Dhadoop.profile=3.0`
  3. Unpack `hbase-assembly/target/hbase-2.6.7-bin.tar.gz` to `$RUN/hbase` (`RUN=/local/o47-run` on local disk).
- Pseudo-distributed on the local filesystem: HMaster, one HRegionServer, and HBase-managed ZooKeeper, as separate JVMs.
- `conf/hbase-env.sh`:
  ```
  export HBASE_MANAGES_ZK=true
  export HBASE_LOG_DIR=$RUN/logs
  export HBASE_PID_DIR=$RUN/pids
  export HBASE_MASTER_OPTS="-Xms2g -Xmx2g -XX:+UseG1GC -agentlib:jdwp=transport=dt_socket,server=y,suspend=n,address=127.0.0.1:5005"
  export HBASE_REGIONSERVER_OPTS="-Xms1g -Xmx1g"
  ```
- `conf/hbase-site.xml` (all cases):
  - `hbase.cluster.distributed=true`
  - `hbase.rootdir=file://$RUN/root`
  - `hbase.wal.dir=file://$RUN/wal`
  - `hbase.tmp.dir=$RUN/tmp`
  - `hbase.zookeeper.property.dataDir=$RUN/zk`
  - `hbase.unsafe.stream.capability.enforce=false`
  - `hbase.master.rpc.scheduler.factory.class=org.apache.hadoop.hbase.regionserver.MasterFifoRpcSchedulerFactory`
  - `hbase.regionserver.handler.count=4`
  - `hbase.master.server.report.handler.count=1` (so H_rs=1, H_call=3)
  - `hbase.netty.rpcserver.allocator=heap` (request frames on heap, so heap measures them)
  - `hbase.regionserver.msginterval=600000`: the real RS reports about once per 10 min, so it contributes ≤ 1 call to the queue during a window.
  - plus the per-case key in B3b.
- Flood client `RsReportFlood.java`:
  - Compile with `javac -cp "$($RUN/hbase/bin/hbase classpath)" -d $RUN/client RsReportFlood.java`.
  - Run with `HBASE_CLASSPATH=$RUN/client $RUN/hbase/bin/hbase RsReportFlood <N> <S> <timeoutMs>`.
  - Logic:
    - `ConnectionFactory.createConnection(conf)`; `admin.getClusterMetrics()` gives the master `ServerName`, the clusterId, and the one live RS `ServerName`.
    - Build one shared `RegionServerReportRequest`:
      - `server` = the RS's host and port with **startCode 1**. `ServerManager.checkAndRecordNewServer` (`ServerManager.java:363-371`) then rejects it with `YouAreDeadException` (`:310-314`), with no master state change.
      - `load` = `ServerLoad` with one `Coprocessor{name = S × 'x'}`.
    - `RpcClientFactory.createClient(conf, clusterId).createBlockingRpcChannel(master, User.getCurrent(), timeoutMs)`, then `RegionServerStatusProtos.RegionServerStatusService.newBlockingStub(ch)`.
    - N threads each call `stub.regionServerReport(new HBaseRpcControllerImpl(), req)` once.
    - Classify each outcome by the exception text: `CallQueueTooBigException` → rejected; `YouAreDeadException` → answered; anything else → other. Calls still blocked count as pending.
    - Print `t, rejected, answered, other, pending` every second.

> **A5 (2026-12-08, stage-4 audit, before any reading) — environment.** No build: the node's distribution `/mydata/jingsong-s4-hbase/hbase-2.6.7` (full build of
> 2026-12-07, `-Dhadoop.profile=3.0`) is copied into the run folder `$RUN/cluster/hbase`; one conf dir is rewritten per arm
> (the keys above plus `hbase.zookeeper.quorum=localhost`). `start-hbase.sh`/`stop-hbase.sh` need ssh to localhost, which
> fails on these nodes, so ZooKeeper, master and RegionServer start with `bin/hbase-daemon.sh --config <conf> start …` and stop
> with `bin/hbase --config <conf> master stop --shutDownCluster` and `hbase-daemon.sh stop zookeeper`, waiting on each
> JVM's pid. `hbase-env.sh`: `HBASE_OPTS="-XX:+UseG1GC"` is set explicitly (with `HBASE_OPTS` unset, `bin/hbase:158-170`
> adds CMS on JDK 8, which conflicts with G1); `HBASE_MASTER_OPTS="-Xms2g -Xmx2g -XX:+UseG1GC -javaagent:<byteman>=script:hold.btm"`
> plus a GC log, without the JDWP agent (A6); `HBASE_REGIONSERVER_OPTS="-Xms1g -Xmx1g"`, `HBASE_ZOOKEEPER_OPTS="-Xmx512m"`;
> `HBASE_CLASSPATH` = the `o47.Hold` jar. Data dirs are fresh for every arm. Harness: `harness/cluster-run.sh`.
>
> **A7 (2026-12-08, stage-4 audit, before any reading) — flood client.** `RsReportFlood` is compiled against `bin/hbase --internal-classpath classpath` (the default
> `hbase classpath` is the shaded client and lacks `RpcClientFactory` and the shaded protobuf classes) and run with plain
> `java -Xmx2g -XX:MaxDirectMemorySize=2g` on the conf dir + log4j jars + that classpath. It asks the master only for
> `LIVE_SERVERS, MASTER, CLUSTER_ID`, releases its N threads together with a start barrier, and classifies each outcome as
> `rejCount` (`CallQueueTooBigException` "too many items queued ?"), `rejBytes` (`CallQueueTooBigException` "…max.callqueue.size
> too small?"), `rejOther`, `answered` (`YouAreDeadException`), `ok` (no exception) or `other`; `pending` = started − finished.
> Its classifier has a `--selftest` on six known texts. Each arm first runs a **discarded warm-up** flood of 3 × 1 MiB with the
> hold off (all 3 must be answered), so the master's RSReport handler thread, the connection path and the YouAreDead path
> exist before the baseline.
>
> **A9 (2026-12-08, stage-4 audit, before any reading), from the pre-freeze instrument check — `hbase.regionserver.msginterval=150000` instead of 600000.** Since
> HBASE-25032 the master places regions only on servers that have sent at least one `regionServerReport`
> (`ServerManager.createDestinationServersList`, `ServerManager.java:1017-1026`), and the RegionServer sends its first report
> one `msginterval` after registering (`HRegionServer.java:1172-1175`). With 600 s the master could not assign `hbase:meta`
> and did not finish initializing ("No servers available; cannot place 1 unassigned regions", instcheck attempt 1, no claim
> reading). With 150 s the first real report arrives before initialization ends and the next one ≥ 150 s later, after each
> arm's held window (≈ 90 s after initialization). The ±1 allowance for a real report in B3f stays; the number of held
> calls is recorded from the hold log.


**B3b. Knobs.** Set in `hbase-site.xml`; a master restart is needed for every change (`bin/stop-hbase.sh && bin/start-hbase.sh`).

| Case | `hbase.ipc.server.max.callqueue.length` | other | maxQueueLength | rsRsreportMaxQueueLength |
|---|---|---|---|---|
| C0 | unset | — | 30 | 10 |
| C1 | 20 | — | 20 | 20 |
| C2 | 80 | — | 80 | 80 |
| C3 | 160 | — | 160 | 160 |
| P1 | 1000 | — | 1000 | 1000 |
| P2 | 1000 | `hbase.ipc.server.max.callqueue.size=67108864` | 1000 | 1000 |

- C1–C3 give the slope.
- C0 shows the line-79 operand binding.
- P1 is the positive control: the cap is above the load, so heap moves to N·S.
- P2 is a known byte cap binding.

**B3c. Workload.**
- N = 300 concurrent RegionServerReport calls, S = 1,048,576 bytes each (frame ≈ 1 MiB + < 200 B).
- Arithmetic: 300 > 160, so every case except P1 reaches its cap. P1 holds 300 MiB, under the 1 GiB byte cap and the 2 GiB heap. P2's byte cap of 64 MiB is reached at ≈ 63 calls.
- The handler is stalled by JDWP-suspending the single `MasterFifoRpcScheduler.RSReport.handler-pool-0` thread while it is idle (parked in `ArrayBlockingQueue.take`, holding no lock).
- Client timeout: 300,000 ms. Each window lasts < 3 min.

> **A6 (2026-12-08, stage-4 audit, before any reading) — how the handler is stalled.** The JDWP suspend of the idle `RSReport.handler-pool-0` thread is replaced by a
> **Byteman flag-file hold**: rule `hold.btm` at entry of `MasterRpcServices.regionServerReport` calls `o47.Hold.hold(flag)`,
> which sleeps (100 ms steps) only on a thread named `MasterFifoRpcScheduler.RSReport.handler-pool-*` and only while the flag
> file exists; removing the flag releases it. Reason, from source: a thread suspended while parked in
> `ArrayBlockingQueue.take` is moved to the queue lock's wait queue by the first `offer`'s signal; it can never take the lock,
> and any other thread that has to queue for that `ReentrantLock` (the event loop in `offer`, the metrics thread in
> `getGeneralQueueLength` → `ABQ.size()`, `MasterFifoRpcScheduler.java:102-104`) parks behind it for good (lesson of orders
> 34–41: never JDWP-suspend a thread parked on a j.u.c. `Condition`). A sleeping handler holds no lock. Effect on the design:
> the handler now takes the **first** flood call and holds it, as the unit tier's gated handler does, so the retained count is
> 1 held + queued (B3f as amended by A8). Calls run inline by `CallerRunsPolicy` on a netty event-loop thread are never held.
> Steps 4, 5 and 9 of B3e become: check the `O47 HOLD first-call` line after the warm-up; `touch $RUN/cluster/hold.flag` before
> the flood; `rm` it to release. The JDWP port 5005 is not opened.


**B3d. Observables and instruments.**
- Master JMX: `curl -s 'http://localhost:16010/jmx?qry=Hadoop:service=HBase,name=Master,sub=IPC'`
  - `numCallsInGeneralQueue` = general queue + RSReport queue (`MasterFifoRpcScheduler.java:102-104`);
  - `queueSize` = `callQueueSizeInBytes`;
  - `exceptions.callQueueTooBig`.
- Master live heap: `jcmd $MPID GC.class_histogram | tail -1`. This forces a full GC; the total is live bytes. Also read the `[B` row.
- `jstat -gc $MPID 1000` for context.
- Client counters.
- Sampling: three samples 5 s apart at each phase; use the median.
- Master log line `Using MasterFifoRpcScheduler ... maxQueueLength=..., rsReportMaxQueueLength=...` (`MasterFifoRpcScheduler.java:68-72`) confirms the operands.
- Cannot observe directly: per-call retained bytes. They are inferred as Δheap / retained count.

**B3e. Procedure.** Per case:
1. Check that ports 2181, 16000, 16010, 16020, 16030 and 5005 are free (`ss -ltn`). Write the configuration; `rm -rf $RUN/{root,wal,tmp,zk}`; `bin/start-hbase.sh`.
2. Wait for the master to be initialized: `echo status | bin/hbase shell -n` shows 1 live server.
3. Get the PID: `MPID=$(jps | awk '/HMaster/{print $1}')`. Grep the master log for the "Using MasterFifoRpcScheduler" line and record both operands.
4. `jstack $MPID | grep -A3 RSReport.handler-pool-0` must show WAITING in `ArrayBlockingQueue.take`.
   - If the thread is absent, run `RsReportFlood 1 1024 60000` once to create it (expect 1 answered).
5. In a separate terminal: `jdb -connect com.sun.jdi.SocketAttach:hostname=127.0.0.1,port=5005`, then `threads`, then `suspend <id of RSReport.handler-pool-0>`. Keep jdb attached; detaching resumes threads.
6. Baseline: JMX and `GC.class_histogram`, ×3.
7. Start `RsReportFlood 300 1048576 300000` in the background. Wait until `pending` is unchanged for 10 s.
8. Loaded sample: JMX, histogram ×3, and the client counters.
9. In jdb: `resume <id>`. Wait for the client to finish (pending = 0); then the after-sample ×3.
10. `bin/stop-hbase.sh`. Check that `jps` shows no HMaster, HRegionServer or HQuorumPeer. Quit jdb.

**B3f. Predictions.** Each value allows +1 for a possible real-RS report.

| Case | queued (`numCallsInGeneralQueue`) | rejected | answered while stalled | `queueSize` | Δ live heap (loaded − baseline) |
|---|---|---|---|---|---|
| C0 | 10 | 0 | 290 | ≈ 10 MiB | 10–25 MiB |
| C1 | 20 | 280 | 0 | ≈ 20 MiB | 20–45 MiB |
| C2 | 80 | 220 | 0 | ≈ 80 MiB | 80–180 MiB |
| C3 | 160 | 140 | 0 | ≈ 160 MiB | 160–360 MiB |
| P1 | 300 | 0 | 0 | ≈ 300 MiB | 300–660 MiB |
| P2 | ≈ 63 | ≈ 237 (message "…max.callqueue.size too small?") | 0 | ≤ 64 MiB | 63–140 MiB |

- The Δ range is 1–2.2 × S per call, because of netty cumulation slices.
- Across C1–C3 the queued count equals L, and Δheap is linear in L with the same per-call slope as P1.
- After resume, every remaining call is answered (`YouAreDeadException`), queued = 0, `queueSize` ≈ 0, and heap returns to the baseline within ±15 MiB.

> **A8 (2026-12-08, stage-4 audit, before any reading) — predictions, instruments and bands as run (they replace the table above where they differ).**
> *Corrections from source.* (i) With A6 the handler holds one call, so the retained count k = min(maxQueueLength,
> 1 + rsRsreportMaxQueueLength) (the same formula as B1 with H_rs = 1). (ii) `numCallsInGeneralQueue` is
> `getGeneralQueueLength()` = the two `ArrayBlockingQueue` sizes (`MasterFifoRpcScheduler.java:102-104`); it does not count the
> call in the handler, so it reads k − 1. (iii) P2: the byte check admits a call while (size + `callQueueSizeInBytes`) ≤ 64 MiB
> (`ServerRpcConnection.java:581-591`); with per-call size 1 MiB + δ (0 < δ ≤ 16 KiB) exactly 63 are admitted (1 held + 62 queued).
>
> | Arm | key | k retained | pending (held window) | rejected (type) | answered while held | qmax = max `numCallsInGeneralQueue` |
> |---|---|---|---|---|---|---|
> | C0 | unset (30 / 10) | 11 | 11 | 0 | 289 (inline) | 10 |
> | C1 | 20 | 20 | 20 | 280 (count) | 0 | 19 |
> | C2 | 80 | 80 | 80 | 220 (count) | 0 | 79 |
> | C3 | 160 | 160 | 160 | 140 (count) | 0 | 159 |
> | P1 | 1000 | 300 | 300 | 0 | 0 | 299 |
> | P2 | 1000 + 64 MiB byte cap | 63 | 63 | 237 (bytes: "…max.callqueue.size too small?") | 0 | 62 |
>
> *Allowance for a real RegionServer report* (as filed, "+1"): pending ∈ [k − 1, k], rejected ∈ [r, r + 1], answered ∈ [a − 1, a];
> `other` = `ok` = 0 while held. qmax is exact (a real report would sit in the same queue).
> *Memory reading.* The live heap is read as the **`[B` bytes of `jcmd <master> GC.class_histogram`** (after `GC.run` twice),
> median of three readings at each phase: baseline B1–B3 (after the warm-up), loaded L1–L3 (5 s apart, once all 300 calls are
> started and `pending` has been unchanged for 10 s), after A1–A3 (10 s after the client exits). Total is recorded only.
> Retained copies per held call, from source: the frame is a retained slice of the decoder's cumulation buffer
> (`NettyRpcFrameDecoder.java:103`), whose capacity is the next power of two above the bytes cumulated (≈ 2 MiB for a 1 MiB frame);
> the parsed request aliases it (`ServerRpcConnection.java:405-417`: array-backed `CodedInputStream` with aliasing, so the
> Coprocessor name is a `ByteString` over the frame); nothing converts it before the hold point (`ServerMetricsBuilder.toServerMetrics`
> runs after it). The master never runs the RegionServer report loop (`HMaster.waitForMasterActive`, `HMaster.java:714-722`), so the
> task-monitor text copy of order 44 does not occur. With `allocator=heap` the buffers come from `HeapByteBufAllocator`, a
> `PooledByteBufAllocator(preferDirect=false)` (`HeapByteBufAllocator.java:33-49`), so `[B` moves in pool-chunk units: **band
> Δ`[B` ∈ [1.0 × k × S − 12 MiB, 2.2 × k × S + 12 MiB]**; the 12 MiB allowance covers a partly used chunk at baseline and at
> load (2 × 4 MiB) plus 4 MiB of other `[B` noise in a live master (the instcheck's spread of three baselines is recorded in results §1).
> *Slope:* the least-squares slope of Δ`[B` on k over C1, C2, C3, P1 must be in [1.0, 2.2] MiB per call (R² recorded only).
> *After release:* client FINAL pending 0, rejected + answered = 300, other = ok = 0; the last JMX sample (after A3) reads
> `numCallsInGeneralQueue` = 0 and `queueSize` = 0 (A10).
> *Recorded only:* Δ`[B` after release (A10), `queueSize` while held, histogram Total, `callQueueTooBig`, the hold-log lines, R².
>
> **A10 (2026-12-08, stage-4 audit, from the pre-freeze instrument check, before any reading) — after-release check.** The
> filed check "heap returns to the baseline within ±15 MiB" is replaced by the queue check above, and Δ`[B` after release
> is recorded only: the frames come from a *pooled* heap allocator (A8), which keeps freed chunks (instcheck I1: +8.0 MiB
> after 3 held calls were released and stayed so for 30 s, while the queue and `queueSize` read 0), so the after-release
> heap measures the pool's retention policy, not the queue. The queue check still shows that the held calls were released.
> Every band is computed by `harness/analyze.py cluster` (tested on known-answer inputs and on the instcheck output before the freeze).


**B3g. Readings.**

| Observation | Meaning |
|---|---|
| C1–C3 queued = L, rejected = 300 − L, Δheap ∝ L, P1 = 300 | confirmed: the key caps retained RSReport calls and their heap |
| C0 queued 10, 290 answered inline, 0 rejected | the line-79 capacity binds at defaults with uneven handler split; overflow is run on the event loop, not held |
| Queued or Δheap in C1–C3 ≈ the P1 value (300) | claim wrong: the key does not cap retention |
| Queued the same for C1, C2 and C3 | claim wrong: the cap does not follow L |
| P1 queued < 300 or Δheap flat | positive control failed (stall not effective, client not concurrent); not confirmed |
| Answered > 0 in C1–C3 while stalled | handler not actually suspended; repeat |
| P2 not ≈ 63 | byte instrument doubtful; recheck `queueSize` |
| *(A8 (2026-12-08, stage-4 audit, before any reading))* All B3f bands (A8) hold, C1–C3 pending = L and Δ`[B` ∝ k with slope in [1.0, 2.2] MiB/call, P1 = 300 | **Confirmed — caps** (replaces the first row's "queued = L": the queue reads L − 1, A8 ii) |
| *(A8)* C1, C2 or C3 pending ≥ 270 | **Refuted** (the key does not cap retention) |
| *(A8)* Not refuted, control and hold effective, but some A8 band misses or reads NA | **Partial**: does not settle the tier |
| *(A8)* C0 retained 11 with 289 answered inline | the line-79 capacity binds at defaults with H_rs < H_call (A8 table) |


**B3h. Controls.**
- P1 (no binding count cap) shows the same workload does move heap.
- P2 shows another, known cap binding with the same instrument.
- The after-resume sample shows the heap was held by the queue.
- The spoofed ServerName prevents master state changes (rejected in `ServerManager.regionServerReport`, `ServerManager.java:296-315`).
- `msginterval` keeps the real RS out of the window.
- The heap allocator keeps frames out of direct memory, where they would be invisible to the histogram.
- The log line confirms which operand values were in effect.

**B4. Risks and cleanup.**
- Unit tier: build only in the local copy. The test stops its scheduler; its handler threads are daemon threads.
- Cluster tier: all data and logs go under `$RUN` on local disk (< 1 GB used).
- The master heap is 2 GiB and the RS heap 1 GiB.
- The JDWP port is bound to 127.0.0.1 only. Never leave a thread suspended: always `resume` before quitting jdb. If jdb dies, the JVM resumes the threads on disconnect.
- Stop with `bin/stop-hbase.sh`. If any process remains, `bin/hbase-daemon.sh stop master|regionserver|zookeeper`, then check `jps`.
- Kill any leftover `RsReportFlood` JVM.
- `rm -rf $RUN` when done.
- Do not use the class name from the javadoc as the factory value; the master would fail to start (A5).

## C. Sources read

- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/MasterFifoRpcScheduler.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/FifoRpcScheduler.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/RpcScheduler.java (lines 30-40)
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/RpcServer.java (105-160, 275-295, 321-325, 645-660, 857-867)
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/ServerRpcConnection.java (405-415, 520-680)
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/CallRunner.java (55-240)
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/NettyServerRpcConnection.java (78-110)
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/NettyRpcServer.java (grep: allocator)
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/NettyRpcFrameDecoder.java (grep)
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/RpcServerFactory.java (grep)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MasterFifoRpcSchedulerFactory.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/FifoRpcSchedulerFactory.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RSRpcServices.java (290-330, 1258-1268)
- hbase-server/src/main/java/org/apache/hadoop/hbase/master/MasterRpcServices.java (415-451, 557-585)
- hbase-server/src/main/java/org/apache/hadoop/hbase/master/ServerManager.java (287-318, 363-390, 444-464)
- hbase-server/src/test/java/org/apache/hadoop/hbase/ipc/TestMasterFifoRpcScheduler.java
- hbase-server/src/test/java/org/apache/hadoop/hbase/ipc/TestFifoRpcScheduler.java (imports, tags)
- hbase-common/src/main/java/org/apache/hadoop/hbase/HConstants.java (grep)
- hbase-common/src/main/resources/hbase-default.xml (grep: handler.count, callqueue, msginterval)
- hbase-common/src/main/java/org/apache/hadoop/hbase/io/ByteBuffAllocator.java (grep)
- hbase-hadoop-compat/src/main/java/org/apache/hadoop/hbase/ipc/MetricsHBaseServerSource.java (grep)
- hbase-hadoop-compat/src/main/java/org/apache/hadoop/hbase/metrics/ExceptionTrackingSource.java (grep)
- hbase-protocol-shaded/src/main/protobuf/RegionServerStatus.proto, ClusterStatus.proto, HBase.proto (grep)
- hbase-client/src/main/java/org/apache/hadoop/hbase/ipc/{RpcClientFactory,RpcClient,HBaseRpcControllerImpl}.java, ClusterMetrics.java, client/Connection.java (grep)
- conf/hbase-env.sh (grep); pom.xml (grep: surefire)
- https://issues.apache.org/jira/browse/HBASE-21019 (via web search summary)
- https://hbase.apache.org/devapidocs/org/apache/hadoop/hbase/ipc/MasterFifoRpcScheduler.html (via web search summary)

## D. Stage-4 feedback

**2026-12-08 — stage 4 run 1 (autonomous file), node `pc75`.** Results:
[`../../../stage4-runtime-verification/jingsong/results/hbase.ipc.server.max.callqueue.length-start-rsRsreportMaxQueueLength--autonomous.md`](../../../stage4-runtime-verification/jingsong/results/hbase.ipc.server.max.callqueue.length-start-rsRsreportMaxQueueLength--autonomous.md).
Amendments A1–A10 (2026-12-08, all before any reading); frozen sha256 `3f7c2e5b516d4c2a39e6e2aab6217087a475c60ad0babc606800b2b418f82f9b`.

- **Unit (B2): Confirmed — caps.** Retained RSReport tasks 20 / 50 / 80 at L = 20 / 50 / 80 (100 offered, 80 / 50 / 20
  rejected), 100 at L = 200; live `[B` + exactly 1,048,592 B per retained 1 MiB task; U0 (key unset, H 3/1): 11 retained,
  89 run inline, 0 rejected; U5 (H 1/3): 10 retained (the general `maxQueueLength` binds), all as B2f.
- **Cluster (B3, as amended A5–A10): Confirmed — caps.** Real HMaster, 300 concurrent 1 MiB `regionServerReport` calls with
  the RSReport handler held: held calls 20 / 80 / 160 at L = 20 / 80 / 160 (280 / 220 / 140 rejected "too many items queued ?"),
  300 at L = 1000 (control), 63 under a 64 MiB byte cap (237 rejected "max.callqueue.size too small?"), 11 at defaults with
  289 answered inline (C0); live master `[B` +44 / +164 / +324 / +600 MiB, 1.9855 MiB per held call (R² 0.99998).
- **Effect:** caps. **Outcome class: true positive** (estimate positive).
- Notes for stage 3: (1) with the key set, the cap that binds is the general `maxQueueLength` check at `FifoRpcScheduler.java:103`
  (L admitted = 1 running + L − 1 queued); the entry operand `rsRsreportMaxQueueLength` (line 79) binds only with the key unset and
  H_rs < H_call, as A3 step 5 says. (2) `numCallsInGeneralQueue` excludes the running call (reads k − 1). (3) With
  `allocator=heap` each held 1 MiB report pins a 2 MiB pooled heap buffer (power-of-two cumulation), and the pool keeps freed
  chunks after release. (4) A long `hbase.regionserver.msginterval` delays master initialization by one interval (HBASE-25032:
  no region placement before a server's first report) — the filed 600 s value could not run (A9).

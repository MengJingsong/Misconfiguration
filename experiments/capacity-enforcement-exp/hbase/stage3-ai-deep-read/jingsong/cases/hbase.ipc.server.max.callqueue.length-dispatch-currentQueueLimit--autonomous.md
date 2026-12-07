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

none yet

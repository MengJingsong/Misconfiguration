# DEFAULT_CALL_QUEUE_SIZE_HARD_LIMIT — verification solution  <!-- file: cases/DEFAULT_CALL_QUEUE_SIZE_HARD_LIMIT-resizeQueues-queueHardLimit--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | given target [`RpcExecutor.java:59`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/RpcExecutor.java#L59) is the constant's declaration, not an if statement. Main enforcement point chosen: the if in `resizeQueues`, [`RpcExecutor.java:463`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/RpcExecutor.java#L463) (`if (newQueueLimit > queueHardLimit)`), plus the queue-capacity check `queueHardLimit` feeds into (`LinkedBlockingQueue.offer`, reached from [`BalancedQueueRpcExecutor.java:62`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/BalancedQueueRpcExecutor.java#L62)) |
| Pinned source | `rel/2.6.7` |
| Session / date | autonomous agent, 2026-12-07 |
| Estimate | `positive` (conditional). `queueHardLimit = max(softLimit, 250)` is the fixed capacity of every call queue and the ceiling the soft limit can be raised to online, and every queued `CallRunner` holds its whole request buffer. So when the soft limit is raised online the constant caps the queued calls, and the request memory they hold, at 250 per queue (250 × call size). With default settings the soft limit (100 per queue) binds first. The constant can only raise the cap above the soft limit, never lower it. Bytes are also capped separately by `hbase.ipc.server.max.callqueue.size`. |
| Ground | — |

Parts of the file name: constraint `DEFAULT_CALL_QUEUE_SIZE_HARD_LIMIT`, function `resizeQueues` (I chose it as the main enforcement point because the target line is not inside any method), operand `queueHardLimit`.

## A. Constraint trace

**A1. The constraint.**
- Name: `DEFAULT_CALL_QUEUE_SIZE_HARD_LIMIT` (the `org.apache.hadoop.hbase.ipc.RpcExecutor` field).
- Kind: a hard-coded constant, `protected static final int`. It is a compile-time constant, so the compiler inlines it into every user.
- Declared at [`RpcExecutor.java:59`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/RpcExecutor.java#L59), value `250`.
- Unit: a count of calls (`CallRunner` objects) per call queue.
- Default: 250. It has no `hbase-default.xml` entry and no configuration key, so it cannot be set: changing it means editing the source and rebuilding.
- How it is used: in the `RpcExecutor` constructor it is combined with the per-executor soft limit `maxQueueLength`, giving `queueHardLimit = Math.max(maxQueueLength, DEFAULT_CALL_QUEUE_SIZE_HARD_LIMIT)` (`RpcExecutor.java:169`).
- Where `maxQueueLength` comes from, the other source of the derived limit and the one a user tunes:
  - For the general (default) executor it is `hbase.ipc.server.max.callqueue.length`. The key is declared at `RpcScheduler.java:32-33` and read at `SimpleRpcScheduler.java:70-71` with default `-1`. The key has no `hbase-default.xml` entry.
  - For the priority / meta executors it is `hbase.ipc.server.priority.max.callqueue.length`, for replication `hbase.ipc.server.replication.max.callqueue.length`, and for bulk load `hbase.ipc.server.bulkload.max.callqueue.length` (`RpcScheduler.java:34-39`, `SimpleRpcScheduler.java:72-78`).
  - When the key is unset (`-1`), `maxQueueLength = (handlerCount / numCallQueues) * DEFAULT_MAX_CALLQUEUE_LENGTH_PER_HANDLER` (10, `RpcServer.java:114`), at `RpcExecutor.java:164-167`.
  - With default settings (`hbase.regionserver.handler.count` = 30, `hbase-default.xml:199-200`; `hbase.ipc.server.callqueue.handler.factor` = 0.1, `hbase-default.xml:208-209`, `RpcExecutor.java:60`) that gives 3 queues, 10 handlers per queue, soft limit 100 and `queueHardLimit = max(100, 250) = 250`.
- Who reads it: every `RpcExecutor` built by `SimpleRpcScheduler`, which is the default scheduler of the RegionServer (`RSRpcServices.java:1341-1342`). The HMaster uses the same `RpcServer` stack.
- Restart rule: `queueHardLimit` is `final` and fixed at construction (`RpcExecutor.java:114`). Raising it beyond 250 therefore needs a daemon restart with a larger `max.callqueue.length`. The soft limit can be changed online (`update_config` / `update_all_config`), but only up to `queueHardLimit` (A3).

**A2. What it caps.**
- The resource: the number of RPC calls that can wait in one call queue of an RpcExecutor. This is the capacity of the `BlockingQueue<CallRunner>`.
- Why it matters for memory: each queued `CallRunner` holds a `ServerCall`, and the `ServerCall` holds the parsed request param and the cell block. These point into the request frame `ByteBuf`, which stays retained until the call is cleaned up (`NettyServerRpcConnection.java:86-87`: `callCleanup = () -> buf.release()`). That frame is Netty pooled direct memory by default (`NettyRpcServer.java:291-315`), or heap memory with `hbase.netty.rpcserver.allocator=heap`.
- So the memory held by queued requests is bounded by about `numCallQueues × queueHardLimit × call size`.
- HBase tracks these bytes itself: `callQueueSizeInBytes` is incremented when a `CallRunner` is created (`CallRunner.java:63-70`) and decremented when the call ends. It is exposed as the JMX metric `queueSize`.
- The quantities the code compares:
  - At the chosen if: the requested new soft limit `newQueueLimit` against `queueHardLimit` (`RpcExecutor.java:462-463`).
  - At enqueue: `queue.size()` against `currentQueueLimit` (`BalancedQueueRpcExecutor.java:59`), then against the queue's capacity, which equals `queueHardLimit`, inside `offer` (`BalancedQueueRpcExecutor.java:62`; queue built with `new Object[]{ queueHardLimit }` → `LinkedBlockingQueue(int capacity)` at `RpcExecutor.java:199-200, 240-243`).

**A3. Mechanism.**
1. Construction. `currentQueueLimit = maxQueueLength` (soft limit) and `queueHardLimit = Math.max(maxQueueLength, DEFAULT_CALL_QUEUE_SIZE_HARD_LIMIT)` (`RpcExecutor.java:168-169`). `queueHardLimit` becomes the capacity of every queue for every queue type:
   - FIFO `LinkedBlockingQueue` (`:197-200`)
   - deadline `BoundedPriorityBlockingQueue`, which pre-allocates an `Object[capacity]` and refuses in `offer` when `remainingCapacity()==0` (`:171-175`; `BoundedPriorityBlockingQueue.java:50-52, 148-161`)
   - CoDel `LinkedBlockingDeque(capacity)` (`:176-185`; `AdaptiveLifoCoDelCallQueue.java:73-76`)
   - pluggable: passed as the first constructor argument; whether it is honoured depends on the plugged class (`:186-196`)

   The queues are created in `initializeQueues` (`:240-243`), called from `BalancedQueueRpcExecutor.java:50` and `RWQueueRpcExecutor.java:100`.
2. Enqueue. `ServerRpcConnection.processRequest` first checks the byte budget: `totalRequestSize + callQueueSizeInBytes > maxQueueSizeInBytes` (`ServerRpcConnection.java:581-590`). It then builds the call and calls `scheduler.dispatch(new CallRunner(...))` (`:653-656`). The path from there:
   - `FastPathBalancedQueueRpcExecutor.dispatch` gives the call directly to an idle handler if there is one (`FastPathBalancedQueueRpcExecutor.java:66-74`). Otherwise it goes to `BalancedQueueRpcExecutor.dispatch`.
   - That method rejects when `queue.size() >= currentQueueLimit` (`BalancedQueueRpcExecutor.java:59-60`), else calls `queue.offer` (`:62`). `offer` returns false at capacity (`queueHardLimit`).
   - `RWQueueRpcExecutor.dispatchTo` does the same (`RWQueueRpcExecutor.java:152-156`).
   - On `false`, the server subtracts the call's bytes and replies `CallQueueTooBigException` with "Call queue is full on …, too many items queued ?" (`ServerRpcConnection.java:659-666`), and the metric `exceptions.callQueueTooBig` goes up.
3. Online resize (the chosen if). The trigger path is `update_config`, then `HRegionServer.updateConfiguration` (`HRegionServer.java:3948-3955`), then `RSRpcServices.onConfigurationChange` (`RSRpcServices.java:1346-1351`), then `RpcServer.onConfigurationChange` (`RpcServer.java:321-325`), then `SimpleRpcScheduler.onConfigurationChange` (`SimpleRpcScheduler.java:149-162`), then `RpcExecutor.resizeQueues` (`RpcExecutor.java:450-471`). In `resizeQueues`:
   - `newQueueLimit = conf.getInt(configKey, currentQueueLimit)`.
   - [`if (newQueueLimit > queueHardLimit)`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/RpcExecutor.java#L463) → WARN "Requested soft limit {} exceeds queue hard limit/capacity {}. A region server restart is required to grow the underlying queue." Then `newQueueLimit = currentQueueLimit`, so the whole request is **rejected, not clamped**: the soft limit keeps its old value.
   - Otherwise the new soft limit takes effect for the next `dispatch`.

   So with defaults an operator can raise the soft limit online from 100 up to exactly 250 per queue. Any value of 251 or more leaves it unchanged.
4. Outcomes at the limit:
   - A call that finds its queue at the soft limit, or at capacity, is refused right away with `CallQueueTooBigException`. The client retries with backoff.
   - The call's request bytes were already read and allocated before the refusal (the comment at `ServerRpcConnection.java:578-580` says so). That memory is released when the error response is sent.
5. Bypasses and overshoot:
   - (a) Calls handed to idle fast-path handlers and calls being executed are not in the queue. On top of `numQueues × queueLength` up to `handlerCount` calls can be held (30 by default).
   - (b) The soft check and `offer` are not atomic. Concurrent reader threads can push a queue past `currentQueueLimit` (comment at `BalancedQueueRpcExecutor.java:58`), but never past `queueHardLimit`, because `offer` is bounded. When soft equals hard the overshoot is 0.
   - (c) A pluggable queue class may ignore the capacity argument.
   - (d) `FifoRpcScheduler` / `MasterFifoRpcScheduler` use a `ThreadPoolExecutor` with their own bound (`FifoRpcScheduler.java:50`, `MasterFifoRpcScheduler.java:63`) and never reach this code.
   - (e) If `max.callqueue.length` is set above 250 at startup, the constant has no effect: `queueHardLimit` equals the soft limit.
   - (f) The bound is on the number of calls, not bytes. Bytes depend on call size and are capped separately (A4).

**A4. Other consumers.**
- Bytes of all queued and running calls are capped by `hbase.ipc.server.max.callqueue.size` (default 1 GiB, `RpcServer.java:152-153, 285-286`), checked at `ServerRpcConnection.java:581-590`. For calls larger than about 1 GiB / (3 × 250) ≈ 1.4 MiB under default queue settings, this byte cap binds before the count cap.
- A single request is capped by `hbase.ipc.max.request.size` (`RpcServer.java:196`, 256 MiB).
- The other executors (priority, meta, replication, bulk load) have their own queues and their own `queueHardLimit`. The same constant applies to each.
- Netty-level memory: the pooled allocator's arenas, cumulation buffers (a retained slice keeps its whole cumulation buffer alive, `NettyRpcFrameDecoder.java:103`), and outbound buffers (`nettyTotalPendingOutboundBytes`).
- Memstore, block cache, and the response buffers of calls already running.

**A5. Evidence beyond the source.**
- `hbase-server/src/test/java/org/apache/hadoop/hbase/ipc/TestRpcExecutor.java:53-110` asserts `hard = max(soft, DEFAULT_CALL_QUEUE_SIZE_HARD_LIMIT)` using `remainingCapacity()+size()`.
- `TestRWQueueRpcExecutor.java:80` does the same for the read/write executor.
- `RELEASENOTES.md:188-190`, [HBASE-29141](https://issues.apache.org/jira/browse/HBASE-29141) "Calculate default maxQueueLength call queues correctly": the default call-queue length is now about 10 × handlers. This is the soft-limit default that the hard limit sits above.
- I did not identify the JIRA that introduced the 250 hard limit. It is not needed for the design.

## B. Verification solution

**B1. Claim under test.** For a RegionServer call queue built with soft limit `s ≤ 250`:
- The number of calls held in the queue never exceeds `queueHardLimit = max(s, 250)`.
- An online soft-limit change to any value `> 250` is refused and leaves the old soft limit in place.

So the queued calls, and the request bytes they hold (≈ queued count × request size), stop at `250 × numCallQueues` however high the online setting is. They rise above that only when the hard limit itself is raised: by a startup `max.callqueue.length > 250`, or by rebuilding with a larger constant.

### B2. Unit tier

**B2a. Environment and build.**
- Toolchain: JDK 8, Maven ≥ 3.5.
- Copy the source to local disk: `rsync -a ~/hbase-2.6.7/ $WORK/hbase-2.6.7/`, where `$WORK` is a local-disk directory of yours with ≥ 15 GB free. Never build in the shared tree.
- Add the test `hbase-server/src/test/java/org/apache/hadoop/hbase/ipc/TestCallQueueHardLimitBound.java` in the copy. It is in package `org.apache.hadoop.hbase.ipc`, so it can reach the package-private `CallRunner` constructor and the protected `currentQueueLimit`.
- Build: `cd $WORK/hbase-2.6.7 && mvn -pl hbase-server -am install -DskipTests -Dhadoop.profile=3.0`.
- Run: `mvn -pl hbase-server test -Dtest=TestCallQueueHardLimitBound -Dhadoop.profile=3.0 -Dsurefire.failIfNoSpecifiedTests=false`.
- JVM: the module's surefire argLine (heap ≥ 1 GB is enough; the largest case holds about 125 MiB).

Test skeleton (JUnit 5, mirroring `TestRpcExecutor`):
```java
@Tag(RPCTests.TAG) @Tag(SmallTests.TAG)
public class TestCallQueueHardLimitBound {
  static final int PAYLOAD = 128 * 1024;
  static final int H = RpcExecutor.DEFAULT_CALL_QUEUE_SIZE_HARD_LIMIT;
  static CallRunner newCall() {
    RpcCall call = mock(RpcCall.class);
    when(call.getSize()).thenReturn((long) PAYLOAD);
    return new CallRunner(null, call) { final byte[] payload = new byte[PAYLOAD]; };
  }
  static FastPathBalancedQueueRpcExecutor exec(int maxQueueLength) {
    Configuration conf = HBaseConfiguration.create();   // handler.factor 0.1
    return new FastPathBalancedQueueRpcExecutor("default.FPBQ", 10, maxQueueLength,
      mock(PriorityFunction.class), conf, null);        // 10 handlers -> 1 queue; NOT started
  }
  static int flood(RpcExecutor e, int n) { int ok = 0; for (int i = 0; i < n; i++) if (e.dispatch(newCall())) ok++; return ok; }
  static void resize(RpcExecutor e, int v) { Configuration c = HBaseConfiguration.create();
    c.setInt(RpcScheduler.IPC_SERVER_MAX_CALLQUEUE_LENGTH, v); e.resizeQueues(c); }
  static long heapUsed() { for (int i = 0; i < 3; i++) System.gc();
    return ManagementFactory.getMemoryMXBean().getHeapMemoryUsage().getUsed(); }
  static long queuedBytes(RpcExecutor e) { return e.getCallQueueSizeSummary().values().stream().mapToLong(Long::longValue).sum(); }
  // one @Test per case U1..U7 below; each prints a line
  // case, soft(currentQueueLimit), capacity(q.size()+q.remainingCapacity()), accepted, getQueueLength(), queuedBytes, heapDelta
}
```
Why these choices:
- The executor is never `start()`ed, so no handler drains the queue and the fast-path stack is empty. Every `dispatch` therefore goes through `BalancedQueueRpcExecutor.dispatch`.
- With 10 handlers and factor 0.1 there is exactly 1 queue and the `ONE_QUEUE` balancer (`RpcExecutor.java:308-314`). With `maxQueueLength=-1` the soft limit is 10 × 10 = 100 and the hard limit is `max(100, H)`.

**B2b. Knobs.**
- U1, soft limit default (`-1` → 100).
- U2, online soft limit 200, 250 (= H), 251 (= H+1), 1000, applied by `resizeQueues`.
- U3, construction soft limit 50 (below H), then online H and H+1.
- U4, positive control: construction soft limit 1000 (> H, so hard = 1000).
- U5, direct `offer` that bypasses the soft check: measures the capacity itself.
- U6, concurrency: 16 threads dispatching against soft = H and soft = 100.
- U7, optional, varies the constraint itself: in the private copy edit `RpcExecutor.java:59` to `= 500` (`sed -i 's/DEFAULT_CALL_QUEUE_SIZE_HARD_LIMIT = 250;/DEFAULT_CALL_QUEUE_SIZE_HARD_LIMIT = 500;/'`), rebuild with `mvn -pl hbase-server install -DskipTests -Dhadoop.profile=3.0`, and rerun U2, U3 and U5. The test uses `H` symbolically, so its assertions follow. Revert the edit afterwards.

**B2c. Workload.**
- Each case dispatches `n = 4 × max(expected cap, 250)` calls (1000 or 4000) of 128 KiB each. That is far above the cap, so the cap is reached.
- Order within U2: fresh executor → flood 1000 → resize → flood 1000 more.
- U5: `executor.getQueues().get(0).offer(newCall())` 1000 times on a fresh executor.
- U6: a fresh executor (soft set as named), 16 threads × 200 `dispatch` calls released together by a `CountDownLatch`; repeat 20 times and record the maximum `getQueueLength()`.
- Arithmetic: a queue at cap 250 holds 250 × 128 KiB = 31.25 MiB; at 1000 it holds 125 MiB.

**B2d. Observables and instruments.**
- `accepted` (count of `true` from `dispatch`/`offer`).
- `executor.getQueueLength()` (the operand `queue.size()`).
- `executor.currentQueueLimit` (the soft limit after resize).
- Capacity as `q.size()+q.remainingCapacity()` (equals `queueHardLimit`).
- `queuedBytes` (sum of `getSize()` via `getCallQueueSizeSummary`, exact).
- Heap used after 3× `System.gc()` before and after each flood (`heapDelta`; approximate, ±20%).
- The WARN line from `resizeQueues` in the surefire output (`target/surefire-reports/*-output.txt`).
- Not observable here: real request buffers. A `byte[]` field stands in for them; the cluster tier measures the real ones.

**B2e. Procedure.**
1. Copy the tree and add the test (B2a).
2. Build with `-am install`.
3. Run the test.
4. Collect the printed table from `hbase-server/target/surefire-reports/org.apache.hadoop.hbase.ipc.TestCallQueueHardLimitBound-output.txt`.
5. Optional U7: patch, rebuild, rerun, collect, then revert with `git checkout` or a fresh `rsync` of `RpcExecutor.java`.
6. `rm -rf $WORK/hbase-2.6.7` when done if space is needed.

**B2f. Predictions** (H = 250; for U7 replace with 500):

| Case | soft after | capacity | accepted / queue length | queuedBytes | heapDelta |
|---|---|---|---|---|---|
| U1 default, flood 1000 | 100 | 250 | 100 | 13,107,200 | ≈ 12.5 MiB |
| U2 resize 200, flood | 200 | 250 | 200 | 26,214,400 | ≈ 25 MiB |
| U2 resize 250 (H), flood | 250 | 250 | 250 | 32,768,000 | ≈ 31.25 MiB |
| U2 resize 251 / 1000 from fresh (soft 100) | 100 (unchanged), WARN logged | 250 | 100 | 13,107,200 | ≈ 12.5 MiB |
| U2 resize 1000 after resize 250 | 250 (unchanged), WARN | 250 | 250 | 32,768,000 | ≈ 31.25 MiB |
| U3 ctor 50 → online 250 → online 251 | 50 → 250 → 250 | 250 | 50 → 250 → 250 | 250 × 131072 at end | ≈ 31.25 MiB |
| U4 ctor 1000 (positive control), flood 4000 | 1000 | 1000 | 1000 | 131,072,000 | ≈ 125 MiB |
| U5 direct offer ×1000 on default executor | 100 | 250 | 250 (soft bypassed, capacity binds) | 32,768,000 | ≈ 31.25 MiB |
| U6 soft = 250, 16 threads | 250 | 250 | max queue length = 250 exactly | ≤ 32,768,000 | — |
| U6 soft = 100, 16 threads | 100 | 250 | 100 ≤ max ≤ 116 (overshoot ≤ thread count), never > 250 | — | — |
| U7 (H=500) resize 500 / 501 / U5 | 500 / unchanged | 500 | 500 / previous / 500 | 500 × 131072 | ≈ 62.5 MiB |

The claim is wrong if any of these is seen:
- any queue length above the capacity;
- an online value > H taking effect;
- capacity ≠ `max(soft, H)`;
- in U7, the plateau staying at 250.

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| U2/U3: online value ≤ H accepted, > H refused with WARN; plateau = min(online value, H) where accepted | Constant caps the online-raisable queue length; claim holds |
| U5 plateau = 250 while soft = 100 | Capacity itself is `max(soft, 250)`; hard limit is real |
| U4 plateau 1000, bytes 125 MiB | Positive control: same workload drives usage past 250 when the hard limit is lifted, so the 250 plateaus are caused by the cap, not by the workload |
| U7 plateau moves to 500 (usage follows the constant) | Claim confirmed by varying the constraint itself |
| Online 251 or 1000 takes effect (queue grows past 250) | Claim refuted: the if does not guard the soft limit |
| Queue length > capacity, or capacity ≠ max(soft, H) | Claim refuted (mechanism traced wrongly) |
| U1 plateau 250 instead of 100 | Soft check not applied; claim about hard limit still testable but A3 step 2 is wrong |
| queuedBytes ≠ accepted × 131072, or heapDelta not proportional to accepted | Memory not tied to queued count as assumed (A2 wrong for this stand-in) |
| Plateau never reached (accepted = n) | Not confirmed: workload or setup wrong (e.g., executor started and draining) |

**B2h. Controls.**
- Not starting the executor removes draining, so the plateau is the cap and not a race with consumers.
- U5 isolates the capacity from the soft check.
- U4 is the positive control.
- U7 varies the constant itself.
- `queuedBytes` is exact accounting, independent of the GC; `heapDelta` cross-checks it with real retained objects.
- A fresh executor per case avoids carry-over, except within the U2/U3 sequences where carry-over is the point.

### B3. Cluster tier

**B3a. Environment and build.**

Host and build:
- One Linux host, JDK 8, ≥ 8 GB RAM, ≥ 20 GB local disk under `$RUN` (for example `/mydata/<user>-s4/o51`).
- Build the distribution in the private copy:
  - `mvn clean install -DskipTests -Dhadoop.profile=3.0`
  - `mvn package assembly:single -DskipTests -Dhadoop.profile=3.0`
- Unpack `hbase-assembly/target/hbase-2.6.7-bin.tar.gz` into `$RUN/hbase` (`$H=$RUN/hbase`).

Topology:
- Pseudo-distributed on the local filesystem, three JVMs started one by one: HBase-managed ZooKeeper, HMaster, one RegionServer.
- HDFS is not needed. Nothing is written to disk by the workload.

`$H/conf/hbase-site.xml`:
- `hbase.cluster.distributed=true`
- `hbase.rootdir=file://$RUN/root`
- `hbase.tmp.dir=$RUN/tmp`
- `hbase.zookeeper.property.dataDir=$RUN/zk`
- `hbase.unsafe.stream.capability.enforce=false`
- `hbase.netty.rpcserver.allocator=heap`: request frames land on the heap, so the actual resource is measurable with a heap histogram. The queue logic is unchanged; the default pooled direct allocator only moves the bytes off-heap.
- `qhold.flag.path=$RUN/hold.flag` (read by the test coprocessor)
- Leave `hbase.regionserver.handler.count` (30) and `hbase.ipc.server.callqueue.handler.factor` (0.1) at their defaults. That gives 3 general queues, soft 100, hard 250.
- If the default ports (2181, 16000/16010, 16020/16030) are taken on a shared host, set `hbase.zookeeper.property.clientPort`, `hbase.master.port`, `hbase.master.info.port`, `hbase.regionserver.port` and `hbase.regionserver.info.port` to free ports, and use them below.

`$H/conf/hbase-env.sh`:
- `export HBASE_MANAGES_ZK=true`
- `export HBASE_LOG_DIR=$RUN/logs`
- `export HBASE_PID_DIR=$RUN/pids`
- `export HBASE_CLASSPATH=$RUN/harness/qhold.jar`
- `export HBASE_MASTER_OPTS="-Xmx1g"`
- `export HBASE_REGIONSERVER_OPTS="-Xms2g -Xmx2g -XX:+UseG1GC"`

Harness (`$RUN/harness`, compiled with `javac -cp "$($H/bin/hbase classpath)" -d build *.java && jar cf qhold.jar -C build .`):
- `QueueHoldObserver implements RegionCoprocessor, RegionObserver`:
  - In `start()` it reads `qhold.flag.path` from `env.getConfiguration()`.
  - `prePut(c, put, edit)`: while the flag file exists (and at most 900 s), it calls `Thread.sleep(100)`; then `c.bypass()`. Nothing is written.
  - It is attached only to table `qtest`.
- `QueueFlood <n> <valueBytes>`: one `AsyncConnection` with `hbase.client.retries.number=0`, `hbase.rpc.timeout=900000` and `hbase.client.operation.timeout=900000`.
  - It issues `n` `AsyncTable.put` calls at once, rows `r%06d`, family `f`, qualifier `q`, all sharing one random `byte[valueBytes]`.
  - It counts outcomes: ok, `CallQueueTooBigException` with "too many items queued" (count rejections), the same exception with "max.callqueue.size" (byte cap), and other.
  - It prints the counts when all futures are done.
  - Run with `java -Xmx3g -cp "$($H/bin/hbase classpath):$RUN/harness/qhold.jar" QueueFlood …`.

**B3b. Knobs.** `hbase.ipc.server.max.callqueue.length` in `$H/conf/hbase-site.xml`, applied as follows:

| Phase | Value | How applied | Expected soft / hard per queue |
|---|---|---|---|
| C0 | unset | start | 100 / 250 |
| C1 | 250 | edit + `echo update_all_config \| $H/bin/hbase shell -n` (online) | 250 / 250 |
| C2 | 1000 | edit + `update_all_config` (online) | refused, stays 250 / 250 |
| C2' | 251, then 1000 | after an RS restart with the key unset, edit + `update_all_config` | refused, stays 100 / 250 |
| C3 (positive control) | 1000 | RS restart (`hbase-daemon.sh restart regionserver`) | 1000 / 1000 |
| C4 | 50 | RS restart; then online 250, then online 251 | 50 / 250 → 250 / 250 → refused |

**B3c. Workload.**
- `QueueFlood 4000 131072`: 4000 puts of 128 KiB (request ≈ 131.2 KB each), sent while the hold flag exists.
- 30 calls occupy the 30 handlers (sleeping in `prePut`). The rest are spread at random over the 3 queues (`RandomQueueBalancer`), about 1323 per queue. That is above every cap tested except C3's 1000, where 1323 > 1000 still fills each queue with near certainty (σ ≈ 30).
- Bytes at the largest plateau: (3000 + 30) × 131.2 KB ≈ 398 MB. That is below the 1 GiB `max.callqueue.size`, so the count cap, not the byte cap, decides.
- Each phase holds for about 60 s of measurement, then drains (B3e).

**B3d. Observables and instruments.**
- RS JMX, polled every 1 s with `curl -s "http://localhost:16030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=IPC"`:
  - `numCallsInGeneralQueue` (sum over the 3 queues: the operand)
  - `queueSize` (bytes of queued plus running calls, HBase's own accounting)
  - `numActiveGeneralHandler`
  - `exceptions.callQueueTooBig`
- Actual heap at the plateau: `jcmd <RSpid> GC.class_histogram | awk '$4=="[B"{print $3}'` (live `byte[]` bytes after the full GC this forces), and `jcmd <RSpid> GC.heap_info`. Take a baseline with the flag set and no client, then one at the plateau.
- `jstat -gc <RSpid> 1000` during the phase.
- RS log `$RUN/logs/hbase-*-regionserver-*.log`: grep "Instantiated default.FPBQ" (`numCallQueues=3, maxQueueLength=…`) and "Requested soft limit … exceeds queue hard limit/capacity".
- Client printout of ok, rejected and byte-cap counts.
- Not directly observable: per-queue lengths (JMX gives only the sum), and the internal `currentQueueLimit` (inferred from the plateau and the log).

**B3e. Procedure.**
1. Build and unpack (B3a). `mkdir -p $RUN/{root,tmp,zk,logs,pids,harness}`. Write the configuration files and compile the harness.
2. Start `$H/bin/hbase-daemon.sh start zookeeper`, then `start master`, then `start regionserver`. Wait for the master UI at port 16010 to show 1 RS. Run `jps` (expect `HQuorumPeer`, `HMaster`, `HRegionServer`).
3. In `hbase shell`:
   - `create 'qtest','f'`
   - `disable 'qtest'`
   - `alter 'qtest', METHOD => 'table_att', 'coprocessor' => '|QueueHoldObserver|1001|'`
   - `enable 'qtest'`
4. Record the baseline: JMX snapshot and the `[B` histogram, with no client.
5. For each phase in order C0, C1, C2, then restart for C2', C3 and C4, applying the knob as in B3b:
   1. `touch $RUN/hold.flag`.
   2. Start the JMX poller to `$RUN/ph-<phase>.jmx`.
   3. Start `QueueFlood 4000 131072` in the background (`> $RUN/ph-<phase>.client`).
   4. Wait until `numCallsInGeneralQueue` has been unchanged for 10 s, or 60 s have passed.
   5. Take the `[B` histogram and `GC.heap_info`.
   6. `rm $RUN/hold.flag`. Handlers return and bypass, and the queue drains in seconds.
   7. Wait for the client to exit and for `numCallsInGeneralQueue=0` and `numActiveGeneralHandler=0`.
   8. Stop the poller.
6. After each `update_all_config`, check the RS log for the expected "Requested soft limit" WARN (C2, C2', C4-251) or its absence (C1, C4-250).
7. Cleanup (B4).

**B3f. Predictions** (all before any run; ≈ means within ±5% for counts and ±20% for bytes):

| Phase | numCallsInGeneralQueue plateau | queueSize (bytes) | live `[B` above baseline | client rejections | WARN |
|---|---|---|---|---|---|
| C0 default | 300 (≤ 3 × 250 always; overshoot ≤ a few) | ≈ 330 × 131.2 KB ≈ 43 MB | ≥ 41 MiB | ≈ 3670 | — |
| C1 online 250 | 750 | ≈ 780 × 131.2 KB ≈ 102 MB | ≥ 98 MiB | ≈ 3220 | none |
| C2 online 1000 after C1 | 750 (unchanged) | ≈ 102 MB | ≥ 98 MiB | ≈ 3220 | yes, "1000 … capacity 250" |
| C2' online 251 / 1000 from default | 300 (unchanged) | ≈ 43 MB | ≥ 41 MiB | ≈ 3670 | yes |
| C3 restart 1000 (positive control) | 3000 | ≈ 3030 × 131.2 KB ≈ 398 MB | ≥ 380 MiB | ≈ 970 | — |
| C4 restart 50 → online 250 → online 251 | 150 → 750 → 750 | ≈ 24 MB → 102 MB → 102 MB | scales the same way | ≈ 3820 → 3220 → 3220 | only for 251 |

- The heap readings are lower bounds per queued call. A retained Netty slice can keep a larger cumulation buffer alive (A4).
- The relation tested: plateau bytes / plateau count are about constant across phases.
- The claim is wrong if:
  - any of C2, C2' or C4-251 shows a plateau above 3 × 250 = 750;
  - C1 does not reach 750;
  - live bytes do not scale with the queued count.

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| C1 reaches 750, C2/C2'/C4-251 stay at their previous plateau with the WARN, C3 reaches 3000 | Claim confirmed: 250 per queue caps the online-raisable queue, and the held request memory follows the count |
| C2 or C2' plateau > 750 (online value > 250 took effect) | Claim refuted |
| C3 (positive control) does not exceed 750 | Not confirmed: workload or harness cannot drive past 750, so the C1/C2 plateaus prove nothing |
| C0 plateau ≈ 750 rather than 300 | Soft check not binding in practice; hard limit is then the effective cap at defaults (still consistent with claim, A3 step 2 needs amending) |
| queueSize tracks count but live `[B` does not rise (or rises far more than count × size) | Memory held per queued call differs from A2. Report the ratio; the claim about bytes is not confirmed |
| Byte-cap rejections ("max.callqueue.size") appear | The 1 GiB byte cap interfered; reduce `valueBytes` and repeat |
| numActiveGeneralHandler < 30 during the plateau | Hold coprocessor not active; the phase is invalid |

**B3h. Controls.**
- The baseline histogram is taken without a client, and every phase drains to 0 before the next.
- C3 is the positive control: the same workload goes past the 250 cap when the hard limit is lifted.
- C0 shows the soft limit binding.
- The "Instantiated … maxQueueLength=" log line confirms the soft limit at each start.
- `c.bypass()` keeps memstore and WAL out of the measurement.
- Distinct rows avoid row-lock serialization.
- The client counts tell queue-length rejections apart from byte-cap rejections.
- Using one RS and one table region means all calls go to the general executor of one JVM.

**B4. Risks and cleanup.**
- Disk: the unit tier needs about 15 GB for the Maven build in `$WORK` plus `~/.m2`. The cluster tier writes only small amounts under `$RUN` (root, WAL, logs). Nothing goes on shared storage.
- Memory: RS 2 GB + master 1 GB + ZK + client 3 GB ≈ 7 GB peak. Check `free -g` first.
- Ports: check `ss -ltn` for 2181/16000/16010/16020/16030 before starting, and move them if taken (B3a).
- Cleanup:
  - `rm -f $RUN/hold.flag`
  - `$H/bin/hbase-daemon.sh stop regionserver; $H/bin/hbase-daemon.sh stop master; $H/bin/hbase-daemon.sh stop zookeeper`
  - Kill any `QueueFlood` JVM.
  - `jps` must show no `HRegionServer`, `HMaster`, `HQuorumPeer`, `QueueFlood` or surefire JVM left.
  - Then `rm -rf $RUN` (and `$WORK` if not reused).
- Revert any U7 patch in the private copy.

## C. Sources read

- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/RpcExecutor.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/BalancedQueueRpcExecutor.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/FastPathBalancedQueueRpcExecutor.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/RWQueueRpcExecutor.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/SimpleRpcScheduler.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/RpcScheduler.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/RpcServer.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/ServerRpcConnection.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/CallRunner.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/RpcCall.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/AdaptiveLifoCoDelCallQueue.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/NettyRpcServer.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/NettyServerRpcConnection.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/NettyRpcFrameDecoder.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/RpcServerFactory.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/FifoRpcScheduler.java (grep)
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/MasterFifoRpcScheduler.java (grep)
- hbase-server/src/main/java/org/apache/hadoop/hbase/util/BoundedPriorityBlockingQueue.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegionServer.java (updateConfiguration)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RSRpcServices.java (onConfigurationChange, scheduler factory)
- hbase-server/src/main/java/org/apache/hadoop/hbase/coprocessor/RegionObserver.java (prePut)
- hbase-hadoop-compat/src/main/java/org/apache/hadoop/hbase/ipc/MetricsHBaseServerSource.java
- hbase-hadoop-compat/src/main/java/org/apache/hadoop/hbase/ipc/MetricsHBaseServerSourceFactory.java
- hbase-hadoop-compat/src/main/java/org/apache/hadoop/hbase/metrics/ExceptionTrackingSource.java
- hbase-common/src/main/java/org/apache/hadoop/hbase/HConstants.java (handler count)
- hbase-common/src/main/resources/hbase-default.xml
- hbase-server/src/test/java/org/apache/hadoop/hbase/ipc/TestRpcExecutor.java
- hbase-server/src/test/java/org/apache/hadoop/hbase/ipc/TestRWQueueRpcExecutor.java (grep)
- hbase-server/src/test/java/org/apache/hadoop/hbase/ipc/TestSimpleRpcScheduler.java (mocked CallRunner pattern)
- hbase-server/src/test/java/org/apache/hadoop/hbase/client/TestServerBusyException.java (sleep coprocessor pattern)
- conf/hbase-env.sh, bin/regionservers.sh
- RELEASENOTES.md, CHANGES.md
- https://issues.apache.org/jira/browse/HBASE-29141 (cited from RELEASENOTES.md; not fetched)

## D. Stage-4 feedback

none yet

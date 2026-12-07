# hbase.ipc.server.max.callqueue.length — verification solution  <!-- file: cases/hbase.ipc.server.max.callqueue.length-RpcExecutor-maxQueueLength--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | [`RpcExecutor.java:169`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/RpcExecutor.java#L169) — `queueHardLimit = Math.max(maxQueueLength, DEFAULT_CALL_QUEUE_SIZE_HARD_LIMIT);` in the constructor `RpcExecutor(String, int, String, int, PriorityFunction, Configuration, Abortable)`. Not an `if`: it sets the hard capacity of every call queue of the executor. The admission check that uses the same constraint is [`BalancedQueueRpcExecutor.java:59`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/BalancedQueueRpcExecutor.java#L59) (`if (queue.size() >= currentQueueLimit)`); the file name keeps the given location (function `RpcExecutor`, operand `maxQueueLength`). |
| Pinned source | `rel/2.6.7` |
| Session / date | agent, 2026-12-07 |
| Estimate | `positive` — the key bounds how many parsed RPC calls each call queue can hold (soft limit at `BalancedQueueRpcExecutor.java:59`, hard capacity from line 169), and each queued call keeps its whole request frame (and parsed parameter) in RegionServer memory until a handler runs it, so the memory held by queued requests is about L × request size per queue. This holds while the separate byte limit `hbase.ipc.server.max.callqueue.size` (1 GiB) is not reached first. |
| Ground | — |

## A. Constraint trace

**A1. The constraint.**
- Name: `hbase.ipc.server.max.callqueue.length` (general call queues of the RegionServer / Master RPC server).
- Kind: configuration key.
- Declared: [`RpcScheduler.java:32-33`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/RpcScheduler.java#L32-L33) as `IPC_SERVER_MAX_CALLQUEUE_LENGTH`. It has **no** entry in `hbase-common/src/main/resources/hbase-default.xml` (grep finds no `max.callqueue`), so the Java default is the only default.
- Read at: `SimpleRpcScheduler.java:70-71` (`conf.getInt(IPC_SERVER_MAX_CALLQUEUE_LENGTH, RpcExecutor.UNDEFINED_MAX_CALLQUEUE_LENGTH)`, i.e. default −1), passed as `maxQueueLength` to the general executor (`SimpleRpcScheduler.java:90-101`) and on to the `RpcExecutor` constructor (`RpcExecutor.java:132-169`).
- Unit: number of calls (CallRunner objects), **per call queue** (not per executor, not per server).
- Default and derivation: when the key is unset (−1), `RpcExecutor.java:164-167` sets `maxQueueLength = (handlerCount / numCallQueues) * RpcServer.DEFAULT_MAX_CALLQUEUE_LENGTH_PER_HANDLER` (`RpcServer.java:114`, = 10), with `numCallQueues = max(1, round(handlerCount * hbase.ipc.server.callqueue.handler.factor))` (`RpcExecutor.java:156, 209-211`; factor default 0.1, `hbase-default.xml:208-213`). For a RegionServer with the default `hbase.regionserver.handler.count` = 30 (`HConstants.java:1153-1154`, `hbase-default.xml:199-200`): 3 queues, soft limit (30/3)×10 = 100 per queue. Line 169 then sets the hard capacity `queueHardLimit = max(maxQueueLength, DEFAULT_CALL_QUEUE_SIZE_HARD_LIMIT)`, with `DEFAULT_CALL_QUEUE_SIZE_HARD_LIMIT = 250` (`RpcExecutor.java:59`): 250 by default.
- Other sources of the limit (derived): `DEFAULT_CALL_QUEUE_SIZE_HARD_LIMIT` (constant 250, floor of the hard capacity), `hbase.regionserver.handler.count`, `hbase.ipc.server.callqueue.handler.factor`. Sibling keys with the same mechanism for other executors: `hbase.ipc.server.priority.max.callqueue.length`, `.replication.`, `.bulkload.` (`RpcScheduler.java:34-39`, `SimpleRpcScheduler.java:72-78`).
- How set: `hbase-site.xml` on the RegionServer (and Master). Restart needed to change the hard capacity (line 169 runs once in the constructor). The soft limit can be changed online with `update_config` / `update_all_config` (`HRegionServer.java:2449-2464` registers `rpcServices` → `RSRpcServices.java:1346-1348` → `RpcServer.java:321-325` → `SimpleRpcScheduler.java:149-161` → `RpcExecutor.resizeQueues`, `RpcExecutor.java:450-471`), but only up to `queueHardLimit`: a larger value is refused with a WARN ("A region server restart is required to grow the underlying queue", line 463-468).
- Read by: the RPC server of HRegionServer (and HMaster, which uses the same scheduler classes) process.

**A2. What it caps.** RegionServer memory (heap and, with the default pooled Netty allocator, Netty direct memory) held by RPC requests that have been read and parsed and are waiting in a general call queue. The quantity compared against the limit is the queue's element count `queue.size()` (soft check) and the `LinkedBlockingQueue` capacity (hard check). Memory follows from count × per-call footprint: each queued `CallRunner` → `ServerCall` holds the request frame (`NettyServerRpcConnection.java:80-89`: the frame `ByteBuf` is retained until `callCleanup` runs after the call), the parsed protobuf `param` and the cell scanner over the same buffer (`ServerRpcConnection.java:596-624, 653-654`). The comment at `CallRunner.java:57-61` says it directly: "During this time we occupy heap".

**A3. Mechanism.**
1. Key read, −1 if unset: `SimpleRpcScheduler.java:70-71`.
2. Executor construction: `numCallQueues` (`RpcExecutor.java:156`), default soft limit if unset (`:164-167`), `currentQueueLimit = maxQueueLength` (`:168`), and at [`RpcExecutor.java:169`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/RpcExecutor.java#L169) `queueHardLimit = Math.max(maxQueueLength, 250)`. `queueHardLimit` becomes the capacity argument of every queue: `LinkedBlockingQueue(queueHardLimit)` for fifo (`:197-200`, default type `fifo`, `:79`), `BoundedPriorityBlockingQueue` for deadline (`:171-175`), `AdaptiveLifoCoDelCallQueue` (capacity + soft limit) for codel (`:176-185`), pluggable class (`:186-196`). Queues are created in `initializeQueues` (`:240-244`), called from `BalancedQueueRpcExecutor.java:50` and `RWQueueRpcExecutor.java:100`.
3. Admission (soft check): a request frame is read and parsed in `ServerRpcConnection.processRequest`; after the byte-limit check (`ServerRpcConnection.java:581-591`) a `ServerCall` and `CallRunner` are created (`:653-656`; the `CallRunner` constructor adds the call size to `callQueueSizeInBytes`, `CallRunner.java:63-70`) and passed to `SimpleRpcScheduler.dispatch` (`SimpleRpcScheduler.java:214-236`), which routes normal-priority calls to the general executor. With the default fifo type and read ratio 0 that is `FastPathBalancedQueueRpcExecutor` (`SimpleRpcScheduler.java:93-98`): if an idle handler is on the fast-path stack the call is handed to it directly (`FastPathBalancedQueueRpcExecutor.java:66-74`), otherwise `BalancedQueueRpcExecutor.dispatch` picks a queue (random balancer, `RandomQueueBalancer.java:43-44`) and checks [`BalancedQueueRpcExecutor.java:59`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/BalancedQueueRpcExecutor.java#L59) `if (queue.size() >= currentQueueLimit) return false;`, then `queue.offer(callTask)` (`:62`), which also returns false if the queue is at its hard capacity. The RW variant does the same at `RWQueueRpcExecutor.java:152-156`.
4. Outcome at the limit: `dispatch` returns false → `ServerRpcConnection.java:659-666` subtracts the call size again, counts `exceptions.callQueueTooBig`, and answers `CallQueueTooBigException` ("Call queue is full on …, too many items queued ?"). The client retries (with `hbase.client.pause.server.overloaded`, `ConnectionConfiguration.java:64-74,180`). The rejected frame was already fully read into memory; it is released when the error response is sent (transient).
5. Below the limit: the call is queued and holds its buffers until a handler takes it; `CallRunner.run` then releases (`CallRunner.java:85-88`, `:148/188/233` subtract the size).
- Overshoot/bypass: (a) the soft check and the offer are not atomic, so concurrent dispatchers (Netty event-loop threads) can overshoot the soft limit by up to (threads − 1), as the comment at `BalancedQueueRpcExecutor.java:58` says; the hard capacity from line 169 cannot be overshot. (b) When the soft limit is below 250, line 169 leaves the hard capacity at 250, so the only thing between soft and 250 is the soft check. (c) Fast-path hand-off puts calls into handlers, not queues (bounded by handler count). (d) Shrinking the soft limit online does not evict already-queued calls. (e) The limit is per queue: total queued in the executor ≤ `numCallQueues × currentQueueLimit`. (f) Memory per call is unbounded by this key (up to `hbase.ipc.max.request.size`, 256 MiB, `RpcServer.java:181,196`).

**A4. Other consumers.** Calls being executed by handlers (≤ handler count); the per-server byte limit `hbase.ipc.server.max.callqueue.size` (default 1 GiB, `RpcServer.java:152-153, 285-286`, checked at `ServerRpcConnection.java:581-584`, counts queued + running bytes); the priority, replication, meta-transition and bulkload executors with their own length keys; Netty cumulation buffers for partially read frames and outbound response buffers (watermark keys, `NettyRpcServer.java:100-129`); pooled Netty arenas that keep chunks after buffers are freed; memstores, block cache, and everything else on the RegionServer heap.

**A5. Evidence beyond the source.** Existing unit tests in the tree: `hbase-server/src/test/java/org/apache/hadoop/hbase/ipc/TestRpcExecutor.java` (`testDefaultQueueLimits`, `testConfiguredQueueLimits`: soft = (handlers/queues)×10, hard = max(soft, 250) via `remainingCapacity()+size()`), `TestSimpleRpcScheduler.java:546-583` (`testSoftAndHardQueueLimits`: online change to 0 rejects, to 1 accepts). These check counts only, not memory. No external documentation relied on.

## B. Verification solution

**B1. Claim under test.** With `hbase.ipc.server.max.callqueue.length = L` (and one general call queue), the number of RPC calls waiting in the general queue never exceeds L (exactly L when one thread dispatches; never more than `max(L, 250)` in any case), and the RegionServer memory held by waiting requests plateaus at about L × request size, regardless of how many more requests are offered, as long as L × request size stays below `hbase.ipc.server.max.callqueue.size`. The claim is wrong if queued calls or held memory keep growing with offered load beyond L, or do not change when L changes.

### B2. Unit tier

**B2a. Environment and build.** Linux, JDK 8, Maven ≥ 3.5. Copy the source to local disk first, never build in the shared tree:
`RUN=/mydata/$USER-s4/o53; mkdir -p $RUN; rsync -a ~/hbase-2.6.7/ $RUN/hbase-src/; cd $RUN/hbase-src`
Build: `mvn -pl hbase-server -am install -DskipTests -Dhadoop.profile=3.0`.
New test file (in the copy only): `hbase-server/src/test/java/org/apache/hadoop/hbase/ipc/TestCallQueueLengthCap.java`, package `org.apache.hadoop.hbase.ipc` (to reach the protected `getQueues()`, `currentQueueLimit`, `queueHardLimit`). JUnit 5 with tags like `TestRpcExecutor`. JVM: surefire default `-Xmx2200m`; run with `-Dsurefire.Xmx=3g`.

**B2b. Knobs.** `hbase.ipc.server.max.callqueue.length` L ∈ {unset (−1), 5, 100, 250, 400}, set on a fresh `Configuration` passed to the executor. Fixed: handlerCount = 10, `hbase.ipc.server.callqueue.handler.factor` = 0.1 → `numCallQueues = round(10×0.1) = 1` (one queue, so per-queue = total). Why these values: unset gives the derived default (10/1×10 = 100 soft, 250 hard); 5 is far below the 250 floor (soft ≠ hard); 100 equals the default; 250 is the floor (soft = hard); 400 is above the floor (hard follows L). Second knob for the resize step: online values 200 and 300 after start at 5 (hard 250), and 300 after start at 400 (hard 400).

**B2c. Workload.** Construct `new FastPathBalancedQueueRpcExecutor("default.FPBQ", 10, "fifo", L, mock(PriorityFunction.class), conf, null)` and **never call `start()`**: no handlers, so the fast-path stack stays empty and every call goes through `BalancedQueueRpcExecutor.dispatch` (line 59) into the queue, and nothing drains it. Dispatch N = 1000 calls from one thread; each is a mock `CallRunner` whose mock `ServerCall` captures a `byte[S]` payload (S = 1 MiB) in a stub answer for `getSize()`, so the payload is reachable only through the queued call. N = 1000 > 400 ≥ every L, so the limit is reached and passed in every run (rejections = N − L). Retained data at the limit: L × 1 MiB = 5, 100, 250, 400 MiB, within the 3 GiB test heap.
Concurrency step: L = 5, 16 threads × 200 dispatches each, S = 1 KiB.
Positive control: L = 100000 (hard = 100000), N = 300 → all 300 accepted, 300 MiB retained.

**B2d. Observables and instruments.** Per run, printed as one line `CQCAP …` to stdout (surefire puts it in `hbase-server/target/surefire-reports/org.apache.hadoop.hbase.ipc.TestCallQueueLengthCap-output.txt`):
- `accepted` (count of `dispatch` returning true);
- `qsize = executor.getQueues().get(0).size()` — the check's own operand;
- `hard = q.size() + q.remainingCapacity()` — the capacity set from line 169;
- `soft = executor.currentQueueLimit`;
- `bytes = sum(executor.getCallQueueSizeSummary().values())` — Σ `getSize()` of queued calls;
- `dHeap` = heap used after GC (3 × `System.gc()` + 200 ms sleep, `ManagementFactory.getMemoryMXBean().getHeapMemoryUsage().getUsed()`) after dispatch minus before.
Not observable here: Netty buffers and real request parsing (covered by the cluster tier); `dHeap` is approximate (GC-dependent, includes Mockito overhead of a few KB per mock).

**B2e. Procedure.**
1. Write the test class (sketch, complete enough to type in):
```java
package org.apache.hadoop.hbase.ipc;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;
import java.lang.management.ManagementFactory;
import java.util.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicInteger;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.HBaseConfiguration;
import org.apache.hadoop.hbase.testclassification.MediumTests;
import org.apache.hadoop.hbase.testclassification.RPCTests;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.apache.hadoop.hbase.shaded.protobuf.generated.RPCProtos.RequestHeader;

@Tag(RPCTests.TAG) @Tag(MediumTests.TAG)
public class TestCallQueueLengthCap {
  static Configuration conf(int l) {
    Configuration c = HBaseConfiguration.create();
    c.setFloat(RpcExecutor.CALL_QUEUE_HANDLER_FACTOR_CONF_KEY, 0.1f);
    if (l != -1) c.setInt(RpcScheduler.IPC_SERVER_MAX_CALLQUEUE_LENGTH, l);
    return c;
  }
  static RpcExecutor exec(Configuration c) {
    return new FastPathBalancedQueueRpcExecutor("default.FPBQ", 10,
      RpcExecutor.CALL_QUEUE_TYPE_FIFO_CONF_VALUE,
      c.getInt(RpcScheduler.IPC_SERVER_MAX_CALLQUEUE_LENGTH, -1),
      mock(PriorityFunction.class), c, null);       // start() is never called
  }
  static CallRunner call(int s) {
    final byte[] payload = new byte[s];
    ServerCall<?> sc = mock(ServerCall.class);
    when(sc.getSize()).thenAnswer(i -> (long) payload.length);
    when(sc.getHeader()).thenReturn(RequestHeader.newBuilder().setMethodName("Mutate").build());
    CallRunner cr = mock(CallRunner.class);
    when(cr.getRpcCall()).thenReturn(sc);
    return cr;
  }
  static long heap() throws Exception {
    for (int i = 0; i < 3; i++) { System.gc(); Thread.sleep(200); }
    return ManagementFactory.getMemoryMXBean().getHeapMemoryUsage().getUsed();
  }
  static void report(String tag, RpcExecutor e, int l, int acc, long dHeap) {
    BlockingQueue<CallRunner> q = e.getQueues().get(0);
    long bytes = e.getCallQueueSizeSummary().values().stream().mapToLong(Long::longValue).sum();
    System.out.printf("CQCAP %s L=%d queues=%d soft=%d hard=%d accepted=%d qsize=%d bytes=%d dHeapMiB=%.1f%n",
      tag, l, e.getQueues().size(), e.currentQueueLimit, q.size() + q.remainingCapacity(),
      acc, q.size(), bytes, dHeap / 1048576.0);
  }
  int fill(RpcExecutor e, int n, int s) { int a = 0; for (int i = 0; i < n; i++) if (e.dispatch(call(s))) a++; return a; }

  @Test public void sweep() throws Exception {
    int[] ls = { -1, 5, 100, 250, 400 }; int[] expSoft = { 100, 5, 100, 250, 400 }; int[] expHard = { 250, 250, 250, 250, 400 };
    for (int k = 0; k < ls.length; k++) {
      RpcExecutor e = exec(conf(ls[k]));
      long h0 = heap(); int acc = fill(e, 1000, 1 << 20); long h1 = heap();
      report("sweep", e, ls[k], acc, h1 - h0);
      BlockingQueue<CallRunner> q = e.getQueues().get(0);
      assertEquals(1, e.getQueues().size());
      assertEquals(expHard[k], q.size() + q.remainingCapacity());
      assertEquals(expSoft[k], q.size());
      assertEquals(expSoft[k], acc);
      e = null; q = null;            // let the queue and its payloads be collected before the next L
    }
  }
  @Test public void resize() throws Exception {
    Configuration c = conf(5); RpcExecutor e = exec(c);
    fill(e, 50, 1024); report("resize-start5", e, 5, -1, 0);           // qsize 5, hard 250
    c.setInt(RpcScheduler.IPC_SERVER_MAX_CALLQUEUE_LENGTH, 200); e.resizeQueues(c);
    fill(e, 400, 1024); report("resize-to200", e, 200, -1, 0);         // qsize 200
    c.setInt(RpcScheduler.IPC_SERVER_MAX_CALLQUEUE_LENGTH, 300); e.resizeQueues(c);
    fill(e, 400, 1024); report("resize-to300", e, 300, -1, 0);         // refused: soft stays 200, qsize 200
    Configuration c2 = conf(400); RpcExecutor e2 = exec(c2);
    c2.setInt(RpcScheduler.IPC_SERVER_MAX_CALLQUEUE_LENGTH, 300); e2.resizeQueues(c2);
    fill(e2, 600, 1024); report("start400-to300", e2, 300, -1, 0);    // soft 300, hard 400, qsize 300
  }
  @Test public void concurrent() throws Exception {
    RpcExecutor e = exec(conf(5)); ExecutorService p = Executors.newFixedThreadPool(16);
    CountDownLatch go = new CountDownLatch(1); AtomicInteger acc = new AtomicInteger();
    for (int t = 0; t < 16; t++) p.submit(() -> { go.await(); for (int i = 0; i < 200; i++) if (e.dispatch(call(1024))) acc.incrementAndGet(); return null; });
    go.countDown(); p.shutdown(); p.awaitTermination(60, TimeUnit.SECONDS);
    report("concurrent", e, 5, acc.get(), 0);
    int qs = e.getQueues().get(0).size(); assertTrue(qs >= 5 && qs <= 20 && qs <= 250);
  }
  @Test public void positiveControl() throws Exception {
    RpcExecutor e = exec(conf(100000)); long h0 = heap(); int acc = fill(e, 300, 1 << 20); long h1 = heap();
    report("control", e, 100000, acc, h1 - h0); assertEquals(300, acc);
  }
}
```
(The `ServerCall` generic mock follows `TestSimpleRpcScheduler.createMockTask`, lines 226-233. If `ServerCall<?>` does not compile for `mock(...)`, use the raw type as that test does.)
2. Run: `mvn -pl hbase-server test -Dtest=TestCallQueueLengthCap -Dhadoop.profile=3.0 -Dsurefire.Xmx=3g`.
3. Collect: `grep CQCAP hbase-server/target/surefire-reports/org.apache.hadoop.hbase.ipc.TestCallQueueLengthCap-output.txt` (or the console if output is not redirected), plus the surefire XML for pass/fail.
4. Also save the WARN line from `resize-to300` ("Requested soft limit 300 exceeds queue hard limit/capacity 250").

**B2f. Predictions.** (S = 1 MiB = 1 048 576 B, N = 1000, one queue)

| L | soft | hard | accepted = qsize | bytes | dHeap |
|---|---|---|---|---|---|
| unset | 100 | 250 | 100 | 104 857 600 | ≈ 100 MiB (90–115) |
| 5 | 5 | 250 | 5 | 5 242 880 | ≈ 5 MiB (noise-level, < 15) |
| 100 | 100 | 250 | 100 | 104 857 600 | ≈ 100 MiB |
| 250 | 250 | 250 | 250 | 262 144 000 | ≈ 250 MiB (225–285) |
| 400 | 400 | 400 | 400 | 419 430 400 | ≈ 400 MiB (360–455) |

Resize: start 5 → qsize 5; to 200 → soft 200, qsize 200; to 300 → WARN, soft stays 200, qsize 200; start 400 then 300 → soft 300, hard 400, qsize 300. Concurrent: 5 ≤ qsize ≤ 20 (usually 5–8). Positive control: accepted 300, dHeap ≈ 300 MiB (270–345). dHeap/(qsize × 1 MiB) in [0.9, 1.15] for L ≥ 100.

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| qsize = accepted = expected soft for every L; dHeap ∝ qsize; control 300 MiB | Claim supported at the unit level: the count cap bounds held request memory. |
| qsize > soft for single-thread dispatch, or qsize > hard in any run | Claim wrong: the check at `BalancedQueueRpcExecutor.java:59` or the capacity from line 169 does not bound the queue. |
| hard ≠ max(L, 250) | Line 169 traced wrongly (e.g. capacity not passed to the queue). |
| qsize correct but dHeap flat (≈ 0) while control dHeap ≈ 300 MiB | Payloads not retained by queued calls in this harness (harness defect, not a claim result); recheck the stub capture. |
| dHeap ≈ 0 in the control too | Heap instrument does not move; reading void. |
| resize to 300 accepted with hard 250 | `resizeQueues` guard (line 463) not effective: soft could exceed capacity. |
| concurrent qsize > 20 | Overshoot larger than threads − 1: soft limit weaker than traced (still ≤ 250 expected). |

**B2h. Controls.** One queue (factor 0.1 × 10 handlers) removes the random balancer from the count; handlers never started removes fast-path hand-off and draining; payload captured only by the queued mock removes other references; the L = 100000 control shows the same workload and instrument move memory when the count cap does not bind; GC before each heap reading; each L uses a new executor and drops the previous one.

### B3. Cluster tier

**B3a. Environment and build.** One Linux host, ≥ 16 GB RAM, ≥ 20 GB free on local disk `/mydata` (not NFS/shared). JDK 8 (or 11), Maven ≥ 3.5.
Build from the copy made in B2a: `cd $RUN/hbase-src && mvn clean install -DskipTests -Dhadoop.profile=3.0 && mvn package assembly:single -DskipTests -Dhadoop.profile=3.0`; then `tar xzf hbase-assembly/target/hbase-2.6.7-bin.tar.gz -C $RUN && export HBASE_HOME=$RUN/hbase-2.6.7`.
Daemons (pseudo-distributed, local filesystem): HQuorumPeer (HBase-managed ZooKeeper), HMaster, one HRegionServer.
`$HBASE_HOME/conf/hbase-env.sh` additions:
```
export JAVA_HOME=<jdk8>
export HBASE_HEAPSIZE=4g
export HBASE_MANAGES_ZK=true
export HBASE_LOG_DIR=$RUN/logs
export HBASE_PID_DIR=$RUN/pids
export HBASE_REGIONSERVER_OPTS="$HBASE_REGIONSERVER_OPTS -XX:MaxDirectMemorySize=4g"
```
`$HBASE_HOME/conf/hbase-site.xml` (fixed part):
```
hbase.cluster.distributed                      true
hbase.rootdir                                  file://$RUN/root
hbase.tmp.dir                                  $RUN/tmp
hbase.zookeeper.property.dataDir               $RUN/zk
hbase.unsafe.stream.capability.enforce         false
hbase.regionserver.handler.count               10
hbase.ipc.server.callqueue.handler.factor      0.1        (→ 1 general call queue)
hbase.ipc.server.callqueue.type                fifo       (default, explicit)
hbase.ipc.server.callqueue.read.ratio          0          (default, explicit)
hbase.ipc.server.max.callqueue.size            1073741824 (default, explicit; changed only in control C1)
hbase.coprocessor.user.region.classes          SleepObserver
sleep.ms                                       3600000
hbase.ipc.server.max.callqueue.length          <L, per run>
```
(write `$RUN` literally expanded in the XML.) Netty allocator left at default (pooled).
Coprocessor `SleepObserver` (holds every handler that executes a user-table Put, so the queue fills and never drains; `hbase:meta` is a system table and is not affected): `$RUN/cp/SleepObserver.java`
```java
import java.io.IOException; import java.util.Optional;
import org.apache.hadoop.hbase.CoprocessorEnvironment;
import org.apache.hadoop.hbase.client.Put;
import org.apache.hadoop.hbase.coprocessor.*;
import org.apache.hadoop.hbase.wal.WALEdit;
public class SleepObserver implements RegionCoprocessor, RegionObserver {
  private long ms;
  @Override public void start(CoprocessorEnvironment env) { ms = env.getConfiguration().getLong("sleep.ms", 3600000L); }
  @Override public Optional<RegionObserver> getRegionObserver() { return Optional.of(this); }
  @Override public void prePut(ObserverContext<RegionCoprocessorEnvironment> c, Put p, WALEdit e) throws IOException {
    try { Thread.sleep(ms); } catch (InterruptedException ie) { Thread.currentThread().interrupt(); throw new IOException(ie); }
  }
}
```
(`RegionCoprocessorHost.java:950` calls the 3-argument `prePut`.) Build: `cd $RUN/cp && javac -cp "$($HBASE_HOME/bin/hbase classpath)" SleepObserver.java && jar cf $HBASE_HOME/lib/sleep-observer.jar SleepObserver.class`.
Client `$RUN/cp/QueueFiller.java` (async client, W requests in flight, each a Put of V bytes to a distinct row; one connection → one Netty channel → dispatch from one event-loop thread):
```java
import java.util.concurrent.*; import java.util.concurrent.atomic.AtomicLong; import java.util.Random;
import org.apache.hadoop.conf.Configuration; import org.apache.hadoop.hbase.*; import org.apache.hadoop.hbase.client.*; import org.apache.hadoop.hbase.util.Bytes;
public class QueueFiller {
  public static void main(String[] a) throws Exception {
    TableName tn = TableName.valueOf(a[0]); int w = Integer.parseInt(a[1]); int v = Integer.parseInt(a[2]); long durMs = Long.parseLong(a[3]) * 1000;
    Configuration conf = HBaseConfiguration.create();
    conf.setInt("hbase.client.retries.number", 1000);
    conf.setLong("hbase.client.operation.timeout", 7200000L);
    conf.setLong("hbase.rpc.timeout", 7200000L);
    conf.setLong("hbase.client.pause.server.overloaded", 200L);
    byte[] val = new byte[v]; new Random(1).nextBytes(val);
    Semaphore sem = new Semaphore(w); AtomicLong seq = new AtomicLong(); long end = System.currentTimeMillis() + durMs;
    AsyncConnection c = ConnectionFactory.createAsyncConnection(conf).get();
    AsyncTable<?> t = c.getTable(tn);
    while (System.currentTimeMillis() < end) {
      if (!sem.tryAcquire(1, TimeUnit.SECONDS)) continue;
      byte[] row = Bytes.toBytes(String.format("r%010d", seq.getAndIncrement()));
      t.put(new Put(row).addColumn(Bytes.toBytes("f"), Bytes.toBytes("q"), val)).whenComplete((r, e) -> sem.release());
    }
    System.out.println("issued=" + seq.get()); System.exit(0);
  }
}
```
Build: `javac -cp "$($HBASE_HOME/bin/hbase classpath)" QueueFiller.java`; run: `java -Xmx3g -cp "$RUN/cp:$($HBASE_HOME/bin/hbase classpath)" QueueFiller cq <W> <V> <seconds>`.
Data/log dirs all under `$RUN` (local disk); disk use is small (no Put ever completes).

**B3b. Knobs.** `hbase.ipc.server.max.callqueue.length` L ∈ {unset, 50, 250, 1000} in `hbase-site.xml`, full restart (`stop-hbase.sh` / `start-hbase.sh`) per value because line 169 runs only at RS start. Value V = 512 KiB (524288 B) so held memory is large against heap noise: L × V = 25, 125, 500 MiB; with 10 running calls the byte total stays ≤ 1010 × 0.5 MiB ≈ 505 MiB < 1 GiB byte cap, so the count cap is the binding one. Online step: start at L = 50 (hard 250), then edit the file to 200 and `update_config`, then to 400 and `update_config` (exceeds hard 250 → refused). Controls: C1 L = 1000 with `hbase.ipc.server.max.callqueue.size` = 134217728 (128 MiB, restart); C2 L = 1000 with W = 300 (offered load below the cap).

**B3c. Workload.** Table `cq`, family `f` (created once: `echo "create 'cq','f'" | $HBASE_HOME/bin/hbase shell -n`). QueueFiller with in-flight window W = 1.5 × (L + 10), minimum 200: unset → 200, L=50 → 200, L=250 → 400, L=1000 → 1600; online run W = 500. Arithmetic: the first 10 Puts go to the 10 handlers (fast path) and sleep for 1 h; the next L are queued; the remaining W − 10 − L are rejected with CallQueueTooBigException and retried, and are rejected again because nothing drains. So the queue reaches L within seconds and stays there. Client data in flight ≤ W × V = 800 MiB for L = 1000 (client `-Xmx3g`). Duration: 300 s per run (online run: 420 s).

**B3d. Observables and instruments.** RS pid: `PID=$(jps | awk '/HRegionServer/{print $1}')`. Every 10 s during the run, append to `$RUN/samples-L<L>.csv`:
- `curl -s 'http://localhost:16030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=IPC'` → `numCallsInGeneralQueue` (queued count, the operand summed over queues), `queueSize` (bytes of queued + running calls, Σ `getSize()`), `numActiveGeneralHandler`, `exceptions.callQueueTooBig`, `nettyDirectMemoryUsage` (Netty pooled direct arena memory, `DirectMemoryUtils.java:97-101`);
- `grep VmRSS /proc/$PID/status`.
At baseline (before the filler) and at t = 120 s and 240 s of the run:
- `jcmd $PID GC.class_histogram | tail -1` → live heap total after a full GC;
- `jcmd $PID GC.heap_info`.
Held memory M = live heap total + `nettyDirectMemoryUsage`; ΔM = M(run) − M(baseline).
From the RS log (`$RUN/logs/hbase-*-regionserver-*.log`): the line `Instantiated default.FPBQ.Fifo with queueClass=… numCallQueues=1, maxQueueLength=<L or 100>, handlerCount=10` (`RpcExecutor.java:203-206`), and in the online run the WARN `Requested soft limit 400 exceeds queue hard limit/capacity 250`.
Not directly observable: the queue's hard capacity (only via the log and the online-refusal WARN), the split of one call's memory between heap (parsed protobuf) and Netty buffers, and how much of a pooled Netty chunk is in use (the metric reports arena chunk memory, so it can be up to one chunk above the bytes in use).

**B3e. Procedure.**
1. Build and configure as in B3a; `cd $RUN/cp` and build `SleepObserver` and `QueueFiller`.
2. For each L in {unset, 50, 250, 1000}:
   a. Set (or remove) the L property in `hbase-site.xml`.
   b. `$HBASE_HOME/bin/start-hbase.sh`; wait until `echo "status" | hbase shell -n` shows 1 live server; first time only, create `cq`.
   c. Check the RS log line `Instantiated default.FPBQ.Fifo … numCallQueues=1, maxQueueLength=…`.
   d. Idle 60 s; take the baseline (JMX, RSS, `GC.class_histogram`, `GC.heap_info`).
   e. Start the sampler loop (10 s), then `java … QueueFiller cq <W> 524288 300`.
   f. At t = 120 s and 240 s take `GC.class_histogram` and `GC.heap_info`.
   g. After the filler exits: `$HBASE_HOME/bin/stop-hbase.sh`; if `jps` still shows HRegionServer/HMaster/HQuorumPeer after 180 s, `kill <pid>`, then `kill -9` after 60 s more. `jps` must show none before the next value.
3. Online run: L = 50 in the file, start, baseline, filler with W = 500 for 420 s. At t = 120 s set L = 200 in `hbase-site.xml` and `echo "update_config '<host>,16020,<startcode>'" | hbase shell -n` (server name from `status 'simple'`); at t = 270 s set L = 400 and `update_config` again; sample throughout; stop as in 2g.
4. Controls C1 and C2 as single runs with the same steps (C1: L = 1000, `hbase.ipc.server.max.callqueue.size` = 134217728, W = 1600; C2: L = 1000, W = 300).
5. Clean up per B4.

**B3f. Predictions.** V = 524288 B; frame size per call ≈ V + ~200 B; 10 running calls always.

| Run | numCallsInGeneralQueue (plateau) | queueSize (plateau) | ΔM | callQueueTooBig |
|---|---|---|---|---|
| L unset (soft 100, hard 250) | 100 | ≈ 110 × 0.5 MiB ≈ 55 MiB | ≈ 50–150 MiB | grows (≥ 90 by first retry round) |
| L = 50 | 50 | ≈ 30 MiB | ≈ 25–75 MiB | grows (≥ 140) |
| L = 250 | 250 | ≈ 130 MiB | ≈ 125–375 MiB | grows (≥ 140) |
| L = 1000 | 1000 | ≈ 505 MiB | ≈ 500–1500 MiB | grows (≥ 590) |
| C1 (byte cap 128 MiB, L = 1000) | ≈ 245 (≤ 128 MiB / 0.5 MiB − 10) | ≤ 128 MiB | ≈ 120–375 MiB | grows |
| C2 (W = 300, L = 1000) | 290 (= W − 10) | ≈ 150 MiB | ≈ 145–435 MiB | ≈ 0 |
| Online: 50 → 200 → 400 | 50, then 200 within ~60 s of the first `update_config`, then stays 200 (WARN logged) | 30 → 105 MiB → 105 MiB | follows count | grows |

Relations: queued count equals L exactly (one dispatching thread) and stays flat for the whole run while `exceptions.callQueueTooBig` keeps rising; ΔM(1000)/ΔM(250) between 3 and 5; ΔM / (queued × V) between 0.8 and 3 (frame in a Netty buffer plus parsed copies; pooled chunks). The claim is wrong if numCallsInGeneralQueue exceeds L (or exceeds 250 with L ≤ 250), keeps growing with W, or if ΔM does not scale with L.

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| Queued count plateaus at L for each L; queueSize and ΔM scale with L (≈ 4× from 250 to 1000); rejections keep rising | Claim confirmed: the key caps RS memory held by waiting requests. |
| Queued count > L (single client connection), or keeps growing with time / W | Claim refuted: the count limit is not enforced on the real path. |
| Queued count = L but ΔM flat across L (while C2 and L=1000 differ from baseline by < 25 MiB) | Count cap works but queued calls do not hold memory proportional to size — memory claim refuted (or instrument blind; check C1/C2). |
| ΔM flat in all runs including C2 | Instrument does not see request memory (e.g. buffers outside `nettyDirectMemoryUsage` and heap); use RSS / NMT instead; not confirmed. |
| C1 plateaus at ≈ 245 queued / ≤ 128 MiB with L = 1000 | Byte cap binds before the count cap, as traced (A4): positive control that the same workload moves usage to a known cap. |
| C2 queued = W − 10 < L, rejections ≈ 0 | The plateau in the main runs is due to the cap, not to the client's window. |
| Queued count never reaches L in a main run (rejections ≈ 0) | Limit not reached; run void (raise W, check handlers are stuck: `numActiveGeneralHandler` = 10). |
| Online: 200 not reached after `update_config` | Soft limit not reloaded online (check RS log for config reload); not a refutation of the restart path. |
| Online: queue grows past 250 after setting 400 | Hard capacity from line 169 not enforced; refutes A3. |

**B3h. Controls.** Baseline before each run; one queue so the per-queue limit equals the total; one client connection so one dispatching thread (no overshoot); handlers held in `prePut` so nothing drains and memstore/WAL do not grow; byte cap left at 1 GiB with L × V well below it (C1 shows what happens when it binds); C2 separates "offered load" from "cap"; full GC before heap readings; restart between L values so pooled Netty chunks from an earlier run do not carry over.

**B4. Risks and cleanup.**
- Disk: everything under `$RUN` on local `/mydata` (build ~5 GB with `~/.m2`, distribution ~400 MB, logs/ZK/rootdir < 1 GB). No shared storage; never build in `~/hbase-2.6.7` or the repository.
- Memory: RS up to 4 GB heap + up to 4 GB direct, client 3 GB, test JVM 3 GB (not concurrently with the cluster).
- Ports: 2181 (ZK), 16000/16010 (Master), 16020/16030 (RS); check they are free first (`ss -ltnp | grep -E ':(2181|1600[0-9]|1602[0-9]|1603[0-9])'`); if another user's HBase is on them, change the ports in `hbase-site.xml` (`hbase.zookeeper.property.clientPort`, `hbase.master.port`, `hbase.master.info.port`, `hbase.regionserver.port`, `hbase.regionserver.info.port`) and the JMX URL.
- Leftovers: handlers sleeping in `prePut` can slow RS shutdown; use the kill fallback in B3e 2g. Kill any QueueFiller still running. Finish with `jps` showing no HMaster, HRegionServer, HQuorumPeer, QueueFiller, or surefire JVM.
- Cleanup: `rm -rf $RUN/root $RUN/zk $RUN/tmp $RUN/pids`; keep `$RUN/logs` and the samples CSVs for the results; remove `$RUN/hbase-src` and the distribution when done if space is needed.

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
hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/ServerCall.java (grep)
hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/NettyRpcServer.java
hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/NettyServerRpcConnection.java
hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/NettyRpcFrameDecoder.java (grep)
hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/NettyRpcServerRequestDecoder.java
hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/HeapByteBufAllocator.java
hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/AdaptiveLifoCoDelCallQueue.java (grep)
hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/RandomQueueBalancer.java
hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/MetricsHBaseServerWrapperImpl.java
hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/FifoRpcScheduler.java (grep)
hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/MasterFifoRpcScheduler.java (grep)
hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/MetaRWQueueRpcExecutor.java (grep)
hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/RpcServerFactory.java (grep)
hbase-server/src/main/java/org/apache/hadoop/hbase/util/DirectMemoryUtils.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegionServer.java (registerConfigurationObservers)
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RSRpcServices.java (grep)
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/SimpleRpcSchedulerFactory.java (grep)
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegion.java (grep)
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RegionCoprocessorHost.java (grep)
hbase-server/src/main/java/org/apache/hadoop/hbase/coprocessor/RegionObserver.java (prePut)
hbase-server/src/main/java/org/apache/hadoop/hbase/coprocessor/CoprocessorHost.java (grep)
hbase-hadoop-compat/src/main/java/org/apache/hadoop/hbase/ipc/MetricsHBaseServerSource.java
hbase-hadoop-compat/src/main/java/org/apache/hadoop/hbase/metrics/ExceptionTrackingSource.java (grep)
hbase-client/src/main/java/org/apache/hadoop/hbase/client/ConnectionConfiguration.java (grep)
hbase-client/src/main/java/org/apache/hadoop/hbase/client/RawAsyncTableImpl.java (grep)
hbase-common/src/main/java/org/apache/hadoop/hbase/HConstants.java (grep)
hbase-common/src/main/resources/hbase-default.xml
hbase-server/src/test/java/org/apache/hadoop/hbase/ipc/TestRpcExecutor.java
hbase-server/src/test/java/org/apache/hadoop/hbase/ipc/TestSimpleRpcScheduler.java
conf/hbase-env.sh (grep)
pom.xml (surefire settings)

## D. Stage-4 feedback

none yet

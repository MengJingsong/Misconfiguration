# hbase.ipc.server.max.callqueue.length — verification solution  <!-- file: cases/hbase.ipc.server.max.callqueue.length-dispatch-currentQueueLimit--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | Given target: [`RpcExecutor.java:470`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/RpcExecutor.java#L470) (`currentQueueLimit = newQueueLimit;` in `resizeQueues`). Line 470 is not itself an if statement: it installs the soft limit after the guard [`RpcExecutor.java:463`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/RpcExecutor.java#L463) (`if (newQueueLimit > queueHardLimit)`). The value it writes is the limit-side operand of the main enforcement check, [`BalancedQueueRpcExecutor.java:59`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/BalancedQueueRpcExecutor.java#L59) (`if (queue.size() >= currentQueueLimit)` in `dispatch`), which this file uses for `[function]` = `dispatch`, `[operand]` = `currentQueueLimit`. |
| Pinned source | `rel/2.6.7` |
| Session / date | autonomous agent, 2026-12-07 |
| Estimate | `positive`. The key caps, per call queue, the number of parsed-but-not-yet-running RPC calls; every queued call pins its whole request frame (Netty pooled direct buffer, protobuf parsed with aliasing), so the memory held by the general call queue is bounded by about `numCallQueues × limit × request size`, and line 470 moves that bound online within the hard capacity fixed at startup. It caps a count, not bytes, so the byte bound scales with request size. |
| Ground | — |

## A. Constraint trace

**A1. The constraint.**
- Name: `hbase.ipc.server.max.callqueue.length` (general call queue). Kind: configuration key.
  First declared as `RpcScheduler.IPC_SERVER_MAX_CALLQUEUE_LENGTH`:
  [`RpcScheduler.java:32-33`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/RpcScheduler.java#L32-L33).
  Sibling keys resolved by the same code by executor name (`resizeQueues`, RpcExecutor.java:451-459):
  `hbase.ipc.server.priority.max.callqueue.length` (executor names containing "priority", including
  `metaPriority`), `hbase.ipc.server.replication.max.callqueue.length`,
  `hbase.ipc.server.bulkload.max.callqueue.length` (RpcScheduler.java:34-39). This file tests the general one.
- No entry in `hbase-common/src/main/resources/hbase-default.xml` (checked: only
  `hbase.ipc.server.callqueue.handler.factor` 0.1 and `hbase.regionserver.handler.count` 30 are there).
- Unit: number of calls per call queue (not bytes, not total across queues).
- Default: unset → `UNDEFINED_MAX_CALLQUEUE_LENGTH = -1` (SimpleRpcScheduler.java:70-71,
  RpcExecutor.java:61), then derived in the `RpcExecutor` constructor (RpcExecutor.java:162-167):
  `limit = (handlerCount / numCallQueues) × DEFAULT_MAX_CALLQUEUE_LENGTH_PER_HANDLER (10, RpcServer.java:114)`,
  with `numCallQueues = max(1, round(handlerCount × hbase.ipc.server.callqueue.handler.factor))`
  (RpcExecutor.java:209-211). For the RegionServer defaults (30 handlers, factor 0.1): 3 queues, limit
  10 × 10 = 100 per queue (300 total).
- Derived second limit: `queueHardLimit = max(initial limit, DEFAULT_CALL_QUEUE_SIZE_HARD_LIMIT = 250)`
  (RpcExecutor.java:59, 169); it is the capacity of the underlying queue object (`LinkedBlockingQueue(queueHardLimit)` for fifo,
  RpcExecutor.java:197-200; `BoundedPriorityBlockingQueue` for deadline, 171-175) and is `final`.
- Set in `hbase-site.xml` of the RegionServer (and HMaster, which builds the same scheduler). Startup value
  needs a restart. Online change: edit `hbase-site.xml` on the server and run `update_config '<servername>'`
  / `update_all_config` in `hbase shell`; this reaches line 470 through
  `HRegionServer.updateConfiguration` (HRegionServer.java:3948-3953, `conf.reloadConfiguration()` +
  `notifyAllObservers`) → `RSRpcServices.onConfigurationChange` (RSRpcServices.java:1346-1349; registered
  at HRegionServer.java:2464) → `RpcServer.onConfigurationChange` (RpcServer.java:321-325) →
  `SimpleRpcScheduler.onConfigurationChange` → `resizeQueues` for every executor (SimpleRpcScheduler.java:149-162).
  An online value above `queueHardLimit` is refused (warning logged, old value kept; RpcExecutor.java:463-469).
- Read by: the RPC server of each RegionServer (and HMaster) process, in `SimpleRpcScheduler`, the default
  scheduler (`SimpleRpcSchedulerFactory.create`, SimpleRpcSchedulerFactory.java:47-57).

**A2. What it caps.** Daemon memory held by RPC requests that have been fully read and parsed but are waiting
for a handler: each queued `CallRunner` → `ServerCall` keeps the request frame. With the default Netty RPC
server (`RpcServerFactory.java:56`), the frame is a retained slice of a buffer from
`PooledByteBufAllocator.DEFAULT` (NettyRpcServer.java:290-316, direct by default) taken at
NettyRpcFrameDecoder.java:101, released only by the call's cleanup (`callCleanup = () -> buf.release()`,
NettyServerRpcConnection.java:86); the protobuf param is parsed with aliasing (ServerRpcConnection.java:412),
so it references that buffer rather than copying. The quantity compared against the limit is
`queue.size()`, the number of `CallRunner`s in the one queue chosen for this call.

**A3. Mechanism.**
1. Startup: `SimpleRpcScheduler` reads the key (SimpleRpcScheduler.java:70-71) and passes it to the general
   executor: `FastPathBalancedQueueRpcExecutor("default.FPBQ", …)` for fifo/codel (default fifo) when
   `hbase.ipc.server.callqueue.read.ratio` is 0 (SimpleRpcScheduler.java:88-104); `FastPathRWQueueRpcExecutor`
   when read ratio > 0. The constructor sets `currentQueueLimit` and `queueHardLimit` (RpcExecutor.java:164-169).
2. Online: `resizeQueues` (RpcExecutor.java:450-471) picks the key by executor name, reads
   `newQueueLimit = conf.getInt(key, current)`, refuses it if above the hard limit at
   [`RpcExecutor.java:463`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/RpcExecutor.java#L463)
   and stores it at
   [`RpcExecutor.java:470`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/RpcExecutor.java#L470)
   (`volatile`, RpcExecutor.java:111). A missing key keeps the current value. Lowering it does not evict queued calls.
3. Per request: Netty reads the whole frame; `ServerRpcConnection.processRequest` first applies the
   byte cap `hbase.ipc.server.max.callqueue.size` (ServerRpcConnection.java:581-590), parses, creates the
   `CallRunner` (whose constructor adds the call size to `callQueueSizeInBytes`, CallRunner.java:63-70) and
   calls `scheduler.dispatch` (ServerRpcConnection.java:656).
4. `FastPathBalancedQueueRpcExecutor.dispatch` (FastPathBalancedQueueRpcExecutor.java:66-74): limit 0 → reject;
   an idle handler → the call is handed over directly, **bypassing the queue and the length check**; otherwise
   `BalancedQueueRpcExecutor.dispatch`, the check
   [`BalancedQueueRpcExecutor.java:59`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/BalancedQueueRpcExecutor.java#L59):
   `queue.size() >= currentQueueLimit` → return false; else `queue.offer` (which also fails at the hard capacity).
   Same check for the read/write split at RWQueueRpcExecutor.java:153 (`dispatchTo`).
5. On false: `callQueueSizeInBytes` is decremented, `exceptions.callQueueTooBig` metric incremented, the client
   gets `CallQueueTooBigException` ("Call queue is full on …, too many items queued ?") and retries
   (ServerRpcConnection.java:659-666); the frame is released once the error response is sent.
6. Overshoot / bypass: size-then-offer is not atomic, so concurrent Netty event-loop threads dispatching to the same queue
   can exceed the limit by up to (dispatching threads − 1) (comment at BalancedQueueRpcExecutor.java:58); calls taken
   by handlers (running, ≤ handler count) are outside the count; the request was already fully read before the check
   ("a bit late", ServerRpcConnection.java:578-579), so rejected requests use memory transiently; the cap is per queue, total = `numCallQueues × limit`.

**A4. Other consumers.** Running calls (≤ handlers) and their responses (Netty outbound, governed by the
watermarks/`maxOutboundBytesExceeded` keys); frames being accumulated by the decoder (≤ one per connection, bounded
by `hbase.ipc.max.request.size`, 256 MiB default); the byte cap `hbase.ipc.server.max.callqueue.size`
(1 GiB default, RpcServer.java:153, 285-286) over queued + running bytes; other executors' queues (priority,
replication, meta-transition, bulkload) with their own keys; memstore, block cache, everything else in the heap.

**A5. Evidence beyond the source.** In-tree tests that exercise the same code: `TestSimpleRpcScheduler#testSoftAndHardQueueLimits`
(hbase-server/src/test/java/org/apache/hadoop/hbase/ipc/TestSimpleRpcScheduler.java:547-582: limit 5 → 0 → 1 via
`onConfigurationChange`), `TestFastFail` (client/TestFastFail.java:288-302, limit 0 online). Neither measures memory. No
reference-guide entry found for the key in the tree's docs; no JIRA relied on.

## B. Verification solution

**B1. Claim under test.** With fifo queues, the number of calls waiting in each general call queue never exceeds
`hbase.ipc.server.max.callqueue.length` (plus at most the number of concurrent dispatching threads − 1), so the RegionServer
memory pinned by queued requests is ≤ `numCallQueues × limit × request size` and moves with the limit, including after an online
lowering or raising (up to the hard limit fixed at startup); an online value above the hard limit has no effect. Refuted if the
queued count or the pinned memory exceeds that bound, or does not change when the limit changes.

### B2. Unit tier

> **A1 (stage-4 audit, 2026-12-08) — reading of B1.** "Request size" in B1 is read as the bytes one queued request
> pins in the RegionServer, counted from source: the Netty frame is a `readRetainedSlice` of the decoder's cumulation
> buffer (`NettyRpcFrameDecoder.java:103`), which grows by powers of two (`calculateNewCapacity`, threshold 4 MiB), so a
> 1 MiB + ~0.2 KiB put frame pins one 2 MiB buffer (2,097,152 B; r = 2.0); the parsed request aliases it
> (`ServerRpcConnection.java:400-413`). The filed B3f "nettyDirectMemoryUsage − baseline ≈ (L+4)–2(L+4) MiB" already
> allows r ≤ 2. The bound tested is therefore memory ≤ numCallQueues × (L + running) × pinned bytes per request and
> moving with L. The claim, the knob and the conclusions are unchanged.

**B2a. Environment and build.** JDK 8, Maven ≥ 3.5. Copy the source to local disk first:
`rsync -a ~/hbase-2.6.7/ $WORK/hbase-src/` (`$WORK` on local disk, ≥ 15 GiB free); all commands from `$WORK/hbase-src`.
Build: `mvn -pl hbase-server -am install -DskipTests -Dhadoop.profile=3.0`. New test file
`hbase-server/src/test/java/org/apache/hadoop/hbase/ipc/TestO54CallQueueLength.java` (same package, so it can read the
protected `currentQueueLimit`, `queueHardLimit`, `numCallQueues`, `getQueues()` and use the package-private
`CallRunner(RpcServerInterface, RpcCall)` constructor). JUnit 5 as the neighbouring tests:
`@Tag(RPCTests.TAG) @Tag(MediumTests.TAG)`. Run:
`mvn -pl hbase-server test -Dtest=TestO54CallQueueLength -Dhadoop.profile=3.0 -Dsurefire.Xmx=2g`.

> **A2 (stage-4 audit, 2026-12-08) — B2a runbook.** Replaces the build line: the source copy is made with
> `copy-source.sh pc99:<run>/src` (rel/2.6.7 from the repository, local disk); **no `mvn install`** (it would overwrite the
> shared `~/.m2`; all modules are already there as 2.6.7). The probe is copied to
> `hbase-server/src/test/java/org/apache/hadoop/hbase/ipc/TestO54CallQueueLength.java` (stage-4 harness) and run online:
> `mvn -B -pl hbase-server test -Dtest=TestO54CallQueueLength -Dhadoop.profile=3.0 -Dsurefire.Xmx=2g -DfailIfNoTests=false
> -Dsurefire.failIfNoSpecifiedTests=false` (no `-DargLine`: it would replace `${hbase-surefire.argLine}`), then the upstream
> `TestSimpleRpcScheduler` the same way as a regression reference (recorded only). Results are read from the surefire
> counts, not Maven's exit code. Script: `unit-run.sh` (precheck = test-compile; instcheck = reduced mode with values outside
> the design, `-Do54.mode=instcheck`; run).

**B2b. Knobs.** The value passed as `maxQueueLength` / set as `hbase.ipc.server.max.callqueue.length` in the test
`Configuration`:
- Startup values L0 ∈ {5, 100, 300} (below, inside, above the 250 hard-limit floor) plus unset (−1) with handlerCount 30.
- Online sequence on one executor built with L0 = 100 (hard = 250): 20 → 400 (above hard) → 240 → key removed → 0.
Fifo queue type (`hbase.ipc.server.callqueue.type=fifo`), handlerCount 10 → 1 queue (round(10 × 0.1) = 1), except the default-derivation check.

**B2c. Workload.** A test-local `static class FatCall extends CallRunner { final byte[] payload; FatCall(int n){ super(null, null); payload = new byte[n]; } }`
(null server: no size accounting; null call is fine because the one-queue balancer `ONE_QUEUE` ignores the call, RpcExecutor.java:308-314).
Payload 1 MiB. Executor: `new BalancedQueueRpcExecutor("default.BQ", 10, L0, null, conf, null)`, **not started** (no handlers,
so nothing drains). Each phase offers N = 400 `FatCall`s via `executor.dispatch(c)`, keeping no reference to rejected ones.
400 > every limit tested, so the limit is always reached. Drain = `executor.getQueues().get(0).clear()` (simulates handlers).
Concurrency sub-case: L0 = 50, 8 threads each dispatch 100 calls simultaneously (start latch).

**B2d. Observables and instruments.** (1) `accepted` = count of `true` returns; (2) `executor.getQueueLength()` (the check's
operand summed over queues); (3) `executor.currentQueueLimit`, `executor.queueHardLimit`, `executor.numCallQueues`;
(4) retained heap: `System.gc()` ×3 with 200 ms sleeps, then `MemoryMXBean.getHeapMemoryUsage().getUsed()` minus a baseline
taken the same way before the phase. Print one line per phase: `phase L accepted queueLen heapDeltaMiB`. Heap delta is
approximate (±16 MiB GC noise); in-JVM it cannot show Netty direct memory, which the cluster tier covers.

**B2e. Procedure.**
1. Default derivation: `new BalancedQueueRpcExecutor("default.BQ", 30, -1, null, conf, null)` → record numCallQueues, currentQueueLimit, queueHardLimit.
2. For L0 ∈ {5, 100, 300}: new executor (handlerCount 10), dispatch 400, record; drain; discard executor.
3. Online sequence on one executor with L0 = 100:
   a. dispatch 400 → record. b. `conf.setInt(key, 20); executor.resizeQueues(conf)`; dispatch 50 → record (no drain).
   c. drain; dispatch 400 → record. d. set 400, resize; dispatch 400 → record; also record currentQueueLimit.
   e. set 240, resize; dispatch 400 → record. f. `conf.unset(key)`, resize → record currentQueueLimit.
   g. set 0, resize; drain; dispatch 10 → record.
4. Concurrency sub-case (L0 = 50, 8 threads × 100) → record queue length; repeat 20 times, record max.

> **A3 (stage-4 audit, 2026-12-08) — B2c–B2e instruments and procedure.** (i) Heap is read TLAB-free with
> `jcmd <own pid> GC.class_histogram` (live objects after a full GC; `System.runFinalization()` + `System.gc()` twice
> first), `Total` bytes, instead of `MemoryMXBean…getUsed()` (TLAB/eden-granular; orders 16, 26). (ii) A discarded warm-up
> arm W (L0 = 100, 400 × 1 MiB, drained) runs first; every baseline is taken after it (order 7). (iii) Step 2 adds a
> reading after each drain (`clear()` + GC) against that step's baseline — the B2h drain control, now banded. (iv) Step 3
> uses one baseline (empty executor, before 3a) for every row a–g; 3g (drained, limit 0) is the step-3 drain control.
> (v) Step 4 dispatches `FatCall(0)` (a count-only race; a 1 MiB allocation per call would only slow the threads), with a
> fresh executor per repeat and a `CountDownLatch` start. (vi) The step-3d hard-limit refusal is read from the
> `RpcExecutor` WARN line in the surefire output (`Requested soft limit 400 exceeds queue hard limit/capacity 250`).
> Retained bytes per queued call, counted: `byte[1048576]` 1,048,592 B + `FatCall` 40 B + `LinkedBlockingQueue$Node` 24 B
> = **1,048,656 B**; nothing else is retained (null server: no size accounting; no Mockito).

**B2f. Predictions.**
- Step 1: numCallQueues 3, currentQueueLimit 100, queueHardLimit 250.
- Step 2: L0 = 5 → accepted 5, heap Δ ≈ 5 MiB; L0 = 100 → 100, ≈ 100 MiB; L0 = 300 → 300 (hard = 300), ≈ 300 MiB. accepted = min(400, L0) exactly.
- Step 3: a 100 / ≈100 MiB; b accepted 0, queueLen stays 100 (no eviction), heap still ≈100 MiB; c 20 / ≈20 MiB;
  d currentQueueLimit stays 20, accepted 0, queueLen 20; e accepted 220, queueLen 240, ≈240 MiB; f limit stays 240; g accepted 0.
- Step 4: queueLen ∈ [50, 57] every repetition (≤ L + threads − 1).
- Heap Δ / 1 MiB ≈ queueLen within ±16 MiB in every row.

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| accepted = min(N, L) and heap Δ ≈ L MiB for each L | mechanism works as traced; supports claim |
| accepted > L in a single-threaded phase, or heap Δ ≫ queueLen MiB | claim wrong (check not enforced / other retention) |
| step 3b queueLen drops below 100 | lowering evicts; trace (A3.2) wrong, claim still holds |
| step 3d limit becomes 400 or accepted > 0 | hard-limit guard at line 463 not effective; claim wrong in that part |
| step 3e accepted ≠ 220 | online raise below hard limit not applied |
| step 4 queueLen > 57 | overshoot larger than traced |
| heap Δ flat (≈0) while accepted moves | payload not retained (test bug, e.g. JIT/escape) — fix test, not a reading |

> **A4 (stage-4 audit, 2026-12-08) — B2f/B2g frozen bands and verdict mapping** (script `analyze_unit.py`).
> Counts exact as B2f: S1 3/100/250; S2 accepted = queueLen = min(400, L0), hard = max(L0, 250), first refusal at
> call L0 + 1; S3 a 100/100, b 0/100, c 20/20, d limit stays 20 and 0/20, e 220/240, f limit stays 240, g limit 0 and 0/0;
> S4 queueLen ∈ [50, 57] in all 20 repeats. Heap (every S2 and S3 row): Δ`Total` = queueLen × 1,048,656 B ± 16 MiB (the
> filed tolerance; covers surefire/JUnit/logging live objects between two readings, measured < 0.2 MiB in the instrument
> check). Drain rows: queueLen 0 and |Δ| ≤ 16 MiB. WARN line for 400: exactly 1. Not banded (recorded only): W, the
> `[B` and `FatCall` columns, `TestSimpleRpcScheduler`.
> **Verdict mapping.** Not confirmed (invalid) if the surefire counts are not 1/0/0/0, `O54-END` or an expected line is
> missing, or a 1 MiB row with ≥ 50 accepted calls retains < 50 % of its payload (the B2g "heap flat" row: test bug).
> Refuted — does not cap if a single-threaded count exceeds its limit, the step-3d guard fails (limit 400 or accepted > 0),
> an online change is not applied (limit after `resizeQueues(20/240/0)`, step e accepted < 220), the race exceeds 57, or
> a heap Δ exceeds queueLen × 1,048,656 B + 16 MiB. Partial — caps on any other miss (step 3b eviction — trace wrong, claim
> holds, B2g row 3; step f; a lower-side heap or drain miss; the WARN count). Confirmed — caps if every band holds.

**B2h. Controls.** Baseline heap before each phase; the same N and payload across all L; the unbounded-capacity contrast L0 = 300
(hard limit grows with it) shows the workload is able to push past 250 when allowed; the step-2 runs at different L act as each
other's control; payload not referenced by the test after dispatch (asserted by heap returning to baseline after `clear()` + GC).

### B3. Cluster tier

**B3a. Environment and build.** One Linux host, pseudo-distributed on the local filesystem: HBase-managed ZooKeeper, one HMaster,
one RegionServer as separate JVMs. JDK 8 (or 11). Build from the local copy (`$WORK/hbase-src`):
`mvn clean install -DskipTests -Dhadoop.profile=3.0` then `mvn package assembly:single -DskipTests -Dhadoop.profile=3.0`; untar
`hbase-assembly/target/hbase-2.6.7-bin.tar.gz` into `$WORK/dist` → `HBASE_HOME=$WORK/dist/hbase-2.6.7`.
Run directory `RUN=$WORK/run` on local disk with ≥ 40 GiB free (`df -h $WORK`).

Coprocessor that makes handlers slow (so calls queue). `$WORK/cp/o54/SlowPutObserver.java`:
```java
package o54;
import java.io.*; import java.util.Optional;
import org.apache.hadoop.hbase.CoprocessorEnvironment;
import org.apache.hadoop.hbase.client.Put;
import org.apache.hadoop.hbase.coprocessor.*;
import org.apache.hadoop.hbase.wal.WALEdit;
public class SlowPutObserver implements RegionCoprocessor, RegionObserver {
  private long sleepMs;
  @Override public Optional<RegionObserver> getRegionObserver() { return Optional.of(this); }
  @Override public void start(CoprocessorEnvironment env) { sleepMs = env.getConfiguration().getLong("o54.sleep.ms", 500); }
  @Override public void prePut(ObserverContext<RegionCoprocessorEnvironment> c, Put put, WALEdit edit) throws IOException {
    if (!"o54".equals(c.getEnvironment().getRegionInfo().getTable().getNameAsString())) return;
    try { Thread.sleep(sleepMs); } catch (InterruptedException e) { Thread.currentThread().interrupt(); throw new InterruptedIOException(); }
  }
}
```
Build: `javac -cp "$($HBASE_HOME/bin/hbase classpath)" -d $WORK/cp/classes $WORK/cp/o54/SlowPutObserver.java && jar cf $HBASE_HOME/lib/o54-cp.jar -C $WORK/cp/classes .`

`$HBASE_HOME/conf/hbase-site.xml` (base; per-phase values in B3b):
```
hbase.cluster.distributed=true
hbase.rootdir=file://$RUN/root
hbase.wal.dir=file://$RUN/wal
hbase.tmp.dir=$RUN/tmp
hbase.zookeeper.property.dataDir=$RUN/zk
hbase.unsafe.stream.capability.enforce=false
hbase.regionserver.handler.count=4            # → 1 general queue (max(1, round(0.4)) = 1)
hbase.ipc.server.callqueue.handler.factor=0.1 # default, stated explicitly
hbase.ipc.server.callqueue.type=fifo
hbase.ipc.server.max.callqueue.length=<L>
hbase.ipc.server.max.callqueue.size=1073741824  # default 1 GiB, stays far above L × 1 MiB
hbase.coprocessor.user.region.classes=o54.SlowPutObserver
o54.sleep.ms=500
```
(written out as `<property>` elements, `$RUN` expanded.) `$HBASE_HOME/conf/hbase-env.sh`:
`export HBASE_MANAGES_ZK=true; export HBASE_LOG_DIR=$RUN/logs; export HBASE_PID_DIR=$RUN/pids;`
`export HBASE_REGIONSERVER_OPTS="-Xms2g -Xmx2g -XX:MaxDirectMemorySize=2g -XX:NativeMemoryTracking=summary";`
`export HBASE_MASTER_OPTS="-Xmx1g"` (do not set `HBASE_HEAPSIZE` there, so the client can set its own). Total ≈ 2 GiB RS heap +
≤ 2 GiB direct + 1 GiB master + 3 GiB client: host needs ≥ 12 GiB free RAM. Before starting, check ports 2181, 16000, 16010, 16020, 16030 are free (`ss -ltn`).

> **A5 (stage-4 audit, 2026-12-08) — B3a runbook.** On pc99: the node's built distribution is copied into the run
> folder (`cp -a /mydata/jingsong-s4-hbase/hbase-2.6.7 <run>/cluster/hbase`; no new build); the coprocessor is compiled
> against `hbase --internal-classpath classpath` (the default `hbase classpath` is the shaded client one) and its jar put in
> the copy's `lib/` as filed. `start-hbase.sh`/`stop-hbase.sh` ssh to localhost, which fails on these nodes: ZooKeeper,
> master and RegionServer are started with `hbase-daemon.sh --config <dir> start …` and stopped with `hbase master stop
> --shutDownCluster` + `hbase-daemon.sh stop zookeeper`, waiting for each JVM pid. Two conf dirs: `conf-master` (common
> keys, `HBASE_MASTER_OPTS=-Xmx1g` as filed) and `conf-rs` (the filed keys + A7's allocator, `HBASE_REGIONSERVER_OPTS` as
> filed; `HBASE_OPTS` unset → CMS, the shipped default). Data: a fresh data dir per restart phase (replaces `truncate`;
> deleted after the phase). PE is the filed command plus `--splitPolicy=org.apache.hadoop.hbase.regionserver.DisabledRegionSplitPolicy`
> (one region for the whole run: 8 MiB/s × 180 s would cross the 256 MiB first split of `SteppingSplitPolicy`), with
> `--config conf-master` and `HBASE_HEAPSIZE=3g`. A sequential warm-up per phase (the same PE command, 1 thread, 5 rows,
> below every limit) creates the table and warms the connection paths before the B0 reading. Script `cluster-run.sh`.

**B3b. Knobs.** `hbase.ipc.server.max.callqueue.length` L:
- Restart phases: unset (derived 4/1 × 10 = 40), 10, 50, 200. (200 × ~1 MiB ≪ 1 GiB byte cap, so the length binds, not the byte cap.)
- Online phase (start with L = 200 → hard 250): edit hbase-site.xml then `echo "update_config '<rs servername>'" | $HBASE_HOME/bin/hbase shell -n`:
  20 → 400 (above hard) → 240.
- Positive control (restart): L = 200 with `hbase.ipc.server.max.callqueue.size=67108864` (64 MiB).
Servername from `echo "status 'simple'" | hbase shell -n` (form `host,16020,startcode`).

**B3c. Workload.** PerformanceEvaluation from the distribution, one shared connection, 300 writer threads, 1 MiB values, one Put per RPC:
```
HBASE_HEAPSIZE=3g $HBASE_HOME/bin/hbase pe \
  -Dhbase.client.retries.number=10000 -Dhbase.rpc.timeout=300000 -Dhbase.client.operation.timeout=3600000 \
  --nomapred --oneCon=true --table=o54 --valueSize=1048576 --autoFlush=true --rows=100000 randomWrite 300
```
(`-D` options must come before the PE options because `ToolRunner` stops parsing at the first non-generic option.) Service rate
≤ 4 handlers / 0.5 s = 8 puts/s; offered concurrency 300 outstanding requests ≫ L + 4 for every L ≤ 250, so the queue saturates
and stays at the limit; the surplus gets `CallQueueTooBigException` and retries. Each phase runs 180 s (`timeout 180 …`), then
`echo "truncate 'o54'" | hbase shell -n`. Disk per phase ≤ 8 MiB/s × 180 s ≈ 1.4 GiB WAL plus flushed HFiles.
First phase creates the table (PE creates `o54` with family `info0`).

> **A9 (stage-4 runbook defect D1, 2026-12-08, after the unit tier and the first cluster phase start) — B3c client heap.**
> The filed `HBASE_HEAPSIZE=3g` cannot run PE with 300 threads: each PE test thread allocates about ten
> `UniformReservoir(1024 * 500)` histograms (`PerformanceEvaluation.java:1315-1330`, 512,000 longs = 4 MiB each), about
> 40 MiB per thread, 11.7 GiB for 300 threads. In run 1 the PE client died with `java.lang.OutOfMemoryError: Java heap
> space` during thread start-up, before sending any put (phase D: `numCallsInGeneralQueue` 0 throughout, no rejection).
> Fix: the PE client runs with `HBASE_HEAPSIZE=16g` (node: 125 GiB RAM). Workload, claim, predictions, bands and the
> conclusions table are unchanged; per the protocol the cluster tier restarts from its beginning (phase D). The unit tier is
> not affected (it ran complete before the defect, under the A1–A8 freeze).

> **A6 (stage-4 audit, 2026-12-08) — B3b/B3e online changes.** `updateConfiguration` has no `@QosPriority`
> (`RSRpcServices.java:3911-3916`), so the shell's `update_config` is a NORMAL_QOS call dispatched to the very general queue
> it is changing; with that queue at its limit it is refused with `CallQueueTooBigException` and competes with 300 PE
> threads for a free slot. The same RPC is therefore sent by `UpdateConf.java` (stage-4 harness) with the RPC header priority
> `ADMIN_QOS` = 100 (> `QOS_THRESHOLD` 10, `AnnotationReadingPriorityFunction.java:185-187`, `SimpleRpcScheduler.java:227`),
> which routes it to the priority executor; the server path is unchanged (`HRegionServer.updateConfiguration` →
> `resizeQueues`). Online phase ON, exact schedule from PE start t0 (PE runs 480 s): L = 200 at start; t0+90 s L = 20;
> t0+180 s L = 400; t0+270 s L = 240; each edits `conf-rs/hbase-site.xml` and then sends the RPC.

**B3d. Observables and instruments.** RegionServer pid from `jps | grep HRegionServer`. Every 5 s:
- `curl -s 'http://localhost:16030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=IPC'` → `numCallsInGeneralQueue` (the check's
  operand), `queueSize` (bytes of queued + running calls), `nettyDirectMemoryUsage` (Netty pooled direct, where queued frames live),
  `exceptions.callQueueTooBig`, `numActiveGeneralHandler`.
- `curl -s 'http://localhost:16030/jmx?qry=java.lang:type=Memory'` (heap used); `grep VmRSS /proc/$pid/status`.
- Once per phase at plateau (t = 120 s): `jcmd $pid VM.native_memory summary` (Netty's no-cleaner direct allocations appear under
  "Internal" on JDK 8 / "Other" on JDK 11) and `jcmd $pid GC.heap_info`.
- After each `update_config`: `grep "Requested soft limit" $RUN/logs/*regionserver*.log`.
Plateau value = median of samples in [60 s, 180 s]. Not directly observable: the per-call retained bytes split between direct and
heap (inferred from `queueSize` vs. `nettyDirectMemoryUsage`); pooled-allocator chunk granularity makes `nettyDirectMemoryUsage` step-wise.

> **A7 (stage-4 audit, 2026-12-08) — B3d instruments.** (i) `hbase.netty.rpcserver.allocator=unpooled` on the
> RegionServer: each frame is then one exact `Unsafe.allocateMemory` buffer, freed on release, and shows in NMT `Internal`
> committed (JDK 8) — the clean per-request instrument of order 51. With the default pooled allocator the frames sit in
> 4 MiB pool chunks (`nettyDirectMemoryUsage` counts whole chunks, freed chunks are kept), so a held 2 MiB buffer reads as
> 2–4 MiB. The count check is unchanged. `nettyDirectMemoryUsage` (pooled DEFAULT only) is recorded only. (ii) JMX is sampled
> every 1 s (values are refreshed at each ~10 s metrics snapshot; order 38); plateau = median over the window, max over
> the window. (iii) NMT `VM.native_memory summary` at B0 (idle, after the warm-up) and at fixed offsets (restart phases
> t0+120 s; ON t0+85, 175, 265, 460 s), each followed by `GC.class_histogram` (recorded only: `Total`, live
> `NettyServerCall`/`CallRunner` counts) and VmRSS (recorded only). (iv) The hard-limit refusal is read from the RS log WARN
> `Requested soft limit 400 exceeds queue hard limit/capacity 250`. Recorded only: the 60-s idle baseline, `numOpenConnections`,
> `numCallsInPriorityQueue`, memstore, NMT total, VmRSS, heap, PE output.

**B3e. Procedure.**
1. Prepare dirs, build, install coprocessor jar, write configs (B3a). `$HBASE_HOME/bin/start-hbase.sh`; wait until `status` shows 1 live server.
2. Baseline: 60 s of samples with no load.
3. For each restart phase (unset, 10, 50, 200, control): set the values in hbase-site.xml, `stop-hbase.sh` (if running), `jps` clean, `start-hbase.sh`,
   wait for 1 live server, run the PE workload 180 s with sampling, then kill PE if still running, `truncate 'o54'`, 30 s idle samples.
4. Online phase: restart with L = 200; start PE (run 400 s total) with sampling; at t = 90 s set L = 20 + `update_config`; at t = 180 s set L = 400 +
   `update_config`; at t = 270 s set L = 240 + `update_config`; stop at 400 s.
5. `stop-hbase.sh`; `jps` must show no HMaster, HRegionServer, HQuorumPeer, PerformanceEvaluation; archive `$RUN/logs` and the samples.

**B3f. Predictions.** Request size s ≈ 1 MiB + < 1 KiB; running calls = 4.

| Phase | numCallsInGeneralQueue plateau | queueSize plateau | nettyDirectMemoryUsage − baseline |
|---|---|---|---|
| unset (derived 40) | 40 (max ≤ 40) | ≈ 44 MiB | ≈ 44–88 MiB |
| L = 10 | 10 | ≈ 14 MiB | ≈ 14–28 MiB |
| L = 50 | 50 | ≈ 54 MiB | ≈ 54–108 MiB |
| L = 200 | 200 | ≈ 204 MiB | ≈ 204–408 MiB |
| control L = 200, size cap 64 MiB | ≤ ~60 | ≤ 64 MiB | ≤ ~130 MiB |
| online 200 → 20 | falls to 20 within ~25 s, stays | ≈ 24 MiB | falls (pool may lag) |
| online → 400 | stays 20; WARN "exceeds queue hard limit/capacity 250" | ≈ 24 MiB | flat |
| online → 240 | rises to 240 | ≈ 244 MiB | ≈ 244–490 MiB |

The single shared connection means one event-loop thread dispatches, so no overshoot is expected (max ≤ L). `exceptions.callQueueTooBig`
rises in every loaded phase. Queued memory ∝ L: ratio of the L = 200 and L = 50 `queueSize` plateaus ≈ 3.8. Heap used changes little with L
(param aliasing). The claim is wrong if the plateau exceeds L, if `queueSize` does not scale with L, or if the online changes do not move it.

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| plateau = L and queueSize ≈ (L + 4)·s for each L; online changes followed | claim confirmed |
| plateau > L (beyond a few) or queueSize ≫ (L + 4)·s | claim wrong (length not capping) |
| plateau < L and callQueueTooBig flat | workload did not saturate (handlers not slowed) — not confirmed; check coprocessor loaded (`RS UI → coprocessors`) |
| queueSize scales with L but nettyDirectMemoryUsage does not | frames not retained in direct memory as traced (A2); look at heap instead |
| online → 400 raises plateau above 250 | hard-limit guard ineffective |
| control phase capped near 64 MiB while L = 200 | byte cap binds as known; confirms workload is able to drive usage to a cap |
| RSS grows without bound across phases | other consumer (A4) — note but separate from this claim |

> **A8 (stage-4 audit, 2026-12-08) — B3f/B3g frozen bands and verdict mapping** (script `analyze_cluster.py`).
> f = one put frame ∈ [1,048,576, 1,049,600] B; held = queued + running (4 handlers); each held frame pins 2 MiB of NMT
> Internal (A1, A7). Per window with limit L — restart phases D (key unset → 40), L10, L50, L200: [t0+60, t0+180);
> ON: S200 [60, 90), S20 [150, 180), S400 [195, 270), S240 [370, 470):
> **C1** median `numCallsInGeneralQueue` ∈ [L−2, L] (a handler may be between calls; 10-s snapshot);
> **C2** max ≤ L + 1 (one PE connection = one dispatching event-loop thread; +1 for any second connection, B1's overshoot);
> max taken over [t0, t0+190) (restart phases), [150,180), [195,270), [270,475) (ON);
> **C3** median `queueSize` ∈ [(L+2)·1,048,576, (L+5)·1,049,600] B;
> **C4** ΔI = NMT Internal(reading) − Internal(B0) ∈ [(L+1)·2 MiB − 4 MiB, (L+6)·2 MiB + 24 MiB]: −3 frames (queue at
> L−1, a handler between calls) and 4 MiB NMT/rounding; +2 frames (one cumulation being read, one refused frame awaiting
> its error response) and 24 MiB (the RS `ByteBuffAllocator` pool, ≤ 4 × 31 × 2 × 65 KiB = 15.7 MiB direct, allocated on
> first block reads during flush/compaction; one 4 MiB pooled Netty chunk of the RS's own RPC client; 4 MiB other native);
> **C5** `exceptions.callQueueTooBig` grows by ≥ 1 over the phase (the disallow branch; the byte cap cannot bind:
> (L+5)·f ≤ 246 MiB < 1 GiB).
> PC (L 200, byte cap 64 MiB; `ServerRpcConnection.java:581-590` admits while (held+1)·f ≤ 64 MiB → held ≤ 63, queued ≤ 59):
> C1 ∈ [56, 59], C2 ≤ 60, C3 ∈ [60·1,048,576, 67,108,864], C4 ∈ [116, 154] MiB, C5 ≥ 1.
> ON: exactly one WARN line for 400 (B3g row 5). The filed B3f "falls within ~25 s" and the "ratio ≈ 3.8" are covered by
> the per-L bands (recorded only).
> **Validity:** `Instantiated default.FPBQ.Fifo … numCallQueues=1, maxQueueLength=<L or 40>, handlerCount=4`; unpooled
> allocator line; `o54.SlowPutObserver loaded`; every UpdateConf `OK`; median `numActiveGeneralHandler` ≥ 3 per window
> (B3h: handlers busy); ≥ 20 valid samples per window (failed JMX reads dropped as missing); PE alive through the last window.
> **Verdict mapping.** Not confirmed if a validity item fails, or C1 is below its band while C5 fails (did not saturate,
> B3g row 3). Outside PC: C1 median > L, C2 max > L + 1, C4 above its band, or an ON segment not following (S20/S400
> median > 21, S240 median < 200) → Refuted — does not cap (B3g rows 2, 5). Any other miss (lower-side C1/C3/C4, C3 upper,
> C5, WARN, any PC band) → Partial — caps. All pass → Confirmed — caps.

**B3h. Controls.** Baseline idle samples; same workload and value size for every L; the byte-cap positive control (known cap binding);
the derived-default phase cross-checks A1's formula; `numActiveGeneralHandler` = 4 shows handlers were busy (queue fill is not from
idle handlers); `exceptions.callQueueTooBig` growth shows rejection came from the queue limit (the message text "too many items
queued" in client logs, vs. "is hbase.ipc.server.max.callqueue.size too small?" for the byte cap, distinguishes the two).

**B4. Risks and cleanup.** Unit tier: build only in `$WORK/hbase-src`, never in the shared tree; test heap ≤ 2 GiB. Cluster tier: all data
under `$RUN` on local disk (≥ 40 GiB free; truncate between phases; `rm -rf $RUN` at the end), ports 2181/16000/16010/16020/16030 must be free
before start; memory ≈ 8 GiB peak. Stop with `$HBASE_HOME/bin/stop-hbase.sh` (stops HBase-managed ZooKeeper too), kill any leftover PE JVM,
confirm with `jps` that no `HMaster`, `HRegionServer`, `HQuorumPeer` or `PerformanceEvaluation` remains; remove `o54-cp.jar` from `lib/` if the
distribution is reused.

## C. Sources read

hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/RpcExecutor.java
hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/BalancedQueueRpcExecutor.java
hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/FastPathBalancedQueueRpcExecutor.java
hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/FastPathRpcHandler.java
hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/RWQueueRpcExecutor.java
hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/RpcScheduler.java
hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/SimpleRpcScheduler.java
hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/RpcServer.java
hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/RpcServerFactory.java
hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/ServerRpcConnection.java
hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/NettyServerRpcConnection.java
hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/NettyRpcFrameDecoder.java
hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/NettyRpcServer.java
hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/CallRunner.java
hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/AdaptiveLifoCoDelCallQueue.java (grep only)
hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/MetricsHBaseServerWrapperImpl.java
hbase-server/src/main/java/org/apache/hadoop/hbase/util/DirectMemoryUtils.java
hbase-server/src/main/java/org/apache/hadoop/hbase/util/NettyEventLoopGroupConfig.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/SimpleRpcSchedulerFactory.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RSRpcServices.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegionServer.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RegionCoprocessorHost.java
hbase-server/src/main/java/org/apache/hadoop/hbase/coprocessor/RegionObserver.java
hbase-server/src/main/java/org/apache/hadoop/hbase/coprocessor/CoprocessorHost.java
hbase-server/src/test/java/org/apache/hadoop/hbase/ipc/TestSimpleRpcScheduler.java
hbase-server/src/test/java/org/apache/hadoop/hbase/client/TestFastFail.java
hbase-hadoop-compat/src/main/java/org/apache/hadoop/hbase/ipc/MetricsHBaseServerSource.java
hbase-hadoop-compat/src/main/java/org/apache/hadoop/hbase/metrics/ExceptionTrackingSource.java
hbase-common/src/main/java/org/apache/hadoop/hbase/HConstants.java
hbase-common/src/main/resources/hbase-default.xml
hbase-mapreduce/src/test/java/org/apache/hadoop/hbase/PerformanceEvaluation.java
hbase-assembly/src/main/assembly/components.xml, hadoop-three-compat.xml
bin/hbase
conf/hbase-site.xml
pom.xml (surefire settings)

## D. Stage-4 feedback

**2026-12-08 (stage 4, node `pc99`).** Results:
`experiments/capacity-enforcement-exp/hbase/stage4-runtime-verification/jingsong/results/hbase.ipc.server.max.callqueue.length-dispatch-currentQueueLimit-2--autonomous.md`.

- **Verdicts:**
  - Unit: **Confirmed — caps** (B2g row 1; A4 bands 32/32).
  - Cluster: **Confirmed — caps** (B3g rows 1 and 6; A8 bands 79/79).
  - Effect: caps.
  - Outcome class: **true positive** (stage-3 estimate positive).
- **Freezes:**
  - Freeze 1 (A1–A8): sha256 `5f83848614eb179399ed8fa303fd8ae22455faa7289854c86b92a2e39bddf4ae`.
  - Freeze 2 (A1–A9, after runbook defect D1, PE client heap 3g → 16g; the cluster tier restarted): `427daee0fc64240d3e95da97d488b308f84de3867b34834933e5b8f224c4d61e`.
- **Readings:**
  - Plateau = L exactly for L = 10 / 40 (key unset) / 50 / 200.
  - Online changes 200 → 20 → 400 (refused, one WARN; stays 20) → 240 were followed. Lowering drains with no eviction (about 30 s).
  - queueSize = (L + 4) × 1,048,737 B.
  - NMT Internal +2,041 KB per held 1 MiB request (R² 0.99998).
  - Byte-cap control (64 MiB): 59 queued.
- **For the stage-3 design (R9 and lessons):**
  - The B2a/B3a build commands, `start-hbase.sh`, `truncate`, shell `update_config` (NORMAL_QOS, cannot get through a full general queue; use header priority ≥ 10), `MemoryMXBean` heap and 5-s sampling were replaced by A2/A5/A6/A7.
  - "Request size" in B1 should read as pinned bytes (2 MiB per 1 MiB put, A1).
  - `nettyDirectMemoryUsage` (B3d) is blind to unpooled and heap allocators.
  - B3c's 3g client heap is too small for 300 PE threads (about 40 MiB per thread).

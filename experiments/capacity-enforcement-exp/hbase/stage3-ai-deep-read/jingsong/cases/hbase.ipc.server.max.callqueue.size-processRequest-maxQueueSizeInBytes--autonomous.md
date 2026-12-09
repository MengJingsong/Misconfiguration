# hbase.ipc.server.max.callqueue.size — verification solution  <!-- file: cases/hbase.ipc.server.max.callqueue.size-processRequest-maxQueueSizeInBytes--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | Given target: [`RpcServer.java:285`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/RpcServer.java#L285) (constructor `RpcServer(...)`; this line is the assignment `this.maxQueueSizeInBytes = conf.getLong("hbase.ipc.server.max.callqueue.size", ...)`, not an if statement). The check that uses it, taken as the enforcement point: [`ServerRpcConnection.java:581-584`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/ServerRpcConnection.java#L581-L584) in `processRequest` |
| Pinned source | `rel/2.6.7` |
| Session / date | autonomous agent, 2026-12-07 |
| Estimate | `positive`: every parsed request is admitted only if its serialized size plus the bytes of all admitted-but-unfinished calls stays ≤ the key's value. The request buffers of those calls (Netty pooled direct memory by default) are held until the call finishes, so the bytes held by queued and running calls are capped. The overshoot is bounded (a race between event loops, and buffer-size rounding). Memory outside the queue, such as frames still being read or response buffers, is not counted. |
| Ground | — |

## A. Constraint trace

**A1. The constraint.**
- **Name:** `hbase.ipc.server.max.callqueue.size` (exact key, no placeholder).
- **Kind:** configuration key, read on the server side.
- **First declared:** as a string literal where it is read, [`RpcServer.java:286`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/RpcServer.java#L286) (`this.conf.getLong("hbase.ipc.server.max.callqueue.size", DEFAULT_MAX_CALLQUEUE_SIZE)`, the statement starting at the given line 285). There is no named key constant in `HConstants` or `RpcServer`. The field it fills is `maxQueueSizeInBytes`, `RpcServer.java:152`, and its javadoc is at `RpcServer.java:142-151`.
- **Default:** `DEFAULT_MAX_CALLQUEUE_SIZE = 1024 * 1024 * 1024` = 1 GiB ([`RpcServer.java:153`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/RpcServer.java#L153)).
- **`hbase-default.xml`:** has no entry (checked `hbase-common/src/main/resources/hbase-default.xml`), so the Java constant is the only default and nothing competes with it.
- **Unit:** bytes, read as a `long`, so values above 2 GiB are accepted.
- **Where it is set:** `hbase-site.xml` of the daemon, or `-D` in `HBASE_REGIONSERVER_OPTS` / `HBASE_MASTER_OPTS`.
- **Restart:** a change needs a **daemon restart**. The field is `final`, set only in the constructor, and `RpcServer.onConfigurationChange` (`RpcServer.java:321-331`) does not re-read it, so `update_config` has no effect on it.
- **Readers:** every process that builds an `RpcServer`, which means the RegionServer and the HMaster (one instance each, both reading the same key).
- **Related, not tuned here:** `hbase.ipc.max.request.size` (`RpcServer.java:294`) has the default `DEFAULT_MAX_REQUEST_SIZE = DEFAULT_MAX_CALLQUEUE_SIZE / 4` (256 MiB, `RpcServer.java:196`). That default comes from the *constant*, not from the configured call-queue size. If the call-queue size is set below one request's size, that request is always rejected with `CallQueueTooBigException` and never with `RequestTooBigException`.

**A2. What it caps.**
- **Resource:** the memory a RegionServer (or HMaster) holds for RPC requests that are already read and parsed and are queued in the scheduler or running in a handler. That means the request bytes themselves. On the default `NettyRpcServer` path they are a retained slice of the channel's cumulation `ByteBuf` from the shaded Netty `PooledByteBufAllocator.DEFAULT`, which is direct (off-heap) memory by default (`NettyRpcServer.java:313-316`). Protobuf params alias that buffer through `cis.enableAliasing(true)` (`ServerRpcConnection.java:400-413`), so their heap cost is small.
- **Compared quantity:** `totalRequestSize + callQueueSizeInBytes.sum()` against `maxQueueSizeInBytes`.
  - `totalRequestSize = buf.limit()` (`ServerRpcConnection.java:537`) is the frame length of the incoming request (header + param + cell block, without the 4-byte length prefix).
  - `callQueueSizeInBytes` (`RpcServer.java:159`) is the running sum of `call.getSize()` over all admitted calls that have not finished.
  - The server exports this sum as the JMX gauge `queueSize` (`MetricsHBaseServerWrapperImpl.java:38-43`, `MetricsHBaseServerSource.java:57`).

**A3. Mechanism.**
1. A Netty event loop frames the request (`NettyRpcFrameDecoder.java:78`, where frames above `hbase.ipc.max.request.size` are refused, and `:103` `in.readRetainedSlice(frameLengthInt)`). `NettyServerRpcConnection.process` then sets `callCleanup = () -> buf.release()` (`NettyServerRpcConnection.java:86`) and calls `processOneRpc` → `processRequest` (`ServerRpcConnection.java:361-363, 536`).
2. The request header is parsed. If the server is aborting, the request is refused first (`:564-572`, HBASE-28128).
3. **The check**, [`ServerRpcConnection.java:581-584`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/ServerRpcConnection.java#L581-L584):
   ```java
   if (
     (totalRequestSize + this.rpcServer.callQueueSizeInBytes.sum())
         > this.rpcServer.maxQueueSizeInBytes
   ) {
   ```
   - **True (limit would be exceeded):** the server counts `metrics.exception(CALL_QUEUE_TOO_BIG_EXCEPTION)` (counter `exceptions.callQueueTooBig`). It then sends an error response with the message "Call queue is full on <server>, is hbase.ipc.server.max.callqueue.size too small?" (`:585-590`) and returns. The request buffer is released when that error response has been sent (`sendErrorResponseForCall` → `ServerCall.done()` → `cleanup()` → `reqCleanup.run()`, `ServerCall.java:161-188`). The client treats the exception as a retriable server-overload error and pauses `hbase.client.pause.server.overloaded` before it retries.
   - **False:** the param and cell block are parsed (`:592-640`), the call is created (`:653-654`), and `new CallRunner(...)` **adds `call.getSize()` to `callQueueSizeInBytes`** in its constructor (`CallRunner.java:63-70`, via `RpcServer.addCallSize`, `RpcServer.java:652-653`). The runner is then dispatched (`ServerRpcConnection.java:656`). If dispatch fails because the count-based queue limit is reached (`BalancedQueueRpcExecutor.java:59-61`), the size is subtracted again and a `CallQueueTooBigException` with the message "too many items queued ?" is returned (`ServerRpcConnection.java:660-665`).
4. **Release:** the size is subtracted when the handler's `rpcServer.call` returns a result (`CallRunner.java:146-149`), or in `finally` on any failure or drop (`:186-189`, `:231-234`). The request buffer is released right after through `call.cleanup()` (`CallRunner.java:156`). If the WAL still references the cells it is released later (`ServerCall.retainByWAL/releaseByWAL`, `ServerCall.java:192-205`, HBASE-22539).

**Bypasses and overshoot:**
- **(a) Check-then-act race.** The check reads `sum()` at `:582`, but the add happens later in the `CallRunner` constructor (`:656`). Event loops run concurrently, so several requests on different channels can pass the check against the same sum. The overshoot is at most (number of event loops concurrently between the check and the add − 1) × request size. The number of event loops is `hbase.netty.worker.count`, default 0, which means Netty's default of 2 × cores (`NettyEventLoopGroupConfig.java:40-41, 63-77`).
- **(b) Late check.** The check runs after the whole frame is read (the comment at `:579-580` says so). Bytes of frames still being accumulated, and of rejected frames until their error response is written, are never counted. That is up to one frame (≤ `hbase.ipc.max.request.size`) per connection being read.
- **(c) Accounting granularity.** Only the frame length is counted. The memory actually pinned per call is the cumulation buffer the slice is taken from, which can be larger than the frame: Netty's cumulator grows the buffer and copies it when it is shared, and the pool rounds sizes up.
- **(d) Response side.** The size is subtracted *before* the response is serialized and sent (`CallRunner.java:146-149` precedes `setResponse/sendResponseIfReady`, `:160-161`), so response buffers are outside this cap.
- **(e) Two servers.** The HMaster's `RpcServer` has its own, independent counter.

**A4. Other consumers.**
- In-flight and rejected frames (A3 b), and Netty outbound and response buffers. Those are capped separately by the Netty write-buffer watermarks (`hbase.server.netty.writable.watermark.*`) and by scanner result-size limits.
- Memstore copies of written data (`hbase.regionserver.global.memstore.size`) and the block cache.
- The `ByteBuffAllocator` reservoir (`hbase.server.allocator.*`). It is used for request buffers only on the non-default `SimpleRpcServer` path (`SimpleServerRpcConnection.java:378`) and for cell-block responses.
- In the same process, the separate count limit `hbase.ipc.server.max.callqueue.length` (`SimpleRpcScheduler.java:70`, `RpcExecutor.java:164-169`, default handlers-per-queue × 10, hard limit max(len, 250)). It can bind before the byte cap when requests are small.
- The fast path hands a call straight to an idle handler (`FastPathBalancedQueueRpcExecutor.java:72-73`). The call is still counted, because the add happens before dispatch.

**A5. Evidence beyond the source.**
- HBASE-28128 and HBASE-22539, referenced in code comments: https://issues.apache.org/jira/browse/HBASE-28128, https://issues.apache.org/jira/browse/HBASE-22539. They are cited only as the origin of the abort pre-check and the WAL reference count; I did not read them.
- HBase reference guide, https://hbase.apache.org/book.html. The page now carries 4.0.0-alpha-1-SNAPSHOT docs. In the part I read (the first ~100 k characters, which includes the default-configuration section) the key is not listed. `CallQueueTooBigException` appears only in the description of `hbase.client.pause.server.overloaded`.
- No test in the tree sets this key: `grep` for `max.callqueue.size` finds only `RpcServer.java` and `ServerRpcConnection.java`. Existing tests produce `CallQueueTooBigException` only through custom pluggable queues (`TestRegionServerRejectDuringAbort.java:84-86`, `TestAsyncClientPauseForServerOverloaded.java:150-152`).

## B. Verification solution

**B1. Claim under test.**
- With `hbase.ipc.server.max.callqueue.size = L`, the RegionServer admits writes of size S only while (admitted, unfinished bytes) + S ≤ L. The counted bytes therefore plateau at floor(L/S)·S ≤ L (plus at most a race overshoot of (E−1)·S), and every further request gets `CallQueueTooBigException`.
- The RegionServer's direct memory held for those queued requests scales with L, not with the offered load, while a run with a large L under the same load holds far more.

### B2. Unit tier

**B2a. Environment and build.**
- **Tools:** JDK 8 and Maven ≥ 3.5.
- **Source copy:** copy the tag source to local disk first, outside the shared tree. Below, `$RUN=/mydata/hbase-s4/callqueue` (any local disk with ≥ 20 GB free).
  `mkdir -p $RUN && rsync -a ~/hbase-2.6.7/ $RUN/src/ && cd $RUN/src`
- **Build:** `mvn -pl hbase-server -am install -DskipTests -Dhadoop.profile=3.0`
- **Test source:** `$RUN/src/hbase-server/src/test/java/org/apache/hadoop/hbase/ipc/TestCallQueueSizeCap.java` (below). It is in package `org.apache.hadoop.hbase.ipc` so it can read the protected `RpcServer.callQueueSizeInBytes` directly.
- **JVM options:** the surefire defaults from the root `pom.xml:739-743` (`-Xmx2200m -Xms1000m`; `MaxDirectMemorySize` defaults to `-Xmx`).

```java
package org.apache.hadoop.hbase.ipc;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.io.IOException;
import java.io.InterruptedIOException;
import java.util.ArrayList;
import java.util.List;
import java.util.Optional;
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicLong;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.CallQueueTooBigException;
import org.apache.hadoop.hbase.HBaseTestingUtility;
import org.apache.hadoop.hbase.HConstants;
import org.apache.hadoop.hbase.TableName;
import org.apache.hadoop.hbase.client.*;
import org.apache.hadoop.hbase.coprocessor.*;
import org.apache.hadoop.hbase.testclassification.MediumTests;
import org.apache.hadoop.hbase.testclassification.RPCTests;
import org.apache.hadoop.hbase.util.Bytes;
import org.apache.hadoop.hbase.util.DirectMemoryUtils;
import org.apache.hadoop.hbase.wal.WALEdit;
import org.junit.jupiter.api.*;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

@Tag(RPCTests.TAG)
@Tag(MediumTests.TAG)
public class TestCallQueueSizeCap {
  private static final Logger LOG = LoggerFactory.getLogger(TestCallQueueSizeCap.class);
  private static final HBaseTestingUtility UTIL = new HBaseTestingUtility();
  private static final TableName TN = TableName.valueOf("cqcap");
  private static final byte[] CF = Bytes.toBytes("f");
  static final long CAP = Long.getLong("cq.cap", 64L << 20);
  static final int VALUE = Integer.getInteger("cq.value", 4 << 20);
  static final int K = Integer.getInteger("cq.calls", 64);
  static final int HANDLERS = 4;
  static final CountDownLatch RELEASE = new CountDownLatch(1);
  static final AtomicInteger ENTERED = new AtomicInteger();

  public static class BlockingObserver implements RegionCoprocessor, RegionObserver {
    @Override public Optional<RegionObserver> getRegionObserver() { return Optional.of(this); }
    @Override
    public void prePut(ObserverContext<RegionCoprocessorEnvironment> c, Put put, WALEdit edit)
        throws IOException {
      ENTERED.incrementAndGet();
      try { RELEASE.await(); } catch (InterruptedException e) { throw new InterruptedIOException(); }
    }
  }

  @BeforeAll
  public static void setUp() throws Exception {
    Configuration conf = UTIL.getConfiguration();
    conf.setLong("hbase.ipc.server.max.callqueue.size", CAP);
    conf.setInt("hbase.regionserver.handler.count", HANDLERS);
    conf.setInt("hbase.ipc.server.max.callqueue.length", 10000); // keep the count cap out of the way
    UTIL.startMiniCluster(1);
    UTIL.getAdmin().createTable(TableDescriptorBuilder.newBuilder(TN)
      .setCoprocessor(BlockingObserver.class.getName())
      .setColumnFamily(ColumnFamilyDescriptorBuilder.of(CF)).build());
    UTIL.waitTableAvailable(TN);
  }

  @AfterAll
  public static void tearDown() throws Exception {
    RELEASE.countDown();
    UTIL.shutdownMiniCluster();
  }

  private static boolean isCqtb(Throwable t) {
    for (; t != null; t = t.getCause()) if (t instanceof CallQueueTooBigException) return true;
    return false;
  }

  @Test
  public void testCap() throws Exception {
    Configuration cconf = new Configuration(UTIL.getConfiguration());
    cconf.setInt(HConstants.HBASE_CLIENT_RETRIES_NUMBER, 0); // 1 attempt: rejections surface
    cconf.setInt(HConstants.HBASE_RPC_TIMEOUT_KEY, 600_000);
    cconf.setInt(HConstants.HBASE_RPC_WRITE_TIMEOUT_KEY, 600_000);
    cconf.setInt(HConstants.HBASE_CLIENT_OPERATION_TIMEOUT, 900_000);
    RpcServer rpc = (RpcServer) UTIL.getMiniHBaseCluster().getRegionServer(0).getRpcServer();
    RpcScheduler sched = rpc.getScheduler();
    long dm0 = DirectMemoryUtils.getNettyDirectMemoryUsage();
    AtomicLong max = new AtomicLong();
    ScheduledExecutorService ses = Executors.newSingleThreadScheduledExecutor();
    ses.scheduleAtFixedRate(
      () -> max.accumulateAndGet(rpc.callQueueSizeInBytes.sum(), Math::max), 0, 2, TimeUnit.MILLISECONDS);
    byte[] v = new byte[VALUE];
    ExecutorService pool = Executors.newFixedThreadPool(K);
    try (Connection conn = ConnectionFactory.createConnection(cconf)) {
      conn.getRegionLocator(TN).getRegionLocation(Bytes.toBytes("r"), true); // warm meta cache
      List<Future<Throwable>> fs = new ArrayList<>();
      for (int i = 0; i < K; i++) {
        final byte[] row = Bytes.toBytes(String.format("r%04d", i));
        fs.add(pool.submit(() -> {
          try (Table t = conn.getTable(TN)) {
            t.put(new Put(row).addColumn(CF, Bytes.toBytes("q"), v)); return null;
          } catch (Throwable e) { return e; }
        }));
      }
      // plateau: queueSize and the number of finished futures unchanged for 5 s
      long last = -1; int lastDone = -1; int stable = 0;
      for (int s = 0; s < 240 && stable < 10; s++) {
        Thread.sleep(500);
        long q = rpc.callQueueSizeInBytes.sum();
        int done = (int) fs.stream().filter(Future::isDone).count();
        stable = (q == last && done == lastDone && q > 0) ? stable + 1 : 0;
        last = q; lastDone = done;
      }
      long plateau = rpc.callQueueSizeInBytes.sum();
      int queued = sched.getGeneralQueueLength();
      int active = sched.getActiveGeneralRpcHandlerCount();
      int admitted = queued + active;
      long dmPlateau = DirectMemoryUtils.getNettyDirectMemoryUsage();
      int rejectedAtPlateau = 0;
      for (Future<Throwable> f : fs) if (f.isDone() && isCqtb(f.get())) rejectedAtPlateau++;
      long s = admitted > 0 ? plateau / admitted : -1;
      RELEASE.countDown();
      int ok = 0, cqtb = 0, other = 0;
      for (Future<Throwable> f : fs) {
        Throwable t = f.get(10, TimeUnit.MINUTES);
        if (t == null) ok++; else if (isCqtb(t)) cqtb++; else { other++; LOG.warn("other", t); }
      }
      Thread.sleep(2000);
      long after = rpc.callQueueSizeInBytes.sum();
      LOG.info(String.format(
        "CQRESULT cap=%d value=%d K=%d S=%d plateau=%d max=%d admitted=%d (queued=%d active=%d)"
          + " entered=%d rejectedAtPlateau=%d ok=%d cqtb=%d other=%d after=%d dm0=%d dmPlateau=%d",
        CAP, VALUE, K, s, plateau, max.get(), admitted, queued, active, ENTERED.get(),
        rejectedAtPlateau, ok, cqtb, other, after, dm0, dmPlateau));
      assertTrue(max.get() <= CAP, "operand exceeded cap");
      assertEquals(K, ok + cqtb + other);
      if ((long) K * s > CAP) {
        assertTrue(plateau + s > CAP, "a further call would still have fit");
        assertEquals(CAP / s, admitted);
      }
    } finally {
      ses.shutdownNow(); pool.shutdownNow();
    }
  }
}
```

> **[A1, stage 4, 2026-12-08, before any reading — B2a/B2e runbook]** Build and run commands as run on `pc89`:
> `$RUN = /mydata/jingsong-s4-hbase/hbase.ipc.server.max.callqueue.size-processRequest-maxQueueSizeInBytes-run1`; the source copy `$RUN/src` is made with `copy-source.sh pc89:$RUN/src` (environment.md §2), and
> **no `mvn install`** is run from it: the hbase-* `2.6.7` artifacts come from the node's setup build in `~/.m2`
> (`mvn install` from a case copy is forbidden). Each arm is
> `mvn -B -pl hbase-server test -Dtest=TestCallQueueSizeCap -Dhadoop.profile=3.0 -DfailIfNoTests=false -Dsurefire.failIfNoSpecifiedTests=false -Dcq.cap=<cap> -Dcq.calls=64 -Dcq.value=4194304 -Dcq.arm=<arm>`
> (online Maven; `-PrunMediumTests` is not needed: `-Dtest` selects the class; checked in the pre-freeze runs, surefire
> `Tests run: 1`). The default surefire argLine is kept (`-Xmx2200m`; read inside the test: `xmx = maxDirect =
> 2 051 014 656 B`). Script: `harness/unit-run.sh` (`precheck`, then `arm <name> <cap>`); outputs `$RUN/unit/<arm>/`.
>
> **[A2, stage 4, 2026-12-08, before any reading — B2a test listing]** The probe that runs is
> `harness/TestCallQueueSizeCap.java`, the listing above with these changes (no change to the claim or the workload):
> (1) the observer holds only rows starting with `r` (the measured load); (2) a **discarded sequential warm-up** of 3 ×
> 4 MiB puts (rows `w0..w2`, not held, same `Connection`) runs before every baseline (orders 2, 7: a fresh JVM's first
> baseline is not clean); (3) a real-resource reading, `PooledByteBufAllocator.DEFAULT.pinnedDirectMemory()` of the shaded
> Netty that `NettyRpcServer` uses by default (`NettyRpcServer.java:313-316`), after the warm-up (`pin0`) and at the
> plateau (`pinPlateau`); (4) client rejections are split by message (`byteMsg`: "max.callqueue.size too small",
> `countMsg`: "too many items queued"), and `enteredAtPlateau` is read before the release; (5) the `CQRESULT` line is
> printed before the assertions; the frozen bands are applied by `harness/analyze_unit.py`, not by the assertions.

**B2b. Knobs.** Only `hbase.ipc.server.max.callqueue.size` (`cq.cap`) is varied. It is set in the mini cluster's `Configuration` before `startMiniCluster`, so each value is a fresh JVM (a fresh surefire fork per `mvn` invocation).

| Run | `cq.cap` (bytes) | Why |
|---|---|---|
| U1 | 33554432 (32 MiB) | L/S just under 8, so the boundary falls between 7 and 8 calls |
| U2 | 67108864 (64 MiB) | doubles L |
| U3 | 134217728 (128 MiB) | doubles again |
| U4 (control) | 1073741824 (1 GiB, the default) | K·S ≈ 256 MiB < L: the cap must not bind under the same load |

Fixed: `cq.value=4194304` (4 MiB), `cq.calls=64`, 4 handlers, `max.callqueue.length=10000`.

**B2c. Workload.**
- 64 concurrent single-row `Table.put` calls over **one** `Connection`. One channel means one server event loop, so admissions are serialized and there is no race in this tier.
- Each put carries a 4 MiB value. The frame size is S = 4 194 304 + h, with h ≈ 100–300 B (request header, region name, row, family, qualifier, protobuf tags and varints).
- The coprocessor blocks every `prePut`, so admitted calls never finish until `RELEASE`. Four run (blocked in handlers) and the rest wait in the general queue.
- Offered bytes are 64·S ≈ 256 MiB + 64h. That is above L for U1 to U3 (8×, 4×, 2×) and below L for U4.
- Because S > 4 MiB, floor(L/S) = L/4 MiB − 1 for these L: 7, 15, 31.
- Single puts are sent as inline protobuf (`RequestConverter.java:313-319`), not as a cell block. The server parses them with aliasing, so the queued heap cost stays small.

**B2d. Observables and instruments.**
- **Operand:** `rpc.callQueueSizeInBytes.sum()`. A max is sampled every 2 ms, and the plateau value is read once the queue has been stable for 5 s.
- **Admitted calls:** `getGeneralQueueLength()` + `getActiveGeneralRpcHandlerCount()`.
- **Outcomes:** client-side counts of OK, `CallQueueTooBigException` and other failures.
- **Secondary:** `DirectMemoryUtils.getNettyDirectMemoryUsage()`. It is shared by the client and the server in this single JVM, so it is indicative only; B3 measures the real resource.
- **Not observable here:** per-call retained buffer size, and the race overshoot.
- **Output:** the line `CQRESULT ...` in `hbase-server/target/surefire-reports/org.apache.hadoop.hbase.ipc.TestCallQueueSizeCap-output.txt`.

**B2e. Procedure.**
1. Build as in B2a and add the test file.
2. For each cap in 33554432, 67108864, 134217728, 1073741824, run:
   `cd $RUN/src && mvn -pl hbase-server test -PrunMediumTests -Dtest=TestCallQueueSizeCap -Dhadoop.profile=3.0 -Dcq.cap=<cap> -Dcq.value=4194304 -Dcq.calls=64`
   Then save the `CQRESULT` line and the surefire output under `$RUN/unit/cap-<cap>/`.
   - If surefire does not pass `-Dcq.*` through to the fork (check that `cap=` in the `CQRESULT` line matches), edit the defaults in the test instead and rerun.
3. After each run, check that `jps` shows no `surefire` fork left.

**B2f. Predictions** (S ≈ 4 194 304 + h, h ≈ 100–300).

| Run | admitted = floor(L/S) | plateau ≈ admitted·S | max operand | rejected (cqtb) | ok |
|---|---|---|---|---|---|
| U1 32 MiB | 7 | ≈ 29.36 MB (7·S) | ≤ 33 554 432 | 57 | 7 |
| U2 64 MiB | 15 | ≈ 62.92 MB | ≤ 67 108 864 | 49 | 15 |
| U3 128 MiB | 31 | ≈ 130.02 MB | ≤ 134 217 728 | 33 | 31 |
| U4 1 GiB | 64 (all) | ≈ 268.4 MB (64·S) | ≈ 64·S | 0 | 64 |

In every run: `plateau + S > L` for U1 to U3, `other = 0`, `after = 0` once all calls finish, and `entered` = 4 at the plateau (handlers blocked) rising to `ok` after release.

> **[A3, stage 4, 2026-12-08, before any reading — B2d/B2f: the real resource and exact bands]**
> *Retained copies traced in the source (lesson: count every retained copy).* A request frame is
> `F = 4 + S` bytes on the wire, S = 4 194 304 + h. `NettyRpcFrameDecoder` (extends `ByteToMessageDecoder`) keeps the
> bytes in one cumulation buffer; the shaded Netty 4.1.131 `MERGE_CUMULATOR` grows it through
> `AbstractByteBufAllocator.calculateNewCapacity` (doubling up to the 4 MiB threshold, then 4 MiB steps), so a buffer
> that holds one whole frame has capacity **8 MiB**; `in.readRetainedSlice(S)` (`NettyRpcFrameDecoder.java:103`) pins
> that buffer until the call's `callCleanup` (`NettyServerRpcConnection.java:86`) releases it after the call ran
> (`CallRunner.java:156`). Two frames never share one buffer (2F > 8 MiB), and a shared cumulation is copied
> (`expandCumulation`) before the next frame grows in it, so each admitted call pins exactly one 8 MiB buffer. 8 MiB is
> above the pool's chunk size (4 MiB, `chunkSize` printed by the probe), so it is a *huge* allocation, exact-sized and
> counted exactly by `pinnedDirectMemory()`. Rejected frames are released once their error response is written
> (`ServerCall.done`), so none is held at the plateau. The param aliases that buffer (`cis.enableAliasing(true)`), so a
> queued call has no heap copy of the value; a *running* call does (`ProtobufUtil.toPut`, `ProtobufUtil.java:710`,
> `toByteArray()`): heap is not banded. The client in this JVM has sent everything at the plateau (its request buffers
> are released after the write), so it pins nothing.
> *Frozen bands per arm* (P = 8 MiB = 8 388 608 B; S = plateau/admitted; N = floor(L/S) when K·S > L, else N = K = 64):
> S in (4 194 304, 4 194 816]; `admitted == N`; `max <= L` (U1–U3); `plateau + S > L` (U1–U3); plateau in
> admitted × [4 194 304, 4 194 816]; `rejectedAtPlateau == cqtb == byteMsg == K − N`; `countMsg == 0`; `ok == N`;
> `other == 0`; `after == 0`; `enteredAtPlateau == min(4, N)`; **ΔPin = pinPlateau − pin0 in [N·P − 1 MiB, N·P + 1 MiB]**
> (allowance: live small buffers of either side, `pin0` was 5.6 KB in the pre-freeze runs; the instrument is exact
> to the byte for live buffers). Main series: ΔPin(U1) < ΔPin(U2) < ΔPin(U3) < ΔPin(U4) and ΔPin(U1) < 0.8·ΔPin(U4).
> Predicted ΔPin: U1 7·P = 56 MiB, U2 15·P = 120 MiB, U3 31·P = 248 MiB, U4 64·P = 512 MiB, i.e. ≈ 2.0 × S per held
> call (the held direct memory is ≈ 2 × L, not L). Recorded only: `dm0/dmPlateau` (`usedDirectMemory`, chunk-granular),
> `pinAfter`, `plateauAfterMs`, `q0`. Pre-freeze instrument check (not a reading of U1–U4): IC1 (L = 16 MiB, K = 8)
> and IC2 (L = 1 GiB, K = 8) gave 8.000 MiB per admitted call, 3 and 8 admitted (`run1/prefreeze/unit/`).

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| max ≤ L, admitted = floor(L/S), rejections = K − admitted in U1 to U3; U4 admits all 64 with no rejection | Claim confirmed at the operand level: the check caps the counted bytes at L |
| max > L in any of U1 to U3 | Claim wrong: the operand overshoots in single-channel serial admission, so accounting or the check differs from A3 |
| Rejections in U1 to U3 but admitted ≪ floor(L/S) (for example 4) | Something else binds (count cap or handler count); check `max.callqueue.length`. Not a test of this key |
| U4 also rejects | The workload is hitting another limit (count cap, `RequestTooBig`, timeouts); the run does not discriminate |
| `after` ≠ 0 after release | Accounting leak: the cap would tighten over time. Claim partly wrong (not a cap on usage but a drifting one) |
| `other` > 0 (timeouts) | Timeouts invalid the run; raise the timeouts and rerun |

> **[A4, stage 4, 2026-12-08, before any reading — B2g rows made exhaustive]** `harness/analyze_unit.py` applies A3's
> bands and maps them to these rows, in this order: a missing or malformed `CQRESULT` → **Not confirmed**; `other > 0`
> → **Not confirmed** (invalid run, the filed "timeouts invalid the run"); `max > L` → **Refuted**; `after != 0` →
> **Refuted** (drifting accounting); operand capped but ΔPin(U1) ≥ 0.8·ΔPin(U4) → **Refuted** at the resource level
> (counter capped, memory not); U4 rejects → **Not confirmed** (does not discriminate); admitted ≪ N by another
> limit → **Not confirmed**; every band PASS → **Confirmed — caps**; otherwise **Partial — caps** (a band missed; does
> not settle).

**B2h. Controls.**
- U4 shows the same load drives the operand far above the U1 to U3 caps, so their plateaus come from the cap.
- The count cap is lifted (10000) and `hbase.ipc.max.request.size` (256 MiB) is above S, so neither interferes.
- The rejection message ("is hbase.ipc.server.max.callqueue.size too small?" vs "too many items queued ?") separates the byte check from the count check. Log `f.get().getMessage()` if needed.
- Warming meta before the load avoids meta lookups being rejected.

### B3. Cluster tier

**B3a. Environment and build.**
- **Host and layout:** one Linux host, pseudo-distributed on the local filesystem. HMaster, one RegionServer and an HBase-managed ZooKeeper, each started with `hbase-daemon.sh` so no ssh to localhost is needed.
- **Build:** in the local copy `$RUN/src`:
  `mvn clean install -DskipTests -Dhadoop.profile=3.0 && mvn package assembly:single -DskipTests -Dhadoop.profile=3.0`
  Then `tar xzf hbase-assembly/target/hbase-2.6.7-bin.tar.gz -C $RUN` and `export HB=$RUN/hbase-2.6.7`.
- **Directories:** `$RUN/conf` (copy of `$HB/conf`), `$RUN/data/{root,wal,tmp,zk}`, `$RUN/logs`, all on local disk (≥ 10 GB free).
- **`$RUN/conf/hbase-env.sh`** (append):
  ```sh
  export JAVA_HOME=<jdk8 home>
  export HBASE_HEAPSIZE=2g
  export HBASE_OFFHEAPSIZE=3g          # -XX:MaxDirectMemorySize=3g
  export HBASE_LOG_DIR=$RUN/logs
  export HBASE_PID_DIR=$RUN/pids
  export HBASE_MANAGES_ZK=true
  export HBASE_REGIONSERVER_OPTS="$HBASE_REGIONSERVER_OPTS -XX:NativeMemoryTracking=summary"
  ```
- **`$RUN/conf/hbase-site.xml`:**
  ```xml
  <configuration>
    <property><name>hbase.cluster.distributed</name><value>true</value></property>
    <property><name>hbase.rootdir</name><value>file://$RUN/data/root</value></property>
    <property><name>hbase.wal.dir</name><value>file://$RUN/data/wal</value></property>
    <property><name>hbase.tmp.dir</name><value>$RUN/data/tmp</value></property>
    <property><name>hbase.zookeeper.quorum</name><value>localhost</value></property>
    <property><name>hbase.zookeeper.property.dataDir</name><value>$RUN/data/zk</value></property>
    <property><name>hbase.zookeeper.property.clientPort</name><value>2281</value></property>
    <property><name>hbase.master.port</name><value>16100</value></property>
    <property><name>hbase.master.info.port</name><value>16110</value></property>
    <property><name>hbase.regionserver.port</name><value>16120</value></property>
    <property><name>hbase.regionserver.info.port</name><value>16130</value></property>
    <property><name>hbase.unsafe.stream.capability.enforce</name><value>false</value></property>
    <property><name>hbase.regionserver.handler.count</name><value>4</value></property>
    <property><name>hbase.ipc.server.max.callqueue.length</name><value>10000</value></property>
    <property><name>hbase.netty.worker.count</name><value>8</value></property>
    <property><name>hbase.ipc.server.max.callqueue.size</name><value>__CAP__</value></property>
  </configuration>
  ```
  Write `$RUN` literally: XML does not expand variables.
- **`$RUN/conf/hadoop-metrics2-hbase.properties`:** set `*.period=1`, so JMX values refresh about every second instead of every 10 s.
- **Coprocessor** `$RUN/cp/HoldPutObserver.java`, which blocks puts while a hold file exists:
  ```java
  import java.io.*; import java.util.Optional;
  import org.apache.hadoop.hbase.client.Put; import org.apache.hadoop.hbase.coprocessor.*;
  import org.apache.hadoop.hbase.wal.WALEdit;
  public class HoldPutObserver implements RegionCoprocessor, RegionObserver {
    private static final File HOLD = new File(System.getProperty("cq.hold", "/mydata/hbase-s4/callqueue/hold"));
    public Optional<RegionObserver> getRegionObserver() { return Optional.of(this); }
    public void prePut(ObserverContext<RegionCoprocessorEnvironment> c, Put p, WALEdit e) throws IOException {
      while (HOLD.exists()) { try { Thread.sleep(100); } catch (InterruptedException x) { throw new InterruptedIOException(); } }
    }
  }
  ```
  Build it with `cd $RUN/cp && javac -cp "$($HB/bin/hbase --config $RUN/conf classpath)" -d . HoldPutObserver.java && jar cf hold-cp.jar HoldPutObserver.class`. Adjust the `HOLD` default if `$RUN` differs.
- **Load client** `$RUN/cp/CqLoad.java`: C connections × T threads, one 4 MiB put per thread, all released together, outcomes classified by message:
  ```java
  import java.util.*; import java.util.concurrent.*; import java.util.concurrent.atomic.*;
  import org.apache.hadoop.conf.Configuration; import org.apache.hadoop.hbase.*;
  import org.apache.hadoop.hbase.client.*; import org.apache.hadoop.hbase.util.Bytes;
  public class CqLoad {
    public static void main(String[] a) throws Exception {
      TableName tn = TableName.valueOf(a[0]); int C = Integer.parseInt(a[1]), T = Integer.parseInt(a[2]);
      byte[] v = new byte[Integer.parseInt(a[3])]; new Random(1).nextBytes(v);
      Configuration conf = HBaseConfiguration.create();
      conf.setInt("hbase.client.retries.number", 0);
      conf.setInt("hbase.rpc.timeout", 600000); conf.setInt("hbase.rpc.write.timeout", 600000);
      conf.setInt("hbase.client.operation.timeout", 900000);
      List<Connection> cs = new ArrayList<>();
      for (int c = 0; c < C; c++) { Connection k = ConnectionFactory.createConnection(conf); cs.add(k);
        k.getRegionLocator(tn).getRegionLocation(Bytes.toBytes("r"), true); }
      AtomicInteger ok = new AtomicInteger(), byteCap = new AtomicInteger(), countCap = new AtomicInteger(), other = new AtomicInteger();
      CountDownLatch go = new CountDownLatch(1); ExecutorService ex = Executors.newFixedThreadPool(C * T);
      List<Future<?>> fs = new ArrayList<>();
      for (int c = 0; c < C; c++) for (int t = 0; t < T; t++) { final Connection k = cs.get(c); final String row = "r-" + c + "-" + t;
        fs.add(ex.submit(() -> { try (Table tb = k.getTable(tn)) { go.await();
            tb.put(new Put(Bytes.toBytes(row)).addColumn(Bytes.toBytes("f"), Bytes.toBytes("q"), v)); ok.incrementAndGet();
          } catch (Throwable e) { String m = String.valueOf(e) + String.valueOf(e.getCause());
            if (m.contains("max.callqueue.size too small")) byteCap.incrementAndGet();
            else if (m.contains("too many items queued")) countCap.incrementAndGet();
            else { other.incrementAndGet(); e.printStackTrace(); } } return null; })); }
      go.countDown();
      new Thread(() -> { try { while (true) { Thread.sleep(1000); System.out.printf("%d PROGRESS ok=%d byteCap=%d countCap=%d other=%d%n",
          System.currentTimeMillis(), ok.get(), byteCap.get(), countCap.get(), other.get()); } } catch (InterruptedException e) {} }) {{ setDaemon(true); }}.start();
      for (Future<?> f : fs) f.get();
      System.out.printf("CQLOAD C=%d T=%d value=%d ok=%d byteCap=%d countCap=%d other=%d%n", C, T, v.length, ok.get(), byteCap.get(), countCap.get(), other.get());
      ex.shutdown(); for (Connection k : cs) k.close();
    }
  }
  ```
  Build with `javac -cp "$($HB/bin/hbase --config $RUN/conf classpath)" -d . CqLoad.java`. Run with `java -Xmx2g -cp "$RUN/cp:$($HB/bin/hbase --config $RUN/conf classpath)" CqLoad cq 8 12 4194304`. If the client prints `byteCap` = 0 while the server's `exceptions.callQueueTooBig` rises, the message did not match: count from the server metric instead.

> **[A5, stage 4, 2026-12-08, before any reading — B3a load client]** `harness/cp/CqLoad.java` is the listing above
> with: the outcome classifier walks the whole cause chain (class names and messages; the sync `Table` wraps the
> rejection as `RetriesExhaustedException` → `CallQueueTooBigException` → `RemoteWithExtrasException`, seen in the
> pre-freeze unit run); an optional 5th argument is the row prefix (warm-up rows `w-…`); `PROGRESS`/`CQLOAD` lines carry
> the epoch in ms; the first message of each outcome class is printed once (`FIRST …`). `HoldPutObserver` is the listing
> with the HOLD default set to `$RUN/hold` (and `-Dcq.hold=$RUN/hold` on the RegionServer).

**B3b. Knobs.** `hbase.ipc.server.max.callqueue.size` in `$RUN/conf/hbase-site.xml` (`__CAP__`). Each change needs a **restart of the RegionServer (and master)**; `update_config` does not apply it (A1).

| Run | value | Why |
|---|---|---|
| C1 | 67108864 (64 MiB) | 6× under the offered 96·S ≈ 384 MiB |
| C2 | 134217728 (128 MiB) | doubles L |
| C3 | 268435456 (256 MiB) | doubles again, still below the load |
| C4 (control, cap not binding) | 2147483648 (2 GiB) | above the load: usage must follow the load |
| C5 (control, a different known cap) | 2147483648 with `hbase.ipc.server.max.callqueue.length=8` | the count cap binds at 4 running + 8 queued calls, showing the instruments see a known cap |

**B3c. Workload.**
- `CqLoad cq 8 12 4194304`: 8 connections × 12 threads = K = 96 single-row puts of a 4 MiB value, S ≈ 4 194 304 + h each, about 384 MiB offered at once.
- The hold file makes the 4 handlers block in `prePut`, so admitted calls stay counted for the whole plateau.
- Arithmetic: K·S ≈ 402.7 MB > L for C1 to C3 (6×, 3×, 1.5×) and < L for C4.
- 8 connections spread over up to 8 event loops (`hbase.netty.worker.count=8`), which exercises the race in A3 (a).
- Duration: load sent within ~5 s on loopback, plateau held 60 s, release, then drain about 10 s.
- After release up to 96 × 4 MiB is written to the memstore and WAL (≤ 400 MB per run). There is no flush pressure at a 2 GB heap; the table is dropped between runs.

**B3d. Observables and instruments.**

| Instrument | What it gives |
|---|---|
| `curl -s 'http://localhost:16130/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=IPC'`, every 1 s, fields `queueSize`, `numCallsInGeneralQueue`, `numActiveGeneralHandler`, `exceptions.callQueueTooBig`, `nettyDirectMemoryUsage` | The operand, admitted calls, rejections, and the actual resource |
| `nettyDirectMemoryUsage` (`MetricsHBaseServerWrapperImpl.java:206-212` → `DirectMemoryUtils.java:97-101`, `usedDirectMemory()` of the shaded pooled allocator that holds request frames) | The actual resource |
| `jcmd <rs-pid> VM.native_memory summary` at idle and at the plateau (NMT enabled) | Cross-check: Netty's no-cleaner direct buffers appear under "Internal" (JDK 8) or "Other" (JDK 11), not in the `java.nio` BufferPool MXBean |
| `grep -E 'VmRSS' /proc/<rs-pid>/status` every 1 s | Coarse total |
| CqLoad `PROGRESS` and `CQLOAD` lines | Client-side outcomes |

The RS pid is in `$RUN/pids/hbase-*-regionserver.pid`, or found with `jps | grep HRegionServer`.

**Not directly observable:** which buffer belongs to which call, and the per-call retained size. The pooled allocator also holds chunks after release, so the post-release value stays above idle. Report the plateau minus the pre-load value, and watch the release drop.

**B3e. Procedure.**
1. Build (B3a), lay out `$RUN`, and set `__CAP__` to the run's value.
2. Start the daemons:
   `$HB/bin/hbase-daemon.sh --config $RUN/conf start zookeeper; $HB/bin/hbase-daemon.sh --config $RUN/conf start master; $HB/bin/hbase-daemon.sh --config $RUN/conf start regionserver`
   Wait until `echo status | $HB/bin/hbase --config $RUN/conf shell -n` shows 1 live server.
3. Create the table (first run, or after each drop):
   `create 'cq', {NAME=>'f'}`
   `alter 'cq', METHOD => 'table_att', 'coprocessor' => "file://$RUN/cp/hold-cp.jar|HoldPutObserver|1001|"` (substitute `$RUN`)
4. Start the sampler loop, which writes `$RUN/cluster/<run>/jmx.tsv` with a timestamp, the five JMX fields and VmRSS every 1 s. Record the idle values D0 and R0, and `jcmd <pid> VM.native_memory baseline`.
5. `touch $RUN/hold`, then run `CqLoad cq 8 12 4194304 > $RUN/cluster/<run>/client.log 2>&1 &`.
6. Wait until `queueSize` and `exceptions.callQueueTooBig` are unchanged for 10 s (≤ 60 s). Record the plateau values Q, D, R and the rejection delta, and run `jcmd <pid> VM.native_memory summary.diff`.
7. `rm $RUN/hold`. Wait for CqLoad to exit and record `CQLOAD`. Check that `queueSize` returns to 0 and record D after release.
8. In the shell, `disable 'cq'; drop 'cq'`. Stop the daemons in order regionserver, master, zookeeper with `hbase-daemon.sh --config $RUN/conf stop …`, then wipe `$RUN/data/*` for a clean next run.
9. Repeat steps 1 to 8 for C2, C3, C4 and C5 (C5 also sets `max.callqueue.length=8`).

> **[A6, stage 4, 2026-12-08, before any reading — B3a/B3e runbook]** As run (`harness/cluster-run.sh`, on `pc89`):
> no `mvn clean install`/assembly from the case copy (forbidden); the node's built distribution is copied per case to
> `$RUN/hbase` (environment.md §4). One conf dir `$RUN/cluster/conf` per B3a (ports 2281/16100/16110/16120/16130,
> `*.period=1`, `HBASE_HEAPSIZE=2g`, `HBASE_OFFHEAPSIZE=3g`, NMT summary), plus `hbase.master.handler.count=30` (the
> 4-handler setting is meant for the RegionServer) and a GC log. The `HoldPutObserver` class is put in `$RUN/hbase/lib`
> and attached as `'|HoldPutObserver|1001|'` (no per-region jar class loader); the table is created with
> `DisabledRegionSplitPolicy` (one region; up to 384 MiB is written after the release). Each arm: wipe data, start ZK,
> master, RS; create the table; a **discarded warm-up** `CqLoad cq 8 1 4194304 w` without hold (8 ok expected; 8·S
> fits under every arm's L); 10 s; JMX sampler every 1 s; `MEM B0` (2 × `GC.run`, live histogram, NMT summary,
> VmRSS); hold on; `CqLoad cq 8 12 4194304 r` at t0; `MEM P` at t0 + 45 s; hold off at t0 + 60 s; wait for CqLoad;
> 15 s; `MEM DRAIN`; drop the table; stop RS, master, ZK; wipe. The `VM.native_memory baseline`/`summary.diff` of B3e is
> replaced by the two summaries B0 and P (same quantity). Pre-freeze instcheck arms IC (L = 48 MiB, 8 × 2) and ICN
> (L = 2 GiB, 8 × 2) and ICC (L = 2 GiB, `max.callqueue.length` = 8, 8 × 2) exercised every band once
> (`run1/prefreeze/cluster/`; a first IC at L = 32 MiB is kept as `IC-attempt1-L32MiB`: its warm-up of 8 concurrent
> 4 MiB puts did not fit under 32 MiB, so IC was moved to 48 MiB; the main arms' smallest L is 64 MiB).

**B3f. Predictions** (S ≈ 4.19 MB; N = floor(L/S); E = 8 channels, which can race).

| Run | admitted (queued + 4 running) | `queueSize` plateau | byte-cap rejections | ΔD = D − D0 |
|---|---|---|---|---|
| C1 64 MiB | 15 (≤ 15+7 worst case) | ≈ 62.9 MB, ≤ L + 7·S | ≈ 81 | ≥ 15·S ≈ 63 MB and ≤ about 2.5·L + 8·8 MiB ≈ 230 MB |
| C2 128 MiB | 31 (≤ 38) | ≈ 130 MB | ≈ 65 | ≥ 130 MB, ≤ about 400 MB |
| C3 256 MiB | 63 (≤ 70) | ≈ 264 MB | ≈ 33 | ≥ 264 MB, ≤ about 740 MB |
| C4 2 GiB | 96 | ≈ 402.7 MB | 0 | ≥ 402 MB, the largest of all runs |
| C5 count cap | 4 + 8 = 12 (± a handful from the fast path and race) | ≈ 12·S ≈ 50 MB | 0 byte-cap, ≈ 84 count-cap | ≈ C1-sized or smaller |

Relations that must hold:
- ΔD(C1) < ΔD(C2) < ΔD(C3) < ΔD(C4).
- ΔD at the small caps is far below ΔD(C4).
- The `queueSize` maximum never exceeds L + 7·S, and with near-simultaneous arrivals it is typically ≤ L.
- After release `queueSize` = 0.
- Heap (`jstat -gc`) shows no comparable step, because the protobuf params alias the direct buffers.

> **[A7, stage 4, 2026-12-08, before any reading — B3d/B3f exact bands and the real-resource instrument]**
> The ΔD instrument is **NMT `Internal` committed** of the RegionServer (Netty's no-cleaner direct buffers are
> `Unsafe.allocateMemory`, NMT `Internal` on JDK 8; KB resolution): ΔD = Internal(P) − Internal(B0). `nettyDirectMemoryUsage`
> (chunk-granular `usedDirectMemory`) is recorded only. Retained copies, from the source as in A3: each admitted call
> pins one 8 MiB cumulation buffer (huge allocation, exact); rejected frames are released after the error response;
> the 4 running puts also hold a heap copy of the value (`ProtobufUtil.toPut`) and the RS report dumps running tasks
> to text (order 44): heap is **recorded only** (the filed "Heap shows no comparable step" is not a band).
> admitted = `numCallsInGeneralQueue + numActiveGeneralHandler` at the plateau (last numeric JMX sample in
> [t0 + 30 s, hold off); NA samples skipped). **Frozen bands per arm** (K = 96, SLO = 4 194 304, SHI = 4 194 816):
> every arm: queueSize plateau in admitted × [SLO, SHI]; client `ok == admitted`, `other == 0`; queueSize after the
> drain `== 0`; **ΔD in [admitted·8 MiB − 8 MiB, admitted·8 MiB + 64 MiB]** (allowance: −8 MiB for pooled chunks freed
> against B0; +64 MiB for up to two new 4 MiB pool chunks in each of the 8 event-loop arenas). C1–C3 (byte cap):
> N = floor(L/SHI) = 15 / 31 / 63, admitted in [N, N + 7] (race, A3 a), max queueSize over the hold ≤ L + 7·SHI, client
> `byteCap == K − admitted`, `countCap == 0`. C4: admitted == 96, `byteCap == countCap == 0`. C5: admitted in
> [12, 19], `byteCap == 0`, `countCap == K − admitted`. Relations: ΔD(C1) < ΔD(C2) < ΔD(C3) < ΔD(C4) and ΔD(C1) <
> 0.8·ΔD(C4). Predicted ΔD with no race: C1 120 MiB, C2 248 MiB, C3 504 MiB, C4 768 MiB, C5 96 MiB (≈ 2.0 × S per held
> call). Recorded only: heap (live histogram Total, `[B`), VmRSS, `nettyDirectMemoryUsage`, the `exceptions.callQueueTooBig`
> metric delta (it counts both caps), plateau stability, ΔD per admitted call as a multiple of S (B3g row 4 note when
> > 2.5).

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| `queueSize` plateaus at ≈ floor(L/S)·S ≤ L (+ a race of a few S), byte-cap rejections ≈ K − N, ΔD ordered C1 < C2 < C3 ≪ C4 and roughly ∝ N | Claim confirmed: the key caps the direct memory held by queued and running requests |
| `queueSize` > L + 7·S, or rejections ≈ 0 at C1 to C3 | Claim wrong: the check does not bind as traced |
| `queueSize` capped but ΔD at C1 ≈ ΔD at C4 | Claim wrong at the resource level: the counted bytes are capped but the memory is not (buffers retained elsewhere, for example rejected frames held, or pool retention dominates) |
| ΔD per admitted call ≫ 2.5·S | The cap holds but loosely; report the multiplier as the cap's effective factor (A3 c) |
| C4 does not exceed C3 | The workload did not move usage: the run does not discriminate (check timeouts, count cap, client) |
| C5 does not plateau at about 12 calls | The instruments or setup are wrong (the known cap was not seen); invalidate the run |
| `other` > 0 in CqLoad (timeouts, `RegionTooBusy`) | Interference; fix and rerun |

> **[A8, stage 4, 2026-12-08, before any reading — B3g rows made exhaustive]** `harness/analyze_cluster.py` applies A7's
> bands and maps them, in this order: a missing or failed reading → **Not confirmed**; config not as set or warm-up
> not 8 ok → **Not confirmed** (invalid arm); `other > 0` → **Not confirmed** (interference); C5 admitted outside
> [12, 19] → **Not confirmed** (instruments/setup wrong); in C1–C3 max queueSize > L + 7·S or no byte-cap rejection →
> **Refuted**; ΔD(C1) ≥ 0.8·ΔD(C4) → **Refuted** (counter capped, memory not); ΔD(C4) ≤ ΔD(C3) → **Not confirmed**
> (does not discriminate); every band PASS → **Confirmed — caps**; otherwise **Partial — caps** (does not settle).

**B3h. Controls.**
- C4 (same load, cap not binding) shows usage follows the load when L is large.
- C5 shows the instruments register a different, known cap.
- The idle baseline D0 is subtracted.
- One RS hosts both meta and `cq`. Meta locations are warmed before the hold, so meta lookups are not part of the load.
- `max.callqueue.length=10000` keeps the count cap out of C1 to C4. The two rejection messages are counted separately.
- Same table layout, value, K and C in every run, with a restart and a data wipe between runs.

**B4. Risks and cleanup.**
- **Disk:** about 0.5 GB of WAL and HFiles per cluster run plus the build (~3 GB), all under `$RUN` on local disk. Wipe `$RUN/data` between runs and remove `$RUN` at the end if not needed.
- **Memory:** cluster RS heap 2 GB plus up to 3 GB direct memory, master 2 GB, client 2 GB. The unit tier uses ~2.2 GB heap plus up to ~1 GB direct.
- **Ports:** 2281, 16100, 16110, 16120, 16130, chosen away from the defaults. Check them first with `ss -ltn`.
- **Blocked state:** never leave the hold file in place. `rm $RUN/hold` before stopping, otherwise handlers stay blocked and shutdown waits for them.
- **Cleanup:** stop the regionserver, master and zookeeper with `hbase-daemon.sh --config $RUN/conf stop …`. Kill any leftover `CqLoad` and `surefire` processes. Confirm with `jps` that no `HRegionServer`, `HMaster`, `HQuorumPeer`, `CqLoad` or surefire fork remains.
- **Shared tree:** do not build in or write to `~/hbase-2.6.7`; everything goes to `$RUN/src`.

## C. Sources read

- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/RpcServer.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/ServerRpcConnection.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/CallRunner.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/ServerCall.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/NettyServerRpcConnection.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/NettyRpcFrameDecoder.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/NettyRpcServerRequestDecoder.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/NettyRpcServer.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/RpcServerFactory.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/SimpleServerRpcConnection.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/SimpleRpcScheduler.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/RpcExecutor.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/BalancedQueueRpcExecutor.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/FastPathBalancedQueueRpcExecutor.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/RpcScheduler.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/MetricsHBaseServerWrapperImpl.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/util/DirectMemoryUtils.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/util/NettyEventLoopGroupConfig.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegionServer.java (grep only)
- hbase-server/src/main/java/org/apache/hadoop/hbase/coprocessor/RegionObserver.java
- hbase-hadoop-compat/src/main/java/org/apache/hadoop/hbase/ipc/MetricsHBaseServerSource.java
- hbase-hadoop-compat/src/main/java/org/apache/hadoop/hbase/ipc/MetricsHBaseServerSourceFactory.java
- hbase-hadoop-compat/src/main/java/org/apache/hadoop/hbase/metrics/ExceptionTrackingSource.java
- hbase-hadoop2-compat/src/main/java/org/apache/hadoop/hbase/metrics/ExceptionTrackingSourceImpl.java
- hbase-client/src/main/java/org/apache/hadoop/hbase/shaded/protobuf/RequestConverter.java
- hbase-client/src/main/java/org/apache/hadoop/hbase/client/RawAsyncTableImpl.java
- hbase-client/src/main/java/org/apache/hadoop/hbase/client/ConnectionUtils.java
- hbase-client/src/main/java/org/apache/hadoop/hbase/client/ConnectionRegistryFactory.java
- hbase-common/src/main/java/org/apache/hadoop/hbase/HConstants.java (grep only)
- hbase-common/src/main/resources/hbase-default.xml
- hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/TestRegionServerRejectDuringAbort.java
- hbase-server/src/test/java/org/apache/hadoop/hbase/client/TestAsyncClientPauseForServerOverloaded.java (grep only)
- hbase-server/src/test/java/org/apache/hadoop/hbase/ipc/TestCallRunner.java (grep only)
- hbase-annotations/src/test/java/org/apache/hadoop/hbase/testclassification/{RPCTests,MediumTests}.java
- conf/hbase-env.sh, conf/hbase-site.xml, conf/hadoop-metrics2-hbase.properties, bin/hbase, pom.xml (surefire settings)
- https://hbase.apache.org/book.html (first ~100 k characters)

## D. Stage-4 feedback

- **2026-12-08, stage 4 run 1 (node `pc89`):** results
  [`../../../stage4-runtime-verification/jingsong/results/hbase.ipc.server.max.callqueue.size-processRequest-maxQueueSizeInBytes--autonomous.md`](../../../stage4-runtime-verification/jingsong/results/hbase.ipc.server.max.callqueue.size-processRequest-maxQueueSizeInBytes--autonomous.md).
  **Unit: Confirmed — caps. Cluster: Confirmed — caps. Outcome class: true positive.** Amendments A1–A8 (above, all
  before any reading); frozen sha256 `1d161489b49f040b2676e6dc435fac62b7b8bd2bb867d8df51195817b8abe604`.
  Admitted calls were exactly floor(L/S) at every binding L (unit 7/15/31, cluster 15/31/63), the rest refused with
  "is hbase.ipc.server.max.callqueue.size too small?", and the no-cap controls held all 64 / 96. The held direct memory
  was exactly 8 MiB per admitted 4 MiB call (unit pinned 56/120/248/512 MiB; cluster NMT Internal 120/248/504/768 MiB),
  so the key caps RegionServer request memory at ≈ 2 × L for this request size, not L (the counted bytes are
  capped at L as B1 says; the memory factor is 2). The race overshoot (A3 a) did not occur at 8 connections.
  Each running put also holds a heap copy of its value (+16 MiB at 4 handlers): B3f's "heap shows no comparable step"
  does not hold as a relation (made recorded-only by A7).

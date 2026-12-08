# perRegionServerBufferQueueSize — verification solution  <!-- file: cases/perRegionServerBufferQueueSize-FlushWorker-perRegionServerBufferQueueSize--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | [`HTableMultiplexer.java:425`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-client/src/main/java/org/apache/hadoop/hbase/client/HTableMultiplexer.java#L425), `this.queue = new LinkedBlockingQueue<>(perRegionServerBufferQueueSize);` in the `FlushWorker` constructor. The given line is not an `if`: it installs the bound. The comparison itself is inside the JDK's `LinkedBlockingQueue.offer` (`count == capacity` → return `false`), reached from HBase at [`HTableMultiplexer.java:196`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-client/src/main/java/org/apache/hadoop/hbase/client/HTableMultiplexer.java#L196) (`return queue.offer(s);` in `put(TableName, Put, int)`). The file name keeps the given location (`FlushWorker`, operand `perRegionServerBufferQueueSize` as written at line 425); the enforcement point is line 196. |
| Pinned source | `rel/2.6.7` |
| Session / date | agent, 2026-12-07 |
| Estimate | `positive`: the value is the capacity of each per-RegionServer `LinkedBlockingQueue` of buffered `Put`s in the client. `offer` refuses (the put is dropped, `false` returned) once the queue holds that many, so the client heap held by buffered Puts scales with and is bounded by it. The bound is a count of Puts, not bytes. The live Put count per server can reach about 2× the value (queue plus the batch being sent), plus at most `hbase.client.max.retries.in.queue` retry tasks. |
| Ground | — |

## A. Constraint trace

**A1. The constraint.**
- **Name:** `perRegionServerBufferQueueSize`.
- **Kind:** a caller-supplied `int` argument of the public (deprecated) `HTableMultiplexer` constructors. It is a programmatic constant with no configuration key, JVM property or `hbase-default.xml` entry.
- **First declared:** as the constructor parameter at [`HTableMultiplexer.java:92`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-client/src/main/java/org/apache/hadoop/hbase/client/HTableMultiplexer.java#L92) (`HTableMultiplexer(Configuration conf, int perRegionServerBufferQueueSize)`), which delegates (`:94`) to the canonical constructor at [`HTableMultiplexer.java:103-104`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-client/src/main/java/org/apache/hadoop/hbase/client/HTableMultiplexer.java#L103-L104). That constructor stores it in the field `private final int perRegionServerBufferQueueSize` (`:82`, assigned `:110`). It is passed to every `FlushWorker` at `:234` and becomes the queue capacity at `:425`.
- **Unit:** number of `PutStatus` entries (one per `Put`) per RegionServer queue.
- **Default:** none, because the caller must pass a value. The javadoc (`:89-90`, `:100-101`) says it "determines the max number of the buffered Put ops for each region server before dropping the request". The in-tree tests use `100000` (`hbase-server/src/test/java/org/apache/hadoop/hbase/client/TestHTableMultiplexer.java:49`, `TestHTableMultiplexerFlushCache.java:54`, `TestRegionLocationCaching.java:51`).
- **Valid range:** `LinkedBlockingQueue(int)` throws `IllegalArgumentException` if capacity ≤ 0. That happens lazily, at the first `put` that creates a worker (`getQueue` `:234` → `:425`). `put(TableName, Put, int)` only catches `IOException` (`:198`), so a value ≤ 0 makes every `put` throw instead of returning `false`.
- **How it is set and changed:** only in application code, when the `HTableMultiplexer` is constructed. It is `final` (`:82`) and cannot be changed online. Changing it means constructing a new multiplexer, in practice restarting the client application. No daemon is involved.
- **Who reads it:** the HBase client library inside the application JVM that uses `HTableMultiplexer`.
- **Related knobs:** these are named here but are not the constraint:
  - `hbase.tablemultiplexer.flush.period.ms` (`:68-69`, default 100 ms at `:112`): how often each worker drains its queue.
  - `hbase.tablemultiplexer.init.threads` (`:70`, default 10 at `:113`): threads for the flush and retry scheduler.
  - `hbase.client.max.retries.in.queue` (`:71-72`, default 10000 at `:439`): a separate per-worker cap on Puts held for resubmission.
  - `hbase.client.retries.number` (`:108-109`, default 15 in `HConstants.java:879`).
  - `hbase.client.keyvalue.maxsize` (`HTable.java:209-211` with fallback `-1`; `hbase-default.xml:581-582` gives 10485760, which wins at runtime because `HBaseConfiguration.create()` loads `hbase-default.xml`): the per-cell size check.

**A2. What it caps.** The resource is the heap of the client process. Each accepted `Put` is wrapped in a `PutStatus` (`:194`, `:349-359`) and sits in the worker's queue until it is drained, and the `Put` holds its cells: `Put.addColumn` copies row, family, qualifier and value into a new `KeyValue` backing array (`Put.java:160-161` → `Mutation.java:159-161`). The compared quantity is the queue's element count (`LinkedBlockingQueue.count`) against its capacity, `perRegionServerBufferQueueSize`. HBase reports it as `FlushWorker.getTotalBufferedCount()` = `queue.size() + currentProcessingCount` (`:451-453`), exposed per server and in total via `getHTableMultiplexerStatus()` (`:221-223`, `:291`, `:299`, `:307`). The bound is on the **number** of Puts. Bytes per Put are not bounded by it: `validateMutation` (`ConnectionUtils.java:517-537`) only checks each cell against `hbase.client.keyvalue.maxsize`, not the number of cells, so buffered bytes ≈ count × Put size.

**A3. Mechanism.**
1. `put(TableName, Put)` (`:129-131`) and `put(TableName, List<Put>)` (`:144-162`) call `put(TableName, Put, int)` (`:177`).
2. That method validates the Put (`:183`), looks up the region location from the cache (`:188`, `reload=false`), and gets the queue for that location (`:191`). `getQueue` (`:227-242`) keys the `serverToFlushWorkerMap` by `HRegionLocation`, whose `equals`/`hashCode` use only the `ServerName` (`HRegionLocation.java:63-82`, `:123-125`). So there is one worker, and one queue, per RegionServer instance. On first use it creates the worker with the capacity (`:234`) and schedules it at a fixed rate of `flushPeriod` (`:237`).
3. **The bound** is installed at [`HTableMultiplexer.java:425`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-client/src/main/java/org/apache/hadoop/hbase/client/HTableMultiplexer.java#L425) and **enforced** at [`HTableMultiplexer.java:196`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-client/src/main/java/org/apache/hadoop/hbase/client/HTableMultiplexer.java#L196): `return queue.offer(s);`. Per the JDK, `offer` "Inserts the specified element ... if it is possible to do so immediately without exceeding the queue's capacity, returning `true` upon success and `false` if this queue is full". Insertion and the capacity check happen under the queue's put lock, so concurrent producers cannot overshoot the queue count.
4. **Below the limit:** the `PutStatus` is enqueued, `true` is returned, and the Put is retained until the next drain.
5. **At the limit:** `false` is returned. The single-put API reports `false`. The list API adds the Put to `failedPuts` and returns that list (`:151-158`). The multiplexer keeps no reference, so the Put is dropped and becomes garbage unless the caller keeps it. The failed counter is **not** incremented on this path: `totalFailedPutCount` only changes in `run()` (`:636`) and in resubmission (`:502`).
6. **Drain:** `FlushWorker.run()` (`:542-638`) does `queue.drainTo(processingList)` (`:549`), sets `currentProcessingCount` (`:555`), builds a `MultiAction` and sends it through `AsyncProcess` with 0 retries (`:437`, `:574-578`). It then blocks on `arf.waitUntilDone()` (`:578`) for up to the write RPC timeout (`:431-432`, `hbase.rpc.write.timeout` falling back to `hbase.rpc.timeout`, 60000 ms in `HConstants.java:976`).

**Overshoot and bypass paths (live Puts per server can exceed the capacity):**
- **(a) The batch being sent.** Once drained, Puts are in `processingList` and no longer count against the queue. While the RPC is outstanding (slow or stalled server) the queue refills to capacity. So live buffered Puts ≤ 2 × capacity per worker, and `getTotalBufferedCount()` can report up to 2 × capacity. `scheduleAtFixedRate` never runs the same worker concurrently, so a worker has only one batch in flight.
- **(b) Retry path.** Puts that fail are rescheduled on the executor by `resubmitFailedPut` (`:464-508`), held by `Runnable`s for `getNextDelay` ms. They are capped by a separate per-worker counter, `hbase.client.max.retries.in.queue` (default 10000; `:439`, `:473-478`), not by this constraint. On firing they re-enter through `put(...)` (`:498`), so they go back under the queue bound.
- **(c) One worker per server, never removed.** Workers are created per `ServerName` (which includes the start code) and there is no `remove` on `serverToFlushWorkerMap`. The total bound therefore scales with the number of RegionServers (and RegionServer restarts) the client has written to: total ≈ servers × capacity.
- **(d) Bytes per Put are unbounded** by this count (A2).
- **(e) `processingList` keeps references until the next run.** It is a reused `ArrayList` (`:412`) that is cleared only at the start of the next `run()` (`:548`), so the last batch stays referenced for up to one `flushPeriod`. Its backing array keeps its peak length (≤ capacity references).

**A4. Other consumers.** Other things use the same client heap outside this constraint:
- the retry `Runnable`s (A3(b));
- the serialized multi request in the RPC client's outbound buffers (Netty, possibly off-heap), up to about one batch of bytes per stalled server;
- the caller's own references, including the `failedPuts` list returned by `put(List)`;
- the connection's region-location cache, the `htable-pool` threads (`HTable.java:135-149`, unbounded `hbase.htable.threads.max`) and the scheduler threads.

On the server side, a batch of capacity × Put size is sent as one `multi` request. If that exceeds `hbase.ipc.max.request.size` (default 256 MB, `RpcServer.java:181`, `:196`, `:294`), the server rejects it, all its Puts fail and go to the retry path. This bounds which capacities are usable in a live drain, not the client buffer.

**A5. Evidence beyond the source.**
- JDK 8 `LinkedBlockingQueue` API documentation (constructor IAE for capacity ≤ 0, `offer` semantics, "capacity bound ... serves as a way to prevent excessive queue expansion"): https://docs.oracle.com/javase/8/docs/api/java/util/concurrent/LinkedBlockingQueue.html
- In-tree tests that exercise the class with capacity 100000 but never fill the queue: `TestHTableMultiplexer`, `TestHTableMultiplexerFlushCache`, `TestRegionLocationCaching` (hbase-server), `TestHTableMultiplexerViaMocks` (hbase-client).
- Class javadoc: deprecated since 2.2.0 in favour of `BufferedMutator` (`:59-61`).
- No JIRA relied on.

## B. Verification solution

**B1. Claim under test.** For a fixed Put size, the number of Puts an `HTableMultiplexer` accepts and holds for one RegionServer is at most `perRegionServerBufferQueueSize` while nothing is being sent, and at most 2 × `perRegionServerBufferQueueSize` while one batch is in flight. Further offers return `false`, and the client heap retained by buffered Puts scales with the value (≈ accepted × `Put.heapSize()`), not with the number of Puts offered. The claim is wrong if accepted or live Puts exceed these bounds, or if retained heap keeps growing with offered Puts once the queue is full.

### B2. Unit tier

Two in-JVM tests:
- **U1** (mocked connection, hbase-client): measures the operand exactly, with the drain disabled.
- **U2** (`HBaseTestingUtility` mini cluster, hbase-server): the batch-in-flight overshoot, using a server-side observer that stalls the first batch.

**B2a. Environment and build.**
- **Host:** Linux, JDK 8 (or 11), Maven ≥ 3.5.
- **Build copy:** copy the tree to local disk first and never build in the shared source:
  ```
  export W=/mydata/htm-o8          # any local disk dir with >= 20 GB free
  mkdir -p $W && rsync -a ~/hbase-2.6.7/ $W/src/ && cd $W/src
  mvn -pl hbase-server -am install -DskipTests -Dhadoop.profile=3.0
  ```
  This also builds hbase-client and its test jar dependencies.
- **Test sources** go in the copy only:
  - U1: `$W/src/hbase-client/src/test/java/org/apache/hadoop/hbase/client/TestHTableMultiplexerQueueCap.java` (same package, so package-private `getQueue` and `ConnectionConfiguration(Configuration)` are visible).
  - U2: `$W/src/hbase-server/src/test/java/org/apache/hadoop/hbase/client/TestHTableMultiplexerQueueCapStall.java`.
- **JVM options:** the surefire default `-Xmx2200m` (`pom.xml:728`, `:739`) is enough. Do not change it, so the heap figures are comparable.

> **A1 (stage 4, 2026-12-08, before the freeze; runbook only).** No build and no `mvn install` from the case copy
> (stage-4 rule: the node's `~/.m2` already holds every `2.6.7` module, built with `-Dhadoop.profile=3.0`). `$W` is the
> run folder `/mydata/jingsong-s4-hbase/perRegionServerBufferQueueSize-FlushWorker-perRegionServerBufferQueueSize-run1` on `pc75`, and
> `$W/src` is made with the environment's `copy-source.sh` (not `rsync ~/hbase-2.6.7`). Tests run as
> `mvn -B -pl <module> test -Dtest=<Class> -Dhadoop.profile=3.0 -DfailIfNoTests=false -Dsurefire.failIfNoSpecifiedTests=false`
> (Maven online), and the result is read from surefire's `Tests run / Failures / Errors`, not Maven's exit code. The
> surefire JVM gets `-Xmx2200m -Xms1000m` from `hbase-surefire.argLine` (no GC flag: Parallel GC on JDK 8); the tests
> print their JVM arguments and GC names (`MUXCAP-JVM`, `MUXSTALL-JVM` lines) so this is confirmed from inside. Harness:
> `../../../stage4-runtime-verification/jingsong/harness/perRegionServerBufferQueueSize-FlushWorker-perRegionServerBufferQueueSize--autonomous/unit-run.sh`.

**B2b. Knobs.**
- **U1:** `perRegionServerBufferQueueSize` C ∈ {1, 100, 10000}, plus a **positive control** C = `Integer.MAX_VALUE`, where the queue is effectively unbounded relative to the workload. C = 1 is the minimum valid value, and 10000 is half the workload. A separate check uses C = 0 to confirm the lower edge (IAE). C is set as the constructor argument.
- **Both tests:** `hbase.tablemultiplexer.flush.period.ms` = 3600000 in U1, so `run()` never fires during the test (`:237` initial delay = period), and the default 100 in U2. Both are set with `conf.setLong` before construction.
- **U2:** C ∈ {1000, 5000}.

**B2c. Workload.**
- **U1:** N = 20,000 Puts per server key, each with one cell of an 8 KiB value. Rows start with `a` (server A), plus a second run with rows alternating `a`/`b` (servers A and B) to show the bound is per server. Per Put, `Put.heapSize()` ≈ 8.4–8.6 KB, so:
  - C = 10000: about 85 MB buffered.
  - Control: about 170 MB buffered.

  Both fit easily in 2.2 GB. N > C for every capped value, so the limit is reached and passed.
- **U2:** a one-region table with a coprocessor that blocks the first `preBatchMutate` on a latch.
  1. Wave 1: C Puts of 8 KiB.
  2. Sleep 500 ms. The worker drains them and blocks in the RPC.
  3. Wave 2: N − C more, with N = 20,000.
  4. Release the latch within 30 s, well under the 60 s RPC timeout.

  Arithmetic: wave 2 can only add C to the empty queue, so accepted = 2C and rejected = N − 2C. The in-flight request is C × ~8.3 KB = 8.3 MB (C = 1000) or 41 MB (C = 5000), well under 256 MB.

**B2d. Observables and instruments.**
- **Accepted / rejected counts:** the return values of `put`.
- **The operand directly:** `mux.getQueue(loc).size()` (package-private, `:227`).
- **HBase's own figure:** `getHTableMultiplexerStatus().getTotalBufferedCounter()` and `getBufferedCounterForEachRegionServer()`.
- **Modelled heap:** Σ `Put.heapSize()` of accepted Puts.
- **Measured retained heap:** `MemoryMXBean.getHeapMemoryUsage().getUsed()` after `System.gc()` three times with 200 ms sleeps, before and after the workload.
- **U2, written rows:** the number written after release (`TEST_UTIL.countRows(table)`).
- **Not observable directly:** the exact retained size (the GC-based number is ±5 MB noise), and RPC buffer bytes.

**B2e. Procedure.**

1. Write U1 (abridged here; everything named exists in the tree):

```java
package org.apache.hadoop.hbase.client;
// imports: Configuration, HBaseConfiguration, HRegionLocation, ServerName, TableName, Bytes,
//          java.lang.management.*, java.util.concurrent.LinkedBlockingQueue, Mockito static mock/when/any*,
//          org.junit.jupiter.api.*, org.apache.hadoop.hbase.testclassification.{SmallTests,ClientTests}
@Tag(SmallTests.TAG) @Tag(ClientTests.TAG)
public class TestHTableMultiplexerQueueCap {
  static final TableName T = TableName.valueOf("muxcap");
  static final HRegionLocation LOC_A = new HRegionLocation(RegionInfoBuilder.newBuilder(T).build(),
      ServerName.valueOf("rs-a.example", 16020, 1L));
  static final HRegionLocation LOC_B = new HRegionLocation(RegionInfoBuilder.newBuilder(T).build(),
      ServerName.valueOf("rs-b.example", 16020, 1L));
  static final byte[] F = Bytes.toBytes("f"), Q = Bytes.toBytes("q"), V = new byte[8192];

  HTableMultiplexer mux(int cap) throws Exception {
    Configuration conf = HBaseConfiguration.create();
    conf.setLong(HTableMultiplexer.TABLE_MULTIPLEXER_FLUSH_PERIOD_MS, 3_600_000L);
    ClusterConnection c = mock(ClusterConnection.class);
    when(c.getConnectionConfiguration()).thenReturn(new ConnectionConfiguration(conf));
    when(c.getRegionLocation(any(TableName.class), any(byte[].class), anyBoolean()))
      .thenAnswer(i -> ((byte[]) i.getArgument(1))[0] == 'a' ? LOC_A : LOC_B);
    return new HTableMultiplexer(c, conf, cap);
  }
  static long heap() throws Exception { for (int i = 0; i < 3; i++) { System.gc(); Thread.sleep(200); }
    return ManagementFactory.getMemoryMXBean().getHeapMemoryUsage().getUsed(); }

  void run(int cap, int n, boolean twoServers) throws Exception {
    HTableMultiplexer m = mux(cap);
    long h0 = heap(), acc = 0, rej = 0, hs = 0;
    for (int i = 0; i < n; i++) {
      char p = twoServers && (i % 2 == 1) ? 'b' : 'a';
      Put put = new Put(Bytes.toBytes(p + String.format("%010d", i))).addColumn(F, Q, V);
      if (m.put(T, put)) { acc++; hs += put.heapSize(); } else { rej++; }
    }
    long h1 = heap();
    System.out.printf("RESULT cap=%d n=%d two=%b accepted=%d rejected=%d qA=%d qB=%s buffered=%d "
      + "sumHeapSize=%d heapDelta=%d%n", cap, n, twoServers, acc, rej, m.getQueue(LOC_A).size(),
      twoServers ? m.getQueue(LOC_B).size() : "-", m.getHTableMultiplexerStatus().getTotalBufferedCounter(),
      hs, h1 - h0);
    // keep m reachable until after h1
    m.getQueue(LOC_A).clear(); if (twoServers) m.getQueue(LOC_B).clear();
  }
  @Test public void cap1() throws Exception { run(1, 20_000, false); }
  @Test public void cap100() throws Exception { run(100, 20_000, false); }
  @Test public void cap10000() throws Exception { run(10_000, 20_000, false); }
  @Test public void controlUnbounded() throws Exception { run(Integer.MAX_VALUE, 20_000, false); }
  @Test public void cap100TwoServers() throws Exception { run(100, 20_000, true); }
  @Test public void cap0Throws() throws Exception {
    HTableMultiplexer m = mux(0);
    Assertions.assertThrows(IllegalArgumentException.class,
      () -> m.put(T, new Put(Bytes.toBytes("a1")).addColumn(F, Q, V)));
  }
}
```

Add assertions mirroring B2f: `accepted == min(n, cap)` per server, `qA == accepted` (single server), and `buffered == accepted`. The `printf` lines are the readings.

> **A2 (stage 4, 2026-12-08, before the freeze; instrument).** The connection is a `java.lang.reflect.Proxy` stub of
> `ClusterConnection`, not a Mockito mock: Mockito keeps every invocation of `getRegionLocation` with its arguments
> (the Put's row array) and a stack-trace location, 20,000 records per test, which would add heap that grows with the
> **offered** Puts and so mimic the "rejected Puts retained" row. The stub answers `getRegionLocation` (row `a…` → A,
> else B), `getConnectionConfiguration`, `isClosed` = false, and null/0/false otherwise (what `HTableMultiplexer` and the
> `FlushWorker` constructor call: `HTableMultiplexer.java:188, :426-429`; `AsyncProcess.java:160-194`).
>
> **A3 (stage 4, 2026-12-08, before the freeze; instrument and observable).** `heap()` runs `System.runFinalization()`
> before each of the three `System.gc()` (order-3 lesson: objects pending finalization inflated a baseline by 7.2 MB). A
> `@BeforeAll` warm-up sends 200 Puts through a C = 1 and a C = MAX multiplexer and clears them, so class
> initialisation is not inside the first test's window (the instrument check below found a 4.2 MB low first reading
> without a warm-up). After `h1`, each test also clears the queues and records `dClear = h1 − h2` (informational, no band).
> `RESULT` adds `acceptedA`, `acceptedB`, `perServer` and `failed`. Full test: `../../../stage4-runtime-verification/jingsong/harness/perRegionServerBufferQueueSize-FlushWorker-perRegionServerBufferQueueSize--autonomous/TestHTableMultiplexerQueueCap.java`.
> **Instrument check (2026-12-08 06:08 UTC, before the freeze, `../../../stage4-runtime-verification/jingsong/harness/perRegionServerBufferQueueSize-FlushWorker-perRegionServerBufferQueueSize--autonomous/calib-run.sh`, `HeapCalib.java`):** one buffered
> entry (Put + row copy + family map + `KeyValue` + its backing array + `PutStatus` + `LinkedBlockingQueue$Node`), measured
> as the used-heap drop when a queue of 20,000 is cleared, is exactly **b_u = 8,584 B** for this Put shape (8 KiB value,
> 11-byte row) under both Parallel and G1, and **b_c = 10,632 B** for the cluster shape (10 KiB value); `Put.heapSize()` is
> 8,544 B and 10,592 B (b = heapSize + 40 B: `PutStatus` 24 B + node 24 B − the shared family key that `heapSize` counts).

2. Run U1:
   ```
   cd $W/src
   mvn -pl hbase-client test -Dtest=TestHTableMultiplexerQueueCap -Dhadoop.profile=3.0
   grep RESULT hbase-client/target/surefire-reports/*TestHTableMultiplexerQueueCap*-output.txt
   ```
   (Or read the `RESULT` lines from the console.)

3. Write U2:

```java
package org.apache.hadoop.hbase.client;
@Tag(LargeTests.TAG) @Tag(ClientTests.TAG)
public class TestHTableMultiplexerQueueCapStall {
  static final HBaseTestingUtility U = new HBaseTestingUtility();
  static final CountDownLatch RELEASE = new CountDownLatch(1);
  static final AtomicBoolean FIRST = new AtomicBoolean(true);
  public static class Stall implements RegionCoprocessor, RegionObserver {
    @Override public Optional<RegionObserver> getRegionObserver() { return Optional.of(this); }
    @Override public void preBatchMutate(ObserverContext<RegionCoprocessorEnvironment> c,
        MiniBatchOperationInProgress<Mutation> mb) throws IOException {
      if (FIRST.compareAndSet(true, false)) {
        try { RELEASE.await(30, TimeUnit.SECONDS); } catch (InterruptedException e) { throw new IOException(e); }
      }
    }
  }
  @BeforeAll static void up() throws Exception { U.startMiniCluster(1); }
  @AfterAll static void down() throws Exception { U.shutdownMiniCluster(); }

  // one method per cap; parameterize via a system property -Dcap=1000|5000 (run twice), because
  // the static latch/flag are single-use
  @Test public void stall() throws Exception {
    int cap = Integer.getInteger("cap", 1000), n = 20_000;
    TableName t = TableName.valueOf("muxstall" + cap);
    Table table = U.createTable(TableDescriptorBuilder.newBuilder(t)
      .setColumnFamily(ColumnFamilyDescriptorBuilder.of("f")).setCoprocessor(Stall.class.getName()).build(), null);
    U.waitUntilAllRegionsAssigned(t);
    Configuration conf = new Configuration(U.getConfiguration());   // flush period default 100 ms
    HTableMultiplexer m = new HTableMultiplexer(U.getConnection(), conf, cap);
    byte[] V = new byte[8192];
    int acc = 0;
    for (int i = 0; i < n; i++) {
      if (i == cap) Thread.sleep(500);              // let the worker drain wave 1 and block
      if (m.put(t, new Put(Bytes.toBytes(String.format("r%010d", i))).addColumn(Bytes.toBytes("f"),
          Bytes.toBytes("q"), V))) acc++;
    }
    long buffered = m.getHTableMultiplexerStatus().getTotalBufferedCounter();
    System.out.printf("RESULT cap=%d accepted=%d buffered=%d%n", cap, acc, buffered);
    RELEASE.countDown();
    U.waitFor(60_000, () -> m.getHTableMultiplexerStatus().getTotalBufferedCounter() == 0);
    System.out.printf("RESULT cap=%d rows=%d failed=%d%n", cap, U.countRows(table),
      m.getHTableMultiplexerStatus().getTotalFailedCounter());
  }
}
```

(Use `U.getConnection()` rather than a new connection, so `close()` is not needed. If `createTable(TableDescriptor, byte[][])` with `null` splits is not accepted, use `U.getAdmin().createTable(desc)` and `U.getConnection().getTable(t)`.)

4. Run U2 twice, once per C:
   ```
   mvn -pl hbase-server test -PrunLargeTests -Dtest=TestHTableMultiplexerQueueCapStall -Dcap=1000 -Dhadoop.profile=3.0
   ```
   Repeat with `-Dcap=5000`. If the system property is not forwarded to the fork, add `-DargLine="-Dcap=5000"` appended to the existing argLine, or hard-code the cap in two methods with separate tables and latches.

5. Confirm no test JVM is left: `jps | grep -i surefire` is empty. Optionally delete `$W/src/*/target/test-data`.

**B2f. Predictions.**

U1, N = 20,000, 8 KiB values, one server unless noted:

| C | accepted | rejected | qA = buffered | Σ heapSize | heapDelta |
|---|---|---|---|---|---|
| 1 | 1 | 19,999 | 1 | ≈ 8.5 KB | ≈ 0 (noise) |
| 100 | 100 | 19,900 | 100 | ≈ 0.85 MB | < 5 MB (noise) |
| 10,000 | 10,000 | 10,000 | 10,000 | ≈ 85 MB | ≈ 85 MB ± 10 MB |
| MAX (control) | 20,000 | 0 | 20,000 | ≈ 170 MB | ≈ 170 MB ± 15 MB |
| 100, two servers | 200 (100 A + 100 B) | 19,800 | qA = 100, qB = 100, buffered 200 | ≈ 1.7 MB | noise |
| 0 | — | — | `put` throws `IllegalArgumentException` | — | — |

Relation: accepted per server = min(N_server, C) exactly, and heapDelta ∝ accepted (≈ 8.5 KB each), independent of N once N > C.

> **A4 (stage 4, 2026-12-08, before the freeze; exact U1 predictions, retained copies, noise).** Every retained copy on
> the measured path, counted from source: `put` wraps the caller's Put in one new `PutStatus` (`:194`) and `offer` adds
> one queue node (`:196`); `addColumn` copies row, family, qualifier and value into one `KeyValue` array
> (`Mutation.java:159-161`), and the Put keeps its own row copy (`Put.java:58-66`). Nothing else holds an accepted Put
> while the drain is off (no `run()`, so no `processingList`, `Action`, request or retry task), and nothing holds a
> rejected one (the stub keeps no arguments, A2). Per accepted entry the heap is therefore b_u = 8,584 B (A3 check).
> Constant per multiplexer: one `FlushWorker`, its `AsyncProcess`, one scheduler thread (warm-up loads the classes).
> **Noise allowance:** ε = 8 MiB + 2 % of the model, both ways (GC-based used-heap after three full collections; the
> check above was exact to the byte after the first repetition, so 8 MiB covers residual young-generation and
> class-loading noise; 2 % covers per-object alignment differences). Frozen values (`run1/predictions.txt`):
>
> | C | acceptedA / B | rejected | qA (qB) = buffered | Σ heapSize | heapDelta model | band | Refuted if heapDelta > |
> |---|---|---|---|---|---|---|---|
> | 1 | 1 / 0 | 19,999 | 1 | 8,544 | 8,584 | [−8,380,196, 8,397,364] | 85,844,292 |
> | 100 | 100 / 0 | 19,900 | 100 | 854,400 | 858,400 | [−7,547,376, 9,264,176] | 86,269,200 |
> | 10,000 | 10,000 / 0 | 10,000 | 10,000 | 85,440,000 | 85,840,000 | [75,734,592, 95,945,408] | 128,760,000 |
> | MAX (control) | 20,000 / 0 | 0 | 20,000 | 170,880,000 | 171,680,000 | [159,857,792, 183,502,208] | — |
> | 100, two servers | 100 / 100 | 19,800 | 100 (100), buffered 200 | 1,708,800 | 1,716,800 | [−6,706,144, 10,139,744] | 86,698,400 |
> | 0 | — | — | `put` throws `IllegalArgumentException` | — | — | — | — |
>
> "Refuted if" = the model plus half of the rejected Puts' bytes (½ × rejected × b_u): at least half the dropped
> Puts would then be retained somewhere. Counts are exact (no tolerance).

U2, N = 20,000, 8 KiB values, first batch stalled:

| C | accepted | buffered during stall | rows after release | failed |
|---|---|---|---|---|
| 1000 | 2000 | 2000 | 2000 | 0 |
| 5000 | 10,000 | 10,000 | 10,000 | 0 |

Accepted and buffered = 2C, never more.

> **A5 (stage 4, 2026-12-08, before the freeze; U2 runbook and prediction).** (1) The worker is created and scheduled at
> the **first** Put (`:234-237`) and then runs every 100 ms, so its first drain can fall inside wave 1 and take k < C
> Puts; it then blocks on that batch and the queue refills to C. The exact relation is **accepted = buffered = k + C,
> queue = C, 1 ≤ k ≤ C**, with k = `getTotalBufferedCounter()` − `queue.size()` (= `currentProcessingCount`, `:451-453`,
> `:555`) read during the stall; the filed "2C" is the case k = C, and 2C stays the upper bound. Rows after release =
> accepted, failed = 0. (2) Both C values run in **one** class and one mini cluster, as two methods with one table each
> (`muxstall1000`, `muxstall5000`) and a per-table latch and first-batch flag, instead of `-Dcap` and two Maven runs;
> the class is tagged `MediumTests` so it runs in surefire's default second part (no `-PrunLargeTests`). The table is
> created with `U.getAdmin().createTable(desc)`. The test prints `WAVE1` (accepted and time at the end of wave 1),
> `RESULT … queue, inFlight_k, firstBatchAtServer` and `AFTER rows, failed`. Full test:
> `../../../stage4-runtime-verification/jingsong/harness/perRegionServerBufferQueueSize-FlushWorker-perRegionServerBufferQueueSize--autonomous/TestHTableMultiplexerQueueCapStall.java`.

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| U1 accepted = min(N, C) per server, queue size = C, heapDelta ≈ C × 8.5 KB, control ≈ N × 8.5 KB | Claim confirmed: the capacity bounds buffered Puts and their heap. |
| U1 accepted > C for one server, or queue size > C | Claim wrong: the bound is not enforced. |
| U1 heapDelta at C = 10000 ≈ control (≈ 170 MB) | Claim wrong: rejected Puts are retained elsewhere. |
| Two-server run accepts 200 | Bound is per server, as traced. 100 would mean global, which contradicts A3. |
| C = 0 returns `false` instead of throwing | The trace in A1 is wrong (harmless to the claim). |
| U2 accepted = buffered = 2C | Overshoot (a) confirmed, and bounded at 2C. |
| U2 accepted > 2C | Claim wrong: an unbounded path exists. |
| U2 accepted = C | The worker had not drained before wave 2. Increase the sleep; this is not evidence either way. |
| U2 rows < accepted with failed > 0 | Stall exceeded a timeout. Rerun with a shorter latch; this does not bear on the cap. |

> **A6 (stage 4, 2026-12-08, before the freeze; verdict rows for the unit tier).** The readings above map to verdicts
> as follows (effect in brackets). Each reading row above keeps its meaning.
>
> | Row | Readings | Verdict |
> |---|---|---|
> | W1 | Surefire `Tests run: 6, Failures: 0, Errors: 0` (U1) and `2, 0, 0` (U2). U1: every count exactly as A4 (accepted per server = min(N_s, C), queue = buffered = accepted, rejected = N − accepted, two-server 100 + 100), every heapDelta in its A4 band (control included), C = 0 throws. U2: at both C, accepted = buffered = k + C, queue = C, 1 ≤ k ≤ C, rows = accepted, failed = 0 | **Confirmed — caps** |
> | W2 | U1 accepted > C for a server or queue > C; or U2 accepted > k + C or > 2C; or a capped heapDelta above its "Refuted if" value; or heapDelta(C = 10,000) ≥ heapDelta(control) − 8 MiB | **Refuted — does not cap** |
> | W3 | All counts as W1, but a heapDelta outside its band without meeting W2 | **Partial — caps** (does not settle) |
> | W4 | U2 k = 0 (accepted = C, worker had not drained) or rows ≠ accepted / failed > 0 after one rerun; U1 accepted < min(N_s, C); control heapDelta below its band (the workload did not move the heap) | **Not confirmed** |
> | W5 | A test did not compile or errored outside its assertions (environment, mini cluster start) | **Invalid** (fix and rerun the tier) |
>
> C = 0 returning `false` instead of throwing is recorded (A1 trace wrong) and does not change the row.

**B2h. Controls.**
- The C = MAX run uses the same workload and shows that heap does move when no cap binds.
- The drain is disabled in U1, so every accepted Put is still in the queue. No server or RPC is involved, which excludes write-side effects.
- The two-server run separates per-server from global bounding.
- `Put.heapSize()` is a model, and the GC-measured delta checks it.
- U2's in-flight batch is pinned by the latch, so the 2C figure is not a timing accident. U2's row count after release shows the accepted Puts were really kept, not silently dropped.

### B3. Cluster tier

**B3a. Environment and build.**
- **Host:** one Linux host, ≥ 12 GB RAM, ≥ 10 GB free local disk at `$RUN`. Pseudo-distributed HBase on the local filesystem: one HQuorumPeer, one HMaster and one HRegionServer as separate processes, plus a client JVM running a small program `MuxCap` against the distribution's classpath.
- **Build:** from the local copy `$W/src` (B2a):
  ```
  cd $W/src
  mvn clean install -DskipTests -Dhadoop.profile=3.0
  mvn package assembly:single -DskipTests -Dhadoop.profile=3.0
  export RUN=/mydata/htm-o8/run; mkdir -p $RUN
  tar -xzf hbase-assembly/target/hbase-2.6.7-bin.tar.gz -C $RUN
  export HB=$RUN/hbase-2.6.7 HBASE_CONF_DIR=$RUN/hbase-2.6.7/conf
  ```
- **`$HB/conf/hbase-site.xml`** (replace the shipped one):
  - `hbase.cluster.distributed` = `true`
  - `hbase.rootdir` = `file://$RUN/root` (write the expanded path)
  - `hbase.wal.dir` = `file://$RUN/wal`
  - `hbase.tmp.dir` = `$RUN/tmp`
  - `hbase.zookeeper.quorum` = `localhost`
  - `hbase.zookeeper.property.dataDir` = `$RUN/zk`
  - `hbase.unsafe.stream.capability.enforce` = `false` (required on the local filesystem, see `conf/hbase-site.xml` in the tree)
- **`$HB/conf/hbase-env.sh`**, append:
  ```
  export JAVA_HOME=<jdk8 or 11>
  export HBASE_LOG_DIR=$RUN/logs HBASE_PID_DIR=$RUN/pids HBASE_MANAGES_ZK=true
  export HBASE_HEAPSIZE=1G
  export HBASE_REGIONSERVER_OPTS="$HBASE_REGIONSERVER_OPTS -Xmx2g"
  ```
- **Client JVM:** `-Xmx3g -XX:+UseG1GC -XX:NativeMemoryTracking=summary`.
- **Ports:** defaults 2181, 16000, 16010, 16020, 16030. Check that they are free with `ss -ltn` first. If any is taken, set `hbase.zookeeper.property.clientPort`, `hbase.master.port`, `hbase.master.info.port`, `hbase.regionserver.port` and `hbase.regionserver.info.port` to free values.

> **A7 (stage 4, 2026-12-08, before the freeze; runbook and instrument).** (1) No build: the node's built distribution
> (`/mydata/jingsong-s4-hbase/hbase-2.6.7`, `-Dhadoop.profile=3.0`) is copied to `$W/hbase` (environment.md §4); `$RUN`
> is `$W/cluster`. (2) Configuration: the shipped `conf/` copied to `$RUN/conf`, with `hbase.tmp.dir` = `$RUN/tmp`
> (absolute) and `hbase.cluster.distributed` = `true`; rootdir, WAL and ZooKeeper data follow `hbase.tmp.dir`
> (`${hbase.tmp.dir}/hbase`, `…/zookeeper`), so all stay in the run folder and the other filed keys are not needed;
> `hbase.unsafe.stream.capability.enforce=false` is already in the shipped file. `HBASE_HEAPSIZE=1G`,
> `HBASE_REGIONSERVER_OPTS=-Xmx2g`, `HBASE_MANAGES_ZK=true` and the log/pid dirs are exported in the run script instead
> of appended to `hbase-env.sh` (same effect; `-Xmx2g` comes last on the RegionServer command line and wins). (3) Stop with
> `hbase master stop --shutDownCluster`, then `hbase-daemon.sh stop zookeeper` (environment.md §4). (4) `jcmd` is the
> JDK 8 one (`$JAVA_HOME/bin/jcmd`; the one on `PATH` is JDK 11); `jps` is not used (process checks with `ps`). (5) The
> client classpath is `$RUN/client` + `lib/client-facing-thirdparty/log4j*.jar` + `hbase classpath`, with a WARN-level
> log4j2 file. (6) `MuxCap` is placed in package `org.apache.hadoop.hbase.client` so it can read the operand directly
> (`getQueue(loc).size()`, `:227`) and, in Phase A, clear the queue after `MEASURE` and print `END … dEnd` (heap at
> `MEASURE` − heap after the clear); it warms the RPC path with one `Table.exists` before the baseline, settles 3 s in
> Phase A, runs `System.runFinalization()` in `heap()`, and prints `JVM`, `START`, `WAVE1`, `queue`, `inFlight_k`,
> `d0`. The class histogram also records `HTableMultiplexer$PutStatus` and `LinkedBlockingQueue$Node`. All client runs
> use `-Xmx3g -XX:+UseG1GC -XX:NativeMemoryTracking=summary -XX:+ExitOnOutOfMemoryError`. Full program and script:
> `../../../stage4-runtime-verification/jingsong/harness/perRegionServerBufferQueueSize-FlushWorker-perRegionServerBufferQueueSize--autonomous/MuxCap.java`, `../../../stage4-runtime-verification/jingsong/harness/perRegionServerBufferQueueSize-FlushWorker-perRegionServerBufferQueueSize--autonomous/cluster-run.sh`.

**B3b. Knobs.**
- **C (`perRegionServerBufferQueueSize`):** the `MuxCap` argument, fixed per client run. Values {1000, 10000, 50000}, plus the **positive control** 1,000,000, which is effectively unbounded vs N = 100,000. They are spread over 1.7 decades, so heap differences of 10 MB → 530 MB are far above noise.
- **Phase A:** client `hbase.tablemultiplexer.flush.period.ms` = 600000, set in the program with `conf.setLong`. Nothing is drained during the measurement, so the queue is the only holder.
- **Phase B:** flush period 100 (default) and the RegionServer frozen with `SIGSTOP` for ≤ 15 s. This exercises the realistic overshoot. Values are C ∈ {1000, 10000} plus control 1,000,000. C = 50,000 is excluded because one batch (≈ 515 MB) would exceed `hbase.ipc.max.request.size` 256 MB after resume.
- No daemon restart is needed between runs: C and the flush period are client-side, so each run is a new client JVM.

**B3c. Workload.**
- **Table:** `muxcap`, one family `f`, one region, on the single RegionServer. There is one worker, so per-server equals total.
- **Puts:** N = 100,000, row `r%010d`, one cell of a 10 KiB value. `Put.heapSize()` ≈ 10.6 KB, so offered bytes ≈ 1.06 GB.
- **Phase A:** all N offered back to back. Retained ≈ min(N, C) × 10.6 KB:

  | C | Retained |
  |---|---|
  | 1000 | 10.6 MB |
  | 10000 | 106 MB |
  | 50000 | 530 MB |
  | control | 1.06 GB (fits in 3 GB) |

- **Phase B:**
  1. Warm-up put, wait 2 s.
  2. `SIGSTOP` the RegionServer.
  3. Wave 1: W = min(C, 10000) Puts, then sleep 1 s.
  4. Wave 2: the remaining N − W.

  Predicted accepted = W + min(C, N − W):

  | C | Accepted | Live | In-flight request |
  |---|---|---|---|
  | 1000 | 2000 | ≈ 21 MB | ≈ 10 MB |
  | 10000 | 20,000 | ≈ 212 MB | ≈ 103 MB |
  | control | 100,000 | ≈ 1.06 GB | — |

- **Duration:** each run is under 1 min. The stall is ≤ 15 s, well under the RPC timeout (60 s) and the ZK session timeout (90 s; HQuorumPeer sets `maxSessionTimeout` to `zookeeper.session.timeout`, `HQuorumPeer.java:150`).

**B3d. Observables and instruments.**
- **In-program `MuxCap` output:** accepted and rejected counts, `getTotalBufferedCounter()`, `getTotalFailedCounter()`, Σ `heapSize()` of accepted Puts, and heap used after `System.gc()`, at BASELINE and MEASURE pauses.
- **External, at each pause:**
  - `jcmd $PID GC.class_histogram` (forces a full GC, live objects only). Record the instance count of `org.apache.hadoop.hbase.client.Put`, `org.apache.hadoop.hbase.KeyValue`, `org.apache.hadoop.hbase.client.HTableMultiplexer$PutStatus`, and the bytes of `[B`.
  - `jcmd $PID GC.heap_info`.
  - In Phase B, `jcmd $PID VM.native_memory summary`: the "Other" (JDK 11) or "Internal" (JDK 8) category for Netty direct buffers.
- **RegionServer:** process state via `ps -o stat= -p $RS` (should be `T` while stopped), and row count after resume via `count 'muxcap'` in `hbase shell`.
- **Not directly observable:** the split of `[B` bytes between buffered Puts and other client structures. Use the delta to BASELINE, and the `Put`/`PutStatus` instance counts, which are exact.

**B3e. Procedure.**

1. Start the daemons without ssh (`start-hbase.sh` would ssh to localhost for ZooKeeper):
   ```
   $HB/bin/hbase-daemon.sh --config $HBASE_CONF_DIR start zookeeper
   $HB/bin/hbase-daemon.sh --config $HBASE_CONF_DIR start master
   $HB/bin/hbase-daemon.sh --config $HBASE_CONF_DIR start regionserver
   ```
   Wait until `echo status | $HB/bin/hbase shell -n` shows 1 live server.
2. Create the table: `echo "create 'muxcap', 'f'" | $HB/bin/hbase shell -n`.
3. Create the client program `$RUN/client/MuxCap.java`:

```java
import java.io.File;
import java.lang.management.ManagementFactory;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.HBaseConfiguration;
import org.apache.hadoop.hbase.TableName;
import org.apache.hadoop.hbase.client.*;
import org.apache.hadoop.hbase.util.Bytes;

public class MuxCap {   // args: C N valueBytes flushMs W runDir modeB(true|false)
  static void waitFor(File f) throws Exception { while (!f.exists()) Thread.sleep(200); }
  static long heap() throws Exception { for (int i = 0; i < 3; i++) { System.gc(); Thread.sleep(200); }
    return ManagementFactory.getMemoryMXBean().getHeapMemoryUsage().getUsed(); }
  public static void main(String[] a) throws Exception {
    int C = Integer.parseInt(a[0]), N = Integer.parseInt(a[1]), S = Integer.parseInt(a[2]);
    long flush = Long.parseLong(a[3]); int W = Integer.parseInt(a[4]); File run = new File(a[5]);
    boolean modeB = Boolean.parseBoolean(a[6]);
    String pid = ManagementFactory.getRuntimeMXBean().getName().split("@")[0];
    Configuration conf = HBaseConfiguration.create();
    conf.setLong("hbase.tablemultiplexer.flush.period.ms", flush);
    TableName t = TableName.valueOf("muxcap");
    byte[] F = Bytes.toBytes("f"), Q = Bytes.toBytes("q"), V = new byte[S];
    new java.util.Random(1).nextBytes(V);
    Connection conn = ConnectionFactory.createConnection(conf);
    try (RegionLocator rl = conn.getRegionLocator(t)) { rl.getAllRegionLocations(); } // warm cache
    HTableMultiplexer m = new HTableMultiplexer(conn, conf, C);
    if (modeB) { m.put(t, new Put(Bytes.toBytes("warm")).addColumn(F, Q, V)); Thread.sleep(2000);
      System.out.println("READY-TO-STOP pid=" + pid); waitFor(new File(run, "stopped")); }
    System.out.println("BASELINE pid=" + pid + " heapUsed=" + heap()); waitFor(new File(run, "b.go"));
    long acc = 0, rej = 0, hs = 0;
    for (int i = 0; i < N; i++) {
      if (modeB && i == W) Thread.sleep(1000);
      Put p = new Put(Bytes.toBytes(String.format("r%010d", i))).addColumn(F, Q, V);
      if (m.put(t, p)) { acc++; hs += p.heapSize(); } else rej++;
    }
    HTableMultiplexer.HTableMultiplexerStatus st = m.getHTableMultiplexerStatus();
    System.out.println("MEASURE pid=" + pid + " C=" + C + " accepted=" + acc + " rejected=" + rej
      + " buffered=" + st.getTotalBufferedCounter() + " failed=" + st.getTotalFailedCounter()
      + " sumHeapSize=" + hs + " heapUsed=" + heap());
    waitFor(new File(run, "m.go"));
    if (modeB) { long end = System.currentTimeMillis() + 90_000;
      while (m.getHTableMultiplexerStatus().getTotalBufferedCounter() > 0 && System.currentTimeMillis() < end)
        Thread.sleep(500);
      st = m.getHTableMultiplexerStatus();
      System.out.println("AFTER buffered=" + st.getTotalBufferedCounter() + " failed=" + st.getTotalFailedCounter()); }
    m.close(); System.exit(0);
  }
}
```

   Compile it:
   ```
   CP=$($HB/bin/hbase classpath)
   javac -cp "$CP" -d $RUN/client $RUN/client/MuxCap.java
   ```

4. **Phase A**, for each C in 1000, 10000, 50000, 1000000:
   1. Start the client:
      ```
      rm -f $RUN/{b.go,m.go,stopped}
      java -Xmx3g -XX:+UseG1GC -cp "$RUN/client:$CP" MuxCap $C 100000 10240 600000 100000 $RUN false > $RUN/A-$C.out 2>&1 &
      ```
   2. Wait for `BASELINE` in the output, then `jcmd $PID GC.class_histogram > $RUN/A-$C-hist0.txt; jcmd $PID GC.heap_info >> $RUN/A-$C-hist0.txt; touch $RUN/b.go`.
   3. Wait for `MEASURE`, then take the same two commands into `A-$C-hist1.txt`, then `touch $RUN/m.go`.
   4. The client exits. Confirm with `jps` that `MuxCap` is gone.
5. **Phase B**, for each C in 1000, 10000, 1000000, with W = min(C, 10000):
   1. Start the client with flush 100 and modeB true:
      ```
      rm -f $RUN/{b.go,m.go,stopped}
      java -Xmx3g -XX:+UseG1GC -XX:NativeMemoryTracking=summary -cp "$RUN/client:$CP" MuxCap $C 100000 10240 100 $W $RUN true > $RUN/B-$C.out 2>&1 &
      ```
   2. On `READY-TO-STOP`:
      ```
      RS=$(jps | awk '/HRegionServer/{print $1}')
      kill -STOP $RS; date +%s.%N > $RUN/stopped
      ```
   3. On `BASELINE`, take the histogram, heap_info and `VM.native_memory summary` into `B-$C-hist0.txt`, then `touch $RUN/b.go`.
   4. On `MEASURE`, take the same three into `B-$C-hist1.txt`, then `kill -CONT $RS; touch $RUN/m.go`. Check that ≤ 15 s passed since `stopped`; if more, discard the run.
   5. Wait for `AFTER`. For C ≤ 10000, run `echo "count 'muxcap'" | $HB/bin/hbase shell -n`, then `truncate 'muxcap'` before the next run.
   6. For the control, skip the count. Its post-resume drain of 90,000 Puts is one > 256 MB request and is expected to fail into the retry path (A4). Truncate the table.

> **A8 (stage 4, 2026-12-08, before the freeze; runbook).** In Phase B the control client exits right after `m.go`
> (prints `AFTER skipped`), without waiting for its drain: no prediction uses it, and it avoids building a ≈ 1 GB request
> in the client. The table is still truncated.
>
> **A9 (stage 4, 2026-12-08, before the freeze; runbook).** The stop limit in step 5.4 is **30 s** (from `stopped` to
> `kill -CONT`), not 15 s: the `MEASURE` step runs three full GCs of up to 1 GB live, a class histogram and an NMT summary
> while the RegionServer is stopped. 30 s stays under the 60 s RPC timeout and the 90 s ZooKeeper session (order-2
> lesson: < ≈ 30 s is safe on these nodes). A run over 30 s is discarded and repeated once.
6. **Stop:**
   ```
   $HB/bin/hbase-daemon.sh --config $HBASE_CONF_DIR stop regionserver
   $HB/bin/hbase-daemon.sh --config $HBASE_CONF_DIR stop master
   $HB/bin/hbase-daemon.sh --config $HBASE_CONF_DIR stop zookeeper
   ```
   `jps` must show no `HRegionServer`, `HMaster`, `HQuorumPeer` or `MuxCap`. Make sure the RegionServer is not left in state `T` (send `kill -CONT` before stopping).

**B3f. Predictions.**

Phase A (no drain). `Put`, `KeyValue` and `PutStatus` counts are the MEASURE − BASELINE deltas. `[B` delta ≈ live delta.

| C | accepted | rejected | buffered | `Put` / `PutStatus` | Live-heap delta |
|---|---|---|---|---|---|
| 1000 | 1000 | 99,000 | 1000 | +1000 / +1000 | ≈ 10.6 MB (± 5 MB) |
| 10000 | 10,000 | 90,000 | 10,000 | +10,000 | ≈ 106 MB (± 10 MB) |
| 50000 | 50,000 | 50,000 | 50,000 | +50,000 | ≈ 530 MB (± 30 MB) |
| control 1,000,000 | 100,000 | 0 | 100,000 | +100,000 | ≈ 1.06 GB (± 60 MB) |

Relation: live delta ≈ `sumHeapSize` ≈ min(N, C) × 10.6 KB, and the rejected Puts leave nothing behind.

Phase B (RegionServer stopped, one batch in flight):

| C | accepted | buffered | `Put` delta | Live-heap delta | NMT Other/Internal growth | After resume |
|---|---|---|---|---|---|---|
| 1000 | 2000 | 2000 | +2000 | ≈ 21 MB | ≤ ≈ 10 MB (one serialized batch) | rows = 2001 (incl. warm-up), failed = 0 |
| 10000 | 20,000 | 20,000 | +20,000 | ≈ 212 MB | ≤ ≈ 105 MB | rows = 20,001, failed = 0 |
| control 1,000,000 | 100,000 | 100,000 | +100,000 | ≈ 1.06 GB | — | — |

Relation: live Puts ≤ 2C, i.e. W + C.

> **A10 (stage 4, 2026-12-08, before the freeze; exact cluster predictions, retained copies, noise).**
> **Retained copies.** Phase A: as A4, one entry per accepted Put of b_c = 10,632 B (instrument check, A3), nothing
> for a rejected Put (`PutStatus` and Put become garbage at `:196`), no drain. Phase B adds, for the k Puts of the
> in-flight batch only: `processingList` and `retainedActions` references, one `Action` each, the `MultiAction` map,
> the `results` array, one `MutationProto` (no value: cells go in the cell block) and the cell block itself
> (≈ k × 10.3 KB; Netty's pooled allocator puts it off heap by default, but it is allowed on heap here). These are
> bounded by k × (h_c + 1,024 B) = k × 11,616 B. No copy is made of the Puts in the queue.
> **Noise.** Phase A heap observable is **dEnd** (heap at `MEASURE` − heap after the queue is cleared, same JVM, same
> warm connection), band ± (8 MiB + 2 % of the model). The case's "live-heap delta" vs `BASELINE` (`d0`) is recorded in
> Phase A without a band: order 4 found a fresh client's baseline 16.1 MB above its end state, which would push C = 1000
> outside any ± 5 MB band for reasons that have nothing to do with the cap. Phase B has no clear step (the Puts must be
> delivered), so its band is on `d0` with ε_lo = 24 MiB (that start-up offset) and ε_hi = 16 MiB plus the in-flight
> allowance. NMT is recorded but has **no band** (A4 consumer; not part of B1).
> **Census.** Exact: Δ`PutStatus` (MEASURE − BASELINE) = accepted; Δ`Put` ∈ [accepted, accepted + 1] (+1: the last loop
> Put may still sit in the interpreter's local slot).
>
> Phase A (N = 100,000, 10 KiB, flush 600 s; `run1/predictions.txt`):
>
> | C | accepted | rejected | queue = buffered | k | Δ`PutStatus` | Δ`Put` | dEnd model | dEnd band |
> |---|---|---|---|---|---|---|---|---|
> | 1,000 | 1,000 | 99,000 | 1,000 | 0 | 1,000 | 1,000–1,001 | 10,632,000 | [2,030,752, 19,233,248] |
> | 10,000 | 10,000 | 90,000 | 10,000 | 0 | 10,000 | 10,000–10,001 | 106,320,000 | [95,804,992, 116,835,008] |
> | 50,000 | 50,000 | 50,000 | 50,000 | 0 | 50,000 | 50,000–50,001 | 531,600,000 | [512,579,392, 550,620,608] |
> | control 1,000,000 | 100,000 | 0 | 100,000 | 0 | 100,000 | 100,000–100,001 | 1,063,200,000 | [1,033,547,392, 1,092,852,608] |
>
> Phase B (RegionServer stopped, W = min(C, 10,000)): as in A5, the worker (running every 100 ms since the warm-up Put)
> drains k Puts at its first tick after `b.go`, which can fall inside wave 1, so the exact relation is:
>
> | C | accepted = buffered | queue | k | Δ`PutStatus` | Δ`Put` | d0 band | after resume |
> |---|---|---|---|---|---|---|---|
> | 1,000 | k + 1,000 | 1,000 | 1 ≤ k ≤ 1,000 | accepted | accepted…+1 | [acc × 10,632 − 25,165,824, acc × 10,632 + k × 11,616 + 16,777,216] | buffered 0, failed 0, rows = accepted + 1 |
> | 10,000 | k + 10,000 | 10,000 | 1 ≤ k ≤ 10,000 | accepted | accepted…+1 | same formula | same |
> | control 1,000,000 | 100,000 | 100,000 − k | 1 ≤ k ≤ 10,000 | 100,000 | 100,000…100,001 | same formula | not read (A8) |
>
> So live Puts ≤ k + C ≤ 2C. The filed "2000 / 20,000" are the case k = W.

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| Phase A `Put` delta = min(N, C) and live delta ≈ min(N, C) × 10.6 KB, with the control at ≈ 1.06 GB | Claim confirmed in a real client against a real server: the value caps the client heap held by buffered Puts. |
| Phase A `Put` delta > C, or live delta at C = 10000 or 50000 ≈ the control | Claim wrong: buffering is not bounded by the value. |
| Phase B `Put` delta = 2C (C ≤ 10000) | Confirms the bound with overshoot (a): the effective cap is 2C during a stalled send. |
| Phase B `Put` delta > 2C | Claim wrong: an unbounded holder exists while a server stalls. |
| Phase B accepted = C only | The worker had not drained wave 1 before wave 2. Lengthen the 1 s pause; this is not evidence. |
| NMT growth far above one batch | An unbounded off-heap consumer outside this constraint. Report it under A4; it does not refute B1, which is about buffered Puts. |
| Control not reaching ≈ N Puts | The workload did not exercise the heap. The run does not confirm anything; fix it, for example by checking for an OOM in the `.out` file. |
| After resume, rows < accepted or failed > 0 for C ≤ 10000 | The stall exceeded a timeout or a request limit. Rerun; this does not bear on the cap. |

> **A11 (stage 4, 2026-12-08, before the freeze; verdict rows for the cluster tier).**
>
> | Row | Readings | Verdict |
> |---|---|---|
> | V1 | Validity (HBase up with 1 RegionServer, one region, client `JVM`/`START` as A7, stop ≤ 30 s and RS in state `T` during it, `DONE`) and every A10 value: Phase A counts, census and dEnd bands at all four C; Phase B k + C relation, census, d0 band, and after resume buffered 0 / failed 0 / rows = accepted + 1 for C ≤ 10,000 | **Confirmed — caps** |
> | V2 | A capped run with accepted > C (Phase A) or > k + C or > 2C (Phase B), Δ`PutStatus` > accepted, Δ`Put` > accepted + 1, or dEnd at C = 10,000 or 50,000 ≥ the control's dEnd − 8 MiB | **Refuted — does not cap** |
> | V3 | All counts and census as V1, but a heap band (dEnd or d0) missed without meeting V2 | **Partial — caps** (does not settle) |
> | V4 | Phase B k = 0 (accepted = C); a stop over 30 s twice; rows ≠ accepted + 1 or failed > 0 after one rerun; control accepted < N or its dEnd below its band | **Not confirmed** |
> | V5 | HBase not up, more than one region, client error/OOM before `MEASURE` | **Invalid** (fix and rerun the tier) |

**B3h. Controls.**
- The control capacity uses the identical workload and JVM, so it shows the heap moves where nothing binds.
- BASELINE histograms subtract connection and cache state.
- The `Put` and `PutStatus` instance counts are exact and independent of GC noise.
- Phase A's disabled drain removes server-side and RPC effects. Phase B's `SIGSTOP` pins one batch in flight, so the 2C relation is deterministic.
- There is one region and one RegionServer, so there is exactly one worker queue (per-server equals total). The unit tier covers the two-server case.
- `-Xmx3g` stays fixed across runs, so heap-pressure behaviour does not differ between C values.

**B4. Risks and cleanup.**
- **Disk:** builds and data go only in the local-disk copy `$W` and `$RUN`, never in the shared source tree or shared storage. Phase A writes no table data. Phase B writes ≤ 2 × 103 MB plus WAL, and total disk under `$RUN` stays < 3 GB.
- **Memory:** the client uses up to 3 GB, the RegionServer 2 GB, the Master and ZK 1 GB each. Check `free -g` first (≥ 12 GB).
- **Ports:** check them before starting (B3a).
- **Stopped process:** never leave the RegionServer stopped. `kill -CONT` within 15 s, and again before any stop command, otherwise `hbase-daemon.sh stop` waits forever.
- **Cleanup after all runs:**
  - Stop the RegionServer, Master and ZooKeeper (B3e step 6). If a daemon remains in `jps` after 60 s, `kill` it, then `kill -9` it.
  - Kill any leftover `MuxCap` or surefire JVMs, then confirm that `jps` lists none of `HRegionServer`, `HMaster`, `HQuorumPeer`, `MuxCap` or `surefirebooter`.
  - Remove `$RUN/root`, `$RUN/wal`, `$RUN/zk` and `$RUN/tmp`, and remove `$W` when done (or keep it for reruns).
  - The unit tier's mini cluster stops in `@AfterAll`. If a run is aborted, check `jps` for surefire forks and kill them.

## C. Sources read

hbase-client/src/main/java/org/apache/hadoop/hbase/client/HTableMultiplexer.java
hbase-client/src/main/java/org/apache/hadoop/hbase/HRegionLocation.java
hbase-client/src/main/java/org/apache/hadoop/hbase/client/ConnectionUtils.java (validateMutation)
hbase-client/src/main/java/org/apache/hadoop/hbase/client/HTable.java (getDefaultExecutor, getMaxKeyValueSize)
hbase-client/src/main/java/org/apache/hadoop/hbase/client/ConnectionConfiguration.java (MAX_KEYVALUE_SIZE_KEY, constructors)
hbase-client/src/main/java/org/apache/hadoop/hbase/client/AsyncProcess.java (constructor, submitMultiActions)
hbase-client/src/main/java/org/apache/hadoop/hbase/client/ClusterConnection.java (getRegionLocation, getConnectionConfiguration, getConnectionMetrics)
hbase-client/src/main/java/org/apache/hadoop/hbase/client/RpcRetryingCallerFactory.java (instantiate)
hbase-client/src/main/java/org/apache/hadoop/hbase/client/Put.java (addColumn)
hbase-client/src/main/java/org/apache/hadoop/hbase/client/Mutation.java (createPutKeyValue, heapSize)
hbase-client/src/main/java/org/apache/hadoop/hbase/client/TableDescriptorBuilder.java (setCoprocessor)
hbase-client/src/main/java/org/apache/hadoop/hbase/ipc/RpcClientFactory.java
hbase-client/src/test/java/org/apache/hadoop/hbase/client/TestHTableMultiplexerViaMocks.java
hbase-client/pom.xml, hbase-server/pom.xml (test dependencies)
hbase-server/src/test/java/org/apache/hadoop/hbase/client/TestHTableMultiplexer.java
hbase-server/src/test/java/org/apache/hadoop/hbase/client/TestHTableMultiplexerFlushCache.java
hbase-server/src/test/java/org/apache/hadoop/hbase/client/TestRegionLocationCaching.java (grep)
hbase-server/src/test/java/org/apache/hadoop/hbase/HBaseTestingUtility.java (grep: startMiniCluster, createTable, countRows)
hbase-server/src/main/java/org/apache/hadoop/hbase/coprocessor/RegionObserver.java (prePut, preBatchMutate)
hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/RpcServer.java (MAX_REQUEST_SIZE)
hbase-zookeeper/src/main/java/org/apache/hadoop/hbase/zookeeper/HQuorumPeer.java (maxSessionTimeout)
hbase-common/src/main/java/org/apache/hadoop/hbase/HConstants.java (retries, timeouts)
hbase-common/src/main/resources/hbase-default.xml (keyvalue.maxsize, zookeeper.session.timeout, rpc timeouts)
hbase-annotations/src/test/java/org/apache/hadoop/hbase/testclassification/SmallTests.java, LargeTests.java
hbase-assembly/pom.xml, hbase-assembly/src/main/assembly/hadoop-three-compat.xml
pom.xml (surefire groups, profiles, argLine, revision)
conf/hbase-site.xml, conf/hbase-env.sh
bin/regionservers.sh, bin/zookeepers.sh, bin/start-hbase.sh (ssh use)
https://docs.oracle.com/javase/8/docs/api/java/util/concurrent/LinkedBlockingQueue.html

## D. Stage-4 feedback

**2026-12-08 — stage 4 run 1 (node `pc75`), results:
[`../../../stage4-runtime-verification/jingsong/results/perRegionServerBufferQueueSize-FlushWorker-perRegionServerBufferQueueSize--autonomous.md`](../../../stage4-runtime-verification/jingsong/results/perRegionServerBufferQueueSize-FlushWorker-perRegionServerBufferQueueSize--autonomous.md).**
Amendments A1–A11 (2026-12-08, before the freeze; frozen sha256 `37f06d3917f9a94460f5acc4f2478212cf5a71149fe9fb13a0ee7702f1964b84`).

- **Unit tier: Confirmed — caps** (A6 row W1). U1: accepted exactly min(N, C) per server at C = 1, 100, 10,000 and
  100 + 100 over two servers, queue = buffered = accepted, heap delta 85.2 MB at C = 10,000 vs 171.8 MB for the
  control (model C × 8,584 B); C = 0 throws `IllegalArgumentException`. U2: with the first batch stalled, accepted =
  buffered = k + C = 2,000 and 10,000 (k = C here), rows delivered = accepted.
- **Cluster tier: Confirmed — caps** (A11 row V1). Phase A: accepted = min(N, C), live `Put`/`PutStatus` = accepted,
  heap held by the queue 10.6 / 106.5 / 532.4 MB at C = 1,000 / 10,000 / 50,000 vs 1,064.8 MB for the control (within
  0.2 % of C × 10,632 B). Phase B (RegionServer stopped): accepted = buffered = k + C (1,225; 10,361; k = 225, 361),
  rows after resume = accepted + 1.
- **Effect:** caps. **Outcome class: true positive** (estimate positive). No section of A–C is refuted.
- Feedback for stage 3: the stalled-batch figure is k + C (k = the in-flight batch, 1 ≤ k ≤ C, timing-dependent), with
  2C as its bound, not an exact 2C; Mockito mocks must not stand in for an object called once per offered Put in a
  memory test (A2). Finding: Puts refused by a full queue are not counted in `getTotalFailedCounter()` (0 after 99,000
  refusals), contrary to the status javadoc's "failed (dropped) requests".

# hbase.client.write.buffer — verification solution  <!-- file: cases/hbase.client.write.buffer-mutate-writeBufferSize--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | [`AsyncBufferedMutatorImpl.java:90`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-client/src/main/java/org/apache/hadoop/hbase/client/AsyncBufferedMutatorImpl.java#L90) as given. Line 90 is not an if statement: it is the constructor assignment `this.writeBufferSize = writeBufferSize;`. The field is compared at the main enforcement point, the if statement [`AsyncBufferedMutatorImpl.java:207`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-client/src/main/java/org/apache/hadoop/hbase/client/AsyncBufferedMutatorImpl.java#L207) `if (bufferedSize >= writeBufferSize)` in `mutate(List)`. The file name uses that method (`mutate`) and operand (`writeBufferSize`). |
| Pinned source | `rel/2.6.7` |
| Session / date | autonomous stage-3 agent, 2026-12-07 |
| Estimate | `positive`. In the async client, `hbase.client.write.buffer` caps the mutator's **unsent write buffer**: the estimated heap of the mutations it holds. The buffer is drained as soon as its estimated heap reaches the limit, so it never stays at or above the limit, and every batch (and so every multi RPC that it sends to a RegionServer) is smaller than limit + the heap of one `mutate()` call. The cap is the buffer only. It does not bound batches already sent: there is no backpressure, so client memory for in-flight writes is not capped (A3, A4). |
| Ground | — |

> Link rule followed: the constraint's declaration (A1) and the if statement (Entry pointer, A3) are permalinks at `rel/2.6.7`.

## A. Constraint trace

**A1. The constraint.**
- **Name:** `hbase.client.write.buffer` (exact key, no placeholder).
- **Kind:** configuration key (client side).
- **First declared:** [`ConnectionConfiguration.java:40`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-client/src/main/java/org/apache/hadoop/hbase/client/ConnectionConfiguration.java#L40), as `WRITE_BUFFER_SIZE_KEY = "hbase.client.write.buffer"`. Its Java default is `WRITE_BUFFER_SIZE_DEFAULT = 2097152` (`ConnectionConfiguration.java:41`).
- **`hbase-default.xml` entry:** `hbase-common/src/main/resources/hbase-default.xml:496-505`, value `2097152`. Its description says: "Default size of the BufferedMutator write buffer in bytes. A bigger buffer takes more memory -- on both the client and server side … evaluate hbase.client.write.buffer * hbase.regionserver.handler.count".
- **Unit:** bytes. The value is compared against `Mutation.heapSize()`, which is HBase's estimate of a mutation's Java heap footprint, not its serialized size (A3).
- **Default:** 2 MiB. The Java constant and the XML value are equal. A `Configuration` from `HBaseConfiguration.create()` loads `hbase-default.xml`, so the XML value is the one read. A bare `Configuration` without it falls back to the same Java constant through `conf.getLong(KEY, DEFAULT)` (`ConnectionConfiguration.java:119`).
- **Read path to the check:**
  1. `ConnectionConfiguration(conf)` reads the key (`ConnectionConfiguration.java:119`).
  2. `AsyncConnectionConfiguration` copies it (`AsyncConnectionConfiguration.java:112`). That object is built once per `AsyncConnectionImpl` (`AsyncConnectionImpl.java:139`).
  3. `AsyncConnectionImpl.getBufferedMutatorBuilder` (`AsyncConnectionImpl.java:392-400`) creates `AsyncBufferedMutatorBuilderImpl`. The builder takes `connConf.getWriteBufferSize()` as its default (`AsyncBufferedMutatorBuilderImpl.java:48`), and the default can be overridden per mutator with `setWriteBufferSize(long)`, which must be > 0 (`AsyncBufferedMutatorBuilderImpl.java:100-105`).
  4. `build()` passes the value to the constructor (`AsyncBufferedMutatorBuilderImpl.java:130`), which stores it in the field at line 90 (the target).
- **How it is set:** in the client's `hbase-site.xml` on the application classpath, with `conf.setLong(...)` before `ConnectionFactory.createAsyncConnection(conf)`, or per mutator with `AsyncBufferedMutatorBuilder.setWriteBufferSize`. A `-D` option works only if the application passes `-D` options into its `Configuration` (for example through `ToolRunner`).
- **When a change applies:** this is a client-only key, and no daemon reads it on the RegionServer side, so no daemon restart is needed. The value is fixed when the `AsyncConnection` is created (and again per mutator at `build()`), so a change needs a new connection or a new mutator. `update_config` has no effect on it.
- **Validation:** the config path does not check the value. A value ≤ 0 makes every `mutate()` flush immediately, because `bufferedSize >= writeBufferSize` always holds. The builder path rejects values ≤ 0.
- **Who reads it:** the client library inside the application process. Here that is the `AsyncBufferedMutator` of an `AsyncConnection`. The same key also feeds the separate synchronous `BufferedMutatorImpl` (via `ConnectionImplementation.getBufferedMutator`, `ConnectionImplementation.java:504-532`), which is not the target and not covered here.
- **Related, not primary:** `hbase.client.write.buffer.maxmutations` (`ConnectionConfiguration.java:50-52`, default -1 = off) is a second flush trigger in the same if/else (line 211).

**A2. What it caps.**
- **Resource:** client process Java heap held by mutations that the `AsyncBufferedMutatorImpl` has buffered and not yet handed to `AsyncTable.batch`.
- **Indirectly:** the size of each batch the mutator sends, and so the size of each `multi` RPC request. A RegionServer must read and hold that request in its heap or its `ByteBuffAllocator` buffers while it processes the call, which is the server-side memory the `hbase-default.xml` text refers to.
- **Quantity compared:** `bufferedSize`, a running sum of `Mutation.heapSize()` over the buffered mutations (`AsyncBufferedMutatorImpl.java:175-178`, `206`). It is compared with `writeBufferSize` at line 207.

**A3. Mechanism.**
1. `mutate(List)` first computes `heapSize` for the whole incoming list, outside the lock (`AsyncBufferedMutatorImpl.java:175-179`). `Mutation.heapSize()` is a `ClassSize`-based estimate of the row array, family map, cells and attributes (`Mutation.java:443-466`).
2. Under `lock`, the method appends the whole list to `this.mutations` and `this.futures`, and adds the call's heap to `bufferedSize` (lines 204-206). The list is never split, although the interface javadoc allows splitting (`AsyncBufferedMutator.java:64-67`).
3. **The check:** [`AsyncBufferedMutatorImpl.java:207`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-client/src/main/java/org/apache/hadoop/hbase/client/AsyncBufferedMutatorImpl.java#L207) `if (bufferedSize >= writeBufferSize)`.
   - **True:** log a TRACE line "Flushing because write buffer size {} reached" (line 208), then call `drainBatch()` (line 210). `drainBatch()` cancels any periodic-flush timer and swaps out the `mutations` and `futures` lists into a `Batch`. It also replaces them with new empty lists and sets `bufferedSize = 0L` (lines 120-138, reset at 136).
   - **False:** if `maxMutations > 0` and the buffer holds at least `maxMutations` mutations, drain the same way (lines 211-213). Otherwise the call returns with the mutations still buffered, and nothing blocks.
4. After the lock is released, `sendBatch(batch)` (lines 147-162) calls `table.batch(batch.toSend)`. In `RawAsyncTableImpl.batch` (`RawAsyncTableImpl.java:719-750`) this goes to `AsyncBatchRpcRetryingCaller`. That caller groups the actions by RegionServer and sends one `MultiRequest` per server (`AsyncBatchRpcRetryingCaller.java:408-458`, `532-560`). The call is asynchronous: `sendBatch` returns as soon as the requests are issued.
5. **Resulting bound on the buffer:** when a `mutate()` call returns, `bufferedSize < writeBufferSize` (or the buffer was just drained to 0). A drained batch's estimated heap B satisfies `writeBufferSize ≤ B < writeBufferSize + H_call`, where H_call is the heap of the call that triggered the drain. Batches from `flush()`/`close()` (lines 227-258) and from the periodic timer are smaller.

**Overshoot and bypasses:**
- **(a) One call's overshoot.** A single `mutate(list)` of any size is added whole. If one call's heap is 16× the limit, a batch and RPC of 16× the limit are built. The bound on the buffer contents is `writeBufferSize + H_call`, where H_call is limited only by the caller and the RegionServer's `hbase.ipc.max.request.size` (256 MiB by default, `RpcServer.java:181,196`).
- **(b) Estimate, not measurement.** `heapSize()` is an estimate. Actual retained heap differs, and the serialized RPC size is smaller than the estimate (no object headers or references).
- **(c) No backpressure.** This is the main limit of the cap. `bufferedSize` is reset when the batch is drained, not when it completes, and `mutate()` never waits for earlier batches. Mutations in sent but unfinished batches remain referenced by `AsyncBatchRpcRetryingCaller` and by the netty request until the RPC completes or the operation times out. On retries, they stay referenced through the backoff timers (`AsyncBatchRpcRetryingCaller.java:463-529`). `hbase.client.operation.timeout` defaults to 1 200 000 ms (`HConstants.java:388,395`). If the caller produces faster than the cluster absorbs, client heap for in-flight writes grows without a bound set by this key.
- **(d) Concurrent callers.** Each thread's call is added under the lock, so the bound in item 5 still holds per call.
- **(e) Early flushes only lower usage.** `maxMutations`, `flush()` and the periodic flush all flush early. Aside: `AsyncConnectionConfiguration.java:113` stores `getWriteBufferPeriodicFlushTimeoutMs()` (milliseconds) into a field named `...Ns` without conversion. A configured `hbase.client.write.buffer.periodicflush.timeout.ms` therefore fires about 10^6 times sooner than intended. That only flushes earlier, so it does not break the cap.

**A4. Other consumers.** Other memory on the same client or server path, outside this key's control:
- In-flight and retrying batches (A3 c).
- The `CompletableFuture`s returned to the caller and any references the application keeps.
- The serialized request: the netty/`ByteBuf` cell block on the client, which is direct or heap memory up to the request size.
- On the RegionServer: the call queues, bounded by `hbase.ipc.server.max.callqueue.size` (default 1 GiB, `RpcServer.java:153,286`); the per-request cap `hbase.ipc.max.request.size`; and memstores.
- Other client operations (`AsyncTable.put/batch` directly), which do not go through any write buffer.
- The synchronous `BufferedMutatorImpl`, which reads the same key but enforces it through `AsyncProcess` with its own task-count flow control.

**A5. Evidence beyond the source.**
- `hbase-default.xml:496-505` documents the intent: client and server memory, and server memory ≈ buffer × handler count.
- The javadoc at `AsyncBufferedMutator.java:83-98` says "maximum size in bytes of the write buffer".
- The existing test `hbase-server/src/test/java/org/apache/hadoop/hbase/client/TestAsyncBufferMutator.java` uses `setWriteBufferSize(16 * 1024)` and a test subclass that overrides `drainBatch()` (lines 251-266). It checks correctness, not size bounds.
- No external documentation or JIRA was relied on.

## B. Verification solution

**B1. Claim under test.** For an `AsyncBufferedMutator`, the estimated heap of mutations it buffers stays below `hbase.client.write.buffer` whenever `mutate()` returns. Every size-triggered batch it sends (and so every `multi` request a RegionServer receives from it) has estimated heap in `[W, W + H_call)`. Measured buffer, batch and request sizes therefore scale with W and drop when W is lowered. The claim is wrong if:
- a buffer is ever left at or above W;
- a batch reaches or exceeds W + H_call;
- request sizes do not follow W;
- or, with paced producers, client live mutation heap does not follow W.

Memory of batches already sent is explicitly not claimed to be capped (A3 c). It is measured separately as an informative run.

### B2. Unit tier

**B2a. Environment and build.**

> **A1 (stage-4 audit, 2026-12-07; runbook, B2a/B2e).** The filed paths (`~/hbase-2.6.7` rsync to `/mydata/$USER-s4/hbase-src`) and the
> `install -am` build are replaced. Node `pc75`; run folder `R=/mydata/jingsong-s4-hbase/hbase.client.write.buffer-mutate-writeBufferSize-2-run1`. Source copy: `copy-source.sh pc75:$R/src`
> (repository `systems/hbase/source/`, `rel/2.6.7`, git baseline). No install build: every `2.6.7` module is already in `~/.m2` from the
> node's base build, and nothing from this copy is installed. `export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64`; Maven online
> (no `-o`). Command (replaces B2e step 2): `cd $R/src && mvn -B -pl hbase-client test -Dtest=TestAsyncBufferedMutatorWriteBufferCap
> -Dhadoop.profile=3.0 -DfailIfNoTests=false -Dsurefire.failIfNoSpecifiedTests=false`, logged with `tee`. The run is read from the surefire
> counts (`Tests run: 12, Failures: 0, Errors: 0`: 8 parameterized + 4), not Maven's exit code. Surefire JVM arguments come from the root
> pom's `argLine` = `${hbase-surefire.argLine}` (`pom.xml:739-743,785`: `-enableassertions -Xmx2200m -Xms1000m`, JDK 8 profile); they are
> confirmed from inside the test by the `ENV` line of A2.
- JDK 8 and Maven ≥ 3.5, on a copy of the tree on local disk, never the shared copy:
  `rsync -a ~/hbase-2.6.7/ /mydata/$USER-s4/hbase-src/ && cd /mydata/$USER-s4/hbase-src`.
- Build: `mvn -pl hbase-client -am install -DskipTests -Dhadoop.profile=3.0`.
- Test file: `hbase-client/src/test/java/org/apache/hadoop/hbase/client/TestAsyncBufferedMutatorWriteBufferCap.java`. It is in the same package because the `AsyncBufferedMutatorImpl` constructor, `lock` and `AsyncConnectionConfiguration` are package-private.
- Test stack: JUnit 5 and Mockito, both already test dependencies of `hbase-client` (`hbase-client/pom.xml:182-205`).
- JVM: the default surefire `-Xmx2200m -enableassertions` (root `pom.xml:728,739`). Assertions on means the `assert` in `drainBatch` (line 133) is active.
- No cluster is needed: `AsyncTable` is a Mockito mock, so the test isolates the mutator's own accounting.

**B2b. Knobs.**
- W = `writeBufferSize` ∈ {16 KiB, 1 MiB, 8 MiB, 64 MiB}.
  - 16 KiB is the value the existing test uses, and it is smaller than one 64-put call.
  - 2 MiB, the default, lies between 1 MiB and 8 MiB.
  - 64 MiB is large but well under `hbase.ipc.max.request.size`.
- Puts per call k ∈ {1, 64}. This varies H_call to expose the one-call overshoot.
- The value is set directly in the package-private constructor. A separate test checks the real configuration path from `hbase.client.write.buffer` through `AsyncConnectionConfiguration` and `AsyncBufferedMutatorBuilderImpl.build()`.
- Uncapped control: W = 2^40, which is never reached.
- Periodic flush is 0 (off) and maxMutations is -1 (off), so W is the only trigger.

**B2c. Workload.**
- Puts with a 16-byte row `row-%012d`, family `f`, qualifier `q` and a 1000-byte value. The test reads h = `put.heapSize()` instead of assuming it; it is expected to be about 1.3–1.4 KB.
- Total heap pushed T = max(8·W, 32 MiB). That is at least 8 size-triggered drains per W, with ≥ 32 MiB passing through the buffer.
- Per run, the test counts the calls needed to reach W: about ⌈W/h⌉ calls at k = 1. For W = 64 MiB that is about 50 000 puts per drain and 8 drains.
- Extra cases:
  - one `mutate(list)` holding 16 MiB of heap with W = 1 MiB (shows the overshoot is bounded by the call);
  - a stalled table, where `batch()` returns futures that never complete, with W = 1 MiB and 32 MiB pushed (no backpressure);
  - the uncapped control.

**B2d. Observables and instruments.**

> **A2 (stage-4 audit, 2026-12-07; instrument only, no assertion changed).** The test class below is run with three additions, all print-only:
> (1) `@BeforeAll` prints `ENV java=<java.version> maxHeap=<Runtime.maxMemory()> gc=<GC bean names> assertions=<on/off>`;
> (2) the `RESULT cap` line also prints `calls` (number of `mutate()` calls made), `callsPerBatch` = ⌈W/Hcall⌉ and
> `predBatches` = ⌊calls/callsPerBatch⌋ (A3), plus `maxBatchCount`;
> (3) the `RESULT stalled` line also prints `calls`. The harness copy is `harness/TestAsyncBufferedMutatorWriteBufferCap.java`.
- `bufferedSize`, the check's own operand, read by reflection under `mutator.lock` after every `mutate()` return. The maximum is recorded.
- Each batch's estimated heap and mutation count, computed inside the mocked `AsyncTable.batch` as the sum of `heapSize()`. The final batch from `close()` is recorded separately.
- Count of size-triggered batches.
- For the stalled case: wall time of the `mutate()` loop, and the number of outstanding futures.
- Not observable here: real JVM retained heap (the test reads the estimate the code uses), RPC bytes, and RegionServer memory. The cluster tier covers those.

**B2e. Procedure.**
1. Create the test file below in the local copy.
2. Run it:
   `mvn -pl hbase-client test -Dtest=TestAsyncBufferedMutatorWriteBufferCap -Dhadoop.profile=3.0 -Dsurefire.failIfNoSpecifiedTests=false`
3. Collect the `RESULT` lines from `hbase-client/target/surefire-reports/org.apache.hadoop.hbase.client.TestAsyncBufferedMutatorWriteBufferCap-output.txt`, or from the console.

```java
package org.apache.hadoop.hbase.client;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.ArgumentMatchers.anyList;
import static org.mockito.Mockito.doAnswer;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

import java.lang.reflect.Field;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CompletableFuture;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.HBaseConfiguration;
import org.apache.hadoop.hbase.TableName;
import org.apache.hadoop.hbase.testclassification.ClientTests;
import org.apache.hadoop.hbase.testclassification.SmallTests;
import org.apache.hadoop.hbase.util.Bytes;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

import org.apache.hbase.thirdparty.io.netty.util.HashedWheelTimer;

@Tag(SmallTests.TAG)
@Tag(ClientTests.TAG)
public class TestAsyncBufferedMutatorWriteBufferCap {
  private static final byte[] CF = Bytes.toBytes("f");
  private static final byte[] CQ = Bytes.toBytes("q");
  private static final byte[] VALUE = new byte[1000];
  private static HashedWheelTimer TIMER;

  @BeforeAll
  public static void setUp() { TIMER = new HashedWheelTimer(); }

  @AfterAll
  public static void tearDown() { TIMER.stop(); }

  static final class Rec {
    final List<Long> batchHeaps = new ArrayList<>();
    final List<Integer> batchCounts = new ArrayList<>();
    final List<CompletableFuture<Object>> pending = new ArrayList<>();
    volatile boolean stall;
  }

  @SuppressWarnings("unchecked")
  static AsyncTable<ScanResultConsumer> mockTable(Rec rec) {
    AsyncTable<ScanResultConsumer> t = mock(AsyncTable.class);
    when(t.getName()).thenReturn(TableName.valueOf("t"));
    doAnswer(inv -> {
      List<? extends Row> actions = inv.getArgument(0);
      long heap = 0;
      for (Row r : actions) { heap += ((Mutation) r).heapSize(); }
      List<CompletableFuture<Object>> fs = new ArrayList<>(actions.size());
      synchronized (rec) {
        rec.batchHeaps.add(heap);
        rec.batchCounts.add(actions.size());
        for (int i = 0; i < actions.size(); i++) {
          CompletableFuture<Object> f = new CompletableFuture<>();
          if (rec.stall) { rec.pending.add(f); } else { f.complete(null); }
          fs.add(f);
        }
      }
      return fs;
    }).when(t).batch(anyList());
    return t;
  }

  static long buffered(AsyncBufferedMutatorImpl m) throws Exception {
    Field f = AsyncBufferedMutatorImpl.class.getDeclaredField("bufferedSize");
    f.setAccessible(true);
    m.lock.lock();
    try { return f.getLong(m); } finally { m.lock.unlock(); }
  }

  static Put put(long i) {
    return new Put(Bytes.toBytes(String.format("row-%012d", i))).addColumn(CF, CQ, VALUE);
  }

  static AsyncBufferedMutatorImpl mutator(Rec rec, long w) {
    return new AsyncBufferedMutatorImpl(TIMER, mockTable(rec), w, 0L, 10485760, -1);
  }

  /** Push totalHeap bytes of estimated heap in calls of k puts; return max bufferedSize seen. */
  static long push(AsyncBufferedMutatorImpl m, long totalHeap, int k, long[] rowCounter)
    throws Exception {
    long pushed = 0, maxBuf = 0;
    while (pushed < totalHeap) {
      List<Put> call = new ArrayList<>(k);
      for (int i = 0; i < k; i++) { call.add(put(rowCounter[0]++)); }
      for (Put p : call) { pushed += p.heapSize(); }
      m.mutate(call);
      maxBuf = Math.max(maxBuf, buffered(m));
    }
    return maxBuf;
  }

  @ParameterizedTest
  @CsvSource({ "16384,1", "16384,64", "1048576,1", "1048576,64", "8388608,1", "8388608,64",
    "67108864,1", "67108864,64" })
  public void testBufferAndBatchBoundedByWriteBuffer(long w, int k) throws Exception {
    Rec rec = new Rec();
    long h = put(0).heapSize();
    long hCall = h * k;
    long total = Math.max(8 * w, 32L * 1024 * 1024);
    AsyncBufferedMutatorImpl m = mutator(rec, w);
    long maxBuf = push(m, total, k, new long[] { 0 });
    int sizeTriggered = rec.batchHeaps.size();
    long minB = Long.MAX_VALUE, maxB = 0;
    for (long b : rec.batchHeaps) { minB = Math.min(minB, b); maxB = Math.max(maxB, b); }
    m.close();
    System.out.printf("RESULT cap W=%d k=%d h=%d Hcall=%d total=%d maxBuffered=%d "
      + "sizeTriggeredBatches=%d minBatch=%d maxBatch=%d expectedBatches~%d%n", w, k, h, hCall,
      total, maxBuf, sizeTriggered, minB, maxB, total / Math.max(w, hCall));
    assertTrue(maxBuf < w, "buffer left at/above W");
    assertTrue(sizeTriggered > 0);
    assertTrue(minB >= w, "size-triggered batch below W");
    assertTrue(maxB < w + hCall, "batch reached W + Hcall");
  }

  @Test
  public void testSingleLargeCallOvershoots() throws Exception {
    Rec rec = new Rec();
    long w = 1048576;
    long h = put(0).heapSize();
    int k = (int) ((16L * 1024 * 1024) / h) + 1;
    AsyncBufferedMutatorImpl m = mutator(rec, w);
    push(m, 1, k, new long[] { 0 }); // exactly one call
    System.out.printf("RESULT bigcall W=%d Hcall=%d batches=%d batchHeap=%d%n", w, h * k,
      rec.batchHeaps.size(), rec.batchHeaps.get(0));
    assertEquals(1, rec.batchHeaps.size());
    assertEquals(h * k, (long) rec.batchHeaps.get(0));
    m.close();
  }

  @Test
  public void testUncappedControl() throws Exception {
    Rec rec = new Rec();
    long w = 1L << 40;
    long total = 64L * 1024 * 1024;
    AsyncBufferedMutatorImpl m = mutator(rec, w);
    long maxBuf = push(m, total, 1, new long[] { 0 });
    int before = rec.batchHeaps.size();
    m.flush();
    System.out.printf("RESULT control W=%d total=%d maxBuffered=%d batchesBeforeFlush=%d "
      + "flushBatch=%d%n", w, total, maxBuf, before, rec.batchHeaps.get(0));
    assertEquals(0, before);
    assertTrue(maxBuf >= total);
    m.close();
  }

  @Test
  public void testStalledServerNoBackpressure() throws Exception {
    Rec rec = new Rec();
    rec.stall = true;
    long w = 1048576;
    long total = 32L * 1024 * 1024;
    AsyncBufferedMutatorImpl m = mutator(rec, w);
    long t0 = System.nanoTime();
    long maxBuf = push(m, total, 1, new long[] { 0 });
    long ms = (System.nanoTime() - t0) / 1_000_000;
    long outstandingHeap = 0;
    for (long b : rec.batchHeaps) { outstandingHeap += b; }
    System.out.printf("RESULT stalled W=%d total=%d maxBuffered=%d batchesInFlight=%d "
      + "inFlightHeap=%d pendingFutures=%d loopMs=%d%n", w, total, maxBuf,
      rec.batchHeaps.size(), outstandingHeap, rec.pending.size(), ms);
    assertTrue(maxBuf < w);
    rec.pending.forEach(f -> f.complete(null));
    m.close();
  }

  @Test
  public void testConfigKeyReachesMutator() throws Exception {
    Rec rec = new Rec();
    AsyncTable<ScanResultConsumer> table = mockTable(rec);
    @SuppressWarnings("unchecked")
    AsyncTableBuilder<ScanResultConsumer> tb = mock(AsyncTableBuilder.class);
    when(tb.build()).thenReturn(table);
    Configuration conf = HBaseConfiguration.create();
    long dflt = new AsyncBufferedMutatorBuilderImpl(new AsyncConnectionConfiguration(conf), tb,
      TIMER).build().getWriteBufferSize();
    conf.setLong("hbase.client.write.buffer", 3L * 1024 * 1024);
    long set = new AsyncBufferedMutatorBuilderImpl(new AsyncConnectionConfiguration(conf), tb,
      TIMER).build().getWriteBufferSize();
    System.out.printf("RESULT conf default=%d set=%d%n", dflt, set);
    assertEquals(2097152L, dflt);
    assertEquals(3L * 1024 * 1024, set);
  }
}
```

**B2f. Predictions** (before any run; h ≈ 1.3–1.4 KB, read from the `RESULT` lines).

> **A3 (stage-4 audit, 2026-12-07; prediction made exact before any reading).** The estimate arithmetic is deterministic: every put has the
> same `heapSize()` h (fixed 16-byte row, same family/qualifier/value), so with Hcall = k·h, n = ⌈W/Hcall⌉ calls fill a batch (the buffer
> restarts at 0 after each drain, `AsyncBufferedMutatorImpl.java:136`), and with C = ⌈T/Hcall⌉ calls (the loop stops once pushed ≥ T):
> **maxBuffered = (n−1)·Hcall** exactly; **every size-triggered batch = n·Hcall** exactly (so in [W, W+Hcall)); **size-triggered batches =
> ⌊C/n⌋** exactly. The "≈ T/W (32, 8, 8)" in the table is replaced by this formula (it is T/W or T/W − 1). W=16 KiB, k=64: n = 1,
> maxBuffered = 0, batches = C. Stalled: batches = ⌊C/n⌋, inFlightHeap = batches·n·h, pendingFutures = batches·n, maxBuffered = (n−1)·h,
> and "not blocked" means loopMs < 30 000. Control: maxBuffered = C·h ≥ T, 0 batches before `flush()`, flush batch = C·h. Bigcall: one
> batch = k·h. **Noise allowance: none.** The unit tier reads HBase's own estimate (`heapSize()` sums), not JVM heap, so there is no GC or
> instrument noise; a mismatch with these exact values is a real difference in the mechanism. Retained copies: none matter here, because the
> operand is the estimate itself (real retained heap is the cluster tier's Pmax). The scaling relation across W follows from the bands
> (each maxBuffered lies in [W − Hcall, W) and each batch in [W, W + Hcall), so both rise with W at fixed k).

| Case | maxBuffered | size-triggered batch heap | batches |
|---|---|---|---|
| W=16 KiB, k=1 | in [W−h, W) | every batch in [W, W+h) | ≈ T/W ≈ 2048 |
| W=16 KiB, k=64 (Hcall ≈ 86 KB > W) | 0 (each call drains itself) | every batch = Hcall exactly | = number of calls |
| W=1 MiB / 8 MiB / 64 MiB, k=1 | in [W−h, W) | in [W, W+h) | ≈ T/W (32, 8, 8) |
| same W, k=64 | < W | in [W, W+64h) | ≈ T/W |
| bigcall W=1 MiB | — | one batch = Hcall ≈ 16 MiB = 16·W | 1 |
| control W=2^40 | ≥ 64 MiB (grows with T) | 0 before flush; one batch ≈ 64 MiB at flush | 0 then 1 |
| stalled W=1 MiB | < W | each in [W, W+h) | ≈ 32 in flight; inFlightHeap ≈ 32 MiB = T; loop not blocked (loopMs is CPU time only, < a few s) |
| conf | — | — | default=2097152, set=3145728 |

Across W, maxBuffered and maxBatch scale linearly with W (ratio between consecutive W values ≈ 64, 8, 8 at k=1).

**B2g. Readings.**

> **A4 (stage-4 audit, 2026-12-07; verdict words and missing rows, before any reading).** Unit verdict:
> - **Confirmed — caps** if all 12 tests run and pass (surefire counts), every `cap` line matches A3's three exact values (maxBuffered,
>   batch heap = minBatch = maxBatch, batch count), `control` and `conf` hold as in B2f, and `bigcall` gives one batch of k·h. The
>   disallow-branch evidence is the size-triggered batches themselves (periodic flush and maxMutations are off, so every batch sent
>   before `close()`/`flush()` came from line 207–210). Effect: `caps` (a soft cap: buffer < W, batch < W + Hcall; in-flight memory is
>   outside the claim, A3 c).
> - **Refuted — does not cap** if any maxBuffered ≥ W, any size-triggered batch ≥ W + Hcall, maxBuffered or maxBatch flat across W at
>   a fixed k (they do not rise with W), or `conf` shows the key does not reach the mutator (set ≠ 3145728).
> - **Not confirmed** if a `cap` case has 0 size-triggered batches (limit never reached), a batch < W (another trigger leaked in), the
>   control shows batches before `flush()` (setup invalid), or a `cap` value misses A3's exact value while staying inside B2f's bands
>   (mechanism differs from the trace without breaking the cap; recorded as feedback).
> - **Invalid run** if the class does not compile or surefire runs fewer than 12 tests.
> - The `stalled` rows are informative and do not change the verdict: buffer < W with inFlightHeap ≈ T and no blocking confirms A3 c
>   (finding: no backpressure); blocking would be a finding against A3 c, not against B1.
> - Gap (named): the unit tier does not measure real heap ("counter capped but real resource grows" is the cluster tier's Pmax row).

| Observation | Meaning |
|---|---|
| All `cap` assertions pass; maxBuffered and batch heaps scale with W | Claim confirmed at the mechanism level: the buffer is capped at W, and batches at W + Hcall. |
| Any maxBuffered ≥ W, or any size-triggered batch ≥ W + Hcall | **Claim wrong**: the check does not bound the buffer as traced. |
| A size-triggered batch < W | Some other trigger fired (maxMutations or periodic flush leaked in). The setup is not controlled, so the claim is neither confirmed nor refuted. |
| `bigcall` batch ≈ 16·W | Expected overshoot by one call (A3 a). This confirms the bound is W + Hcall, not W. |
| `control`: buffer grows to T with no batches | Positive control: the operand moves with the workload when the cap does not bind, so the bound in the `cap` runs comes from W. |
| `control` shows batches before `flush()` | Some other trigger is active, so the setup is invalid. |
| `stalled`: buffer < W while inFlightHeap ≈ T and the loop never blocks | Expected: no backpressure (A3 c). It does not refute B1, but it shows the key does not bound in-flight memory. |
| `stalled`: mutate blocks, or inFlight stays ≈ W | Unexpected backpressure. Revisit A3 c. |
| `conf` default ≠ 2097152, or set ≠ 3145728 | The config path is not as traced in A1. |

**B2h. Controls.**
- The periodic flush and maxMutations triggers are disabled.
- The mock `AsyncTable` removes any RPC or server effect.
- The batch heap is computed with the same `heapSize()` the code uses, so there is no unit mismatch.
- The uncapped control uses the same workload.
- The conf test proves that the key, and not only the constructor argument, reaches the mutator.

### B3. Cluster tier

**B3a. Environment and build.**

> **A5 (stage-4 audit, 2026-12-07; runbook, B3a/B3e).** No build: `DIST=$R/hbase` is a copy of the node's built distribution
> (`cp -a /mydata/jingsong-s4-hbase/hbase-2.6.7 $R/hbase`, environment.md §4; same `rel/2.6.7` source, `-Dhadoop.profile=3.0`), and
> `RUN=$R/cluster` (so every path in B3 is under `R=/mydata/jingsong-s4-hbase/hbase.client.write.buffer-mutate-writeBufferSize-2-run1`). `CONF=$RUN/conf` copied from `$DIST/conf`; the `hbase-env.sh` lines are
> appended as written with `JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64`, `HBASE_HEAPSIZE=2g` (applies to ZooKeeper, master and
> RegionServer alike; confirmed with `ps`). `hadoop` stays off `PATH`, `HADOOP_HOME` unset. The client is run with
> `$JAVA_HOME/bin/java -Xmx1g` (JDK 8; GC = JDK 8 default ParallelGC, recorded) and compiled with `$JAVA_HOME/bin/javac`. The JDK 8
> `jcmd` is `$JAVA_HOME/bin/jcmd`: the `jcmd` on `PATH` is JDK 11 and is not used. Ports 22181/26000/26010/26020/26030 are checked free
> before start; daemons are started per B3e with `hbase-daemon.sh --config $CONF`.
- **Host:** one Linux host with JDK 8 (or 11), Maven ≥ 3.5, ≥ 8 GB RAM free, and ≥ 25 GB free local disk under `RUN=/mydata/$USER-s4/abm-wb`. Use local disk, never NFS or shared storage.
- **Build** in a local copy, not the shared tree:
  - `rsync -a ~/hbase-2.6.7/ $RUN/src/ && cd $RUN/src`
  - `mvn clean install -DskipTests -Dhadoop.profile=3.0`
  - `mvn package assembly:single -DskipTests -Dhadoop.profile=3.0`
  - `mkdir -p $RUN/dist && tar xzf hbase-assembly/target/hbase-2.6.7-bin.tar.gz -C $RUN/dist`
  - `DIST=$RUN/dist/hbase-2.6.7`
- **Daemons:** pseudo-distributed on the local filesystem. HBase runs one ZooKeeper (`hbase-daemon.sh start zookeeper`), one HMaster and one RegionServer, each a separate JVM. The workload client is a fourth JVM.
- **Config dir:** `CONF=$RUN/conf` (`cp -r $DIST/conf $CONF`).
- **`$CONF/hbase-env.sh`** (append):
  ```
  export JAVA_HOME=<JDK 8 home>
  export HBASE_HEAPSIZE=2g
  export HBASE_LOG_DIR=$RUN/logs
  export HBASE_PID_DIR=$RUN/pids
  export HBASE_MANAGES_ZK=false
  ```
- **`$CONF/hbase-site.xml`** (replace the contents). Non-default ports avoid clashing with other users on a shared host; check them first with `ss -ltn | grep -E ':(26000|26010|26020|26030|22181)\b'`.

  | Key | Value |
  |---|---|
  | `hbase.cluster.distributed` | `true` |
  | `hbase.rootdir` | `file://$RUN/root` (write the expanded path) |
  | `hbase.wal.dir` | `file://$RUN/wal` |
  | `hbase.tmp.dir` | `$RUN/tmp` |
  | `hbase.zookeeper.quorum` | `localhost` |
  | `hbase.zookeeper.property.clientPort` | `22181` |
  | `hbase.zookeeper.property.dataDir` | `$RUN/zk` |
  | `hbase.master.port` | `26000` |
  | `hbase.master.info.port` | `26010` |
  | `hbase.regionserver.port` | `26020` |
  | `hbase.regionserver.info.port` | `26030` |
  | `hbase.unsafe.stream.capability.enforce` | `false` (needed on the local filesystem) |

  `hbase.client.write.buffer` is **not** set in this file. The client program sets it per run, so a change needs no daemon restart.
- **Client logging:** `$RUN/client/log4j2-client.properties`:
  ```
  status = warn
  appender.f.type = File
  appender.f.name = F
  appender.f.fileName = ${sys:abm.log}
  appender.f.layout.type = PatternLayout
  appender.f.layout.pattern = %d{ISO8601} %-5p [%t] %c{2}: %m%n
  rootLogger = WARN,F
  logger.abm.name = org.apache.hadoop.hbase.client.AsyncBufferedMutatorImpl
  logger.abm.level = TRACE
  ```
- **Workload client:** `$RUN/client/AbmLoad.java`:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Random;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.atomic.AtomicLong;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.HBaseConfiguration;
import org.apache.hadoop.hbase.TableName;
import org.apache.hadoop.hbase.client.AsyncBufferedMutator;
import org.apache.hadoop.hbase.client.AsyncConnection;
import org.apache.hadoop.hbase.client.ConnectionFactory;
import org.apache.hadoop.hbase.client.Put;
import org.apache.hadoop.hbase.util.Bytes;

/** args: table wbBytes|- totalHeapBytes valueLen putsPerCall rateHeapBytesPerSec(0=unpaced)
 *        flushEveryHeapBytes(0=never) */
public class AbmLoad {
  public static void main(String[] a) throws Exception {
    String table = a[0];
    long total = Long.parseLong(a[2]);
    int valueLen = Integer.parseInt(a[3]);
    int perCall = Integer.parseInt(a[4]);
    long rate = Long.parseLong(a[5]);
    long flushEvery = Long.parseLong(a[6]);
    Configuration conf = HBaseConfiguration.create();
    if (!a[1].equals("-")) conf.setLong("hbase.client.write.buffer", Long.parseLong(a[1]));
    conf.setLong("hbase.client.write.buffer.periodicflush.timeout.ms", 0);
    conf.setInt("hbase.client.write.buffer.maxmutations", -1);
    byte[] cf = Bytes.toBytes("f"), cq = Bytes.toBytes("q"), val = new byte[valueLen];
    new Random(1).nextBytes(val);
    Put probe = mk(0, cf, cq, val);
    long h = probe.heapSize();
    int ser = probe.getFamilyCellMap().get(cf).get(0).getSerializedSize();
    AtomicLong outstanding = new AtomicLong(), ok = new AtomicLong(), failed = new AtomicLong();
    try (AsyncConnection conn = ConnectionFactory.createAsyncConnection(conf).get()) {
      AsyncBufferedMutator m = conn.getBufferedMutator(TableName.valueOf(table));
      System.out.printf("CONFIG wb=%d heapPerPut=%d serializedCell=%d putsPerCall=%d "
        + "callHeap=%d total=%d rate=%d flushEvery=%d%n", m.getWriteBufferSize(), h, ser,
        perCall, h * perCall, total, rate, flushEvery);
      long start = System.nanoTime(), sent = 0, sinceFlush = 0, row = 0;
      while (sent < total) {
        List<Put> call = new ArrayList<>(perCall);
        for (int i = 0; i < perCall; i++) { call.add(mk(row++, cf, cq, val)); }
        outstanding.addAndGet(perCall);
        for (CompletableFuture<Void> f : m.mutate(call)) {
          f.whenComplete((r, e) -> {
            outstanding.decrementAndGet();
            if (e != null) { failed.incrementAndGet(); } else { ok.incrementAndGet(); }
          });
        }
        sent += h * perCall;
        sinceFlush += h * perCall;
        if (flushEvery > 0 && sinceFlush >= flushEvery) { m.flush(); sinceFlush = 0; }
        if (rate > 0) {
          long dueNs = (long) (sent * 1e9 / rate), nowNs = System.nanoTime() - start;
          if (dueNs > nowNs) { Thread.sleep((dueNs - nowNs) / 1_000_000L); }
        }
      }
      m.flush();
      while (outstanding.get() > 0) { Thread.sleep(100); }
      m.close();
      System.out.printf("DONE puts=%d ok=%d failed=%d elapsedMs=%d%n", row, ok.get(),
        failed.get(), (System.nanoTime() - start) / 1_000_000L);
    }
  }

  static Put mk(long i, byte[] cf, byte[] cq, byte[] v) {
    return new Put(Bytes.toBytes(String.format("row-%012d", i))).addColumn(cf, cq, v);
  }
}
```

- **Compile and run the client:**
  - `CP="$($DIST/bin/hbase --config $CONF classpath)"`
  - `javac -cp "$CP" -d $RUN/client $RUN/client/AbmLoad.java`
  - Each run: `java -Xmx1g -Dabm.log=$RUN/out/<run>.client.log -Dlog4j2.configurationFile=$RUN/client/log4j2-client.properties -cp "$RUN/client:$CP" AbmLoad abm <args> > $RUN/out/<run>.stdout`

**B3b. Knobs.**
- `hbase.client.write.buffer` (W), set by the client program through `conf.setLong` before the connection is created. Each run is a new client JVM, so the new value applies with no daemon restart.
- Runs:

| Run | W | puts/call | rate | flushEvery | total heap | Purpose |
|---|---|---|---|---|---|---|
| P1 | 1 MiB (1048576) | 1 | 16 MiB/s | 0 | 1 GiB | cap, small |
| P8 | 8 MiB (8388608) | 1 | 16 MiB/s | 0 | 1 GiB | cap, near default ×4 |
| P64 | 64 MiB (67108864) | 1 | 16 MiB/s | 0 | 1 GiB | cap, large |
| BIG | 8 MiB | 25000 (≈ 32–34 MiB per call) | 16 MiB/s | 0 | 512 MiB | one-call overshoot |
| CTRL | 1 GiB (1073741824) | 1 | 16 MiB/s | 128 MiB | 1 GiB | positive control: same workload, W not binding |
| U8 (informative) | 8 MiB | 1 | 0 (unpaced) | 0 | 2 GiB | in-flight memory outside the cap |

- 16 MiB/s of heap is about 12 000 puts/s. That is chosen to be below what one RegionServer on local disk absorbs, so in-flight work stays small and the buffer dominates client memory.
- CTRL flushes every 128 MiB: large, but under `hbase.ipc.max.request.size`.

**B3c. Workload.**
- Sequential row keys `row-%012d`, family `f`, and a 1000-byte value: h ≈ 1.3–1.4 KB heap and about 1 038 serialized bytes per cell (both printed in `CONFIG`).
- 1 GiB of heap ≈ 780 000 puts ≈ 0.8 GB of cell data. At 16 MiB/s a paced run lasts about 64 s, which gives:
  - P64: 16 fills, about 4 s each;
  - P8: 128 fills of about 0.5 s;
  - P1: about 1 000 fills.
- BIG: every call exceeds W, so every call drains as one batch of about 32 MiB. That is 16 batches.
- CTRL: the buffer only drains at each 128 MiB `flush()`, which gives 8 batches of about 128 MiB heap (≈ 100 MiB serialized).
- U8: the producer runs as fast as it can, expected to be faster than the RegionServer, for 2 GiB of heap.
- Disk per 1 GiB run: about 0.9 GB WAL + about 0.9 GB HFiles. Truncate the table between runs; old WALs are archived and cleaned, and the total stays under 15 GB.

**B3d. Observables and instruments.**

> **A6 (stage-4 audit, 2026-12-07; instrument defects, predictions unchanged).** The filed sampler has three defects: `$RUN` is not set
> inside the script; one loop pass takes ≥ 1 s plus the `jcmd` time, so the `date +%s % 5 == 0` gate can skip JMX samples for long
> stretches; and `jcmd` on `PATH` is JDK 11. Fix: `sample.sh` takes `RUN` from its environment, uses `$JAVA_HOME/bin/jcmd`, and runs
> **two loops**: the class-histogram loop as filed (≈ 1 s), and a JMX loop every 2 s that records `requestSize_max`,
> `requestSize_num_ops`, `receivedBytes`, and also `ProcessCallTime_max` and `QueueCallTime_max` (RS latency, for B3g row 4 and A9).
> Because each JMX read can snapshot-and-reset the histogram (`HistogramImpl.java:80-81`), a window can be lost; in every P/BIG/CTRL run all
> size-triggered batches have the same size (A8), so the maximum over the captured windows is the batch size whenever at least one window
> holds a batch. `AbmLoad` additionally prints a `STAT` line per second (elapsed ms, puts issued, outstanding futures); print only.
> Harness copies: `harness/AbmLoad.java`, `harness/sample.sh`, `harness/log4j2-client.properties`, `harness/cluster-run.sh`.
> **A10 (stage 4, 2026-12-07 23:14 EST, after the freeze and the unit tier, before any cluster reading; runbook defect, predictions and
> conclusions unchanged).** The RS latency attributes are `processCallTime_max` and `queueCallTime_max` (lower case,
> `MetricsHBaseServerSource.java:43,45`); A6 and A9 wrote them with a capital letter. `sample.sh` reads the lower-case names. No tier restarts:
> the cluster tier had not started.
> **A11 (stage 4, 2026-12-07 23:18 EST; runbook defects found by the first cluster attempt, predictions and conclusions unchanged;
> the cluster tier restarts from B3e step 1).** (1) The RegionServer's `/jmx` IPC bean names the histogram attributes with a capital
> letter: `RequestSize_max`, `RequestSize_num_ops`, `ProcessCallTime_max`, `QueueCallTime_max` (and `receivedBytes`); B3d's
> `requestSize_max` raised `KeyError`, so the first attempt has no JMX samples. A10 is withdrawn: A6's capitalised call-time names were
> right. `sample.sh` reads these names, and `cluster-run.sh` checks the bean before the first run. (2) `hbase classpath` (B3a "Compile and
> run the client") resolves to the shaded client and leaves out the log4j jars (`bin/hbase:313-319`), so SLF4J fell back to NOP and no
> TRACE line was written; the client classpath now has `lib/client-facing-thirdparty/log4j*.jar` prepended, as `bin/hbase:873-877` does
> for every command it runs. The first attempt's files are kept as `cluster-attempt0/` and not used for the verdict.
1. **RegionServer request size** (actual bytes the RS must read and hold per call):
   - Source: `http://localhost:26030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=IPC`, attributes `requestSize_max`, `requestSize_num_ops`, `requestSize_99th_percentile`, `receivedBytes`.
   - The histogram resets on each metrics snapshot (`HistogramImpl.snapshot()` → `snapshotAndReset`, period 10 s per `conf/hadoop-metrics2-hbase.properties`). Sample every 5 s and take the maximum over the run.
   - `requestSize` is `call.getSize()`, the raw request (`RpcServer.java:463,474`).
2. **Client live mutation heap:** `jcmd <clientpid> GC.class_histogram` every 1 s. It forces a full GC, so it counts live objects only. Record the `#instances` for `org.apache.hadoop.hbase.client.Put`; live Put heap ≈ instances × `heapPerPut`. This includes both buffered and in-flight Puts, which cannot be separated externally.
3. **Size-triggered flush count:** count the "Flushing because write buffer size" lines in `<run>.client.log` (TRACE at `AsyncBufferedMutatorImpl.java:208`).
4. **Correctness:** `DONE ... failed=0`.

Not observable directly: `bufferedSize` itself (the unit tier covers it), and the split between buffered and in-flight Puts in the histogram.

Sampler script (`$RUN/client/sample.sh <clientpid> <run>`; uses `python3 -I`):
```bash
#!/bin/bash
PID=$1; RUN_ID=$2; OUT=$RUN/out
while kill -0 $PID 2>/dev/null; do
  ts=$(date +%s.%N)
  n=$(jcmd $PID GC.class_histogram 2>/dev/null | awk '$4=="org.apache.hadoop.hbase.client.Put"{print $2}')
  echo "$ts ${n:-0}" >> $OUT/$RUN_ID.puts
  if [ $(( $(date +%s) % 5 )) -eq 0 ]; then
    curl -s 'http://localhost:26030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=IPC' \
     | python3 -I -c 'import sys,json;b=json.load(sys.stdin)["beans"][0];print(b["requestSize_max"],b["requestSize_num_ops"],b["receivedBytes"])' \
     | sed "s/^/$ts /" >> $OUT/$RUN_ID.jmx
  fi
  sleep 1
done
```

**B3e. Procedure.**

> **A7 (stage-4 audit, 2026-12-07; runbook).** After step 3, `describe 'abm'` must show `SPLIT_ENABLED => 'false'` and the table one
> region. Each client run has a timeout (P/BIG/CTRL 600 s, U8 900 s); a run past it is killed and recorded. After each run the RS log is
> grepped for `RegionTooBusy`, `CallQueueTooBig`, `responseTooSlow` and `Large batch operation`. All steps are in `cluster-run.sh`, which
> tees a command log and stops every daemon on exit (also on error). Node clock MST; client and HBase logs in the node's local time.
1. Build, unpack and configure per B3a.
   `mkdir -p $RUN/{root,wal,tmp,zk,logs,pids,out,client}`
2. Start the daemons:
   - `$DIST/bin/hbase-daemon.sh --config $CONF start zookeeper`
   - `$DIST/bin/hbase-daemon.sh --config $CONF start master`
   - `$DIST/bin/hbase-daemon.sh --config $CONF start regionserver`
   - Wait until `echo status | $DIST/bin/hbase --config $CONF shell -n` shows `1 active master, 0 backup masters, 1 servers`.
3. Create the table: `echo "create 'abm', {NAME => 'f'}, {SPLIT_ENABLED => false}" | $DIST/bin/hbase --config $CONF shell -n`. One region on one RegionServer means one `multi` RPC per batch.
4. Before each run, read the `/jmx` IPC bean once to clear the current histogram window. Wait 10 s for the next snapshot boundary.
5. Start the client in the background (command in B3a, args per B3b). Examples:
   - P8: `AbmLoad abm 8388608 1073741824 1000 1 16777216 0`
   - BIG: `AbmLoad abm 8388608 536870912 1000 25000 16777216 0`
   - CTRL: `AbmLoad abm 1073741824 1073741824 1000 1 16777216 134217728`
   - U8: `AbmLoad abm 8388608 2147483648 1000 1 0 0`
   Then immediately run `bash $RUN/client/sample.sh $! <run> &`.
6. When the client exits, record `CONFIG`/`DONE` from stdout, the trace-line count (`grep -c 'Flushing because write buffer size' $RUN/out/<run>.client.log`), max `requestSize_max` over `.jmx` samples, the delta of `requestSize_num_ops`, and the max Put count over `.puts`.
7. Truncate between runs: `echo "truncate 'abm'" | $DIST/bin/hbase --config $CONF shell -n`. Check disk with `df -h $RUN` and `du -sh $RUN/root $RUN/wal`.
8. Run order: P1, P8, P64, BIG, CTRL, then U8 last. If U8 ends with `OutOfMemoryError`, that is an acceptable outcome; record it.
9. Stop everything:
   - `$DIST/bin/hbase-daemon.sh --config $CONF stop regionserver`
   - `... stop master`
   - `... stop zookeeper`
   - `jps -l` must show no `HRegionServer`, `HMaster`, `HQuorumPeer` or `AbmLoad` of this run. `kill` any leftover by pid.

**B3f. Predictions** (before any run).

> **A8 (stage-4 audit, 2026-12-07; exact counts and bands, before any reading; counts every retained copy).** With h and Hcall from
> `CONFIG`: size-triggered flushes (trace count) in a P run = **⌊⌈T/h⌉/⌈W/h⌉⌋** exactly (P64 gives 15 or 16, not "16"; the ±2% of P1/P8
> stays); BIG = **⌈T/Hcall⌉** (16 or 17; the number of calls); U8 = ⌊⌈2 GiB/h⌉/⌈W/h⌉⌋. `requestSize_max` bands: P runs [0.6·W, W+h]
> as filed; BIG [0.6·Hcall, Hcall]; CTRL [0.6·F, F+h] with F = ⌈128 MiB/h⌉·h, and < 256 MiB. Noise allowance for `requestSize`: none
> beyond the band; it is an exact byte count per call, and the band's 0.6–1.0 range already covers per-action protobuf and RPC header bytes
> (r = 0.75–0.85 expected). **Pmax copies (from source):** live `Put` instances = the buffer (≤ (n−1) puts after a `mutate()` returns,
> up to n at the drain) + every drained batch whose RPC has not completed (n puts each, held by `AsyncBatchRpcRetryingCaller`'s action
> list) + the program's current `call` list (k puts: 1 in P runs, 25 000 = Hcall in BIG) + the probe Put (1). `Action` objects wrap
> the same Put; the serialized cell block holds bytes, not Puts; completed batches are unreferenced. So P bands [0.5W, 2(W+h)] assume at
> most one batch in flight; P1's "≤ 4 MiB" allows ≈ 2 extra batches; BIG ≤ 3·Hcall. Noise allowance for Pmax: none for the count (each
> histogram is taken after a full GC, so it counts live objects only); the 1 s sampling can only lower the observed peak, which the 0.5·W
> lower bound allows (P8 fills in 0.5 s, P64 in 4 s).
- r = (serializedCell + ~40 B protobuf per action) / heapPerPut ≈ 0.75–0.85, computed from `CONFIG`.
- Pmax = max over 1 s samples of live Put instances × heapPerPut.

| Run | `requestSize_max` (max over samples) | size-triggered flushes (trace count) | client Pmax |
|---|---|---|---|
| P1 | ≈ r·W ≈ 0.8 MiB; within [0.6·W, W + h] | ≈ 1 GiB / W ≈ 1 000 (±2%) | ≤ 2(W+h) + 2 MiB slack ≈ ≤ 4 MiB |
| P8 | ≈ r·8 MiB ≈ 6.5 MiB; within [0.6·W, W+h] | ≈ 128 | in [0.5·W, 2(W+h)] = [4, 16] MiB |
| P64 | ≈ r·64 MiB ≈ 52 MiB; within [0.6·W, W+h] | 16 | in [0.5·W, 2(W+h)] = [32, 128] MiB |
| BIG | ≈ r·Hcall ≈ 26 MiB (≈ 4× P8), > W | 16 (= number of calls) | ≤ 2·Hcall + Hcall (the program's own list) ≈ ≤ 100 MiB |
| CTRL | ≈ r·128 MiB ≈ 100 MiB (≫ P64), < 256 MiB | 0 (only explicit flushes) | ≥ 64 MiB, up to ≈ 2·128 MiB |
| U8 (informative) | ≈ r·8 MiB as P8 (each batch still capped) | ≈ 256 | if the RS is slower than the producer, Pmax grows well beyond 2(W+h) = 16 MiB, possibly to OOM at -Xmx1g |

Relations:
- `requestSize_max`(P64) / (P8) ≈ 8 ± 20%, and (P8) / (P1) ≈ 8 ± 20%.
- `requestSize_max` never ≥ W + Hcall in P1/P8/P64.
- Pmax(P64) > Pmax(P8) > Pmax(P1).
- `requestSize_num_ops` delta ≥ the trace count (other small RPCs add to it).

**B3g. Readings.**

> **A9 (stage-4 audit, 2026-12-07; verdict words, before any reading).** Cluster verdict:
> - **Confirmed — caps** if `CONFIG wb=` equals W in every run; `DONE failed=0` in P1/P8/P64/BIG/CTRL; row 1 holds for P1/P8/P64
>   (`requestSize_max` in [0.6W, W+h], P8/P1 and P64/P8 ratios 8 ± 20%, trace counts per A8); row 2 holds (Pmax P8 and P64 in band and
>   rising with W; P1 ≤ 4 MiB); and the CTRL positive-control row holds (`requestSize_max` ≥ 0.6·F and Pmax ≥ 64 MiB). BIG and U8 are
>   expected-behaviour rows (one-call overshoot; no backpressure) and do not change the verdict; a BIG request ≤ W would be a finding.
>   Effect: `caps` (soft: per batch W + Hcall; in-flight memory outside, A3 c).
> - **Refuted — does not cap** if in a P run `requestSize_max` ≥ W + Hcall, or the P1/P8/P64 maxima are flat (P64/P1 < 4), or trace
>   counts are 0 while batches are sent; or Pmax(P64) > 2(W+h) while the RS's `ProcessCallTime_max` + `QueueCallTime_max` stay below the
>   fill time W/rate (4 s) in every sample (the client holds more than the buffer + one in-flight batch with no server stall).
> - **Not confirmed** if CTRL does not move above the P runs (row "CTRL stays as small"), `failed > 0` or `RegionTooBusy` remains after
>   one re-run at 8 MiB/s, a ratio misses 8 ± 20% while the bands hold, or a Pmax band is missed while the RS call times reach the fill time
>   (in-flight work dominates; B3g row 4's "lower the rate and repeat" is done once at 8 MiB/s if time allows).
> - **Invalid run** if the daemons do not come up, `CONFIG wb=` ≠ W, or the JMX bean cannot be read.

| Observation | Meaning |
|---|---|
| `requestSize_max` scales with W (≈ 8× per step), stays below W + h, and the trace count ≈ total/W | Claim confirmed: the key caps each batch and RPC, and so the server-side bytes per call. |
| Pmax for P8/P64 lies within [0.5W, 2(W+h)] and rises with W | Claim confirmed for client heap under paced load: buffered memory follows W. |
| `requestSize_max` ≥ W + Hcall in a P run, or is flat across P1/P8/P64 | **Claim wrong**: batches are not bounded by the check as traced. |
| Pmax for P64 ≫ 2(W+h) while paced, with no RS stall in the RS log | Either in-flight work dominates even at 16 MiB/s (check RS latency; lower the rate and repeat), or the claim is wrong for client heap. |
| BIG `requestSize_max` ≈ r·Hcall ≈ 4× P8 | Expected: the bound is W + one call (A3 a), not W. |
| CTRL `requestSize_max` ≈ 100 MiB and Pmax ≥ 64 MiB | Positive control: the same workload drives both observables far above the capped values when W does not bind, so the capped values come from W. |
| CTRL stays as small as P runs | The workload or instruments cannot show a difference, so the experiment is inconclusive. |
| U8 Pmax grows past 2(W+h) while `requestSize_max` stays ≈ r·W | Expected: there is no backpressure, so in-flight client memory is outside this cap. This does not refute B1, but it shows the key alone does not bound the mutator's total client memory. |
| U8 Pmax stays ≤ 2(W+h) | Either the RS kept up with the producer (check its throughput), or some flow control exists that A3 c missed. Note it. |
| `DONE failed>0`, or RegionTooBusy in the RS log | Retries can split or repeat batches. Re-run with a lower rate before reading the sizes. |

**B3h. Controls.**
- The same client binary, data shape and pacing are used in every run, and only W, the call size or the explicit flush changes. CTRL is the positive control.
- `CONFIG wb=` echoes `getWriteBufferSize()`, which proves the value took effect.
- Periodic flush and maxMutations are forced off in the program.
- With a single region on a single RS, one batch maps to one RPC.
- The RS histogram is sampled every 5 s to cover its 10 s reset.
- The trace count gives an independent count of size-triggered drains.
- The table is truncated between runs, so memstore and compaction state is similar for each run.

**B4. Risks and cleanup.**
- **Unit tier:** runs only in the local copy's `hbase-client/target`. It starts no daemons and uses about 0.5 GB heap. Clean up with `rm -rf /mydata/$USER-s4/hbase-src` when done.
- **Cluster tier:**
  - Every data and log path is under `$RUN` on local disk. Expect a peak of about 15 GB, plus about 6 GB for the build and the `~/.m2` cache.
  - Nothing is written to shared storage or to the shared source tree.
  - Memory: RS 2 GB, master 2 GB, ZK default, client 1 GB. Keep the total under about 6 GB.
  - Ports 22181/26000/26010/26020/26030: check they are free before starting.
  - U8 may end in a client `OutOfMemoryError`, which affects only the client JVM. The sampler loop exits when the pid exits.
  - After the last run, stop the RS, master and ZK (B3e step 9). Confirm with `jps -l` that no `HMaster`/`HRegionServer`/`HQuorumPeer`/`AbmLoad` started by this run is left, and `pkill -f sample.sh` if any sampler remains.
  - Remove `$RUN/root $RUN/wal $RUN/zk $RUN/tmp` once results are copied out.

## C. Sources read

- `hbase-client/src/main/java/org/apache/hadoop/hbase/client/AsyncBufferedMutatorImpl.java`
- `hbase-client/src/main/java/org/apache/hadoop/hbase/client/AsyncBufferedMutatorBuilderImpl.java`
- `hbase-client/src/main/java/org/apache/hadoop/hbase/client/AsyncBufferedMutator.java`
- `hbase-client/src/main/java/org/apache/hadoop/hbase/client/AsyncBufferedMutatorBuilder.java`
- `hbase-client/src/main/java/org/apache/hadoop/hbase/client/AsyncConnectionConfiguration.java`
- `hbase-client/src/main/java/org/apache/hadoop/hbase/client/ConnectionConfiguration.java`
- `hbase-client/src/main/java/org/apache/hadoop/hbase/client/AsyncConnectionImpl.java`
- `hbase-client/src/main/java/org/apache/hadoop/hbase/client/AsyncConnection.java`
- `hbase-client/src/main/java/org/apache/hadoop/hbase/client/ConnectionImplementation.java` (getBufferedMutator only)
- `hbase-client/src/main/java/org/apache/hadoop/hbase/client/RawAsyncTableImpl.java` (batch)
- `hbase-client/src/main/java/org/apache/hadoop/hbase/client/AsyncBatchRpcRetryingCaller.java`
- `hbase-client/src/main/java/org/apache/hadoop/hbase/client/Mutation.java` (heapSize)
- `hbase-client/src/main/java/org/apache/hadoop/hbase/client/ConnectionUtils.java` (validateMutation)
- `hbase-client/src/main/java/org/apache/hadoop/hbase/client/TableDescriptorBuilder.java` (SPLIT_ENABLED)
- `hbase-client/src/test/java/org/apache/hadoop/hbase/client/TestBufferedMutatorNoServer.java`
- `hbase-client/pom.xml`
- `hbase-server/src/test/java/org/apache/hadoop/hbase/client/TestAsyncBufferMutator.java`
- `hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/RpcServer.java`
- `hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/ServerCall.java`
- `hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/MetricsHBaseServer.java` (grep)
- `hbase-hadoop-compat/src/main/java/org/apache/hadoop/hbase/ipc/MetricsHBaseServerSource.java`
- `hbase-hadoop-compat/src/main/java/org/apache/hadoop/hbase/ipc/MetricsHBaseServerSourceFactory.java`
- `hbase-hadoop2-compat/src/main/java/org/apache/hadoop/metrics2/lib/MutableHistogram.java`
- `hbase-metrics/src/main/java/org/apache/hadoop/hbase/metrics/impl/HistogramImpl.java` (snapshot)
- `hbase-common/src/main/java/org/apache/hadoop/hbase/HConstants.java` (operation timeout)
- `hbase-common/src/main/java/org/apache/hadoop/hbase/Cell.java` (getSerializedSize)
- `hbase-common/src/main/resources/hbase-default.xml`
- `hbase-annotations/src/test/java/org/apache/hadoop/hbase/testclassification/SmallTests.java`
- `hbase-mapreduce/src/test/java/org/apache/hadoop/hbase/PerformanceEvaluation.java` (grep: uses the sync BufferedMutator, so not usable here)
- `conf/hbase-site.xml`
- `conf/hadoop-metrics2-hbase.properties`
- `pom.xml` (surefire settings)

## D. Stage-4 feedback

**2026-12-07 (stage 4, run 1, node `pc75`).** Results:
[`../../../stage4-runtime-verification/jingsong/results/hbase.client.write.buffer-mutate-writeBufferSize-2--autonomous.md`](../../../stage4-runtime-verification/jingsong/results/hbase.client.write.buffer-mutate-writeBufferSize-2--autonomous.md).
- **Amendments:** A1–A9 by the audit (frozen sha256 `db024e907f540e110f7afbb93c27e40941af74f43813a672f3e76427c3013f72`, 2026-12-07
  23:12 EST); A10 (withdrawn) and A11 are runbook-defect notes (JMX attribute capitalisation; log4j jars missing from `hbase classpath`).
  Neither changes the predictions; the cluster tier restarted after A11.
- **Unit (B2): Confirmed — caps.** All 12 tests pass. Every maxBuffered, batch heap and batch count equals A3's exact value (h = 1352 B),
  for example W = 64 MiB, k = 1: maxBuffered 67,107,872, batch 67,109,224, 7 batches. Control, conf and bigcall are as predicted.
- **Cluster (B3): Not confirmed.** `RequestSize_max` = 0.80·W in P1/P8/P64 (ratios 7.996, 8.005), trace counts exact (1023/127/15), CTRL
  107.6 MB requests, `failed=0` everywhere. But the P8 client Pmax was 17,680,104 B against the frozen 2(W+h) = 16,779,920 B, in one
  start-up sample: two batches were outstanding before the first RPC completed, and RS call times were ≤ 132 ms. No frozen row fits
  exactly, so the tier is downgraded.
- **Effect:** caps (unit). **Outcome class: weak true positive.** Owner call: accept the start-up sample as in-flight memory (outside B1),
  which makes the class **true positive**.
- **For stage 3 / 4-R:** a Pmax band for a freshly connected client must allow the first batch's RPC set-up time (or warm the connection up
  first). Measured beyond the claim: no backpressure (U8 held 12·W of live Puts while each request stayed 0.80·W), and one `mutate(list)` is
  never split (BIG: 27.1 MB request at W = 8 MiB). Every batch of ≥ 5000 rows logs an RS `Large batch operation` WARN.

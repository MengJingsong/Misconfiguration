# hbase.client.write.buffer — verification solution  <!-- file: cases/hbase.client.write.buffer-doFlush-writeBufferSize--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | [`BufferedMutatorImpl.java:292`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-client/src/main/java/org/apache/hadoop/hbase/client/BufferedMutatorImpl.java#L292-L295) (the `if` spans L292–L295), in `BufferedMutatorImpl.doFlush(boolean)`; this is also the main enforcement point |
| Pinned source | `rel/2.6.7` |
| Session / date | autonomous agent, 2026-12-07 |
| Estimate | `positive`: `doFlush(false)` runs synchronously inside every `mutate()` and keeps submitting the buffer, waiting for each batch (`asf.waitUntilDone()`), until the summed `Mutation.heapSize()` of the buffered mutations is `<= writeBufferSize`. So one `BufferedMutator` used by one thread keeps at most about `writeBufferSize` + one `mutate()` argument of mutation heap in the client. Overshoot is bounded and follows the limit: the size of one `mutate(List)` call, and about one extra buffer per concurrent writer thread. |
| Ground | — |

> Link rule followed: the declaration (A1) and the if statement (Entry pointer, A3) are permalinks at `rel/2.6.7`.

## A. Constraint trace

**A1. The constraint.**
- **Name:** `hbase.client.write.buffer` (configuration key).
- **Declared:** [`ConnectionConfiguration.java:40`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-client/src/main/java/org/apache/hadoop/hbase/client/ConnectionConfiguration.java#L40) as `WRITE_BUFFER_SIZE_KEY = "hbase.client.write.buffer"`. The default `WRITE_BUFFER_SIZE_DEFAULT = 2097152` is at `ConnectionConfiguration.java:41`.
- **`hbase-default.xml` entry:** `hbase-common/src/main/resources/hbase-default.xml:496-505`, value `2097152`. Its description says "Default size of the BufferedMutator write buffer in bytes ... A bigger buffer takes more memory -- on both the client and server side". The Java constant and the XML value are both 2 MiB, so they agree. `HBaseConfiguration.create()` loads `hbase-default.xml`, so the XML value is what `conf.getLong` normally returns. The Java constant is used only when the XML is not loaded.
- **Unit:** bytes, measured as the summed `Mutation.heapSize()` estimate (`Mutation.java:443-468`), not serialized size.
- **Where it is read:**
  - `ConnectionConfiguration.java:119` reads `conf.getLong(WRITE_BUFFER_SIZE_KEY, WRITE_BUFFER_SIZE_DEFAULT)` once, when the `Connection` is created (`ConnectionImplementation.java:319`).
  - `ConnectionImplementation.getBufferedMutator` (`ConnectionImplementation.java:508-510`) copies it into `BufferedMutatorParams` when the caller did not set `params.writeBufferSize(...)`.
  - `BufferedMutatorImpl` stores it in the final field `writeBufferSize` (`BufferedMutatorImpl.java:114-116`).
  - A per-mutator override is `BufferedMutatorParams.writeBufferSize(long)` (`BufferedMutatorParams.java:125-131`). Note that `hbase pe` always passes `--bufferSize`, default 2 MiB (`PerformanceEvaluation.java:766`, `:1804`), so the key does not affect `pe`.
- **How to set:** client-side `hbase-site.xml` (the one on the client's classpath / `HBASE_CONF_DIR`), `conf.setLong` in the application, or `-D hbase.client.write.buffer=<bytes>` for tools that use `GenericOptionsParser`/`ToolRunner`. No daemon restart is involved: the daemons do not read it. The client must open a new `Connection`. Changing the value does not affect an existing `BufferedMutator`, because the field is final.
- **Process that reads it:** the client library in the application JVM (also the RegionServer/Master when they act as clients, for example in replication sinks or MR tools).
- **Related, not primary:**
  - `hbase.client.write.buffer.maxmutations` (`ConnectionConfiguration.java:50-52`, default `-1` = unset) is the second operand of the same `if` (`maxMutations`, L294). It is a count.
  - `hbase.client.max.submit.heapsize` and `hbase.client.max.perrequest.heapsize` (4 MiB each), and `hbase.client.max.perrequest.rows` (2048) (`SimpleRequestController.java:60-85`), decide how much of the buffer one flush iteration sends.

**A2. What it caps.** It caps client JVM heap: the bytes of `Mutation` objects (Put/Delete with their `KeyValue` backing arrays) buffered in one `BufferedMutatorImpl` before they are sent.
- **Quantity compared:** `currentWriteBufferSize` (`BufferedMutatorImpl.java:76`), an `AtomicLong`. It is increased by `m.heapSize()` for each mutation added (`:197`, `:204`) and decreased when a mutation is polled out of the queue for submission (`:477`). It is increased again if a polled mutation is put back (`:443`).
- **Comparison:** `currentWriteBufferSize.get() <= writeBufferSize` (L293).

**A3. Mechanism.**
1. `mutate(List)` (`BufferedMutatorImpl.java:189-208`):
   - validates each mutation (`:196`, `ConnectionUtils.java:517-537`: rejects cells larger than `hbase.client.keyvalue.maxsize`);
   - sums `heapSize()` (`:197`);
   - adds the sum to `currentWriteBufferSize` (`:204`), appends all mutations to `writeAsyncBuffer` (`:205`) and bumps `undealtMutationCount` (`:206`);
   - then calls `doFlush(false)` (`:207`) on the caller's thread.
2. `doFlush` loops (`:291`). **The check:** [`BufferedMutatorImpl.java:292-295`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-client/src/main/java/org/apache/hadoop/hbase/client/BufferedMutatorImpl.java#L292-L295):
   `if (!flushAll && (currentWriteBufferSize.get() <= writeBufferSize) && (maxMutations == UNSET || size() < maxMutations)) break;`
   - **Under the limit (true):** `mutate()` returns. The data stays in the client heap.
   - **Over the limit (false):**
     - A `QueueRowAccess` takes the whole current count (`:300`, `:436` `undealtMutationCount.getAndSet(0)`).
     - `ap.submit(createTask(access))` (`:305`) iterates it. Each `next()` polls one mutation and subtracts its heap size (`:473-477`).
     - `AsyncProcess.submit(task, atLeastOne=true)` (`AsyncProcess.java:228-307`) takes rows while the `RequestController` checkers allow it. `SimpleRequestController` limits are the 4 MiB submit heap (`SimpleRequestController.java:317-345`: END once `heapSize >= maxHeapSizeSubmit`), the 4 MiB per-server request heap, and 2048 rows per server per request (`:470-477`: SKIP). It also waits for a free task slot (`:308-311`).
     - Rows that are not taken are put back by `restoreLastMutation()` (`BufferedMutatorImpl.java:439-446`, at `next()`/`close()`), re-adding their heap size. Their count is restored at `:451-453`.
     - `asf.waitUntilDone()` (`:309`; `AsyncRequestFutureImpl.java:1278-1290`) blocks the calling thread until that batch finishes, including retries.
     - The loop then re-checks L293.
   - **Net effect:** with one writer thread, every `mutate()` returns with `currentWriteBufferSize <= writeBufferSize`. In flight the total stays at most `writeBufferSize + heapSize(argument)`, because polled mutations were part of the buffer just before.
     - If `writeBufferSize < ~4 MiB`, one submit normally sends everything, so the buffer drops to about 0 at each flush.
     - If `writeBufferSize > 4 MiB`, each iteration sends about 4 MiB (+1 row) and stops as soon as the buffer is `<= writeBufferSize`. The buffer then hovers in `(W − 4 MiB − m, W]`.
   - Errors are collected (`:310-312`) and thrown or passed to the listener (`:315-322`). Failed mutations are not re-buffered.
3. `flush()` and `close()` call `doFlush(true)` (`:280`, `:244`), which bypasses the comparison and drains everything.
4. **Overshoot and bypass paths:**
   - **(a) Large `mutate(List)` call.** A single `mutate(List)` adds the whole list before checking (`:193-206`). The overshoot equals the list's heap size, but the caller already held that list.
   - **(b) Concurrent writer threads.** Each thread adds its mutations before its own check. While a thread waits at `:309`, its polled mutations are no longer counted in `currentWriteBufferSize`, yet they are still live (held by the `AsyncRequestFuture`). Other threads keep filling the buffer up to W in the meantime.
     - A thread whose `QueueRowAccess` is empty because another thread took the count breaks out at `:301-304` and returns with the buffer possibly above W.
     - With T threads, the bound becomes roughly the buffer `<= W + T·m` plus up to about T batches in flight. The live total is about `(T+1)·W`. It grows with T but still scales with W.
   - **(c) Periodic flush timer.** When enabled (`hbase.client.write.buffer.periodicflush.timeout.ms`, default 0 = off, `ConnectionConfiguration.java:46`), it calls `flush()` from a timer thread (`:217-232`). This only lowers usage.
   - **(d) Limit disabled.** `writeBufferSize = Long.MAX_VALUE` (or any value above the heap) means the check never fails, so the buffer is unbounded until `flush()`/`close()`. This is the positive control.
   - **(e) Limit at or below zero.** With `writeBufferSize <= 0`, every `mutate()` flushes. A configured `-1` equals `UNSET` (`BufferedMutatorParams.java:35`), so `BufferedMutatorImpl` re-reads the same `-1` from `conf` (`:114-116`), and every call still flushes.
   - **(f) Heap-size estimate.** `heapSize()` is a `ClassSize`-based estimate (`Mutation.java:443-468`, `KeyValue.java:2235-2247`). Real object footprint can differ by JVM (compressed oops), but for large values it is dominated by the value bytes.
   - **(g) Mutation-count limit.** `maxMutations`, when set, can only cause earlier flushes.

**A4. Other consumers.** Memory outside this constraint's control:
- **In-flight copies.** When a batch is sent, the RPC layer serializes cells into a cell block and protobuf request. This is a transient copy of up to about one submit's size (4 MiB). It does not count against W.
- **Caller-held references.** Mutations the caller keeps referencing.
- **Other client buffers.** The client's result and scan buffers, the meta cache, and netty buffers.
- **Async client.** `AsyncBufferedMutatorImpl` is a separate class with its own check at `AsyncBufferedMutatorImpl.java:207`. It reads the same key via `AsyncConnectionConfiguration.java:112`, but it is not covered here.
- **`Table.put`.** Plain `Table.put` (`HTable`) does not buffer in 2.x and is not governed.
- **Server side.** On the RegionServer, a received multi-request occupies heap while it is processed. Its size is bounded by the client's submit/per-request heap limits (4 MiB) and `hbase.ipc.max.request.size`, not directly by W. The `hbase-default.xml` estimate "write.buffer × handler.count" is therefore only approximate. It is outside the claim.

**A5. Evidence beyond the source.**
- The `hbase-default.xml` description of the key (`hbase-default.xml:497-504`).
- The existing tests `hbase-client/src/test/java/org/apache/hadoop/hbase/client/TestAsyncProcess.java`:
  - `testHTablePutSuccess` (`:1140-1153`): buffer is 0 after a flush;
  - `testFailedPutAndNewPut` (`:1271`): `writeBufferSize(0)`;
  - `testWriteBufferPeriodicFlushTimeoutMs` (`:1194-1257`): the buffer stays `> 0` when the size limit is not reached.
- The `BufferedMutator` interface Javadoc (`BufferedMutator.java:40-60`, `:97-105`) describes the asynchronous intent. The 2.6.7 implementation waits synchronously (`BufferedMutatorImpl.java:309`).
- No external documentation or JIRA was relied on.

## B. Verification solution

**B1. Claim under test.** For a `BufferedMutator` obtained from a `Connection` configured with `hbase.client.write.buffer = W`, written to by one thread with single-mutation `mutate()` calls of heap size m:
- the mutation heap retained by the client (buffered plus in flight) never exceeds `W + m`;
- after every `mutate()` returns, `currentWriteBufferSize <= W`;
- so client heap used by buffered writes scales with W, not with the number of mutations written.

With W effectively unlimited, the same workload retains all mutations.

### B2. Unit tier

**B2a. Environment and build.**
- JDK 8, Maven ≥ 3.5.
- Copy the tree to local disk first: `rsync -a ~/hbase-2.6.7/ $RUN/hbase-src/` with `RUN=/mydata/bmcap-run` (a local disk with ≥ 20 GB free; check with `df -h /mydata`).
- Add the test file `$RUN/hbase-src/hbase-server/src/test/java/org/apache/hadoop/hbase/client/TestBufferedMutatorWriteBufferCap.java`. It is in the `client` package so that it can call the package-private `getCurrentWriteBufferSize()` (`BufferedMutatorImpl.java:411`).
- Build: `cd $RUN/hbase-src && mvn -pl hbase-server -am install -DskipTests -Dhadoop.profile=3.0`.
- Surefire runs with `-Xmx2200m` (`pom.xml:728`). Override with `-Dsurefire.Xmx=` if needed. The test uses the in-JVM `HBaseTestingUtility.startMiniCluster(1)`.

> **A1 (stage-4 audit, 2026-12-08; runbook only, predictions unchanged).** Node and build for the unit tier, replacing the
> paths and the `install` build above and in B2e:
> - `RUN=/mydata/jingsong-s4-hbase/hbase.client.write.buffer-doFlush-writeBufferSize-2-run1` on node `pc99`; the source copy is
>   `$RUN/src`, made from session node `pc63` with `copy-source.sh pc99:$RUN/src` (the repository's `systems/hbase/source/`, `rel/2.6.7`,
>   with a git baseline). `~/hbase-2.6.7` is not used.
> - No `install` from the case copy: every other module (`2.6.7`, Hadoop profile 3.0) is already in `~/.m2` from the node build
>   (environment.md §3). `export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64`; Maven 3.6.3 **online**.
> - Test file at `$RUN/src/hbase-server/src/test/java/org/apache/hadoop/hbase/client/TestBufferedMutatorWriteBufferCap.java`: the class
>   below plus one print-only line in `setUp()` (`BMCAP ENV java=… maxHeap=… gc=…`, from `System.getProperty` / `Runtime` /
>   `ManagementFactory.getGarbageCollectorMXBeans()`), to confirm the surefire JVM from inside the test. Nothing else changes.
> - Run: `cd $RUN/src && mvn -B -pl hbase-server test -Dtest=TestBufferedMutatorWriteBufferCap -Dhadoop.profile=3.0 -DfailIfNoTests=false`.
>   Surefire runs it with `hbase-surefire.argLine` (`-Xmx2200m -Xms1000m -enableassertions`, no GC flag, so Parallel GC on JDK 8;
>   root `pom.xml:728-743`). The class is `MediumTests`-tagged, so it runs in surefire's second-part execution. The pass/fail
>   reading is the surefire counts (`Tests run / Failures / Errors`) for this class, not Maven's exit code.
> - Readings: `grep BMCAP $RUN/src/hbase-server/target/surefire-reports/org.apache.hadoop.hbase.client.TestBufferedMutatorWriteBufferCap-output.txt`.

Test source (JUnit 5, as used by this tree, e.g. `TestBufferedMutator.java`):

```java
package org.apache.hadoop.hbase.client;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.atomic.AtomicLong;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.HBaseTestingUtility;
import org.apache.hadoop.hbase.TableName;
import org.apache.hadoop.hbase.testclassification.ClientTests;
import org.apache.hadoop.hbase.testclassification.MediumTests;
import org.apache.hadoop.hbase.util.Bytes;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

@Tag(MediumTests.TAG)
@Tag(ClientTests.TAG)
public class TestBufferedMutatorWriteBufferCap {
  private static final HBaseTestingUtility UTIL = new HBaseTestingUtility();
  private static final TableName TN = TableName.valueOf("bmcap");
  private static final byte[] CF = Bytes.toBytes("f");
  private static final byte[] Q = Bytes.toBytes("q");
  private static final int N = Integer.getInteger("bmcap.n", 20000);
  private static final int VS = Integer.getInteger("bmcap.value", 1000);
  private static final byte[] V = new byte[VS];

  @BeforeAll
  public static void setUp() throws Exception {
    Bytes.random(V);
    UTIL.startMiniCluster(1);
    UTIL.createTable(TN, CF);
  }

  @AfterAll
  public static void tearDown() throws Exception {
    UTIL.shutdownMiniCluster();
  }

  private static Put put(int i) {
    return new Put(Bytes.toBytes(String.format("r%010d", i))).addColumn(CF, Q, V);
  }

  /** returns {W, m, maxAfterReturn, flushes, finalBuffer} */
  private long[] runSingle(long w) throws Exception {
    Configuration conf = new Configuration(UTIL.getConfiguration());
    conf.setLong(ConnectionConfiguration.WRITE_BUFFER_SIZE_KEY, w);
    conf.setInt(ConnectionConfiguration.BUFFERED_MUTATOR_MAX_MUTATIONS_KEY, -1);
    conf.setLong(ConnectionConfiguration.WRITE_BUFFER_PERIODIC_FLUSH_TIMEOUT_MS, 0);
    try (Connection c = ConnectionFactory.createConnection(conf);
      BufferedMutatorImpl bm = (BufferedMutatorImpl) c.getBufferedMutator(TN)) {
      assertEquals(w, bm.getWriteBufferSize());
      long max = 0, flushes = 0, prev = 0, m = 0;
      for (int i = 0; i < N; i++) {
        Put p = put(i);
        long h = p.heapSize();
        m = Math.max(m, h);
        bm.mutate(p);
        long s = bm.getCurrentWriteBufferSize();
        if (s < prev + h) flushes++;
        max = Math.max(max, s);
        prev = s;
      }
      long fin = bm.getCurrentWriteBufferSize();
      System.out.printf("BMCAP single W=%d m=%d N=%d maxAfterReturn=%d flushes=%d final=%d%n",
        w, m, N, max, flushes, fin);
      return new long[] { w, m, max, flushes, fin };
    }
  }

  private long runThreads(long w, int t) throws Exception {
    Configuration conf = new Configuration(UTIL.getConfiguration());
    conf.setLong(ConnectionConfiguration.WRITE_BUFFER_SIZE_KEY, w);
    AtomicLong max = new AtomicLong();
    try (Connection c = ConnectionFactory.createConnection(conf);
      BufferedMutatorImpl bm = (BufferedMutatorImpl) c.getBufferedMutator(TN)) {
      List<Thread> ts = new ArrayList<>();
      for (int k = 0; k < t; k++) {
        final int base = k * (N / t);
        Thread th = new Thread(() -> {
          try {
            for (int i = base; i < base + N / t; i++) {
              bm.mutate(put(i));
              max.accumulateAndGet(bm.getCurrentWriteBufferSize(), Math::max);
            }
          } catch (Exception e) {
            throw new RuntimeException(e);
          }
        });
        ts.add(th);
        th.start();
      }
      for (Thread th : ts) th.join();
      System.out.printf("BMCAP threads=%d W=%d m=%d N=%d maxAfterReturn=%d%n", t, w,
        put(0).heapSize(), N, max.get());
    }
    return max.get();
  }

  @Test public void w64k() throws Exception { check(runSingle(64L * 1024)); }
  @Test public void w1m() throws Exception { check(runSingle(1L << 20)); }
  @Test public void w2mDefault() throws Exception { check(runSingle(2097152L)); }
  @Test public void w8m() throws Exception { check(runSingle(8L << 20)); }
  @Test public void w0() throws Exception {
    long[] r = runSingle(0L);
    assertEquals(0L, r[2]); // every mutate flushes
  }
  @Test public void controlUnlimited() throws Exception {
    long[] r = runSingle(Long.MAX_VALUE);
    assertEquals(0L, r[3]);                       // never flushed by size
    assertTrue(r[4] >= (long) N * (r[1] - 64));   // whole workload buffered (~N*m)
  }
  @Test public void threads8w1m() throws Exception {
    long max = runThreads(1L << 20, 8);
    long m = put(0).heapSize();
    assertTrue(max <= (1L << 20) + 8 * m, "max=" + max);
  }

  private static void check(long[] r) {
    long w = r[0], m = r[1], max = r[2];
    assertTrue(max <= w, "after-return buffer " + max + " > W " + w);
    assertTrue(max > w - m, "buffer never approached W: " + max);
    assertTrue(r[3] >= ((long) N * m) / (w + m) - 1, "too few flushes: " + r[3]);
  }
}
```

**B2b. Knobs.** `hbase.client.write.buffer`, set with `conf.setLong` on a fresh `Connection` for each test method. This goes through the real key path: `ConnectionConfiguration.java:119` → `ConnectionImplementation.java:508-510` → `BufferedMutatorImpl.java:114`.

| Value | Why |
|---|---|
| 64 KiB | well below one submit (4 MiB) |
| 1 MiB | |
| 2 MiB | the default |
| 8 MiB | above the 4 MiB submit cap, so the multi-iteration loop path is exercised |
| 0 | flush on every `mutate()` |
| `Long.MAX_VALUE` | control: the cap never binds |
| 1 MiB with 8 threads | concurrency overshoot |

`maxMutations` is held at `-1` and the periodic flush at 0, so W is the only trigger.

**B2c. Workload.**
- N = 20 000 single-row Puts, each with one 1000-byte value in one column (`-Dbmcap.n`, `-Dbmcap.value` to change).
- Heap size per Put is about 1.1–1.2 KB. The test logs the exact `m`.
- Total about 22–24 MB. That is about 350× W at 64 KiB and about 2.7× W at 8 MiB, so every W value is crossed many times. The control would accumulate the full ~22 MB.
- One region and one RegionServer, so every row goes to one server.
- Expected flush counts: about `N·m/W`, i.e. ≈ 360 at 64 KiB, ≈ 11 at 2 MiB.

**B2d. Observables and instruments.**
- `bm.getCurrentWriteBufferSize()` (the check's own operand) after every `mutate()` return. From it the test derives the maximum, a flush counter (a drop in the buffer) and the final buffer value. The test also records `bm.getWriteBufferSize()` to confirm the limit took effect.
- Output is the `BMCAP` lines in `hbase-server/target/surefire-reports/...-output.txt`.
- **Not observable directly:** the value at the instant of the check inside `mutate()`, which is `prev + m` and is inferred. Heap held by in-flight batches is not observed in this tier; the cluster tier covers it.

**B2e. Procedure.**
1. `rsync -a ~/hbase-2.6.7/ $RUN/hbase-src/` and add the test file.
2. `cd $RUN/hbase-src && mvn -pl hbase-server -am install -DskipTests -Dhadoop.profile=3.0`.
3. `mvn -pl hbase-server test -Dtest=TestBufferedMutatorWriteBufferCap -Dhadoop.profile=3.0`.
4. `grep BMCAP hbase-server/target/surefire-reports/org.apache.hadoop.hbase.client.TestBufferedMutatorWriteBufferCap-output.txt`.
5. Record the table in B2f. Check with `jps` that no surefire JVM is left.

**B2f. Predictions** (m ≈ 1.15 KB; the exact m comes from the log).

| W | maxAfterReturn | flushes | final buffer |
|---|---|---|---|
| 64 KiB | in (W − m, W], ≈ 64–65.5 K | ≈ 350–370 | ≤ W |
| 1 MiB | in (W − m, W] | ≈ 22 | ≤ W |
| 2 MiB | in (W − m, W] | ≈ 11 | ≤ W |
| 8 MiB | in (W − m, W] | ≥ 2 (each flush sends ~4 MiB) | in (W − 4 MiB − 2m, W] |
| 0 | 0 | N | 0 |
| `Long.MAX_VALUE` | = final | 0 | = N·m ≈ 22–24 MB (exact sum) |
| 1 MiB, 8 threads | ≤ W + 8m (≈ 1.06 MB) | — | — |

> **A2 (stage-4 audit, 2026-12-08; predictions made exact before any reading).** The ranges above used a guessed m ≈ 1.15 KB, and the
> 64 KiB flush range (350–370) does not hold for the real m. m is an input of the workload, not an observable: `Put.heapSize()` of the
> B2c Put (11-byte row, family `f`, qualifier `q`, 1000-byte value) computed with the node's 2.6.7 client before the freeze
> (helper `harness/MCalc.java`) is **m = 1352 B**. The test prints m; the formulas below bind with the printed m.
>
> **Retained copies and batch split, traced in source before the freeze.**
> - One flush iteration sends s' = min(s, c) rows, s = min(⌊4 MiB / m⌋, 2048). With one RegionServer the rows past the per-request
>   limit get SKIP, not END: `RequestHeapSizeChecker` (`SimpleRequestController.java:508-516`, SKIP once current + m > 4 MiB) and
>   `RequestRowsChecker` (`:470-477`, SKIP at 2048 rows), while `SubmittedSizeChecker` (`:327-333`) only counts included rows, so it
>   never reaches END; the checker order is `:214-221`. Skipped rows are polled and put back at the queue tail
>   (`BufferedMutatorImpl.java:439-446`). At m = 1352: ⌊4 MiB/m⌋ = 3102, so **s = 2048** (2048·m = 2,768,896 B).
> - c = ⌊W/m⌋ + 1 is the count at which the buffer first exceeds W. After the first crossing the buffer holds c − s' Puts, and every
>   further s' Puts flush again. So, for N ≥ c: **maxAfterReturn = (c − 1)·m**, **flushes = 1 + ⌊(N − c)/s'⌋**,
>   **final = (c − s' + (N − c) mod s')·m**. For c > N (the control): flushes 0, maxAfterReturn = final = N·m.
> - Because every Put has the same m, the operand is always a multiple of m, so "maxAfterReturn ∈ (W − m, W]" and
>   "maxAfterReturn = (c − 1)·m" are the same statement.
>
> | W | c | s' | maxAfterReturn (exact) | flushes (exact) | final (exact) |
> |---|---|---|---|---|---|
> | 65,536 | 49 | 49 | 64,896 | 408 | 10,816 (8 Puts) |
> | 1,048,576 | 776 | 776 | 1,047,800 | 25 | 811,200 (600 Puts) |
> | 2,097,152 (default) | 1552 | 1552 | 2,096,952 | 12 | 1,860,352 (1376 Puts) |
> | 8,388,608 | 6205 | 2048 | 8,387,808 | 7 | 7,657,728 (5664 Puts) ∈ (W − 4 MiB − 2m, W] |
> | 0 | 1 | 1 | 0 | 20,000 | 0 |
> | `Long.MAX_VALUE` | > N | — | 27,040,000 | 0 | 27,040,000 (= N·m) |
> | 1 MiB, 8 threads | — | — | ≤ W + 8m = 1,059,392 (filed bound; informative, see A3) | — | — |
>
> The exact flush and final columns test the batch split (s'), which is a detail of the trace, not the claim; A3 says how they count.

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| All capped runs: max ≤ W, close to W; flush count ≈ N·m/W; control final ≈ N·m | Mechanism works as traced; claim supported at the operand level |
| Any capped run with maxAfterReturn > W (single thread) | Claim wrong: `mutate()` can return over the limit; the trace of L292–L313 is incorrect |
| Capped max scales with N instead of W (e.g. 8 MiB run ends with ~22 MB) | Claim wrong: the limit does not bound the buffer |
| Control does not grow (final ≪ N·m) | Another flush trigger is active (periodic flush, maxMutations): instrument or setup error; rerun after fixing |
| 8-thread max > W + 8m | Concurrency overshoot larger than traced; record it, as a bound on the claim's scope (single-thread claim unaffected) |
| `getWriteBufferSize()` ≠ configured W | Key path not as traced (A1), so test invalid |

> **A3 (stage-4 audit, 2026-12-08; verdict words for each row, set before any reading).** The single-thread runs (64 KiB, 1, 2, 8 MiB,
> 0, `Long.MAX_VALUE`) decide the tier; `threads8w1m` is outside B1 (one writer thread) and is **informative only**: its reading and
> its pass/fail are recorded as the scope bound of B2g row 5 and do not change the verdict.
> - **Confirmed — caps** if: the class compiles and its single-thread tests run; the printed m is 1352 and `getWriteBufferSize()` = W in
>   every run (asserted); for each capped W (64 KiB, 1, 2, 8 MiB) maxAfterReturn ∈ (W − m, W] (A2: = (c − 1)·m), final ≤ W and
>   flushes ≥ ⌊N·m/(W + m)⌋ − 1 (the filed `check`); W = 0 gives max 0 and N flushes; the control gives 0 flushes and final = N·m.
>   The flush count > 0 with periodic flush and maxMutations off is the direct evidence that the disallow branch (L292–L313) fired.
> - **Refuted — does not cap** if any single-thread capped run has maxAfterReturn > W, or its final buffer or maximum does not follow
>   W (for example the 8 MiB run ending above W, or the maxima flat across W).
> - **Not confirmed** if every capped maximum is ≤ W but one is ≤ W − m (the limit never approached), or a capped run has fewer
>   flushes than the filed bound.
> - **Invalid** if the class does not compile or run, `getWriteBufferSize()` ≠ W, m ≠ the printed value used, or the control does not
>   grow (B2g row 4: another flush trigger).
> - The exact flush and final values of A2 are a check of the trace: they are recorded, and a mismatch with every row above holding is
>   reported as a trace finding (the batch split differs from A2), not a change of verdict.

**B2h. Controls.**
- The `Long.MAX_VALUE` run is the positive control: the same workload shows the buffer growing linearly when the cap does not bind.
- The `0` run shows the opposite extreme.
- `maxMutations = -1` and periodic flush 0 remove other triggers.
- A fresh `Connection` per value avoids reuse of a cached `ConnectionConfiguration`.
- `getWriteBufferSize()` is asserted against the configured value.

### B3. Cluster tier

**B3a. Environment and build.**
- **Host:** one Linux host, JDK 8.
- **Build** (in the local copy, never in the shared tree):
  - `cd $RUN/hbase-src && mvn clean install -DskipTests -Dhadoop.profile=3.0 && mvn package assembly:single -DskipTests -Dhadoop.profile=3.0`.
  - `mkdir -p $RUN/dist && tar xzf hbase-assembly/target/hbase-2.6.7-bin.tar.gz -C $RUN/dist`. Use whichever `*-bin.tar.gz` is produced; `HB=$RUN/dist/hbase-2.6.7`.
- **Daemons:** HBase **standalone mode**: one JVM running HMaster, RegionServer and ZooKeeper, on the local filesystem (`hbase.cluster.distributed=false`). The constraint lives in the client, so the server topology does not matter. The tested resource is the **client JVM's heap**, measured in a separate client process using the normal Java client API.
- **`$HB/conf/hbase-env.sh`:** `export HBASE_HEAPSIZE=2G`, `export HBASE_LOG_DIR=$RUN/logs`, `export HBASE_PID_DIR=$RUN/pids`, `export HBASE_MANAGES_ZK=true`.
- **`$HB/conf/hbase-site.xml`** (server):
  - `hbase.cluster.distributed=false`
  - `hbase.rootdir=file://$RUN/hbase-root`
  - `hbase.tmp.dir=$RUN/tmp`
  - `hbase.zookeeper.property.dataDir=$RUN/zk`
  - `hbase.unsafe.stream.capability.enforce=false` (local FS WAL)
  - Ports: if `ss -ltn` shows any of 2181/16000/16010/16020/16030 in use, set `hbase.zookeeper.property.clientPort=22181`, `hbase.master.port=26000`, `hbase.master.info.port=26010`, `hbase.regionserver.port=26020`, `hbase.regionserver.info.port=26030`.
  - Do not put `hbase.client.write.buffer` here. It is passed per client run with `-D` (see B3b).
- **Client program** `BmCap.java`, in `$RUN/client/`, compiled against the distribution:

```java
import java.lang.reflect.Field;
import java.util.ArrayList;
import java.util.List;
import java.util.Random;
import java.util.concurrent.atomic.AtomicLong;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.HBaseConfiguration;
import org.apache.hadoop.hbase.TableName;
import org.apache.hadoop.hbase.client.*;
import org.apache.hadoop.hbase.util.Bytes;
import org.apache.hadoop.util.GenericOptionsParser;

public class BmCap {
  // args after -D options: table nPuts valueSize threads preHoldSec postHoldSec
  public static void main(String[] a) throws Exception {
    Configuration conf = HBaseConfiguration.create();
    String[] r = new GenericOptionsParser(conf, a).getRemainingArgs();
    TableName tn = TableName.valueOf(r[0]);
    final int n = Integer.parseInt(r[1]);
    int vs = Integer.parseInt(r[2]);
    int threads = Integer.parseInt(r[3]);
    long pre = Long.parseLong(r[4]), post = Long.parseLong(r[5]);
    final byte[] cf = Bytes.toBytes("f"), q = Bytes.toBytes("q");
    final byte[] v = new byte[vs];
    new Random(1).nextBytes(v);
    Field f = Class.forName("org.apache.hadoop.hbase.client.BufferedMutatorImpl")
      .getDeclaredField("currentWriteBufferSize");
    f.setAccessible(true);
    try (Connection c = ConnectionFactory.createConnection(conf);
      BufferedMutator bm = c.getBufferedMutator(tn)) {
      final AtomicLong cur = (AtomicLong) f.get(bm);
      long m = new Put(Bytes.toBytes(String.format("r%010d", 0))).addColumn(cf, q, v).heapSize();
      System.out.println("READY impl=" + bm.getClass().getName() + " W=" + bm.getWriteBufferSize()
        + " m=" + m + " pid=" + java.lang.management.ManagementFactory.getRuntimeMXBean().getName());
      Thread.sleep(pre * 1000);
      final AtomicLong next = new AtomicLong(), max = new AtomicLong();
      long t0 = System.currentTimeMillis();
      List<Thread> ts = new ArrayList<>();
      for (int k = 0; k < threads; k++) {
        Thread t = new Thread(() -> {
          try {
            long i;
            while ((i = next.getAndIncrement()) < n) {
              Put p = new Put(Bytes.toBytes(String.format("r%010d", i)));
              p.addColumn(cf, q, v);
              bm.mutate(p);
              max.accumulateAndGet(cur.get(), Math::max);
            }
          } catch (Exception e) {
            e.printStackTrace();
            System.exit(3);
          }
        });
        ts.add(t);
        t.start();
      }
      for (Thread t : ts) t.join();
      System.out.println("WRITTEN n=" + n + " maxBufAfterReturn=" + max.get() + " bufAtRest="
        + cur.get() + " ms=" + (System.currentTimeMillis() - t0));
      Thread.sleep(post * 1000); // window for the at-rest heap histogram
    }
    System.out.println("CLOSED");
  }
}
```

  Compile: `cd $RUN/client && javac -cp "$($HB/bin/hbase classpath)" BmCap.java`.

  Run: `java <JVMOPTS> -cp "$($HB/bin/hbase classpath):$RUN/client" BmCap -D hbase.client.write.buffer=<W> bmcap 6000 65536 1 10 60`.

  The client's classpath includes `$HB/conf` (`hbase classpath`), so it finds ZooKeeper through the same `hbase-site.xml`.
- **Disk:** each run writes about 395 MB of values plus WAL. The table is truncated between runs. Reserve ≥ 10 GB on `$RUN`.

> **A4 (stage-4 audit, 2026-12-08; runbook only, predictions unchanged).** Environment of the cluster tier on node `pc99`, replacing
> the build and the paths above:
> - `RUN=/mydata/jingsong-s4-hbase/hbase.client.write.buffer-doFlush-writeBufferSize-2-run1/cluster`. **No build:** the node's
>   distribution, built 2026-12-07 with `-Dhadoop.profile=3.0` (environment.md §3), is copied: `cp -a /mydata/jingsong-s4-hbase/hbase-2.6.7
>   $RUN/hbase`, `HB=$RUN/hbase`; `cp -r $HB/conf $RUN/conf`; `HBASE_CONF_DIR=$RUN/conf`.
> - `hbase-env.sh` stays as shipped; the four B3a settings are exported in the run script instead (`HBASE_HEAPSIZE=2G`,
>   `HBASE_LOG_DIR=$RUN/logs`, `HBASE_PID_DIR=$RUN/pids`, `HBASE_MANAGES_ZK=true`), which `bin/hbase` reads the same way.
>   `JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64`; `hadoop` not on `PATH`, `HADOOP_HOME` unset.
> - `$RUN/conf/hbase-site.xml`: the B3a properties (`hbase.tmp.dir=$RUN/tmp`, `hbase.rootdir=file://$RUN/hbase-root`,
>   `hbase.zookeeper.property.dataDir=$RUN/zk`, the shipped `hbase.cluster.distributed=false` and
>   `hbase.unsafe.stream.capability.enforce=false`), plus the B3a port rule.
> - Client: `BmCap.java` exactly as above, compiled with JDK 8 `javac` against `$($HB/bin/hbase classpath)`, which is the shaded client
>   (`lib/shaded-clients/hbase-shaded-client-2.6.7.jar`, which contains `GenericOptionsParser`; the class names `Put`, `KeyValue` and
>   `BufferedMutatorImpl` are not relocated). The run classpath puts `$HB/lib/client-facing-thirdparty/log4j*.jar` and a WARN-level
>   `log4j2` file first, because `hbase classpath` leaves log4j out and client errors would otherwise be lost.
> - `jcmd` and `jstat` are the JDK 8 ones (`$JAVA_HOME/bin/`); the default `jcmd` on the node is JDK 11.
> - The HBase optional cross-check with `hbase pe` (B3e step 8) is **not run**: it is optional, and `pe` ignores the key (A1).

**B3b. Knobs.** `hbase.client.write.buffer`, set per client process with `-D hbase.client.write.buffer=<bytes>`. This is a client restart only; no daemon restart. The program prints `W=` to confirm.

| W | Bytes | Role |
|---|---|---|
| 4 MiB | 4194304 | |
| 32 MiB | 33554432 | |
| 128 MiB | 134217728 | |
| 1 TiB | 1099511627776 | Positive control: cap never binds for this workload |

These run in two series:
- **Series H** (heap histogram): client `-Xmx1g -Xms1g`.
- **Series O** (heap limit): client `-Xmx256m`, same W values.

The 256 MiB heap is chosen so that W ≤ 128 MiB fits with headroom (about 40–60 MB client baseline), and the uncapped workload (~395 MB) does not.

> **A5 (stage-4 audit, 2026-12-08; Series O heap raised to `-Xmx320m`, for a reason that does not depend on any reading).** Counting
> the retained copies (A7) gives a peak of up to c + s = 2101 live Puts at 128 MiB, about 138.5 MB, plus the client baseline (40–60 MB,
> B3c) and one serialized request (≤ 4 MiB). The client runs the JDK 8 default Parallel GC, whose old generation is ⅔ of `-Xmx`: at
> 256 MiB that is about 171 MiB (179 MB), less than 138.5 + 60 MB, so a 128 MiB run could fail from the heap layout rather than the cap.
> At `-Xmx320m` the old generation is about 213 MiB (224 MB), which holds the capped peak with margin, and the uncapped workload
> (6000 × 65,888 B = 395.3 MB live) still cannot fit in 320 MiB (335.5 MB). **Series O uses `-Xmx320m`** (also `-Xms` unset, as filed).

**B3c. Workload.**
- Table `bmcap`, one family `f`, one region (`create 'bmcap','f'`).
- 6000 single-row Puts, each with one 65 536-byte value, one writer thread, `mutate()` one Put at a time.
- **Per-Put arithmetic:** `heapSize` m ≈ 65.8 KB (value 65 536 + KeyValue key and overhead + Put overhead; the program prints the exact m). Total ≈ 6000 × 65.8 KB ≈ 395 MB.
- **W/m:** 4 MiB → 63.7 Puts; 32 MiB → 509.9; 128 MiB → 2039.8. Every capped W is crossed: 395 MB ≫ 128 MiB.
- Each run takes about tens of seconds to a few minutes, depending on disk.

**B3d. Observables and instruments.**
1. **Client live heap held by mutations**, using `jcmd <clientpid> GC.class_histogram`. It forces a full GC and lists live objects. Read the instance counts of `org.apache.hadoop.hbase.client.Put` and `org.apache.hadoop.hbase.KeyValue`, and the bytes of `[B`.
   - Sampled every 2 s during the write phase: `while kill -0 $PID; do jcmd $PID GC.class_histogram | egrep ' org.apache.hadoop.hbase.client.Put$| org.apache.hadoop.hbase.KeyValue$| \[B$' ; sleep 2; done > hist.$W.txt`.
   - Sampled once in the 60 s post-write window (at rest).
   - Also taken once in the 10 s pre-write window (baseline).
   - Live mutation bytes ≈ `#KeyValue × 65.8 KB` (each KeyValue owns one ~65.6 KB array).
2. **Client heap after GC**, using `jstat -gc <pid> 1000` (OU + EU + S0U + S1U at the post-histogram samples) and a GC log: `-Xloggc:$RUN/logs/client-$W.gc -XX:+PrintGCDetails -XX:+PrintGCTimeStamps` (JDK 8).
3. **Series O outcome:** exit status and whether `java.lang.OutOfMemoryError: Java heap space` appears. Add `-XX:+ExitOnOutOfMemoryError` so an OOM ends the run cleanly.
4. **The program's own lines:** `W=`, `m=`, `maxBufAfterReturn`, `bufAtRest` (the operand, for cross-reference).

**Not observable directly:** the instantaneous peak between histogram samples. It is bounded by the sampled maximum and by `maxBufAfterReturn + m`. Transient RPC serialization buffers are also not attributed to mutations.

> **A6 (stage-4 audit, 2026-12-08; instruments and procedure, predictions unchanged).**
> - **Sampling cadence:** the write phase lasts only seconds (95 flushes of ≤ 4 MiB at 4 MiB), so the write-phase histogram loop runs
>   back to back with `sleep 0.5` instead of `sleep 2`, each sample stamped with the time; it stops when `WRITTEN` appears in the
>   client output or the client exits.
> - **At-rest reading:** two `jcmd <pid> GC.run` one second apart, then `GC.class_histogram` (the order-3 lesson: objects pending
>   finalization inflate a histogram), then `jstat -gc <pid> 1000 5`. The **live bytes** read from a histogram are its `Total` line;
>   the **live mutation count** is the `org.apache.hadoop.hbase.client.Put` instance count (the `KeyValue` count is recorded beside it).
> - **Checks before each client run:** `READY impl=org.apache.hadoop.hbase.client.BufferedMutatorImpl W=<W> m=<m>`; each client run
>   has a 600 s timeout; HBase start waits up to 180 s for `1 servers` in `status`.
> - **Every run** logs to `$RUN/out/` (`client-<series>-<W>.out`, `.gc`, `hist-<series>-<W>.txt`, `rest-<series>-<W>.txt`); the
>   run script is `harness/cluster-run.sh` (tee'd to `$RUN/out/cluster-run.log`), and it stops HBase and checks that no java process and
>   no HBase port is left, on every exit path.
> - Series O runs keep `-XX:+ExitOnOutOfMemoryError` and add a GC log; an OOM is read as any `java.lang.OutOfMemoryError` line
>   (Java heap space or GC overhead limit) in the client output with a non-zero exit.

**B3e. Procedure.**
1. `df -h /mydata` (≥ 10 GB free); `free -g` (≥ 4 GB free); `ss -ltn` for the ports (B3a); `jps` (note pre-existing JVMs).
2. Build and extract (B3a). Write `hbase-env.sh` and `hbase-site.xml`. Then `mkdir -p $RUN/{logs,pids,tmp,zk,hbase-root,client}`.
3. `$HB/bin/start-hbase.sh`. Wait until `echo "status" | $HB/bin/hbase shell -n` reports 1 live server.
4. `echo "create 'bmcap','f'" | $HB/bin/hbase shell -n`.
5. Compile `BmCap` (B3a).
6. For each W in {4194304, 33554432, 134217728, 1099511627776} (Series H):
   - a. Start `java -Xms1g -Xmx1g -XX:+ExitOnOutOfMemoryError -Xloggc:$RUN/logs/client-H-$W.gc -XX:+PrintGCDetails -cp "$($HB/bin/hbase classpath):$RUN/client" BmCap -D hbase.client.write.buffer=$W bmcap 6000 65536 1 10 60 > $RUN/logs/client-H-$W.out 2>&1 &`. Get the PID from the `READY ... pid=` line, or with `jps | grep BmCap`.
   - b. During the 10 s pre-hold, run one `jcmd $PID GC.class_histogram` as the baseline.
   - c. Start the 2 s histogram sampling loop (B3d.1) until the `WRITTEN` line appears.
   - d. After `WRITTEN`, run one at-rest `jcmd $PID GC.class_histogram` and `jstat -gc $PID 1000 5`.
   - e. Wait for `CLOSED` and process exit.
   - f. `echo "truncate 'bmcap'" | $HB/bin/hbase shell -n`.
7. Series O: same four W values with `java -Xmx256m -XX:+ExitOnOutOfMemoryError ... BmCap -D hbase.client.write.buffer=$W bmcap 6000 65536 1 0 0`. Record the exit code and OOM presence. Truncate after each run.
8. (Optional cross-check) `$HB/bin/hbase pe --nomapred --bufferSize=33554432 --valueSize=65536 --rows=6000 --presplit=0 sequentialWrite 1` with histogram sampling of its JVM. `pe` ignores `hbase.client.write.buffer` and uses `--bufferSize` (A1).
9. Cleanup (B4).

**B3f. Predictions** (m ≈ 65.8 KB; use the printed m).

| W | Series H: live `KeyValue`/`Put` count, max over samples during write | Series H: at rest | Series H: live mutation bytes, at-rest histogram | Series O (-Xmx256m) |
|---|---|---|---|---|
| 4 MiB | ≤ 64 (⌊W/m⌋ + 1) | ≤ 63 | ≤ ~4.2 MB | completes, exit 0, no OOM |
| 32 MiB | ≤ 510 | in [~446, 509] (W − 4 MiB − 2m < S ≤ W) | ≈ 29–33.5 MB | completes, exit 0 |
| 128 MiB | ≤ 2040 | in [~1975, 2039] | ≈ 130–134 MB | completes, exit 0 |
| 1 TiB (control) | grows to 6000, monotone in time | 6000 | ≈ 395 MB | OOM (java.lang.OutOfMemoryError: Java heap space) before `WRITTEN` |

Additional predictions:
- `maxBufAfterReturn ≤ W` in every capped run.
- In Series H, old-gen usage after GC differs between the capped runs by about the W difference: 128 MiB − 32 MiB ≈ +100 MB.
- The baseline Put/KeyValue count before writing is about 0.
- For 4 MiB the at-rest count is `6000 mod ~64` or less. Any value ≤ 63 fits.

> **A7 (stage-4 audit, 2026-12-08; every retained copy counted and the predictions made exact before any reading).**
> m = `Put.heapSize()` of the B3c Put (11-byte row, `f`, `q`, 65,536-byte value), computed before the freeze with the node's client
> (`harness/MCalc.java`): **m = 65,888 B**; the program prints it and the formulas bind with the printed m. With one RegionServer a
> flush iteration sends s' = min(s, c) Puts, **s = ⌊4 MiB/m⌋ = 63** (A2: per-request heap SKIP; 63·m = 4,150,944 B), and
> c = ⌊W/m⌋ + 1.
>
> **Retained copies of a Put on the measured path (source).** (1) the buffer queue `writeAsyncBuffer` (`BufferedMutatorImpl.java:76-77,205`);
> (2) the in-flight batch: polled rows leave the counter (`:477`) but stay referenced by the `Action`/`MultiAction` of the
> `AsyncRequestFutureImpl` until the RPC completes (`AsyncProcess.java:283-302`, `AsyncRequestFutureImpl.java:177-250`); in steady
> state a single writer sends one iteration per `doFlush`, and those Puts were counted in the buffer just before, so (1)+(2) ≤ c;
> (3) **a completed batch can stay referenced after `waitUntilDone()` returns**: `waitUntilDone` (`AsyncRequestFutureImpl.java:1278-1300`)
> returns when the action counter reaches 0, while the pool thread's `SingleServerRequestRunnable` still holds `multiAction` until its
> `finally` (`decTaskCounters`, `:245-246`) and `run()` return. The next submit cannot include rows before `decTaskCounters`
> (`TaskCountChecker`, one task per region, `SimpleRequestController.java:416-…`), so at most one such stale batch (≤ s Puts) exists;
> (4) the program's local `p` (one Put, either in the buffer or already counted in (2)/(3)); (5) the serialized request (cell block,
> ≤ one submit) is a netty buffer, not a `Put`, and is outside the count. `KeyValue` copies the value once per Put (one ~65.6 KB array
> per Put; the value array `v` is shared and counted once). **So a write-phase histogram can show at most c + s Puts**; the excess over c
> is a short window of one completed batch, bounded by one submit (≤ 4 MiB) and independent of W. **Noise allowance:** none for counts
> (each histogram follows a full GC; the counts are exact integers); for live bytes ±16 MiB (pooled netty heap chunks, class/static
> data loaded during the run, and the order-2 note of ~18 MB freed late after connection set-up), stated here before any reading.
>
> | W (bytes) | c | maxBufAfterReturn (exact, = (c−1)·m) | write-phase Put count, every sample | at-rest Put count (exact) | bufAtRest (exact) | Series O (`-Xmx320m`, A5) |
> |---|---|---|---|---|---|---|
> | 4,194,304 | 64 | 4,150,944 | ≤ c + s = 127 | 15 (= 1 + (6000 − 64) mod 63) | 988,320 | completes, exit 0, no OOM |
> | 33,554,432 | 510 | 33,536,992 | ≤ 573 | 456 (= 447 + (6000 − 510) mod 63) | 30,044,928 | completes, exit 0, no OOM |
> | 134,217,728 | 2038 | 134,213,856 | ≤ 2101 | 2031 (= 1975 + (6000 − 2038) mod 63) | 133,818,528 | completes, exit 0, no OOM |
> | 1,099,511,627,776 (control) | > 6000 | 395,328,000 | grows to 6000 | 6000 | 395,328,000 (= 6000·m) | `java.lang.OutOfMemoryError` before `WRITTEN`, non-zero exit |
>
> - Baseline (pre-write) histogram: Put count ≤ 1 (the probe Put of the `READY` line is garbage).
> - At-rest live bytes (histogram `Total`): Total(128 MiB) − Total(32 MiB) = (2031 − 456)·m = 103,773,600 B ± 16 MiB, i.e. in
>   **[87,006,384, 120,540,816] B** (this difference is the banded live-bytes reading); Total(control) − Total(128 MiB) is expected near
>   (6000 − 2031)·m = 261,509,472 B and is recorded, not banded. This replaces the
>   "old-gen usage after GC differs by about +100 MB" line; `jstat` old-gen readings are recorded but not banded.
> - The at-rest Put count equals bufAtRest / m in every run (the buffer is the only holder at rest: the writer thread has ended and
>   the pool is idle).

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| Capped runs: live Put/KeyValue count bounded by ⌊W/m⌋+1 throughout, at-rest bytes ≈ W, and heap differences between capped runs follow W; control holds all 6000 (≈395 MB) | The limit governs real client heap; claim confirmed |
| Series O: capped runs complete under 256 MiB while the control OOMs | Same: the cap is what keeps the workload within the heap |
| Any capped run shows a live count > ⌊W/m⌋+1 in a histogram sample (single thread), or at-rest bytes ≫ W | Claim wrong: buffered heap exceeds the limit |
| A capped run OOMs in Series O at W = 4 or 32 MiB | Claim wrong, or another consumer dominates; inspect the histogram for what fills the heap before concluding |
| Control does not grow (count stays small) | Something else is flushing (periodic flush set in the conf, wrong mutator class): setup error, not a confirmation |
| Printed W ≠ configured | `-D` not applied (e.g. GenericOptionsParser not used), so run invalid |
| Live count ≤ bound but heap after GC grows with N in capped runs | A consumer outside this constraint (A4) is growing; report it separately, as it does not refute the claim |

> **A8 (stage-4 audit, 2026-12-08; verdict words for each row and the bound of A7, set before any reading).** "⌊W/m⌋ + 1" in the rows
> above is c; the per-sample bound for a single writer is c + s (A7, retained copy 3). Rows:
> - **Confirmed — caps** if, in every capped run (4, 32, 128 MiB): `READY` shows `BufferedMutatorImpl`, the configured W and
>   m = 65,888; Series H exits 0 with no `RetriesExhaustedWithDetailsException`; maxBufAfterReturn ∈ (W − m, W] (= (c − 1)·m);
>   every write-phase sample has ≤ c + s Puts; the at-rest Put count is ≤ ⌊W/m⌋ and equals bufAtRest / m; and the at-rest counts rise
>   with W while the control holds all 6000 (≈ 395 MB). Series O: the three capped runs complete (exit 0, no OOM) and the control
>   ends with `java.lang.OutOfMemoryError`. The flush itself (the disallow branch) is shown by the buffer falling below c after every
>   crossing: maxBufAfterReturn < 6000·m and at-rest count < 6000 with no explicit `flush()` before `WRITTEN`.
> - A write-phase sample in (c, c + s] is the completed-batch window of A7 (3): recorded as a finding (the client briefly holds W + one
>   submit), **not** a refutation.
> - **Refuted — does not cap** if a capped run shows a write-phase sample > c + s Puts, an at-rest count > ⌊W/m⌋ (at-rest bytes > W),
>   maxBufAfterReturn > W, at-rest counts that do not rise with W, or a Series O OOM at 4 or 32 MiB whose histogram (Series H, same W)
>   breaks a Put bound.
> - **Not confirmed** if every Put bound holds but: a capped Series O run OOMs (another consumer dominates: inspect, report); or the
>   banded live-bytes difference (128 − 32 MiB) misses its band (a consumer outside the constraint, B3g row 7); or the control does not OOM in Series O while
>   its Series H run holds 6000 Puts (the heap limit did not bind, so Series O shows nothing).
> - **Invalid** (repeat after fixing the setup) if printed W ≠ configured, the mutator is not `BufferedMutatorImpl`, m ≠ the printed
>   value used, a `RetriesExhaustedWithDetailsException` appears, or the control does not grow in Series H (another flush trigger).
> - The exact at-rest counts and bufAtRest values of A7 test the batch split (s' = 63). A mismatch while every row-1 bound holds is a
>   trace finding, not a change of verdict.

**B3h. Controls.**
- The 1 TiB control: the same workload, client and server, with a cap that does not bind. This shows the instrument sees buffered mutations and that heap moves when nothing flushes.
- The pre-write baseline histogram.
- One writer thread, single-Put `mutate()`, so the overshoot paths in A3 4(a)/(b) are excluded.
- Periodic flush and `maxMutations` stay at their defaults (0 / −1). Check that the client's `hbase-site.xml` does not set them.
- One reused value array, so the only per-Put large arrays are the KeyValue copies.
- Server memory is not involved in the measurement. RegionServer heap (2 GB) is sized so that server-side pushback/slowness does not cause client errors. If `RetriesExhaustedWithDetailsException` appears, the run is invalid and is repeated.

**B4. Risks and cleanup.**
- **Disk:** about 400 MB per run plus WAL under `$RUN/hbase-root`; truncate between runs. At the end, `rm -rf $RUN/hbase-root $RUN/zk $RUN/tmp`, keeping `$RUN/logs` for results. Never point any directory at shared or NFS storage. The unit tier's mini cluster writes under `hbase-server/target/test-data` in the local copy.
- **Memory:** about 2 GB for the HBase JVM plus at most 1 GB for the client; check `free -g` first.
- **Ports:** see B3a overrides.
- **Shutdown:**
  - Stop the client (it exits by itself; `kill` it if it hangs).
  - Run `$HB/bin/stop-hbase.sh`. If the standalone JVM is still there after 60 s, run `$HB/bin/hbase-daemon.sh stop master`, then `kill <pid>`.
  - `jps` must show no `HMaster`, `HRegionServer`, `HQuorumPeer`, `BmCap`, `PerformanceEvaluation` or surefire JVMs started by this run.
- **Shared tree:** never build in, or add the test file to, `~/hbase-2.6.7`. Use only `$RUN/hbase-src`.

## C. Sources read

```
hbase-client/src/main/java/org/apache/hadoop/hbase/client/BufferedMutatorImpl.java
hbase-client/src/main/java/org/apache/hadoop/hbase/client/ConnectionConfiguration.java
hbase-client/src/main/java/org/apache/hadoop/hbase/client/BufferedMutatorParams.java
hbase-client/src/main/java/org/apache/hadoop/hbase/client/BufferedMutator.java
hbase-client/src/main/java/org/apache/hadoop/hbase/client/ConnectionImplementation.java
hbase-client/src/main/java/org/apache/hadoop/hbase/client/ConnectionUtils.java
hbase-client/src/main/java/org/apache/hadoop/hbase/client/AsyncProcess.java
hbase-client/src/main/java/org/apache/hadoop/hbase/client/AsyncRequestFutureImpl.java
hbase-client/src/main/java/org/apache/hadoop/hbase/client/SimpleRequestController.java
hbase-client/src/main/java/org/apache/hadoop/hbase/client/AsyncBufferedMutatorImpl.java
hbase-client/src/main/java/org/apache/hadoop/hbase/client/AsyncConnectionConfiguration.java
hbase-client/src/main/java/org/apache/hadoop/hbase/client/Mutation.java
hbase-client/src/main/java/org/apache/hadoop/hbase/client/Put.java
hbase-common/src/main/java/org/apache/hadoop/hbase/KeyValue.java
hbase-common/src/main/java/org/apache/hadoop/hbase/HConstants.java
hbase-common/src/main/resources/hbase-default.xml
hbase-common/src/test/java/org/apache/hadoop/hbase/HBaseJupiterExtension.java
hbase-client/src/test/java/org/apache/hadoop/hbase/client/TestAsyncProcess.java
hbase-server/src/test/java/org/apache/hadoop/hbase/client/TestClientPushback.java
hbase-server/src/test/java/org/apache/hadoop/hbase/client/TestBufferedMutator.java
hbase-server/src/test/java/org/apache/hadoop/hbase/client/TestAsyncBufferMutator.java
hbase-mapreduce/src/test/java/org/apache/hadoop/hbase/PerformanceEvaluation.java
hbase-mapreduce/src/main/java/org/apache/hadoop/hbase/mapreduce/MultiTableOutputFormat.java
hbase-assembly/pom.xml
pom.xml
bin/hbase
conf/hbase-env.sh
```

## D. Stage-4 feedback

**2026-12-08, stage 4 run 1 (node `pc99`), results:
`experiments/capacity-enforcement-exp/hbase/stage4-runtime-verification/jingsong/results/hbase.client.write.buffer-doFlush-writeBufferSize-2--autonomous.md`.**
- Audit: Ready after amendments A1–A8 (above, dated 2026-12-08); frozen sha256 `1e46caa7bd558328f1f14fd7c263e02e337e441314d9b818ef2e21eabca1dbf6`.
- **Unit tier: Confirmed — caps.** 7/7 tests pass, and every single-thread value equals A2's exact prediction (for example 8 MiB: max 8 387 808,
  7 flushes, final 7 657 728). The control keeps N·m = 27 040 000. With 8 threads at 1 MiB the maximum was W + 1.43 m.
- **Cluster tier: Confirmed — caps.** Standalone HBase, sync `BufferedMutatorImpl`. Live Puts in write-phase histograms were at most c = 64 / 510 / 2038,
  and at rest exactly 15 / 456 / 2031 at W = 4 / 32 / 128 MiB, against 6000 (395 MB) for the 1 TiB control. Client live heap rose by
  103.8 MB from 32 to 128 MiB (predicted 103.8 MB). At `-Xmx320m` the capped runs complete and the control dies with `OutOfMemoryError`.
- **Effect: caps. Outcome class: true positive** (estimate positive).
- Feedback for stage 3 (not applied to B1): one flush iteration sends at most min(⌊4 MiB/m⌋, 2048) rows to a single server, because the
  per-request checkers SKIP rather than END. A3 step 2's "each iteration sends about 4 MiB" is right only when that row limit does not
  bind. A completed batch can stay referenced for a moment after `waitUntilDone()` returns (`AsyncRequestFutureImpl.java:245-246`), so
  B1's "≤ W + m" holds up to one extra submit (≤ 4 MiB) in that window. That window was not seen in the run.

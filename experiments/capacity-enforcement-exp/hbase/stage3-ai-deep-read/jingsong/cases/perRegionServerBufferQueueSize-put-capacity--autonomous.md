# perRegionServerBufferQueueSize — verification solution  <!-- file: cases/perRegionServerBufferQueueSize-put-capacity--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | [`HTableMultiplexer.java:196`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-client/src/main/java/org/apache/hadoop/hbase/client/HTableMultiplexer.java#L196) — `return queue.offer(s);` in `put(TableName, Put, int)`. The line is not a literal `if`: the comparison lives inside `LinkedBlockingQueue.offer`, which returns `false` when the queue's element count has reached its `capacity` (the limit-side operand used in the file name). That `capacity` is `perRegionServerBufferQueueSize`, set at [`HTableMultiplexer.java:425`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-client/src/main/java/org/apache/hadoop/hbase/client/HTableMultiplexer.java#L425). Name parts: constraint `perRegionServerBufferQueueSize`, function `put`, operand `capacity`. |
| Pinned source | `rel/2.6.7` |
| Session / date | autonomous agent, 2026-12-07; stage-4 audit amendments A1–A11, 2026-12-08 |
| Estimate | `positive`, with qualifications. The bounded per-region-server `LinkedBlockingQueue` refuses a `Put` once it already holds `perRegionServerBufferQueueSize` entries. So the client heap the multiplexer holds for buffered Puts grows with that number, not with how much the application offers. The cap counts objects, not bytes. Per server it is about 2×N, not N: the queue plus the batch drained into `processingList`. The resubmit backlog sits outside the queue and has its own limit (`hbase.client.max.retries.in.queue`). |
| Ground | — |

## A. Constraint trace

**A1. The constraint.**
- **Name:** `perRegionServerBufferQueueSize`. This is a constructor argument of the public (deprecated since 2.2.0) client class `HTableMultiplexer`. It is not a configuration key. Call it N below.
- **Kind:** a programmatic limit passed in by the application. It is an `int` parameter of both public constructors and is stored in a `private final int` field.
- **First declared at:** the constructor parameter in [`HTableMultiplexer.java:92`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-client/src/main/java/org/apache/hadoop/hbase/client/HTableMultiplexer.java#L92) (`public HTableMultiplexer(Configuration conf, int perRegionServerBufferQueueSize)`). It is also a parameter of the `(Connection, Configuration, int)` constructor (`HTableMultiplexer.java:103-104`). It is stored in the field `HTableMultiplexer.java:82` at `:110`. It is passed to every `FlushWorker` at `:234`, where it becomes the queue capacity: `new LinkedBlockingQueue<>(perRegionServerBufferQueueSize)` at `:425`. The Javadoc at `:89-90` and `:100-101` says it "determines the max number of the buffered Put ops for each region server before dropping the request".
- **`*-default.xml` entry:** none. No configuration key exists for it; `grep` of `hbase-default.xml` and all Java sources finds no key.
- **Unit:** a number of `Put` operations (entries of type `HTableMultiplexer.PutStatus`) per region-server queue.
- **Default:** none. The caller must supply it. The in-tree tests use 100000 (`hbase-server/src/test/java/org/apache/hadoop/hbase/client/TestHTableMultiplexer.java:49`). If N ≤ 0, the first `put` to a new server throws `IllegalArgumentException` from the `LinkedBlockingQueue` constructor. That exception is a `RuntimeException` and is not caught by the `catch (IOException)` at `:198`.
- **How it is set:** only in application code, when the multiplexer is constructed. Changing it means building a new `HTableMultiplexer`, which in practice means restarting the client application. No daemon reads it.
- **Reader:** the HBase client library inside the application JVM. No HMaster or RegionServer code constructs an `HTableMultiplexer`; the only users in the tree are tests.
- **Related sources** (they change how long entries stay buffered or what is held outside the queue; they are not the cap):
  - `hbase.tablemultiplexer.flush.period.ms`: default 100, read at `:112`.
  - `hbase.tablemultiplexer.init.threads`: default 10, read at `:113`.
  - `hbase.client.max.retries.in.queue`: default 10000, read at `:439`.
  - `hbase.client.retries.number`: default 15, so `maxAttempts` is 16 (`:108-109`; `HConstants.java:874,879`).
  - `hbase.client.keyvalue.maxsize`: `HTable.getMaxKeyValueSize` returns `conf.getInt(key, -1)` (`HTable.java:209-210`). The value is 10485760 when `hbase-default.xml` is loaded (`hbase-default.xml:581-582`). It caps each cell, not each Put.

**A2. What it caps.**
- **Resource:** heap of the client application JVM. Each accepted `Put` keeps its row, family, qualifier and value byte arrays (the `KeyValue`s in its family map) reachable from a `PutStatus` (`:348-357`), held in a queue node, until it is flushed or dropped.
- **Quantity compared with the limit:** the queue's element count (`queue.size()`), checked inside `LinkedBlockingQueue.offer`. The value is visible as `FlushWorker.getTotalBufferedCount()` = `queue.size() + currentProcessingCount` (`:449-451`) and, summed over workers, as `HTableMultiplexerStatus.getTotalBufferedCounter()`.
- **Limit:** a count of Puts. Bytes are bounded only by N × (Put size), and a Put has no total-size limit; only each cell is checked (`ConnectionUtils.java:517-537`).

**A3. Mechanism.**
1. `put(TableName, Put)` (`:133-135`) calls `put(tableName, put, maxAttempts)` (`:177`). Line `:178` rejects attempt counts ≤ 0; that check is not the capacity check. Line `:183` validates the cells' sizes.
2. Line `:188` finds the region location from the connection's location cache (`ConnectionImplementation.java:767-770`, `locateRegion` with the cache enabled).
3. `getQueue(loc)` (`:226-243`) finds or creates the `FlushWorker` for that location.
   - The map is keyed by `HRegionLocation`. Its `equals`/`hashCode` compare only `serverName` (`HRegionLocation.java:63-82,123-125`), so there is one queue per RegionServer (host, port, startcode), not one per region.
   - A new worker gets `new LinkedBlockingQueue<>(perRegionServerBufferQueueSize)` (`:425`) and is scheduled at a fixed rate of `flushPeriod` (`:237`).
4. **The check:** [`HTableMultiplexer.java:196`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-client/src/main/java/org/apache/hadoop/hbase/client/HTableMultiplexer.java#L196), `return queue.offer(s);`.
   - `LinkedBlockingQueue.offer` "Inserts the specified element at the tail of this queue if it is possible to do so immediately without exceeding the queue's capacity, returning `true` upon success and `false` if this queue is full" (JDK 8 Javadoc).
   - In the OpenJDK 8 source the test is `if (count.get() == capacity) return false;`.
   - **Below the limit:** the `PutStatus` (and the Put it references) is linked into the queue, and `put` returns `true`.
   - **At the limit:** `put` returns `false`. Nothing is kept by the multiplexer, the caller still owns the `Put`, and no counter is incremented. The list form (`:142-160`) returns the refused Puts to the caller.
5. **Drain:** every `flushPeriod` ms, `FlushWorker.run()` drains the whole queue into `processingList` (`:548-549`) and sets `currentProcessingCount` (`:555`).
   - It builds one `MultiAction` and sends it with `AsyncProcess` using 0 retries (`:432`, `:574-578`).
   - `arf.waitUntilDone()` (`:578`) blocks the worker until the RPC finishes or times out. The timeouts are `hbase.rpc.write.timeout`/`hbase.rpc.timeout` (default 60000 ms) and `hbase.client.operation.timeout` (default 1200000 ms) (`:427-430`; `hbase-default.xml:1118-1127`).
   - `scheduleAtFixedRate` never runs the same worker concurrently, so a blocked worker stops draining. Its queue then fills to N and further `put`s are refused.
6. **Overshoot and bypass paths (memory held for this server beyond the N queued entries):**
   - (a) `processingList` holds the last drained batch, up to N entries, while it is in flight. After the flush it still holds those entries until the next `run()` clears it (`:548`). The steady-state bound per worker is therefore ≈ 2N Puts.
   - (b) Failed Puts are resubmitted through `resubmitFailedPut` (`:464-505`). Each one sits in the `ScheduledExecutorService` delay queue as a `Runnable` that holds the `Put` (`:493-504`). This is outside the bounded queue. The backlog is capped per worker by `hbase.client.max.retries.in.queue` (default 10000, `:439`, `:473-477`), not by N. When the re-put fires, it goes through `:196` again and is refused if the queue is full.
   - (c) Workers are never removed from `serverToFlushWorkerMap`. A server with a new startcode (after an RS restart) gets a new worker and a new queue. The total bound is (number of distinct ServerNames seen) × (2N + retry cap).
   - (d) The byte size of each Put is not bounded, apart from the per-cell size check.

**A4. Other consumers.** Other client memory that this constraint does not control:
- The serialized cell block of the in-flight multi-RPC in the Netty outbound buffer (direct or heap `ByteBuf`), up to one batch per worker.
- The transient `MultiAction`, `Action` list and `results` array built in `run()` (`:557-571`).
- The `HTable` default pool threads (`HTable.java:135-150`, `hbase.htable.threads.max` default `Integer.MAX_VALUE`).
- The connection's region-location cache and metrics.
- Puts the application keeps itself (for example, the refused ones).

On the server side, the RegionServer's memstore, WAL and HFiles hold the data once it is flushed. N does not govern them.

**A5. Evidence beyond the source.**
- JDK 8 `LinkedBlockingQueue` Javadoc (constructor capacity, `offer`, `drainTo`, `remainingCapacity`): https://docs.oracle.com/javase/8/docs/api/java/util/concurrent/LinkedBlockingQueue.html
- In-tree tests using the class (`TestHTableMultiplexer`, `TestHTableMultiplexerFlushCache`, `TestRegionLocationCaching` in `hbase-server/src/test/...`; `TestHTableMultiplexerViaMocks` in `hbase-client/src/test/...`). None of them exercises a full queue.
- Class Javadoc (`:48-61`): "If any queue is full, the HTableMultiplexer starts to drop the Put requests for that particular queue".
- No JIRA was relied on.

## B. Verification solution

**B1. Claim under test.** For a fixed workload, the number of `Put`s the multiplexer holds for one RegionServer, and the client heap they occupy, is limited by `perRegionServerBufferQueueSize` (N):
- When the server does not drain, exactly N Puts are accepted into the queue.
- With one stalled in-flight batch, at most 2N are held. Offers beyond that return `false` and are not retained.
- Retained heap therefore grows with N (slope of about one Put's heap size per unit of N) and stays flat as the offered volume M grows.

The claim is wrong if:
- accepted or retained Puts exceed N (no drain) or 2N (stalled drain), or
- they grow with M at fixed N.

### B2. Unit tier

**B2a. Environment and build.**
- JDK 8 (or 11) and Maven 3.5+.
- Copy the source tree to local disk first, for example `rsync -a ~/hbase-2.6.7/ $W/hbase-src/`, where `$W` is a local-disk work directory with ≥ 15 GB free. Never build in the shared copy.
- Build: `cd $W/hbase-src && mvn -pl hbase-client -am install -DskipTests -Dhadoop.profile=3.0`.
- Test file: `$W/hbase-src/hbase-client/src/test/java/org/apache/hadoop/hbase/client/TestHTableMultiplexerQueueCap.java`. It uses the same package, so it can reach the package-private `FlushWorker`, `PutStatus` and `resubmitFailedPut`.
- JVM: HBase's surefire `argLine` gives `-Xmx2200m` (`pom.xml:728,739`), which is enough. Do not add `-XX:+DisableExplicitGC`.
- No daemon and no mini-cluster are needed. A Mockito `ClusterConnection` supplies a fixed region location; `mockito-inline` and `junit-jupiter-params` are already test dependencies (`hbase-client/pom.xml:182-203`).

> **A1 (2026-12-08, stage-4 audit; B2a, B2e steps 1–3 and 6).** Build and run from a per-case copy, never `install`.
> The copy is made with `experiments/capacity-enforcement-exp/hbase/stage4-runtime-verification/jingsong/copy-source.sh pc99:/mydata/jingsong-s4-hbase/perRegionServerBufferQueueSize-put-capacity-run1/src`
> (the pinned source with a git baseline; ~/hbase-2.6.7 is not copied). Step 2 (`mvn ... -am install`) is dropped: every 2.6.7 module
> is already in `~/.m2` from the node setup, and a case copy must not install into the shared `~/.m2`. Step 3 becomes
> `mvn -B -pl hbase-client test -Dtest=TestHTableMultiplexerQueueCap -Dhadoop.profile=3.0 -DfailIfNoTests=false -Dsurefire.failIfNoSpecifiedTests=false`
> with `JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64` (Maven online). Steps 3–5 are scripted in the harness `run-unit.sh`
> (three repetitions, each logged with `tee`; readings also copied from `hbase-client/target/mtx-readings.txt`). Step 6 checks
> `ps -eo user,pid,comm | awk '$3=="java"'` instead of `jps`. The surefire JVM gets `hbase-surefire.argLine`
> (`-Xmx2200m -Xms1000m`, no GC flag, so Parallel GC on JDK 8, no `DisableExplicitGC`); the test prints max heap, GC names and JVM
> arguments (`MTX-ENV`) so this is confirmed from inside. `SmallTests` classes run in surefire's first part (3-minute class timeout).

> **A2 (2026-12-08, stage-4 audit; B2a, B2c code).** The `ClusterConnection` is a `java.lang.reflect.Proxy` stub, not a
> Mockito mock. Mockito records every call with its arguments (and a location with a stack trace) for `verify` and keeps them
> reachable; `put` calls `getRegionLocation(tableName, put.getRow(), false)` once per offered Put, so a mock would keep 200,000
> recorded invocations (and every row array) alive and dominate `deltaHeap` at every N. The stub answers
> `getConnectionConfiguration()` (a `ConnectionConfiguration` of the test's `Configuration`), `getRegionLocation(...)` (= `LOC`),
> `getConfiguration()`, and returns null/0/false otherwise (`getConnectionMetrics()` = null, as the mock did).
>
> **A3 (2026-12-08; B2c `usedAfterGc`).** Each of the three GC rounds is `System.runFinalization(); System.gc(); sleep 200 ms`
> (objects pending finalization would otherwise inflate a baseline).
>
> **A4 (2026-12-08; B2c).** `release(mux)` runs in a `finally` block, before the assertions, so a failed assertion cannot keep
> one parameter's queue reachable into the next parameter's baseline. The assertions are unchanged.
>
> **A5 (2026-12-08; B2c, B2d).** Every `MTX-` line is also appended to `hbase-client/target/mtx-readings.txt`. `MTX-U1` also prints
> the worker's `queue.size()` (`queued`) and `currentProcessingCount` (`inflight`, read by reflection), `base` and
> `perAccepted` = deltaHeap/accepted; `MTX-U2` also prints `queued` and `base`. The test as run is the harness file
> [`TestHTableMultiplexerQueueCap.java`](../../../stage4-runtime-verification/jingsong/harness/perRegionServerBufferQueueSize-put-capacity--autonomous/TestHTableMultiplexerQueueCap.java); the code block above is the filed text
> (`TestHTableMultiplexerQueueCap.filed.java` in the harness).

> **A12 (2026-12-08, runbook defect 1, after unit attempt 1; B2c, B2e). Predictions, bands and conclusions unchanged.**
> In unit attempt 1 (three repetitions, 06:07–06:09 UTC) the first parameter's baseline was taken in a JVM that still held
> ≈ 8–9 MB of start-up objects that a later full GC freed: `base` = 15.3–15.6 MB for the first value (N = 1000) against
> 6.4–7.7 MB for the later ones, so N = 1000 read deltaHeap ≈ −6.5 MB in all three repetitions; the counts were exact. The
> artefact is the instrument's (it does not depend on N or on the multiplexer). Fix: a `@BeforeAll` warm-up runs one U1-shaped
> cycle at N = 1000 (printed as `MTX-WARM`, never used for a band) before the measured values, so no measured baseline is the
> JVM's first. The unit tier restarts from its beginning (three repetitions); attempt 1's readings are kept and reported.


**B2b. Knobs.**
- N ∈ {1000, 10000, 50000, `Integer.MAX_VALUE`}. The last value is the uncapped positive control. The three capped values span 50× with the same workload.
- Each value is set as the constructor argument through a `@ParameterizedTest @ValueSource`.
- Fixed settings:
  - `hbase.tablemultiplexer.flush.period.ms` = 3600000 (set in the test's `Configuration`). The worker never drains during the test, which isolates the check.
  - M = 200000 offered Puts.
  - V = 1024-byte random value, one cell per Put.
- Second test (bypass path b): N = 1000, `hbase.client.max.retries.in.queue` = 20000, 50000 resubmits.

**B2c. Workload.**
- One thread offers M = 200000 Puts (row `r%09d`, family `f`, qualifier `q`, 1 KiB value) to one table. All go to one mocked server location, so there is one queue.
- M is 4× the largest finite N, so every capped run passes the limit. The control accepts all 200000.
- Refused Puts are not kept, so they become garbage immediately.
- Per Put, the retained heap is s ≈ 1.2–1.6 KiB: value plus key bytes ≈ 1.07 KB in the `KeyValue` array, plus the `Put`, family map, `KeyValue`, `PutStatus` and queue node. The test prints `Put.heapSize()` of the first Put as a reference s₀.

Test code (complete):
```java
package org.apache.hadoop.hbase.client;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.anyBoolean;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

import java.lang.management.ManagementFactory;
import java.lang.reflect.Field;
import java.util.Map;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.ThreadLocalRandom;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.HBaseConfiguration;
import org.apache.hadoop.hbase.HRegionLocation;
import org.apache.hadoop.hbase.ServerName;
import org.apache.hadoop.hbase.TableName;
import org.apache.hadoop.hbase.testclassification.ClientTests;
import org.apache.hadoop.hbase.testclassification.SmallTests;
import org.apache.hadoop.hbase.util.Bytes;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

@Tag(SmallTests.TAG)
@Tag(ClientTests.TAG)
public class TestHTableMultiplexerQueueCap {
  static final TableName T = TableName.valueOf("mtx");
  static final byte[] F = Bytes.toBytes("f"), Q = Bytes.toBytes("q");
  static final int M = 200000, V = 1024;
  static final RegionInfo RI = RegionInfoBuilder.newBuilder(T).build();
  static final HRegionLocation LOC =
    new HRegionLocation(RI, ServerName.valueOf("rs1.example", 16020, 1L));

  static HTableMultiplexer newMux(Configuration conf, int n) throws Exception {
    ClusterConnection conn = mock(ClusterConnection.class);
    when(conn.getConnectionConfiguration()).thenReturn(new ConnectionConfiguration(conf));
    when(conn.getRegionLocation(any(TableName.class), any(byte[].class), anyBoolean()))
      .thenReturn(LOC);
    return new HTableMultiplexer(conn, conf, n);
  }

  static Put newPut(int i) {
    byte[] v = new byte[V];
    ThreadLocalRandom.current().nextBytes(v);
    return new Put(Bytes.toBytes(String.format("r%09d", i))).addColumn(F, Q, v);
  }

  static long usedAfterGc() throws InterruptedException {
    for (int i = 0; i < 3; i++) { System.gc(); Thread.sleep(200); }
    return ManagementFactory.getMemoryMXBean().getHeapMemoryUsage().getUsed();
  }

  static void release(HTableMultiplexer mux) throws Exception {
    for (String name : new String[] { "executor", "pool" }) {
      Field f = HTableMultiplexer.class.getDeclaredField(name);
      f.setAccessible(true);
      ((ExecutorService) f.get(mux)).shutdownNow();
    }
  }

  @ParameterizedTest
  @ValueSource(ints = { 1000, 10000, 50000, Integer.MAX_VALUE })
  public void queueCapBoundsRetainedPuts(int n) throws Exception {
    Configuration conf = HBaseConfiguration.create();
    conf.setLong(HTableMultiplexer.TABLE_MULTIPLEXER_FLUSH_PERIOD_MS, 3_600_000L);
    long base = usedAfterGc();
    HTableMultiplexer mux = newMux(conf, n);
    long accepted = 0, rejected = 0, s0 = newPut(0).heapSize();
    for (int i = 0; i < M; i++) {
      if (mux.put(T, newPut(i))) accepted++; else rejected++;
    }
    long buffered = mux.getHTableMultiplexerStatus().getTotalBufferedCounter();
    long delta = usedAfterGc() - base;
    System.out.printf("MTX-U1 n=%d M=%d accepted=%d rejected=%d buffered=%d s0=%d deltaHeap=%d%n",
      n, M, accepted, rejected, buffered, s0, delta);
    assertEquals(Math.min((long) n, M), accepted);
    assertEquals(accepted, buffered);
    release(mux);
  }

  @Test
  public void resubmitBacklogIsNotBoundedByQueueCap() throws Exception {
    int n = 1000, attempts = 50000;
    Configuration conf = HBaseConfiguration.create();
    conf.setLong(HTableMultiplexer.TABLE_MULTIPLEXER_FLUSH_PERIOD_MS, 3_600_000L);
    conf.setInt(HTableMultiplexer.TABLE_MULTIPLEXER_MAX_RETRIES_IN_QUEUE, 20000);
    long base = usedAfterGc();
    HTableMultiplexer mux = newMux(conf, n);
    mux.put(T, newPut(-1)); // creates the worker
    Field f = HTableMultiplexer.class.getDeclaredField("serverToFlushWorkerMap");
    f.setAccessible(true);
    @SuppressWarnings("unchecked")
    HTableMultiplexer.FlushWorker w =
      ((Map<HRegionLocation, HTableMultiplexer.FlushWorker>) f.get(mux)).get(LOC);
    long scheduled = 0;
    for (int i = 0; i < attempts; i++) {
      // maxAttempCount 16 -> retryCount 15; delay = 3600000 ms * RETRY_BACKOFF[0] -> stays queued
      if (w.resubmitFailedPut(new HTableMultiplexer.PutStatus(RI, newPut(i), 16), LOC)) scheduled++;
    }
    long delta = usedAfterGc() - base;
    System.out.printf("MTX-U2 n=%d attempts=%d scheduled=%d retryInQueue=%d deltaHeap=%d%n",
      n, attempts, scheduled, w.getRetryInQueue().get(), delta);
    assertEquals(20000, scheduled);
    release(mux);
  }
}
```
The arithmetic for U1 is that M = 200000 > 50000 = max finite N, so every capped run hits the limit. In U2, 50000 resubmits exceed the retry cap of 20000, which is 20× N.

**B2d. Observables and instruments.**
- Primary (the check's own operand):
  - `accepted`: the number of `true` returns from `offer` via `put`.
  - `buffered`: `getTotalBufferedCounter()`, which is `queue.size()` because `currentProcessingCount` = 0 when nothing drains.
- Secondary: `deltaHeap`, the heap used after three `System.gc()` calls minus the baseline before the multiplexer was created (`MemoryMXBean`). It is coarse; expect ±10 MB of noise.
- U2: `scheduled` and `retryInQueue`.
- Output goes to `hbase-client/target/surefire-reports/org.apache.hadoop.hbase.client.TestHTableMultiplexerQueueCap-output.txt`. Read it with `grep MTX-`.
- Not observable here: real RPC draining and Netty buffers (cluster tier only).

**B2e. Procedure.**
1. Run `rsync -a ~/hbase-2.6.7/ $W/hbase-src/`, then write the test file above into `$W/hbase-src/hbase-client/src/test/java/org/apache/hadoop/hbase/client/`.
2. `cd $W/hbase-src && mvn -pl hbase-client -am install -DskipTests -Dhadoop.profile=3.0`
3. `mvn -pl hbase-client test -Dtest=TestHTableMultiplexerQueueCap -Dhadoop.profile=3.0 -Dsurefire.failIfNoSpecifiedTests=false`
4. `grep MTX- hbase-client/target/surefire-reports/*TestHTableMultiplexerQueueCap-output.txt` and fill the B2g table.
5. Repeat step 3 twice more and confirm that `accepted` and `buffered` are identical across runs.
6. Check that no forked surefire JVM is left: `jps | grep -i surefire` should print nothing.

**B2f. Predictions** (M = 200000, V = 1024, s ≈ 1.2–1.6 KiB, s₀ printed).

| N | accepted | rejected | buffered | deltaHeap |
|---|---|---|---|---|
| 1000 | 1000 | 199000 | 1000 | ≈ 1.2–1.6 MB (within GC noise; the count decides) |
| 10000 | 10000 | 190000 | 10000 | ≈ 12–16 MB |
| 50000 | 50000 | 150000 | 50000 | ≈ 60–80 MB |
| `Integer.MAX_VALUE` (control) | 200000 | 0 | 200000 | ≈ 240–320 MB |

- deltaHeap / accepted should be between 0.8·s₀ and 2·s₀ for N ≥ 10000.
- U2: `scheduled` = 20000, `retryInQueue` = 20000, deltaHeap ≈ 24–32 MB. That is about 20× what N = 1000 allows in the queue, which shows bypass path (b) is governed by `hbase.client.max.retries.in.queue`, not by N.

> **A6 (2026-12-08, stage-4 audit; B2f and B3f). Heap per held Put, counted from source, and the noise allowance.**
> Every object an accepted Put keeps reachable (JDK 8, 64-bit, compressed oops and class pointers: 12-byte object header,
> 16-byte array header, 8-byte alignment; the family array `F`, the `RegionInfo` and the `TableName` are shared and not counted):
> `Put` 40 B (attributes, priority, row, ts, durability, familyMap) + row copy `byte[10]` 32 B (`Put(byte[])` copies the row,
> `Put.java:96`) + `TreeMap` familyMap 48 B + one `TreeMap.Entry` 40 B + `ArrayList` 24 B + its `Object[10]` 56 B (first `add`)
> + `KeyValue` 32 B (bytes, offset, length, seqId) + the KeyValue's backing `byte[1056]` 1072 B (8 B lengths + 24 B key
> (2 + 10 + 1 + 1 + 1 + 9) + 1024 B value; `new KeyValue(row, family, qualifier, ts, Put, value)` copies the value, so the caller's
> 1 KiB array is garbage, `Mutation.java:159-160`) + `PutStatus` 24 B + `LinkedBlockingQueue$Node` 24 B = **s = 1,392 B**
> (1.36 KiB, inside the filed 1.2–1.6 KiB). Nothing else on the `put` path keeps a copy: `validateMutation` and the location
> lookup retain nothing, and a refused Put is referenced by nobody.
> A U2 resubmit keeps the Put graph without `PutStatus` and node (1,344 B) + the anonymous `Runnable` 32 B + `Executors$RunnableAdapter`
> 24 B + `ScheduledFutureTask` 64 B = 1,464 B (also inside 1.2–1.6 KiB), plus the delay queue's array (≈ 94 KB at 20,001 tasks)
> and the one queued Put.
> **Unit bands (decisive):** deltaHeap ∈ [accepted × 1,228.8 B − A_u, accepted × 1,638.4 B + A_u] for every U1 value, and
> deltaHeap ∈ [scheduled × 1,228.8 B − A_u, scheduled × 1,638.4 B + A_u] for U2, with **A_u = 4 MiB** (4,194,304 B): the
> multiplexer's own objects (two executors, `AsyncProcess`, request controller, the queue object; < 0.5 MB), static objects of
> classes first loaded inside the window, and the granularity of `MemoryMXBean` used-heap after a Parallel full GC. The filed ratio
> check stays: deltaHeap/accepted ∈ [0.8·s₀, 2·s₀] for N ≥ 10000. At N = 1000 the band is dominated by A_u (the count decides, as
> filed).


**B2g. Readings.**

| Observation | Meaning |
|---|---|
| accepted = buffered = min(N, M) for every N; deltaHeap rises with N and is ≈ 4× bigger for the control than for N = 50000 | Claim confirmed at the check: the queue capacity caps retained Puts, and heap follows. |
| accepted > N for some capped N | Claim refuted: `offer` does not enforce N as traced. |
| accepted = N but deltaHeap at N = 50000 ≈ control | Refused Puts are retained somewhere (claim about memory refuted), unless the test leaked references (see controls). |
| accepted < N | Puts refused below the limit (location lookup, cell-size validation or an exception path). Inspect the log; the run is invalid, not a refutation. |
| Control accepts fewer than M | The workload or instrument is broken; the run is not confirming. |
| U2 scheduled = 20000 ≫ N, with matching deltaHeap | Confirms that the resubmit backlog bypasses N (expected; A3 path b). |
| U2 scheduled ≤ N | The retry backlog is bounded by N after all; A3(b) is wrong and B1's bound is tighter. |

> **A11 (2026-12-08, stage-4 audit; B2g, added rows).** The filed table had no row for "counts capped, heap not explained".
> - Row 1 (confirmed) is read with the A6 bands: every U1 deltaHeap inside its A6 band, the ratio check met for N ≥ 10000, and the
>   control's deltaHeap ≥ 3× the N = 50000 one (the filed "≈ 4×"; 3× is the A6 band floor ratio rounded down).
> - **Added row:** accepted = buffered = min(N, M) for every N, but a deltaHeap outside its A6 band (and not ≈ control) →
>   **Not confirmed**: the cap holds for the count but the retained heap is not what the counted Puts explain; inspect.
> - U2 rows are about bypass path (b) only; they never change the U1 row. U2 scheduled = 20000 with deltaHeap in its A6 band
>   records the bypass (`caps only on some paths (bypass)` is then the effect if U1 is confirmed: N caps the queue; the resubmit
>   backlog is capped by `hbase.client.max.retries.in.queue` instead). U2 scheduled = 20000 with deltaHeap outside its band leaves
>   the bypass size unmeasured (recorded, not a refutation of B1).


**B2h. Controls.**
- The uncapped run (`Integer.MAX_VALUE`) uses the same workload and shows that the workload and the heap instrument do move.
- The baseline heap is taken before each multiplexer is created.
- `release()` shuts down the executors so that earlier parameter runs do not keep their queues alive. Without that, the scheduled worker task would keep its queue reachable from a thread.
- The 1-hour flush period removes any draining, so `buffered` equals the queue size.
- Refused Puts are not referenced by the test.
- One server location means one queue.

### B3. Cluster tier

**B3a. Environment and build.**
- **Host:** one Linux host with ≥ 8 GB RAM, ≥ 15 GB free local disk at `$S4` (for example `/mydata/<user>-s4`, never NFS or shared storage), JDK 8 (or 11) and Maven 3.5+.
- **Build** from a local copy (`rsync -a ~/hbase-2.6.7/ $S4/hbase-src/`):
  - `cd $S4/hbase-src && mvn clean install -DskipTests -Dhadoop.profile=3.0 && mvn package assembly:single -DskipTests -Dhadoop.profile=3.0`
  - Unpack `hbase-assembly/target/hbase-2.6.7-bin.tar.gz` to `$S4/hbase`.
- **Daemons:** pseudo-distributed on the local filesystem, with separate processes `HQuorumPeer`, `HMaster` and `HRegionServer` (one RS). Separate processes let the RS be paused alone.
- **`$S4/hbase/conf/hbase-site.xml`:**
  - `hbase.cluster.distributed`=true
  - `hbase.rootdir`=file://$S4/root
  - `hbase.wal.dir`=file://$S4/wal
  - `hbase.tmp.dir`=$S4/tmp
  - `hbase.zookeeper.property.dataDir`=$S4/zk
  - `hbase.unsafe.stream.capability.enforce`=false
  - `zookeeper.session.timeout` stays at the default 90000. `HQuorumPeer` also uses it as `maxSessionTimeout` (`HQuorumPeer.java:150`), so the RS may be paused for up to ~90 s without its session expiring; the procedure keeps pauses ≤ 45 s.
- **`$S4/hbase/conf/hbase-env.sh`:**
  - `export HBASE_HEAPSIZE=1g`
  - `export HBASE_LOG_DIR=$S4/logs`
  - `export HBASE_PID_DIR=$S4/pids`
  - `export HBASE_MANAGES_ZK=true`
- **`conf/regionservers`:** `localhost`.
- **Ports:** the defaults (2181, 16000, 16010, 16020, 16030) must be free. Check with `ss -ltn`.
- **Client:** the program `MuxLoad` (below), compiled against `$($S4/hbase/bin/hbase classpath)` into `$S4/client`. It runs with `-Xms1g -Xmx1g -XX:+UseG1GC`.
- **Client-side RPC timeout:** the program sets `hbase.rpc.timeout` and `hbase.rpc.write.timeout` to 300000 in its own `Configuration`, so a stalled flush stays blocked through the measurement window (instead of timing out at 60 s and triggering resubmits).

> **A9 (2026-12-08, stage-4 audit; B3a, B3e steps 1, 3.10 and 4).** Node pc99 with the node's built distribution, not a rebuild:
> `cp -a /mydata/jingsong-s4-hbase/hbase-2.6.7 $S4/hbase` (environment.md §4; never `mvn install` from a case copy).
> `$S4` = `/mydata/jingsong-s4-hbase/perRegionServerBufferQueueSize-put-capacity-run1`. `conf/` is copied into `$S4/conf` and its
> `hbase-site.xml` holds exactly the six B3a properties. `hbase-env.sh` is left as shipped; the run script exports
> `HBASE_CONF_DIR=$S4/conf HBASE_LOG_DIR=$S4/logs/hbase HBASE_PID_DIR=$S4/pids HBASE_HEAPSIZE=1g` (same effect).
> `start-hbase.sh` ssh-es to localhost, which fails on these nodes, so the daemons start with `hbase-daemon.sh start zookeeper|master|regionserver`
> and stop with `hbase master stop --shutDownCluster` then `hbase-daemon.sh stop zookeeper`; liveness is read from the pid files
> and `ps -eo user,pid,comm | awk '$3=="java"'` instead of `jps`, and the RS pid for `SIGSTOP` from `$S4/pids/hbase-$USER-regionserver.pid`.
> `JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64`, `jcmd`/`javac`/`java` from it; `hadoop` stays off `PATH`. The client classpath is
> `lib/client-facing-thirdparty/log4j*.jar` + `$(hbase classpath)` + `$S4/client` with `-Dlog4j2.configurationFile=log4j2-client.properties`
> (WARN to stderr), because `hbase classpath` leaves out log4j. All steps are in the harness `run-cluster.sh` (logged with `tee`);
> its exit trap sends `SIGCONT` to a paused RS and stops every daemon and client.
>
> **A7 (2026-12-08; B3a `MuxLoad`, B3h).** After the location-cache warm-up, `MuxLoad` does one plain `Table.put` + `get` of row
> `warm` (not through the multiplexer, so no worker exists before `go`): a freshly connected client has extra in-flight work in its
> first seconds, and the RPC connection to the RS is then open before the RS is paused.
>
> **A8 (2026-12-08; B3a `MuxLoad`, B3d).** `STATUS` and `FINAL` also print, per worker and read by reflection, `queue.size()`
> (`queued`), `currentProcessingCount` (`inflight` = k), `processingList.size()` and `retryInQueue`; every line carries a wall-clock
> stamp. This makes the queue / in-flight split, listed in B3d as not observable, a reading. The program as run is the harness file
> [`MuxLoad.java`](../../../stage4-runtime-verification/jingsong/harness/perRegionServerBufferQueueSize-put-capacity--autonomous/MuxLoad.java); the code above is the filed text (`MuxLoad.filed.java`).


```java
import java.io.File;
import java.lang.management.ManagementFactory;
import java.util.concurrent.ThreadLocalRandom;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.HBaseConfiguration;
import org.apache.hadoop.hbase.TableName;
import org.apache.hadoop.hbase.client.*;
import org.apache.hadoop.hbase.util.Bytes;

public class MuxLoad {
  // args: N M V goFile flushMs(0 = default 100)
  public static void main(String[] a) throws Exception {
    int n = Integer.parseInt(a[0]), m = Integer.parseInt(a[1]), v = Integer.parseInt(a[2]);
    String go = a[3]; long flushMs = Long.parseLong(a[4]);
    Configuration conf = HBaseConfiguration.create();
    conf.setInt("hbase.rpc.timeout", 300000);
    conf.setInt("hbase.rpc.write.timeout", 300000);
    if (flushMs > 0) conf.setLong("hbase.tablemultiplexer.flush.period.ms", flushMs);
    TableName t = TableName.valueOf("mtx");
    byte[] f = Bytes.toBytes("f"), q = Bytes.toBytes("q");
    try (Connection conn = ConnectionFactory.createConnection(conf);
         RegionLocator rl = conn.getRegionLocator(t)) {
      rl.getRegionLocation(Bytes.toBytes("r")); // warm the location cache (one-region table)
      HTableMultiplexer mux = new HTableMultiplexer(conn, conf, n);
      System.out.println("READY pid=" + ManagementFactory.getRuntimeMXBean().getName());
      while (!new File(go).exists()) Thread.sleep(200);
      long acc = 0, rej = 0, t0 = System.nanoTime();
      for (int i = 0; i < m; i++) {
        byte[] val = new byte[v];
        ThreadLocalRandom.current().nextBytes(val);
        Put p = new Put(Bytes.toBytes(String.format("r%09d", i))).addColumn(f, q, val);
        if (mux.put(t, p)) acc++; else rej++;
      }
      System.out.printf("LOADED n=%d m=%d accepted=%d rejected=%d ms=%d s0=%d%n", n, m, acc, rej,
        (System.nanoTime() - t0) / 1000000, new Put(Bytes.toBytes("r000000000"))
          .addColumn(f, q, new byte[v]).heapSize());
      Thread.sleep(5000);
      HTableMultiplexer.HTableMultiplexerStatus s = mux.getHTableMultiplexerStatus();
      System.out.printf("STATUS buffered=%d failed=%d servers=%d%n", s.getTotalBufferedCounter(),
        s.getTotalFailedCounter(), s.getBufferedCounterForEachRegionServer().size());
      System.out.println("MEASURE NOW");
      while (!new File(go + ".done").exists()) Thread.sleep(200);
      Thread.sleep(3000);
      s = mux.getHTableMultiplexerStatus();
      System.out.printf("FINAL buffered=%d failed=%d%n", s.getTotalBufferedCounter(),
        s.getTotalFailedCounter());
    }
    System.exit(0);
  }
}
```

**B3b. Knobs.**
- N (program argument 1; requires restarting the client, no daemon change): 1000, 10000, 50000, and 2147483647 (uncapped control).
- One extra run at N = 10000 with M doubled to 400000 tests independence from M.
- Mode S (stall, main mode): default flush period (flushMs = 0, meaning 100 ms), with the RegionServer paused by `SIGSTOP` during the load. The first flush drains k ≤ N Puts and blocks on the paused server. The queue then fills to N.
- Mode D (no drain, exact reference): flushMs = 600000, RS running. No flush happens inside the window.
- Fixed: M = 200000, V = 1024, client `-Xmx1g`. A one-region table `mtx` with family `f` gives one RS and one worker.

**B3c. Workload.**
- One client thread offers M Puts of 1 KiB through the public `HTableMultiplexer.put(TableName, Put)`, the normal client API.
- The uncapped control retains about M·s ≈ 240–320 MB, which fits in 1 GB.
- The largest capped run in mode S retains at most 2·50000·s ≈ 120–160 MB.
- The load loop takes a few seconds at most; each run's RS pause lasts ≤ 45 s.
- After `SIGCONT`, the stalled batch and later flushes write at most 200 MB (400 MB for the M-doubled run) into the memstore and WAL under `$S4`. `truncate_preserve` between runs keeps disk use small.

**B3d. Observables and instruments.**
- Primary, client heap content, using `jcmd <cpid> GC.class_histogram` (forces a full GC; counts live objects only):
  - instance counts of `org.apache.hadoop.hbase.client.HTableMultiplexer$PutStatus` and `org.apache.hadoop.hbase.client.Put`, and total bytes of `[B`;
  - taken at READY (baseline) and at MEASURE NOW.
- Heap use after that GC: `jcmd <cpid> GC.heap_info`. Record the delta from the baseline.
- `VmRSS` from `/proc/<cpid>/status` (coarse; the heap is pre-sized by `-Xms`).
- The program's `LOADED`/`STATUS`/`FINAL` lines: accepted, rejected, `getTotalBufferedCounter()` (= queue size + in-flight count), failed counter, and the number of servers (expected 1).
- Not observable directly:
  - The split of `buffered` between the queue and `processingList`. In mode S, `buffered` − N = k.
  - Netty outbound bytes of the stalled RPC (off-heap or `ByteBuf`; optionally `-XX:NativeMemoryTracking=summary` and `jcmd VM.native_memory summary` as a rough look).

**B3e. Procedure.**
1. Prepare:
   - Run `mkdir -p $S4/{root,wal,tmp,zk,logs,pids,client}`, then build and configure as in B3a.
   - `$S4/hbase/bin/start-hbase.sh`
   - `jps` must show `HQuorumPeer`, `HMaster` and `HRegionServer`.
   - `echo "create 'mtx','f'" | $S4/hbase/bin/hbase shell -n`
2. Compile the client: `javac -cp "$($S4/hbase/bin/hbase classpath)" -d $S4/client MuxLoad.java`.
3. For each run (N, M, mode) in the order: D/1000, D/10000, D/50000, D/2147483647, S/1000, S/10000, S/50000, S/2147483647, S/10000 with M = 400000:
   1. Truncate the table: `echo "truncate_preserve 'mtx'" | $S4/hbase/bin/hbase shell -n`. Then `rm -f $S4/go $S4/go.done`.
   2. Start the client: `java -Xms1g -Xmx1g -XX:+UseG1GC -cp "$($S4/hbase/bin/hbase classpath):$S4/client" MuxLoad $N $M 1024 $S4/go $FLUSH > $S4/client-$MODE-$N-$M.log 2>&1 &`. `FLUSH` is 600000 for D and 0 for S.
   3. Wait for `READY`, then take `CPID` from the log.
   4. Baseline: run `jcmd $CPID GC.class_histogram > $S4/h-pre-$MODE-$N-$M.txt` and `jcmd $CPID GC.heap_info >> $S4/h-pre-...`.
   5. Mode S only: get `RSPID=$(jps | awk '/HRegionServer/{print $1}')` and run `kill -STOP $RSPID`. Note the time; the RS must be continued within 45 s. Run every S-mode run in a shell with `trap 'kill -CONT $RSPID' EXIT`.
   6. Run `touch $S4/go` and wait for `MEASURE NOW` in the log (expected < 15 s).
   7. Measure: `jcmd $CPID GC.class_histogram | grep -E 'HTableMultiplexer\$PutStatus|client\.Put$|\[B$'`, `jcmd $CPID GC.heap_info`, and `grep VmRSS /proc/$CPID/status`. Save all into `$S4/h-post-...`.
   8. Mode S only: `kill -CONT $RSPID`.
   9. Run `touch $S4/go.done` and wait for the client to exit. Record the `FINAL` line: in S mode, `buffered` should fall toward 0 as flushes resume.
   10. Check that `jps` still shows `HRegionServer` with the same pid. Also check that the RS is listed as live (`echo status | hbase shell -n`). If it died (session expired), the run is invalid: restart HBase with `stop-hbase.sh`/`start-hbase.sh`, recreate the table and redo the run.
4. Finish:
   - `$S4/hbase/bin/stop-hbase.sh`, then `jps`: no `HMaster`, `HRegionServer`, `HQuorumPeer` or `MuxLoad` may remain. Kill any leftover by pid.
   - `rm -rf $S4/root $S4/wal $S4/tmp $S4/zk`. Keep logs and `h-*` files for the results.

> **A10 (2026-12-08, stage-4 audit; B3e steps 4 and 7).** Both the baseline and the measurement are taken as
> `jcmd GC.run_finalization`, `jcmd GC.run` twice, `GC.class_histogram`, `GC.heap_info`, `VmRSS`, and `VM.native_memory summary`
> (the client runs with `-XX:NativeMemoryTracking=summary`; NMT is an informational reading of the Netty direct buffers, no band).
> The baseline is taken 3 s after `READY`. In mode S a watchdog sends `SIGCONT` 40 s after `SIGSTOP` if the script has not, so
> no pause exceeds 45 s. "heap Δ" = `GC.heap_info` used (post) − used (baseline).


**B3f. Predictions** (M = 200000 unless stated, V = 1024; ΔPutStatus = live `PutStatus` at MEASURE NOW minus baseline (baseline ≈ 0); heap Δ ≈ ΔPutStatus × s, s ≈ 1.2–1.6 KiB).

| Mode / N | accepted | live PutStatus | STATUS buffered | heap Δ |
|---|---|---|---|---|
| D / 1000 | 1000 exactly | 1000 | 1000 | ≈ 1.2–1.6 MB (noise-level; count decides) |
| D / 10000 | 10000 | 10000 | 10000 | ≈ 12–16 MB |
| D / 50000 | 50000 | 50000 | 50000 | ≈ 60–80 MB |
| D / 2147483647 (control) | 200000 | 200000 | 200000 | ≈ 240–320 MB |
| S / 1000 | N + k, in [1000, 2000] | = accepted | = accepted | ≈ 1.2–3.2 MB |
| S / 10000 | [10000, 20000] | = accepted | = accepted | ≈ 12–32 MB |
| S / 50000 | [50000, 100000] | = accepted | = accepted | ≈ 60–160 MB |
| S / 2147483647 (control) | 200000 | 200000 | 200000 | ≈ 240–320 MB |
| S / 10000, M = 400000 | same range as S/10000 (does not double) | = accepted | = accepted | same as S/10000 within noise |

- Live `Put` count ≈ live `PutStatus` count (± a handful).
- Failed counter is 0 at MEASURE NOW.
- Accepted + rejected = M.
- Servers = 1.

> **A6 (continued, 2026-12-08; B3f bands).** With s from A6 and ΔPutStatus = live `PutStatus` (post − baseline):
> **heap Δ ∈ [ΔPutStatus × 1,228.8 B − A_c, ΔPutStatus × 1,638.4 B + k × 512 B + A_c]**, with k = `inflight` from A8 (0 in mode D)
> and **A_c = 8 MiB** (8,388,608 B). The k × 512 B term is the in-flight batch's extra heap objects per action, counted from
> source: `Action` 40 B, the request's `ClientProtos.Action` + `MutationProto` + row `ByteString` wrapper ≈ 130 B
> (`RequestConverter.buildNoDataRegionActions`; cells go to the cell block, not the protobuf), slots in `processingList` (never
> shrunk), `retainedActions`, the `MultiAction` list, the `results` array and the cell list ≤ 30 B; 512 B is ≈ 2.5× that sum. The
> serialized cell block itself is a pooled Netty **direct** buffer (`NettyRpcDuplexHandler.java:75`, `ctx.alloc()`), off-heap, so it
> is not in heap Δ (NMT shows it). A_c covers the client's own live objects that change between the two readings (ZooKeeper and
> RPC connection state, the multiplexer's executors and `AsyncProcess`, Netty pool bookkeeping, logging) and the granularity of
> `GC.heap_info` (1 KB). Live `Put` and `KeyValue` counts (post − baseline) = ΔPutStatus ± 10 ("a handful"). In mode S,
> k = `inflight` ≤ N and `queued` ≤ N; in mode D, `inflight` = 0 and `queued` = N (control: 200,000).


**B3g. Readings.**

| Observation | Meaning |
|---|---|
| D: accepted = live PutStatus = N; S: N ≤ accepted ≤ 2N; heap Δ grows with N and is flat when M doubles; control retains all M | Claim confirmed: N caps the client heap the multiplexer holds per server (with the 2N in-flight allowance). |
| Accepted or live PutStatus > N in D, or > 2N in S | Claim refuted: the queue capacity does not bound retention as traced. |
| S/10000 at M = 400000 retains ≈ 2× the M = 200000 run | Claim refuted: usage follows offered volume, not N. |
| Live `Put` count ≫ live PutStatus at capped N | Refused Puts are retained elsewhere (or by the program, which would be a bug). The memory claim is refuted only if the program provably drops them. |
| S: failed counter > 0 or buffered back near 0 at MEASURE NOW | The stall did not hold (RPC failed fast and resubmits started). The run is invalid for the 2N bound; redo it with the RS paused before `go`. |
| Control accepts < M, or its heap Δ is not well above S/50000 | Workload or instrument not working; not confirming. |
| RS gone after `SIGCONT` | Run invalid (ZK session expired); redo with a shorter pause. |

> **A11 (continued, 2026-12-08; B3g).** Row 1 (confirmed) is read with the A6 bands: every run's heap Δ inside its band, the
> control's heap Δ ≥ 2× the S/50000 one in each mode ("well above"), and the S/10000 M = 400000 run's accepted, ΔPutStatus and
> heap Δ inside the S/10000 ranges (flat when M doubles).
> - **Added row:** the counts hold as in row 1 but a heap Δ outside its A6 band → **Not confirmed** (the retained heap is not what
>   the counted Puts explain; inspect).
> - **Added row:** mode D holds (exact N) but a mode-S run is invalid twice (failed counter > 0, RS lost) → the S part is not settled;
>   the tier is **Not confirmed**, not refuted.


**B3h. Controls.**
- The uncapped control uses the same program and workload and shows that the workload moves heap and that the histogram sees it.
- The M-doubled run separates "capped by N" from "proportional to M".
- Mode D removes draining (exact N). Mode S shows the realistic stall with the bounded overshoot.
- The baseline histogram is taken in the same JVM before the load.
- A one-region table and one RS give a single worker (`servers=1`).
- The location cache is warmed before the RS is paused, so no meta lookup fails during the stall (a failed lookup would make `put` return `false` below N; the readings would show accepted < N).
- The program keeps no reference to refused Puts.
- The class histogram forces a full GC, so only live objects are counted.

**B4. Risks and cleanup.**
- **Disk:** at most ~0.5 GB of WAL/HFiles per run under `$S4`; `truncate_preserve` runs between runs and `$S4` data directories are deleted at the end. Do not use shared storage; build only in the copies under `$W`/`$S4`.
- **Memory:** the daemons use 1 GB of heap each (3 GB total) plus 1 GB for the client; the unit tier uses ≤ 2.2 GB.
- **Ports:** 2181 and 16000–16030 must be free before start.
- **Paused RegionServer:** always `SIGCONT` it (trap on exit) within 45 s. If its ZK session expires, it aborts on resume; then restart the cluster.
- **Leftover processes:** at the end `jps` must show no `HMaster`, `HRegionServer`, `HQuorumPeer`, `MuxLoad` or surefire fork. Use `stop-hbase.sh`, then `kill <pid>` for anything left.
- **No change outside the host;** no HDFS and no Kerberos.

## C. Sources read

- `~/writeup-hbase/playbook-autonomous.md`
- `~/writeup-hbase/_TEMPLATE-autonomous.md`
- `hbase-client/src/main/java/org/apache/hadoop/hbase/client/HTableMultiplexer.java` (whole file)
- `hbase-client/src/main/java/org/apache/hadoop/hbase/HRegionLocation.java` (`equals`, `hashCode`, `compareTo`, constructors)
- `hbase-client/src/main/java/org/apache/hadoop/hbase/client/HTable.java` (`getDefaultExecutor`, `getMaxKeyValueSize`)
- `hbase-client/src/main/java/org/apache/hadoop/hbase/client/ConnectionUtils.java` (`validateMutation`, `getPauseTime`)
- `hbase-client/src/main/java/org/apache/hadoop/hbase/client/ConnectionConfiguration.java` (`MAX_KEYVALUE_SIZE_*`)
- `hbase-client/src/main/java/org/apache/hadoop/hbase/client/AsyncProcess.java` (constructors)
- `hbase-client/src/main/java/org/apache/hadoop/hbase/client/RpcRetryingCallerFactory.java` (`instantiate`)
- `hbase-client/src/main/java/org/apache/hadoop/hbase/client/ClusterConnection.java` (`getRegionLocation`)
- `hbase-client/src/main/java/org/apache/hadoop/hbase/client/ConnectionImplementation.java` (`getRegionLocation`)
- `hbase-common/src/main/java/org/apache/hadoop/hbase/HConstants.java` (`RETRY_BACKOFF`, `HBASE_CLIENT_RETRIES_NUMBER`)
- `hbase-common/src/main/resources/hbase-default.xml` (`hbase.client.keyvalue.maxsize`, `zookeeper.session.timeout`, `hbase.rpc.timeout`, `hbase.client.operation.timeout`)
- `hbase-zookeeper/src/main/java/org/apache/hadoop/hbase/zookeeper/HQuorumPeer.java` (`maxSessionTimeout`, via grep)
- `hbase-shell/src/main/ruby/hbase/admin.rb` (`truncate`, `truncate_preserve`)
- `hbase-client/src/test/java/org/apache/hadoop/hbase/client/TestHTableMultiplexerViaMocks.java`
- `hbase-server/src/test/java/org/apache/hadoop/hbase/client/TestHTableMultiplexer.java`
- `hbase-server/src/test/java/org/apache/hadoop/hbase/client/TestHTableMultiplexerFlushCache.java`
- `hbase-client/pom.xml` (test dependencies), `pom.xml` (`surefire.Xmx`, `argLine`), `conf/hbase-site.xml`
- https://docs.oracle.com/javase/8/docs/api/java/util/concurrent/LinkedBlockingQueue.html

## D. Stage-4 feedback

**2026-12-08, stage 4 run 1 (node `pc99`), results:
[`../../../stage4-runtime-verification/jingsong/results/perRegionServerBufferQueueSize-put-capacity--autonomous.md`](../../../stage4-runtime-verification/jingsong/results/perRegionServerBufferQueueSize-put-capacity--autonomous.md).**

- **Unit tier (B2): Confirmed — caps only on some paths (bypass)** (B2g row 1 with A11, and the U2 bypass row). In all three
  repetitions accepted = buffered = queued = min(N, 200000) for N = 1000, 10000, 50000 and the uncapped control; refused = M − N
  (`offer` returned `false`); deltaHeap 0.49 MB, 13.9 MB, 70.1 MB and 281.3 MB (1,386–1,407 B per accepted Put against 1,392 B
  counted in A6). U2: 20,000 resubmits held (≈ 1,475 B each, 29.5 MB) at N = 1000, capped by `hbase.client.max.retries.in.queue`,
  not by N (bypass path b).
- **Cluster tier (B3): Confirmed — caps** (B3g row 1 with A11). Mode D: accepted = live `PutStatus` = N exactly (control 200,000);
  mode S (RS paused 7.1–8.3 s): accepted = N + k with k = 1000, 1202, 2150 (≤ N; S/1000 reached exactly 2N); the M = 400000 run
  held 11,374 Puts and 16.4 MB against 11,202 and 16.1 MB at M = 200000. Heap Δ 1.4–281.9 MB, 1,409–1,546 B per held Put, every
  run inside its A6 band; failed = 0, one server, RS alive.
- **Effect: caps** (count cap per RegionServer; with a recorded bypass, the resubmit backlog). **Outcome class: true positive**
  (estimate positive).
- **Runbook defect 1 (A12):** the unit tier's first attempt read deltaHeap ≈ −6.5 MB at N = 1000 (first-parameter baseline
  inflated by ≈ 8–9 MB of start-up objects); fixed with a `@BeforeAll` warm-up, bands unchanged, tier restarted. Read strictly
  (attempt 1 counts), the unit tier would be Not confirmed and the class undetermined: owner call in the results file §8.
- **For stage 3:** the design ran as written apart from the environment amendments (A1, A9: no `install`, daemons via
  `hbase-daemon.sh`), the Mockito mock (A2: it would have kept every `getRegionLocation` call reachable) and the heap bands
  (A6: per-Put size and noise allowance counted from source). The trace (A3 steps 1–6) held at every point it was tested.

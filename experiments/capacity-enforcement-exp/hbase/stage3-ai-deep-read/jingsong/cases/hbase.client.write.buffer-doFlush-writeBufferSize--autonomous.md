# hbase.client.write.buffer — verification solution  <!-- file: cases/hbase.client.write.buffer-doFlush-writeBufferSize--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | [`BufferedMutatorImpl.java:114`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-client/src/main/java/org/apache/hadoop/hbase/client/BufferedMutatorImpl.java#L114) (the conditional `params.getWriteBufferSize() != UNSET ? … : tableConf.getWriteBufferSize()` in the constructor `BufferedMutatorImpl`, which only *selects* the limit). The main enforcement point, used for the file name, is the `if` in `doFlush`: [`BufferedMutatorImpl.java:292-295`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-client/src/main/java/org/apache/hadoop/hbase/client/BufferedMutatorImpl.java#L292-L295), limit-side operand `writeBufferSize`. |
| Pinned source | `rel/2.6.7` |
| Session / date | autonomous agent, 2026-12-07 |
| Estimate | `positive` — for one writer thread calling `mutate(Mutation)`, every `mutate` returns only after a synchronous flush has brought the client-side buffer (estimated heap of queued, unsent mutations) to `<= hbase.client.write.buffer`, so the client heap held by buffered mutations is bounded by the limit plus one mutation; overshoot is possible only via one large `mutate(List)` or concurrent writer threads. |
| Ground | — |

> File-name parts: `[constraint]` = `hbase.client.write.buffer`; `[function]` = `doFlush` (main
> enforcement point, chosen over the given constructor `BufferedMutatorImpl`, whose line 114 is a
> selection between two sources of the limit, not a check against usage); `[operand]` =
> `writeBufferSize` (as written at `BufferedMutatorImpl.java:293`).

## A. Constraint trace

**A1. The constraint.**
- Name: `hbase.client.write.buffer` (configuration key).
- First declared: [`ConnectionConfiguration.java:40`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-client/src/main/java/org/apache/hadoop/hbase/client/ConnectionConfiguration.java#L40)
  (`WRITE_BUFFER_SIZE_KEY = "hbase.client.write.buffer"`), Java default `WRITE_BUFFER_SIZE_DEFAULT = 2097152`
  at `ConnectionConfiguration.java:41`; `hbase-default.xml` entry at
  `hbase-common/src/main/resources/hbase-default.xml:496-505`, value `2097152`. The two agree (2 MiB), so
  whichever wins the effective default is 2,097,152 bytes (the `hbase-default.xml` value is what
  `conf.getLong` returns when the client loads `HBaseConfiguration`; the Java constant applies only if
  the resource is absent).
- Unit: bytes, measured as the sum of `Mutation.heapSize()` estimates (`Mutation.java:443-467`), not
  serialized size.
- Read: `ConnectionConfiguration.<init>` at `ConnectionConfiguration.java:119`
  (`conf.getLong(WRITE_BUFFER_SIZE_KEY, WRITE_BUFFER_SIZE_DEFAULT)`), constructed once per connection at
  `ConnectionImplementation.java:319`. `ConnectionImplementation.getBufferedMutator(params)` copies it into
  the params when the params leave it `UNSET` (`ConnectionImplementation.java:508-509`); the constructor
  then takes the params value at line 114 (the `tableConf` fallback at line 116 is used only when a
  `BufferedMutatorImpl` is constructed directly with unset params, e.g. in tests).
- Other source of the same limit: `BufferedMutatorParams.writeBufferSize(long)`
  (`BufferedMutatorParams.java:129`, sentinel `UNSET = -1` at `BufferedMutatorParams.java:35`) — a
  per-mutator override that wins over the key. The async client reads the same key through
  `AsyncConnectionConfiguration.java:112` for `AsyncBufferedMutator` (not this code path).
- How set: client-side `hbase-site.xml` on the client classpath, `Configuration.setLong` before
  `ConnectionFactory.createConnection`, or `-D hbase.client.write.buffer=<bytes>` for tools run through
  `ToolRunner`; per-mutator via `BufferedMutatorParams`. Takes effect for connections created after the
  change; no daemon restart is involved (it is a client setting; `update_config` does not apply). Which
  process reads it: any JVM that opens a `Connection` and uses `BufferedMutator` — applications, MapReduce
  `TableOutputFormat` (`hbase-mapreduce/.../mapreduce/TableOutputFormat.java:131`), and daemons that use
  the client internally (`hbase-server/.../SharedConnection.java`, `DisableTableProcedure.java`).
- No validation: `0` or a negative value makes every `mutate` flush (the `<=` test fails as soon as one
  mutation is queued).

**A2. What it caps.** Client-process heap held by mutations that have been handed to
`BufferedMutator.mutate` and not yet taken for sending. The compared quantity is
`currentWriteBufferSize` (`BufferedMutatorImpl.java:76`), an `AtomicLong` that is increased by the
summed `Mutation.heapSize()` of each accepted batch (`BufferedMutatorImpl.java:197,204`) and decreased by
each mutation's `heapSize()` as the `AsyncProcess` iterator polls it out of `writeAsyncBuffer`
(`BufferedMutatorImpl.java:477`), re-increased if a polled mutation is put back
(`BufferedMutatorImpl.java:439-446`).

**A3. Mechanism.**
1. `mutate(List)` (`BufferedMutatorImpl.java:189-208`): validates each mutation against
   `hbase.client.keyvalue.maxsize` (line 196), sums `heapSize()` (197), **adds the whole batch first**
   (`currentWriteBufferSize.addAndGet`, line 204; `writeAsyncBuffer.addAll`, 205), then calls
   `doFlush(false)` (207). `mutate(Mutation)` wraps a singleton list (185).
2. `doFlush(false)` loops; the check is
   [`BufferedMutatorImpl.java:292-295`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-client/src/main/java/org/apache/hadoop/hbase/client/BufferedMutatorImpl.java#L292-L295):
   `!flushAll && currentWriteBufferSize.get() <= writeBufferSize && (maxMutations == UNSET || size() < maxMutations)`.
   - True (at or under the limit, and under the optional mutation-count limit): `break` — `mutate` returns
     with the mutations still buffered (297).
   - False (over the limit): create a `QueueRowAccess` that claims all currently undealt mutations
     (`undealtMutationCount.getAndSet(0)`, line 436); if it is empty, another thread holds them and the
     loop breaks (301-303); otherwise `ap.submit(createTask(access))` with
     `SubmittedRows.AT_LEAST_ONE` (305, 263). `AsyncProcess.submit(task, true)`
     (`AsyncProcess.java:228-304`) polls rows through the iterator and asks the `SimpleRequestController`
     checker for each: at most `hbase.client.max.perrequest.rows` = 2048 rows per server per request
     (`SimpleRequestController.java:71-75`, returns `SKIP`), at most `hbase.client.max.perrequest.heapsize`
     = 4 MiB per server (`SimpleRequestController.java:60-66`, `SKIP`), and at most
     `hbase.client.max.submit.heapsize` = 4 MiB per submit (`SimpleRequestController.java:80-85, 317-345`,
     `END` once reached). Rows not taken are put back at the tail and re-counted (439-446, 448-455).
   - The calling thread then blocks in `asf.waitUntilDone()` (309) and re-tests the condition. So one
     loop iteration removes a chunk `C = min(2048, ceil(4194304/h)) * h` (one region server, uniform
     mutation heap size `h`) and the loop ends as soon as the buffer is `<= writeBufferSize`.
3. Result for one writer calling `mutate(Mutation)`: before the call the buffer is `<= L`; inside the
   call it peaks at `<= L + h`; at return it is `<= L` again. If `L < C`, a flush drains everything
   (sawtooth 0..L+h); if `L >= C`, the buffer hovers in `(L - C, L]` after the first fill. Mutations taken
   for sending are no longer counted but stay reachable until `waitUntilDone` returns; because the caller
   is blocked meanwhile, they come out of the counted buffer, so total held stays `<= L + h` for one
   thread.
4. Other triggers that flush earlier (they only lower usage): `hbase.client.write.buffer.maxmutations`
   (`ConnectionConfiguration.java:50-52`, default `-1` = off), the periodic flush timer
   `hbase.client.write.buffer.periodicflush.timeout.ms` (default 0 = off,
   `ConnectionConfiguration.java:42-47`; `BufferedMutatorImpl.java:217-232`), explicit `flush()` and
   `close()` (`doFlush(true)`, lines 244, 280).
5. Bypasses and overshoot:
   - A single `mutate(List)` adds the entire list before any check (204-207): peak = buffer + whole list,
     unbounded by `L`.
   - Concurrent writer threads: each adds before flushing; a thread that finds the undealt count already
     claimed breaks out (301-303) and returns with the buffer possibly above `L`; and each flushing
     thread holds its in-flight chunk (not counted) while blocked. Rough bound: `L + T*(batch) + T*C`
     for `T` threads.
   - `heapSize()` is an estimate (`Mutation.java:443-467`; `ClassSize` constants), not measured retained
     size.
   - A custom implementation via `hbase.client.bufferedmutator.classname`
     (`BufferedMutator.java:71`; `ConnectionImplementation.java:350, 527-536`) replaces this class.
   - `Table.put` (`HTable`) does not use this buffer at all in 2.x.

**A4. Other consumers.** Client heap is also used by the `htable-pool` executor threads
(`HTable.getDefaultExecutor`, `HTable.java:135-153`, unbounded thread count), the `AsyncProcess` request
objects (`MultiAction`, `Action`) and RPC serialization buffers (cell blocks, Netty buffers) for the
in-flight chunk, region-location cache, and failed actions carried in
`RetriesExhaustedWithDetailsException` (`BufferedMutatorImpl.java:310-322`). Server side, the
`hbase-default.xml` description (lines 499-504) says the server "instantiates the passed write buffer",
but each multi RPC is already split to <= 4 MiB / 2048 rows per server by `SimpleRequestController`, so
server request memory is governed by those keys, not by this one. The async client
(`AsyncBufferedMutatorImpl`) has its own buffer reading the same key (`AsyncBufferedMutatorBuilderImpl.java:48`).

**A5. Evidence beyond the source.** In-tree tests only: `hbase-client/src/test/java/org/apache/hadoop/hbase/client/TestAsyncProcess.java`
(e.g. lines 1923-1960 assert `getCurrentWriteBufferSize()` equals `p1.heapSize()` while under the limit
and 0 after flush), `hbase-server/src/test/java/org/apache/hadoop/hbase/client/TestBufferedMutator.java`
(small buffers, single and multi-thread). The key's description in `hbase-default.xml:499-504`. No
external documentation or JIRA relied on.

## B. Verification solution

**B1. Claim under test.** With one writer thread calling `BufferedMutator.mutate(Put)` repeatedly, the
client-side buffer obtained from `Connection.getBufferedMutator(TableName)` never holds more than
`hbase.client.write.buffer + h` bytes (estimated) at any time and `<= hbase.client.write.buffer` whenever
`mutate` returns, and the client JVM's live heap attributable to buffered mutations follows that
limit (plateaus near `L` for any total written), while with `L` above the total written it grows with
the data written. The claim is wrong if the buffer or the live heap of buffered `Put`s exceeds `L + h`
(times the heap-estimate ratio) in a single-thread run, or does not change with `L`.

### B2. Unit tier

**B2a. Environment and build.** Linux host, JDK 8, Maven >= 3.5. Copy the tree to local disk first
(`rsync -a ~/hbase-2.6.7/ $WORK/hbase-src/`, `$WORK` on local disk with >= 15 GiB free) and build there:
```
cd $WORK/hbase-src
mvn -pl hbase-server -am install -DskipTests -Dhadoop.profile=3.0
```
Test source: `$WORK/hbase-src/hbase-server/src/test/java/org/apache/hadoop/hbase/client/TestWriteBufferCapProbe.java`
(package `org.apache.hadoop.hbase.client` so it can call the package-private
`BufferedMutatorImpl.getCurrentWriteBufferSize()`, `BufferedMutatorImpl.java:411-413`). Runs a
`HBaseTestingUtility` mini cluster (1 RS) inside the surefire JVM; default surefire heap is enough
(~20 MiB data per case).

> **A1 (2026-12-07, stage-4 audit; runbook, B2a).** No `mvn install` (stage-4 rule: never install from a case copy into
> the shared `~/.m2`; the node's `~/.m2` already holds every `2.6.7` module and test-jar from the base build,
> environment.md §3). The tree is the per-case copy made by `copy-source.sh pc75:$R/src` with
> `R=/mydata/jingsong-s4-hbase/hbase.client.write.buffer-doFlush-writeBufferSize-run1` (local disk), JDK 8
> (`JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64`), Maven 3.6.3 online, `hadoop` off `PATH`. Surefire JVM options
> come from the root pom's `hbase-surefire.argLine` (`-Xmx${surefire.Xmx}` = 2200m, `-Xms1000m`, no GC flag, so
> Parallel GC on JDK 8); the test prints them (A2). The class is `MediumTests`, so it runs in surefire's
> `secondPartTestsExecution`; the run reads surefire's `Tests run / Failures / Errors` counts, not Maven's exit code.

**B2b. Knobs.** Five cases, each a fresh `Connection` (the key is read at connection creation):
| Case | `hbase.client.write.buffer` (set on a `Configuration` copy) | `BufferedMutatorParams.writeBufferSize` | Why |
|---|---|---|---|
| U1 | 65536 (64 KiB) | unset | `L < C`: full-drain sawtooth, many flushes |
| U2 | 524288 (512 KiB) | unset | `L < C` |
| U3 | unset (default 2097152) | unset | the default |
| U4 | 8388608 (8 MiB) | unset | `L > C`: partial drains, buffer hovers below `L` |
| U5 | 8388608 | 65536 | params override at line 114 wins: should behave as U1 |
| U6 | 65536 | unset; one `mutate(List)` of 4096 puts | overshoot path (bypass) |

**B2c. Workload.** Table `wbcap`, family `f`, qualifier `q`, one region. `N = 20000` single-row puts,
row key `"row%08d"` (11 bytes), value a fixed 1024-byte random array. Each put has estimated heap
`h` (printed by the test; about 1.3–1.5 KiB by `Mutation.heapSize()`), so total ≈ `20000*h` ≈ 26–29 MiB,
which exceeds every `L` (largest 8 MiB) at least 3×, so the limit is crossed many times. With
`h ≈ 1.4 KiB`, `ceil(4194304/h) ≈ 2900 > 2048`, so `C = 2048*h ≈ 2.8 MiB`: U1–U3 have `L < C`, U4 has
`L > C`. U6: 4096 puts in one list ≈ `4096*h` ≈ 5.6 MiB, 85× its 64 KiB limit.

**B2d. Observables and instruments.** The usage-side operand `currentWriteBufferSize` via
`getCurrentWriteBufferSize()`:
(a) read in the writer thread right after every `mutate` returns → `maxAfter`, `minAfterFill` (minimum
after the first drop), `flushes` (number of drops from one reading to the next);
(b) a sampler thread polling it every 50 µs (`LockSupport.parkNanos(50_000)`) → `sampledPeak` (may miss
short peaks, so it is a lower bound of the true peak);
(c) `getWriteBufferSize()` → the effective `L`;
(d) `UTIL.countRows(TABLE)` after `close()` → all `N` rows delivered.
Not observable directly: real retained bytes (B3 does that); the exact instant of the in-call peak.

**B2e. Procedure.**
1. Create the test file:
```java
package org.apache.hadoop.hbase.client;

import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.ArrayList;
import java.util.List;
import java.util.Random;
import java.util.concurrent.atomic.AtomicLong;
import java.util.concurrent.locks.LockSupport;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.HBaseTestingUtility;
import org.apache.hadoop.hbase.TableName;
import org.apache.hadoop.hbase.testclassification.ClientTests;
import org.apache.hadoop.hbase.testclassification.MediumTests;
import org.apache.hadoop.hbase.util.Bytes;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

@Tag(MediumTests.TAG)
@Tag(ClientTests.TAG)
public class TestWriteBufferCapProbe {
  private static final HBaseTestingUtility UTIL = new HBaseTestingUtility();
  private static final TableName T = TableName.valueOf("wbcap");
  private static final byte[] CF = Bytes.toBytes("f");
  private static final byte[] CQ = Bytes.toBytes("q");
  private static final byte[] VALUE = new byte[1024];
  private static final int N = 20000;

  @BeforeAll public static void up() throws Exception {
    UTIL.startMiniCluster(1); new Random(42).nextBytes(VALUE);
  }
  @AfterAll public static void down() throws Exception { UTIL.shutdownMiniCluster(); }
  @BeforeEach public void mk() throws Exception { UTIL.createTable(T, CF); }
  @AfterEach public void rm() throws Exception { UTIL.deleteTable(T); }

  private static Put put(int i) {
    return new Put(Bytes.toBytes(String.format("row%08d", i))).addColumn(CF, CQ, VALUE);
  }

  private void run(String label, Long key, Long param, boolean oneList) throws Exception {
    Configuration c = new Configuration(UTIL.getConfiguration());
    if (key != null) c.setLong(ConnectionConfiguration.WRITE_BUFFER_SIZE_KEY, key);
    try (Connection conn = ConnectionFactory.createConnection(c)) {
      BufferedMutatorParams p = new BufferedMutatorParams(T);
      if (param != null) p.writeBufferSize(param);
      BufferedMutatorImpl m = (BufferedMutatorImpl) conn.getBufferedMutator(p);
      long L = m.getWriteBufferSize();
      long h = put(0).heapSize();
      AtomicLong peak = new AtomicLong();
      Thread s = new Thread(() -> {
        while (!Thread.currentThread().isInterrupted()) {
          long v = m.getCurrentWriteBufferSize();
          if (v > peak.get()) peak.set(v);
          LockSupport.parkNanos(50_000);
        }
      });
      s.setDaemon(true); s.start();
      long maxAfter = 0, minAfterFill = Long.MAX_VALUE, prev = 0; int flushes = 0;
      int n = oneList ? 4096 : N;
      if (oneList) {
        List<Mutation> l = new ArrayList<>();
        for (int i = 0; i < n; i++) l.add(put(i));
        m.mutate(l);
        maxAfter = m.getCurrentWriteBufferSize();
      } else {
        for (int i = 0; i < n; i++) {
          m.mutate(put(i));
          long cur = m.getCurrentWriteBufferSize();
          if (cur < prev) flushes++;
          if (cur > maxAfter) maxAfter = cur;
          if (flushes > 0 && cur < minAfterFill) minAfterFill = cur;
          prev = cur;
        }
      }
      s.interrupt(); s.join();
      m.close();
      System.out.printf("WBCAP %s L=%d h=%d n=%d total=%d maxAfter=%d minAfterFill=%d flushes=%d"
        + " sampledPeak=%d rows=%d%n", label, L, h, n, n * h, maxAfter,
        minAfterFill == Long.MAX_VALUE ? -1 : minAfterFill, flushes, peak.get(), UTIL.countRows(T));
      assertEquals(n, UTIL.countRows(T));
    }
  }

  @Test public void u1() throws Exception { run("U1", 65536L, null, false); }
  @Test public void u2() throws Exception { run("U2", 524288L, null, false); }
  @Test public void u3() throws Exception { run("U3", null, null, false); }
  @Test public void u4() throws Exception { run("U4", 8388608L, null, false); }
  @Test public void u5() throws Exception { run("U5", 8388608L, 65536L, false); }
  @Test public void u6() throws Exception { run("U6", 65536L, null, true); }
}
```
2. Run: `cd $WORK/hbase-src && mvn -pl hbase-server test -Dtest=TestWriteBufferCapProbe -Dhadoop.profile=3.0`
3. Collect: `grep -h '^WBCAP' hbase-server/target/surefire-reports/*TestWriteBufferCapProbe*-output.txt`
   (or the console). Fill the readings table from the six lines. Run the whole class 3 times to check the
   sampler numbers are stable.

> **A2 (2026-12-07, stage-4 audit; runbook, B2e).** (a) The test file is the text above plus one line in `up()` that prints
> `WBCAP-JVM maxMemory=… gc=… args=…` (max heap, GC names, JVM input arguments); nothing else changes
> (harness `TestWriteBufferCapProbe.java`, diff against the filed text in `TestWriteBufferCapProbe.diff`).
> (b) Step 2 is run as `cd $R/src && mvn -B -pl hbase-server test -Dtest=TestWriteBufferCapProbe -Dhadoop.profile=3.0
> -DfailIfNoTests=false -Dsurefire.failIfNoSpecifiedTests=false`, three times (step 3's "3 times"), by
> `harness/unit-run.sh`; after each run the `-output.txt` and the surefire XML/TXT reports are copied to
> `$R/unit/run<i>/` before the next run overwrites them. (c) Every one of the three runs is read against B2f/B2g
> (A3, A4); a run whose surefire counts are not `Tests run: 6, Failures: 0, Errors: 0` is invalid.

**B2f. Predictions.** Let `rpf = floor(L/h) + 1` (puts per fill) and `C = min(2048, ceil(4194304/h))*h`.
| Case | `L` printed | `maxAfter` | `minAfterFill` | `flushes` | `sampledPeak` | rows |
|---|---|---|---|---|---|---|
| U1 | 65536 | in `(L-h, L]` | 0 | `floor(N/rpf)` ± 1 (≈ 430 at h=1.4 KiB) | `<= L + h` | 20000 |
| U2 | 524288 | in `(L-h, L]` | 0 | `floor(N/rpf)` ± 1 (≈ 53) | `<= L + h` | 20000 |
| U3 | 2097152 | in `(L-h, L]` | 0 | `floor(N/rpf)` ± 1 (≈ 13) | `<= L + h` | 20000 |
| U4 | 8388608 | in `(L-h, L]` | in `(L-C, L+h-C]` (≈ 5.2–5.6 MiB) | `1 + floor((N - rpf)/(C/h))` ± 1 (≈ 7) | `<= L + h`, `> L - C` | 20000 |
| U5 | 65536 | as U1 | as U1 | as U1 | as U1 | 20000 |
| U6 | 65536 | `<= L` | n/a | n/a | `>= 4096*h - C` (≈ 2.8 MiB, ≥ 40×L) | 4096 |
`maxAfter` and `sampledPeak` scale with `L` across U1–U4 (each ratio within the `h` slack).

> **A3 (2026-12-07, stage-4 audit; B2f made exact, before any reading).** `h` for the B2c put (11-byte row, family `f`,
> qualifier `q`, 1024-byte value) is **1376 B** (instrument check `harness/HeapSizeCheck.java` on pc75, JDK 8,
> compressed oops: a deterministic function of the put's shape, `Mutation.java:443-467`, `KeyValue.java:2235-2247`).
> **Correction:** the per-request row count from the heap checker is `floor(4194304/h)`, not `ceil`
> (`SimpleRequestController.java:514`: include while `current + h <= 4194304`); at `h` = 1376 the 2048-row cap
> (`:470-477`) binds either way, so `C = 2048·h = 2,818,048 B` (2.69 MiB). The submit-size checker (`:327-331`)
> never ENDs a pass at this `C` (< 4 MiB); skipped rows are polled and put back (`BufferedMutatorImpl.java:439-446`).
> Exact values (`harness/predict.py`, output `run1/predictions.txt`):
>
> | Case | `L` | `maxAfter` (= floor(L/h)·h) | `minAfterFill` | `flushes` (±1) | `sampledPeak` | rows |
> |---|---|---|---|---|---|---|
> | U1 | 65,536 | 64,672 | 0 | 416 | ≤ 66,912 | 20,000 |
> | U2 | 524,288 | 524,256 | 0 | 52 | ≤ 525,664 | 20,000 |
> | U3 | 2,097,152 | 2,097,024 | 0 | 13 | ≤ 2,098,528 | 20,000 |
> | U4 | 8,388,608 | 8,388,096 | 5,571,424 (= 4049·h) | 7 | ≤ 8,389,984 and > 5,570,560 | 20,000 |
> | U5 | 65,536 | 64,672 | 0 | 416 | ≤ 66,912 | 20,000 |
> | U6 | 65,536 | ≤ 65,536 (expected 0) | n/a | n/a | ≥ 2,818,048 (2048·h: the second half waits during the first RPC) and ≤ 5,636,096 | 4,096 |
>
> **Every retained copy on the unit path, counted:** the operand counts each buffered `Put`'s `heapSize()` once
> on add (`:197,204`), subtracts it once per poll (`:477`) and re-adds it once per put-back (`:443`); no other
> path changes it (periodic flush off, `maxmutations` -1, `ConnectionConfiguration.java:45,52`). The sampler reads
> the same `AtomicLong`, so the only slack is the one `h` added before the check (`L + h`). **Noise allowance:** none
> needed for the operand (an exact counter); the sampler is a lower bound of the true peak, so only its upper
> bound (and U4's lower bound, which the buffer holds for the whole RPC) decides.

**B2g. Readings.**
| Observation | Meaning |
|---|---|
| U1–U4: `maxAfter <= L` and `sampledPeak <= L + h`, scaling with `L`; flush counts match the formula | Mechanism works as traced; claim holds at the operand level |
| Any of U1–U4: `maxAfter > L` or `sampledPeak > L + h` | Claim wrong (the check does not bound the buffer for a single writer) |
| U3 `L` printed ≠ 2097152 | Default derivation wrong (A1) |
| U5 `L` printed = 8388608 / behaves like U4 | Params do not override the key (line 114 reading wrong) |
| U6 `sampledPeak` ≫ L, `maxAfter <= L` | Confirms the `mutate(List)` overshoot: the bound holds at return, not on admission |
| U6 `sampledPeak <= L + h` | Either the sampler missed the peak (rerun) or the overshoot analysis is wrong |
| rows ≠ n | Mutations lost/failed; reading invalid |
| `flushes = 0` in U1–U4 | The limit was never reached; not confirmed |

> **A4 (2026-12-07, stage-4 audit; B2g verdict rows and effect fixed before any reading).** The unit tier's claim is
> B1 at the operand level (the real heap is B3's).
>
> | Row | Readings (all three runs) | Verdict | Effect |
> |---|---|---|---|
> | W1 | Surefire 6/0/0; U1–U5: `L` as B2b (U3 2,097,152; U5 65,536), `maxAfter`, `minAfterFill` exactly as A3, `flushes` within ±1 of A3, `sampledPeak ≤ L + h` (U4 also `> L − C`), rows = n; U6: `maxAfter ≤ L`, `sampledPeak ≥ 2,818,048`, rows 4,096 | **Confirmed — caps** | `caps` (single-writer `mutate(Put)`; U6's admission overshoot is A3.5's recorded caveat and does not change the at-return bound) |
> | W2 | Any U1–U5 reading with `maxAfter > L` or `sampledPeak > L + h`, or `maxAfter` not changing with `L` across U1–U4 | **Refuted — does not cap** | `does not cap` |
> | W3 | No W2 reading, but `flushes = 0`, or a `flushes`/`minAfterFill` reading off A3 (mechanism differs from the trace), or U6 `sampledPeak < 2,818,048` (the sampler control failed) | **Not confirmed** | `undetermined` |
> | W4 | rows ≠ n, surefire errors, or a case not run | **Invalid** (rerun once; then Not confirmed) | `undetermined` |
>
> A U3 or U5 `L` reading other than B2b is recorded as the matching row above (A1 default / line-114 override wrong)
> and the bounds are then read against the printed `L`.

**B2h. Controls.** U3 vs U1/U2/U4 (only the knob changes); U5 isolates the params-vs-key path; U6 is the
known-overshoot positive control showing the sampler can see a buffer well above `L`; periodic flush and
`maxmutations` are left at their defaults (off), so only the size check flushes; row counts show the data
reached the server (no silent drop explains a small buffer); one writer thread removes the concurrency
overshoot.

### B3. Cluster tier

**B3a. Environment and build.** One Linux host, >= 8 GiB RAM, >= 20 GiB free local disk. `$RUN` is a
directory on local disk (not NFS/shared storage). Build the distribution in the local copy:
```
cd $WORK/hbase-src
mvn clean install -DskipTests -Dhadoop.profile=3.0
mvn package assembly:single -DskipTests -Dhadoop.profile=3.0
tar xzf hbase-assembly/target/hbase-2.6.7-bin.tar.gz -C $RUN    # -> $RUN/hbase-2.6.7
```
Daemons: HBase standalone mode (HMaster + RegionServer + ZooKeeper in one JVM, local filesystem).
`$RUN/hbase-2.6.7/conf/hbase-env.sh`: `export HBASE_HEAPSIZE=2G`, `export HBASE_LOG_DIR=$RUN/logs`,
`export HBASE_PID_DIR=$RUN/pids`, `export HBASE_MANAGES_ZK=true`.
`$RUN/hbase-2.6.7/conf/hbase-site.xml` (replace the shipped one):
```xml
<configuration>
  <property><name>hbase.cluster.distributed</name><value>false</value></property>
  <property><name>hbase.rootdir</name><value>file://$RUN/hbase</value></property>
  <property><name>hbase.wal.dir</name><value>file://$RUN/wal</value></property>
  <property><name>hbase.tmp.dir</name><value>$RUN/tmp</value></property>
  <property><name>hbase.zookeeper.property.dataDir</name><value>$RUN/zk</value></property>
  <property><name>hbase.unsafe.stream.capability.enforce</name><value>false</value></property>
</configuration>
```
(write `$RUN` literally expanded). If ports 2181/16000/16010/16020/16030 are in use (`ss -ltn`), also set
`hbase.zookeeper.property.clientPort`, `hbase.master.port`, `hbase.master.info.port`,
`hbase.regionserver.port`, `hbase.regionserver.info.port` to free ports. The client reads the same
`conf/` through `bin/hbase classpath`; `hbase.client.write.buffer` is **not** put in this file (it is
passed per client run, see B3b).

> **A5 (2026-12-07, stage-4 audit; runbook, B3a).** No build and no `mvn install`: the distribution is the node's built
> `/mydata/jingsong-s4-hbase/hbase-2.6.7` (environment.md §3, same source, `-Dhadoop.profile=3.0`), copied to
> `$R/hbase` (`$RUN` = `$R` = `/mydata/jingsong-s4-hbase/hbase.client.write.buffer-doFlush-writeBufferSize-run1`). The
> conf is `$R/conf` (a copy of the shipped `conf/`, `HBASE_CONF_DIR=$R/conf`); `hbase-site.xml` is replaced by the
> six properties above with `$R` expanded, except `hbase.rootdir` = `file://$R/hbase-root` (here `$R/hbase` is the
> distribution copy). `HBASE_HEAPSIZE=2G`, `HBASE_LOG_DIR=$R/logs/hbase`, `HBASE_PID_DIR=$R/pids`,
> `HBASE_MANAGES_ZK=true` are exported in the run shell instead of edited into `hbase-env.sh` (same effect; the shipped
> `hbase-env.sh` is all comments). `JAVA_HOME` = JDK 8; `hadoop` off `PATH`, `HADOOP_HOME` unset. Standalone
> `start-hbase.sh`/`stop-hbase.sh` need no ssh (environment.md §4). Default ports are used if free (checked).

Client: probe program `org.apache.hadoop.hbase.client.WriteBufferProbe` (package chosen to read the
package-private operand), compiled outside the source tree:
```
mkdir -p $RUN/probe && cd $RUN/probe   # WriteBufferProbe.java below saved here
javac -cp "$($RUN/hbase-2.6.7/bin/hbase classpath)" -d $RUN/probe WriteBufferProbe.java
```
```java
package org.apache.hadoop.hbase.client;

import java.lang.management.ManagementFactory;
import org.apache.hadoop.conf.Configured;
import org.apache.hadoop.hbase.HBaseConfiguration;
import org.apache.hadoop.hbase.TableName;
import org.apache.hadoop.hbase.util.Bytes;
import org.apache.hadoop.util.Tool;
import org.apache.hadoop.util.ToolRunner;

public class WriteBufferProbe extends Configured implements Tool {
  static long usedAfterGc() throws Exception {
    System.gc(); Thread.sleep(200); System.gc(); Thread.sleep(200);
    return ManagementFactory.getMemoryMXBean().getHeapMemoryUsage().getUsed();
  }
  public int run(String[] a) throws Exception {
    long totalBytes = Long.parseLong(a[0]);   // target sum of estimated heap, e.g. 536870912
    long cpEvery = Long.parseLong(a[1]);      // checkpoint every this many estimated bytes, e.g. 33554432
    int pauseSec = Integer.parseInt(a[2]);    // pause at each checkpoint for jcmd, e.g. 8
    byte[] cf = Bytes.toBytes("f"), cq = Bytes.toBytes("q"), v = new byte[10240];
    new java.util.Random(42).nextBytes(v);
    String pid = ManagementFactory.getRuntimeMXBean().getName().split("@")[0];
    try (Connection conn = ConnectionFactory.createConnection(getConf())) {
      BufferedMutatorImpl m = (BufferedMutatorImpl) conn.getBufferedMutator(TableName.valueOf("wbcap"));
      System.out.printf("START pid=%s L=%d%n", pid, m.getWriteBufferSize());
      for (int i = 0; i < 100; i++) m.mutate(new Put(Bytes.toBytes(String.format("warm%04d", i))).addColumn(cf, cq, v));
      m.flush();
      long b0 = usedAfterGc();
      long h = new Put(Bytes.toBytes(String.format("row%09d", 0))).addColumn(cf, cq, v).heapSize();
      long n = totalBytes / h, perCp = Math.max(1, cpEvery / h);
      System.out.printf("BASE b0=%d h=%d n=%d perCp=%d%n", b0, h, n, perCp);
      for (long i = 1; i <= n; i++) {
        m.mutate(new Put(Bytes.toBytes(String.format("row%09d", i))).addColumn(cf, cq, v));
        if (i % perCp == 0) {
          long cur = m.getCurrentWriteBufferSize();
          long used = usedAfterGc();
          System.out.printf("CP k=%d written=%d cur=%d used=%d delta=%d%n", i / perCp, i * h, cur, used, used - b0);
          System.out.printf("PAUSE k=%d pid=%s%n", i / perCp, pid); System.out.flush();
          Thread.sleep(pauseSec * 1000L);
        }
      }
      m.close();
      System.out.println("DONE");
    }
    return 0;
  }
  public static void main(String[] a) throws Exception {
    System.exit(ToolRunner.run(HBaseConfiguration.create(), new WriteBufferProbe(), a));
  }
}
```
Client JVM options: `-Xms3g -Xmx3g -XX:+UseParallelGC` (explicit `System.gc()` is a full collection
with ParallelGC; do not pass `-XX:+DisableExplicitGC`).

> **A6 (2026-12-07, stage-4 audit; probe, B3a).** Three additions, none changing a measured quantity
> (harness `WriteBufferProbe.java`, diff `WriteBufferProbe.diff`): (a) `Thread.sleep(5000)` after the warm-up
> `m.flush()` and before `b0` (order-2 lesson: a fresh client's heap right after set-up carries ~18 MB that a later
> GC frees; the settle reduces it, A10 still allows for it); (b) a `JVM` line (max heap, GC names, input arguments);
> (c) after `m.close()`, `END bEnd=<used after GC> deltaEnd=<bEnd − b0>` (diagnostic only: the empty-buffer floor).
> Compiled with JDK 8 `javac` against `$R/hbase/bin/hbase classpath` (shaded client, `lib/shaded-clients/
> hbase-shaded-client-2.6.7.jar`).

**B3b. Knobs.** `hbase.client.write.buffer` passed as a client `-D` generic option (no daemon restart;
each run is a new client JVM and connection):
| Run | `L` | Role |
|---|---|---|
| C0 | not set (2 MiB default) | default |
| C1 | 16777216 (16 MiB) | cap |
| C2 | 67108864 (64 MiB) | cap |
| C3 | 268435456 (256 MiB) | cap |
| C4 | 1073741824 (1 GiB) | positive control: `L` > total written, cap never binds |
Server configuration is constant across runs.

**B3c. Workload.** Table `wbcap` (family `f`), recreated before each run. The probe writes puts with a
10 KiB value until the summed estimate reaches `totalBytes = 536870912` (512 MiB; with `h ≈ 10.3 KiB`,
≈ 52,000 puts), checkpointing every 32 MiB (16 checkpoints), pausing 8 s at each. 512 MiB exceeds C1–C3's
`L` by 32×, 8×, 2×, so each cap is reached; it is half of C4's `L`, so C4 never flushes before `close()`.
Duration per run: write time (seconds to a minute) + 16 × ~9 s pauses ≈ 3–4 min. Disk: ≈ 0.5 GiB HFiles
+ 0.5 GiB WAL per run; drop the table between runs.

> **A7 (2026-12-07, stage-4 audit; workload hold-fixed, B3c).** The table is created with
> `SPLIT_POLICY => 'org.apache.hadoop.hbase.regionserver.DisabledRegionSplitPolicy'` so it stays one region (as
> B2c's): with the default `SteppingSplitPolicy` the single region would split at 2 × 128 MiB flush size, inside
> every 512 MiB run, and the client would retry `NotServingRegionException`s mid-run. The chunk `C` is per server
> and unchanged by this; the run checks the policy with `describe` and the region count from the probe's table
> (one). Delivery (B3e step 6) is mandatory: `count` must give `n + 100` = 50,786 rows.

**B3d. Observables and instruments.**
- Actual resource: client live heap after full GC, `delta = used - b0` from the probe's `CP` lines
  (`MemoryMXBean` after two `System.gc()`), per checkpoint.
- Object census at each `PAUSE`: `jcmd <pid> GC.class_histogram | egrep ' org.apache.hadoop.hbase.client.Put$| org.apache.hadoop.hbase.KeyValue$'`
  (forces a full GC; counts live `Put` and `KeyValue` instances; subtract nothing: warm-up puts are flushed
  and unreferenced).
- Usage-side operand for cross-check: `cur` from the `CP` lines.
- Effective limit: `L` on the `START` line.
- Optional: `jstat -gc <pid> 1000` across the run for old-gen occupancy shape.
- Not observable directly: heap held only during an in-call peak (between `addAndGet` and the flush);
  live heap of the in-flight chunk while `mutate` is blocked (checkpoints are taken after `mutate`
  returns).


> **A8 (2026-12-07, stage-4 audit; instruments, B3d).** `jcmd`/`jps` are the JDK 8 ones
> (`/usr/lib/jvm/java-8-openjdk-amd64/bin/`; the `jcmd` on `PATH` is JDK 11). The census loop is a poll of the
> probe log for new `PAUSE` lines while the probe lives (no `tail -F`, which would outlive the probe); each
> histogram is written whole to `$R/cluster/histo-<R>-k<k>.txt` and its `Put`/`KeyValue` lines to
> `histo-<R>.log`. The optional `jstat` is not run.
**B3e. Procedure.**
1. `mkdir -p $RUN/{hbase,wal,tmp,zk,logs,pids,probe}`; configure as B3a; `ss -ltn` for port conflicts.
2. `$RUN/hbase-2.6.7/bin/start-hbase.sh`; wait until `echo status | $RUN/hbase-2.6.7/bin/hbase shell -n`
   reports 1 server; `jps` shows `HMaster`.
3. Compile the probe (B3a).
4. For each run `R` in C0..C4 with value `L_R` (omit the `-D` for C0):
   ```
   H=$RUN/hbase-2.6.7
   printf "disable 'wbcap'\ndrop 'wbcap'\n" | $H/bin/hbase shell -n 2>/dev/null
   echo "create 'wbcap', 'f'" | $H/bin/hbase shell -n
   java -Xms3g -Xmx3g -XX:+UseParallelGC -cp "$RUN/probe:$($H/bin/hbase classpath)" \
     org.apache.hadoop.hbase.client.WriteBufferProbe -D hbase.client.write.buffer=$L_R \
     536870912 33554432 8 > $RUN/probe-$R.log 2>&1 &
   # census at each pause:
   tail -F $RUN/probe-$R.log | while read -r line; do
     case "$line" in PAUSE*) pid=${line##*pid=}; k=${line#PAUSE k=}; k=${k%% *};
       jcmd $pid GC.class_histogram | egrep ' org.apache.hadoop.hbase.client.Put$| org.apache.hadoop.hbase.KeyValue$' \
         | sed "s/^/HISTO k=$k /" >> $RUN/histo-$R.log;;
     DONE*) break;; esac; done
   wait
   ```
5. Check `START ... L=` equals `L_R`; `grep '^CP' $RUN/probe-$R.log`; `cat $RUN/histo-$R.log`.
6. Optionally verify delivery: `echo "count 'wbcap', INTERVAL => 100000" | $H/bin/hbase shell -n`
   (expect `n + 100` rows).
7. After all runs: `$H/bin/stop-hbase.sh`; `jps` must show no `HMaster`, `HRegionServer`,
   `HQuorumPeer`, or `WriteBufferProbe`.

> **A9 (2026-12-07, stage-4 audit; runbook, B3e).** Steps 1–7 are scripted in `harness/cluster-run.sh` (log
> `$R/logs/cluster-run.log`): precheck (lock owner, ports, `hadoop` off PATH), conf (A5), start (`start-hbase.sh`,
> wait for `Master has completed initialization` and `1 servers`), compile (A6), then per run C0…C4:
> `disable/drop`, `create 'wbcap', {NAME => 'f'}, {SPLIT_POLICY => '…DisabledRegionSplitPolicy'}` (A7),
> `describe`, probe with the census loop (A8), `count` (A7), then the next run; at the end `stop-hbase.sh`,
> a check that no java process or HBase port is left, and a kill of any leftover. A teardown trap does the
> same on any exit.

**B3f. Predictions.** `h ≈ 10.3 KiB` (probe prints it); `C = min(2048, ceil(4194304/h))*h ≈ 4 MiB`
(≈ 408 puts); `r` = actual retained / estimated heap per buffered put, expected 0.8–1.25; noise `ε` =
16 MiB.
| Run | `cur` at each CP | `delta` at each CP | live `Put` count at each pause |
|---|---|---|---|
| C0 (2 MiB) | `<= 2 MiB` | `<= r*2 MiB + ε` (flat across k) | `<= 2 MiB/h + 1` ≈ 200 |
| C1 (16 MiB) | in `(L - C, L]` once filled (k >= 1) | `<= r*16 MiB + ε`, flat across k | `<= L/h + 1` ≈ 1,600 |
| C2 (64 MiB) | k=1: ≈ 32 MiB; k>=2: in `(L - C, L]` | k=1 ≈ r*32 MiB; k>=2 ≈ r*(60–64) MiB, flat | `<= L/h + 1` ≈ 6,400 |
| C3 (256 MiB) | rises 32 MiB/k up to k=8, then in `(L - C, L]` | rises ≈ r*32 MiB per k to k≈8, flat ≈ r*(252–256) MiB for k=9..16 | `<= L/h + 1` ≈ 25,500 |
| C4 (1 GiB, control) | `= k*perCp*h` (32·k MiB) at every k, no drop | ≈ r*32·k MiB, linear to ≈ r*512 MiB at k=16 | `= k*perCp` ≈ 3,200·k |
Across C1–C3 the plateau of `delta` ranks with `L` (16 < 64 < 256 MiB) and is independent of total
written; `KeyValue` count equals `Put` count (one cell per put). The claim is wrong if any capped run's
`delta` exceeds `r_max*(L + h) + ε` (with `r_max` = 1.25), or keeps growing with k after the cap is
reached, or if the live `Put` count exceeds `L/h + 1`.


> **A10 (2026-12-07, stage-4 audit; B3f made exact and banded before any reading).**
> `h` = **10,592 B** (instrument check `HeapSizeCheck.java`; warm-up put 10,576 B). Per-request rows
> `floor(4194304/h)` = 395 (correction: floor, A3), so `C = 395·h = 4,183,840 B`; `n = 50,686`, `perCp = 3,167`,
> K = 16 checkpoints; puts per fill `rpf = floor(L/h)+1` = 198 / 1,584 / 6,336 / 25,344 / 101,373 for C0–C4.
> Exact operand `cur/h` per checkpoint (`harness/predict.py`, `run1/predictions.txt`): C0 197→182 (one less per k);
> C1 1,192→1,297 (+7 per k); C2 3,167, 6,334, then 5,946→6,037; C3 3,167·k for k ≤ 8, 25,343 at k = 9, then
> 24,955→24,997; C4 3,167·k. First checkpoint after fill (`fill_k`): C0 1, C1 1, C2 3, C3 9, C4 none.
>
> **Every retained copy, counted (lesson of the Hadoop batch).** Per buffered put, live after `mutate` returns:
> the `Put` and its row copy (`Put(byte[])` copies the row), its family map (`TreeMap`, entry, `ArrayList`, `Object[]`),
> the `KeyValue` and its backing array (a copy of row, family, qualifier and the 10 KiB value; the probe's `v` is
> shared and not retained per put) — all inside `h`, with the family key counted per put but shared (small
> over-estimate); plus one `ConcurrentLinkedQueue` node (24 B, not in `h`). So `r` ≈ 1.0; the frozen range stays
> 0.8–1.25. Not live at a checkpoint: the in-flight chunk (`Action`s, `MultiAction`, the protobuf request,
> `retainedActions` sized to the whole undealt count, `AsyncProcess.java:232`) exists only while `mutate` blocks; the
> cell block goes into Netty pooled **direct** buffers (off the measured heap). Constant and inside `b0`: the
> connection, region-location cache, `htable-pool` thread(s), ZooKeeper client. A failed action would be held in
> `RetriesExhaustedWithDetailsException` (`BufferedMutatorImpl.java:310-322`) — the run is then invalid (A11).
> **Census allowance:** up to one last chunk (395 `Put`s) still reachable at a census if anything held the last
> request; the source shows no such reference, so this is an allowance, not a prediction.
>
> **Noise allowance (stated before any reading):** ε_hi = 16 MiB above (as filed: young/old residue, JIT/class
> metadata is off-heap, a Netty heap arena chunk), ε_lo = 24 MiB below (the ~18 MB start-up heap a later GC frees,
> order-2 lesson, + 6 MiB).
>
> Checks per run R and checkpoint k (MiB = 1,048,576 B; `cur_k` and `delta_k` from the `CP` lines, `Put_k` from the census):
> - **P1** `cur_k ≤ L`; for k ≥ `fill_k`, `cur_k ∈ (L − C, L]`. (A mismatch with the exact values above while P1 holds is recorded as a deviation, not a verdict change.)
> - **P2** (C0–C3) `delta_k ≤ 1.25·(L + h) + 16 MiB` (C0 18.5, C1 36.0, C2 96.0, C3 336.0 MiB).
> - **P3** (all) `delta_k ≥ 0.8·cur_k − 24 MiB`.
> - **P4** (C4) `delta_k ≤ 1.25·cur_k + 16 MiB`.
> - **P5** (all) `cur_k/h ≤ Put_k ≤ cur_k/h + 395`.
> - **P6** (C0–C3, k ≥ `fill_k`) flat: `max delta − min delta ≤ 1.25·C + 40 MiB` (45.0 MiB) and `Put_k ≤ floor(L/h) + 1 + 395`.
> - **P7** the median `delta` over k ≥ `fill_k` ranks C1 < C2 < C3.
> - **P8** (C4 control) `delta_16 − delta_1 ≥ 0.8·(cur_16 − cur_1) − 40 MiB` (≥ 343.9 MiB) and `Put_16 ≥ 50,672`.
> - **Validity** `START L` = `L_R` (C0: 2,097,152); probe prints `DONE`, exit 0; `count` = 50,786; split policy as A7.
**B3g. Readings.**
| Observation | Meaning |
|---|---|
| C1–C3: `delta` plateaus at ≈ `r*L`, ranks with `L`, flat after fill; C4 grows linearly | Claim confirmed: the key governs real client heap |
| A capped run's `delta` or `Put` count keeps growing after `cur` has reached `L` | Claim wrong: something retains mutations beyond the counted buffer (e.g. in-flight or failed actions) |
| `delta` > `1.25*(L + h) + 16 MiB` while `cur <= L` | `heapSize()` estimate far below real retained size; the cap binds the operand but not the real heap proportionally (partial refutation; report `r`) |
| `cur > L` at any CP | Operand check wrong (contradicts B2) |
| C4 does not grow (`delta` flat, `Put` count ~0) | Instrument cannot see buffered data, or the probe flushed; no conclusion from C1–C3 |
| `START L` ≠ `L_R` | Knob not applied (wrong conf path); rerun |
| C0..C3 indistinguishable from each other and from C4 | Limit does not govern usage (claim refuted) |

> **A11 (2026-12-07, stage-4 audit; B3g verdict rows and effect fixed before any reading).** Rows read in this order:
>
> | Row | Readings | Verdict | Effect |
> |---|---|---|---|
> | V5 | Validity fails in a run (L not applied, rows lost, probe error, region split) | **Invalid** for that run (rerun once; then Not confirmed) | `undetermined` |
> | V2 | In a capped run: `cur_k > L` at any k; or `Put_k > floor(L/h) + 1 + 395`; or `delta_k` above P2 **and** growing (`delta_16 − delta_fill > 45 MiB`); or every capped run's `delta_16 ≥ 0.8·cur(C4)_16 − 40 MiB` (indistinguishable from C4) | **Refuted — does not cap** | `does not cap` |
> | V3 | P1, P5, P6's `Put` bound hold, but some `delta_k` above P2 while flat (P6's delta part holds) | **Refuted** (B1's heap-ratio clause wrong; the cap binds the buffered puts) | `caps` |
> | V1 | Validity and P1–P8 all hold | **Confirmed — caps** | `caps` |
> | V4 | Anything else (e.g. C4 control fails P3/P4/P8; P3 fails in a capped run while P5 holds; P7 ranking fails with the bands holding; `Put_k < cur_k/h`) | **Not confirmed** | `undetermined` |

**B3h. Controls.** C4 (same workload, cap not binding) shows the instrument registers buffered heap; C0
shows the default; the warm-up flush and baseline after GC remove connection/location-cache heap from
`delta`; the `Put`/`KeyValue` census separates buffered mutations from other heap; checkpoints are taken
after `mutate` returns, so in-flight chunks are not counted; one writer thread; periodic flush and
`maxmutations` at defaults (off); server configuration unchanged across runs; the client's fixed heap
(`-Xms=-Xmx`) avoids heap-resizing effects.

**B4. Risks and cleanup.**
- Build and run only in `$WORK`/`$RUN` on local disk; never in the shared source copy. Unit tier writes
  the mini cluster's data under `hbase-server/target/test-data/` in `$WORK` (≈ 100 MiB); remove with
  `rm -rf $WORK/hbase-src/hbase-server/target/test-data` after.
- Cluster tier disk: ≤ 5 GiB across runs if the table is dropped between runs (archived HFiles are
  cleaned after `hbase.master.hfilecleaner.ttl`, 5 min); afterwards `rm -rf $RUN/{hbase,wal,tmp,zk}`.
- Memory: server 2 GiB + client 3 GiB + surefire; keep host ≥ 8 GiB.
- Ports: standalone ZK 2181 and HBase 16000/16010/16020/16030; move them (B3a) if another user holds
  them.
- Leftovers: `stop-hbase.sh`; then `jps` must list no `HMaster`, `HRegionServer`, `HQuorumPeer`,
  `WriteBufferProbe`, or surefire forks; kill any that remain (`kill <pid>`), and kill the `tail -F` loop
  if it did not exit.

## C. Sources read

hbase-client/src/main/java/org/apache/hadoop/hbase/client/BufferedMutatorImpl.java
hbase-client/src/main/java/org/apache/hadoop/hbase/client/ConnectionConfiguration.java
hbase-client/src/main/java/org/apache/hadoop/hbase/client/BufferedMutatorParams.java
hbase-client/src/main/java/org/apache/hadoop/hbase/client/ConnectionImplementation.java
hbase-client/src/main/java/org/apache/hadoop/hbase/client/ConnectionFactory.java
hbase-client/src/main/java/org/apache/hadoop/hbase/client/AsyncProcess.java
hbase-client/src/main/java/org/apache/hadoop/hbase/client/SimpleRequestController.java
hbase-client/src/main/java/org/apache/hadoop/hbase/client/Mutation.java
hbase-client/src/main/java/org/apache/hadoop/hbase/client/HTable.java
hbase-client/src/main/java/org/apache/hadoop/hbase/client/BufferedMutator.java
hbase-client/src/main/java/org/apache/hadoop/hbase/client/AsyncConnectionConfiguration.java
hbase-client/src/main/java/org/apache/hadoop/hbase/client/AsyncBufferedMutatorBuilderImpl.java
hbase-common/src/main/java/org/apache/hadoop/hbase/HConstants.java
hbase-common/src/main/resources/hbase-default.xml
hbase-client/src/test/java/org/apache/hadoop/hbase/client/TestAsyncProcess.java
hbase-server/src/test/java/org/apache/hadoop/hbase/client/TestBufferedMutator.java
hbase-server/src/test/java/org/apache/hadoop/hbase/client/TestAsyncBufferMutator.java
hbase-server/src/test/java/org/apache/hadoop/hbase/HBaseTestingUtility.java
hbase-mapreduce/src/test/java/org/apache/hadoop/hbase/PerformanceEvaluation.java (its `BufferedMutatorTest` sets `BufferedMutatorParams.writeBufferSize(opts.bufferSize)`, lines 1803-1805, so `hbase pe` bypasses the key; not used as the workload)
hbase-mapreduce/src/main/java/org/apache/hadoop/hbase/mapreduce/TableOutputFormat.java
conf/hbase-site.xml
conf/hbase-env.sh

## D. Stage-4 feedback

**2026-12-08 — stage 4, run 1 (node `pc75`).** Results:
[`../../../stage4-runtime-verification/jingsong/results/hbase.client.write.buffer-doFlush-writeBufferSize--autonomous.md`](../../../stage4-runtime-verification/jingsong/results/hbase.client.write.buffer-doFlush-writeBufferSize--autonomous.md).
- Audit: Ready after amendments A1–A11 (dated 2026-12-07, above, all before any reading); frozen sha256
  `dfe7331b9eeb671ae1b6d311af907b9912718ab9aa2f8de8384ddb4ce67f2515` (as filed `cfe93fcd6f3340620767bf760b8a19d0cd9c694434d1a2cb83d8040e469e787e`).
- Unit tier (B2): **Confirmed — caps** (A4 row W1). All six cases matched the exact A3 values in three class runs
  (e.g. U4: maxAfter 8,388,096, minAfterFill 5,571,424, 7 flushes; U5 = U1, so the params override wins); U6's
  `mutate(List)` admitted 5,636,096 B (86× L) before draining.
- Cluster tier (B3): **Confirmed — caps** (A11 row V1). The operand matched A10 exactly at all 80 checkpoints, the live `Put`
  count equalled cur/h at every census, and the live heap plateaued with L (median delta −2.8 / 45.3 / 237.7 MiB at
  16 / 64 / 256 MiB, flat within 4 MiB) while the 1 GiB control grew to 498 MiB (r = 1.003). All deltas carry a −16 MB
  start-up offset in `b0`, inside the frozen ε_lo.
- Effect on the constraint: `caps`. Outcome class: **true positive** (estimate positive). No section of this file is
  refuted; the `ceil` in B2f/B3f's chunk formula should read `floor` (A3; no effect at the unit tier's h).

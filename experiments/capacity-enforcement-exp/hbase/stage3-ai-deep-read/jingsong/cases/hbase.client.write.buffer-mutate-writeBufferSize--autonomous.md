# hbase.client.write.buffer — verification solution  <!-- file: cases/hbase.client.write.buffer-mutate-writeBufferSize--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | [`AsyncBufferedMutatorImpl.java:207`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-client/src/main/java/org/apache/hadoop/hbase/client/AsyncBufferedMutatorImpl.java#L207) — `if (bufferedSize >= writeBufferSize)` in `AsyncBufferedMutatorImpl.mutate(List)`; not a helper unit |
| Pinned source | `rel/2.6.7` |
| Session / date | autonomous agent, 2026-12-07 |
| Estimate | `negative`. The check only decides *when* the unsent buffer is handed to `AsyncTable.batch`; `mutate` never blocks or rejects, so a writer that outpaces the cluster makes the client heap held by mutations grow without bound, whatever `hbase.client.write.buffer` is set to. |
| Ground | The limit triggers a send, not back-pressure. Once a batch is drained (`AsyncBufferedMutatorImpl.java:136` resets `bufferedSize` to 0), its mutations are still held by `AsyncBatchRpcRetryingCaller` (`AsyncBatchRpcRetryingCaller.java:101-103,168-184`) and by the RPC layer until the server replies or the operation times out (default 20 min). No in-flight bound applies on this path: `hbase.client.perserver.requests.threshold` defaults to `Integer.MAX_VALUE`, and even when set it fails calls rather than blocking. So the mutator's total memory is (unsent buffer < limit) + (in-flight, unbounded). The buffer itself can also overshoot by the size of one `mutate(List)` call, because the check runs after the whole list has been added (`:204-207`). The sync `BufferedMutatorImpl` differs: it blocks in `asf.waitUntilDone()` (`BufferedMutatorImpl.java:309`). |

## A. Constraint trace

**A1. The constraint.**
- Name: `hbase.client.write.buffer`. Kind: configuration key (client side).
- Declared: [`ConnectionConfiguration.java:40`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-client/src/main/java/org/apache/hadoop/hbase/client/ConnectionConfiguration.java#L40) `WRITE_BUFFER_SIZE_KEY = "hbase.client.write.buffer"`. The default constant `WRITE_BUFFER_SIZE_DEFAULT = 2097152` is at `ConnectionConfiguration.java:41`.
- `hbase-default.xml` entry: `hbase-common/src/main/resources/hbase-default.xml:496-505`, value `2097152`. The Java constant and the XML value match (2 MiB). At runtime the XML value is the one read, because `HBaseConfiguration.create()` loads `hbase-default.xml`; the constant is the fallback.
- Unit: bytes, measured as estimated Java heap (`Mutation.heapSize()`), not wire bytes.
- How the value flows:
  1. `ConnectionConfiguration.java:119` reads it with `conf.getLong(WRITE_BUFFER_SIZE_KEY, WRITE_BUFFER_SIZE_DEFAULT)`.
  2. `AsyncConnectionConfiguration.java:112` copies it into `writeBufferSize`.
  3. `AsyncBufferedMutatorBuilderImpl.java:48` uses it as the builder default.
  4. `AsyncBufferedMutatorBuilder.setWriteBufferSize(long)` can override it per mutator (`AsyncBufferedMutatorBuilderImpl.java:100-104`, must be > 0).
  5. `build()` passes it to the constructor (`AsyncBufferedMutatorBuilderImpl.java:130`, `AsyncBufferedMutatorImpl.java:90`).
- How to set it: in the client application's `hbase-site.xml`, as `conf.setLong(...)` before `ConnectionFactory.createAsyncConnection(conf)`, or per mutator through the builder. It is read once per `AsyncConnection` (or builder), so a change takes effect on a new connection or mutator. No daemon restart is involved, because daemons do not use this key for this path.
- Who reads it: the client library inside the application JVM. Here that is `AsyncConnectionImpl.getBufferedMutatorBuilder` (`AsyncConnectionImpl.java:392-393`). The sync `BufferedMutatorImpl` reads the same key (`BufferedMutatorImpl.java:114`, `ConnectionImplementation.java:509`).
- Related knobs on the same check:
  - `hbase.client.write.buffer.maxmutations` (`ConnectionConfiguration.java:51`, default -1 = off, `:52`) is the second flush trigger (`AsyncBufferedMutatorImpl.java:211`).
  - `hbase.client.write.buffer.periodicflush.timeout.ms` (default 0 = off, `ConnectionConfiguration.java:46`) is a timer flush.
  - Neither one bounds memory either.

**A2. What it caps.**
- Resource: the client application JVM heap held by mutations given to an `AsyncBufferedMutator`.
- Compared quantity: `bufferedSize`, the sum of `Mutation.heapSize()` (`Mutation.java:443-467`, a `ClassSize` estimate) over the mutations added since the last drain (`AsyncBufferedMutatorImpl.java:175-178,206`).
- What it really bounds: only the **not-yet-sent** part of the buffer. When `mutate` returns, `bufferedSize < writeBufferSize`. It does not bound mutations that were drained and are waiting for the server.
- Not counted in the estimate: the per-mutation `CompletableFuture` objects, or the serialized cell-block copies the RPC layer makes (`NettyRpcDuplexHandler.java:75`, allocated from the Netty allocator).

**A3. Mechanism.**
1. `mutate(List)` adds up `heapSize` and validates each mutation outside the lock (`AsyncBufferedMutatorImpl.java:175-179`). `validateMutation` caps single cells only, at `hbase.client.keyvalue.maxsize` (`ConnectionUtils.java:517-537`).
2. Under `lock`, all mutations of the call are appended first (`:204-205`), then `bufferedSize += heapSize` (`:206`).
3. **The check:** [`AsyncBufferedMutatorImpl.java:207`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-client/src/main/java/org/apache/hadoop/hbase/client/AsyncBufferedMutatorImpl.java#L207) `if (bufferedSize >= writeBufferSize)`.
   - Limit reached: `drainBatch()` (`:210`, body `:120-138`) swaps out the lists and sets `bufferedSize = 0` (`:136`). After the lock is released, `sendBatch` (`:219-221`, body `:147-162`) calls `table.batch(batch.toSend)` and returns. Nothing waits for completion.
   - Limit not reached: the count trigger is checked if enabled (`:211-213`); otherwise the mutations stay buffered. `mutate` returns the futures right away in both cases (`:222`).
4. `table.batch` goes to `RawAsyncTableImpl.batch` (`RawAsyncTableImpl.java:719,730-752`), which builds an `AsyncBatchRpcRetryingCaller`. That caller keeps `actions` and `futures` lists (`AsyncBatchRpcRetryingCaller.java:101,103,168,184`) and resubmits on error through the retry timer (`:486,513-529`), until success, retries are exhausted, or the operation timeout passes (`hbase.client.operation.timeout`, default 1,200,000 ms, `HConstants.java:395`).
5. The RPC layer then encodes the cells into a ByteBuf (`NettyRpcDuplexHandler.java:75`). The only per-server limit is `hbase.client.perserver.requests.threshold` (`AbstractRpcClient.java:186-188,449-450`), default `Integer.MAX_VALUE` (`HConstants.java:850-856`). When it is exceeded the call fails with `ServerTooBusyException`, a `DoNotRetryIOException`. That is a rejection, not a wait.

Bypasses and overshoot:
- **Overshoot (a):** the check runs after the entire list has been added. One `mutate(list)` whose total heap is K × the limit leaves `bufferedSize` at K × the limit before the drain and sends a single batch of that size.
- **Bypass (b):** drained batches leave the accounted quantity immediately, so with no back-pressure the in-flight volume is limited only by producer speed × time the server takes to respond (up to the operation timeout). This is the main bypass.
- The `mutations` / `futures` ArrayLists are recreated with capacity 100 on each drain (`:134-135`), so this is not a leak; the memory is held only while batches are in flight.

**A4. Other consumers.**
- Of client heap and memory:
  - in-flight batches in `AsyncBatchRpcRetryingCaller` (the bypass above);
  - per-mutation `CompletableFuture`s and listener chains;
  - Netty outbound buffers holding encoded cell blocks (direct or heap, depending on the allocator) while the socket is not writable;
  - region-location caches;
  - application objects.
- Server side: the RegionServer RPC call queue (`hbase.ipc.server.max.callqueue.size`), not studied here. The `hbase-default.xml` description notes that a write buffer also costs server memory.
- Sync path: `BufferedMutatorImpl` applies back-pressure through `AsyncProcess` / `SimpleRequestController` (`hbase.client.max.total.tasks`, `hbase.client.max.perrequest.heapsize`, default 4 MiB at `SimpleRequestController.java:66`) and a blocking `waitUntilDone` (`BufferedMutatorImpl.java:291-310`).

**A5. Evidence beyond the source.**
- In-tree test `hbase-server/src/test/java/org/apache/hadoop/hbase/client/TestAsyncBufferMutator.java`. It checks only flush triggering (a 16 KiB buffer sends early, and the tail stays buffered). It never checks memory held or back-pressure.
- The `hbase-default.xml:499-504` description of the key.
- No external documentation was relied on.

## B. Verification solution

**B1. Claim under test.**
- Main claim: with an `AsyncBufferedMutator` whose RegionServer stops responding, the client heap held by mutations given to `mutate()` grows with the number of mutations submitted (≈ N × per-Put heap). It does not stay near `hbase.client.write.buffer`, and it is the same for a 2 MiB and a 64 MiB limit.
- Only the unsent part (`bufferedSize`) stays below the limit after each `mutate` returns.
- The claim is wrong if held memory stays ≤ about the limit plus one call's size (mutate blocks or rejects), or if it scales with the limit.

### B2. Unit tier

**B2a. Environment and build.**
- JDK 8 and Maven ≥ 3.5, Linux.
- Copy the tree to local disk: `rsync -a ~/hbase-2.6.7/ $W/src/`, where `$W` is a local-disk work directory with ≥ 10 GiB free, e.g. `/mydata/$USER/s4-wb`. Never build in the shared copy.
- Build: `cd $W/src && mvn -pl hbase-client -am install -DskipTests -Dhadoop.profile=3.0`.
- Test source: add `hbase-client/src/test/java/org/apache/hadoop/hbase/client/TestAsyncBufferedMutatorHeldMemory.java`. It must be in package `org.apache.hadoop.hbase.client` because the `AsyncBufferedMutatorImpl` constructor and `lock` are package-private.
- JUnit 5 and Mockito are already test dependencies of `hbase-client` (`hbase-client/pom.xml:182-203`). Annotate the class `@Tag(ClientTests.TAG) @Tag(MediumTests.TAG)`.
- JVM: surefire default `-Xmx2200m` (`pom.xml:728,739`) is enough. Run with `-Dsurefire.Xmx=2200m` to be explicit.

> **A1 (2026-12-07, stage-4 audit; replaces the B2a paths, build and run command).** Node `pc99`, run folder
> `R=/mydata/jingsong-s4-hbase/hbase.client.write.buffer-mutate-writeBufferSize-run1` (local disk). Source copy: from
> pc63 `<repo>/experiments/capacity-enforcement-exp/hbase/stage4-runtime-verification/jingsong/copy-source.sh pc99:$R/src`
> (replaces `rsync ~/hbase-2.6.7` and `$W`). **No `install`** from the copy: every `2.6.7` module is already in `~/.m2`
> from the node's base build (environment.md §3), so the `mvn -pl hbase-client -am install` line is dropped. The test
> file is copied from the harness into `$R/src/hbase-client/src/test/java/org/apache/hadoop/hbase/client/`. Run, Maven
> online, JDK 8 (`export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64`):
> `cd $R/src && mvn -B -pl hbase-client test -Dtest=TestAsyncBufferedMutatorHeldMemory -Dhadoop.profile=3.0 -DfailIfNoTests=false -Dsurefire.failIfNoSpecifiedTests=false -Dsurefire.Xmx=2200m 2>&1 | tee $R/logs/unit-mvn.log`.
> Surefire JVM options come from `argLine` = `${hbase-surefire.argLine}` (`pom.xml:739-743,785`): `-Xmx${surefire.Xmx}`
> (2200m) `-Xms1000m`; no GC flag, so JDK 8's default Parallel collector. The test prints one `ENV` line (java.version,
> `Runtime.maxMemory()`, GC bean names) to confirm heap and GC from inside. The class is tagged `MediumTests`, so it runs
> in surefire's `secondPartTestsExecution` only (the first execution filters `SmallTests`, `pom.xml:718-719`). Pass/fail
> is read from the surefire counts (`Tests run / Failures / Errors` in `target/surefire-reports/*.txt`), not Maven's exit
> code. The test writes its reading lines to stdout and to `hbase-client/target/heldmem-readings.txt`.
> JUnit 5 is correct for 2.6.7 (JUnit 4 is banned by the enforcer, `pom.xml:2269-2280`).

**B2b. Knobs.**
- `writeBufferSize` X ∈ {64 KiB, 2 MiB (the default), 64 MiB}, passed as the constructor's `writeBufferSize` argument. This is the same value the builder would pass from `hbase.client.write.buffer`. For one case (X = 2 MiB), also build the mutator through the real configuration path to show the key reaches the check: `new AsyncBufferedMutatorBuilderImpl(new AsyncConnectionConfiguration(conf), tableBuilderMock, timer)` with `conf.setLong("hbase.client.write.buffer", 2097152)`, then assert `getWriteBufferSize() == 2097152`.
- Downstream mode ∈ {`stalled`, `fast`}. Values cover two orders of magnitude around the default; 64 MiB is still well below the workload total.
- Other constructor arguments:
  - `periodicFlushTimeoutNs = 0` (default, off);
  - `maxMutations = -1` (default, off);
  - `maxKeyValueSize = 10485760` (default);
  - timer `new HashedWheelTimer()` (stopped in `@AfterEach`).

**B2c. Workload.**
> *A2 (2026-12-07): stubs, order, heap readings and output lines are made exact; see A2 after B2e.*
- Single-thread loop of N = 200,000 calls to `mutate(put)`. Each put is a unique 8-byte row, family `f`, qualifier `q`, value 1,024 random bytes.
- Compute h = `put.heapSize()` once and print it; it should be roughly 1.1–1.4 KiB. Total ΣH = N·h ≈ 230–280 MiB, which is 3.5× to 4,000× the limit values, so the limit is crossed many times for each X.
- Overshoot sub-case: a single `mutate(list)` with K = ceil(10·X / h) puts, run for X = 2 MiB.
- Mock `AsyncTable<?> table = mock(AsyncTable.class)` with `when(table.batch(anyList())).thenAnswer(...)`:
  - **stalled**: record the batch (keep a reference to the mutation list, as `AsyncBatchRpcRetryingCaller` does) and return one new, never-completed `CompletableFuture` per element.
  - **fast**: return `CompletableFuture.completedFuture(null)` per element and keep no reference.

**B2d. Observables and instruments.**
- After every `mutate` returns: `bufferedSize`, read by reflection (`Field f = AsyncBufferedMutatorImpl.class.getDeclaredField("bufferedSize"); f.setAccessible(true)`, read while holding `mutator.lock`). Record the maximum, `maxBufferedAfterReturn`.
- Pre-drain peak: `bufferedSize` before the call plus that call's heap, computed in the test.
- For each batch the mock receives: Σ `heapSize` and the number of elements.
- `inFlight` = Σ heap of recorded batches whose futures are not complete.
- `held` = `bufferedSize + inFlight`.
- Heap check: `MemoryMXBean.getHeapMemoryUsage().getUsed()` after `System.gc()` twice plus a 500 ms sleep, at baseline and after the loop. This is coarse.
- Not directly observable: the real JVM object footprint versus the `heapSize` estimate. The heap reading covers that gap only approximately.

**B2e. Procedure.**
1. Write the test as described. Use `@ParameterizedTest` over X ∈ {65536, 2097152, 67108864} × mode ∈ {stalled, fast}, plus `@Test overshootSingleList` and `@Test keyReachesCheck`. Print one line per case: `X mode N h batches maxBatchHeap minBatchHeap maxBufferedAfterReturn inFlight held heapDelta`.
2. Run: `cd $W/src && mvn -pl hbase-client test -Dtest=TestAsyncBufferedMutatorHeldMemory -Dhadoop.profile=3.0 -Dsurefire.Xmx=2200m`.
3. Collect the printed lines from `hbase-client/target/surefire-reports/*TestAsyncBufferedMutatorHeldMemory-output.txt`.
4. Clear the stalled batch lists between cases (in `@AfterEach`) so cases do not add up.

> **A2 (2026-12-07, stage-4 audit; makes B2b–B2e exact, and removes a retained copy the filed harness would add).**
> - **No Mockito for the table.** A Mockito mock records every invocation with its arguments for `verify`, so a
>   `mock(AsyncTable.class)` would keep every batch list (every Put) reachable in **fast** mode too, and fast mode would
>   look like stalled mode. The table and the table builder are `java.lang.reflect.Proxy` stubs instead (same contract:
>   `batch(List)` returns one future per element; stalled keeps the list and the returned futures, as
>   `AsyncBatchRpcRetryingCaller.java:101-103,168-184` does; fast returns `completedFuture(null)` per element and keeps
>   only counters: number of batches, Σ heap, min/max batch heap).
> - **Order and isolation.** `@ParameterizedTest` over X ∈ {65536, 2097152, 67108864} ascending, each X stalled then fast,
>   then `overshootSingleList`, then `keyReachesCheck` (`@TestMethodOrder(OrderAnnotation)`). Each case: a fresh
>   `HashedWheelTimer`, a fresh stub, a fresh mutator; `@AfterEach` drops the recorded batches and stops the timer.
> - **Workload.** Puts are built inside the loop (row = 8-byte big-endian index, `f:q`, 1,024 random bytes from a seeded
>   `Random`); the loop calls `mutate(put)` and discards the returned future. h = `heapSize()` of the first Put; the test
>   checks that every Put has the same heapSize (instrument check `hVar=0`).
> - **Heap readings.** Baseline: `System.gc()` twice, 500 ms sleep, `MemoryMXBean` heap used, taken after the stub and
>   mutator exist and before the first `mutate`. End: the same, after the loop, while the mutator and stub are still
>   referenced (they are used after the reading). heapDelta = end − baseline.
> - **Instrument check (known answer).** After each return the test compares the reflected `bufferedSize` (read under
>   `mutator.lock`) with its own model (running sum, reset to 0 when it reaches ≥ X); `bufMismatch` counts differences and
>   must be 0.
> - **Overshoot.** Fresh mutator, X = 2 MiB, stalled stub; one `mutate(list)` of K = ceil(10·X/h) puts. Records batches,
>   Σ batch heap, `bufferedSize` after return.
> - **keyReachesCheck.** `conf = HBaseConfiguration.create(); conf.setLong("hbase.client.write.buffer", 2097152)`;
>   `new AsyncBufferedMutatorBuilderImpl(new AsyncConnectionConfiguration(conf), <Proxy AsyncTableBuilder whose build()
>   returns a fast stub>, timer).build()`; records `getWriteBufferSize()` and the 1-based index i1 of the `mutate` call on
>   which the first batch is sent (predicted i1 = ceil(2097152/h)).
> - **Output lines:** `ENV …`; per case `CASE X= mode= N= h= hVar= batches= maxBatchHeap= minBatchHeap=
>   maxBufferedAfterReturn= bufferedEnd= inFlight= held= bufMismatch= heapBase= heapEnd= heapDelta=`; `OVERSHOOT X= K= h=
>   batches= batchHeap= bufferedAfterReturn=`; `KEY wbs= h= i1= i1Pred=`. The test asserts only the instrument checks
>   (hVar = 0, bufMismatch = 0), never a prediction.

**B2f. Predictions.** h is the measured per-Put heap and N = 200,000.

| X | mode | maxBufferedAfterReturn | each batch heap | inFlight at end | held at end | heapDelta |
|---|---|---|---|---|---|---|
| 64 KiB | stalled | < 64 KiB | in [X, X+h) | ≥ N·h − X | = N·h exactly | ≥ 0.8·N·h |
| 2 MiB | stalled | < 2 MiB | in [X, X+h) | ≥ N·h − X | = N·h exactly | ≥ 0.8·N·h |
| 64 MiB | stalled | < 64 MiB | in [X, X+h) | ≥ N·h − X | = N·h exactly | ≥ 0.8·N·h |
| any | fast | < X | in [X, X+h) | 0 | < X | ≤ X + 8 MiB |

- The number of batches is ≈ floor(N·h / X), so it depends on X, but held memory in stalled mode does not.
- Overshoot test: exactly one batch is sent, with heap = K·h ≈ 10·X, and `maxBufferedAfterReturn` = 0.
- keyReachesCheck: `getWriteBufferSize() == 2097152`, and the first batch is sent on the call that brings the heap to ≥ 2,097,152.

> **A3 (2026-12-07, stage-4 audit; retained-copy count and noise allowance, before any reading).** Every place a Put's
> bytes are held on the unit-tier path, from the source:
> 1. The Put object graph (Put, row `byte[8]`, family `TreeMap` and entry, family `byte[1]`, cell `ArrayList` and its
>    array, `KeyValue` and its backing `byte[1054]`), all counted by `heapSize()` (`Mutation.java:441-467`,
>    `KeyValue.java:2235-2247`). JVM arithmetic (64-bit, compressed oops, 8-byte alignment) gives about 1,360 B per Put; the
>    backing array (1,072 B) dominates and is counted exactly, so real/estimate is taken as within [0.9, 1.15].
> 2. While buffered: one user `CompletableFuture` per Put (`AsyncBufferedMutatorImpl.java:168`) in `futures` (`:205`)
>    plus two `ArrayList` slots with growth slack (`:204-205`): about 40 B per Put (≈ 3 % of h).
> 3. After a drain, stalled only: the stub's future per element, the listener completion node and lambda
>    (`:152-160`), the batch list (`:128`): about 100 B per Put; all add to heap.
> 4. `mutate(Mutation)` builds a singleton list and a one-element futures list (`AsyncBufferedMutator.java:59-60`,
>    `AsyncBufferedMutatorImpl.java:166`): garbage after return.
> 5. No serialized copy (no RPC in the unit tier). Mockito invocation records are excluded by A2.
>
> Amended bands (replace the fast row's heapDelta and fix the noise allowance; the stalled rows are unchanged because
> every extra copy only adds and real/estimate ≥ 0.9 keeps heapDelta ≥ 0.8·N·h):
> - **Stalled, each X:** `maxBufferedAfterReturn` < X; batches ≥ 1, each batch heap in [X, X+h); `inFlight` ≥ N·h − X;
>   `held` = N·h exactly; heapDelta ≥ 0.8·N·h.
> - **Fast, each X (positive control: the cap binds when downstream drains):** `maxBufferedAfterReturn` < X; each batch
>   heap in [X, X+h); `inFlight` = 0; `held` = `bufferedEnd` < X; heapDelta ≤ 1.25·`bufferedEnd` + 8 MiB (so ≤ 1.25·X +
>   8 MiB: 8.1 MiB at 64 KiB, 10.5 MiB at 2 MiB, 88 MiB at 64 MiB). 1.25 = real/estimate 1.15 plus item 2; 8 MiB =
>   JVM/instrument noise (surefire/JUnit/logging objects created between the two readings, `MemoryMXBean` granularity
>   after a full collection).
> - **Overshoot:** exactly one batch, heap = K·h, `bufferedAfterReturn` = 0.
> - **keyReachesCheck:** `getWriteBufferSize()` = 2097152 and i1 = ceil(2097152/h).

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| Stalled: `held` = N·h and heapDelta ≥ 0.8·N·h for all three X, while `maxBufferedAfterReturn` < X | Claim confirmed: the limit bounds only the unsent buffer; total held follows N, not X |
| Stalled: `held` or heapDelta stays ≤ about X + h (e.g. `mutate` blocks, throws, or completes futures exceptionally once in-flight exceeds something) | Claim refuted: some back-pressure bounds held memory |
| Stalled: held grows roughly in proportion to X (e.g. 64 MiB case ≫ 2 MiB case beyond the X residual) | Claim refuted: usage follows the knob |
| Fast: held < X and heapDelta ≤ X + 8 MiB, while stalled moves to ≈ N·h | Positive control worked: the same workload moves heap only when downstream does not drain; claim confirmed |
| Fast mode also shows a large heapDelta | Test harness retains objects (a bug); result not valid, fix and rerun |
| No batch is ever sent (the limit is never reached) | Workload or knob wrong; not confirmed |
| Overshoot: a single batch ≈ 10·X | Confirms bypass (a) |

> **A4 (2026-12-07, stage-4 audit; verdict words and the missing rows; the claim and predictions are unchanged).** The
> unit verdict is the first row that matches, in this order:
>
> | # | Observation | Verdict (effect) |
> |---|---|---|
> | U-I | An instrument check fails (`bufMismatch` ≠ 0, `hVar` ≠ 0), surefire reports an error, or a case is missing | Invalid (fix, amend, restart the tier) |
> | U-N1 | Any arm sends no batch (limit never reached), or keyReachesCheck fails (`getWriteBufferSize()` ≠ 2097152 or i1 ≠ ceil(2097152/h)) | Not confirmed |
> | U-R1 | Stalled, any X: `held` ≤ X + h, or heapDelta ≤ 1.25·(X + h) + 8 MiB (mutate blocks, throws, or fails futures; some back-pressure bounds held memory) | Refuted — caps |
> | U-R2 | Stalled: some arm's heapDelta < 0.8·N·h and the three heapDeltas increase with X (usage follows the knob) | Refuted — caps |
> | U-X | Fast, any X: `held` ≥ X or heapDelta > 1.25·`bufferedEnd` + 8 MiB (harness retains objects) | Invalid (harness bug; fix, amend, restart) |
> | U-C | All three stalled arms meet the A3 stalled bands **and** all three fast arms meet the A3 fast bands (the counter is capped and follows X, the real heap does not follow X when downstream stalls) | **Confirmed — does not cap** |
> | U-N2 | Anything else (a mix, e.g. `held` = N·h but heapDelta < 0.8·N·h without the U-R2 pattern) | Not confirmed |
>
> Overshoot (secondary; does not change the verdict): one batch of K·h with `bufferedAfterReturn` = 0 → bypass (a)
> observed, recorded as a finding; otherwise the Ground's overshoot sentence is reported as not holding (section D).

**B2h. Controls.**
- Fast mode: same workload, a downstream that drains. It rules out the test harness or Put generation as the source of held memory.
- The keyReachesCheck case shows the configuration key, not only the constructor argument, sets the operand.
- The stalled mock holds references exactly as the real caller does (`AsyncBatchRpcRetryingCaller.java:101,103`). The cluster tier removes this modelling assumption.
- `held` is computed from `heapSize`, the same estimate the check uses, so the comparison with X is like for like.

### B3. Cluster tier

**B3a. Environment and build.**
- One Linux host with ≥ 12 GiB free RAM and ≥ 20 GiB free local disk under `$W`. Pseudo-distributed, on the local filesystem (no HDFS).
- Daemons, separate JVMs: HMaster, one RegionServer, HBase-managed ZooKeeper (`HQuorumPeer`). The RegionServer must be its own process so it can be paused alone; standalone mode puts everything in one JVM and cannot be used.
- Build, from `$W/src` (a copy, not the shared tree):
  ```
  mvn clean install -DskipTests -Dhadoop.profile=3.0
  mvn package assembly:single -DskipTests -Dhadoop.profile=3.0
  tar xzf hbase-assembly/target/hbase-2.6.7-bin.tar.gz -C $W
  export HBASE_HOME=$W/hbase-2.6.7
  ```
- `$HBASE_HOME/conf/hbase-site.xml`:
  - `hbase.cluster.distributed=true`
  - `hbase.rootdir=file://$W/data/hbase`
  - `hbase.tmp.dir=$W/tmp`
  - `hbase.zookeeper.property.dataDir=$W/zk`
  - `hbase.zookeeper.quorum=localhost`
  - `hbase.unsafe.stream.capability.enforce=false`
  - leave `hbase.rpc.timeout` at 60000 and `zookeeper.session.timeout` at 90000 (defaults)
- `$HBASE_HOME/conf/hbase-env.sh`:
  - `export HBASE_HEAPSIZE=2G`
  - `export HBASE_LOG_DIR=$W/logs`
  - `export HBASE_PID_DIR=$W/pids`
  - `export HBASE_MANAGES_ZK=true`
  - JDK 8: `export JAVA_HOME=...`
- Ports: defaults 2181, 16000, 16010, 16020, 16030. Check that they are free with `ss -ltn`. If they are taken, change `hbase.zookeeper.property.clientPort`, `hbase.master.port`, `hbase.master.info.port`, `hbase.regionserver.port`, `hbase.regionserver.info.port`.
- Client probe `WbProbe.java` in `$W/probe/` (outside the source tree). Compile with `javac -cp "$($HBASE_HOME/bin/hbase classpath)" WbProbe.java`. Run with:
  ```
  java -Xms3g -Xmx3g -XX:+AlwaysPreTouch -XX:MaxDirectMemorySize=3g -XX:NativeMemoryTracking=summary -cp "$($HBASE_HOME/bin/hbase classpath):$W/probe" WbProbe <mode> <X> <N> <rsPid>
  ```
  `-Xms=-Xmx` with `AlwaysPreTouch` makes the heap resident from the start, so RSS growth shows off-heap growth.

> **A5 (2026-12-07, stage-4 audit; replaces the B3a build, paths and `hbase-env.sh` edits with the node's environment).**
> No build: the node's built distribution is copied (environment.md §3–4): `cp -a /mydata/jingsong-s4-hbase/hbase-2.6.7
> $R/hbase; cp -r $R/hbase/conf $R/conf`, with `R` as in A1. In `$R/conf/hbase-site.xml` only `hbase.tmp.dir` →
> `$R/tmp` and `hbase.cluster.distributed` → `true` are changed (`hbase.rootdir` and the ZooKeeper `dataDir` follow
> `hbase.tmp.dir`, replacing `$W/data/hbase` and `$W/zk`; quorum `localhost` and `hbase.unsafe.stream.capability.enforce=false`
> are already the defaults/shipped values). `hbase-env.sh` is not edited; the run shell exports
> `JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64 HBASE_CONF_DIR=$R/conf HBASE_LOG_DIR=$R/logs HBASE_PID_DIR=$R/pids
> HBASE_HEAPSIZE=2G` (the case's 2 GiB daemon heap, set explicitly; the shipped default on these nodes is 30 GiB per JVM),
> with no `hadoop` on `PATH` and `HADOOP_HOME` unset. The probe lives in `$R/probe/` (copied from the harness), compiled
> with JDK 8 `javac -cp "$($R/hbase/bin/hbase classpath)"`, run with the B3a flags plus `-XX:+UseParallelGC` (JDK 8's
> default, stated). Node `pc99` has 125 GiB RAM, 32 cores, `/mydata` 688 GB free. Ports 2181/16000/16010/16020/16030
> must be free (`ss -ltn`). ZooKeeper's session limit: `HQuorumPeer.java:150` sets `maxSessionTimeout` to
> `zookeeper.session.timeout` (90 s), so the RS session survives a pause < 90 s.

**B3b. Knobs.**
> *A6 (2026-12-07): the knob values, case list and order are amended; see A6 after B3e.*
- `hbase.client.write.buffer` X ∈ {2097152 (default), 67108864}. The probe sets it in its own client `Configuration` before `ConnectionFactory.createAsyncConnection(conf)` and prints `mutator.getWriteBufferSize()` to confirm. This is client-side only: no daemon restart, a new client process per value.
- `mode`:
  - `async`: `AsyncBufferedMutator` from `conn.getBufferedMutator(TableName.valueOf("wb"))`.
  - `sync`: positive control, `Connection.getBufferedMutator("wb")` with the same configuration.
  - `async-live`: async mode with the RegionServer not paused.

**B3c. Workload.**
1. Once: `echo "create 'wb','f'" | $HBASE_HOME/bin/hbase shell -n` (one region).
2. The probe warms the region-location cache with one `AsyncTable.put` and `join()`. `hbase:meta` lives on the same RegionServer, so no lookup may be needed during the pause.
3. It records the baseline, then runs `kill -STOP <rsPid>` through `ProcessBuilder`.
4. It submits N = 400,000 Puts: row = 8-byte big-endian index, `f:q`, 1,024-byte random value, h ≈ 1.1–1.4 KiB, so ΣH ≈ 450–560 MiB. That is ≥ 7× the 64 MiB limit and ≥ 200× the 2 MiB limit. It keeps no references, only `AtomicLong` counters via `whenComplete`.
   - In `sync` mode a producer thread runs the loop, and the main thread samples at t = 20 s.
5. It measures, then runs `kill -CONT <rsPid>`. The pause lasts ≤ 30 s: below the 60 s RPC timeout (no retries pile up) and the 90 s ZooKeeper session timeout (the RS is not declared dead). Generating 400k Puts takes a few seconds, so all of them are submitted inside the window.
6. Then `mutator.flush()`, wait until completed + failed = N (limit 300 s), measure again, and close.
7. Total run time per case is about 1–2 minutes.

**B3d. Observables and instruments.**
- In the probe:
  - heap used after `System.gc()` ×2 (MemoryMXBean), at baseline (B), at the end of submission while paused (P), and after completion (E);
  - Puts accepted by `mutate` before t = 20 s (sync mode);
  - ΣH from `heapSize()`;
  - `bufferedSize` by reflection (secondary).
- Outside the probe, at point P (the probe prints `MEASURE <pid>` and sleeps 8 s):
  - `jcmd <pid> GC.class_histogram | egrep 'org.apache.hadoop.hbase.client.Put$|org.apache.hadoop.hbase.KeyValue$'`, giving the instance count of live Puts;
  - `grep VmRSS /proc/<pid>/status`;
  - `jcmd <pid> VM.native_memory summary`, informational.
- RegionServer state: `jps`, and `cat /proc/<rsPid>/status | grep State` (T = stopped).
- Not observable directly: Netty's own direct-memory accounting (the shaded Netty may allocate outside `BufferPoolMXBean`). RSS growth stands in for it and is secondary to the claim.

**B3e. Procedure.**
1. `$HBASE_HOME/bin/start-hbase.sh`. Wait until `jps` shows `HMaster`, `HRegionServer`, `HQuorumPeer` and `echo status | hbase shell -n` reports 1 live server.
2. Create the table (B3c step 1). Get the RS pid: `RS=$(cat $W/pids/hbase-$USER-regionserver.pid)`.
3. For each (mode, X) in [(async, 2 MiB), (async, 64 MiB), (sync, 2 MiB), (sync, 64 MiB), (async-live, 2 MiB)]:
   - run the probe (B3a command) with `$RS`;
   - when it prints `MEASURE`, take the jcmd and `/proc` readings;
   - let it finish;
   - check the RS is back to state S/R;
   - `echo "truncate 'wb'" | hbase shell -n` between cases.
4. Safety: if the probe dies, run `kill -CONT $RS` by hand at once. Keep a shell trap `trap "kill -CONT $RS" EXIT` in the wrapper script.
5. `$HBASE_HOME/bin/stop-hbase.sh`, `$HBASE_HOME/bin/hbase-daemon.sh stop zookeeper` if still running, then `jps` must show none of HMaster/HRegionServer/HQuorumPeer/WbProbe.

> **A6 (2026-12-07, stage-4 audit; B3b–B3e made exact and runnable on the node; the third knob value added).**
> - **Knob values:** X ∈ {65536, 2097152 (default), 67108864}, so the cluster tier also has three values including the
>   default (audit group A). **Cases, in order:** (async, 2 MiB), (async, 64 MiB), (async, 64 KiB), (sync, 2 MiB),
>   (sync, 64 MiB), (sync, 64 KiB), (async-live, 2 MiB). N = 400,000 in each.
> - **Daemons:** `start-hbase.sh` / `stop-hbase.sh` ssh to localhost, which fails on these nodes (environment.md §4), so
>   each daemon is started with `$R/hbase/bin/hbase-daemon.sh start zookeeper|master|regionserver`; ready when the master
>   log has `Master has completed initialization` and `status` in `hbase shell -n` shows `1 servers`. Stop:
>   `hbase master stop --shutDownCluster`, then `hbase-daemon.sh stop zookeeper`; then
>   `ps -eo user,pid,comm | awk '$3=="java"'` prints nothing and none of the five ports listens. RS pid:
>   `$R/pids/hbase-$USER-regionserver.pid`.
> - **Probe order:** create the connection (async: `ConnectionFactory.createAsyncConnection(conf).get()`; sync:
>   `ConnectionFactory.createConnection(conf)`) → warm the location cache with one put of row `warm` (async
>   `AsyncTable.put(..).join()`, sync `Table.put`) → build the mutator and print `getWriteBufferSize()` → `System.gc()` ×2,
>   500 ms → **B** → `kill -STOP <rsPid>` → submit.
>   - async / async-live: the main thread runs the N-put loop (no references kept; counters `completed`/`failed` via
>     `whenComplete`); **P** is taken right after the last `mutate` returns, with the accepted count (= calls returned)
>     and the reflected `bufferedSize`.
>   - sync: a producer thread runs the loop and increments `accepted` **before** each `mutate` call; the main thread takes
>     **P** at t = 20 s after the STOP.
>   - Then the probe prints `MEASURE <pid>` and sleeps 8 s while the wrapper takes `jcmd <pid> GC.class_histogram`
>     (lines for `org.apache.hadoop.hbase.client.Put` and `org.apache.hadoop.hbase.KeyValue`), `VmRSS`,
>     `jcmd <pid> VM.native_memory summary`, and `State` of the RS from `/proc/<rsPid>/status` (must be `T`).
>   - Then `kill -CONT`; the probe prints the STOP→CONT duration (valid only if < 55 s: below the 60 s RPC timeout and
>     the 90 s ZooKeeper session). async-live has no STOP/CONT.
>   - Completion: async `flush()` and wait until completed + failed = N (300 s limit); sync: the producer finishes, then
>     `flush()`; then **E** (GC ×2) and close. The probe prints `RESULT` lines with every reading.
> - **Between cases:** `truncate 'wb'` through `hbase shell -n`; the wrapper checks the RS state is back to S/R. The wrapper
>   keeps `trap 'kill -CONT $RS' EXIT`.

**B3f. Predictions.** ΣH ≈ N·h, computed by the probe.
> *A7 (2026-12-07): numeric bands and verdict rows; see A7 after B3g.*

| Case | Puts accepted before measure | Live `Put` instances at P | Heap P − B | Heap E − B |
|---|---|---|---|---|
| async, 2 MiB | N (400,000) within the window | ≥ 0.95·N | ≥ 0.8·ΣH (≈ 0.4–0.5 GiB) | ≤ 32 MiB |
| async, 64 MiB | N | ≥ 0.95·N | ≥ 0.8·ΣH, within ±10% of the 2 MiB case | ≤ 32 MiB |
| sync, 2 MiB (control) | ≤ ~2·X/h + 1 per-request batch (≈ a few thousand) | ≤ a few thousand | ≤ 2·X + 16 MiB | ≤ 32 MiB |
| sync, 64 MiB (control) | ≈ X/h to 2·X/h (≈ 50k–110k) | the same order | ≈ X to 2·X + 16 MiB (64–150 MiB) | ≤ 32 MiB |
| async-live | N, completes | small; not paused, so taken mid-run is informational | well below ΣH if the RS keeps up | ≤ 32 MiB |

- RSS growth P − B in async mode: of the order of N × 1 KiB (encoded cells queued in the Netty outbound buffer). Informational only, not a pass criterion.
- In sync mode, heap at P grows with X (≈ 30× between the two values). In async mode it does not.

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| Async: heap P − B ≥ 0.8·ΣH and live Puts ≈ N for both X, the two within ±10% | Claim confirmed: client heap does not follow `hbase.client.write.buffer` |
| Async: P − B ≤ about 2·X + 16 MiB, or accepted Puts stall near X/h | Claim refuted: some back-pressure bounds memory on the async path |
| Async: P − B scales with X (64 MiB case ≫ 2 MiB case) | Claim refuted: usage follows the knob |
| Sync control: P − B bounded near X and growing with X, while async is ≈ ΣH | Positive control worked: the same workload and pause move heap where a cap binds; claim confirmed |
| Sync control also grows to ≈ ΣH | Control failed (the pause did not block flushes, or the measurement is wrong); not confirmed |
| Async futures fail early (e.g. `ServerTooBusyException`, `CallTimeoutException`) and P − B is small | Pause too long or a threshold is set; check the configuration and the pause length, then rerun; not confirmed |
| E − B not back near the baseline | A leak, a different finding; record it |
| The probe hits `OutOfMemoryError` in async mode at larger N | Consistent with the claim (unbounded held memory); record N at failure |

> **A7 (2026-12-07, stage-4 audit; retained-copy count, numeric bands and verdict rows for B3f/B3g, before any reading).**
> Retained per Put on the async cluster path: the Put graph (≈ h, real/estimate 0.9–1.15, as A3); the mutator's user
> future (buffered part); per drained batch the `AsyncBatchRpcRetryingCaller` `Action`, its future and an
> `IdentityHashMap` slot (`AsyncBatchRpcRetryingCaller.java:168-184`), the `sendBatch` listener
> (`AsyncBufferedMutatorImpl.java:152-160`), the `MutationProto` metadata (row copy) in the `MultiRequest` held by the RPC
> `Call` until it completes; the encoded cell block goes to a pooled Netty buffer (`NettyRpcDuplexHandler.java:75`,
> `ctx.alloc()`, direct by default), off-heap, so it shows in RSS/NMT (informational) and not in heap. All heap extras
> add, so the lower bound 0.8·ΣH holds; between arms the extras differ only for the unsent part (≤ 64 MiB of ΣH ≈
> 500 MiB, extras ≤ 25 % of h → ≤ 3.3 % of ΣH), so ±10 % between arms stays. Sync path: the buffered Puts (≤ X + h,
> `BufferedMutatorImpl.java:204-207,291-309`) and, for the submitted part (≤ 4 MiB per request,
> `SimpleRequestController.java:66,84`), the AsyncProcess action objects and protobufs; allowance ×1.5 plus 16 MiB noise
> (classic-connection lazy objects such as the HTable pool, GC accounting).
>
> Bands (ΣH = N·h with the probe's h; N = 400,000):
> - **async, each X:** accepted at P = N; live `Put` at P ≥ 0.95·N; heap P − B ≥ 0.8·ΣH; P − B of the 64 KiB and
>   64 MiB arms within ±10 % of the 2 MiB arm.
> - **sync, each X (positive control):** accepted at P ∈ [floor(X/h)+1, floor(X/h)+2]; live `Put` at P ≤ 1.05·X/h + 100;
>   heap P − B ≤ 1.5·X + 16 MiB.
> - **async-live:** completed = N, failed = 0 (informational).
> - **E − B ≤ 32 MiB** in every arm: informational; a miss is recorded as a finding (leak row), it does not decide.
> - RSS and NMT: informational.
>
> Validity for every paused arm: RS `State` = T at MEASURE, STOP→CONT < 55 s, `getWriteBufferSize()` = X, no future
> failed before P, the RS alive after CONT (no session expiry; the RS log has no `ABORTING`).
>
> | # | Observation | Verdict (effect) |
> |---|---|---|
> | C-I | A validity condition fails, or the probe dies before P | Invalid |
> | C-N1 | Async futures fail before P (`ServerTooBusyException`, `CallTimeoutException`) | Not confirmed |
> | C-R1 | Any async arm: accepted at P < N (the producer blocked), or P − B ≤ 1.5·X + 16 MiB, or live Puts ≤ 1.05·X/h + 100 (back-pressure bounds memory) | Refuted — caps |
> | C-R2 | Async: some arm < 0.8·ΣH and P − B increases with X (usage follows the knob) | Refuted — caps |
> | C-N2 | Sync control fails: any sync arm outside its band (e.g. grows towards ΣH; the pause did not block flushes) | Not confirmed |
> | C-C | All three async arms meet their bands **and** all three sync arms meet theirs (accepted ≈ X/h follows X) | **Confirmed — does not cap** |
> | C-N3 | Anything else (a mix, e.g. async ≥ 0.8·ΣH but the ±10 % or the histogram band missed) | Not confirmed |

**B3h. Controls.**
- The sync `BufferedMutator` gets the same key, workload and pause and blocks (`BufferedMutatorImpl.java:309`). It shows the pause really stalls writes and that a write-buffer cap binds when back-pressure exists.
- `async-live` with no pause shows the held memory is caused by the stalled server, not by the probe itself.
- `getWriteBufferSize()` is printed to show the key took effect.
- The probe keeps no references to Puts or futures, so live `Put` instances can only be held by HBase client code.
- The Put class histogram separates mutation memory from other heap growth.
- The location cache is warmed before the pause, so no meta-lookup stalls are mistaken for mutator behaviour.

**B4. Risks and cleanup.**
- **Disk:** everything under `$W` on local disk: source copy about 1.5 GiB, `~/.m2` about 2–3 GiB, data under 1 GiB. Nothing goes on shared storage. Delete `$W` when done (keep the results).
- **Memory:** RS 2 GiB, Master 2 GiB (the `HBASE_HEAPSIZE` default applies to both), ZooKeeper about 0.2 GiB, probe 3 GiB heap plus up to about 1 GiB off-heap, for a total of about 9 GiB. Lower N and `-Xmx` together on a smaller host.
- **The SIGSTOP pause** must always be followed by SIGCONT (trap in the wrapper). It must last under 90 s, or the RS session expires and the Master starts recovery. If that happens, stop everything, delete `$W/data $W/zk`, and restart.
- **Ports:** see B3a.
- **Unit tier:** no daemons, but it runs in the copied tree only. `mvn clean` there when done.
- **Leftovers:** `jps` must show no `HMaster`, `HRegionServer`, `HQuorumPeer`, `WbProbe` or surefire JVM. `pgrep -u $USER -f hbase` must be empty.

## C. Sources read

- hbase-client/src/main/java/org/apache/hadoop/hbase/client/AsyncBufferedMutatorImpl.java
- hbase-client/src/main/java/org/apache/hadoop/hbase/client/AsyncBufferedMutator.java
- hbase-client/src/main/java/org/apache/hadoop/hbase/client/AsyncBufferedMutatorBuilderImpl.java
- hbase-client/src/main/java/org/apache/hadoop/hbase/client/AsyncConnectionConfiguration.java
- hbase-client/src/main/java/org/apache/hadoop/hbase/client/ConnectionConfiguration.java
- hbase-client/src/main/java/org/apache/hadoop/hbase/client/AsyncConnectionImpl.java (getBufferedMutatorBuilder)
- hbase-client/src/main/java/org/apache/hadoop/hbase/client/ConnectionUtils.java (validateMutation)
- hbase-client/src/main/java/org/apache/hadoop/hbase/client/Mutation.java (heapSize)
- hbase-client/src/main/java/org/apache/hadoop/hbase/client/RawAsyncTableImpl.java (batch)
- hbase-client/src/main/java/org/apache/hadoop/hbase/client/AsyncBatchRpcRetryingCaller.java (fields, retry)
- hbase-client/src/main/java/org/apache/hadoop/hbase/client/BufferedMutatorImpl.java
- hbase-client/src/main/java/org/apache/hadoop/hbase/client/SimpleRequestController.java (grep)
- hbase-client/src/main/java/org/apache/hadoop/hbase/ipc/AbstractRpcClient.java
- hbase-client/src/main/java/org/apache/hadoop/hbase/ipc/NettyRpcDuplexHandler.java, NettyRpcConnection.java (grep)
- hbase-common/src/main/java/org/apache/hadoop/hbase/HConstants.java (grep)
- hbase-common/src/main/resources/hbase-default.xml
- hbase-server/src/test/java/org/apache/hadoop/hbase/client/TestAsyncBufferMutator.java
- hbase-client/src/test/java/org/apache/hadoop/hbase/client/TestBufferedMutatorParams.java (test conventions)
- hbase-client/pom.xml, pom.xml (test dependencies, surefire argLine)
- conf/hbase-env.sh

## D. Stage-4 feedback

**2026-12-07 (stage 4, run 1 on `pc99`; results file
`experiments/capacity-enforcement-exp/hbase/stage4-runtime-verification/jingsong/results/hbase.client.write.buffer-mutate-writeBufferSize--autonomous.md`).**

- **D1. Audit amendments** A1–A7 (2026-12-07, before any reading; frozen sha256
  `e4cf6262501d395abdd3ead61f96ae0dba1de145f543d4eeb22c00f3a033bb24`): node paths and per-case source copy without
  `install` (A1); `Proxy` stubs instead of a Mockito mock, which would have retained every batch in fast mode (A2);
  retained-copy count and the fast heap band ≤ 1.25·`bufferedEnd` + 8 MiB (A3); verdict rows (A4); the built distribution,
  `hbase-daemon.sh` per daemon, explicit 2 GiB daemon heap (A5); X = 64 KiB added to the cluster tier, exact probe steps
  (A6); cluster bands and verdict rows (A7).
- **D2. Verdicts:** unit **Confirmed — does not cap** (row U-C), cluster **Confirmed — does not cap** (row C-C).
  **Outcome class: true negative.** h = 1,360 B. Unit: stalled held = N·h = 272,000,000 B and heapDelta 1.10–1.12·N·h at
  64 KiB, 2 MiB and 64 MiB, while `bufferedSize` stayed < X and every batch was in [X, X+h); fast mode held < X. Cluster
  (RegionServer SIGSTOPped): async heap P − B 762–782 MB = 1.40–1.44·ΣH with all 400,000 Puts live at each X (within 2.6 %
  of each other); the sync `BufferedMutator` control blocked at exactly floor(X/h)+1 Puts with heap ≤ 50 MB.
- **D3. Owner call:** per check site (this file's `:207`) the effect is `does not cap`; per key, the sync path caps and the
  async path would be a bypass (`caps only on some paths`, false negative).
- **D4. Notes for the Ground:** the overshoot (bypass a) is observed exactly (one batch of K·h); the in-flight part also holds
  ≈ ΣH of direct memory (encoded cell blocks) beyond the heap the Ground names.

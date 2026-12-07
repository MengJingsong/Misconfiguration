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

**B2b. Knobs.**
- `writeBufferSize` X ∈ {64 KiB, 2 MiB (the default), 64 MiB}, passed as the constructor's `writeBufferSize` argument. This is the same value the builder would pass from `hbase.client.write.buffer`. For one case (X = 2 MiB), also build the mutator through the real configuration path to show the key reaches the check: `new AsyncBufferedMutatorBuilderImpl(new AsyncConnectionConfiguration(conf), tableBuilderMock, timer)` with `conf.setLong("hbase.client.write.buffer", 2097152)`, then assert `getWriteBufferSize() == 2097152`.
- Downstream mode ∈ {`stalled`, `fast`}. Values cover two orders of magnitude around the default; 64 MiB is still well below the workload total.
- Other constructor arguments:
  - `periodicFlushTimeoutNs = 0` (default, off);
  - `maxMutations = -1` (default, off);
  - `maxKeyValueSize = 10485760` (default);
  - timer `new HashedWheelTimer()` (stopped in `@AfterEach`).

**B2c. Workload.**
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

**B3b. Knobs.**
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

**B3f. Predictions.** ΣH ≈ N·h, computed by the probe.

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

none yet

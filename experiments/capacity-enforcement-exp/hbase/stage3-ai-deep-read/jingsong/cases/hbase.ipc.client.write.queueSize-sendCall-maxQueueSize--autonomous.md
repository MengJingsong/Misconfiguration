# hbase.ipc.client.write.queueSize — verification solution  <!-- file: cases/hbase.ipc.client.write.queueSize-sendCall-maxQueueSize--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | Given: [`BlockingRpcConnection.java:147`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-client/src/main/java/org/apache/hadoop/hbase/ipc/BlockingRpcConnection.java#L147) (`this.maxQueueSize = queueSize;` in the `CallSender` constructor). That line is an assignment, not an if statement. The check that uses it is [`BlockingRpcConnection.java:153`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-client/src/main/java/org/apache/hadoop/hbase/ipc/BlockingRpcConnection.java#L153) (`if (callsToWrite.size() >= maxQueueSize)` in `CallSender.sendCall`). That check is the enforcement point analysed here, and it gives the file name its `[function]` (`sendCall`) and `[operand]` (`maxQueueSize`). |
| Pinned source | `rel/2.6.7` |
| Session / date | autonomous stage-3 agent, 2026-12-07 |
| Estimate | `negative`. The key counts `Call` references that are waiting for one connection's optional writer thread. It does not bound the bytes of in-flight requests. Calls that were written but not yet answered (in the unbounded `calls` map) hold the same payload with no limit. Rejected calls are retried by the HBase client while it still holds their payload. The locking design means a stalled server makes the backlog pile up in blocked caller threads, not in the queue. The key only takes effect with two non-default settings: `BlockingRpcClient` and `hbase.ipc.client.specificThreadForWriting=true`. The only memory that follows the key is the `ArrayDeque` array allocated up front. It grows with the key, so it is not capped by it. |
| Ground | Usage is not bounded by the constraint. (1) It bounds a count, not bytes, and only covers the not-yet-written stage of a request's life. The written-but-unanswered stage is unbounded (`calls.put`, BlockingRpcConnection.java:742). (2) The queue is filled and drained under the connection monitor. The writer drains the whole queue while holding the monitor (BlockingRpcConnection.java:176-204) and releases it only in `wait()` when the queue is empty (L183). So when the network or server stalls, callers block at `synchronized sendRequest` (L855) holding their own payloads, and the queue does not grow. (3) A rejection is a plain retriable `IOException` (L154), so `AsyncRpcRetryingCaller` keeps the request and retries it (AsyncRpcRetryingCaller.java:163-180). (4) With default settings the code is not reached at all: `NettyRpcClient` is the default client (RpcClientFactory.java:70), and `callSender` is null unless the writer thread is enabled (BlockingRpcConnection.java:241-246). |

## A. Constraint trace

**A1. The constraint.**
- **Name:** `hbase.ipc.client.write.queueSize`.
- **Kind:** configuration key, read with `Configuration.getInt`.
- **First declared:** as a string literal at its only read site, [`BlockingRpcConnection.java:145`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-client/src/main/java/org/apache/hadoop/hbase/ipc/BlockingRpcConnection.java#L145): `int queueSize = conf.getInt("hbase.ipc.client.write.queueSize", 1000);`. There is no constant in `HConstants` or `RpcClient`.
- **`hbase-default.xml`:** no entry (checked `hbase-common/src/main/resources/hbase-default.xml`). The only default is the Java literal `1000`.
- **Unit:** number of `Call` objects (requests) in one connection's writer queue.
- **How to set it:** in the client process's `Configuration`. That means the client application's `hbase-site.xml` on its classpath, or `conf.setInt(...)` in code. It is read once per `BlockingRpcConnection`, when its `CallSender` is constructed (L242). A new value only applies to connections created afterwards, so in practice you restart the client or create a new `Connection` / `AsyncConnection`. There is no online refresh: the client is not a daemon, so `update_config` does not apply.
- **Which process reads it:** the HBase client library, in any JVM that uses `BlockingRpcClient`. That includes the application, and also HMaster/RegionServer when they act as RPC clients, but only if those daemons are configured with `BlockingRpcClient`.
- **Gating keys (needed for the check to exist):**
  - `hbase.rpc.client.impl` must be `org.apache.hadoop.hbase.ipc.BlockingRpcClient`. The default is `NettyRpcClient` (RpcClientFactory.java:36, 68-75).
  - `hbase.ipc.client.specificThreadForWriting` (`RpcClient.SPECIFIC_WRITE_THREAD`, RpcClient.java:39) must be `true`. The default is `false` (BlockingRpcConnection.java:241).

**A2. What it caps.**
- **Quantity compared:** `callsToWrite.size()`, the number of `Call` objects in the `ArrayDeque` of one `BlockingRpcConnection`'s `CallSender` that are not yet written (L140, L153). There is one connection per (user, service, server address) × `hbase.client.ipc.pool.size` (default 1; AbstractRpcClient.java:308-309).
- **Memory reached:** each queued `Call` holds its request message `param` and request `cells` (`CellScanner`) (Call.java:42, 47). So the queue indirectly holds those payloads in the client heap. The same payloads are also held by the caller's controller and callback (AbstractRpcClient.java:427-441).
- **Side effect:** the key also sizes the `ArrayDeque` backing array, which is allocated when the connection is created (L146). That is heap that grows with the key.

**A3. Mechanism.**
1. `AbstractRpcClient.callMethod` builds a `Call` (holding param and cells), checks the per-server concurrency counter (`hbase.client.perserver.requests.threshold`), gets or creates the connection, and calls `connection.sendRequest(call, hrc)` (AbstractRpcClient.java:409-458).
2. Creating the connection runs the constructor. If `specificThreadForWriting` is true, it creates `CallSender` (BlockingRpcConnection.java:241-243). That reads the key (L145), allocates `new ArrayDeque<>(queueSize)` (L146), and stores `maxQueueSize` (L147, the given line).
3. `sendRequest` is `synchronized` on the connection (L855). It calls `HBaseRpcControllerImpl.notifyOnCancel(cb, action)`, which runs `action.run(false)` synchronously in the caller's thread (HBaseRpcControllerImpl.java:270-278). That action schedules the timeout task (L878) and then calls `callSender.sendCall(call)` (L880).
4. **The check:** [`BlockingRpcConnection.java:153`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-client/src/main/java/org/apache/hadoop/hbase/ipc/BlockingRpcConnection.java#L153-L158) `if (callsToWrite.size() >= maxQueueSize)`.
   - **True:** it throws `IOException("Can't add <call> to the write queue. callsToWrite.size()=N")` (L154-155). That propagates out of `sendRequest` to `AbstractRpcClient.callMethod`, which catches it and calls `call.setException(toIOE(e))` (AbstractRpcClient.java:455-457). That fails the call through `onCallFinished` → `hrc.setFailed(wrapException(...))` (AbstractRpcClient.java:397-403) and cancels its timeout (Call.java:112-114).
     - The error is not a `DoNotRetryIOException`, so the async client's `AsyncRpcRetryingCaller.onError` schedules a retry while still holding the request (AsyncRpcRetryingCaller.java:163-180).
     - The blocking `Connection` path likewise retries through its retrying callers, and the user thread keeps the request.
   - **False:** `callsToWrite.offer(call)` and `notifyAll()` (L157-158).
5. **Writer thread:** `CallSender.run` holds the connection monitor for its whole loop (L176). It waits only when the queue is empty (L178-189), which is the only moment the monitor is released. Otherwise it polls and writes calls one after another (L191-196). `writeRequest` puts the call into the unbounded `calls` map before the socket write (L742) and writes it with `IPCUtil.write` (L746). A socket write can block for up to `hbase.ipc.client.socket.timeout.write` (default 60 s, RpcClient.java:48-51), and the monitor is held during that time.
6. **Consequences:**
   - **Bounded.** The queue can only grow during the window between a `notifyAll` and the writer reacquiring the monitor. Callers that win the monitor during that window add more calls.
   - **Never overshoots.** The size check and the `offer` happen under the same monitor, so the queue never exceeds `maxQueueSize`.
   - **Does not drain to zero while blocked.** While the writer is blocked writing to a slow or stalled peer, new callers block at `sendRequest` entry instead of queueing.
7. **Paths outside the check:**
   - **(a) Default configuration.** No writer thread exists (`callSender == null`), and the caller writes directly (L881-885). With the default `NettyRpcClient`, the whole class is unused.
   - **(b) Written-but-unanswered calls.** Calls in `calls` (L742) are not counted, and that map is unbounded. Each entry keeps `param` and `cells` until the response, a timeout (`callTimeout` removes it, L807-810) or connection close (L833-836).
   - **(c) Timed-out queued calls.** A call that times out while queued stays in `callsToWrite` and still counts. `callTimeout` only removes it from `calls`; the writer skips it later (L192).
   - **(d) Up-front array.** The `ArrayDeque` array is allocated at connection creation whatever the load. On JDK 8 the capacity is the next power of two above the key (1000 → 1024 slots). On JDK 11 it is key+1 slots. See A5.
   - **(e) Non-positive values.** `queueSize <= 0` rejects every call (size 0 ≥ 0).

**A4. Other consumers.** These use the same client heap outside this key's control:
- the `calls` map of written, unanswered calls (unbounded);
- the controllers and callbacks the caller holds (AbstractRpcClient.java:427-441);
- the async client's retry timer, holding retried requests (AsyncRpcRetryingCaller.java:140);
- application threads blocked at `sendRequest` with their own requests;
- the per-write cell block `ByteBuf` from `PooledByteBufAllocator.DEFAULT` (often direct memory, released after the write; L720-721, L756-758);
- the `BufferedOutputStream` and kernel socket buffers;
- `BufferedMutator` / `AsyncProcess` write buffers (`hbase.client.write.buffer`, `hbase.client.max.perserver.tasks`);
- the response path (`readResponse`, cell blocks).

The process-wide `hbase.client.perserver.requests.threshold` (HConstants.java:850-856, default `Integer.MAX_VALUE`; read at AbstractRpcClient.java:186-188, checked at L449) does bound the number of outstanding calls per server, written or not. It fails the excess with `ServerTooBusyException`, which is a `DoNotRetryIOException` (ServerTooBusyException.java:30), so those requests are dropped rather than retried. On the server side, the RegionServer call queue (`hbase.ipc.server.max.callqueue.size`, `...length`) bounds what the server buffers, not the client.

**A5. Evidence beyond the source.**
- HBASE-10525 (https://issues.apache.org/jira/browse/HBASE-10525) is the origin of the optional separate writer thread, there keyed `hbase.ipc.client.allowsInterrupt`. Its motivation is interruptibility, not memory. The class comment at L121-137 says the same.
- HBASE-14449 (https://issues.apache.org/jira/browse/HBASE-14449) mentions `hbase.ipc.client.specificThreadForWriting` (search snippet only; ticket not read in full).
- The 2.6 devapidocs source listing (https://hbase.apache.org/2.6/devapidocs/src-html/org/apache/hadoop/hbase/ipc/BlockingRpcConnection.html) matches the pinned code.
- JDK `ArrayDeque(int)` sizing, from the OpenJDK 8 and 11 sources (javadoc: https://docs.oracle.com/javase/8/docs/api/java/util/ArrayDeque.html):
  - JDK 8 `allocateElements` rounds up to the next power of two (minimum 8).
  - JDK 11 allocates `numElements + 1` slots.
  - This sizing is stated from the JDK sources, not from HBase. The stage-4 run confirms it by measurement (B2 scenario PRE).
- Tests that switch the writer thread on: `IntegrationTestRpcClient.java:298`, `TestConnectionImplementation.java:306`. No test sets `write.queueSize`.
- The HBase reference guide is not used.

## B. Verification solution

**B1. Claim under test.** With `BlockingRpcClient` and the writer thread enabled, the client heap held by in-flight request payloads does not follow `hbase.ipc.client.write.queueSize` = Q.
- With Q = 16, a single connection can hold far more than Q requests' payloads: written-but-unanswered calls, plus retried or blocked requests. Retained heap follows the number of admitted in-flight requests × payload size, not Q × payload size.
- Under a stalled peer, the backlog sits in blocked callers and the queue stays far below Q.
- The claim is wrong if retained in-flight payload heap is bounded near Q × S, i.e. it scales with Q.

### B2. Unit tier

**B2a. Environment and build.**
- Linux, JDK 8, Maven ≥ 3.5.
- Copy the source to local disk and work only there: `rsync -a ~/hbase-2.6.7/ $RUN/src/`, where `RUN` is a local directory of known size, e.g. `/mydata/<person>-s4/o14`.
- Build: `cd $RUN/src && mvn -pl hbase-client -am install -DskipTests -Dhadoop.profile=3.0`.
- New test file (in the copy only): `hbase-client/src/test/java/org/apache/hadoop/hbase/ipc/TestWriteQueueCap.java`, package `org.apache.hadoop.hbase.ipc`. The package gives access to the package-private `BlockingRpcClient(Configuration)` and the test-only `getConnections()`.
- Run: `mvn -pl hbase-client test -Dtest=TestWriteQueueCap -Dhadoop.profile=3.0 -Dsurefire.Xmx=3g`.
  - Optionally, re-run on JDK 11 for scenario PRE: set `JAVA_HOME` to a JDK 11 and add `-Djdk11` if the profile is required (pom.xml:3116 region).
- No HBase daemon and no RPC server are involved. The peer is a plain `ServerSocket` in the test JVM:
  - **DRAIN** mode: accept, read and discard forever, never reply.
  - **STALL** mode: accept, never read.
- With no SASL and no crypto, the client does not wait for any server bytes during connection setup (L611-618, L673-675).

> **A1 (stage-4 audit, 2026-12-08), B2a — build and run commands (runbook defect; predictions unchanged).** No `mvn install` from the case copy (stage-4 rule: never install into the shared `~/.m2`); the per-case copy is made with `copy-source.sh pc75:/mydata/jingsong-s4-hbase/hbase.ipc.client.write.queueSize-sendCall-maxQueueSize-run1/src` and every other module resolves `2.6.7` from `~/.m2` (built once per node, environment.md §3). Run, online: `mvn -B -pl hbase-client test -Dtest=TestWriteQueueCap -Dhadoop.profile=3.0 -DfailIfNoTests=false -Dsurefire.failIfNoSpecifiedTests=false -Dsurefire.Xmx=3g` (surefire JVM: `-Xmx3g -Xms1000m`, Parallel GC on JDK 8, from `hbase-surefire.argLine`). The three repetitions of B2e step 2 run inside one surefire JVM (one test method loops over the matrix three times, after a discarded warm-up arm, A3). The optional JDK 11 re-run of PRE is **not run** (JDK 8 only; the JDK 11 figure stays a source statement). The test is JUnit 5 (`@Tag(MediumTests.TAG)`); JDK 8 has no `List.of`, so the cell list is `Arrays.asList(kv)` (B2c).

**B2b. Knobs.** Every configuration value below is set on the test's `Configuration` object for each run, with a fresh client and a fresh peer port per run.
- **Q** = `hbase.ipc.client.write.queueSize` ∈ {16, 1000 (default), 100000}.
  - 16 is far below the in-flight count; 1000 is the default; 100000 is above K, so it never binds.
- **Q = 10,000,000** for scenario PRE only, to make the array allocated up front visible.
- **Fixed:** `hbase.ipc.client.specificThreadForWriting=true`.
- **Positive-control knob:** T = `hbase.client.perserver.requests.threshold` ∈ {MAX (default), 64}.
- **Producers** P ∈ {1, 64} threads.
- **Fixed for every run:**
  - payload S = 16 KiB of cell value per call;
  - K = 6,400 calls per run (100 per producer at P = 64, 6,400 at P = 1);
  - `hbase.ipc.client.socket.timeout.write=15000` (STALL mode only, so the run ends sooner);
  - channel `rpcTimeout` = 0, so there are no timeout tasks (RpcConnection.java:163-164) and admitted calls stay in `calls` until close.

**B2c. Workload.** Async `echo` calls on the generated stub `TestRpcServiceProtos.TestProtobufRpcProto.newStub(client.createRpcChannel(ServerName.valueOf("127.0.0.1", port, 1L), User.getCurrent(), 0))`.
- Each call gets its own controller, `new HBaseRpcControllerImpl(CellUtil.createCellScanner(List.of(new KeyValue(Bytes.toBytes(i), F, Qual, new byte[S]))))`, so every call owns a fresh 16 KiB array.
- The callback classifies failures by walking the cause chain of `hrc.getFailed()`:
  - text containing `to the write queue` → `rejectQ++`;
  - `ServerTooBusyException` → `rejectT++`;
  - otherwise `other++`.
- Producers do not retry and do not keep references to anything after the call returns.
- **Arithmetic:** K × S = 6,400 × 16 KiB = 100 MiB of payload. If even 10 % is admitted at Q = 16, that is 640 calls = 10 MiB, which is 40× the 0.25 MiB that Q × S = 16 × 16 KiB would allow.
- **Scenarios:**
  - **DRAIN**: peer reads everything, never replies. Every admitted call ends up in `calls`.
  - **STALL**: peer never reads. The writer blocks once the socket buffers (a few MiB on loopback) are full.
  - **CTRL**: DRAIN with T = 64, Q = 1000.
  - **PRE**: one call, no cells, Q ∈ {1000, 10,000,000}.

**B2d. Observables and instruments.**
- **(1) Operand.** `callsToWrite.size()`, read by reflection:
  - `Field cs = BlockingRpcConnection.class.getDeclaredField("callSender")`;
  - then `cs.get(conn).getClass().getDeclaredField("callsToWrite")`;
  - with `conn = client.getConnections().values().get(0)`.
  - It is sampled by a dedicated busy-loop thread with no sleep. The reads are unsynchronized, so a sample can be stale by one element; brief peaks may be missed. The exact proof that Q was reached is `rejectQ > 0`, whose message also prints the size.
- **(2) `calls.size()`.** Same reflection, field `calls`, same sampler. Reports peak and final.
- **(3) Retained heap.** `MemoryMXBean.getHeapMemoryUsage().getUsed()` after `System.gc()` twice and a 500 ms sleep:
  - once before creating the client (baseline);
  - once after all producers have finished and `callsToWrite.size()==0` with `calls.size()` stable for 1 s (DRAIN), or 5 s after the last producer became BLOCKED (STALL).
  - Report ΔH in MiB.
- **(4) Producer states.** `ThreadMXBean.getThreadInfo(ids)` on the producers: the count in state `BLOCKED` with `getLockName()` containing `BlockingRpcConnection`, and the state of the thread named `... - writer`.
- **(5) Counters** `rejectQ`, `rejectT`, `other`, and admitted A = K − rejectQ − rejectT.
- The test prints one line per run:
  ```
  RESULT scen= Q= T= P= K= S= rejectQ= rejectT= other= peakQueue= peakCalls= finalCalls= dHeapMiB= blocked= writerState=
  ```
  The lines go to `hbase-client/target/surefire-reports/org.apache.hadoop.hbase.ipc.TestWriteQueueCap-output.txt`, or to the console.
- **Not observable directly:**
  - exact per-instant queue peaks (sampling);
  - direct memory used by cell blocks (transient, released after each write).

> **A2 (stage-4 audit, 2026-12-08), B2d(1) — sampler reads `callsToWrite.size()` under the connection monitor.** On JDK 8 `ArrayDeque.size()` is `(tail - head) & (elements.length - 1)`; an unsynchronized read that sees a new `head` with an old `tail` returns a wrap-around value up to `capacity - 1` (31 at Q = 16), which would fake the `peakQueue > Q` row. The sampler therefore reads the size inside `synchronized (conn)` and parks 20 µs between samples (it is one more contender for the monitor; it can miss peaks, as the file already says). The exact evidence that the check fired at Q is `rejectQ > 0`, and every rejection message must report `callsToWrite.size()=Q` (the size check and `offer` run under the same monitor, so a rejection sees exactly Q); the test records the largest size in any rejection message (`maxQueueInRejectMsg`). In STALL the sampler blocks on the monitor while the writer is stuck; the queue length at the measurement (`queueAtMeasure`) is then read without the monitor, which is exact because nothing can change the queue while the writer holds the monitor and every producer is BLOCKED. `calls` is a `ConcurrentHashMap` (BlockingRpcConnection.java:109), read without the monitor.
>
> **A3 (stage-4 audit, 2026-12-08), B2d(3) — heap reading, warm-up arm, retained copies and noise allowance.** (a) Every heap reading is `System.runFinalization()`, `System.gc()` twice, 500 ms sleep, then `MemoryMXBean` used (lessons of orders 3, 7). (b) Before the matrix the test runs a **discarded warm-up arm** (DRAIN Q=1000 P=64 K=640, PRE Q=1000, STALL Q=1000 P=64 K=640) so that one-time class/static/UGI initialisation is not in any baseline. (c) H0 is read after the peer is created and before the client is created; ΔH = H1 − H0. (d) **Retained bytes per held call, from source:** one KeyValue backing array of 8 + 18 (key: 2+4 row+1+1 `f`+1 `q`+8+1) + 16,384 = 16,410 B, 16,432 B with the array header — the `new byte[S]` passed in is copied by the KeyValue constructor and is not retained; the cell block is a pooled direct `ByteBuf` released after the write (BlockingRpcConnection.java:720-721, 756-758), so it is off-heap and transient; DRAIN never replies, so no response is held. Objects per call (Call, CallStats, span, controller with its cancellation callback list, the `callMethod` callback, the user callback, EchoRequestProto, scanner, list, `calls` map node and Integer key) ≈ 0.5–2 KiB. So 16.5–18.5 KiB per held call, inside the file's ±25 % band around 17 KiB, which is kept: **[12.75, 21.25] KiB per held call**. (e) Held calls N: DRAIN and CTRL `finalCalls`; STALL `finalCalls + queueAtMeasure + blocked` (each BLOCKED producer holds the Call it built in `callMethod`). (f) Fixed terms: the up-front `ArrayDeque` array, 4 B × capacity (JDK 8: next power of two above Q: 32, 1024, 131,072 slots; 2^24 at 10^7), added explicitly; and a **noise allowance of ±4 MiB** for the client, connection, reader/writer threads, peer and instrument objects (source: well under 1 MiB of objects; the rest is JVM noise after the warm-up arm). **Count band:** ΔH ∈ [N × 12.75 KiB + 4·cap − 4 MiB, N × 21.25 KiB + 4·cap + 4 MiB].

**B2e. Procedure.**
1. Build (B2a), then write `TestWriteQueueCap` with:
   - a `@ParameterizedTest`, or one method that loops over the scenario × Q × P matrix in this order:

     | Scenario | Q | P | T |
     |---|---|---|---|
     | DRAIN | {16, 1000, 100000} | {1, 64} | MAX |
     | STALL | {16, 1000, 100000} | 64 | MAX |
     | CTRL | 1000 | 64 | 64 |
     | PRE | {1000, 10,000,000} | – | – |

   - for each run: start a fresh peer on port 0 (loopback), record baseline ΔH, create the client, start the sampler, start P producers (each issues K/P calls in a tight loop), then measure as in B2d;
   - teardown per run: **close the peer's sockets first** (this unblocks a writer stuck in STALL), then `client.close()`, then join all threads;
   - the static per-address counter (AbstractRpcClient.java:146) is keyed by host:port. A fresh port per run keeps runs independent.
2. Run `mvn -pl hbase-client test -Dtest=TestWriteQueueCap -Dhadoop.profile=3.0 -Dsurefire.Xmx=3g`, three repetitions.
3. Copy the `RESULT` lines and the surefire output file into the results folder.
4. Check with `jps` that no surefire JVM is left.

> **A4 (stage-4 audit, 2026-12-08), B2e — procedure as run.** One test method, `TestWriteQueueCap.matrix`: warm-up arm (A3), then three repetitions; each repetition runs DRAIN Q∈{16,1000,100000}×P∈{1,64}, STALL Q∈{16,1000,100000} P=64, CTRL (Q=1000, P=64, T=64), KSCALE (DRAIN Q=1000 P=64 K=3,200, the B2h K-scaling control), PRE Q∈{1000, 10,000,000}, in an order shuffled with seed 20261208+rep (the B2h randomization). PRE Q=1000 is also the B2h "baseline drift" run (client created, one echo call, no cells). DRAIN measurement: after the producers finish, wait until `callsToWrite` is empty and `calls.size()` has been stable for 1 s. STALL measurement: 5 s after every live producer has been BLOCKED on the connection monitor for 5 consecutive 20 ms polls (well inside the 15 s write timeout). Counters are snapshotted at the measurement. Teardown as written (peer sockets first). Readings: `RESULT` lines in `hbase-client/target/wq-readings.txt`.

**B2f. Predictions** (stated before any run).
- **DRAIN, every Q:**
  - `peakQueue ≤ Q` always (strict; size check and `offer` happen under the same monitor).
  - `finalCalls = A`. Every admitted call is written and stays unanswered.
  - ΔH ≈ A × (16 KiB + ~1 KiB overhead), within ±25 %.
- **DRAIN Q = 16:**
  - P = 64: `rejectQ > 0` expected, and A ≥ 640 (≥ 10 % of K). So `finalCalls ≥ 40 × Q` and ΔH ≥ 10 MiB, ≥ 40× Q × S.
  - P = 1: `rejectQ` ≈ 0 and A ≈ 6,400, so ΔH ≈ 100-110 MiB.
- **DRAIN Q = 100000:** `rejectQ = 0`, A = 6,400, ΔH ≈ 100-110 MiB. Same as Q = 1000 when `rejectQ` is 0 there; any difference is explained by `rejectQ` alone.
- **STALL, every Q ≥ 64:**
  - the writer is in `RUNNABLE`/`TIMED_WAITING` inside the socket write while holding the monitor;
  - all producers that are not done show `BLOCKED` on the connection;
  - `peakQueue` ≤ P + (calls queued before the first blocking write), far below Q;
  - ΔH ≈ (written calls + queued + P) × 16 KiB, roughly a few MiB to tens of MiB;
  - the same across Q = 1000 and 100000 within ±15 %.
- **STALL Q = 16:** ΔH within the same range. Rejections occur only before the writer blocks.
- **CTRL (T = 64):** `finalCalls ≤ 64`, `rejectT ≈ K − 64`, ΔH ≤ ~1.5 MiB. That is far below DRAIN Q = 1000's ~100 MiB.
- **PRE:**
  - Q = 10,000,000 gives ΔH ≈ 64 MiB on JDK 8 (2^24 slots × 4 B, compressed oops) and ≈ 38 MiB on JDK 11 (10,000,001 × 4 B).
  - Q = 1000 gives ΔH < 1 MiB.

> **A5 (stage-4 audit, 2026-12-08), B2f — predictions made exact where the source fixes them, and bands set only on what the claim needs.** Reason (no reading exists): the filed "A ≥ 640 at Q=16 P=64", "`rejectQ` ≈ 0 at P=1" and "STALL ΔH equal across Q within ±15 %" depend on monitor scheduling, which the source does not fix (the queue grows only while a notified writer waits to re-acquire the monitor, L157-158, L176-189); and STALL ΔH differs across Q by the up-front array (0.5 MiB at Q=100000) and by the calls queued at the stall instant. Frozen predictions (every repetition):
> - **DRAIN, every Q and P:** `other = 0`; `finalCalls = A` exactly (A = K − rejectQ − rejectT); `peakQueue ≤ Q`; if `rejectQ > 0`, `maxQueueInRejectMsg = Q`; ΔH inside the count band (A3) with N = `finalCalls`.
> - **DRAIN Q=16, P=64:** `rejectQ > 0` (the check fires) and `finalCalls ≥ 10 × Q = 160` (held calls far above Q; ΔH ≥ 160 × 12.75 KiB ≈ 2 MiB ≫ Q × S = 0.25 MiB). P=1: no prediction on `rejectQ`.
> - **DRAIN Q=100000:** `rejectQ = 0` (K = 6,400 < Q) and `finalCalls = 6,400`.
> - **STALL, every Q:** at the measurement every live producer is BLOCKED on the `BlockingRpcConnection` monitor (`blocked = alive > 0`) and the writer is RUNNABLE or TIMED_WAITING; `queueAtMeasure < Q` for Q ∈ {1000, 100000} (≤ 16 at Q = 16); ΔH inside the count band with N = `finalCalls + queueAtMeasure + blocked`.
> - **CTRL (T=64):** `finalCalls = 64` exactly (the counter is incremented before the check and never decremented, since DRAIN never answers); `rejectT = K − 64`; ΔH inside the count band and ≤ 10 % of the same repetition's DRAIN Q=1000 P=64 ΔH.
> - **KSCALE (K=3,200):** ΔH inside the count band, and ΔH(KSCALE) / ΔH(DRAIN Q=1000 P=64) within ±25 % of their `finalCalls` ratio.
> - **PRE (JDK 8):** `dequeCap` = 1,024 and 16,777,216; ΔH(Q=10^7) − ΔH(Q=1000) ∈ [60, 68] MiB (2^24 × 4 B = 64 MiB, ±4 MiB).

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| DRAIN Q = 16: `finalCalls` ≫ 16 and ΔH ≈ `finalCalls` × ~17 KiB ≫ Q × S | Claim confirmed: admitted payload is not bounded by Q. |
| DRAIN: ΔH tracks Q (e.g. Q = 16 → ΔH ≲ 1 MiB, Q = 1000 → ~16 MiB, Q = 100000 → ~100 MiB), with `finalCalls` ≈ Q | Claim refuted: usage follows the constraint. |
| DRAIN: ΔH roughly flat across Q while CTRL drops ΔH to ≤ 1.5 MiB | Claim confirmed, and the instrument sees a binding cap (positive control moved). |
| CTRL does not lower ΔH, or DRAIN ΔH does not move with K (try K = 3,200) | Instrument failure. Not confirmed. |
| `rejectQ = 0` at Q = 16 for every P | The limit was never reached. The claim still holds (usage ≫ Q) but the rejection path is not exercised. Report "limit not reached". |
| `peakQueue > Q` | The code is not as traced (overshoot). Investigate. |
| STALL: producers `BLOCKED` on the connection monitor and `peakQueue` ≪ Q | Confirms that back-pressure comes from the monitor and socket, not from the queue. |
| STALL: queue grows to Q and producers get `rejectQ` instead of blocking | The trace of the locking is wrong. Re-assess. |
| PRE: ΔH ≈ 64 MiB (JDK 8) / ≈ 38 MiB (JDK 11) | Confirms that memory grows with the key up front (not a cap). |

> **A6 (stage-4 audit, 2026-12-08), B2g — verdict for each reading (README "Verdict wording": the file claims *does not cap*).** Evaluated over the three repetitions.
> - **Confirmed — does not cap:** in every repetition DRAIN Q=16 P=64 has `rejectQ > 0` and `finalCalls ≥ 160`; CTRL holds (positive control moved); every DRAIN, CTRL and KSCALE run is inside its count band and meets its exact predictions; STALL shows every live producer BLOCKED with `queueAtMeasure < Q` at Q ≥ 1000; PRE inside its band.
> - **Refuted — caps:** DRAIN at Q = 16 holds `finalCalls ≤ 2 × Q` with ΔH ≤ 2 × Q × S + 4 MiB in a majority of repetitions (held payload bounded near Q × S), or ΔH grows with Q in proportion to Q while `finalCalls ≈ Q`.
> - **Not confirmed:** `rejectQ = 0` at Q = 16 for both P in every repetition (limit not reached — never Confirmed, README); CTRL `finalCalls ≠ 64` or CTRL ΔH not ≤ 10 % of DRAIN (control did not move); KSCALE or the count band fails in a way that shows ΔH does not track held calls (instrument failure); `peakQueue > Q` or `maxQueueInRejectMsg ≠ Q` (code not as traced, until explained); 2Q < `finalCalls` < 10Q at Q = 16.
> - **Partial — does not cap:** the Confirmed conditions on DRAIN Q=16 and CTRL hold, but a band or exact prediction elsewhere is missed (a count band outside its allowance in some run, PRE outside [60, 68] MiB), or STALL shows the queue filling to Q with producers rejected instead of BLOCKED (the mechanism part of B1 is wrong while held payload is still ≫ Q × S).

**B2h. Controls.**
- **CTRL:** a cap known to bind on the same path and workload.
- **K-scaling:** repeat DRAIN Q = 1000 with K = 3,200, expecting ΔH to halve. This shows ΔH reflects payload.
- **Baseline drift:** a no-call run (client created, one ping, no cells) to measure ΔH from the client and threads alone.
- **Same-run evidence:** `finalCalls` from reflection shows payload-holding calls directly, independent of heap noise.
- **Fresh per run:** new peer port and new client per run, which avoids the static per-server counter and connection pooling carrying over.
- **Randomization:** the order of Q values is randomized across the three repetitions.

### B3. Cluster tier

**B3a. Environment and build.**
- **Host:** one Linux host with JDK 8 and ≥ 12 GiB RAM free.
- **Build the distribution from the local copy:**
  ```
  cd $RUN/src
  mvn clean install -DskipTests -Dhadoop.profile=3.0
  mvn package assembly:single -DskipTests -Dhadoop.profile=3.0
  tar xzf hbase-assembly/target/hbase-2.6.7-bin.tar.gz -C $RUN
  export HBASE_HOME=$RUN/hbase-2.6.7
  ```
- **Daemons:** pseudo-distributed on the local filesystem. Separate processes, so the RegionServer can be paused alone:
  - HBase-managed ZooKeeper, one HMaster, one RegionServer;
  - started with `hbase-daemon.sh`, so no ssh is needed.
- **Config dir** `$RUN/conf` (copy of `$HBASE_HOME/conf`), `export HBASE_CONF_DIR=$RUN/conf`.
- **`hbase-site.xml` (daemons):**
  - `hbase.cluster.distributed=true`
  - `hbase.rootdir=file://$RUN/hbase-root`
  - `hbase.tmp.dir=$RUN/tmp`
  - `hbase.zookeeper.property.dataDir=$RUN/zk`
  - `hbase.unsafe.stream.capability.enforce=false`
  - `hbase.regionserver.handler.count=4` (slows service so in-flight builds up)
  - `hbase.ipc.server.max.callqueue.length=100000` (so the server queues requests instead of returning CallQueueTooBig)
  - Leave `hbase.ipc.server.max.callqueue.size` at 1 GiB.
  - **Do not** put the keys under test in the daemons' file. The daemons keep the default Netty client.
- **`hbase-env.sh`:**
  - `HBASE_LOG_DIR=$RUN/logs`
  - `HBASE_PID_DIR=$RUN/pids`
  - `HBASE_MANAGES_ZK=true`
  - `HBASE_MASTER_OPTS="-Xmx1g"`
  - `HBASE_REGIONSERVER_OPTS="-Xms3g -Xmx3g"`
  - `HBASE_ZOOKEEPER_OPTS="-Xmx256m"`
- **Ports:** 2181, 16000, 16010, 16020, 16030 must be free (`ss -ltn`). Otherwise set `hbase.zookeeper.property.clientPort`, `hbase.master.port`, `hbase.master.info.port`, `hbase.regionserver.port` and `hbase.regionserver.info.port` to free values.
- **Client:** a program `WqProbe.java` in `$RUN/probe`.
  - Build: `javac -cp "$(hbase classpath)" -d $RUN/probe WqProbe.java`.
  - Run:
    ```
    java -cp "$(hbase classpath):$RUN/probe" -XX:+UseG1GC -Xms2g -Xmx2g \
      -XX:+PrintGCDetails -XX:+PrintGCDateStamps -Xloggc:$RUN/gc-<run>.log \
      <-D keys> WqProbe <K> <S> <mode> [rsPid]
    ```
    On JDK 11 use `-Xlog:gc:file=...` instead of the JDK 8 GC flags.
  - The program copies every system property starting with `hbase.` into its `Configuration`.
  - It creates an `AsyncConnection` and the `AsyncTable` for table `wq`, and does one warm-up put (`.get()`).
  - It prints a `BASELINE heapUsed` value after `System.gc()` twice.
  - A scheduler thread prints `SAMPLE t outstanding heapUsedMiB` every 100 ms.
  - The main thread issues K puts in a tight loop and keeps no reference to each `Put`: `table.put(new Put(row_i).addColumn(f, q, randomBytes(S)))`.
    - `outstanding` is incremented before each put and decremented in `whenComplete`.
    - Failures are printed as `FAIL <exception>`.
  - It then prints `ISSUED peakOutstanding=` and waits for all puts, then prints `DONE ok= fail= peakOutstanding=`.
  - In `stall` mode it runs `kill -STOP <rsPid>` before issuing and schedules `kill -CONT <rsPid>` 20 s later. At t = 10 s it prints a thread summary from `ThreadMXBean`: threads `BLOCKED` on a `BlockingRpcConnection` lock, and the state and top frame of each thread whose name ends in `- writer`.
  - In `pre` mode it issues nothing after warm-up and prints `BASELINE` and the number of `- writer` threads.
- **Disk:** at most ~3 GiB per run under `$RUN` (WAL + flushes of 312.5 MiB of values). Truncate between runs.

> **A7 (stage-4 audit, 2026-12-08), B3a — environment (runbook defect; predictions unchanged).** The distribution is **not** built from the case copy (`mvn clean install` would write the shared `~/.m2`, forbidden): the node's built `hbase-2.6.7` is copied into the run folder (`cp -a /mydata/jingsong-s4-hbase/hbase-2.6.7 $R/hbase`, environment.md §4), `$R = /mydata/jingsong-s4-hbase/hbase.ipc.client.write.queueSize-sendCall-maxQueueSize-run1`. `hbase-site.xml` holds exactly the B3a keys (with `hbase.tmp.dir=$R/tmp`); `HBASE_*_OPTS` and the dirs as in B3a, exported by the run script instead of edited into `hbase-env.sh`. Default ports (checked free before start). The probe's classpath is `hbase classpath` with `lib/client-facing-thirdparty/log4j*.jar` prepended and `-Dlog4j2.configurationFile` pointing at a WARN-to-stderr config, so `start.log.errors.counter=0` retry warnings reach `client-<run>.out`. Table `wq` is created with `SPLIT_POLICY => DisabledRegionSplitPolicy`: K × S = 312.5 MiB exceeds the 256 MiB first split of `SteppingSplitPolicy`, and a split mid-run would add NotServingRegion retries unrelated to the key.

**B3b. Knobs.** All set as `-D` on the client JVM only; each run is a fresh client JVM, so no daemon restart is needed.
- **Always:**
  - `-Dhbase.rpc.client.impl=org.apache.hadoop.hbase.ipc.BlockingRpcClient`
  - `-Dhbase.ipc.client.specificThreadForWriting=true`
  - `-Dhbase.rpc.timeout=600000`
  - `-Dhbase.client.operation.timeout=1200000`
  - `-Dhbase.client.start.log.errors.counter=0`, so every retry logs its cause, including the `to the write queue` text.
- **Q** = `-Dhbase.ipc.client.write.queueSize` ∈ {16, 1000, 100000} in modes burst and stall, and {1000, 10000000} in mode pre.
- **Positive control:** `-Dhbase.client.perserver.requests.threshold=64` with Q = 1000, mode burst.

> **A8 (stage-4 audit, 2026-12-08), B3b — keys as run.** The B3b `-D` keys are passed as filed; the control adds `-Dhbase.client.perserver.requests.threshold=64` to Q = 1000 burst; the probe's fifth argument is P = 50 (A9).

**B3c. Workload.**
- K = 20,000 puts of S = 16 KiB of random (incompressible) value each, rows `r%08d`, family `f` (no compression), issued from one thread.
- In-flight payload at the client reaches up to K × S = 312.5 MiB, which fits in the 2 GiB client heap.
- The RegionServer has 4 handlers, each doing a WAL sync per put on local disk, so it serves far fewer puts per second than one thread issues. The prediction is that peak outstanding reaches a large fraction of K.
- **Duration:** about 1-5 min per run (bounded by RegionServer throughput); the stall run adds 20 s.
- **Stall check:** 20 s is below the client socket write timeout (60 s) and the ZooKeeper session timeout (default 90 s), so the RegionServer survives.

> **A9 (stage-4 audit, 2026-12-08), B3c — 50 issuing threads (workload too small to reach the limit).** With one issuing thread the write queue can grow only while the notified writer waits to re-acquire the monitor, and the issuer adds at most one call per `sendRequest` (L153-158, L176-196, L855); reaching Q = 16 would need the issuer to win the monitor 16 times in a row against the woken writer, which the source gives no reason to expect, so "the limit is reached" (README group A) would be left to chance. Each run therefore issues the K = 20,000 puts from **P = 50 threads × 400 puts** (rows `r%08d`, disjoint per thread), the same `AsyncTable.put` path. Before the measured window each run issues a **discarded warm-up arm** of 500 puts (rows `w%08d`, same P) and waits for all of them (lesson of order 7), then takes `BASELINE` after `System.runFinalization()` and two `System.gc()`.

**B3d. Observables and instruments.**
- **(1) Actual resource:** client heap.
  - Peak post-GC occupancy from the GC log: the "after" value of each young/mixed pause, maximum over the burst. Report ΔH_peak = that maximum − the `BASELINE` value.
  - `SAMPLE heapUsedMiB` as a secondary series.
- **(2) Requests:** `peakOutstanding` and the `outstanding` series (requests whose payload the client still holds, including those waiting to retry).
- **(3) Rejections:**
  - `grep -c "to the write queue" $RUN/client-<run>.out` (needs `start.log.errors.counter=0`; output captured with `2>&1`);
  - `grep -c ServerTooBusyException` for the control.
- **(4) Stall thread summary**, plus `jstack <clientpid>` taken by the operator during the stall (optional).
- **(5) PRE:** `BASELINE` heap compared with the Q = 1000 run, and the number of writer threads n_c.
- **(6) Context:** RegionServer `/jmx` (`http://localhost:16030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=IPC`) for `queueSize` and `numCallsInGeneralQueue`. This confirms that the backlog is at the server, or in flight, and not missing.
- **Not observable directly:** per-instant `callsToWrite.size()` in the client. The unit tier covers that.

> **A10 (stage-4 audit, 2026-12-08), B3d — the banded heap observable is a forced-GC live reading.** G1's post-young-pause occupancy includes old-generation garbage not yet collected, so the GC-log "after" values are an upper bound on live heap, not live heap; they are kept as a secondary series with no band. The probe adds a **LIVE** reading: in burst/control right after all issuers finish (`ISSUED`), in stall at t = 10 s: `outstandingBefore`, then finalization + two `System.gc()` (full collections) + 500 ms, `heapUsedAfterGC`, `outstandingAfter`. ΔH_live = `heapUsedAfterGC` − `BASELINE`. **Retained bytes per outstanding put, from source:** one value copy inside the Put's KeyValue (`Put.addColumn` copies the value; the probe keeps no reference to its own array) ≈ 16.4 KiB; `ProtobufUtil.toMutation` wraps the value without copying (`UnsafeByteOperations.unsafeWrap`, ProtobufUtil.java:1290-1291) and a single `Mutate` sends no cell block; objects per put (Put and family map, MutateRequest messages, Call, controller, futures, retrying caller, timeout task) ≈ 1–4 KiB → 17.4–20.4 KiB. **Band:** ΔH_live ∈ [O_min × 14 KiB − 20 MiB, O_max × 24 KiB + 20 MiB], O = the two outstanding reads; the ±20 MiB allowance covers the 8–18 MB a fresh client JVM's baseline has carried in earlier HBase runs (orders 2, 7) plus the client's fixed objects. Rejections are counted as **distinct call ids** in `Can't add Call[id=N,...] to the write queue` (each retry warning prints the message more than once). The RegionServer `/jmx` IPC bean is polled every 1 s during each run (lesson of orders 10–12; context only, no band).

**B3e. Procedure.**
1. **Start the daemons and create the table.**
   ```
   hbase-daemon.sh start zookeeper
   hbase-daemon.sh start master
   hbase-daemon.sh start regionserver
   jps
   echo "create 'wq', {NAME=>'f', COMPRESSION=>'NONE'}" | hbase shell -n
   ```
   `jps` should list HQuorumPeer, HMaster and HRegionServer. Record the RegionServer pid: `RSPID=$(cat $RUN/pids/hbase-$USER-regionserver.pid)`.
2. **Run the matrix.** For each run, in a randomized order, run the client as in B3a with the B3b keys and capture `> $RUN/client-<run>.out 2>&1`. After each run, execute `echo "truncate 'wq'" | hbase shell -n`.
   - burst Q = 16, 1000, 100000;
   - stall Q = 16, 1000, 100000 (pass `$RSPID`);
   - control T = 64;
   - pre Q = 1000, 10000000.

   Do two repetitions of the burst and stall runs.
3. **After every stall run,** check that the RegionServer is running (`kill -0 $RSPID`, and `ps -o stat= -p $RSPID` is not `T`). If it is still stopped, run `kill -CONT $RSPID`.
4. **Collect** the `client-*.out` and `gc-*.log` files, and the daemon logs from `$RUN/logs`.
5. **Stop the daemons.**
   ```
   hbase-daemon.sh stop regionserver
   hbase-daemon.sh stop master
   hbase-daemon.sh stop zookeeper
   jps
   ```
   `jps` should show none left. Then remove `$RUN/hbase-root`, `$RUN/zk` and `$RUN/tmp` if space is needed.

> **A11 (stage-4 audit, 2026-12-08), B3e — procedure as run.** One script (`cluster-run.sh`): start ZooKeeper, master, RegionServer with `hbase-daemon.sh`; create `wq` (A7); run burst Q∈{16,1000,100000} × 2 repetitions, stall Q∈{16,1000,100000} × 2, control (T=64, Q=1000), pre Q∈{1000, 10^7}, 15 runs in an order shuffled with a fixed seed; `truncate 'wq'` after every run; the RegionServer pid must be unchanged and not stopped after each run; teardown stops every daemon and checks no JVM and no port is left.

**B3f. Predictions.**
- **burst, every Q:**
  - all 20,000 puts succeed (`fail=0`);
  - `peakOutstanding` ≥ 10,000;
  - ΔH_peak ≈ `peakOutstanding` × ~17 KiB (≥ ~165 MiB), within ±25 %;
  - ΔH_peak and `peakOutstanding` equal across Q = 16, 1000 and 100000 within ±15 %.
- **burst rejection count:** Q = 16 may show a non-zero `to the write queue` count; Q = 100000 shows 0. Either way the rejected puts are retried and stay outstanding.
- **stall, every Q:**
  - during the 20 s pause the thread summary shows the main (issuing) thread `BLOCKED` on the `BlockingRpcConnection` lock;
  - the `- writer` thread is in a socket write (`SocketOutputStream`/`SocketIOWithTimeout`), holding it;
  - `outstanding` plateaus at a value F (written calls in the socket buffers plus what was queued);
  - ΔH plateaus, with F and ΔH equal across Q within ±15 %;
  - after `SIGCONT` all puts complete.
- **control T = 64:**
  - `outstanding` ≤ ~64 during the burst;
  - about 19,900+ `FAIL ... ServerTooBusyException`;
  - ΔH_peak ≤ ~30 MiB (allocation noise), far below the burst runs.
- **pre:** Q = 10,000,000 raises the `BASELINE` heap by ≈ n_c × 64 MiB (JDK 8) or n_c × 38 MiB (JDK 11) over Q = 1000, where n_c = number of `- writer` threads. The expectation is n_c = 1: one RegionServer and one service (the meta lookup also goes to the same server); a ZooKeeper registry is used, not RPC.

> **A12 (stage-4 audit, 2026-12-08), B3f — predictions made exact where the source fixes them, and bands set only on what the claim needs.** Reason (no reading exists): the filed "`peakOutstanding` ≥ 10,000" and "ΔH_peak and `peakOutstanding` equal across Q within ±15 %" depend on RegionServer throughput and on retry back-off timing (a rejected put waits ≥ `hbase.client.pause` = 100 ms before its retry), which the source does not fix; the ±25 % band on the GC-log peak is replaced by the LIVE band (A10). Frozen predictions:
> - **burst, every Q:** `fail = 0` and `ok = 20,000`; `peakOutstanding ≥ 1,000` (validity: a backlog above Q = 1000 formed); ΔH_live inside the LIVE band.
> - **burst Q=16:** at least one Q = 16 run (burst or stall) has rejection events > 0 (the check fires); `peakOutstanding ≥ 10 × Q = 160` in both repetitions and ≥ 0.5 × the same repetition's Q = 100000 `peakOutstanding` (held puts do not shrink toward Q; the factor 2 allows for run-to-run RegionServer throughput). Q = 100000: 0 rejection events (K < Q).
> - **stall, every Q:** `STALLSUM` shows issuing threads BLOCKED on a `BlockingRpcConnection` lock and the `- writer` thread RUNNABLE in a socket write; ΔH_live (t = 10 s) inside the LIVE band; after `SIGCONT` all puts complete (`fail = 0`).
> - **control T=64:** `peakOutstanding ≤ 64 + P = 114`; ServerTooBusyException FAILs ≥ 19,000; ΔH_live inside the LIVE band and ≤ 30 MiB.
> - **pre:** BASELINE(Q=10^7) − BASELINE(Q=1000) ∈ n_c × 64 MiB ± 20 MiB, n_c = `WRITERS n` (expected 1).

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| burst: ΔH_peak equal across Q and ≫ Q × S (Q = 16 → 0.25 MiB) | Claim confirmed: the constraint does not cap client heap. |
| burst: ΔH_peak scales with Q (e.g. ≈ Q × 17 KiB) or `peakOutstanding` ≈ Q | Claim refuted. |
| ΔH_peak flat across Q while the T = 64 control drops ΔH_peak far below | Claim confirmed with a positive control that moved. |
| control ΔH_peak not lower than burst, or `peakOutstanding` < 1,000 in all burst runs | Instrument failure, or the backlog never formed (increase K or reduce handlers). Not confirmed. |
| Zero `to the write queue` at Q = 16 in all runs | The limit was never reached through this client path. The claim stands on usage ≫ Q, but report "limit not reached". |
| Q = 16 shows many `fail` caused by write-queue rejections (retries exhausted) and lower ΔH_peak | Partly refutes: the queue acts as admission control through failures. Report it with the failure count; this is a cap by failure, not by bounding. |
| stall: issuing thread `BLOCKED` on the connection, plateau equal across Q | Confirms that the monitor and socket, not Q, provide back-pressure. |
| pre: `BASELINE` grows ≈ 64 MiB (JDK 8) per connection at Q = 10,000,000 | Confirms that memory grows with the key up front. |

> **A13 (stage-4 audit, 2026-12-08), B3g — verdict for each reading.**
> - **Confirmed — does not cap:** every A12 prediction on burst Q=16 (rejections > 0 in some Q = 16 run; `peakOutstanding` ≥ 160 and ≥ 0.5 × Q=100000), the control (moved: ≤ 114 outstanding against ≥ 1,000 in burst), burst validity and `fail = 0`, and the LIVE band in every burst and control run hold; stall and pre hold.
> - **Refuted — caps:** `peakOutstanding` at Q = 16 ≤ 2 × Q in both repetitions, or ΔH_live scales with Q (≈ Q × 17 KiB) with `peakOutstanding` ≈ Q.
> - **Partial — caps by failure / indirectly:** Q = 16 burst has FAILs caused by write-queue rejections (retries exhausted: the queue acts as admission control by failure), or 160 ≤ `peakOutstanding`(Q=16) < 0.5 × Q=100000; or the claim's Q=16 and control items hold but a stall or pre band, or the LIVE band in one run, is missed.
> - **Not confirmed:** zero rejection events at Q = 16 in every run (limit not reached — never Confirmed, README); `peakOutstanding` < 1,000 in every burst run (backlog never formed); control `peakOutstanding` not ≤ 114 or not far below burst (control did not move); LIVE band missed in most burst runs (instrument); 2Q < `peakOutstanding`(Q=16) < 160.

**B3h. Controls.**
- **T = 64 control:** a binding cap with the same workload and instrument.
- **Pre runs:** isolate the up-front array.
- **Keys on the client only:** daemons are unchanged across runs, so any server-side difference is ruled out.
- **Randomized run order and two repetitions.**
- **Fixed client heap and GC** (`-Xms=-Xmx` 2 GiB, G1) so occupancy readings are comparable.
- **Random values:** no compression, and payload is not shared between puts.
- **RegionServer JMX queue size:** shows where the backlog is.
- **`truncate` between runs:** the RegionServer does similar work in each run.

**B4. Risks and cleanup.**
- **Unit tier:**
  - one JVM with ~3 GiB heap;
  - loopback ports chosen by the OS;
  - a stuck writer is released by closing the peer sockets first;
  - check `jps` for leftover surefire JVMs;
  - the build output stays in `$RUN/src/target` folders.
- **Cluster tier:**
  - memory: ~5.5 GiB of daemon heap plus 2 GiB of client heap;
  - disk under `$RUN` only: ≤ 3 GiB per run, truncated between runs;
  - ports 2181 and 160x0 (check that they are free first);
  - **always** `kill -CONT` the RegionServer if a stall run aborts, because a stopped RegionServer would hold its ports and ZooKeeper node;
  - stop RegionServer, Master and ZooKeeper with `hbase-daemon.sh stop`, check `jps`, and `kill` any leftover by pid from `$RUN/pids`;
  - do not touch the shared source tree;
  - remove `$RUN/hbase-root`, `$RUN/zk`, `$RUN/tmp` and `$RUN/logs` after collecting results.

## C. Sources read

- ~/writeup-hbase/playbook-autonomous.md
- ~/writeup-hbase/_TEMPLATE-autonomous.md
- hbase-client/src/main/java/org/apache/hadoop/hbase/ipc/BlockingRpcConnection.java
- hbase-client/src/main/java/org/apache/hadoop/hbase/ipc/BlockingRpcClient.java
- hbase-client/src/main/java/org/apache/hadoop/hbase/ipc/AbstractRpcClient.java
- hbase-client/src/main/java/org/apache/hadoop/hbase/ipc/RpcClient.java
- hbase-client/src/main/java/org/apache/hadoop/hbase/ipc/RpcClientFactory.java
- hbase-client/src/main/java/org/apache/hadoop/hbase/ipc/RpcConnection.java
- hbase-client/src/main/java/org/apache/hadoop/hbase/ipc/Call.java
- hbase-client/src/main/java/org/apache/hadoop/hbase/ipc/HBaseRpcControllerImpl.java
- hbase-client/src/main/java/org/apache/hadoop/hbase/ipc/IPCUtil.java
- hbase-client/src/main/java/org/apache/hadoop/hbase/ipc/ServerTooBusyException.java
- hbase-client/src/main/java/org/apache/hadoop/hbase/util/PoolMap.java
- hbase-client/src/main/java/org/apache/hadoop/hbase/client/AsyncRpcRetryingCaller.java
- hbase-client/src/main/java/org/apache/hadoop/hbase/client/AsyncConnectionConfiguration.java
- hbase-client/src/main/java/org/apache/hadoop/hbase/client/AsyncConnectionImpl.java
- hbase-client/src/main/java/org/apache/hadoop/hbase/client/ConnectionRegistryFactory.java
- hbase-common/src/main/java/org/apache/hadoop/hbase/HConstants.java
- hbase-common/src/main/resources/hbase-default.xml
- hbase-common/src/main/java/org/apache/hadoop/hbase/util/CommonFSUtils.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/RpcServer.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/RpcScheduler.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/RpcExecutor.java
- hbase-server/src/test/java/org/apache/hadoop/hbase/ipc/TestBlockingIPC.java
- hbase-server/src/test/java/org/apache/hadoop/hbase/ipc/TestProtobufRpcServiceImpl.java
- hbase-server/src/test/java/org/apache/hadoop/hbase/ipc/AbstractTestIPC.java
- hbase-client/src/test/java/org/apache/hadoop/hbase/ipc/TestConnectionId.java
- hbase-protocol-shaded/src/main/protobuf/test_rpc_service.proto
- hbase-protocol-shaded/src/main/protobuf/test.proto
- hbase-mapreduce/src/test/java/org/apache/hadoop/hbase/PerformanceEvaluation.java
- hbase-client/pom.xml, pom.xml (surefire settings)
- conf/hbase-env.sh
- https://issues.apache.org/jira/browse/HBASE-10525
- https://issues.apache.org/jira/browse/HBASE-14449
- https://hbase.apache.org/2.6/devapidocs/src-html/org/apache/hadoop/hbase/ipc/BlockingRpcConnection.html
- https://docs.oracle.com/javase/8/docs/api/java/util/ArrayDeque.html

## D. Stage-4 feedback

**2026-12-08 (stage 4, run 1, node `pc75`).** Results: [`../../../stage4-runtime-verification/jingsong/results/hbase.ipc.client.write.queueSize-sendCall-maxQueueSize--autonomous.md`](../../../stage4-runtime-verification/jingsong/results/hbase.ipc.client.write.queueSize-sendCall-maxQueueSize--autonomous.md). Audited with amendments A1–A13 (above, dated 2026-12-08); frozen sha256 `20dea6e00c549f53e1a0ebfba4918cb7f75a88fd91876dbc13472e37e6bfc8d8`.
- **Unit (B2): Confirmed — does not cap.** At Q = 16 with 64 producers the check rejected 6,078–6,082 of 6,400 calls (every message `callsToWrite.size()=16`), yet the connection held 318–322 written, unanswered calls (20× Q, 9.3 MiB against Q × S = 0.25 MiB); in every DRAIN run the heap followed held calls at 16.8–17.8 KiB each, whatever Q; the T = 64 control held exactly 64 calls; Q = 10^7 cost 64.0 MiB up front (2^24-slot `ArrayDeque`). Under a stalled peer every producer was BLOCKED at the connection monitor, the queue below Q.
- **Cluster (B3): Not confirmed** (A13: the frozen LIVE heap reading missed its band in 4 of 6 burst runs; it was read 500 ms after the forced GC while ~19,000 puts completed; the GC log of the same GC is in band). Readings point the same way: at Q = 16, 19,968–20,000 puts held (335–383 MiB), as many as at Q = 100000.
- **Outcome class: weak true negative** (estimate negative; effect does not cap, from the unit tier alone). Retry row proposed (instrument defect; see results §8).
- **Not foreseen by B1/A5:** a write-queue rejection is a meta-clearing exception for the async client (ClientExceptionsUtil.java:53-69, AsyncRegionLocatorHelper.java:58-88): the cached region location is dropped and later puts wait for a meta lookup, so with the RegionServer stalled the client held all 20,000 puts at Q = 16 instead of blocking its callers at the monitor (653–858 puts at Q ≥ 1000). The default Q = 1000 also rejects under a 64-thread burst (7–9 % of calls).

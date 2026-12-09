# hbase.ipc.max.request.size — verification solution  <!-- file: cases/hbase.ipc.max.request.size-decode-maxFrameLength--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | [`NettyRpcFrameDecoder.java:53`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/NettyRpcFrameDecoder.java#L53) as given: `this.maxFrameLength = maxFrameLength;` in the constructor `NettyRpcFrameDecoder(int, NettyServerRpcConnection)`. That line is not an if statement; it stores the limit. The check that uses it is in `decode`, [`NettyRpcFrameDecoder.java:78`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/NettyRpcFrameDecoder.java#L78) `if (frameLength > maxFrameLength)`. The file is named after that check (`[function]` = `decode`, `[operand]` = `maxFrameLength`). |
| Pinned source | `rel/2.6.7` |
| Session / date | autonomous agent, 2026-12-07; stage-4 amendments A1–A5 dated 2026-12-08 (before any reading) |
| Estimate | `positive`. The decoder reads the 4-byte frame length before it buffers the frame body. It buffers the body only when the declared length is no more than `hbase.ipc.max.request.size`, so the bytes one connection holds for one incoming request are bounded by the key (about L plus one socket read plus allocator rounding). The key does not bound the total across connections. |
| Ground | — |

## A. Constraint trace

**A1. The constraint.**
- Name: `hbase.ipc.max.request.size` (configuration key).
- Declared at [`RpcServer.java:181`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/RpcServer.java#L181) `public static final String MAX_REQUEST_SIZE = "hbase.ipc.max.request.size";`.
- Default `DEFAULT_MAX_REQUEST_SIZE = DEFAULT_MAX_CALLQUEUE_SIZE / 4` = 1 GiB / 4 = **268435456 bytes (256 MiB)** (`RpcServer.java:196`, `RpcServer.java:153`).
- The key has **no entry** in `hbase-common/src/main/resources/hbase-default.xml` (grep finds no match). The Java constant is therefore the only default and it applies at runtime.
- Unit: bytes. It is read with `conf.getInt` (`RpcServer.java:294`), so the largest value you can set is 2^31−1. Any value that is not an int fails at startup.
- Read once, into the field `protected final int maxRequestSize`, in the `RpcServer` constructor (`RpcServer.java:206`, `:294`). Every new connection passes it to the decoder when it sets up its pipeline (`NettyServerRpcConnection.java:75`). That stores it in `NettyRpcFrameDecoder.maxFrameLength` (`NettyRpcFrameDecoder.java:53`, the entry line).
- How to set it: in `hbase-site.xml` of the server process, or with `conf.setInt` for an in-JVM server. It **needs a restart**. `RpcServer.onConfigurationChange` (`RpcServer.java:321-330`) and `NettyRpcServer.onConfigurationChange` (`NettyRpcServer.java:206-209`) do not re-read it, and the field is `final`. `update_config` therefore has no effect on it.
- Read by: every `RpcServer` instance, which means the HMaster RPC server and the RegionServer RPC server. The Netty server is the default implementation (`hbase.rpc.server.impl`, `RpcServerFactory.java:38`, `:56`). The same field is also checked by `SimpleRpcServer`, see A4. The client library does not read the key for its own sending. Replication uses it to size its batches, see A4.
- Related sources (not the primary one): `hbase.ipc.server.max.callqueue.size` only matters as the base of the default (L = callqueue default / 4). Changing the call-queue key does **not** change L, because L is computed from the constant `DEFAULT_MAX_CALLQUEUE_SIZE`, not from the configured value.

**A2. What it caps.**
- Resource: the server process's memory for **inbound RPC request bytes buffered before a request is decoded**. This memory is the Netty `ByteToMessageDecoder` cumulation buffer of each connection.
- It is allocated by the channel allocator (`NettyRpcServer.java:172`, `:290-317`). The default is the shaded `PooledByteBufAllocator.DEFAULT`, which normally prefers **direct (off-heap)** buffers. With `hbase.netty.rpcserver.allocator=heap` it is heap.
- After a frame is complete, the same buffer stays alive as the request's backing buffer until the call finishes (`NettyServerRpcConnection.java:83-97`, `callCleanup = () -> buf.release()`).
- Quantity compared: `frameLength`, the unsigned 32-bit length prefix the client declares for the next frame (`NettyRpcFrameDecoder.java:72`). It is compared against `maxFrameLength`. The comparison happens **before** any body byte is kept.

**A3. Mechanism.**
1. Connection setup. The preamble (6 bytes, `NettyRpcServerPreambleHandler.java:49-53`) is handled first. After it succeeds, `conn.setupHandler()` (`NettyRpcServerPreambleHandler.java:90`) installs `NettyRpcFrameDecoder(rpcServer.maxRequestSize, this)` and then `NettyRpcServerRequestDecoder` (`NettyServerRpcConnection.java:72-78`).
2. `decode` runs on every socket read with the accumulated bytes `in`:
   - Fewer than 4 bytes: wait (`:68-70`).
   - Otherwise peek the length without consuming it: `frameLength = in.getUnsignedInt(readerIndex)` (`:72`). The `frameLength < 0` check at `:74` can never fire, because the value is unsigned.
   - **The check:** [`NettyRpcFrameDecoder.java:78`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/NettyRpcFrameDecoder.java#L78) `if (frameLength > maxFrameLength)`.
3. **Within the limit** (`frameLength <= L`):
   - If the whole frame has not arrived, return without consuming anything (`:95-98`). Netty keeps accumulating the incoming bytes in the cumulation buffer, which grows to at most about L+4 bytes for this frame.
   - When the frame is complete, skip the length field and pass a retained slice of `frameLength` bytes downstream (`:100-103`).
   - `NettyRpcServerRequestDecoder.channelRead0` counts `receivedBytes` (`NettyRpcServerRequestDecoder.java` `metrics.receivedBytes(msg.readableBytes()+4)`) and calls `connection.process` → `processOneRpc` → `processRequest` (`ServerRpcConnection.java:361-376`, `:536`).
   - There the call-queue byte check runs on the already-buffered request (`ServerRpcConnection.java:579-590`).
4. **Over the limit** (`frameLength > L`):
   - Set `requestTooBig`, build the message, and log a WARN: `RPC data length of <F> received from <ip> is greater than max allowed <L>. Set "hbase.ipc.max.request.size" on server to override this limit (not recommended)` (`:79-85`).
   - **Connection header not yet read** (the first frame after the preamble): close the channel (`:91`).
   - **Otherwise** `handleTooBigRequest` (`:106-155`):
     - Read only the varint-delimited `RequestHeader` from bytes already received.
     - Create a call with that call id and record the `RequestTooBigException` metric (`metrics.exception`, `exceptions.requestTooBig`, `MetricsHBaseServer.java:147-148`).
     - Set the response: `RequestTooBigException` if the client's connection header carries version ≥ the exception's version, otherwise `DoNotRetryIOException`.
     - `writeAndFlush` it with a `CLOSE` listener, discard all readable bytes, set `requestTooBigSent`, and turn off auto-read (`:150-154`).
   - Bytes that arrive later are skipped (`:59-62`). The body of the oversized frame is never accumulated. Server memory for that connection stays at about one socket read (Netty's adaptive receive buffer, up to about 64 KiB; this is Netty behaviour, not HBase code).
5. Overshoot and bypass paths:
   - **Per connection, not global.** C connections that each hold an incomplete frame of up to L can hold about C × L together. Nothing in this check bounds C × L. The call-queue check (`ServerRpcConnection.java:579`) only runs after a full frame is buffered.
   - **Allocator rounding and copy peaks.** The cumulation grows by reallocate-and-copy. Each copy briefly holds old plus new buffer. Capacity is rounded up (Netty `calculateNewCapacity`: powers of two below 4 MiB, 4 MiB steps above). So the in-flight footprint of an accepted frame is between F and about F + 4 MiB, with transient peaks up to about 2F. This is Netty behaviour, to be confirmed in stage 4.
   - **After acceptance.** The request is decoded, and the protobuf param (a heap copy when cells are not sent as a cell block) and the call live until the call finishes. Accepted memory per request can therefore be about F off-heap plus up to F on heap. That is still proportional to L.
   - **SASL connections.** Before `setupHandler`, `NettyRpcServerPreambleHandler.java:84-85` installs `LengthFieldBasedFrameDecoder(Integer.MAX_VALUE, ...)` for SASL handshake frames. With security on, handshake frames are not capped by L. Out of scope here (no Kerberos).
   - **Header split across reads (minor).** In the over-limit path, if the RequestHeader is not fully present, `handleTooBigRequest` has already done `skipBytes(4)` (`:107`). The `markReaderIndex` at `:108` is overwritten by the mark inside `readRawVarint32` (`:189`), so a later decode call skips 4 more bytes. Parsing is then corrupted, and the connection probably ends with an exception and close instead of a clean RequestTooBig response. The body is still not buffered, so the cap holds. Only the client-visible error differs. The workloads below send the length and header in one write to avoid this path.
   - The int cast at `:95` happens after the check, so it cannot overflow for any L ≤ 2^31−1.

**A4. Other consumers.**
- `SimpleRpcServer` enforces the same `maxRequestSize` at `SimpleServerRpcConnection.java:300-307` when `hbase.rpc.server.impl` selects it. Not covered by this case; it uses the same key.
- `hbase.ipc.server.max.callqueue.size` (`RpcServer.java:285-286`): total bytes of parsed and queued calls, checked after buffering (`ServerRpcConnection.java:579-590`).
- Netty response write buffers: watermarks and the fatal threshold, `NettyRpcServer.java:211-287`.
- The server `ByteBuffAllocator` reservoir (`hbase.server.allocator.*`) for responses and cell blocks.
- Memstores and MSLAB that copy accepted cells; the block cache.
- Netty event-loop read buffers.
- Kernel socket receive buffers (outside the JVM).
- Client side: `HBaseInterClusterReplicationEndpoint.java:185-189` sizes replication batches to 95% of this key read from *its own* conf. The client's own `hbase.client.keyvalue.maxsize` (10 MiB default, `hbase-default.xml:581`) and the server's `hbase.server.keyvalue.maxsize` (`:591`) cap single cells, not requests.

**A5. Evidence beyond the source.**
- In-tree tests:
  - `hbase-server/src/test/java/org/apache/hadoop/hbase/client/TestRequestTooBigException.java` sets the key to 10 KiB on a minicluster and expects `RequestTooBigException` for a ~100 KiB Put.
  - `hbase-server/src/test/java/org/apache/hadoop/hbase/ipc/AbstractTestIPC.java:261-288` (`testRpcMaxRequestSize`) sets the key to 1000 bytes on an in-JVM RpcServer and expects the exception.
  - Both test only the error, not memory.
- Netty behaviour cited in A3 (cumulation growth, capacity rounding, receive-buffer size, pooled-allocator metrics that count whole chunks) comes from general knowledge of Netty 4.1 as shaded in hbase-thirdparty 4.1.14 (`pom.xml:682`). It was **not** checked against a document in this session. B2/B3 are designed so it does not affect the verdict (tolerances of ±4 MiB per connection and a 16 MiB floor).
- No JIRA or reference-guide page was consulted.

## B. Verification solution

**B1. Claim under test.** On a Netty RPC server, the bytes the server buffers for one incoming request frame on one connection follow `hbase.ipc.max.request.size` = L:
- A frame that declares F ≤ L is accumulated, and server memory rises by about F per connection.
- A frame that declares F > L is never accumulated. Memory rises by less than 4 MiB per connection, the client gets `RequestTooBigException` and the connection is closed.

Raising L above F makes the same F accumulate. The claim is wrong if an over-limit frame raises server memory by a large fraction of F, or if memory for accepted frames does not scale with F.

> **A2 (2026-12-08, stage-4 audit, before any reading) — scope of B1's client clause.** Which exception the client sees on a
> rejected frame is **recorded only**, not a frozen band, in both tiers. Reason (from source, not from a reading): the
> decoder writes the response, turns auto-read off and closes the channel while request bytes are still arriving
> (`NettyRpcFrameDecoder.java:150-154`), so the peer's TCP stack may answer with a reset that can overtake the response;
> that is TCP behaviour, not the cap. The disallow branch is evidenced instead by the server's own records: one WARN per
> rejected frame naming F and L (`:79-85`), `exceptions.requestTooBig` +1 per rejected frame (`:132`,
> `MetricsHBaseServer.java:147-148`), and the connection being closed before the body is sent.

### B2. Unit tier

**B2a. Environment and build.**
- Linux, JDK 8 (or 11), Maven ≥ 3.5.
- Copy the tree to local disk first, e.g. `rsync -a ~/hbase-2.6.7/ $RUN/src/`, where `$RUN` is a directory on local disk with ≥ 20 GB free (check with `df -h $RUN`). Never build in the shared tree.
- Build: `cd $RUN/src && mvn -pl hbase-server -am install -DskipTests -Dhadoop.profile=3.0`.
- Add two test sources under `$RUN/src/hbase-server/src/test/java/org/apache/hadoop/hbase/ipc/`. The package matters: it gives access to package-private members.
  - `MeteredPooledAllocator.java`:
    ```java
    package org.apache.hadoop.hbase.ipc;
    import org.apache.hbase.thirdparty.io.netty.buffer.PooledByteBufAllocator;
    public class MeteredPooledAllocator extends PooledByteBufAllocator {
      public static volatile MeteredPooledAllocator INSTANCE;
      public MeteredPooledAllocator() { super(true); INSTANCE = this; } // direct, like production default
      public long used() { return metric().usedDirectMemory() + metric().usedHeapMemory(); }
    }
    ```
    This is a private allocator instance, so its counters see only the RPC server's channel buffers. It is selected by class name through `hbase.netty.rpcserver.allocator` (`NettyRpcServer.java:302-311`).
  - `TestMaxRequestSizeMemory.java`: a JUnit 5 test tagged `@Tag(MediumTests.TAG)` like `TestRequestTooBigException`, with one parameterised method `run(long L, long F, int K)` that does the following:
    1. `Configuration conf = HBaseConfiguration.create(); conf.setInt(RpcServer.MAX_REQUEST_SIZE, (int) L); conf.set(NettyRpcServer.HBASE_NETTY_ALLOCATOR_KEY, MeteredPooledAllocator.class.getName());`.
    2. `RpcServer s = RpcServerFactory.createRpcServer(null, "t", Lists.newArrayList(new RpcServer.BlockingServiceAndInterface(TestProtobufRpcServiceImpl.SERVICE, null)), new InetSocketAddress("localhost", 0), conf, new FifoRpcScheduler(conf, 1)); s.start();`. Assert `s instanceof NettyRpcServer`.
    3. Start a sampler thread that records `MeteredPooledAllocator.INSTANCE.used()` every 20 ms with a timestamp.
    4. Run the slow sender (B3c, class `SlowFrameSender`; put it in the same test package and call `SlowFrameSender.runAll(host, port, "TestProtobufRpcProto", F, K, holdSec=10, rateMiBps=200, shortfall=1 MiB)`) against `s.getListenerAddress()`.
    5. Report: baseline (median of the 1 s before connecting), plateau (median over the hold window), peak, the response or close outcome per connection, and the server WARN lines.
    6. `s.stop()`. Assert the allocator falls back to within 16 MiB of baseline within 5 s of the clients closing (cumulations are released on `channelInactive`).
- JVM: the module's default surefire argLine (`-Xmx2200m`, `pom.xml:728`, `:739-743`). Max direct memory then defaults to about the max heap (2200 MiB), which is enough for K=4 × 160 MiB.

> **A1 (2026-12-08, stage-4 audit, before any reading) — unit runbook as run on `pc99`.**
> - Source copy: `copy-source.sh pc99:/mydata/jingsong-s4-hbase/hbase.ipc.max.request.size-decode-maxFrameLength-run1/src`
>   (rel/2.6.7 with a git baseline). **No `mvn install` from the copy** (it would overwrite the shared `~/.m2`); the node's
>   `~/.m2` already holds every 2.6.7 module, so B2a's build line is replaced by a test-compile of `hbase-server`.
> - Run: `mvn -B -pl hbase-server test -Dtest=TestMaxRequestSizeMemory -Dhadoop.profile=3.0 -DfailIfNoTests=false
>   -Dsurefire.failIfNoSpecifiedTests=false`, Maven online, no `-DargLine` (module `hbase-surefire.argLine` as shipped:
>   `-Xmx2200m -Xms1000m`, Parallel GC on JDK 8u514; max direct memory = max heap = 2,051,014,656 B, printed by the test).
>   Pass/fail is read from the surefire counts; the bands are applied by `analyze_unit.py` (A5), not by assertions.
> - Files: `MeteredPooledAllocator.java` (as filed plus `pinned()`, A2), `SlowFrameSender.java` (as filed; A2 only adds
>   an epoch-ms prefix `O48-SEND <ms>` to each printed line, a `header-written` line and a `hold-end` line, nothing it sends
>   changes), `TestMaxRequestSizeMemory.java` (one `@Test`, cases in a fixed order), all in
>   `hbase-server/src/test/java/org/apache/hadoop/hbase/ipc/`; harness `unit-run.sh precheck|instcheck|run`.
> - Each server gets a unique name (`o48-<idx>`; `MetricsHBaseServerSourceFactoryImpl` caches sources by name) and
>   `hbase.netty.worker.count=8` (`NettyRpcServer.stop()` does not shut its own event-loop group down, so each fresh
>   server would otherwise leave 2 × 32 idle threads in the fork). A **discarded warm-up case W** (L = 32 MiB, F = 8 MiB,
>   K = 1, hold 3 s) runs first. Per case: 1.5 s before connecting (baseline = the last 1 s), sender, 3 s, server
>   counters, `s.stop()`, 1 s, sampler stopped.

**B2b. Knobs.**
- L ∈ {32 MiB = 33554432, 128 MiB = 134217728, 1 GiB = 1073741824 (lifted-limit control)}, each set with `conf.setInt` per server instance (a new server per case, matching the restart requirement).
- Boundary pair: L = 32 MiB with F = 33554432 (= L, accepted because the check is `>`) and F = 33554433 (= L+1, rejected), K = 1.
- Values are chosen so every accepted cumulation exceeds the pooled chunk size (huge allocations are counted exactly) and the largest case fits in about 2 GiB of direct memory.

**B2c. Workload.**
- The slow sender opens K connections.
- On each connection it sends the preamble `HBas`, 0x00, 0x50 (`HConstants.java:76-77`, `AuthMethod.SIMPLE` = 80), then a connection-header frame (`int len` + `ConnectionHeader{user_info, service_name, version_info}`).
- It then writes a request frame whose 4-byte length field declares F, followed in the **same write** by a delimited `RequestHeader{call_id=1, method_name="echo", request_param=true}`.
- It then sends zero bytes at 200 MiB/s until F − 1 MiB body bytes have been written, so the frame stays incomplete by 1 MiB. It holds the socket open for 10 s, then closes.
- F ∈ {24 MiB, 48 MiB, 96 MiB, 160 MiB}, K = 4.
- Arithmetic: with L = 32 MiB, 24 MiB < L ≤ 48 MiB, so one value is accepted and three are rejected. With L = 128 MiB, three are accepted and 160 MiB is rejected. With L = 1 GiB, all are accepted.
- An accepted case holds K × (F − 1 MiB) bytes in the cumulation during the hold.

**B2d. Observables and instruments.**
- (1) `MeteredPooledAllocator.INSTANCE.used()`, every 20 ms: the bytes of the RPC server's channel buffers. This is the usage side of the check, the cumulation that `frameLength` decides on.
- (2) The server WARN `RPC data length of F ... greater than max allowed L`, which gives both operands of the check.
- (3) Per connection, the sender's outcome: a response with `exception_class_name` = `org.apache.hadoop.hbase.exceptions.RequestTooBigException` (the connection header carries `version_info`), or a close (EOF or write error), with the number of body bytes written before it.
- Not observable directly: the decoder's internal `in.readableBytes()`, and the split between chunk-rounding and payload inside the allocator count. Hence the tolerances.

**B2e. Procedure.**
1. Do the B2a copy and build, then add the two (three, with `SlowFrameSender`) test files.
2. `cd $RUN/src && mvn -pl hbase-server test -Dtest=TestMaxRequestSizeMemory -Dhadoop.profile=3.0 2>&1 | tee $RUN/unit.log`. The method loops over the (L, F, K) cases in B2b and B2c, one server per case, and logs one line per case: `L F K baseline plateau peak outcomes`.
3. Collect the server WARN lines from `hbase-server/target/surefire-reports/*TestMaxRequestSizeMemory-output.txt`.
4. `jps` should show no leftover surefire JVM.

**B2f. Predictions.** Δ = plateau − baseline, K = 4 (MiB):

| L \ F | 24 | 48 | 96 | 160 |
|---|---|---|---|---|
| 32 MiB | accepted, Δ ∈ [92, 112] | rejected, Δ < 16 | rejected, Δ < 16 | rejected, Δ < 16 |
| 128 MiB | Δ ∈ [92, 112] | Δ ∈ [188, 208] | Δ ∈ [380, 400] | rejected, Δ < 16 |
| 1 GiB | Δ ∈ [92, 112] | Δ ∈ [188, 208] | Δ ∈ [380, 400] | Δ ∈ [636, 656] |

For accepted cases, Δ ∈ [K(F−1), K(F+4)] MiB. Rejected cases additionally show:
- a `RequestTooBigException` response on every connection within 1 s of connecting;
- fewer than 4 MiB of body bytes written before the close is detected (pacing plus the kernel socket buffers);
- one WARN per connection.

Boundary (K = 1, L = 32 MiB): F = L is accepted with Δ ∈ [31, 36] MiB and no WARN. F = L+1 is rejected with Δ < 4 MiB and a WARN.

> **A2 (2026-12-08, stage-4 audit, before any reading) — unit instrument, retained copies and frozen bands.**
> - **Instrument.** The banded quantity is `MeteredPooledAllocator.pinned()` = `pinnedDirectMemory() + pinnedHeapMemory()`
>   of the private allocator (bytes held by live buffers; huge allocations exactly). The filed `used()`
>   (`usedDirectMemory()`) counts whole 4 MiB pool chunks: every event-loop arena a connection's first 2 KiB read buffer
>   lands in adds a 4 MiB chunk that stays until the server stops, so with K = 4 the rejected band "Δ < 16 MiB" could read
>   exactly 16 MiB with nothing buffered. Pre-freeze known-answer check (`run1/prefreeze/unit-instcheck`, line `O48-KA`):
>   a 2,048 B buffer → `pinned` +2,048, `used` +4,194,304; a 24 MiB buffer → both +25,165,824; chunk size 4,194,304,
>   64 direct arenas. `used()` is recorded only. Resolution: exact bytes per 20 ms sample.
> - **Retained copies counted from source (shaded Netty 4.1 in hbase-thirdparty 4.1.14).** The frame decoder consumes
>   nothing until the frame is complete (`NettyRpcFrameDecoder.java:95-98`), so `ByteToMessageDecoder`'s merge cumulator
>   keeps every received byte in one cumulation buffer that grows by `ensureWritable`: powers of two up to the 4 MiB
>   threshold, then +4 MiB steps (`AbstractByteBufAllocator.calculateNewCapacity`); each growth reallocates and frees the
>   old buffer, and buffers above the 4 MiB chunk size are unpooled "huge" allocations of exactly that capacity. The held
>   bytes are 4 + header (11 B unit, 13 B cluster) + (F − 1 MiB − header) = F − 1 MiB + 4, so the held capacity is
>   F − 1 MiB rounded up to 4 MiB, **= F for every F in this design** (all multiples of 4 MiB). Per-read buffers (≤ 64 KiB)
>   are released after each merge; the connection-header frame (≈ 360 B) is consumed and released before the request
>   frame; no request object or heap copy exists because no frame completes. Expected plateau Δ = K·F (+ < 1 MiB);
>   transient peaks up to ≈ 2 × F per connection during a reallocation (recorded, not banded).
> - **Readings.** Accepted (F ≤ L): t_h = the last `holding` time over the K connections; plateau = median `pinned` in
>   [t_h + 1 s, t_h + hold − 1 s]; Δ = plateau − baseline. Rejected (F > L): the senders do not hold, so the reading is the
>   **peak** `pinned` over [connect, sender done + 1 s] minus baseline (stricter than a plateau).
> - **Frozen bands (unchanged values, made exact).** Accepted: Δ ∈ [K(F − 1 MiB), K(F + 4 MiB)] (the B2f table; boundary F = L,
>   K = 1: [31, 36] MiB); every connection `holding` with no response, close or write failure before its own hold-end;
>   0 WARN lines with this (F, L); server `exceptionRequestTooBig` delta 0. Rejected: Δpeak < K × 4 MiB (16 MiB at K = 4,
>   4 MiB at K = 1, as filed); exactly K WARN lines naming this F and L; `exceptionRequestTooBig` delta = K; every
>   connection ends (response, close, reset or write failure) and none reaches `holding`. A missing sample window (NA)
>   fails its band.
> - **Recorded only:** the client's exception class and "within 1 s" (A2 at B1), body bytes written before the failure
>   (kernel socket buffers; the filed "< 4 MiB"), `used()`, `receivedBytes`, and the B2a step-6 release after stop.
> - **Verdict mapping (B2g).** Refuted: a rejected case with Δpeak ≥ K·F/2 or a connection reaching `holding` (body
>   buffered), or the boundary differs (F = L rejected, or F = L + 1 accepted). Otherwise Not confirmed: an accepted case
>   flat (Δ < 16 MiB), any band failed, or a case of the frozen set missing. Otherwise **Confirmed — caps** (this includes
>   the lifted-limit row: F = 160 MiB rejected at 128 MiB and accepted within band at 1 GiB).

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| Rejected cells: Δ < 16 MiB and an exception or close; accepted cells: Δ within band | Claim confirmed: per-request buffering follows L |
| Some F > L case with Δ ≥ K × F / 2 | Claim wrong: the body of an over-limit frame is buffered (cap not effective) |
| F = 160 MiB flat under L = 128 but Δ ≈ 640 MiB under L = 1 GiB | Shows the key, not something else, is what blocks it (lifted-limit control) |
| Accepted cases do not move (Δ < 16 MiB) | Not confirmed: workload or instrument broken (e.g. wrong allocator, frames not reaching the decoder). Check the sender's bytes-written count and the allocator log line `Using ...MeteredPooledAllocator` |
| F = L rejected, or F = L+1 accepted | Boundary differs from the traced `>`; claim wrong in detail |
| Rejected with close but no RequestTooBig response | Possibly the header-split path (A3 step 5); the memory claim still holds; record it |

**B2h. Controls.**
- The lifted-limit row (L = 1 GiB) uses the same F and K. It separates "L blocks buffering" from "the server never buffers slow frames".
- Accepted cases in the same run are the positive control for the instrument.
- Baseline is taken per case on a fresh server.
- The private allocator instance excludes other Netty users in the JVM.
- A boundary pair at exactly L and L+1.
- The 1 MiB shortfall means no frame ever completes, so no request decoding or heap copy happens and the plateau isolates the cumulation.

### B3. Cluster tier

**B3a. Environment and build.**
- One Linux host, ≥ 16 GiB RAM free, JDK 8 (or 11).
- Build the distribution in the local copy: `cd $RUN/src && mvn clean install -DskipTests -Dhadoop.profile=3.0 && mvn package assembly:single -DskipTests -Dhadoop.profile=3.0`. Extract `hbase-assembly/target/hbase-2.6.7-bin.tar.gz` into `$RUN/dist` and set `HBASE_HOME=$RUN/dist/hbase-2.6.7`.
- Pseudo-distributed on the local filesystem: HMaster, one RegionServer, and HBase-managed ZooKeeper as separate JVMs.
- `conf/hbase-env.sh`:
  - `export HBASE_HEAPSIZE=2G`
  - `export HBASE_OFFHEAPSIZE=3G` (sets `-XX:MaxDirectMemorySize`)
  - `export HBASE_LOG_DIR=$RUN/logs`
  - `export HBASE_PID_DIR=$RUN/pids`
  - `export HBASE_MANAGES_ZK=true`
  - `export HBASE_REGIONSERVER_OPTS="$HBASE_REGIONSERVER_OPTS -XX:NativeMemoryTracking=summary"`
- `conf/hbase-site.xml`:
  - `hbase.cluster.distributed=true`
  - `hbase.rootdir=file://$RUN/root`
  - `hbase.wal.dir=file://$RUN/wal`
  - `hbase.tmp.dir=$RUN/tmp`
  - `hbase.zookeeper.property.dataDir=$RUN/zk`
  - `hbase.unsafe.stream.capability.enforce=false`
  - the knob from B3b
- Leave `hbase.rpc.server.impl` and `hbase.netty.rpcserver.allocator` unset, so the production defaults apply (Netty server, pooled allocator).
- Default ports (RS RPC 16020, RS info 16030, Master 16000/16010, ZK 2181). Check with `ss -ltn` that they are free.
- Data on `$RUN` (local disk, ≥ 5 GB free).
- Tools:
  - Compile `SlowFrameSender.java` (below) with `javac -cp "$($HBASE_HOME/bin/hbase classpath)" -d $RUN/tools SlowFrameSender.java`.
  - Compile `BigPut.java` (below) the same way.

`SlowFrameSender.java` (also used in B2 with a `runAll` entry):
```java
import java.io.*; import java.net.*;
import org.apache.hadoop.hbase.shaded.protobuf.ProtobufUtil;
import org.apache.hadoop.hbase.shaded.protobuf.generated.RPCProtos.*;
public class SlowFrameSender {
  // args: host port service F K holdSec rateMiBps shortfallBytes
  public static void main(String[] a) throws Exception {
    runAll(a[0], Integer.parseInt(a[1]), a[2], Long.parseLong(a[3]), Integer.parseInt(a[4]),
      Integer.parseInt(a[5]), Integer.parseInt(a[6]), Long.parseLong(a[7]));
  }
  public static void runAll(String h, int p, String svc, long F, int K, int hold, int rate, long sf)
      throws Exception {
    Thread[] t = new Thread[K];
    for (int i = 0; i < K; i++) { final int id = i;
      t[i] = new Thread(() -> { try { one(id, h, p, svc, F, hold, rate, sf); }
        catch (Exception e) { System.out.println("conn " + id + " ended: " + e); } });
      t[i].start(); }
    for (Thread x : t) x.join();
  }
  static void one(int id, String h, int p, String svc, long F, int hold, int rate, long sf)
      throws Exception {
    Socket s = new Socket(h, p); s.setTcpNoDelay(true);
    DataOutputStream out = new DataOutputStream(new BufferedOutputStream(s.getOutputStream(), 65536));
    DataInputStream in = new DataInputStream(s.getInputStream());
    Thread r = new Thread(() -> { try { while (true) { int n = in.readInt(); byte[] b = new byte[n];
        in.readFully(b); ResponseHeader rh = ResponseHeader.parseDelimitedFrom(new ByteArrayInputStream(b));
        System.out.println(System.currentTimeMillis() + " conn " + id + " response callId=" + rh.getCallId()
          + " exception=" + (rh.hasException() ? rh.getException().getExceptionClassName() : "none")); } }
      catch (Exception e) { System.out.println(System.currentTimeMillis() + " conn " + id + " closed: " + e); } });
    r.setDaemon(true); r.start();
    out.write(new byte[] { 'H', 'B', 'a', 's', 0, 80 });
    byte[] ch = ConnectionHeader.newBuilder()
      .setUserInfo(UserInformation.newBuilder().setEffectiveUser(System.getProperty("user.name")))
      .setServiceName(svc).setVersionInfo(ProtobufUtil.getVersionInfo()).build().toByteArray();
    out.writeInt(ch.length); out.write(ch); out.flush();
    ByteArrayOutputStream hb = new ByteArrayOutputStream();
    RequestHeader.newBuilder().setCallId(1).setMethodName("ClientService".equals(svc) ? "Mutate" : "echo")
      .setRequestParam(true).build().writeDelimitedTo(hb);
    out.writeInt((int) F);            // low 32 bits = unsigned frame length
    out.write(hb.toByteArray()); out.flush();   // length + header in one write
    long body = F - sf - hb.size(), sent = 0; byte[] z = new byte[65536];
    long t0 = System.nanoTime();
    try {
      while (sent < body) { int c = (int) Math.min(z.length, body - sent); out.write(z, 0, c); sent += c;
        long due = t0 + sent * 1_000_000_000L / (rate * 1048576L); long w = due - System.nanoTime();
        if (w > 0) Thread.sleep(w / 1_000_000, (int) (w % 1_000_000)); }
      out.flush();
      System.out.println(System.currentTimeMillis() + " conn " + id + " sent " + sent + " body bytes; holding");
      Thread.sleep(hold * 1000L);
    } catch (IOException e) {
      System.out.println(System.currentTimeMillis() + " conn " + id + " write failed after " + sent + " body bytes: " + e);
    } finally { s.close(); }
  }
}
```
The method name does not matter: an incomplete frame is never parsed, and a rejected one is answered from the header alone. The sender uses `Mutate` for `ClientService` (B3) and `echo` otherwise (B2).

`BigPut.java`, for the normal client path:
- Arguments: `table nCells`.
- `ConnectionFactory.createConnection(HBaseConfiguration.create())`.
- One `Put` on row `r-<nCells>` with `nCells` columns `f:q<i>`, each with a 1 MiB random value. Each cell is below the 10 MiB `hbase.client.keyvalue.maxsize`.
- `table.put(put)`. Print `OK` or the exception class, and the elapsed time.

**B3b. Knobs.**
- L ∈ {64 MiB = 67108864, default (key absent = 256 MiB), 1 GiB = 1073741824}.
- Set it in `$HBASE_HOME/conf/hbase-site.xml` as `<property><name>hbase.ipc.max.request.size</name><value>…</value></property>`.
- A full restart is required for each value (`stop-hbase.sh`, edit, `start-hbase.sh`): the key is final and is not reloaded by `update_config` (A1). Optionally run `update_config` once with a changed value and show that the WARN still prints the old L. This demonstrates that a restart is needed.

**B3c. Workload.**
- **W2 (memory, primary).** `java -cp "$RUN/tools:$($HBASE_HOME/bin/hbase classpath)" SlowFrameSender localhost 16020 ClientService <F> 4 30 200 1048576`, for F ∈ {48 MiB = 50331648, 128 MiB = 134217728, 384 MiB = 402653184}.
  - K = 4 connections, each held 30 s with its frame 1 MiB short.
  - Arithmetic: accepted cases hold 4 × (F − 1 MiB) = about 188 / 508 / 1532 MiB of direct memory. That is below `HBASE_OFFHEAPSIZE=3G` with ≥ 1.4 GiB headroom for transient copies.
  - If the host has < 16 GiB free, use K = 2 and halve the predicted numbers.
  - Space each run 20 s apart.
- **W1 (functional, normal client path).** Create the table once: `echo "create 'mr', {NAME=>'f'}" | hbase shell -n`. Then run `java -cp ... BigPut mr <n>` with n = L/1 MiB − 2 and n = L/1 MiB + 2 (for L = 64 MiB: 62 and 66; for the default: 254 and 258).
  - For the default, also set client `hbase.rpc.timeout` to 120000 in the client's classpath `hbase-site.xml`.
  - The request is the sum of the serialized KeyValues plus the header, which is about n MiB plus n × ~40 bytes. So n = L/1 MiB − 2 is below L and n = L/1 MiB + 2 is above it.
  - For L = 1 GiB, W1 uses n = 258 (accepted under 1 GiB, rejected under the default): this is the lifted-limit control on the normal path.

> **A3 (2026-12-08, stage-4 audit, before any reading; the `localhost` item found by the pre-freeze instcheck) — cluster runbook as run on `pc99`.**
> - No build in the copy: the node's built distribution (`/mydata/jingsong-s4-hbase/hbase-2.6.7`, from the same rel/2.6.7
>   source, `-Dhadoop.profile=3.0`) is copied to `$RUN/cluster/hbase` (environment.md §4); never `mvn install`.
> - `start-hbase.sh`/`stop-hbase.sh` ssh to localhost, which fails on these nodes: start `zookeeper`, `master`,
>   `regionserver` with `hbase-daemon.sh`; stop with `hbase master stop --shutDownCluster`, wait for each JVM pid to exit,
>   then `hbase-daemon.sh stop zookeeper`. `HBASE_CONF_DIR`, `HBASE_LOG_DIR`, `HBASE_PID_DIR` point into `$RUN/cluster`.
> - `conf/hbase-env.sh` as filed except **`HBASE_OFFHEAPSIZE=6G`** (filed 3G): at L = 1 GiB, F = 384 MiB, K = 4 each
>   connection holds 384 MiB and briefly 2 × that while it reallocates (A2), up to ≈ 3.0 GiB at once, which could hit
>   `OutOfDirectMemoryError` at 3G and close accepted connections. Predictions unchanged. `HBASE_OPTS` is left unset
>   (CMS on JDK 8), `HBASE_HEAPSIZE=2G`, NMT summary on the RegionServer.
> - `hbase-site.xml` as filed, data under `$RUN/cluster/data`. Table `mr` is created with
>   `SPLIT_POLICY => DisabledRegionSplitPolicy` (a 258 MiB put must not split the only region mid-run).
> - The RegionServer binds its RPC port to the host address (`Bind to /198.22.255.110:16020`), not to `localhost`: the
>   sender connects to `$(hostname -f)` (= `pc99.cloudlab.umass.edu`). JMX stays on `localhost:16030`.
> - Tools compiled with `javac -cp "$(hbase --internal-classpath classpath)"`; run with the log4j jars of
>   `lib/client-facing-thirdparty` prepended. W1 uses a client conf dir first on the classpath with
>   `hbase.rpc.timeout=120000` (all W1 runs, not only the default), `hbase.client.retries.number=3` and
>   `hbase.client.operation.timeout=300000`, so that a rejected put that the client sees as a reset (A2 at B1) and retries
>   ends within minutes. Default ports (2181, 16000/16010, 16020/16030), checked free first.
> - Sequence per L (B3e): write the site file, start, (create `mr` on the first start), record `VM.flags`, start one
>   sampler (every ~1 s: VmRSS, NMT `Internal` committed via `jcmd VM.native_memory summary scale=KB`, IPC JMX, direct
>   BufferPool), 20 s, then for each F: JMX read, `VM.native_memory baseline`, sender (K = 4, hold 30 s, 200 MiB/s,
>   1 MiB short), wait until every connection is `holding` or has ended, 15 s, `VM.native_memory summary.diff scale=KB`,
>   wait for the sender, 15 s (JMX values are cached ~10 s), JMX read, WARN lines added to the RS log since the start of
>   the run, 5 s; then W1 (JMX, BigPut, 15 s, JMX, WARN lines, 5 s); stop sampler and cluster. The optional
>   `update_config` demonstration is not run.

**B3d. Observables and instruments.** RS pid: `RS=$(jps | awk '/HRegionServer/{print $1}')`.
- **NMT:** `jcmd $RS VM.native_memory baseline` before each W2 run, then `jcmd $RS VM.native_memory summary.diff` at hold + 15 s. Read the committed delta of category **Other** (JDK 11, where `Unsafe.allocateMemory` / Netty direct is accounted) or **Internal** (JDK 8). Record the total committed delta too.
- **RSS:** `grep VmRSS /proc/$RS/status`, sampled every 1 s by a loop into `$RUN/rss.csv` throughout each run.
- **Direct BufferPool (secondary):** `curl -s 'http://localhost:16030/jmx?qry=java.nio:type=BufferPool,name=direct'` → `MemoryUsed`. It may stay flat if Netty allocates without `DirectByteBuffer` cleaners; that is expected and is why NMT is primary.
- **IPC metrics:** `curl -s 'http://localhost:16030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=IPC'` → `exceptions.requestTooBig`, `receivedBytes`, before and after each run. `receivedBytes` counts only complete frames (`NettyRpcServerRequestDecoder`), so W2 should not move it, and W1 moves it only for accepted Puts.
- **Logs:** `grep 'RPC data length of' $RUN/logs/hbase-*-regionserver-*.log` gives the operand pair (F, L).
- **Sender output:** response or close per connection, and body bytes written.
- Not observable directly: which buffers make up the NMT delta (any other native allocation during the window adds noise). RSS also includes heap growth. Hence the 64 MiB noise floor, and the requirement for rejected-versus-accepted contrast at the same F.

**B3e. Procedure.**
1. Do the build and configuration from B3a. `df -h $RUN; free -g`.
2. For each L in B3b:
   1. Set the key (or remove it for the default).
   2. `$HBASE_HOME/bin/start-hbase.sh`, then wait for `echo status | hbase shell -n` to show 1 live server.
   3. Create table `mr` on the first start.
   4. Record `jcmd $RS VM.flags | tr ' ' '\n' | grep MaxDirect`.
   5. Start the RSS sampler: `while sleep 1; do echo $(date +%s),$(awk '/VmRSS/{print $2}' /proc/$RS/status) >> $RUN/rss-L.csv; done &`.
   6. For each F in B3c, run W2: NMT baseline, read IPC metrics, run the sender (about 30–40 s), take the NMT diff at about 15 s into the hold, read IPC metrics again, wait 20 s.
   7. Run W1 for n below and above L, reading IPC metrics before and after each Put.
   8. Stop the sampler. `$HBASE_HOME/bin/stop-hbase.sh`. `jps` must show no HMaster, HRegionServer or HQuorumPeer.
3. Collect the logs, CSVs and NMT outputs into `$RUN/results/`.

**B3f. Predictions.** NMT Other/Internal committed delta during the hold, K = 4 (MiB):

| L \ F | 48 | 128 | 384 |
|---|---|---|---|
| 64 MiB | accepted: 188–210 | rejected: < 64 | rejected: < 64 |
| 256 MiB (default) | 188–210 | 508–530 | rejected: < 64 |
| 1 GiB | 188–210 | 508–530 | 1532–1560 |

- RSS rises by about the same amounts (±128 MiB) and falls back within about 10 s of the sender closing for huge buffers.
- Every rejected run shows `exceptions.requestTooBig` += 4, four WARN lines with the given F and L, and the sender shows `RequestTooBigException` and a close within 1 s with < 4 MiB written.
- Every accepted run shows no WARN and `receivedBytes` unchanged during W2.
- W1:
  - n below L: `OK`, `receivedBytes` += about n MiB.
  - n above L: `org.apache.hadoop.hbase.exceptions.RequestTooBigException` with no retries (it is a `DoNotRetryIOException`, `RequestTooBigException.java:29`), `requestTooBig` += 1, and `receivedBytes` unchanged by the Put.
  - n = 258 is rejected under the default and accepted under L = 1 GiB.

> **A4 (2026-12-08, stage-4 audit, before any reading) — cluster readings, retained copies, allowances and frozen bands.**
> - **Retained copies** as in A2: each accepted connection holds one buffer of capacity F (huge, unpooled, allocated with
>   `Unsafe.allocateMemory`, which JDK 8 NMT counts under `Internal`, exact in KB). Expected NMT `Internal` committed delta
>   at the diff = 4F. **Allowance +32 MiB above 4F**: up to 4 × 4 MiB new pool chunks (a connection's first read buffer in
>   an event-loop arena without a chunk; the chunk stays — the pre-freeze instcheck showed +4.0 MiB retained after one
>   K = 1 connection) and 16 MiB for other native activity in the ≈ 50 s window (instcheck idle drift +1–13 KB per 15 s).
>   Band: **[4(F − 1 MiB), 4F + 32 MiB]** — 188–224 / 508–544 / 1532–1568 MiB for F = 48 / 128 / 384 (filed upper edges
>   210 / 530 / 1560 left no room for the chunks). Validity: the diff time lies inside every connection's hold.
> - **Rejected W2 runs**: the senders fail within ≈ 1 s and never hold, so the filed diff 15 s later measures release, not
>   accumulation. The banded reading is the **peak of the ~1 s sampler `Internal` series** between the sender start and the
>   diff time, minus the last sample before the start: **< 64 MiB** (as filed; K × 16 MiB). The diff is recorded.
>   Disallow evidence (banded): exactly 4 WARN lines naming this F and the configured L; JMX `exceptions.requestTooBig`
>   +4; every connection ends (response, close, reset or write failure) and none reaches `holding`.
> - **Accepted W2 runs** (banded): every connection `holding` until its own hold-end, 0 WARN lines, `requestTooBig` +0.
> - **W1** (banded): below L — put OK and 0 WARN lines; above L — put fails, ≥ 1 WARN line, each naming the configured L
>   and an F > L, and `requestTooBig` delta = number of WARN lines (retries, if any, each count once); L = 1 GiB, n = 258 —
>   put OK, 0 WARN lines. Request size for the classification: n × (1 MiB + 40 B) + 200 B (the instcheck WARN for n = 66
>   named 69,207,639 B = 66 MiB + 1,623 B).
> - **Recorded only:** RSS (glibc may keep freed blocks; the filed ±128 MiB and the fall-back within 10 s), BufferPool
>   direct `MemoryUsed`, `receivedBytes` (W2 and W1), the client exception class, retries and elapsed time, body bytes before a
>   failure, the rejected runs' NMT diff.
> - **Verdict mapping (B3g).** Refuted: a rejected W2 run with an `Internal` peak delta ≥ K·F/2 or a connection reaching
>   `holding`, or an above-L W1 put that succeeds. Otherwise Not confirmed: an accepted W2 run flat (< 64 MiB), any band
>   failed, or a run of the frozen set missing. Otherwise **Confirmed — caps**.

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| Rejected cells < 64 MiB, accepted cells within band, same F flips with L | Claim confirmed on real daemons |
| A rejected cell with Δ ≥ 2 × F (half of K × F) | Claim wrong: the body of an over-limit frame is buffered in the RS |
| Accepted cells flat (< 64 MiB) | Not confirmed: the instrument does not see Netty direct memory, or the sender did not reach the decoder. Fall back to RSS. If RSS is also flat, check the sender's bytes-written count and RS connection logs |
| WARN's L differs from the configured value | Configuration not loaded (wrong file, or no restart); rerun |
| W1 above-L Put succeeds | Claim wrong for the normal client path (or the request was smaller than computed; check the WARN's F) |
| Memory for accepted frames is K × F without limit across K | Expected: this is not a claim failure. The key is per request; the aggregate is outside it (A3 step 5) |

**B3h. Controls.**
- The same F is run under three L values: the lifted-limit control (1 GiB) shows the RS will buffer 384 MiB frames when the key allows it.
- Accepted cells in the same run are the positive control for the instruments.
- The NMT baseline is retaken before every run.
- Nothing else runs against the cluster during W2 (no table load; W1 runs after W2).
- The incomplete frame keeps the buffer at a steady size, so 1 s sampling cannot miss it.
- `receivedBytes` and the WARN tie each reading to the decoder decision.

**B4. Risks and cleanup.**
- Memory: up to about 1.6 GiB direct plus a 2 GiB heap in the RS, plus about 1.5 GiB of transient copies; the sender itself uses little. Use K = 2 on small hosts.
- Disk: the build (~10 GB in `$RUN/src`, `~/.m2`) and HBase data (W1 writes at most about 260 MiB per Put, on `$RUN`). Nothing goes to shared storage.
- Ports 16000/16010/16020/16030/2181: check that they are free first.
- The sender keeps sockets open for only 30 s; kill it with Ctrl-C if needed.
- Cleanup:
  - `$HBASE_HOME/bin/stop-hbase.sh` (this also stops the managed ZK).
  - If anything remains, `$HBASE_HOME/bin/hbase-daemon.sh stop regionserver|master|zookeeper` and then `kill <pid>`.
  - `jps` must list no HMaster, HRegionServer, HQuorumPeer, surefire or SlowFrameSender.
  - `kill %1` for the RSS loop.
  - `rm -rf $RUN/root $RUN/wal $RUN/zk $RUN/tmp` after the results are copied.
- Unit tier: surefire forks exit at the end; check `jps`.

> **A5 (2026-12-08, before any reading) — analysis scripts frozen with this file.** `analyze_unit.py` (B2 bands, A2) and
> `analyze_cluster.py` (B3 bands, A4) in the harness apply the bands above and print one `VERDICT` line per tier; they were
> tested before the freeze on hand-made known-answer inputs for every verdict branch (`known_answer_unit.py`,
> `known_answer_cluster.py`) and end to end on the real pre-freeze instcheck outputs. Their sha256 are recorded in the
> results file (§1, "Analysis scripts at freeze"). A change after the first reading is run beside the frozen script, never
> in its place.

## C. Sources read

- ~/writeup-hbase/playbook-autonomous.md
- ~/writeup-hbase/_TEMPLATE-autonomous.md
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/NettyRpcFrameDecoder.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/RpcServer.java (lines 140-215, 280-340)
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/NettyServerRpcConnection.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/NettyRpcServer.java (lines 80-320)
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/NettyRpcServerRequestDecoder.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/NettyRpcServerPreambleHandler.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/ServerRpcConnection.java (processOneRpc, processConnectionHeader, processRequest, processPreamble excerpts)
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/SimpleServerRpcConnection.java (grep, lines 300-307)
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/RpcServerFactory.java (grep)
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/MetricsHBaseServer.java (grep)
- hbase-server/src/main/java/org/apache/hadoop/hbase/replication/regionserver/HBaseInterClusterReplicationEndpoint.java (grep)
- hbase-hadoop-compat/src/main/java/org/apache/hadoop/hbase/metrics/ExceptionTrackingSource.java (grep)
- hbase-client/src/main/java/org/apache/hadoop/hbase/security/AuthMethod.java (grep)
- hbase-client/src/main/java/org/apache/hadoop/hbase/exceptions/RequestTooBigException.java (grep)
- hbase-client/src/main/java/org/apache/hadoop/hbase/shaded/protobuf/ProtobufUtil.java (grep, getVersionInfo)
- hbase-common/src/main/java/org/apache/hadoop/hbase/HConstants.java (grep)
- hbase-common/src/main/java/org/apache/hadoop/hbase/util/ReflectionUtils.java (grep)
- hbase-common/src/main/resources/hbase-default.xml (grep)
- hbase-protocol-shaded/src/main/protobuf/RPC.proto
- hbase-protocol-shaded/src/main/protobuf/test_rpc_service.proto (grep)
- hbase-server/src/test/java/org/apache/hadoop/hbase/client/TestRequestTooBigException.java
- hbase-server/src/test/java/org/apache/hadoop/hbase/ipc/AbstractTestIPC.java (lines 250-300)
- hbase-server/src/test/java/org/apache/hadoop/hbase/ipc/TestProtobufRpcServiceImpl.java (lines 50-70)
- conf/hbase-env.sh (grep)
- pom.xml (grep: hbase-thirdparty.version, surefire argLine)

## D. Stage-4 feedback

**2026-12-08 — stage 4 run 1 (node `pc99`), results:
`experiments/capacity-enforcement-exp/hbase/stage4-runtime-verification/jingsong/results/hbase.ipc.max.request.size-decode-maxFrameLength--autonomous.md`.**
Frozen after amendments A1–A5 (sha256 `828a0ac13456444a01cff30631b2c640ab7739849d9c5e016ea18449c7ac95cd`, before any reading).

- **Unit (B2): Confirmed — caps.** All 14 cases in band. Accepted frames pinned exactly K·F of the private allocator
  (96 / 192 / 384 / 640 MiB for K = 4 × 24 / 48 / 96 / 160 MiB); rejected frames ≤ 0.01 MiB, with 4 WARN lines naming (F, L),
  `requestTooBig` +4 and a `RequestTooBigException` response then a reset on every connection; boundary F = L held 32.00 MiB,
  F = L + 1 rejected; F = 160 MiB rejected at L = 128 MiB and held (640 MiB) at L = 1 GiB.
- **Cluster (B3): Confirmed — caps.** RegionServer NMT `Internal` +208 / +528 / +1552 MiB for accepted 4 × 48 / 128 / 384 MiB
  frames (4F + 16 MiB of pool chunks), ≤ +16.04 MiB for rejected ones; F = 128 MiB flips between 64 MiB and the default,
  F = 384 MiB between the default and 1 GiB; W1 puts of 66 MiB (L = 64 MiB) and 258 MiB (default) fail with
  `RequestTooBigException`, 258 MiB succeeds at 1 GiB.
- **Effect: caps. Outcome class: true positive** (estimate `positive`).
- Corrections to this file's design (applied as A1–A5): the unit metric `usedDirectMemory()` counts 4 MiB pool chunks per
  event-loop arena and would have read exactly 16 MiB on rejected K = 4 cells (banded `pinnedDirectMemory()` instead); the
  held capacity is F − 1 MiB rounded up to 4 MiB (= F here), plus up to 4 MiB per new arena in the RegionServer; rejected
  cells must be read as a peak during the send, not 15 s later; the sender must connect to the host address, not
  `localhost`; `HBASE_OFFHEAPSIZE=3G` is too tight (direct peak +2984 MiB during the 4 × 384 MiB sends: cumulation growth
  copies the buffer, ≈ 2× the held bytes); a raw client may get a reset instead of the exception response.

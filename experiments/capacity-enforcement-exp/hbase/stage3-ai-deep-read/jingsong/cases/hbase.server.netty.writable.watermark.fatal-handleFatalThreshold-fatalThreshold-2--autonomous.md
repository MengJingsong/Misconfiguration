# hbase.server.netty.writable.watermark.fatal — verification solution  <!-- file: cases/hbase.server.netty.writable.watermark.fatal-handleFatalThreshold-fatalThreshold--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | [`NettyRpcServerChannelWritabilityHandler.java:95`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/NettyRpcServerChannelWritabilityHandler.java#L95) (`if (outboundBytes < fatalThreshold)` in `handleFatalThreshold`; this is also the main enforcement point) |
| Pinned source | `rel/2.6.7` |
| Session / date | autonomous stage-3 agent, 2026-12-07 |
| Estimate | `positive`: when the key is > 0 (and the watermarks allow it), the RPC server closes a connection as soon as a response write finds that connection's Netty outbound buffer at or above the threshold. Closing it releases the retained response buffers, so the response memory a single client connection holds is capped at about threshold + one response. The cap is per connection, it only applies when set (the default 0 disables it), and it can overshoot by up to one response. |
| Ground | — |

## A. Constraint trace

**A1. The constraint.**
- Name: `hbase.server.netty.writable.watermark.fatal` (exact key, no placeholder).
- Kind: configuration key. It is declared as `NettyRpcServer.CHANNEL_WRITABLE_FATAL_WATERMARK_KEY` at
  [`NettyRpcServer.java:127-128`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/NettyRpcServer.java#L127-L128),
  with default `CHANNEL_WRITABLE_FATAL_WATERMARK_DEFAULT = 0` at `NettyRpcServer.java:129`.
- It has no entry in `hbase-common/src/main/resources/hbase-default.xml` (grep finds no `watermark`), so the Java default 0 applies and nothing competes with it.
- Unit: bytes. It is read with `conf.getInt`, so it is an `int` and the maximum is about 2 GiB.
- Default 0 means disabled (`NettyRpcServerChannelWritabilityHandler.java:89`).
- Related keys that gate it: `hbase.server.netty.writable.watermark.low` and `hbase.server.netty.writable.watermark.high` (`NettyRpcServer.java:104-117`, both default 0).
  - If either of these is non-zero (watermarks enabled) and `fatal <= high`, the fatal value is ignored and forced to 0, with a WARN (`NettyRpcServer.java:252-259`).
  - If both are 0 (the default), the fatal threshold applies on its own.
- How to set it: in `hbase-site.xml` on the server whose RPC server you want to cap (RegionServer, and also HMaster, which runs its own `NettyRpcServer`).
  - It is read at construction (`NettyRpcServer.java:160`, `configureNettyWatermarks` at `:211-217`).
  - It is re-read online by `onConfigurationChange` (`NettyRpcServer.java:206-209`). On a RegionServer, that is reached from `RSRpcServices.onConfigurationChange` (`RSRpcServices.java:1346-1348`), which `HRegionServer.registerConfigurationObservers` registers (`HRegionServer.java:2464`). So `update_config` / `update_all_config` in `hbase shell` applies it without a restart.
  - The handler reads the value through a supplier on every write (`NettyRpcServer.java:190-192`), so an online change affects connections that already exist.
- Who reads it: the process hosting `NettyRpcServer`, which is the default RPC server (`RpcServerFactory.java:56`). For client traffic, that is the RegionServer.

**A2. What it caps.**
- Resource: daemon memory held by responses that are queued but not yet written to one client connection, per connection.
- What that memory is:
  - Response header/PB bytes are heap (`ByteBuffer.allocate`, `ServerCall.java:475`).
  - The cell block is either a pooled buffer from `ByteBuffAllocator` or a heap buffer (`ServerCall.java:307-322`).
    - The pool (`hbase.server.allocator.pool.enabled`, default true, `RSRpcServices.java:1325`) holds direct buffers (`ByteBuffAllocator.java:398`).
    - Once the pool is exhausted, allocations fall back to heap (`ByteBuffAllocator.java:297`).
  - With TLS, Netty's own direct buffers are also involved (HBASE-27947).
- These buffers are wrapped without copying (`Unpooled.wrappedBuffer`, `NettyRpcServerResponseEncoder.java:48`). They are released only when the write completes or fails (`resp.done()`, `NettyRpcServerResponseEncoder.java:49`; `ServerCall.java:161-170`).
- Quantity compared: `NettyUnsafeUtils.getTotalPendingOutboundBytes(channel)`, which is Netty's `ChannelOutboundBuffer.totalPendingWriteBytes()` (`NettyUnsafeUtils.java:53-60`). That is the sum of readable bytes of the flushed and unflushed messages in the channel's outbound buffer, plus small size estimates for write tasks still queued on the event loop.

**A3. Mechanism.**
1. Pipeline setup:
   - Each accepted channel gets `NettyRpcServerChannelWritabilityHandler` as the last handler (`NettyRpcServer.java:190-192`).
   - Outbound writes travel from tail to head, so this handler sees each `RpcResponse` before `NettyRpcServerResponseEncoder`.
2. How a response is written:
   - A handler thread finishes a call and runs `NettyServerCall.sendResponseIfReady` (`NettyServerCall.java:54-58`).
   - That calls `NettyServerRpcConnection.doRespond`, which calls `safeWriteAndFlush(channel, resp)` (`NettyServerRpcConnection.java:118-120`).
   - The write executes on the channel's event loop.
3. `write()` runs `handleFatalThreshold(ctx)` (`NettyRpcServerChannelWritabilityHandler.java:66`), which:
   - reads the supplier (`:88`) and returns false if the threshold is ≤ 0 (`:89-91`);
   - reads `outboundBytes` (`:94`);
   - checks **[`if (outboundBytes < fatalThreshold)`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/NettyRpcServerChannelWritabilityHandler.java#L95)** and returns false (`:95-97`).
4. Outcome below the limit: the write proceeds (`:76`). The encoder wraps the response buffers and adds them to the outbound buffer, so pending grows by the size of this response.
5. Outcome at or above the limit:
   - If the channel is open: it increments `maxOutboundBytesExceeded` (`:100`), logs a WARN "Closing connection because outbound buffer size of {outboundBytes} exceeds fatal threshold of {F}" (`:101-103`), and calls `NettyUnsafeUtils.closeImmediately` (SO_LINGER 0, `unsafe().close`, `NettyUnsafeUtils.java:44-48`).
   - The current write's promise fails and the response is released (`:67-74`).
   - Closing the channel fails every pending write in the outbound buffer, which fires the encoder listener's `resp.done()` and frees the cell-block buffers.
   - The client sees a reset and `ConnectionClosedException` and must reconnect and retry.
   - Later writes to the closed channel: `outboundBuffer()` is null, so the operand is 0 (`NettyUnsafeUtils.java:56-58`), the check passes, and the write fails on the closed channel. So the counter increments once per close.
6. Overshoot and bypass:
   - The check runs *before* the current message is added. A write that sees `pending < F` can raise pending to `< F + size(response)`, so the peak is `< F + max single response`.
   - A single response is not bounded by this key. Scans are bounded by `hbase.server.scanner.max.result.size`; Get/Multi results can be large.
   - The check runs only on writes. Pending bytes that stop growing below F are never reclaimed by this mechanism.
   - Responses not yet handed to the event loop (in the event loop's task queue) count only as Netty's small per-task size estimate.
   - The cap is per channel. N connections can together hold N×(F+S).
   - It is ignored when watermarks are enabled and `F <= high` (`NettyRpcServer.java:252-259`).
   - With pooled (direct) cell blocks, closing returns buffers to the HBase pool rather than to the OS. Process direct memory does not shrink; pooled usage drops.

> **Amendment A6 (stage-4 audit, 2026-12-08) — every retained copy of a pending response.** Traced in the pinned
> source and in the bundled Netty (hbase-thirdparty 4.1.14 = Netty 4.1.131, read with `javap`):
> - The operand per message is `readableBytes + 96`: `ChannelOutboundBuffer.addMessage` adds a fixed entry overhead
>   of 96 B (`io.netty.transport.outboundBufferEntrySizeOverhead`). A `writeAndFlush` from a handler thread also adds
>   `8 + 32 = 40` B per write task still queued on the event loop (unknown-size estimate 8 for an `RpcResponse`, plus
>   `writeTaskSizeOverhead` 32), removed when the task runs.
> - **Two copies of each pending response are held, not one.** (1) The response's heap buffers (header/PB and the cell
>   block) stay reachable from the encoder's write listener (`NettyRpcServerResponseEncoder.java:48-49` captures `resp`
>   and `buf`) until the write completes or fails. With the reservoir off the cell block is one heap `ByteBuffer` built
>   by `ByteBufferOutputStream` (`CellBlockBuilder.buildCellBlock`, `ServerCall.java:307-322`): it grows by doubling from
>   16 KiB or straight to the needed size, so 16 cells of 65,563 B end at exactly 1,049,008 B and one 1 MiB cell at
>   exactly its encoded size. (2) The transport copies every heap `ByteBuf` into a **pooled direct** buffer when the
>   message enters the outbound buffer (`AbstractEpollStreamChannel.filterOutboundMessage` /
>   `UnixChannelUtil.isBufferCopyNeededForWrite` → `newDirectBuffer` with the channel's `PooledByteBufAllocator`), so
>   the readable bytes also sit in a direct run (1,310,720 B for a ~1.0 MiB response, Netty's 1.25 MiB size class),
>   inside 4 MiB pool chunks. The close releases both: the outbound buffer releases the direct copies and the failed
>   promises run `resp.done()`.
> - So held server memory per pending response is about 1 × operand on heap plus ≥ 1 × operand in direct memory.

**A4. Other consumers.**
- Requests waiting in the call queue are bounded separately (`hbase.ipc.server.max.callqueue.size` / `.length`).
- Responses being built on handler threads.
- The `ByteBuffAllocator` pool itself (pre-sized, never shrinks).
- Netty's pooled direct allocator for socket I/O and TLS (`hbase.netty.rpcserver.allocator`, `NettyRpcServer.java:94`).
- Kernel socket send buffers (`net.ipv4.tcp_wmem`). These are outside the JVM and not counted in the operand.
- Other channels' outbound buffers.
- Memstore, block cache.
- The high/low watermarks do not cap memory. They only stop reading *new* requests (`setAutoRead(false)`, `NettyRpcServerChannelWritabilityHandler.java:110-114`). Already accepted requests still produce responses.

**A5. Evidence beyond the source.**
- HBASE-27947 "RegionServer OOM under load when TLS is enabled" (fix version 2.6.0), https://issues.apache.org/jira/browse/HBASE-27947. Slow readers let the outbound buffer grow until direct-memory OOM. That issue introduced the low/high/fatal keys and the metrics `nettyTotalPendingOutboundBytes` and `nettyMaxPendingOutboundBytes` in `Hadoop:service=HBase,name=RegionServer,sub=IPC`.
- Existing test `hbase-server/src/test/java/org/apache/hadoop/hbase/ipc/TestNettyChannelWritability.java:89-106`. It sets fatal=1 and only asserts that the connection fails and `maxOutboundBytesExceeded > 0`. It does not measure the operand against the limit.
- The HBase reference guide in the tree (`src/main/asciidoc`) does not mention the key.

## B. Verification solution

**B1. Claim under test.**
- With `hbase.server.netty.writable.watermark.fatal = F > 0` (watermarks off), the bytes of not-yet-written responses held for one client connection never exceed `F + S`, where S is the largest single response.
  - When a write finds pending ≥ F, the connection is closed and the held response memory is released.
- With F = 0, the same workload holds about N×S for that connection, where N is the number of in-flight responses.
- The claim is wrong if any of these happens:
  - pending (or retained heap) on one channel rises clearly above F + S with F > 0;
  - no close happens even though pending reaches F;
  - memory is not released after the close.

### B2. Unit tier

**B2a. Environment and build.**
- Linux, JDK 8, Maven ≥ 3.5.
- Copy the tree to local disk: `rsync -a ~/hbase-2.6.7/ /mydata/$USER-fatal/src/`. Never build in the shared tree.
- Build:
  - `cd /mydata/$USER-fatal/src && mvn -pl hbase-server -am install -DskipTests -Dhadoop.profile=3.0`
- New test file: `hbase-server/src/test/java/org/apache/hadoop/hbase/ipc/TestFatalWatermarkCap.java`.
  - It is in package `org.apache.hadoop.hbase.ipc`, so it can reach the package-private `allChannels`, `metrics` and `NettyServerRpcConnection`.
  - Use JUnit 5 with `@Tag(RPCTests.TAG) @Tag(MediumTests.TAG)`, modelled on `TestNettyChannelWritability`.
- Run:
  - `mvn -pl hbase-server test -Dtest=TestFatalWatermarkCap -Dhadoop.profile=3.0`
- Surefire's default heap (from the pom's `argLine`) is enough: at most about 70 MiB of buffers are held.

> **Amendment A1 (stage-4 audit, 2026-12-08) — unit runbook.** Executed from a per-case source copy on node `pc99`
> (`/mydata/jingsong-s4-hbase/<stem>-run1/src`, made with `copy-source.sh`), with the HBase 2.6.7 modules already in
> `~/.m2` (no `mvn install` from the copy). The test class is the stage-4 harness file
> `TestFatalWatermarkCap.java`. It runs in two surefire invocations, because a `MediumTests` class has a 6-minute class
> timeout (`HBaseJupiterExtension`):
> `mvn -B -pl hbase-server test -Dtest=TestFatalWatermarkCap -Dhadoop.profile=3.0 -DfailIfNoTests=false -Ds4.mode=u1`
> (K5, a discarded warm-up arm `u1(F=16 MiB)`, then U1 × 3 repeats) and the same with `-Ds4.mode=u2` (U2 × 3 repeats).
> Surefire JVM: `-Xmx2200m -Xms1000m`, no GC flag (from `hbase-surefire.argLine`; not overridden).
> Server `Configuration` additions, none of which touches the checked path:
> - `hbase.ipc.server.max.callqueue.length = 1000`: `FifoRpcScheduler(conf, 1)` otherwise caps its queue at
>   1 × 10 = 10 calls (`FifoRpcScheduler.java:49-50`), which would reject part of the 64 calls with
>   `CallQueueTooBigException` and break the F = 0 control.
> - `hbase.netty.worker.count = 1`: each in-JVM server gets its own small event-loop group (`stop()` does not shut it
>   down); each server gets a unique name.
> - `hbase.netty.rpcserver.allocator = TestFatalWatermarkCap$ServerAlloc`: a fresh `PooledByteBufAllocator(true)` per
>   server, the same class and defaults as `PooledByteBufAllocator.DEFAULT` (the default for this key,
>   `NettyRpcServer.java:314-316`). It isolates the server channel's direct buffers so that
>   `pinnedDirectMemory()` (bytes of live pooled buffers) measures the server-side copies (A3).

**B2b. Knobs.**
- `conf.setInt(NettyRpcServer.CHANNEL_WRITABLE_FATAL_WATERMARK_KEY, F)` on the server `Configuration`, one fresh server per value. Values of F:
  - `0`: disabled; the uncapped baseline.
  - `524288` (512 KiB < S): shows the one-response overshoot.
  - `4194304` (4 MiB).
  - `16777216` (16 MiB).
  - `33554432` (32 MiB).
- Low/high stay 0.
- Config-gating check (K5): set low=8 MiB, high=16 MiB, fatal=16 MiB. Assert `rpcServer.getWriteBufferFatalThreshold() == 0` right after construction (no workload).

**B2c. Workload.**
- Server: like `TestNettyChannelWritability.createRpcServer` — `new NettyRpcServer(null, "t", [SERVICE], localhost:0, conf, new FifoRpcScheduler(conf, 1), false)`, with `reservoirEnabled=false` so cell blocks are heap.
- Client: one `NettyRpcClient(conf)`, so there is a single channel.
- N = 64 concurrent async `echo` calls through `TestProtobufRpcServiceImpl.newStub(...)`.
- Each call carries C = 16 cells. Each cell is a `KeyValue(row "r", fam "f", qual "q", value 65536 bytes)`. The echo service returns the same cells in the response cell block.
- Response size arithmetic:
  > **Amendment A2 (stage-4 audit, 2026-12-08) — echo service.** The server runs `ServerCellsEcho`, an implementation
  > of the same `TestProtobufRpcProto` service whose `echo` returns 16 **server-made** heap `KeyValue`s (row `r`,
  > `f:q`, 65,536-byte value) and the request's message; the client's requests carry **no cells** (message `hello`).
  > Reason: `TestProtobufRpcServiceImpl.echo` returns the request's own cells, but `CallRunner.run` releases the request
  > buffer (`call.cleanup()`, `CallRunner.java:156`) **before** `call.setResponse` builds the cell block
  > (`CallRunner.java:160`). With 1 MiB of request cells in a pooled direct buffer this is a use-after-free: the
  > pre-freeze harness check crashed the surefire JVM (SIGSEGV in `Unsafe.copyMemory` under
  > `CellBlockBuilder.encodeCellsTo`, `hs_err` kept). The response cell block is unchanged (16 × 65,563 =
  > 1,049,008 B), and without request cells no request frame stays retained beside the responses.

  - KeyValue length = 8 + key 15 + 65536 = 65559 bytes.
  - The KeyValueCodec adds a 4-byte length prefix, giving 65563 bytes per cell.
  - 16 cells give 1,049,008 bytes, plus about 30 bytes of header/PB/length.
  - So S ≈ 1.0004 MiB.
- Uncapped total is N×S ≈ 64.03 MiB, which exceeds every F > 0 tested.
- **U1 (deterministic, no flush).** Override `createNettyServerRpcConnection` and `doRespond(resp)` as follows:
  ```java
  channel.eventLoop().execute(() -> {
    long before = NettyUnsafeUtils.getTotalPendingOutboundBytes(channel);
    boolean open = channel.isOpen();
    channel.write(resp);
    long after = NettyUnsafeUtils.getTotalPendingOutboundBytes(channel);
    samples.add(new long[]{before, after, open ? 1 : 0});
    done.countDown();
  });
  ```
  - Nothing is flushed, so every response stays in the outbound buffer.
  - Running inside the event loop makes the readings exact and ordered.
  - After the latch reaches 64, for F = 0 only: run `for (Channel c : rpcServer.allChannels) c.eventLoop().execute(c::flush)` so the calls complete.
  - Client `hbase.rpc.timeout` = 60000.
- **U2 (realistic slow reader, normal `writeAndFlush`).**
  - Keep the default `doRespond`.
  - Put an in-JVM TCP relay between client and server:
    - a `ServerSocket` on localhost:0;
    - per accepted socket, an upstream `Socket` with `setReceiveBufferSize(65536)` set before `connect` to the server;
    - thread A copies client→server continuously;
    - thread B copies server→client only while a `volatile boolean gateOpen` is true. Start with it false, so B never reads.
  - The client connects to the relay's port.
  - Issue the same 64 calls. The server's socket send buffer and the relay's receive buffer absorb K bytes (bounded by `net.ipv4.tcp_wmem` max plus 64 KiB). The rest piles up in Netty's outbound buffer.
  - After 30 s, open the gate (F = 0) or stop the relay, and stop the server.

**B2d. Observables and instruments.**
- U1:
  - per-write `before`/`after`/`open` samples (exact operand);
  - `peak = max(after)`;
  - number of writes accepted while open;
  - `METRICS_ASSERT.getCounter("maxOutboundBytesExceeded", rpcServer.metrics.getMetricsSource())`.
- U2:
  - `rpcServer.getTotalAndMaxNettyOutboundBytes().getSecond()` sampled every 10 ms from the test thread. This read is off the event loop (benign race), so readings are approximate.
  - The WARN line's `outboundBytes`, which is exactly the operand value at rejection. Read it from `hbase-server/target/surefire-reports/*TestFatalWatermarkCap-output.txt`.
  - The counter, and the client call outcomes.
  - `sysctl net.ipv4.tcp_wmem net.ipv4.tcp_rmem` (record it).
- Not observable directly here:
  - process heap. The unit tier measures the operand, not memory.
  - the kernel-buffered bytes K. Infer K as N×S − plateau at F = 0.

**B2e. Procedure.**
1. Build (B2a).
2. Write the test with parameterised methods `u1(F)` for F ∈ {0, 512Ki, 4Mi, 16Mi, 32Mi}, `u2(F)` for F ∈ {0, 16Mi}, and `k5()`.
3. Each method:
   1. creates its own server and client;
   2. prints every sample row and the summary as `F=…, S=…, peak=…, accepted=…, counter=…, okCalls=…, failedCalls=…`;
   3. stops the server and closes the client in `finally`.
4. Run `mvn -pl hbase-server test -Dtest=TestFatalWatermarkCap -Dhadoop.profile=3.0`.
5. Collect the `-output.txt` and the XML report.
6. Take S as `after − before` of the first sample, and check it against 1,049,0xx.

**B2f. Predictions.**

| F | U1 accepted writes | U1 peak operand | counter | client calls |
|---|---|---|---|---|
| 0 | 64 | 64·S ≈ 67.14 MB | 0 | 64 succeed after the manual flush |
| 512 KiB | 1 | S ≈ 1.05 MB (> F: overshoot < S) | 1 | 64 fail |
| 4 MiB | ceil(F/S) = 4 | 4·S ≈ 4,196,1xx B (F ≤ peak < F+S) | 1 | 64 fail |
| 16 MiB | 16 | 16·S ≈ 16.78 MB | 1 | 64 fail |
| 32 MiB | 32 | 32·S ≈ 33.57 MB | 1 | 64 fail |

- General rule: peak = ceil(F/S)·S, which lies in [F, F+S).
- The rejected write's `before` (and the WARN value) is the same number.
- After the close, every later `before` and `after` is 0.
- U2, F = 0: plateau ≈ 64·S − K, with K ≤ about 4.3 MiB on default Linux. So plateau ≳ 59 MiB, held for the whole 30 s; counter 0.
- U2, F = 16 MiB:
  - the WARN value is in [16 MiB, 16 MiB + S);
  - no sample exceeds 16 MiB + S;
  - counter 1;
  - pending reads 0 after the close;
  - the calls fail with a connection-closed error.
- K5: `getWriteBufferFatalThreshold() == 0`, plus the WARN "…which is lower than the … ignoring".

> **Amendment A3 (stage-4 audit, 2026-12-08) — frozen unit bands** (they replace the approximate figures above where
> they differ; checked by `unit-parse.py`). `S'` = the per-write operand increment of the first accepted U1 write =
> readable response + 96 (A6); band `S' ∈ [1,049,104, 1,049,168]` (cell block 1,049,008 + 96 + header/PB ≤ 64 B).
> For every U1 run (F ∈ {0, 512 KiB, 4 MiB, 16 MiB, 32 MiB}, 3 repeats each, after one discarded warm-up arm):
> - F = 0: accepted = 64; peak = 64·S' exactly; counter 0; no fatal WARN; 64 calls succeed after the manual flush;
>   **memory M1:** server `pinnedDirectMemory` at the 64th write − its value before the calls ≥ 64·(S' − 96) (every
>   pending response holds a direct copy at least its readable size; source predicts 64 × 1,310,720 = 83,886,080).
> - F > 0: accepted = ceil(F/S') (= 1, 4, 16, 32); peak = accepted·S' and F ≤ peak < F + S'; exactly one fatal WARN
>   whose value equals the rejected write's `before`, which equals the peak; every later write reads before = after = 0
>   on a closed channel; counter 1; all 64 calls fail; **memory M2:** `pinnedDirectMemory` 2 s after the last write −
>   its value before the calls ≤ 1,048,576 B (less than one response copy). The number of writes after the close is
>   recorded only: requests the server had not read when it closed the connection never produce a write, so the test
>   waits for the 64 client completions and 2 s without a new write instead of 64 writes.
> - Peaks are identical across the 3 repeats of each F.
> - U2 (3 repeats per F): F = 0: max sampled operand ≥ 64·1,049,104 − 4,194,304 (pc99 `tcp_wmem` max) − 262,144 (relay
>   receive buffer, kernel-doubled, plus slack) = 62,686,208; counter 0 and no fatal WARN; 64 calls succeed after the
>   gate opens. F = 16 MiB: exactly one fatal WARN with value in [F, F + 1,049,168 + 64·40); every 10-ms sample below
>   that bound; counter 1; the last sample of the hold reads 0 (closed channel left `allChannels`); 64 calls fail;
>   `pinnedDirectMemory` released (≤ 1,048,576 above its start). The 10-ms samples may miss the moment before the
>   close, so they are not banded from below.
> - K5: `getWriteBufferFatalThreshold() == 0` right after construction and the WARN line "…value of 16777216, which is
>   lower than the hbase.server.netty.writable.watermark.high value of 16777216, ignoring." in the test output.
> - Resolution: the U1 operand is read on the event loop, exact to the byte; `pinnedDirectMemory` counts live pooled
>   runs exactly (allowance 1 MiB covers small pooled buffers such as a preamble); counters exact.
> - The heap copy (A6, copy 1) is not measured at this tier (a gap, named): heap readings of the surefire JVM would
>   mix the client's 64 MiB of received responses. The cluster tier measures heap and direct.
> - **Unit verdict rule:** Confirmed — caps when every band passes. Refuted when any F > 0 run shows a peak ≥ F + S',
>   a write accepted while `before` ≥ F, no close (counter 0) although the operand reached F, a WARN value at or above
>   its bound, or memory not released after the close (M2). Partial when any other band fails or is missing. Not
>   confirmed when no readings exist.

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| F>0: peak in [F, F+S), counter 1, pending 0 after close | claim confirmed: the check caps the per-channel operand at F + one response |
| F>0: peak ≥ F+S, or writes accepted while `before` ≥ F | claim wrong: the check does not bind as traced |
| F>0: pending ≥ F but no close and counter 0 | claim wrong: supplier/config not applied |
| F=0: peak ≈ 64·S | workload is able to exceed every F (positive control for the workload) |
| F=0: peak far below F values | workload too weak, test not conclusive; raise N or C |
| U2 F=16Mi: WARN value ≥ 16Mi+S | overshoot larger than traced (for example unaccounted write tasks); claim refuted for the bound |
| K5: threshold not 0 | gating rule mis-traced (A1 wrong, mechanism claim unaffected) |

**B2h. Controls.**
- The F = 0 run with an identical workload shows that growth stops because of the key and not because of the workload.
- Exact in-event-loop sampling (U1) removes timing races.
- `reservoirEnabled=false` and a single client with a single channel remove pool and multi-channel effects.
- U2 uses real TCP backpressure with no test hook in the write path, so the no-flush override is not the cause of the result.
- Repeat each F 3 times. Peaks must be identical in U1.

### B3. Cluster tier

**B3a. Environment and build.**
- One Linux host with ≥ 8 GB RAM and ≥ 10 GB free local disk at `$RUN=/mydata/$USER-fatal/run` (local disk, not NFS).
- JDK 8 (or 11).
- Build the distribution from the local copy:
  - `mvn clean install -DskipTests -Dhadoop.profile=3.0 && mvn package assembly:single -DskipTests -Dhadoop.profile=3.0`
  - Unpack `hbase-assembly/target/hbase-2.6.7-bin.tar.gz` to `$RUN/hbase`.
- Daemons: pseudo-distributed on the local filesystem. HBase-managed ZooKeeper, one HMaster, one RegionServer.
- Before starting, check that the default ports are free: `ss -ltn | egrep ':(2181|16000|16010|16020|16030)\b'`. If any is taken, set `hbase.zookeeper.property.clientPort`, `hbase.master.port`, `hbase.master.info.port`, `hbase.regionserver.port` and `hbase.regionserver.info.port` to free ports.
- `conf/hbase-env.sh`:
  ```
  export HBASE_HEAPSIZE=2G
  export HBASE_LOG_DIR=$RUN/logs
  export HBASE_PID_DIR=$RUN/pids
  export HBASE_MANAGES_ZK=true
  export HBASE_REGIONSERVER_OPTS="$HBASE_REGIONSERVER_OPTS -XX:+UseG1GC -Xloggc:$RUN/logs/rs-gc.log -XX:+PrintGCDetails -XX:+PrintGCDateStamps"
  ```
  On JDK 11, use `-Xlog:gc*:file=$RUN/logs/rs-gc.log:time` instead of the JDK 8 GC flags.
- `conf/hbase-site.xml` values:

  | Key | Value | Why |
  |---|---|---|
  | `hbase.cluster.distributed` | true | |
  | `hbase.rootdir` | `file://$RUN/root` | |
  | `hbase.wal.dir` | `file://$RUN/wal` | |
  | `hbase.tmp.dir` | `$RUN/tmp` | |
  | `hbase.zookeeper.property.dataDir` | `$RUN/zk` | |
  | `hbase.unsafe.stream.capability.enforce` | false | local FS |
  | `hbase.server.allocator.pool.enabled` | false | response cell blocks become heap buffers freed on release, so heap measures them |
  | `hfile.block.cache.size` | 0.2 | |
  | `hbase.server.netty.writable.watermark.fatal` | F | the knob |

  Low/high are absent (0).
- Client program `SlowReader.java`, compiled with `javac -cp "$($RUN/hbase/bin/hbase classpath)" SlowReader.java` in `$RUN/client`. It has two modes:
  - `load`: 64 `Put`s, rows `r00`..`r63`, column `f:q`, 1 MiB (1,048,576-byte) random value each.
  - `read W`: one `AsyncConnection`, which means one RPC channel to the RS. It keeps W outstanding `AsyncTable.get(new Get(row r(i % 64)))` calls using a `Semaphore(W)`, prints its PID once, and prints completed gets per second.
  - Client conf: `hbase.rpc.timeout=600000`, `hbase.client.operation.timeout=600000`, `hbase.client.retries.number=1`.
  - Client heap: `-Xmx1g`.

> **Amendment A4 (stage-4 audit, 2026-12-08) — cluster runbook as executed** (scripts `cluster-run.sh`,
> `cluster-seq.sh`, `SlowReader.java` in the harness). Node `pc99`; the shipped 2.6.7 distribution (built with
> `-Dhadoop.profile=3.0`) copied into the run folder `/mydata/jingsong-s4-hbase/<stem>-run1/`; data, WAL, ZooKeeper,
> logs and pids inside it. Pseudo-distributed with `hbase-daemon.sh start zookeeper|master|regionserver` (ssh to
> localhost fails on these nodes, so `start-hbase.sh` is not used); stop with `hbase master stop --shutDownCluster`
> and `hbase-daemon.sh stop zookeeper`, waiting for each JVM pid. Default ports (all free on pc99).
> - `hbase-env.sh`: `HBASE_HEAPSIZE=2G` (all three daemons), `HBASE_OPTS="-XX:+UseG1GC"` set explicitly (`bin/hbase`
>   adds CMS only when `HBASE_OPTS` is unset; G1 in `HBASE_REGIONSERVER_OPTS` alone would conflict with it), and
>   `HBASE_REGIONSERVER_OPTS="-XX:NativeMemoryTracking=summary -Xloggc:… -XX:+PrintGCDetails -XX:+PrintGCDateStamps"`.
> - `hbase-site.xml` as in the table above, plus **`hbase.netty.rpcserver.allocator = unpooled`**. Reason (the same as
>   B3h's for the HBase pool): with the default `PooledByteBufAllocator.DEFAULT` the transport's direct copies (A6) live
>   in 4 MiB pool chunks that the pool keeps after the buffers are released, per event-loop arena, so process direct
>   memory cannot show what one connection holds. The pre-freeze instrument check (W = 64, pooled) showed it: after the
>   F = 0 client was killed, `nettyDirectMemoryUsage` stayed 32 MiB above its idle value; at F = 16 MiB, with 77 closes
>   and reconnects in 20 s, it rose from 16 MiB to 388 MiB (NMT `Internal` +373 MiB) while every close was in band and
>   live heap was back to baseline. With `unpooled` each direct copy is a separate allocation freed when released, so
>   NMT `Internal` (committed) measures it. One extra arm with the default pooled allocator (F = 32 MiB) is run at the
>   end and **recorded only** (no band), to document that pool behaviour.
> - Table `t1` is created with `SPLIT_POLICY => DisabledRegionSplitPolicy` (one region).
> - `SlowReader` compiled against `hbase classpath`; client settings as above. In `read W` it prints one progress line
>   per second and the first 3 failures, and keeps W calls outstanding whether a call succeeds or fails.
> - Per F (restart for each): start, (first time only: create, load, flush), one arm, stop. One arm =
>   (1) discarded warm-up: `SlowReader read 8 10` (8 outstanding, 10 s, then the client exits and its connection
>   closes); (2) wait 12 s (JMX cache), `jcmd GC.run` twice, idle baseline: two `GC.class_histogram` (the second,
>   `idle2`, is the baseline), NMT summary, one JMX read; (3) JMX poller every 1 s for the whole arm;
>   (4) `SlowReader read 256`; after 20 s `kill -STOP`; histograms + NMT at STOP + 20, 30, 40, 50 s; `kill -9` at
>   STOP + 60 s plus the histogram time (≈ 64 s); 20 s later `GC.run`, histogram + NMT (`post`); (5) the fatal WARN
>   lines this arm added to the RS log are copied into the arm log. Epoch-second markers throughout (node shells are
>   MST, logs are UTC/MST; ordering uses epoch only).
> - Values: F ∈ {0, 134,217,728, 33,554,432}, W = 256, hold 60 s (then the recorded-only pooled arm, F = 33,554,432). The optional K4 and K5 runs are not done (K5 is
>   covered by the unit tier; K4 is outside the claim's bands). The online `update_all_config` path is not used.

**B3b. Knobs.**
- Main values of F, each in `hbase-site.xml` with an RS restart (`stop-hbase.sh; start-hbase.sh`) for a clean heap baseline:
  - `0`: uncapped control.
  - `134217728` (128 MiB).
  - `33554432` (32 MiB).
- The online alternative is to edit `hbase-site.xml` and run `update_all_config` in `hbase shell`. Expect RS log "Updated netty outbound write buffer watermarks: low=disabled, high=disabled, fatal=…".
- W = 256 outstanding, so N×S ≈ 256 MiB, which is more than both F values. This stays below the default call-queue length cap of 30 handlers × 10 = 300.
- Optional K4 (per-channel scope): F = 128 MiB with two SlowReader JVMs, W = 96 each.
- Optional K5 (gating): low=128 MiB, high=256 MiB, fatal=128 MiB. Expect a WARN at startup that fatal is ignored.

**B3c. Workload.**
1. Start the cluster.
2. In `hbase shell`, run `create 't1', {NAME => 'f'}`.
3. Run `java -Xmx1g -cp "$(hbase classpath):." SlowReader load`, then `flush 't1'` in the shell.
4. Run `SlowReader read 256` for 20 s of steady state. Gets are served from block cache/memstore, 64 MiB of hot data.
5. Run `kill -STOP <clientpid>`.
6. The client's kernel keeps buffering until its receive window fills. After that, every already received request produces a ≈1 MiB response that stays in the RS channel's outbound buffer.
7. Hold the stop for 60 s.
8. Run `kill -9 <clientpid>`, which resets the connection.

Arithmetic:
- In-flight at the stop is ≤ 256 requests.
- Kernel absorption K is ≈ client rmem (≤ 6 MiB) + RS wmem (≤ 4 MiB).
- So uncapped pending is ≈ 256 MiB − K − responses already received by the client, which is ≥ ~200 MiB. That is well above 128 MiB and 32 MiB.

Duration: about 3 min per value.

**B3d. Observables and instruments.**
- RS IPC metrics, polled every 1 s from `curl -s 'http://localhost:16030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=IPC'`: `nettyMaxPendingOutboundBytes`, `nettyTotalPendingOutboundBytes`, `maxOutboundBytesExceeded`.
  - These are the operand on the real daemon.
  - JMX values may lag by up to the metrics period, about 10 s. Use plateau values, not instants.
- RS log: `grep 'exceeds fatal threshold' $RUN/logs/hbase-*-regionserver-*.log` gives the exact operand at close.
- Actual resource, RS live heap:
  - `jcmd <rspid> GC.class_histogram | awk '$4=="[B"'` every 5 s during the stop window. This forces a full GC, so the `[B` bytes are live byte[] in which the response cell blocks reside.
  - Heap-after-GC from `rs-gc.log` (max over the window).
  - `jstat -gc <rspid> 1000` (old-gen used).
  - Take baselines from the same instruments 10 s before the stop.
- Client side: the stdout throughput, and after `kill -CONT` (optional) the connection-closed exceptions.
- Cannot be observed directly: the transient peak between two samples. The log value bounds it (pending at close), and the GC-log max heap-after-GC gives an upper envelope.

**B3e. Procedure.**
1. Build and unpack (B3a). Write `hbase-env.sh` and `hbase-site.xml` with F = 0.
2. `$RUN/hbase/bin/start-hbase.sh`. Check that `jps` shows HQuorumPeer, HMaster and HRegionServer.
3. Create the table, load, flush (B3c).
4. Start the poller:
   ```
   while true; do date +%s; curl -s '…sub=IPC' | egrep 'nettyMax|nettyTotal|maxOutbound'; sleep 1; done > $RUN/m-F.txt &
   ```
   Also start the jcmd loop, writing to `$RUN/h-F.txt`.
5. Start `SlowReader read 256` and wait 20 s. Record baseline heap and `[B`.
6. `kill -STOP $CPID`. Wait 60 s.
7. `kill -9 $CPID`. Wait 20 s. Record the post-release heap.
8. Stop the pollers, then `stop-hbase.sh`.
9. Set F = 128 MiB and repeat steps 2 and 4–8 (the table persists in `$RUN/root`). Then do the same for F = 32 MiB.
10. Optional K4: two readers with W = 96 each, stopped together.
11. Optional K5: low=128 MiB, high=256 MiB, fatal=128 MiB.
12. Final: `stop-hbase.sh`. Check that `jps` shows no HMaster, HRegionServer, HQuorumPeer or SlowReader.

**B3f. Predictions.**
- F = 0:
  - `nettyMaxPendingOutboundBytes` rises within seconds of the stop to a plateau P0 ≈ 200–256 MiB and stays there for the 60 s;
  - `maxOutboundBytesExceeded` stays 0;
  - live `[B` / heap-after-GC is baseline + ≈ P0 (±15%);
  - after `kill -9`, both return to baseline within one sample.
- F = 128 MiB:
  - exactly one WARN, with outboundBytes in [134,217,728, 134,217,728 + ~1.05 MiB);
  - `maxOutboundBytesExceeded` = 1;
  - `nettyMaxPendingOutboundBytes` ≤ 129 MiB at every sample, then 0 for the rest of the stop window;
  - live `[B` back to baseline (± a few MiB) during the stop window;
  - max heap-after-GC over the window ≤ baseline + 129 MiB + noise. That is clearly below the F = 0 run's baseline + P0.
- F = 32 MiB: as for 128 MiB, but with bound 33.05 MiB.
- K4: no close (each channel ≈ 96 MiB < 128 MiB); total pending ≈ 2×96 MiB − 2K > F. This shows the cap is per connection, not per process.
- K5: startup WARN "…lower than … high … ignoring". The behaviour then matches F = 0: no close, plateau ≈ P0.

> **Amendment A5 (stage-4 audit, 2026-12-08) — frozen cluster bands** (checked by `cluster-parse.py`; they replace the
> figures above where they differ). Per-response operand `S_c` ≤ 1,048,605 (one 1 MiB cell: 4 + 8 + 17-byte key +
> 1,048,576) + 4 (length) + 96 (header/PB allowance) + 96 (entry overhead) = 1,048,801 B; queued write tasks add at
> most W·40 = 10,240 B. Bound `U(F) = F + 1,048,801 + 10,240`. Baselines are the `idle2` histogram `[B` bytes and the
> idle NMT `Internal` committed bytes of the same arm (A4). Heap copy → live `[B`; direct copy → NMT `Internal`.
> - **Steady state may already reach F.** If the client is slower than the RS, the RS outbound buffer holds most of the
>   W outstanding responses before the SIGSTOP, so with F > 0 the connection can be closed (and the client reconnect
>   and be closed again) during the 20 s of reading. "Exactly one WARN" is therefore replaced by: **≥ 1 fatal WARN,
>   each value in [F, U(F)) with threshold F, and the JMX `maxOutboundBytesExceeded` at the end = the number of WARN
>   lines.**
> - F > 0 (each of 128 MiB and 32 MiB): the WARN band above; max `nettyMaxPendingOutboundBytes` over every 1-s sample
>   of the arm < U(F); live `[B` at STOP + 30/40/50 s − baseline ≤ 16 MiB; NMT `Internal` at STOP + 30/40/50 s −
>   baseline ≤ 12 MiB.
> - F = 0: no fatal WARN and counter 0; the operand in [STOP + 15 s, KILL) stays ≥ U(128 MiB) = 135,276,769 at every
>   sample (so the workload exceeds both F values); live `[B` at STOP + 30/40/50 s − baseline ≥ 0.85 × the median
>   operand of that window (heap copy, A6); NMT `Internal` at STOP + 30/40/50 s − baseline ≥ 0.85 × the same median
>   (direct copy, A6); after the kill, `[B` (post) − baseline ≤ 16 MiB and NMT `Internal` (post) − baseline ≤ 12 MiB.
> - Allowances and resolutions: histograms are taken after a forced full GC (live bytes, TLAB-free), exact to the
>   byte; 16 MiB covers RS background allocation that survives a full GC (metrics, chores, the RS report, the histogram
>   itself), well below the smallest F (32 MiB). NMT `Internal` committed is reported in KB (resolution 1 KiB) and also
>   holds other JVM-internal mallocs; 12 MiB covers their drift (the pre-freeze check moved +11 KB in 60 s with the client
>   stopped). JMX values are cached for 10 s, so the operand window starts 15 s after the STOP; 0.85 covers that
>   staleness and the drift of the plateau. The F = 0 heap and direct bands are lower bounds (the claim needs "large"),
>   not point predictions.
> - Recorded only (no band): the plateau range 200–256 MiB above, `nettyDirectMemoryUsage`, the GC log, total heap,
>   client throughput and failures, the number of closes, and every reading of the pooled arm.

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| F>0: one close, logged value in [F, F+S), heap back to baseline while client still stopped; F=0: plateau P0 > F held 60 s | claim confirmed on the real daemon |
| F>0: `nettyMaxPendingOutboundBytes` or heap delta stays > F+S with no close | claim wrong: the key does not bind |
| F>0: close happens but heap does not return to baseline | claim wrong for the resource: the operand is capped but the memory is not released |
| F=0: P0 < 128 MiB | workload does not reach the limit; inconclusive for 128 MiB. Raise W (and `hbase.regionserver.handler.count` for the queue) or the value size |
| K4: close on either channel at < F per channel | per-channel trace wrong |

> **Amendment A5 (cont.), 2026-12-08 — cluster verdict rule.** Confirmed — caps when every A5 band passes in all three
> arms. Refuted when an F > 0 arm shows the operand ≥ U(F) with no close, a WARN value ≥ U(F), or (with a close) the
> heap or direct band not back within its allowance during the stop window. Partial when any other band fails or is
> missing (for example the F = 0 operand below U(128 MiB): the 128 MiB arm is then not shown to be reachable). Not
> confirmed when no arm produced readings. A row "F > 0: several closes, each in [F, U(F))" is the confirmed row as
> amended above.

**B3h. Controls.**
- F = 0 is the positive control: the same workload, with usage known to grow when nothing binds.
- Baselines are taken 10 s before each stop. Post-kill readings show that any remaining heap is not held by the channel.
- The pool is disabled, so heap reflects response buffers. A pooled variant would be confounded by the never-shrinking direct pool.
- One client JVM gives one connection (`hbase.client.ipc.pool.size` default 1).
- No other tables or workload run on the cluster.
- The GC log separates retention from garbage.

**B4. Risks and cleanup.**
- Everything lives under `/mydata/$USER-fatal` on local disk (about 2 GB for source/build plus < 1 GB of run data). Nothing goes on shared storage, and nothing is added to the shared source tree.
- RS heap is 2 GB, client heap 1 GB, master default. The host needs about 5 GB free.
- Ports: see B3a.
- A stopped client JVM must be killed (`kill -9`); do not leave it in state T.
- After each run and at the end:
  ```
  $RUN/hbase/bin/stop-hbase.sh
  jps    # must show no HMaster/HRegionServer/HQuorumPeer/SlowReader; kill -9 leftovers
  ```
  Then `rm -rf $RUN` when finished.
- Unit tier: the test stops its server and client in `finally`. Check `jps` for leftover surefire JVMs.

## C. Sources read

- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/NettyRpcServerChannelWritabilityHandler.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/NettyRpcServer.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/NettyRpcServerResponseEncoder.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/NettyServerRpcConnection.java (doRespond)
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/NettyServerCall.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/ServerCall.java (setResponse, done)
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/RpcServerFactory.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/MetricsHBaseServer.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/MetricsHBaseServerWrapperImpl.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RSRpcServices.java (createRpcServer, onConfigurationChange)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegionServer.java (registerConfigurationObservers)
- hbase-common/src/main/java/org/apache/hadoop/hbase/util/NettyUnsafeUtils.java
- hbase-common/src/main/java/org/apache/hadoop/hbase/io/ByteBuffAllocator.java
- hbase-common/src/main/java/org/apache/hadoop/hbase/io/ByteBufferOutputStream.java
- hbase-common/src/main/resources/hbase-default.xml (grep: no watermark entry)
- hbase-client/src/main/java/org/apache/hadoop/hbase/ipc/AbstractRpcClient.java (default codec)
- hbase-hadoop-compat/src/main/java/org/apache/hadoop/hbase/ipc/MetricsHBaseServerSource.java
- hbase-hadoop2-compat/src/main/java/org/apache/hadoop/hbase/ipc/MetricsHBaseServerSourceImpl.java
- hbase-server/src/test/java/org/apache/hadoop/hbase/ipc/TestNettyChannelWritability.java
- hbase-server/src/test/java/org/apache/hadoop/hbase/ipc/TestProtobufRpcServiceImpl.java
- hbase-server/pom.xml (JUnit 5 dependencies)
- conf/hbase-env.sh
- https://issues.apache.org/jira/browse/HBASE-27947

## D. Stage-4 feedback

**2026-12-08 — stage 4, run 1 (node `pc99`, autonomous worker, queue order 50).** Results:
`experiments/capacity-enforcement-exp/hbase/stage4-runtime-verification/jingsong/results/hbase.server.netty.writable.watermark.fatal-handleFatalThreshold-fatalThreshold-2--autonomous.md`.
Frozen version sha256 `3b7e0c252ed1635d7d40e82099e42e4396684a18f8ee1816d553347ff06f7287` (amendments A1–A6, all
2026-12-08, before any reading; this section D was added after the verdict).
- **Unit: Confirmed — caps.** 150/150 A3 bands. U1 peak = ceil(F/S')·S' with S' = 1,049,125 B at every F > 0
  (1,049,125 / 4,196,500 / 16,786,000 / 33,572,000 B, identical ×3), WARN value = rejected `before`, counter 1, direct
  memory released; F = 0 held 67,144,000 B (+83,886,080 B pooled direct). U2 WARN 16,786,000–16,786,440 B at F = 16 MiB;
  F = 0 plateau 65,045,750 B. K5 confirmed.
- **Cluster: Confirmed — caps.** 15/15 A5 bands. F = 128 MiB: 18 closes at F + 19,008…25,744 B; F = 32 MiB: 21 closes
  at F + 4,752…12,656 B; heap (`[B`) and direct (NMT `Internal`) within 0.5 MB of baseline during the stop window;
  F = 0 held 257,985,612 B with heap and direct copies each ≈ that, released after the kill.
- **Effect:** caps. **Outcome class:** true positive (estimate positive, both tiers caps).
- Runbook defect D1 (cluster-run.sh stop-window timing, case text unchanged): fixed and the cluster tier restarted.
- Findings for this file's text: (1) the claim's "≈ F" is per copy: each pending response is held twice (heap
  original + transport direct copy, A6), so memory per connection at the cap is ≈ 2F; (2) with the default pooled
  Netty allocator the closed connection's direct copies return to Netty's arenas, not the OS: NMT `Internal` stayed
  +218 MB after closes at F = 32 MiB and grew +373 MiB with reconnect churn at 16 MiB, so process direct memory is not
  bounded by F; (3) a client slower than the RS reaches F in steady state, so the connection is closed every 0.1–2 s
  and the client sees `RetriesExhaustedException`; (4) the cluster JMX operand (10-s cache) misses short-lived
  over-F connections, so the WARN value is the operand evidence; (5) echoing request cells from a test service is a
  use-after-free under `NettyRpcServer` (`CallRunner.java:156` before `:160`), see A2.

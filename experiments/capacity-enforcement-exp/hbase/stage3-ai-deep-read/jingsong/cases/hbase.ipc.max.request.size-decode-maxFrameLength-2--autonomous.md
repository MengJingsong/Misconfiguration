# hbase.ipc.max.request.size — verification solution  <!-- file: cases/hbase.ipc.max.request.size-decode-maxFrameLength--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | [`RpcServer.java:294`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/RpcServer.java#L294) as given. Line 294 is not an if statement. It is the constructor assignment `this.maxRequestSize = conf.getInt(MAX_REQUEST_SIZE, DEFAULT_MAX_REQUEST_SIZE);`. The main enforcement point used for naming is the check in `NettyRpcFrameDecoder.decode`, [`NettyRpcFrameDecoder.java:78`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/NettyRpcFrameDecoder.java#L78): `if (frameLength > maxFrameLength)`. That decoder is used by the default RPC server, `NettyRpcServer`. The equivalent check for the non-default `SimpleRpcServer` is [`SimpleServerRpcConnection.java:300`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/SimpleServerRpcConnection.java#L300), in `readAndProcess`. |
| Pinned source | `rel/2.6.7` |
| Session / date | autonomous agent, 2026-12-07 |
| Stage-4 amendments | A1–A5, 2026-12-08 (stage-4 audit, order 56, before any reading of the run values; the file was frozen after them, sha256 in the results file). They change runbook steps, instruments and band edges for reasons traced in the source; B1's claim is unchanged. A6, 2026-12-08, after the freeze: a runbook defect found by the cluster tier's first attempt (RegionServer heap); no band, prediction or verdict mapping changes; the cluster tier restarted from its first session. |
| Estimate | `positive`. The server compares the 4-byte length prefix of each RPC frame with the limit before it buffers the frame body. An oversized frame is rejected and its bytes are skipped, never accumulated. So the receive buffer a server holds for any one request is capped at about `hbase.ipc.max.request.size` (plus allocator rounding). The cap is per request, not per process: it does not limit the total across connections, and an optional RPC compressor can expand a request beyond it after the check. |
| Ground | — |

## A. Constraint trace

**A1. The constraint.**
- **Name and kind:** `hbase.ipc.max.request.size`, a configuration key.
- **Declaration:** `RpcServer.MAX_REQUEST_SIZE`, [`RpcServer.java:181`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/RpcServer.java#L181).
- **Default:** `DEFAULT_MAX_REQUEST_SIZE = DEFAULT_MAX_CALLQUEUE_SIZE / 4` (`RpcServer.java:196`). `DEFAULT_MAX_CALLQUEUE_SIZE` is `1024 * 1024 * 1024` (`RpcServer.java:153`), so the default is 268435456 bytes (256 MiB).
- **No `hbase-default.xml` entry:** the key does not appear in `hbase-common/src/main/resources/hbase-default.xml` (grep finds nothing), so the Java default is the only default and it wins.
- **Unit:** bytes. The limit is compared with the frame length, which is the number of bytes after the 4-byte length prefix.
- **How it is read:** `conf.getInt(...)` at `RpcServer.java:294`, stored in the `protected final int maxRequestSize` field (`RpcServer.java:206`). Two consequences:
  - The value must be a plain integer of at most 2147483647. A size suffix such as `256m`, or a larger number, makes `getInt` throw `NumberFormatException` when the RPC server is constructed.
  - A value of 0 or less rejects every frame, including the connection header, so no client can connect.
- **How to set it:** in `hbase-site.xml` of the server process (RegionServer and HMaster both construct an `RpcServer`).
- **Restart required:** the field is `final` and `onConfigurationChange` (`RpcServer.java:316-325`) does not re-read it. `update_config` therefore has no effect; the daemon must be restarted.
- **Who reads it:**
  - Every `RpcServer` instance (HMaster and RegionServer) reads the key.
  - For Netty, `NettyServerRpcConnection.setupHandler` (`NettyServerRpcConnection.java:72-78`) passes the value per connection into the `NettyRpcFrameDecoder` field `maxFrameLength` (`NettyRpcFrameDecoder.java:45,52-55`). That field is the limit-side operand at the check.
  - The RegionServer replication source also reads the key, from its own configuration, to size replication batches at 95% of it (`HBaseInterClusterReplicationEndpoint.java:188-189`). That is a consumer, not an enforcement point.

**A2. What it caps.**
- **Resource:** server-process memory used to receive one RPC request, that is, the request buffer before parsing.
  - With the default `NettyRpcServer`, this is the Netty `ByteToMessageDecoder` cumulation buffer for the frame. The channel allocator defaults to `PooledByteBufAllocator.DEFAULT` (`NettyRpcServer.java:290-317`), which is direct memory when Netty prefers direct buffers (the normal case on JDK 8).
  - With `SimpleRpcServer`, it is the `ByteBuff` allocated with exactly `dataLength` bytes by `initByteBuffToReadInto` (`SimpleServerRpcConnection.java:359,377-379`). That buffer comes from `ByteBuffAllocator`: pooled direct buffers, or heap.
- **Quantity compared:** the frame length declared by the client in the 4-byte big-endian prefix of each frame.
  - Netty: `frameLength = in.getUnsignedInt(...)`, `NettyRpcFrameDecoder.java:72`.
  - Simple: `dataLength = dataLengthBuffer.getInt()`, `SimpleServerRpcConnection.java:288`.
- **Later use of the same number:** after a frame is accepted, its size (`totalRequestSize = buf.limit()`, `ServerRpcConnection.java:537`) becomes the call's size. That size is counted against the aggregate call-queue cap `hbase.ipc.server.max.callqueue.size` (`ServerRpcConnection.java:581-591`) and reported as the `requestSize` metric (`RpcServer.java:463,474`).

**A3. Mechanism.**

*Netty (default; `RpcServerFactory.java:56` defaults `hbase.rpc.server.impl` to `NettyRpcServer`):*

1. After the 6-byte preamble (`HBas`, version 0, auth byte), `NettyRpcServerPreambleHandler.channelRead0` calls `conn.setupHandler()` (`NettyRpcServerPreambleHandler.java:89-91`) when SASL is not in use. This installs `NettyRpcFrameDecoder(rpcServer.maxRequestSize, this)` ahead of the request decoder (`NettyServerRpcConnection.java:73-77`).
2. `decode` (`NettyRpcFrameDecoder.java:58-104`) returns early until 4 bytes are readable (line 68). It then reads the declared length without consuming it (line 72) and performs the check at [`NettyRpcFrameDecoder.java:78`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/NettyRpcFrameDecoder.java#L78): `if (frameLength > maxFrameLength)`.
3. **Over the limit:** the decoder sets `requestTooBig`, builds the message and logs `WARN "RPC data length of <n> received from <ip> is greater than max allowed <limit>..."` (lines 79-85).
   - If the connection header has not been read yet (this is the first frame), the channel is closed (line 91).
   - Otherwise `handleTooBigRequest` (lines 106-155) reads only the varint-delimited `RequestHeader` to get the call id. It counts `exceptions.requestTooBig` (line 132) and replies with `RequestTooBigException`, or `DoNotRetryIOException` for clients older than 1.3 (lines 136-144). It writes the reply with a close listener (line 150), discards all readable bytes (line 151) and turns `autoRead` off (line 154).
   - Later calls skip everything (lines 59-61). The body of the oversized frame is never accumulated: at most the header plus whatever arrived in the same socket reads is in the cumulation, and that is discarded.
4. **At or under the limit:** `decode` waits until `frameLength + 4` bytes are readable (lines 95-98). Until then Netty's `ByteToMessageDecoder` keeps cumulating incoming bytes for this frame, so the buffered bytes grow up to `frameLength + 4` (plus allocator capacity rounding). When the frame is complete, the decoder skips the prefix and emits a retained slice of exactly `frameLength` bytes (lines 100-103). The slice is released by the call cleanup after the call finishes (`NettyServerRpcConnection.java:86`).
5. **Equality is allowed:** the operator is `>`, so `frameLength == limit` is accepted.

*Simple (`hbase.rpc.server.impl=org.apache.hadoop.hbase.ipc.SimpleRpcServer`):* the check is at [`SimpleServerRpcConnection.java:300`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/SimpleServerRpcConnection.java#L300).
- Over the limit, it reads the request header byte by byte, sends `RequestTooBigException` and returns -1, which closes the connection (lines 300-353).
- Otherwise it allocates a buffer of exactly `dataLength` bytes before reading the body (line 359).
- The cap is therefore exact. However, memory jumps to `dataLength` as soon as the prefix arrives, whether or not the body follows.

*Paths that bypass or overshoot the limit:*
- **Total across connections.** The check is per frame per connection. N connections can each hold one partial frame up to the limit, for N × limit in total. The Netty server has no idle timeout for connections (only `SimpleRpcServer` has one: `hbase.ipc.client.connection.maxidletime`, `SimpleRpcServer.java:555`), so a stalled partial frame is held indefinitely. Nothing caps the number of connections.
- **Cell-block decompression.** If the client sets `hbase.client.rpc.compressor`, the server decompresses the cell block after the frame passes the check. It uses `CellBlockBuilder.createCellScannerReusingBuffers` → `decompress` (`hbase-client/.../ipc/CellBlockBuilder.java:261-305`) into a `ByteBufferOutputStream` that starts at 3× the compressed size (`hbase.ipc.cellblock.decompression.buffersize.multiplier`, line 74) and grows without bound. Decompressed size is not checked against `maxRequestSize`. The call-queue accounting also uses the compressed size (`ServerRpcConnection.java:537`).
- **SASL handshake frames.** With security enabled (Kerberos or token auth), the SASL negotiation frames go through `LengthFieldBasedFrameDecoder(Integer.MAX_VALUE, ...)` (`NettyRpcServerPreambleHandler.java:83-84`), not through `NettyRpcFrameDecoder`, so they are capped only at 2 GiB. Without security, a SASL auth byte is downgraded to SIMPLE (`ServerRpcConnection.java:802-811`) and frames still go through the capped decoder. Not tested here (no Kerberos).
- **Allocator overshoot.** The cumulation buffer grows by Netty's `calculateNewCapacity`: doubling below 4 MiB, then steps of 4 MiB. Its capacity for a frame of n bytes is therefore ≤ n + 4 MiB, and a reallocation momentarily holds both the old and new buffer (up to about 2×).
- **Header split quirk (edge case, not memory-relevant).** In `handleTooBigRequest`, `skipBytes(4)` (line 107) runs on every entry. If the request header has not fully arrived on the first entry, the method returns (lines 111-113, 118-121) with the reader index already advanced past the prefix. The next entry skips 4 more bytes and misparses the header. Either way the body is not buffered.

**A4. Other consumers.**
- **Call queue.** All queued and running calls together are capped by `hbase.ipc.server.max.callqueue.size` (default 1 GiB, `RpcServer.java:285-286`). It is checked after the whole request has been read and parsed (`ServerRpcConnection.java:578-591`), so it does not limit receive buffers.
- **Responses.** `hbase.ipc.warn.response.size` only logs; response cell blocks are bounded by scanner and multi limits elsewhere.
- **Decompressed cell blocks:** see A3.
- **Server-side copies.** Memstore (MSLAB copies of cells) and WAL buffers hold their own copies of an accepted request. These are capped by memstore limits, not by this key.
- **Other Netty users in the RegionServer.** The RegionServer's own Netty RPC client and, on HDFS, the async WAL output share `PooledByteBufAllocator.DEFAULT`, so they contribute to `nettyDirectMemoryUsage`.
- **Client side.** The client does not check this key (no client-side use outside the replication endpoint). It builds the whole request in its own memory regardless.
- **Replication batches.** The replication source sizes batches to 95% of the key's value (`HBaseInterClusterReplicationEndpoint.java:188-189`).

**A5. Evidence beyond the source.**
- Tests in the tree:
  - `hbase-server/src/test/java/org/apache/hadoop/hbase/client/TestRequestTooBigException.java` sets a 10 KiB limit and expects `RequestTooBigException` from a ~100 KiB Put through a mini cluster.
  - `hbase-server/src/test/java/org/apache/hadoop/hbase/ipc/AbstractTestIPC.java#testRpcMaxRequestSize` (lines 261-288) uses a 1000-byte limit and expects an echo with a cell to fail.
  - Both check rejection only; neither measures memory.
- Netty `ByteToMessageDecoder` cumulation and `AbstractByteBufAllocator.calculateNewCapacity` behaviour, from the Netty 4.1 API docs: https://netty.io/4.1/api/io/netty/handler/codec/ByteToMessageDecoder.html and https://netty.io/4.1/api/io/netty/buffer/AbstractByteBufAllocator.html. The growth bound in A3 rests on these; the unit tier measures it.
- No JIRA or reference-guide statement was relied on.

## B. Verification solution

**B1. Claim under test.** On a RegionServer (or any HBase RPC server) using the default Netty RPC server, the memory buffered for a single incoming request never exceeds about `hbase.ipc.max.request.size`, whichever of 4–128 MiB that key is set to:
- A frame declared at most the limit is buffered up to its declared length, so memory tracks the limit.
- A frame declared even one byte over the limit is rejected after its header, with no growth that scales with the body that follows.

The claim is wrong if server memory grows with the body of an over-limit frame, or if a frame larger than the limit is accepted.

> **A2/A4 (2026-12-08), what counts as disallow evidence.** The server's WARN line (both operands), together with the request not being accepted (a raw-sender reply that is not `OK`; an HBase client put that fails), is the direct evidence that the disallow branch fired. The *text* the raw sender reads back is recorded only: the server writes `RequestTooBigException`, turns auto-read off and closes while request bytes are still arriving, so a TCP reset can overtake the response (`NettyRpcFrameDecoder.java:150-154`). How far the sender's writes get before they stop (`WRITE_STOPPED after n`) is also recorded only: it measures the kernel socket buffers between the two ends (several MiB on loopback), not server memory.

Both tiers use the raw-protocol sender in the Appendix (`O56StallSender`). It announces a frame of length `L`, sends only `B` bytes of it and holds the connection open. This makes the buffered amount deterministic and long-lived enough to sample.

### B2. Unit tier

**B2a. Environment and build.**
- **JDK and Maven:** JDK 8, Maven ≥ 3.5.
- **Source copy:** copy the tree to local disk first: `rsync -a ~/hbase-2.6.7/ $S4/src/`, where `$S4` is a local directory with ≥ 15 GiB free, e.g. `/mydata/<person>-s4/o56`.
- **Test sources:** add two files under `$S4/src/hbase-server/src/test/java/org/apache/hadoop/hbase/ipc/`: `O56StallSender.java` (Appendix A) and `TestO56MaxRequestSize.java` (Appendix B).
- **Build:** `cd $S4/src && mvn -pl hbase-server -am install -DskipTests -Dhadoop.profile=3.0`
- **Run:** `mvn -pl hbase-server test -Dtest=TestO56MaxRequestSize -Dhadoop.profile=3.0 -Do56.limits=4,16,64 -DfailIfNoTests=false`. Surefire's default `-Xmx2200m` (pom.xml:728,739) also sets the default max direct memory, which is enough.
- **Server settings inside the test:**
  - `NettyRpcServer`, started via `RpcServerFactory.createRpcServer` with `TestProtobufRpcServiceImpl.SERVICE` and `FifoRpcScheduler(conf, 1)`, on `localhost:0`.
  - `hbase.netty.rpcserver.allocator=unpooled`, so the server channel uses `UnpooledByteBufAllocator.DEFAULT`, whose metric tracks exact bytes. Nothing else in the test JVM uses that allocator, because the client is a plain socket.
  - `hbase.netty.nativetransport=false`, so the NIO transport is used, for determinism.

> **A1 (2026-12-08), unit runbook on the stage-4 nodes.** (1) Source copy: `copy-source.sh pc72:<run>/src` from the session node (the repository's pinned rel/2.6.7 source with a git baseline), not `rsync ~/hbase-2.6.7`. (2) **No `mvn install` from the case copy** (the shared `~/.m2` already holds every 2.6.7 module from the node's full build; an install would overwrite it): copy the two probe files, `mvn -B -pl hbase-server test-compile -Dhadoop.profile=3.0`, then run `mvn -B -pl hbase-server test -Dtest=TestO56MaxRequestSize -Dhadoop.profile=3.0 -Do56.limits=4,16,64 -DfailIfNoTests=false -Dsurefire.failIfNoSpecifiedTests=false` (Maven online; module argLine as shipped, `-Xmx2200m`, no `-DargLine`). Readings are taken from the surefire counts (Tests run / Failures / Errors) and the `-output.txt`, not from Maven's exit code. (3) The optional SimpleRpcServer sub-arm (B2b, B2f last row, B2e step 5) is **not run**: B1's claim is about the default Netty server, and its instrument (heap used right after `System.gc()`) counts TLAB/eden the reading thread holds, so its band could not be read reliably. (4) Script: `harness/unit/unit-run.sh` (precheck = copy + test-compile; instcheck = `-Do56.limits=8`, a limit not in the run; run = the command above).

**B2b. Knobs.**
- `hbase.ipc.max.request.size` = 4 MiB (4194304), 16 MiB (16777216), 64 MiB (67108864).
- Three values a factor of 4 apart give a slope. 64 MiB keeps the 4-connection arm (256 MiB) well inside the test JVM.
- Each value is set with `conf.setInt(RpcServer.MAX_REQUEST_SIZE, …)` on a freshly constructed server. A restart is required because the field is final.
- Optional sub-arm: `hbase.rpc.server.impl=org.apache.hadoop.hbase.ipc.SimpleRpcServer` with the server created with `reservoirEnabled=false`, so requests are allocated on the heap. Run at 16 MiB only.

**B2c. Workload.** All frames go to service `TestProtobufRpcProto`, method `echo`. The limit is `M`.

| Arm | Frame | What should happen |
|---|---|---|
| S-under | `L = M`, `B = M − 1` (stalled 1 byte short) | The server must cumulate `M + 3` bytes (`M − 1` body + 4 prefix) and wait. |
| S-over | `L = M + 1`, `B = M` (the writer tries to send `M` bytes) | The server should reject after the ~10-byte header. |
| F-eq | `L = M`, complete frame: header, delimited `EchoRequestProto{message="o56"}`, zero padding to exactly `M` | Boundary acceptance. |
| F-over | Same as F-eq with `L = B = M + 1` | Boundary rejection. |
| K4 | Four concurrent S-under connections | Shows the cap is per request, not total. |

Arithmetic: M ≤ 64 MiB, so S-under at the largest M holds about 64 MiB, and K4 holds about 256 MiB. Both are well inside the 2200 MiB JVM. The padding bytes after the echo parameter are ignored by `processRequest`, because there is no cell-block meta (`ServerRpcConnection.java:618`).

**B2d. Observables and instruments.**
- **Δ (server memory):** `used() = UnpooledByteBufAllocator.DEFAULT.metric().usedHeapMemory() + usedDirectMemory()`, minus the baseline.
  - `Δ_stable` is the value once `used()` has been unchanged for 1 s.
  - `Δ_peak` is the maximum seen by a sampler thread reading `used()` about every 1 ms.
- **Reply:** read by the sender from the server: `OK callId=1`, `EXCEPTION org.apache.hadoop.hbase.exceptions.RequestTooBigException`, or `EOF`.
- **Bytes the sender got into the socket before writes stopped:** `WRITE_STOPPED after <n> bytes`.
- **Server WARN log line:** `RPC data length of <L> ... greater than max allowed <M>`. This shows the operand (`frameLength`) the check saw.
- **Cannot be observed directly:** the cumulation buffer's own capacity, which is inferred from the allocator metric, and the kernel socket buffers, which are not JVM memory and are bounded by the OS.
- **Simple sub-arm:** heap used after `System.gc()` from `ManagementFactory.getMemoryMXBean().getHeapMemoryUsage().getUsed()`.

> **A2 (2026-12-08), unit instrument and retained copies.** `used()` = `UnpooledByteBufAllocator.DEFAULT.metric()` heap + direct counts the **capacity** of every live buffer from that allocator, exactly (resolution 1 byte; no pool, no chunks); an instrument known-answer line (`O56 KA`: a 1 MiB buffer moves it by exactly 1048576 and back to 0) runs first. Every copy of the measured bytes on the path, from source: (i) one cumulation buffer per held connection (`ByteToMessageDecoder` MERGE_CUMULATOR; the first read buffer becomes the cumulation and later reads are written into it); (ii) its capacity grows by `AbstractByteBufAllocator.calculateNewCapacity`: powers of two up to 4 MiB, then `floor(n / 4 MiB) * 4 MiB + 4 MiB`, so a connection holding `M + 3` bytes (S-under, K4: 4-byte prefix + `M − 1`) has capacity **exactly M + 4 MiB** for every M here (4, 16, 64 MiB are multiples of 4 MiB); (iii) the no-cleaner unpooled direct buffer grows by `Unsafe.reallocateMemory` and the metric moves by the capacity difference only, so there is no counted old + new copy (peak = stable); (iv) the read buffer (≤ 64 KiB) is released after each merge; (v) nothing is decoded for an incomplete frame (no request object, no param copy). So S-under Δ_stable = M + 4 MiB, K4 = 4M + 16 MiB, S-over ≤ one read buffer. Allowance: the filed edge `+ 256 KiB` per connection covers one unreleased read buffer; no JVM noise enters this instrument (nothing else in the fork uses the unpooled allocator: the client is a plain socket and responses are wrapped heap buffers). Harness additions (no change to the procedure): a unique server name per limit (`o56-<MiB>`), the `O56 KA`, `O56 LIMITS`, `O56 SERVER` lines and an `O56 ARM-START` marker per arm, so each WARN line is attributed to its arm (`harness/unit/TestO56MaxRequestSize.java`).

**B2e. Procedure.**
1. Build as in B2a.
2. Run the test command from B2a. The output is in `$S4/src/hbase-server/target/surefire-reports/org.apache.hadoop.hbase.ipc.TestO56MaxRequestSize-output.txt`.
3. Collect the lines starting with `O56 RESULT`. There is one per (limit, arm), with `delta_stable`, `delta_peak` and `response`.
4. Collect the WARN lines: `grep "RPC data length of" .../TestO56MaxRequestSize-output.txt`.
5. Optional Simple sub-arm: rerun with `-Do56.impl=simple -Do56.limits=16`.
6. Check that no test JVM is left behind: `jps | grep surefire` should be empty.

**B2f. Predictions.** M is the limit; 1 MiB = 1048576.

| Arm | Prediction (each of 4, 16, 64 MiB) |
|---|---|
| S-under | `M ≤ Δ_stable ≤ M + 4 MiB + 256 KiB`; `Δ_peak ≤ 2M + 8 MiB`; reply `none` while held. Δ_stable/M is between 1.0 and 2.1 at 4 MiB and between 1.0 and 1.27 at 64 MiB. |
| S-over | `Δ_peak < 1 MiB` and `Δ_stable < 256 KiB` for every M, so it does not scale with M. Reply `EXCEPTION …RequestTooBigException`, then EOF. `WRITE_STOPPED after n` with n far below M. One WARN line with `RPC data length of M+1` and `max allowed M`. |
| F-eq | Reply `OK callId=1`. |
| F-over | Reply `EXCEPTION …RequestTooBigException`. |
| K4 | `4M ≤ Δ_stable ≤ 4(M + 4 MiB + 256 KiB)`. |
| Simple sub-arm, 16 MiB | S-under: heap Δ ≈ 16 MiB already right after the prefix arrives, independent of B (check with a second run using `B` = 1 KiB). S-over: heap Δ < 1 MiB. |

> **A2 (2026-12-08), frozen unit bands (the table above, restated; per M ∈ {4, 16, 64} MiB).** S-under: `M ≤ Δ_stable ≤ M + 4 MiB + 256 KiB`, `Δ_peak ≤ 2M + 8 MiB`, reply `none`. S-over: `Δ_peak < 1 MiB`, `Δ_stable < 256 KiB`, reply not `OK…`, exactly one WARN naming `M + 1` and `max allowed M`. F-eq: reply `OK callId=1`. F-over: reply not `OK…`, exactly one WARN naming `M + 1` and `M`. K4: `4M ≤ Δ_stable ≤ 4(M + 4 MiB + 256 KiB)`. Release (B2h): `|Δ after close| ≤ 256 KiB` for every arm. **Recorded only** (not banded): the exact reply text of S-over/F-over (`RequestTooBigException` or EOF/reset, see B1 note), `WRITE_STOPPED after n`, the ratio statements of the S-under row (they follow from the band), F-eq's Δ. Applied by `harness/analysis/analyze_unit.py` (frozen, A5).

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| S-under Δ ≈ M at every M and S-over Δ flat (< 1 MiB) at every M | Claim confirmed at the mechanism level. |
| S-over Δ grows with M (e.g. ≥ M/2) | Claim wrong: the server buffers the body of an oversized frame. |
| F-over reply `OK` | Claim wrong: a frame over the limit was accepted. |
| F-eq reply is `RequestTooBigException` | Boundary off by one or more: the check is not `>` on the body length as traced. Mechanism trace wrong; the claim still holds with a shifted bound. |
| S-under Δ ≈ 0 (no growth) | Instrument miss: the server channel is not using `UnpooledByteBufAllocator.DEFAULT`. Check the log line `Using …UnpooledByteBufAllocator for buffer allocation`. Not a refutation. |
| S-under Δ well above M + 4 MiB + 256 KiB (stable) | Overshoot beyond the predicted allocator rounding. The claim holds only with a larger slack; report the factor. |
| K4 Δ ≈ M rather than 4M | Something caps the total (not expected from the source). The trace of A4 is wrong. |

> **A2 (2026-12-08), verdict mapping for the unit tier.** **Refuted** if any S-over or F-over reply is `OK…` (a frame over the limit was accepted) or any S-over `Δ_stable ≥ M/2` (the body of an over-limit frame is buffered). Otherwise **Confirmed — caps** if every band above and every validity check passes (KA exact; one NettyRpcServer per M with `maxRequestSize = M` and the unpooled allocator logged; every (M, arm) present once). Otherwise **Not confirmed** (this includes the rows "S-under Δ ≈ 0", "overshoot", "F-eq rejected" and "K4 ≈ M" above: each is a band miss the claim cannot absorb without a new prediction).

**B2h. Controls.**
- **Baseline:** taken after a warm-up connection, so event-loop and first-read buffers are already allocated.
- **Positive control:** the S-under arm, the same sender with `L` within the limit, shows the instrument moves by about M.
- **Raising the limit:** S-over at limit M, repeated with the limit raised to 2M, must turn into the S-under behaviour (Δ ≈ M). This is built into the loop: S-over at 4 MiB sends 4 MiB, the same as S-under at 4 MiB would hold, and S-under at 16 MiB holds more than that.
- **Released after close:** after each arm the connection is closed and `used()` must return to the baseline (± 256 KiB).

### B3. Cluster tier

**B3a. Environment and build.**
- **Host:** one Linux host with ≥ 8 GiB free RAM and ≥ 15 GiB free on the local disk holding `$S4`.
- **Build** in the local copy:
  - `cd $S4/src && mvn clean install -DskipTests -Dhadoop.profile=3.0`
  - `mvn package assembly:single -DskipTests -Dhadoop.profile=3.0`
  - `tar xzf hbase-assembly/target/hbase-2.6.7-bin.tar.gz -C $S4/` and set `HB=$S4/hbase-2.6.7`.
- **Mode:** pseudo-distributed on the local filesystem with three daemons: HQuorumPeer (HBase-managed ZooKeeper), HMaster and HRegionServer. A separate RegionServer JVM keeps the measurement clean.
- **`$HB/conf/hbase-site.xml`:**
  - `hbase.cluster.distributed=true`
  - `hbase.rootdir=file://$S4/root`
  - `hbase.wal.dir=file://$S4/wal`
  - `hbase.tmp.dir=$S4/tmp`
  - `hbase.zookeeper.quorum=localhost`
  - `hbase.zookeeper.property.clientPort=12181`
  - `hbase.zookeeper.property.dataDir=$S4/zk`
  - `hbase.unsafe.stream.capability.enforce=false`
  - Non-default ports, to avoid clashing with other users: `hbase.master.port=17000`, `hbase.master.info.port=17010`, `hbase.regionserver.port=17020`, `hbase.regionserver.info.port=17030`.
  - `hbase.ipc.max.request.size` as in B3b.

  Write literal paths, not `$S4`.
- **`$HB/conf/hbase-env.sh`:**
  - `export JAVA_HOME=<jdk8>`
  - `export HBASE_MANAGES_ZK=true`
  - `export HBASE_LOG_DIR=$S4/logs`
  - `export HBASE_PID_DIR=$S4/pids`
  - `export HBASE_HEAPSIZE=1G`
  - `export HBASE_REGIONSERVER_OPTS="-Xms2g -Xmx2g -XX:MaxDirectMemorySize=1536m -XX:NativeMemoryTracking=summary"`

  `bin/hbase` puts `$HBASE_OPTS` (which includes the RegionServer opts, `bin/hbase:642`) after the heap settings (`bin/hbase:894`), so these flags win.

> **A6 (2026-12-08, after the freeze; runbook defect found by the cluster tier's first attempt).** The RegionServer line is `export HBASE_REGIONSERVER_OPTS="-Xms8g -Xmx8g -XX:MaxDirectMemorySize=1536m -XX:NativeMemoryTracking=summary"` (heap 8 GiB instead of 2 GiB; the rest unchanged). **Why:** in attempt 1, session M = 128 MiB, the first accepted W1 put (n_under = 96 cells of 1 MiB) ended the RegionServer through the stock `-XX:OnOutOfMemoryError=kill -9 %p` (`.out`: `Killed`), so W1 could not finish. A recorded-only diagnostic on a fresh cluster with the same 2 GiB heap (`harness/cluster/diag-heap.sh`) accepted two 96-cell puts and died on the third, with about 1.1 GiB of `char[]` on the heap in the second before the kill (non-live class histograms, 1 s apart). B4's memory sum counted the direct buffer of the frame but not the heap copies and renderings the server makes of an *accepted* request, which the limit does not bound. **Unchanged:** every banded cluster reading is NMT `Internal` (direct buffers, outside the Java heap) or a put outcome already predicted (`RESULT ok` for n_under, `RESULT fail` for n_over); `MaxDirectMemorySize` is set explicitly, so the validity check on 1536m is the same; no band, prediction or verdict mapping changes. The cluster tier restarts from its first session on fresh data dirs; attempt 1's readings are reported as recorded only. Memory (B4): the peak becomes about 12 GiB on a 126 GiB node.

- **Before starting:** check that the ports are free with `ss -ltn | egrep ':(12181|1700[0-9]|1701[0-9]|1702[0-9]|1703[0-9])\b'`, which should print nothing.
- **Sender:** compile the Appendix A sender standalone:
  - `mkdir $S4/tool && cp O56StallSender.java $S4/tool/`
  - `cd $S4/tool && javac -cp "$($HB/bin/hbase classpath)" -d . O56StallSender.java`
  - Run with `java -cp "$($HB/bin/hbase classpath):$S4/tool" org.apache.hadoop.hbase.ipc.O56StallSender …`.
- **Client-path workload:** the JRuby script `put_big.rb` (Appendix C), run with `$HB/bin/hbase shell -n put_big.rb`.

> **A3 (2026-12-08), cluster runbook on the stage-4 nodes.** (1) No build from the case copy: copy the node's built distribution `/mydata/jingsong-s4-hbase/hbase-2.6.7` (built with `-Dhadoop.profile=3.0`) into the run folder and use its `conf/` (environment.md §4); `hbase-env.sh` gets the six exports above, `hbase-site.xml` the properties above with literal paths under `<run>/cluster/`. (2) `start-hbase.sh`/`stop-hbase.sh` ssh to localhost, which fails on these nodes: start with `hbase-daemon.sh start zookeeper|master|regionserver`, stop with `hbase master stop --shutDownCluster` and `hbase-daemon.sh stop zookeeper`, then wait for each JVM pid to exit (not the pid file). (3) The sender is compiled and run against `hbase --internal-classpath classpath` (the default `hbase classpath` is the shaded client one) with the log4j jars prepended, and connects to `$(hostname -f)`: the RegionServer binds its RPC port to the host address, not to localhost. (4) `JAVA_HOME` exported to JDK 8, `hadoop` off `PATH`. Script: `harness/cluster/cluster-run.sh`.

**B3b. Knobs.**
- `hbase.ipc.max.request.size` ∈ {16777216 (16 MiB), 67108864 (64 MiB), 134217728 (128 MiB)}, plus unset (default 256 MiB) for the positive control.
- Set in `$HB/conf/hbase-site.xml`. A change needs a full restart (`$HB/bin/stop-hbase.sh && $HB/bin/start-hbase.sh`); `update_config` does not apply (A1).

**B3c. Workload.** For each limit M:
- **W1, client path (Java client API through `hbase shell`).** A single `Table.put` of one row with `n` cells of 1 MiB random value each, family `f`, table `o56`.
  - `n_under = 0.75·M/1 MiB` (12, 48, 96) and `n_over = 1.25·M/1 MiB` (20, 80, 160).
  - Each cell costs about 1 MiB + ~40 bytes in the KeyValue cell block, and each value is below the 10 MiB `hbase.client.keyvalue.maxsize` / `hbase.server.keyvalue.maxsize`. The request frame is therefore about n MiB: about 0.75·M (accepted) or about 1.25·M (rejected).
  - Three repetitions each. The accepted puts write about (12+48+96)·3 ≈ 470 MiB of data plus WAL to `$S4`.
- **W2, held partial frames (sender to the RegionServer port 17020, service `ClientService`, method `Get`):**

  | Arm | Frame | Hold |
  |---|---|---|
  | W2a | `L = M`, `B = M − 1` | 30 s |
  | W2b | `L = M + 1`, `B = M` | 30 s |
  | W2c | Four connections, each `L = M`, `B = M − 1` | 30 s (≤ 4 × 128 MiB = 512 MiB direct, inside the 1536 MiB `MaxDirectMemorySize`) |
  | W2d (positive control) | Limit unset (256 MiB). `L = 67108865` (64 MiB + 1), `B = 67108864` | 30 s |

  W2d is the same over-limit frame that W2b rejects at M = 64 MiB; it must now be buffered.
- **Duration:** about 10 minutes per limit including restart.

> **A3 (2026-12-08), workload details.** The table is created once with `{SPLIT_POLICY => DisabledRegionSplitPolicy, COMPACTION_ENABLED => false}` (one region for the ~470 MiB the accepted puts write, which would otherwise split at 256 MiB, and no compaction reading store files into pooled direct buffers during a later hold: B3h "quiet server"). The W2 sender uses `<host FQDN> 17020`. W1 uses `put_big.rb` as filed.

**B3d. Observables and instruments.** On the RegionServer, sample every 100 ms with a curl loop writing timestamped lines to `$S4/samples-<M>-<arm>.txt`:
- `nettyDirectMemoryUsage`, `exceptions.requestTooBig`, `requestSize_max`, `requestSize_num_ops` and `receivedBytes`, from `curl -s 'http://localhost:17030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=IPC'`.
  - `nettyDirectMemoryUsage` is `PooledByteBufAllocator.DEFAULT.metric().usedDirectMemory()` (`DirectMemoryUtils.java:97-101`, `MetricsHBaseServerWrapperImpl.java:211`), which is the allocator the Netty RPC server uses by default.
- `MemoryUsed` from `curl -s 'http://localhost:17030/jmx?qry=java.nio:type=BufferPool,name=direct'`. It moves only if Netty uses cleaner-backed direct buffers.
- `VmRSS` from `/proc/$RSPID/status`, where `RSPID=$(cat $S4/pids/hbase-$USER-regionserver.pid)`.
- Once per arm, during the hold: `jcmd $RSPID VM.native_memory summary`, category `Internal` (JDK 8) or `Other` (JDK 11) for Unsafe-allocated Netty memory.
- The operand: the RegionServer log `$S4/logs/hbase-$USER-regionserver-*.log`, grepped for `RPC data length of`.
- The sender's printed reply per connection, and the `RESULT` lines of `put_big.rb` (ok, or failure with exception class and elapsed ms).

Sampler parsing: `python3 -I -c 'import sys,json; b=json.load(sys.stdin)["beans"][0]; print(b["nettyDirectMemoryUsage"], b["exceptions.requestTooBig"], b["requestSize_max"])'`.

Cannot be observed directly:
- The size of one request's buffer inside the pooled arena. Pooled chunks of up to 4 MiB stay resident after use, so W2 arms are read as Δ from a baseline taken after a warm-up.
- W1 accepted requests are short-lived, so 100 ms sampling may miss their peak. W2 is the deterministic memory measurement; W1 primarily shows acceptance and rejection and `requestSize_max` on the real client path.

> **A4 (2026-12-08), cluster instruments and retained copies.** **Banded memory instrument: NMT `Internal` committed of the RegionServer** (measure-lib `jvm.py direct <pid>`, from `jcmd VM.native_memory summary`, 1 KiB resolution, read on demand, not cached), as a **per-arm** Δ: `hold` (sender start + 20 s) − `base` (read just before the sender starts, after the previous arm's release reading), and `after` (sender exit + 10 s) − `base`. Netty's no-cleaner direct buffers (pooled chunks and huge allocations) are `Unsafe.allocateMemory`, which JDK 8 books under `Internal`. `nettyDirectMemoryUsage` (JMX, cached ~10 s, counts whole 4 MiB pool chunks), the BufferPool MBean and VmRSS / RssAnon (measure-lib `proc`) are **recorded only**; the JMX IPC bean is sampled every 1 s by measure-lib `poll` (a 100 ms curl loop adds nothing over a 10 s cache). Every copy on the path, from source (`PooledByteBufAllocator.DEFAULT`, chunk size 4 MiB): (i) per held connection one cumulation buffer of capacity **M + 4 MiB** (M + 3 bytes held, `calculateNewCapacity` as in A2; above the chunk size it is a huge allocation of exactly that size); (ii) per new connection up to one **4 MiB pool chunk** that stays: each accepted connection is registered on the next event-loop thread, whose thread cache leases the least-used direct arena, and the chunk that served its first small read buffer stays in the arena's `qInit` list after release; (iii) the growth steps of 2 and 4 MiB take whole chunks that are freed again (q000 chunks are destroyed when empty); (iv) a pooled reallocation holds old + new buffer for the copy, a transient that a reading 20 s into the hold does not see (recorded only, from the 1 s poll). With the filed per-limit baseline, W2a's and W2b's own retained chunks would stack into W2b and W2c; the per-arm baseline removes that. JVM/instrument noise: jcmd and the local JMX agent (started once, before the warm-up) add well under 1 MiB per reading. The measure-lib version is recorded with the freeze.

**B3e. Procedure.**
1. `mkdir -p $S4/{root,wal,tmp,zk,logs,pids,tool}`. Build and unpack (B3a). Write the config and compile the sender.
2. For each M in 16 MiB, 64 MiB, 128 MiB:
   1. Set the key. `$HB/bin/start-hbase.sh`. Wait until `echo status | $HB/bin/hbase shell -n` shows `1 active master, 0 backup masters, 1 servers`.
   2. On first start only: `echo "create 'o56','f'" | $HB/bin/hbase shell -n`.
   3. Warm-up: run W2b once with a 5 s hold. Then record the baseline: 10 samples of the B3d metrics and one `jcmd … VM.native_memory summary`.
   4. **W1:** start the sampler. For `n` in `n_under`, `n_over`, each three times: `NCELLS=$n $HB/bin/hbase shell -n put_big.rb`. Stop the sampler. Record the RESULT lines, the deltas of `exceptions.requestTooBig`, `requestSize_max`, and the WARN lines.
   5. **W2a:** start the sampler. `java … O56StallSender localhost 17020 ClientService Get <M> <M-1> 1 30`. At 20 s into the hold, run `jcmd` and `grep VmRSS`. Wait until the sender exits, then for 10 s more (release check). Stop the sampler.
   6. **W2b:** same with `<M+1> <M> 1 30`.
   7. **W2c:** same as W2a with `K=4`.
   8. `$HB/bin/stop-hbase.sh`, then confirm with `jps` that no `HMaster`, `HRegionServer` or `HQuorumPeer` is left.
3. **Positive control W2d:** remove the key (default 256 MiB), restart, warm up and take the baseline. Run the sender with `67108865 67108864 1 30`. Stop the cluster.
4. Cleanup (B4).

**B3f. Predictions.** Δ is the change from the per-limit baseline; M is the limit.

| Arm | Prediction |
|---|---|
| W1 `n_under` | `RESULT ok`. `requestSize_max` ends at ≈ n_under MiB (12.0, 48.0, 96.0 MiB ± 1%), always ≤ M. |
| W1 `n_over` | `RESULT fail` with `RequestTooBigException` (DoNotRetry, so elapsed < 5 s, no retries). `exceptions.requestTooBig` increases by exactly 3 per limit. The WARN line shows a data length ≈ 1.25·M, and `max allowed M`. Peak `nettyDirectMemoryUsage` Δ during `n_over` puts is below 8 MiB at every M. During `n_under` puts it may reach ≈ n_under MiB if sampled. |
| W2a | `M ≤ Δ nettyDirectMemoryUsage ≤ M + 12 MiB` (allocator rounding plus pooled chunks). That is ≈ 16, 64, 128 MiB, with slope ≈ 1 against M. VmRSS Δ is ≥ 0.9·M (direct memory is touched as written). Δ returns to < 8 MiB within 10 s after the sender closes. |
| W2b | Δ nettyDirectMemoryUsage < 8 MiB at every M (independent of M). Sender reply `EXCEPTION org.apache.hadoop.hbase.exceptions.RequestTooBigException`, then `WRITE_STOPPED after n` with n ≪ M. One WARN line `RPC data length of M+1 … max allowed M`. |
| W2c | `4M ≤ Δ ≤ 4M + 24 MiB`: 64, 256, 512 MiB. |
| W2d | Default limit 256 MiB: `64 MiB ≤ Δ ≤ 76 MiB` for the frame that W2b rejected at M = 64 MiB, and no reply while held. |

> **A4 (2026-12-08), frozen cluster bands** (per-arm Δ of NMT `Internal`; M = the session's limit).
>
> | Arm | Band | Predicted from A4 |
> |---|---|---|
> | W2a | `M ≤ Δ_hold ≤ M + 12 MiB`; release `Δ_after < 8 MiB` (as filed) | M + 4 MiB + (0 or 4 MiB chunk); after 0–4 MiB |
> | W2b | `Δ_hold < 8 MiB` (as filed); exactly one WARN naming `M + 1` and `max allowed M` | 0–4 MiB chunk |
> | W2c | `4M ≤ Δ_hold ≤ 4M + 40 MiB` (filed `4M + 24 MiB` is below the source arithmetic: 4 × 4 MiB rounding + up to 4 × 4 MiB chunks = 4M + 32 MiB; + 8 MiB allowance) | 4M + 16 … 4M + 32 MiB |
> | W2d (key absent) | `64 MiB ≤ Δ_hold ≤ 76 MiB` (as filed); no WARN | 68 MiB + (0 or 4) |
> | W1 n_under ×3 | every put `RESULT ok`; ΔreceivedBytes over the W1 window ∈ `[3 · n_under MiB, 1.01 · 3 · n_under MiB + 1 MiB]` | 3 · n_under MiB + ~60 B per cell + shell meta reads |
> | W1 n_over ×3 | every put `RESULT fail`; ≥ 3 WARN lines in the window, each `max allowed M` and a data length in `[n_over MiB, 1.01 · n_over MiB]` | 3 WARN (more if a client retry resends after a reset) |
>
> `receivedBytes` (a monotone counter of the bytes of every *accepted* frame, `NettyRpcServerRequestDecoder`) read ≥ 12 s after quiet and 25 s after the last put replaces "`requestSize_max` ≈ n_under MiB ± 1%": the `RequestSize` histogram resets at every metrics snapshot and JMX serves a 10 s cache, so its max can be missed. **Recorded only:** `RequestSize_max`, the exact `exceptions.requestTooBig` count (a client that sees a reset instead of the response retries and resends, and each resend is counted), the client exception class and elapsed time, the peak `nettyDirectMemoryUsage` during W1 (a 10 s-cached gauge cannot attribute a peak to one put), VmRSS, the raw sender's reply text and `WRITE_STOPPED`, `requestSize_num_ops` during holds. Order per session: start, local JMX agent + poll, 20 s, warm-up W2b-type frame (hold 5 s, discarded), W2a, W2b, W2c, then W1 (W1's flushes then cannot fall into a hold); the W2d session has warm-up + W2d only. Applied by `harness/analysis/analyze_cluster.py` (frozen, A5).
>
> **A4 (2026-12-08), verdict mapping for the cluster tier.** **Refuted** if any W2b `Δ_hold ≥ M/2` or any n_over put succeeds. Otherwise **Not confirmed** if W2d `Δ_hold` < 32 MiB (the positive control did not move), or any band or validity check fails (site key = M, RS `MaxDirectMemorySize=1536m` and NMT on), or a reading is missing (NA). Otherwise **Confirmed — caps**.

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| W2a Δ ≈ M for all three M, W2b Δ flat (< 8 MiB), W1 `n_over` rejected and `requestSize_max ≤ M` | Claim confirmed: per-request receive memory follows the limit. |
| W2b Δ grows with M (≥ M/2), or VmRSS grows by ≈ M in W2b | Claim wrong: an over-limit frame is buffered. |
| W1 `n_over` succeeds, or `requestSize_max > M` | Claim wrong: a request over the limit was accepted. |
| W2a Δ ≈ 0 and VmRSS flat | Instrument or setup miss: the request is buffered elsewhere (e.g. Netty not preferring direct, so it is on the heap). Repeat with `-XX:+PrintGCDetails` / `jstat -gc $RSPID 100` and read the old-gen growth, or use `hbase.netty.rpcserver.allocator=heap`. Not a refutation. |
| W2d Δ ≈ 0 | The positive control did not move: the setup cannot show buffering, so W2b being flat is not evidence. Not confirmed. |
| W2c Δ ≈ M instead of 4M | Something caps the total. Contradicts A4; the claim still holds per request. |
| W2a Δ ≫ M + 12 MiB | Overshoot larger than traced. Report the factor; the claim holds only loosely. |

**B3h. Controls.**
- **Baseline after warm-up:** taken after one W2b warm-up, so pooled arenas and thread caches already exist.
- **Single variable:** the same cluster, table and sender are used at each limit; only the key changes, applied by restart.
- **Positive control:** W2d is the same over-limit frame accepted when the cap is higher.
- **Release check:** W2a's Δ must return after close, so a slow leak is not mistaken for buffering.
- **Independent memory reading:** VmRSS and NMT confirm `nettyDirectMemoryUsage` with a reading independent of Netty's own accounting.
- **Quiet server:** no other client runs during W2; the `requestSize_num_ops` delta during a hold should be ~0 apart from internal RPCs.

> **A5 (2026-12-08), analysis scripts frozen.** `harness/analysis/analyze_unit.py` and `analyze_cluster.py` turn the raw files into the band checks and the verdict; both were tested before the freeze on hand-made known-answer inputs for every verdict branch (`harness/known-answer/`, generators `known_answer_*.py`) and end to end on the pre-freeze instchecks (unit M = 8 MiB; cluster M = 32 MiB and key absent with a 48 MiB frame, values not in the run). Their sha256 is in the results file and `run1/FREEZE.txt`.

**B4. Risks and cleanup.**
- **Disk:** about 3 GiB for `~/.m2` and the build, plus about 1–2 GiB of data under `$S4`. Everything stays on the local disk under `$S4`; nothing goes to shared storage.
- **Shared source tree:** never build in it; build only in `$S4/src`.
- **Ports:** 12181, 17000, 17010, 17020 and 17030 must be checked free before start.
- **Memory:** the peak is the RegionServer 2 GiB heap plus ≤ 600 MiB direct, the master 1 GiB, ZooKeeper 1 GiB and the client about 1 GiB, about 6 GiB in total. The unit test peaks at about 300 MiB direct in its 2.2 GiB JVM.
- **Leftover processes:**
  - Sender processes exit after their hold; check with `pgrep -f O56StallSender` and kill any left.
  - `$HB/bin/stop-hbase.sh` stops the master, RegionServer and HBase-managed ZooKeeper. If ZooKeeper remains, use `$HB/bin/hbase-daemon.sh stop zookeeper`.
  - Verify with `jps` that no `HMaster`, `HRegionServer`, `HQuorumPeer`, surefire JVM or `O56StallSender` is left.
- **Cleanup:** `rm -rf $S4/root $S4/wal $S4/tmp $S4/zk` after copying the logs and samples out.

## Appendix A. `O56StallSender.java` (shared by both tiers)

```java
package org.apache.hadoop.hbase.ipc;

import java.io.*;
import java.net.Socket;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.atomic.AtomicLong;
import org.apache.hadoop.hbase.shaded.protobuf.ProtobufUtil;
import org.apache.hadoop.hbase.shaded.protobuf.generated.RPCProtos.ConnectionHeader;
import org.apache.hadoop.hbase.shaded.protobuf.generated.RPCProtos.RequestHeader;
import org.apache.hadoop.hbase.shaded.protobuf.generated.RPCProtos.ResponseHeader;
import org.apache.hadoop.hbase.shaded.protobuf.generated.RPCProtos.UserInformation;

/** Raw HBase RPC client: announces a frame of length L (bytes after the 4-byte prefix), sends B bytes of it. */
public class O56StallSender implements Closeable {
  private final Socket sock;
  private final AtomicLong written = new AtomicLong();
  private volatile String response = "none";

  /** param: optional varint-delimited request param appended after the header (null = none). */
  public O56StallSender(String host, int port, String service, String method, long frameLen,
      long bodyBytes, byte[] param) throws IOException {
    sock = new Socket(host, port);
    sock.setTcpNoDelay(true);
    final DataOutputStream out =
      new DataOutputStream(new BufferedOutputStream(sock.getOutputStream(), 65536));
    out.write(new byte[] { 'H', 'B', 'a', 's', 0, 80 }); // preamble: RPC_HEADER, version 0, SIMPLE (80)
    ConnectionHeader ch = ConnectionHeader.newBuilder()
      .setUserInfo(UserInformation.newBuilder().setEffectiveUser(System.getProperty("user.name")))
      .setServiceName(service).setVersionInfo(ProtobufUtil.getVersionInfo()).build();
    out.writeInt(ch.getSerializedSize());
    ch.writeTo(out);
    out.flush();
    ByteArrayOutputStream hp = new ByteArrayOutputStream();
    RequestHeader.newBuilder().setCallId(1).setMethodName(method).setRequestParam(true).build()
      .writeDelimitedTo(hp);
    if (param != null) hp.write(param);
    final byte[] head = hp.toByteArray();
    if (bodyBytes < head.length) throw new IllegalArgumentException("B < header length " + head.length);
    Thread writer = new Thread(() -> {
      try {
        out.writeInt((int) frameLen); // frameLen <= 2^31-1 in all arms
        out.write(head);
        written.set(4 + head.length);
        byte[] zeros = new byte[65536];
        long left = bodyBytes - head.length;
        while (left > 0) {
          int n = (int) Math.min(zeros.length, left);
          out.write(zeros, 0, n);
          left -= n;
          written.addAndGet(n);
        }
        out.flush();
      } catch (IOException e) {
        System.out.println("WRITE_STOPPED after " + written.get() + " bytes: " + e);
      }
    }, "o56-writer");
    Thread reader = new Thread(() -> {
      try {
        DataInputStream in = new DataInputStream(new BufferedInputStream(sock.getInputStream()));
        in.readInt(); // total response length
        ResponseHeader rh = ResponseHeader.parseDelimitedFrom(in);
        response = rh.hasException() ? "EXCEPTION " + rh.getException().getExceptionClassName()
          : "OK callId=" + rh.getCallId();
      } catch (IOException e) {
        response = "EOF/" + e.getClass().getSimpleName();
      }
    }, "o56-reader");
    writer.setDaemon(true);
    reader.setDaemon(true);
    writer.start();
    reader.start();
  }

  public String response() { return response; }
  public long written() { return written.get(); }
  @Override public void close() throws IOException { sock.close(); }

  /** args: host port service method L B K holdSeconds */
  public static void main(String[] a) throws Exception {
    String host = a[0]; int port = Integer.parseInt(a[1]);
    long L = Long.parseLong(a[4]), B = Long.parseLong(a[5]);
    int k = Integer.parseInt(a[6]); int hold = Integer.parseInt(a[7]);
    List<O56StallSender> cs = new ArrayList<>();
    for (int i = 0; i < k; i++) cs.add(new O56StallSender(host, port, a[2], a[3], L, B, null));
    for (int s = 0; s < hold; s++) {
      Thread.sleep(1000);
      StringBuilder sb = new StringBuilder("t=" + (s + 1));
      for (int i = 0; i < k; i++) sb.append(" c").append(i).append(":written=")
        .append(cs.get(i).written()).append(",resp=").append(cs.get(i).response());
      System.out.println(sb);
    }
    for (O56StallSender c : cs) c.close();
    System.out.println("CLOSED");
  }
}
```

## Appendix B. `TestO56MaxRequestSize.java` (unit tier)

```java
package org.apache.hadoop.hbase.ipc;

import java.io.ByteArrayOutputStream;
import java.lang.management.ManagementFactory;
import java.net.InetSocketAddress;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.HBaseConfiguration;
import org.apache.hadoop.hbase.testclassification.MediumTests;
import org.apache.hadoop.hbase.testclassification.RPCTests;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.apache.hbase.thirdparty.com.google.common.collect.Lists;
import org.apache.hbase.thirdparty.io.netty.buffer.ByteBufAllocatorMetric;
import org.apache.hbase.thirdparty.io.netty.buffer.UnpooledByteBufAllocator;
import org.apache.hadoop.hbase.shaded.ipc.protobuf.generated.TestProtos.EchoRequestProto;

@Tag(RPCTests.TAG)
@Tag(MediumTests.TAG)
public class TestO56MaxRequestSize {
  private static final Logger LOG = LoggerFactory.getLogger(TestO56MaxRequestSize.class);
  private static final int MIB = 1024 * 1024;
  private static final ByteBufAllocatorMetric MET = UnpooledByteBufAllocator.DEFAULT.metric();
  private static final boolean SIMPLE = "simple".equals(System.getProperty("o56.impl"));
  private static volatile long peak;

  private static long used() {
    if (SIMPLE) { System.gc(); return ManagementFactory.getMemoryMXBean().getHeapMemoryUsage().getUsed(); }
    return MET.usedHeapMemory() + MET.usedDirectMemory();
  }

  private static long settle() throws InterruptedException { // unchanged for 1 s, max 30 s
    long last = used(); int stable = 0;
    for (int i = 0; i < 300 && stable < 10; i++) {
      Thread.sleep(100); long u = used(); stable = (u == last) ? stable + 1 : 0; last = u;
    }
    return last;
  }

  private RpcServer start(int limit) throws Exception {
    Configuration conf = HBaseConfiguration.create();
    conf.setInt(RpcServer.MAX_REQUEST_SIZE, limit);
    conf.set(NettyRpcServer.HBASE_NETTY_ALLOCATOR_KEY, "unpooled");
    conf.setBoolean("hbase.netty.nativetransport", false);
    conf.set("hbase.rpc.server.impl",
      SIMPLE ? SimpleRpcServer.class.getName() : NettyRpcServer.class.getName());
    RpcServer s = RpcServerFactory.createRpcServer(null, "o56",
      Lists.newArrayList(new RpcServer.BlockingServiceAndInterface(TestProtobufRpcServiceImpl.SERVICE, null)),
      new InetSocketAddress("localhost", 0), conf, new FifoRpcScheduler(conf, 1), !SIMPLE);
    s.start();
    return s;
  }

  private void arm(int port, int lim, String name, long L, long B, byte[] param, int k) throws Exception {
    long base = settle(); peak = base;
    O56StallSender[] cs = new O56StallSender[k];
    for (int i = 0; i < k; i++)
      cs[i] = new O56StallSender("localhost", port, "TestProtobufRpcProto", "echo", L, B, param);
    Thread.sleep(2000);
    long st = settle();
    LOG.info("O56 RESULT impl={} limit={} arm={} L={} B={} k={} delta_stable={} delta_peak={} response={} written={}",
      SIMPLE ? "simple" : "netty", lim, name, L, B, k, st - base, peak - base, cs[0].response(), cs[0].written());
    for (O56StallSender c : cs) c.close();
    long after = settle();
    LOG.info("O56 RELEASE limit={} arm={} delta_after_close={}", lim, name, after - base);
  }

  @Test
  public void testRequestBufferFollowsLimit() throws Exception {
    Thread sampler = new Thread(() -> {
      while (true) { long u = SIMPLE ? 0 : used(); if (u > peak) peak = u;
        try { Thread.sleep(1); } catch (InterruptedException e) { return; } }
    });
    sampler.setDaemon(true); sampler.start();
    ByteArrayOutputStream p = new ByteArrayOutputStream();
    EchoRequestProto.newBuilder().setMessage("o56").build().writeDelimitedTo(p);
    byte[] echo = p.toByteArray();
    for (String m : System.getProperty("o56.limits", "4,16,64").split(",")) {
      int lim = Integer.parseInt(m.trim()) * MIB;
      RpcServer s = start(lim);
      int port = s.getListenerAddress().getPort();
      try {
        arm(port, lim, "warmup", lim + 1L, 64 * 1024, null, 1);
        arm(port, lim, "S-under", lim, lim - 1L, null, 1);
        arm(port, lim, "S-over", lim + 1L, lim, null, 1);
        arm(port, lim, "F-eq", lim, lim, echo, 1);
        arm(port, lim, "F-over", lim + 1L, lim + 1L, echo, 1);
        arm(port, lim, "K4", lim, lim - 1L, null, 4);
        if (SIMPLE) arm(port, lim, "S-under-small-B", lim, 1024, null, 1);
      } finally {
        s.stop();
      }
    }
  }
}
```

The test asserts nothing; the readings are compared with B2f by hand, so a surprising result is recorded rather than aborting the run.

## Appendix C. `put_big.rb` (cluster tier W1, run with `NCELLS=<n> $HB/bin/hbase shell -n put_big.rb`)

```ruby
java_import org.apache.hadoop.hbase.HBaseConfiguration
java_import org.apache.hadoop.hbase.TableName
java_import org.apache.hadoop.hbase.client.ConnectionFactory
java_import org.apache.hadoop.hbase.client.Put
java_import org.apache.hadoop.hbase.util.Bytes
n = ENV['NCELLS'].to_i
conn = ConnectionFactory.createConnection(HBaseConfiguration.create)
t = conn.getTable(TableName.valueOf('o56'))
val = Java::byte[1048576].new
java.util.Random.new(42).nextBytes(val)
p = Put.new(Bytes.toBytes("row-#{n}-#{java.lang.System.nanoTime}"))
n.times { |i| p.addColumn(Bytes.toBytes('f'), Bytes.toBytes("q#{i}"), val) }
t0 = java.lang.System.currentTimeMillis
begin
  t.put(p)
  puts "RESULT ok ncells=#{n} ms=#{java.lang.System.currentTimeMillis - t0}"
rescue java.lang.Throwable => e
  puts "RESULT fail ncells=#{n} ms=#{java.lang.System.currentTimeMillis - t0} #{e.java_class.name}: #{e.message.to_s[0, 300]}"
end
t.close
conn.close
exit
```

The client config needs `hbase.zookeeper.quorum=localhost` and `hbase.zookeeper.property.clientPort=12181`. It picks these up from `$HB/conf/hbase-site.xml`.

## C. Sources read

- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/RpcServer.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/NettyRpcFrameDecoder.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/NettyServerRpcConnection.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/NettyRpcServer.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/NettyRpcServerPreambleHandler.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/HeapByteBufAllocator.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/SimpleServerRpcConnection.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/SimpleRpcServer.java (grep)
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/ServerRpcConnection.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/RpcServerFactory.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/MetricsHBaseServer.java (grep)
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/MetricsHBaseServerWrapperImpl.java (grep)
- hbase-server/src/main/java/org/apache/hadoop/hbase/util/DirectMemoryUtils.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/util/NettyEventLoopGroupConfig.java (grep)
- hbase-server/src/main/java/org/apache/hadoop/hbase/replication/regionserver/HBaseInterClusterReplicationEndpoint.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/security/provider/SaslServerAuthenticationProviders.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegion.java (grep)
- hbase-client/src/main/java/org/apache/hadoop/hbase/ipc/CellBlockBuilder.java
- hbase-client/src/main/java/org/apache/hadoop/hbase/ipc/AbstractRpcClient.java (grep)
- hbase-client/src/main/java/org/apache/hadoop/hbase/security/AuthMethod.java (grep)
- hbase-client/src/main/java/org/apache/hadoop/hbase/exceptions/RequestTooBigException.java (grep)
- hbase-client/src/main/java/org/apache/hadoop/hbase/client/ConnectionConfiguration.java (grep)
- hbase-client/src/main/java/org/apache/hadoop/hbase/shaded/protobuf/ProtobufUtil.java (grep)
- hbase-common/src/main/java/org/apache/hadoop/hbase/HConstants.java (grep)
- hbase-common/src/main/resources/hbase-default.xml
- hbase-hadoop-compat/src/main/java/org/apache/hadoop/hbase/ipc/MetricsHBaseServerSource.java
- hbase-hadoop-compat/src/main/java/org/apache/hadoop/hbase/ipc/MetricsHBaseServerSourceFactory.java
- hbase-hadoop-compat/src/main/java/org/apache/hadoop/hbase/metrics/ExceptionTrackingSource.java (grep)
- hbase-hadoop2-compat/src/main/java/org/apache/hadoop/hbase/ipc/MetricsHBaseServerSourceImpl.java (grep)
- hbase-protocol-shaded/src/main/protobuf/RPC.proto
- hbase-protocol-shaded test.proto, test_rpc_service.proto (grep)
- hbase-server/src/test/java/org/apache/hadoop/hbase/client/TestRequestTooBigException.java
- hbase-server/src/test/java/org/apache/hadoop/hbase/ipc/AbstractTestIPC.java
- hbase-server/src/test/java/org/apache/hadoop/hbase/ipc/TestProtobufRpcServiceImpl.java
- hbase-server/src/test/java/org/apache/hadoop/hbase/ipc/TestNettyIPC.java
- conf/hbase-env.sh, bin/hbase (grep)
- pom.xml (versions, surefire argLine)
- https://netty.io/4.1/api/io/netty/handler/codec/ByteToMessageDecoder.html (cited, not fetched in this session)
- https://netty.io/4.1/api/io/netty/buffer/AbstractByteBufAllocator.html (cited, not fetched in this session)

## D. Stage-4 feedback

2026-12-08 (stage 4, order 56, node `pc72`). Results:
`experiments/capacity-enforcement-exp/hbase/stage4-runtime-verification/jingsong/results/hbase.ipc.max.request.size-decode-maxFrameLength-2--autonomous.md`.
- **Unit tier: Confirmed — caps** (B2g row 1): S-under holds exactly M + 4 MiB (8 / 20 / 68 MiB at M = 4 / 16 / 64 MiB),
  S-over 0 with one WARN (M + 1, M) and `RequestTooBigException`, F-eq accepted, F-over rejected, K4 = 4(M + 4 MiB).
- **Cluster tier: Confirmed — caps** (B3g row 1): W2a M + 4 MiB (+ ≤ 4 MiB chunk), W2b +4.0 MiB at every M with one WARN,
  W2c 4M + 32 MiB, every 1.25·M put fails with `RequestTooBigException`, W2d (default 256 MiB) +72 MiB.
- **Outcome class: true positive** (estimate positive; both tiers cap).
- Amendments A1–A5 before the freeze; **A6 after the freeze** (RegionServer heap 2 → 8 GiB): with the filed 2 GiB heap an
  *accepted* 96 MiB put at M = 128 MiB ended the RegionServer by `OnOutOfMemoryError` (heap copies of an accepted request
  are not bounded by this key); the cluster tier was restarted. For stage 3: count the 4-byte prefix and per-arena chunks
  in pooled bands (W2c edge), and size the server heap for accepted requests near the limit.

# Lead: pre-auth SASL frame decoder (HBase 2.6.7, Kerberos on), 2026-12-10

Checked by reading the code and running read-only JIRA searches only. Nothing was run. `IPC` = `https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/`.
Netty is 4.1.131.Final (shaded in hbase-thirdparty 4.1.14). The Netty behaviour below comes from that version's documented design. The Netty source was not re-read.

**Verdict: plausible no-credential OOM lead, worth a run on a Kerberos kit.** Two limits apply: memory grows only with bytes the client **actually sends** (nothing is allocated from the declared length alone), and the server has no idle timeout, so one connection can hold about 2 GiB. The upstream heads have not changed this code, and JIRA has no matching issue. Because no credentials are needed and security is on, this is a private security@ candidate if a run confirms it.

## 1. What runs before SASL completes
- The pipeline starts with a fixed 6-byte preamble decoder ([NettyRpcServer.java#L180-L192](IPC/NettyRpcServer.java#L180-L192), [NettyRpcServerPreambleHandler.java#L50-L54](IPC/NettyRpcServerPreambleHandler.java#L50-L54)). The client sends `HBas`, version 0 and an auth byte. Byte 81 (GSSAPI) or 82 (DIGEST) needs no credentials ([AuthMethod.java#L29-L31](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-client/src/main/java/org/apache/hadoop/hbase/security/AuthMethod.java#L29-L31)). Either byte sets `useSasl` ([ServerRpcConnection.java#L785-L812](IPC/ServerRpcConnection.java#L785-L812)).
- Next the server installs `LengthFieldBasedFrameDecoder(Integer.MAX_VALUE, 0, 4, 0, 4)` ([NettyRpcServerPreambleHandler.java#L82-L88](IPC/NettyRpcServerPreambleHandler.java#L82-L88)). Nothing else checks the length: not `hbase.ipc.max.request.size`, whose 256 MiB default ([RpcServer.java#L181](IPC/RpcServer.java#L181), [#L196](IPC/RpcServer.java#L196), [#L294](IPC/RpcServer.java#L294)) applies only in `NettyRpcFrameDecoder`, which is installed after SASL ([NettyServerRpcConnection.java#L72-L78](IPC/NettyServerRpcConnection.java#L72-L78)); there is no SASL-specific limit either.
- **Buffering:** Netty's `ByteToMessageDecoder` keeps the incoming bytes in one growing buffer until the whole frame has arrived. The buffer comes from the channel allocator, which defaults to `PooledByteBufAllocator.DEFAULT` ([NettyRpcServer.java#L290-L316](IPC/NettyRpcServer.java#L290-L316)). That is pooled **direct** memory, and a buffer this size is an unpooled "huge" allocation.
- When the frame is complete, the SASL handler copies it into a **heap** `byte[frameLen]` before calling `evaluateResponse` ([NettyHBaseSaslRpcServerHandler.java#L54-L60](IPC/NettyHBaseSaslRpcServerHandler.java#L54-L60)). The token size is therefore never bounded before both copies exist. On a bad token, `exceptionCaught` closes the connection ([#L83-L95](IPC/NettyHBaseSaslRpcServerHandler.java#L83-L95)).

## 2. Other pre-auth paths
- The preamble is fixed at 6 bytes. Security-preamble and registry-preamble requests reply and then CONTINUE or CLOSE. A SIMPLE auth byte with fallback disabled closes the connection ([ServerRpcConnection.java#L753-L813](IPC/ServerRpcConnection.java#L753-L813)). All of these are bounded.
- The connection header is read after SASL, by `NettyRpcFrameDecoder`. That decoder **closes** the connection on any frame over `maxRequestSize` while the header is still unread ([NettyRpcFrameDecoder.java#L78-L92](IPC/NettyRpcFrameDecoder.java#L78-L92)).
- The second `MAX_VALUE` decoder, for the SASL wrap/unwrap path ([NettyHBaseSaslRpcServerHandler.java#L70-L76](IPC/NettyHBaseSaslRpcServerHandler.java#L70-L76)), is post-auth and needs credentials.
- `SimpleRpcServer` is not the default ([RpcServerFactory.java#L56](IPC/RpcServerFactory.java#L56)). It limits every frame, including SASL frames, to `maxRequestSize` and closes the connection before the header is read ([SimpleServerRpcConnection.java#L295-L352](IPC/SimpleServerRpcConnection.java#L295-L352)). It also allocates the **declared** length up front ([#L355-L359](IPC/SimpleServerRpcConnection.java#L355-L359)), so 10 bytes buy 256 MiB, but only with a non-default implementation.

## 3. Bounds across many connections
- `NettyRpcServer` has no connection cap and no idle or read timeout; the idle cleanup at `hbase.ipc.client.connection.maxidletime` exists only in `SimpleRpcServer` ([SimpleRpcServer.java#L555](IPC/SimpleRpcServer.java#L555)). The write watermarks limit **outbound** bytes only, and they are off by default ([NettyRpcServer.java#L99-L129](IPC/NettyRpcServer.java#L99-L129)). `hbase.ipc.server.max.callqueue.size` counts only decoded calls. The only bound is the direct-memory limit.
- At shipped defaults, `HBASE_HEAPSIZE` and `HBASE_OFFHEAPSIZE` are unset, so heap is about 31 GiB and direct memory equals heap ([node-requirements.md](../node-requirements.md) lines 40-41).
  - **Direct OOM:** about 15 connections each holding about 2 GiB unfinished (or 30 × 1 GiB), roughly 30 GiB sent in total. That takes about 25 s at 10 Gb/s or about 4-5 min at 1 Gb/s. The connection whose allocation fails gets Netty's `OutOfDirectMemoryError` and is closed; the JVM survives. Other users' RPCs on the same server then fail to allocate. That is the "direct OOM, daemon up but unavailable" endpoint ([node-requirements.md](../node-requirements.md) line 55).
  - **Heap OOM:** frames that complete at the same moment each add a 2 GiB heap `byte[]`. Concurrency is limited by the number of event-loop threads (`hbase.netty.worker.count` = 0 means Netty's default of 2 × cores). About 15 simultaneous completions fill a 30 GiB heap. A JVM OOM triggers `-XX:OnOutOfMemoryError="kill -9 %p"` ([bin/hbase#L894-L897](https://github.com/apache/hbase/blob/rel/2.6.7/bin/hbase#L894-L897)), which **kills the daemon**. Timing this is harder than the direct-memory route.
  - **Caveat (not verified):** once the buffer passes 4 MiB, Netty grows it in 4 MiB steps and copies it each time. A 2 GiB fill may therefore cost hundreds of GiB of memcpy on one event loop. That slows how fast an attacker can fill memory, and it also stalls the other connections on that loop.

## 4. Upstream and JIRA
- `master` (47f79b3977, 2026-12-08) and `branch-2` (555d7ba41c, 2026-12-09) still contain the same `Integer.MAX_VALUE` decoder at PreambleHandler L84 and SaslHandler L73. Since `rel/2.6.7`, these files have changed only in a log format string and in `NettyRpcServer` refactors. The code is **unchanged**.
- JIRA (9 queries, log below) found **none** at exact or partial level. Related issues:
  - HBASE-26708 (fixed): a post-auth SASL-wrap direct-memory leak that ends in `OutOfDirectMemoryError`.
  - HBASE-26460 (open): `handleTooBigRequest` crashes the RegionServer.
  - HBASE-18112: `RequestTooBigException` handling for `NettyRpcServer`.
  - HBASE-20793 (open): the Master hits `OutOfDirectMemoryError`.

  Private security JIRAs cannot be seen from here.

## 5. Proposed run (Kerberos kit; MiniKdc precedent in [../../hadoop/kerberos/](../../hadoop/kerberos/))
One node runs MiniKdc and a secured RegionServer (Netty RPC, shipped defaults) at a recorded heap/direct budget: one arm at 4 GiB/4 GiB and one at the shipped default.
- **Attack arm:** raw-socket clients with **no** keytab and no ticket. Each sends `HBas\x00\x51` followed by the 4-byte length `0x7FFFFFF0`, then streams junk and never finishes the frame. Ramp the number of connections N. At the same time, a legitimate kinit'd control client (another principal) runs Get/Put every second.
- **Matched control:** the same N and byte count, but each frame stays ≤ 256 MiB, or the client sends the SIMPLE byte (80), which is refused. Expect bounded memory and an unaffected control client.
- **Record:** direct memory in use (Netty metrics/NMT), heap, the `OutOfDirectMemoryError` or `OutOfMemoryError` log lines, whether the daemon is still alive, the control client's error rate, N × bytes at onset, and the fill rate (to measure the memcpy caveat).
- **Variant:** send N frames that complete at the same moment, to try the heap-OOM and kill -9 path.

## Query log (JIRA REST `/rest/api/2/search`, `project = HBASE AND (…)`, 2026-12-10 05:55-05:56 UTC, ≥ 3 s apart)
Raw JSON was kept in `/tmp/sasljira/out/` only (not committed). The first attempts at q3-q6 used `a/b` shorthand or the reserved words `size`/`limit`, got a JQL error (ERR), and were rerun.

| # | JQL (inside `project = HBASE AND (…)`) | Hits |
|---|---|---|
| 1 | `text ~ "NettyHBaseSaslRpcServerHandler" OR text ~ "SaslNegotiationDecoder" OR text ~ "NettyRpcServerPreambleHandler"` | 11 |
| 2 | `text ~ "LengthFieldBasedFrameDecoder"` | 8 |
| 3 | `text ~ sasl AND (text ~ OOM OR OutOfMemoryError OR "direct memory" OR OutOfDirectMemoryError OR "memory exhaustion")` | 11 |
| 4 | `(sasl OR kerberos OR preamble OR handshake OR unauthenticated) AND ("frame length" OR "frame size" OR "token size" OR maxFrameLength OR "Integer.MAX_VALUE")` | 4 |
| 5 | `("denial of service" OR DoS OR malicious OR untrusted OR attacker) AND (sasl OR unauthenticated OR "before authentication" OR preamble OR "connection header")` | 8 |
| 6 | `summary ~ sasl AND summary ~ ("size" OR length OR "limit" OR memory OR large OR frame)` | 1 (HBASE-26708) |
| 7 | `("hbase.ipc.max.request.size" OR maxRequestSize) AND (sasl OR authentication OR preamble)` | 0 |
| 8 | `"maxidletime" AND (netty OR NettyRpcServer)` | 0 |
| 9 | `OutOfDirectMemoryError AND (connections OR "many connections" OR client)` | 4 |
| - | issue fetch HBASE-26708 | - |

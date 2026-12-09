# U5 — NettyRpcServer `ChannelOutboundBuffer`: a client that pipelines Gets and never reads its socket makes the RegionServer keep every finished response (one whole 66,560-byte cell-block buffer per ≈ 157-byte response)  <!-- file: hbase/cases/NettyRpcServer.ChannelOutboundBuffer--non-reading-client-pins-response-buffers/NettyRpcServer.ChannelOutboundBuffer--non-reading-client-pins-response-buffers.md -->

| Field | Value |
|---|---|
| Case ID | `U5` = `hbase:U5` (U = unprotected-accumulation case: memory with no applicable control at defaults; README "ID prefixes"; the number is the wave-1 rank, wave1-plan.md) |
| From | `hbase:OC-181` of the HBase phase 1 OOM candidate list (triage 2026-12-08 rank 5; wave 1 approved 2026-12-09); representative of a 30-row duplicate group (§1.2) |
| Phase-1 case file | [`hbase.server.netty.writable.watermark.fatal-handleFatalThreshold-fatalThreshold--autonomous`](../../../../capacity-enforcement-exp/hbase/stage3-ai-deep-read/jingsong/cases/hbase.server.netty.writable.watermark.fatal-handleFatalThreshold-fatalThreshold--autonomous.md) (order 49); twin order 50 (`…-fatalThreshold-2--autonomous`) |
| System / pinned source | HBase 2.6.7 (`rel/2.6.7` = `8b357a8a`, source copy `~/hbase-2.6.7`), shaded Netty `hbase-shaded-netty` 4.1.14 = Netty 4.1.131.Final; built distribution `/mydata/jingsong-s4-hbase/hbase-2.6.7` on the HBase stage-4 nodes; OpenJDK `1.8.0_514` |
| Stage 1 (design) | fresh OOM agent (stage 1), 2026-12-09 |
| Stage 2 (verify) | `pending` |
| Verdict | `pending` |
| Client type | malicious — one hand-framed RPC connection (stock client protobuf builders over a plain socket) that pipelines thousands of Gets and deliberately never reads its socket (owner rule 2026-12-08). A careless form (a stock async client whose process stalls) pins only its in-flight calls (stage 4: ≈ 250 responses), noted, not relied on |

## Summary

- **Conclusion:** `pending` (stage 2 has not run).
- **Hypothesis under test (stage 1):** the RegionServer's Netty RPC server writes every finished response into the
  channel's `ChannelOutboundBuffer` and frees its buffers only when the write completes
  (`NettyRpcServerResponseEncoder.java:48-49`). At the shipped defaults nothing bounds that buffer: the low, high and
  fatal watermarks are all 0 = off (`NettyRpcServer.java:106`, `:117`, `:129`, `:223-227`), so the server keeps reading
  and answering requests from a client that reads nothing; the call-queue byte charge is returned before the response is
  built (`CallRunner.java:148` vs `:160-161`); there is no idle or write timeout. Each Get response's cell block takes one
  **whole 66,560-byte** allocator buffer (`ByteBufferListOutputStream.java:51-64`, `ByteBuffAllocator.java:284-297`): the
  first 1,860 come from the direct pool (≈ 118 MiB), every later one is a new **heap** `byte[66,560]` — about 420 times the
  ≈ 157 bytes that will go on the wire, and about 260 times what Netty's own pending-bytes counter charges for it.
- **Predicted endpoint (condition S, the main condition):** Java **heap** `OutOfMemoryError` (`Java heap space` or `GC
  overhead limit exceeded`) in an RPC handler or the event loop → `-XX:OnOutOfMemoryError="kill -9 %p"` → **RegionServer
  process exit**, with ≈ 25,800–32,100 responses held at a 2 GiB heap (≈ 50–60 k requests of ≈ 100 bytes, under a minute)
  and ≈ 393,000–469,000 at the shipped default heap (30.0 GiB; ≈ 0.4–0.5 M requests, minutes). Secondary condition L
  (1 MiB responses): a Netty direct-memory `OutOfDirectMemoryError` first (≈ 1,550–1,620 held responses at 2 GiB), daemon
  up; counted only if other users lose service (owner ruling 1, control-client arm).
- **Root cause claimed:** unprotected configuration with an accumulation shape (backlog for a slow consumer): the only
  per-channel controls (HBASE-27947, 2.6.0) ship disabled, nothing aggregates across channels, and the allocator's
  whole-buffer-per-response rule multiplies the held memory far above the bytes any counter sees. Known open upstream as
  HBASE-20303 (§1.4).

## 1. Candidate

### 1.1 The candidate row (quoted from `phase1-oom-candidates.md` on 2026-12-09)

> | OC-181 | 2026-12-07 | `hbase.server.netty.writable.watermark.fatal-handleFatalThreshold-fatalThreshold--autonomous` | autonomous | RegionServer: Netty's per-connection outbound buffer holds every written-but-unsent RPC response (cell-block buffers from ByteBuffAllocator, pooled direct then heap). At defaults the fatal threshold and the low/high watermarks are all 0, so no close and no backpressure: the server keeps reading and answering requests from a client that does not read. Request-side limits are released before the response exists. About 1,000 outstanding 1 MiB Gets on one stalled connection pin about 1 GiB: 118 MiB direct, the rest heap. [details](runs/p1-hbase-2026-12-08.md#oc-181) | — | open |

Details (`runs/p1-hbase-2026-12-08.md#oc-181`), in short: the response is built by a handler (`CallRunner.java:160-161`),
its cell block comes from `ByteBuffAllocator` (pooled 65 KiB direct buffers, then heap), the encoder wraps the buffers
without copying and frees them only in the write listener; fatal threshold and watermarks default to 0; the call-queue
counter is decremented before the response is built; no idle/read/write-timeout handler; the stock client multiplexes a
JVM's calls on one connection with no in-flight cap; "About 1,000 outstanding 1 MiB Gets … ≈ 118 MiB direct plus
≈ 0.9 GiB heap"; "With TLS on … direct-memory OOM instead."

Triage (`runs/triage-2026-12-08.md` §3, rank 5): class **U**; default-reachable "yes" (watermark defaults, 0/0 = disabled,
charge released before the response, pool-then-heap, buffers returned only in the write listener); single node; daemon RS
(the HMaster runs the same code, OC-168); 3-b "unauth. [table reader]"; client "malicious (pipelines reads and stops
reading its socket)"; "1,000 × 1 MiB ≈ 1 GiB; 20 × 100 MiB ≈ 2 GiB … **Endpoint caveat:** past the pool the cell blocks
are heap, but Netty's transport probably copies a heap `ByteBuf` into a direct buffer at `write` (Netty behaviour, **not
checked**) … A response may then be held twice, and the first limit hit may be the direct one. Known: HBASE-27947."
Triage §4 call 1 / owner ruling 1: "OC-181 if its endpoint is direct" stays open on the ruling-1 condition; §3 note
"OC-181's endpoint counts whether it is heap or direct (ruling 1)". Wave-1 plan row 5: "a never-reading client keeps
finished responses in Netty's outbound buffer (watermarks 0); heap or direct; malicious; minutes; stock client with reads
stopped plus a control client; 6–10 h".

**Checked against the pinned source and the shaded Netty bytecode (§2.1); four corrections or additions to the row:**
- **The heap per response is a whole allocator buffer, not the response size.** `ByteBufferListOutputStream` takes one
  full buffer at construction (`ByteBufferListOutputStream.java:51-54`, `:61`) and `allocateOneBuffer` returns either a
  pooled 66,560-byte direct buffer or a **new 66,560-byte heap buffer** (`ByteBuffAllocator.java:284-297`); it does not use
  the `minSizeForReservoirUse` exact-size path of `allocate(size)` (`:306-333`). The response header is written into the
  same buffer when it fits (`ServerCall.java:421-452`). So a Get of one ≈ 130-byte cell holds ≈ 66.6 kB of heap past the
  pool. This is the clue's OC-183 sizing, there filed against a non-default threshold; here it is the default-path
  amplification, and it lets the design reach the heap endpoint without a direct-memory race (condition S).
- **The Netty copy (the triage's open question) — checked:** the server uses epoll (`NettyEventLoopGroupConfig.java:53-75`,
  native transport on by default) and Netty 4.1.131's `AbstractEpollStreamChannel.filterOutboundMessage` copies a buffer
  into a new direct buffer when `!hasMemoryAddress && (!isDirect || nioBufferCount > IOV_MAX)`
  (`UnixChannelUtil.isBufferCopyNeededForWrite`, `javap -c`), allocated from the channel allocator
  (`AbstractEpollChannel.newDirectBuffer` → `alloc.directBuffer(readableBytes)`); the default channel allocator is
  `PooledByteBufAllocator.DEFAULT` (`NettyRpcServer.java:149`, `:290-316`). Responses built from pooled (direct) HBase
  buffers are **not** copied (all components direct); responses past the pool are **copied**: the heap original stays
  referenced by the encoder's listener until the write completes, the direct copy sits in the outbound buffer. Stage 4
  order 50 measured exactly this ("each pending response is held twice", §1.3). For a ≈ 157-byte response the copy is one
  160-byte pooled element; for a 1 MiB response it is a 1.25 MiB run (3 per 4 MiB chunk).
- **Two direct-memory counters.** Netty allocates its pooled chunks with `allocateDirectNoCleaner` and charges its own
  counter (`PlatformDependent.incrementMemoryCounter`), whose limit is the JVM's max direct memory unless
  `-Dorg.apache.hbase.thirdparty.io.netty.maxDirectMemory` is set (`PlatformDependent.<clinit>`, `javap -c`); the HBase pool
  uses `ByteBuffer.allocateDirect` (`ByteBuffAllocator.java:398`), charged to the JDK's own counter. Each has the full limit
  (= heap by default), so they do not add up against one limit.
- **The Get must ask for a cell block.** The cell-block path needs a connection codec and client `VersionInfo` ≥ 1.3
  (`RSRpcServices.java:2625-2632`); the stock client sends both (`RpcConnection.getConnectionHeader`). Without a codec the
  result goes in the protobuf message (exact-size heap header) and the amplification disappears; the harness sends both
  (§2.5).

### 1.2 Duplicates and what this design covers

| Rows (triage §1 group 5, 30 rows) | Holder and trigger | Covered here |
|---|---|---|
| `OC-181` (representative), OC-182, OC-185, OC-186, OC-190, OC-197, OC-199, OC-202, OC-208, OC-211 and the other group rows naming the plain Get/stalled-reader form | per-channel `ChannelOutboundBuffer` of finished responses, client reads slowly or not at all | **yes**: condition S (small Gets, heap) is the main test; condition L (1 MiB Gets, direct-first) is the secondary test |
| OC-77, OC-78 | pool-then-heap sizing of the response allocator | **yes**, as the per-response size rule of §2.4 (measured in R0) |
| OC-40 | scan form (`maxResultSize` up to 100 MiB per RPC) | **no run**: same holder, larger R; a later arm |
| OC-310, OC-312 | multi form | **no run**: same holder |
| OC-168 | HMaster form (`getClusterStatus` on 16000) | **no run**: same `NettyRpcServer` code (HMaster extends HRegionServer); shown by code only |
| OC-204, OC-215 | also name OC-187's rejected frames | **no**: OC-187 (own holder, wave 2 rank 13) |
| `OC-462` (stage-4 o50 lead, wave 2) | pooled Netty arenas keep released direct buffers under reconnect churn | **not claimed**. Recorded if seen: condition L's direct copies are arena runs; after a kill the process is gone, and the attacker never closes in condition S before the endpoint, so this design cannot measure arena retention. The intervention arm I1 and the release check CA record Netty direct memory after the attacker closes (§2.6), which is OC-462's reading, not this case's claim |

Stage 1 changes no Status in the repository; the coordinator marks `OC-181` `picked: hbase:U5`.

### 1.3 Phase-1 case and stage 4

- **Phase-1 case** (order 49, `hbase.server.netty.writable.watermark.fatal`, check `handleFatalThreshold`,
  `NettyRpcServerChannelWritabilityHandler.java:87-108`): estimate `positive` — when the key is set (> 0), a write that
  finds the channel's pending outbound bytes ≥ F closes the channel and releases the queued responses. The key has no
  `hbase-default.xml` entry and defaults to 0 (off). OC-181 is the case file's remark on the default path.
- **Stage 4, order 49** (`pc75`, 2026-12-08): **true positive (caps)** on both tiers. The F = 0 cluster control is the
  relevant prior: one SIGSTOPped async client with K = 256 in-flight 1 MiB Gets, RS heap 2 GiB, direct 1 GiB, CMS — the
  RS kept **247 responses** (`nettyMaxPendingOutboundBytes` 257,985,120 = 247 × 1,048,720), live `[B` **+131.8 MiB**
  (= (247 − 116.25 pooled) × 1,064,960 B: 16 heap buffers per 1 MiB response past the 1,860-buffer pool, which was full
  from the warm-up on), server Send-Q 3,914,132 B. The fatal cap (32 / 128 MiB) closed the channel and freed the memory.
  Not tested: a client that keeps sending while not reading (SIGSTOP stops both), so the held count was the in-flight 256.
- **Stage 4, order 50** (`pc99`, 2026-12-08): **true positive (caps)**. Findings used here: "Each pending response is held
  twice (the heap original until the write completes, plus the transport's pooled or unpooled direct copy, 1,310,720 B
  pooled run per 1 MiB response)" (cluster F = 0, W = 256: Δ`[B` 257,985,888 B ≈ NMT `Internal` Δ 258,113,536 B; that arm
  used `hbase.netty.rpcserver.allocator=unpooled`); "with the default pooled Netty allocator … process direct memory stayed
  +218 MB after the closes … grew +373 MiB with reconnect churn" (→ OC-462). Netty's per-entry overhead in
  `totalPendingWriteBytes` is 96 B (bytecode; confirmed here: `ChannelOutboundBuffer.<clinit>` `bipush 96`).

### 1.4 JIRA prior art (read-only; nothing posted)

Snapshot in this session (session date 2026-12-09 by the wave-plan convention), public REST API
`https://issues.apache.org/jira/rest/api/2/search`, `project = HBASE`, requests ≥ 2.5 s apart.

| # | JQL (after `project = HBASE AND`) | Hits | On point |
|---|---|---|---|
| q1 | `text ~ "\"writable.watermark\""` | 0 | — |
| q2 | `text ~ "ChannelOutboundBuffer"` | 2 | **HBASE-27947**; HBASE-16635 (client-side ByteBuf leak, fixed 2.0.0) — related |
| q3 | `text ~ "\"slow client\"" AND text ~ "OutOfMemoryError"` | 0 | — |
| q4 | `text ~ "watermark" AND text ~ "netty"` | 2 | **HBASE-27947**, **HBASE-20303** |
| q5 | `text ~ "\"fatal threshold\""` | 1 | HBASE-27947 |
| q6 | `text ~ "NettyRpcServer" AND text ~ "OOM"` | 2 | HBASE-16388 (client blocked by one slow RS), HBASE-26708 (SASL direct-memory buffering) — related |
| q7 | `summary ~ "slow reader" OR summary ~ "not reading" OR summary ~ "slow client"` | 471 | too broad (word match); first 50 scanned, none on point beyond the above; discarded |
| q8 | `text ~ "\"outbound buffer\""` | 1 | HBASE-27947 |
| q9 | `text ~ "\"response queue\"" AND text ~ "GC"` | 1 | **HBASE-20303** |
| q10 | `text ~ "nettyTotalPendingOutboundBytes"` | 1 | HBASE-27947 |
| q11 | `text ~ "\"does not read\""` | 11 | none on point (configuration reading, WAL, protobuf) |

Closest issues, read in full (`/rest/api/2/issue/<KEY>`):

| Issue | State | What it says | Match (stage-3-a scale) |
|---|---|---|---|
| **HBASE-20303** "RS RPC server should not allow the response queue size to be too large" (2018-03-28) | **Open**, unresolved (fixVersion 4.0.0-alpha-1 set, no fix) | "With async clients, in some scenarios RS RPC server will occur Full GC because of the large response queue … a client that has only 1 socket can lead RS server to occupy heap up to 100M." Proposes a global response-buffer watermark (2 GB) and a per-channel one (100 MB). 2023-12-18 (B. Beaudreault): "For the SSL impl, we added support for per-channel watermarks. I had proposed a global limit, but we decided not to tackle it." | **exact** (same holder, same trigger: a client that does not consume its responses), open |
| **HBASE-27947** "RegionServer OOM under load when TLS is enabled" (2023-06-22) | Resolved, **Fixed** 2.6.0 / 3.0.0-beta-1; commit `29ecfc50e2` "RegionServer OOM when outbound channel backed up (#5350)", an ancestor of `rel/2.6.7` | `ChannelOutboundBuffer` "unable to flush fast enough, and eventually builds up to an OOM" (TLS made it visible). The fix added the low/high/fatal watermarks and the pending-bytes metrics — **all defaulting to 0 = off** (`NettyRpcServer.java:106/117/129`). Comment 2023-07-30: "if you had 100 problematic clients even with these limits they would probably cause OOM in aggregate." | **partial** (same holder, different trigger: slow flushing under TLS); an **opt-in** fix that ships off, per channel only |
| HBASE-28009 "Document netty memory tunings" (blocker link of 27947) | Open | suggests setting Netty's `maxDirectMemory`; "We will be adding further protections in HBASE-27947 which we can also document here" | related (docs never written) |
| HBASE-26708, HBASE-16388, HBASE-16635 | Fixed | SASL wrap buffering; client-side slow-RS blocking; client ByteBuf leak | related |

Git history (`~/jira-s3/hbase-history.git`): `git log --grep=HBASE-27947 rel/2.6.7` → `29ecfc50e2` (2023-08-18; in 2.6.7);
no commit references HBASE-20303. Documented? `git grep writable.watermark rel/2.6.7 -- src/main/asciidoc
hbase-common/src/main/resources/hbase-default.xml` → no hit: the keys are undocumented in the shipped reference guide and
`hbase-default.xml`. Not `documented`.

**Stage-1 prior-art verdict:** **known-open** (exact: HBASE-20303, open), with an opt-in per-channel mitigation in 2.6.7
(HBASE-27947) that ships disabled. Not a known-fixed bug **at defaults**, so designed as a normal candidate, not as a
positive control (owner question Q1, §2.9, because the playbook counts an opt-in fix as a fix in stage 3-a).

## 2. Design solution (stage 1; frozen)

### 2.1 Mechanism (direction: **unprotected — configuration (per-channel controls ship disabled) with an accumulation shape (backlog for a slow consumer)**; technique notes: [`bypass-playbook.md`](../../../bypass-playbook.md) "accounting mismatch" for the counter-vs-held ratio (recorded, not the claim), [`combo-playbook.md`](../../../combo-playbook.md) "multiplicity" for the number of held responses at a fixed per-response size, with a matched reading client)

Paths: `ipc/` = `hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/`; `io/` = `hbase-common/src/main/java/org/apache/hadoop/hbase/io/`.
Netty = shaded 4.1.131 in `hbase-shaded-netty-4.1.14.jar` (bytecode read with `javap -c`).

1. **Connect as any user.** `hbase.security.authentication` = `simple`, no AccessController (node-requirements.md): the
   client sends the 6-byte preamble `HBas`, version 0, auth code 80 = SIMPLE (`RpcConnection.java:179-191`,
   `AuthMethod.java:29`, `HConstants.java:76-77`), then a length-prefixed `ConnectionHeader` (`BlockingRpcConnection.java:228-233`)
   with any user name, service `ClientService`, `cell_block_codec_class` = `org.apache.hadoop.hbase.codec.KeyValueCodec`
   and `version_info` = `ProtobufUtil.getVersionInfo()` (`RpcConnection.getConnectionHeader`). No connection cap.
2. **Pipelined intake, reads never stop.** At defaults low = high = 0 → `writeBufferWaterMark = WriteBufferWaterMark.DEFAULT`,
   `disabled = true` (`ipc/NettyRpcServer.java:223-227`) → `isWritabilityBackpressureEnabled()` false (`:287`) →
   `channelWritabilityChanged` never touches autoRead (`ipc/NettyRpcServerChannelWritabilityHandler.java:80-85`). The frame
   decoder reads every request (`NettyRpcFrameDecoder`, request ≤ `hbase.ipc.max.request.size` 256 MiB). The call-queue
   byte check charges request sizes only (`ipc/ServerRpcConnection.java:581-590`; 1 GiB, `ipc/RpcServer.java:153`, `:285-286`)
   and the charge is returned in `finally` as soon as the call returns (`ipc/CallRunner.java:145-151`), **before**
   `setResponse` / `sendResponseIfReady` (`:160-161`). The queue-length limit (fifo, 3 queues × 10 handlers × 10 =
   100 calls each; `ipc/RpcExecutor.java:162-169`, `ipc/SimpleRpcScheduler.java:70-101`) bounds only calls *waiting* for a
   handler. A Get without a `timeout` field has no deadline (`ipc/ServerCall.java:148`; `CallRunner.java:99-105`).
3. **Response built with whole buffers.** For a Get with a codec and version ≥ 1.3 the result cells go to the cell
   scanner (`regionserver/RSRpcServices.java:2625-2632`). `ServerCall.setResponse` builds the cell block with
   `buildCellBlockStream` when the reservoir is enabled (`ipc/ServerCall.java:307-313`; reservoir on by default,
   `RSRpcServices.java:1325`, `ipc/RpcServer.java:279`) → `new ByteBufferListOutputStream(allocator)` takes one buffer at
   once and one more each time the current one is full (`io/ByteBufferListOutputStream.java:51-64`, `:86-92`;
   `hbase-client/.../ipc/CellBlockBuilder.java:214-229`). `allocateOneBuffer` returns a pooled **direct** 66,560-byte
   buffer (`DEFAULT_BUFFER_SIZE` = 65 × 1024, `io/ByteBuffAllocator.java:121`) while the pool has one, else a **new heap
   `ByteBuffer.allocate(66,560)`** (`:284-298`). Pool size: 30 handlers (`HConstants.java:1154`) × ⌊2 MiB / 66,560⌋ = 31
   × 2 = **1,860 buffers** (`io/ByteBuffAllocator.java:182-185`, created lazily at `:376-399`; stage 4 saw "max capacity :
   1860"). The response header goes into the last cell-block buffer when it fits (`ipc/ServerCall.java:421-452`), else a
   small heap buffer. The response = `BufferChain` of [header slice, cell-block buffers] (`:331-346`).
4. **Written, not sent.** `NettyServerCall.sendResponseIfReady` (nulls the request param) → `doRespond` →
   `channel.writeAndFlush(resp)` from the handler thread (`ipc/NettyServerCall.java:54-58`,
   `ipc/NettyServerRpcConnection.java:117-120`, `NettyFutureUtils.java:97-98`). The writability handler passes it on
   (fatal threshold 0 → `handleFatalThreshold` returns false at once, `NettyRpcServerChannelWritabilityHandler.java:64-77`,
   `:87-91`); the encoder wraps the buffers without copying and registers `resp.done()` on the write future
   (`ipc/NettyRpcServerResponseEncoder.java:43-53`). In the epoll channel, `filterOutboundMessage` copies a buffer that is
   not all-direct into a new pooled direct buffer of `readableBytes` (Netty `AbstractEpollStreamChannel`,
   `UnixChannelUtil.isBufferCopyNeededForWrite`, `AbstractEpollChannel.newDirectBuffer`); the composite wrapper is released,
   but the HBase buffers stay referenced by the call until `resp.done()` (`ipc/ServerCall.java:160-170`). When the
   client's receive window is zero and the kernel send buffer is full, the entry stays in the channel's
   `ChannelOutboundBuffer` and every later response is appended behind it.
5. **Retention per held response.** Past the pool: one heap `byte[66,560]` per small response (16 per 1 MiB response),
   plus the call object graph (`NettyServerCall`, request header, `BufferChain`, `ByteBufferListOutputStream`, Netty
   `Entry`, promise, listener; ≈ 1–2.5 kB, measured in R0), plus Netty's direct copy (160 B element for a small response;
   1.25 MiB run for a 1 MiB response). Within the pool: the pooled direct buffer(s), no Netty copy. Netty's own counter
   (`totalPendingWriteBytes`, read by the shipped-off fatal check and the JMX gauges) charges readable bytes + 96 per entry
   (≈ 253 B for a small response).
6. **No other release.** No `IdleStateHandler`, `ReadTimeoutHandler` or `WriteTimeoutHandler` in `ipc/` (grep); TCP
   keep-alive and zero-window probes are answered by the client's kernel, so the connection stays up indefinitely. The
   only releases: a completed write, the channel closing (attacker closes → all pending promises fail → `resp.done()`), the
   fatal threshold (off), or the process dying.
7. **Failure path.** Heap: the handlers allocate the 66,560-byte arrays (`ByteBuffAllocator.java:297`) and the event loop
   allocates Netty entries; any VM-raised heap OOM runs `-XX:OnOutOfMemoryError="kill -9 %p"` (`bin/hbase:894-897`) →
   process exit (a handler-caught OOM would also halt: `CallRunner.java:163-173` → `RSRpcServices.exitIfOOME`,
   `RSRpcServices.java:1642-1660`, `Runtime.halt(1)`). Direct (condition L): Netty's `incrementMemoryCounter` throws
   `OutOfDirectMemoryError` inside the event loop's write (not VM-raised: no kill); the write's promise fails, the encoder
   listener frees the HBase buffers, `NettyFutureUtils.loggingWhenError` logs WARN "IO operation failed" with the cause
   (`NettyFutureUtils.java:63-75`); the RS stays up. New reads or writes on event loops whose arena has no free chunk fail
   the same way (the ruling-1 question).

Direction: no control applies to the held responses at defaults (the per-channel watermarks and fatal threshold exist but
ship 0; the call-queue bounds are request-side and released before the response). By the protocol's definition this is
**unprotected configuration** (a control that ships disabled — labelled, not a bypass) with an accumulation shape; README
prefix **U**. The isolated variable is **n, the number of responses held on one non-reading connection**, at a fixed
per-response size (one ≈ 130-byte cell in S; one 1 MiB cell in L).

### 2.2 Protection map

| Domain | Allocation and owner; release | Local contract | Scope and multiplicity | Aggregate coverage | Lifetime | Budget |
|---|---|---|---|---|---|---|
| **D1 held responses, heap part** — `ByteBuffAllocator` heap buffers (`byte[66,560]`) + call graph, referenced from the encoder's write listener / `ChannelOutboundBuffer` entry | handler (`ByteBuffAllocator.java:297`, `ServerCall.java:307-346`); released by `resp.done()` on write completion or failure (`NettyRpcServerResponseEncoder.java:48-49`, `ServerCall.java:160-170`) or channel close | **none at defaults**: high/low watermark 0 = off, fatal 0 = off (`NettyRpcServer.java:106/117/129/223-227/262`) | per channel; responses per channel unbounded; channels unbounded | none (HBASE-20303's global limit never built) | until the client reads or closes | heap |
| **D2 held responses, pooled part** — the 1,860 pooled direct buffers | `ByteBuffAllocator.getBuffer` (`:376-399`, `allocateDirect`); returned to the pool on `done()` | **pool cap 1,860 buffers (≈ 118 MiB)**: a retention cap, not a cap on responses — past it allocation falls back to heap (D1) | per RS | JDK direct counter (`MaxDirectMemorySize`) | as D1 | direct (JDK counter) |
| **D3 Netty direct copies** — pooled direct buffer per copied response in the event loop's arena | `AbstractEpollChannel.newDirectBuffer` (event loop); freed on write completion/failure; chunks stay in the arena (OC-462) | **Netty counter limit = JVM max direct memory** (`PlatformDependent`; no `…netty.maxDirectMemory` set) — hard, throws `OutOfDirectMemoryError` | per event loop arena (80 arenas max at 40 cores, `2 × cores` event loops by default, `hbase.netty.worker.count` = 0) | the Netty counter is process-wide (all Netty allocations) | as D1 | direct (Netty counter) |
| **D4 request intake** — call queue | `ServerRpcConnection.java:581-590` (bytes, 1 GiB), `RpcExecutor` queue length (100 per queue) | bounds calls **waiting** for a handler; charge returned before the response (`CallRunner.java:145-151`) | per RS | does not cover D1–D3 | transient | — |
| **D5 kernel socket buffers** | server send buffer + client receive buffer (`net.ipv4.tcp_wmem`/`tcp_rmem`; record) | kernel autotuning, ≤ ≈ 4 MiB send side (stage 4: Send-Q 3.9 MB) | per connection | outside the JVM | while the client does not read | not the JVM (k₀ ≈ 27,000 small responses absorbed and **released**) |
| **D6 OOM handling** | `OnOutOfMemoryError` kill (`bin/hbase:894-897`), `RSRpcServices.exitIfOOME` halt; Netty `OutOfDirectMemoryError` → failed write, WARN | not controls: act after an OOM | — | — | — | — |

Leads used, re-read here: stage 4 orders 49/50 (§1.3); triage source checks. Every row was re-read at the pinned source.
**Copies counted** (Hadoop wave lesson): per held small response past the pool — (a) the heap `byte[66,560]`, (b) the call
graph, (c) Netty's 160 B direct copy; the composite wrapper is released at copy time (not counted); the request frame
buffer is released by `call.cleanup()` before the response (`CallRunner.java:156`, not counted); kernel copies (D5) leave
the JVM. Per 1 MiB response: 16 heap buffers + graph + a 1.25 MiB direct run. Within the pool: the pooled buffer(s) +
graph, no Netty copy.

### 2.3 Configuration and budget audit

- **Build:** `/mydata/jingsong-s4-hbase/hbase-2.6.7` copied once per case to `/mydata/jingsong-oom-hbase/U5/hbase-2.6.7`
  (never edit the base copy); no patch in any arm (the intervention is a configuration change). OS Ubuntu 22.04,
  kernel `5.15.0-203-generic`, 125 GiB RAM; record `swapon --show`, the daemon's cgroup and `memory.max`, and
  `sysctl net.ipv4.tcp_rmem net.ipv4.tcp_wmem net.core.rmem_max net.core.wmem_max`.
- **JDK and GC:** OpenJDK `1.8.0_514` (`JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64`). `bin/hbase` sets
  `HBASE_OPTS=-XX:+UseConcMarkSweepGC` **only if `HBASE_OPTS` is empty** (`bin/hbase:160-171`): leave `HBASE_OPTS`
  unset and put every instrumentation flag in `SERVER_GC_OPTS` / `HBASE_REGIONSERVER_OPTS` (appended later,
  `bin/hbase:434-435`, `:639-643`) so the shipped CMS default stays. Resolved on a same-class node (session node, JDK
  1.8.0_514, `-XX:+PrintFlagsFinal`): no `-Xmx` → `MaxHeapSize` 32,210,157,568 B = **30.0 GiB** (¼ RAM capped for
  compressed oops), `MaxNewSize` 2,442,723,328; at `-Xmx2g`: `MaxNewSize` 715,784,192, `SurvivorRatio` 8 (one survivor
  ≈ 68 MiB); `ParallelGCThreads` 28; `UseGCOverheadLimit` true. Record `jcmd <pid> VM.flags` on the test node.
- **Capacity constraints (all at shipped defaults in every test and control arm; V6):** `hbase.server.netty.writable.watermark.low`
  = 0, `.high` = 0, `.fatal` = 0 (not in `hbase-default.xml`); `hbase.netty.rpcserver.allocator` unset → pooled;
  `hbase.server.allocator.pool.enabled` = true, `.buffer.size` = 66,560, `.max.buffer.count` unset → 1,860,
  `.minimal.allocate.size` unset → 11,093; `hbase.regionserver.handler.count` = 30; `hbase.ipc.server.max.callqueue.size`
  = 1 GiB; `hbase.ipc.server.max.callqueue.length` unset → 10 per handler; `hbase.ipc.server.callqueue.handler.factor`
  0.1, `.read.ratio` 0, call queue type `fifo`; `hbase.ipc.max.request.size` 256 MiB; `hbase.netty.worker.count` 0;
  `hbase.netty.nativetransport` true; `hbase.server.netty.tls.enabled` false; `hbase.table.max.rowsize` 1 GiB;
  `hbase.server.scanner.max.result.size` 100 MiB (not used: Gets); `-Dorg.apache.hbase.thirdparty.io.netty.maxDirectMemory`
  unset. Record the RS's `/conf` page for each arm.
- **Bring-up settings (environment, not capacity):** as node-requirements.md "Default deployment": `hbase.cluster.distributed=true`,
  `hbase.rootdir=file:///mydata/jingsong-oom-hbase/U5/<run>/root`, `hbase.tmp.dir`, `hbase.zookeeper.property.dataDir`,
  the shipped `hbase.unsafe.stream.capability.enforce=false`; `HBASE_CONF_DIR`, `HBASE_LOG_DIR`, `HBASE_PID_DIR` under the
  run folder; ZooKeeper, HMaster and one RegionServer started with `hbase-daemon.sh` (environment.md §4).
- **Data state (workload, not a constraint):** table `oc181` (family `f`, all table defaults), row `row-000000` = one cell
  `f:q` with a 100-byte value (condition S) and row `big-000000` = one cell `f:q` with a 1,048,576-byte value (condition
  L), flushed; table `oc181v` (family `f`), row `v-0` with a 100-byte value, flushed (the control client's data).
- **Instrumentation flags (no effect before the failure):** `SERVER_GC_OPTS="-Xloggc:<run>/rs-gc.log -XX:+PrintGCDetails
  -XX:+PrintGCDateStamps -XX:+PrintGCApplicationStoppedTime"`; `HBASE_REGIONSERVER_OPTS="-XX:NativeMemoryTracking=summary"`;
  in the D-oom diagnostic run and the T-2G runs also `-XX:+HeapDumpOnOutOfMemoryError -XX:HeapDumpPath=<run>/` (the JVM
  writes the dump before it runs `OnOutOfMemoryError`; ≈ 2 GB, analysed then deleted). Not at 30 GiB.
- **Budget (V7): the RegionServer heap**, set per arm with `HBASE_HEAPSIZE` in the shell that starts the RS only
  (`bin/hbase:184-186` → `-Xmx`), labelled *explicit deployment budget*:
  - **2 GiB** — the standing rule's ideal; main condition for V1–V5 (and condition L).
  - **4, 8, 16 GiB** — upward search (optional, 1 run each, §2.8).
  - **Shipped default** — `HBASE_HEAPSIZE` unset (no `-Xmx`), resolves to ≈ 30.0 GiB (record `MaxHeapSize`); the largest
    budget.
  - **Direct memory:** `HBASE_OFFHEAPSIZE` unset → `MaxDirectMemorySize` 0 → JVM max direct = `Runtime.maxMemory()`
    (heap minus one survivor ≈ 1,980 MiB at 2 GiB, ≈ 29.8 GiB at the default); Netty's limit equals it (§1.1). Both are
    the shipped defaults; record `java.nio:type=BufferPool,name=direct` and Netty's `nettyDirectMemoryUsage`.
  - Container: none. ZooKeeper and HMaster (bystanders): `HBASE_HEAPSIZE=1g` each, recorded.

### 2.4 Ceiling arithmetic

- **Response size, condition S** (one cell, row `row-000000` (10 B), `f`, `q`, 100-byte value): KeyValue = 4 + 4 + key
  (2 + 10 + 1 + 1 + 1 + 8 + 1 = 24) + 100 = 132 B; cell block (KeyValueCodec, 4-byte length) 136 B; `ResponseHeader`
  (call id ≤ 3-byte varint, cell-block meta) ≈ 10 B; `GetResponse` (result with `associated_cell_count`, `stale`) ≈ 7 B;
  frame length 4 B → **readable/wire r ≈ 157 B** (R0 measures it from `sentBytes`/responses in read mode). Netty copy:
  size class 160 B. Netty counter per entry r + 96 ≈ 253 B.
- **Heap per held response past the pool, h** = 66,576 B (`byte[66,560]` + 16-byte header) + o, o ≈ 1.0–2.5 kB (graph,
  §2.1 step 5) → **h ≈ 67.5–69.5 kB** (R0 and D-oom measure it). Within the pool: o only (≈ 1–2.5 kB heap) plus 66,560 B
  of pooled direct memory.
- **Contract capacity:** none for D1 (no limit at defaults). D2 is a 118 MiB retention cap (1,860 × 66,560 = 123,801,600 B,
  JDK counter); D3's limit is the full direct limit. Rate-time bound only (request rate × time). Feasible at any heap.
- **Baseline B** (fresh RS with the three small regions, `hbase:meta` and `hbase:namespace`, live after full GC):
  60–150 MiB (measured in R0).
- **Usable fraction f** of the heap for D1 before the first VM-raised OOM under CMS (old gen + live young; the
  `GC overhead limit` can fire earlier): 0.85–0.98 (Hadoop wave: 0.96 at 2 GiB, 0.87 at 30 GiB under Parallel GC).
- **Kernel-absorbed responses k₀** (D5, written and released, not held): ≤ (server Send-Q ≈ 4 MiB + client Recv-Q, set
  small by the client) / r ≈ **≤ 27,000** (stage 4: Send-Q 3,914,132 B → ≈ 24,900); measured per run from `ss -tmi` and
  `sentBytes`.
- **Prediction of n = responses held in D1 + D2 at the first OOM, condition S:** n = 1,860 + (f·H − B − 1,860·o) / h.

  | H (heap budget) | predicted n (held) | requests sent to the endpoint ≈ n + k₀ (+ ≤ 330 queued) | N_cap (requests) | time at 2,000 req/s |
  |---|---|---|---|---|
  | **2 GiB** | **25,800 – 32,100** | 50,000 – 59,000 | 150,000 | 25–30 s to the endpoint |
  | 4 GiB | 52,000 – 63,300 | 76,000 – 90,000 | 250,000 | 40–45 s |
  | 8 GiB | 104,600 – 125,600 | 128,000 – 153,000 | 450,000 | 65–75 s |
  | 16 GiB | 209,600 – 250,300 | 233,000 – 278,000 | 800,000 | 2.0–2.3 min |
  | **default ≈ 30.0 GiB** | **393,500 – 468,600** | 417,000 – 496,000 | 1,200,000 | 3.5–4.2 min (+ full-GC time) |

  N_cap ≥ 2.4× the upper request count, so a per-response heap twice as small as predicted still reaches the endpoint.
- **Counter vs held (recorded, not the claim):** Netty's pending counter at the endpoint ≈ (n − 1,860) × 253 B + 1,860 ×
  253 B ≈ 6.5–8.1 MB at 2 GiB, 100–119 MB at 30 GiB, against ≈ 1.7–2.0 GB / 26–30 GB held: **U/K ≈ 260**. Netty direct
  copies: (n − 1,860) × 160 B ≈ 4–5 MiB at 2 GiB, 60–75 MiB at 30 GiB (chunk-quantized, 4 MiB chunks) — far below the
  direct limits, so the heap is reached first by a factor > 100.
- **Condition L** (row `big-000000`, 1,048,576-byte value): r ≈ 1,048,640 B; 16 heap buffers per response past the pool
  (h_L = 16 × 66,576 + o ≈ 1.017 MiB); the first 116 responses use 1,856 pooled buffers (no copy); each later one adds a
  1,310,720-byte Netty run, 3 per 4 MiB chunk → **4/3 MiB of Netty counter per response**.
  - Direct (Netty counter, limit D_N ≈ 1,980 MiB at 2 GiB, Netty baseline 4–40 MiB): n_dir ≈ 116 + (D_N − base)/(4/3 MiB)
    ≈ **1,550–1,620**.
  - Heap: n_heap ≈ 116 + (f·H − B − 116·o)/h_L ≈ **1,680–2,030**.
  - So the **direct limit is predicted first** (margin ≥ 60 responses, ≈ 4 %); a heap exit first is outcome row O-L2.
    Requests at 100 req/s: ≈ 16 s to n_dir (k₀ ≈ 4 responses). N_cap(L) = 6,000.

### 2.5 Workload and environment

- **Node:** one free HBase stage-4 node (`pc75`, `pc99`, `pc72`, `pc82`, `pc91`, `pc85`, `pc89`); take
  `/mydata/s4/NODE-LOCK`; single node, pseudo-distributed (separate ZooKeeper, HMaster and RegionServer JVMs via
  `hbase-daemon.sh`; environment.md §4); attacker and control client on the same node against the node's FQDN (one
  measured experiment at a time; the client JVMs use ≤ 512 MiB each, recorded). Run data under
  `/mydata/jingsong-oom-hbase/U5/<run>/`, never `/proj`. **Clean start for every run:** stop all daemons, wipe
  `root/`, `zk/`, `tmp/`, start ZooKeeper → HMaster (1 GiB) → RegionServer (arm heap), wait until `hbase:meta` is online.
  Shell: `export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64`, `hadoop` off `PATH`, `HADOOP_HOME` unset.
- **Harness** (`harness/`, compiled with `javac -cp "$(…/bin/hbase classpath)"`):
  - `Setup.java` (stock client, `ConnectionFactory`): creates `oc181` and `oc181v` (defaults), puts the rows of §2.3,
    flushes both tables, reads them back, prints the full region name of `oc181` (from `RegionLocator`) and the RS address.
  - `StallClient.java` — the attacker. A plain `java.net.Socket` with `setReceiveBufferSize(4096)` before `connect`
    (records the effective value), `TCP_NODELAY`, a `BufferedOutputStream(64 KiB)`; frames built with the stock client's
    own code: preamble `HBas` 0 80; `ConnectionHeader{user_info{effective_user="attacker"}, service_name="ClientService",
    cell_block_codec_class="org.apache.hadoop.hbase.codec.KeyValueCodec", version_info=ProtobufUtil.getVersionInfo()}`
    with a 4-byte length; call i: `IPCUtil.write(out, RequestHeader{call_id=i, method_name="Get", request_param=true}
    (no timeout, no priority), RequestConverter.buildGetRequest(regionName, new Get(row)), null)` (≈ 100 B; the tool prints
    the exact size). Options: `--row row-000000|big-000000`, `--rate R` (requests/s, paced in 10 ms slices), `--n N`
    (= N_cap), `--mode noread|read`, `--pause-at n1,n2,…` with `--pause-s S` (diagnostic checkpoints), `--hold S` after
    the last frame or after the RS dies (connection reset), then close. In `noread` mode the program **never reads** the
    socket. In `read` mode a reader thread reads each response (4-byte length + body), counts them, decodes the first
    (`ResponseHeader` without exception, `cell_block_meta.length` = 136 for S / ≈ 1,048,604 for L, one cell) and discards
    the rest. Logs epoch ms and the cumulative count every 1,000 frames (every 100 in L) and at errors (`EPIPE`/reset =
    RS gone).
  - `ControlProbe.java` — the other user (ruling 1), `HADOOP_USER_NAME=victim`, stock client, client-side settings for the
    probe only (`hbase.rpc.timeout=5000`, `hbase.client.operation.timeout=10000`, `hbase.client.retries.number=2`,
    recorded as probe settings): **warm** — one long-lived `Connection`, a Get of `oc181v`/`v-0` every 200 ms; **cold** —
    every 10 s a new `Connection` (new channel, normally a new event loop), one Get, close. Logs epoch ms, kind, latency,
    outcome (OK, timeout, exception class). Starts 60 s before the attacker; runs until the end of the run.
  - `sampler.sh` — the instruments of §2.6 into `<run>/samples/`, plus `analyze.py` (per-window probe success, GC STW
    share per 60 s from `rs-gc.log`, n from the histograms, k₀ from Send-Q).
- **Sequence per run:** clean start → `Setup` → `sampler.sh` start → `ControlProbe` start → 60 s baseline →
  `StallClient` → endpoint or N_cap → hold (§2.7) → attacker closes → 120 s recovery window if the RS is up → post-run
  diagnostics → stop everything; copy small logs to `logs/<run>/`.
- **R0 — reachability and calibration** (1 run, 2 GiB, diagnostic, condition S): (a) `--mode read --n 2,000 --rate 2000`:
  2,000/2,000 responses, first decodes to one 100-byte-value cell, r recorded (±2 % of 157 B); the max sustainable rate
  without `CallQueueTooBigException` (`exceptions.callQueueTooBig` Δ = 0) checked at 2,000/s; (b) `--mode noread --n 40,000
  --rate 2000 --hold 120`: 60 s after the last frame `jcmd <pid> GC.class_histogram` (forces a full GC): live `[B` rise ≈
  (n − 1,860) × 66,576 B, live `NettyServerCall` ≈ n, `ByteBuffAllocatorUsedBufferCount` = 1,860; n = 40,000 − k₀ − queued
  from Send-Q / r (n must stay below the 2 GiB endpoint: if k₀ < 12,000, use `--n 35,000`); this measures h, o, k₀ and B;
  (c) after the attacker closes, a second histogram: back to B ± 10 MiB (release on close). **If (b) shows a heap rise
  < 10 % of (n − 1,860) × 66,560 B, stop: O5.**
- **D-oom — near-failure evidence** (1 run, 2 GiB, diagnostic, S): as T-2G but `--pause-at 10000,20000 --pause-s 40`:
  at each pause `jcmd GC.class_histogram` (h at two points on a busy server), then on to the endpoint with
  `HeapDumpOnOutOfMemoryError`; the dump's class histogram and thread stack traces (`harness/hprof.py`, a small HPROF
  reader: `STRING`, `LOAD CLASS`, `STACK FRAME`, `STACK TRACE`, `CLASS DUMP`, `INSTANCE DUMP`, `PRIMITIVE ARRAY DUMP` with
  length) give the holder share and the thread whose top frames are in the allocation. Not a V1 run.

### 2.6 Instruments

| What | How | Interval | Independent of K? |
|---|---|---|---|
| **U, heap** | `rs-gc.log` (heap after each GC, CMS old-gen occupancy after each full/remark, STW); `jstat -gc <pid> 1000` | each GC / 1 s | yes |
| **U, holder** | `jmap -histo <pid>` (no `:live`, no forced GC): `[B` count and bytes, `NettyServerCall`, `ChannelOutboundBuffer$Entry`, `PooledUnsafeDirectByteBuf`, `HeapByteBuffer` counts; the last one before the exit is the near-failure histogram (V5). R0/D-oom: `jcmd GC.class_histogram` at checkpoints and the HPROF at the OOM | 15 s at ≤ 4 GiB, 60 s above | yes |
| **U, direct** | NMT `jcmd <pid> VM.native_memory summary` (`Internal` = JDK + Netty direct on JDK 8); JMX `java.nio:type=BufferPool,name=direct` `MemoryUsed`/`Count` (JDK counter: HBase pool); IPC `nettyDirectMemoryUsage` (Netty counter) | 10 s / 1 s / 1 s | yes |
| **U, process** | `/proc/<pid>/status` `VmRSS` | 1 s | yes |
| **K, counters** | RS JMX (`http://<fqdn>:16030/jmx`): `sub=IPC` `nettyTotalPendingOutboundBytes`, `nettyMaxPendingOutboundBytes` (10 s refresh), `numOpenConnections`, `queueSize`, `numCallsInGeneralQueue`, `exceptions.callQueueTooBig`, `sentBytes`, `receivedBytes`; `sub=Server` `ByteBuffAllocatorUsedBufferCount`, `…HeapAllocationBytes`, `…PoolAllocationBytes`; `java.lang:type=Memory` | 1 s | it is K |
| **Kernel buffers (D5)** | `ss -tmni '( sport = :16020 or dport = :16020 )'`: server Send-Q and client Recv-Q of the attacker's connection | 5 s | yes |
| **Endpoint** | RS `.out`: `java.lang.OutOfMemoryError: …` and `-XX:OnOutOfMemoryError="kill -9 %p"` / `Executing /bin/sh -c "kill -9 <pid>"`; RS `.log`: first `OutOfMemoryError` / `OutOfDirectMemoryError` / "IO operation failed" WARN with thread name and stack, "Run out of memory; RSRpcServices will abort itself immediately"; process alive or exit (`wait` status / absent PID, time); `dmesg -T` (no kernel OOM-kill expected); HMaster log (RS expired) | after the run | — |
| **Service** | `ControlProbe` log: warm and cold success rate and latency p50/p99 per 10 s window; GC STW share per 60 s window from `rs-gc.log` | 200 ms / 10 s | — |
| **Attacker** | frames sent (cumulative, epoch ms), pauses, hold, close, write errors | per 1,000 (S) / 100 (L) | — |

Clocks: all on one node; the sampler writes epoch ms (HBase logs print UTC, shells local time).

### 2.7 Predicted response, outcome rows and stopping budget

**Prediction (before any reading), condition S, H = 2 GiB.** In R0(b) the live heap rises by h = 67.5–69.5 kB per held
response past the first 1,860, `[B` by 66,576 B each; `ByteBuffAllocatorUsedBufferCount` reaches 1,860 and stays there;
release on close (c). In each T-2G run: `receivedBytes` climbs ≈ 200 kB/s, `sentBytes` stops at ≈ k₀ × 157 B (≤ 4.3 MB),
`numOpenConnections` +1 (attacker) and the server never closes it; `nettyTotalPendingOutboundBytes` grows ≈ 253 B per held
response (≈ 0.5 MB/s) while the heap after GC grows ≈ 68 kB per held response (≈ 130 MB/s at 2,000 req/s once the kernel
buffers are full); `exceptions.callQueueTooBig` Δ = 0. At **n ∈ [25,800, 32,100] held responses** (≈ 50–59 k requests,
25–40 s after the first frame plus GC time) the RS `.out` shows `java.lang.OutOfMemoryError: Java heap space` (or `GC
overhead limit exceeded`) and `Executing /bin/sh -c "kill -9 <pid>"`; the RS process is gone within 1 s of that line; the
dump (T-2G, D-oom) has n ± 1 % `NettyServerCall` and (n − 1,860) ± 1 % `byte[66,560]`, together ≥ 85 % of the used heap,
and the OOM thread is an `RpcServer.default.FPBQ.Fifo.handler=…` thread in `ByteBuffAllocator.allocateOnHeap` (or the
event loop). The warm control probe succeeds ≥ 99 % until the last ≈ 10 s before the exit (CMS full GCs), then fails
(connection refused) for the rest of the run; the HMaster logs the RS as expired after the ZooKeeper session timeout. The
same at every larger budget with n per §2.4; at the default heap the approach includes minutes of CMS full-GC thrash
(serial full GC over tens of GB) before the OOM.

**Condition L, H = 2 GiB.** At n ≈ 1,550–1,620 the RS log shows WARN "IO operation failed" with
`org.apache.hbase.thirdparty.io.netty.util.internal.OutOfDirectMemoryError: failed to allocate 4194304 byte(s) of direct
memory (used: …, max: ≈ 2,076,000,000)` in an `RS-EventLoopGroup-…` thread; no VM-raised OOM, the RS process stays up;
each later attacker response fails the same way and its heap is freed (heap after GC flat at ≈ B + 1.45 GiB); the held set
stays. The **cold** probe's new connections fail (their event loops need a new chunk: `OutOfDirectMemoryError` on read or
write) ≥ 90 % over the 300 s hold; the **warm** probe — whose arena already holds a chunk with free pages — is predicted to
keep working (uncertain; it decides the ruling-1 label). After the attacker closes: heap back to B, Netty direct stays
near the limit in the attacker's arena (OC-462, recorded only) or falls if Netty frees the empty chunks.

| # | Observation | Reading |
|---|---|---|
| O1 | S: VM-raised heap OOM → kill -9 → RS exit; n in range; near-failure histogram/dump shows D1 ≥ 85 % of used heap | **mechanism confirmed; endpoint Java heap OOM with process exit** → with V1–V7: `verified-OOM · deployment` → true positive |
| O2 | S: handler-caught OOM → `exitIfOOME` → `halt(1)` (log "Run out of memory; RSRpcServices will abort itself immediately") | same as O1 (process exit, other path); record which |
| O3 | S: sustained CMS full-GC thrash (≥ 90 % STW over ≥ 60 s) up to N_cap without an OOM event | `verified-gap · service-loss` → retry (larger N_cap, or a second connection) |
| O4 | S: a direct OOM (Netty or JDK counter) before the heap | contradicts §2.4 (copies ≫ predicted): record the counters; judge as condition L |
| O5 | no retention: heap rise per held response ≪ 66,560 B (R0 b), or the server closes / stops reading the attacker's connection | mechanism refuted at defaults → false positive if the load was reached |
| O6 | n outside the predicted range but holder confirmed (e.g. o larger, f smaller, k₀ different) | O1 with the arithmetic corrected (record r, h, o, B, k₀, f) |
| O7 | intake throttled (`callQueueTooBig` > 1 % of requests, or the RS stops reading) before the endpoint | invalid load: lower `--rate` to the R0 sustainable rate and rerun (once) |
| O-L1 | L: `OutOfDirectMemoryError`, RS up, cold probe ≥ 90 % fail over ≥ 60 s, warm probe ≥ 90 % fail too | **"direct OOM, daemon up but unavailable to other users"** (ruling 1 met) |
| O-L1c | L: as O-L1 but the warm probe keeps ≥ 90 % success | **"direct OOM, daemon up, new connections refused"** — counts only on the owner's answer to Q3 (§2.9) |
| O-L2 | L: heap exit first (n in 1,680–2,030) | heap endpoint for L as well (same as O1) |
| O-L3 | L: direct OOM but both probes ≥ 90 % success | direct OOM with no harm to others → does **not** count (ruling 1); condition L negative; S unaffected |

**Stopping budget.** Per run: N_cap frames (§2.4; L 6,000), then the endpoint or 10 min after the last frame (30 min at
the default heap), whichever first; then a 300 s hold (only if the RS is up) and the 120 s recovery window. Whole stage 2:
≤ 32 runs, ≤ 10 h of node time. No escalation after an OOM beyond the listed budgets; the default heap is the largest. After
every run: no HBase or ZooKeeper JVM, no listener on 2181, 16000–16030, attacker and probe stopped; heap dumps analysed then
deleted (keep size, sha256 prefix, findings).

### 2.8 Arms, controls and intervention

All on one node, same build, same flags, clean start, same data, control probe running in every arm. k₁ = n at the
endpoint of the first T-2G run (from its dump), recorded before the controls start.

| Arm | Runs | Configuration | Load | Prediction |
|---|---|---|---|---|
| **R0** calibration (diagnostic) | 1 | defaults, 2 GiB | §2.5 | r, h, o, k₀, B measured; release on close |
| **D-oom** near-failure evidence (diagnostic) | 1 | defaults, 2 GiB, heap dump on OOM | S `noread`, 2,000/s, N_cap 150,000, pauses at 10 k / 20 k | O1; dump: D1 ≥ 85 % of used heap; OOM thread named |
| **T-2G** test, condition S | **3** | defaults, H = 2 GiB, heap dump on OOM | S `noread`, 2,000/s, N_cap 150,000, hold 300 s if up | O1 in 3/3, n ∈ [25,800, 32,100] |
| **T-def** test at the shipped heap | **3** | defaults, `HBASE_HEAPSIZE` unset (≈ 30.0 GiB) | S `noread`, 2,000/s, N_cap 1,200,000 | O1 in 3/3, n ∈ [393,500, 468,600]; the largest budget that reaches the endpoint |
| T-4G, T-8G, T-16G upward search (optional) | 1 each | defaults | S `noread`, N_cap per §2.4 | O1, n per §2.4 (skip if node time is short and T-def is 3/3) |
| **CB** matched reading client (V2) | **3** | defaults, 2 GiB | S `read`, 2,000/s, N = 150,000 (same frames, same pacing), then close | no OOM; 150,000/150,000 responses; heap after GC ≤ B + 50 MiB at the end; `nettyMaxPendingOutboundBytes` < 1 MB; pool used count < 100 at the end; probe ≥ 99 % |
| **CA** below the endpoint, release on close (supporting) | 1 | defaults, 2 GiB | S `noread`, N = ⌊0.7 k₁⌋ + k₀, hold 300 s, close | no OOM; heap after GC = B + (0.7 k₁ − 1,860) × h ± 5 %, flat over the hold (< 1 MiB/min); after close back to B ± 10 MiB; Netty direct after close recorded (OC-462 reading) |
| **I1** intervention: backpressure on (V4) | **3** | 2 GiB; `hbase.server.netty.writable.watermark.low=524288`, `.high=1048576` (fatal 0) — the HBASE-27947 controls switched on | as T-2G | no OOM; the RS turns autoRead off on the attacker's channel at ≈ 1 MiB counted (≈ 4,100 responses) + ≤ one read batch (≤ 650 requests) + ≤ 330 queued/in-handler → held ≤ ≈ 5,100 responses, heap ≤ B + 230 MiB, flat; the attacker's sends block (TCP) after ≈ 5 k + k₀ frames; `numOpenConnections` unchanged (no close); probe ≥ 99 % |
| **I1-CB** throughput under the intervention | 1 | as I1 | as CB | 150,000/150,000 responses: backpressure does not stop a reading client's useful work |
| I2 the opt-in control at a larger value (optional, recorded) | 1 | 2 GiB; `.low=33554432`, `.high=67108864` | as T-2G | O1 still: 64 MiB counted ≈ 265,000 small responses ≈ 17 GiB held ≫ 2 GiB (Netty's counter charges ≈ 253 B per 68 kB held; OC-183's undercount, skipped as a non-default threshold, shown here as an intervention limit only, not a claim) |
| **T-L** test, condition L (secondary) | 3 | defaults, 2 GiB | L `noread`, 100/s, N_cap 6,000, hold 300 s | O-L1 / O-L1c (direct first, n ≈ 1,550–1,620) or O-L2 |
| **CB-L** matched reading client, L | 3 | defaults, 2 GiB | L `read`, 100/s, N = 6,000 | no OOM; 6,000/6,000; Netty direct back near baseline at the end (pooled arena may keep chunks: recorded) |
| **I1-L** intervention, L | 3 | as I1 | as T-L | no OOM; held ≤ ≈ 10 responses (≈ 1 MiB counted per response); probes ≥ 99 % |

Conditions S and L get separate status rows; the case verdict rests on condition S (V1–V7). Condition L is run after S's
required arms (T-2G, T-def, CB, I1) and only if node time remains; its result is filed even if negative (O-L3).

### 2.9 Node time, second node, owner questions

- **Node time (stage 2):** one 2 GiB run ≈ 8–10 min (clean start ≈ 2 min, setup 1 min, baseline 1 min, attack < 1 min,
  hold ≤ 5 min, teardown); one default-heap run ≈ 20–45 min (minutes of CMS full GCs over ≈ 28 GB live before the OOM).
  Condition S required arms (R0, D-oom, T-2G × 3, CB × 3, CA, I1 × 3, I1-CB = 13 runs at 2 GiB ≈ 2–2.5 h; T-def × 3 ≈
  1–2.3 h) ≈ **3–5 h**; optional search and I2 ≈ 0.7–1 h; condition L (9 runs) ≈ 1.2–1.5 h. **Total ≈ 6–9 h** of node
  time (wave plan: 6–10 h).
- **Second node:** **no** — attacker, probe and daemons fit one 125 GiB node (RS ≤ 30 GiB, clients ≤ 1 GiB).
- **Owner questions** (the design above takes the recommended variant of each):
  - **Q1 prior art.** The opt-in per-channel fix (HBASE-27947) is in 2.6.7 but ships 0; HBASE-20303 (exact) is open. The
    playbook counts an opt-in fix as a fix in stage 3-a. *Recommendation:* not a positive control — the default deployment
    has no bound; stage 3-a labels it (e.g. `known-open (exact: HBASE-20303)` with the opt-in mitigation noted).
  - **Q2 harness.** The wave plan says "stock client with reads stopped"; a stock client that stops reading also stops
    sending (stage 4's SIGSTOP pinned only ≈ 250 responses). The design builds the frames with the stock client's own code
    (`IPCUtil.write`, `RequestConverter`, `ProtobufUtil.getVersionInfo`) over a plain socket that never reads.
    *Recommendation:* accept; client type malicious.
  - **Q3 ruling 1, condition L.** If only new connections lose service (cold probe) while an established connection keeps
    working (warm probe), does "direct OOM, daemon up" count as "other users' service affected"? *Recommendation:* count
    it with the distinct label "direct OOM, daemon up, new connections refused" only if ≥ 90 % of cold probes fail over
    ≥ 60 s; condition L is secondary and does not decide the case verdict.

`sha256 of §1–§2 at freeze: 3f9f6ece5a6fab58cd1c4704f25573ce7ddcd71bf6646b1df0704a061472606f` · computed over the lines from `## 1. Candidate` through the line before this one (`awk '/^## 1\. Candidate/{f=1} /^.sha256 of §1–§2 at freeze/{f=0} f' <case file> | sha256sum`), frozen 2026-12-09 · amendments after the freeze: dated, with reason.

## 3. Runs (stage 2)

`pending`

## 4. Conclusion (stage 2)

`pending`

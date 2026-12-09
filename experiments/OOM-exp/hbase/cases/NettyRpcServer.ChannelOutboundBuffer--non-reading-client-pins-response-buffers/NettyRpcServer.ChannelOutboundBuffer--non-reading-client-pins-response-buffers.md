# U5 — NettyRpcServer `ChannelOutboundBuffer`: a client that pipelines Gets and never reads its socket makes the RegionServer keep every finished response (one whole 66,560-byte cell-block buffer per ≈ 157-byte response)  <!-- file: hbase/cases/NettyRpcServer.ChannelOutboundBuffer--non-reading-client-pins-response-buffers/NettyRpcServer.ChannelOutboundBuffer--non-reading-client-pins-response-buffers.md -->

| Field | Value |
|---|---|
| Case ID | `U5` = `hbase:U5` (U = unprotected-accumulation case: memory with no applicable control at defaults; README "ID prefixes"; the number is the wave-1 rank, wave1-plan.md) |
| From | `hbase:OC-181` of the HBase phase 1 OOM candidate list (triage 2026-12-08 rank 5; wave 1 approved 2026-12-09); representative of a 30-row duplicate group (§1.2) |
| Phase-1 case file | [`hbase.server.netty.writable.watermark.fatal-handleFatalThreshold-fatalThreshold--autonomous`](../../../../capacity-enforcement-exp/hbase/stage3-ai-deep-read/jingsong/cases/hbase.server.netty.writable.watermark.fatal-handleFatalThreshold-fatalThreshold--autonomous.md) (order 49); twin order 50 (`…-fatalThreshold-2--autonomous`) |
| System / pinned source | HBase 2.6.7 (`rel/2.6.7` = `8b357a8a`, source copy `~/hbase-2.6.7`), shaded Netty `hbase-shaded-netty` 4.1.14 = Netty 4.1.131.Final; built distribution `/mydata/jingsong-s4-hbase/hbase-2.6.7` on the HBase stage-4 nodes; OpenJDK `1.8.0_514` |
| Stage 1 (design) | fresh OOM agent (stage 1), 2026-12-09 |
| Stage 2 (verify) | fresh OOM agent (stage 2), 2026-12-09, `pc89` (22:01–01:51 MST): 29 runs plus a harness check, ≈ 3.8 h of node time; amendments A1–A4 in [`amendments.md`](amendments.md), each before the readings it affects |
| Verdict | **true positive** — `verified-OOM · deployment` (Java heap OOM → shipped `kill -9` → RegionServer exit, 3/3 at 2 GiB and 3/3 at the 30 GiB default heap; condition L recorded for the owner) |
| Client type | malicious — one hand-framed RPC connection (stock client protobuf builders over a plain socket) that pipelines thousands of Gets and deliberately never reads its socket (owner rule 2026-12-08). A careless form (a stock async client whose process stalls) pins only its in-flight calls (stage 4: ≈ 250 responses), noted, not relied on. *Checked 2026-12-09 (stage 2): the trigger ran as this row says (`harness/StallClient.java`, `noread`); unchanged.* |

## Summary

- **Conclusion (stage 2):** **true positive** (`verified-OOM · deployment`). One TCP connection from a hand-framed client
  (stock HBase protobuf builders over a plain socket, user name of its choice under the default `simple` auth) pipelines
  109-byte Gets for a 100-byte cell at 2,000/s and never reads. The RegionServer answers every one and keeps each response
  in the connection's `ChannelOutboundBuffer`, each pinning one whole 66,560-byte allocator buffer: **67.7 kB of heap per
  held response** while Netty's pending counter charges 252.5 B (§3.1). At a 2 GiB heap the RS throws `Java heap space`
  at +24 s with n ≈ 31,900 held responses (96.4–96.5 % of the heap in the holder) and the shipped
  `-XX:OnOutOfMemoryError="kill -9 %p"` ends it (**3/3**, plus D-oom); at 4, 8 and 16 GiB the same (1/1 each); at the
  **shipped 30.0 GiB default heap** after 5–6 min, n ≈ 462,000–469,000, with ≈ 70 s of back-to-back CMS full GCs first
  (**3/3**). The region is unavailable to every client afterwards. A reading client with the same frames (CB 3/3) and
  the shipped-but-off watermarks switched on (I1 3/3) never reach it; I2 shows the watermarks at 32/64 MiB do nothing
  (≈ 253 B counted per 67.7 kB held). Condition L (1 MiB Gets): Netty `OutOfDirectMemoryError` with the RS up, an
  established connection served 100 %, 20 % of new connections reset: recorded for the owner (Q3), not part of the verdict.
- **Result:** a client that never reads its socket kills the RegionServer with a Java heap OOM (process exit) in 3/3 runs
  at a 2 GiB heap (≈ 31,900 held responses, 24 s) and 3/3 at the shipped 30 GiB default heap (≈ 465,000, 5–6 min).
- **Root cause:** unprotected configuration with an accumulation shape (backlog for a slow consumer): the per-channel
  watermarks of HBASE-27947 ship as 0 (off), nothing aggregates across channels, and the allocator's
  whole-buffer-per-response rule multiplies held memory ≈ 270 times over Netty's counter. Known open as HBASE-20303.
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

Stage 2 ran on **2026-12-09** (EST; `pc89`'s clock, MST, shows 2026-12-08 22:00 to 2026-12-09 01:55) on `pc89` by a fresh
OOM-agent session working as Jingsong. The freeze was checked first (sha256 of §1–§2 = `3f9f6ece…606f`, the stated hash);
the node lock `/mydata/s4/NODE-LOCK` was taken at 22:01 MST (owner line `jingsong-hbase-oom U5 NettyRpcServer.ChannelOutboundBuffer--non-reading-client-pins-response-buffers …`)
after checking that no java process and no listener on 2181/16000–16030 was up. One harness check (`hc1`, readings
discarded) preceded R0. The batch ran unattended from 22:15 MST (`harness/batch.sh harness/spec.txt`): **29 runs**
plus the check, ≈ 3.8 h of node time (lock 22:01, last run ended 01:50 MST) (budget ≤ 32 runs, ≤ 10 h). Amendments after the freeze: **A1–A4** in
[`amendments.md`](amendments.md), each written before the readings it affects; k₁ = 31,912 was fixed after T-2G-2 (A4).

**Harness** ([`harness/`](harness/); node copy `/mydata/jingsong-oom-hbase/U5/harness/`): `StallClient.java` (the
attacker of §2.5, in package `o.a.h.h.ipc` to call the stock `IPCUtil.write`; preamble `HBas` 0 80, `ConnectionHeader`
with user `attacker`, `KeyValueCodec` and `ProtobufUtil.getVersionInfo()`; 109-byte Get frames from
`RequestConverter.buildGetRequest`; `noread`/`read`; `SO_RCVBUF` 4,096), `ControlProbe.java` (`HADOOP_USER_NAME=victim`,
warm every 200 ms + cold every 10 s), `Setup.java` (tables and rows of §2.3), `run.sh` (one run: clean start of ZooKeeper
1 GiB → HMaster 1 GiB → RegionServer at the arm heap with `hbase-daemon.sh`, data setup, RS `/conf` keys, `VM.flags`,
sampler, probe, 60 s baseline with a forced histogram, attacker, the stopping budget of A2, 120 s window, teardown, endpoint
extraction, dump analysis then deletion), `sampler.py` (the design's `sampler.sh`: JMX/`/proc` 1 s, `ss` 5 s, NMT 10 s,
`jmap -histo` 15 s / 60 s, `jstat -gc` 1 s), `hprof.py` (the HPROF reader of §2.5), `analyze.py` / `table.py` /
`gcheap.py` (per-run summary, heap after GC over a window), `k0.py`, `batch.sh` + `spec.txt`, `excerpt.sh`. Per-run
excerpts are in [`logs/`](logs/)`<run>/` (summary, endpoint lines, histograms, dump analysis, client log head/tail);
`logs/stage2-notes.md` is the running log.

**Environment (recorded per run).** `pc89` (`pc89.cloudlab.umass.edu`; the RS registers as `pc89.cloudlab.umass.edu,16020`),
Ubuntu 22.04.2, kernel `5.15.0-203-generic`, 32 cores, 125 GiB RAM, swap partition 8 GiB (0 used; RS `VmSwap` 0 kB in
every run), RS cgroup `user.slice/…/session-*.scope` with `memory.max = max`. OpenJDK `1.8.0_514`; HBase 2.6.7 copy
`/mydata/jingsong-oom-hbase/U5/hbase-2.6.7` of the node's build, `conf/hbase-env.sh` as shipped, `hbase-site.xml` = the
bring-up settings of §2.3 only (plus the two watermark keys in the I arms). RS JVM: `-XX:+UseConcMarkSweepGC
-XX:+UseParNewGC` (bin/hbase default, `HBASE_OPTS` unset), `-XX:OnOutOfMemoryError="kill -9 %p"`; `MaxHeapSize`
2,147,483,648 (`MaxNewSize` 715,784,192) at 2 GiB and **32,210,157,568 B = 30.0 GiB** with no `HBASE_HEAPSIZE` (T-def;
`MaxNewSize` 2,006,515,712 on this node); no `MaxDirectMemorySize` (JVM and Netty direct limit = `Runtime.maxMemory()`,
Netty's reported max 2,075,918,336 B at 2 GiB). `rs-conf-keys.txt` of every run: watermark low/high/fatal unset (0),
`hbase.netty.rpcserver.allocator` unset (pooled), allocator pool keys unset (pool on, 66,560 B, 1,860 buffers: gauge
`ByteBuffAllocatorTotalBufferCount` 1,860), 30 handlers, call-queue keys unset (1 GiB, 10/handler, fifo), factor 0.1,
read ratio 0, `hbase.netty.worker.count`/`nativetransport`/`tls.enabled` unset, `hbase.table.max.rowsize` 1 GiB,
`hbase.security.authentication = simple`, authorization unset. Kernel buffers: `tcp_rmem` 4096 131072 6291456, `tcp_wmem`
4096 16384 4194304, `rmem_max`/`wmem_max` 212992; the attacker socket had `rcvbuf` 4,096 (effective 8,192 in `ss`) and the
server's send buffer autotuned to 2,626,560 B. Data: `Setup` read back one 100-byte cell (`row-000000`), one 1,048,576-byte
cell (`big-000000`) and `oc181v`/`v-0` in every run. **B** (live heap after full GC at the start of the baseline) =
**40.2–40.8 MB** at 2 GiB, 42.4 MB at the default heap.

### 3.1 Runs and readings, condition S (small Gets)

**n** = responses held on the attacker connection: live `NettyServerCall` in the dump at the OOM (2 GiB), or in a forced
histogram (`GC.class_histogram`); at 30 GiB (no dump) n ≈ Netty's pending counter / 252.5 B (the per-response charge
measured in R0) at its last refresh before the OOM, checked against the `ChannelOutboundBuffer$Entry` count of the last
`jmap -histo`. Seconds are from the attacker's first frame. **Probe**: OK / attempts (warm; cold), during the attack and
after the endpoint. **STW**: the worst 60-s window's summed pauses from `rs-gc.log`.

| Run | Arm | Heap | Load reached | Endpoint | Key readings |
|---|---|---|---|---|---|
| R0 | calibration (diagnostic) | 2 GiB | (a) 2,000 `read` at 2,000/s; (b0) 3,000 `noread` (A1); (b) **23,000** `noread` in 11.5 s, held 120 s; (c) close | none (by design) | (a) 2,000/2,000 responses, **r = 155 B** per frame (predicted 157 ± 2 %), first decodes to one cell with a 100-byte value (`cellBlockMetaLength` 136), `callQueueTooBig` Δ 0; (b0) all 3,000 responses were still in the kernel (server Send-Q 462,537 B; A1's k₀ reading saturated at the frames sent, see §3.4 note 2); (b) 60 s after the last frame: **12,597** live `NettyServerCall` (12,625 `ChannelOutboundBuffer$Entry`), live `[B` 728.1 MB (B: 17.6 MB), live total 769.5 MB (B 40.3 MB) → 10,737 heap `byte[66,560]` past the 1,860 pooled buffers = 714.8 MB of the 729.2 MB rise (98 %); **h = 67.7 kB** per held response past the pool (o = 1.1 kB; predicted 67.5–69.5 kB); **k₀ = 23,000 − 12,597 = 10,403** (server Send-Q plateau 1,617,849 B + client Recv-Q 5,031 B → 10,470; predicted ≤ 27,000); Netty pending counter 3,181,061 B = **252.5 B** per held response (predicted ≈ 253) against 57.9 kB of heap each (U/K ≈ 229); pool gauge 1,860; probe 815/815; 16/16; (c) after the close **40.5 MB** live (back to B) |
| T-2G-1 | **T-2G** | 2 GiB | 54,700 frames sent when the connection was reset (+27.4 s) | **VM-raised `OutOfMemoryError` at +24.2 s** (detector; the `.out` text was then overwritten, A4), heap dump written (2,120,554,614 B), **`kill -9`: RS exit at +28.3 s** | dump lost to the `hprof.py` defect (A4); last `jmap -histo` (+14.4 s, no GC) 18,689 `NettyServerCall`; Netty pending 6,193,021 B at its last refresh; `callQueueTooBig` Δ 0; HMaster "Processing expiration" 0.4 s after the exit; probe warm 108/110 during the attack (first failure +22.6 s, during the last CMS full GCs), then 0/38 warm, 0/12 cold (`RetriesExhaustedException` ← `FailedServerException`/connection refused); STW 7.4 s |
| D-oom | near-failure evidence (diagnostic) | 2 GiB | pauses at 10,000 and 20,000 frames (40 s each), then to the endpoint (52,680 sent) | **OOM `Java heap space` at +103.8 s, exit +106.9 s** | pause 10,000: **0** held (all within k₀), live 36.9 MB; pause 20,000: **9,602** held, live 565.2 MB → h = 67.9 kB (o = 1.3 kB); **dump at the OOM: n = 31,896** `NettyServerCall`, **30,031 `byte[66,560]` = 1,999.3 MB = 96.4 %** of the dump's 2,073.7 MB shallow heap (+ 31,9xx each of `BufferChain`, `ByteBufferListOutputStream`, `RequestHeader`, `RegionScannerImpl`, 31,144 `ChannelOutboundBuffer$Entry`, 29,287 `PooledUnsafeDirectByteBuf`); OOM thread **`RpcServer.default.FPBQ.Fifo.handler=29`**: `OutOfMemoryError.<init>` ← `HeapByteBuffer.<init>` ← `ByteBuffer.allocate` ← **`ByteBuffAllocator.allocateOnHeap(:297)`** ← `allocateOneBuffer(:292)` ← `ByteBufferListOutputStream.<init>(:53)` ← `CellBlockBuilder.buildCellBlockStream(:222)` ← `ServerCall.setResponse(:308)` ← `CallRunner.run(:160)`; probe 507/509 then 0/41; 0/12 |
| T-2G-2 | T-2G | 2 GiB | 53,140 sent at the reset | **OOM `Java heap space` at +24.2 s** (`.out`: `Dumping heap …`, `Executing /bin/sh -c "kill -9 2054551"`), **exit +27.2 s** | **dump: n = 31,912 (= k₁)**, 30,048 `byte[66,560]` = 2,000.5 MB = **96.5 %**; OOM thread handler=29 in `ByteBuffAllocator.allocateOnHeap` (same stack as D-oom; handler=27 and `RS-EventLoopGroup-1-6` were also in allocation frames); pending 5,831,938 B; `callQueueTooBig` Δ 0; probe 106/108 then 0/36; 0/12; STW 7.6 s |
| T-2G-3 | T-2G | 2 GiB | 52,220 sent at the reset | **OOM `Java heap space` at +24.2 s, exit +26.3 s** | **dump: n = 31,903**, 30,039 `byte[66,560]` = 1,999.9 MB = **96.4 %**; the OOM was thrown in a Jetty thread (`qtp899376395-166`, `ArrayTernaryTrie.<init>`: the info server answering the sampler's JMX poll), with the heap full of D1; probe 106/108 then 0/37; 0/12; STW 4.8 s |
| T-def-1 | **T-def** shipped heap | 30.0 GiB | 567,653 sent at the reset | **OOM `Java heap space` at +315.3 s, exit +317.3 s** | n ≈ **468,800** (pending 118,380,355 B, 35 s before the OOM; `jmap -histo` 16 s before: 467,382 `Entry`, 473,304 `NettyServerCall`, `[B` 31.4 GB of 32.0 GB); CMS old gen full (29,495,739 K of 29,495,744 K) with back-to-back 1.4–10.4 s full GCs over the last ≈ 70 s, 5 concurrent-mode failures; STW 72.7 s in the worst 60 s window (≥ 90 %); `callQueueTooBig` Δ 0; probe warm 1,166/1,168 during the attack (first failure +301.8 s), cold 28/30, then 0/56; 0/12; RSS 32.4 GB, swap 0 |
| T-def-2 | T-def | 30.0 GiB | 568,386 sent | **OOM `Java heap space` at +310.3 s, exit +311.3 s** | n ≈ **462,200** (pending 116,698,159 B; histo 450,532 `Entry` 60 s earlier); STW 66.6 s; 3 CMF; `callQueueTooBig` Δ 35 (of ≈ 490,000 requests, 0.007 %); probe 1,163/1,167 (first failure +230.5 s), cold 28/30, then 0/55; 0/12 |
| T-def-3 | T-def | 30.0 GiB | 553,165 sent | **OOM `Java heap space` at +361.2 s, exit +362.2 s** | n ≈ **462,100** (pending 116,682,876 B; histo 459,069 `Entry`); STW 74.4 s; 7 CMF; `callQueueTooBig` Δ 0; probe 1,163/1,168 (first failure +230.6 s), cold 29/33, then 0/55; 0/12 |
| CB-1..3 | **CB** matched reading client (V2) | 2 GiB | 150,000 frames at 2,000/s, **150,000/150,000** responses read (23,533,490 B) in 75 s, 0 exception responses | **none** 3/3 | Netty pending ≤ 653 B (max) and 0 at the end; heap after GC during the run 45.5–45.6 MB (≤ B + 50 MiB); live 38.2–38.3 MB 30 s after the close; `callQueueTooBig` Δ 0; probe 376–377/376–377 warm, 7/7 cold, 100 %; STW ≤ 0.9 s; the allocator gauge reached 513 (it counts pool buffers created, not in use: §3.4 note 4) |
| CA-1 | **CA** below the endpoint (supporting) | 2 GiB | N = ⌊0.7 k₁⌋ + k₀ = **32,741** frames in 16.4 s, held 300 s | **none** | **22,343** held (live `NettyServerCall`; = 0.70 k₁); live heap **1,429.0 MB** 60 s after the last frame and **1,430.8 MB** at the hold end (predicted B + (22,338 − 1,860) × h = 1,431–1,433 MB); heap after GC over the hold 1,429.2 → 1,431.7 MB (0.5 MB/min, flat); CMS old gen at its 1,398 MB capacity, 147 CMS cycles, STW 3.5 s, no OOM; probe **1,584/1,584** warm, 32/32 cold; after the close **41.0 MB** (B ± 10 MiB); Netty direct 243 MB after the close (§3.4 note 5) |
| I1-1..3 | **I1** backpressure on (V4; `.low` 524,288, `.high` 1,048,576) | 2 GiB | sending blocked after 44,136 / 44,161 / 44,180 frames (TCP: the server stopped reading); hold 300 s | **none** 3/3 | Netty pending max **1,048,824 / 1,053,360 / 1,048,824 B** (= the high watermark: autoRead off at ≈ 4,150 responses counted); the server read ≈ 15,800 attacker frames (`receivedBytes` Δ 1.90 MB, ≈ 0.18 MB of it the probe's calls; ≈ held + k₀) and then stopped reading; heap after GC over the hold **206.5–220.3 MB** (= B + 0.17–0.18 GB, i.e. ≈ 2,500 heap buffers past the 1,860 pooled ones: ≈ 4,400 held, matching the ≈ 4,150 counted; predicted ≤ ≈ 5,100 held, ≤ B + 230 MiB), flat apart from young-GC noise; `numOpenConnections` unchanged (no close); `callQueueTooBig` Δ 0; probe **1,764–1,765/1,764–1,765** warm, 35/35 cold; after the close 42.4–43.5 MB |
| I1-CB | throughput under I1 | 2 GiB | as CB | **none** | **150,000/150,000** responses in 75 s, 0 exceptions; pending max 453 B; heap after GC 45.5 MB; probe 377/377, 7/7 |

**Per-response slope (U vs K).** Live heap = B + (n − 1,860) × 66,576 B + n × o with o = 1.1–1.3 kB, measured at
n = 9,602 (D-oom pause), 12,597 (R0), 22,343 (CA) and at the endpoint (31,896–31,912: `byte[66,560]` = 96.4–96.5 % of
the dump's heap). Each held ≈ 155-byte response pins one whole 66,560-byte heap buffer (≈ 430 times its wire size); the
server's own counters see ≈ 109 B received per request and **252.5 B of Netty pending bytes per held response** (6 MB at
the 2 GiB OOM, 117–118 MB at the 30 GiB OOM against a full 29.5 GB old generation), and `sentBytes` stops once the kernel
buffers (k₀ ≈ 10,400 responses) are full.

### 3.2 Runs and readings, condition L (1 MiB Gets; secondary, ruling 1)

Response frame **1,048,632 B** (first decodes to one cell with a 1,048,576-byte value, `cellBlockMetaLength` 1,048,612).
Netty pending per held response 1,048,728 B (= frame + 96).

| Run | Arm | Heap | Load reached | Endpoint | Key readings |
|---|---|---|---|---|---|
| T-L-1..3 | **T-L** | 2 GiB | 6,000 frames at 100/s (60 s), hold 300 s from the endpoint, close | **Netty `OutOfDirectMemoryError` at +16.1 / +16.0 / +16.1 s, RS up** 3/3 | WARN `util.NettyFutureUtils: IO operation failed` in **`RS-EventLoopGroup-1-15`** with `OutOfDirectMemoryError: failed to allocate 4194304 byte(s) of direct memory (used: 2071987022, max: 2075918336)`; no VM-raised OOM, no exit; Netty pending **1,630,773,469–1,630,775,549 B = 1,555 held responses** (predicted n_dir 1,550–1,620), fixed for the whole hold; `nettyDirectMemoryUsage` 2,071,986,176 B (at the limit) for the whole hold; every later attacker response failed the same way and was freed (5,999 "IO operation failed" lines per run, the last ≈ 1,555 at the close); heap after GC **1,431.6–1,431.7 MB** over the hold (predicted ≈ B + 1.45 GiB); JDK direct (HBase pool) 128 MB; **warm probe 1,570–1,571/1,570–1,571 (100 %)** over attack and hold; **cold probe 24/30 over the hold (80 %)**, 25/31 over the attack: in every run exactly 6 new connections were reset (`Connection reset by peer`), in two bursts of three consecutive attempts at +3.4…+23.4 s and +183.4…+203.4 s after the OOM; all other new connections OK (p50 ≈ 30 ms); after the close Netty direct fell to **71 MB**, heap 41.8–42.5 MB, probes 12/12 and 602/602 |
| CB-L-1..3 | **CB-L** matched reading client | 2 GiB | 6,000 frames at 100/s, **6,000/6,000** responses read (6,291,797,873 B), 0 exceptions | **none** 3/3 | pending max 0 / 1,048,729 / 0 B; heap after GC 56.5–56.9 MB; live 37.9–38.1 MB after the close; Netty direct 50 → 130–134 MB at the end (§3.4 note 5); probe 300–305/300–305, 6/6 |
| I1-L-1..3 | **I1-L** backpressure on | 2 GiB | 6,000 frames sent (654 kB: they fit in the kernel buffers, so the attacker's sends never blocked); hold 300 s | **none** 3/3 | pending max **1,048,728 B = one response**; the server stopped reading after the first response was pending (`receivedBytes` Δ 301,782 B is the probe's ≈ 2,800 calls); heap after GC 46–51 MB over the hold; probe 1,803–1,808 warm, 36/36 cold (100 %) in each run |

**Condition L reading (owner call, ruling 1; not decided here).** The predicted direct-first endpoint happened 3/3 at
n = 1,555 held responses: Netty's direct counter at its limit, the daemon up, the attacker's later responses failing.
Other users: an **established** connection was served throughout (warm 100 %, p99 ≤ 69 ms); **new** connections failed
**6 of 30 (20 %)** over the 300 s hold, in two 30-s bursts, every one a `Connection reset by peer`. Neither O-L1 (warm
≥ 90 % failed) nor O-L1c (cold ≥ 90 % failed over ≥ 60 s) holds; O-L3 ("both probes ≥ 90 % success") is missed only by the
cold probe's 80 %. Recorded under its own label: **"direct OOM, daemon up; established connections served, 20 % of new
connections reset"**. By the frozen rows condition L does not meet ruling 1; it does not affect the case verdict (§2.8).

### 3.3 Optional arms (upward search, I2)

All four optional arms ran within the stopping budget (A3). n at 4–16 GiB is Netty's pending counter / 252.5 B at its
last refresh before the OOM (a lower bound: the counter refreshes every 10 s), checked against the last `jmap -histo`.
No dumps (§2.8 takes them only in D-oom and T-2G).

| Run | Arm | Heap | Load reached | Endpoint | Key readings |
|---|---|---|---|---|---|
| T-4G | upward search | 4 GiB | 84,520 sent at the reset (N_cap 250,000) | **OOM `Java heap space`** (`.out`: `Executing /bin/sh -c "kill -9 …"`) after the last full GC at +41.8 s, **exit +42.6 s** | n ≈ **53,400** (pending 13,493,845 B; histo 13 s earlier 48,485 `NettyServerCall`, `[B` 3.12 GB); predicted n 52,000–63,300, 40–45 s; 22 full GCs, 4 CMF, STW 9.4 s; probe 176/178 warm, 3/4 cold, then 0/55, 0/12 |
| T-8G | upward search | 8 GiB | 158,140 sent (N_cap 450,000) | **OOM `Java heap space`**, last full GC +77.5 s, **exit +79.4 s** | n ≈ **122,300** (pending 30,881,969 B; histo 20 s earlier 100,495); predicted 104,600–125,600, 65–75 s; STW 18.5 s; 3 CMF; probe 312/314, 7/8, then 0/55, 0/12 |
| T-16G | upward search | 16 GiB | 332,606 sent (N_cap 800,000) | **OOM `Java heap space` at +171.3 s, exit +172.3 s** | n ≈ **229,000** (pending 57,834,277 B; histo 52 s earlier 228,559); predicted 209,600–250,300, 2.0–2.3 min; STW 47.9 s in the worst 60 s; 6 CMF; probe 611/613, 13/16 (first failure +139.3 s, call timeouts during full GCs), then 0/56, 0/12; RSS 17.4 GB, swap 0 |
| I2 | opt-in control at 32/64 MiB (`.low` 33,554,432, `.high` 67,108,864; recorded, not a claim) | 2 GiB | 47,640 sent at the reset | **OOM `Java heap space`, exit +24.2 s** (as T-2G) | pending 6,218,321 B at the last refresh (≈ 24,600 held), never near the 64 MiB high watermark: the channel stayed writable and the server kept reading, as predicted (64 MiB counted ≈ 265,000 small responses ≈ 17 GiB held); probe 108/110, 2/2, then 0/55, 0/12 |

Every budget from 2 GiB to the shipped 30 GiB reaches the endpoint (n ≈ 13–16 k held responses per GiB of heap: 31.9 k, ≥ 53.4 k, ≥ 122.3 k,
≥ 229 k, 462–469 k), so the largest budget is the default heap and no boundary exists below it. I2 shows the opt-in control
does nothing at a setting that sounds generous: Netty charges ≈ 253 B for each ≈ 67.7 kB held.

### 3.4 Deviations from the design and notes

1. **n at the endpoint at the top of the predicted range; f ≈ 1.** At 2 GiB n = 31,896–31,912 (predicted 25,800–32,100):
   (n − 1,865) × 66,576 + n × o + B ≈ 2,000 + 37 + 40 MB = 2,077 MB, i.e. the whole `Runtime.maxMemory()` (heap minus one
   survivor, 2,075.9 MB). At 30.0 GiB n ≈ 462,100–468,800 (predicted 393,500–468,600; T-def-1 at the bound within the
   estimate's precision). Rows O1/O6: holder confirmed, arithmetic within its range; nothing corrected.
2. **k₀ and A1.** k₀ = 10,403 (predicted ≤ 27,000): the server's send buffer autotuned to 2.6 MB but its Send-Q
   plateaued at 1.62 MB against the attacker's 4,096-byte receive window. A1's b0 phase could not measure that plateau
   (3,000 frames all fitted in the kernel: it read k₀ = 2,980, the frames sent), so R0(b) used N_b = 23,000 instead of the
   ≈ 30,400 A1 intended; R0(b) still held 12,597 responses (≈ 0.4 of the endpoint), enough for h. D-oom's 10,000-frame
   pause held nothing for the same reason (all within k₀); its 20,000-frame pause gave the second h point.
3. **OOM thread.** VM-raised `Java heap space` in every S test run (rows O1; no O2 `exitIfOOME`/`halt` path seen). The
   dumps show the throwing thread: an RPC handler in `ByteBuffAllocator.allocateOnHeap` building a cell block (D-oom,
   T-2G-2, as predicted) or a Jetty info-server thread answering the harness's 1-s JMX poll (T-2G-3) with the heap full of
   D1; T-2G-1's dump was lost (A4); at 30 GiB no dump was taken (§2.3), the `.out` names only the error.
4. **Allocator gauge.** `ByteBuffAllocatorUsedBufferCount` counts pool buffers **created** (`ByteBuffAllocator.java:232`,
   `:385-394`), not buffers in use; the CB prediction "pool used count < 100 at the end" read it as in-use. CB reached 513
   (the pool's peak concurrency) and stays there; every attacker run reached 1,860. No reading depends on it.
5. **Netty direct memory grows with the cold probe (OC-462 reading, recorded only).** In every run, from the baseline on,
   `nettyDirectMemoryUsage` rose by ≈ 4 MiB per ≈ 10 s, in step with the cold probe's new connection every 10 s, and did
   not fall when those connections closed (50 → 130–134 MB in the 5-min CB runs, → 243–264 MB in the 10-min CA/I1 runs);
   after T-L's close it fell to 71 MB. This is the arena retention under connection churn of stage-4 order 50 (OC-462),
   not this case's holder; it never approached a limit here.
6. **Endpoint timing.** At 2 GiB the OOM followed within ≈ 1 s of the CMS concurrent-mode failures: no sustained thrash
   (worst 60 s STW 4.8–7.6 s); at 30 GiB the CMS old generation was full for the last ≈ 70 s (back-to-back 1.4–10.4 s full
   GCs, worst 60 s window 66.6–74.4 s summed, i.e. ≥ 90 % service loss) before the OOM at +310–361 s, not "minutes of
   thrash" as §2.7 predicted. The HMaster logged "Processing expiration" of the RS 0.4 s after the exit (the ZooKeeper
   session closed with the process), not after the session timeout.
7. **Probe.** Warm probe ≥ 99 % until ≈ 1–2 s before the 2 GiB OOM (first failure +22.6–23.1 s, during the final full
   GCs) and until +230–302 s at 30 GiB (≈ 80 s before the OOM), then 0 % (connection refused) for the rest of each run, as
   predicted. T-def-2 had 35 `CallQueueTooBigException`s (0.007 % of requests; O7 needs > 1 %).
8. **Harness defects (A4).** `hprof.py` CLASS DUMP offset (T-2G-1's dump lost); `hbase-daemon.sh` overwrites the
   `.out`'s OOM lines (captured with `tail -F` from T-2G-2 on). The k₁ source moved to T-2G-2 (A4) before CA ran.
9. **Dumps.** All analysed (except T-2G-1's) and deleted (§2.7); size and sha256 prefix in
   [`logs/deleted-dumps.txt`](logs/deleted-dumps.txt).

## 4. Conclusion (stage 2)

- **Verdict:** **true positive** ([`oom-agent-playbook.md`](../../../oom-agent-playbook.md); a VM-raised heap OOM followed by
  the shipped `OnOutOfMemoryError` kill, at a 2 GiB and at the shipped 30 GiB default heap).
- **Protocol status (detail):** `verified-OOM · deployment` (condition S). Condition L is filed separately below and does
  not enter the verdict (§2.8).

| Criterion | Met? | Evidence (runs) |
|---|---|---|
| **V1** repetition | **yes** | T-2G **3/3** (heap OOM at +24.2 s, RS exit at +26.3–28.3 s) plus D-oom (OOM at +103.8 s after two pauses); T-def **3/3** at the shipped 30.0 GiB heap (OOM at +310–361 s, exit ≤ 2 s later); T-4G, T-8G, T-16G 1/1 each (exit at +42.6, +79.4, +172.3 s); every run from a clean start (fresh ZooKeeper, HBase root and table data) |
| **V2** matched control | **yes** | CB **3/3**: the same 150,000 frames at the same pacing from a client that reads: 150,000/150,000 responses, heap after GC 45.5 MB, no OOM; CA: 22,343 held responses (0.7 k₁) sit flat at 1,429–1,431 MB for 300 s with no OOM and are released to 41.0 MB on close |
| **V3** measurement | **yes** | U from HPROF dumps (31,896–31,912 `NettyServerCall`, 30,031–30,048 heap `byte[66,560]` = 96.4–96.5 % of the heap), forced and periodic histograms, GC log and NMT; K from the RS's own JMX: Netty `nettyTotalPendingOutboundBytes` = 252.5 B per held response (5.8–6.2 MB at the 2 GiB OOM, 117–118 MB at the 30 GiB OOM) and `receivedBytes` ≈ 109 B per request; held / counted ≈ 229–264 |
| **V4** intervention | **yes** | I1 **3/3**: the shipped-but-off HBASE-27947 watermarks switched on (`.low` 512 KiB, `.high` 1 MiB): the server stops reading the attacker at the high watermark, ≈ 4,400 responses held, heap after GC 206–220 MB and flat, no OOM, no close, probes 100 %; I1-CB: a reading client still gets 150,000/150,000 under the same setting |
| **V5** initiating failure | **yes** | `java.lang.OutOfMemoryError: Java heap space` in `RpcServer.default.FPBQ.Fifo.handler=29` at `ByteBuffAllocator.allocateOnHeap(:297)` ← `ByteBufferListOutputStream.<init>` ← `CellBlockBuilder.buildCellBlockStream` ← `ServerCall.setResponse` ← `CallRunner.run` (D-oom, T-2G-2; T-2G-3: a Jetty thread with the heap full of the same holder), then `Executing /bin/sh -c "kill -9 <pid>"`; dumps at the OOM show the claimed holder (D1) at 96.4–96.5 % of the heap |
| **V6** default constraints | **yes** | `rs-conf-keys.txt` of every test run: watermarks low/high/fatal 0 (off), allocator pool as shipped (1,860 × 66,560 B), 30 handlers, call queue 1 GiB / 10 per handler, no `MaxDirectMemorySize`, `hbase-env.sh` as shipped; only the heap is set (2 GiB) or left at the JVM default (T-def); the watermark keys differ only in the I arms |
| **V7** acceptable budget | **yes** | 2 GiB (the ideal) and the shipped default heap (`HBASE_HEAPSIZE` unset → 30.0 GiB on this 125 GiB node), the largest budget, both reach the endpoint, and so do 4, 8 and 16 GiB (§3.3); no heap boundary was found |
| Condition L (secondary, ruling 1; owner call) | **recorded, not decided** | T-L 3/3: Netty `OutOfDirectMemoryError` at +16.0–16.1 s in an `RS-EventLoopGroup` thread at n = 1,555, RS up; other users: established connection served 100 % (warm 1,570–1,571/1,570–1,571), **new connections 24/30 (80 %)**, 6 resets per run in two bursts; label "direct OOM, daemon up; established connections served, 20 % of new connections reset" (§3.2). By the frozen rows: O-L1c needs ≥ 90 % cold failures and O-L3 ≥ 90 % cold success; neither holds. CB-L 3/3 and I1-L 3/3: no OOM, probes 100 % |

- **Reason:** at the shipped defaults the RegionServer's Netty RPC server keeps reading and answering a client that never
  reads its socket. Every finished response stays in the connection's `ChannelOutboundBuffer` until the write completes,
  and the HBASE-27947 watermarks that would stop reading or close the channel all ship as 0 (off); the call-queue charge is
  returned before the response exists. The allocator gives each small Get response one whole 66,560-byte buffer (the
  first 1,860 from the direct pool, every later one a new heap `byte[66,560]`), so each ≈ 155-byte response pins ≈ 67.7 kB
  of heap while Netty's pending-bytes counter charges 252.5 B for it. One connection from a hand-framed client sending
  109-byte Gets at 2,000/s fills a 2 GiB heap in 24 s (n ≈ 31,900 held responses, 3/3 plus D-oom) and the shipped 30 GiB
  default heap in 5–6 min (n ≈ 462,000–469,000, 3/3) after ≈ 70 s of back-to-back CMS full GCs; the VM-raised `Java heap
  space` error triggers the shipped `kill -9`, the RegionServer exits, and its regions are unavailable to every client
  (probe 0 % for the rest of each run; the HMaster expires the server at once; on this one-RS cluster nothing can take
  the regions over). A reading client with the same frames (CB) and the
  same server with the watermarks on (I1) never reach the endpoint, so the memory follows the unread backlog, not the
  request volume. Interpretation: unprotected configuration with an accumulation shape (backlog for a slow consumer; clue
  pattern CP-5, with CP-1 for the whole-buffer-per-response multiplier and CP-8 for the control that ships off); known
  open upstream as HBASE-20303 (exact), with HBASE-27947's per-channel controls opt-in and off.
- **For retry:** not applicable.
- **Owner notes:** (a) Condition L (Q3, §2.9): the measured pattern matches neither the O-L1c nor the O-L3 row; the
  design's recommendation would not count it; the owner decides whether "direct OOM, daemon up; established connections
  served, 20 % of new connections reset" counts (it does not affect the case verdict). (b) n landed at the top of the
  §2.4 range at both budgets (the heap is filled almost entirely by D1, f ≈ 1; §3.4 note 1); A1's b0 phase saturated
  (§3.4 note 2) but R0(b) still calibrated h and k₀. (c) T-2G-1's dump was lost to a harness defect (A4), so V1/V5 at
  2 GiB rest on T-2G-2, T-2G-3 and D-oom dumps plus T-2G-1's endpoint lines. (d) Netty direct memory grows ≈ 4 MiB per ≈ 10 s, in
  step with the cold probe's new connection every 10 s, and is not returned while the RS runs (§3.4 note 5): the OC-462 shape, recorded only.
  (e) Client type: the hand-framed attacker of the design ran as written (Q2): malicious; unchanged.
- **Node state:** `pc89` after the last run (2026-12-09, checked 01:51 MST): no process of ours (no HBase or ZooKeeper
  JVM, attacker, probe, sampler or batch driver), no listener on 2181 or 16000–16030; node lock `/mydata/s4/NODE-LOCK`
  (owner line ours) removed; every heap dump analysed and deleted (four, size and sha256 prefix in
  [`logs/deleted-dumps.txt`](logs/deleted-dumps.txt)). `/mydata/jingsong-oom-hbase/U5/` holds **134 MB**: `runs/` (30 run
  folders incl. `hc1`: daemon logs, GC logs, histograms, samples; ZooKeeper, HBase root and table data deleted by
  `run.sh`), `harness/`, `excerpts/` (= this folder's `logs/`), `batch.log`, `deleted-dumps.txt`, the per-run console
  logs. The distribution copy `hbase-2.6.7` (406 MB) was deleted; it is a copy of `/mydata/jingsong-s4-hbase/hbase-2.6.7`
  with the bring-up `hbase-site.xml` of §2.3. Nothing under `/mydata/jingsong-s4-hbase/` was touched.

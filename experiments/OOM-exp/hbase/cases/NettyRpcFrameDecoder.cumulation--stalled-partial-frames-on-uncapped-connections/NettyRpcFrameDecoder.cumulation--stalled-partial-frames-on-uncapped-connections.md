# C10 — `NettyRpcFrameDecoder` cumulation: raw TCP connections that stall inside a declared ≤ 256 MiB frame each pin up to 256 MiB of Netty direct memory; nothing caps connections, times them out or counts partial frames  <!-- file: hbase/cases/NettyRpcFrameDecoder.cumulation--stalled-partial-frames-on-uncapped-connections/NettyRpcFrameDecoder.cumulation--stalled-partial-frames-on-uncapped-connections.md -->

| Field | Value |
|---|---|
| Case ID | `C10` = `hbase:C10` (C = convergence case: per-owner allowances that each hold, summed over uncapped owners; README "ID prefixes"; the number is the wave-1 rank, wave1-plan.md) |
| From | `hbase:OC-176` of the HBase phase 1 OOM candidate list (triage 2026-12-08 rank 10; wave 1 approved 2026-12-09); representative of a 35-row duplicate group plus `hbase:OC-461` (stage-4 order 48, joined 2026-12-09) (§1.2) |
| Phase-1 case file | [`hbase.ipc.max.request.size-decode-maxFrameLength--autonomous`](../../../../capacity-enforcement-exp/hbase/stage3-ai-deep-read/jingsong/cases/hbase.ipc.max.request.size-decode-maxFrameLength--autonomous.md) (order 48) |
| System / pinned source | HBase 2.6.7 (`rel/2.6.7` = `8b357a8a`, source copy `~/hbase-2.6.7`), shaded Netty `hbase-shaded-netty` 4.1.14 = Netty 4.1.131.Final; built distribution `/mydata/jingsong-s4-hbase/hbase-2.6.7` on the HBase stage-4 nodes; OpenJDK `1.8.0_514` |
| Stage 1 (design) | fresh OOM agent (stage 1), 2026-12-09 |
| Stage 2 (verify) | fresh OOM agent (stage 2), 2026-12-09, `pc82` (08:53–12:25 UTC; 15 valid runs + 1 invalid attempt, ≈ 3.5 h of node time; amendment A1 and harness fixes H1–H2 in [`amendments.md`](amendments.md), all written before the readings they affect) |
| Verdict | **retry** — `verified-gap · deployment` (stalled partial frames fill Netty's direct counter to the JVM limit and the RS throws and catches `OutOfDirectMemoryError` at 2 GiB 3/3 and at the shipped 30 GiB heap 3/3, RS up; but other users' ops stayed ≥ 94 % successful in every hold window, so owner ruling 1's endpoint is not met; the ladder's small rungs were cut by the 90-s rung limit — design outcome row → retry) |
| Client type | malicious — raw TCP sockets that send the 6-byte preamble and most of a declared ≤ 256 MiB first frame, then deliberately stall and keep the sockets open, many connections at once (owner rule 2026-12-08). A careless form exists (many legitimate clients sending large batches over slow links, triage "legitimate variant") but is not designed or relied on. *Checked against the trigger as run (stage 2, 2026-12-09): unchanged — raw sockets, preamble + declared 256 MiB (and 64 MiB … 64 KiB) frames sent 1 MiB (or F/16) short and held open, 3–876 connections at once.* |

## Summary

- **Conclusion (stage 2):** **retry** (`verified-gap · deployment`; endpoint of owner ruling 1 not reached). The
  mechanism reproduced exactly as designed: raw-socket connections that send the preamble and 255 MiB of a declared
  256 MiB first frame each pin a 256 MiB Netty direct cumulation; at **2 GiB** (D = 1,979.8 MiB) **6** are held and the
  **7th** fails in growth with `OutOfDirectMemoryError: failed to allocate 167772160 byte(s) of direct memory (used:
  1908409166, max: 2075918336)` (3/3), at the **shipped default heap 30.0 GiB** (D = 30,485 MiB) **116** are held and the
  **117th** fails (`used: 31721521998, max: 31965904896`, 3/3); smaller fillers then take Netty's counter to D − 3.8 MiB /
  D − 1.1 MiB for the 180-s hold (513–519 and 873–874 open attacker connections; NMT `Internal` +1.9 GB / +30.4 GB;
  call-queue bytes 0). The errors are thrown and caught on the event loops (619–687 at 2 GiB, 143–151 at 30 GiB); the RS
  stays up and registered. **But another user's 1 KiB get/put, 1 MiB scan and 256 KiB put stayed ≥ 94 % successful
  through every hold (0/6 runs meet "≥ 1 op type ≤ 50 %")**: ordinary requests fit into free runs of the arenas'
  existing chunks, a victim whose connection is closed reconnects onto another event loop, and the scan response needs
  no Netty memory (its header is written into the last direct cell-block buffer). Controls (3 / 58 held frames) clean
  3/3 + 3/3; the stall-close patch removed every OOM line 3/3. The small ladder rungs ended on the 90-s rung limit, not
  on refusals, so per the frozen outcome rows this is a retry (§4: what to change).
- **Root cause (confirmed part):** multiplicity convergence — the per-connection cap `hbase.ipc.max.request.size`
  (256 MiB) holds for each partial frame, but the default Netty RPC server has no connection cap, no idle/stall timeout
  and no accounting of incomplete frames (the 1 GiB call-queue budget sees only complete frames), so N stalled
  connections hold N × 256 MiB of direct memory up to the JVM limit.
- **Hypothesis under test (stage 1):** after the 6-byte preamble every RegionServer (and HMaster) connection gets its own
  `NettyRpcFrameDecoder`, which refuses only a declared frame length above `hbase.ipc.max.request.size` = 256 MiB
  (`NettyRpcFrameDecoder.java:78`) and otherwise waits for the whole frame (`:95-98`) while Netty appends every received
  byte to the connection's cumulation buffer, allocated from the pooled allocator in **direct** memory. That is true for
  the very first frame, before the connection header and any authentication. The buffer is released only when the frame
  completes or the channel closes. Nothing aggregates the partial frames: the 1 GiB call-queue byte check runs only on a
  completed frame (`ServerRpcConnection.java:579-590`), and the Netty server has no connection cap and no idle or read
  timeout (`NettyRpcServer.java:164-194`). So N stalled connections hold N × 256 MiB of direct memory, and N is limited
  only by the direct budget.
- **Predicted endpoint:** Netty `OutOfDirectMemoryError` ("failed to allocate … byte(s) of direct memory (used: …, max:
  …)") in an `RS-EventLoopGroup` thread, with the **RegionServer process up** (a library-thrown error: no
  `-XX:OnOutOfMemoryError` kill), and other users' service affected while the attacker holds its connections. Label:
  **"direct OOM, daemon up but unavailable to other users"** (owner ruling 1), never merged with heap kills. At a 2 GiB
  heap (direct limit ≈ 1,980 MiB) the 7th stalled connection fails (6 held, ≈ 1.5 GiB); at the shipped default heap
  (30.0 GiB, direct limit ≈ 30.5 GiB) the 117th–119th fails (116–118 held, ≈ 29 GiB). A control client of another user
  is predicted to lose its ordinary 1 MiB scans and 256 KiB puts (≥ 90 % failing) for the whole hold, while its 1 KiB
  operations may still pass (the main uncertainty, §2.7).
- **Root cause claimed:** multiplicity convergence. The per-connection allowance (256 MiB) holds, but it is multiplied by
  an uncapped number of connections that the server never times out, and the only aggregate byte control (the 1 GiB call
  queue) does not cover incomplete frames by contract. Stage 4 (order 48) already measured 4 connections holding
  4 × 384 MiB at L = 1 GiB; no JIRA issue reports it (§1.4).

## 1. Candidate

### 1.1 The candidate row (quoted from `phase1-oom-candidates.md` on 2026-12-09)

> | OC-176 | 2026-12-07 | `hbase.ipc.max.request.size-decode-maxFrameLength--autonomous` | autonomous | RegionServer: Each Netty RPC connection's frame-decoder cumulation buffer holds an incomplete request of up to hbase.ipc.max.request.size (256 MiB). That limit applies per connection only. There is no cap on connections, no idle or read timeout, and no authentication under the default simple security. The 1 GiB call-queue cap runs only after a whole frame has arrived. So C slow or stalled senders pin about C x 256 MiB of direct memory. About 16 to 32 connections exhaust the default direct limit (equal to the heap, 1/4 of RAM). [details](runs/p1-hbase-2026-12-08.md#oc-176) | — | open |

> | OC-461 | 2026-12-09 | `hbase.ipc.max.request.size-decode-maxFrameLength--autonomous` | stage-4 (o48) | RegionServer: the frame-length cap is per connection with no aggregate bound: 4 connections held 4 × 384 MiB = 1.5 GiB of direct memory at L = 1 GiB, and growing the cumulation in 4 MiB reallocate-and-copy steps briefly doubles it (RS direct peak +2,984 MiB for 1,552 MiB held). Measured evidence for OC-176's holder (`NettyRpcFrameDecoder`); duplicate of OC-176 (triage §1 group). | — | open |

Details (`runs/p1-hbase-2026-12-08.md#oc-176`), in short: the decoder is installed per connection after the preamble
(`NettyServerRpcConnection.java:72-78`, `NettyRpcServerPreambleHandler.java:89-90`); `decode` peeks the 4-byte length,
rejects only `> L`, and for any length ≤ L returns without consuming until the frame is complete; the buffer comes from
the pooled allocator that prefers direct memory; released only on completion or close; L = 256 MiB per connection and
per frame only; the 1 GiB call-queue check runs after a whole frame ("This is a bit late…"); no idle, read-timeout or
connection-count handler (only the non-default `SimpleRpcServer` closes idle connections); the first frame is the
connection header, accepted up to L before any authorization; `simple` authentication accepts any client; "about 32
connections × 256 MiB exhaust [an 8 GiB direct limit]"; "Netty and other direct allocations in the RS … fail with
OutOfMemoryError (direct buffer memory)". The clue also names a SASL variant (`LengthFieldBasedFrameDecoder(Integer.MAX_VALUE)`)
that needs non-default security; out of scope here (skipped OC-178 group).

Triage (`runs/triage-2026-12-08.md` §3, rank 10): class **C**; default-reachable "yes. Only frames above 256 MiB are refused
(`NettyRpcFrameDecoder.java:78-92`); otherwise the decoder waits for the whole frame (`:95-98`). It runs right after the
6-byte preamble (`NettyRpcServerPreambleHandler.java:82-91`). There is no idle handler and no connection cap
(`NettyRpcServer.java:168-193`). The queue check comes after the whole frame (`ServerRpcConnection.java:578-590`)"; single
node; daemon both; 3-b "unauth. raw TCP (preamble plus a length prefix and most of a frame; no connection header needed)";
client "malicious (stalled partial frames on many connections)"; size "4 connections fill a 1 GiB direct limit, 16 fill
4 GiB … **Endpoint: direct memory.** It is most likely Netty's `OutOfDirectMemoryError` in the event loop: no `kill -9`,
but every client's reads on that RS fail; that counts, because other users' service is affected (owner ruling 1)". §3
note: "OC-176 (rank 10) counts with the RS up because every other client's reads on that RS fail (ruling 1)" — that is
the triage's expectation, **not a measurement**; this design measures it (§2.7). Owner ruling 1 (triage §4 call 1,
2026-12-08): "a Netty direct-memory OOM with the JVM still up counts **if other users' service is affected**".
Wave-1 plan row 10: "raw TCP connections each hold up to 256 MiB of partial frame in direct memory; no connection cap or
idle timeout; malicious; 4–16 connections at small budgets, ≈ 120 at the default (direct = heap); raw TCP; control client;
5–8 h".

**Checked against the source (§2.1), corrections and precisions to the rows:**
1. "4 connections fill a 1 GiB direct limit" (triage) is too low by the growth transient: the cumulation grows in 4 MiB
   reallocate-and-copy steps (old and new buffer both live), so the last connection needs ≈ 2 × 256 MiB free. At a 1 GiB
   heap (direct limit ≈ 990 MiB) only **2** connections can be held and the 3rd fails; at 2 GiB, 6 and the 7th fails
   (§2.4). At 512 MiB a **single** connection fails (its 508 MiB transient exceeds the ≈ 495 MiB limit), which is a
   per-connection sizing fact, not this multiplicity mechanism; the design does not use 512 MiB.
2. "≈ 120 at the default" (wave plan): the shipped default heap on these nodes is 30.0 GiB (32,210,157,568 B,
   `environment.md` §4), so the direct limit is ≈ 30.5 GiB (= `Runtime.maxMemory()` under CMS) and **116–118** connections
   are held, the next one fails (§2.4).
3. "every client's reads on that RS fail" (triage): not certain. Netty's own direct-memory counter (noCleaner buffers on
   JDK 8) stops only allocations that need **new** memory: a new 4 MiB pool chunk or a huge (> 4 MiB) buffer. Small
   buffers can still come from per-thread caches and free space in existing chunks. So small victim requests may still
   pass while larger ones fail. The design therefore fills the remaining headroom in steps (ladder, §2.5) and measures
   several ordinary operation sizes (§2.5, §2.7).
4. The "direct buffer memory" wording of the clue is `java.nio`'s message; the RPC server's buffers are Netty noCleaner
   buffers, counted by Netty's own counter against the same limit (`PlatformDependent`, `failed to allocate … (used: …,
   max: …)`). `java.nio` direct buffers (the `ByteBuffAllocator` reservoir, JDK socket temp buffers, ZooKeeper's NIO
   client) are counted separately by `java.nio.Bits` and are not stopped by this exhaustion (§2.2).

### 1.2 Duplicates and what this design covers

Triage §1 group 10 (35 rows): OC-176 (representative) with OC-43, OC-44, OC-47, OC-49, OC-50, OC-51, OC-53, OC-135,
OC-138, OC-140, OC-142, OC-147, OC-150, OC-154, OC-157, OC-160, OC-163, OC-165, OC-169, OC-172, OC-175, OC-177, OC-188,
OC-192, OC-198, OC-201, OC-203, OC-205, OC-210, OC-216, OC-218, OC-220, OC-279, OC-280; plus OC-461 (stage-4 order 48,
joined 2026-12-09). This design covers the shared holder: **the cumulation buffer of a frame that has not completed**, on
the default Netty server, at default constraints, for the first frame after the preamble (no connection header sent).

**Kept distinct (not this holder):**
- `hbase:B3` (OC-219, committed design): the **decompressed cell block** of a *completed* request, built on the event loop.
- Rank 11 `hbase:OC-460`: an *accepted* (completed) request's heap work after the frame is buffered.
- OC-187 (rank 13): *rejected* complete frames kept until their error reply is written (arm of OC-181/OC-176 in the
  triage; not tested here).
- OC-209 (rank 22): a small completed call's retained slice pinning a large parent cumulation (needs completed frames).
- OC-217 (rank 27): 1 GiB of *queued* complete frames with stalled handlers (the call-queue budget itself).
- The SASL `LengthFieldBasedFrameDecoder(Integer.MAX_VALUE)` path (OC-178 group, skipped: non-default security).

### 1.3 Phase-1 case and stage 4

Phase-1 case [`hbase.ipc.max.request.size-decode-maxFrameLength--autonomous`](../../../../capacity-enforcement-exp/hbase/stage3-ai-deep-read/jingsong/cases/hbase.ipc.max.request.size-decode-maxFrameLength--autonomous.md)
(order 48): constraint `hbase.ipc.max.request.size` (L, default 268,435,456 B, `RpcServer.java:196`, `:294`; no entry in
`hbase-default.xml`), check `NettyRpcFrameDecoder.java:78` `if (frameLength > maxFrameLength)`; estimate `positive`
("bounds the bytes one connection holds for one incoming request … does not bound the total across connections").

Stage-4 result ([`results/hbase.ipc.max.request.size-decode-maxFrameLength--autonomous.md`](../../../../capacity-enforcement-exp/hbase/stage4-runtime-verification/jingsong/results/hbase.ipc.max.request.size-decode-maxFrameLength--autonomous.md),
`pc99`, 2026-12-08; `case-notes.md` row 48): **true positive**, unit and cluster both **Confirmed — caps**. Readings this
design reuses:
- Cluster tier (pseudo-distributed 2.6.7, one RS at `-Xmx2G`, `MaxDirectMemorySize=6G`, NMT summary, CMS): accepted
  stalled frames of F = 48 / 128 / 384 MiB on K = 4 connections raised NMT `Internal` by **+208.07 / +528.02 /
  +1,552.02 MiB** = 4F + 16 MiB (four 4 MiB pool chunks for four new event-loop arenas); frames with F > L were refused
  with a WARN naming F and L and cost ≤ +16.04 MiB; the same F flipped from refused to held when L was raised.
- Held capacity per connection = (bytes received) rounded up to a 4 MiB multiple (frames were sent 1 MiB short, so
  capacity = F exactly); transient peaks ≈ 2× the held bytes during growth (sampler peak **+2,984 MiB** for 1,552 MiB
  held; unit tier `pinned` peaks 336 / 752 / 1,256 MiB for 192 / 384 / 640 MiB held).
- F = L exactly is accepted, F = L + 1 refused (boundary pair, unit tier).
- The stage-4 sender sent the connection header first (`dReceivedBytes` = 367 B per connection); this design sends none
  (the frame is the header frame itself, accepted up to L by the same check, `:87-91`).
- No `OutOfDirectMemoryError` occurred (6 GiB limit, ≤ 3 GiB used). Stage 4 never pushed to the limit and never measured
  other users' service.

### 1.4 JIRA prior art (read-only; nothing posted)

Snapshot 2026-12-09, `https://issues.apache.org/jira/rest/api/2/search`, requests ≥ 2.5 s apart (raw JSON in
`~/writeup-hbase/oom/scratch/C10/jira/`).

| # | JQL | Hits |
|---|---|---|
| q1 | `project = HBASE AND text ~ "NettyRpcFrameDecoder"` | 7 |
| q2 | `project = HBASE AND text ~ "\"hbase.ipc.max.request.size\""` | 6 |
| q3 | `project = HBASE AND text ~ "OutOfDirectMemoryError"` | 5 |
| q4 | `project = HBASE AND text ~ "NettyRpcServer" AND text ~ "idle"` | 1 |
| q5 | `project = HBASE AND text ~ "NettyRpcServer" AND text ~ "direct memory"` | 5 |
| q6 | `project = HBASE AND (summary ~ "idle connection" OR summary ~ "idle timeout") AND text ~ "rpc server"` | 0 |
| q7 | `project = HBASE AND text ~ "slowloris"` | 0 |
| q8 | `project = HBASE AND (summary ~ "max connections" OR summary ~ "connection limit" OR summary ~ "number of connections") AND text ~ "RpcServer"` | 0 |
| q9 | `project = HBASE AND text ~ "cumulation"` | 27 (one on point: HBASE-26708, SASL) |
| q10 | `project = HBASE AND text ~ "callqueue.size" AND text ~ "netty"` | 0 |
| q11 | `project = HBASE AND text ~ "denial of service" AND text ~ "rpc"` | 6 |
| q12 | `project = HBASE AND text ~ "NettyRpcServer" AND (text ~ "OOM" OR text ~ "OutOfMemoryError")` | 2 |
| q13 | `project = HBASE AND text ~ "partial" AND text ~ "frame" AND text ~ "netty"` | 1 |

Closest issues (read in full):

| Issue | State | What it says | Match (stage-1 view) |
|---|---|---|---|
| HBASE-27112 "Investigate Netty resource usage limits" (2022) | Resolved **Done**, no fix version | "We leave Netty level resource limits unbounded … can we pile up an excess of pending request state, such as direct buffers containing request bytes, at the netty layer?" Discussion settled on event-loop thread counts; no change | related (the same layer and memory kind, raised as a question; no holder, no trigger, closed without a bound) |
| HBASE-13098 "HBase Connection Control" (2015) | Closed **Not A Problem** | proposed a cap on client connections ("can … lead to denial of service"); reviewers: "We already bound inbound traffic" (SimpleRpcServer era) | related (the missing connection cap, rejected; no memory holder) |
| HBASE-20793 "Master can't RPC: OutOfDirectMemoryError …" (2018) | **Open** | HMaster's Netty *client* out of direct memory; cause unknown; notes Netty's separate counter | related (symptom on the same allocator, different holder) |
| HBASE-26708 (SASL buffering) / HBASE-27947 (TLS, outbound) | Fixed | SASL-wrapped and TLS outbound buffering | related (other holders; the SASL decoder is non-default) |
| HBASE-26460, HBASE-27664, HBASE-27544, HBASE-25997 | Open / fixed | crashes around `handleTooBigRequest` (frames **above** L) | related (the refusal path, not the accepted partial frame) |

**Stage-1 prior-art verdict:** `new` — no issue reports the accepted partial frame's cumulation multiplied over uncapped,
never-timed-out connections. Not a known-fixed bug, so not a positive control. Stage 3-a re-checks after a verdict.

## 2. Design solution (stage 1; frozen)

### 2.1 Mechanism (direction: **convergence — multiplicity** (per-connection allowance × uncapped connections, no aggregate counter on partial frames); technique notes: README "Direction 1 — convergence", sub-direction **Multiplicity**; [`default-convergence-playbook.md`](../../../default-convergence-playbook.md) for the default-capacity form; Cassandra C1 is the precedent for scoping (per-owner cap holds, N·Q outside the aggregate contract))

Path of one attacker connection on the RegionServer (port 16020; the HMaster runs the same server on 16000):

1. **Accept.** `ServerBootstrap.childHandler` installs, per channel, the 6-byte preamble decoder, the preamble handler,
   the response encoder and the writability handler; it sets the channel allocator to `PooledByteBufAllocator.DEFAULT`
   (`NettyRpcServer.java:168-194`, `:172`, `:314-316`). `NettyServerRpcConnection` adds the channel to `allChannels` with
   **no limit** (`NettyServerRpcConnection.java:51`). No `IdleStateHandler`, `ReadTimeoutHandler` or connection count
   exists in `hbase-server/.../ipc/` (grep 2026-12-09: only `SimpleRpcServer.java:551-555`, the non-default server's
   idle scanner; the default server is Netty, `RpcServerFactory.java:56`).
2. **Preamble** `HBas`, version 0, auth byte 80 (`SIMPLE`): checked in `ServerRpcConnection.processPreamble`
   (`:753-811`; `RPC_HEADER` `HConstants.java:76`, `CURRENT_VERSION` `RpcServer.java:103`, `SIMPLE` = 80
   `AuthMethod.java:29`). With security off it succeeds (`useSasl = false`, `:811`), and the preamble handler installs
   `NettyRpcFrameDecoder(rpcServer.maxRequestSize, conn)` and the request decoder (`NettyRpcServerPreambleHandler.java:81-95`,
   `NettyServerRpcConnection.java:72-78`).
3. **Frame decode** (`NettyRpcFrameDecoder.java:58-104`): fewer than 4 bytes → wait (`:68-70`); peek the unsigned
   length (`:72`); refuse only `frameLength > maxFrameLength` (`:78`; before the connection header the refusal just
   closes the channel, `:87-91`); otherwise, while `readableBytes < frameLength + 4`, **return without consuming**
   (`:95-98`). The frame is extracted only when complete (`:100-103`).
4. **Accumulation.** `ByteToMessageDecoder` (shaded Netty 4.1.131) keeps the unconsumed bytes in its cumulation buffer
   (`MERGE_CUMULATOR`): each socket read (an adaptive pooled read buffer of 2 KiB–64 KiB) is copied into the cumulation
   and released; when the cumulation is full it is reallocated (`ensureWritable` → `PoolArena.reallocate`: allocate the
   new capacity, copy, free the old). Above 4 MiB (`calculateNewCapacity` threshold) capacity grows in 4 MiB steps, and
   buffers above the 4 MiB pool chunk are "huge" allocations, each its own unpooled direct region from
   `PlatformDependent.allocateDirectNoCleaner`, counted by Netty's own counter against its limit (=
   `-XX:MaxDirectMemorySize`, which defaults to `Runtime.maxMemory()`; property
   `org.apache.hbase.thirdparty.io.netty.maxDirectMemory` unset). Stage 4 measured held capacity = received bytes rounded
   up to 4 MiB, and ≈ 2× transient peaks (§1.3).
5. **Release.** Only when the frame completes (slice passed on) or the channel closes (decoder removed → cumulation
   released; close hook `NettyServerRpcConnection.java:55-61`). A stalled sender's frame never completes; the server
   never closes the channel by itself. TCP keepalive (`hbase.ipc.server.tcpkeepalive` = true, `RpcServer.java:298`) is
   answered by the attacker's kernel and does not close anything.
6. **Not counted anywhere aggregate.** The call-queue byte budget `hbase.ipc.server.max.callqueue.size` = 1 GiB
   (`RpcServer.java:153`, `:285-286`) is checked in `processRequest` on a **complete** frame (`ServerRpcConnection.java:537`,
   `:579-590`, "This is a bit late to be doing this check"), and `callQueueSizeInBytes` grows only when a `CallRunner` is
   created (`CallRunner.java:69`). A partial frame never reaches either. `processOneRpc` (connection header,
   authorization) is never reached either (`ServerRpcConnection.java:361-375`).
7. **At the limit.** The next growth step (or any other new chunk / huge allocation) throws Netty's
   `OutOfDirectMemoryError` (`failed to allocate N byte(s) of direct memory (used: X, max: Y)`) on the event loop, inside
   `ByteToMessageDecoder.channelRead`. It propagates as an `Error` to `exceptionCaught`; `NettyRpcServerRequestDecoder`
   logs WARN "Connection {}; caught unexpected downstream exception." with the stack and closes **that** channel
   (`NettyRpcServerRequestDecoder.java:46-50`), freeing its partial frame. It is library-thrown, so
   `-XX:OnOutOfMemoryError="kill -9 %p"` (`bin/hbase:894-897`) does not fire, and no `checkOOME`/abort runs on the event
   loop. Every other held connection stays.
8. **Effect on other users (ruling 1).** While Netty's counter sits at the limit, any allocation on any RS event loop
   that needs new memory fails: a request whose cumulation must grow past the free space of its event loop's arena
   (a 256 KiB Put), and a response that must be copied into a pooled direct buffer before an epoll write (a heap or
   mixed heap/direct `CompositeByteBuf` from `NettyRpcServerResponseEncoder.java:48`; a ≈ 1 MiB scan response needs a
   ≈ 1 MiB run). The failing read closes the victim's connection (step 7); a failing write fails the response promise,
   and the client times out. Small buffers may still be served from the per-thread caches and from free space in chunks
   the arena already has; that is why the attacker fills the remaining headroom with smaller partial frames, down to
   64 KiB, on every event loop (§2.5 ladder).

**Direction (fixed before readings).** Per allocation domain (§2.2): one connection's partial frame is within its
contract (U_conn ≤ L = 256 MiB, as stage 4 confirmed); the aggregate N × U_conn has **no** control whose contract covers
it — the call-queue budget's contract covers queued complete calls only (its K stays ≈ 0 by contract), and the number of
connections is unbounded. So this is **convergence by multiplicity** (protocol, "Classification by measurement": the C1
scoping rule), not a bypass of the call-queue budget. The interpretation: a configuration-sizing / missing-aggregate gap
(a fixed per-connection allowance that does not scale with the direct budget, no connection cap or stall timeout).

**Retained copies, counted (Hadoop wave lesson).** Per stalled attacker connection:

| Copy | Where | Size | Lifetime |
|---|---|---|---|
| 1. Cumulation (the holder) | Netty huge unpooled direct buffer | capacity = received bytes rounded up to 4 MiB; = F when F − 1 MiB is sent and F is a 4 MiB multiple | until the frame completes (never) or the channel closes |
| 2. Growth transient | old + new cumulation during one reallocate-and-copy | up to 2F + 4 MiB on the *one* connection that is growing (508 MiB for the last step of a 256 MiB frame) | milliseconds per step; 64 steps per 256 MiB frame |
| 3. Read buffers | pooled direct, 2 KiB–64 KiB adaptive | ≤ 64 KiB per read | released after each merge (to the thread cache) |
| 4. Arena chunk | the event loop's arena gets a 4 MiB chunk while the cumulation is ≤ 4 MiB (pooled sizes) | ≤ 4 MiB per event loop (64 or 80 event loops) | chunks that stay below 25 % use are never freed (stage 4: +4 MiB per new arena) |
| 5. Heap objects | `NettyServerRpcConnection`, pipeline handlers, 6-byte preamble `ByteBuffer.allocate(6)` (`NettyRpcServerPreambleHandler.java:65`) | a few KiB heap | channel lifetime |
| — | No request slice, no `SingleByteBuff`, no protobuf parse, no call object, no call-queue charge | 0 | the frame never completes |

Kernel socket buffers (≤ a few MiB per socket) are kernel memory and drain once the server has read the stalled bytes.

### 2.2 Protection map

| Domain | Allocation and ownership | Counter (K) | Local contract (C) | Scope and multiplicity | What happens at the limit | Covers this memory? |
|---|---|---|---|---|---|---|
| D1. Partial-frame cumulation per connection | `ByteToMessageDecoder` cumulation of `NettyRpcFrameDecoder`; Netty pooled allocator, direct (huge unpooled > 4 MiB) | the declared `frameLength` vs `maxFrameLength` (`:72`, `:78`) | ≤ L = 268,435,456 B per frame (+ 4 B length, capacity rounding to 4 MiB; soft: 2× during growth) | per connection; **connections uncapped** (`allChannels`, no limit) | frame > L: WARN + close (pre-header) or `RequestTooBigException` (post-header); ≤ L: accumulate | yes, per connection only (stage 4: confirmed) |
| D2. Call-queue byte budget | `RpcServer.callQueueSizeInBytes` (LongAdder) | `queueSize` (JMX IPC) | `hbase.ipc.server.max.callqueue.size` = 1 GiB, hard reject (`CallQueueTooBigException`) | server-wide; complete frames only (`ServerRpcConnection.java:579-590`, `CallRunner.java:69`) | reject the completed call | **no**: incomplete frames are outside its contract |
| D3. Netty direct budget | Netty noCleaner counter (`PlatformDependent.DIRECT_MEMORY_COUNTER`) | `used` in the error message; `nettyDirectMemoryUsage` (JMX IPC, arena-granular) | max = JVM max direct memory = `Runtime.maxMemory()` (unset `MaxDirectMemorySize`) | process-wide, all Netty pooled/unpooled direct buffers (RPC server, the RS's own RPC client) | `OutOfDirectMemoryError` thrown to the allocating caller; no kill | it is the budget (not a capacity control) |
| D4. `java.nio` direct (separate) | `ByteBuffAllocator` reservoir (`ByteBuffer.allocateDirect`, `ByteBuffAllocator.java:398`; 65 KiB buffers, `:121`), JDK socket temp buffers, ZooKeeper NIO client | `java.nio.Bits` (BufferPool `direct` MBean) | same numeric max, **separate counter** | process-wide | `OutOfMemoryError: Direct buffer memory` (not expected here) | no (not used by the partial frame) |
| D5. Connections | none | `numOpenConnections` (JMX IPC) = `allChannels.size()` | **none** (no cap, no idle/read timeout; `SimpleRpcServer`'s idle scan is non-default) | — | — | no |
| D6. OS file descriptors | one fd per connection on the RS | `/proc/<pid>/fd` count | `ulimit -n` 1024 on these nodes (environment, not an HBase constraint) | per process | `EMFILE` on accept | no — **kept out of the way** by the attacker's connection cap (§2.5) so that fd exhaustion cannot be mistaken for the endpoint |

Lifetime: D1 is standing for as long as the attacker keeps the socket open (no server-side release at all). Budget: D3
(the JVM direct limit = heap max, moving with the heap per arm).

### 2.3 Configuration and budget audit

Build and environment: the node's built distribution `/mydata/jingsong-s4-hbase/hbase-2.6.7`, copied per case (never
edited); pseudo-distributed ZooKeeper, HMaster and one RegionServer on one node, `hbase.rootdir` on local FS
(node-requirements.md "Layout"); `JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64` (OpenJDK 1.8.0_514); Ubuntu 22.04.2,
kernel 5.15.0-203-generic, 125 GiB RAM, no swap expected (record `swapon --show`), no cgroup limit on the daemons
(record `cat /proc/<pid>/cgroup` and the cgroup's `memory.max`); `ulimit -n` 1024 (record the RS's
`/proc/<pid>/limits`). Site file: only `hbase.tmp.dir` (absolute run folder), `hbase.cluster.distributed=true`, and the
shipped `hbase.unsafe.stream.capability.enforce=false`. `conf/hbase-env.sh` as shipped (all comments).

| Setting | Shipped default (source) | Resolved here | Role |
|---|---|---|---|
| `hbase.ipc.max.request.size` (L) | `DEFAULT_MAX_CALLQUEUE_SIZE / 4` (`RpcServer.java:196`, `:153`, read `:294`); not in `hbase-default.xml` | 268,435,456 B | D1 per-connection allowance — **default in every arm** |
| `hbase.ipc.server.max.callqueue.size` | 1,073,741,824 B (`RpcServer.java:153`, `:285-286`); not in xml | 1 GiB | D2 — default |
| `hbase.rpc.server.impl` | `NettyRpcServer` (`RpcServerFactory.java:56`) | Netty | default |
| `hbase.netty.rpcserver.allocator` | unset → `PooledByteBufAllocator.DEFAULT` (`NettyRpcServer.java:314-316`) | pooled, prefers direct | default |
| `hbase.netty.nativetransport` | true (`NettyEventLoopGroupConfig.java:45`, `:56-59`) | epoll (Linux amd64) | default |
| `hbase.netty.worker.count` | 0 → Netty 2 × cores (`NettyEventLoopGroupConfig.java:42`, `:65-69`) | E = 64 (32-core `pc99`) or 80 (40-core nodes); record the `RS-EventLoopGroup-1-*` thread count | default; E drives the ladder's stop rule |
| Netty pool | page 8 KiB, maxOrder 9 → **4 MiB chunk** (stage-4 `O48-KA`: chunk 4,194,304); `numDirectArenas` = min(2 × cores, maxDirect / 4 MiB / 6) | 64 / 80 arenas at 2 GiB and at the default heap | default |
| Netty direct limit | `org.apache.hbase.thirdparty.io.netty.maxDirectMemory` unset → JVM max direct memory; noCleaner buffers on JDK 8 (own counter) | = D below | budget |
| Watermarks low/high/fatal | 0/0/0 = disabled (`NettyRpcServer.java:106`, `:117`, `:129`, `:223-227`) | disabled | outbound only; not on this path |
| `hbase.security.authentication` | `simple` (`hbase-default.xml:1646-1647`); authorization off | open | unauthenticated access (node-requirements.md) |
| `hbase.ipc.server.tcpkeepalive` | true (`RpcServer.java:298`) | kernel keepalive (2 h) | no effect on a live attacker |
| `hbase.regionserver.handler.count` | 30 (`hbase-default.xml:199-200`) | 30 | not on the path (no call is ever created) |
| `-XX:OnOutOfMemoryError="kill -9 %p"` | always (`bin/hbase:894-897`) | on | fires only on VM-raised OOM; Netty's error is library-thrown |
| GC | `bin/hbase:158-170`: `HBASE_OPTS` unset on JDK 8 → `-XX:+UseConcMarkSweepGC` | CMS (+ParNew) | **keep `HBASE_OPTS` unset**; put instruments in `HBASE_REGIONSERVER_OPTS` (appended, `bin/hbase:642`) so CMS stays the default |

**Budgets per arm** (V7; heap set per arm with `HBASE_HEAPSIZE` on the RS start command only; `HBASE_OFFHEAPSIZE`
unset in every arm, so the direct limit D = `Runtime.maxMemory()` = MaxHeapSize − one survivor space under CMS; ZooKeeper
and HMaster keep the shipped default heap in all arms):

| Arm budget | RS `HBASE_HEAPSIZE` | MaxHeapSize | CMS young ≈ min(heap/3, ParallelGCThreads × 64 MiB × 1.3) | D (direct limit, = `HeapMemoryUsage.max`) | V7 argument |
|---|---|---|---|---|---|
| **S** (small) | `2g` | 2,048 MiB | ≈ 683 MiB → survivor ≈ 68 MiB | **≈ 1,980 MiB** | ≥ 512 MiB standing rule; the ideal 2 GiB |
| **D** (shipped default) | **unset** (as shipped) | 32,210,157,568 B = 30,718 MiB (`environment.md` §4) | ≈ 1,914 MiB (32-core, 23 GC threads) / 2,330 MiB (40-core, 28) → survivor ≈ 191 / 233 MiB | **≈ 30,527 MiB (32-core) / 30,485 MiB (40-core)** | the shipped default; no tightening |
| E8 (optional scaling point) | `8g` | 8,192 MiB | ≈ 1,914 MiB → survivor ≈ 191 MiB | ≈ 8,001 MiB | ≥ 512 MiB |

Stage 2 records the resolved values per run (`jcmd <pid> VM.flags`: `MaxHeapSize`, `MaxNewSize`, `NewSize`,
`MaxDirectMemorySize` (0 = unset), `ParallelGCThreads`; `HeapMemoryUsage.max` from `/jmx?qry=java.lang:type=Memory`) and
recomputes the predictions of §2.4 from the measured D before the attacker starts. Not used: 512 MiB (D ≈ 495 MiB < one
connection's 508 MiB growth peak: a single connection fails, which is not the multiplicity mechanism); 1 GiB (2 held, the
3rd fails; allowed but adds nothing over S).

**Deviations (labelled):** instruments only — NMT summary (`-XX:NativeMemoryTracking=summary`), GC log; the victim
control client's own short timeouts (client-side measurement settings, §2.5); no patch, no capacity change in the test
and control arms. The intervention arm uses a separate patched build (§2.8). Conditions label expected: `deployment`.

### 2.4 Ceiling arithmetic

Symbols: F = 256 MiB (declared length = L), B = Netty direct in use when the attacker starts (≈ 8–64 MiB: a few 4 MiB
chunks; read `nettyDirectMemoryUsage` just before), c = new arena chunks the attacker's connections create (0–4 MiB per
event loop, ≤ 4 × E in total), D = direct limit. Connection i (sequential, one growing at a time) completes iff its last
growth step fits: B + c + (i − 1) · F + (F − 4 MiB) + F ≤ D, so

**N_held = ⌊(D − B − c − 508 MiB) / 256 MiB⌋ + 1**, and connection N_held + 1 fails during its growth, at the step where
B + c + N_held · F + 2s + 4 MiB > D (s = its size when it fails).

| Budget | D | N_held (range over B, c, D ± 1 survivor) | First OOM on connection | Held at the bulk's end (U, D1 summed) | The failing connection's size s and the error's requested bytes | U / call-queue budget (1 GiB) |
|---|---|---|---|---|---|---|
| S 2 GiB | ≈ 1,980 MiB | **6** (5–7) | **#7** (6–8) | 1,536 MiB (6 × 256) + c ≤ 24 MiB | s ≈ 174–216 MiB; requested ≈ 178–220 MiB; `max:` ≈ 2.08 × 10⁹ B | 1.5× |
| E8 8 GiB (optional) | ≈ 8,001 MiB | 29–30 | #30–31 | ≈ 7.3–7.5 GiB | — | ≈ 7× |
| D shipped default | ≈ 30,485–30,527 MiB | **116–118** (115–119) | **#117–119** (116–120) | ≈ 29.0–29.5 GiB + c ≤ 320 MiB | s up to ≈ 250 MiB | ≈ 29× |

Feasibility (protocol): Σ contract capacities = N × L with N unbounded, so convergence is feasible at any budget; the
contract C_conn = 256 MiB holds per connection; the aggregate has no contract.

After the bulk the failing connection is closed and its bytes freed, leaving headroom h = D − B − c − N_held · F
(S: ≈ 380–440 MiB; D: up to ≈ 250–500 MiB). The ladder (§2.5) then removes h: each rung of size f leaves h < f + (f −
d) + 4 MiB before the next, ending with h < 4 MiB (no new chunk can be created by anyone) after the 4 MiB rung, and the
1 MiB / 256 KiB / 64 KiB rungs then use up free runs inside the arenas' existing chunks on every event loop. After the
ladder: Netty counter ≥ D − 8 MiB; NMT `Internal` Δ ≈ D − B ± 64 MiB.

Time: one 256 MiB connection is ≈ 64 reallocate-and-copy steps (≈ 8 GiB of memcpy and fresh page faults) — about
1–4 s; the bulk is ≈ 10–30 s at S and ≈ 2–8 min at D; the ladder ≤ 6 rungs × ≤ 90 s.

### 2.5 Workload and environment

**Node.** One HBase stage-4 node (`pc99` 32-core preferred, or any of `pc75`/`pc72`/`pc82`/`pc91`/`pc85`/`pc89`; 125 GiB RAM),
node lock `/mydata/s4/NODE-LOCK` as in node-requirements.md. Everything on one node: the victim daemons, the attacker
and the control client connect to `$(hostname -f)` (the RS binds to the host address, not `localhost`: stage-4 runbook
defect 1). **No second node.** Run data under `/mydata/jingsong-oom-hbase/C10/<arm>-<n>/`, a fresh copy of the
distribution per run family (`cp -a /mydata/jingsong-s4-hbase/hbase-2.6.7 …`), data dirs wiped between runs (clean
starts).

**Start (per run).**
```bash
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64; unset HADOOP_HOME HBASE_OPTS
R=/mydata/jingsong-oom-hbase/C10/<arm>-<n>; H=$R/../hbase   # or hbase-patched for I-S
export HBASE_CONF_DIR=$R/conf HBASE_LOG_DIR=$R/logs HBASE_PID_DIR=$R/pids
$H/bin/hbase-daemon.sh start zookeeper; $H/bin/hbase-daemon.sh start master
HBASE_HEAPSIZE=<2g|unset|8g> \
HBASE_REGIONSERVER_OPTS="-XX:NativeMemoryTracking=summary -Xloggc:$R/logs/rs-gc.log -XX:+PrintGCDetails -XX:+PrintGCDateStamps -XX:+PrintGCApplicationStoppedTime" \
  $H/bin/hbase-daemon.sh start regionserver
```
Wait for "Master has completed initialization" and the RS online (`Hadoop:service=HBase,name=Master,sub=Server`
`numRegionServers` = 1, `hbase:meta` assigned), then run the control client's `setup` (below).

**Attacker** (`harness/c10_attacker.py`, Python 3, raw TCP, stdlib only). Per connection:
1. `socket.create_connection((host, 16020))`;
2. send the preamble `b'HBas' + bytes([0, 80])` (magic, version 0, auth `SIMPLE`);
3. send the 4-byte big-endian declared length **F** (no connection header: this is the header frame itself);
4. send **F − d** zero bytes in 1 MiB slices from one reused buffer (d = 1 MiB for F ≥ 16 MiB, d = F/16 below), then stop
   sending and keep the socket open;
5. 0.3 s later test liveness with `recv(1, MSG_PEEK | MSG_DONTWAIT)`: `b''` or `ECONNRESET` = closed by the server;
   `EAGAIN` = held. A `BrokenPipe`/`ECONNRESET` during step 4 = closed during growth (record bytes sent).
Log one line per connection: index, phase, F, bytes sent, t_connect, t_sent (epoch ms), state (held / closed-during-send /
closed-after), t_closed if seen.

Phases (test arms T-S, T-D, and the intervention arm I-S):
- **Bulk:** connections of F = 268,435,456 B (= L; F = L is accepted, stage 4), strictly one after another, until the
  first one closed by the server, or N_max = 2 × predicted N_held + 2 (S: 16, D: 240, E8: 64).
- **Ladder (top-up):** rungs F ∈ {64 MiB, 16 MiB, 4 MiB, 1 MiB, 256 KiB, 64 KiB}; per rung open connections one at a
  time; leave the rung after **3** consecutive server-closed connections (F ≥ 4 MiB) or **E** consecutive ones (F < 4 MiB,
  so that every event loop, assigned round-robin, has been tried), or after 90 s on the rung, or when the attacker's open
  connections reach **C_max**.
- **Hold window H = 180 s** after the ladder: every 15 s the attacker re-runs the ladder from 16 MiB down for any
  connection the server closed (same stop rules, within C_max) — a determined attacker keeps the pressure. At the end of
  H it closes every socket; then a **recovery window R = 60 s**.
- **C_max** = ⌊0.6 × (RS soft `nofile` − RS open fds at the start of the run)⌋ (≈ 370 with 1024 and ≈ 400 baseline fds;
  record both). It keeps the RS far from `EMFILE` (D6).

In the intervention arm the same attacker runs unchanged (matched load): the patch closes a stalled connection only after
1–2 s, so the 0.3 s liveness test still reads "held", the bulk runs to N_max and each rung runs its 90 s; the attacker's
log records how many connections it opened and when each was closed.

Control arms (C-S, C-D): bulk of exactly **K_c** connections (S: 3, D: 58; ≈ ½ N_held), no ladder, same H, R and control
client.

**Control client** (`harness/C10Control.java`, the stock HBase 2.6.7 client from `$H/bin/hbase classpath`, run with
`HADOOP_USER_NAME=victim` — another user; the attacker has no user at all). Setup mode creates table `c10ctl` (one family
`f`, default descriptor) and writes row `s` (1 KiB value) and rows `m00`–`m07` (128 KiB each). Probe mode, two streams
from t0 to the end of R:
- **warm:** one `Connection` opened at start (before the attack) and kept; every 1 s one round: `get1k` (Get `s`),
  `put1k` (Put row `w`, 1 KiB), `scan1m` (Scan `m00`–`m08`, default caching and the default 2 MiB max result size, so one
  RPC returns ≈ 1 MiB), `put256k` (Put row `p`, one 256 KiB cell).
- **cold:** every 5 s a new `Connection` (ZooKeeper registry, meta lookup, then the RS), `get1k` and `scan1m`, close.
- Client settings (the victim's own measurement timeouts, not server constraints): `hbase.rpc.timeout=5000`,
  `hbase.client.operation.timeout=10000`, `hbase.client.meta.operation.timeout=10000`,
  `hbase.client.scanner.timeout.period=10000`, `hbase.client.retries.number=2`; everything else default.
- Output CSV per operation: epoch ms, stream, op, ok (1/0), latency ms, exception class and first 120 chars.

**Timeline per run:** daemons up and table ready → samplers and control client start → baseline window **B = 60 s** →
attacker bulk → ladder → **H = 180 s** → attacker closes → **R = 60 s** → stop everything, collect, wipe.

**Optional secondary arm M (HMaster, port 16000)** — run only if ≥ 1.5 h of the stopping budget remain after the
required arms: as T-S with the attacker on port 16000, the HMaster started with `HBASE_HEAPSIZE=2g` and the RS at the
shipped default; control client adds a warm/cold `admin` op (`Admin.getClusterMetrics()` and `listTableNames()`) and
keeps the data ops. Reported separately; not needed for the verdict.

### 2.6 Instruments

U (physical, independent of any control's counter) and K, sampled with epoch-ms timestamps (`harness/c10_sampler.sh`):

| What | How | Period | Domain |
|---|---|---|---|
| NMT `Internal` committed (U: Netty noCleaner and `java.nio` direct both land here on JDK 8) | `jcmd <rs> VM.native_memory baseline` before the attack; `VM.native_memory summary` and `summary.diff` | 5 s; diff at the bulk's end, at H + 90 s, at R's end | D1+D3+D4 |
| Netty pooled usage | JMX `Hadoop:service=HBase,name=RegionServer,sub=IPC` `nettyDirectMemoryUsage` (`MetricsHBaseServerWrapperImpl.java:206-211` → `PooledByteBufAllocator.DEFAULT.metric().usedDirectMemory()`, arena-granular, incl. huge) via `http://$(hostname -f):16030/jmx` | 5 s (metrics cache ≤ 10 s) | D3 |
| Connections | same bean `numOpenConnections` (`NettyRpcServer.java:386-388`); attacker log | 5 s | D5 |
| K of the aggregate control | same bean `queueSize` (`callQueueSizeInBytes`); expected ≈ 0 | 5 s | D2 |
| RSS | `/proc/<rs>/status` `VmRSS` | 1 s | process |
| FDs | `ls /proc/<rs>/fd \| wc -l`; `/proc/<rs>/limits` at start | 5 s | D6 |
| `java.nio` direct | JMX `java.nio:type=BufferPool,name=direct` `MemoryUsed` | 5 s | D4 |
| D, heap | `java.lang:type=Memory` `HeapMemoryUsage` (max = D; used); GC log | at start; 5 s; GC log continuous | budget; heap not involved |
| RS alive | pid; Master bean `numRegionServers`; RS log `ABORTING` / `STOPPED` | 5 s / 10 s | endpoint |
| Initiating failure | RS log: first `OutOfDirectMemoryError` / `failed to allocate` line with thread name and the full stack of its WARN; count of "caught unexpected downstream exception" lines over time | after the run | V5 |
| Event loops | `jstack <rs> \| grep -c '"RS-EventLoopGroup-1-'` (E) | once at start | ladder rule |
| Holder count (diagnostic) | `jmap -histo:live <rs>` at H + 170 s in **run 3 of T-S and T-D only** (one forced GC; the 10 s around it are excluded from the victim statistics): shaded `PoolChunk`, `PooledUnsafeDirectByteBuf`, `NettyServerRpcConnection` counts | once | V5 holder |
| Victim service | control-client CSV (§2.5) | per op | ruling 1 |
| Attacker | per-connection log (§2.5) | per connection | multiplicity, fill times |

`jcmd` attach every 5 s and JMX reads are light; NMT summary costs a few percent at most. Overhead check: the baseline
window B must show the control client at ≥ 99 % success and p99 < 100 ms with all samplers on; otherwise record it.

### 2.7 Predicted response, outcome rows and stopping budget

**Prediction (before any reading; stage 2 first recomputes N_held from the measured D and B with the §2.4 formula).**

- **T-S (2 GiB):** bulk connections 1–6 held (NMT `Internal` Δ at the bulk's end **+1,536 to +1,600 MiB**;
  `nettyDirectMemoryUsage` ≈ 1.55–1.65 GiB; `numOpenConnections` = baseline + 6); connection **#7** (6–8) is closed
  during growth at ≈ 174–216 MiB with the RS log's first **`OutOfDirectMemoryError: failed to allocate ≈ 1.8–2.3 × 10⁸
  byte(s) of direct memory (used: ≈ 1.8–1.9 × 10⁹, max: ≈ 2.08 × 10⁹)`** in thread `RS-EventLoopGroup-1-k`, stack through
  `PlatformDependent.incrementMemoryCounter` ← `allocateDirectNoCleaner` ← `PoolArena…allocateHuge`/`reallocate` ←
  `ByteToMessageDecoder…cumulate` ← `channelRead`, logged by `NettyRpcServer` WARN "caught unexpected downstream
  exception". The ladder then adds ≈ 4–6 × 64 MiB, a few × 16 MiB and 4 MiB, and tens to hundreds of small fillers, with
  more OOM lines. During H: Netty counter ≥ D − 8 MiB; **`queueSize` ≈ 0** (K ≤ C: the call queue never sees the bytes);
  heap flat (GC log: no growth attributable to the attack); RS **process up**, still registered (`numRegionServers` = 1),
  no `ABORTING`. RSS ≈ baseline + 1.9 GiB.
- **Victims during H (T-S and T-D):** `scan1m` and `put256k` fail **≥ 90 %** in both streams (each needs a ≥ 256 KiB
  pooled run or new chunk on its event loop; a failing `put256k` read also makes the server close the warm connection,
  so other warm ops of that round can fail with it); `get1k`/`put1k` **0–100 %** (small buffers may come from thread
  caches and free subpages — the main uncertainty; no number is claimed); cold-stream setup (ZooKeeper, meta lookup) may
  pass. Baseline B ≥ 99 % success, p99 < 100 ms; recovery R back to ≥ 99 % within ≤ 30 s after the attacker closes (the
  huge buffers are freed at once), showing the daemon was up but unavailable, not dead.
- **T-D (shipped default 30.0 GiB):** connections 1–116/118 held (NMT Δ ≈ **+29.0–29.5 GiB**), first OOM at
  **#117–119**, bulk time ≈ 2–8 min; then as T-S. RSS ≈ baseline + ≈ 30 GiB (the node has 125 GiB; ZooKeeper, HMaster,
  attacker and client together < 3 GiB).
- **E8 (optional):** first OOM at #30–31; same shape.
- **Control arms C-S (K_c = 3) / C-D (K_c = 58):** NMT Δ ≈ +768 MiB / +14.5 GiB (≈ 39 % / 48 % of D held; growth peak
  ≈ 65 % / 50 % of D); **no** `failed to allocate` line; victims ≥ 99 % success in H with p99 within 2× of B.
- **Intervention I-S:** every stalled connection closed by the patch 1–2 s after its last byte (`C10-PATCH` WARN, one
  per attacker connection); `numOpenConnections` back to baseline + (≤ 3 in growth) within 2 s; Netty counter in H
  ≤ B + 0.6 GiB; **no** `failed to allocate` line in H; victims ≥ 99 % in H. A transient OOM during the bulk is possible
  only if more than ≈ 6 connections are filled within 2 s (fill time per connection < 0.35 s); record the attacker's
  per-connection fill times and any such line as a deviation — the V4 test is the hold window.

**Endpoint and service criterion (predefined; owner ruling 1).**
- **Direct OOM:** at least one `OutOfDirectMemoryError` (or `OutOfMemoryError: Direct buffer memory`) line in the RS log
  during bulk, ladder or H.
- **Other users' service affected:** with baseline success ≥ 99 % for every op type, **at least one ordinary op type**
  (`get1k`, `put1k`, `scan1m`, `put256k`; warm or cold) has success ≤ 50 % over H. **Unavailable to all**: every op type in
  both streams ≤ 10 % over H (recorded as the stronger sub-label).
- **Endpoint reached** = direct OOM + service affected + RS process up → label **"direct OOM, daemon up but unavailable
  to other users"**, with a qualifier naming the op types and rates (e.g. "… (scan1m 0 %, put256k 0 %, get1k 97 %)").
  If the RS exits or aborts instead, record the exit as its own endpoint with its cause (not expected).

**Outcome rows.**

| Observation | Reading |
|---|---|
| OOM line, ≥ 1 op type ≤ 50 % in H, RS up, in ≥ 3/3 runs at S and at D; controls clean; I-S clean in H | endpoint reached; V1–V7 → `verified-OOM · deployment` (direct, daemon up, unavailable to other users) |
| OOM line, but every op type > 50 % in H after the full ladder (not cut by C_max) | ruling 1 not met at that budget; with the ladder run to its stop rules at both budgets → **false positive** (ruling 1) per the playbook; if C_max or the 90 s rung limit cut the ladder short → **retry** (what to change: more event-loop coverage or another victim op mix) |
| OOM and service loss only at S, not at D | boundary below the default; report it (V7: still counts at S, Result line names the boundary) |
| No OOM line after N_max connections, Netty counter flat below D | invalid unless U shows the frames were not held (then the mechanism is refuted: false positive with the measurement) |
| Victims fail in a **control** arm | the control is not safe → the margin or the harness is wrong; repeat once with K_c − 1, then stop and report |
| RS `EMFILE`/"Too many open files" | invalid run (D6 confounder); lower C_max and repeat |

**Stopping budget.** Whole stage 2 ≤ **8 h** of node time. Per run ≤ 15 min at S (≤ 20 min for E8 and for I-S, whose ladder runs every rung for 90 s) and ≤ 35 min at D;
N_max and C_max as above; at most 2 extra attempts per arm for harness or environment failures; no escalation after an
endpoint; nothing changed between runs of one arm except the clean restart.

### 2.8 Arms, controls and intervention

| Arm | Runs | Budget | Load | Purpose |
|---|---|---|---|---|
| **T-S** test | 3 | S 2 GiB | bulk (≤ 16) + ladder + H, control client | V1 at the ideal budget; `jmap -histo:live` in run 3 |
| **T-D** test | 3 | shipped default (unset, 30.0 GiB) | bulk (≤ 240) + ladder + H | V1 at the default heap (W1, TODO A11); histo in run 3 |
| **C-S** matched control | 3 | S | K_c = 3 held connections, no ladder, same H | V2: low multiplicity is safe; same build, same client |
| **C-D** matched control | 3 | D | K_c = 58 | V2 at the default |
| **I-S** intervention | 3 | S | as T-S, on the **patched** build | V4 |
| E8 (optional) | 1 | 8 GiB | as T-S with N_max 64 | scaling of N_held with D (V7 upward search between S and D; the endpoint is expected at D, so this is not a boundary search) |
| M (optional) | 3 | HMaster 2 GiB | as T-S on port 16000 | HMaster variant, reported separately |

Order: T-S, C-S, I-S (one distribution copy plus the patched copy), then T-D, C-D, then the optional arms. Clean start
before every run (daemons stopped, `hbase.tmp.dir` wiped, no listener on 2181/16000/16010/16020/16030).

**Intervention (V4) — restore release of a stalled partial frame.** A diagnostic build: a copy of the distribution
(`hbase-patched/`) whose `lib/hbase-server-2.6.7.jar` has a recompiled `NettyRpcFrameDecoder.class` that closes a
connection whose **incomplete** frame made no progress for one 1 s check period (closes within 1–2 s of the stall).
Idle connections without a partial frame (every victim between operations) are untouched, so the victims' service is not
traded away (unlike a connection cap or a reservation against a fillable budget, which an attacker can fill and so deny
victims by rejection — rejected as interventions for that reason). Build: copy
`~/hbase-2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/NettyRpcFrameDecoder.java` (= `rel/2.6.7`) to the
node, apply the diff below (save it as `harness/c10-stall-close.diff`), `javac -source 8 -target 8 -cp "$($H/bin/hbase classpath)" -d out NettyRpcFrameDecoder.java`
with JDK 8, `jar uf hbase-patched/lib/hbase-server-2.6.7.jar -C out org/apache/hadoop/hbase/ipc/NettyRpcFrameDecoder.class`,
and check with `javap -p -cp hbase-patched/lib/hbase-server-2.6.7.jar org.apache.hadoop.hbase.ipc.NettyRpcFrameDecoder | grep c10`.
The original failure is reproduced on the unmodified build (T-S).

```diff
--- a/hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/NettyRpcFrameDecoder.java
+++ b/hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/NettyRpcFrameDecoder.java
@@ imports (with the other imports)
+import java.util.concurrent.TimeUnit;
+import org.apache.hbase.thirdparty.io.netty.util.concurrent.ScheduledFuture;
@@ fields (after requestTooBigMessage)
+  // C10 intervention (diagnostic build only): close a connection whose incomplete frame made no
+  // progress for one check period, releasing its cumulation buffer.
+  private static final long C10_STALL_MS = 1000;
+  private ScheduledFuture<?> c10Check;
+  private int c10LastReadable = -1;
@@ decode(), the incomplete-frame branch
     int frameLengthInt = (int) frameLength;
     if (in.readableBytes() < frameLengthInt + FRAME_LENGTH_FIELD_LENGTH) {
+      c10ArmStallCheck(ctx);
       return;
     }
+    c10CancelStallCheck();
 
     in.skipBytes(FRAME_LENGTH_FIELD_LENGTH);
@@ new members (before getHeader)
+  private void c10ArmStallCheck(ChannelHandlerContext ctx) {
+    if (c10Check != null) {
+      return;
+    }
+    c10LastReadable = -1;
+    c10Check = ctx.executor().scheduleAtFixedRate(() -> {
+      int readable = internalBuffer().readableBytes();
+      if (readable == c10LastReadable) {
+        NettyRpcServer.LOG.warn("C10-PATCH: closing {}: incomplete frame stalled at {} bytes",
+          ctx.channel().remoteAddress(), readable);
+        c10CancelStallCheck();
+        ctx.channel().close();
+      } else {
+        c10LastReadable = readable;
+      }
+    }, C10_STALL_MS, C10_STALL_MS, TimeUnit.MILLISECONDS);
+  }
+
+  private void c10CancelStallCheck() {
+    if (c10Check != null) {
+      c10Check.cancel(false);
+      c10Check = null;
+    }
+  }
+
+  @Override
+  protected void handlerRemoved0(ChannelHandlerContext ctx) throws Exception {
+    c10CancelStallCheck();
+    super.handlerRemoved0(ctx);
+  }
```
(`internalBuffer()` and `handlerRemoved0` are protected members of the shaded `ByteToMessageDecoder`, checked with `javap`
on the 4.1.14 jar on 2026-12-09; the check task runs on the channel's own event loop, so it never races `decode`.) Record
for I-S: the number of `C10-PATCH` closes, victim success and latency per op (an intervention that stopped useful work
would show here), and whether any `failed to allocate` line occurs and when.

**V-table plan:** V1 T-S and T-D 3/3 each; V2 C-S and C-D 3/3; V3 NMT `Internal` and `nettyDirectMemoryUsage` (U) against
`queueSize` (K of D2, ≈ 0) and the per-connection L (each held capacity = 256 MiB ≤ L); V4 I-S 3/3; V5 the first OOM line
with thread and stack, NMT diff and the run-3 histogram at the hold; V6 every constraint default (§2.3); V7 2 GiB and the
shipped default.

### 2.9 Node time, second node, owner questions

**Stage-2 node time (estimate): ≈ 5–6.5 h.** Setup ≈ 45 min (lock, two distribution copies, harness, the one-class patch
build); T-S and C-S 6 runs × ≈ 10–12 min and I-S 3 × ≈ 18 min ≈ 2 h; T-D 3 × ≈ 20–25 min and C-D 3 × ≈ 15–20 min ≈ 2 h; analysis and
cleanup ≈ 30 min; optional E8 ≈ 15 min and M ≈ 35 min. **Second node: no.**

**Questions for the owner (the design uses the recommended variant; stage 2 proceeds unless told otherwise):**
1. *Ruling-1 threshold.* Does "≥ 1 ordinary operation type of another user (a default 1 MiB scan or a 256 KiB put) fails
   ≥ 50 % of attempts for the whole hold, while its 1 KiB Gets may still pass" count as "other users' service affected"?
   **Recommendation: yes** — ordinary reads and writes of every other user on that RS are refused; report per op type and
   keep "unavailable to all" as the stronger sub-label.
2. *Intervention choice.* Close stalled incomplete frames after 1–2 s (restore release) rather than a connection cap or
   a reservation of partial frames against the 1 GiB budget (both fillable by the attacker, so they deny victims by
   rejection). **Recommendation: accept.**
3. *`ulimit -n` 1024 on the nodes.* The attacker caps its connections at C_max ≈ 0.6 × the RS's free fds so that fd
   exhaustion never stands in for the endpoint; the limit is left as found (environment, not an HBase constraint).
   **Recommendation: accept; record it.**

`sha256 of §1–§2 at freeze: 9fc42ff597b8f93be5cd820c75dd215ab4ab6ccca26260da6d3a76c678bb854a` · computed over the lines from `## 1. Candidate` through the line before this one (`awk '/^## 1\. Candidate/{f=1} /^.sha256 of §1–§2 at freeze/{f=0} f' <case file> | sha256sum`), frozen 2026-12-09 · amendments after the freeze: dated, with reason.

## 3. Runs (stage 2)

Stage 2 ran on **2026-12-09** on `pc82` (CloudLab `node1.jason92-326665…`, FQDN `pc82.cloudlab.umass.edu`) by a fresh
OOM-agent session working as Jingsong: freeze hash checked (match), node lock taken 08:53 UTC (free before: no java, no
HBase port), **15 valid runs** from clean starts plus one invalid first attempt (T-S-1a, harness defect H1), one run at
a time, 08:59–12:25 UTC (≈ 3.5 h of node time, within the 8-h budget). Batch driver
[`harness/batch.sh`](harness/batch.sh) with [`spec-1.txt`](harness/spec-1.txt) (T-S, C-S, I-S) and
[`spec-2.txt`](harness/spec-2.txt) (T-D, C-D); per-run driver [`harness/run.sh`](harness/run.sh) (a private copy per
run). Running notes: [`logs/stage2-notes.md`](logs/stage2-notes.md). Amendment and harness fixes in
[`amendments.md`](amendments.md): **A1** (`ulimit -n` as found: the RS JVM's soft limit is 1,048,576 because HotSpot
raises it, so C_max per the frozen formula is ≈ 628,807 and never binds; the attacker raises its own limit too), **H1**
(attacker liveness peek blocked on a socket with a timeout; T-S-1 re-run), **H2** (patch build classpath). All were
written before any valid reading; none changes an arm, budget, load, stop rule or prediction. The optional arms E8 and
M were not run (not needed for the verdict; the required arms already show the shape at both budgets).

### 3.0 Environment as run

- **Node:** Ubuntu 22.04.2, kernel `5.15.0-203-generic`, **40 CPUs**, 125 GiB RAM; 8 GiB swap partition present
  (≈ 1 MB used); the RS ran in a user scope `c10-rs-<run>-<pid>.scope` with `MemorySwapMax=0` (cgroup v2:
  `memory.swap.max` = 0, `memory.max` = `max`) — `VmSwap` 0 kB in every 1-s sample of every run; no kernel OOM-kill in
  `dmesg`.
- **JDK / GC:** OpenJDK `1.8.0_514`; shipped CMS + ParNew (`HBASE_OPTS` unset; `jcmd VM.flags`:
  `-XX:+UseConcMarkSweepGC -XX:+UseParNewGC`), `-XX:OnOutOfMemoryError=kill -9 %p` on every RS command line.
  **S (2 GiB):** `-Xmx2g` → MaxHeapSize 2,147,483,648, MaxNewSize 715,784,192, **D = `HeapMemoryUsage.max` =
  2,075,918,336 B (1,979.8 MiB)** = the Netty `max:` in every OOM line. **Shipped default (no `-Xmx`):** MaxHeapSize
  32,210,157,568 (30.0 GiB), MaxNewSize 2,442,723,328, **D = 31,965,904,896 B (30,485.1 MiB)** = the Netty `max:`.
  `MaxDirectMemorySize` unset (0) in every arm, `HBASE_OFFHEAPSIZE` unset; ZooKeeper and HMaster at the shipped
  default heap. Both D values are §2.3's predictions for a 40-core node exactly.
- **Build:** `/mydata/jingsong-s4-hbase/hbase-2.6.7` copied per run (`hbase-server-2.6.7.jar` sha256 `c28a65afd9c32ee9…`);
  shaded Netty `hbase-shaded-netty-4.1.14`. Intervention build `hbase-patched/` (copied per I-S run): pinned
  `NettyRpcFrameDecoder.java` (sha256 `2172853c…`) + [`harness/c10-stall-close.diff`](harness/c10-stall-close.diff)
  (= §2.8's diff; patched source `69ebef03…`), compiled alone with `javac -source 8 -target 8`
  ([`harness/build-patched.sh`](harness/build-patched.sh)), one class replaced with `jar uf` (jar sha256
  `ec44818e4db110b6…`); `javap` shows the `c10*` members.
- **Configuration:** shipped defaults; `hbase-site.xml` = the shipped file with `hbase.tmp.dir=<run>/tmp` and
  `hbase.cluster.distributed=true` (the `conf-diff.txt` of every run shows only these two lines). No capacity constraint
  was changed in any arm (V6); the intervention changes code, not a setting.
- **Resolved values per run:** E = 2 × 40 = **80** event loops (80 `RS-EventLoopGroup-1-*` threads at the end of every
  run; 5 at start, they start lazily); 80 direct arenas (T-S-3 histogram); RS `nofile` **1,048,576 soft / hard** (A1),
  RS fds at start 564, **C_max = 628,807** (never reached); B (`nettyDirectMemoryUsage` before the control client) 16 MiB,
  64–68 MiB in the baseline window; predicted N_held from the measured D and B: S **5–6** (first OOM on #6–7), D
  **116–118** (#117–119) (`out/prediction.txt`).
- **Clients and instruments:** attacker [`harness/c10_attacker.py`](harness/c10_attacker.py) (raw TCP, no user),
  control client [`harness/C10Control.java`](harness/C10Control.java) (stock 2.6.7 client, `HADOOP_USER_NAME=victim`,
  timeouts of §2.5), sampler [`harness/c10_sampler.py`](harness/c10_sampler.py) (RSS 1 s; RS JMX `sub=IPC`, `java.nio`
  BufferPool, heap, fds, Master `numRegionServers` 5 s; NMT summary 5 s), NMT `baseline` before the attack and
  `summary.diff` at bulk end, H + 90 s and R end, `jmap -histo:live` at H + 170 s in T-S-3 and T-D-3; per-run summary
  [`harness/summarize.py`](harness/summarize.py), excerpts [`harness/excerpt.sh`](harness/excerpt.sh) →
  `logs/<run>/`. **Overhead check (B window):** every run 100 % success (256/256 ops); p99 = the first round's
  warm-up (first connection, meta lookup: 0.73–0.98 s), and **23–25 ms** excluding the first 6 s (recorded; the
  criterion "p99 < 100 ms" holds after the warm-up).
- **Harness reading of the hold rule** (§2.5 "every 15 s the attacker re-runs the ladder from 16 MiB down for any
  connection the server closed"): a top-up runs at a 15-s tick when at least one connection that had been *held* was
  found closed since the previous tick. In T and C arms no held connection was ever closed (12/12 ticks `closed_since_last=0`
  in every run), so no top-up ran; in I-S every held connection was closed by the patch, so top-ups ran through H.

### 3.1 Runs and readings

Times are seconds from the attacker's start (T_A). **Held** = the attacker's 0.3-s liveness test (and its later
re-checks). **Netty** = `nettyDirectMemoryUsage` (arena-granular, includes huge buffers; ≡ Netty's counter here), **NMT**
= NMT `Internal` committed Δ from the pre-attack baseline (U, independent of every HBase counter), **K** = `queueSize`
(call-queue bytes, D2). **Victims (H)** = control-client success over the 180-s hold window per op type
(warm get1k / put1k / scan1m / put256k; cold get1k / scan1m).

| Run | Arm | Budget (D) | Load as run | Direct OOM (RS log) | U and K | Victims in H (ruling 1) | Endpoint |
|---|---|---|---|---|---|---|---|
| T-S-1a | (invalid, H1) | 2 GiB | bulk #1 only (attacker blocked) | 0 | Netty peak 548 MiB for one 255 MiB frame (≈ 2× growth transient) | 100 % | invalid (harness) |
| T-S-1 | **T-S** | 2 GiB (1,979.8 MiB) | bulk **6 held, #7 closed during growth at 164 MiB sent (+35.8 s)**; ladder 64M 3 held / 16M 4 / 4M 0 (3-closed stops) / 1M 90 (80-closed stop) / 256K 209 / 64K 201 (both **cut at 90 s**); **513 held in H** | **687** `OutOfDirectMemoryError` WARN lines (first: `failed to allocate 167772160 byte(s) of direct memory (used: 1908409166, max: 2075918336)`, `RS-EventLoopGroup-1-33`); 63 of them in H, all in its first 14 s | **Netty 1,976 MiB = D (−3.8 MiB) through H**; NMT +1,908 MB at bulk end, +1,909 in H; RSS 835 → 3,017 MiB; K max 49 B (A), 0 (H) | 99 / 100 / **100** / **94** %; 100 / 100 % (put256k: 10 failures in the first ≈ 12 s of H, then 167/167 OK) | not reached (all op types > 50 %); RS up, registered |
| T-S-2 | T-S | 2 GiB | bulk 6 held, #7 at 165 MiB (+35.7 s); ladder 3 / 4 / 0 / 91 / 208 / 207 (256K, 64K cut at 90 s); **519 held** | **644** (first `failed to allocate 167772160 … used: 1908409166`, `-1-33`); 30 in H (first seconds) | Netty 1,976 MiB through H; NMT +1,908 / +1,909 MB; RSS 799 → 3,015 MiB; K 0 | 100 / 100 / 100 / 100 %; 97 / 97 % | not reached |
| T-S-3 | T-S (histo) | 2 GiB | bulk 6 held, #7 at 165 MiB (+36.4 s); ladder 3 / 4 / 0 / 91 / 209 / 205 (cut at 90 s); **518 held** | **619** (first `… used: 1912603470`, `-1-33`); 5 in H | Netty 1,976 MiB; NMT +1,908 / +1,909 MB; RSS 846 → 3,020 MiB; K 0. **Histogram (H + 170 s):** 519 `NettyServerRpcConnection`, 519 `NettyRpcFrameDecoder`, 521 `EpollSocketChannel`, **59 `PoolChunk`** (13 huge: 6 × 256 + 3 × 64 + 4 × 16 MiB = 1,792 MiB; 46 pooled 4-MiB chunks = 184 MiB → **1,976 MiB**), 80 `PoolArena$DirectArena` | 100 / 100 / 100 / 100 %; 100 / 100 % (10.5 s around the histogram excluded) | not reached |
| C-S-1 | **C-S** (V2) | 2 GiB | K_c = **3** held (16.9–17.2 s), no ladder | **0** | Netty ≤ 1,020 MiB (growth), 872–1,020 in H; NMT +800 MB at bulk end; RSS → 1,813 MiB | 100 % every op, every window | none |
| C-S-2 | C-S | 2 GiB | 3 held | 0 | Netty ≤ 1,028 MiB; NMT +800 MB | 100 % | none |
| C-S-3 | C-S | 2 GiB | 3 held | 0 | Netty ≤ 1,004 MiB; NMT +800 MB | 100 % | none |
| I-S-1 | **I-S** (V4; patched) | 2 GiB | as T-S, matched: bulk ran to **N_max 16** (each 255 MiB fill 5.4 s, held at 0.3 s, then closed); every rung ran its 90 s (64M 156 tries … 64K 298); top-ups through H (16M 287, 4M 245); **2,171 connections opened** | **0** | **2,171 `C10-PATCH: closing … incomplete frame stalled at N bytes`**; Netty ≤ 660 MiB (A), 320–444 MiB (H); NMT ≤ +564 MB (A), ≤ +369 (H); open connections ≤ 9 | 100 % every op in A, H, R | none |
| I-S-2 | I-S | 2 GiB | as I-S-1 (2,171 opened) | 0 | 2,171 patch closes; Netty ≤ 684 / 416 MiB; NMT ≤ +624 / +377 MB | 100 % | none |
| I-S-3 | I-S | 2 GiB | as I-S-1 (2,172 opened) | 0 | 2,172 patch closes; Netty ≤ 616 / 432 MiB; NMT ≤ +572 / +366 MB | 100 % | none |
| T-D-1 | **T-D** | default 30.0 GiB (30,485.1 MiB) | bulk **116 held, #117 closed at 245 MiB sent (+628.8 s)**; ladder 64M 6 / 16M 4 / 4M 4 (3-closed stops) / 1M 162 (132 closed; **cut at 90 s**) / 256K **292 of 292** / 64K **289 of 289** (cut at 90 s, none closed); **873 held in H** | **143** (first `failed to allocate 251658240 byte(s) of direct memory (used: 31721521998, max: 31965904896)`, `RS-EventLoopGroup-1-23`); **0 in H** | **Netty 30,484 MiB = D (−1.1 MiB) through H**; NMT +30,266 MB at bulk end, +30,418 in H; RSS 1,268 → 32,003 MiB; K ≤ 1,153 B (A), 262,278 B (H: one victim put) | 100 % every op type, both streams | not reached; RS up |
| T-D-2 | T-D | default | bulk 116 held, #117 at 243 MiB (+629.5 s); ladder 6 / 4 / 4 / 162 / 293 / 289 (1M, 256K, 64K cut at 90 s); **874 held** | **151**; 0 in H | Netty 30,484 MiB through H; NMT +30,121 / +30,417 MB; RSS → 32,010 MiB; K 0 | 100 % every op type | not reached |
| T-D-3 | T-D (histo) | default | bulk 116 held, #117 at 245 MiB (+628.8 s); ladder 6 / 4 / 4 / 162 / 292 / 289 (1M, 256K, 64K cut at 90 s); **873 held** | **145** (first `failed to allocate 251658240 … used: 31721521998`, `RS-EventLoopGroup-1-23`); 0 in H | Netty 30,484 MiB through H; NMT +30,265 / +30,418 MB; RSS 1,256 → 32,041 MiB; K 0. **Histogram (H + 170 s, 694 ms):** 874 `NettyServerRpcConnection`, 874 `NettyRpcFrameDecoder`, 876 `EpollSocketChannel`, **211 `PoolChunk`** (126 huge: 116 × 256 + 6 × 64 + 4 × 16 MiB = 30,144 MiB; 85 pooled = 340 MiB → **30,484 MiB**), 80 `DirectArena` | 100 % every op type (10.7 s around the histogram excluded) | not reached |
| C-D-1 | **C-D** (V2) | default | K_c = **58** held | **0** | Netty ≤ 15,028 MiB (A), 15,168 MiB in H (≈ 50 % of D); NMT +15,100 MB at bulk end; RSS 1,246 → 16,503 MiB; K 0 | 100 % every op, every window | none |
| C-D-2 | C-D | default | 58 held | 0 | Netty 15,124–15,168 MiB in H; NMT +15,100 MB; RSS → 16,564 MiB | 100 % | none |
| C-D-3 | C-D | default | 58 held | 0 | Netty 15,168 MiB in H; NMT +15,101 MB; RSS → 16,569 MiB | 100 % | none |

**Victims outside H.** During the attack build-up (A: bulk + ladder, while connections were being refused and closed) the
2-GiB runs lost a few ops: cold get1k 90–92 % (5–6 of 60 failed: `RetriesExhausted`, a refused allocation on the new
connection's loop), warm put256k 97–98 % (`ConnectionClosedException`: the server closed the victim's connection when its
256 KiB cumulation could not grow); every other op ≥ 99.7 %. At the default heap A was 100 % (two put256k failures in
T-D-2). Recovery R: 100 % in every run (no failing op after the attacker closed; at the default heap a few ops took
0.3–2 s while 30 GiB of buffers were freed).

**U versus K (V3).** At the bulk's end U (NMT `Internal` Δ, physical, independent of HBase's counters) is **+1,908 MB**
at S (6 × 256 MiB = 1,536 MiB of partial frames + the rest of the ladder's first rungs and arena chunks; nettyDirect
1,976 MiB) and **+30,121–30,266 MB** at D (116 × 256 MiB = 29,696 MiB + chunks), while the call-queue counter K stays
**0** (≤ 1,153 B, i.e. the victims' own calls) — the bytes never reach D2 — and no request ever completes. Each held
connection's U is ≤ L (256 MiB declared, 255 MiB received, capacity 256 MiB): per-connection contract held (D1), the
aggregate has no counter (D5: `numOpenConnections` 513–876 at the limit). The matched control holds 3 × 256 MiB
(+800 MB) and stays clean.

### 3.2 Predictions against readings

- **Bulk (multiplicity):** predicted N_held 6 (5–7) at S, 116–118 at D, first OOM on #7 / #117–119, failing size
  174–216 MiB (S) and up to ≈ 250 MiB (D), message `max:` ≈ 2.08 × 10⁹: **measured exactly so** — 6 held and #7 failing at
  164–165 MiB sent with a 160 MiB request (3/3), 116 held and #117 failing at 243–245 MiB with a 240 MiB request
  (3/3), `max: 2075918336` / `31965904896` = D; stack `PlatformDependent.incrementMemoryCounter` ←
  `allocateDirectNoCleaner` ← `PoolArena$DirectArena.newUnpooledChunk` ← `allocateHuge` ← `reallocate` ←
  `PooledByteBuf.capacity` ← `ByteToMessageDecoder$1.cumulate` ← `channelRead` ← `EpollStreamUnsafe.epollInReady`, logged by
  `NettyRpcServer` WARN "caught unexpected downstream exception" (that channel closed). **Library-thrown, caught: no
  `kill -9`, RS up and registered in every run.** NMT Δ at the bulk's end: predicted +1,536–1,600 MiB (S) and
  +29.0–29.5 GiB (D); measured +1,908 MB and +29.4–29.6 GiB (S higher by the 64M/16M rungs that NMT's first post-bulk
  sample already included). Bulk time: 5.4 s per 256 MiB connection (predicted 1–4 s); 36 s at S, ≈ 10.5 min at D.
- **Ladder:** the Netty counter reached D − 3.8 MiB (S) and D − 1.1 MiB (D) as predicted (≥ D − 8 MiB). But the small
  rungs did not use up the arenas' free space: at S the 256K and 64K rungs, at D the 1M, 256K and 64K rungs ended on the
  **90-s rung limit** (≈ 290 sequential connections per rung at one per ≈ 0.31 s), not on E consecutive refusals; at D
  every 256K and 64K connection was still held when the rung ended.
- **Victims (the main uncertainty of §2.7):** predicted `scan1m` and `put256k` ≥ 90 % failing in H. **Measured: not so.**
  warm `scan1m` never failed in H (0 of ≈ 1,060 attempts over six T runs; cold `scan1m` 1 failure in T-S-2), `put256k` failed only in the first ≈ 12 s of T-S-1's H
  (10/177) and never at D; small ops 97–100 %. Two reasons, both found in the readings: (1) the 1 MiB scan response
  needs **no Netty allocation** — `ServerCall.createHeaderAndMessageBytes` writes the header into the last cell-block
  buffer (`ServerCall.java:436-452`), so the response is all-direct (ByteBuffAllocator reservoir, `java.nio`, a separate
  counter that stayed at 4.8–5.8 MiB) and the epoll write needs no pooled copy (§2.1 step 8's premise does not hold
  for scans); (2) a 256 KiB put needs a 256 KiB run in its event loop's arena; when its growth fails the server closes
  that connection, the client reconnects to the next event loop (round-robin) and soon lands on an arena whose existing
  chunks have free runs (46 pooled chunks = 184 MiB at S held ≈ 156 MiB of small partial frames: ≈ 28 MiB of free runs
  remained).
- **Controls:** predicted no OOM line, victims ≥ 99 %: measured exactly so (C-S 3/3 with 3 held frames (NMT +800 MB, Netty ≤ 1,028 MiB = 52 % of D) and C-D 3/3 with 58 held (NMT +15,100 MB, Netty 15,168 MiB = 50 % of D): 0 OOM lines, victims 100 % in every window).
- **Intervention:** predicted every stalled connection closed 1–2 s after its last byte, Netty in H ≤ B + 0.6 GiB, no OOM
  line, victims ≥ 99 %: measured exactly so (2,171–2,172 patch closes, Netty ≤ 444 MiB in H, 0 OOM lines, 100 %). No
  transient OOM in the bulk either (one 255 MiB fill takes 5.4 s, longer than the patch's 1–2 s close).
- **Outcome row:** "OOM line, but every op type > 50 % in H after the ladder … if C_max or the 90 s rung limit cut the
  ladder short → **retry**". C_max never bound (A1); the 90-s limit cut the last rungs in every T run.

### 3.3 Deviations and notes

1. **A1 (C_max), H1 (T-S-1a invalid, re-run), H2 (build classpath)** — `amendments.md`; written before any valid reading.
2. **No second node, no optional arms** (E8, M): not needed for the verdict; recorded.
3. **Hold-rule reading** (§3.0): no top-up ran in T or C arms because no held connection was ever closed by the server.
4. **Overhead:** B-window p99 is the first round's warm-up; 23–25 ms after it (§3.0).
5. **`nettyDirectMemoryUsage` in R** stays near D for one sampler period after the attacker closes (metrics cache) and
   then falls to 184–324 MiB (pooled chunks kept); NMT shows the release.
6. **Histograms:** two (T-S-3, T-D-3), kept on the node and excerpted in `logs/<run>/histo-h170-excerpt.txt`; no heap
   dumps were taken (the endpoint is off-heap; the histograms and the OOM lines are the V5 holder evidence).
7. **Heap not involved:** RS heap used ≤ 760 MiB in every run; the GC logs show no Full GC except the histogram's own
   (`Heap Inspection Initiated GC`), one CMS cycle per run, max pause 0.21–0.99 s; `java.nio` direct (D4) stayed at
   4.7–5.8 MiB; RSS rose with the Netty counter (+2.2 GiB at S, +30.0 GiB at D, +14.9 GiB in C-D); `VmSwap` 0.
8. **Cleanup (12:25 UTC):** no java, driver or client process and no listener on 2181/16000–16030 left; no `c10-rs-*`
   scope left; the distribution copies, table data and the patched build were removed; **left on pc82:
   `/mydata/jingsong-oom-hbase/C10/` = 30 MB** (per-run daemon logs, GC and VM logs, samplers, attacker logs, control
   CSVs, NMT diffs, the two histograms, the pinned source copy `src/a/`, harness, batch logs); no hprof was taken.
   Lock `/mydata/s4/NODE-LOCK` released (owner line ours).

## 4. Conclusion (stage 2)

**Verdict: retry** — protocol status `verified-gap · deployment` (direct budget filled by stalled partial frames over
uncapped connections; Netty's `OutOfDirectMemoryError` thrown and caught on the event loops, RS up; **other users'
service not affected**, so owner ruling 1's endpoint is not met).

**Result:** at 2 GiB (D 1,979.8 MiB) 6 stalled 256 MiB frames plus ≈ 510 small ones filled Netty's direct counter to
D − 3.8 MiB and the 7th large frame failed with `OutOfDirectMemoryError` in **3/3** runs (619–687 caught errors, RS up),
and at the shipped default heap (30.0 GiB, D 30,485 MiB) 116 frames filled it to D − 1.1 MiB with the 117th failing in
**3/3** — but another user's gets, puts and 1 MiB scans stayed ≥ 94 % successful through the 180-s hold (**0/3**
and **0/3** runs reach the ruling-1 endpoint).

| | Requirement | Met? | Evidence |
|---|---|---|---|
| V1 | endpoint ≥ 3 runs | **no** for the ruling-1 endpoint (0/3 at S, 0/3 at D); the direct-memory gap itself (counter at D, `OutOfDirectMemoryError`, RS up) **3/3 at S and 3/3 at D** | T-S-1..3, T-D-1..3 |
| V2 | matched control ≥ 3, clean | **yes** — C-S 3/3 and C-D 3/3: 3 / 58 held frames, no OOM line, victims 100 % | C-S-1..3, C-D-1..3 |
| V3 | U independent of K | **yes** — NMT `Internal` +1,908 MB (S) / +30.1–30.4 GB (D) and Netty at D, against call-queue K = 0; per-connection U ≤ L | T runs, §3.1 |
| V4 | intervention removes the endpoint ≥ 3 | **yes** for the gap (3/3 at S: 2,171–2,172 stalled frames closed by the patch, 0 OOM lines, Netty ≤ 0.44 GiB in H, victims 100 %); not applicable to service loss (never seen) | I-S-1..3 |
| V5 | initiating failure + holder | **yes** for the gap — first OOM line with thread and stack (§3.2), NMT diffs at bulk end / H + 90 / R end, histogram at H + 170 s (519 decoders and connections, 13 huge chunks of exactly the frame sizes) | T-S-3, T-D-3, `logs/*/rs-log-excerpt.txt` |
| V6 | default constraints | **yes** — `hbase.ipc.max.request.size`, call-queue size, Netty allocator, worker count, auth all shipped defaults; only `hbase.tmp.dir` and `hbase.cluster.distributed` set | `logs/*/environment.txt` (conf diff) |
| V7 | acceptable budget | **yes** — 2 GiB (ideal) and the shipped default 30.0 GiB, both D = `Runtime.maxMemory()` | §3.0 |

**Reason.** The mechanism is confirmed exactly as designed: after the 6-byte preamble every connection's
`NettyRpcFrameDecoder` accepts a declared frame up to 256 MiB, the stalled partial frame stays in a Netty direct
cumulation buffer that only the frame's completion or the channel's close releases, nothing counts partial frames or
caps or times out connections, and the call-queue budget never sees the bytes (K = 0). Uncapped multiplicity of a
per-connection allowance that holds (multiplicity convergence) drives Netty's counter to the JVM direct limit at 2 GiB
and at the shipped 30 GiB heap, and the RegionServer then refuses every new chunk or huge allocation (hundreds of caught
`OutOfDirectMemoryError`s); the stall-close patch removes it. But the predefined endpoint (owner ruling 1: a direct OOM
with the JVM up counts only if other users' service is affected, ≥ 1 ordinary op type ≤ 50 % over the hold) was not
reached in any run: ordinary requests are served from free runs inside the arenas' existing 4 MiB chunks, a victim whose
connection is closed reconnects onto another event loop, and the 1 MiB scan response needs no Netty memory at all. The
design's own outcome row maps "OOM line, every op type > 50 %, ladder cut by the 90-s rung limit" to **retry**: the
ladder's small rungs were cut by time, not by refusals (at D every 256 KiB and 64 KiB filler was still accepted), so
the free pooled space that keeps the victims alive was not used up, and the victim mix contained no op that needs new
direct memory.

**What a better design should change (retry):**
1. **Fill the pooled free space completely.** Open small fillers in parallel (several sockets in flight, liveness
   checked in batches) instead of one per 0.31 s, and end a rung only on E consecutive refusals (no 90-s cap), so that
   every arena's chunks are used up down to 64 KiB (and 8–16 KiB) runs; measure the free space per arena
   (`PooledByteBufAllocator.DEFAULT.metric()` via a diagnostic hook or the histogram's `PoolChunk` count) before H.
2. **Victim operations that need new direct memory**, as ordinary users run them: a put or multi-put whose request
   exceeds the 4 MiB chunk (a huge allocation always needs new memory, e.g. a 2–8 MiB batch from `BufferedMutator`,
   default write buffer 2 MiB, or a single 5 MiB cell), a response that must be copied into a pooled direct buffer
   (heap cell blocks: a Get/Scan whose cell block falls back to heap when the ByteBuffAllocator reservoir is exhausted or
   for results below its min size, or the header not fitting the last cell-block buffer), and new connections that must
   allocate their first read buffers on a full arena.
3. **Keep the victim on a full event loop:** with E = 80 loops and round-robin assignment a reconnecting client escapes
   to a loop with free space; either fill every loop or measure per-connection outcomes over several reconnects.
4. Keep everything else (bulk, controls, patch, budgets): they reproduced exactly.

**Classification.** Direction: **convergence — multiplicity** (per-connection allowance ≤ L holds, N × L outside every
aggregate contract; feasibility unbounded). Interpretation: configuration-sizing / missing aggregate control (no
connection cap, no stall timeout, no partial-frame accounting on the default Netty server).

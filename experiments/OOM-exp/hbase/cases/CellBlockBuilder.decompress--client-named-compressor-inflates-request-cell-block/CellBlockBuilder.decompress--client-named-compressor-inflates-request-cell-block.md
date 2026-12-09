# B3 — CellBlockBuilder.decompress: a client-named compressor inflates a ≈ 2 MB request cell block to ≈ 2 GiB of RegionServer heap on the Netty event loop, charged at its compressed size  <!-- file: hbase/cases/CellBlockBuilder.decompress--client-named-compressor-inflates-request-cell-block/CellBlockBuilder.decompress--client-named-compressor-inflates-request-cell-block.md -->

| Field | Value |
|---|---|
| Case ID | `B3` = `hbase:B3` (B = bypass case; README "ID prefixes"; the number is the wave-1 rank, [`../../wave1-plan.md`](../../wave1-plan.md)) |
| From | `hbase:OC-219` of the phase 1 OOM candidate list (wave-1 rank 3; triage class B); duplicates `hbase:OC-159`, `hbase:OC-195`, `hbase:OC-221` (triage §1 group 3; coverage in §1.2) |
| Phase-1 case file | [`hbase.ipc.max.request.size-decode-maxFrameLength-2--autonomous`](../../../../capacity-enforcement-exp/hbase/stage3-ai-deep-read/jingsong/cases/hbase.ipc.max.request.size-decode-maxFrameLength-2--autonomous.md) (Jingsong, order 56; its A3 "Cell-block decompression" paragraph is the clue) |
| System / pinned source | HBase 2.6.7 (`rel/2.6.7`, commit `a1fad67`, `~/hbase-2.6.7`); built distribution `/mydata/jingsong-s4-hbase/hbase-2.6.7` (against Hadoop 3, JDK 8) on the HBase stage-4 nodes ([`../../node-requirements.md`](../../node-requirements.md)) |
| Stage 1 (design) | fresh OOM agent (stage 1), 2026-12-09 (JIRA snapshot and source reads 2026-12-09 04:45–05:00 UTC; nothing run on any node) |
| Stage 2 (verify) | fresh OOM agent (stage 2), 2026-12-09, `pc82` (05:38–07:36 UTC; 27 runs, ≈ 2.0 h of node time; amendments A1–A2 in [`amendments.md`](amendments.md), both written before the readings they affect) |
| Verdict | **true positive** — `verified-OOM · deployment` (RegionServer killed by the shipped `-XX:OnOutOfMemoryError="kill -9 %p"` in every test run: one ≈ 2.09 MB request at 2 GiB (refused single allocation) up to 5 GiB; 32 concurrent bomb connections at the shipped 30 GiB default heap (heap filled)) |
| Client type | malicious — a hand-built raw-RPC connection header names Hadoop's `DefaultCodec` as the cell-block compressor and each request carries a zlib bomb (≈ 2 GiB of zeros compressed to ≈ 2 MB) that no ordinary client would send; at the default heap the attacker also opens 32 such connections at once (deliberate volume). A careless form exists in principle (a stock client with `hbase.client.rpc.compressor` set, writing a highly compressible multi-GiB batch) but is not designed or run here (§2.1, note 9). *Checked against the trigger as run (stage 2, 2026-12-09): unchanged — every test run used the raw-socket header and the zlib bomb; the default-heap condition needed 32 concurrent bomb connections (≈ 67 MB sent).* |

## Summary

- **Conclusion (stage 2):** **true positive** (`verified-OOM · deployment`). Under the default `simple` auth, a raw-socket
  client that names `org.apache.hadoop.io.compress.DefaultCodec` as its cell-block compressor and sends one
  2,088,311-byte `AdminService.GetServerInfo` frame whose cell block is a zlib stream of 2 GiB + 1 MiB of zeros makes the
  RegionServer's Netty event loop inflate it into a doubling heap buffer. Measured per request: the old generation rises
  by **3,607.8 MiB** (= c8 + MAX = 3,577.5 MiB plus ≈ 30 MiB) while the server's own counters see 2.09 MB
  (`receivedBytes`) and 0 B of call-queue size. **2 GiB RS: killed 3/3** at +5.1–5.6 s (VM `Java heap space` →
  `kill -9`; endpoint **refused single allocation**: the next buffer, c8 = 1,603,802,112 B, is larger than the
  1,365 MiB old generation; the dump holds the live c7 = 801,901,056 B, 96 % of the heap, and the OOM thread
  `RS-EventLoopGroup-1-7` is in `ByteBufferOutputStream.allocate` ← `CellBlockBuilder.decompress`). One request also
  killed 4 and 5 GiB RegionServers (two live buffers of one request; dump at 4 GiB: c8 live) and **not 6 GiB** (inflates to
  the 2 GiB array cap, `BufferOverflowException`, error reply): single-request boundary between 5 and 6 GiB, as predicted.
  **Shipped default heap (30.0 GiB): killed 3/3** by 32 concurrent bomb connections (≈ 67 MB sent), the OOM at
  ≈ +27–160 s (`Java heap space` → `kill -9`); the dump holds **32 inflation buffers (6 × c8 + 26 × c7 = 28.4 GiB, 99.8 %
  of the heap) on 32 distinct event loops**, all in `CellBlockBuilder.decompress`. At the default heap the multiplicity search found the boundary between **4 concurrent connections (survives: 16/16 `BufferOverflowException` replies) and 8 (killed at +24.7 s)**. Matched controls (same
  header and frame size, a 2 MB cell block) and the intervention (decompressed size bounded at
  `hbase.ipc.max.request.size`, diagnostic build) had no OOM 3/3 each at both budgets. Other users: the probe's
  put/get failed from the RS exit on (connection refused), and at the default heap timed out from +40 s during the
  full-GC thrash. The HMaster runs the same code and was killed the same way at 2 GiB (side arm M).
- **Hypothesis under test (stage 1):** under the default `simple` auth any network client may name the cell-block codec
  and compressor classes in its connection header, and the RegionServer instantiates them with `Class.forName`
  (`ServerRpcConnection.java:181-205`). For every request that carries a cell block, the Netty event-loop thread that
  read the frame inflates the whole block before dispatch into a heap `ByteBufferOutputStream` that starts at 3 × the
  compressed length and only doubles, up to `Integer.MAX_VALUE − 8` (`CellBlockBuilder.java:261-305`,
  `ByteBufferOutputStream.java:39`, `:92-108`). Nothing compares the inflated size with anything: the 256 MiB
  `hbase.ipc.max.request.size` checks only the compressed frame (`NettyRpcFrameDecoder.java:78`), and the 1 GiB call-queue
  byte cap is checked (and later charged) with the compressed `buf.limit()` (`ServerRpcConnection.java:537`, `:581-591`;
  `CallRunner.java:69`). A 2,088,284-byte zlib stream of 2 GiB + 1 MiB of zeros therefore makes one event loop allocate a
  doubling chain whose last step holds **1,603,802,112 + 2,147,483,639 B ≈ 3.49 GiB** live at once (≈ 1,800 × the bytes
  any control counts); each connection runs on its own event loop (2 × CPUs of them), so concurrent connections add up.
- **Predicted endpoint:** a VM-raised `java.lang.OutOfMemoryError: Java heap space` in an `RS-EventLoopGroup-*` thread,
  which fires the shipped `-XX:OnOutOfMemoryError="kill -9 %p"` (`bin/hbase:894-897`): the **RegionServer process exits**
  (heap exit via `kill -9`), and every other user loses the RegionServer. At a **2 GiB** heap one request is enough; the
  failing allocation (the 1,603,802,112-B step) is larger than the whole old generation, so the endpoint is labelled
  **refused single allocation (`Java heap space`, one oversized request)**. One request still kills heaps up to ≈ 5 GiB
  (predicted boundary between 5 and 6 GiB). At the **shipped default heap (30 GiB on these nodes)** about 8–16 concurrent
  bomb connections are predicted to exhaust the heap (32 used): endpoint **heap exit via `kill -9`, heap filled by k
  concurrent inflation buffers**.
- **Root cause (confirmed by stage 2):** as claimed below; U (the decompression buffers, 3.5 GiB per request, 28.4 GiB
  at the default heap) is measured independently of K (2.09 MB frame per request against the 256 MiB per-request cap;
  call-queue bytes ≈ 0), and bounding the decompressed size removes the endpoint.
- **Root cause claimed:** **bypass — accounting mismatch**: both request-size controls charge the on-wire (compressed)
  bytes, while the memory the server materializes for the request is the decompressed block, sized by attacker-chosen
  content; the only bound is the 2 GiB Java array cap per buffer. Contributing: a client-chosen class with no server-side
  switch or allow-list, and the inflation running on the shared event loop before dispatch. Prior art: none on point
  (§1.4; `new` at stage 1).

## 1. Candidate

### 1.1 The candidate row (quoted from `phase1-oom-candidates.md` on 2026-12-09)

> | OC-219 | 2026-12-07 | `hbase.ipc.max.request.size-decode-maxFrameLength-2--autonomous` | autonomous | RegionServer: The client chooses a cell-block compressor in its connection header, and the server instantiates any class it names. After the size check passes, the server decompresses the cell block on the Netty event loop into a heap buffer. That buffer starts at 3x the compressed size and doubles up to 2 GiB. Neither the decompressed size nor the call-queue accounting uses the 256 MiB limit: the queue counts compressed bytes. One 256 MiB frame allocates 768 MiB of heap at once, and a few MiB of gzip reach about 3 GiB transient each. A heap OOM triggers kill -9. [details](runs/p1-hbase-2026-12-08.md#oc-219) | — | open |

Details (`runs/p1-hbase-2026-12-08.md#oc-219`), in short: holder = the heap `ByteBuffer` inside the `ByteBufferOutputStream`
of `CellBlockBuilder.decompress`, initial capacity `compressed.remaining() × 3`, doubling to `MAX_ARRAY_SIZE`; it "backs
the call's `CellScanner` … and lives until the call completes"; why nothing stops it: (1) client-chosen compressor,
`Class.forName`, no allow-list; (2) `maxRequestSize` bounds only the compressed frame, decompression runs later on the
event loop; (3) the call-queue cap counts `buf.limit()`, the compressed size. Size: "a small, highly compressible block
(deflate expands about 1000:1, so about 2 MiB) grows the buffer 1 GiB → 2 GiB. The copy holds about 3 GiB live at once …
before the 2 GiB cap throws. This can happen at once on each Netty worker thread (default worker count 0, meaning Netty's
2 x cores)."

Triage (`runs/triage-2026-12-08.md`, rank 3; §3 row; §4 note 3 "Real-bug flags"): default-reachable "yes"; single node;
RS (the HMaster runs the same code); lowest privilege "unauth. (the header names
`org.apache.hadoop.io.compress.DefaultCodec`; any method with a cell block)"; client "malicious (names a codec in a
hand-built header and sends a decompression bomb)"; "a run of zeros compresses about 1000:1, so a cell block of about
2 MiB inflates to about 2 GiB of heap on the event loop, with about 3 GiB live during the last doubling. **Size:** one
request OOMs a 1–4 GiB heap, and parallel connections multiply it. **Run:** seconds. A VM heap OOM fires
`-XX:OnOutOfMemoryError` (`kill -9`), even though `processRequest` catches `Throwable`." Real-bug flag: "`Class.forName(...)
.newInstance()` on client-supplied codec and compressor names, before authorization at defaults, with no allow-list. The
decompression has no output bound (TODO at `CellBlockBuilder.java:296-297`)." Wave-1 plan line: "client-named codec
inflates a ~2 MiB cell block to ~2 GiB on the event loop; charge is the compressed size; malicious; one request; raw RPC;
4–6 h".

**Checked against the source (§2.1), corrections and precisions to the row:**
- **The last doubling holds 1.5 GiB + 2 GiB, not 1 + 2 GiB.** The chain starts at 3C, not at a power of two: for
  C = 2,088,284 B (the zlib size of 2 GiB + 1 MiB of zeros, §2.4) the capacities are 3C·2^i = 5.97 MiB … 764.8 MiB,
  1,529.5 MiB, then `MAX_ARRAY_SIZE` (2,147,483,639 B), so the last copy holds 3,751,285,751 B (3.49 GiB) live.
- **"One request OOMs a 1–4 GiB heap"** holds (predicted up to ≈ 5 GiB with the shipped CMS collector, §2.4), but **not
  the shipped default heap** (30 GiB here): one request peaks at 3.49 GiB and then fails harmlessly with
  `BufferOverflowException` (caught, error reply). The default-heap condition needs k concurrent connections; the
  "parallel connections multiply it" clause of the triage is the default-heap design.
- **"Lives until the call completes"** applies only to a bomb that inflates to ≤ `MAX_ARRAY_SIZE`. The design's bomb
  inflates past it, so the buffer is dropped at the `BufferOverflowException` and never reaches the call queue; the
  holder is the event-loop transient (one per connection, back to back per pipelined request). The queued-call retention
  of OC-159/OC-195 is not exercised (§1.2).
- **Which `Throwable` catch.** The VM runs `-XX:OnOutOfMemoryError` at the moment it raises the error, before
  `processRequest`'s `catch (Throwable)` (`ServerRpcConnection.java:625-647`) can log it, so the catch does not save the
  process; `CallRunner`'s `checkOOME` (`CallRunner.java:163-173`) is on the handler path, not this one.

### 1.2 Duplicates and neighbours: what this design covers

| Row | Holder and trigger | Covered here |
|---|---|---|
| `OC-219` (representative) | event-loop inflation of a client-compressed request cell block; 3C start, doubling to 2 GiB; charged compressed | **yes** (primary: RS port 16020; HMaster port 16000 as a recorded side arm M) |
| `OC-221` (guided, same phase-1 file) | same holder; "one small gzip request can force ~1 GiB + 2 GiB heap transiently" | **yes** (same trigger; numbers corrected in §1.1) |
| `OC-159` (order 45, call-queue length file) | same buffer, kept by **queued** calls (300 count cap and 1 GiB byte cap count compressed bytes) | **holder yes; queue-retention arm no.** A queued call keeps the buffer only while all handlers are busy; with 30 idle handlers it is dispatched in microseconds, and the event-loop multiplicity reaches the endpoint without it. A later arm could keep handlers busy (owner question 3 in the stage-1 report) |
| `OC-195` (order 52, `currentQueueLimit` file) | same as OC-159 ("roughly 5 to 15 queued calls exhaust a typical 8 to 32 GiB heap") | as OC-159 |
| `OC-460` (rank 11), `OC-176` (rank 10) | **other holders on the same request-size path**: OC-460 = the heap the server spends on an *accepted, uncompressed* request (stage-4 order 56: one 96 MiB put OOM-killed a 2 GiB RS); OC-176 = partial frames held in Netty direct memory | **no** — kept distinct: this case's frames are ≈ 2 MB (1/128 of the cap), carry no cells the server ever applies, and the holder is the decompressed copy only |
| `OC-196` (rank 4) | the parsed protobuf `param` on the event loop | **no** — this design's param is the empty `GetServerInfoRequest` (0 bytes) |

Stage 1 changes no Status in the repository; the coordinator marks `OC-219` `picked: hbase:B3`.

### 1.3 Phase-1 case and stage 4

- **Phase-1 case:** `hbase.ipc.max.request.size-decode-maxFrameLength-2--autonomous` (constraint `hbase.ipc.max.request.size`,
  Java default 268,435,456 = `DEFAULT_MAX_CALLQUEUE_SIZE / 4`, `RpcServer.java:153`, `:196`, `:294`; no
  `hbase-default.xml` entry; check `NettyRpcFrameDecoder.java:78`). Estimate `positive`: the cap holds for the receive
  buffer of one request; its A3 lists "Cell-block decompression … grows without bound. Decompressed size is not checked
  against `maxRequestSize`. The call-queue accounting also uses the compressed size" as a path past the cap. OC-219 was
  found from that paragraph.
- **Stage 4** (`stage4-runtime-verification/jingsong/results/hbase.ipc.max.request.size-decode-maxFrameLength-2--autonomous.md`,
  2026-12-08, `pc72`): **true positive** for the receive-buffer claim (a frame of M is held at M + 4 MiB; M + 1 is refused
  after its header). It **never sent a compressed cell block**: no client named a compressor, so it says nothing about
  this holder. Its side finding (an accepted 96 MiB put OOM-killed a 2 GiB RS through `kill -9`) is OC-460's lead, not
  this case's. Useful priors: the pseudo-distributed bring-up on these nodes; the RS's first OOM showed up only as
  `Killed` in the `.out` file with nothing in the RS log, which is why §2.6 relies on the `.out` file, the heap dump and
  thread samples for V5.

### 1.4 JIRA prior art (read-only; nothing posted)

Snapshot 2026-12-09 04:50–04:56 UTC, public REST API `https://issues.apache.org/jira/rest/api/2/search`, requests ≥ 2 s
apart (3 s used). Raw JSON in [`jira/`](jira/) (`q1.json`–`q17.json`, issue files `<KEY>.json`); query script
[`jira/jq.sh`](jira/jq.sh).

| # | JQL | Hits | On point |
|---|---|---|---|
| q1 | `project = HBASE AND text ~ "cellblock" AND text ~ "decompress"` | 2 | none (HBASE-11425 off-heap read path; HBASE-3732 client-side compression option, Won't Fix) |
| q2 | `project = HBASE AND text ~ "cellBlockCompressorClass"` | 1 | none (HBASE-13216 version info in the header) |
| q3 | `project = HBASE AND text ~ "cell_block_compressor_class"` | 8 | HBASE-9681 "Basic codec negotiation" (Closed, Later) — related; rest off point |
| q4 | `project = HBASE AND text ~ "hbase.client.rpc.compressor"` | 1 | none (HBASE-22634, BufferedMutator performance) |
| q5 | `project = HBASE AND text ~ "decompression.buffersize.multiplier"` | 0 | — |
| q6 | `project = HBASE AND (text ~ "decompression bomb" OR text ~ "zip bomb" OR text ~ "compression bomb")` | 0 | — |
| q7 | `project = HBASE AND text ~ "CellBlockBuilder" AND (text ~ "OutOfMemoryError" OR text ~ "OOM" OR text ~ "heap")` | 6 | none (HBASE-28589, HBASE-15788, HBASE-27953, HBASE-21657, HBASE-28597, HBASE-26062: other paths) |
| q8 | `project = HBASE AND summary ~ "cellblock" AND (summary ~ "compress" OR summary ~ "compression" OR summary ~ "compressor")` | 0 | — |
| q9 | `project = HBASE AND text ~ "UnsupportedCompressionCodecException"` | 7 | none (API audience clean-ups) |
| q10 | `project = HBASE AND text ~ "ByteBufferOutputStream" AND (text ~ "OutOfMemoryError" OR text ~ "BufferOverflowException")` | 5 | **HBASE-14598** — related (below); rest off point |
| q11 | `project = HBASE AND (summary ~ "rpc" OR summary ~ "ipc") AND summary ~ "compression"` | 7 | HBASE-5355 "Compressed RPC's for HBase" (Implemented; the feature's origin) — related; HBASE-25640, HBASE-16126, HBASE-15530 (open, performance), HBASE-27672 (Configuration lock) — off point |
| q12 | `project = HBASE AND text ~ "Class.forName" AND (text ~ "codec" OR text ~ "compressor") AND (text ~ "security" OR text ~ "arbitrary" OR text ~ "untrusted")` | 7 | none (codec plumbing) |
| q13 | `project = HBASE AND text ~ "max.request.size" AND (text ~ "decompress" OR text ~ "compressed" OR text ~ "compression")` | 0 | — |
| q14 | `project = HBASE AND text ~ "decompress" AND (text ~ "OutOfMemoryError" OR summary ~ "OOM") AND (text ~ "rpc" OR text ~ "ipc")` | 2 | none (HBASE-11425, HBASE-4218) |
| q15 | `project = HBASE AND (text ~ "GzipCodec" OR text ~ "DefaultCodec") AND (text ~ "rpc" OR text ~ "ipc") AND (text ~ "connection header" OR text ~ "ConnectionHeader")` | 1 | none (HBASE-22634) |
| q16 | `project = HBASE AND (summary ~ "denial of service" OR summary ~ "DoS" OR text ~ "denial of service") AND (text ~ "rpc" OR text ~ "ipc")` | 8 | none on point (HBASE-13098 connection control, Not A Problem; HBASE-18072 malformed cell aborts RS, open — a different path) |
| q17 | `project = HBASE AND summary ~ "RegionServer" AND (summary ~ "OOM" OR summary ~ "OutOfMemory") AND (text ~ "request" AND text ~ "rpc") AND created >= 2015-01-01` | 2 | none (HBASE-30092 monitored-RPC call info, Patch Available; HBASE-27947 TLS) |

Closest issues, read in full (`/rest/api/2/issue/<KEY>`):

| Issue | State | What it says | Match (stage-3-a scale) |
|---|---|---|---|
| HBASE-14598 "ByteBufferOutputStream grows its HeapByteBuffer beyond JVM limitations" (2015-10-13) | Closed, Fixed 0.98.16 / 1.0.3 / 1.1.3 / 1.2.0 / 1.3.0 / 2.0.0 | A Scan response of wide rows made `checkSizeAndGrow` request an array above the VM limit → `OutOfMemoryError` → "cascading region server death". The fix caps growth at `Integer.MAX_VALUE − 8` and throws `BufferOverflowException` (the cap this case runs into; `ByteBufferOutputStream.java:39`, `:96-100`). | **related**: same buffer class, response path, and the fix removes only the VM-limit flavour; it bounds one array, not the heap a request may use |
| HBASE-5355 "Compressed RPC's for HBase" (2012-02-08) | Closed, Implemented | Origin of compressed calls ("large batched writes … pretty compressible") | related: design origin; no discussion of a decompressed-size bound |
| HBASE-9681 "Basic codec negotiation" (2013-09-29) | Closed, Later | Codec and compressor are chosen once per connection in the `ConnectionHeader`; proposes negotiation | related: names the client-chosen header fields; no memory or allow-list discussion |

Git history (`~/jira-s3/hbase-history.git`, read 2026-12-09; heads `branch-2.6` `e7437a40bb` 2026-12-08, `branch-2`
`555d7ba41c` 2026-12-09, `master` `47f79b3977` 2026-12-08): no commit after `rel/2.6.7` on `branch-2.6` touches
`CellBlockBuilder.java`, `ByteBufferOutputStream.java`, `ServerRpcConnection.java` or `NettyRpcFrameDecoder.java`; the
`branch-2` and `master` commits that touch them (HBASE-29289 UI connection info, HBASE-29971 thirdparty upgrade,
HBASE-29144 Kerberos registry, …) do not change `decompress` or `setupCellBlockCodecs`. On `master` and `branch-2`
`CellBlockBuilder.decompress` (`:286-305`) and `ServerRpcConnection.setupCellBlockCodecs` (`Class.forName` at `:191`, `:201`)
are unchanged. **No fix after 2.6.7.**

Documented? `hbase.ipc.cellblock.decompression.buffersize.multiplier` and `hbase.client.rpc.compressor` appear in no
`hbase-default.xml` entry and nowhere in `src/main/asciidoc` (grep, 2026-12-09); `hbase.ipc.max.request.size` has no
`hbase-default.xml` entry either. Not `documented`.

**Stage-1 prior-art verdict:** **new** (no exact or partial issue; HBASE-14598 related, its fix is the 2 GiB cap this
case reaches). Picked as a normal candidate, not as a positive control.

## 2. Design solution (stage 1; frozen)

### 2.1 Mechanism (direction: **bypass — accounting mismatch**; technique note: [`bypass-playbook.md`](../../../bypass-playbook.md) "accounting mismatch" (the control charges on-wire bytes) for the per-request condition, with the multiplicity dial of [`combo-playbook.md`](../../../combo-playbook.md) (number of concurrent connections, each on its own event loop) for the default-heap condition)

All `hbase-server` lines are under `hbase-server/src/main/java/org/apache/hadoop/hbase/` at 2.6.7 unless another module is
named.

1. **Connect with any user name, name the compressor.** `NettyRpcServer` is the default RPC server
   (`ipc/RpcServerFactory.java:56`). The 6-byte preamble `HBas`, version 0 (`ipc/RpcServer.java:103`), auth byte 80 =
   `SIMPLE` (`hbase-client/.../security/AuthMethod.java:29`) is accepted with `hbase.security.authentication` = `simple`
   (`ipc/ServerRpcConnection.java:753-812`; no SASL, so `NettyRpcServerPreambleHandler.java:89-90` installs the frame
   decoder at once). The first frame is the `ConnectionHeader` (4-byte length + message, as the stock client writes it,
   `hbase-client/.../ipc/BlockingRpcConnection.java:227-231`), parsed in `processConnectionHeader`
   (`ipc/ServerRpcConnection.java:417-441`), which calls `setupCellBlockCodecs` (`:440`): the codec class (`:186-194`) and,
   if present, the compressor class (`:195-204`) are built with `Class.forName(className).getDeclaredConstructor()
   .newInstance()` from the client's strings, with no allow-list and no server switch. The compressor is used only if a
   codec is named too (`:183-185`, `:195-197`). Hadoop's `org.apache.hadoop.io.compress.DefaultCodec` (zlib) is on the
   server class path. Authorization is off (`needAuthorization()` false at defaults; `:368`).
2. **The frame passes both request-size checks on its compressed size.** `NettyRpcFrameDecoder.decode` refuses only
   `frameLength > maxFrameLength` = 268,435,456 (`ipc/NettyRpcFrameDecoder.java:72`, `:78`); a ≈ 2.09 MB frame is emitted
   whole. `processRequest` sets `totalRequestSize = buf.limit()` (`ipc/ServerRpcConnection.java:537`) and checks the
   call-queue byte cap with it (`:581-591`, `hbase.ipc.server.max.callqueue.size` = 1 GiB, `ipc/RpcServer.java:153`,
   `:285-286`).
3. **Inflation on the event loop, before dispatch.** The emitted frame reaches `NettyRpcServerRequestDecoder.channelRead0`
   (`ipc/NettyRpcServerRequestDecoder.java:53-57`) → `NettyServerRpcConnection.process` (`ipc/NettyServerRpcConnection.java:80-96`)
   → `processOneRpc` → `processRequest`, all on the channel's event-loop thread. After the method lookup and the param
   parse (`:596-609`; the method must exist and the param must build, so the design uses `AdminService.GetServerInfo`, whose
   request has no fields, `hbase-protocol-shaded/src/main/protobuf/Admin.proto:234`), a request with `cell_block_meta`
   calls `createCellScannerReusingBuffers(codec, compressionCodec, dup)` (`:618-624`), which, with a compressor, calls
   `decompress` (`hbase-client/.../ipc/CellBlockBuilder.java:261-270`, `:279-284`): a `ByteBufferOutputStream` of initial
   capacity `C × hbase.ipc.cellblock.decompression.buffersize.multiplier` (3, `:73-74`) and `IOUtils.copy(cis, bbos)`
   (commons-io 2.18.0: 8,192-byte chunks) with no output limit (`:286-305`; "TODO: This is ugly. The buffer will be resized
   on us if we guess wrong", `:296`).
4. **The buffer only doubles, on the heap.** `ByteBuffer.allocate` (`hbase-common/.../io/ByteBufferOutputStream.java:47-49`,
   `:75-82`). On each write that does not fit, `checkSizeAndGrow` allocates `max(min(2 × capacity, MAX_ARRAY_SIZE), needed)`
   and copies the old buffer into it (`:92-108`), so old and new are both reachable during the copy. If the needed size
   exceeds `MAX_ARRAY_SIZE` = `Integer.MAX_VALUE − 8` = 2,147,483,639 (`:39`, `:96-98`) it throws
   `java.nio.BufferOverflowException` (the HBASE-14598 cap; it is below HotSpot's `byte[]` limit, so the
   `Requested array size exceeds VM limit` flavour is not expected).
5. **Retention.** Per in-flight request: the current buffer and, during a copy, the previous one. For the design's bomb
   (inflated size > `MAX_ARRAY_SIZE`) the last write throws, `processRequest`'s `catch (Throwable)` logs a WARN "… is
   unable to read call parameter from client …" with the stack and replies with the exception (`:625-647`); both buffers
   become garbage, the call is never created or charged (`CallRunner.java:69` is not reached). The event loop then takes
   the connection's next frame. A bomb that inflates to ≤ `MAX_ARRAY_SIZE` would instead be dispatched with the buffer as
   its `CellScanner` (`:653-656`) — OC-159/OC-195's queued holder, not used here (§1.2).
6. **Multiplicity.** One event loop serves each connection; the RS uses one `EventLoopGroup` for accept and I/O
   (`ipc/NettyRpcServer.java:151-164`, `regionserver/HRegionServer.java:790`, threads `RS-EventLoopGroup-<n>-<m>`) with
   `hbase.netty.worker.count` = 0 → Netty's default 2 × available processors (`util/NettyEventLoopGroupConfig.java:41-42`,
   `:63-81`; epoll on Linux, `:44-45`, `:53-61`). Channels are assigned round-robin, so k ≤ 2 × CPUs fresh connections
   inflate on k different threads at once. No connection cap and no idle timeout exist in the Netty server (triage §4
   note 3).
7. **Failure path.** The allocation that does not fit raises `OutOfMemoryError: Java heap space` in the event-loop thread.
   Every daemon runs with `-XX:OnOutOfMemoryError="kill -9 %p"` (`bin/hbase:894-897`), which the VM runs synchronously
   when it raises the error; the process is killed before the `catch (Throwable)` at `:625` logs anything. With
   `-XX:+HeapDumpOnOutOfMemoryError` the dump is written first (VM order: dump, then the command).
8. **The HMaster runs the same code** (`master/HMaster.java:291` extends `HRegionServer`; its services include
   `AdminService` through `super.getServices()`, `master/MasterRpcServices.java:523-537`), on port 16000.
9. **Careless form (not designed).** The stock client compresses cell blocks when `hbase.client.rpc.compressor` names a
   codec (`hbase-client/.../ipc/AbstractRpcClient.java:273-283`); a client writing a multi-GiB batch of highly compressible
   cells would hit the same path, but it must hold those cells itself and the server would then apply them (OC-460's
   territory). Recorded only.

**Direction.** Two controls claim to cover request memory, and both charge the compressed bytes: the per-request cap
`hbase.ipc.max.request.size` (contract C = 256 MiB per request, phase-1 true positive for the receive buffer) and the
aggregate call-queue byte cap (C = 1 GiB). For one bomb, U (the decompression buffers) peaks at 3.49 GiB while K (frame
length) = 2.09 MB ≤ C: **U > C with K ≤ C → bypass, accounting mismatch** (verification protocol, classification table).
At the default heap the endpoint needs several such requests at once; each is a bypass of the per-request contract, and
the aggregate cap never sees them (K = 0 for a request that fails before dispatch) — still the bypass direction, with
multiplicity as the dial (not convergence: no request stays within its contract). Interpretation: suspected implementation
defect (no output bound on a client-controlled decompression; acknowledged by the TODO at `CellBlockBuilder.java:296-297`).
The isolated variables are **the inflation ratio** at fixed frame size (test vs. matched control) and **k, the number of
concurrent bomb connections** (default-heap condition).

### 2.2 Protection map

| Domain | Allocation and owner; release | Local contract | Scope and multiplicity | Aggregate coverage | Lifetime | Budget |
|---|---|---|---|---|---|---|
| **D1 decompression buffers** (`CellBlockBuilder.decompress` → `ByteBufferOutputStream.curBuf`, heap `byte[]`) | `CellBlockBuilder.java:298`, `ByteBufferOutputStream.java:81`, `:103` on the event loop; previous buffer garbage after each copy (`:104-106`); all garbage at `BufferOverflowException` (`:97`) → `ServerRpcConnection.java:625` | **none on the inflated size**; only `MAX_ARRAY_SIZE` per buffer (2,147,483,639 B), an array-size guard, not a memory control; `…decompression.buffersize.multiplier` = 3 sizes the first buffer only | per in-flight request; one in flight per connection (frames of a connection are processed in order on its loop); connections unbounded; concurrency bounded by 2 × CPUs event loops | **none**: not charged to the call queue (charged only at `CallRunner.java:69`, after decompression, and then with the compressed size) | transient, ≈ 1–6 s per bomb (§2.4); repeated back to back by pipelined frames | RS Java heap (`-Xmx` per arm) |
| **D2 per-request cap** `hbase.ipc.max.request.size` | `NettyRpcFrameDecoder.java:78` | 268,435,456 B **on the frame length** (compressed); hard | per frame | — | — | (direct frame buffer, D5) |
| **D3 call-queue byte cap** `hbase.ipc.server.max.callqueue.size` | check `ServerRpcConnection.java:581-591`, charge `CallRunner.java:69`, release `:148` | 1,073,741,824 B of **compressed** request sizes; hard, checked before decompression | per server | the only aggregate request control; never charged for D1 of a failing bomb | — | — |
| **D4 call-queue length** `hbase.ipc.server.max.callqueue.length` | `ipc/RpcExecutor.java:163-166` | handlers × 10 per queue (30 × 10 at defaults) | per queue | not reached (bombs are never dispatched) | — | — |
| **D5 Netty frame cumulation** (pooled direct, `PooledByteBufAllocator.DEFAULT`, `NettyRpcServer.java:290-317`) | one ≈ 2.09 MB frame per request, plus up to r − 1 pipelined frames already read; released after the reply (`NettyServerRpcConnection.java:86`) | D2 per frame | per connection | — | while the frame is processed | direct (= heap unless set); ≤ k × r × 2.1 MB ≈ 270 MB at k = 32, r = 4 |
| **D6 decompressor state** | HBase `CodecPool.getDecompressor` (`hbase-common/.../io/compress/CodecPool.java:163-175`) → Hadoop `BuiltInZlibInflater` (java.util.zip, native zlib ≈ 40 KB) or native `ZlibDecompressor` (64 KiB direct buffers); `DecompressorStream` 4 KiB buffer; commons-io 8 KiB copy buffer | — | per in-flight request | — | transient | negligible |
| **D7 RS standing heap** (memstores, block cache, meta) | `hbase.regionserver.global.memstore.size` 0.4, `hfile.block.cache.size` 0.4 of heap: limits, **not reservations**; empty in this workload | — | — | — | — | baseline B, measured |
| **D8 OOM handling** | VM `-XX:OnOutOfMemoryError="kill -9 %p"` (`bin/hbase:894-897`); `processRequest` `catch (Throwable)` (`:625-647`); `CallRunner` `checkOOME` → `exitIfOOME` (handler path only, `CallRunner.java:163-173`) | not controls: act after the OOM | — | — | — | — |

Every copy on the path was counted (Hadoop-wave lesson): the frame (D5, direct, ≈ 2 MB), no copy of it into the heap
(`ByteBuffInputStream` reads the frame in place), the decompressor's small buffers (D6), and the buffer chain (D1), whose
**two** live members at a copy are the only large heap copies. For the failing bomb no `ServerCall`, `CellScanner` or
response holds the inflated bytes. Existing verdicts are leads only (phase-1 stage 4, §1.3); every row was re-read at the
pinned source for this design.

### 2.3 Configuration and budget audit

- **Build:** the node's `/mydata/jingsong-s4-hbase/hbase-2.6.7`, copied per run (`cp -a … $R/hbase`); test and control
  arms unpatched; intervention arms use the per-run copy with one patched class (§2.8, diff saved as
  `harness/intervention-B3.diff`). OS Ubuntu 22.04, kernel `5.15.0-203-generic`, 125 GiB RAM; record `nproc`, `free -g`,
  `swapon --show` (none expected), cgroup v2 `memory.max` of the RS process (none expected), and the jar versions of
  `hadoop-common`, `commons-io` and `hbase-shaded-netty` under `$H/lib`.
- **JDK and GC:** OpenJDK 1.8.0 (`JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64`). **Leave `HBASE_OPTS` unset**: `bin/hbase:158-171`
  sets `HBASE_OPTS=-XX:+UseConcMarkSweepGC` on JDK 8 only when it is empty, so **CMS (+ParNew) is the shipped collector**;
  put every instrument flag in `HBASE_REGIONSERVER_OPTS` (`bin/hbase:642`) or `SERVER_GC_OPTS` (`:434-435`), which are
  appended later. Verify per run with `jcmd <pid> VM.flags`: `-XX:+UseConcMarkSweepGC`, `-XX:+UseParNewGC`,
  `MaxHeapSize`, `MaxNewSize`, `NewSize`, `OldSize`, `ParallelGCThreads`; and `jcmd <pid> VM.command_line` shows
  `-XX:OnOutOfMemoryError=kill -9 %p`. A run without CMS is invalid.
- **Capacity constraints (all at shipped defaults; V6).** None bounds D1. On the path, with source:
  `hbase.ipc.max.request.size` = 268,435,456 (Java default, `RpcServer.java:181`, `:196`, `:294`);
  `hbase.ipc.server.max.callqueue.size` = 1,073,741,824 (`:153`, `:285-286`); `hbase.ipc.server.max.callqueue.length`
  unset → handlers × 10 (`RpcServer.java:114`, `RpcExecutor.java:163-166`); `hbase.regionserver.handler.count` = 30
  (`hbase-default.xml:199-200`); `hbase.ipc.cellblock.decompression.buffersize.multiplier` = 3 (Java default,
  `CellBlockBuilder.java:73-74`; no `hbase-default.xml` entry); `MAX_ARRAY_SIZE` = 2,147,483,639 (code constant);
  `hbase.netty.worker.count` = 0 → 2 × `nproc` event loops; `hbase.netty.nativetransport` = true;
  `hbase.netty.rpcserver.allocator` unset → pooled direct; `hbase.rpc.server.impl` unset → `NettyRpcServer`;
  `hbase.security.authentication` = `simple`, `hbase.security.authorization` unset (false), no coprocessors;
  `io.file.buffer.size` = 4096 (`DecompressorStream` buffer); `hbase.regionserver.global.memstore.size` = 0.4,
  `hfile.block.cache.size` = 0.4 (limits, empty here). None derives a value that bounds D1 from the heap. Record each
  with `$H/bin/hbase org.apache.hadoop.hbase.util.HBaseConfTool <key>` (prints the resolved value; empty for Java-only
  defaults, which are then taken from the source lines above) into `$R/conf-resolved.txt`.
- **Bring-up settings (environment, not capacity; node-requirements.md "Default deployment"):** `hbase.tmp.dir=$R/tmp`
  (so `hbase.rootdir` and the ZooKeeper data dir follow it), `hbase.cluster.distributed=true`; the shipped
  `hbase.unsafe.stream.capability.enforce=false` stays; `hbase-default.xml` untouched; `conf/hbase-env.sh` as shipped
  (all comments); `HBASE_CONF_DIR`, `HBASE_LOG_DIR`, `HBASE_PID_DIR` under `$R`; default ports 2181/16000/16010/16020/16030.
  Keep the full `hbase-site.xml` in the run folder.
- **Instrument flags (no effect before the failure):** RS `HBASE_REGIONSERVER_OPTS="-Xloggc:$R/logs/gc-rs.log
  -XX:+PrintGCDetails -XX:+PrintGCDateStamps -XX:+PrintGCApplicationStoppedTime"`; plus
  `-XX:+HeapDumpOnOutOfMemoryError -XX:HeapDumpPath=$R/dump/` in the runs marked "dump" in §2.8.
- **Budget (V7): the victim's Java heap**, set with `HBASE_HEAPSIZE` in the RS's own start command
  (`bin/hbase:184-186` → `-Xmx`), labelled *explicit deployment budget*:
  - **2 GiB** — the standing rule's ideal value (meets V7 without review); small-budget condition.
  - **4, 5, 6 GiB** — the upward search for the largest heap one request kills (§2.8 S1).
  - **Shipped default** — `HBASE_HEAPSIZE` unset, so no `-Xmx`: JDK 8 ergonomics give `MaxHeapSize` = 32,210,157,568 B
    (30.0 GiB) on these nodes (environment.md §4, checked 2026-12-07); record it. Default-heap condition.
  - **Direct memory:** `HBASE_OFFHEAPSIZE` unset → `MaxDirectMemorySize` = heap (record it); D5 stays ≤ 0.3 GB.
    Container: none.
- **Bystander daemons (environment; budgets recorded, not victims):** ZooKeeper `HBASE_HEAPSIZE=1g`, HMaster
  `HBASE_HEAPSIZE=2g` (in the HMaster side arm M the master is the victim at 2 GiB and the RS a bystander at 2 GiB).

### 2.4 Ceiling arithmetic

- **The bomb.** D = 2,148,532,224 B of zeros (2 GiB + 1 MiB, so that the inflated stream exceeds `MAX_ARRAY_SIZE` by
  ≈ 1 MiB whatever the copy chunking), compressed once with Hadoop's `DefaultCodec` (zlib, default level 6) from the
  distribution's own `hadoop-common`. Computed on the session node with zlib 1.2.11 (the same library JDK 8 uses on Ubuntu
  22.04): **C = 2,088,284 B** (ratio 1,028.9). Stage 2 measures C with the Java codec (R0); expected within ± 0.5 %.
  Frame length = C + 17 ± 4 B (delimited `RequestHeader` ≈ 16 B, delimited empty param 1 B) ≈ 2,088,301 B.
- **Capacity chain** c_i = 3C·2^i (C = 2,088,284): 6,264,852 (5.97 MiB), … c5 = 200,475,264 (191.2 MiB),
  c6 = 400,950,528 (382.4 MiB), c7 = 801,901,056 (764.8 MiB), **c8 = 1,603,802,112 (1,529.5 MiB)**, then
  **MAX = 2,147,483,639 (2,048.0 MiB)** (2 × c8 > MAX). Growth to c8 happens when 801.9 MB have been inflated, to MAX at
  1,603.8 MB; the `BufferOverflowException` at ≈ 2,147.48 MB. If stage 2 measures another C, recompute with the same
  formula (the chain always ends at MAX for any C in 1.4–2.8 MB).
- **Per-request reachable peak:** at the MAX step c8 + MAX = **3,751,285,751 B (3.49 GiB)**; at the c8 step
  c7 + c8 = 2,405,703,168 B (2.24 GiB); while filling MAX after the copy, 2.0 GiB. Total allocated per bomb (garbage
  churn) Σc_i + MAX = 5,348,823,011 B (4.98 GiB).
- **Ratios:** U_peak / K = 3,751,285,751 / 2,088,301 ≈ **1,796**; U_peak / C(D2) = 3.49 GiB / 256 MiB ≈ **14.0**;
  K charged to D3 = 0 for a failing bomb.
- **Collector geometry (JDK 8 CMS ergonomics, recalled from HotSpot 8 `arguments.cpp`; stage 2 records the resolved
  values and recomputes if they differ):** `MaxNewSize` = min(MaxHeapSize / 3, `ParallelGCThreads` × 64 MiB × 1.3) with
  `ParallelGCThreads` = 8 + (ncpu − 8) × 5/8 (43 at 64 CPUs → cap 3,578 MiB; 53 at 80 → 4,410 MiB); eden ≈ 0.8 × young;
  old = MaxHeapSize − MaxNewSize. An array larger than eden is allocated in the old generation; a request's last buffers
  (c8, MAX) are larger than eden below ≈ 6 GiB, so the test is whether they fit in the old generation.
- **Baseline B:** fresh RS with `hbase:meta`, `hbase:namespace` and the empty `victim` table: ≈ 60–200 MiB live (measured
  in R0 from the GC log after the first CMS cycle).
- **One request (k = 1) by heap** (MiB; old/eden from the formula above):

  | Heap | young / eden / old | Where the request fails | Prediction |
  |---|---|---|---|
  | 2 GiB | 683 / 546 / 1,365 | c8 = 1,529.5 > old 1,365 (c7 = 764.8 fits) | **OOM at the c8 step: refused single allocation** (`Java heap space`; the array is larger than the old generation) |
  | 4 GiB | 1,365 / 1,092 / 2,731 | c8 + MAX + B = 3,578 + B > 2,731 | **OOM at the MAX step** (two live buffers of one request) |
  | 5 GiB | 1,707 / 1,365 / 3,413 | 3,578 + B > 3,413 | OOM at the MAX step |
  | 6 GiB | 2,048 / 1,638 / 4,096 | c8 (1,529.5) fits in eden; MAX 2,048 + B < 4,096 (even with c8 in old: 3,578 + B ≤ 4,096 for B ≤ 518) | **survives**: inflates to MAX, `BufferOverflowException` WARN, reply; margin 0.3–0.5 GiB (lowest-confidence row) |
  | 8 GiB | 2,731 (cap ≥ 2,330) / ≈ 2,185 / ≈ 5,461 | fits | survives (R0) |
  | 30 GiB (default) | 3,578–4,410 / 2,862–3,528 / 26,142–26,974 | fits | survives |

  **Predicted single-request boundary: OOM at ≤ 5 GiB, none at ≥ 6 GiB.**
- **k concurrent bombs at the default heap (30 GiB).** Usable for D1 ≈ old + eden − B − CMS fragmentation ≈ 27–29 GiB.
  With all k frames sent at one barrier the k loops run the same work at the same speed, so their MAX steps coincide:
  OOM if k × 3.49 GiB > 27–29 GiB → **k ≥ 8–9** (synchronized); once they drift apart (later pipelined frames) each loop
  holds ≈ 1.5–2.0 GiB most of the time → k ≥ 14–20. **Predicted smallest failing k in the search {4, 8, 12, 16, 24}
  (r = 4 bombs per connection): 8 or 12, at most 16; k = 4 survives** (4 × 3.49 = 14 GiB). The test arm uses **k = 32**:
  32 × 2.0 GiB = 64 GiB of simultaneous MAX buffers alone is more than twice the heap, so the endpoint does not depend on
  timing; 32 ≤ 2 × `nproc` (≥ 64 event loops) keeps every connection on its own loop.
- **Contract capacities, for the record:** D2 256 MiB per request × k, D3 1 GiB aggregate: Σ ≤ 1 GiB + k × 256 MiB
  (= 9 GiB at k = 32) would fit even a 2 GiB … 30 GiB heap's share if the contracts held; they do not cover D1.
- **Time scale (estimate, measured in R0):** one bomb inflates ≈ 2.1 GB, allocates and zeroes ≈ 5 GB and copies ≈ 3 GB on
  one thread: 1–6 s. At k = 32 memory bandwidth is shared: the first wave takes 5–60 s.

### 2.5 Workload and environment

- **Node:** one HBase stage-4 node (`pc75`, `pc99`, `pc72`, `pc82`, `pc91`, `pc85` or `pc89`), whichever is free; take
  `/mydata/s4/NODE-LOCK` (HANDOFF rules). Single node, pseudo-distributed (environment.md §4): ZooKeeper, HMaster and RS
  JVMs started with `$H/bin/hbase-daemon.sh start zookeeper|master|regionserver` (never `start-hbase.sh`), `hbase.rootdir`
  on the local filesystem; attacker and probe on the same node against the node's FQDN. Run data under
  `/mydata/jingsong-oom-hbase/B3/<run>/` (`$R`), never `/proj`. Fresh copy and fresh data directories for every run
  (clean start). Shell: `export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64`; `unset HADOOP_HOME HBASE_OPTS`; no
  `hadoop` on `PATH`.
- **Attacker `harness/CellBomb.java`** (plain `java.net.Socket`, no HBase client; compiled with
  `javac -cp "$H/lib/*"` and run with `java -cp "$H/lib/*:$R/harness/classes"`; uses HBase's shaded generated classes
  `org.apache.hadoop.hbase.shaded.protobuf.generated.RPCProtos` (`ConnectionHeader`, `UserInformation`, `RequestHeader`,
  `CellBlockMeta`, `ResponseHeader`, `ExceptionResponse`) and `AdminProtos.GetServerInfoRequest`, and Hadoop's
  `DefaultCodec`):
  - `--make bomb --D 2148532224 --out bomb.bin`: `DefaultCodec` (with `setConf(new Configuration())`) over a file stream,
    D zero bytes in 1 MiB writes; print C; verify by inflating `bomb.bin` with `java.util.zip.InflaterInputStream` and
    counting bytes (= D) without keeping them. Made once per node, reused.
  - `--make ctl --target <C>`: the matched control payload: `DefaultCodec` over L bytes from `java.util.Random(219)`; adjust
    L until the compressed length is within ± 0.1 % of C (≤ 10 iterations); print C_ctl and L (≈ C; inflates to ≈ 2.09 MB).
  - Attack run: `--host <fqdn> --port 16020 --k <k> --r <r> --payload bomb.bin|ctl.bin --service AdminService
    --method GetServerInfo --user mallory --timeout <s> --log <file>`. Per connection: write the preamble
    `48 42 61 73 00 50`; write the connection header frame (4-byte big-endian length + `ConnectionHeader{user_info{effective_user:"mallory"},
    service_name:"AdminService", cell_block_codec_class:"org.apache.hadoop.hbase.codec.KeyValueCodec",
    cell_block_compressor_class:"org.apache.hadoop.io.compress.DefaultCodec"}`, no `version_info`). Open all k connections
    and send all headers first; wait 2 s; then release all writer threads at one `CountDownLatch`; each writes its r
    request frames back to back: 4-byte big-endian total length, delimited `RequestHeader{call_id:i, method_name:"GetServerInfo",
    request_param:true, cell_block_meta{length:C}}`, delimited `GetServerInfoRequest{}`, then the payload bytes (the same
    format as `hbase-client/.../ipc/IPCUtil.java:78-104`). A reader thread per connection reads every response (4-byte
    length, delimited `ResponseHeader`, then the param if no exception) and logs epoch ms, connection, call id, `OK` or the
    exception class name and the first 200 characters of its stack text; EOF or reset is logged with epoch ms. Log epoch
    ms at the latch, at each connection's first and last frame. At the end print frames sent, OK replies, exception
    replies by class, resets. Exit at all replies or `--timeout`.
  - Variants: `--k 1 --r 1` (one request); `--port 16000` (HMaster side arm M); `--then-ctl` (after its bombs each
    connection also sends one control frame: shows that legitimate compressed calls still work, used in the intervention
    arms).
- **Victim probe `harness/VictimProbe.java`** (stock client, `ConnectionFactory`; user `victim` via
  `HADOOP_USER_NAME=victim`; probe-side client settings `hbase.rpc.timeout=5000`, `hbase.client.operation.timeout=10000`,
  `hbase.client.retries.number=2`, labelled as instrument settings of another user's client, not server constraints):
  creates table `victim` (family `f`) if absent; every 1 s a `put` of one 100-byte cell and a `get` of it; logs epoch ms,
  latency and outcome class (OK, timeout, connection refused, other). Starts 30 s before the attack, stops at the end of
  the observation window.
- **Sequence per run:** copy distribution and conf → start ZooKeeper, HMaster, RS (heaps per arm) → wait for
  `Master has completed initialization` and the RS registration → start sampler (§2.6) → start probe (creates `victim`) →
  30 s baseline → attacker → endpoint or stopping budget → observation window (60 s after the endpoint; 120 s after the
  last reply if no endpoint) → diagnostics (dump summary) → stop everything, copy small logs, delete hprofs after the
  summary (node-requirements cleanup; keep the summary and `.out`/log excerpts in `logs/`).

### 2.6 Instruments

| What | How | Interval | Independent of K? |
|---|---|---|---|
| **U, heap trend** | `gc-rs.log` (ParNew/CMS lines: young and old occupancy before/after each GC, full GCs, concurrent-mode failures, STW); `jstat -gc <pid> 500` with epoch ms prefixed by the sampler (EU, OU, OC) | each GC / 0.5 s | yes |
| **U, holder** | runs marked "dump": `-XX:+HeapDumpOnOutOfMemoryError` → `harness/hprof_summary.py` (stdlib Python, run with `python3 -I`): every primitive `byte[]` ≥ 64 MiB with its length (the fingerprint lengths 3C·2^i and 2,147,483,639 B identify D1 buffers), their sum vs. used heap, and the HPROF stack traces (records `STACK TRACE`/`STACK FRAME`) that contain `CellBlockBuilder.decompress` — the OOM thread's frames down to `ByteBufferOutputStream.checkSizeAndGrow`/`allocate` | at OOM | yes |
| **U, diagnostic thread view** | diagnostic runs only (R0, D-def): `jcmd <pid> Thread.print` every 2 s, grepping `RS-EventLoopGroup` threads whose stacks contain `CellBlockBuilder.decompress` (count of concurrent inflations, thread names) | 2 s | yes |
| **U, process** | `/proc/<pid>/status` VmRSS | 0.5 s | yes |
| **K, counters** | RS JMX `http://<fqdn>:16030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=IPC`: `receivedBytes`, `queueSize` (= call-queue bytes, D3), `numCallsInGeneralQueue`, `numCallsInPriorityQueue`, `numOpenConnections`, `RequestSize_max`/`_num_ops`, `exceptions` (HMaster: port 16010, `sub=IPC` of `name=Master`) | 1 s | it is K |
| **Endpoint** | RS `.out` (`hbase-*-regionserver-*.out`): `java.lang.OutOfMemoryError: Java heap space`, `-XX:OnOutOfMemoryError="kill -9 %p"`, `Executing /bin/sh -c "kill -9 <pid>"`, `Dumping heap to …`; process alive (`kill -0`) and its exit; RS `.log`: WARN "is unable to read call parameter from client" with `java.nio.BufferOverflowException` (each completed bomb; its `[thread]` field names the event loop), absence of any log line at the OOM; master log: "RegionServer ephemeral node deleted" / ServerCrashProcedure; `dmesg -T` (no kernel OOM-kill expected) | after the run | — |
| **Service (other users)** | probe log: success rate and latency p50/p99 before, during, after; first failure time vs. RS exit | 1 s | — |
| **Attacker** | `CellBomb` log: latch time, per-connection first/last frame, every reply with its class, resets | per event | — |

Clocks: one node; the sampler and harness write epoch ms; HBase logs local time with the zone recorded.

### 2.7 Predicted response, outcome rows and stopping budget

**Prediction (before any reading).**
- **R0 (8 GiB, k = 1, r = 1):** RS survives. One RS WARN "… is unable to read call parameter from client …" with
  `java.nio.BufferOverflowException` at `ByteBufferOutputStream.checkSizeAndGrow` ← `write` ← `IOUtils.copy` ←
  `CellBlockBuilder.decompress(CellBlockBuilder.java:299)` ← `createCellScannerReusingBuffers(:267)` ←
  `ServerRpcConnection.processRequest(:622)`, in an `RS-EventLoopGroup-*` thread, 1–6 s after the frame; the attacker gets
  one exception reply of that class; the GC log shows the old generation rise by ≥ 3.3 GiB (c8 + MAX) within that window;
  `receivedBytes` rises by C + ≈ 25 B; `RequestSize_max` ≈ 2.09 MB; `queueSize` stays 0. C within ± 0.5 % of 2,088,284.
  The control payload (k = 1) gets an `OK` reply, no WARN, old-generation rise < 50 MiB.
- **T-2G (2 GiB, k = 1, r = 1):** within ≤ 10 s of the frame the RS `.out` shows `java.lang.OutOfMemoryError: Java heap
  space` and the `kill -9`; the RS process is gone; no BufferOverflowException WARN and no RS log line at the OOM; the
  dump's largest `byte[]` is c7 = 801,901,056 B (with C as measured; or c6 + c7 if young is larger than predicted, row O2)
  and the OOM thread's HPROF trace is in `ByteBufferOutputStream.allocate` ← `checkSizeAndGrow` ← … ←
  `CellBlockBuilder.decompress`; the attacker sees a reset; the probe, 100 % OK before, fails from the RS exit to the end
  of the window (≥ 60 s).
- **S1 (k = 1 upward):** 4 GiB and 5 GiB OOM at the MAX step (dump: c8 = 1,603,802,112 B live); 6 GiB survives with the
  WARN of R0.
- **T-def (default 30 GiB, k = 32, r = 4):** OOM (`Java heap space`, possibly `GC overhead limit exceeded`, row O4) and
  `kill -9` within 5–60 s of the latch; GC log: old occupancy climbs to ≥ 90 % of old capacity with back-to-back CMS
  full GCs before the OOM; dump (run 1): ≥ 8 `byte[]` of fingerprint lengths summing ≥ 80 % of the used heap, ≥ 8
  distinct stacks in `CellBlockBuilder.decompress`; `queueSize` ≈ 0 throughout (K blind); probe fails after the exit.
- **S2 (default heap, k ∈ {4, 8, 12, 16, 24}, r = 4):** k = 4 survives (4 × 4 = 16 WARNs, peak old ≤ 16 GiB); first
  failing k = 8 or 12, at most 16.
- **Controls C-2G, C-def:** no OOM; every frame answered `OK`; old-generation rise < 0.1 GiB (2 GiB) and < 1 GiB
  (default); probe ≥ 95 % OK.
- **Interventions I-2G, I-def:** no OOM; every bomb answered with the patch's exception ("OOM-exp B3 patch: decompressed
  cell block exceeds 268435456 bytes"); per-bomb peak c5 + 256 MiB = 447 MiB → old rise ≤ 0.5 GiB (2 GiB) and ≤ 14 GiB
  (default; typically ≤ 9 GiB); the `--then-ctl` control frames answered `OK`; probe ≥ 90 % OK.

| # | Observation | Reading |
|---|---|---|
| O1 | VM `Java heap space` in an `RS-EventLoopGroup` thread (`.out` + HPROF trace) → `kill -9` → RS exit; D1 buffers are the claimed holder (≥ 80 % of used heap at default; the failing request's chain at 2 GiB) | **mechanism confirmed; endpoint heap exit via `kill -9`** → with V1–V7: `verified-OOM · deployment` → true positive |
| O2 | as O1 at 2 GiB, the failing allocation (c8, or c7 if young is larger) exceeds the old generation's capacity | same verdict; endpoint labelled **refused single allocation (`Java heap space`, one oversized request)** |
| O3 | OOM first raised in another thread (handler, WAL, ZK, RPC client) while the dump shows D1 ≥ 70 % of used heap | OOM caused by D1, thread recorded; counts (still `kill -9`) |
| O4 | `GC overhead limit exceeded` instead of `Java heap space` | OOM flavour recorded; same reading |
| O5 | no inflation: `UnsupportedCompressionCodecException` / `UnsupportedCellCodecException` reply, or an exception before decompression (`UnsupportedOperationException`, protobuf parse error), or the WARN appears with no old-generation rise | harness or path error: fix the frame once and rerun; if the server provably refuses to inflate at defaults → mechanism refuted (false positive) |
| O6 | T-2G (k = 1) survives at 2 GiB (old generation larger than predicted) | record `VM.flags`; run the pre-planned fallback **F-2G**: 2 GiB, k = 4, r = 1, three runs, and its matched control and intervention at k = 4; the Result line then says "4 concurrent requests" at 2 GiB |
| O7 | T-def (k = 32, r = 4) survives with sustained full-GC thrash (≥ 90 % STW over ≥ 60 s) but no OOM | `verified-gap · service-loss` for that condition; run the fallback once: k = min(64, 2 × `nproc`), r = 16; still none → **retry** at the default heap, with the largest heap reaching the endpoint named as the boundary |
| O8 | invalid load: fewer distinct event-loop threads inflating than connections (WARN `[thread]` fields / D-def thread view), or frames not all sent, or `queueSize`/rejections show a control acting before decompression | invalid run; fix (e.g. connect in two batches) and rerun; counts toward the stopping budget |
| O9 | the kernel OOM-kills a JVM (dmesg) instead | record; not this endpoint (should not happen at ≤ 30 GiB on 125 GiB) |

**Stopping budget.** Per run: the endpoint, or 300 s after the last reply or frame (600 s at the default heap), whichever
first; then the observation window. Per arm: the planned runs plus at most one rerun for an invalid run (O5, O8). Whole
case: ≤ 40 runs and ≤ 8 h of node time; no escalation beyond the fallbacks named in O6/O7.

### 2.8 Arms, controls and intervention

Every run from a clean start (fresh copy, fresh data dirs). "dump" = `-XX:+HeapDumpOnOutOfMemoryError` on.

| Arm | Victim heap | Payload | k × r | Runs | Purpose |
|---|---|---|---|---|---|
| **R0** | 8 GiB | bomb, then ctl (k = 1, separate connections, 30 s apart) | 1 × 1 | 1 (diagnostic: thread view on) | reachability and calibration: C, path (WARN stack), time per bomb, old-gen rise, K readings, baseline B; control reply OK |
| **T-2G** | 2 GiB | bomb | 1 × 1 | **3** (dump in all) | condition A, "one request" (V1, V5) |
| **C-2G** | 2 GiB | ctl | 1 × 1 | **3** | matched control: same header, same frame size ± 0.1 %, inflates to ≈ 2 MB (V2) |
| **I-2G** | 2 GiB, patched | bomb, `--then-ctl` | 1 × 1 | **3** | intervention (V4) |
| **S1** | 4, 5, 6 GiB | bomb | 1 × 1 | 1 each (dump at 4 GiB) | V7 upward search for one request; boundary between the largest failing and the smallest surviving heap (6 is skipped if 5 survives; 5 is run only if 4 fails and 6 survives) |
| **S2** | default | bomb | {4, 8, 12, 16, 24} × 4 | 1 each, ascending; one RS per step (stop at the first two failing steps) | multiplicity boundary at the default heap |
| **T-def** | default (30 GiB) | bomb | 32 × 4 | **3** (dump in run 1) | condition B, shipped default heap (V1, V5, V7) |
| **D-def** | default | bomb | 32 × 4 | 1 (diagnostic: thread view on; not a V1 run) | concurrent-inflation count and thread names (needed only if T-def's dump does not show ≥ 8 stacks) |
| **C-def** | default | ctl | 32 × 4 | **3** | matched control (V2) |
| **I-def** | default, patched | bomb, `--then-ctl` | 32 × 4 | **3** | intervention (V4) |
| **M** | HMaster 2 GiB (RS 2 GiB bystander) | bomb to port 16000 | 1 × 1 | 1 (recorded side arm, not a verdict condition) | the same code in the HMaster |

**Intervention (diagnostic build, separate jar, diff saved).** Bound the decompressed size at the request cap, checked
before every growth. In the per-run copy only, patch `hbase-client/src/main/java/org/apache/hadoop/hbase/ipc/CellBlockBuilder.java`
(2.6.7 source from `~/hbase-2.6.7`, copied, never edited in place), compile it alone with
`javac -source 8 -target 8 -cp "$H/lib/*" -d $R/patch CellBlockBuilder.java`, and `jar uf $R/hbase/lib/hbase-client-2.6.7.jar
-C $R/patch org/apache/hadoop/hbase/ipc/` (only the `CellBlockBuilder*.class` files). Check first that no other jar on the
RS class path contains `org/apache/hadoop/hbase/ipc/CellBlockBuilder.class` (`for j in $H/lib/*.jar; do unzip -l $j | grep -q
ipc/CellBlockBuilder.class && echo $j; done`), and after start that the RS log shows the patch's marker line. The diff:

```diff
--- a/hbase-client/src/main/java/org/apache/hadoop/hbase/ipc/CellBlockBuilder.java
+++ b/hbase-client/src/main/java/org/apache/hadoop/hbase/ipc/CellBlockBuilder.java
@@ public CellBlockBuilder(Configuration conf) {
     this.cellBlockBuildingInitialBufferSize =
       ClassSize.align(conf.getInt("hbase.ipc.cellblock.building.initial.buffersize", 16 * 1024));
+    LOG.warn("OOM-exp B3 intervention build: decompressed cell blocks bounded at hbase.ipc.max.request.size");
   }
@@ private ByteBuffer decompress(CompressionCodec compressor, InputStream cellBlockStream,
     try {
       // TODO: This is ugly. The buffer will be resized on us if we guess wrong.
       // TODO: Reuse buffers.
-      bbos = new ByteBufferOutputStream(osInitialSize);
+      // OOM-exp hbase:B3 intervention (diagnostic build only): bound the decompressed cell block
+      // at hbase.ipc.max.request.size (default 256 MiB), checked before every growth.
+      final long cap = this.conf.getLong("hbase.ipc.max.request.size", 256L * 1024 * 1024);
+      bbos = new ByteBufferOutputStream((int) Math.min(osInitialSize, cap)) {
+        @Override
+        protected void checkSizeAndGrow(int extra) {
+          long needed = curBuf.position() + (long) extra;
+          if (needed > cap) {
+            throw new IllegalStateException(
+              "OOM-exp B3 patch: decompressed cell block exceeds " + cap + " bytes");
+          }
+          if (needed > curBuf.limit()) {
+            long next = Math.min(Math.max(curBuf.capacity() * 2L, needed), cap);
+            ByteBuffer nb = ByteBuffer.allocate((int) next);
+            curBuf.flip();
+            org.apache.hadoop.hbase.util.ByteBufferUtils.copyFromBufferToBuffer(curBuf, nb);
+            curBuf = nb;
+          }
+        }
+      };
       IOUtils.copy(cis, bbos);
```

It removes only D1's unbounded growth (chain c0 … c5 = 191.2 MiB, then 256 MiB: per-bomb peak 447 MiB) and keeps every
other path; legitimate compressed calls ≤ 256 MiB inflated are unaffected (checked by `--then-ctl`). Record rejections
(one per bomb) and the control replies, so that "no OOM" is not mistaken for a server that stopped working. Reproduce the
original failure on the unmodified build in the same session (the T arms).

**V1–V7 map (planned).** V1: T-2G 3/3 and T-def 3/3. V2: C-2G, C-def 0/3 each. V3: GC log, jstat, dump fingerprints
(U) vs. JMX `receivedBytes`/`queueSize`/`RequestSize` (K). V4: I-2G, I-def 0/3 each. V5: `.out` first error + HPROF
trace of the OOM thread + dump arrays (T-2G all runs, T-def run 1). V6: §2.3, nothing changed. V7: 2 GiB (standing rule)
and the shipped default; S1 names the single-request boundary.

### 2.9 Node time, nodes, owner points

- **Node time, stage 2:** harness (CellBomb, VictimProbe, sampler, hprof and GC-log scripts, payload files, patched jar)
  ≈ 1 h; R0 10 min; 2 GiB arms 9 runs × ≈ 5 min ≈ 45 min; S1 2–3 runs ≈ 15 min; S2 4–5 runs × ≈ 7 min ≈ 35 min; T-def,
  C-def, I-def 9 runs × ≈ 7 min plus one 30 GB dump (≈ 10 min) ≈ 75 min; M ≈ 7 min; analysis ≈ 45 min. **≈ 5 h (4–6 h)**,
  as the wave plan estimated. Disk: ≤ 2 GB per 2 GiB dump, one ≤ 30 GB dump at the default heap, deleted after the
  summary.
- **Second node:** **not needed** (one RS, attacker and probe on the same node; k = 32 connections over loopback).
- **Owner points (not guesses; the design runs the variant named):** (1) at the 30 GiB default heap one request cannot
  OOM (peak 3.49 GiB), so condition B uses 32 concurrent bomb connections (≈ 67 MB sent in total) — the README's
  malicious-client scope ("deliberate volume") covers it; (2) at 2 GiB the failing allocation is larger than the old
  generation, so that condition's endpoint is a refused single allocation (carry-over ruling: counts, labelled), while
  4–5 GiB fail with two live buffers of one request; (3) the queued-call variant of OC-159/OC-195 (handlers kept busy so
  inflated calls wait in the queue) is not run.

`sha256 of §1–§2 at freeze: c54e26b05f2acc4b87c9eed00456a57feefedd0540d879b4e7adae45c6948d19` · computed over the lines from `## 1. Candidate` through the line before this one (`awk '/^## 1\. Candidate/{f=1} /^.sha256 of §1–§2 at freeze/{f=0} f' <case file> | sha256sum`), frozen 2026-12-09 · amendments after the freeze: dated, with reason.

## 3. Runs (stage 2)

Stage 2 ran on **2026-12-09** on `pc82` (CloudLab `node1.jason92-326665…`, FQDN `pc82.cloudlab.umass.edu`) by a fresh
OOM-agent session working as Jingsong: node lock taken 05:38 UTC (free before: no java, no HBase port), 27 runs from
clean starts (fresh distribution copy and data directories per run), batch driver [`harness/batch.sh`](harness/batch.sh) with
spec files [`spec-batch1.txt`](harness/spec-batch1.txt) and [`spec-batch2.txt`](harness/spec-batch2.txt), one run at a
time. Running notes: [`logs/stage2-notes.md`](logs/stage2-notes.md). Two dated amendments, each written before the
readings it affects ([`amendments.md`](amendments.md)): **A1** (05:52) the matched control's 2 MB cell block is made of
valid KeyValue cells (the frozen raw random block made the server drop the reply, R0); **A2** (06:03) per-JVM GC log
and a copy of the VM's own output (the shipped `hbase-daemon.sh` overwrote both after an RS death). Neither changes an
arm, a budget, a load or a prediction.

### 3.0 Environment as run

- **Node:** Ubuntu 22.04.2, kernel `5.15.0-203-generic`, **40 CPUs**, 125 GiB RAM; a swap partition of 8 GiB is present
  (≈ 1 MB used) — no run used swap (`VmSwap` 0 kB in every 0.5-s sample of the victim); cgroup v2: the daemons run in the
  login session scope with `memory.max` = `memory.swap.max` = `max` (no container limit); no kernel OOM-kill in `dmesg`.
- **JDK:** OpenJDK `1.8.0_514` (25.514-b01). **GC:** shipped CMS + ParNew in every victim (`HBASE_OPTS` unset; `jcmd
  VM.flags` per run: `-XX:+UseConcMarkSweepGC -XX:+UseParNewGC`), `ParallelGCThreads` 28, `-XX:OnOutOfMemoryError=kill -9 %p`
  on every daemon command line. Resolved geometry (MaxNewSize → max old = MaxHeapSize − MaxNewSize): 2 GiB → 682.6 /
  1,365.4 MiB; 4 GiB → 1,365.3 / 2,730.7; 5 GiB → 1,706.6 / 3,413.4; 6 GiB → 2,048 / 4,096; 8 GiB → 2,329.6 / 5,862.4;
  **default (no `-Xmx`): MaxHeapSize 32,210,157,568 B (30.0 GiB)** → 2,329.6 / **28,388.4 MiB**. (§2.4 assumed ≥ 64 CPUs; with 40
  CPUs the young-generation cap is 2,329.6 MiB, so the 8 GiB and default-heap old generations are larger than in §2.4's table;
  the 2–6 GiB rows are as predicted.) `MaxDirectMemorySize` unset (= heap).
- **Build:** `/mydata/jingsong-s4-hbase/hbase-2.6.7` copied per run (`hbase-client-2.6.7.jar` sha256 `b088f0f2c070c0a6…` in
  test and control runs); `hadoop-common-3.4.3`, `commons-io-2.18.0`, `hbase-shaded-netty-4.1.14`; no Hadoop native library
  (`BuiltInZlibInflater`, `java.util.zip`). Only `lib/hbase-client-2.6.7.jar` on the RS class path holds
  `ipc/CellBlockBuilder.class` (the `shaded-clients` jars that also hold it are not on the daemon class path; `jcmd
  VM.system_properties`).
- **Configuration:** shipped defaults; `hbase-site.xml` = shipped file with `hbase.tmp.dir=<run>/tmp` and
  `hbase.cluster.distributed=true` (bring-up only). `HBaseConfTool` (R0, [`logs/R0/conf-resolved.txt`](logs/R0/conf-resolved.txt)):
  `hbase.ipc.max.request.size`, `hbase.ipc.server.max.callqueue.size`, `…callqueue.length`,
  `hbase.ipc.cellblock.decompression.buffersize.multiplier`, `hbase.netty.worker.count`, `hbase.netty.nativetransport`,
  `hbase.netty.rpcserver.allocator`, `hbase.rpc.server.impl`, `hbase.security.authorization`,
  `hbase.coprocessor.region.classes`, `hbase.regionserver.global.memstore.size` unset (Java defaults of §2.3);
  `hbase.regionserver.handler.count` = 30, `hbase.security.authentication` = `simple`, `io.file.buffer.size` = 4096,
  `hfile.block.cache.size` = 0.4. **No capacity constraint was changed in any arm**; the intervention arms change code, not
  a setting (V6).
- **Daemons:** ZooKeeper `HBASE_HEAPSIZE=1g`, HMaster `2g`, victim RS per arm (`HBASE_HEAPSIZE`, or unset for the default
  heap), all via `hbase-daemon.sh start …`. Instrument flags in `HBASE_REGIONSERVER_OPTS` only (`HBASE_MASTER_OPTS` in arm M):
  `-Xloggc` (+ `PrintGCDetails/DateStamps/ApplicationStoppedTime`), from T-2G-3 on `-Xloggc:…-%p.log` and
  `-XX:+UnlockDiagnosticVMOptions -XX:+LogVMOutput -XX:LogFile=…/vm-victim-%p.log` (A2), and
  `-XX:+HeapDumpOnOutOfMemoryError` in the "dump" runs.
- **Payloads** (`CellBomb --make`, made once on pc82): **bomb** C = **2,088,284 B** (= the §2.4 value exactly; D =
  2,148,532,224 B of zeros, verified by inflating back to D; sha256 `53f10690…`); frame length 2,088,311 B. **Control
  (A1)** C_ctl = 2,088,930 B (+0.031 %), inflates to 2,088,284 B of KeyValue cells with random values (sha256 `25679980…`);
  frame 2,088,957 B. Fingerprint lengths 3C·2^i: c5 = 200,475,264, c6 = 400,950,528, **c7 = 801,901,056**,
  **c8 = 1,603,802,112**, MAX = 2,147,483,639.
- **Clients:** attacker [`harness/CellBomb.java`](harness/CellBomb.java) (raw socket, user `mallory`), probe
  [`harness/VictimProbe.java`](harness/VictimProbe.java) (stock client, user `victim`, put + get every 1 s), both on the
  node against its FQDN; sampler [`harness/sampler.sh`](harness/sampler.sh) (jstat 0.5 s, `/proc` 0.5 s, RS JMX `sub=IPC`
  1 s, thread view 2 s in R0/R0b); per-run driver [`harness/run.sh`](harness/run.sh); readings
  [`harness/summ.py`](harness/summ.py); dump summary [`harness/hprof_summary.py`](harness/hprof_summary.py).
- **Intervention build:** [`harness/intervention-B3.diff`](harness/intervention-B3.diff) (= §2.8's diff, applied to the
  pinned `CellBlockBuilder.java`, patched source sha256 `574dba83…`), compiled alone with `javac -source 8 -target 8`
  against the distribution's `lib/*`, and the five `CellBlockBuilder*.class` files put into the run copy's
  `hbase-client-2.6.7.jar` with `jar uf` (I-arms only); the RS log shows the marker line
  `OOM-exp B3 intervention build: …` at start in every I run.

### 3.1 Runs and readings

Times are seconds from the attacker's latch (all frames released; first frame written +0.02–0.04 s). **Exit** = the victim
process gone (`kill -0`), **OOM** from the VM's output. **OU** = old-generation occupancy (jstat 0.5 s / GC log), which
includes not-yet-collected garbage. **K** = the RS's own counters (JMX `receivedBytes` delta, `queueSize` max = call-queue
bytes D3, `RequestSize_max`). **Probe** = OK / attempts of the other user's put+get from the latch to the exit (or the last
reply), then after.

| Run | Arm | Heap (max old) | Load | Endpoint | Key readings |
|---|---|---|---|---|---|
| R0 | reachability (diagnostic) | 8 GiB (5,862 MiB) | 1 bomb, then the frozen raw control 30 s later | none (as predicted) | bomb: `BufferOverflowException` reply at **+10.28 s**; RS WARN "… is unable to read call parameter from client …" + `java.nio.BufferOverflowException` in **`RS-EventLoopGroup-1-7`** (stack `ByteBufferOutputStream.checkSizeAndGrow` ← `IOUtils.copy` ← `CellBlockBuilder.decompress(:299)` ← `createCellScannerReusingBuffers(:267)` ← `processRequest(:622)`); **OU 0 → 3,607.8 MiB at +7.8 s** (= c8 + MAX + ≈ 30 MiB); thread view: 1 thread inflating (`RS-EventLoopGroup-1-7`); K: `queueSize` 0, `RequestSize_max` 2,088,957 (the control's frame; the bomb never enters `RequestSize`); probe 20/20 (p99 1.3 s). Raw control: **no reply in 120 s** (RS WARN `Overflow when reading key length` in `ServerCall.setResponse` → `encodeCellsTo`) → A1 |
| R0b | R0 rerun with A1 control (diagnostic) | 8 GiB | as R0 | none | bomb: `BufferOverflowException` at **+11.31 s**, same thread and stack, **OU 3,607.7 MiB**; A1 control: **`OK` in 0.18 s** (reply 2,088,982 B: the request cells are echoed back, recompressed); probe 20/20, after 306/306 |
| T-2G-1 | **T-2G** (dump) | 2 GiB (1,365 MiB) | 1 bomb | **OOM → `kill -9` → RS exit +5.63 s** | dump 854,791,272 B: one `byte[]` ≥ 64 MiB = **c7 801,901,056 B** (96.3 % of dumped bytes); OOM-raising thread's HPROF trace `OutOfMemoryError.<init>` ← `HeapByteBuffer.<init>` ← `ByteBuffer.allocate` ← `ByteBufferOutputStream.allocate(:81)` ← `checkSizeAndGrow(:103)` ← `write(:137)` ← `IOUtils.copyLarge` … ← `CellBlockBuilder.decompress(:299)` ← `(:281)` ← `createCellScannerReusingBuffers(:267)` ← `ServerRpcConnection.processRequest(:622)` (thread name not resolved by the first version of `hprof_summary.py`, fixed before T-2G-2; same stack as T-2G-2/3); jstat OU peak 1,062.5 MiB +2.4 s; `.out`: only `Killed` (A2); no RS log line at the OOM; attacker EOF +5.44 s; probe 8/8 then **0/29 (connection refused from +6.4 s)**; master: "RegionServer ephemeral node deleted" → ServerCrashProcedure |
| T-2G-2 | T-2G (dump) | 2 GiB | 1 bomb | **OOM → exit +5.60 s** | dump: c7 801,901,056 B (96.0 %); OOM thread **`RS-EventLoopGroup-1-7`**, same stack; OU peak 1,062.5 MiB; probe 8/8 then 0/29 refused (+6.3 s) |
| T-2G-3 | T-2G (dump; A2 on) | 2 GiB | 1 bomb | **OOM → exit +5.10 s** | VM output: `java.lang.OutOfMemoryError: Java heap space` / `Dumping heap to …` / `Heap dump file created [856115223 bytes in 0.926 secs]` / `# -XX:OnOutOfMemoryError="kill -9 %p"` / `#   Executing /bin/sh -c "kill -9 1378360"...`; dump c7 (96.2 %), OOM thread `RS-EventLoopGroup-1-7`, same stack; GC log: one Full GC before the OOM, old at 1,062.5 MiB; probe 8/8 then 0/29 refused (+5.9 s) |
| C-2G-1..3 | **C-2G** (V2) | 2 GiB | 1 control frame (A1) | **none** 3/3 | `OK` at +0.21 / +0.22 / +0.20 s; OU **0 MiB** throughout (no old-generation rise); no WARN; `RequestSize_max` 2,088,957; probe 100 % (≥ 240/240 after) |
| I-2G-1..3 | **I-2G** (V4; diagnostic build) | 2 GiB | 1 bomb, then 1 control on the same connection | **none** 3/3 | bomb rejected by the patch at +1.47 / +1.52 / +1.51 s (`IllegalStateException: OOM-exp B3 patch: decompressed cell block exceeds 268435456 bytes`, the same WARN path), control **`OK`** +0.12–0.15 s later; OU ≤ 106.6 MiB, OU+EU ≤ 632 MiB; probe 100 % |
| S1-4G | **S1** (dump) | 4 GiB (2,731 MiB) | 1 bomb | **OOM → exit +9.64 s** | dump 1,666,874,687 B: **c8 1,603,802,112 B** live (97.5 %), OOM thread `RS-EventLoopGroup-1-7` in `ByteBufferOutputStream.allocate` (the MAX step: two live buffers of one request); GC log: concurrent mode failure, then `Full GC (Allocation Failure) CMS: 1,597,354K→1,595,880K(2,796,224K)`; OU peak 2,324.7 MiB; probe refused from +10.6 s |
| S1-6G | S1 | 6 GiB (4,096 MiB) | 1 bomb | **none** | `BufferOverflowException` at **+12.12 s**, WARN in `RS-EventLoopGroup-1-7`; **OU peak 3,607.8 MiB** of 4,096; probe 24/24 (p99 1.9 s), after 240/240 |
| S1-5G | S1 | 5 GiB (3,413 MiB) | 1 bomb | **OOM → exit +8.63 s** | VM: `# java.lang.OutOfMemoryError: Java heap space` → `kill -9`; OU peak 2,324.8 MiB (c8 in old, MAX refused); probe refused from +9.2 s |
| M-1 | **M** side arm (dump) | HMaster 2 GiB (RS 2 GiB bystander) | 1 bomb to port 16000 | **HMaster OOM → exit +5.13 s** | dump 859,512,179 B: c7 801,901,056 B (96.3 %); OOM thread `RS-EventLoopGroup-1-7` of the **HMaster** (it inherits the RS event-loop group), same stack; the probe's put/get kept working (120/120 after: the data path does not need the master; master-only services were not probed) |
| T-def-1 | **T-def** (dump) | default 30.0 GiB (28,388 MiB) | 32 × 4 bombs (latch; 128 frames written in 0.05 s) | **OOM ≈ +158–163 s → dump 82.5 s → exit +245.45 s** | VM: `java.lang.OutOfMemoryError: Java heap space`, `Heap dump file created [30556102709 bytes in 82.486 secs]`, `kill -9`; **dump: 32 `byte[]` ≥ 64 MiB = 6 × c8 + 26 × c7 = 30,472,240,128 B (28.4 GiB) = 99.8 % of dumped bytes; 32 threads `RS-EventLoopGroup-1-7` … `-1-38` with `CellBlockBuilder.decompress` on the stack; OOM raised in `RS-EventLoopGroup-1-35`**; OU peak 28,331.1 of 28,388.4 MiB (+142 s); GC log: 9 Full GCs (concurrent mode failure, `GCLocker Initiated GC`), STW 155 s in total, max 20.0 s; no bomb finished (0 WARN); K: `receivedBytes` +66,842,554 B (= 32 frames: each loop read one frame and is busy inflating it), `queueSize` max 255 B (the probe's calls), `numOpenConnections` 35; probe 60/67 (first failure +41.6 s `TIMEOUT`, ops up to 46 s), then 0/29 refused |
| T-def-2 | T-def | default 30.0 GiB | 32 × 4 bombs | **OOM → exit +138.0 s** | VM `# java.lang.OutOfMemoryError: Java heap space` → `kill -9`; OU peak 28,331.2 MiB; 8 Full GCs, STW 132.9 s, max 21.4 s; 0 WARN; `receivedBytes` +66,836,533 B, `queueSize` ≤ 612 B; probe 50/53 (timeouts from +40.0 s), then refused |
| T-def-3 | T-def | default 30.0 GiB | 32 × 4 bombs | **OOM → exit +26.67 s** | VM `# java.lang.OutOfMemoryError: Java heap space` → `kill -9`; OU 26,802.6 MiB at +25.3 s; the GC log (buffered; its tail is lost with `kill -9`) ends at old 27,446,051 K (97 % of max old) amid `GCLocker Initiated GC` young collections; 0 WARN; `receivedBytes` +66,832,449 B, `queueSize` 0; probe 42/42 (p99 1.9 s), then refused from +27.5 s |
| C-def-1..3 | **C-def** (V2) | default 30.0 GiB | 32 × 4 control frames | **none** 3/3 | replies **128/128 `OK`**, **125 + 3**, **126 + 2** `CallQueueTooBigException` ("too many items queued": the call-queue length check at dispatch, `ServerRpcConnection.java:663`, D4, acting on the burst of dispatched calls); all replies within 0.5–2.2 s; OU peak 703–722 MiB (128 × 6.26 MB initial buffers plus responses; < 1 GiB as predicted); `receivedBytes` +267.4 MB (all 128 frames), `RequestSize_max` 2,088,957; probe 100 % |
| I-def-1..3 | **I-def** (V4; diagnostic build) | default 30.0 GiB | 32 × 4 bombs + 1 control per connection | **none** 3/3 | **128/128 bombs rejected** by the patch (first at +11.0–13.3 s, last at +45.1–45.7 s), WARN on **32 distinct event-loop threads**, **32/32 controls `OK`**; no Full GC, no concurrent mode failure, STW ≤ 0.9 s per pause (≈ 41 s in total over ≈ 45 s); OU peak 18,624.9 / 21,607.0 / 16,384.7 MiB (floating garbage of ≈ 650 MB allocated per rejected bomb; §3.3 note 6); probe 84/84, 90/90, 90/90 (p99 1.3–2.5 s), after 100 % |
| S2-k4 | **S2** (multiplicity search) | default 30.0 GiB | 4 × 4 bombs | **none** | **16/16 `BufferOverflowException`** replies (+19.0 … +78.9 s), WARN on 4 distinct event loops; OU occupancy peak 21,416.9 MiB (+24.9 s, mostly dead buffers), no Full GC, no concurrent mode failure, STW max 5.4 s; probe 142/142 (p99 2.5 s), after 240/240 |
| S2-k8 | S2 | default 30.0 GiB | 8 × 4 bombs | **OOM → exit +24.68 s** | VM `# java.lang.OutOfMemoryError: Java heap space` → `kill -9`; OU 24,913.8 MiB at +22.8 s; no bomb finished (0 WARN); probe 42/42, then refused from +25.4 s |
| S2-k12 | S2 | default 30.0 GiB | 12 × 4 bombs | **OOM → exit +73.83 s** | VM `# java.lang.OutOfMemoryError: Java heap space` → `kill -9`; OU 28,107.8 MiB at +72.4 s; 1 Full GC, STW max 23.7 s; 0 WARN; probe 56/57 (one 20-s timeout at +62.4 s), then refused. Two failing steps: S2 stopped (16, 24 not run) |

**U versus K (V3).** Per request, U (old-generation rise, independent of the RPC counters) is **3,607.8 MiB** whenever the
inflation reaches the array cap (R0, R0b, S1-6G), i.e. both live members of the doubling chain at its last step, against
K = one 2,088,311-byte frame (`receivedBytes`), **≈ 1,810 ×**; the per-request cap `hbase.ipc.max.request.size` (256 MiB)
checks only that frame and the call-queue byte cap (1 GiB) never sees the request (`queueSize` 0 in every bomb run, the
`RequestSize` histogram never records a bomb). At the default heap the dump attributes **28.4 GiB (99.8 % of the heap)** to
32 inflation buffers, while `receivedBytes` counts 66.8 MB and `queueSize` ≤ 612 B. The dumps also show the predicted
fingerprints exactly (c7 = 801,901,056 B live at the c8 step at 2 GiB; c8 = 1,603,802,112 B live at the MAX step at
4 GiB; 6 × c8 + 26 × c7 at the default heap).

### 3.2 Predictions against readings

- **Path, size and fingerprints:** as predicted (C = 2,088,284 B exactly; WARN thread and stack; OU rise 3.52 GiB ≥ 3.3 GiB;
  `queueSize` 0; c7 at 2 GiB, c8 at 4 GiB). **Time per bomb:** 10.3–12.1 s alone, not the predicted 1–6 s (the server
  inflates through Hadoop's `DecompressorStream`, 4 KiB reads, and 8 KiB `IOUtils` copies).
- **T-2G:** predicted OOM ≤ 10 s with c7 live and the stack in `ByteBufferOutputStream.allocate` ← … ← `decompress`;
  measured exit at +5.1–5.6 s, all three dumps exactly so (row **O2**: c8 = 1,529.5 MiB > max old 1,365.4 MiB → **refused
  single allocation**).
- **S1:** predicted 4 and 5 GiB OOM at the MAX step, 6 GiB survives: measured exactly so (boundary 5–6 GiB).
- **T-def:** predicted OOM within 5–60 s with back-to-back CMS full GCs, ≥ 8 fingerprint arrays ≥ 80 % of the heap, ≥ 8
  stacks, `queueSize` ≈ 0: measured OOM at +27, +138, ≈ +160 s (two of three later than predicted: 32 inflations share the
  CPUs, and the zlib inflaters' JNI critical sections delay collections — `GCLocker Initiated GC` throughout), full-GC
  thrash in T-def-1/2 (9 and 8 full GCs, 133–155 s STW), **32 arrays at 99.8 %, 32 stacks**, `queueSize` ≤ 612 B.
- **S2:** predicted k = 4 survives and the first failing k is 8 or 12 (at most 16): measured **k = 4 survives** (16/16 `BufferOverflowException`), **k = 8 fails** (+24.7 s, close to the synchronized estimate 8 × 3.49 GiB ≈ the usable heap) and k = 12 fails (+73.8 s); stopped after two failing steps.
- **Controls:** no OOM 6/6; every 2 GiB control `OK`; at the default heap 379 of 384 `OK` and 5 rejected by the call-queue
  length check (not predicted; a protective rejection of dispatched calls, which the bombs never reach); old rise
  0 MiB (2 GiB) and ≤ 0.72 GiB (default).
- **Interventions:** no OOM 6/6, one rejection per bomb (387 of 387), the `--then-ctl` calls `OK` (99 of 99), probe ≥ 99 %;
  the predicted "old rise ≤ 14 GiB" at the default heap read 16.0–21.1 GiB of **occupancy** (garbage included; note 6).
- **Outcome rows:** O1/O2 (endpoint); O3–O9 not seen (no OOM in another thread first, no `GC overhead limit exceeded`, no
  harness path error after A1, no fallback needed: O6 and O7 did not apply, every connection on its own event loop — 32
  distinct threads in the T-def dump and the I-def WARNs —, no kernel OOM-kill).

### 3.3 Deviations from the design and notes

1. **A1 — control payload.** The frozen raw random control made the server drop its reply (the handler echoes the request
   cell scanner into the `GetServerInfo` response and a random block fails KeyValue decoding). Fixed before any control-arm
   reading (valid KeyValue cells, same frame size ± 0.1 %); R0 rerun as R0b (one rerun for an invalid run).
2. **A2 — instrument files.** The shipped `hbase-daemon.sh` overwrote the RS GC log after an RS death (`cleanAfterRun` →
   `hbase zkcli` with `HBASE_REGIONSERVER_OPTS`) and its outer shell overwrites the VM's OOM text in the `.out` with `Killed`.
   From T-2G-3 on, per-pid GC logs and `-XX:+LogVMOutput` copies keep them. T-2G-1/2 rely on the HPROF trace (which shows
   `java.lang.OutOfMemoryError.<init>` on the event-loop thread), the dump, the `Killed` line and the exit; their GC trend is
   from jstat only.
3. **Endpoint flag fixes in `run.sh`** (bookkeeping only): the first A2 version matched the echoed command line
   (`-XX:OnOutOfMemoryError`) in C-2G-1/2's RESULT files, and the no-dump VM text (`# java.lang.OutOfMemoryError`) was missed
   in S1-5G's; the three RESULT files were corrected by hand (annotated) from the VM logs. No decision depended on them
   (S1-6G and S1-5G ran with the fixed flag).
4. **Time per bomb and T-def timing** were longer than estimated (§3.2); the load was reached in every run (all frames
   written in 0.05 s; 32 distinct inflating threads; no O8).
5. **Young-generation cap on 40 CPUs** (2,329.6 MiB, §3.0) differs from §2.4's ≥ 64-CPU assumption; it changes only the
   8 GiB and default-heap old sizes (larger), not any 2–6 GiB prediction.
6. **I-def old-generation occupancy.** Each rejected bomb still allocates the chain c0 … c5 plus a 256 MiB buffer
   (≈ 650 MB, of which ≤ 447 MiB live at once); 128 of them on 32 loops leave 16–21 GiB of **dead** arrays in the CMS old
   generation until a concurrent cycle sweeps them. No full GC, no concurrent mode failure, no OOM, and the probe kept
   ≥ 99 % success; the live bound (32 × 447 MiB ≈ 14 GiB) is the frozen prediction's quantity.
7. **C-def call-queue rejections** (5 of 384 control calls): `CallQueueTooBigException` "too many items queued" from the
   length check at dispatch (D4); the control arm still shows no OOM and a ≤ 0.72 GiB old rise.
8. **Echo of request cells** (seen while fixing A1): for a method that ignores the request's cell scanner
   (`GetServerInfo`), a decompressed cell block ≤ `MAX_ARRAY_SIZE` is re-encoded and recompressed into the response.
   Not measured at size; recorded for the owner (§4).
9. **Dumps:** all analysed (`hprof-summary.txt` per run) and deleted; size and sha256 prefix in
   [`logs/deleted-dumps.txt`](logs/deleted-dumps.txt): T-2G-1 `19a94771…`, T-2G-2 `3bf642dc…`, T-2G-3 `8e4f5968…`
   (0.85 GB each), S1-4G (1.67 GB), M-1 (0.86 GB), T-def-1 (30.6 GB, written in 82.5 s).
10. **Node time:** 27 runs (≤ 40), 05:38–07:36 UTC ≈ 2.0 h (≤ 8 h); D-def was not needed (T-def-1's dump shows
    32 stacks ≥ 8).

## 4. Conclusion (stage 2)

- **Verdict:** **true positive** ([`oom-agent-playbook.md`](../../../oom-agent-playbook.md); a refused single allocation
  counts, labelled, carry-over ruling in [`node-requirements.md`](../../node-requirements.md)).
- **Protocol status (detail):** `verified-OOM · deployment`, two conditions: **(A) 2 GiB, one request** — endpoint
  **refused single allocation (`Java heap space`, one oversized request) → `kill -9` → RS exit**, 3/3; one request still
  kills 4 and 5 GiB (two live buffers of one request) and not 6 GiB; **(B) shipped default heap 30.0 GiB, 32 concurrent bomb
  connections** — endpoint **heap filled by 32 concurrent inflation buffers → `Java heap space` → `kill -9` → RS exit**,
  3/3; the smallest failing count in the S2 search is **k = 8** (k = 4 survives). Direction **bypass — accounting mismatch** (U > C with K ≤ C), interpretation: suspected implementation
  defect (no output bound on a client-chosen decompression; the TODO at `CellBlockBuilder.java:296`).

| | Requirement | Evidence |
|---|---|---|
| V1 | ≥ 3 failing runs | T-2G-1/2/3 **3/3** (exit +5.1–5.6 s); T-def-1/2/3 **3/3** (exit +27–245 s); plus S1-4G, S1-5G, M-1 1/1 each ; S2 k = 8 and k = 12 1/1 each |
| V2 | matched control ≥ 3, no endpoint | C-2G-1/2/3 and C-def-1/2/3: **0/3 each** (same header and compressor, frame within 0.031 %, 2 MB inflated; `OK` replies; old rise 0 / ≤ 0.72 GiB); S1-6G and R0/R0b (one request survives at ≥ 6 GiB) |
| V3 | U independent of K | U: old-generation rise 3,607.8 MiB per request (jstat, GC log), dump fingerprints (c7 / c8 / 32 arrays = 99.8 %); K: `receivedBytes` 2.09 MB per frame read, `queueSize` 0–612 B, no `RequestSize` entry for a bomb; ratio ≈ 1,810× per request |
| V4 | intervention ≥ 3, no endpoint | I-2G-1/2/3 and I-def-1/2/3 **0/3 each** (decompressed size bounded at `hbase.ipc.max.request.size`; 387/387 bombs rejected, 99/99 following controls `OK`, probe ≥ 99 %); the original failure reproduced on the unmodified build in the same session (T arms) |
| V5 | first error + holder | VM `java.lang.OutOfMemoryError: Java heap space` → `Executing /bin/sh -c "kill -9 <pid>"` (T-2G-3, S1, M, T-def via `LogVMOutput`); HPROF trace of the OOM thread (`RS-EventLoopGroup-1-7` at 2 and 4 GiB, `-1-35` at the default heap) from `OutOfMemoryError.<init>` down to `ServerRpcConnection.processRequest(:622)` through `CellBlockBuilder.decompress(:299)`; dumps: the D1 arrays are 96–97.5 % (2–4 GiB) and 99.8 % (default) of the heap |
| V6 | default constraints | every capacity constraint at its shipped default in every T run (§3.0, `conf-resolved.txt`); only the heap budget varies |
| V7 | acceptable budget | 2 GiB (ideal) and the **shipped default heap 30.0 GiB** (JDK 8 ergonomics, no `-Xmx`); single-request heap boundary 5–6 GiB (S1); default-heap multiplicity boundary between k = 4 (survives) and k = 8 (fails), r = 4 (S2) |

- **Reason:** under the default `simple` authentication any network client may name the cell-block codec and compressor in
  its connection header, and the RegionServer instantiates Hadoop's `DefaultCodec` for it. For each request that carries
  a cell block, the Netty event-loop thread that read the frame inflates the whole block before dispatch into a heap
  `ByteBufferOutputStream` that starts at 3 × the compressed length and doubles, with no bound but the 2 GiB array cap.
  Both request-size controls charge the compressed bytes: the 256 MiB `hbase.ipc.max.request.size` checks the 2.09 MB
  frame, and the 1 GiB call-queue byte cap is checked with the frame length and never charged for a request that fails
  before dispatch. A 2,088,311-byte `GetServerInfo` frame whose cell block is 2 GiB + 1 MiB of zlib-compressed zeros
  therefore makes one event loop hold **3.5 GiB** (≈ 1,800 × the bytes any counter sees). A 2 GiB RegionServer cannot
  allocate the next 1.5 GiB step at all (refused single allocation, 3/3), and 4–5 GiB heaps cannot hold the last step's
  two buffers; the VM's `OutOfMemoryError` on the event loop fires the shipped `kill -9` before any `catch` runs, and
  every other user loses the RegionServer. At the shipped 30 GiB default heap one request survives (it ends in a
  `BufferOverflowException` reply), but each connection inflates on its own event loop (2 × CPUs = 80 of them), so 32
  concurrent bomb connections (≈ 67 MB sent) fill the heap with 32 inflation buffers and kill the RegionServer 3/3, after
  up to ≈ 2.5 min of full-GC thrash in which other users' operations time out. Matched 2 MB cell blocks do not, and
  bounding the decompressed size at the request cap removes the endpoint without stopping legitimate compressed calls.
  The HMaster runs the same code and dies the same way (arm M).
- **For retry:** not applicable.
- **Owner notes:** (a) The 2 GiB endpoint is a refused single allocation (labelled; carry-over ruling); 4–5 GiB fail with
  two live buffers of one request, and the default heap with a heap filled by 32 concurrent buffers — three forms of the
  same holder. (b) The default-heap condition needs deliberate volume (32 connections, owner point 1 of §2.9): the default-heap boundary is between 4 and 8 concurrent bomb connections (S2; 8 connections send ≈ 17 MB before the OOM at +24.7 s).
  (c) The queued-call variant (OC-159/OC-195, owner point 3) was not run. (d) The request-cell echo of note 8 may deserve a
  look as a separate path (a bomb that inflates to just under 2 GiB would be dispatched, kept in the call and re-encoded
  into the response); not filed. (e) Instrument lesson for every HBase case (A2): after a daemon death the shipped
  `hbase-daemon.sh` overwrites `-Xloggc` files named in `HBASE_REGIONSERVER_OPTS` and the VM's OOM text in the `.out`;
  use `%p` file names and `-XX:+LogVMOutput`. (f) Time per bomb (10–12 s) and the default-heap OOM times (27–160 s) were
  longer than estimated; the result does not depend on them.
- **Node state:** `pc82` after the last run (checked 2026-12-09 07:36 UTC): no java process, no HBase/ZooKeeper JVM, no listener on 2181 or 16000–16030, no batch driver, sampler or client of ours; node lock `/mydata/s4/NODE-LOCK` (owner line ours) removed; every heap dump analysed and deleted ([`logs/deleted-dumps.txt`](logs/deleted-dumps.txt)). Left: `/mydata/jingsong-oom-hbase/B3/` = **43 MB** — `runs/` (27 run folders: daemon logs, GC and VM-output logs, samples, attacker/probe logs, readings; distribution copies and table data deleted by `run.sh`), `harness/` (sources, classes), `payload/` (bomb.bin, ctl.bin, the raw R0 control, 6 MB), `patch/` + `src-i/` (the intervention classes and patched source), `excerpts/` (= this folder's `logs/<run>/`), `batch.log`, `deleted-dumps.txt`, driver logs. Undo: `sudo rm -rf /mydata/jingsong-oom-hbase/B3`. Other folders under `/mydata` were not touched.

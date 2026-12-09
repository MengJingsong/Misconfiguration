# B2 — MasterRpcServices.reportRSFatalError: a forged RegionServer fatal report of ≈ 256 MiB is materialized ≈ 8× on the HMaster heap before the 1 MiB `rsFatals` buffer evicts it  <!-- file: hbase/cases/MasterRpcServices.reportRSFatalError--forged-report-text-copied-before-eviction/MasterRpcServices.reportRSFatalError--forged-report-text-copied-before-eviction.md -->

| Field | Value |
|---|---|
| Case ID | `B2` = `hbase:B2` (B = bypass case; README "ID prefixes"; number = wave-1 rank 2) |
| From | `hbase:OC-232` of the phase 1 OOM candidate list (triage rank 2 of 2026-12-08; wave-1 rank 2); duplicates `hbase:OC-233`, `hbase:OC-234`, `hbase:OC-235` (triage §1 group 2) |
| Phase-1 case file | [`hbase.master.buffer.for.rs.fatals-add-maxSizeBytes--autonomous`](../../../../capacity-enforcement-exp/hbase/stage3-ai-deep-read/jingsong/cases/hbase.master.buffer.for.rs.fatals-add-maxSizeBytes--autonomous.md) (order 60; OC-232, OC-233) and [`hbase.master.buffer.for.rs.fatals-add-maxSizeBytes-2--autonomous`](../../../../capacity-enforcement-exp/hbase/stage3-ai-deep-read/jingsong/cases/hbase.master.buffer.for.rs.fatals-add-maxSizeBytes-2--autonomous.md) (order 61; OC-234, OC-235) |
| System / pinned source | HBase 2.6.7 (`rel/2.6.7`, `~/hbase-2.6.7`); built distribution `/mydata/jingsong-s4-hbase/hbase-2.6.7` on the HBase stage-4 nodes; OpenJDK `1.8.0_514`; hbase-thirdparty 4.1.14 (protobuf, Netty 4.1.131), log4j 2.25.4 |
| Stage 1 (design) | fresh OOM agent (stage 1), 2026-12-09 |
| Stage 2 (verify) | fresh OOM agent (stage 2), 2026-12-09, `pc91` (pc91 clock 2026-12-08 22:07 – 2026-12-09 02:16 MST; 48 runs, ≈ 4.1 h of node time; amendments A1–A2 in [`amendments.md`](amendments.md)) |
| Verdict | **true positive** — `verified-OOM · deployment` (2 GiB 3/3 HMaster exits; heap boundary 3 GiB on one connection, 6 GiB on four (8 GiB 1/5); 30 GiB default heap 0/3 with each load) |
| Client type | malicious — forges a RegionServer-to-master `RegionServerStatusService.reportRSFatalError` call (an internal RPC no ordinary client sends) with a ≈ 256 MiB error text; a real aborting RegionServer sends a few KB once per abort (owner rule 2026-12-08) |

## Summary

- **Conclusion (stage 2):** **true positive** (`verified-OOM · deployment`, heap boundary below the default heap). One
  forged `reportRSFatalError` call of N = 268,369,920 B of ASCII kills a 2 GiB HMaster in 8–9 s (3/3): the priority
  handler throws `OutOfMemoryError: Java heap space` while copying the text, and the shipped
  `-XX:OnOutOfMemoryError="kill -9 %p"` ends the process. A JFR census measured **13.000 N** of heap allocated per call in
  7 full copies (up to 8N live) against the N wire bytes the call queue charges. A 2 GiB dump showed the handler holding
  `msg` and `errorText` (2 × 2N) as `getBytes` asked for 3N more. Controls: the same bytes as 273 calls of 960 KiB (3/3
  up) and the one-class intervention that decodes at most 64 KiB (3/3 up, call ok). Budget search: with the calls of each
  wave on one connection, the frozen load, the master reads one 256 MiB frame about every 6 s, so calls barely overlap;
  the boundary is **3 GiB** (0/3 at 4, 6 and 30 GiB). With each call on its own connection (A1), 4 calls fill the 1 GiB
  call queue; the boundary is **6 GiB** (3/3 at 4 and 6 GiB, 1/5 at 8 GiB, 0/3 at 12 GiB and at the shipped 30 GiB
  default heap). A 6 GiB dump held four calls' copies in four handlers (5.0 GiB). It also held a fifth copy made by the
  master's `ClusterStatusChore` through `TaskMonitor`'s snapshot of running RPCs: a new copier, an owner note.
- **Hypothesis under test (stage 1):** at the shipped defaults (`simple` authentication, no authorization), any host that reaches
  HMaster port 16000 can call `reportRSFatalError` with any `error_message` up to the 256 MiB request limit. Nothing checks
  the sender or the length (`MasterRpcServices.java:619-627`). Before the 1 MiB `rsFatals` buffer evicts the message
  (`MemoryBoundedLogMessageBuffer.java:52-61`), the handler builds it whole several times on the heap: the decoded
  `String` cached in the request (2N on JDK 8), the concatenation's `StringBuilder` and `String` (2N + 2N), log4j's layout
  builder (2N), and `getBytes(UTF_8)`'s 3N scratch plus N trimmed copy. Peak live per call ≈ **8N ≈ 2.0 GiB** for
  N = 256 MiB − 64 KiB of ASCII. The only in-flight control, the call-queue byte limit (1 GiB), charges the N wire bytes
  only (`ServerRpcConnection.java:537`, `:581-590`), though its own comment says the charge stands for the heap the call
  occupies (`CallRunner.java:58-61`).
- **Predicted endpoint (stage 1):** a VM-raised `OutOfMemoryError: Java heap space` in a priority RPC handler of the HMaster, ended
  by the shipped `-XX:OnOutOfMemoryError="kill -9 %p"` (or `exitIfOOME` → `halt(1)`): **HMaster process exit within
  seconds of one forged call at a 2 GiB heap** (3/3 predicted). Larger heaps need several calls in flight. The call
  queue admits at most 4 such calls, and the buffer's monitor serializes the 4N `getBytes` step, so the reachable peak is
  ≈ 26N ≈ 6.5 GiB (≤ 8.0 GiB in log4j's thread-local mode) plus baseline. **Predicted heap boundary 4–6 GiB; no endpoint at
  8 GiB or above, nor at the shipped default heap (≈ 31 GiB, JDK 8 ¼ of RAM).**
- **Root cause (confirmed by stage 2):** bypass by accounting mismatch plus late enforcement. The call-queue limit counts request bytes,
  not the ≈ 8× heap copies the handler makes from them. The `rsFatals` cap is checked only after the whole message has
  been encoded. No length check sits before either.

## 1. Candidate

### 1.1 The candidate row (quoted from `phase1-oom-candidates.md` on 2026-12-09)

> | OC-232 | 2026-12-07 | `hbase.master.buffer.for.rs.fatals-add-maxSizeBytes--autonomous` | autonomous | Master: reportRSFatalError copies the error text about three times on the handler (protobuf String, concatenated msg, UTF-8 byte[] for the buffer) before the buffer's eviction loop runs. Nothing checks sender or size. Only the 256 MiB request size and 1 GiB call-queue byte limits apply, and they count raw request bytes, not these copies. Four 256 MiB reports can be in flight together: about 3 GiB extra (JDK 11+) to about 8 GiB (JDK 8) beyond the 1 GiB of requests, past a typical master heap. [details](runs/p1-hbase-2026-12-08.md#oc-232) | — | open |

Details (`runs/p1-hbase-2026-12-08.md#oc-232`), in short: the retained buffer is bounded (evicts until
`usage <= maxSizeBytes`; estimate UTF-8 length + 100 ≥ real size); the per-call work before eviction is not. JDK 8
estimate "about 7-8N, about 2 GiB per call"; 4 concurrent calls admitted by the 1 GiB call queue; HIGH_QOS handlers;
"Not counted: the log4j2 formatting of the full `msg` before `%.1000m` truncates it".

Triage (`runs/triage-2026-12-08.md` §3, rank 2): class B; "default-reachable: yes. No sender or size check
(`MasterRpcServices.java:619-626`). The buffer evicts only after the add (`MemoryBoundedLogMessageBuffer.java:55-60`)";
single node; daemon **HMaster**; lowest privilege "unauth. to port 16000 (a forged
`RegionServerStatusService.reportRSFatalError`) [secured: an RS principal, so the secured case is out]"; client
malicious; "about 1–1.3 GiB live per call on JDK 11+ and about 2.2 GiB on JDK 8 … The 1 GiB call queue admits 4 calls
at once. Run: seconds … **The only HMaster holder in the open set.**" §4 note 5: "the size depends on the JDK (compact
strings) and on log4j's layout buffer." Wave plan: "one forged RPC to 16000; seconds; raw RPC; 4–6 h".

**Checked against the source (§2.1); corrections and additions to the rows:**
- **No heap copy of the frame.** The request frame stays in Netty's pooled *direct* memory (`NettyRpcServer.java:315`,
  `NettyRpcFrameDecoder.java:103`), and the parse aliases it (`ServerRpcConnection.java:412`; hbase-thirdparty
  `CodedInputStream$ByteInputDecoder.readBytes` wraps the `ByteInput` when aliasing is on). The parsed `error_message` is
  an aliasing `ByteInputByteString`, so OC-234/235's "frame P" is direct memory, not heap.
- **Two copies the rows did not list.** `getErrorMessage()` → `ByteInputByteString.toStringInternal` first copies the
  bytes to a heap `byte[N]` (`toByteArray`) and then decodes them (JDK 8 `StringCoding.decode`: `char[N]` = 2N). The
  concatenation at `:623` builds a 2N `StringBuilder` array *and* a 2N `toString` copy. With log4j's layout builder (2N) and
  `getBytes`'s 3N scratch plus N trimmed copy (JDK 8 `StringCoding.encode` → `safeTrim` → `Arrays.copyOf`, checked in
  `rt.jar` of 1.8.0_514), one call **allocates ≈ 13N** and **holds at most ≈ 8N live** (§2.4).
- **The `getBytes` step is serialized.** `MemoryBoundedLogMessageBuffer.add` is `synchronized` (`:52`), and the encode
  runs inside it (`new LogMessage`, `:53`, `:102`). Four concurrent calls cannot all be at their 8N peak at once. The rows'
  "4 × 2.2 GiB ≈ 9 GiB" becomes ≈ 26N ≈ 6.5 GiB.
- **Default heap.** The rows say "past a typical master heap" (1–8 GiB). The shipped default on these 125 GiB nodes is
  ≈ 31 GiB (JDK 8 ¼ of RAM, node-requirements.md). The ceiling arithmetic (§2.4) says the endpoint stops well below it.
  The design therefore searches for the heap boundary (V7) and names it.

### 1.2 Duplicates and what this design covers

| Row | Holder and trigger | Covered here |
|---|---|---|
| `OC-232` | handler copies of a forged `error_message` before `rsFatals.add` evicts it; 4 concurrent calls | yes (primary) |
| `OC-233` | same; adds log4j's full-message builder and the Netty frame | yes. Log4j builder: counted (D5). Frame: direct memory, recorded only (D1) |
| `OC-234` | same; "≈ 9P per call on JDK 8" incl. frame and builder; `checkOOME` → `halt(1)` | yes. The ≈ 9P is corrected to 8N heap peak + N direct (§1.1) |
| `OC-235` | same; "4–10× the request bytes"; policy ACL `*` (`conf/hbase-policy.xml:44-47`) | yes |

Not covered: the `ServerName.host_name` field as a second amplifier. It is decoded (2H), lower-cased and concatenated into
`ServerName.serverName` (`ServerName.java:102-111`, `:281-284`), and then appears again in `msg`. That is ≈ 10× per host
byte against 8× per message byte. The design uses a short host name. A host-name payload would raise the ceiling of
§2.4 by at most ≈ 25 % and would not change the boundary class (it stays below 31 GiB).

### 1.3 Phase-1 cases and stage 4

- **Phase-1 cases:** constraint `hbase.master.buffer.for.rs.fatals` (default 1,048,576 B; Java literal at
  `HMaster.java:499-500`, no `hbase-default.xml` entry; read once in the constructor). Check: `while (usage > maxSizeBytes)`
  (`MemoryBoundedLogMessageBuffer.java:57`). Both estimate `positive` (the cap bounds the retained heap). Both name the
  per-call materialization before eviction as outside the key, and OC-232–235 were found from that.
- **Stage 4, order 60** (`pc85`, 2026-12-08): **true positive, Confirmed — caps** on both tiers. With
  400 × 1,000,000-B reports sent over RPC to a live HMaster, the buffer kept 1 / 67 / 268 messages at 1 / 64 / 256 MiB,
  and the master's live heap grew by count × 1,000,104 B. The control at 1 GiB kept 400 (+400.3 MB).
  **Priors for this design:** (a) `reportRSFatalError` accepted 400 calls from a non-RegionServer client with server name
  `fake-rs,16020,1` (no security configured). (b) The calls ran on `RpcServer.priority.RWQ.Fifo.read.handler` threads.
  (c) Their 1 MB request frames sat in pooled Netty direct memory (NMT Internal +12.6 MB), not heap. (d) The master ran
  JDK 8 with CMS (the `bin/hbase` default) at `-Xmx2g`. (e) `%.1000m` keeps the **last** 1,000 characters of a long
  message, so the WARN line loses the server name. (f) Its sender `RsFatalFlood.java` (HBase internal `RpcClient` plus the
  generated `RegionServerStatusService` stub) is the model for this design's client.
- **Stage 4, order 61** (`pc91`, 2026-12-08): **true positive, Confirmed — caps** (15 / 255 messages kept at 1 / 16 MiB;
  standalone HMaster). Measurement traps it recorded, which apply here: `/dump` on the HMaster works **once per process**
  (the `StateDumpServlet` redaction bug), and each new client connection starts one more Netty event-loop thread with
  ≈ 120 KB of live heap.
- Neither stage-4 run sent a message larger than 1 MB or measured the transient copies. This case tests that.

### 1.4 JIRA prior art (read-only; nothing posted)

Snapshot 2026-12-09 ≈ 04:55 UTC. Public REST API `https://issues.apache.org/jira/rest/api/2/search`, `project = HBASE`,
requests ≥ 2.5 s apart. Raw JSON is in `jira/` here (`q1.json`–`q12.json`, issue files `<KEY>.json`); the query script is
`jira/jq.sh`.

| # | JQL (after `project = HBASE AND`) | Hits | On point |
|---|---|---|---|
| q1 | `text ~ "reportRSFatalError"` | 10 | **HBASE-19402** related; HBASE-13351 (priority annotation) related; rest off point |
| q2 | `text ~ "rsFatals"` | 0 | — |
| q3 | `text ~ "MemoryBoundedLogMessageBuffer"` | 11 | HBASE-4275 (origin of the feature) related; rest refactors |
| q4 | `text ~ "hbase.master.buffer.for.rs.fatals"` | 0 | — |
| q5 | `text ~ "ReportRSFatalErrorRequest"` | 1 | none (HBASE-22050, RS shutdown NPE) |
| q6 | `text ~ "RegionServerStatusService" AND (text ~ "OutOfMemoryError" OR text ~ "OOM")` | 4 | none (HBASE-16807, -13351, -11747, -13294) |
| q7 | `summary ~ "RegionServerStatusService"` | 1 | **HBASE-19402** |
| q8 | `text ~ "fatal error" AND text ~ "master" AND (text ~ "OutOfMemoryError" OR text ~ "heap")` | 17 | none on point |
| q9 | `(text ~ "unauthenticated" OR text ~ "spoof" OR text ~ "forged") AND text ~ "RegionServerStatus"` | 0 | — |
| q10 | `summary ~ "fatal" AND summary ~ "master" AND summary ~ (size/large/memory/truncate)` | 0 | — |
| q11 | `text ~ "\"hbase.ipc.server.max.callqueue.size\"" AND text ~ (OutOfMemoryError/OOM/heap)` | 1 | HBASE-19320 (direct-memory documentation) — related, other holder |
| q12 | `text ~ "\"%.1000m\""` | 3 | none (log4j2 migration) |

Closest issues, read in full:
- **HBASE-19402** "Add missing security check for RegionServerStatusService RPCs". **Open** since 2017-12-01. It lists
  `reportRSFatalError` among the RPCs not guarded by AccessController; the discussion (2018-02) is about which principal
  should be allowed. **Related** (the same missing sender check; no memory or size aspect). It concerns secured clusters
  only; at the shipped `simple` defaults no check could apply.
- **HBASE-4275** "RS should communicate fatal 'aborts' back to the master" (fixed 0.92.0). This created the RPC and the
  buffer. Its intent was "the reason for aborting, and … the last several KB of log messages": the design expects KB-size
  reports. **Related** (origin).
- **HBASE-13351** (fixed 1.1.0/2.0.0): RS→master methods run on the priority handlers. Related (explains the routing).
- **Git history:** `master:hbase-server/.../MasterRpcServices.java` (`~/jira-s3/hbase-history.git`, 2026-12-09) has
  the same handler body (decode, concat, `LOG.warn`, `rsFatals.add`, now at `:703-711`). No size bound was added after
  2.6.7.

**Stage-1 prior-art verdict:** `new`. There is no exact or partial issue for the memory mechanism; HBASE-19402 (open) is
related. This is not a known-fixed positive control. Stage 3-a will do the full check.

## 2. Design solution (stage 1; frozen)

### 2.1 Mechanism (direction: **bypass — accounting mismatch** (the call-queue limit charges wire bytes; the handler holds ≈ 8× that in heap) **with late enforcement** (the `rsFatals` cap evicts only after the full message is materialized); technique notes: [`bypass-playbook.md`](../../../bypass-playbook.md) rows "Accounting mismatch" (fixed charged usage, varying copies) and "Periodic/late enforcement")

Path of one forged call, with N = length of an ASCII `error_message` (JDK 8, compressed oops, the pinned versions):

1. **Frame read (direct memory).** The default server is `NettyRpcServer` (`RpcServerFactory.java:56`) with
   `PooledByteBufAllocator.DEFAULT` (`NettyRpcServer.java:290-316`), which prefers direct buffers. `NettyRpcFrameDecoder`
   refuses only `frameLength > maxFrameLength` (`:78`). `maxFrameLength` = `hbase.ipc.max.request.size` = 256 MiB, a Java
   default (`RpcServer.java:196`, `:294`). Otherwise the decoder waits for the whole frame and emits a retained slice
   (`:103`). The frame is held until `call.cleanup()` (`NettyServerRpcConnection.java:86`; `CallRunner.java:156`).
   Stage-4 order 56 measured the cumulation at M + 4 MiB for an M-byte frame.
2. **Admission.** After the whole frame is read, `processRequest` takes `totalRequestSize = buf.limit()` (`:537`) and
   refuses the call only if `totalRequestSize + callQueueSizeInBytes > maxQueueSizeInBytes` (`:581-590`;
   `hbase.ipc.server.max.callqueue.size` = 1 GiB, `RpcServer.java:153`, `:285-286`; the code itself calls the check "a bit
   late"). The charge is added in `CallRunner`'s constructor (`CallRunner.java:63-70`; comment `:58-61`: "During this
   time we occupy heap"). It is removed when the handler returns (`:148`), before the response is sent.
3. **Parse (no heap copy).** `createCis` wraps the direct buffer as a `ByteInput` with aliasing on
   (`ServerRpcConnection.java:400-413`). The param is parsed with `ProtobufUtil.mergeFrom(builder, cis, paramSize)`
   (`:606`), and the generated builder stores `errorMessage_ = input.readBytes()`, an aliasing `ByteInputByteString`.
   Routing: `RegionServerStatusProtos` → `HIGH_QOS` (`MasterAnnotationReadingPriorityFunction.java:95-97`) → the priority
   executor `MetaRWQueueRpcExecutor("priority.RWQ", 20 handlers)` (`SimpleRpcScheduler.java:104-111`; read share 0.8,
   handler factor 0.5 → 8 read queues, **16 read handlers**, 2 per queue; `RWQueueRpcExecutor.java:208-238` sends
   `ReportRSFatalErrorRequest` to a read queue). No sender or ACL check: `simple` authentication
   (`hbase-default.xml:1646-1647`), service ACL `*` (`conf/hbase-policy.xml:44-47`), no `rpcPreCheck` in the handler.
4. **Handler (`MasterRpcServices.reportRSFatalError`, `:619-627`)**, heap copies in order:
   - `:621` `request.getErrorMessage()` → `ByteInputByteString.toStringInternal`: `toByteArray()` = **byte[N]**
     (transient), then `new String(bytes, UTF_8)`: JDK 8 `StringCoding.decode` allocates **char[N] = 2N bytes**, with no
     trim for ASCII. `isValidUtf8()` is true, so the generated code caches the String in the request (`errorMessage_ = s`).
     The 2N stays live until `NettyServerCall.sendResponseIfReady` nulls `param` (`NettyServerCall.java:56`) after the
     handler (`MonitoredRPCHandlerImpl` drops its reference at `markComplete`, `CallRunner.java:154`).
   - `:622` `ProtobufUtil.toServerName` (short host name here: negligible; §1.2).
   - `:623` `msg = sn + " reported a fatal error:\n" + errorText`: javac's `StringBuilder` grows once to the full length
     (**char[≈N] = 2N**), then `toString()` copies it (**2N**). The builder becomes garbage; `msg` stays live to the end of
     the handler.
   - `:624` `LOG.warn(msg)`: log4j 2.25.4 `PatternLayout` `%.1000m` (`conf/log4j2.properties:54`, appender RFA).
     `SimpleMessage.formatTo` appends the whole text to the layout's `StringBuilder` (**2N**) and only then truncates it to
     the last 1,000 characters. In log4j's thread-local mode (`log4j2.is.webapp` false) `MutableLogEvent` copies the text
     once more (**+2N**). The master's `lib/` is expected to hold `javax.servlet-api-3.1.0.jar` (it is in the assembly's
     dependency set), which makes log4j a web app with thread-locals off: one copy expected. The A0 census decides.
   - `:625` `master.rsFatals.add(msg)` (`synchronized`, `MemoryBoundedLogMessageBuffer.java:52`) → `new LogMessage` →
     `msg.getBytes(UTF_8)` (`:102`): JDK 8 `StringCoding.encode` allocates **byte[3N]** (`maxBytesPerChar` = 3) and then
     `safeTrim` → `Arrays.copyOf` → **byte[N]**. Only then are `usage += N + 100` and the eviction loop run (`:55-61`). For
     N > 1 MiB the loop evicts the new message itself (and everything older), so nothing is retained.
5. **Response.** `CallRunner` releases the call-queue charge (`:148`), marks the handler status complete (`:154`),
   releases the frame (`:156`), nulls `param` and sends a ≈ 10-byte response (`:161`). Slow-call logging cannot stringify
   the param: `getShortTextFormat` returns `"TODO: class …"` for this type (`ProtobufUtil.java:2187`), and the slow-log
   ring buffer is off by default (`HConstants.java:1683`).
6. **Failure handling.** A VM-raised heap OOM runs the shipped `-XX:OnOutOfMemoryError="kill -9 %p"` (`bin/hbase:894`,
   `:897`). If the error reaches `CallRunner`, `checkOOME` → `RSRpcServices.exitIfOOME` → `Runtime.halt(1)`
   (`CallRunner.java:163-170`; `RSRpcServices.java:1314`, `:1638-1656`; `MasterRpcServices extends RSRpcServices`, `:394`).
   An OOM thrown inside log4j's appender is swallowed by log4j (`ignoreExceptions` defaults to true), but the
   `OnOutOfMemoryError` kill has already been started by then. **Every route ends in an HMaster exit.**

Why the controls do not bound it: the per-frame limit (256 MiB) bounds N; the call-queue limit bounds Σ N in flight at
1 GiB. Neither counts the ≈ 8N of heap derived from each N. The buffer cap (1 MiB) bounds only what is retained after
`add`. No length check exists before the copies, and the sender is not checked.

**Interpretation:** suspected implementation defect (missing length bound on an RPC whose legitimate payload is KB-sized,
HBASE-4275) together with an accounting mismatch of the call-queue limit. Not documented as by design (stage 3-a
checks the docs).

### 2.2 Protection map

Fixed before any run. **Scope of the comparison (protocol "Classification by measurement"):** the claimed bypass is of
the **call-queue byte limit** (C = 1 GiB of in-flight request bytes, K = `callQueueSizeInBytes`), the only control whose
contract claims to cover a request's in-flight memory (`CallRunner.java:58-61`). The `rsFatals` cap's contract covers
retained messages only. Stage 4 confirmed it holds, and it is not claimed bypassed here.

| Domain | Allocation and owner | Local contract | Scope and multiplicity | Aggregate coverage | Lifetime | Budget |
|---|---|---|---|---|---|---|
| D1 request frame | Netty cumulation / retained slice (pooled direct; > 4 MiB is an unpooled "huge" allocation), N + header | `hbase.ipc.max.request.size` 256 MiB per frame, refused before buffering (decoder `:78`) | per call; ≤ 4 at N ≈ 256 MiB | call queue 1 GiB counts it (`:537`, `:581-590`), but only after the full read | until `call.cleanup()` (`CallRunner.java:156`) | direct (= heap unless set) — **recorded only** |
| D2 decoded `errorText` | `char[N]` (2N) cached in the param; transient `byte[N]` from `toByteArray` | none | per call | **not counted** (K charged N wire bytes) | decode → `sendResponseIfReady` (`NettyServerCall.java:56`) | heap |
| D3 concat | `StringBuilder` `char[≈N]` (2N, transient) + `msg` `char[≈N]` (2N) | none | per call | not counted | `:623` → end of handler | heap |
| D4 log4j layout | `StringBuilder` `char[≈N+80]` (2N) [+ `MutableLogEvent` 2N in thread-local mode] | `%.1000m` truncates output only | per call, during `LOG.warn` | not counted | inside `:624` | heap |
| D5 UTF-8 encode | `byte[3N]` scratch + `byte[N]` trimmed | none before the add | per call; **one at a time** (`add` is `synchronized`) | not counted | inside `:625` | heap |
| D6 retained `rsFatals` | `LogMessage` list | `hbase.master.buffer.for.rs.fatals` 1 MiB, evicts after add | one per master | — | until evicted (immediately for N > 1 MiB) | heap; ≤ 1 MiB (stage 4) |
| D7 handlers | 16 priority read handlers | handler count | ≥ 4 needed | — | — | — |

**Classification rule for stage 2:** U = peak live heap of D2–D5 per call or wave, measured without K (JFR census, GC log,
jstat, hprof; §2.6). K ≤ C always (≤ 4 × N ≈ 1 GiB). **U > C with K ≤ C** (predicted: U ≈ 2.0 GiB for one call against
C = 1 GiB, with K = 256 MiB) is **bypass — accounting mismatch**. Direct memory (D1) is recorded but not claimed.

### 2.3 Configuration and budget audit

- **Build:** the stock 2.6.7 distribution, copied per run from `/mydata/jingsong-s4-hbase/hbase-2.6.7` (never edited).
  The intervention arm I-1 alone uses a copy whose `lib/hbase-server-2.6.7.jar` has the patched `MasterRpcServices*.class`
  (§2.8; the diff is saved).
- **Layout (node-requirements.md):** one pseudo-distributed HBase on one node: ZooKeeper, HMaster and RegionServer JVMs
  started with `hbase-daemon.sh`, `hbase.rootdir` on the local filesystem. `hbase-site.xml` sets only
  `hbase.cluster.distributed=true`, `hbase.rootdir=file:///mydata/jingsong-oom-hbase/B2/<run>/root`,
  `hbase.tmp.dir`, `hbase.zookeeper.property.dataDir`, and the shipped `hbase.unsafe.stream.capability.enforce=false`.
  Ports are the defaults (2181, 16000/16010, 16020/16030). `conf/hbase-env.sh` and `log4j2.properties` are as shipped.
- **Capacity constraints (V6), all at shipped defaults, none in `hbase-site.xml`:**

  | Constraint | Default (source) | Resolved |
  |---|---|---|
  | `hbase.ipc.max.request.size` | 256 MiB (`RpcServer.java:196`; not in `hbase-default.xml`) | 268,435,456 B (stage 2 confirms from the startup log or `/conf`) |
  | `hbase.ipc.server.max.callqueue.size` | 1 GiB (`RpcServer.java:153`; not in `hbase-default.xml`) | 1,073,741,824 B |
  | `hbase.master.buffer.for.rs.fatals` | 1 MiB (`HMaster.java:499-500`) | 1,048,576 B |
  | `hbase.regionserver.handler.count` / `hbase.regionserver.metahandler.count` | 30 / 20 (`hbase-default.xml:199`; `HConstants.java:1168`) | 30 / 20; priority read handlers 16 |
  | `hbase.netty.rpcserver.allocator`; Netty watermarks | unset → pooled; 0 (off) | pooled direct |
  | `hbase.ipc.warn.response.time`; slow-log buffer | 10 s; off | — (no param stringification) |
  | log4j pattern | `%.1000m` (`conf/log4j2.properties:54`) | as shipped |

- **Security (not constraints):** `hbase.security.authentication=simple`, authorization off (shipped). The client uses
  any user name.
- **JVM and GC:** JDK 8 (`JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64`). `HBASE_OPTS` stays **unset**, so `bin/hbase`
  adds its shipped `-XX:+UseConcMarkSweepGC` (`bin/hbase:160-170`). All instrument flags go into `HBASE_MASTER_OPTS`
  (appended at `bin/hbase:637`). `-XX:OnOutOfMemoryError="kill -9 %p"` is always on (`:894`, `:897`).
- **Budgets (V7)**, per arm, through `HBASE_HEAPSIZE` in the master's start environment only:
  - small budget **2 GiB** (`HBASE_HEAPSIZE=2g` → `-Xmx2g`; the ideal budget);
  - upward search **3, 4, 6, 8, 12 GiB**;
  - the **shipped default**: `HBASE_HEAPSIZE` unset → no `-Xmx` → JDK 8 default ¼ of RAM (≈ 31 GiB on these nodes;
    stage 2 records the resolved `MaxHeapSize` with `jcmd <pid> VM.flags`).
  - `HBASE_OFFHEAPSIZE` unset in every arm: the direct limit defaults to the heap size (recorded).
  - Record the CMS young/old split per heap (`java -XX:+UseConcMarkSweepGC -Xmx<h> -XX:+PrintFlagsFinal -version |
    grep -E 'MaxNewSize|NewSize|OldSize|ParallelGCThreads'`). Single arrays of 512–768 MiB have to fit in a generation,
    which matters near the boundary.
  - No container or cgroup limit.
- **Non-victim daemons:** the RegionServer and ZooKeeper run with `HBASE_HEAPSIZE=1g` (environment, recorded; as in
  stage 4).
- **Environment:** one HBase stage-4 node (`pc75`, `pc99`, `pc72`, `pc82`, `pc91`, `pc85` or `pc89`; 32–40 cores,
  125 GiB, Ubuntu 22.04, kernel 5.15). Record cores, `ParallelGCThreads`, swap, and the node lock.

### 2.4 Ceiling arithmetic

N = **268,369,920 B** (256 MiB − 64 KiB) of ASCII `x` (8-digit call index first). The frame is ≈ N + 65 B; 4 frames
≈ 1,073,480,000 B, inside the 1 GiB call queue with a 261 KB margin for the RegionServer's own concurrent reports.
2N = 536,739,840 B.

| Stage of one call | Live heap of this call (JDK 8) | Bytes at N above |
|---|---|---|
| decode (`:621`) | byte[N] + char[N] = 3N, then 2N retained | 0.75 GiB peak |
| concat (`:623`) | 2N + builder 2N + `msg` 2N = 6N, then 4N | 1.50 GiB peak |
| `LOG.warn` (`:624`) | 4N + layout 2N = 6N (8N in thread-local mode) | 1.50 (2.00) GiB |
| `rsFatals.add` (`:625`) | 4N + 3N scratch + N trimmed = **8N** | **2.00 GiB** (2,146,959,360 B) |
| allocated in total | N + 2N + 2N + 2N + 2N + 3N + N = **13N** (15N thread-local) | 3.25 GiB (3.75) |

- **One call:** peak ≈ 2.00 GiB + master baseline (≈ 0.05–0.2 GiB live) > 2 GiB heap. **The endpoint is reached with
  one call at 2 GiB**, whatever the young/old split.
- **At most 4 calls in flight** (Σ N ≤ 1 GiB). The `add` step is serialized, so only one call can be at 8N; the others are
  at ≤ 6N (≤ 8N in thread-local mode). **Ceiling ≈ 8N + 3 × 6N = 26N ≈ 6.50 GiB** (32N ≈ 8.0 GiB thread-local) + baseline.
  Smaller calls do not raise it (k calls of n with kn ≤ 1 GiB give ≤ 6 GiB + 2n). The handler count (16) is not the limit.
- **Feasibility per heap** (heap OOM needs live > what CMS can hold after a full compacting GC, per generation):
  2 GiB: 1 call. 3 GiB: 1 call borderline (2.0 GiB plus the old/young split), 2 overlapping late-stage calls certain.
  4 GiB: ≥ 2 overlapping (≥ 3.5 GiB). 6 GiB: ≥ 3 overlapping (≥ 5.0 GiB). 8 GiB: needs all four at their peaks at once
  (≥ 6.5 GiB) plus split slack — not expected. ≥ 12 GiB, including the ≈ 31 GiB default: **infeasible** under the
  ceiling. **Predicted boundary: the largest heap with an endpoint is 4 or 6 GiB, and certainly < 8.5 GiB.**
- **Direct memory (recorded only):** ≤ 4 frames × (N + 4 MiB) ≈ 1.02 GiB, plus the cumulation of the frame being read
  (≤ 2 × N transient while it grows). This stays below the direct limit at every heap ≥ 3 GiB. At 2 GiB the test arm
  sends one frame (≤ 0.5 GiB direct).

### 2.5 Workload and environment

**Client `RsFatalBomb.java`** (stage 2 writes it under `harness/`; modelled on stage-4 order 60's `RsFatalFlood.java`).
This is **raw RPC through HBase's own internal `RpcClient` and the generated `RegionServerStatusService` stub**: no public
client API sends this RPC, and no hand-built frame is needed.
- Build: `javac -cp "$(bin/hbase --internal-classpath)" -d tools RsFatalBomb.java`. Run:
  `java -Xmx3g -XX:MaxDirectMemorySize=6g -cp tools:<log4j jars>:<internal classpath> RsFatalBomb <calls-per-wave> <waves> <bytes> <gap-ms>`
  with `HBASE_CONF_DIR` set to the run's conf (ZooKeeper quorum). The client is the attacker's process; its own heap
  and direct memory are not the budget.
- Step 1: `Admin.getClusterMetrics(MASTER)` → master `ServerName` and cluster id. One `RpcClientFactory.createClient`.
  One **warm-up** call with server name `warmup-rs,16020,1` and text `warmup`; print `WARMUP ok`. Wait for a go-file
  (the instruments take their baseline).
- Step 2: per wave, fire `<calls-per-wave>` **asynchronous** calls (`RegionServerStatusService.newStub(rpc.createRpcChannel(master, User.getCurrent(), 120000))`)
  on the **one connection**, with `ReportRSFatalErrorRequest{server = ServerName("oomexp-w<www>-c<i>", 16020, 1),
  error_message_bytes = UnsafeByteOperations.unsafeWrap(payload)}`. `payload` is one shared `byte[bytes]` of `x`, built
  once. The single connection means only one frame at a time is in the server's decoder, while the handlers overlap.
  Wait for all callbacks (120 s per call), print one line per call `CALL w i ok|ERR <class> send=<ms> done=<ms>` and one
  per wave `WAVE w ok=… err=… ms=…`. Then wait `<gap-ms>` and go to the next wave. Stop after a wave in which every call
  failed (master gone) or after `<waves>`. Exit 0 if all were ok, 3 otherwise.
- Sequential mode (`calls-per-wave = 1`, `gap-ms = 0`) serves the control.
- **Fallback, only if the stock `RpcClient` refuses to send a 256 MiB request** (dated amendment): a raw-socket client
  sending `HBas` + version 0 + auth 80 (simple), a `ConnectionHeader{user_info{effective_user:"oomexp"},
  service_name:"RegionServerStatusService"}`, then length-prefixed `RequestHeader{call_id, method_name:
  "ReportRSFatalError", request_param:true}` + the delimited request.

**Victim probe `VictimProbe.java`** (recorded only; harm to others): another user (`HADOOP_USER_NAME=victim`) calls
`Admin.getClusterMetrics(LIVE_SERVERS)` every 1 s with a 5 s operation timeout and logs epoch, ok/err and latency. It
starts at the baseline and stops at the end of the run.

**Per-run sequence (clean start every run):** fresh run folder `/mydata/jingsong-oom-hbase/B2/<arm>-<n>/` (distribution
copy, conf, rootdir, ZooKeeper data, logs) → start ZooKeeper, HMaster (arm heap), RegionServer (1 GiB) → `ready hbase
master` (measure-lib) and the master UI up; wait until `hbase:meta` is assigned (`Admin.listTableNames()` succeeds) →
start the instruments and the victim probe → client warm-up → 30 s baseline → go → the workload → hold 60 s after the
last wave (or until the master exits) → final readings → stop everything (`hbase-daemon.sh stop` for each, `wait-exit`,
then `leftovers` for ports 2181 and 16000–16030) → trim the run folder (keep GC logs, jstat, `.out`, log tails, JFR,
histograms; hprofs only for the D-hprof runs, gzipped).

### 2.6 Instruments

U is measured independently of K. The target JDK's tools are used (`/usr/lib/jvm/java-8-openjdk-amd64/bin/jstat|jcmd|jfr`).
measure-lib (`experiments/measure-lib/jvm.py`) is used at its recorded version.

| What | How | When | Role |
|---|---|---|---|
| Endpoint | master pid liveness every 1 s (`kill -0`; measure-lib `wait-exit`); the master `.out` lines `java.lang.OutOfMemoryError: …`, `-XX:OnOutOfMemoryError="kill -9 %p"`, `Executing /bin/sh -c "kill -9 <pid>"`; the master log tail (`Run out of memory; RSRpcServices will abort itself immediately` for the `halt(1)` route); the client's `CALL … ERR` lines | every run | endpoint, exit time, route |
| Copy census | JFR: `jcmd <pid> JFR.start name=census settings=profile filename=…` just before the go-file, `JFR.stop` after; `jfr print --events jdk.ObjectAllocationOutsideTLAB` → every allocation ≥ 1 MiB with class, size and the top frames | arm A0 only | **U per call (copies)**, checks §2.1 |
| Heap occupancy | `jstat -gc -t <pid> 100` (100 ms: S0U, S1U, EU, OU, OC, FGC) | every run | U peak (used, includes garbage) |
| GC log | `HBASE_MASTER_OPTS=-Xloggc:<run>/gc-master.log -XX:+PrintGCDetails -XX:+PrintGCDateStamps -XX:+PrintGCTimeStamps -XX:+PrintGCApplicationStoppedTime` | every run | live after each full GC (U independent of K), concurrent-mode failures, the last GC before the exit; service-loss criterion recorded only |
| Live heap | measure-lib `live-heap` (histogram Total after a full GC) at the baseline and 30 s after the last wave; never during a wave | surviving runs | retained Δ (predicted ≈ 0: transient holder) |
| Heap dump at OOM | `-XX:+HeapDumpOnOutOfMemoryError -XX:HeapDumpPath=<run>/master.hprof` | **D-hprof runs only** (it delays the kill) | V5: holder arrays (sizes ≈ 2N, 3N, N) and the OOM thread's stack. `harness/hprof_big.py` lists primitive arrays ≥ 1 MiB and the thread stacks; it is tested first on a known-answer dump |
| Direct | measure-lib `direct` (NMT `Internal`, `-XX:NativeMemoryTracking=summary` in all arms) every 1 s | every run | D1, recorded only |
| K | measure-lib `poll` at 1 s of `Hadoop:service=HBase,name=Master,sub=IPC` `queueSize`, `numActivePriorityHandler`, `numCallsInPriorityQueue`, `exceptions.callQueueTooBig` (10 s cache caveat); `/dump` "RS Fatals" section once, at the end of control runs only (works once per process) | every run | K ≤ C; concurrency |
| Concurrency | master log WARN lines `[%t] master.MasterRpcServices:` (handler thread and timestamp per call; the text is the last 1,000 characters) and the client send/done epochs | every run | number of calls in the handler at once |
| Victim | `VictimProbe` log | every run | other users' service (recorded only) |

Overhead: jstat and NMT run in every arm (matched). JFR runs only in A0, hprof only in D-hprof, and `live-heap` only
outside waves.

### 2.7 Predicted response, outcome rows and stopping budget

| Arm | Budget | Load | Predicted | Error bounds |
|---|---|---|---|---|
| A0 census (calibration) | 16 GiB | 1 call of N, then 1 of 983,040 B | master up; JFR shows per call ≈ byte[N] (`ByteInputByteString.toByteArray`), char[N] (`StringCoding.decode`), char[≈N] ×2 (`AbstractStringBuilder` / `toString` at `:623`), char[≈N] (log4j `StringBuilder`; ×2 in thread-local mode), byte[3N] (`StringCoding.encode`), byte[N] (`safeTrim`) — **13N ± 1 %** | any further heap allocation ≥ 1 MiB tied to the call is a copy the design missed: stage 2 records it as a dated amendment to §2.4 **before** the test arms |
| T-2G (test) | 2 GiB | 1 call of N | **HMaster exit** 3/3; first error a VM `OutOfMemoryError: Java heap space` (or `GC overhead limit exceeded`) in `RpcServer.priority.RWQ.Fifo.read.handler…` at `:623`, `:624` or `:625`; route `kill -9` (`.out`) or `halt(1)` | exit 2–60 s after the frame is complete; jstat used ≥ 1.3 GiB at the last sample |
| D-hprof-2G (diagnostic) | 2 GiB | as T-2G, plus hprof | exit; the dump holds char[≈N] (`errorText`) and `msg`/builder char[≈N] arrays live on the handler stack | sizes ± 0.1 % of 2N, 3N, N |
| P-2G (payload dial, calibration) | 2 GiB | 1 call each of 32, 64, 128 MiB (one session, ascending, 30 s apart), then 192 MiB (fresh session) | up at 32/64/128 (8n = 0.25/0.5/1.0 GiB); 192 MiB uncertain (1.5 GiB) | recorded, not a claim |
| C-2G (matched control) | 2 GiB | **273 sequential calls of 983,040 B** (= N in total, same client and connection) | master up 3/3; 273/273 ok; `rsFatals` keeps exactly 1 flood message (`/dump`); live heap Δ +0.5 to +3 MiB; jstat used without growth trend | — |
| I-1 (intervention) | 2 GiB | as T-2G, patched build | master up 3/3; call ok; WARN line ends `[OOM-exp I-1: truncated, 268369920 bytes received]`; heap peak Δ ≤ 0.1 GiB; direct still holds the frame | — |
| B-3G … B-12G (budget search) | 3, 4, 6, 8, 12 GiB | 20 waves × 4 pipelined calls of N (80 calls, ≈ 21 GiB sent), gap 2 s | 3 G: exit ≥ 2/3 · 4 G: exit ≥ 2/3 · 6 G: uncertain · 8 G: 0/3 · 12 G: 0/3 | boundary (largest heap with ≥ 1/3) predicted 4–6 GiB |
| D-default (shipped default) | unset (≈ 31 GiB) | as B | **0/3**: master up, all 80 calls ok; jstat used peak − baseline ≤ 8.5 GiB | an endpoint here contradicts §2.4: stop and amend |
| D-hprof-B (diagnostic) | boundary heap | as B, plus hprof | exit; ≥ 2 calls' arrays live in different handlers | recorded |

Outcome rows (each run gets exactly one):

| Row | Observation | Meaning |
|---|---|---|
| O1 | master exits; `.out` shows a VM heap OOM (or the log shows the `halt(1)` line); the hprof or GC log shows the D2–D5 arrays | the claimed endpoint (heap exit) |
| O2 | master exits with a **direct** OOM (`OutOfDirectMemoryError` in a Netty thread) before any heap OOM | a different holder (D1, OC-176's); not this case's endpoint; record it and rerun once with `HBASE_OFFHEAPSIZE` = 2 × heap (a budget, recorded) |
| O3 | master up, `CallQueueTooBigException` for some calls | fewer calls in flight than designed; record K and the per-wave concurrency |
| O4 | master up, long full-GC pauses (≥ 90 % STW over 60 s) | service loss, not OOM; recorded |
| O5 | master up, nothing unusual | no endpoint within this budget/load |
| O6 | the client cannot send (client-side error before any server reading) | invalid run → fallback client (§2.5), dated amendment |

**Stopping budget:** a run ends at the master exit, or 60 s after the last wave, or after 10 min of wall time. Each arm
has 3 runs (5 if the result is mixed at a boundary step). The upward search stops after two consecutive heaps at 0/3.
D-default always runs, ×3. Nothing is escalated after an endpoint. Total stage-2 node time ≈ 4–6 h (§2.9).

### 2.8 Controls and intervention

- **Matched control C-2G (V2, ×3).** The same budget, build, client, connection and total wire bytes as T-2G, split into
  273 calls of 960 KiB (accounting-mismatch row of the bypass playbook: fixed charged usage, varying per-call copies). The
  calls go one after another. Predicted: no endpoint (each call ≈ 7.5 MiB of transient copies). This shows that the
  endpoint depends on the per-call length that nothing checks, not on the volume. The P-2G dial adds the per-call size
  boundary at 2 GiB.
- **Intervention I-1 (V4, ×3): bound the text before it is decoded.** A diagnostic build. Compile the patched
  `MasterRpcServices.java` with JDK 8 `javac -source 8 -target 8 -cp "$(bin/hbase --internal-classpath)"`, then
  `jar uf lib/hbase-server-2.6.7.jar org/apache/hadoop/hbase/master/MasterRpcServices*.class` in the I-1 run's own copy
  of the distribution. No Maven install. Save the diff as `harness/I-1.diff` and the sha256 of both jars. The diff:

  ```diff
  --- a/hbase-server/src/main/java/org/apache/hadoop/hbase/master/MasterRpcServices.java
  +++ b/hbase-server/src/main/java/org/apache/hadoop/hbase/master/MasterRpcServices.java
  @@ -618,7 +618,13 @@
     @Override
     public ReportRSFatalErrorResponse reportRSFatalError(RpcController controller,
       ReportRSFatalErrorRequest request) throws ServiceException {
  -    String errorText = request.getErrorMessage();
  +    // OOM-exp hbase:B2 intervention I-1 (diagnostic build): decode at most 64 KiB of the text,
  +    // so no full-size copy is built before rsFatals.add evicts it.
  +    ByteString raw = request.getErrorMessageBytes();
  +    final int cap = 64 * 1024;
  +    String errorText = raw.size() <= cap ? raw.toStringUtf8()
  +      : raw.substring(0, cap).toStringUtf8() + "... [OOM-exp I-1: truncated, " + raw.size()
  +        + " bytes received]";
       ServerName sn = ProtobufUtil.toServerName(request.getServer());
       String msg = sn + " reported a fatal error:\n" + errorText;
       LOG.warn(msg);
  ```

  `ByteString` is already imported (`MasterRpcServices.java:135`). `getErrorMessageBytes()` returns the aliasing
  `ByteInputByteString` without a copy, and its `substring` is a slice (checked with `javap` on hbase-shaded-protobuf
  4.1.14). The request is still admitted and charged in full, and its frame is still held in direct memory. Only D2–D5
  shrink to ≈ 64 KiB × 8. If the arm survives, attribution goes to the handler copies. Record throughput (the call
  succeeds, its WARN line appears) so that a refused call is not mistaken for protection. Reproduce T-2G on the unpatched
  build in the same session window.
- **Fallback intervention I-2** (only if I-1 cannot be built; a constraint change allowed in an intervention arm by V6):
  `hbase.ipc.max.request.size=1048576` in that arm's `hbase-site.xml`. The decoder then refuses the 256 MiB frame
  (`RequestTooBigException`). This attribution is weaker (it removes the request, not the copies); label it so.
- **Optional (recorded only, time permitting):** I-1 at the boundary heap with the B load (×3).

### 2.9 Node time, nodes and owner calls before stage 2

- **Node time (one node):** setup (distribution copies, `javac` of the client, probe and patch, known-answer checks of
  `hprof_big.py` and the client against a 2 GiB master with small calls) ≈ 45 min; A0 ≈ 10 min; T-2G ×3 + D-hprof ≈
  25 min; P-2G ≈ 15 min; C-2G ×3 ≈ 15 min; I-1 ×3 ≈ 20 min; B search 3–12 GiB (≤ 15 runs × ≈ 6 min) ≈ 90 min; D-default
  ×3 ≈ 25 min; D-hprof-B ≈ 15 min. **≈ 4.3 h, 4–6 h with slack.** No second node is needed: client, victim probe and the
  HBase daemons run on the same node, with the victim being the HMaster JVM only.
- **Owner calls (recommendations in the stage-1 report):**
  1. **Boundary below the default heap.** The design predicts the endpoint stops at 4–6 GiB and is infeasible at the
     ≈ 31 GiB default (ceiling ≈ 6.5–8.0 GiB, set by the 1 GiB call queue). Under the carried-over rule ("a heap boundary
     below the JVM default still counts; the Result line names the boundary") this is still a positive if V1–V7 hold at
     2 GiB. Recommendation: accept, and report the default-heap arm as 0/3 with the ceiling.
  2. **Client library.** The trigger uses HBase's own internal `RpcClient` with the generated stub, which is equivalent to
     a hand-built frame (malicious client, raw RPC). Recommendation: accept; the raw-socket fallback only if the stock
     `RpcClient` refuses.

`sha256 of §1–§2 at freeze: f4c7e1d94156059be612fafb825ce23578948f7ba87e1cbfca1a3d4da48302f0` · computed over the lines from `## 1. Candidate` through the line before this one (`awk '/^## 1\. Candidate/{f=1} /^.sha256 of §1–§2 at freeze/{f=0} f' <case file> | sha256sum`), frozen 2026-12-09 · amendments after the freeze: dated, with reason.

## 3. Runs (stage 2)

Stage 2 ran on **2026-12-09** (EST date; pc91 clock 2026-12-08 22:07 – 2026-12-09 02:16 MST) on `pc91` by a fresh OOM-agent
session working as Jingsong: **48 runs, ≈ 4.1 h of node time**. The agent was asked for an interim report at 00:14 MST and
then told to continue; the batch kept running and the same agent finished it, keeping the lock. It checked the freeze (sha256 of §1–§2 = `f4c7e1d9…02f0`, the stated hash) and took the node lock
`/mydata/s4/NODE-LOCK` (owner `jingsong-hbase-oom B2 MasterRpcServices.reportRSFatalError--forged-report-text-copied-before-eviction …`)
at 22:07:56 MST; no java process and no listener on 2181/16000–16030 was up. Running notes:
[`logs/stage2-notes.md`](logs/stage2-notes.md). Amendments after the freeze ([`amendments.md`](amendments.md)): **A1** (22:51 MST: the 4-connection
load) and **A2** (00:57 and 02:05 MST: the end of the A1 search and the D-hprof-B heap), each before any reading it affects. Harness defects fixed before the readings they affect are listed in §3.2.

**Harness** ([`harness/`](harness/); node copy `/mydata/jingsong-oom-hbase/B2/harness/`): `RsFatalBomb.java` (the attacker
of §2.5: HBase's internal `NettyRpcClient` + generated `RegionServerStatusService` stub, warm-up, go-file, asynchronous
waves; payload = one shared `byte[N − 8]` of `x` wrapped without copy plus an 8-byte tag `|www-ii|` at the **end**, so
the master's WARN line, which keeps the last 1,000 characters, names the call; A1 adds a `<connections>` argument),
`VictimProbe.java` (user `victim`, `getClusterMetrics(LIVE_SERVERS)` every 1 s, 5 s timeout), `MetaReady.java`
(`listTableNames()` succeeds), `run.sh` (one run, §2.5's sequence), `batch.sh` (sequential driver) with
`spec-1.txt` … `spec-6.txt` (the run order), `build-i1.sh` + `I-1.diff` + `i1-build.log` (intervention build), `census.py` (A0's JFR table), `hprof_big.py` (primitive
arrays ≥ 1 MiB with their referrer chains to GC roots, and the matching thread stacks; known-answer test in
[`logs/known-answer/`](logs/known-answer/)), `KnownAnswer.java`, `summarize.py` (one JSON line per run), `excerpt.sh`
(the excerpts in [`logs/`](logs/)`<run>/`). Every run's summary line is in [`logs/summary-all.jsonl`](logs/summary-all.jsonl) and the
driver log in [`logs/batch.log`](logs/batch.log).

**Environment (recorded per run).** `pc91` (the JVM calls it `node0.jason92-326665.misconfiguration-pg0.cloudlab.umass.edu`;
clients reach the master as `pc91.cloudlab.umass.edu:16000`), Intel Xeon E5-2667 v2, 32 cores, 125 GiB RAM, Ubuntu 22.04,
kernel `5.15.0-203-generic`, swap an 8 GiB partition (0 used in every run). HBase 2.6.7 pseudo-distributed: a fresh copy of
`/mydata/jingsong-s4-hbase/hbase-2.6.7` per run (read only; the I-1 runs used `dist-i1`, a separate copy with the patched
`hbase-server-2.6.7.jar`), ZooKeeper, HMaster and one RegionServer started by `hbase-daemon.sh` with fresh `tmp`, `root`
(`file://`) and ZooKeeper data dirs, deleted at the end of the run. `conf-diff.txt` of every run shows only the four bring-up
settings (`hbase.cluster.distributed`, `hbase.tmp.dir`, `hbase.rootdir`, `hbase.zookeeper.property.dataDir`); the master's
`/conf` shows every §2.3 constraint at its default (`hbase.ipc.max.request.size` and `hbase.ipc.server.max.callqueue.size`
absent, so 256 MiB and 1 GiB apply; `hbase.master.buffer.for.rs.fatals` absent, 1 MiB; `hbase.regionserver.handler.count`
30; `hbase.security.authentication` `simple`; no authorization coprocessor; Netty server with `PooledByteBufAllocator`).
OpenJDK `1.8.0_514` (`/usr/lib/jvm/java-8-openjdk-amd64`), `bin/hbase`'s shipped options: `-XX:+UseConcMarkSweepGC`
(ParNew + CMS, `ParallelGCThreads` 23) and `-XX:OnOutOfMemoryError="kill -9 %p"`; no `-Xms`; `MaxDirectMemorySize` unset
(= heap). Master heap `-Xmx` = `HBASE_HEAPSIZE` per arm (2/3/4/6/8/12/16 GiB; MaxNewSize 0.68 GiB at 2 GiB, 1 GiB at 3 GiB,
1.33 GiB at 4 GiB, 1.87 GiB at 6 GiB and above), and with no `HBASE_HEAPSIZE` (D-default) **MaxHeapSize 32,210,157,568 B
(30.0 GiB)**. ZooKeeper and RegionServer ran at 1 GiB. The master ran in a transient `systemd-run --user --scope` with
`MemorySwapMax=0` and no memory limit. Instruments added to the master's command line (diagnostic only):
`-Xloggc:<run>/logs/gc-master-%p.log` with details, date stamps and stopped time; `-XX:NativeMemoryTracking=summary`;
`-XX:+UnlockDiagnosticVMOptions -XX:+LogVMOutput -XX:LogFile=<run>/logs/master-vm-%p.log` (a copy of the VM's tty output,
§3.2 note 1); `-XX:+HeapDumpOnOutOfMemoryError` only in D-hprof runs; JFR only in A0. `master-vmflags.txt`,
`master-cmdline.txt` and `master-conf.xml` are saved per run. The master's priority executor had 7 read queues with 13
read handlers (`priority.RWQ.Fifo … readQueues=7 readHandlers=13`), not the 8 / 16 of §2.1 (§3.2 note 6).

### 3.1 Runs and readings

**Exit** = seconds from the go-file (the attacker's first call) to the master process's exit (exit watcher, 0.1 s). Every
exit below is the shipped `-XX:OnOutOfMemoryError="kill -9 %p"`: the master's VM log (`master-vm-<pid>.log`) shows
`# java.lang.OutOfMemoryError: Java heap space` and `Executing /bin/sh -c "kill -9 <pid>"`, and the master `.log` has no
`halt`/abort line (row O1). **Calls** = attacker calls ok / failed (failures are `ConnectionClosedException` or
`Connection reset by peer` at the master's exit). **WARN** = `MasterRpcServices` WARN lines (one per call that reached
`:624`). **used / OU** = largest jstat (100 ms) heap used (S0U + S1U + EU + OU) / old-gen used, MB. **last full GC** = old
gen before → after (capacity) of the last full GC in `gc-master-<pid>.log`. **cmf** = CMS `concurrent mode failure`
count. **K** = the largest `queueSize` seen by the 1-s JMX poll (bytes charged to the call queue; the metrics cache ≈ 10 s,
so short peaks can be missed) and the largest `numActivePriorityHandler`. **Live heap** = measure-lib `live-heap` (after a
full GC) before the go-file and at hold + 30 s. **Probe** = `VictimProbe` (user `victim`) OK/ERR before go; after go.

| Run | Arm | Heap | Load | Endpoint | Key readings |
|---|---|---|---|---|---|
| KA-client | client + harness known-answer (setup) | 2 GiB | 2 waves × 4 async calls of 1 MiB | none (by design) | 8/8 ok; 8 WARN lines on 8 different priority read handlers ending `\|001-0i\|`/`\|002-0i\|`; `/dump` "Recent regionserver aborts" empty (each 1 MiB message evicts itself, as designed); live heap 31.0 → 32.1 MB |
| A0 | **A0** census (calibration) | 16 GiB | 1 call of N, then 1 of 983,040 B; JFR | none (as predicted) | both calls ok on `RpcServer.priority.RWQ.Fifo.read.handler=5`; JFR (allocations ≥ 1 MiB, `logs/A0/census-table.txt`): the N call made exactly **7 allocations = 13.000 N** (predicted 13N ± 1 %): byte[N] `ByteString.toByteArray` ← `ByteInputByteString.toStringInternal:152`; char[N] `StringCoding.decode` ← `:153`; char[≈N] `AbstractStringBuilder` and char[≈N] `StringBuilder.toString`, both `MasterRpcServices.java:623`; char[≈N] log4j `SimpleMessage.formatTo:70` ← `PatternLayout.toText` (one copy: web-app mode); byte[3N] `StringCoding.encode:350` ← `LogMessage.<init>:102`; byte[N] `safeTrim` ← `:102`; no other copy (no amendment). Handler ≈ 4 s; used 2,341 MB; live heap 28.3 → 34.6 MB; NMT Internal +470 MB (the frame in direct memory) |
| T-2G-1x..3x | T-2G before the harness fix (supplementary) | 2 GiB | 1 call of N | **exit** 3/3 at +8.6 / +8.4 / +8.1 s | one WARN line each; used 1,829–1,830 MB, OU 1,307–1,310 MB; `.out` shows only the wrapper's `Killed` (the banner was overwritten, §3.2 note 1) |
| T-2G-1 | **T-2G** | 2 GiB | 1 call of N | **exit +8.1 s** (O1) | 1 WARN (`\|001-00\|`, handler 10); call `ConnectionClosedException` at +7.75 s; used 1,836 MB, OU 1,309 MB; last full GC CMS 1,079,862K → 1,078,012K (1,398,144K); probe 32/0; 8/1 |
| T-2G-2 | T-2G | 2 GiB | 1 call of N | **exit +9.0 s** (O1) | 1 WARN; used 1,834 MB, OU 1,309 MB; last GC a CMS initial mark at 1,077,950K of 1,398,144K after a full GC; probe 32/0; 9/1 |
| T-2G-3 | T-2G | 2 GiB | 1 call of N | **exit +8.7 s** (O1) | 1 WARN; used 1,825 MB, OU 1,309 MB; last full GC CMS 1,079,877K → 1,078,027K (1,398,144K); probe 32/0; 8/1 |
| D-hprof-2G | **D-hprof-2G** | 2 GiB | as T-2G, + `HeapDumpOnOutOfMemoryError` | **exit +11.7 s** (O1; the dump ran first) | OOM thread `RpcServer.priority.RWQ.Fifo.read.handler=8,queue=6`: `OutOfMemoryError.<init>` ← `StringCoding.encode:350` ← `String.getBytes:941` ← `LogMessage.<init>:102` ← `MemoryBoundedLogMessageBuffer.add:53` ← `MasterRpcServices.reportRSFatalError:625` ← `RegionServerStatusProtos$RegionServerStatusService$2.callBlockingMethod:16865` ← `RpcServer.call:447` ← `CallRunner.run:124`; live arrays ≥ 1 MiB: `msg` **char[268,369,967]** (536,739,934 B; handler frame) and `errorText` **char[268,369,920]** (536,739,840 B; frame, `ReportRSFatalErrorRequest.errorMessage_` ← `NettyServerCall.param`, `MonitoredRPCHandlerImpl.packet`) = 1.000 GiB of the dump's 1.006 GiB of big arrays (the 3N encode buffer was the failing allocation) ([`logs/D-hprof-2G/hprof-analysis.txt`](logs/D-hprof-2G/hprof-analysis.txt)) |
| C-2G-1..3 | **C-2G** matched control (V2) | 2 GiB | 273 sequential calls of 983,040 B (= N), one connection | **none** 3/3 | **273/273** ok in 3.2 / 2.9 / 3.5 s (5–51 ms per call); 273 WARN lines; `/dump` keeps exactly **1** flood message (`\|273-00\|`) 3/3; used ≤ 582 MB, OU ≤ 32.5 MB; live heap 30.9 → 33.2 / 87.1 (baseline outlier) → 33.1 / 30.9 → 33.2 MB; probe 32/0; 64–65/0 |
| I-1-1..3 | **I-1** intervention (V4), `dist-i1` | 2 GiB | as T-2G | **none** 3/3 | call **ok** 3/3 (5.1 / 4.9 / 5.0 s); WARN line ends `[OOM-exp I-1: truncated, 268369920 bytes received]`; `/dump` keeps 2 messages (warm-up + the truncated one); used 273 / 247 / 271 MB, OU ≤ 34.5 MB; live heap → 32.06–32.10 MB; NMT Internal +478–508 MB (the frame is still read into direct memory); probe 32–33/0; 66–67/0 |
| P-2G-a | **P-2G** dial (calibration) | 2 GiB | 1 call each of 32, 64, 128 MiB, 30 s apart | none | all ok (0.59 / 0.99 / 2.31 s); used ≤ 1,455 MB, OU ≤ 925 MB; live heap 31.1 → 32.7 MB |
| P-2G-b | P-2G | 2 GiB | 1 call of 192 MiB, fresh session | **exit +6.1 s** (O1) | 1 WARN; last full GC CMS 817,949K → 816,099K (1,398,144K); the per-call boundary at 2 GiB lies between 128 and 192 MiB (predicted "uncertain") |
| B-3G-1 | **B-3G** frozen search (one connection) | 3 GiB | 20 waves × 4 pipelined calls of N, gap 2 s | **exit +97.0 s** (O1), in wave 4 | 12 ok / 4 failed; 13 WARN (last `\|004-00\|`); calls ran one after another (WARN lines 6–9 s apart; K ≤ 268,370,015 = one call; ≤ 1 active priority handler); cmf 13; last full GC CMS 1,080,682K → 1,078,759K (2,097,152K); used 2,611 MB, OU 1,823 MB; probe 32/0; 96/1 |
| B-3G-2 | B-3G | 3 GiB | as B-3G-1 | **exit +220.1 s** (O1), wave 8 | 28 / 4; 29 WARN; K one call, ≤ 2 active; cmf 30; last full GC CMS 1,866,691K → 1,864,844K (2,097,152K); used 2,336 MB, OU 1,823 MB; probe 32/0; 218/2 |
| B-3G-3 | B-3G | 3 GiB | as B-3G-1 | **exit +157.1 s** (O1), wave 6 | 20 / 4; 21 WARN; K one call, ≤ 1 active; cmf 22; last full GC CMS 1,605,654K → 1,603,734K (2,097,152K); used 2,336 MB, OU 1,824 MB; probe 32/0; 154/2 |
| B-4G-1..3 | **B-4G** | 4 GiB | as B-3G | **none** 3/3 (O5) | **80/80** ok each (waves 24–27 s, calls 5–9 s apart); K one call, ≤ 1–2 active; cmf 5 / 3 / 8; used 2,857–2,889 MB, OU 2,335 MB; live heap → 32.9–33.0 MB; probe 32/0; 572–580/0 |
| B-6G-1..3 | **B-6G** | 6 GiB | as B-3G | **none** 3/3 (O5) | **80/80** ok each; K one call, ≤ 1–2 active; cmf 17 / 2 / 12; used 4,989 / 3,172 / 4,399 MB, OU ≤ 3,871 MB; live heap → 32.9 MB; probe 32/0; 564–602/0. Two consecutive heaps at 0/3: the frozen-load search stops (§2.7); **frozen-load boundary 3 GiB** |
| B4c-4G-1..3 | **B4c-4G** (A1: one connection per call of a wave) | 4 GiB | 20 waves × 4 calls of N on 4 connections, gap 2 s | **exit** 3/3 at **+14.4 / +15.1 / +14.4 s** (O1), in wave 1 | 0 / 4 each; 0 / 1 / 1 WARN; used 3,377 / 3,628 / 3,626 MB, OU 2,586–2,591 MB of 2,796 MB; last full GC CMS 2,390,693K → 2,388,844K and 2,652,777K → 2,650,928K (2,796,224K); probe 32–33/0; 8–11/2 |
| B4c-6G-1 | **B4c-6G** | 6 GiB | as B4c-4G | **exit +63.7 s** (O1), wave 3 | 8 / 4; 8 WARN; **K 1,073,482,045 B = 4 calls in flight** (no `CallQueueTooBigException`), up to 5 active priority handlers; cmf 10; last full GC CMS 4,225,590K → 4,223,670K (4,331,968K); used 5,407 MB, OU 4,127 MB; probe 32/0; 45/4 |
| B4c-6G-2 | B4c-6G | 6 GiB | as B4c-4G | **exit +19.6 s** (O1), wave 1 | 0 / 4; 2 WARN; cmf 3; used 5,178 MB, OU 4,127 MB; probe 32/0; 9/3 |
| B4c-6G-3 | B4c-6G | 6 GiB | as B4c-4G | **exit +42.0 s** (O1), wave 2 | 4 / 4; 6 WARN; K 805,111,923 B (3 calls), 4 active; cmf 7; used 5,189 MB, OU 4,126 MB; probe 33/0; 27/4 |
| B4c-8G-1 | **B4c-8G** | 8 GiB | as B4c-4G | **exit +284.9 s** (O1), wave 15 | 56 / 4; 58 WARN; K 1,073,481,979 B (4 calls), up to 6 active; cmf 40; last two full GCs CMS 6,322,456K → 5,798,295K → 5,796,363K (6,429,120K); used 7,483 MB, OU 6,174 MB; probe 32/0; 214/6 |
| B4c-8G-2 | B4c-8G | 8 GiB | as B4c-4G | none (O5) | **80/80**; K 4 calls, up to 5 active; cmf 48; used 7,476 MB, OU 6,174 MB; live heap 28.3 → 33.0 MB; probe 32/0; 361/6 |
| B4c-8G-3 | B4c-8G | 8 GiB | as B4c-4G | none (O5) | **80/80**; K 4 calls, up to 5 active; cmf 43; used 7,476 MB, OU 6,175 MB; live heap 28.3 → 33.3 MB; probe 32/0; 352/3 |
| B4c-8G-4, -5 | B4c-8G (§2.7: 5 runs when mixed) | 8 GiB | as B4c-4G | none 2/2 (O5) | **80/80** each; K 4 calls, up to 5–6 active; cmf 47 / 44; used 7,474 / 7,477 MB, OU 6,175 MB; live heap → 33.4 MB; probe 32–33/0; 351/5, 355/4. **B4c-8G = 1/5** |
| B4c-12G-1..3 | **B4c-12G** | 12 GiB | as B4c-4G | **none** 3/3 (O5) | **80/80** ok each; K 1,073,481,800–1,073,481,940 B (4 calls), up to 5 active; cmf 20 / 19 / 21; used 11,311 / 11,060 / 11,061 MB, OU ≤ 10,270 MB; live heap → 33.1–33.3 MB; probe 32–33/0; 336–348/1–5 |
| D-default-1..3 | **D-default** shipped heap (frozen load) | **30.0 GiB** (`HBASE_HEAPSIZE` unset) | as B-3G (one connection) | **none** 3/3 (O5; predicted 0/3) | **80/80** ok each; K one call, ≤ 1–2 active; cmf 2 each; used 8,278 / 6,175 / 5,187 MB (peak − live baseline ≤ 8.25 GB ≤ the 8.5 GiB bound), OU ≤ 7,198 MB; live heap 28.4–31.2 → 33.0 MB; probe 32–33/0; 558–560/0 |
| D-default-4c-1..3 | **D-default-4c** (A1) | 30.0 GiB | as B4c-4G (4 connections) | **none** 3/3 (O5; predicted 0/3) | **80/80** ok each; K 1,073,481,941–1,073,482,047 B (4 calls), up to 5 active; cmf 0 / 1 / 2; used 26,424 / 26,934 / 27,688 MB, OU ≤ 26,650 MB (dead copies left for CMS; above the 8.5 GiB "used" bound, §3.2 note 10); live heap 30.9–31.0 → 33.1–33.3 MB; probe 33/0; 323–358/0–2. With B4c-12G this is the second consecutive heap at 0/3: the A1 search ends |
| D-hprof-B | D-hprof-B (queued at 8 GiB, A2) | 8 GiB | as B4c-4G, + `HeapDumpOnOutOfMemoryError` | none (O5); no dump | **80/80**; K 1,073,482,228 B (4 calls), 5 active; cmf 53; used 7,480 MB, OU 6,175 MB; live heap → 33.1 MB; probe 32/0; 344/6 |
| D-hprof-B6 | **D-hprof-B** at the A1 boundary (A2) | 6 GiB | as B4c-4G, + `HeapDumpOnOutOfMemoryError` | **exit +55.9 s** (O1), wave 2 (dump first) | 4 / 4; 5 WARN; K 1,073,479,940 B; dump 5,428,730,884 B (deleted after analysis, `562a256b6903254e`): OOM thrown in `RpcServer.priority.RWQ.Fifo.read.handler=5,queue=3` at `Arrays.copyOfRange` ← `String.<init>` ← `StringBuilder.toString` ← `MasterRpcServices.reportRSFatalError:623`; **four calls live in four handlers** (4, 5, 9, 10; tags `oomexp-w002-c0…c3`): each handler's `errorText` char[268,369,920] (frame, request `errorMessage_` ← `NettyServerCall.param`, `MonitoredRPCHandlerImpl.packet`) and its `msg` char[268,369,967] (handlers 9 and 10 inside log4j `warn` at `:624`, handler 4 in `LogMessage.<init>:102` at `:625`, handler 5 copying the builder at `:623`), plus handler 4's `getBytes` buffer byte[805,109,901] (3N) and a byte[268,369,920] on the chore thread `master/pc91:16000.Chore.1` (§3.2 note 13): 13 arrays = **5.008 GiB** of the 6 GiB heap ([`logs/D-hprof-B6/hprof-analysis.txt`](logs/D-hprof-B6/hprof-analysis.txt)) |

**Per-call heap against the charged bytes (U vs K).** The call queue charges each call its wire size: the K poll read
268,369,985–268,372,161 B for one call in flight and at most 1,073,482,228 B (4 calls, below C = 1,073,741,824 B) in
every run. No run saw a `CallQueueTooBigException`. The heap per call is 13N allocated and up to 8N live (A0), so the master
holds ≈ 8 heap bytes per charged byte at the peak. The dumps show this: at 2 GiB, 2 × 2N of char arrays for one call
(D-hprof-2G); at 6 GiB, 4 calls × 4N + 3N + N = 5.0 GiB from 1.0 GiB of charged bytes (D-hprof-B6). Between calls nothing
is retained: the live heap after a run with all 80 calls ok was 32.9–33.4 MB at every heap (baseline 28–31 MB), and
`rsFatals` kept at most the last message.

### 3.2 Deviations from the design and notes

1. **Harness defects (fixed before the readings they affect; no design change).** (a) In the first T-2G runs the VM's
   `OnOutOfMemoryError` banner was lost: `hbase-daemon.sh`'s `foreground_start` wrapper writes its own `Killed` message
   through a file descriptor at offset 0 of the same `.out` file, overwriting what the JVM wrote. The harness then added
   the diagnostic VM option `-XX:+LogVMOutput -XX:LogFile=<run>/logs/master-vm-%p.log` (a copy of the VM's tty output;
   known-answer with a 64 MiB test program: banner and `Executing /bin/sh -c "kill -9 <pid>"` captured). (b)
   `hbase-daemon.sh cleanAfterRun` starts `hbase master clear` with the same `HBASE_MASTER_OPTS`, and that JVM overwrote
   `gc-master.log`; the GC log now carries `%p`. The three runs before the fix are kept as T-2G-1x..3x (supplementary:
   the same exits at +8.1–8.6 s); T-2G-1..3 were re-run. (c) The VM log's `<writer thread>` for the banner is the VM
   Thread (HotSpot prints the banner and runs the `kill -9` inside the VM operation that reports the OOM), so it cannot
   name the throwing thread; the throwing thread and stack come from the D-hprof dumps (V5). Because the kill runs while
   the throwing handler waits for that VM operation, HBase's own `exitIfOOME` → `halt(1)` route never gets to log: every
   exit is the `kill -9` (§2.7 allowed either). (d) `hprof_big.py` first could not read thread names (on JDK 8
   `Thread.name` is a `String`, not a `char[]`); fixed before any run, known-answer passed.
2. **A1: the frozen B load ran its calls one at a time (amendment, before any reading it affects).** §2.4 assumed each
   wave's 4 pipelined calls would be in the master at once (≈ 26N reachable). On one connection the Netty decoder
   accumulates each 256 MiB frame in ≈ 6 s, so calls reached the handlers ≈ 6 s apart and each finished in ≈ 4 s: the call
   queue held at most one call (K ≤ 268,370,054 B) and at most 2 priority handlers were active. B-3G still exited 3/3 (the
   tail of one call's copies overlapped the next call's and CMS fell behind: 13–30 concurrent mode failures before each
   exit), but B-4G and B-6G were 0/3. A1 (22:51 MST, after B-3G-1 and before any B4c reading) added the B4c load: the same
   20 waves × 4 calls of N, each call of a wave on its own connection (4 `RpcClient`s, each warmed up), searched from
   4 GiB, plus D-default-4c ×3; the frozen B and D-default arms ran unchanged. With 4 connections the call queue held up to
   1,073,482,045 B (4 calls, K ≤ C = 1 GiB, no `CallQueueTooBigException`) as §2.4 assumed.
3. **Two boundaries.** Frozen load (one connection): **3 GiB** (3/3 at 3 GiB; 0/3 at 4 and 6 GiB, two consecutive heaps
   at 0/3, so the search stopped by §2.7's rule; 0/3 at the 30 GiB default). A1 load (4 connections): **6 GiB** by §2.7's
   definition (largest heap with ≥ 1/3 of runs): 3/3 at 4 and 6 GiB, **1/5 at 8 GiB** (mixed after 3 runs, so 5 runs),
   0/3 at 12 GiB and 0/3 at the 30 GiB default (D-default-4c, the next heap after 12 GiB in the search and always run:
   the second consecutive heap at 0/3, so no 16 GiB arm was added). §2.6–2.7 predicted 4–6 GiB with no endpoint at 8 GiB or
   above; the one 8 GiB exit (B4c-8G-1, after 56 calls and 40 concurrent mode failures) is above that range and is
   recorded as such (B-4G, predicted ≥ 2/3 under the frozen load, was 0/3: note 2). The design's ceiling holds: with K ≤ C = 1 GiB the master never held more than 4 calls (K ≤
   1,073,482,111 B in every 4-connection run), and nothing failed at 12 GiB or 30 GiB.
4. **Priority handlers.** The master logged `priority.RWQ.Fifo … readQueues=7 readHandlers=13` (§2.1 said 8 / 16). 13 ≥ the
   4 handlers the load needs; no effect. `numActivePriorityHandler` up to 5–6 in the B4c runs counts the RegionServer's
   and the probe's calls too.
5. **Payload tag at the end.** §2.5 put an index at the start of the text; the client puts an 8-byte tag `|www-ii|` at
   the **end** instead (one shared `byte[N − 8]` wrapped without copy, then the tag), because the master's WARN line and
   `/dump` keep the last characters. Same N, same bytes on the wire.
6. **K poll.** The 1-s JMX poll reads metrics2 values that are cached for ≈ 10 s, so it misses short peaks: K reads 0 in
   several runs that exited within 20 s (B4c-4G-2/3, B4c-6G-2, the 2 GiB runs). K is used only as a lower bound on calls
   in flight; the WARN-line times and the attacker's per-call times give the concurrency.
7. **P-2G-b.** One 192 MiB call killed a 2 GiB master (+6.1 s), predicted "uncertain": the per-call boundary at 2 GiB is
   between 128 MiB (up, used ≤ 1,455 MB) and 192 MiB (8 × 192 MiB = 1.5 GiB of copies on a 1.33 GiB old generation).
8. **Probe.** With one connection the victim probe failed only after the master's exit. During the 4-connection attacks
   1–6 of ≈ 320–360 probe calls per run failed with the 5 s `SocketTimeoutException` while the master was up (p99 3.7 s,
   max 9.1 s in B4c-12G-1): the probe's calls wait while 4 attacker frames are read. Recorded; no service-loss claim.
9. **Heap dumps.** All analysed and then deleted; size and sha256 prefix in `logs/<run>/hprof-deleted.txt`:
   D-hprof-2G 1,130,740,548 B `fc4ce28ba9d5ac25`; D-hprof-B6 5,428,730,884 B `562a256b6903254e`; D-hprof-B (8 GiB) wrote no
   dump (no OOM). The known-answer dump was deleted after its check (`logs/known-answer/`).
10. **D-default-4c "used".** §2.7's bound for D-default ("jstat used peak − baseline ≤ 8.5 GiB") held for the frozen load
   (≤ 8.25 GB) but not for the 4-connection load (26.4–27.7 GB): at a 30 GiB heap CMS leaves the dead copies of finished
   calls in the old generation until a concurrent cycle runs (no full GC except the harness's two, no concurrent mode
   failure in D-default-4c-1). The live heap after the run was 33.1–33.3 MB, and the endpoint prediction (0/3) held.
11. **A2 (end of the A1 search; D-hprof-B heap).** After B4c-12G (0/3) the next heap of the search is the default heap,
   run anyway with the same load (D-default-4c), so it counts as the second consecutive 0/3 heap and no 16 GiB arm was
   added (decided 00:57 MST, before its readings). D-hprof-B was queued at 8 GiB while B4c-8G stood at 1/3; after B4c-8G-4/5
   (1/5) the boundary is 6 GiB, so D-hprof-B6 (6 GiB) was added before any D-hprof-B reading (02:05 MST). Both ran and
   are recorded ([`amendments.md`](amendments.md) A2).
12. **Run order.** Runs went in spec order (spec-1 … spec-6 in [`harness/`](harness/)); the I-1 runs and T-2G ran in the same
   session window (22:26–22:43 MST), as §2.8 asks.
13. **New copier found by D-hprof-B6 (not in §2.2; proposal for the owner).** Besides the handlers, the 6 GiB dump shows
   the master's chore thread `master/pc91:16000.Chore.1` holding a fifth full-size copy, a `byte[N]` made by
   `ByteString.toByteArray` ← `ReportRSFatalErrorRequest.getErrorMessage` ← protobuf `TextFormat` (`AbstractMessage.toString`)
   ← `MonitoredRPCHandlerImpl.generateCallInfoMap:253` ← `MonitoredRPCHandlerImpl.clone:57` ← `TaskMonitor.processTasks:229`
   (dump frames). From the source, the only chore caller of `TaskMonitor.getTasks()` on the master is `ClusterStatusChore`
   (every `hbase.balancer.statusPeriod` = 60 s) → `HMaster.getClusterMetricsWithoutCoprocessor()` (option `TASKS`). Each
   snapshot clones every running RPC handler task and prints its whole request with `param.toString()`, so any large
   request still in a handler is copied again on another thread. The same `getTasks()` runs on every RegionServer
   report (`HRegionServer.buildServerLoad`, every `hbase.regionserver.msginterval` = 3 s) and in the `/dump` servlet. A0
   (one call of ≈ 4 s) did not overlap a snapshot, so the census did not see it; the endpoint does not depend on it
   (T-2G and D-hprof-2G show only handler copies).

## 4. Conclusion (stage 2)

- **Verdict:** **true positive** ([`oom-agent-playbook.md`](../../../oom-agent-playbook.md); the endpoint is reached at the
  ideal 2 GiB budget, and a heap boundary below the JVM default still counts with the Result line naming it, §2.9 call 1).
- **Protocol status (detail):** `verified-OOM · deployment`: HMaster process exit at 2 GiB 3/3. The heap boundary is below
  the shipped default heap: 3 GiB on one connection, 6 GiB with the calls on 4 connections (one exit in 5 at 8 GiB).
  The default heap (30.0 GiB) was 0/3 with each load.

| | Requirement | Met? | Evidence |
|---|---|---|---|
| V1 | endpoint in ≥ 3 runs from clean starts | **yes** | T-2G **3/3** master exits (+8.1 / +9.0 / +8.7 s) after one forged call of N; also D-hprof-2G, T-2G-1x..3x (supplementary), P-2G-b (192 MiB), B-3G 3/3, B4c-4G 3/3, B4c-6G 3/3, B4c-8G 1/5, D-hprof-B6 |
| V2 | matched control ≥ 3, no endpoint | **yes** | C-2G 3/3: the same N bytes as 273 calls of 960 KiB, same build, budget, client and connection. 273/273 ok, `rsFatals` keeps 1 message, old gen ≤ 32.5 MB |
| V3 | U measured independently of K | **yes** | A0's JFR census: **13.000 N** of heap allocated per call (7 copies, up to 8N live). The call queue charges N per call (K poll 268,369,985–268,372,161 B for one call in flight, ≤ 1,073,482,228 B for 4). Dumps: 4N live per call at 2 GiB; 5.0 GiB live for 1.0 GiB charged at 6 GiB |
| V4 | intervention removes the endpoint ≥ 3 | **yes** | I-1 (decode at most 64 KiB; one-class diagnostic build `dist-i1`, [`harness/I-1.diff`](harness/I-1.diff), jar hashes in `harness/i1-build.log`): 3/3 master up, the call **succeeds** (truncated WARN line), heap used ≤ 273 MB. The unmodified build failed 3/3 in the same session window (T-2G) |
| V5 | first error with thread/stack + holder | **yes** | Every exit: VM log `java.lang.OutOfMemoryError: Java heap space` then the shipped `kill -9`. D-hprof-2G: thrown in `RpcServer.priority.RWQ.Fifo.read.handler=8,queue=6` at `StringCoding.encode` ← `String.getBytes` ← `LogMessage.<init>:102` ← `MemoryBoundedLogMessageBuffer.add:53` ← `MasterRpcServices.reportRSFatalError:625`, with `msg` and `errorText` char[N] live on that handler. D-hprof-B6: thrown at `:623`, four calls' copies live in four handlers (5.0 GiB) |
| V6 | default constraints | **yes** | `conf-diff.txt` = the 4 bring-up keys only. `/conf` and `master-vmflags.txt`: request size, call-queue size, `rsFatals` size, handler counts, authentication and authorization at their defaults; `bin/hbase`'s shipped GC and OOM options. No test arm changed a constraint (I-1 is a code patch in an intervention arm) |
| V7 | acceptable budget | **yes** (2 GiB; boundary below the default) | 2 GiB (ideal) 3/3. Upward search: boundary **3 GiB** with one connection (frozen load; 0/3 at 4, 6 and 30 GiB) and **6 GiB** with 4 connections (A1; 8 GiB 1/5; 0/3 at 12 and 30 GiB) |

- **Result:** One forged `reportRSFatalError` call carrying ≈ 256 MiB of error text kills a 2 GiB HMaster (heap
  `OutOfMemoryError` → the shipped `kill -9`) in 8–9 s (3/3). The heap boundary is 3 GiB with the calls on one connection
  and 6 GiB with them on four (one exit in 5 at 8 GiB), and the shipped 30 GiB default heap survived both loads (0/3, 0/3).
- **Reason:** with the default `simple` authentication and no authorization, any host that reaches port 16000 can call
  `RegionServerStatusService.reportRSFatalError` with any server name and an error text up to the 256 MiB request limit.
  Nothing checks the sender or the length. The call queue charges the call its N wire bytes. The handler then materializes
  the text whole seven times, 13N bytes in all and up to 8N at once (A0 census, D-hprof-2G):
  - the decoded `String` cached in the request;
  - the concatenation's builder and `String` at `:623`;
  - log4j's layout copy at `:624`;
  - `getBytes`'s 3N buffer and the N trimmed copy at `:625`.

  Only after all that does the 1 MiB `rsFatals` buffer evict the message. At 2 GiB one call is enough: the master throws
  `OutOfMemoryError: Java heap space` in the priority handler and the shipped `-XX:OnOutOfMemoryError="kill -9 %p"`
  kills it within 9 s. The same bytes split into 960 KiB calls (C-2G) and the same call with the text truncated before
  decoding (I-1) leave the master up, so the endpoint follows the per-call length that nothing bounds, not the volume
  sent. At larger heaps several calls must be in the handlers at once. The 1 GiB call queue caps that at 4 calls
  (≈ 4 × 8N), which sets the boundary: 3 GiB when one connection delivers the calls about 6 s apart, 6 GiB (8 GiB in 1 of 5
  runs) when four connections deliver them together, and no endpoint at 12 GiB or at the 30 GiB default. Interpretation:
  a bypass by accounting mismatch (clue pattern CP-1: the counted unit, request bytes, is not the held memory, ≈ 8× it),
  with late enforcement (CP-11: the `rsFatals` cap applies only after the full message is encoded) and one item
  materialized whole (CP-12).
- **For retry:** not applicable.
- **Owner notes:**
  - (a) **Two boundaries, one per client shape** (§3.2 note 3). The frozen one-connection load gives 3 GiB. A1's four
    connections give 6 GiB, with one exit in 5 at 8 GiB; the design predicted 4–6 GiB and no endpoint at 8 GiB. Both are
    reported; the Result line names both.
  - (b) **A1/A2** were written before the readings they affect. No frozen arm changed: the frozen B and D-default arms ran
    as designed.
  - (c) **The default-heap arm is as measured.** 0/3 with each load, with `rsFatals` working as designed between calls
    (live heap back to 33 MB).
  - (d) **New copier** (§3.2 note 13). `TaskMonitor.getTasks()` clones every running RPC handler task and prints its whole
    request with protobuf `TextFormat`. It runs from the master's `ClusterStatusChore` (60 s), the RegionServer's report
    (3 s) and `/dump`. Any large request still in a handler is copied again on that thread. This is a candidate of its own
    for the owner (a RegionServer with large `Multi`/`Put` requests in flight); it is not part of this verdict.
  - (e) The client is HBase's own internal `NettyRpcClient` with the generated stub (§2.9 call 2), so the **Client type**
    row stays "malicious" (a forged internal RPC; a real RegionServer sends a few KB once per abort).
- **Node state:** `pc91` after the last run (checked 2026-12-09 02:19 MST): no process of ours (no java, no driver or waiter
  shell, no transient scope), no listener on 2181 or 16000–16030; node lock `/mydata/s4/NODE-LOCK` (owner line checked, ours)
  removed. Both heap dumps were deleted after analysis (size and sha256 prefix in `logs/<run>/hprof-deleted.txt`). The run
  folders keep the daemon logs, GC logs, VM output logs, jstat, K-poll and probe logs and the A0 JFR file (1 MB); each
  run's distribution copy and table data were deleted by `run.sh`. The I-1 distribution copy `dist-i1` (406 MB) and its
  class output were deleted; it can be rebuilt with `harness/build-i1.sh`. Left: **`/mydata/jingsong-oom-hbase/B2/`,
  88 MB** (`runs/` with 48 run folders, `excerpts/` (= this folder's `logs/<run>/`), `harness/`, `i1-src/` (the patched
  source file), `ka/` (known-answer), `batch.log`, `summary-all.jsonl`, `i1-build.log`).
